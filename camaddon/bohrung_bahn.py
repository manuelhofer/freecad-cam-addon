# SPDX-License-Identifier: LGPL-2.1-or-later
"""2,5D, die Bahn „Bohrung fräsen“ (W-006 S3g): zylindrische Bohrungen – durchgehend oder mit
Boden – mit einem Schaftfräser, der kleiner ist als sie. Kein Bohrer nötig, jede Größe mit einem
Fräser, und schneller als die Kontur, die jede Bohrung in Versätzen mit eigener Rampe räumt.

- Die Bohrungen (bohrungen()): senkrechte Zylinderflächen, deren Material außen liegt (die
  Normale zeigt zur Achse), ganz herum; durchgehend, wenn unter ihrem Grund kein Material ist.
- Je Bohrung: in einer **Helix** hinab (G2/G3 mit Z, Steigung aus dem Eintauchwinkel des
  Werkzeugs), unten einmal herum, damit der Boden eben ist. Passt der Kern nicht unter den
  Fräser (Bohrung größer als zwei Fräser), dann in Lagen (ap): je Lage die Helix in der Mitte,
  dann **Ringe nach außen** um ae bis an die Wand (Radius + Aufmaß), jeder mit einem Bogen auf
  den nächsten. Zuletzt das **Schlichten**: die Wand bei Radius in einem Zug (höchstens die
  Schneidenlänge je Zug), mit Halbkreisen aus der Mitte hinein und wieder heraus – im
  Gleichlauf (Spindel rechtsdrehend, M3: das Material rechts, in der Bohrung also gegen den
  Uhrzeigersinn, G3).
- Durchgehende Bohrungen fräst er um `tiefer` unter den Grund, damit kein Grat bleibt.
- Die Zeit mit bahn.zeit; die Bohrungen in der Reihenfolge des kürzesten Wegs von einer zur
  nächsten.

Gerechnet in x, y, z des Jobs (bahn.Punkt). Läuft ohne Oberfläche.
"""

import math
from collections import OrderedDict
from dataclasses import dataclass

import numpy as np

from . import bahn as bn
from . import einheiten, shape_caches
from . import formteile as ft
from . import vierachs_bahn as vb
from .sprache import tr

GLEICH = 1e-6
TIEFER = 0.5  # mm – so weit fräst er unter den Grund einer durchgehenden Bohrung
KERN_ANTEIL = 0.9  # vom Fräserradius: so weit außen darf die Helix laufen, und der Kern fällt
MIN_STEIGUNG = 0.05  # mm je Umlauf – flacher wird keine Helix (sonst endlos)
BOGEN_TEILE = 4  # je Umlauf so viele Bögen (G2/G3 mit Z: je ein Viertel)
# × Fräserradius: so weit muss die Helix mindestens aus der Mitte laufen. Darunter ist es keine
# Helix mehr, sondern ein senkrechtes Eintauchen ins Volle: Ø 6,6 × 50 mit dem Ø 6 (0,3 Aufmaß)
# ergab Helixradius 0 – „0 Umläufe“, ein Satz G1 50,5 mm gerade hinab in S235, viermal so tief
# wie die Schneide lang ist (Alltagsteil Prisma, 2026-11-27). So eine Bohrung gehört dem Bohrer
# (zu_klein), mit dem Ø 6 also erst ab Ø 6 + 2 × 0,3 + 2 × 0,6 = Ø 7,8 (1,2 × D plus Aufmaß).
HELIX_MIN = 0.2
ANTEIL_MIN = 0.5  # of the feed: slower the finishing ring never runs (_anteil_schlichten)

# Was unter dem Grund einer Bohrung liegt (durch, Spitze), je Form und Fläche (_unter_gemerkt):
# Der Assistent fragt bei einem Klick dutzendfach nach denselben Bohrungen – am Deckel mit vier
# Löchern 1102-mal je acht isInside, 2,4 s (P-2026-10-11-74). Je Form ihr hashCode ->
# (die Form – festgehalten, damit OpenCascade ihren Speicher keiner anderen gibt –, {Fläche: …}).
_UNTER = OrderedDict()
shape_caches.register(_UNTER)
UNTER_FORMEN = 8


@dataclass(frozen=True)
class Bohrung:
    """Eine zylindrische Bohrung im Teil."""

    name: str  # die Zylinderfläche („Face7“)
    mitte: tuple  # (x, y) der Achse
    radius: float
    z_oben: float  # Oberkante der Wand
    z_unten: float  # Grund der Wand
    durch: bool  # unter dem Grund ist kein Material
    spitze: float = 0.0  # Grad: Unten schließt ein Kegel an wie die Spitze eines Bohrers; 0 nicht
    # Die anderen Flächen derselben Wand („Face8“, …), wenn sie aus Stücken besteht (_teile_der_wand)
    teile: tuple = ()


@dataclass
class Bohrwerte:
    """Was das Bohrungsfräsen braucht; Längen in mm, z nach oben im Job."""

    fraeser_radius: float
    zustellung: float  # ap: höchstens so tief je Lage, wenn der Kern Ringe braucht
    zeilenabstand: float  # ae: so weit rücken die Ringe nach außen
    aufmass: float  # bleibt beim Schruppen an der Wand – fürs Schlichten
    oben: float  # z, wo das Material beginnt (das Rohteil)
    sicher: float  # z für den Eilgang über allem
    aufmass_boden: float = 0.0  # bleibt auf dem Grund einer Sackbohrung
    schlichten: bool = True  # danach die Wand bei Radius in einem Zug
    gleichlauf: bool = True
    tiefer: float = TIEFER  # nur bei durchgehenden Bohrungen
    schneidenlaenge: float = 0.0  # 0: unbekannt – das Schlichten in einem Zug
    sicherheit: float = vb.SICHERHEIT
    eintauchwinkel: float = vb.EINTAUCHWINKEL  # Grad – so steil die Helix
    vorschub: float = 0.0  # mm/min – für die Zeit; 0: 1000
    eintauchen: float = 0.0
    # Bleibt nach dem Schlichtzug an der Wand (mm, 0: auf Maß) – für zwei gleiche Schlichtschnitte
    # mit Messen dazwischen (gangfolge; Manuel, 2026-11-14: „erstes vorschlichten ... dann messsen
    # ... dann vertigschlichten“): der erste mit 0,15, der zweite auf Maß.
    schlichtrest: float = 0.0
    # Nur der Schlichtzug – die Bohrung ist geschruppt (der zweite der zwei gleichen Schnitte, die
    # Leerfahrt): ohne Helix und Ringe, die sonst noch einmal durch die Luft führen (Luftfräsen
    # weg, Manuel). Im Eilgang hinab, so weit der Kern laut Materialstand frei ist – ohne Stand nur
    # mit `kern_frei` (die Leerfahrt hinter ihrer Quelle, die ihn eben geräumt hat).
    nur_schlichten: bool = False
    kern_frei: bool = False
    # × Fräserradius, so weit läuft die Helix mindestens aus der Mitte (HELIX_MIN); die Nut am
    # runden Rohteil (vierachs_planbahn) fräst ihre Bohrungen mit 0 wie bisher.
    helix_min: float = HELIX_MIN
    # Die Stirn des Fräsers (fraeserform.Form); None: ein Schaftfräser mit `fraeser_radius`. Ein
    # Torus- oder Rundplattenfräser lässt in der Achse der Helix einen Zapfen stehen – so hoch,
    # wie seine Stirn bei r_helix steigt (material_oben, _abtragen).
    form: object = None


