# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die Bahn „Kontur“ (W-006 S3, 4.1 Punkt 4): an gewählten Wänden entlang – außen um einen
Zapfen, innen in einer Tasche, oder an einer einzelnen Wand – mit tangentialem Ein- und
Ausfahren, Schruppen in Lagen mit Aufmaß und Schlichten in einem Zug.

- Wände (waende()): senkrechte Flächen des Teils mit waagerechter Unterkante – eben,
  zylindrisch oder Freiform, wenn sie überall senkrecht steht. Ihre Unterkanten verbinden sich
  zu Konturen (konturen()): geschlossen rundum oder offen (eine Wand, ein Absatz). Wo die freie
  Seite liegt, sagt die Außennormale der Wand.
- Je Kontur die Bahnen als Versatz der Unterkanten (Part.Wire.makeOffset2D: Ecken außen werden
  Bögen, innen schneiden sich die Geraden): Schruppen bei Radius + Aufmaß + k · Zeilenabstand,
  von außen her zur Wand hin, so viele, wie neben der Wand Rohteil steht (oder die Breite
  sagt); in Lagen von der Oberkante des Rohteils bis auf die Unterkante (plus „tiefer“). Dann
  das Schlichten bei Radius: in einem Zug über die ganze Höhe, höchstens die Schneidenlänge je
  Zug.
- Gleichlauf (Grundsatz 4): Bei rechtsdrehender Spindel (M3) liegt das Material rechts der
  Fahrtrichtung (wie G41) – um einen Zapfen im Uhrzeigersinn, in einer Tasche gegen ihn.
- Tangential hinein und heraus: eine Gerade (GERADE_ANTEIL · R) und ein Viertelkreis
  (EINFAHRT_ANTEIL · R) auf der freien Seite; passt das nicht (Hüllfläche, oder es käme einer
  Wand der Konturen näher als die Bahn darf – Radius plus Aufmaß), kürzer, zuletzt senkrecht. Im Material über die Rampe (vierachs_bahn._rampe) längs der Bahn, in der Luft
  senkrecht mit dem Eintauchvorschub.
- Die Hüllfläche (hoehenfeld.je_zeile im Raster – das Teil ohne die Wände, ohne die Flächen
  an ihren waagerechten Kanten und ohne die, die an einer senkrechten Kante eine Außenecke
  bilden, ohne_flaechen()) hält jede Bahn vor Absätzen und anderen Wänden an, die zur Bahn hin
  abknicken; was ihr dadurch fehlt und trotzdem im Weg steht, hält schutz() frei. Wo kein Rohteil
  liegt, fährt keine Bahn (Grundsatz 5); beim Austritt aus dem Rohteil langsamer.
- Ist am Anfang eines Laufs kein Platz zum Eintauchen (neben einer Insel im Vollen), beginnt er an
  der nächsten freien Stelle (_anders_anfangen) – oder zuletzt, wenn die Bahnen um die Insel dort
  Platz gemacht haben (_nachholen). Was dann noch fehlt, sagt nicht_ueberall (kontur).
- Mit Materialstand (W-012, materialstand): Was die Operationen davor schon weggenommen haben,
  fräst sie nicht noch einmal. Zeigt er dort, wohin die Stirn kommt, nicht überall das ganze
  Rohteil, fährt jede Schruppbahn je Lage nur, wo ihre Stirn (eine Zelle kleiner) Material über
  der Lage trifft – über eine kurze Lücke im Vorschub –, die Lagen beginnen am höchsten solchen
  Material, und wo beim Eintauchen nichts steht, geht es senkrecht hinab statt über die Rampe.
  Danach fährt sie einmal beim Aufmaß an der Wand ab, über die ganze Höhe (Manuel: „fahr die
  Kontur zumindest einmal auf 0,3 einfach an der Kontur ab“) – einen Rand, schmaler als das
  Raster, sieht der Materialstand nicht; so nimmt das Schlichten nie mehr als das Aufmaß.

