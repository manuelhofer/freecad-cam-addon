# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die Bahn „Entgraten“ im Quader (W-006 S3, 4.1 Punkt 8): An den Oberkanten gewählter Wände
fährt ein Fasenfräser entlang und bricht sie mit einer Fase – wie „Rundum entgraten“, nur von
oben.

- Kanten (ketten()): die waagerechten Oberkanten der gewählten Wände (kontur_bahn.waende:
  senkrecht, eben, rund oder frei geformt, auch Bohrungen), an denen oben eine ebene Fläche nach
  oben anschließt – dort steht der Grat. Eine gewählte ebene Fläche nach oben gibt die Wände,
  die an ihren Kanten hinab gehen: die Oberseite einer Platte ihre Außenkanten und die Ränder
  ihrer Taschen und Bohrungen. Kanten derselben Höhe verbinden sich zu Ketten – geschlossen
  rundum oder offen, wie die Unterkanten bei der Kontur.
- Die Fase (wie FreeCADs „Deburr“): `breite` auf der Oberseite; der Kegel des Fasenfräsers
  (Spitzenwinkel α, Spitze Ø d) steht breite / tan(α/2) + `tiefer` unter der Kante, seine Achse
  d/2 + tiefer · tan(α/2) neben der Wand – so schneidet der Kegel die Fase genau so breit, und
  die Spitze berührt die Wand nicht.
- Je Kette eine Bahn: der Versatz um diesen Abstand auf der freien Seite (Ecken außen werden
  Bögen), im Gleichlauf – das Material rechts der Fahrtrichtung –, tangential hinein und
  heraus, hinab senkrecht in der Luft neben der Wand; eine geschlossene ab der Mitte der
  längsten Geraden in einem Zug. Die Hüllfläche des Kegels – gegen das Teil ohne die Wände und
  ohne die Flächen an ihren waagerechten Kanten – hält die Bahn vor Absätzen und nicht
  gewählten Wänden an.
- Nie unter die Unterkante der Wand: Ist die Wand niedriger als Fase plus `tiefer`, bleibt die
  Spitze knapp über ihrem Boden – in der ganzen Kette über dem höchsten; ist sie niedriger als die
  Fase, bleibt ihre Kante aus, und der Rest der Kette ist ein offener Zug.
- **Gezeichnete Fasen** (fasen()): Hat das Modell die Fase schon – eine schräge Fläche (eben
  oder Kegel), unten an Wänden, oben an einer ebenen Fläche nach oben –, ist ihre Kette die
  Unterkante der Fase, auf die Höhe der Oberseite gehoben (dort läge die Kante ohne Fase);
  Breite und Winkel kommen aus dem Modell. Der Kegel des Fräsers muss ihren Winkel haben
  (±FASE_WINKEL) – dann liegt er genau auf ihr. Eine gewählte ebene Fläche nach oben bringt
  auch die Fasen an ihren Kanten mit.
- **Verrunden** mit dem Radienfräser (Entgratwerte.profilradius > 0): Seine Hohlkehle ist ein
  ganzer Viertelkreis mit dem Mittelpunkt auf der Höhe der Spitze – die Spitze steht genau
  einen Radius unter der Kante, die Achse die halbe Führung neben der Wand; so rundet er eine
  scharfe Kante mit seinem Radius. Gezeichnete Rundungen (Zylinder oder Torus an der
  Oberkante, wie FreeCADs „Verrundung“) erkennt fasen() wie Fasen; der Radius des Fräsers muss
  ihrer sein (±RADIUS_GLEICH).