@dataclass
class Bohrbahn:
    """Ergebnis von planen()."""

    punkte: list  # [bahn.Punkt], der erste ist der Start (Eilgang, oben)
    bohrungen: int
    lagen: int  # über alle Bohrungen
    umlaeufe: float  # Umläufe der Helix, über alle Bohrungen
    z_min: float
    laenge: float  # mm im Vorschub
    zeit: float  # Minuten (bahn.zeit)
    # Die Bohrungen, die kleiner sind als der Fräser (ihre Flächen): Sie bleiben dem Bohrer –
    # die anderen fräst die Bahn trotzdem (Manuels Messspitzenhalter, 2026-10-23: die Ø 8,5 mit
    # dem Ø 6, daneben drei Ø 2,5; bis dahin scheiterte das Ganze an der ersten kleinen).
    zu_klein: tuple = ()
    # Ihre Durchmesser (mm), der Reihe nach – für den Satz an der Operation (bohrung.opExecute):
    # Eine angelegte Operation, die eine Bohrung nicht fräst, sagt es (sonst fehlte sie still).
    zu_klein_durchmesser: tuple = ()


def bohrungen(form, namen=None):
    """[Bohrung] – die senkrechten Zylinderflächen des Teils (nur `namen`, wenn gegeben), deren
    Material außen liegt, ganz herum – auch eine Wand aus mehreren Stücken (_teile_der_wand), dann
    einmal, unter dem Namen des ersten Stücks (die anderen in Bohrung.teile)."""
    import FreeCAD
    import Part

    ergebnis = []
    schon = set()  # Stücke einer Wand, die schon als Bohrung dabei ist
    for nummer, flaeche in ft.mit_namen(form, namen):
        name = f"Face{nummer + 1}"
        if name in schon:
            continue
        flaeche_ = flaeche.Surface
        if not isinstance(flaeche_, Part.Cylinder):
            continue
        achse = flaeche_.Axis
        if abs(abs(achse.z) - 1.0) > 1e-6:
            continue
        u0, u1, v0, v1 = flaeche.ParameterRange
        teile = ()
        if u1 - u0 < 2 * math.pi - 1e-6:
            # Nur ein Stück eines Zylinders: eine Bohrung, wenn die Stücke daneben sie schließen.
            teile = _teile_der_wand(form, flaeche, u1 - u0)
            if teile is None:
                continue
        mitte = flaeche_.Center
        punkt = flaeche.valueAt((u0 + u1) / 2, (v0 + v1) / 2)
        normale = flaeche.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
        zur_achse = FreeCAD.Vector(mitte.x - punkt.x, mitte.y - punkt.y, 0)
        if normale.x * zur_achse.x + normale.y * zur_achse.y <= 0:
            continue  # die Normale zeigt von der Achse weg: ein Zapfen, keine Bohrung
        bb = flaeche.BoundBox
        if _unter_dem_rand(form, mitte, float(flaeche_.Radius), float(bb.ZMax)):
            # Über ihr eine engere Bohrung derselben Achse: eine Ringnut (ringnut_bahn) – von oben
            # käme kein Werkzeug hin; die Helix hätte den Rand darüber bis auf ihren Ø aufgefräst
            # (am Lagersitz Ø 62 mit der Sicherungsringnut Ø 65 bis 0.371.2 so geplant).
            continue
        durch, spitze, kern = _unter_gemerkt(form, name, flaeche, mitte, bb)
        if kern:
            # In der Wand steht bis zum Grund Fertigteil: eine stirnseitige Ringnut (O-Ring-Nut
            # Da 40 / Di 32, 2,5 tief), keine Bohrung. Die Helix hätte die Insel in der Mitte
            # 2,5 mm abgefräst (Alltagsteile Runde 2, 2026-11-28: je 0,04 mm Fräser 4,5 mm³
            # Fertigteil weg, Prüfen bis 2,50 mm blau); die Nut bleibt „Dichtnut hobeln“.
            continue
        z_unten = float(bb.ZMin)
        boden = _grund_unter(form, mitte, float(flaeche_.Radius), z_unten)
        if boden is not None:
            # Darunter eine Ringnut am Grund (ein Freistich): bis auf ihren Boden, als Sackbohrung
            # – sonst bliebe der Kern zwischen Boden und Wand stehen (Ø 20 über dem Freistich
            # Ø 24 × 2: bis 11,5 statt 10), und „Ringnut fräsen“ wartete auf die Bohrung.
            durch, spitze, z_unten = False, 0.0, boden
        ergebnis.append(
            Bohrung(
                name,
                (float(mitte.x), float(mitte.y)),
                float(flaeche_.Radius),
                float(bb.ZMax),
                z_unten,
                durch,
                spitze,
                teile,
            )
        )
        schon.update(teile)
    return ergebnis


def _teile_der_wand(form, flaeche, bogen):
    """Die Namen der anderen Stücke derselben Wand, wenn die senkrechte Zylinderfläche `flaeche`
    (über den Winkel `bogen`) nur ein Stück ist und die Nachbarn mit gleicher Achse, gleichem
    Radius und gleicher Höhe sie ganz herum schließen; None sonst. So schreiben viele CAD-Systeme
    eine Bohrung ins STEP: zwei Halbzylinder (oft mit der Achse nach unten). Bis 0.397.2 war das
    keine Bohrung: Am echten Teil (Platte, 4 × Ø 7 durch, 8 dick) blieb „Bohrung fräsen“ weg, das
    Restmaterial tauchte je Loch 8 mm senkrecht ins Volle (Alltagsteile, 2026-11-27)."""
    import Part

    zyl = flaeche.Surface
    bb = flaeche.BoundBox
    if _zylinder_zahl(form).get(_zylinder_schluessel(zyl, bb), 0) < 2:
        # Kein zweites Stück mit gleicher Achse, Radius und Höhe: Die Suche über die Nachbarn
        # (ancestorsOfType je Kante über die ganze Form) kostete am Klotz mit 64 Taschen, Ecken
        # R 3 (256 Viertelzylinder) 0,91 s je bohrungen() statt 0,02 s (Zweifler 2026-11-27).
        return None

    def gleich(f):
        s = f.Surface
        if not isinstance(s, Part.Cylinder) or abs(abs(s.Axis.z) - 1.0) > 1e-6:
            return False
        if abs(s.Radius - zyl.Radius) > 1e-5:
            return False
        if math.hypot(s.Center.x - zyl.Center.x, s.Center.y - zyl.Center.y) > 1e-5:
            return False
        b = f.BoundBox
        return abs(b.ZMin - bb.ZMin) < 1e-5 and abs(b.ZMax - bb.ZMax) < 1e-5

    gefunden = [flaeche]
    offen = [flaeche]
    try:
        while offen:
            jetzt = offen.pop()
            for kante in jetzt.Edges:
                for nachbar in form.ancestorsOfType(kante, Part.Face):
                    if any(nachbar.isSame(g) for g in gefunden) or not gleich(nachbar):
                        continue
                    gefunden.append(nachbar)
                    offen.append(nachbar)
                    u0, u1 = nachbar.ParameterRange[:2]
                    bogen += u1 - u0
    except Exception:  # noqa: BLE001 – keine Form mit Kanten und Flächen
        return None
    if len(gefunden) < 2 or bogen < 2 * math.pi - 1e-6:
        return None
    alle = _flaechen_von(form)
    namen = []
    for teil in gefunden[1:]:
        nummer = next((i for i, f in enumerate(alle) if f.isSame(teil)), None)
        if nummer is None:
            return None
        namen.append(f"Face{nummer + 1}")
    return tuple(sorted(namen, key=lambda n: int(n[4:])))


