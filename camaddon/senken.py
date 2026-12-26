# SPDX-License-Identifier: LGPL-2.1-or-later
"""„Zentrieren“ und „Senken“ aus dem Assistenten (W-006 S3g): FreeCADs Bohr-Operation mit einem
Kegel – dem NC-Anbohrer über den Bohrungen, bevor der Bohrer kommt, und dem Kegelsenker in die
Senkungen, die das Modell hat.

- Zentrieren: über jeder gewählten Bohrung so tief, dass der Kegel oben einen Kreis von
  Ø Bohrung + 2 · FASE schneidet – der Bohrer läuft geführt an, und die Kante bekommt gleich
  eine kleine Fase; oben höchstens HOECHSTENS × Ø des Anbohrers (sonst taucht er ganz ein).
  Hat die Bohrung oben eine Senkung, eine Fase, eine Verrundung oder eine Ansenkung für eine
  Zylinderschraube, zählt das Material, das dort beim Zentrieren wirklich noch steht
  (Materialstand), höchstens deren Oberkante: Gefräst wird sie erst danach. Ist sie schon offen,
  zentriert er an ihrem Grund.
- Senken: gewählt ist die Kegelfläche einer Senkung (senkungen(): ganz herum, nach oben
  offen, das Material außen, darunter die Bohrung); der Kegelsenker mit ihrem Winkel geht so
  tief, dass sein Kegel oben ihren Ø hat – oder, angeboten, wo keiner da ist, ein Fasenfräser
  mit ihrem Winkel, dessen Spitze in die Bohrung passt (dieselbe Rechnung).
- Die Spitze steht (D − d) / 2 / tan(α/2) unter der Kante – D der Kreis oben, d die Spitze des
  Werkzeugs, α sein Spitzenwinkel. Je Tiefe eine Operation (FreeCAD fährt alle Löcher einer
  Operation bis zu ihrer einen Endtiefe); Basis sind die Bohrungen, R 3 mm über dem Rohteil.
- Beide gehen nur, wo das Werkzeug mit seinem vollen Ø neben dem Fertigteil Platz hat, auf jeder
  Höhe über der Kante (groesster_radius) – sonst ein Satz mit dem größten Ø, der geht.

Hier die Senkungen im Teil, die Tiefen, die Bewegungen zum Schätzen der Zeit und das Anlegen.
Läuft ohne Oberfläche.
"""

import math
from dataclasses import dataclass

from . import bahn as bn
from . import bohren as bh
from . import bohrung_bahn as bb
from . import einheiten
from . import formteile as ft
from . import gewinde as gw
from .sprache import tr

FASE = 0.2  # mm – so breit die Fase, die das Zentrieren an der Bohrung lässt
HOECHSTENS = 0.9  # × Ø des Anbohrers: so breit schneidet er oben höchstens
GLEICH_WINKEL = 1.0  # Grad – so genau muss der Winkel des Senkers zur Senkung passen
GLEICH_D = 0.02  # mm
SPITZENWINKEL = 90.0  # Grad, wenn das Werkzeug keinen hat
# mm – größer ist keine Senkung, sondern die Fase am Rand einer großen Bohrung oder Ansenkung: Der
# größte Kegelsenker nach DIN 335 hat Ø 31 (Manuels Auflage: 0,5 mm an Ø 33 und Ø 60 – kein
# Senker sinkt das von der Mitte aus; als Fase bietet „Fasen dazu“ sie an).
SENKUNG_HOECHSTENS = 31.0
ACHSE_GLEICH = 0.01  # mm – so genau liegen zwei Bohrungen auf derselben Achse
LUFT = 0.1  # mm je Seite – so viel Platz bleibt dem Anbohrer neben einer fertigen Wand
SPIEL_SENKEN = 0.05  # mm – so weit darf der Senker über der Kante ins Teil (Rechengenauigkeit)
KLEINSTER = 1.0  # mm – kleinere Anbohrer und Senker schlägt kein Satz vor
HAAR = 0.005  # mm – um so viel kleiner gerechnet: was nur anliegt, ist kein Schnitt