Gerechnet in x, y, z des Jobs (bahn.Punkt). Läuft ohne Oberfläche.
"""

import math
from collections import OrderedDict
from dataclasses import dataclass, field

import numpy as np

from . import bahn as bn
from . import einheiten, shape_caches
from . import formteile as ft
from . import hoehenfeld as hf
from . import kontur_bahn as kb
from . import vierachs_bahn as vb
from .sprache import tr

BREITE = 0.3  # mm – die Fasenbreite, wenn nichts anderes gesagt ist (wie „Rundum entgraten“)
TIEFER = 0.5  # mm – so viel tiefer als die Fase steht die Spitze (wie FreeCADs „Deburr“)
EINFAHRT = 2.0  # mm – der Viertelkreis hinein und heraus, wenn nichts anderes gesagt ist
SCHRITT = kb.SCHRITT  # mm – Raster längs der Bahn und für die Hüllfläche
VORSCHAU_SCHRITT = kb.VORSCHAU_SCHRITT
MINDEST_ABSTAND = 0.01  # mm – so nah höchstens fährt die Achse an der Wand (spitzer Fräser)
FREI_SCHRITT = 0.25  # mm – so dicht wird das Ein- und Ausfahren abgetastet
SEITE_SCHRITT = 0.1  # mm – so dicht die Kante, deren freie Seite es nicht verlassen darf
SEITE_SPIEL = 0.01  # mm – die Sehnen der abgetasteten Kante
FEHLT_AB = 2.0  # mm – kürzere Lücken in einer Bahn meldet sie nicht (Ecken, Enden, das Raster)
GLEICH = kb.GLEICH
FASE_WINKEL = 1.0  # Grad – so genau muss der Kegel zu einer gezeichneten Fase passen
RADIUS_GLEICH = 0.02  # mm – so genau muss der Radienfräser zu einer gezeichneten Rundung passen


@dataclass(frozen=True)
class Entgratwerte:
    """Was das Entgraten braucht; Längen in mm, z nach oben im Job."""

    form: object  # fraeserform.Form des Fasen- oder Radienfräsers
    spitzenwinkel: float  # Grad – der ganze Winkel des Kegels (Radienfräser: 0)
    spitze: float  # Ø der Spitze (0: spitz) – beim Radienfräser die Führung
    breite: float  # so breit wird die Fase auf der Oberseite
    tiefer: float  # so viel tiefer als die Fase steht die Spitze
    sicher: float  # z für den Eilgang über allem
    einfahrradius: float = None  # der Viertelkreis hinein und heraus; None: EINFAHRT
    sicherheit: float = vb.SICHERHEIT  # so weit über der Kante endet der Eilgang hinab
    profilradius: float = 0.0  # > 0: ein Radienfräser mit dieser Hohlkehle – er verrundet
    gleichlauf: bool = True  # das Material rechts (M3); False: links – rückwärts (M4)


@dataclass(frozen=True)
class Kette:
    """Oberkanten mit Grat, zu einer Kette verbunden (ketten())."""

    kontur: object  # kontur_bahn.Kontur: der Draht der Oberkanten, z_unten = z_oben = z_kante
    z_kante: float
    z_boden: float  # die höchste Unterkante der Wände der Kette – die Spitze bleibt darüber
    breite: float = 0.0  # gezeichnete Fase: so breit (mm); 0 – die Breite der Operation
    winkel: float = 0.0  # gezeichnete Fase: ihr Winkel zur Senkrechten (Grad); 0 – keine
    radius: float = 0.0  # gezeichnete Rundung: ihr Radius (mm); 0 – keine
    niedrig: bool = False  # die Wände sind niedriger als die Fase: planen() lässt sie aus


@dataclass(frozen=True)
class Fase:
    """Eine gezeichnete Fase an einer Oberkante (_fase())."""

    nummer: int  # die schräge Fläche, 0 …
    z_unten: float  # ihre Unterkante – oben an den Wänden
    z_oben: float  # ihre Oberkante – an der Fläche nach oben
    winkel: float  # Grad zur Senkrechten (eine Rundung: 0)
    unten: tuple  # ((Kante, [Nummer der Wand, …]), …) – die Unterkanten
    oben: tuple  # die Nummern der Flächen nach oben an der Oberkante
    radius: float = 0.0  # eine gezeichnete Rundung: ihr Radius

    @property
    def breite(self):
        if self.radius > 0:
            return self.radius
        return (self.z_oben - self.z_unten) * math.tan(math.radians(self.winkel))


@dataclass
class Entgratbahn:
    """Ergebnis von planen()."""

    punkte: list  # [bahn.Punkt], der erste ist der Start (Eilgang, oben)
    ketten: int  # so viele Ketten gefahren
    ausgelassen: int  # so viele nicht: zu niedrig, oder der Fräser kommt nirgends hin
    bahnen: int  # Läufe über alle Ketten (je mit Ein- und Ausfahren)
    z_min: float  # die tiefste Spitze (mm)
    laenge: float  # mm im Vorschub
    modell: tuple = ()  # die gefahrenen gezeichneten: ((„fase“, Breite) oder („rundung“, R), …)
    teilweise: int = 0  # so viele der Ketten nur zum Teil: Dort steht etwas im Weg
    fehlt: float = 0.0  # mm – so viel fehlt an ihnen zusammen


@dataclass
class _Stand:
    punkte: list = field(default_factory=list)
    ketten: int = 0
    ausgelassen: int = 0
    bahnen: int = 0
    z_min: float = math.inf
    laenge: float = 0.0
    modell: set = field(default_factory=set)
    teilweise: int = 0
    fehlt: float = 0.0


# --- Kanten und Ketten ------------------------------------------------------------------------


def _nach_oben(flaeche):
    """Ist die Fläche eben, waagerecht und schaut nach oben?"""
    bb = flaeche.BoundBox
    if bb.ZMax - bb.ZMin > kb.NAH:
        return False
    try:
        u0, u1, v0, v1 = flaeche.ParameterRange
        n = flaeche.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
    except Exception:  # OCC: keine Parameter
        return False
    return n.z > 1.0 - 1e-6


def waende(form, namen):
    """[kontur_bahn.Wand] – die gewählten Wände (`namen`: „Face3“ …) und die, die an den Kanten
    gewählter ebener Flächen nach oben hinab gehen."""
    import Part

    from . import vierachs_flaechen as vf

    flaechen = form.Faces
    index = {f.hashCode(): i for i, f in enumerate(flaechen)}
    nummern = set()
    for fase in _gewaehlte_fasen(form, namen, index):
        for _kante, unter in fase.unten:
            nummern.update(unter)
    for nummer in vf.nummern(namen):
        if nummer >= len(flaechen):
            continue
        flaeche = flaechen[nummer]
        if kb.ist_wand(flaeche):
            nummern.add(nummer)
            continue
        if not _nach_oben(flaeche):
            continue
        z = flaeche.BoundBox.ZMax
        for kante in flaeche.Edges:
            for nachbar in form.ancestorsOfType(kante, Part.Face):
                i = index.get(nachbar.hashCode())
                if i is None or i == nummer or i in nummern:
                    continue
                if abs(flaechen[i].BoundBox.ZMax - z) <= kb.NAH and kb.ist_wand(flaechen[i]):
                    nummern.add(i)
    return kb.waende(form, [f"Face{i + 1}" for i in sorted(nummern)])


def _oberkanten(form, wand, index):
    """Die waagerechten Oberkanten der Wand, an denen oben eine ebene Fläche nach oben anschließt
    – dort steht der Grat."""
    import Part

    flaechen = form.Faces
    ergebnis = []
    for kante in wand.flaeche.Edges:
        if not kb._waagerecht(kante, wand.z_oben):
            continue
        for nachbar in form.ancestorsOfType(kante, Part.Face):
            i = index.get(nachbar.hashCode())
            if i is not None and i != wand.nummer and _nach_oben(flaechen[i]):
                ergebnis.append(kante)
                break
    return ergebnis


def hat_oberkanten(form, name):
    """Hat die Fläche `name` Oberkanten mit Grat – als Wand, oder als ebene Fläche nach oben mit
    Wänden, die an ihren Kanten hinab gehen?"""
    index = ft.nummern(form)
    return any(_oberkanten(form, w, index) for w in waende(form, [name]))


def fasentiefe(werte, breite):
    """How far (mm) the chamfer of this width reaches down the wall; the corner rounding mill: its
    radius."""
    if werte.profilradius > 0:
        return werte.profilradius
    return masse(breite, 0.0, werte.spitzenwinkel, werte.spitze, float(werte.form.radius))[0]


def _zuege(paare, z, werte, toleranz, breite):
    """[(edges, [Wand …], Wand of the longest edge, longest edge, low)]: the edges ((edge, wall) …)
    at height `z`, joined to runs. With `werte`, edges on walls lower than the chamfer make runs of
    their own (low): one shallow step next to a face must not keep the tip up, or away, all
    around."""
    import Part

    je_kante = {}  # an edge with the wall whose lower edge is highest (kontur_bahn._stufen)
    for kante, wand in paare:
        s = kb._schluessel(kante)
        if s not in je_kante or wand.z_unten > je_kante[s][1].z_unten:
            je_kante[s] = (kante, wand)
    grenze = -math.inf
    if werte is not None:
        grenze = fasentiefe(werte, breite) + 2 * (toleranz + vb.RAND) - 1e-6
    ergebnis = []
    for niedrig in (False, True):
        kanten = [k for k, w in je_kante.values() if (z - w.z_unten < grenze) == niedrig]
        for kette in Part.sortEdges(kanten) if kanten else []:
            beteiligt = [
                je_kante[s][1] for s in (kb._schluessel(k) for k in kette) if s in je_kante
            ]
            if beteiligt:
                laengste = max(kette, key=lambda k: k.Length)
                wand = je_kante.get(kb._schluessel(laengste), (None, beteiligt[0]))[1]
                ergebnis.append((kette, beteiligt, wand, laengste, niedrig))
    return ergebnis


def ketten(form, namen, werte=None, toleranz=hf.TOLERANZ):
    """[Kette] – die Oberkanten mit Grat an den Wänden aus waende(), je Höhe zu Ketten verbunden
    (Part.sortEdges), die höchsten zuerst. Mit `werte` (Entgratwerte; `toleranz` wie die der
    Netze) sind die Kanten an Wänden, niedriger als die Fase, eigene Ketten (Kette.niedrig) – die
    anderen fährt planen() dann als offene Züge. ValueError mit einem Satz, wenn es keine gibt."""
    import Part

    index = ft.nummern(form)
    gruppen = []  # [(z, [(Kante, Wand)])]
    for wand in waende(form, namen):
        for kante in _oberkanten(form, wand, index):
            z = wand.z_oben
            gruppe = next((g for g in gruppen if abs(g[0] - z) <= kb.NAH), None)
            if gruppe is None:
                gruppe = (z, [])
                gruppen.append(gruppe)
            gruppe[1].append((kante, wand))
    ergebnis = []
    breite = werte.breite if werte is not None else 0.0
    for z, paare in gruppen:
        for kette, beteiligt, wand, laengste, niedrig in _zuege(paare, z, werte, toleranz, breite):
            stelle, normale = kb._freie_seite(wand, laengste)
            draht = Part.Wire(kette)
            namen_der_waende = sorted({w.name for w in beteiligt}, key=lambda n: int(n[4:]))
            kontur = kb.Kontur(
                draht, z, z, draht.isClosed(), stelle, normale, tuple(namen_der_waende)
            )
            boden = max(w.z_unten for w in beteiligt)
            ergebnis.append(Kette(kontur, float(z), boden, niedrig=niedrig))
    ergebnis.extend(fasen(form, namen, werte, toleranz))
    if not ergebnis:
        raise ValueError(tr("eg.fehler.keine"))
    return sorted(ergebnis, key=lambda k: -k.z_kante)


# --- Gezeichnete Fasen ------------------------------------------------------------------------


def _rundung_radius(flaeche):
    """Der Radius, wenn die Fläche eine Rundung an einer waagerechten Kante sein kann – ein
    Zylinder mit waagerechter Achse (an einer geraden Kante) oder ein Torus mit senkrechter
    Achse (an einer runden); sonst 0."""
    import Part

    s = flaeche.Surface
    if isinstance(s, Part.Cylinder) and abs(s.Axis.z) < 1e-6:
        return float(s.Radius)
    if isinstance(s, Part.Toroid) and abs(abs(s.Axis.z) - 1.0) < 1e-6:
        return float(s.MinorRadius)
    return 0.0


_FASEN = OrderedDict()  # (Form, Nummer) → _fase(): Der Assistent fragt je angeklickter Fläche nach
shape_caches.register(_FASEN)
# allen Fasen an ihren Kanten, bei jeder Wahl von vorn (am Testteil stand das Fenster dafür 1 s).
_FASEN_HOECHSTENS = 4096


def _fase(form, nummer, index):
    """Die Fläche `nummer` als gezeichnete Fase (Fase) – schräg nach oben (eben oder Kegel), oder
    als gezeichnete Rundung (Zylinder, Torus); unten an Wänden, oben an einer ebenen Fläche nach
    oben. None, wenn sie keins von beiden ist. Je Form und Fläche gemerkt."""
    try:
        schluessel = (shape_caches.number(form), int(nummer))
    except Exception:  # noqa: BLE001 – keine Form von FreeCAD: ohne Merken
        return _fase_rechnen(form, nummer, index)
    if schluessel not in _FASEN:
        _FASEN[schluessel] = _fase_rechnen(form, nummer, index)
        while len(_FASEN) > _FASEN_HOECHSTENS:
            _FASEN.popitem(last=False)
    return _FASEN[schluessel]


def _fase_rechnen(form, nummer, index):
    """_fase() ohne Merken."""
    import Part

    flaeche = ft.flaeche(form, nummer)
    radius = _rundung_radius(flaeche)
    if radius <= 0 and not isinstance(flaeche.Surface, (Part.Plane, Part.Cone)):
        return None
    bb = flaeche.BoundBox
    if bb.ZMax - bb.ZMin <= kb.NAH or kb.ist_wand(flaeche):
        return None
    try:
        u0, u1, v0, v1 = flaeche.ParameterRange
        n = flaeche.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
    except Exception:  # OCC: keine Parameter
        return None
    if not 0.02 < n.z < 0.98:
        return None
    unten, oben = [], set()
    for kante in flaeche.Edges:
        kbb = kante.BoundBox
        if kbb.ZMax - kbb.ZMin > kb.NAH:
            continue  # eine schräge Kante: das Ende der Fase
        nachbarn = [index.get(f.hashCode()) for f in form.ancestorsOfType(kante, Part.Face)]
        nachbarn = [i for i in nachbarn if i is not None and i != nummer]
        if abs(kbb.ZMax - bb.ZMin) <= kb.NAH:
            waende_ = [i for i in nachbarn if kb.ist_wand(ft.flaeche(form, i))]
            if waende_:
                unten.append((kante, waende_))
        elif abs(kbb.ZMin - bb.ZMax) <= kb.NAH:
            oben.update(i for i in nachbarn if _nach_oben(ft.flaeche(form, i)))
    if not unten or not oben:
        return None
    if radius > 0:
        if abs(bb.ZMax - bb.ZMin - radius) > RADIUS_GLEICH:
            return None  # kein Viertelkreis von der Wand bis oben
        return Fase(nummer, bb.ZMin, bb.ZMax, 0.0, tuple(unten), tuple(sorted(oben)), radius)
    winkel = math.degrees(math.asin(min(max(n.z, -1.0), 1.0)))
    return Fase(nummer, bb.ZMin, bb.ZMax, winkel, tuple(unten), tuple(sorted(oben)))


def hat_fasen(form, name):
    """Bringt die Fläche `name` gezeichnete Fasen mit – sie ist eine, oder eine ebene Fläche nach
    oben mit Fasen an ihren Kanten?"""
    return bool(_gewaehlte_fasen(form, [name]))


def ist_fase(form, name):
    """Ist die Fläche `name` eine gezeichnete Fase an einer Oberkante?"""
    from . import vierachs_flaechen as vf

    index = ft.nummern(form)
    return any(
        _fase(form, nummer, index) is not None
        for nummer in vf.nummern([name])
        if nummer < ft.anzahl(form)
    )


def _gewaehlte_fasen(form, namen, index=None):
    """[Fase] – die gewählten gezeichneten Fasen und die an den Kanten gewählter ebener Flächen
    nach oben."""
    import Part

    from . import vierachs_flaechen as vf

    flaechen = form.Faces
    if index is None:
        index = {f.hashCode(): i for i, f in enumerate(flaechen)}
    kandidaten = set()
    for nummer in vf.nummern(namen):
        if nummer >= len(flaechen):
            continue
        kandidaten.add(nummer)
        if _nach_oben(flaechen[nummer]):
            for kante in flaechen[nummer].Edges:
                for nachbar in form.ancestorsOfType(kante, Part.Face):
                    i = index.get(nachbar.hashCode())
                    if i is not None and i != nummer:
                        kandidaten.add(i)
    fasen_ = (_fase(form, i, index) for i in sorted(kandidaten))
    return [f for f in fasen_ if f is not None]


def fasen(form, namen, werte=None, toleranz=hf.TOLERANZ):
    """[Kette] – die gezeichneten Fasen (_gewaehlte_fasen): ihre Unterkanten je Höhe und Winkel zu
    Ketten verbunden, auf die Höhe der Oberseite gehoben – dort läge die Kante ohne Fase; Breite
    und Winkel aus dem Modell; `werte` und `toleranz` wie bei ketten()."""
    import FreeCAD
    import Part

    index = ft.nummern(form)
    gruppen = {}  # (z_unten, z_oben, winkel, radius) → [(Kante, Wand)]
    for fase in _gewaehlte_fasen(form, namen, index):
        schluessel = (
            round(fase.z_unten, 4),
            round(fase.z_oben, 4),
            round(fase.winkel, 2),
            round(fase.radius, 4),
        )
        for kante, unter in fase.unten:
            for wand in kb.waende(form, [f"Face{unter[0] + 1}"]):
                gruppen.setdefault(schluessel, []).append((kante, wand))
    ergebnis = []
    for (z_unten, z_oben, winkel, radius), paare in gruppen.items():
        breite = radius if radius > 0 else (z_oben - z_unten) * math.tan(math.radians(winkel))
        for kette, beteiligt, wand, laengste, niedrig in _zuege(
            paare, z_oben, werte, toleranz, breite
        ):
            stelle, normale = kb._freie_seite(wand, laengste)
            draht = Part.Wire(kette)
            draht.translate(FreeCAD.Vector(0, 0, z_oben - z_unten))
            namen_der_waende = sorted({w.name for w in beteiligt}, key=lambda n: int(n[4:]))
            kontur = kb.Kontur(
                draht, z_oben, z_oben, draht.isClosed(), stelle, normale, tuple(namen_der_waende)
            )
            ergebnis.append(
                Kette(
                    kontur,
                    float(z_oben),
                    max(w.z_unten for w in beteiligt),
                    float(breite),
                    float(winkel),
                    float(radius),
                    niedrig,
                )
            )
    return ergebnis


# --- Die Fase ---------------------------------------------------------------------------------


def masse(breite, tiefer, spitzenwinkel, spitze, radius):
    """(Tiefe der Fase an der Wand, tiefer, so weit schneidet der Kegel hinauf) für den
    Fasenfräser: Die Fase reicht breite / tan(α/2) an der Wand hinab; `tiefer` höchstens so
    viel, dass der Kegel noch über die Kante reicht. ValueError, wenn die Fase breiter ist,
    als der Kegel schneidet."""
    if not 0 < spitzenwinkel < 180:
        raise ValueError(tr("eg.fehler.form"))
    tan = math.tan(math.radians(spitzenwinkel / 2))
    kegel = (radius - min(max(spitze, 0.0), 2 * radius) / 2) / tan
    fase = breite / tan
    if fase > kegel - 1e-6:
        hoechstens = (
            f"{einheiten.text(kegel * tan, einheiten.LAENGE)} {einheiten.einheit(einheiten.LAENGE)}"
        )
        raise ValueError(tr("eg.fehler.zu_breit", hoechstens=hoechstens))
    return fase, min(max(tiefer, 0.0), kegel - fase), kegel


def abstand_zur_wand(tiefer, spitzenwinkel, spitze):
    """So weit (mm) steht die Achse neben der Wand: d/2 + tiefer · tan(α/2) – dann berührt der
    Kegel die Wand genau am unteren Rand der Fase."""
    tan = math.tan(math.radians(spitzenwinkel / 2))
    return max(spitze / 2 + tiefer * tan, MINDEST_ABSTAND)


# --- Die Bahn ---------------------------------------------------------------------------------


def planen(netz, werte, ketten_, schritt=SCHRITT, netz_fern=None):
    """Die Bahn „Entgraten“ (Entgratbahn) an den Ketten `ketten_` ([Kette]) mit den Werten
    `werte`; `netz` ist das Teil ohne die Wände und ihre Nachbarn an waagerechten Kanten
    (hoehenfeld.netz_ohne mit kontur_bahn.ohne_flaechen()), `netz_fern` das Teil nur ohne die
    Wände – es zählt weiter weg von der Kante. Oder `netz` ist eine Liste, je Kette ihr Paar
    (netze_je_kette()). ValueError mit einem Satz, wenn es nicht geht."""
    w = werte
    if not ketten_:
        raise ValueError(tr("eg.fehler.keine"))
    rund = w.profilradius > 0
    if not rund and w.breite <= 0 and any(k.breite <= 0 for k in ketten_):
        raise ValueError(tr("eg.fehler.breite"))
    radius = float(w.form.radius)
    for k in ketten_:
        if k.winkel > 0 and (rund or abs(k.winkel - w.spitzenwinkel / 2) > FASE_WINKEL):
            raise ValueError(
                tr(
                    "eg.fehler.winkel",
                    fase=f"{2 * k.winkel:.0f}",
                    fraeser=f"{w.spitzenwinkel:.0f}" if not rund else "–",
                )
            )
        if k.radius > 0 and (not rund or abs(k.radius - w.profilradius) > RADIUS_GLEICH):
            raise ValueError(
                tr(
                    "eg.fehler.radius",
                    rundung=einheiten.text(k.radius, einheiten.LAENGE),
                    fraeser=einheiten.text(w.profilradius, einheiten.LAENGE) if rund else "–",
                )
            )
    r_ein = w.einfahrradius if w.einfahrradius and w.einfahrradius > 0 else EINFAHRT
    netze_ = netz if isinstance(netz, list) else [(netz, netz_fern)] * len(ketten_)
    toleranz = netze_[0][0].toleranz
    zugabe = toleranz + vb.RAND
    geformt = w.form.mit_aufmass(toleranz)
    mit_kette = [(k, kb._kette(k.kontur, toleranz, 2 * schritt)) for k in ketten_]
    alle_waende = [(kx, ky, k.kontur.geschlossen, k.z_kante) for k, (kx, ky) in mit_kette]
    st = _Stand()
    for (k, kette), (netz_nah, fern) in zip(mit_kette, netze_, strict=True):
        if rund:
            # Die Spitze genau einen Radius unter der Kante, die Achse die halbe Führung neben der
            # Wand: Die Hohlkehle liegt dann auf dem Viertelkreis der Rundung.
            breite = fase = w.profilradius
            tiefer = 0.0
        else:
            breite = k.breite if k.breite > 0 else w.breite
            # Die Platte mit Eckenradius: Die Fase liegt ganz auf der geraden Schneide, über dem
            # Ende des Bogens (fraeserform.kegel) – die Spitze mindestens so viel tiefer.
            gerade_ab = next((s.z_von for s in w.form.stuecke if s.art == "gerade"), 0.0)
            fase, tiefer, _kegel = masse(
                breite, max(w.tiefer, gerade_ab), w.spitzenwinkel, w.spitze, radius
            )
        # Nie unter die Unterkante der Wand: Unter ihr liegt ein Boden, den die Hüllfläche nahe
        # der Kante nicht sieht.
        tiefe = min(fase + tiefer, k.z_kante - k.z_boden - 2 * zugabe)
        if k.niedrig or tiefe < fase - 1e-6:
            st.ausgelassen += 1
            continue
        if rund:
            abstand = max(w.spitze / 2, MINDEST_ABSTAND)
        else:
            abstand = abstand_zur_wand(max(tiefe - fase, 0.0), w.spitzenwinkel, w.spitze)
        lage = k.z_kante - tiefe
        versatz = kb._versatz(k.kontur, abstand, toleranz, schritt, w.gleichlauf)
        if versatz is None:
            st.ausgelassen += 1
            continue
        segmente, proben = versatz
        rand = 2 * r_ein + abstand + radius + schritt
        huelle = kb._Huelle(
            netz_nah,
            fern,
            geformt,
            zugabe,
            float(proben.x.min()) - rand,
            float(proben.x.max()) + rand,
            float(proben.y.min()) - rand,
            float(proben.y.max()) + rand,
            schritt,
            kette,
            abstand + breite + 2 * schritt,
            alle_waende,
        )
        if _bahnen(st, k, segmente, proben, lage, huelle, abstand, r_ein, w):
            st.ketten += 1
            st.z_min = min(st.z_min, lage)
            if k.radius > 0:
                st.modell.add(("rundung", round(k.radius, 3)))
            elif k.winkel > 0:
                st.modell.add(("fase", round(k.breite, 3)))
        else:
            st.ausgelassen += 1
    if st.ketten == 0:
        raise ValueError(tr("eg.fehler.nichts"))
    return Entgratbahn(
        st.punkte,
        st.ketten,
        st.ausgelassen,
        st.bahnen,
        st.z_min,
        st.laenge,
        tuple(sorted(st.modell)),
        st.teilweise,
        st.fehlt,
    )


def _erlaubt(huelle, x, y, lage):
    """Darf die Spitze dort auf `lage`? Nur, wo die Hüllfläche mit Zugabe darunter liegt – ohne
    die Ausnahme der Kontur für Stellen auf dem Ziel (dort ist die Unterkante der Wand das Ziel,
    hier liegt die Spitze darüber)."""
    return huelle.erlaubt(x, y, lage, -math.inf)


def _bahnen(st, k, segmente, proben, lage, huelle, abstand, r_ein, w):
    """Die Bahn einer Kette: wo die Hüllfläche es erlaubt – geschlossen in einem Zug ab der Mitte
    der längsten Geraden, sonst in Läufen. Gibt die Zahl der Läufe zurück."""
    x, y = proben.x, proben.y
    n = len(x)
    if n < 2:
        return 0
    drin = _erlaubt(huelle, x, y, lage)
    if not drin.any():
        return 0
    laeufe = []
    if k.kontur.geschlossen and drin.all():
        start = kb._startstelle(segmente, proben)
        laeufe.append(np.arange(start, start + n + 1) % n)
    elif k.kontur.geschlossen:
        luecke = int(np.flatnonzero(~drin)[0])
        for von, bis in vb._stuecke(np.roll(drin, -luecke)):
            laeufe.append((np.arange(von, bis + 1) + luecke) % n)
    else:
        for von, bis in vb._stuecke(drin):
            laeufe.append(np.arange(von, bis + 1))
    laeufe = [stellen for stellen in laeufe if len(stellen) >= 2]
    for stellen in laeufe:
        _lauf(st, k, segmente, proben, stellen, lage, huelle, abstand, r_ein, w)
    if laeufe:
        teilweise_merken(st, luecken(proben, laeufe, k.kontur.geschlossen))
    return len(laeufe)


def luecken(proben, laeufe, geschlossen):
    """How much (mm) of the path no run covers (`laeufe`: the spots of each, in order). A gap reaches
    from the last spot of one run to the first of the next, on average one sampling step more than
    the mill cannot reach: that step does not count, and neither do gaps up to FEHLT_AB."""
    x, y = proben.x, proben.y
    if geschlossen:
        x, y = np.append(x, x[0]), np.append(y, y[0])
    strecken = np.hypot(np.diff(x), np.diff(y))
    offen = np.ones(len(strecken), dtype=bool)
    for stellen in laeufe:
        offen[stellen[:-1]] = False
    if geschlossen and not offen.all():
        erste = int(np.flatnonzero(~offen)[0])
        offen, strecken = np.roll(offen, -erste), np.roll(strecken, -erste)
    fehlt = 0.0
    for von, bis in vb._stuecke(offen):
        luecke = float(strecken[von : bis + 1].sum())
        if von > 0:
            luecke -= strecken[von] / 2
        if bis < len(offen) - 1 or (geschlossen and not offen.all()):
            luecke -= strecken[bis] / 2
        if luecke > FEHLT_AB:
            fehlt += luecke
    return fehlt


def teilweise_merken(st, fehlt):
    """A run milled only in part counts, with what is missing on it (mm)."""
    if fehlt > 0:
        st.teilweise += 1
        st.fehlt += fehlt


def fehlt_text(bahn):
    """What is missing on the runs milled only in part, with its unit („130 mm“)."""
    laenge = einheiten.text(bahn.fehlt, einheiten.LAENGE, 0)
    return f"{laenge} {einheiten.einheit(einheiten.LAENGE)}"


def dicht(x, y, schritt=FREI_SCHRITT):
    """The path (x, y) as a polyline with samples at most `schritt` apart. _anfahrt gives 5 points
    on the straight and 9 on the arc: with a big radius they jump over a narrow wall."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    a = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
    if len(x) < 2 or a[-1] <= 0:
        return x, y
    stellen = np.union1d(a, np.linspace(0.0, a[-1], int(math.ceil(a[-1] / schritt)) + 1))
    return np.interp(stellen, a, x), np.interp(stellen, a, y)