_ZYLINDER = []  # [(Form, {Schlüssel: Zahl})] – die letzte Form (_zylinder_zahl)
shape_caches.register(_ZYLINDER)


def _zylinder_schluessel(zyl, bb):
    """Achse (x, y), Radius und Höhe einer senkrechten Zylinderfläche, gerundet."""
    return (
        round(float(zyl.Center.x), 4),
        round(float(zyl.Center.y), 4),
        round(float(zyl.Radius), 4),
        round(float(bb.ZMin), 4),
        round(float(bb.ZMax), 4),
    )


def _zylinder_zahl(form):
    """{Schlüssel (_zylinder_schluessel): wie viele senkrechte Zylinderflächen der Form} – für
    dieselbe Form (isSame) einmal gezählt."""
    import Part

    if _ZYLINDER and _ZYLINDER[0][0].isSame(form):
        return _ZYLINDER[0][1]
    zahl = {}
    try:
        for f in _flaechen_von(form):
            s = f.Surface
            if isinstance(s, Part.Cylinder) and abs(abs(s.Axis.z) - 1.0) <= 1e-6:
                k = _zylinder_schluessel(s, f.BoundBox)
                zahl[k] = zahl.get(k, 0) + 1
    except Exception:  # noqa: BLE001 – keine Form mit Flächen: nichts gezählt
        return {}
    _ZYLINDER[:] = [(form, zahl)]
    return zahl


def _unter_dem_rand(form, mitte, radius, z_oben):
    """ringnut_bahn.unter_dem_rand – False für alles, was keine Form mit Flächen ist."""
    from . import ringnut_bahn as rn

    try:
        return rn.unter_dem_rand(form, (mitte.x, mitte.y), radius, z_oben)
    except Exception:  # noqa: BLE001 – keine Form, die sich so fragen lässt
        return False


def _grund_unter(form, mitte, radius, z_unten):
    """ringnut_bahn.grund_unter – None für alles, was keine Form mit Flächen ist."""
    from . import ringnut_bahn as rn

    try:
        return rn.grund_unter(form, (mitte.x, mitte.y), radius, z_unten)
    except Exception:  # noqa: BLE001 – keine Form, die sich so fragen lässt
        return None


def _unter_gemerkt(form, name, flaeche, mitte, bb):
    """(durch, Spitze, Kern) der Bohrung `flaeche` – _boden_unter, _spitze_unter und _kern_steht,
    gemerkt je Form und Fläche (mit ihrer Lage, falls zwei Formen dieselbe Fläche anders
    nennen)."""
    radius = float(flaeche.Surface.Radius)
    try:
        kennung = form.hashCode()
    except Exception:  # noqa: BLE001 – keine Form, die sich merken lässt
        kennung = None
    eintrag = _UNTER.get(kennung) if kennung is not None else None
    if eintrag is not None and eintrag[0].isSame(form):
        _UNTER.move_to_end(kennung)
    elif kennung is not None:
        eintrag = (form, {})
        _UNTER[kennung] = eintrag
        while len(_UNTER) > UNTER_FORMEN:
            _UNTER.popitem(last=False)
    schluessel = (name, tuple(round(float(w), 6) for w in (mitte.x, mitte.y, radius, bb.ZMin)))
    if eintrag is not None and schluessel in eintrag[1]:
        return eintrag[1][schluessel]
    durch = not _boden_unter(form, mitte, radius, bb.ZMin)
    ergebnis = (
        bool(durch),
        0.0 if durch else _spitze_unter(form, flaeche, mitte, bb.ZMin),
        _kern_steht(form, mitte, radius, bb.ZMin, bb.ZMax),
    )
    if eintrag is not None:
        eintrag[1][schluessel] = ergebnis
    return ergebnis


def _spitze_unter(form, flaeche, mitte, z_unten):
    """Der Winkel (Grad) des Kegels, der unten an die Wand schließt und nach unten spitz
    zuläuft – die Spitze eines Bohrers, wie FreeCADs Bohrung sie zeichnet (118°); 0, wenn der
    Grund eben ist oder etwas anderes."""
    import Part

    for kante in flaeche.Edges:
        if kante.BoundBox.ZMax > z_unten + 1e-6:
            continue
        for nachbar in form.ancestorsOfType(kante, Part.Face):
            kegel = nachbar.Surface
            if nachbar.isSame(flaeche) or not isinstance(kegel, Part.Cone):
                continue
            if abs(abs(kegel.Axis.z) - 1.0) > 1e-6:
                continue
            spitze = kegel.Apex
            if math.hypot(spitze.x - mitte.x, spitze.y - mitte.y) > 1e-4 or spitze.z >= z_unten:
                continue
            return round(2 * abs(math.degrees(kegel.SemiAngle)), 6)
    return 0.0


def _boden_unter(form, mitte, radius, z_unten):
    """Steht unter dem Grund der Wand Material – rundum knapp innerhalb der Wand geprüft, nicht
    auf der Achse: Unter einer Senkung für eine Zylinderkopfschraube liegt auf der Achse das
    Durchgangsloch, aber am Rand ihr Boden; unter einer gebohrten Sackbohrung auf der Achse die
    Luft ihrer Spitze, am Rand das Material."""
    import FreeCAD

    r = max(radius - min(0.02, 0.25 * radius), 0.0)
    for i in range(8):
        winkel = i * math.pi / 4
        punkt = FreeCAD.Vector(
            mitte.x + r * math.cos(winkel), mitte.y + r * math.sin(winkel), z_unten - 0.05
        )
        if form.isInside(punkt, 1e-6, True):
            return True
    return False


def _kern_steht(form, mitte, radius, z_unten, z_oben):
    """Steht innerhalb der Wand knapp über ihrem Grund Material – auf der Achse oder auf einem
    Kreis bei halbem Radius? Dann ist die Wand die Außenseite einer Ringnut (in der Mitte ein
    stehender Kern), keine Bohrung. Eine Senkung über dem Durchgangsloch, eine Sackbohrung mit
    Spitze, ein Freistich: dort ist über dem Grund überall Luft."""
    import FreeCAD

    z = z_unten + min(0.05, 0.25 * (z_oben - z_unten))
    punkte = [(mitte.x, mitte.y)]
    for i in range(8):
        winkel = i * math.pi / 4
        punkte.append(
            (mitte.x + 0.5 * radius * math.cos(winkel), mitte.y + 0.5 * radius * math.sin(winkel))
        )
    try:
        return any(form.isInside(FreeCAD.Vector(x, y, z), 1e-6, True) for x, y in punkte)
    except Exception:  # noqa: BLE001 – keine Form, die sich so fragen lässt
        return False


def ist_bohrung(form, name):
    """Ist die Fläche `name` eine Bohrung (bohrungen())?"""
    return bool(bohrungen(form, [name]))


# mm – bis zu diesem Durchmesser meint ein angeklickter Boden das Loch (bohrung_ueber_boden);
# eine größere runde Tasche räumt das Räumen wie bisher.
BODEN_LOCH_BIS = 40.0