@dataclass(frozen=True)
class Senkung:
    """Eine kegelige Senkung über einer Bohrung (senkungen())."""

    name: str  # die Kegelfläche („Face9“)
    mitte: tuple  # (x, y) der Achse
    durchmesser: float  # oben
    z_oben: float
    winkel: float  # Grad – der ganze Winkel des Kegels
    bohrung: str  # die Zylinderfläche darunter – Basis für FreeCADs Bohren
    unten: float = 0.0  # Ø unten, an der Bohrung – so dick darf die Spitze des Werkzeugs sein


@dataclass
class Kegelbahn:
    """Ergebnis von planen()."""

    punkte: list  # [bahn.Punkt] – die Bewegungen des Zyklus, für die Zeit
    stellen: int
    tiefe: float  # die größte Tiefe der Spitze unter ihrer Kante
    zeit: float  # Minuten


def tiefe_fuer(durchmesser_oben, spitzenwinkel, spitze=0.0):
    """So tief (mm) unter der Kante steht die Spitze, wenn der Kegel oben `durchmesser_oben`
    schneidet."""
    winkel = spitzenwinkel if 0 < spitzenwinkel < 180 else SPITZENWINKEL
    return max(durchmesser_oben - spitze, 0.0) / 2 / math.tan(math.radians(winkel / 2))


def senkungen(form, namen=None):
    """[Senkung] – die Kegelflächen des Teils (nur `namen`, wenn gegeben), die ganz herum gehen,
    nach oben offen sind, das Material außen haben, unten an einer Bohrung enden und oben nicht
    größer sind als SENKUNG_HOECHSTENS."""
    import Part

    ergebnis = []
    for nummer, flaeche in ft.mit_namen(form, namen):
        name = f"Face{nummer + 1}"
        kegel = flaeche.Surface
        if not isinstance(kegel, Part.Cone) or abs(abs(kegel.Axis.z) - 1.0) > 1e-6:
            continue
        u0, u1, v0, v1 = flaeche.ParameterRange
        if u1 - u0 < 2 * math.pi - 1e-6:
            continue
        kasten = flaeche.BoundBox
        kreise = [k for k in flaeche.Edges if isinstance(k.Curve, Part.Circle)]
        oben = [k for k in kreise if abs(k.Curve.Center.z - kasten.ZMax) < 1e-6]
        unten = [k for k in kreise if abs(k.Curve.Center.z - kasten.ZMin) < 1e-6]
        if not oben or not unten:
            continue
        r_oben, r_unten = oben[0].Curve.Radius, unten[0].Curve.Radius
        hoehe = kasten.ZMax - kasten.ZMin
        if r_oben <= r_unten + 1e-6 or hoehe <= 1e-6:
            continue  # nach oben nicht offen
        if 2 * r_oben > SENKUNG_HOECHSTENS + GLEICH_D:
            continue  # die Fase einer großen Bohrung
        mitte = oben[0].Curve.Center
        punkt = flaeche.valueAt((u0 + u1) / 2, (v0 + v1) / 2)
        normale = flaeche.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
        if normale.x * (mitte.x - punkt.x) + normale.y * (mitte.y - punkt.y) <= 0:
            continue  # das Material innen: ein Kegelstumpf, keine Senkung
        bohrung = ""
        for nachbar in form.ancestorsOfType(unten[0], Part.Face):
            i = ft.nummern(form).get(nachbar.hashCode())
            if i is not None and i != nummer and bb.bohrungen(form, [f"Face{i + 1}"]):
                bohrung = f"Face{i + 1}"
                break
        if not bohrung:
            continue
        winkel = 2 * math.degrees(math.atan2(r_oben - r_unten, hoehe))
        ergebnis.append(
            Senkung(
                name,
                (float(mitte.x), float(mitte.y)),
                2 * float(r_oben),
                float(kasten.ZMax),
                winkel,
                bohrung,
                2 * float(r_unten),
            )
        )
    return ergebnis


def ist_senkung(form, name):
    """Ist die Fläche `name` eine Senkung (senkungen())?"""
    return bool(senkungen(form, [name]))


# --- Zentrieren -------------------------------------------------------------------------------