def auf_der_freien_seite(kontur, abstand):
    """f(x, y) for a way in or out that ends (x[-1], y[-1]) on the path: does it stay on the free
    side of `kontur`, nowhere nearer to it than `abstand` or than its end already is? With a
    chamfer mill the axis runs next to the edge; the distance alone does not tell the side, and
    in a slot narrower than the mill the way in began beyond the opposite chamfer."""
    kx, ky = kb._kette(kontur, SEITE_SPIEL, SEITE_SCHRITT)
    ax, ay = np.asarray(kx, dtype=float), np.asarray(ky, dtype=float)
    if kontur.geschlossen:
        ax, ay = np.append(ax, ax[0]), np.append(ay, ay[0])
    dx, dy = np.diff(ax), np.diff(ay)
    laenge = np.hypot(dx, dy)
    gut = laenge > 1e-9
    ax, ay, dx, dy, laenge = ax[:-1][gut], ay[:-1][gut], dx[gut], dy[gut], laenge[gut]
    if not len(ax):
        return lambda x, y: True
    tx, ty = dx / laenge, dy / laenge
    # At a corner the side comes from both segments (the sum of their normals).
    vor_x, vor_y, nach_x, nach_y = np.roll(tx, 1), np.roll(ty, 1), np.roll(tx, -1), np.roll(ty, -1)
    if not kontur.geschlossen:
        vor_x[0], vor_y[0], nach_x[-1], nach_y[-1] = tx[0], ty[0], tx[-1], ty[-1]

    def links(x, y):
        """Signed distance to the edge, positive on the left of its direction."""
        x, y = np.asarray(x, dtype=float)[:, None], np.asarray(y, dtype=float)[:, None]
        t = np.clip((x - ax) * tx + (y - ay) * ty, 0.0, laenge)
        rx, ry = x - (ax + t * tx), y - (ay + t * ty)
        d = np.hypot(rx, ry)
        i = d.argmin(axis=1)
        zeile = np.arange(len(i))
        t, rx, ry, d = t[zeile, i], rx[zeile, i], ry[zeile, i], d[zeile, i]
        ux = tx[i] + np.where(t <= 1e-9, vor_x[i], np.where(t >= laenge[i] - 1e-9, nach_x[i], 0.0))
        uy = ty[i] + np.where(t <= 1e-9, vor_y[i], np.where(t >= laenge[i] - 1e-9, nach_y[i], 0.0))
        return np.where(ux * ry - uy * rx >= 0, d, -d)

    stelle, normale = kontur.stelle, kontur.normale
    probe = 2 * SEITE_SPIEL
    seite = links([stelle[0] + probe * normale[0]], [stelle[1] + probe * normale[1]])[0]
    vorzeichen = 1.0 if seite >= 0 else -1.0

    def frei(x, y):
        weg = vorzeichen * links(x, y)
        return bool((weg >= min(abstand, float(weg[-1])) - SEITE_SPIEL).all())

    return frei