def bohrung_ueber_boden(form, name):
    """Der Name der Bohrung („Face7“) bis Ø BODEN_LOCH_BIS, deren ebener Boden die Fläche `name`
    ist – ihr Rand nur Kreisbögen, an denen eine Bohrung (bohrungen()) anschließt; None sonst. Wer
    den Boden eines Lochs anklickt, meint das Loch (Manuel, 2026-10-10: „Ich will nur dass Loch
    da fräsen“) – und das Räumen passt in ein Loch wenig größer als der Fräser nicht hinein.
    Ein innerer Rand muss ebenfalls an eine Bohrung grenzen (die Senkung über einer kleineren
    Bohrung); steht im Boden ein Zapfen, ist es eine Tasche – die Helix nähme ihn weg.
    Die Flächen der Form einmal geholt (_flaechen_von – `getElement` geht je Aufruf alle Flächen
    durch: am Geist mit 25.577 gewählten Dreiecken stand das Fenster 22 s); was keine ebene
    Fläche mit Kreisbögen als Rand ist, gleich None; der Rest je Form und Name gemerkt."""
    nummer = int(name[4:]) - 1 if name.startswith("Face") and name[4:].isdigit() else -1
    try:
        alle = _flaechen_von(form)
    except Exception:  # noqa: BLE001 – keine Form
        return None
    if not 0 <= nummer < len(alle):
        return None
    import Part

    flaeche = alle[nummer]
    try:
        if not isinstance(flaeche.Surface, Part.Plane):
            return None
        kanten = flaeche.OuterWire.Edges
    except Exception:  # noqa: BLE001 – keine Fläche mit Rand
        return None
    if not kanten or not all(isinstance(k.Curve, Part.Circle) for k in kanten):
        return None
    schluessel = (form.hashCode(), name)
    gemerkt = _BODEN_MERK.get(schluessel)
    # Mit der Form gemerkt: Sie bleibt so am Leben, ihr Speicher wird nicht für eine andere
    # wiederverwendet (der hashCode allein wäre dann gleich).
    if gemerkt is not None and gemerkt[0].isSame(form):
        return gemerkt[1]
    if len(_BODEN_MERK) > 256:
        _BODEN_MERK.clear()
    ergebnis = _bohrung_ueber_boden(form, flaeche, alle)
    _BODEN_MERK[schluessel] = (form, ergebnis)
    return ergebnis


_BODEN_MERK = {}
_FLAECHEN = []  # [(Form, [Flächen])] – die zuletzt gefragte
shape_caches.register(_BODEN_MERK, _FLAECHEN)


def _flaechen_von(form):
    """`form.Faces`, für dieselbe Form (isSame) nur einmal ausgepackt."""
    if _FLAECHEN and _FLAECHEN[0][0].isSame(form):
        return _FLAECHEN[0][1]
    alle = form.Faces
    _FLAECHEN[:] = [(form, alle)]
    return alle


def _bohrung_ueber_boden(form, flaeche, alle):
    import Part

    aussen = flaeche.OuterWire
    kanten = aussen.Edges

    def name_von(nachbar):
        for nummer, f in enumerate(alle):
            if f.isSame(nachbar):
                return f"Face{nummer + 1}"
        return None

    def bohrung_an(kante):
        """(grenzt ein Zylinder an, die Bohrung (bohrungen()) dort oder None)."""
        for nachbar in form.ancestorsOfType(kante, Part.Face):
            if nachbar.isSame(flaeche) or not isinstance(nachbar.Surface, Part.Cylinder):
                continue
            nachbar_name = name_von(nachbar)
            gefunden = bohrungen(form, [nachbar_name]) if nachbar_name else []
            return True, gefunden[0] if gefunden else None
        return False, None

    for innen in flaeche.Wires:
        if innen.isSame(aussen):
            continue
        if not all(bohrung_an(k)[1] is not None for k in innen.Edges):
            return None  # ein Zapfen im Boden (oder sonst eine Insel): eine Tasche
    for kante in kanten:
        zylinder, gefunden = bohrung_an(kante)
        if zylinder:
            if gefunden is not None and 2 * gefunden.radius <= BODEN_LOCH_BIS + 1e-9:
                return gefunden.name
            return None
    return None


# --- Bahn ---------------------------------------------------------------------------------


def _bogen_punkte(punkte, mitte, radius, von_winkel, bis_winkel, z_von, z_bis, uhr, anteil=1.0):
    """Bögen um `mitte` von `von_winkel` nach `bis_winkel` (rad, in Fahrtrichtung), z linear von
    z_von nach z_bis, in Stücken von höchstens einem Viertel. Gibt die Länge zurück."""
    weit = abs(bis_winkel - von_winkel)
    anzahl = max(1, int(math.ceil(weit / (math.pi / 2) - 1e-9)))
    laenge = 0.0
    for i in range(1, anzahl + 1):
        t = i / anzahl
        w = von_winkel + (bis_winkel - von_winkel) * t
        punkt = bn.Punkt(
            False,
            mitte[0] + radius * math.cos(w),
            mitte[1] + radius * math.sin(w),
            z_von + (z_bis - z_von) * t,
            bogen=(mitte[0], mitte[1], uhr),
            anteil=anteil,
        )
        laenge += bn.weg(punkte[-1], punkt)
        punkte.append(punkt)
    return laenge


def _helix(punkte, mitte, radius, winkel, z_von, z_bis, steigung, uhr):
    """Die Helix um `mitte` mit `radius` ab `winkel`, von z_von hinab auf z_bis, je Umlauf um
    `steigung` tiefer; unten noch einmal ganz herum. Gibt (Länge, Winkel am Ende, Umläufe)."""
    richtung = -1.0 if uhr else 1.0
    tiefe = z_von - z_bis
    umlaeufe = max(tiefe / steigung, 0.0) if steigung > 0 else 0.0
    laenge = 0.0
    if radius <= GLEICH:
        punkt = bn.Punkt(False, mitte[0], mitte[1], z_bis, True)
        laenge += bn.weg(punkte[-1], punkt)
        punkte.append(punkt)
        return laenge, winkel, 0.0
    if umlaeufe > 0:
        ende = winkel + richtung * 2 * math.pi * umlaeufe
        laenge += _bogen_punkte(punkte, mitte, radius, winkel, ende, z_von, z_bis, uhr)
        winkel = ende
    laenge += _bogen_punkte(
        punkte, mitte, radius, winkel, winkel + richtung * 2 * math.pi, z_bis, z_bis, uhr
    )
    return laenge, winkel + richtung * 2 * math.pi, umlaeufe


def _auf_kreis(mitte, radius, winkel):
    return (mitte[0] + radius * math.cos(winkel), mitte[1] + radius * math.sin(winkel))


def _halbkreis(punkte, von, nach, z, uhr, anteil=1.0):
    """Ein Halbkreis von `von` nach `nach` (der Durchmesser) auf z. Gibt die Länge zurück."""
    mx, my = (von[0] + nach[0]) / 2, (von[1] + nach[1]) / 2
    punkt = bn.Punkt(False, nach[0], nach[1], z, bogen=(mx, my, uhr), anteil=anteil)
    laenge = bn.weg(punkte[-1], punkt)
    punkte.append(punkt)
    return laenge