def zentrierstellen(form, namen, durchmesser, spitzenwinkel, stand=None, danach=()):
    """[(Bohrung, z der Kante, z der Spitze)] – je gewählte Bohrung, wo der Anbohrer hinab geht;
    je Achse einmal, nach der engsten Bohrung (dort läuft der Bohrer an). `stand`: der
    Materialstand vor dem Zentrieren; ohne ihn zählt eine Ansenkung darüber nur als noch zu, wenn
    sie unter `danach` ist (die Bohrungen, die „Bohrung fräsen“ im selben Gang danach fräst).
    ValueError mit einem Satz, wenn keine Bohrung gewählt ist oder der Anbohrer nicht neben die
    Wand darüber passt."""
    liste = bb.bohrungen(form, list(namen) or None)
    if not liste:
        raise ValueError(tr("zt.fehler.keine"))
    trichter = _trichter(form)
    alle = bb.bohrungen(form)
    ergebnis = []
    for b in _je_achse(liste):
        kante = _kante(b, alle, trichter, stand, danach)
        oben = min(2 * b.radius + 2 * FASE, HOECHSTENS * durchmesser)
        r = groesster_radius(
            form,
            b.mitte,
            kante + tiefe_fuer(2 * FASE, spitzenwinkel),  # die Fase darf er schneiden
            oben / 2,
            durchmesser / 2 + LUFT,
            spitzenwinkel,
        )
        if r is not None:
            werte = _wandwerte(durchmesser, 2 * b.radius, r - LUFT)
            raise ValueError(tr("zt.fehler.wand", **werte))
        ergebnis.append((b, kante, kante - tiefe_fuer(oben, spitzenwinkel)))
    return ergebnis


def _gleiche_achse(a, b):
    return math.hypot(a.mitte[0] - b.mitte[0], a.mitte[1] - b.mitte[1]) <= ACHSE_GLEICH


def _je_achse(liste):
    """Von Bohrungen auf derselben Achse nur die engste (bei gleichem Ø die unterste)."""
    ergebnis = []
    for b in sorted(liste, key=lambda b: (round(b.radius, 4), b.z_oben)):
        if not any(_gleiche_achse(b, e) for e in ergebnis):
            ergebnis.append(b)
    return [b for b in liste if b in ergebnis]


def _trichter(form):
    """[(x, y, z unten, r unten, z oben, r oben)] – die Flächen, die sich um eine senkrechte Achse
    nach oben weiten, zwischen zwei Kreisen: Fase, Senkung, Verrundung, Kugelsitz – auch als
    Stück davon, denn viele CAD-Systeme schreiben sie als zwei Halbschalen ins STEP."""
    import Part

    ergebnis = []
    for flaeche in bb._flaechen_von(form):
        if isinstance(flaeche.Surface, (Part.Plane, Part.Cylinder)):
            continue
        kreise = []
        for kante in flaeche.Edges:
            kurve = None if kante.Degenerated else kante.Curve
            if isinstance(kurve, Part.Circle) and abs(abs(kurve.Axis.z) - 1.0) <= 1e-6:
                m = kurve.Center
                kreise.append((float(m.x), float(m.y), float(m.z), float(kurve.Radius)))
        for x, y, z, r in kreise:
            for x2, y2, z2, r2 in kreise:
                gleich = math.hypot(x2 - x, y2 - y) <= ACHSE_GLEICH
                if gleich and z2 > z + bb.GLEICH and r2 > r + bb.GLEICH:
                    ergebnis.append((x, y, z, r, z2, r2))
    return ergebnis


def _oberkante(b, trichter, r_hoechstens):
    """z der Oberkante der Bohrung `b` – mit den Fasen und Verrundungen (_trichter), die an ihr
    beginnen und oben höchstens den Radius `r_hoechstens` haben, auch mehreren übereinander."""
    z, r = b.z_oben, b.radius
    weiter = True
    while weiter:
        weiter = False
        for x, y, z_u, r_u, z_o, r_o in trichter:
            am_rand = abs(z_u - z) <= ACHSE_GLEICH and abs(r_u - r) <= GLEICH_D
            mittig = math.hypot(x - b.mitte[0], y - b.mitte[1]) <= ACHSE_GLEICH
            if am_rand and mittig and z_o > z and r_o <= r_hoechstens:
                z, r, weiter = z_o, r_o, True
                break
    return z