def _lauf(st, k, segmente, proben, stellen, lage, huelle, abstand, r_ein, w):
    """Ein Lauf: Eilgang über den Anfang, knapp über die Kante, senkrecht hinab in der Luft
    neben der Wand, tangential hinein, die Kante entlang, tangential heraus, hinauf."""
    x, y = proben.x[stellen], proben.y[stellen]
    p0 = (float(x[0]), float(y[0]))
    p1 = (float(x[-1]), float(y[-1]))
    t0 = kb._einheit(x[1] - x[0], y[1] - y[0])
    t1 = kb._einheit(x[-1] - x[-2], y[-1] - y[-2])
    mindest = abstand - kb.WAND_SPIEL
    richtige_seite = auf_der_freien_seite(k.kontur, abstand)

    def frei(qx, qy):
        qx, qy = dicht(qx, qy)
        return (
            richtige_seite(qx, qy)
            and bool(_erlaubt(huelle, qx, qy, lage).all())
            and bool((huelle.abstand_zur_wand(qx, qy, lage) >= mindest).all())
        )

    ein = kb._anfahrt(p0, t0, r_ein, r_ein, frei, hinein=True, frei_rechts=not w.gleichlauf)
    aus = kb._anfahrt(p1, t1, r_ein, r_ein, frei, hinein=False, frei_rechts=not w.gleichlauf)
    start = ein.aussen if ein is not None else p0
    punkte = st.punkte
    punkte.append(bn.Punkt(True, start[0], start[1], w.sicher))
    knapp = min(w.sicher, k.z_kante + w.sicherheit)
    if knapp < w.sicher - 1e-9:
        punkte.append(bn.Punkt(True, start[0], start[1], knapp))
    laenge = abs(knapp - lage)
    punkte.append(bn.Punkt(False, start[0], start[1], lage, True))
    if ein is not None:
        laenge += kb._anfahrt_punkte(punkte, ein, lage, hinein=True)
    laenge += kb._bahnpunkte(punkte, segmente, proben, stellen, lage, False, 1.0, abstand)
    if aus is not None:
        laenge += kb._anfahrt_punkte(punkte, aus, lage, hinein=False)
    letzter = punkte[-1]
    punkte.append(bn.Punkt(True, letzter.x, letzter.y, w.sicher))
    st.laenge += laenge
    st.bahnen += 1