def material_oben(b, w, stand, r_helix_aussen, geraeumt=()):
    """(oben, frei_bis): wo über der Bohrung `b` das Material beginnt – für die Lagen das Höchste
    in ihrem Kreis, für die Helix das Höchste unter ihr (Kreis mit `r_helix_aussen`), beide mit
    zwei Zellen Rand. Ohne Materialstand beides das Rohteil (`w.oben`). Bis 0.363 begann die Helix
    immer am Rohteil: Am Testteil liegt die Bohrung in der Insel, 11 mm tiefer, und das Räumen war
    davor schon dort – 262 mm Helix im Vorschub durch die Luft (gemessen 2026-11-12).

    Der Rand: eine Zelle für das Raster, eine für den Rand eines Körper-Rohteils, den der
    Materialstand einzieht (`_eingezogen`). Mit einer Zelle – und `oben` ganz ohne – fuhr der Fräser
    im Eilgang 9 mm tief durch das Wandaufmaß einer Tasche 0,1 mm neben der Bohrung und 18,5 mm an
    der Wand eines Vorlochs entlang; eine Bohrung mit 0,3 mm Aufmaß im Vorloch fiel ganz weg
    (Gegenprüfung, nachgestellt am 2026-11-13). Lieber einmal eine Helix zu viel.

    `geraeumt`: [(Mitte, Radius, z)] – Zylinder, die diese Operation selbst schon bis z geräumt
    hat (planen). Liegt die Helix ganz in einem, beginnt sie frühestens an seinem Grund – genau
    gerechnet, ohne Raster. Bis 0.404.0 begann sie unter einer gleich weiten Bohrung darüber am
    Rohteil (Lagersitz: Ø 20 bis 21,5, darunter eine Nut, dann wieder Ø 20 – 8,5 mm Helix durch
    die eben gefräste obere; das Raster sieht dort die Wand) und ohne Materialstand auch unter
    einer Senkung (Bahn-Durchsicht 2026-11-28).

    Ohne ebene Stirn (Torus, Rundplatte, Planfräser; Bohrwerte.form) ist der Zylinder nicht
    eben: Der Fräser lief nur auf den Kreisen `kreise` – in der Achse bleibt ein Zapfen so hoch,
    wie seine Stirn bei r_helix steigt (Torus R 8 / r 7,9: 4,4 mm). Mit dem Grund allein fuhr die
    Bohrung darunter im Eilgang 1,9 mm tief in ihn (Gegenprüfung 2026-11-28)."""
    if stand is None:
        oben = frei_bis = w.oben
    else:
        mx, my = b.mitte
        rand = 2.0 * stand.schritt
        oben = min(w.oben, stand.hoechste_bei(mx, my, b.radius + rand))
        frei_bis = min(oben, stand.hoechste_bei(mx, my, r_helix_aussen + rand))
    for mitte, radius, z, kreise in geraeumt:
        abstand = math.hypot(mitte[0] - b.mitte[0], mitte[1] - b.mitte[1])
        if abstand + r_helix_aussen <= radius + GLEICH:
            zapfen = _zapfen(w.form, kreise, abstand + r_helix_aussen)
            if zapfen is not None:
                frei_bis = min(frei_bis, z + zapfen)
    return oben, frei_bis


def _zapfen(form, kreise, weit):
    """Wie hoch über ihrem Grund das Material im Kreis mit `weit` um die Achse einer Bohrung
    höchstens steht, die der Fräser mit der Stirn `form` auf den Kreisen `kreise` (Radien der
    Fräsermitte) geräumt hat – 0 beim Schaftfräser (None oder eben). None, wenn eine Stelle
    darin von keinem Kreis erreicht wird (dort weiß der geräumte Zylinder nichts)."""
    if form is None or form.eben:
        return 0.0
    if not kreise:
        return None
    d = np.linspace(0.0, weit, max(2, int(math.ceil(weit / 0.05)) + 1))
    hoehe = np.full(d.shape, np.inf)
    for kreis in kreise:
        hoehe = np.minimum(hoehe, form.hoehe(np.abs(d - kreis)))
    hoechste = float(hoehe.max())
    return hoechste if math.isfinite(hoechste) else None