Gerechnet in x, y, z des Jobs (bahn.Punkt). Läuft ohne Oberfläche.
"""

import math
from dataclasses import dataclass, field, replace

import numpy as np

from . import bahn as bn
from . import formteile as ft
from . import fraeserform as ff
from . import hoehenfeld as hf
from . import shape_caches
from . import vierachs_bahn as vb
from . import vierachs_planbahn as vp
from .sprache import tr

SCHRITT = 0.5  # mm – Raster längs der Bahn und für die Hüllfläche
VORSCHAU_SCHRITT = 1.0  # mm – für die Vorschau im Assistenten
EINFAHRT_ANTEIL = 1.0  # vom Fräserradius: der Viertelkreis hinein und heraus
GERADE_ANTEIL = 1.0  # vom Fräserradius: die Gerade vor dem Bogen
AUSTRITT_ANTEIL = 0.5  # vom Vorschub: so langsam beim Austritt aus dem Rohteil
SENKRECHT = 1e-6  # so wenig darf die Normale einer Wand von waagerecht abweichen
NAH = 1e-5  # mm – so nah ist dieselbe Stelle
WANDHOEHE_SCHRITT = 1.0  # mm – so dicht wird die Höhe einer Wand über ihrer Unterkante abgefragt
HOECHSTENS_VERSAETZE = 200  # so viele Schruppbahnen je Kontur höchstens (vom Rohteil her)
WAND_SPIEL = 0.05  # mm – so viel näher an eine Wand darf das Ein- und Ausfahren (Sehnen der Kette)
GERADE_SPIEL = 0.005  # mm – an einer geraden Wand nur die Rechengenauigkeit
KNICK = 1e-3  # rad – so weit muss ein Linienzug abknicken, damit der Punkt eine Ecke ist
STRECKEN_JE_STUECK = 16  # so viele Strecken hintereinander haben einen Kasten (_Strecken)
PUNKTE_JE_FRAGE = 64  # so viele Punkte hintereinander suchen dort gemeinsam
ECKE_GLEICH = 0.01  # so nah (mm) beieinander sind die Enden zweier Wände dieselbe Ecke
ABSTAND_STUECK = 2_000_000  # so viele Paare (Stelle, Ecke) rechnet _Huelle.zu_nah auf einmal
REST_SPIEL = 0.02  # mm – so weit muss der kleine Fräser aus dem großen ragen, damit er dort fährt
# Restmaterial: Weiter als so oft (Radius davor − Radius) von der Bahn des großen Fräsers ist es
# keine Ecke mehr (90° liegen 1,4-mal so weit weg, 40° 2,9-mal), sondern ein Kanal, in den er nicht
# hineinkam. Und so viel darf dort am Boden stehen, damit eine Stelle als geräumt gilt (mm).
REST_ECKE = 3.0
REST_BODEN = 0.5
REST_RAND = 0.6  # mm – so breit darf am Rand der Stirn etwas stehen: das Aufmaß an der Wand
REST_SCHEIBE = 0.3  # · Radius – die Scheibe, mit der _kommt_nicht_hin vor der Wand nachsieht
UNGESCHLICHTET = 1.6  # · Radius – so lang darf der Schlichtzug in einer Ecke fehlen (65° und mehr)
ANFAENGE = 40  # so viele Stellen einer Bahn versucht _bahnen höchstens als Anfang
ANFANG_SCHRITT = 1.0  # mm – so dicht liegen sie an der Kontur, dort wo der Lauf eigentlich beginnt
LUFT_SPIEL = 0.3  # mm – so knapp neben einer Bahn (in ihrer Ecke) gilt ein Punkt noch als geräumt
FELD_RAND = 0.1  # mm – so viel weniger als der Radius sieht _lauf vor dem Eintauchen nach (_Feld)
GLEICH = vb.GLEICH
# Mit Materialstand: So viel muss über einer Lage stehen, damit es als Material zählt. Eine Lücke im
# Weggefrästen, so lang wie höchstens LUECKE Durchmesser (mindestens LUECKE_MIN), fährt die Bahn im
# Vorschub durch, statt abzuheben und wieder einzufahren – wie beim Räumen.
MATERIAL = 0.05  # mm
BOGEN_SEHNE = 0.5  # mm – so lang sind die Sehnen, mit denen _abtragen einen Bogen abträgt
LUECKE = 2.0
LUECKE_MIN = 20.0  # mm


@dataclass(frozen=True)
class Konturwerte:
    """Was die Kontur braucht; Längen in mm, z nach oben im Job."""

    form: object  # fraeserform.Form des Fräsers – mit ebener Stirn
    zustellung: float  # ap: höchstens so tief je Lage beim Schruppen
    zeilenabstand: float  # ae: höchstens so weit liegen die Schruppbahnen auseinander
    aufmass: float  # bleibt beim Schruppen an der Wand stehen – fürs Schlichten
    schlichten: bool  # danach bei Radius in einem Zug
    oben: float  # z der Oberkante: das Rohteil (hier beginnen die Lagen)
    sicher: float  # z für den Eilgang über allem
    rohteil: tuple  # (x_von, x_bis, y_von, y_bis) des Rohteils von oben
    breite: float = 0.0  # so viel Material steht neben der Wand; 0: so viel, wie das Rohteil sagt
    tiefer: float = 0.0  # so viel tiefer als die Unterkante der Wand
    einfahrradius: float = None  # der Viertelkreis hinein und heraus; None: der Vorschlag
    schneidenlaenge: float = 0.0  # 0: unbekannt – das Schlichten in einem Zug
    sicherheit: float = vb.SICHERHEIT  # so weit über dem Material endet der Eilgang hinab
    eintauchwinkel: float = vb.EINTAUCHWINKEL  # Grad, für die Rampe ins Material
    austritt: float = AUSTRITT_ANTEIL
    # (Kontur, x, y) → bool je Stelle: nur dort fahren – None: überall (Restmaterial:
    # nur_wo_der_grosse_nicht_hinkam).
    nur_wo: object = None
    # Das Material rechts der Fahrtrichtung (Gleichlauf bei M3); False: links – Gleichlauf bei
    # rückwärts drehender Spindel (M4, P-2026-10-02-20).
    gleichlauf: bool = True
    # Radiuskorrektur der Steuerung (Plan C3b Stufe 2; Manuel, 2026-10-31: „1.b“ –
    # Konturprogrammierung): Der Schlichtkreis trägt je Satz die Kontur des Teils (_korrektur) –
    # der Postprozessor des Addons schreibt ihn mit G41/G42; die Bahn selbst bleibt die Mitte.
    korrektur: bool = False
    # So viel bleibt nach dem Schlichtzug an der Wand stehen – der erste von zwei gleichen
    # Schlichtschnitten mit Messen dazwischen (gangfolge; Manuel, 2026-11-14). 0: auf Maß.
    rest: float = 0.0
    # Je Wand: so viel über ihrer Unterkante endet die Kontur ((Wand, mm) …) – die Wände einer
    # Dichtnut, deren Grund danach gehobelt wird (Spezifikation Strategien 13.10): Der Fräser
    # nähme sonst den Rest am Grund mit (Ø 3 an beiden Wänden der 3,6 breiten Nut: den ganzen
    # Grund). Leer: bis auf die Unterkante.
    waende_rest: tuple = ()
    # So tief darf der Fräser in voller Breite schneiden (nut_bahn.voll_ap; 0: ohne Grenze). In
    # einer Nut, so breit wie der Fräser, fährt keine Schruppbahn – der Schlichtzug schnitte sie
    # sonst in einem Zug über die ganze Höhe aus (der Hals der T-Nut 12 × 14 mit Ø 12: eine Rampe
    # 14 mm hinab, 449 mm voll, Bahn-Durchsicht 2026-11-28). Dann geht er in Lagen von höchstens
    # so viel hinab (_ein_zug).
    voll_ap: float = 0.0
    # So tief geht die Wendel (_wendel) in einer Tasche je Umlauf höchstens hinab, solange dort
    # noch nichts geräumt ist (0: ohne Grenze): Jeder Umlauf schneidet die Stufe des vorigen in
    # voller Breite, und die wächst mit der Länge – in einer Tasche 100 × 12 × 14 waren es mit
    # Ø 12 und 5° 11,5 mm (2026-12-25).
    wendel_ap: float = 0.0
    # Restmaterial: der Radius des Fräsers davor (0: keins) – wo er nicht hineinkam, fährt es nicht
    # hinab, sondern meldet es (_Grosser).
    radius_davor: float = 0.0


@dataclass
class Konturbahn:
    """Ergebnis von planen()."""

    punkte: list  # [bahn.Punkt], der erste ist der Start (Eilgang, oben)
    konturen: int  # so viele Konturen gefahren
    lagen: int  # Lagen über alle Konturen – Schruppen und Schlichten
    bahnen: int  # Bahnen über alle Konturen und Lagen (je mit Ein- und Ausfahren)
    z_min: float  # die tiefste Spitze (mm)
    laenge: float  # mm im Vorschub
    # Mit Materialstand (W-012): was dort, wohin die Stirn kommt, über dem Teil noch steht und was
    # die Operationen davor dort schon weggenommen haben (mm³), und ihre Namen.
    noch: float = 0.0
    weg: float = 0.0
    davor: list = field(default_factory=list)
    # Läufe, die nicht gefahren sind: beim Restmaterial, weil dort noch alles voll steht (nicht_da),
    # und weil dieser Fräser zu eng eintauchen müsste (ausgelassen) – dazu, ob an anderen Stellen
    # Rest steht, den der Versatz der gewählten Wände allein nicht zeigt (daneben).
    nicht_da: int = 0
    ausgelassen: int = 0
    daneben: bool = False
    # Kontur: Vor einer gewählten Wand steht am Ende noch Material, breiter als in einer Ecke – neben
    # einer Insel oder in einem Arm der Tasche, wo der Fräser nicht hinkommt (_kommt_nicht_hin).
    kommt_nicht_hin: bool = False


@dataclass(frozen=True)
class Wand:
    """Eine gewählte Wand: eine senkrechte Fläche mit waagerechter Unterkante (waende())."""

    name: str  # „Face3“
    nummer: int  # 0 …
    flaeche: object  # Part.Face
    z_unten: float
    z_oben: float
    kanten: tuple  # die Unterkanten (Part.Edge), alle bei z_unten
    # Je Unterkante (_schluessel) ihre Stücke gleicher Höhe (_wandkanten) – einmal gerechnet: Die
    # Wand selbst ist je Form gemerkt (_WAND), die Vorschau fragt je Lauf zehnmal (konturen).
    stuecke: dict = field(default_factory=dict, compare=False, repr=False)


@dataclass
class Kontur:
    """Eine Kette von Unterkanten (konturen()) – geschlossen oder offen."""

    draht: object  # Part.Wire der Unterkanten, bei z_unten
    z_unten: float
    z_oben: float  # die höchste Wand der Kette
    geschlossen: bool
    stelle: tuple  # (x, y) auf der längsten Unterkante
    normale: tuple  # (nx, ny) dort, zur freien Seite (vom Material weg)
    waende: tuple  # die Namen der Wände
    # Je Wand ihre Unterkanten mit ihrer eigenen Höhe: [(x, y, z_oben)] – für den Abstand, den
    # das Ein- und Ausfahren einer anderen Kontur zu ihr hält (P-2026-10-03-34: Die Inselkontur
    # des Testteils galt mit ihren zwei Wänden, die bis zur Stufe durchgehen, überall als 32
    # hoch – die Stufenwand bei z 22 fand neben der Inselkante keinen Eingang und fuhr Rampen).
    wandkanten: tuple = ()


# --- Wände und Konturen -----------------------------------------------------------------------


def ist_wand(flaeche):
    """Steht die Fläche senkrecht – ihre Normale überall waagerecht?"""
    try:
        u0, u1, v0, v1 = flaeche.ParameterRange
        for i in range(3):
            for j in range(3):
                u = u0 + (u1 - u0) * (2 * i + 1) / 6
                v = v0 + (v1 - v0) * (2 * j + 1) / 6
                n = flaeche.normalAt(u, v)
                if n.Length < 0.5 or abs(n.z) > SENKRECHT * n.Length:
                    return False
    except Exception:  # OCC: entartete Fläche
        return False
    return True


def _waagerecht(kante, z):
    if any(abs(v.Point.z - z) > NAH for v in kante.Vertexes):
        return False
    mitte = kante.valueAt((kante.FirstParameter + kante.LastParameter) / 2)
    return abs(mitte.z - z) <= NAH


def waende(form, namen):
    """[Wand] – die Flächen `namen` („Face3“ …) von `form` (Part.Shape), die senkrecht stehen und
    eine waagerechte Unterkante haben; andere zählen nicht. Je Fläche einmal gerechnet (_WAND):
    Der Assistent „Bearbeitung“ fragt je Vorschau über tausendmal nach denselben Flächen
    (P-2026-10-03-28, wie hoehenfeld.ebenen_oben)."""
    from . import vierachs_flaechen as vf

    anzahl = ft.anzahl(form)
    ergebnis = []
    for nummer in vf.nummern(namen):
        if nummer >= anzahl:
            continue
        wand = _wand(form, nummer)
        if wand is not None:
            ergebnis.append(wand)
            # Dieselbe Fläche noch einmal je höherer Stufe ihrer Unterkante – einmal gerechnet,
            # gemerkt bei der Wand (in `stuecke`, die Wand selbst ist unveränderlich).
            if _STUFEN not in wand.stuecke:
                wand.stuecke[_STUFEN] = _stufen(wand)
            ergebnis.extend(wand.stuecke[_STUFEN])
    return ergebnis


_STUFEN = "stufen"  # Schlüssel in Wand.stuecke (die anderen sind _schluessel von Kanten)


def _stufen(wand):
    """Die Wand einer Fläche mit gestufter Unterkante noch einmal je höherer Stufe: Steht vor einem
    Teil der Wand ein Absatz, liegt ihre Unterkante dort höher. Bis 0.367.2 zählte nur die tiefste
    Unterkante – der Teil der Wand über dem Absatz bekam weder Schruppen noch Schlichten, ohne
    Meldung (B-032, Sicherheitsprüfung vom 2026-11-13). Unterkante heißt: eine waagerechte Kante,
    über der die Fläche liegt und unter der nicht."""
    import FreeCAD

    flaeche = wand.flaeche
    bb = flaeche.BoundBox
    je_hoehe = {}
    for kante in flaeche.Edges:
        z = kante.Vertexes[0].Point.z if kante.Vertexes else None
        if z is None or z <= bb.ZMin + NAH or z >= bb.ZMax - NAH or not _waagerecht(kante, z):
            continue
        mitte = kante.valueAt((kante.FirstParameter + kante.LastParameter) / 2)
        darueber = flaeche.isInside(FreeCAD.Vector(mitte.x, mitte.y, mitte.z + 0.01), 1e-4, True)
        darunter = flaeche.isInside(FreeCAD.Vector(mitte.x, mitte.y, mitte.z - 0.01), 1e-4, True)
        if darueber and not darunter:
            je_hoehe.setdefault(round(float(z), 6), []).append(kante)
    return tuple(
        Wand(wand.name, wand.nummer, flaeche, z, float(bb.ZMax), tuple(kanten), {_STUFEN: ()})
        for z, kanten in sorted(je_hoehe.items())
    )


_WAND = {}  # (Nummer der Form, Nummer der Fläche) → Wand oder None
shape_caches.register(_WAND)
_WAND_HOECHSTENS = 20000


def _wand(form, nummer):
    """Die Wand der Fläche `nummer` – oder None, wenn sie keine ist."""
    flaeche = ft.flaeche(form, nummer)
    bb = flaeche.BoundBox
    try:
        schluessel = (shape_caches.number(form), nummer)
    except Exception:  # keine Form, die sich merken lässt: rechnen
        schluessel = None
    if schluessel is not None and schluessel in _WAND:
        return _WAND[schluessel]
    wand = None
    if ist_wand(flaeche) and bb.ZMax - bb.ZMin > NAH:
        kanten = tuple(k for k in flaeche.Edges if _waagerecht(k, bb.ZMin))
        if kanten:
            wand = Wand(
                f"Face{nummer + 1}", nummer, flaeche, float(bb.ZMin), float(bb.ZMax), kanten
            )
    if schluessel is not None:
        if len(_WAND) >= _WAND_HOECHSTENS:
            _WAND.clear()
        _WAND[schluessel] = wand
    return wand


def ohne_flaechen(form, waende_):
    """Die Namen der Flächen, gegen die die Hüllfläche nicht rechnet: die Wände selbst, die
    Flächen an ihren waagerechten Kanten (Boden, Oberseite) und die an einer senkrechten Kante,
    die dort eine Außenecke bilden – der Fräser fährt genau im Abstand seines Radius an der Wand
    entlang und berührt deren Kanten und Ecken; alles andere (Absätze, nicht gewählte Wände,
    die zur Bahn hin abknicken) hält ihn an. Ohne die Außenecken hielt das Raster den Schlichtzug
    gut 3 mm vor dem Ende einer Wand an, wo sie an eine nicht gewählte Außenfläche stößt (Manuels
    Ring: die Schlitzenden blieben mit dem Aufmaß stehen)."""
    import Part

    nummern = ft.nummern(form)
    ergebnis = set()
    for wand in waende_:
        ergebnis.add(wand.name)
        for kante in wand.flaeche.Edges:
            zs = [v.Point.z for v in kante.Vertexes]
            senkrecht = max(zs) - min(zs) > NAH
            for nachbar in form.ancestorsOfType(kante, Part.Face):
                i = nummern.get(nachbar.hashCode())
                if i is None or (senkrecht and not _aussenecke(wand.flaeche, nachbar, kante)):
                    continue
                ergebnis.add(f"Face{i + 1}")
    return sorted(ergebnis, key=lambda n: int(n[4:]))


def schutz(form, waende_, unerreicht=()):
    """[(x, y, False, z_oben)] – was die Hüllfläche nicht sieht, aber im Weg steht: ohne_flaechen
    nimmt ihr mit den gewählten Wänden auch deren Nachbarn, und zwar im ganzen Teil, nicht nur an der
    Ecke, um die es geht. An einer Tasche mit Absatz fuhr der Ø 12 so 5,9 mm in eine nicht gewählte
    Taschenwand (2026-12-26). Deshalb hier als Linien von oben: die Nachbarn, die selbst senkrecht
    stehen, die Konturen, an die der Fräser nicht herankommt (`unerreicht`; die Nut am Taschenrand,
    schmaler als er: 3 mm in die Wand über ihr) – und jede senkrechte Kante all dieser Wände als
    Punkt, so hoch wie sie ist: An den Enden einer Wand misst _abstand_ohne_enden nicht."""
    gewaehlt = {w.name for w in waende_}
    nachbarn = waende(form, [n for n in ohne_flaechen(form, waende_) if n not in gewaehlt])
    ergebnis = [(x, y, False, z) for k in unerreicht for x, y, z in k.wandkanten or ()]
    for wand in nachbarn:
        for kante in wand.kanten:
            ergebnis += [(x, y, False, z) for x, y, z in _stuecke_der(wand, kante)]
    ecken = {}
    for wand in (*waende_, *nachbarn):
        for kante in wand.flaeche.Edges:
            punkte = [v.Point for v in kante.Vertexes]
            unten, oben = min(p.z for p in punkte), max(p.z for p in punkte)
            if oben - unten <= NAH or any(
                math.hypot(p.x - punkte[0].x, p.y - punkte[0].y) > NAH for p in punkte
            ):
                continue
            ort = (round(float(punkte[0].x), 4), round(float(punkte[0].y), 4))
            ecken[ort] = max(ecken.get(ort, -math.inf), float(oben))
    ergebnis += [(np.array([x]), np.array([y]), False, z) for (x, y), z in ecken.items()]
    return ergebnis


def _aussenecke(wand, nachbar, kante):
    """Bilden `wand` und `nachbar` an der (senkrechten) `kante` eine Außenecke – geht der Nachbar
    von der Kante weg hinter die Wand, weg von ihrer freien Seite? Dann berührt der Fräser, der
    vor der Wand entlangfährt, ihn höchstens an der Kante. Gemessen in halber Höhe: die Normale
    der Wand dort (aus dem Material) gegen die Richtung, in der der Nachbar von der Kante weg
    liegt."""
    import Part

    if nachbar.isSame(wand):
        return False
    try:
        a, b = kante.ParameterRange
        mitte = kante.valueAt(0.5 * (a + b))
        u, v = wand.Surface.parameter(mitte)
        normale = wand.normalAt(u, v)
        un, vn = nachbar.Surface.parameter(mitte)
        u0, u1, v0, v1 = nachbar.ParameterRange
    except Exception:  # noqa: BLE001 – eine Fläche, die sich so nicht befragen lässt: nicht weg
        return False
    schritt_u, schritt_v = 1e-3 * max(u1 - u0, NAH), 1e-3 * max(v1 - v0, NAH)
    for du, dv in ((schritt_u, 0.0), (-schritt_u, 0.0), (0.0, schritt_v), (0.0, -schritt_v)):
        punkt = nachbar.valueAt(un + du, vn + dv)
        richtung = punkt - mitte
        richtung.z = 0.0
        if richtung.Length < NAH or not nachbar.isInside(punkt, 1e-4, True):
            continue
        if kante.distToShape(Part.Vertex(punkt))[0] < NAH:
            continue
        return richtung.dot(normale) < -NAH * richtung.Length
    return False


def boeden_vor(form, namen):
    """Die Namen der ebenen Flächen nach oben an den Unterkanten der Wände `namen` – der Boden
    vor einem Absatz, in einer Tasche; None, wenn eine Wand unten irgendwo an keinen solchen
    Boden stößt (an die Unterseite des Teils, eine Bohrung): Dort räumt kein Planfräsen und
    kein Räumen, was neben ihr steht (P-2026-10-02-17)."""
    import Part

    waende_ = waende(form, namen)
    if not waende_:
        return None
    ebenen = {e.name for e in hf.ebenen_oben(form)}
    nummern = ft.nummern(form)
    boeden = set()
    for wand in waende_:
        for kante in wand.kanten:
            unten = set()
            for nachbar in form.ancestorsOfType(kante, Part.Face):
                i = nummern.get(nachbar.hashCode())
                if i is not None and f"Face{i + 1}" in ebenen:
                    unten.add(f"Face{i + 1}")
            if not unten:
                return None
            boeden |= unten
    return boeden


def innenrundungen(form, namen):
    """[(Name, Radius)] der gezeichneten Rundungen innen unter den Wänden `namen`: ein Stück
    Zylinder mit senkrechter Achse (keine ganze Bohrung), zur Achse hin frei – die Ecke einer
    Tasche. Ein Fräser mit größerem Radius kommt nicht hinein (P-2026-10-02-19)."""
    import Part

    ergebnis = []
    for wand in waende(form, namen):
        flaeche = wand.flaeche
        zylinder = flaeche.Surface
        if not isinstance(zylinder, Part.Cylinder) or abs(abs(zylinder.Axis.z) - 1.0) > 1e-6:
            continue
        u0, u1, v0, v1 = flaeche.ParameterRange
        if u1 - u0 >= 2 * math.pi - 1e-6:
            continue  # eine ganze Bohrung
        u, v = (u0 + u1) / 2, (v0 + v1) / 2
        punkt, normale = flaeche.valueAt(u, v), flaeche.normalAt(u, v)
        zur_achse = zylinder.Center - punkt
        if normale.x * zur_achse.x + normale.y * zur_achse.y > 0:
            ergebnis.append((wand.name, float(zylinder.Radius)))
    return ergebnis


def _schluessel(kante):
    mitte = kante.valueAt((kante.FirstParameter + kante.LastParameter) / 2)
    return (round(mitte.x, 4), round(mitte.y, 4), round(mitte.z, 4), round(kante.Length, 4))


def _freie_seite(wand, kante):
    """((x, y), (nx, ny)): die Mitte der Unterkante und die Normale der Wand dort, vom Material
    weg (Face.normalAt beachtet die Orientierung im Körper, vierachs_rohteil.aussennormale)."""
    mitte = kante.valueAt((kante.FirstParameter + kante.LastParameter) / 2)
    try:
        u, v = wand.flaeche.Surface.parameter(mitte)
        n = wand.flaeche.normalAt(u, v)
    except Exception:  # OCC: keine Parameter – die Mitte der Fläche
        u0, u1, v0, v1 = wand.flaeche.ParameterRange
        n = wand.flaeche.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
    laenge = math.hypot(n.x, n.y) or 1.0
    return (float(mitte.x), float(mitte.y)), (float(n.x / laenge), float(n.y / laenge))


def _gleich_hoch(wand):
    """z der Oberkante, wenn die Wand überall gleich hoch ist: Ihr äußerer Rand besteht nur aus
    waagerechten Kanten unten (z_unten) und oben (alle auf einer Höhe) und senkrechten Kanten
    (Löcher in der Wand zählen nicht – eine Senkrechte verlässt sie trotzdem oben). None sonst."""
    try:
        rand = wand.flaeche.OuterWire
        oben = None
        for k in rand.Edges:
            zs = [v.Point.z for v in k.Vertexes]
            bb = k.BoundBox
            if bb.ZLength <= GLEICH:  # waagerecht
                z = zs[0]
                if abs(z - wand.z_unten) <= GLEICH:
                    continue
                if oben is not None and abs(z - oben) > GLEICH:
                    return None
                oben = z if oben is None else max(oben, z)
            elif bb.XLength > GLEICH or bb.YLength > GLEICH:
                return None  # schräg oder gebogen nach oben
        return float(oben) if oben is not None else None
    except Exception:  # noqa: BLE001 – im Zweifel schneiden
        return None


def _hoehen_zusammen(wand, punkte, linien):
    """Je Stelle, wo ihre Senkrechte die Wand verlässt – mit einem Schnitt für alle (an den Wänden
    der Beispiele bitgleich mit einem je Stelle, dreimal so schnell; P-2026-10-11-81). None, wenn
    OpenCascade nicht schneidet."""
    import Part

    try:
        ecken = wand.flaeche.section(Part.makeCompound(linien)).Vertexes
    except Exception:  # noqa: BLE001 – dann je Stelle
        return None
    xy = np.array([(q.x, q.y) for q in punkte], dtype=float)
    hoehen = [None] * len(punkte)
    for v in ecken:
        p = v.Point
        abstand = np.hypot(xy[:, 0] - p.x, xy[:, 1] - p.y)
        i = int(np.argmin(abstand))
        if abstand[i] <= NAH:
            hoehen[i] = p.z if hoehen[i] is None else max(hoehen[i], p.z)
    return [wand.z_oben if h is None else h for h in hoehen]


def _wandkanten(wand, kante):
    """[(x, y, z_oben)] – die Unterkante `kante` der Wand in Stücke gleicher Höhe geteilt: Eine
    Wand kann über ihrer Unterkante verschieden hoch sein (die Rückwand des Testteils: über der
    Insel 22, wo die Stufe aufsitzt 32 – eine Fläche). Die Höhe je Stelle: wo eine senkrechte
    Gerade durch die Stelle die Wand verlässt."""
    import FreeCAD
    import Part

    punkte = kante.discretize(Distance=WANDHOEHE_SCHRITT)
    if len(punkte) < 2:
        punkte = [kante.Vertexes[0].Point, kante.Vertexes[-1].Point]
    oben = _gleich_hoch(wand)
    if oben is not None:
        # Unten, oben und an den Seiten gerade Kanten: Jede Senkrechte verlässt die Wand an der
        # Oberkante – ohne einen Schnitt je Millimeter (P-2026-10-11-81).
        xs = np.array([q.x for q in punkte], dtype=float)
        ys = np.array([q.y for q in punkte], dtype=float)
        return [(xs, ys, oben)]
    linien = [
        Part.makeLine(
            FreeCAD.Vector(q.x, q.y, wand.z_unten - 1.0),
            FreeCAD.Vector(q.x, q.y, wand.z_oben + 1.0),
        )
        for q in punkte
    ]
    hoehen = _hoehen_zusammen(wand, punkte, linien)
    if hoehen is None:
        hoehen = []
        for linie in linien:
            try:
                ecken = wand.flaeche.section(linie).Vertexes
            except Exception:
                ecken = []
            hoehen.append(max((v.Point.z for v in ecken), default=wand.z_oben))
    stuecke = []
    anfang = 0
    for i in range(1, len(punkte) + 1):
        if i == len(punkte) or abs(hoehen[i] - hoehen[anfang]) > 0.01:
            bis = min(i + 1, len(punkte))  # das Stück bis zur ersten Stelle der nächsten Höhe
            xs = np.array([q.x for q in punkte[anfang:bis]], dtype=float)
            ys = np.array([q.y for q in punkte[anfang:bis]], dtype=float)
            if len(xs) >= 2:
                stuecke.append((xs, ys, float(hoehen[anfang])))
            anfang = i
    return stuecke


def _stuecke_der(wand, kante):
    """_wandkanten, einmal je Wand und Unterkante gerechnet (Wand.stuecke)."""
    schluessel = _schluessel(kante)
    if schluessel not in wand.stuecke:
        wand.stuecke[schluessel] = _wandkanten(wand, kante)
    return wand.stuecke[schluessel]


def konturen(form, namen):
    """[Kontur] – die Unterkanten der Wände `namen` zu Ketten verbunden: Wände mit derselben
    Unterkante, soweit ihre Unterkanten zusammenhängen (Part.sortEdges); die tiefsten zuletzt.
    ValueError, wenn keine der Flächen eine Wand ist."""
    import Part

    alle = waende(form, namen)
    if not alle:
        raise ValueError(tr("ko.fehler.keine_wand"))
    gruppen = []
    for wand in sorted(alle, key=lambda w: w.z_unten):
        if gruppen and abs(gruppen[-1][0].z_unten - wand.z_unten) <= NAH:
            gruppen[-1].append(wand)
        else:
            gruppen.append([wand])
    ergebnis = []
    for gruppe in gruppen:
        kanten, wand_der_kante = [], {}
        for wand in gruppe:
            for kante in wand.kanten:
                kanten.append(kante)
                wand_der_kante[_schluessel(kante)] = wand
        for kette in Part.sortEdges(kanten):
            schluessel = [_schluessel(k) for k in kette]
            beteiligt = [wand_der_kante[s] for s in schluessel if s in wand_der_kante]
            if not beteiligt:
                continue
            laengste = max(kette, key=lambda k: k.Length)
            wand = wand_der_kante.get(_schluessel(laengste), beteiligt[0])
            stelle, normale = _freie_seite(wand, laengste)
            draht = Part.Wire(kette)
            wandkanten = []
            for kante in kette:
                w_ = wand_der_kante.get(_schluessel(kante))
                if w_ is not None:
                    wandkanten += _stuecke_der(w_, kante)
            ergebnis.append(
                Kontur(
                    draht,
                    float(gruppe[0].z_unten),
                    max(w.z_oben for w in beteiligt),
                    draht.isClosed(),
                    stelle,
                    normale,
                    tuple(sorted({w.name for w in beteiligt}, key=lambda n: int(n[4:]))),
                    tuple(wandkanten),
                )
            )
    return sorted(ergebnis, key=lambda k: -k.z_unten)


# Für zugaenglich(): so viele Stellen je Schleife des Versatzes höchstens, und so viele Punkte am
# Rand der Stirn (bei ZUGANG_RAND × Radius) je Stelle.
ZUGANG_STELLEN = 32
ZUGANG_RICHTUNGEN = 8
ZUGANG_RAND = 0.9
ZUGANG_UEBER = 0.05  # mm über der Unterkante wird gefragt

_ZUGANG = {}  # (hashCode der Form, Wände, Radius) -> (Form, bool) – zugaenglich_gemerkt
shape_caches.register(_ZUGANG)


def zugaenglich(form, kontur, r, toleranz=hf.TOLERANZ, schritt=1.0):
    """Kommt ein Fräser mit Radius `r` irgendwo an die Kontur – steht seine Stirn an wenigstens
    einer Stelle des Versatzes um r (knapp über der Unterkante, Mitte und Rand) ganz im Freien?
    False, wenn er überall im Fertigteil stünde oder es keinen Versatz gibt. So an der Gravur
    (Schrift 0,3 tief, Striche 2 mm breit): Um die Innenformen von „A“, „0“ und „6“ gibt es einen
    Versatz, aber er liegt auf der Platte. Die Hüllfläche hielt ihn nicht an (ohne_flaechen nimmt
    ihr die Oberseite, weil sie an die Wände der Buchstaben grenzt), und die Kontur fräste mit dem
    Ø 12 0,3 mm neben den Buchstaben ins Fertigteil (Prüfen 944 Zellen blau, Alltagsteile Runde 2,
    2026-11-28)."""
    try:
        schleifen = _versaetze(kontur, r, toleranz, schritt)
    except Exception:  # noqa: BLE001 – OCC: kein Versatz
        return False
    if not schleifen:
        return False
    z = kontur.z_unten + ZUGANG_UEBER
    try:
        polygone = _schnitt_polygone(form, z)
    except Exception:  # noqa: BLE001 – OCC: kein Schnitt – dann wie bisher, zugänglich
        return True
    winkel = 2 * math.pi * np.arange(ZUGANG_RICHTUNGEN) / ZUGANG_RICHTUNGEN
    dx = np.concatenate([[0.0], ZUGANG_RAND * r * np.cos(winkel)])
    dy = np.concatenate([[0.0], ZUGANG_RAND * r * np.sin(winkel)])
    for _segmente, proben in schleifen:
        n = len(proben.x)
        stellen = np.arange(0, n, max(1, int(math.ceil(n / ZUGANG_STELLEN))))
        qx = (proben.x[stellen][:, None] + dx[None, :]).ravel()
        qy = (proben.y[stellen][:, None] + dy[None, :]).ravel()
        drin = _im_material(polygone, qx, qy).reshape(len(stellen), len(dx))
        if (~drin.any(axis=1)).any():
            return True
    return False


_SCHNITT = {}  # (hashCode der Form, z) -> (Form, [(x, y)]) – _schnitt_polygone
shape_caches.register(_SCHNITT)


def _schnitt_polygone(form, z):
    """Der Schnitt der Form in der Höhe z als Vielecke [(x, y)] (Kanten in Stücken von 0,2 mm,
    bei langen Drähten höchstens 2000) – gemerkt je Form und Höhe. Statt isInside je Punkt: an der Gravur 288 Punkte je
    Kontur, mit isInside 0,45 s, so ein Schnitt und numpy."""
    import FreeCAD

    kennung = (form.hashCode(), round(float(z), 6))
    gemerkt = _SCHNITT.get(kennung)
    if gemerkt is not None and gemerkt[0].isSame(form):
        return gemerkt[1]
    polygone = []
    for draht in form.slice(FreeCAD.Vector(0, 0, 1), float(z)):
        # Höchstens 2000 Punkte je Draht: der Speicher (Punkte × Kanten) bleibt klein.
        punkte = draht.discretize(Distance=max(0.2, float(draht.Length) / 2000.0))
        if len(punkte) >= 3:
            polygone.append((np.array([p.x for p in punkte]), np.array([p.y for p in punkte])))
    if len(_SCHNITT) > 32:
        _SCHNITT.clear()
    _SCHNITT[kennung] = (form, polygone)
    return polygone


def _im_material(polygone, qx, qy):
    """Je Punkt (qx, qy): liegt er im Schnitt (gerade-ungerade über alle Vielecke)?"""
    drin = np.zeros(len(qx), dtype=bool)
    for px, py in polygone:
        x0, y0 = px, py
        x1, y1 = np.roll(px, -1), np.roll(py, -1)
        kreuzt = (y0[None, :] > qy[:, None]) != (y1[None, :] > qy[:, None])
        with np.errstate(divide="ignore", invalid="ignore"):
            xs = x0[None, :] + (qy[:, None] - y0[None, :]) * (x1 - x0)[None, :] / (y1 - y0)[None, :]
        drin ^= (kreuzt & (qx[:, None] < xs)).sum(axis=1) % 2 == 1
    return drin


def unzugaengliche_waende(form, namen, r, toleranz=hf.TOLERANZ):
    """Die Wände unter `namen`, deren Kontur ein Fräser mit Radius `r` nirgends erreicht
    (zugaenglich) – gemerkt je Form, Wänden und Radius; leer ohne Wände."""
    try:
        kennung = (form.hashCode(), tuple(namen), round(float(r), 6))
    except Exception:  # noqa: BLE001 – keine Form, die sich merken lässt
        kennung = None
    gemerkt = _ZUGANG.get(kennung) if kennung is not None else None
    if gemerkt is not None and gemerkt[0].isSame(form):
        return gemerkt[1]
    try:
        alle = konturen(form, list(namen))
    except (ValueError, RuntimeError):
        alle = []
    ergebnis = frozenset(n for k in alle if not zugaenglich(form, k, r, toleranz) for n in k.waende)
    if kennung is not None:
        if len(_ZUGANG) > 64:
            _ZUGANG.clear()
        _ZUGANG[kennung] = (form, ergebnis)
    return ergebnis


# --- Segmente und Proben ----------------------------------------------------------------------


@dataclass(frozen=True)
class _Strecke:
    von: tuple
    nach: tuple

    @property
    def laenge(self):
        return math.hypot(self.nach[0] - self.von[0], self.nach[1] - self.von[1])

    @property
    def bogen(self):
        return None

    def umgekehrt(self):
        return _Strecke(self.nach, self.von)

    def bei(self, t):
        return (
            self.von[0] + (self.nach[0] - self.von[0]) * t,
            self.von[1] + (self.nach[1] - self.von[1]) * t,
        )


@dataclass(frozen=True)
class _Bogen:
    von: tuple
    nach: tuple
    mitte: tuple
    uhr: bool  # im Uhrzeigersinn (G2)

    @property
    def radius(self):
        return math.hypot(self.von[0] - self.mitte[0], self.von[1] - self.mitte[1])

    @property
    def winkel(self):
        a0 = math.atan2(self.von[1] - self.mitte[1], self.von[0] - self.mitte[0])
        a1 = math.atan2(self.nach[1] - self.mitte[1], self.nach[0] - self.mitte[0])
        grad = ((a0 - a1) if self.uhr else (a1 - a0)) % (2 * math.pi)
        if grad < 1e-12 and not _nah(self.von, self.nach):
            grad = 2 * math.pi
        return grad

    @property
    def laenge(self):
        return self.radius * self.winkel

    @property
    def bogen(self):
        return (self.mitte[0], self.mitte[1], self.uhr)

    def umgekehrt(self):
        return _Bogen(self.nach, self.von, self.mitte, not self.uhr)

    def bei(self, t):
        a0 = math.atan2(self.von[1] - self.mitte[1], self.von[0] - self.mitte[0])
        a = a0 - t * self.winkel if self.uhr else a0 + t * self.winkel
        r = self.radius
        return (self.mitte[0] + r * math.cos(a), self.mitte[1] + r * math.sin(a))


def _nah(p, q):
    return abs(p[0] - q[0]) <= NAH and abs(p[1] - q[1]) <= NAH


def _geteilt(bogen):
    """Ein Bogen über mehr als einen Halbkreis in zwei – so hat jeder Satz G2/G3 einen klaren
    Weg."""
    if bogen.winkel <= math.pi + 1e-9:
        return [bogen]
    halb = bogen.bei(0.5)
    return [
        _Bogen(bogen.von, halb, bogen.mitte, bogen.uhr),
        _Bogen(halb, bogen.nach, bogen.mitte, bogen.uhr),
    ]


def _segmente(draht, toleranz):
    """Die Kanten des Drahts in seiner Reihenfolge als Strecken und Bögen – andere Kurven als
    Linienzug (discretize). Die Richtung jeder Kante folgt aus dem Anschluss an die Nachbarn."""
    import Part

    kanten = draht.OrderedEdges
    ergebnis = []
    ende = None
    for nummer, kante in enumerate(kanten):
        ecken = [(float(v.Point.x), float(v.Point.y)) for v in kante.Vertexes]
        a, b = ecken[0], ecken[-1]
        umgekehrt = False
        if len(ecken) > 1:
            if ende is None:
                if len(kanten) > 1:
                    naechste = [(v.Point.x, v.Point.y) for v in kanten[nummer + 1].Vertexes]
                    if any(_nah(a, e) for e in naechste) and not any(_nah(b, e) for e in naechste):
                        umgekehrt = True
            elif _nah(ende, b) and not _nah(ende, a):
                umgekehrt = True
        if umgekehrt:
            a, b = b, a
        kurve = kante.Curve
        f, g = kante.FirstParameter, kante.LastParameter
        if isinstance(kurve, (Part.Line, Part.LineSegment)):
            if not _nah(a, b):
                ergebnis.append(_Strecke(a, b))
        elif isinstance(kurve, Part.Circle):
            mitte = (float(kurve.Center.x), float(kurve.Center.y))
            halb = kante.valueAt((f + g) / 2)
            halb = (float(halb.x), float(halb.y))
            if _nah(a, b):  # der ganze Kreis: zwei Hälften
                viertel = kante.valueAt(f + (g - f) / 4)
                uhr = bn.im_uhrzeigersinn(a, halb, (viertel.x, viertel.y))
                ergebnis.extend((_Bogen(a, halb, mitte, uhr), _Bogen(halb, a, mitte, uhr)))
            else:
                ergebnis.extend(_geteilt(_Bogen(a, b, mitte, bn.im_uhrzeigersinn(a, b, halb))))
        else:
            punkte = [(float(p.x), float(p.y)) for p in kante.discretize(Deflection=toleranz)]
            if umgekehrt:
                punkte.reverse()
            ergebnis.extend(
                _Strecke(p, q) for p, q in zip(punkte, punkte[1:], strict=False) if not _nah(p, q)
            )
        ende = b
    return ergebnis


@dataclass
class _Proben:
    """Die Bahn abgetastet: Stellen höchstens `schritt` auseinander, je Stelle ihr Segment."""

    x: np.ndarray
    y: np.ndarray
    segment: np.ndarray  # (N,) Nummer des Segments
    a: np.ndarray  # (N,) Weg bis zur Stelle


def _abtasten(segmente, schritt, geschlossen):
    xs, ys, nummern = [], [], []
    for nummer, s in enumerate(segmente):
        anzahl = max(1, int(math.ceil(s.laenge / schritt - 1e-9)))
        for i in range(anzahl):
            p = s.bei(i / anzahl)
            xs.append(p[0])
            ys.append(p[1])
            nummern.append(nummer)
    if not geschlossen and segmente:
        p = segmente[-1].nach
        xs.append(p[0])
        ys.append(p[1])
        nummern.append(len(segmente) - 1)
    x, y = np.array(xs, dtype=float), np.array(ys, dtype=float)
    a = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
    return _Proben(x, y, np.array(nummern, dtype=int), a)


def _einzelne_strecke(draht):
    import Part

    if len(draht.Edges) != 1:
        return None
    kante = draht.Edges[0]
    if not isinstance(kante.Curve, (Part.Line, Part.LineSegment)) or len(kante.Vertexes) < 2:
        return None
    a, b = kante.Vertexes[0].Point, kante.Vertexes[-1].Point
    return _Strecke((float(a.x), float(a.y)), (float(b.x), float(b.y)))


def _parallel(strecke, d):
    tx, ty = strecke.nach[0] - strecke.von[0], strecke.nach[1] - strecke.von[1]
    laenge = math.hypot(tx, ty) or 1.0
    nx, ny = -ty / laenge * d, tx / laenge * d
    return _Strecke(
        (strecke.von[0] + nx, strecke.von[1] + ny), (strecke.nach[0] + nx, strecke.nach[1] + ny)
    )


def _versaetze(kontur, d, toleranz, schritt, material_rechts=True):
    """[(Segmente, Proben)] – alle Schleifen des Versatzes um `d` auf der freien Seite, die nahe
    der Kontur (_versatz) zuerst. Verengt sich die freie Seite (am C-Ring der Schlitz, schmaler
    als der Fräser), zerfällt der Versatz: Außen um den Ring eine Schleife, in der Bohrung eine
    zweite – bis P-2026-10-16-15 fiel die zweite still weg, und die Bohrung blieb voll."""
    schleifen, erste = _versatz_frei(kontur, d, toleranz, schritt)
    if erste is None:
        return []
    ergebnis = [_erste_in_fahrtrichtung(kontur, d, schleifen[erste], schritt, material_rechts)]
    if not kontur.geschlossen:
        return ergebnis
    for segmente, proben in schleifen:
        if _abstand_zum_ziel(kontur, d, proben).min() <= max(schritt, 0.01 * d):
            continue  # die erste
        weg = _kette_abstand(kontur, proben)
        if weg is None or abs(weg - d) > max(2 * schritt, 0.02 * d):
            continue  # keine Bahn im Abstand d von der Kontur
        ergebnis.append(
            _in_fahrtrichtung(
                segmente, proben, 0, _normale_bei(kontur, proben, 0), schritt, True,
                material_rechts,
            )
        )  # fmt: skip
    return ergebnis


def _schleife_zu(zug, schrupp, weitere):
    """Die Schruppbahnen (eine Schleife, _versaetze) zum Schlichtzug `zug` – die mit dem
    nächsten Schwerpunkt; [] ohne."""
    _d, _s, p = zug
    mitte = (float(p.x.mean()), float(p.y.mean()))
    kandidaten = [schleife for schleife in (schrupp, *weitere) if schleife]
    if not kandidaten:
        return []
    return min(
        kandidaten,
        key=lambda schleife: math.hypot(
            float(schleife[0][2].x.mean()) - mitte[0], float(schleife[0][2].y.mean()) - mitte[1]
        ),
    )


def _zuordnen(weitere, d, schleifen):
    """Hängt die Schleifen des Versatzes `d` an die weiteren Schleifen davor (je die mit dem
    nächsten Schwerpunkt, höchstens gut zwei Schritte des Versatzes entfernt) – oder beginnt eine
    neue."""
    for segmente, proben in schleifen:
        mitte = (float(proben.x.mean()), float(proben.y.mean()))
        beste, abstand = None, math.inf
        for schleife in weitere:
            _d, _s, p = schleife[-1]
            a = math.hypot(float(p.x.mean()) - mitte[0], float(p.y.mean()) - mitte[1])
            if a < abstand and schleife[-1][0] < d:
                beste, abstand = schleife, a
        if beste is not None and abstand <= 2.0 * (d - beste[-1][0]) + 1.0:
            beste.append((d, segmente, proben))
        else:
            weitere.append([(d, segmente, proben)])


def _kette_abstand(kontur, proben):
    """Der kleinste Abstand der Proben zur Kontur (ihre Unterkanten) – None ohne Kanten."""
    import FreeCAD
    import Part

    try:
        punkte = [FreeCAD.Vector(float(x), float(y), kontur.z_unten) for x, y in zip(
            proben.x[:: max(1, len(proben.x) // 24)], proben.y[:: max(1, len(proben.y) // 24)],
            strict=True,
        )]  # fmt: skip
        return min(kontur.draht.distToShape(Part.Vertex(p))[0] for p in punkte)
    except Exception:  # OCC
        return None


def _normale_bei(kontur, proben, i):
    """Die Richtung von der Kontur zur Probe `i` (waagerecht) – die freie Seite dort."""
    import FreeCAD
    import Part

    p = FreeCAD.Vector(float(proben.x[i]), float(proben.y[i]), kontur.z_unten)
    _d, paare, _info = kontur.draht.distToShape(Part.Vertex(p))
    naechster = paare[0][0]
    return _einheit(p.x - naechster.x, p.y - naechster.y)


def _versatz_draehte(draht, wert, offen):
    """Die Drähte des Versatzes von `draht` (in z = 0) um `wert` (positiv: nach außen) – wie
    Part.Wire.makeOffset2D, das auch seine Ausnahmen wirft. Ein Vollkreis aus einer Kante wird
    gerechnet statt versetzt: OpenCascade stürzt beim Versatz kleiner Vollkreise nach innen ab
    (SIGSEGV in BRepOffsetAPI_MakeOffset, Wochen-Build 27.1 vom 11.11.: Radius 0,5 und 1,0 mit
    jedem Versatz nach innen, auch 0,5 − 0,2; ab Radius 1,5 eine saubere Ausnahme) – eine Tasche
    mit einem runden Stift Ø 1 riss FreeCAD beim Räumen mit (gefunden am 2026-11-13)."""
    import Part

    kanten = draht.Edges
    if len(kanten) == 1 and draht.isClosed() and isinstance(kanten[0].Curve, Part.Circle):
        kreis = kanten[0].Curve
        radius = kreis.Radius + wert
        if radius <= 1e-6:
            return []  # nach innen verschwunden
        return [Part.Wire([Part.makeCircle(radius, kreis.Center, kreis.Axis)])]
    return draht.makeOffset2D(wert, 0, False, offen, False).Wires


def _versatz(kontur, d, toleranz, schritt, material_rechts=True):
    """(Segmente, Proben) des Versatzes um `d` auf der freien Seite der Kontur, in Fahrtrichtung
    (Material rechts, `material_rechts` False: links); None, wenn es ihn nicht gibt (zu groß für
    die Tasche)."""
    schleifen, erste = _versatz_frei(kontur, d, toleranz, schritt)
    if erste is None:
        return None
    return _erste_in_fahrtrichtung(kontur, d, schleifen[erste], schritt, material_rechts)


def _ziel(kontur, d):
    """The point at distance `d` from the remembered spot of the contour, on its free side."""
    return (kontur.stelle[0] + kontur.normale[0] * d, kontur.stelle[1] + kontur.normale[1] * d)


def _abstand_zum_ziel(kontur, d, proben):
    """Distance of every sample to _ziel()."""
    ziel = _ziel(kontur, d)
    return np.hypot(proben.x - ziel[0], proben.y - ziel[1])


def _erste_in_fahrtrichtung(kontur, d, schleife, schritt, material_rechts):
    """The loop next to _ziel(), turned into the direction of travel."""
    segmente, proben = schleife
    nahe = int(_abstand_zum_ziel(kontur, d, proben).argmin())
    return _in_fahrtrichtung(
        segmente, proben, nahe, kontur.normale, schritt, kontur.geschlossen, material_rechts
    )


def _versatz_frei(kontur, d, toleranz, schritt):
    """([(segments, samples)], index): all loops of the offset by `d` on the free side, and which
    of them runs past _ziel() – ([], None) when there is none.

    Both sides are offset, and the loop closest to the target wins, measured to the segments and
    not to the samples. The first one within the sampling step used to win, and outside is tried
    first: with a small `d` (the tip of a chamfer mill, Ø 0.5 or less) the wrong side lies only
    2 · d away. In pockets and bores the axis then ran inside the material, the chamfer came out
    up to 0.5 mm too wide per side (2026-12-26)."""
    import FreeCAD

    ziel = _ziel(kontur, d)
    draht = kontur.draht.copy()
    draht.translate(FreeCAD.Vector(0, 0, -kontur.z_unten))  # makeOffset2D will z = 0
    einzeln = _einzelne_strecke(draht)  # eine Gerade allein spannt keine Ebene auf
    beste = None  # (distance, loops of that side, index)
    for vorzeichen in (1.0, -1.0):
        if einzeln is not None:
            teile = [[_parallel(einzeln, vorzeichen * d)]]
        else:
            try:
                draehte = _versatz_draehte(draht, vorzeichen * d, not kontur.geschlossen)
            except Exception:  # OCC: „offset result has no wires“
                continue
            teile = [segmente for segmente in (_segmente(t, toleranz) for t in draehte) if segmente]
        schleifen = [(s, _abtasten(s, schritt, kontur.geschlossen)) for s in teile]
        for i, (segmente, proben) in enumerate(schleifen):
            if _abstand_zum_ziel(kontur, d, proben).min() > max(schritt, 0.01 * d):
                continue
            abstand = _abstand_segmente(ziel, segmente)
            if abstand > d + 2 * toleranz:
                continue  # only the wrong side exists: the pocket is too small
            if beste is None or abstand < beste[0] - 1e-6:
                beste = (abstand, schleifen, i)
    return ([], None) if beste is None else (beste[1], beste[2])


def _abstand_segmente(p, segmente):
    """The exact distance from the point `p` to lines and arcs."""
    kleinster = math.inf
    for s in segmente:
        kandidaten = [s.von, s.nach]
        if s.bogen is None:
            dx, dy = s.nach[0] - s.von[0], s.nach[1] - s.von[1]
            t = ((p[0] - s.von[0]) * dx + (p[1] - s.von[1]) * dy) / max(dx * dx + dy * dy, 1e-18)
            if 0.0 < t < 1.0:
                kandidaten.append(s.bei(t))
        else:
            von = math.atan2(s.von[1] - s.mitte[1], s.von[0] - s.mitte[0])
            hin = math.atan2(p[1] - s.mitte[1], p[0] - s.mitte[0])
            t = ((von - hin) if s.uhr else (hin - von)) % (2 * math.pi) / max(s.winkel, 1e-12)
            if t < 1.0:
                kandidaten.append(s.bei(t))
        kleinster = min(kleinster, *(math.hypot(p[0] - q[0], p[1] - q[1]) for q in kandidaten))
    return kleinster


def _in_fahrtrichtung(segmente, proben, nahe, normale, schritt, geschlossen, material_rechts=True):
    """Gleichlauf (M3): das Material rechts, die freie Seite (die Normale) links – mit
    `material_rechts` False andersherum (M4). Liegt sie an der Stelle `nahe` auf der falschen
    Seite der Fahrtrichtung, dreht sich die Bahn um."""
    n = len(proben.x)
    j = (nahe + 1) % n if geschlossen else min(nahe + 1, n - 1)
    i = nahe if j != nahe else nahe - 1
    tx, ty = proben.x[j] - proben.x[i], proben.y[j] - proben.y[i]
    if (-ty * normale[0] + tx * normale[1] < 0) == bool(material_rechts):
        segmente = [s.umgekehrt() for s in reversed(segmente)]
        proben = _abtasten(segmente, schritt, geschlossen)
    return segmente, proben


def _startstelle(segmente, proben):
    """Die Stelle, an der eine geschlossene Bahn beginnt: die Mitte der längsten Geraden – dort
    ist Platz zum Ein- und Ausfahren."""
    strecken = [(s.laenge, i) for i, s in enumerate(segmente) if isinstance(s, _Strecke)]
    if not strecken:
        return 0
    _laenge, nummer = max(strecken)
    mitte = segmente[nummer].bei(0.5)
    stellen = np.flatnonzero(proben.segment == nummer)
    if not len(stellen):
        return 0
    abstand = np.hypot(proben.x[stellen] - mitte[0], proben.y[stellen] - mitte[1])
    return int(stellen[abstand.argmin()])


def _kette(kontur, toleranz, schritt):
    """(x, y) der Unterkanten der Kontur, höchstens `schritt` auseinander – für das Band der
    Hüllfläche."""
    import FreeCAD

    draht = kontur.draht.copy()
    draht.translate(FreeCAD.Vector(0, 0, -kontur.z_unten))
    proben = _abtasten(_segmente(draht, toleranz), schritt, kontur.geschlossen)
    return proben.x, proben.y


def _im_rohteil(x, y, rohteil, r):
    """Trifft die Stirn (Radius r) an (x, y) das Rohteil (von oben ein Rechteck)?"""
    x_von, x_bis, y_von, y_bis = rohteil
    dx = np.maximum(np.maximum(x_von - x, x - x_bis), 0.0)
    dy = np.maximum(np.maximum(y_von - y, y - y_bis), 0.0)
    return np.hypot(dx, dy) < r - GLEICH


# --- Hüllfläche im Raster ---------------------------------------------------------------------


class _Huelle:
    """Die Hüllfläche (hoehenfeld.je_zeile) im Raster über einem Rechteck – abgefragt an jeder
    Stelle der Bahn mit dem höchsten der vier Nachbarn, so bleibt die Seite der Sicherheit.

    Zwei Netze: Nahe an der Wand (im `band` um die Kette) zählt `netz_nah` – das Teil ohne die
    Wände und ohne die Flächen an ihren waagerechten Kanten, denn der Fräser fährt genau im
    Abstand seines Radius an der Wand entlang und berührt deren Kanten; weiter weg zählt
    `netz_fern` – nur ohne die Wände –, damit die Oberseite hinter einer Wand und der Boden
    vor ihr die Bahn dort anhalten, wo sie hingehören."""

    def __init__(
        self,
        netz_nah,
        netz_fern,
        geformt,
        zugabe,
        x0,
        x1,
        y0,
        y1,
        schritt,
        kette=None,
        band=0.0,
        waende=(),
        schutz=(),
    ):
        self.schritt = schritt
        self.zugabe = zugabe
        self.waende = list(waende)  # [(x, y, geschlossen, z_oben)] der Unterkanten der Konturen
        self._strecken = None  # ihre _Strecken, sobald jemand nach dem Abstand fragt
        # Ebenso, was außer ihnen im Weg steht und im Netz fehlt (schutz()): Dort darf der Fräser
        # nicht hinein, aber „neben der Wand geräumt“ misst sich nur an den Konturen.
        self.schutz = list(schutz)
        self.x0 = x0 - schritt
        self.y0 = y0 - schritt
        self.nx = max(2, int(math.ceil((x1 - self.x0) / schritt)) + 2)
        self.ny = max(2, int(math.ceil((y1 - self.y0) / schritt)) + 2)
        self.ys = self.y0 + schritt * np.arange(self.ny)
        self.roh = self._raster(netz_nah, geformt)
        if netz_fern is not None and netz_fern is not netz_nah and kette is not None:
            nah = self._nahe(kette, band)
            self.roh = np.where(nah, self.roh, self._raster(netz_fern, geformt))

    def _raster(self, netz, geformt):
        if not len(netz.dreiecke):
            return np.full((self.nx, self.ny), hf.KEIN_TREFFER)
        return hf.je_zeile(netz, geformt, self.ys, self.x0, self.schritt, self.nx, True)

    def _nahe(self, kette, band):
        """(nx, ny): liegt der Knoten höchstens `band` von der Kette (x, y der Unterkanten)?"""
        kx, ky = kette
        xs = self.x0 + self.schritt * np.arange(self.nx)
        nah = np.zeros((self.nx, self.ny), dtype=bool)
        if not len(kx):
            return nah
        dx2 = (xs[:, None] - kx[None, :]) ** 2
        for j, y in enumerate(self.ys):
            d2 = dx2 + ((y - ky) ** 2)[None, :]
            nah[:, j] = d2.min(axis=1) <= band * band
        return nah

    def roh_bei(self, x, y):
        fx = (np.asarray(x, dtype=float) - self.x0) / self.schritt
        fy = (np.asarray(y, dtype=float) - self.y0) / self.schritt
        i0 = np.clip(np.floor(fx).astype(int), 0, self.nx - 1)
        j0 = np.clip(np.floor(fy).astype(int), 0, self.ny - 1)
        i1 = np.minimum(i0 + 1, self.nx - 1)
        j1 = np.minimum(j0 + 1, self.ny - 1)
        return np.maximum(
            np.maximum(self.roh[i0, j0], self.roh[i1, j0]),
            np.maximum(self.roh[i0, j1], self.roh[i1, j1]),
        )

    def erlaubt(self, x, y, lage, ziel):
        """Darf die Spitze auf der Lage dorthin? Ja, wo die Hüllfläche nicht höher liegt – und
        wo nichts höher steht als das Ziel (die Unterkante der Wand)."""
        roh = self.roh_bei(x, y)
        return (roh + self.zugabe <= lage + GLEICH) | (roh <= ziel + GLEICH)

    def zu_nah(self, x, y, lage, mindest, mindest_gerade=None, wovon=None):
        """Je Stelle: liegt sie näher als `mindest` an einer Wand der Konturen, die über die Lage
        hinaufreicht – quer zu ihr oder an einer ihrer inneren Ecken (_abstand_ohne_enden)? Mit
        `mindest_gerade` gilt für die geraden Strecken der Wand dieser (größere) Abstand: Dort
        hat die Kette keinen Sehnenpfeil, das Spiel dafür wäre ein Schnitt ins Teil. `wovon`: nur
        diese Wände (self.waende oder self.schutz), sonst beide.
        Gerechnet nur nahe der Wand (ihr Umriss plus `mindest`) und in Stücken – eine lange
        Kontur gäbe sonst eine Matrix aus Stellen mal Ecken."""
        x = np.asarray(x, dtype=float)
        y = np.asarray(y, dtype=float)
        nah = np.zeros(len(x), dtype=bool)
        for kx, ky, geschlossen, z_oben in self.waende + self.schutz if wovon is None else wovon:
            if z_oben <= lage + GLEICH or not len(kx):
                continue
            kx = np.asarray(kx, dtype=float)
            ky = np.asarray(ky, dtype=float)
            weit = mindest if mindest_gerade is None else max(mindest, mindest_gerade)
            if len(kx) == 1:  # eine Ecke (_wandecken): ein Punkt, ohne den Pfeil einer Sehne
                nah |= np.hypot(x - kx[0], y - ky[0]) < weit
                continue
            dort = np.flatnonzero(
                ~nah
                & (x > kx.min() - weit)
                & (x < kx.max() + weit)
                & (y > ky.min() - weit)
                & (y < ky.max() + weit)
            )
            stueck = max(1, ABSTAND_STUECK // len(kx))
            for von in range(0, len(dort), stueck):
                i = dort[von : von + stueck]
                nah[i] |= _abstand_ohne_enden(x[i], y[i], kx, ky, geschlossen) < mindest
                if mindest_gerade is not None:
                    nah[i] |= (
                        _abstand_ohne_enden(x[i], y[i], kx, ky, geschlossen, True) < mindest_gerade
                    )
        return nah

    def abstand_zur_wand(self, x, y, lage):
        """So weit (mm) ist jede Stelle von der nächsten Wand der Konturen entfernt, die über
        die Lage hinaufreicht – unendlich, wo keine ist. Die Hüllfläche blendet diese Wände
        nahe der Bahn aus (der Fräser fährt im Abstand seines Radius an ihnen entlang); das
        Ein- und Ausfahren muss sie trotzdem meiden."""
        if self._strecken is None:
            self._strecken = _Strecken([wand for wand in self.waende if len(wand[0]) > 1])
        return self._strecken.abstand(x, y, ueber=lage + GLEICH)


def nur_wo_der_grosse_nicht_hinkam(r_gross, r_klein, toleranz, schritt):
    """Für Konturwerte.nur_wo – das Restmaterial (W-006 4.1 Punkt 5): je Stelle der Bahn des
    kleinen Fräsers (Radius r_klein), ob sein Kreis dort aus jedem Kreis des großen herausragt
    (Radius r_gross, seine Bahn im Abstand r_gross an denselben Wänden): Abstand zu dessen Bahn
    größer als r_gross − r_klein. Dort ließ der große Material stehen – in Ecken innen, in
    Nuten, schmaler als er. Um r_klein längs der Bahn verlängert, damit der kleine sauber
    anschließt. Gibt es die Bahn des großen nicht (zu groß für die Tasche), überall."""
    bahnen = {}
    grenze = r_gross - r_klein + REST_SPIEL
    weiter = max(1, int(math.ceil(r_klein / schritt)))

    def nur_wo(k, x, y):
        if id(k) not in bahnen:
            gross = _versatz(k, r_gross, toleranz, schritt)
            if gross is not None:
                gross = _Strecken([(gross[1].x, gross[1].y, k.geschlossen, 0.0)])
            bahnen[id(k)] = gross
        bahn = bahnen[id(k)]
        if bahn is None:
            return np.ones(len(x), dtype=bool)
        maske = bahn.abstand(x, y) > grenze
        breiter = maske.copy()
        for schieben in range(1, weiter + 1):
            if k.geschlossen:
                breiter |= np.roll(maske, schieben) | np.roll(maske, -schieben)
            else:
                breiter[schieben:] |= maske[:-schieben]
                breiter[:-schieben] |= maske[schieben:]
        return breiter

    return nur_wo


class _Strecken:
    """Die Strecken von Linienzügen [(x, y, geschlossen, z_oben)] für die Frage nach dem Abstand.
    Je STRECKEN_JE_STUECK hintereinander sind ein Stück mit seinem Kasten: Gerechnet wird erst mit
    dem nächsten Stück, dann mit denen, deren Kasten nicht weiter weg ist – die Zahlen je Strecke
    sind dieselben wie bei allen, also auch das Kleinste. Eine Frage kostet so nicht mehr Punkte
    mal alle Ecken aller Wände (Kontur an einer Platte 300 × 200: 70 024 Fragen, 7 von 13 s)."""

    def __init__(self, zuege):
        stuecke, oben = [], []
        for kx, ky, geschlossen, z_oben in zuege:
            ax, ay = np.asarray(kx, dtype=float), np.asarray(ky, dtype=float)
            bx, by = np.roll(ax, -1), np.roll(ay, -1)
            if not geschlossen:
                ax, ay, bx, by = ax[:-1], ay[:-1], bx[:-1], by[:-1]
            if not len(ax):
                continue
            felder = np.stack([ax, ay, bx, by])
            # Das letzte Stück mit seiner letzten Strecke füllen.
            fehlt = -len(ax) % STRECKEN_JE_STUECK
            felder = np.concatenate([felder, np.repeat(felder[:, -1:], fehlt, axis=1)], axis=1)
            stuecke.append(felder.reshape(4, -1, STRECKEN_JE_STUECK))
            oben.append(np.full(stuecke[-1].shape[1], float(z_oben)))
        alle = np.concatenate(stuecke, axis=1) if stuecke else np.empty((4, 0, STRECKEN_JE_STUECK))
        ax, ay, bx, by = alle
        dx, dy = bx - ax, by - ay
        laenge2 = dx * dx + dy * dy
        self.strecken = np.stack([ax, ay, dx, dy, np.where(laenge2 > 0, laenge2, 1.0)])
        self.unten_x, self.oben_x = np.minimum(ax, bx).min(axis=1), np.maximum(ax, bx).max(axis=1)
        self.unten_y, self.oben_y = np.minimum(ay, by).min(axis=1), np.maximum(ay, by).max(axis=1)
        self.z_oben = np.concatenate(oben) if oben else np.empty(0)

    def _mit(self, qx, qy, stuecke):
        """Je Punkt der kleinste Abstand zu den Strecken der `stuecke`."""
        ax, ay, dx, dy, laenge2 = self.strecken[:, stuecke].reshape(5, -1)
        qx, qy = qx[:, None], qy[:, None]
        t = ((qx - ax) * dx + (qy - ay) * dy) / laenge2
        t = np.minimum(np.maximum(t, 0.0), 1.0)
        return np.hypot(qx - (ax + t * dx), qy - (ay + t * dy)).min(axis=1)

    def abstand(self, qx, qy, ueber=None):
        """Der Abstand jedes Punkts (qx, qy) zum nächsten Linienzug – mit `ueber` nur zu denen, die
        höher hinaufreichen; unendlich, wo es keinen gibt."""
        qx, qy = np.asarray(qx, dtype=float), np.asarray(qy, dtype=float)
        ergebnis = np.full(len(qx), np.inf)
        gelten = np.arange(len(self.z_oben))
        if ueber is not None:
            gelten = np.flatnonzero(self.z_oben > ueber)
        if not len(gelten) or not len(qx):
            return ergebnis
        x0, x1 = self.unten_x[gelten], self.oben_x[gelten]
        y0, y1 = self.unten_y[gelten], self.oben_y[gelten]
        for von in range(0, len(qx), PUNKTE_JE_FRAGE):
            x, y = qx[von : von + PUNKTE_JE_FRAGE], qy[von : von + PUNKTE_JE_FRAGE]
            weg_x = np.maximum(np.maximum(x0 - x.max(), x.min() - x1), 0.0)
            weg_y = np.maximum(np.maximum(y0 - y.max(), y.min() - y1), 0.0)
            weg2 = weg_x * weg_x + weg_y * weg_y
            erstes = int(np.argmin(weg2))
            nah = self._mit(x, y, gelten[erstes : erstes + 1])
            weit = float(nah.max()) * (1.0 + 1e-9) + 1e-9
            offen = ~(weg2 > weit * weit)  # auch, wenn eine Stelle keine Zahl ist: alle
            offen[erstes] = False
            if offen.any():
                nah = np.minimum(nah, self._mit(x, y, gelten[offen]))
            ergebnis[von : von + PUNKTE_JE_FRAGE] = nah
        return ergebnis


def _wandecken(wandkanten):
    """[(x, y, False, z_oben)] mit nur einem Punkt – je Ecke, an der zwei Wände einer Kontur
    zusammenstoßen. An den Enden einer einzelnen Wand misst _abstand_ohne_enden nicht; stehen
    beide Wände da, ist die Ecke aber Material: Ohne sie fuhr die Bahn an der Taschenwand mit
    Ø 12 in den 8 mm breiten Kanal neben einer Insel und 4,3 mm in deren Ecke (2026-12-26). So
    hoch wie die niedrigere der beiden Wände."""
    enden = [(x[e], y[e], z, i) for i, (x, y, z) in enumerate(wandkanten) for e in (0, -1)]
    ecken = []
    for n, (x, y, z, i) in enumerate(enden):
        for x2, y2, z2, i2 in enden[n + 1 :]:
            if i2 != i and math.hypot(x2 - x, y2 - y) < ECKE_GLEICH:
                ecken.append((np.array([x]), np.array([y]), False, min(z, z2)))
    return ecken


def _abstand_ohne_enden(qx, qy, kx, ky, geschlossen, nur_gerade=False):
    """Wie _Strecken.abstand, an einem offenen Linienzug aber ohne seine beiden Enden: nur quer
    zu einer Strecke (der Fußpunkt auf ihr) und zu den Ecken dazwischen, an denen er abknickt
    (KNICK – die Punkte, mit denen eine gerade Wand abgetastet ist, sind keine Ecken). Am Ende
    geht die Wand um eine Ecke weiter – eine andere Wand oder keine –, der Abstand zum Endpunkt
    sagt nicht, ob der Fräser in sie fährt (am Testteil begann die Kontur T1 sonst 2 mm zu spät:
    5,3 mm vom Ende der Inselwand, die dort nach außen abbiegt; an Manuels Ring von vorn maß sie
    zum Punkt 1 mm vor dem Ende einer 3 mm kurzen Schlitzwand und zerlegte die Bahn um sie).
    `nur_gerade`: nur die geraden Strecken (an mindestens einem Ende kein Knick) – an ihnen ist
    die Kette die Wand selbst, ohne den Pfeil einer Sehne."""
    ax, ay = np.asarray(kx, dtype=float), np.asarray(ky, dtype=float)
    bx, by = np.roll(ax, -1), np.roll(ay, -1)
    vx, vy = np.roll(ax, 1), np.roll(ay, 1)  # die Punkte davor
    knick = np.abs(np.arctan2((ax - vx) * (by - ay) - (ay - vy) * (bx - ax),
                              (ax - vx) * (bx - ax) + (ay - vy) * (by - ay)))  # fmt: skip
    ecke = knick > KNICK
    if not geschlossen:
        ecke[0] = ecke[-1] = False
    ecken_x, ecken_y = ax[ecke], ay[ecke]
    # Je Strecke: an einem ihrer Enden kein Knick. Am Ende eines offenen Zugs ist der Knick nicht
    # bekannt – dort zählt der Punkt daneben (das Ende eines Bogens bleibt Bogen).
    knickt = ecke.copy()
    if not geschlossen and len(knickt) > 2:
        knickt[0], knickt[-1] = knickt[1], knickt[-2]
    gerade = ~(knickt & np.roll(knickt, -1))
    if not geschlossen:
        ax, ay, bx, by = ax[:-1], ay[:-1], bx[:-1], by[:-1]
        gerade = gerade[:-1]
    dx, dy = bx - ax, by - ay
    laenge2 = dx * dx + dy * dy
    if nur_gerade:
        laenge2 = np.where(gerade, laenge2, 0.0)  # die Bogenstrecken zählen nicht
        ecken_x, ecken_y = ecken_x[:0], ecken_y[:0]
    qx = np.asarray(qx, dtype=float)[:, None]
    qy = np.asarray(qy, dtype=float)[:, None]
    t = ((qx - ax) * dx + (qy - ay) * dy) / np.where(laenge2 > 0, laenge2, 1.0)
    quer = np.where(
        (t >= 0.0) & (t <= 1.0) & (laenge2 > 0),
        np.hypot(qx - (ax + t * dx), qy - (ay + t * dy)),
        np.inf,
    )
    ergebnis = quer.min(axis=1) if quer.shape[1] else np.full(len(qx), np.inf)
    if len(ecken_x):
        ergebnis = np.minimum(ergebnis, np.hypot(qx - ecken_x, qy - ecken_y).min(axis=1))
    return ergebnis


# --- Die Bahn ---------------------------------------------------------------------------------


@dataclass
class _Stand:
    grosser: object = None  # Restmaterial: _Grosser
    feld: object = None  # _Feld – None: nicht nachsehen (Breite, aber kein Materialstand)
    nicht_da: int = 0  # Konturbahn.nicht_da
    daneben: bool = False  # Konturbahn.daneben
    punkte: list = field(default_factory=list)
    konturen: int = 0
    lagen: int = 0
    bahnen: int = 0
    z_min: float = math.inf
    laenge: float = 0.0
    bereich: object = None  # mit Materialstand: die Zellen, wohin die Stirn kommt
    ziel: float = math.inf  # die tiefste Unterkante dabei
    mit_material: bool = False  # eine Kontur fuhr nur, wo Material steht
    # The passes running now are the finishing passes (_kontur) – they carry the contour for
    # G41/G42 (_lauf), also those that leave a rest: that cut is the one being measured.
    schlichtzug: bool = False
    ausgelassen: list = field(default_factory=list)  # (x, y, Lage) der Läufe ohne Platz (_lauf)
    # Das Schlichten: [(x, y, Lage, geschlossen, wo die Bahn hingehört)] – und die Läufe, die es fuhr.
    soll: list = field(default_factory=list)
    geschlichtet: list = field(default_factory=list)
    offen: list = field(
        default_factory=list
    )  # [_Offen]: die Kontur versucht sie am Ende noch einmal
    aufmass_davor: bool = False  # Konturwerte.breite: Neben der Wand steht nur das Aufmaß
    # Die Stellen (x, y) der Läufe, die auf der laufenden Lage wirklich gefahren sind – und, fürs
    # Schlichten danach, die der tiefsten Schrupplage als Strecken (Anfänge, Enden): „Luft“ ist im
    # geräumten Band nur, wo in der Nähe auch geschruppt wurde (B-030; None: nicht prüfen).
    gefahren: list = field(default_factory=list)
    nur_gefahren: object = None
    schruppt: bool = False  # gerade läuft eine Schrupplage: Luft nur an `gefahren` (luft_bei)
    wendel_ap: float = 0.0  # Konturwerte.wendel_ap, nur an einer Kontur mit der freien Seite innen


@dataclass
class _Offen:
    """Ein Lauf der Kontur, für den am Anfang kein Platz zum Eintauchen war (_nachholen)."""

    lage: float
    x: object
    y: object
    schlichtzug: bool
    fahre: object  # (Stellen, wie weit unter der Mitte frei sein muss) → gefahren?
    schritt: float  # mm längs der Bahn je Stelle
    stellen: object  # was noch fehlt
    bis: int  # davor muss er beginnen: Dahinter ist er schon gefahren, das Stück dort überlappt nur


class _Feld:
    """So hoch steht das Material gerade: der Materialstand davor (ohne: das Rohteil bis oben), darin
    abgefahren, was diese Kontur schon gefahren hat – nachgeführt erst, wenn jemand fragt. Vor jedem
    senkrechten Eintauchen sieht _lauf hier nach: Der Versatz allein sagt nur, wo die Bahnen davor
    hätten fahren können; neben einer Insel fuhren sie dort nicht (2026-12-26: 14 mm ins Volle)."""

    def __init__(self, stand, w, unten, punkte):
        self.stand, self.w, self.unten, self.punkte = stand, w, unten, punkte
        self.eigen, self.bis, self.boden = None, 0, None

    def hoch(self, x, y, radius):
        """Das Höchste unter einer Scheibe mit `radius` um (x, y) – −inf, wo nichts steht."""
        self._nachfuehren()
        return min(self.eigen.hoechste_bei(x, y, radius), self.w.oben)

    def voll(self, x, y, lage, radius):
        """Je Stelle: steht unter der Scheibe mit `radius` noch etwas über der Lage?"""
        self._nachfuehren()
        return self.eigen.trifft(lage, radius, x, y)

    def steht(self, x, y, lage):
        """Steht irgendwo auf dem Lauf (x, y) die Mitte des Fräsers noch im Vollen?"""
        self._nachfuehren()
        return bool(self.eigen.trifft(lage + REST_BODEN, 0.0, x, y).any())

    def bleibt(self, x, y, tiefe, radius, netz):
        """Steht irgendwo unter der ganzen Scheibe mit `radius` um eine der Stellen (x, y) noch
        Material über der Tiefe und über dem Teil (`netz`)?"""
        self._nachfuehren()
        if self.eigen.trifft(tiefe + REST_BODEN, 0.0, x, y).any():
            return bool(self.eigen.ganz_voll(tiefe, self._teil(netz), radius, x, y).any())
        return False

    def ueber_teil(self, x, y, lage, radius, netz):
        """Je Stelle: steht unter der Scheibe mit `radius` etwas, das weder Teil ist (`netz`) noch
        unter der Lage liegt?"""
        self._nachfuehren()
        return self.eigen.trifft_ueber(np.maximum(self._teil(netz), lage), radius, x, y)

    def _teil(self, netz):
        """Je Zelle die Höhe des Teils von oben."""
        if self.boden is None:
            self.boden = hf.hoehen(netz, self.eigen.quader.x, self.eigen.quader.y)
        return self.boden

    def _nachfuehren(self):
        if self.eigen is None:
            if self.stand is not None:
                self.eigen = _eigener_stand(self.stand)
            else:
                from . import materialstand as mst  # erst hier: es bringt den Job mit
                from . import restmaterial as rm

                quader = rm.Quader(*self.w.rohteil, self.unten, self.w.oben)
                self.eigen = mst.Materialstand(quader, quader.h)
        if len(self.punkte) - 1 > self.bis:
            _abtragen(self.eigen, self.punkte[self.bis :], self.w.form)
            self.bis = len(self.punkte) - 1


@dataclass(frozen=True)
class _MitStand:
    """Der Materialstand an einer Kontur (W-012), wenn er dort nicht überall das ganze Rohteil
    zeigt."""

    stand: object  # materialstand.Materialstand
    innen: float  # mm: so weit trifft die Stirn sicher (eine Zelle kleiner)
    luecke: float  # mm: so lange Lücken fährt die Bahn im Vorschub durch

    def trifft(self, lage, proben_je):
        """Je Bahn (ihre Proben): wo ihre Stirn Material über der Lage trifft."""
        x = np.concatenate([p.x for p in proben_je])
        y = np.concatenate([p.y for p in proben_je])
        alle = self.stand.trifft(lage, self.innen, x, y)
        return np.split(alle, np.cumsum([len(p.x) for p in proben_je])[:-1])

    def drin(self, drin, ganz, proben, geschlossen):
        """`drin` mit den kurzen Lücken gefüllt, die ganz in `ganz` liegen (raeumen_bahn)."""
        from . import raeumen_bahn as rb  # erst hier: es braucht dieses Modul

        return rb._luecken_zu(drin, ganz, proben, geschlossen, self.luecke)


@dataclass(frozen=True)
class _Anfahrt:
    """Ein tangentiales Ein- oder Ausfahren: die Gerade außen (`aussen` … `bogen_punkt`), der
    Viertelkreis um `mitte` zwischen `bogen_punkt` und dem Punkt auf der Bahn."""

    aussen: tuple
    bogen_punkt: tuple
    bahn_punkt: tuple
    mitte: tuple
    uhr: bool
    r_e: float
    laenge_gerade: float


class _Grosser:
    """Der große Fräser vor dem Restmaterial (Konturwerte.radius_davor): wo er an den gewählten
    Konturen wirklich stehen konnte – sein Versatz, geprüft wie die Bahnen in _bahnen: gegen das
    übrige Teil und gegen alle gewählten Wände, mit Materialstand auch, ob dort frei ist. Restmaterial fährt neben der Wand ohne Rampe hinab
    („daneben ist frei“); das stimmt nur, wo er war. `stand`: der Materialstand davor – was ein
    Räumen mit einem kleineren Fräser schon freigemacht hat, darf gefahren werden."""

    def __init__(self, w, r, ketten, waende, netz, netz_fern, zugabe, schritt, stand, schutz=()):
        gross = float(w.radius_davor)
        self.r, self.gross, self.unterschied = r, gross, gross - r
        self.schritt, self.stand, self.rohteil = schritt, stand, w.rohteil
        geformt = ff.scheibe(gross + netz.toleranz)
        spiel = WAND_SPIEL + (2 * schritt) ** 2 / (8 * gross)
        von, nach = [np.zeros((0, 2))], [np.zeros((0, 2))]
        for k, kette in ketten:
            ziel = k.z_unten - max(w.tiefer, 0.0)
            for _segmente, p in _versaetze(k, gross, netz.toleranz, schritt, w.gleichlauf):
                huelle = _Huelle(
                    netz,
                    netz_fern,
                    geformt,
                    zugabe,
                    p.x.min() - schritt,
                    p.x.max() + schritt,
                    p.y.min() - schritt,
                    p.y.max() + schritt,
                    schritt,
                    kette,
                    gross + 2 * schritt,
                    waende,
                    schutz,
                )
                da = huelle.erlaubt(p.x, p.y, ziel, ziel)
                da &= ~huelle.zu_nah(p.x, p.y, ziel, gross - spiel, gross - GERADE_SPIEL)
                if stand is not None:
                    # Hin kam er – war er auch da? Eine Kontur lässt Läufe weg, an denen kein Platz
                    # zum Eintauchen war; das Aufmaß eines Räumens zählt nicht.
                    innen = max(gross - 2 * stand.schritt, gross / 2)
                    da &= ~stand.trifft(ziel + REST_BODEN, innen, p.x, p.y)
                xy = np.column_stack([p.x, p.y])
                naechste, da_naechste = np.roll(xy, -1, axis=0), np.roll(da, -1)
                if not k.geschlossen:
                    da_naechste[-1] = False
                von += [xy[da], xy[da & da_naechste]]  # auch eine einzelne Stelle zählt
                nach += [xy[da], naechste[da & da_naechste]]
        self.strecken = (np.concatenate(von), np.concatenate(nach))

    def _steht(self, x, y, lage, radius):
        """Je Stelle: steht dort über der Lage noch Material? Ohne Materialstand: ja."""
        if self.stand is None:
            return np.ones(len(x), dtype=bool)
        return self.stand.trifft(lage + REST_BODEN, radius, x, y)

    def gesperrt(self, x, y, lage, geschlossen):
        """Je Stelle der Bahn: Liefe der Lauf dort durch einen Kanal, in dem noch alles voll steht –
        die Mitte des Fräsers im Vollen, länger als in einer Ecke und irgendwo weit weg von der Bahn
        des großen? Dazu einen Radius davor und dahinter, sonst schnitte er am Eingang in voller
        Breite hinein. In die Rundung, die ein Räumen mit einem kleineren Fräser in der Ecke ließ,
        kommt die Mitte nur ein kurzes Stück: Genau die soll das Restmaterial holen."""
        fern = ~_nah_an(x, y, self.strecken, REST_ECKE * self.unterschied)
        if self.stand is None or not fern.any():
            return fern
        voll = self._steht(x, y, lage, min(self.stand.schritt, self.r / 2))
        if voll.all():
            return voll
        ab = int(np.flatnonzero(~voll)[0]) if geschlossen else 0
        gx, gy = np.roll(x, -ab), np.roll(y, -ab)
        weg = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(gx), np.diff(gy)))])
        kanal = np.zeros(len(x), dtype=bool)
        for von, bis in vb._stuecke(np.roll(voll, -ab)):
            if weg[bis] - weg[von] > self.unterschied and np.roll(fern, -ab)[von : bis + 1].any():
                kanal |= (weg >= weg[von] - self.r) & (weg <= weg[bis] + self.r)
                if geschlossen:  # über den Anfang der Schleife hinweg
                    kanal |= weg >= weg[von] - self.r + weg[-1]
                    kanal |= weg <= weg[bis] + self.r - weg[-1]
        return np.roll(kanal, ab)

    def am_anfang_voll(self, x, y):
        """Ohne Materialstand: Beginnt der Lauf (x, y), wo der große nie war? Mit Materialstand sieht
        _lauf unter der Stirn selbst nach."""
        if self.stand is not None:
            return False
        anfang = (x[:1], y[:1])
        if not _im_rohteil(*anfang, self.rohteil, self.r - 2 * self.schritt)[0]:
            return False  # am Rand des Rohteils: höchstens gestreift
        nah = _nah_an(*anfang, self.strecken, self.unterschied + REST_SPIEL + self.schritt)
        return not nah[0]

    def rest(self, x, y, lage):
        """(steht dort Rest?, davon in einem Kanal, in den der große nicht kam?) – an Stellen, die
        die Bahn des kleinen erreicht, die nur_wo aber nicht nennt."""
        weg = ~_nah_an(x, y, self.strecken, self.unterschied + REST_SPIEL + self.schritt)
        if not weg.any():
            return False, False
        x, y = x[weg], y[weg]
        # Ein Kanal, wo schon die Mitte des kleinen im Vollen stünde – auch ein kurzer, in den der
        # große von beiden Seiten ein Stück hineinragt; eine Ecke bis 90° nie.
        fern = ~_nah_an(x, y, self.strecken, max(self.gross, 1.5 * self.unterschied))
        kanal = bool(fern.any() and self._steht(x[fern], y[fern], lage, self.r / 2).any())
        ecke = bool((~fern).any() and self._steht(x[~fern], y[~fern], lage, self.r).any())
        return kanal or ecke, kanal


def planen(
    netz,
    werte,
    konturen_,
    schritt=SCHRITT,
    netz_fern=None,
    stand=None,
    stand_davor=None,
    unerreicht=(),
    schutz=(),
):
    """Die Bahn „Kontur“ (Konturbahn) an den Konturen `konturen_` ([Kontur]) mit den Werten
    `werte`; `netz` ist das Teil ohne die Wände und ihre Nachbarn (hoehenfeld.netz_ohne mit
    ohne_flaechen()), `netz_fern` das Teil nur ohne die Wände – es zählt weiter weg von der Wand
    (_Huelle). Mit `stand` (materialstand, W-012) nur, was die Operationen davor übrig ließen.
    `stand_davor`: der Materialstand fürs Restmaterial – es fragt ihn nur dort, wo der große Fräser
    nicht hineinkam (_Grosser). `unerreicht`: die Konturen, an die der Fräser nirgends herankommt –
    nur um zu sagen, ob dort etwas stehen bleibt. `schutz`: was dem Netz fehlt und trotzdem im Weg
    steht (schutz()). ValueError mit einem Satz, wenn es nicht geht."""
    w = werte
    form = w.form
    r = float(form.radius)
    if r <= 0 or vp.ebener_radius(form) <= 0:
        raise ValueError(tr("ko.fehler.form"))
    if w.zustellung <= 0 or w.zeilenabstand <= 0:
        raise ValueError(tr("ko.fehler.werte"))
    if w.zeilenabstand > 2 * r + GLEICH:
        raise ValueError(tr("ko.fehler.zeilenabstand"))
    if not konturen_:
        raise ValueError(tr("ko.fehler.keine_wand"))
    r_ein = w.einfahrradius if w.einfahrradius and w.einfahrradius > 0 else EINFAHRT_ANTEIL * r
    gerade = GERADE_ANTEIL * r
    zugabe = netz.toleranz + vb.RAND
    geformt = form.mit_aufmass(netz.toleranz)
    # Die Unterkanten aller Konturen: das Band der Hüllfläche je Kontur und der Abstand, den
    # das Ein- und Ausfahren zu jeder Wand hält.
    ketten = [(k, _kette(k, netz.toleranz, 2 * schritt)) for k in konturen_]
    # Je Wand mit ihrer eigenen Höhe (Kontur.wandkanten); ohne die Angabe die ganze Kette mit
    # ihrer höchsten Wand.
    waende = []
    for k, (kx, ky) in ketten:
        if k.wandkanten:
            waende += [(wx, wy, False, z_oben) for wx, wy, z_oben in k.wandkanten]
            waende += _wandecken(k.wandkanten)
        else:
            waende.append((kx, ky, k.geschlossen, k.z_oben))
    st = _Stand(aufmass_davor=w.breite > 0)
    if w.radius_davor > 0:
        st.grosser = _Grosser(
            w, r, ketten, waende, netz, netz_fern, zugabe, schritt, stand_davor, schutz
        )
    if stand_davor is not None or (w.radius_davor <= 0 and (w.breite <= 0 or stand is not None)):
        unten = min(k.z_unten for k in konturen_) - max(w.tiefer, 0.0) - 1.0
        st.feld = _Feld(stand_davor if w.radius_davor > 0 else stand, w, unten, st.punkte)
    # Mehrere Wandzüge teilen sich oft eine Tasche (Manuels Ring: die Bögen der Öffnung und die
    # Schlitzwände). Jeder sieht, was die davor schon geräumt haben – eine eigene Kopie des
    # Materialstands, nach jedem Zug abgetragen; sonst schruppte der nächste dort durch Luft und
    # tauchte mit der Helix durch das Geräumte (am Ring 46 % des Vorschubs in der Luft).
    eigen = _eigener_stand(stand) if stand is not None and len(ketten) > 1 else stand
    for nummer, (kontur, kette) in enumerate(ketten):
        bis_hier = len(st.punkte)
        _kontur(
            st,
            kontur,
            w,
            r,
            r_ein,
            gerade,
            netz,
            netz_fern,
            geformt,
            zugabe,
            schritt,
            kette,
            waende,
            eigen,
            schutz,
        )
        if eigen is not stand and nummer < len(ketten) - 1:
            _abtragen(eigen, st.punkte[max(bis_hier - 1, 0) :], form)
    _nachholen(st, r)
    noch, weg, davor = 0.0, 0.0, []
    if stand is not None and st.bereich is not None:
        # Über dem Teil: An der Wand trifft die Stirn auch Zellen im Teil – sie zählen nicht.
        boden = hf.hoehen(
            netz_fern if netz_fern is not None else netz, stand.quader.x, stand.quader.y
        )
        noch, weg = stand.volumen(st.bereich, st.ziel, boden)
        davor = stand.wer(st.bereich)
    nicht_hin = _ungeschlichtet(st, r, netz_fern or netz) or _kommt_nicht_hin(
        st, w, r, konturen_, unerreicht, netz_fern or netz, schritt
    )
    if st.mit_material and st.bahnen == 0 and davor:
        from . import materialstand as mst  # erst hier: es bringt den Job mit

        if _ausgelassen(st, w) or nicht_hin:
            raise ValueError(tr("ko.fehler.zu_eng"))
        raise mst.schon_weg(davor)
    if st.konturen == 0:
        raise ValueError(tr("ko.fehler.nichts"))
    return Konturbahn(
        st.punkte,
        st.konturen,
        st.lagen,
        st.bahnen,
        st.z_min if math.isfinite(st.z_min) else 0.0,
        st.laenge,
        noch,
        weg,
        davor,
        st.nicht_da,
        _ausgelassen(st, w),
        st.daneben,
        nicht_hin,
    )


def _ausgelassen(st, w):
    """So viele Läufe fielen weg, weil zum Eintauchen kein Platz ist (Konturbahn.ausgelassen). An der
    Kontur nur, wo danach wirklich noch etwas steht: Oft nimmt es ein anderer Lauf mit. Mit einer
    Breite und ohne Materialstand weiß sie nicht, was daneben steht – dann 0."""
    if st.grosser is not None:
        return len(st.ausgelassen)
    if st.feld is None:
        return 0
    return sum(st.feld.steht(x, y, lage) for x, y, lage in st.ausgelassen)


def _ungeschlichtet(st, r, netz):
    """Blieb ein Stück einer Wand ohne Schlichtzug (Konturbahn.kommt_nicht_hin), länger als in einer
    Ecke? Nach einem Räumen steht dort nur das Aufmaß: Als Rest vor der Wand (_kommt_nicht_hin) ist
    das zu schmal, die Wand ist trotzdem nicht fertig."""
    if st.feld is None:
        return False
    for x, y, lage, geschlossen, soll in st.soll:
        gefahren = _strecken([lauf for z, lauf in st.geschlichtet if abs(z - lage) < GLEICH])
        fehlt = soll & ~_nah_an(x, y, gefahren, GLEICH)
        if not fehlt.any():
            continue
        ab = int(np.flatnonzero(~fehlt)[0]) if geschlossen and not fehlt.all() else 0
        gx, gy = np.roll(x, -ab), np.roll(y, -ab)
        weg = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(gx), np.diff(gy)))])
        for von, bis in vb._stuecke(np.roll(fehlt, -ab)):
            if weg[bis] - weg[von] <= UNGESCHLICHTET * r:
                continue
            mitte = slice(von, bis + 1)
            if st.feld.ueber_teil(gx[mitte], gy[mitte], lage, r, netz).any():
                return True
    return False


def _kommt_nicht_hin(st, w, r, konturen_, unerreicht, netz, schritt):
    """Steht vor einer der Wände am Ende noch Material, breiter als in einer Ecke
    (Konturbahn.kommt_nicht_hin)? Gefragt dicht vor ihr mit einer Scheibe, die in den Rest einer
    rechten Ecke nicht passt: Den holt das Restmaterial, das ist nichts Besonderes. An einer Kontur,
    an die er gar nicht herankommt (`unerreicht`), genügt eine schmale – die Nut kann schmal sein.
    """
    if st.feld is None or st.grosser is not None:
        return False
    alle = [(k, REST_SCHEIBE * r) for k in konturen_]
    alle += [(k, min(REST_SCHEIBE * r, SCHRITT)) for k in unerreicht]
    for k, scheibe in alle:
        tiefe = k.z_unten + max([0.0, *(float(h) for n, h in w.waende_rest or () if n in k.waende)])
        weg = scheibe + max(w.aufmass, w.rest, 0.0) + SCHRITT
        try:
            versaetze = _versaetze(k, weg, netz.toleranz, schritt, w.gleichlauf)
        except Exception:  # noqa: BLE001 – OCC: kein Versatz so dicht an der Wand
            continue
        for _segmente, p in versaetze:
            if st.feld.bleibt(p.x, p.y, tiefe, scheibe, netz):
                return True
    return False


def _eigener_stand(stand):
    """Eine Kopie des Materialstands, deren Höhen die Kontur selbst senken darf (_abtragen) –
    der Materialstand des Jobs bleibt, wie er ist."""
    import copy
    import dataclasses

    quader = copy.copy(stand.quader)
    quader.h = stand.quader.h.copy()
    return dataclasses.replace(stand, quader=quader)


def _abtragen(stand, punkte, form):
    """Senkt im Materialstand, was die Vorschubsätze `punkte` (bahn.Punkt) wegnehmen – ein Bogen
    in Sehnen von höchstens BOGEN_SEHNE mm; Eilgänge nehmen nichts."""
    von, nach = [], []
    for a, b in zip(punkte, punkte[1:], strict=False):
        if b.eilgang:
            continue
        if b.bogen is None:
            von.append((a.x, a.y, a.z))
            nach.append((b.x, b.y, b.z))
            continue
        mx, my, uhr = b.bogen
        bogen = bn.winkel(a, b)
        a0 = math.atan2(a.y - my, a.x - mx)
        rb = math.hypot(a.x - mx, a.y - my)
        n = max(2, int(math.ceil(bn.weg(a, b) / BOGEN_SEHNE)))
        vorher = (a.x, a.y, a.z)
        for i in range(1, n + 1):
            t = i / n
            wi = a0 - t * bogen if uhr else a0 + t * bogen
            jetzt = (mx + rb * math.cos(wi), my + rb * math.sin(wi), a.z + (b.z - a.z) * t)
            von.append(vorher)
            nach.append(jetzt)
            vorher = jetzt
    if von:
        stand.quader.fahre_stuecke(von, nach, form)


def _kontur(
    st, k, w, r, r_ein, gerade, netz, netz_fern, geformt, zugabe, schritt, kette, waende, stand=None,
    schutz=(),
):  # fmt: skip
    """Eine Kontur: die Versätze fürs Schruppen (so viele, wie Rohteil neben der Wand steht),
    der fürs Schlichten, die Hüllfläche über allem, dann die Lagen – mit `stand` (W-012) nur,
    wo noch Material steht."""
    ziel = k.z_unten - max(w.tiefer, 0.0)
    rest = max((float(r) for n, r in w.waende_rest or () if n in k.waende), default=0.0)
    if rest > 0:
        ziel = max(ziel, k.z_unten + rest)  # nie tiefer: der Rest am Grund bleibt
    oben = w.oben
    if w.breite > 0:
        # Mit der Breite sagt man: Daneben ist schon geräumt (eine Tasche, das Räumen davor) –
        # dann auch über der Oberkante der Wände; die Lagen beginnen dort, nicht am Rohteil
        # (sonst fährt jede Bahn ihre Rampe durch Luft – auf der Platte 20 mm, P-2026-10-01-26).
        oben = min(oben, k.z_oben)
    if oben <= ziel + GLEICH:
        return
    aufmass = max(w.aufmass, 0.0)
    toleranz = netz.toleranz
    if w.breite > 0:
        # Zu schruppen ist nur, was über das Aufmaß hinaus steht: bei Breite = Aufmaß nichts –
        # dann bleibt allein das Schlichten.
        dick = w.breite - aufmass
        if dick > GLEICH:
            anzahl = max(1, int(math.ceil(dick / w.zeilenabstand - 1e-9)))
            abstaende = [r + aufmass + i * dick / anzahl for i in range(anzahl)]
        else:
            abstaende = []
    else:
        abstaende = [r + aufmass + i * w.zeilenabstand for i in range(HOECHSTENS_VERSAETZE)]
    schrupp = []  # [(d, Segmente, Proben)] von der Wand nach außen – die erste Schleife
    weitere = []  # [[(d, Segmente, Proben)] …] je weitere Schleife (_versaetze), ebenso
    erste_aus = False  # die erste Schleife liegt nicht mehr im Rohteil
    for d in abstaende:
        versaetze = _versaetze(k, d, toleranz, schritt, w.gleichlauf)
        if not versaetze:
            break
        (segmente, proben), *andere = versaetze
        if not erste_aus and _im_rohteil(proben.x, proben.y, w.rohteil, r).any():
            schrupp.append((d, segmente, proben))
        else:
            erste_aus = True
        andere = [v for v in andere if _im_rohteil(v[1].x, v[1].y, w.rohteil, r).any()]
        _zuordnen(weitere, d, andere)
        if erste_aus and not andere:
            break
    schlicht, schlichte_weitere = None, []
    if w.schlichten:
        d_schlicht = r + max(w.rest, 0.0)  # mit Rest: derselbe Zug, um den Rest vor der Wand
        versaetze = [
            v for v in _versaetze(k, d_schlicht, toleranz, schritt, w.gleichlauf)
            if _im_rohteil(v[1].x, v[1].y, w.rohteil, r).any()
        ]  # fmt: skip
        if versaetze:
            schlicht = (d_schlicht, *versaetze[0])
            schlichte_weitere = [(d_schlicht, *v) for v in versaetze[1:]]
    alle = (
        schrupp
        + [e for schleife in weitere for e in schleife]
        + ([schlicht] if schlicht is not None else [])
        + schlichte_weitere
    )
    if not alle:
        return
    rand = r_ein + gerade + r + schritt
    huelle = _Huelle(
        netz,
        netz_fern,
        geformt,
        zugabe,
        min(p.x.min() for _d, _s, p in alle) - rand,
        max(p.x.max() for _d, _s, p in alle) + rand,
        min(p.y.min() for _d, _s, p in alle) - rand,
        max(p.y.max() for _d, _s, p in alle) + rand,
        schritt,
        kette,
        r + aufmass + 2 * schritt,
        waende,
        schutz,
    )
    st.konturen += 1
    st.wendel_ap = w.wendel_ap if w.wendel_ap > 0 and _freie_seite_innen(k) else 0.0
    bahnen_vorher = st.bahnen
    mit_stand, oben_schruppen, oben_schlichten = None, oben, oben
    if stand is not None:
        mit_stand, oben_schruppen, oben_schlichten = _mit_stand(
            st,
            stand,
            schrupp + [e for schleife in weitere for e in schleife] + schlichte_weitere,
            schlicht,
            oben,
            ziel,
            r,
        )
    if mit_stand is not None:
        oben = oben_schruppen  # die Lagen beginnen am höchsten Material, das sie erreichen
    anzahl_lagen = max(1, int(math.ceil((oben - ziel - hf.LAGEN_SPIEL) / w.zustellung)))
    lagen = oben - (oben - ziel) * np.arange(1, anzahl_lagen + 1) / anzahl_lagen
    if oben <= ziel + GLEICH:
        lagen = []  # nichts mehr zu schruppen
    vorige = oben
    einmal = False  # der innerste Versatz ist schon ganz gefahren, in einer Lage bis aufs Ziel
    schleifen = [schleife for schleife in (schrupp, *weitere) if schleife]
    # Welche Schruppversätze auf der tiefsten Lage wirklich gefahren sind (id ihrer Proben): Nur
    # die räumen das Band, in dem das Schlichten danach Luft annimmt. Bis 0.366.6 galt jeder
    # Versatz, den es geometrisch gibt – in einer Nut 12,2 breit (Ø 12) fährt keiner, der
    # Schlichtzug ging trotzdem im Eilgang 8 mm tief ins Rohteil und nahm dann 10 mm in voller
    # Breite (B-030, Sicherheitsprüfung, nachgestellt am 2026-11-13).
    geschruppt = set()
    st.schruppt = True
    for lage in lagen:
        lage = float(lage)
        gefahren = False
        geschruppt = set()
        st.gefahren = []
        for schleife in schleifen:  # je Schleife von außen zur Wand
            # (von, bis): so nah und so fern von der Wand ist diese Lage schon geräumt
            geraeumt = (math.inf, 0.0)
            masken = [None] * len(schleife)
            if mit_stand is not None:
                masken = mit_stand.trifft(lage, [p for _d, _s, p in schleife])
            for (d, segmente, proben), maske in zip(
                reversed(schleife), reversed(masken), strict=True
            ):
                if _bahnen(
                    st,
                    k,
                    d,
                    segmente,
                    proben,
                    lage,
                    vorige,
                    geraeumt,
                    huelle,
                    ziel,
                    w,
                    r,
                    r_ein,
                    gerade,
                    schritt,
                    mit_stand,
                    maske,
                ):
                    gefahren = True
                    geschruppt.add(id(proben))
                    geraeumt = (min(geraeumt[0], d - r), max(geraeumt[1], d + r))
                    innerster = schleife is schrupp and proben is schrupp[0][2]
                    if innerster and (maske is None or maske.all()):
                        einmal = len(lagen) == 1
        if gefahren:
            st.lagen += 1
            st.z_min = min(st.z_min, lage)
        vorige = lage
    st.schruppt = False
    # Wo die tiefste Schrupplage wirklich fuhr – für die Einfahrt des Schlichtens (luft_bei).
    geschruppt_xy = _strecken(st.gefahren)
    # Der Zug beim Aufmaß wäre dieselbe Bahn noch einmal, wenn die eine Lage den innersten Versatz
    # schon ganz gefahren hat und die Schneide über die Höhe reicht (B-012: eine Runde Luft).
    hoehe = oben_schlichten - ziel
    doppelt = einmal and not 0 < w.schneidenlaenge < hoehe - GLEICH
    if mit_stand is not None and not doppelt:
        # Einmal beim Aufmaß an der Wand ab (Manuel, 2026-10-02: „wenn's heißt 0,3 ist
        # Schlichtaufmaß .. fahr die Kontur zumindest einmal auf 0,3 einfach an der Kontur ab“).
        for schleife in schleifen:
            _ein_zug(
                st, k, w, r, r_ein, gerade, schritt, schleife[0], schleife, oben_schlichten, ziel,
                huelle, mit_stand,
            )  # fmt: skip
    # Hat keine Schruppbahn geräumt und steht dort noch Material in voller Breite, schneidet der
    # Schlichtzug es weg: in Lagen (Konturwerte.voll_ap). Bis 0.464.0 nur ohne Materialstand –
    # nach einem Planfräsen davor ging er in einer Nut wieder in einem Zug hinab.
    for zug in ([schlicht] if schlicht is not None else []) + schlichte_weitere:
        voll = w.voll_ap > 0 and not geschruppt
        if voll and mit_stand is not None:
            dort = huelle.erlaubt(zug[2].x, zug[2].y, ziel, ziel)
            voll = _steht_breit(
                mit_stand, ziel + w.voll_ap, zug[2].x[dort], zug[2].y[dort], r, w.zeilenabstand
            )
        # Ohne Schruppen davor (nichts mehr zu schruppen) bleibt das Band, wie es war.
        if len(lagen):
            band = [b for b in _schleife_zu(zug, schrupp, weitere) if id(b[2]) in geschruppt]
            st.nur_gefahren = geschruppt_xy
        else:
            band = _schleife_zu(zug, schrupp, weitere)
        st.schlichtzug = True
        _ein_zug(
            st, k, w, r, r_ein, gerade, schritt, zug, band, oben_schlichten, ziel, huelle, mit_stand,
            w.voll_ap if voll else 0.0,
        )  # fmt: skip
        st.nur_gefahren = None
        st.schlichtzug = False
    if mit_stand is not None and st.bahnen == bahnen_vorher:
        st.konturen -= 1  # hier war nichts mehr zu tun


def _freie_seite_innen(k):
    """Liegt die freie Seite der geschlossenen Kontur innen – eine Tasche oder ein Loch, keine
    Insel und keine Außenkontur? Auch ohne Boden: Es zählt nur die Umrissfläche."""
    from . import raeumen_bahn as rb  # erst hier: es braucht dieses Modul

    flaeche = rb.kontur_flaeche(k)
    return flaeche is not None and rb.ist_tasche(k, flaeche)


def _steht_breit(mit_stand, hoehe, x, y, r, ae):
    """Steht längs der Bahn (x, y) über `hoehe` Material, das weiter in die Stirn reicht als `ae`
    – schneidet sie dort breiter, als sie soll? Ohne Materialstand steht das ganze Rohteil. Die
    Wand und das Aufmaß an ihr, das ein Räumen davor ließ, zählen nicht: Sie liegen im äußeren Ring
    der Stirn (am Anfang des Laufs allein, eine Zelle weiter gefragt, träfe man in einer Tasche in
    Fräserbreite immer die Wand)."""
    if mit_stand is None:
        return True
    stand = mit_stand.stand
    innen = max(r - max(ae, stand.schritt), stand.schritt)
    return bool(stand.trifft(hoehe, innen, x, y).any())


def _ein_zug(
    st, k, w, r, r_ein, gerade, schritt, bahn, schrupp, oben, ziel, huelle, mit_stand, voll=0.0
):
    """Ein Versatz (`bahn`: d, Segmente, Proben) in einem Zug über die ganze Höhe, höchstens die
    Schneidenlänge je Zug – das Schlichten bei Radius, mit Materialstand vorher der beim
    Aufmaß. `voll` > 0: Er schneidet in voller Breite – je Zug höchstens so tief."""
    d, segmente, proben = bahn
    hoehe = oben - ziel
    if hoehe <= GLEICH:
        return
    anzahl = 1
    if 0 < w.schneidenlaenge < hoehe - GLEICH:
        anzahl = max(1, int(math.ceil((hoehe - hf.LAGEN_SPIEL) / w.schneidenlaenge)))
    if 0 < voll < hoehe - GLEICH:
        anzahl = max(anzahl, int(math.ceil((hoehe - hf.LAGEN_SPIEL) / voll)))
    geraeumt = (schrupp[0][0] - r, schrupp[-1][0] + r) if schrupp else (math.inf, 0.0)
    for lage in oben - hoehe * np.arange(1, anzahl + 1) / anzahl:
        if _bahnen(
            st,
            k,
            d,
            segmente,
            proben,
            float(lage),
            oben,
            geraeumt,
            huelle,
            ziel,
            w,
            r,
            r_ein,
            gerade,
            schritt,
            mit_stand,
        ):
            st.lagen += 1
            st.z_min = min(st.z_min, float(lage))


def _mit_stand(st, stand, schrupp, schlicht, oben, ziel, r):
    """Der Materialstand an der Kontur (W-012): (_MitStand, wo die Lagen des Schruppens beginnen,
    wo das Schlichten beginnt) – (None, oben, oben), wenn dort, wohin die Stirn kommt, noch
    überall das Rohteil bis über `oben` steht (dann wie ohne). Merkt sich die Zellen fürs
    „noch“."""
    alle = schrupp + ([schlicht] if schlicht is not None else [])
    x = np.concatenate([p.x for _d, _s, p in alle])
    y = np.concatenate([p.y for _d, _s, p in alle])
    bereich = stand.maske_um_punkte(x, y, r)
    st.bereich = bereich if st.bereich is None else st.bereich | bereich
    st.ziel = min(st.ziel, ziel)
    with np.errstate(invalid="ignore"):
        voll = stand.quader.h[bereich] >= oben - MATERIAL  # −inf (kein Rohteil) zählt als tiefer
    if voll.all():
        return None, oben, oben
    st.mit_material = True
    # Was die Schruppbahnen wegnehmen können: was ihre Stirn trifft, eine Zelle kleiner – so
    # zählt die Wand nicht und auch nicht das Aufmaß an ihr, das eine Operation davor ließ.
    innen = max(r - stand.schritt, 0.5 * r)
    oben_schruppen = ziel
    if schrupp:
        hoch = stand.hoechste_um(
            np.concatenate([p.x for _d, _s, p in schrupp]),
            np.concatenate([p.y for _d, _s, p in schrupp]),
            innen,
        )
        if hoch is not None:
            oben_schruppen = min(oben, hoch)
    # Das Schlichten beginnt am höchsten Material an der Wand – auch im Teil, eine Zelle weiter:
    # lieber zu hoch als zu tief.
    oben_schlichten = oben
    if schlicht is not None:
        hoch = stand.hoechste_um(schlicht[2].x, schlicht[2].y, r + stand.schritt)
        oben_schlichten = min(oben, max(hoch, oben_schruppen)) if hoch is not None else ziel
    luecke = max(LUECKE * 2 * r, LUECKE_MIN)
    return _MitStand(stand, innen, luecke), oben_schruppen, oben_schlichten


def _bahnen(
    st,
    k,
    d,
    segmente,
    proben,
    lage,
    vorige,
    geraeumt,
    huelle,
    ziel,
    w,
    r,
    r_ein,
    gerade,
    schritt,
    mit_stand=None,
    maske=None,
):
    """Eine Bahn (ein Versatz) auf einer Lage: wo die Hüllfläche es erlaubt und Rohteil liegt –
    mit `maske` (Materialstand) nur, wo ihre Stirn Material trifft, über kurze Lücken hinweg –,
    geschlossen in einem Zug ab der Mitte der längsten Geraden, sonst in Läufen. Gibt die Zahl
    der Läufe zurück."""
    x, y = proben.x, proben.y
    n = len(x)
    if n < 2:
        return 0
    erlaubt = huelle.erlaubt(x, y, lage, ziel)
    # Nicht näher an eine Wand der Konturen als den Radius: Die Hüllfläche blendet alle gewählten
    # Wände aus – stehen zwei einander enger gegenüber als der Fräser, führe die Bahn an der einen
    # durch die andere (am C-Ring „Wände schlichten T1“ Ø 12 in der 10 mm breiten Nut: beide Stege
    # 5 mm tief weg, vom Fertigteil gefunden, W-029). Nur der Radius, nicht dazu das Aufmaß: Ein
    # Schruppgang, der vom Aufmaß der Gegenwand nimmt, schneidet nicht ins Teil, ihr Schlichtgang
    # kommt ohnehin – sonst zerfielen die Bahnen in Schlitzen knapp über 2 · (R + Aufmaß) in kurze
    # Läufe, die im Zickzack einstiegen (Manuels Ring von vorn, T2 Ø 10, szenario_ring_vorn).
    # Spiel: die Sehnen der Kette (alle 2 · schritt) an einer runden Wand innen, höchstens
    # (2 · schritt)² / 8r.
    # An geraden Wänden gibt es keinen Sehnenpfeil: dort kein Spiel (bis 0.367.1 kam der
    # Schlichtkreis einer Insel 0,06 mm in die gerade Taschenwand daneben – B-031).
    spiel = WAND_SPIEL + (2 * schritt) ** 2 / (8 * r)
    eng = huelle.zu_nah(x, y, lage, r - spiel, r - GERADE_SPIEL, huelle.waende)
    im_weg = huelle.zu_nah(x, y, lage, r - spiel, r - GERADE_SPIEL, huelle.schutz)
    erlaubt &= ~(eng | im_weg)
    im_rohteil = _im_rohteil(x, y, w.rohteil, r)
    drin = erlaubt & im_rohteil
    if st.schlichtzug and st.grosser is None:
        st.soll.append((x, y, lage, k.geschlossen, im_rohteil & (erlaubt | eng | im_weg)))
    if w.nur_wo is not None:
        wo = np.asarray(w.nur_wo(k, x, y), dtype=bool)
        dort = drin & ~wo
        if st.grosser is not None and dort.any():
            # Rest, den der Versatz der einen Kontur nicht zeigt (hinter einer Insel, neben einer
            # nicht gewählten Wand, im offenen Schlitz): nur melden, nicht fahren.
            steht, kanal = st.grosser.rest(x[dort], y[dort], lage)
            st.daneben |= steht
            st.nicht_da += int(kanal)
        drin = drin & wo
        if st.grosser is not None and drin.any():
            voll = st.grosser.gesperrt(x, y, lage, k.geschlossen) & drin
            if voll.any():
                st.nicht_da += 1
                if st.grosser.stand is None:
                    voll = _ganze_laeufe(drin, voll, k.geschlossen)
                drin = drin & ~voll
    if maske is not None:
        drin = mit_stand.drin(drin & maske, drin, proben, k.geschlossen)
    if not drin.any():
        return 0
    laeufe = []  # [(Stellen, Austritt hinten)]
    if k.geschlossen and drin.all():
        start = _startstelle(segmente, proben)
        laeufe.append((np.arange(start, start + n + 1) % n, False))
    elif k.geschlossen:
        luecke = int(np.flatnonzero(~drin)[0])
        for von, bis in vb._stuecke(np.roll(drin, -luecke)):
            naechste = (bis + 1 + luecke) % n
            laeufe.append(
                (
                    (np.arange(von, bis + 1) + luecke) % n,
                    bool(erlaubt[naechste] and not im_rohteil[naechste]),
                )
            )
    else:
        for von, bis in vb._stuecke(drin):
            hinten = bis + 1 < n and bool(erlaubt[bis + 1] and not im_rohteil[bis + 1])
            laeufe.append((np.arange(von, bis + 1), hinten))
    anzahl = 0
    for ganz, hinten in laeufe:
        if len(ganz) < 2:
            continue
        if st.grosser is not None and st.grosser.am_anfang_voll(x[ganz], y[ganz]):
            st.nicht_da += 1
            continue

        def fahre(stellen, frei_um=0.0, anders=None, hinten=hinten, ende=int(ganz[-1])):
            # Grenzt der Lauf an eine Stelle, an der der Fräser nicht weiter passt (eng)?
            vorn, danach = int(stellen[0]) - 1, int(stellen[-1]) + 1
            if k.geschlossen:
                vorn, danach = vorn % n, danach % n
            am_engpass = bool((0 <= vorn < n and eng[vorn]) or (0 <= danach < n and eng[danach]))
            return _lauf(
                st, d, segmente, proben, stellen, hinten and int(stellen[-1]) == ende, lage, vorige,
                geraeumt, huelle, ziel, w, r, r_ein, gerade, schritt, mit_stand, am_engpass, k,
                frei_um, anders,
            )  # fmt: skip

        if st.grosser is None:
            anzahl += 1
            if not fahre(ganz):
                offen = _Offen(
                    lage, x, y, st.schlichtzug, lambda s, a, f=fahre: f(s, anders=a), schritt, ganz,
                    len(ganz) - 1,
                )  # fmt: skip
                if not _anders_anfangen(st, offen, r):
                    st.offen.append(offen)
            continue
        for stellen, frei_um in _anfaenge(ganz, r, schritt):
            if fahre(stellen, frei_um):
                anzahl += 1
                if len(stellen) < len(ganz):
                    st.nicht_da += 1  # der Anfang blieb stehen
                break
        else:
            st.nicht_da += 1
    return anzahl


def _anders_anfangen(st, offen, r, zuletzt=False):
    """An der Kontur: Am Anfang des Laufs ist kein Platz zum Eintauchen (neben einer Insel, wo nichts
    geräumt ist) – dann an der ersten Stelle danach, an der unter dem Fräser nichts mehr steht. Das
    Stück davor bleibt offen (st.offen). Falsch, wenn es keine solche Stelle gibt."""
    ganz, schritt = offen.stellen, offen.schritt
    if st.feld is None or int(ganz[0]) == int(ganz[-1]):
        return False
    x, y = offen.x[ganz], offen.y[ganz]
    frei = [int(i) for i in np.flatnonzero(~st.feld.voll(x, y, offen.lage, r / 2))]
    frei = [i for i in frei if i < offen.bis]
    if not frei:
        return False
    fein = max(1, int(round(ANFANG_SCHRITT / schritt)))
    grob = max(fein, int(r / schritt), len(ganz) // ANFAENGE)
    nah = frei[0] + int(2 * r / schritt)
    versuche = [i for i in frei if (i - frei[0]) % (fein if i <= nah else grob) == 0]
    # Nach dem Räumen steht am Rand der Stirn sein Aufmaß, sonst darf dort nichts stehen – außer es
    # ist der letzte Versuch (_nachholen): lieber diesen Rand mitnehmen als die Wand auslassen.
    knapp = (max(r - REST_RAND, r / 2),) if zuletzt or st.aufmass_davor else ()
    for frei_um in (r + FELD_RAND, r - FELD_RAND, *knapp):
        for ab in versuche:
            if offen.fahre(ganz[ab:], frei_um):
                if ab >= 2 * fein:
                    weiter = min(ab + int(r / 2 / schritt) + 1, len(ganz))
                    st.offen.append(replace(offen, stellen=ganz[:weiter], bis=ab - fein))
                return True
    return False


def _nachholen(st, r):
    """Die Läufe und Stücke, für die kein Platz zum Eintauchen war, noch einmal, wenn alle Konturen
    gefahren sind: Die Bahnen um die Insel haben ihnen vielleicht Platz gemacht. Ein Schrupplauf nur,
    wo noch etwas steht. Was dann noch fehlt, ist ausgelassen (Konturbahn.ausgelassen)."""
    vorher, gefahren = st.bahnen, -1
    while st.offen and st.bahnen > gefahren:
        gefahren = st.bahnen
        offene, st.offen = sorted(st.offen, key=lambda o: -o.lage), []
        for offen in offene:
            stuecke = [offen]
            if not offen.schlichtzug and st.feld is not None:
                ganz = offen.stellen
                da = st.feld.voll(offen.x[ganz], offen.y[ganz], offen.lage, r - 2 * FELD_RAND)
                stuecke = [
                    replace(offen, stellen=ganz[von : bis + 1], bis=min(offen.bis, bis) - von)
                    for von, bis in vb._stuecke(da)
                    if min(offen.bis, bis) > von
                ]
            st.schlichtzug = offen.schlichtzug
            for stueck in stuecke:
                if not _anders_anfangen(st, stueck, r, zuletzt=True):
                    st.offen.append(stueck)
        st.schlichtzug = False
    st.ausgelassen += [(o.x[o.stellen], o.y[o.stellen], o.lage) for o in st.offen]
    if st.bahnen > vorher:
        st.konturen = max(st.konturen, 1)


def _ganze_laeufe(drin, voll, geschlossen):
    """`voll`, ausgedehnt auf die ganzen Läufe von `drin`, in denen etwas davon liegt."""
    if drin.all():
        return drin.copy()
    ab = int(np.flatnonzero(~drin)[0]) if geschlossen else 0
    gerollt, voll = np.roll(drin, -ab), np.roll(voll, -ab)
    ergebnis = np.zeros(len(drin), dtype=bool)
    for von, bis in vb._stuecke(gerollt):
        ergebnis[von : bis + 1] = voll[von : bis + 1].any()
    return np.roll(ergebnis, ab)


def _anfaenge(stellen, r, schritt):
    """Restmaterial: (der Lauf, so weit um die Mitte muss am Anfang frei sein) – erst er selbst,
    dann derselbe mit einem anderen Anfang, je einen Radius weiter: geschlossen rundum, offen um das
    Stück davor kürzer. _lauf nimmt den ersten, an dem unter der Stirn nichts steht; findet sich
    keiner, genügt die halbe Stirn (im Streifen, den ein schmaleres Räumen ließ)."""
    je = max(1, int(r / schritt), len(stellen) // ANFAENGE)
    ring = len(stellen) > 2 and int(stellen[0]) == int(stellen[-1])
    for frei_um in (max(r - REST_RAND, r / 2), r / 2):
        for ab in range(0, len(stellen) - 1, je):
            if ring:
                gerollt = np.roll(stellen[:-1], -ab)
                yield np.append(gerollt, gerollt[0]), frei_um
            else:
                yield stellen[ab:], frei_um


def _strecken(laeufe):
    """Die gefahrenen Läufe [(x, y)] als Strecken (Anfänge (M, 2), Enden (M, 2)) – für _nah_an."""
    anfaenge, enden = [np.zeros((0, 2))], [np.zeros((0, 2))]
    for gx, gy in laeufe:
        if len(gx) > 1:
            punkte = np.column_stack([gx, gy])
            anfaenge.append(punkte[:-1])
            enden.append(punkte[1:])
    return np.concatenate(anfaenge), np.concatenate(enden)


def _nah_an(qx, qy, strecken, weit):
    """Je Punkt (qx, qy): liegt er höchstens `weit` von einer der `strecken` ((Anfänge (M, 2),
    Enden (M, 2)) – die gefahrenen Bahnen als Linienzüge)?"""
    qx, qy = np.asarray(qx, dtype=float), np.asarray(qy, dtype=float)
    nah = np.zeros(len(qx), dtype=bool)
    a, b = strecken
    if not len(a):
        return nah
    d = b - a
    laenge2 = np.maximum((d * d).sum(axis=1), 1e-12)
    for von in range(0, len(qx), 128):
        px = qx[von : von + 128, None] - a[None, :, 0]
        py = qy[von : von + 128, None] - a[None, :, 1]
        t = np.clip((px * d[None, :, 0] + py * d[None, :, 1]) / laenge2[None, :], 0.0, 1.0)
        dx, dy = px - t * d[None, :, 0], py - t * d[None, :, 1]
        nah[von : von + 128] = (dx * dx + dy * dy <= weit * weit).any(axis=1)
    return nah


def _einheit(dx, dy):
    laenge = math.hypot(dx, dy)
    return (dx / laenge, dy / laenge) if laenge > 0 else (1.0, 0.0)


def _lauf(
    st,
    d,
    segmente,
    proben,
    stellen,
    hinten,
    lage,
    vorige,
    geraeumt,
    huelle,
    ziel,
    w,
    r,
    r_ein,
    gerade,
    schritt,
    mit_stand=None,
    am_engpass=False,
    k=None,
    frei_um=0.0,
    anders=None,
):
    """Ein Lauf: Eilgang über den Anfang, hinab – in der Luft senkrecht, im Material über die
    Rampe –, tangential hinein, die Bahn, tangential heraus, hinauf. `geraeumt`: (von, bis) –
    so nah und so fern von der Wand haben die Bahnen davor diese Lage schon geräumt; mit
    `mit_stand` (Materialstand) dazu, was die Operationen davor weggenommen haben. `anders`: Hier
    beginnt er nicht am Anfang, sondern wo unter einer Scheibe mit diesem Radius nichts steht
    (_anders_anfangen). Falsch: nichts gefahren – unter dem Anfang steht noch alles voll."""
    x, y = proben.x[stellen], proben.y[stellen]
    geschlossen = len(stellen) > 2 and int(stellen[0]) == int(stellen[-1])
    p0 = (float(x[0]), float(y[0]))
    p1 = (float(x[-1]), float(y[-1]))
    t0 = _einheit(x[1] - x[0], y[1] - y[0])
    t1 = _einheit(x[-1] - x[-2], y[-1] - y[-2])

    # Hinein und heraus nicht näher an eine Wand als die Bahn selbst darf: beim Schruppen
    # Radius + Aufmaß, beim Schlichten der Radius (die Hüllfläche sieht diese Wände nicht) –
    # und nicht näher, als die Bahn an ihren Enden ohnehin ist: An einer Ecke, wo eine offene
    # Wand auf eine höhere trifft, liegt der Versatz am Ende ein paar Hundertstel näher an der
    # Ecke als am Rest; sonst fände das Einfahren dort nie Platz (Testteil, die Stufenwand an
    # der Inselkante: drei Rampen von 194 mm statt eines Bogens, P-2026-10-03-34).
    mindest = min(d, r + max(w.aufmass, 0.0)) - WAND_SPIEL
    an_den_enden = huelle.abstand_zur_wand(np.array([p0[0], p1[0]]), np.array([p0[1], p1[1]]), lage)
    mindest = min(mindest, float(an_den_enden.min()) - GLEICH)

    spiel = WAND_SPIEL + (2 * schritt) ** 2 / (8 * r)  # wie in _bahnen

    def frei(qx, qy):
        return (
            bool(huelle.erlaubt(qx, qy, lage, ziel).all())
            and bool((huelle.abstand_zur_wand(qx, qy, lage) >= mindest).all())
            and not huelle.zu_nah(qx, qy, lage, r - spiel, r - GERADE_SPIEL, huelle.schutz).any()
        )

    def anfang_frei(qx, qy):
        return frei(qx, qy) and st.feld.hoch(float(qx[0]), float(qy[0]), anders) <= lage + MATERIAL

    ein = _anfahrt(
        p0, t0, r_ein, gerade, frei if anders is None else anfang_frei, hinein=True,
        frei_rechts=not w.gleichlauf,
    )  # fmt: skip
    aus = _anfahrt(p1, t1, r_ein, gerade, frei, hinein=False, frei_rechts=not w.gleichlauf)
    start = ein.aussen if ein is not None else p0
    rest = st.grosser is not None and st.feld is not None
    if anders is not None and st.feld.hoch(start[0], start[1], anders) > lage + MATERIAL:
        return False
    if rest and st.feld.hoch(start[0], start[1], frei_um) > lage + REST_BODEN:
        return False
    reichweite = d + (ein.r_e + ein.laenge_gerade if ein is not None else 0.0)
    # Wie nah kommt die Stirn am Einfahrpunkt der Wand – gemessen, nicht geschätzt: In einer
    # kleinen runden Bohrung biegt das Einfahren zur Wand zurück, und der Eilgang hinab streifte
    # den Ring, den die Bahn erst noch nimmt (vom Prüfstand gefunden, P-2026-10-01-29).
    abstand = float(huelle.abstand_zur_wand(np.array([start[0]]), np.array([start[1]]), lage)[0])
    nah = min(abstand, reichweite) - r
    frei_von, frei_bis = geraeumt
    material = (
        vorige > lage + GLEICH
        and bool(_im_rohteil(np.array([start[0]]), np.array([start[1]]), w.rohteil, r)[0])
        and (reichweite + r > frei_bis + GLEICH or nah < frei_von - GLEICH)
        # Mit der Breite steht weiter weg von der Wand nichts mehr: Dort taucht er im Freien ein.
        and (w.breite <= 0 or nah < w.breite - GLEICH)
        # Restmaterial: Es ist nachgesehen, unter der Stirn steht höchstens das Aufmaß an der Wand.
        and not (rest and frei_um >= r - REST_RAND)
    )
    if anders is not None:
        material = False
    oben_hier = vorige if material else lage
    if rest or anders is not None:
        # Streift die Stirn am Rand etwas, dort hinab im Vorschub, nicht im Eilgang.
        oben_hier = max(oben_hier, st.feld.hoch(start[0], start[1], r - FELD_RAND))
    if mit_stand is not None and material:
        # Steht unter der Stirn (eine Zelle weiter) nichts mehr über der Lage, taucht er dort
        # senkrecht ein; sonst endet der Eilgang über dem höchsten Material unter ihr.
        ms = mit_stand.stand
        if ms.hoechste_bei(start[0], start[1], r + ms.schritt) <= lage + MATERIAL:
            material, oben_hier = False, lage
        else:
            oben_hier = max(oben_hier, ms.hoechste_bei(start[0], start[1], r))

    nachsehen = st.feld is not None and st.grosser is None

    def luft_bei(qx, qy, rand):
        """Je Punkt: steht dort (die Stirn mit Radius `rand`) nichts mehr über der Lage?"""
        luft = ~_im_rohteil(qx, qy, w.rohteil, max(rand, 2 * GLEICH))  # 0: der Punkt
        dq = huelle.abstand_zur_wand(qx, qy, lage)
        im_band = (dq - rand >= frei_von - GLEICH) & (dq + rand <= frei_bis + GLEICH)
        if st.nur_gefahren is not None and im_band.any():
            # Im Band der Schruppversätze, aber nur, wo sie dort auch gefahren sind: Hinter einer
            # Insel dicht vor der Wand kommen sie nicht hin – die Einfahrt des Schlichtzugs nahm
            # dort Luft an und fuhr im Eilgang bis 2 mm über die Lage, über 14 mm Rohteil (B-030,
            # Sicherheitsprüfung vom 2026-11-13).
            # Geräumt ist, was eine Schruppbahn mit ihrem Radius überstrichen hat (zwischen zwei
            # Versätzen überdecken sich ihre Kreise) – dazu das Aufmaß, das der Schlichtzug selbst
            # nimmt. Gemessen zur Bahn (Strecken), nicht zu ihren Proben: Ein Zuschlag für deren
            # Abstand ließe einen Reststreifen unter 1 mm als Luft gelten.
            weit = max(r - rand, 0.0) + max(w.aufmass, 0.0) + GLEICH
            im_band &= _nah_an(qx, qy, st.nur_gefahren, weit)
        elif nachsehen and st.schruppt and im_band.any():
            # Beim Schruppen ebenso: Neben einer Insel fallen Läufe weg. Unter der ganzen Stirn sagt
            # es das Feld – mehrere Bahnen zusammen machen sie frei –, je Punkt die Bahnen selbst.
            if rand > 0:
                im_band &= np.array(
                    [st.feld.hoch(x, y, max(rand - FELD_RAND, rand / 2)) <= lage + MATERIAL
                     for x, y in zip(qx, qy, strict=True)]
                )  # fmt: skip
            else:
                im_band &= _nah_an(qx, qy, _strecken(st.gefahren), r + LUFT_SPIEL)
        luft |= im_band
        if mit_stand is not None:
            ms = mit_stand.stand
            luft |= np.array(
                [ms.hoechste_bei(x, y, rand + ms.schritt) <= lage + MATERIAL
                 for x, y in zip(qx, qy, strict=True)]
            )  # fmt: skip
        return luft

    # Sagt der Versatz „geräumt“, steht dort aber doch noch etwas (_Feld), geht es wie im Material
    # hinab: Helix oder Rampe, sonst gar nicht.
    rand = FELD_RAND if w.breite <= 0 else max(w.breite, REST_RAND)  # so viel steht an der Wand
    innen = max(r - rand, r / 2)
    im_vollen = False
    if nachsehen and not material:
        if anders is not None:
            innen = anders
        im_vollen = st.feld.hoch(start[0], start[1], innen) > lage + MATERIAL
        if im_vollen:
            material, oben_hier = True, vorige
        else:  # Am Rand streift die Stirn vielleicht etwas: dort im Vorschub, nicht im Eilgang.
            hoch = st.feld.hoch(start[0], start[1], r - FELD_RAND)
            oben_hier = max(oben_hier, hoch if hoch > lage + MATERIAL else lage)
    neben = None
    if material:
        # Steht die Stirn am Anfang nur zum Teil im Material (am Rand des Rohteils, neben dem
        # schon Geräumten): daneben in der Luft hinab und quer hinein – nicht im Kreis außerhalb
        # des Rohteils hinab (Manuel, 2026-10-12, am Ring: „du bist hier auserhalb vom rohteil
        # ... warum zirkulierst du da nach unten“; T4 streifte das Rohteil dort mit 0,3 mm) – nur,
        # wenn der Weg quer hinein und das Einfahren die Last halten (_haelt_last).
        neben = _luft_daneben(start, r, frei, luft_bei)
        if neben is not None and not _haelt_last(
            _einfahrweg(neben, start, ein, (x, y), 2 * r), None, 0.0, r, w.zeilenabstand, luft_bei
        ):
            neben = None
        if nachsehen and neben and st.feld.hoch(*neben, r - FELD_RAND) > lage + MATERIAL:
            neben, im_vollen = None, True
        if neben is not None:
            material, oben_hier = False, lage
        elif nachsehen:
            # Fiel der Lauf auf der Lage darüber weg, steht es hier höher als sie.
            hoch = st.feld.hoch(start[0], start[1], innen)
            if hoch > vorige + MATERIAL:
                vorige = hoch
                oben_hier = max(oben_hier, vorige)
    helix = _helix_radius(start, r, frei) if material else None
    if helix is not None and nachsehen:
        hoch = st.feld.hoch(start[0], start[1], helix + innen)  # auch unter ihrem ganzen Kreis
        if hoch > vorige + MATERIAL:
            vorige = hoch
            oben_hier = max(oben_hier, vorige)
    if (
        material
        and (am_engpass or im_vollen)
        and helix is None
        and not geschlossen
        and not _rampe_reicht(ein, x, y, vorige - lage, w)
    ):
        # Ins Material, ohne Platz für eine Helix, offen, zu kurz für eine Rampe in eine Richtung
        # – die Rampe ginge im Zickzack hin und her (Manuel, 2026-10-18: „alle Zickzack einfahren
        # weg“) –, und gleich daneben passt der Fräser nicht weiter (`am_engpass`, _Huelle
        # .zu_nah): Dort steht, was schon das Schruppen nicht erreichte (an Manuels Ring von vorn
        # die Kerben, die zur Bohrung hin schmaler werden als Ø 10). Der Lauf fällt weg; was
        # stehen bleibt, zeigt das Abfahren. Ein Schrupplauf mitten im Material fällt nie weg:
        # Sonst nähme der nächste mehr als ae. Die Kontur versucht es mit einem anderen Anfang.
        if st.grosser is None:
            return False
        st.ausgelassen.append((x, y, lage))
        return True
    # So viele Male fährt die Rampe (vb._rampe) höchstens hin und her, dann ginge es senkrecht hinab.
    pendelt = vb.RAMPE_HOECHSTENS * len(stellen) / (len(stellen) - 1)
    if (
        material
        and nachsehen
        and helix is None
        and not geschlossen
        and not _rampe_reicht(ein, x, y, (vorige - lage - REST_BODEN) / pendelt, w)
        and st.feld.hoch(start[0], start[1], r / 2) > lage + MATERIAL
    ):
        # Ein Lauf, der kaum mehr als ein Punkt ist (0,08 mm neben der Ecke einer Insel): Die Rampe
        # pendelte 400-mal und ging dann doch senkrecht hinab, 8 mm ins Volle (2026-12-26).
        return False
    if (
        material
        and geschlossen
        and helix is None
        and _wendel_senkrecht(proben, stellen)
        and (
            w.nur_wo is not None
            or (nachsehen and st.feld.hoch(start[0], start[1], r / 2) > lage + MATERIAL)
        )
    ):
        # Restmaterial in einer geschlossenen Kontur, die kaum größer ist als der Fräser (eine
        # Bohrung, die der große nicht erreichte): Für die Helix ist kein Platz, die Wendel ginge
        # senkrecht hinab (_wendel) – an platte_langloecher tauchte der Ø 6 in einer Bohrung Ø 6,6
        # 10 mm senkrecht ins Volle (Durchsicht 2026-11-28). Wie offen am Engpass: Der Lauf fällt
        # weg, die Bohrung ist Sache des Bohrens; was stehen bleibt, zeigt das Abfahren. Ebenso die
        # Kontur selbst, wenn unter der Mitte des Fräsers noch etwas steht (vorgebohrt fährt sie).
        if st.grosser is None:
            return False
        st.ausgelassen.append((x, y, lage))
        return True
    st.gefahren.append((np.asarray(x, dtype=float), np.asarray(y, dtype=float)))
    if st.schlichtzug:
        st.geschlichtet.append((lage, st.gefahren[-1]))
    mitte = start
    if helix is not None and not _haelt_last(
        _einfahrweg(mitte, start, ein, (x, y), 2 * r),
        mitte,
        helix + r,
        r,
        w.zeilenabstand,
        luft_bei,
    ):
        # Nach der Helix fährt die Stirn auf der Lage zum Anfang und das Einfahren entlang; ginge
        # das durch Material, das sie nicht gebohrt hat, schnitte sie dort in voller Breite
        # (Prüfstand, Tasche: 12 mm, seit P-2026-10-12-162) – dann die Rampe längs der Bahn
        # (Manuel: „wenns irgendwie geht auf eine Helix“; Grundsatz: nie in voller Breite).
        bisher, helix = helix, None
        if (
            geschlossen
            and _wendel_senkrecht(proben, stellen)
            and (st.feld is None or st.feld.hoch(p0[0], p0[1], r / 2) > lage + MATERIAL)
        ):
            # Der innerste Ring einer runden oder quadratischen Tasche ist oft nur ein Punkt: Längs
            # der Bahn ginge es senkrecht hinab, mit Ø 12 in der Tasche 43 × 43 14 mm ins Volle
            # (2026-12-26). Dann die Helix gleich auf der Bahn, ohne Einfahren: Ihr Loch deckt den
            # Ring. Ist dort kein Platz, bleibt sie am Anfang des Einfahrens.
            helix = _helix_radius(p0, r, frei)
            if helix is None:
                helix = bisher
            else:
                start, mitte, ein = p0, p0, None
                if st.feld is not None:
                    vorige = max(vorige, st.feld.hoch(start[0], start[1], helix + r / 2))
                    oben_hier = max(oben_hier, vorige)
    hinab = neben if neben is not None else start
    punkte = st.punkte
    punkte.append(bn.Punkt(True, hinab[0], hinab[1], w.sicher))
    knapp = min(w.sicher, oben_hier + w.sicherheit)
    if knapp < w.sicher - GLEICH:
        punkte.append(bn.Punkt(True, hinab[0], hinab[1], knapp))
    laenge = 0.0
    if helix is not None:
        # Eine Helix statt der Rampe im Zickzack (Manuel, 2026-10-12: „selbst da würde ich wenns
        # irgendwie geht auf eine helix setzten“; Spezifikation Strategien, Abschnitt 5) – ab dem
        # höchsten Material unter ihrem Kreis (Materialstand), nicht von der vorigen Lage durch
        # die Luft, die die Operationen davor schon geräumt haben (Manuels Ring: 1,9 m Helix in
        # den vom Planfräsen geräumten Nuten).
        oben_helix = _oben_unter_helix(mit_stand, mitte, helix, r, vorige, lage)
        laenge += _helix_hinab(
            punkte, mitte, helix, min(knapp, oben_helix + w.sicherheit), oben_helix, lage, w
        )
        if mitte is not start:  # aus dem Loch zum Anfang
            punkt = bn.Punkt(False, start[0], start[1], lage)
            laenge += bn.weg(punkte[-1], punkt)
            punkte.append(punkt)
    elif material and geschlossen:
        # Eine geschlossene Kontur (Bohrung, Tasche, Platte rundum): auf der vorigen Lage an die
        # Kontur, dann in Fahrtrichtung rundum hinab – eine Wendel längs der Kontur, nie hin und
        # her (Manuel, 2026-10-16: „das auch wirklich alle zickzack fahrten weg sind“; am
        # Prüfstand fuhr die Kontur in den Bohrungen 66, in der Tasche 8 Rampen im Zickzack).
        punkte.append(bn.Punkt(False, start[0], start[1], vorige, True))
        if ein is not None:
            laenge += _anfahrt_punkte(punkte, ein, vorige, hinein=True)
            ein = None  # schon auf der Kontur
        # Räumt dieser Umlauf die Tasche erst, je Umlauf nicht tiefer, als der Fräser in voller
        # Breite darf – nicht, wo Bahnen auf dieser Lage oder ein Räumen davor die Mitte schon
        # frei gemacht haben: Dort ginge es unnötig flach durch die Luft.
        je_umlauf = 0.0
        if (
            0 < st.wendel_ap < vorige - lage - GLEICH
            and geraeumt == (math.inf, 0.0)
            and _steht_breit(mit_stand, lage + st.wendel_ap, x, y, r, w.zeilenabstand)
        ):
            je_umlauf = st.wendel_ap
        laenge += _wendel(punkte, segmente, proben, stellen, lage, vorige, w, r, je_umlauf)
    elif material:
        punkte.append(bn.Punkt(False, start[0], start[1], vorige, True))  # bis ans Material
        laenge += _rampe(punkte, ein, x, y, lage, vorige, w, schritt)
    else:
        punkte.append(bn.Punkt(False, hinab[0], hinab[1], lage, True))
        if neben is not None:  # quer hinein zum Anfang
            punkt = bn.Punkt(False, start[0], start[1], lage)
            laenge += bn.weg(punkte[-1], punkt)
            punkte.append(punkt)
    i_ein = len(punkte)
    if ein is not None:
        laenge += _anfahrt_punkte(punkte, ein, lage, hinein=True)
    i_kreis = len(punkte)
    laenge += _bahnpunkte(punkte, segmente, proben, stellen, lage, hinten, w.austritt, r)
    i_aus = len(punkte)
    if aus is not None:
        laenge += _anfahrt_punkte(punkte, aus, lage, hinein=False)
    # Der Schlichtkreis, nicht ein Schrupp- oder Aufmaßzug – auch der, der einen Rest stehen lässt
    # (Konturwerte.rest): Er ist der erste von zwei gleichen Schnitten, und nach ihm wird gemessen.
    # Bis 0.464 fuhr er als Mitte mit dem Nennradius, erst der zweite mit G41: Der Messzyklus
    # stellte den zweiten nach einem Schnitt nach, der auf den Verschleiß gar nicht hörte
    # (Tasche 60 mit einem 0,02 kleineren Fräser: 60,04, am vierten Teil 60,16).
    if w.korrektur and (st.schlichtzug or abs(d - r) < GLEICH):
        if (
            k is not None
            and k.geschlossen
            and geschlossen
            and ein is not None
            and aus is not None
            and not material
            and neben is None
            and i_kreis > i_ein
            and len(punkte) > i_aus
        ):
            _korrektur(punkte, r, i_ein, i_kreis, i_aus, w.gleichlauf)
        if i_aus > i_kreis and not punkte[i_ein].notiz:
            import dataclasses

            punkte[i_kreis] = dataclasses.replace(punkte[i_kreis], notiz=bn.KOMP_OHNE)
    letzter = punkte[-1]
    punkte.append(bn.Punkt(True, letzter.x, letzter.y, w.sicher))
    st.laenge += laenge
    st.bahnen += 1
    return True


def _korrektur(punkte, r, i_ein, i_kreis, i_aus, gleichlauf):
    """Der Schlichtkreis für die Radiuskorrektur der Steuerung (Konturwerte.korrektur): je Satz
    die Kontur des Teils als Notiz – jedes Stück der Mittelpunktbahn um `r` zum Material hin
    zurück (eine Gerade parallel, ein Bogen um dieselbe Mitte; der Bogen um eine Außenecke fällt
    auf die Ecke zusammen). Stoßen zwei Geraden nicht tangential aneinander (eine Innenecke, deren
    Rundung kleiner ist als der Fräser), gilt ihr Schnitt – die scharfe Ecke, um die die
    Steuerung dieselbe Mitte fährt; nie die kleine Rundung (Alarm „Radius zu klein“). Geht es
    anders nicht auf: keine Notiz, der Kreis bleibt die Mitte.
    „KOMP ANFANG G41|G42 X Y“ vor dem Einfahren (der erste Punkt der Kontur), „KOMP X Y [I J
    G2|G3]“ je Satz (I J: die Mitte des Bogens, absolut), „KOMP ENDE X Y“ vor dem Ausfahren (sein
    Ende – dorthin mit G40). Material rechts (Gleichlauf, M3): das Werkzeug links – G41."""
    import dataclasses

    stuecke = []  # [(Anfang, Ende, Mitte oder None, Uhrzeiger)] der Kontur
    vorher = punkte[i_kreis - 1]
    for i in range(i_kreis, i_aus):
        p = punkte[i]
        a, b = (vorher.x, vorher.y), (p.x, p.y)
        if p.bogen is None:
            t = _einheit(b[0] - a[0], b[1] - a[1])
            n = (t[1], -t[0]) if gleichlauf else (-t[1], t[0])  # zum Material
            stuecke.append(
                ((a[0] + r * n[0], a[1] + r * n[1]), (b[0] + r * n[0], b[1] + r * n[1]), None, None)
            )
        else:
            mx, my, uhrzeiger = p.bogen
            r_a = math.hypot(a[0] - mx, a[1] - my)
            if r_a < NAH:
                return
            u = ((a[0] - mx) / r_a, (a[1] - my) / r_a)
            t = (u[1], -u[0]) if uhrzeiger else (-u[1], u[0])
            n = (t[1], -t[0]) if gleichlauf else (-t[1], t[0])
            r_k = r_a + r if n[0] * u[0] + n[1] * u[1] > 0 else r_a - r
            if r_k < -1e-3:
                return
            r_k = max(r_k, 0.0)
            r_b = math.hypot(b[0] - mx, b[1] - my)
            aa = (mx + (a[0] - mx) * r_k / r_a, my + (a[1] - my) * r_k / r_a)
            bb = (mx + (b[0] - mx) * r_k / r_b, my + (b[1] - my) * r_k / r_b)
            stuecke.append((aa, bb, (mx, my) if r_k > 1e-3 else None, uhrzeiger))
        vorher = p
    # Aneinanderfügen: tangential stimmen die Enden überein; zwei Geraden werden geschnitten.
    for i in range(len(stuecke) - 1):
        a0, e0, m0, u0 = stuecke[i]
        a1, e1, m1, u1 = stuecke[i + 1]
        if math.hypot(e0[0] - a1[0], e0[1] - a1[1]) < 1e-3:
            continue
        if m0 is not None or m1 is not None:
            return  # ein Bogen an einer Ecke: lieber die Mitte
        schnitt = _schnitt(a0, e0, a1, e1)
        if schnitt is None:
            return
        stuecke[i] = (a0, schnitt, m0, u0)
        stuecke[i + 1] = (schnitt, e1, m1, u1)
    if not stuecke:
        return
    seite = "G41" if gleichlauf else "G42"
    c0 = stuecke[0][0]
    punkte[i_ein] = dataclasses.replace(
        punkte[i_ein], notiz=f"KOMP ANFANG {seite} X{c0[0]:.4f} Y{c0[1]:.4f}"
    )
    for i, (_a, e, m, uhrzeiger) in zip(range(i_kreis, i_aus), stuecke, strict=True):
        notiz = f"KOMP X{e[0]:.4f} Y{e[1]:.4f}"
        if m is not None:
            notiz += f" I{m[0]:.4f} J{m[1]:.4f} {'G2' if uhrzeiger else 'G3'}"
        punkte[i] = dataclasses.replace(punkte[i], notiz=notiz)
    ende = punkte[-1]
    punkte[i_aus] = dataclasses.replace(
        punkte[i_aus], notiz=f"KOMP ENDE X{ende.x:.4f} Y{ende.y:.4f}"
    )


def _schnitt(a0, e0, a1, e1):
    """Der Schnitt der Geraden durch a0–e0 und a1–e1 – None, wenn sie (fast) parallel sind."""
    d0 = (e0[0] - a0[0], e0[1] - a0[1])
    d1 = (e1[0] - a1[0], e1[1] - a1[1])
    nenner = d0[0] * d1[1] - d0[1] * d1[0]
    if abs(nenner) < 1e-9 * max(1.0, math.hypot(*d0) * math.hypot(*d1)):
        return None
    s = ((a1[0] - a0[0]) * d1[1] - (a1[1] - a0[1]) * d1[0]) / nenner
    return (a0[0] + s * d0[0], a0[1] + s * d0[1])


def _anfahrt(p, t, r_ein, gerade, frei, hinein, frei_rechts=False):
    """Das Ein- (`hinein`) oder Ausfahren am Punkt `p` der Bahn mit der Fahrtrichtung `t`: der
    Viertelkreis liegt auf der freien Seite – links (Gleichlauf, das Material rechts) oder
    rechts (`frei_rechts`: Gegenlauf) –, die Gerade davor bzw. danach quer von der Wand
    weg. Passt es nicht (`frei` sagt nein), ohne Gerade, dann halb und viertel so groß; None,
    wenn gar nichts passt – dann senkrecht."""
    for qx, qy, masse in _anfahrt_kandidaten(p, t, r_ein, gerade, hinein, frei_rechts):
        if frei(qx, qy):
            return _anfahrt_aus(p, hinein, masse)
    return None


def _anfahrt_kandidaten(p, t, r_ein, gerade, hinein, frei_rechts=False):
    """Die Wege, die _anfahrt der Reihe nach versucht: je (qx, qy, masse) – die Stellen der
    Geraden und des Viertelkreises und was _anfahrt_aus daraus braucht. Einzeln, damit die Suche
    nach einem Eingang (raeumen_bahn._eingang_irgendwo) viele Wege in einer Frage prüfen kann."""
    rechts = (t[1], -t[0]) if frei_rechts else (-t[1], t[0])
    richtung = -1.0 if hinein else 1.0
    for r_e, lang in ((r_ein, gerade), (r_ein, 0.0), (r_ein / 2, 0.0), (r_ein / 4, 0.0)):
        if r_e <= GLEICH:
            continue
        c = (p[0] + rechts[0] * r_e, p[1] + rechts[1] * r_e)
        a = (c[0] + richtung * t[0] * r_e, c[1] + richtung * t[1] * r_e)
        b = (a[0] + rechts[0] * lang, a[1] + rechts[1] * lang)
        xs, ys = list(np.linspace(b[0], a[0], 5)), list(np.linspace(b[1], a[1], 5))
        bogen_x, bogen_y = [], []
        for s in np.linspace(0.0, 1.0, 9):
            ex, ey = _einheit(
                (1 - s) * (a[0] - c[0]) + s * (p[0] - c[0]),
                (1 - s) * (a[1] - c[1]) + s * (p[1] - c[1]),
            )
            bogen_x.append(c[0] + ex * r_e)
            bogen_y.append(c[1] + ey * r_e)
        durch = (bogen_x[4], bogen_y[4])
        yield np.array(xs + bogen_x), np.array(ys + bogen_y), (b, a, c, durch, r_e, lang)


def _einheit_viele(dx, dy):
    """_einheit für viele Richtungen auf einmal – dieselben Zahlen: die Länge je Stelle mit
    math.hypot (numpys hypot ist eine andere Funktion und rundet nicht überall gleich), das
    Teilen in numpy."""
    dx, dy = np.asarray(dx, dtype=float), np.asarray(dy, dtype=float)
    laenge = np.array(list(map(math.hypot, dx.ravel().tolist(), dy.ravel().tolist())))
    laenge = laenge.reshape(dx.shape)
    gut = laenge > 0
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(gut, dx / laenge, 1.0), np.where(gut, dy / laenge, 0.0)


def _linspace_viele(von, nach, anzahl):
    """np.linspace(von[k], nach[k], anzahl) für viele Paare auf einmal, je Zeile eines – dieselben
    Zahlen wie numpy sie je Paar rechnet (Schrittweite mal Nummer plus Anfang, das Ende gesetzt;
    wo die Schrittweite 0 ist, Nummer durch Teile mal Spanne). np.linspace mit Feldern rechnet
    anders, sobald irgendeine Schrittweite 0 ist – deshalb hier je Paar entschieden."""
    teile = anzahl - 1
    nummer = np.arange(0, anzahl, dtype=float)[None, :]
    spanne = (nach - von)[:, None]
    weite = spanne / teile
    werte = np.where(weite == 0, (nummer / teile) * spanne, nummer * weite) + von[:, None]
    werte[:, -1] = nach
    return werte


def _anfahrt_kandidaten_viele(px, py, tx, ty, r_ein, gerade, hinein, frei_rechts=False):
    """Die Wege von _anfahrt_kandidaten für viele Punkte (px, py) mit den Richtungen (tx, ty) auf
    einmal: je Weg, den _anfahrt_kandidaten gibt, ein Paar (x, y) von Feldern (Punkte, 14) – Zeile
    k ist der Weg am Punkt k. Bit für Bit dieselben Zahlen (dieselben Formeln in derselben
    Reihenfolge; test_kern vergleicht sie): für die Suche nach einem Eingang auf einem ganzen
    Ring, die je Stelle rund 110 µs mit dem Bauen dieser Wege verbrachte."""
    rx, ry = (ty, -tx) if frei_rechts else (-ty, tx)
    richtung = -1.0 if hinein else 1.0
    anteil = np.linspace(0.0, 1.0, 9)[None, :]
    rest = 1 - anteil
    wege = []
    for r_e, lang in ((r_ein, gerade), (r_ein, 0.0), (r_ein / 2, 0.0), (r_ein / 4, 0.0)):
        if r_e <= GLEICH:
            continue
        cx, cy = px + rx * r_e, py + ry * r_e
        ax, ay = cx + richtung * tx * r_e, cy + richtung * ty * r_e
        bx, by = ax + rx * lang, ay + ry * lang
        ex, ey = _einheit_viele(
            rest * (ax - cx)[:, None] + anteil * (px - cx)[:, None],
            rest * (ay - cy)[:, None] + anteil * (py - cy)[:, None],
        )
        wege.append(
            (
                np.hstack([_linspace_viele(bx, ax, 5), cx[:, None] + ex * r_e]),
                np.hstack([_linspace_viele(by, ay, 5), cy[:, None] + ey * r_e]),
            )
        )
    return wege


def _anfahrt_aus(p, hinein, masse):
    """Die Anfahrt zu einem Weg aus _anfahrt_kandidaten, der frei ist."""
    b, a, c, durch, r_e, lang = masse
    uhr = bn.im_uhrzeigersinn(a, p, durch) if hinein else bn.im_uhrzeigersinn(p, a, durch)
    return _Anfahrt(b, a, p, c, uhr, r_e, lang)


def _anfahrt_punkte(punkte, an, lage, hinein):
    """Die Sätze des Ein- oder Ausfahrens auf der Lage; gibt die Länge zurück."""
    laenge = 0.0
    if hinein:
        folge = [(an.bogen_punkt, None), (an.bahn_punkt, (an.mitte[0], an.mitte[1], an.uhr))]
    else:
        folge = [(an.bogen_punkt, (an.mitte[0], an.mitte[1], an.uhr)), (an.aussen, None)]
    for (px, py), bogen in folge:
        punkt = bn.Punkt(False, px, py, lage, bogen=bogen)
        if bn.weg(punkte[-1], punkt) < 1e-9:
            continue
        laenge += bn.weg(punkte[-1], punkt)
        punkte.append(punkt)
    return laenge


HELIX_PROBEN = 24  # so viele Punkte auf dem Kreis prüft _helix_radius
LAST_PROBEN = 12  # so viele Punkte je Kreis prüft _haelt_last
EINFAHRWEG_SCHRITT = 0.5  # mm – so dicht tastet _haelt_last den Einfahrweg ab
LUFT_ANTEIL = 1 / 3  # so viel des Umfangs am Anfang muss in Luft sein für _luft_daneben


def _oben_unter_helix(mit_stand, mitte, radius, r, vorige, lage):
    """Bis wohin unter der Helix um `mitte` (die Stirn mit Radius `r` auf ihrem Kreis) noch
    Material steht – höchstens die vorige Lage; ohne Materialstand die vorige Lage."""
    if mit_stand is None:
        return vorige
    ms = mit_stand.stand
    winkel = np.linspace(0.0, 2 * math.pi, 8, endpoint=False)
    hoehen = [ms.hoechste_bei(mitte[0], mitte[1], r + ms.schritt)]
    hoehen += [
        ms.hoechste_bei(
            mitte[0] + radius * math.cos(t), mitte[1] + radius * math.sin(t), r + ms.schritt
        )
        for t in winkel
    ]
    return min(vorige, max(max(hoehen), lage + MATERIAL))


def _einfahrweg(von, start, ein, bahn=None, weiter=0.0, schritt=EINFAHRWEG_SCHRITT):
    """Die Punkte (x, y), über die die Mitte auf der Lage fährt: von `von` zum Anfang `start`,
    dann das Einfahren `ein` (die Gerade, der Bogen) bis auf die Bahn und auf ihr (`bahn`: x, y)
    noch `weiter` mm – je höchstens `schritt` mm auseinander."""
    stuecke = [(von, start)]
    if ein is not None:
        stuecke.append((ein.aussen, ein.bogen_punkt))
    xs, ys = [], []
    for a, b in stuecke:
        n = max(1, int(math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / schritt)))
        for i in range(n + 1):
            xs.append(a[0] + (b[0] - a[0]) * i / n)
            ys.append(a[1] + (b[1] - a[1]) * i / n)
    if ein is not None:
        bogen = _Bogen(ein.bogen_punkt, ein.bahn_punkt, ein.mitte, ein.uhr)
        n = max(1, int(math.ceil(bogen.laenge / schritt)))
        for i in range(1, n + 1):
            px, py = bogen.bei(i / n)
            xs.append(px)
            ys.append(py)
    if bahn is not None and weiter > 0:
        bx, by = bahn
        gefahren = 0.0
        for i in range(1, len(bx)):
            a, b = (float(bx[i - 1]), float(by[i - 1])), (float(bx[i]), float(by[i]))
            lang = math.hypot(b[0] - a[0], b[1] - a[1])
            n = max(1, int(math.ceil(lang / schritt)))
            for j in range(1, n + 1):
                xs.append(a[0] + (b[0] - a[0]) * j / n)
                ys.append(a[1] + (b[1] - a[1]) * j / n)
            gefahren += lang
            if gefahren >= weiter:
                break
    return np.array(xs), np.array(ys)


def _haelt_last(weg, bohr_mitte, bohr_radius, r, ae, luft_bei):
    """Hält die Stirn auf dem Weg (`weg`: x, y) die Last? Material darf sie nur in ihrem äußeren
    Ring treffen, höchstens bahn.LAST_DAUERND · ae tief – innen nichts, außer im gebohrten Loch
    (`bohr_mitte`, `bohr_radius`; None: keins) oder wo `luft_bei` Luft sagt."""
    innen = r - bn.LAST_DAUERND * ae
    if innen <= GLEICH:
        return True
    wx, wy = weg
    winkel = np.linspace(0.0, 2 * math.pi, LAST_PROBEN, endpoint=False)
    rx = np.concatenate(([0.0], innen * np.cos(winkel), 0.5 * innen * np.cos(winkel)))
    ry = np.concatenate(([0.0], innen * np.sin(winkel), 0.5 * innen * np.sin(winkel)))
    qx = (wx[:, None] + rx[None, :]).ravel()
    qy = (wy[:, None] + ry[None, :]).ravel()
    frei = np.zeros(len(qx), dtype=bool)
    if bohr_mitte is not None:
        frei |= np.hypot(qx - bohr_mitte[0], qy - bohr_mitte[1]) <= bohr_radius - GLEICH
    rest = ~frei
    if rest.any():
        frei[rest] = luft_bei(qx[rest], qy[rest], 0.0)
    return bool(frei.all())


def _luft_daneben(start, r, frei, luft_bei):
    """Ein Punkt bis zwei Fräserradien neben `start`, an dem die ganze Stirn in der Luft steht
    (`luft_bei(x, y, Radius)`) und von dem der Weg quer zu `start` frei ist (`frei(x, y)`) – nur,
    wenn am Anfang wenigstens LUFT_ANTEIL des Umfangs in der Luft liegt (sonst würde quer hinein
    ein Stoß in voller Breite: dann die Helix). None, wenn keiner passt."""
    winkel = np.linspace(0.0, 2 * math.pi, HELIX_PROBEN, endpoint=False)
    umfang = luft_bei(start[0] + r * np.cos(winkel), start[1] + r * np.sin(winkel), 0.0)
    if np.mean(umfang) < LUFT_ANTEIL:
        return None
    for weite in (0.5 * r, r, 1.5 * r, 2 * r):
        qx = start[0] + weite * np.cos(winkel)
        qy = start[1] + weite * np.sin(winkel)
        luft = luft_bei(qx, qy, r)
        for i in np.flatnonzero(luft):
            anzahl = max(2, int(math.ceil(weite / 0.25)) + 1)
            wx = np.linspace(qx[i], start[0], anzahl)
            wy = np.linspace(qy[i], start[1], anzahl)
            if frei(wx, wy):
                return (float(qx[i]), float(qy[i]))
    return None


def _helix_radius(mitte, r, frei):
    """Der Radius der Helix um `mitte` (die Mitte des Fräsers läuft darauf), wenn der Kreis
    überall frei ist (`frei(x, y)`: nicht ins Teil, weit genug von der Wand) – wie beim Bohrung
    fräsen bohrung_bahn.KERN_ANTEIL des Fräserradius, sonst die Hälfte; None, wenn keiner passt."""
    from . import bohrung_bahn as bb

    winkel = np.linspace(0.0, 2 * math.pi, HELIX_PROBEN, endpoint=False)
    for anteil in (bb.KERN_ANTEIL, bb.KERN_ANTEIL / 2):
        radius = anteil * r
        qx = mitte[0] + radius * np.cos(winkel)
        qy = mitte[1] + radius * np.sin(winkel)
        if frei(qx, qy):
            return radius
    return None


def _helix_hinab(punkte, mitte, radius, knapp, oben, lage, w):
    """Über dem Material auf den Kreis, bis ans Material, in der Helix (bohrung_bahn._helix, mit
    dem Eintauchwinkel) hinab auf die Lage, zurück in die Mitte. Gibt die Länge zurück."""
    from . import bohrung_bahn as bb

    uhr = not w.gleichlauf
    anfang = (mitte[0] + radius, mitte[1])
    punkte.append(bn.Punkt(True, anfang[0], anfang[1], knapp))
    punkt = bn.Punkt(False, anfang[0], anfang[1], oben, True)
    laenge = bn.weg(punkte[-1], punkt)
    punkte.append(punkt)
    steigung = max(
        2 * math.pi * radius * math.tan(math.radians(max(w.eintauchwinkel, 0.1))), bb.MIN_STEIGUNG
    )
    stueck, _winkel, _umlaeufe = bb._helix(punkte, mitte, radius, 0.0, oben, lage, steigung, uhr)
    laenge += stueck
    punkt = bn.Punkt(False, mitte[0], mitte[1], lage)
    laenge += bn.weg(punkte[-1], punkt)
    punkte.append(punkt)
    return laenge


# So klein darf die Schleife der Kontur (ihr Radius: Umfang / 2π) für die Wendel höchstens sein
# – sonst geht es senkrecht hinab (Eintauchen): Am Testteil (Dreieckstasche, Ø 12 mit 0,2 mm
# Spiel) kreiste die Kontur 57-mal auf einem Dreieck von 0,35 mm Seite 5 mm hinab – ein Wackeln,
# kein Weg (der Prüfstand zählte eine Kehre). Die Wendel selbst ist nicht langsamer, je kleiner
# die Schleife: Ihr Weg ist Tiefe ÷ tan(Eintauchwinkel), und an der Wand einer Bohrung schneidet
# sie dabei – darum nur ein kleines Maß (nicht ein Zehntel des Durchmessers: In Bohrungen bis
# Ø 14,4 mit Ø 12 fuhr die Kontur dann durch das gebohrte Loch hinab, am Prüfstand 12 statt 9 %
# Luft).
WENDEL_MIN_RADIUS = 0.5  # mm


def _wendel_senkrecht(proben, stellen):
    """Ginge die Wendel (_wendel) über den Lauf `stellen` senkrecht hinab – ist die Kontur
    kürzer als ein Kreis mit WENDEL_MIN_RADIUS?"""
    idx = [int(i) for i in stellen]
    if len(idx) < 3:
        return True
    umfang = float(np.sum(np.hypot(np.diff(proben.x[idx]), np.diff(proben.y[idx]))))
    return umfang < WENDEL_MIN_RADIUS * 2.0 * math.pi


def _wendel(punkte, segmente, proben, stellen, lage, vorige, w, r, je_umlauf=0.0):
    """Hinab längs der geschlossenen Kontur (der Lauf `stellen`; die letzte Stelle ist die erste)
    in ihrer Fahrtrichtung, mit dem Eintauchwinkel, rundum, bis die Lage erreicht ist – dann auf
    ihr weiter bis zum Anfang. Nie zurück. Je Segmentgrenze ein Satz wie in _bahnpunkte, ein Bogen
    als Bogen mit fallendem Z (eine Wendel): Über die Abtastpunkte als Geraden hielt die Maschine
    in einer kleinen Bohrung an jeder Ecke (am Prüfstand 2185 Halte). `je_umlauf` > 0: höchstens
    so tief je Umlauf, dafür flacher (Konturwerte.wendel_ap). Gibt die Länge zurück."""
    steil = math.tan(math.radians(w.eintauchwinkel if w.eintauchwinkel > 0 else vb.EINTAUCHWINKEL))
    x, y, seg = proben.x, proben.y, proben.segment
    idx = [int(i) for i in stellen]
    m = len(idx) - 1
    stuecke = np.hypot(np.diff(x[idx]), np.diff(y[idx]))
    laenge = 0.0
    if m < 2 or _wendel_senkrecht(proben, stellen):
        punkt = bn.Punkt(False, float(x[idx[0]]), float(y[idx[0]]), lage, True)  # senkrecht
        laenge += bn.weg(punkte[-1], punkt)
        punkte.append(punkt)
        return laenge
    if je_umlauf > 0:
        steil = min(steil, je_umlauf / float(stuecke.sum()))
    hoehe = vorige
    unten = False
    pos = 0
    while True:
        weiter = pos + 1
        h, i = idx[pos], idx[weiter]
        satz = seg[i] != seg[h] or weiter == m  # eine Segmentgrenze oder der Anfang
        if not unten:
            hoehe -= steil * float(stuecke[pos])
            if hoehe <= lage + GLEICH:
                hoehe, unten, satz = lage, True, True  # unten: hier ein Satz
        if satz:
            punkt = bn.Punkt(
                False, float(x[i]), float(y[i]), hoehe, bogen=segmente[int(seg[h])].bogen
            )
            if bn.weg(punkte[-1], punkt) > 1e-9:
                laenge += bn.weg(punkte[-1], punkt)
                punkte.append(punkt)
        pos = weiter % m
        if unten and pos == 0:
            return laenge


def _rampe_reicht(ein, x, y, tiefe, w):
    """Kommt die Rampe (_rampe: längs des Einfahrens und der Bahn x, y) um `tiefe` hinab, ohne
    umzukehren?"""
    weg = 0.0
    if ein is not None:
        weg += math.hypot(ein.bogen_punkt[0] - ein.aussen[0], ein.bogen_punkt[1] - ein.aussen[1])
        weg += _Bogen(ein.bogen_punkt, ein.bahn_punkt, ein.mitte, ein.uhr).laenge
    xs, ys = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    weg += float(np.sum(np.hypot(np.diff(xs), np.diff(ys))))
    winkel = w.eintauchwinkel if w.eintauchwinkel > 0 else vb.EINTAUCHWINKEL
    return weg * math.tan(math.radians(winkel)) >= tiefe - GLEICH


def _rampe(punkte, ein, x, y, lage, vorige, w, schritt):
    """Die Rampe ins Material längs des Einfahrens und der Bahn (vierachs_bahn._rampe): hinab
    mit dem Eintauchwinkel, dann auf der Lage zurück zum Anfang. Gibt die Länge zurück."""
    xs, ys = [], []
    if ein is not None:
        for von, nach in ((ein.aussen, ein.bogen_punkt),):
            laenge = math.hypot(nach[0] - von[0], nach[1] - von[1])
            anzahl = max(1, int(math.ceil(laenge / schritt - 1e-9)))
            for i in range(anzahl):
                xs.append(von[0] + (nach[0] - von[0]) * i / anzahl)
                ys.append(von[1] + (nach[1] - von[1]) * i / anzahl)
        bogen = _Bogen(ein.bogen_punkt, ein.bahn_punkt, ein.mitte, ein.uhr)
        anzahl = max(1, int(math.ceil(bogen.laenge / schritt - 1e-9)))
        for i in range(anzahl):
            px, py = bogen.bei(i / anzahl)
            xs.append(px)
            ys.append(py)
    xs.extend(float(v) for v in x)
    ys.extend(float(v) for v in y)
    px, py = np.array(xs), np.array(ys)
    a = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(px), np.diff(py)))])
    if len(a) < 2 or a[-1] <= GLEICH:
        punkt = bn.Punkt(False, float(px[0]), float(py[0]), lage, True)
        punkte.append(punkt)
        return 0.0
    tiefe = np.full(len(a), lage)
    still = np.zeros(len(a))
    laenge = 0.0
    for stelle_a, stelle_z, _phi in vb._rampe(a, tiefe, still, 0, len(a) - 1, vorige, w):
        m = int(np.searchsorted(a, stelle_a))
        m = min(max(m, 0), len(a) - 1)
        punkt = bn.Punkt(False, float(px[m]), float(py[m]), float(stelle_z))
        laenge += bn.weg(punkte[-1], punkt)
        punkte.append(punkt)
    return laenge


def _bahnpunkte(punkte, segmente, proben, stellen, lage, hinten, austritt, r, anteile=None):
    """Die Sätze der Bahn über die Stellen: je Segmentgrenze ein Satz – Gerade oder Bogen (G2/G3)
    –, der letzte bis zum Ende des Laufs. Endet der Lauf, weil das Rohteil endet (`hinten`),
    fahren die letzten 2 R mit dem Austritts-Anteil des Vorschubs. `anteile`: je Probe ein
    Vorschubanteil (≤ 1) – ein Satz fährt mit dem kleinsten seiner Proben. Gibt die Länge
    zurück."""
    x, y, seg = proben.x, proben.y, proben.segment
    langsam_ab = None
    if hinten:
        weg = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x[stellen]), np.diff(y[stellen])))])
        langsam_ab = int(np.flatnonzero(weg[-1] - weg <= 2 * r + GLEICH)[0])
    laenge = 0.0
    satz_ab = 0  # die erste Stelle des laufenden Satzes
    for pos in range(1, len(stellen)):
        i, h = int(stellen[pos]), int(stellen[pos - 1])
        letzte = pos == len(stellen) - 1
        if seg[i] == seg[h] and not letzte and pos != langsam_ab:
            continue
        langsam = langsam_ab is not None and (pos > langsam_ab or langsam_ab == 0)
        anteil = austritt if langsam else 1.0
        if anteile is not None:
            anteil = min(anteil, float(np.min(anteile[stellen[satz_ab : pos + 1]])))
        satz_ab = pos
        punkt = bn.Punkt(
            False,
            float(x[i]),
            float(y[i]),
            lage,
            bogen=segmente[int(seg[h])].bogen,
            anteil=anteil,
        )
        if bn.weg(punkte[-1], punkt) < 1e-9:
            continue
        laenge += bn.weg(punkte[-1], punkt)
        punkte.append(punkt)
    return laenge