def _kante(b, alle, trichter, stand, danach):
    """z, wo der Anbohrer über der Bohrung `b` auf Material trifft: höchstens die Oberkante der
    Senkung, Fase oder Verrundung oder der größeren Bohrungen darüber auf derselben Achse, und
    nicht höher, als dort laut `stand` noch Material steht (eine schon geräumte Kreistasche: ihr
    Grund). Bis 0.464.2 zählte unter einer Ansenkung für eine Zylinderschraube immer ihr Grund,
    auch wenn sie noch voll war: M8, Ansenkung Ø 14 × 8,5 – der Anbohrer Ø 10 fuhr 14 mm ins Volle,
    einer mit Ø 16 stand 1 mm je Seite in ihrer Wand."""
    # Ohne Stand ist ein weiter Trichter eher schon offen – was größer ist als jede Senkung, zählt
    # dann nicht.
    r_hoechstens = math.inf if stand is not None else SENKUNG_HOECHSTENS / 2 + GLEICH_D
    hoechstens = _oberkante(b, trichter, r_hoechstens)
    for o in alle:
        darueber = o.name != b.name and _gleiche_achse(o, b) and o.radius >= b.radius - GLEICH_D
        if not darueber or o.z_unten < b.z_oben - ACHSE_GLEICH:
            continue
        if stand is None and not {o.name, *o.teile} & set(danach):
            continue
        hoechstens = max(hoechstens, _oberkante(o, trichter, r_hoechstens))
    if stand is None or hoechstens <= b.z_oben + bb.GLEICH:
        return hoechstens
    material = stand.hoechste_bei(*b.mitte, max(b.radius, stand.schritt))
    return max(b.z_oben, min(hoechstens, material))


def groesster_radius(form, mitte, z, r_kante, radius, spitzenwinkel):
    """None, wenn ein Werkzeug mit `radius` neben dem Teil Platz hat, dessen Kegel in der Höhe `z`
    den Radius `r_kante` hat – sonst der Abstand der Achse zum nächsten Fertigteil, in das es
    schnitte: So groß darf sein Radius höchstens sein. Geprüft über `z`, auf jeder Höhe mit dem
    Radius, den Kegel und Schaft dort haben (darunter ist es die Senkung oder die Fase selbst)."""
    import FreeCAD
    import Part

    oben = form.BoundBox.ZMax
    if oben <= z + HAAR:
        return None  # nichts steht höher
    x, y = mitte
    nah = []
    for flaeche in bb._flaechen_von(form):
        k = flaeche.BoundBox
        weg = math.hypot(max(k.XMin - x, x - k.XMax, 0.0), max(k.YMin - y, y - k.YMax, 0.0))
        if k.ZMax > z + HAAR and weg < radius:
            nah.append(flaeche)
    if not nah:
        return None
    winkel = spitzenwinkel if 0 < spitzenwinkel < 180 else SPITZENWINKEL
    unten = max(min(r_kante, radius) - HAAR, HAAR)
    voll = max(radius - HAAR, unten)
    hoehe = (voll - unten) / math.tan(math.radians(winkel / 2))
    koerper = []
    if hoehe > HAAR:
        koerper.append(Part.makeCone(unten, voll, hoehe, FreeCAD.Vector(x, y, z)))
    if z + hoehe < oben + 1.0:
        rest = oben + 1.0 - z - hoehe
        koerper.append(Part.makeCylinder(voll, rest, FreeCAD.Vector(x, y, z + hoehe)))
    achse = Part.makeLine(FreeCAD.Vector(x, y, z), FreeCAD.Vector(x, y, oben + 1.0))
    abstaende = []
    for flaeche in nah:
        for k in koerper:
            schnitt = flaeche.common(k)
            if schnitt.Faces:
                abstaende.append(float(schnitt.distToShape(achse)[0]))
    return min(abstaende, default=None)


def _wandwerte(durchmesser, bohrung, radius):
    """Die Werte für den Satz, dass das Werkzeug an der Wand daneben ansteht: höchstens Ø
    2 · `radius`, abgerundet auf 0,1 mm. ValueError, wenn gleich über der Bohrung Teil steht."""
    hoechstens = math.floor(20 * radius + 1e-6) / 10
    if hoechstens < KLEINSTER:
        raise ValueError(
            tr("zt.fehler.verdeckt", durchmesser=einheiten.text(bohrung, einheiten.LAENGE))
        )
    return {
        "werkzeug": einheiten.text(durchmesser, einheiten.LAENGE),
        "durchmesser": einheiten.text(bohrung, einheiten.LAENGE),
        "hoechstens": einheiten.text(hoechstens, einheiten.LAENGE),
    }