def _bohrung(punkte, b, w, r, stand=None, geraeumt=(), kreise=None):
    """Eine Bohrung: Helix, Ringe, Schlichten. Gibt (Länge, Lagen, Umläufe, z_min). Mit `stand`
    (Materialstand) beginnen die Lagen, wo über ihr noch Material steht, und die Helix, wo unter
    ihr welches steht (material_oben, mit `geraeumt`) – darüber geht es im Freien gerade hinab.
    `kreise` (Liste): bekommt die Radien der Fräsermitte, auf denen er in der untersten Lage ganz
    herum lief (für _zapfen)."""
    if kreise is None:
        kreise = []
    uhr = not w.gleichlauf  # Gleichlauf: das Material (außen) rechts – gegen den Uhrzeigersinn
    aufmass = max(w.aufmass, 0.0) if w.schlichten else 0.0
    r_aussen = b.radius - r - aufmass  # die Mitte des Fräsers beim letzten Schruppring
    if not passt(b, r, aufmass, w.helix_min):
        raise ValueError(
            tr("bo.fehler.zu_klein", durchmesser=einheiten.text(2 * b.radius, einheiten.LAENGE))
        )
    r_aussen = max(r_aussen, 0.0)
    z_grund = b.z_unten - max(w.tiefer, 0.0) if b.durch else b.z_unten + max(w.aufmass_boden, 0.0)
    if w.nur_schlichten:
        return _nur_schlichten(punkte, b, w, r, z_grund, uhr, stand)
    r_helix = min(r_aussen, KERN_ANTEIL * r)
    oben, frei_bis = material_oben(b, w, stand, r_helix + r, geraeumt)
    if oben <= z_grund + GLEICH:
        if not (w.schlichten and stand is not None and _radius_schlichten(b, w, r) > GLEICH):
            return 0.0, 0, 0.0, math.inf
        if min(w.oben, b.z_oben) <= z_grund + GLEICH:
            return 0.0, 0, 0.0, math.inf
        # Im Kreis der Bohrung steht nichts mehr – die Wand wird trotzdem geschlichten, wie ohne
        # Materialstand: Sonst fiele die Bohrung still aus dem Programm.
        punkte.append(bn.Punkt(True, b.mitte[0], b.mitte[1], w.sicher))
        knapp = min(w.sicher, min(w.oben, b.z_oben) + w.sicherheit)
        if knapp < w.sicher:
            punkte.append(bn.Punkt(True, b.mitte[0], b.mitte[1], knapp))
        laenge = _schlichten(punkte, b, w, r, w.oben, z_grund, uhr)
        kreise.append(_radius_schlichten(b, w, r))
        punkte.append(bn.Punkt(True, punkte[-1].x, punkte[-1].y, w.sicher))
        return laenge, 0, 0.0, z_grund
    steigung = max(
        2 * math.pi * r_helix * math.tan(math.radians(max(w.eintauchwinkel, 0.1))), MIN_STEIGUNG
    )
    # Braucht der Kern Ringe nach außen, dann in Lagen (ap); sonst in einem Zug hinab.
    ringe = r_aussen > r_helix + GLEICH
    zustellung = w.zustellung
    if w.schneidenlaenge > 0:
        zustellung = min(zustellung, w.schneidenlaenge)
    if ringe:
        anzahl = max(1, int(math.ceil((oben - z_grund - 1e-6) / max(zustellung, GLEICH))))
    else:
        anzahl = 1
    lagen = [oben - (oben - z_grund) * (i + 1) / anzahl for i in range(anzahl)]
    winkel = 0.0
    start = _auf_kreis(b.mitte, r_helix, winkel)
    # Unter der Helix ist es bis `frei_bis` frei: so weit gerade hinab (nie unter die Lage, die
    # dran ist), erst ab dort die Helix. Der Eilgang endet über `frei_bis` (zwei Zellen Rand);
    # weiter hinab im Vorschub gerade, bis unter der Helix selbst (eine halbe Zelle Rand) Material
    # steht – Dort bremst ein Wandaufmaß gleich neben ihr nur den Eilgang, nicht die Helix. Bis
    # 0.404.0 fuhr am Testteil die Helix 48 mm durch die schon geräumte Bohrung Ø 25 (0,5 tief),
    # weil das Wandaufmaß vom Räumen im Rand lag (Bahn-Durchsicht 2026-11-28).
    frei_helix = frei_bis if stand is None else min(frei_bis, _unter_helix(stand, b, r_helix + r))
    ab = min(oben, max(frei_bis, lagen[0]))
    punkte.append(bn.Punkt(True, start[0], start[1], w.sicher))
    knapp = min(w.sicher, ab + w.sicherheit)
    punkte.append(bn.Punkt(True, start[0], start[1], knapp))
    ab = min(ab, max(frei_helix, lagen[0]))
    punkte.append(bn.Punkt(False, start[0], start[1], ab, True))
    laenge = 0.0
    umlaeufe = 0.0
    vorige = ab
    for lage in lagen:
        if (punkte[-1].x - start[0]) ** 2 + (punkte[-1].y - start[1]) ** 2 > GLEICH:
            punkt = bn.Punkt(False, start[0], start[1], vorige)
            laenge += bn.weg(punkte[-1], punkt)
            punkte.append(punkt)
            winkel = 0.0
        ab = min(vorige, max(frei_helix, lage))
        kreise[:] = []  # nur die unterste Lage zählt
        if ab < vorige - GLEICH:
            punkt = bn.Punkt(False, start[0], start[1], ab, True)  # im Freien gerade hinab
            laenge += bn.weg(punkte[-1], punkt)
            punkte.append(punkt)
        if ab > lage + GLEICH or not ringe or stand is None:
            stueck, winkel, n = _helix(punkte, b.mitte, r_helix, winkel, ab, lage, steigung, uhr)
            laenge += stueck
            umlaeufe += n
            kreise.append(r_helix)
        if ringe:
            # Nach außen: je Ring um ae weiter, ein Halbkreis hinüber, dann ganz herum.
            radius = r_helix
            dort = r_helix  # der Radius, auf dem der Fräser gerade steht (bei `winkel`)
            richtung = -1.0 if uhr else 1.0
            while radius < r_aussen - GLEICH:
                neu = min(radius + w.zeilenabstand, r_aussen)
                if stand is not None and not _ring_hat_material(stand, b.mitte, neu, r, lage):
                    radius = neu  # dort ist schon alles weg: nicht durch die Luft fahren
                    continue
                hier = _auf_kreis(b.mitte, dort, winkel)
                ziel = _auf_kreis(b.mitte, neu, winkel + math.pi)
                # Der Halbkreis von hier zum Ziel gegenüber bleibt im neuen Ring (sein weitester
                # Punkt liegt genau auf ihm) – der Eingriff wächst über einen halben Umlauf an.
                laenge += _halbkreis(punkte, hier, ziel, lage, uhr)
                winkel = winkel + math.pi
                laenge += _bogen_punkte(
                    punkte, b.mitte, neu, winkel, winkel + richtung * 2 * math.pi, lage, lage, uhr
                )
                winkel += richtung * 2 * math.pi
                radius = dort = neu
                kreise.append(neu)
        vorige = lage
    z_min = vorige
    if w.schlichten and _radius_schlichten(b, w, r) > GLEICH:
        # Die Wand ganz, wie ohne Materialstand – auch wo davor schon jemand war.
        laenge += _schlichten(punkte, b, w, r, w.oben, z_grund, uhr, geschruppt=True)
        kreise.append(_radius_schlichten(b, w, r))
        z_min = min(z_min, z_grund)
    letzter = punkte[-1]
    if not letzter.eilgang and math.hypot(letzter.x - b.mitte[0], letzter.y - b.mitte[1]) > GLEICH:
        # Ohne Schlichtzug endet die Bahn am letzten Ring – an der fertigen Wand (Aufmaß 0): erst
        # im Vorschub zur Mitte, dann hinauf, wie nach dem Schlichtzug. Bis 0.406.0 strich der
        # Eilgang hinauf an der Wand entlang (Bahn-Durchsicht 2026-11-28).
        mitte = bn.Punkt(False, b.mitte[0], b.mitte[1], letzter.z)
        laenge += bn.weg(letzter, mitte)
        punkte.append(mitte)
        letzter = mitte
    punkte.append(bn.Punkt(True, letzter.x, letzter.y, w.sicher))
    return laenge, len(lagen), umlaeufe, z_min


def _unter_helix(stand, b, weit):
    """Das höchste Material unter der Helix der Bohrung `b` (Fräserrand bei `weit` um ihre Achse)
    – mit einer halben Zelle Rand, mit zwei, wo im Umkreis Knoten ohne Höhe stehen: Dort ist der
    Rand eines Körper-Rohteils, den der Materialstand um einen Knoten einzieht (wie
    freiwege._rand; am Vorloch R 11,3 steht bis R 12 „nichts“, die Helix reicht bis 11,4)."""
    q = stand.quader
    mx, my = b.mitte
    schritt = stand.schritt
    aussen = weit + 2.0 * schritt
    i0 = max(int(math.floor((mx - aussen - q.x[0]) / schritt)), 0)
    i1 = min(int(math.ceil((mx + aussen - q.x[0]) / schritt)) + 1, len(q.x))
    j0 = max(int(math.floor((my - aussen - q.y[0]) / schritt)), 0)
    j1 = min(int(math.ceil((my + aussen - q.y[0]) / schritt)) + 1, len(q.y))
    rand = 0.5 * schritt
    if i1 > i0 and j1 > j0:
        dx = q.x[i0:i1, None] - mx
        dy = q.y[None, j0:j1] - my
        fenster = q.h[i0:i1, j0:j1][dx * dx + dy * dy <= aussen * aussen]
        if fenster.size and not bool(np.isfinite(fenster).all()):
            rand = 2.0 * schritt
    return stand.hoechste_bei(mx, my, weit + rand)


def _ring_hat_material(stand, mitte, radius, r, lage):
    """Trifft der Fräser (Radius `r`) auf dem Ring mit `radius` um `mitte` in der Lage `lage`
    noch Material, das mehr als materialstand.MATERIAL über ihr steht (Punkte etwa 1 mm
    auseinander, je das Höchste unter dem Fräser)? Eine Kreistasche Ø 60, die das Räumen schon
    geräumt hat, fuhr „Bohrung fräsen“ sonst auf jeder Lage Ring um Ring noch einmal ab: 7978 von
    8639 mm im Vorschub ohne Material, 9,7 von 26,8 min (Alltagsteil Klotz mit Kreistaschen,
    2026-11-27)."""
    from . import materialstand as ms

    anzahl = max(12, int(math.ceil(2 * math.pi * radius)))
    grenze = lage + ms.MATERIAL
    for i in range(anzahl):
        x, y = _auf_kreis(mitte, radius, 2 * math.pi * i / anzahl)
        if stand.hoechste_bei(x, y, r) > grenze:
            return True
    return False


def _anteil_schlichten(radius, r):
    """Share of the feed on a finishing arc whose centre line has `radius`: the feed belongs to the
    cutting edge, and that moves (radius + r) / radius times as fast as the centre – with a cutter of
    8 mm in a hole of 11 mm 3.7 times. Not below ANTEIL_MIN: there the chip is as thick as along a
    straight wall at about 0.56 – slower the cutter would only rub."""
    return max(ANTEIL_MIN, radius / (radius + r))