def netze(form, flaechen, toleranz=hf.TOLERANZ):
    """(netz_nah, netz_fern) für planen(): das Teil ohne die Wände und ihre Nachbarn an
    waagerechten Kanten, und nur ohne die Wände."""
    ohne = _ohne(form, waende(form, flaechen), _gewaehlte_fasen(form, flaechen))
    return hf.netze_ohne(form, ohne, toleranz)


def netze_je_kette(form, flaechen, ketten_, toleranz=hf.TOLERANZ):
    """[(netz_nah, netz_fern)] für planen(), je Kette eigene: Eine gewählte Wand, die über die
    Kante der Kette hinausragt, bleibt darin stehen. Sonst sah die Kette am Rand eines schmalen
    Absatzes die ebenfalls gewählte Stufe dahinter nicht, und der Kegel, oben breiter als an der
    Spitze, fräste bis 3,3 mm in ihre Wand (2026-12-26). Und an einer Wand, niedriger als die Fase
    (Kette.niedrig), fehlt nur sie selbst: Der Boden davor hält die Bahn der anderen an."""
    waende_, fasen_ = waende(form, flaechen), _gewaehlte_fasen(form, flaechen)
    gefahren = {n for k in ketten_ if not k.niedrig for n in k.kontur.waende}
    niedrig = {n for k in ketten_ if k.niedrig for n in k.kontur.waende} - gefahren
    je_hoehe, namen_je = {}, []
    for k in ketten_:
        z = round(k.z_kante, 4)
        if z not in je_hoehe:
            je_hoehe[z] = len(namen_je)
            bis = k.z_kante + kb.NAH
            namen_je += _ohne(
                form,
                [w for w in waende_ if w.z_oben <= bis],
                [f for f in fasen_ if f.z_oben <= bis],
                niedrig,
            )
    netze_ = hf.netze_ohne(form, namen_je, toleranz)
    stellen = [je_hoehe[round(k.z_kante, 4)] for k in ketten_]
    return [(netze_[i], netze_[i + 1]) for i in stellen]


def _ohne(form, waende_, fasen_, niedrig=()):
    """[near, far]: the names of the faces the near and the far mesh leave out. The neighbours of
    the walls `niedrig` stay in."""
    schraeg = {f"Face{f.nummer + 1}" for f in fasen_}
    oben = {f"Face{i + 1}" for f in fasen_ for i in f.oben}
    fern = {w.name for w in waende_} | schraeg
    nah = set(kb.ohne_flaechen(form, [w for w in waende_ if w.name not in niedrig]))
    nah |= fern | oben
    return [_sortiert(nah), _sortiert(fern)]


def _sortiert(namen):
    return sorted(namen, key=lambda n: int(n[4:]))