def passende_senkungen(form, namen, durchmesser, spitzenwinkel, spitze=0.0):
    """[Senkung] – die gewählten Senkungen, die ein Kegelsenker (oder Fasenfräser) mit
    `durchmesser`, `spitzenwinkel` und der Spitze Ø `spitze` kann – die Spitze muss in die
    Bohrung passen, der volle Ø neben eine höhere Wand. ValueError mit einem Satz, wenn eine nicht
    passt."""
    liste = senkungen(form, list(namen) or None)
    if not liste:
        raise ValueError(tr("sk.fehler.keine"))
    for s in liste:
        if abs(s.winkel - spitzenwinkel) > GLEICH_WINKEL:
            raise ValueError(
                tr(
                    "sk.fehler.winkel",
                    senker=f"{spitzenwinkel:g}",
                    senkung=f"{round(s.winkel, 1):g}",
                )
            )
        if s.durchmesser > durchmesser + GLEICH_D:
            raise ValueError(
                tr(
                    "sk.fehler.durchmesser",
                    senker=einheiten.text(durchmesser, einheiten.LAENGE),
                    senkung=einheiten.text(s.durchmesser, einheiten.LAENGE),
                )
            )
        if s.unten > 0 and spitze > s.unten + GLEICH_D:
            raise ValueError(
                tr(
                    "sk.fehler.spitze",
                    spitze=einheiten.text(spitze, einheiten.LAENGE),
                    bohrung=einheiten.text(s.unten, einheiten.LAENGE),
                )
            )
        r = platz_ueber(form, s, durchmesser, spitzenwinkel)
        if r is not None:
            werte = _wandwerte(durchmesser, s.durchmesser, r)
            raise ValueError(tr("sk.fehler.wand", **werte))
    return liste


def platz_ueber(form, senkung, durchmesser, spitzenwinkel):
    """None, wenn ein Senker mit `durchmesser` über der `senkung` neben dem Teil Platz hat – sonst
    der größte Radius, der geht (groesster_radius)."""
    return groesster_radius(
        form,
        senkung.mitte,
        senkung.z_oben + SPIEL_SENKEN,
        senkung.durchmesser / 2,
        durchmesser / 2,
        spitzenwinkel,
    )


# --- Bewegungen, Zeit, Anlegen ----------------------------------------------------------------


def planen(stellen, oben, sicher, vorschub):
    """Die Bewegungen des Zyklus über `stellen` ([(x, y, z der Kante, z der Spitze)]) in der
    Reihenfolge des kürzesten Wegs: Eilgang darüber, auf R, im Vorschub hinab, zurück auf die
    sichere Höhe (G98) – für die Zeit; FreeCAD schreibt sie als G81."""
    r_ebene = oben + bh.UEBER_R
    offen = list(stellen)
    folge = []
    ort = offen[0][:2] if offen else (0.0, 0.0)
    while offen:
        naechste = min(offen, key=lambda s: math.hypot(s[0] - ort[0], s[1] - ort[1]))
        offen.remove(naechste)
        folge.append(naechste)
        ort = naechste[:2]
    punkte = []
    tiefe = 0.0
    for x, y, kante, spitze in folge:
        punkte.append(bn.Punkt(True, x, y, sicher))
        punkte.append(bn.Punkt(True, x, y, r_ebene))
        punkte.append(bn.Punkt(False, x, y, spitze, True))
        punkte.append(bn.Punkt(True, x, y, sicher))
        tiefe = max(tiefe, kante - spitze)
    zeit = bn.zeit(punkte, vorschub, vorschub) if vorschub > 0 else 0.0
    return Kegelbahn(punkte, len(folge), tiefe, zeit)


def _oben_sicher(job):
    from . import planfraesen as pf

    *_rohteil, oben = pf.rohteil_von_oben(job)
    return oben, oben + 5.0