def _radius_schlichten(b, w, r):
    """Die Mitte des Fräsers beim Schlichtzug: an der Wand, um den Schlichtrest davor."""
    return b.radius - r - max(w.schlichtrest, 0.0)


def _zuege(b, w, oben, z_grund):
    """Die Höhen der Schlichtzüge, von oben nach unten – höchstens die Schneidenlänge je Zug."""
    hoehe = min(oben, b.z_oben) - z_grund
    anzahl = 1
    if 0 < w.schneidenlaenge < hoehe - GLEICH:
        anzahl = max(1, int(math.ceil(hoehe / w.schneidenlaenge - 1e-9)))
    return [min(oben, b.z_oben) - hoehe * i / anzahl for i in range(1, anzahl + 1)]


def _nur_schlichten(punkte, b, w, r, z_grund, uhr, stand):
    """Nur der Schlichtzug an der geschruppten Bohrung (Bohrwerte.nur_schlichten): in der Mitte im
    Eilgang hinab bis knapp über das Material darunter, dann die Züge (_schlichten). Gibt zurück
    wie _bohrung()."""
    if _radius_schlichten(b, w, r) <= GLEICH:
        return 0.0, 0, 0.0, math.inf
    oben = min(w.oben, b.z_oben)
    if oben <= z_grund + GLEICH:
        return 0.0, 0, 0.0, math.inf
    erster = _zuege(b, w, w.oben, z_grund)[0]
    if stand is not None:
        # Unter dem Fräser in der Mitte, mit zwei Zellen Rand wie bei der Helix (material_oben).
        frei = stand.hoechste_bei(b.mitte[0], b.mitte[1], r + 2.0 * stand.schritt)
    else:
        frei = z_grund if w.kern_frei else oben
    ab = min(oben, max(frei, erster))
    punkte.append(bn.Punkt(True, b.mitte[0], b.mitte[1], w.sicher))
    knapp = min(w.sicher, ab + w.sicherheit)
    if knapp < w.sicher:
        punkte.append(bn.Punkt(True, b.mitte[0], b.mitte[1], knapp))
    laenge = _schlichten(punkte, b, w, r, w.oben, z_grund, uhr)
    punkte.append(bn.Punkt(True, punkte[-1].x, punkte[-1].y, w.sicher))
    return laenge, 0, 0.0, z_grund


def _schlichten(punkte, b, w, r, oben, z_grund, uhr, geschruppt=False):
    """Die Wand bei Radius (weniger dem Schlichtrest): aus der Mitte im Halbkreis hinein, einmal
    ganz herum, im Halbkreis zurück in die Mitte – in Zügen von höchstens der Schneidenlänge. Gibt
    die Länge zurück. `geschruppt`: Die Bahn hat die Bohrung eben bis unten geräumt – hinauf zum
    nächsten Zug und hinab in der Mitte im Eilgang (dort ist alles frei). Bis 0.404.0 im Vorschub:
    nach der Helix 7,75 mm schräg hinauf zum oberen Zug, dann 7,75 mm hinab zum unteren, je
    Bohrung Ø 8 an der Platte mit Radien (Bahn-Durchsicht 2026-11-28)."""
    r_f = _radius_schlichten(b, w, r)
    laenge = 0.0
    richtung = -1.0 if uhr else 1.0
    for z in _zuege(b, w, oben, z_grund):
        mitte = b.mitte
        jetzt = punkte[-1]
        in_der_mitte = math.hypot(jetzt.x - mitte[0], jetzt.y - mitte[1]) <= GLEICH
        zur_mitte = geschruppt and jetzt.z < z - GLEICH and not in_der_mitte
        if zur_mitte:
            # Erst im Vorschub zur Mitte, dann dort hinauf: Am letzten Ring stand die Flanke ohne
            # Abstand an der eben geschruppten Wand – der Eilgang hinauf strich an ihr entlang
            # (Platte mit Radien, Gegenprüfung 2026-11-28).
            punkt = bn.Punkt(False, mitte[0], mitte[1], jetzt.z)
            laenge += bn.weg(jetzt, punkt)
            punkte.append(punkt)
            jetzt, in_der_mitte = punkt, True
        if geschruppt and (jetzt.z < z - GLEICH or (in_der_mitte and jetzt.z > z + GLEICH)):
            punkte.append(bn.Punkt(True, jetzt.x, jetzt.y, z))
        punkt = bn.Punkt(False, mitte[0], mitte[1], z)
        if not zur_mitte:
            laenge += bn.weg(punkte[-1], punkt)
            punkte.append(punkt)
        rand = _auf_kreis(mitte, r_f, 0.0)
        halb = _anteil_schlichten(r_f / 2, r)
        ganz = _anteil_schlichten(r_f, r)
        laenge += _halbkreis(punkte, mitte, rand, z, uhr, halb)
        laenge += _bogen_punkte(punkte, mitte, r_f, 0.0, richtung * 2 * math.pi, z, z, uhr, ganz)
        laenge += _halbkreis(punkte, rand, mitte, z, uhr, halb)
    return laenge


def passt(b, r, aufmass=0.0, helix_min=HELIX_MIN):
    """Ob „Bohrung fräsen“ die Bohrung `b` mit dem Fräserradius `r` kann: die Helix läuft
    mindestens `helix_min` × r aus der Mitte (sonst taucht der Fräser senkrecht ins Volle)."""
    return b.radius - r - max(aufmass, 0.0) >= helix_min * r - GLEICH


def groesster_durchmesser(radius, aufmass=0.0):
    """Der größte Fräserdurchmesser, mit dem „Bohrung fräsen“ eine Bohrung mit `radius` kann
    (passt)."""
    return 2.0 * (radius - max(aufmass, 0.0)) / (1.0 + HELIX_MIN)


# × Bohrungs-Ø: so groß wählt „Bohrung fräsen“ den Fräser je Bohrung höchstens, solange einer da
# ist (fraeser_fuer). Manuel, 2026-11-28: „die 11er und die 18er … mit nem 8er oder 10er fräser
# … und die grosse mit nem 16 fräser“ – Ø 8 in Ø 11 sind 0,73, Ø 10 in Ø 18 0,56, Ø 16 in Ø 50
# 0,32. Darüber bleibt für die Wendel kaum Platz (HELIX_MIN: mit 0,3 Aufmaß höchstens 0,78 in
# Ø 11), und der Span wird ungleich; der Rest der Kiste darf es dann trotzdem sein.
FRAESER_ANTEIL = 0.75


def fraeser_fuer(b, durchmesser, aufmass=0.0, helix_min=HELIX_MIN):
    """Der Fräser-Ø unter `durchmesser` (mm), mit dem „Bohrung fräsen“ die Bohrung `b` fräst: der
    größte bis FRAESER_ANTEIL × Bohrungs-Ø, mit dem die Wendel geht (passt) – ist keiner so klein,
    der kleinste, der überhaupt passt. None, wenn keiner passt."""
    passen = [d for d in durchmesser if d > 0 and passt(b, d / 2.0, aufmass, helix_min)]
    if not passen:
        return None
    knapp = [d for d in passen if d <= FRAESER_ANTEIL * 2.0 * b.radius + GLEICH]
    return max(knapp) if knapp else min(passen)