def vorschau_zentrieren(job, werkzeug, flaechen, vorschub, stand=None, danach=()):
    """Die Bewegungen für den Assistenten: Zentrieren der Bohrungen `flaechen` mit dem
    Anbohrer `werkzeug` (werkzeuge.Werkzeug); `stand` und `danach` wie bei zentrierstellen().
    ValueError mit einem Satz, wenn es nicht geht."""
    from . import vierachs_schlichten as vs

    winkel = float(werkzeug.spitzenwinkel or SPITZENWINKEL)
    stellen = zentrierstellen(
        vs._teil(job.Model.Group), flaechen, float(werkzeug.durchmesser), winkel, stand, danach
    )
    oben, sicher = _oben_sicher(job)
    return planen([(b.mitte[0], b.mitte[1], k, z) for b, k, z in stellen], oben, sicher, vorschub)


def vorschau_senken(job, werkzeug, flaechen, vorschub):
    """Die Bewegungen für den Assistenten: Senken der Senkungen `flaechen` mit dem
    Kegelsenker `werkzeug`. ValueError mit einem Satz, wenn es nicht geht."""
    from . import vierachs_schlichten as vs

    winkel = float(werkzeug.spitzenwinkel or SPITZENWINKEL)
    spitze = float(werkzeug.spitzen_d or 0.0)
    liste = passende_senkungen(
        vs._teil(job.Model.Group), flaechen, float(werkzeug.durchmesser), winkel, spitze
    )
    oben, sicher = _oben_sicher(job)
    stellen = [
        (s.mitte[0], s.mitte[1], s.z_oben, s.z_oben - tiefe_fuer(s.durchmesser, winkel, spitze))
        for s in liste
    ]
    return planen(stellen, oben, sicher, vorschub)


def _werkzeug(tc):
    from .werkzeuge_aus_cam import vom_controller

    werkzeug = vom_controller(tc)
    winkel = float(getattr(werkzeug, "spitzenwinkel", 0.0) or SPITZENWINKEL)
    spitze = float(getattr(werkzeug, "spitzen_d", 0.0) or 0.0)
    return float(tc.Tool.Diameter), winkel, spitze


def zentrieren_anlegen(job, tc, flaechen, name=None, danach=()):
    """Legt FreeCADs Bohren als „Zentrieren“ an – je Tiefe eine Operation; ohne eigene
    Transaktion. Es rechnet mit dem Material, das die Operationen im Job übrig lassen (`danach`
    wie bei zentrierstellen()). Gibt die erste zurück."""
    from . import materialstand as mst
    from . import vierachs_schlichten as vs

    durchmesser, winkel, _spitze = _werkzeug(tc)
    stellen = zentrierstellen(
        vs._teil(job.Model.Group), flaechen, durchmesser, winkel, mst.fuer(job), danach
    )
    spitze_von = {b.name: z for b, _k, z in stellen}
    gruppen = gw.je_tiefe([b for b, _k, _z in stellen], lambda b: spitze_von[b.name])
    titel = name or tr("zt.name", werkzeug=f"T{tc.ToolNumber}")
    ops = [
        bh.bohrzyklus(job, tc, [b.name for b in g], spitze_von[g[0].name], titel) for g in gruppen
    ]
    for op in ops:
        # Die Fase, die es lässt – das Prüffenster lässt sie durch (restmaterial.fuer_quader).
        op.addProperty("App::PropertyLength", "Fase", "Zentrieren", tr("zt.eigenschaft.fase"))
        op.Fase = FASE
        op.setEditorMode("Fase", 1)
    return ops[0]


def senken_anlegen(job, tc, flaechen, name=None):
    """Legt FreeCADs Bohren als „Senken“ an – je Tiefe eine Operation, die Bohrungen unter den
    Senkungen als Basis; ohne eigene Transaktion. Gibt die erste zurück."""
    from . import vierachs_schlichten as vs

    durchmesser, winkel, spitze = _werkzeug(tc)
    liste = passende_senkungen(vs._teil(job.Model.Group), flaechen, durchmesser, winkel, spitze)
    z_von = {s.name: s.z_oben - tiefe_fuer(s.durchmesser, winkel, spitze) for s in liste}
    gruppen = gw.je_tiefe(liste, lambda s: z_von[s.name])
    titel = name or tr("sk.name", werkzeug=f"T{tc.ToolNumber}")
    ops = [bh.bohrzyklus(job, tc, [s.bohrung for s in g], z_von[g[0].name], titel) for g in gruppen]
    return ops[0]