# mm: so weit über ihrem Grund (plus Aufmaß) bleibt die Spitze eines Vorbohrers in einer Bohrung
# mit Boden – der Grund gehört dem Fräser, die Spitze darf nie hinein (Fertigteil nie beschädigen).
VORBOHREN_UEBER_GRUND = 0.2


def vorbohr_tiefe(b, durchmesser, spitze, aufmass_boden=0.0):
    """z, bis zu dem ein Vorbohrer mit `durchmesser` (mm) und der Spitzenlänge `spitze` (mm) in
    die Bohrung `b` bohrt – mit vollem Durchmesser (die Spitze darunter, wie
    bohren.an_stellen_anlegen): durchgehend bis zum Grund, sonst so, dass die Spitze
    VORBOHREN_UEBER_GRUND über Grund und Aufmaß bleibt. None, wenn das nicht tiefer als ihre
    Oberkante reicht (dort lohnt kein Vorbohren)."""
    if b.durch:
        z = b.z_unten
    else:
        z = b.z_unten + max(aufmass_boden, 0.0) + VORBOHREN_UEBER_GRUND + spitze
    return z if z < b.z_oben - GLEICH else None


def _beruehrt(b, spaeter, schritt):
    """Liegt eine der Bohrungen `spaeter` so nah an `b`, dass sie im Materialstand sieht, was `b`
    wegnimmt (material_oben sucht bis zwei Zellen über ihren Radius hinaus)?"""
    for o in spaeter:
        abstand = math.hypot(o.mitte[0] - b.mitte[0], o.mitte[1] - b.mitte[1])
        if abstand < b.radius + o.radius + 3.0 * schritt:
            return True
    return False


def _radius_geraeumt(b, w, r):
    """Bis zu welchem Radius _bohrung die Bohrung `b` ganz geräumt hat: mit Schlichtzug bis an
    die Wand (weniger dem Schlichtrest), sonst bis an den letzten Ring (weniger dem Aufmaß)."""
    if w.schlichten and _radius_schlichten(b, w, r) > GLEICH:
        return _radius_schlichten(b, w, r) + r
    return max(b.radius - r - (max(w.aufmass, 0.0) if w.schlichten else 0.0), 0.0) + r


def _abtragen(stand, punkte, fraeser):
    """Trägt die Bahn `punkte` (ohne die Eilgänge) mit dem Fräser (Radius eines Schaftfräsers
    oder fraeserform.Form) im Stand ab – im eigenen Prozess, nicht verteilt (planen läuft auch in
    einem Nebenrechner). Der Fräser so breit wie in materialstand (_grosszuegig): Was er knapp
    genommen hat, ist weg; die Helix danach beginnt trotzdem erst zwei Zellen über dem höchsten
    Rest (material_oben). Mit der Form, nicht nur dem Radius: Ein Torusfräser lässt in der Achse
    der Helix einen Zapfen stehen, den ein ebener Fräser wegnähme (Gegenprüfung 2026-11-28)."""
    from . import materialstand as ms

    von, nach = [], []
    for a, p in zip(punkte, punkte[1:], strict=False):
        if p.eilgang:
            continue
        for s in ms.sehnen(a, p):
            von.append(s[0])
            nach.append(s[1])
    if von:
        breit = ms._grosszuegig(fraeser)
        for _ in stand.quader.fahre_stuecke_schritte(von, nach, breit, verteilt=False):
            pass


def planen(werte, liste, stand=None):
    """Die Bahn „Bohrung fräsen“ (Bohrbahn) für die Bohrungen `liste` ([Bohrung]) mit den
    Werten `werte`. `stand` (materialstand.Materialstand): was die Operationen davor übrig
    ließen – jede Bohrung beginnt dann am Material über ihr statt am Rohteil. ValueError mit
    einem Satz, wenn es nicht geht."""
    w = werte
    r = float(w.fraeser_radius)
    if r <= 0:
        raise ValueError(tr("bo.fehler.form"))
    if w.zustellung <= 0 or w.zeilenabstand <= 0:
        raise ValueError(tr("bo.fehler.werte"))
    if not liste:
        raise ValueError(tr("bo.fehler.keine"))
    # Die kürzeste Reihenfolge: immer zur nächsten – auf derselben Achse die obere zuerst (die
    # Senkung vor der Bohrung darunter). Bis 0.404.0 entschied die Reihenfolge der Flächen: Am
    # Lagersitz kam die Bohrung Ø 50 unter dem Sitz vor dem Sitz selbst, der Fräser fuhr zweimal
    # hinauf über das Rohteil und wieder hinab (Bahn-Durchsicht 2026-11-28).
    offen = list(liste)
    folge = []
    ort = (0.0, 0.0) if not offen else offen[0].mitte
    while offen:
        naechste = min(
            offen,
            key=lambda b: (
                round(math.hypot(b.mitte[0] - ort[0], b.mitte[1] - ort[1]), 6),
                -b.z_oben,
            ),
        )
        offen.remove(naechste)
        folge.append(naechste)
        ort = naechste.mitte
    # Was diese Operation selbst schon gefräst hat, zählt für die Bohrungen danach: Unter einer
    # Senkung begann die Helix der Bohrung sonst am Rohteil und fuhr durch die eben gefräste
    # Senkung (Flansch mit sechs Senkungen: je 202 mm Helix im Vorschub durch die Luft).
    if stand is not None and len(folge) > 1:
        from . import materialstand as ms

        stand = ms._kopie(stand)
    # [(Mitte, Radius, z, Kreise)]: was diese Operation schon geräumt hat (material_oben)
    geraeumt = []
    punkte = []
    laenge = umlaeufe = 0.0
    lagen = 0
    z_min = math.inf
    gefraest = 0
    zu_klein = []
    aufmass = max(w.aufmass, 0.0) if w.schlichten else 0.0
    for k, b in enumerate(folge):
        if not passt(b, r, aufmass, w.helix_min):
            zu_klein.append(b)  # dem Bohrer (oder einem kleineren Fräser) – die anderen trotzdem
            continue
        vorher = len(punkte)
        kreise = []
        stueck, n_lagen, n_um, z = _bohrung(punkte, b, w, r, stand, geraeumt, kreise)
        if stueck > 0:
            geraeumt.append((b.mitte, _radius_geraeumt(b, w, r), z, tuple(kreise)))
        if stand is not None and _beruehrt(b, folge[k + 1 :], stand.schritt):
            _abtragen(stand, punkte[max(vorher - 1, 0) :], w.form if w.form is not None else r)
        if stueck > 0:  # auch die, an der nur noch die Wand geschlichtet wird (0 Lagen)
            gefraest += 1
        laenge += stueck
        lagen += n_lagen
        umlaeufe += n_um
        z_min = min(z_min, z)
    if not gefraest:
        if zu_klein:
            # Die engste nennen – sie ist der Grund (die erste der Reihe war oft eine weitere).
            eng = min(zu_klein, key=lambda b: b.radius)
            durchmesser = einheiten.text(2 * eng.radius, einheiten.LAENGE)
            raise ValueError(tr("bo.fehler.zu_klein", durchmesser=durchmesser))
        raise ValueError(tr("bo.fehler.nichts"))
    zeit = bn.zeit(punkte, w.vorschub if w.vorschub > 0 else 1000.0, w.eintauchen or None)
    return Bohrbahn(
        punkte,
        gefraest,
        lagen,
        umlaeufe,
        z_min,
        laenge,
        zeit,
        tuple(n for b in zu_klein for n in (b.name, *b.teile)),
        tuple(round(2 * b.radius, 3) for b in zu_klein),
    )
