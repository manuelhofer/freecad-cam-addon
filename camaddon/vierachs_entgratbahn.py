# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die Bahn „Rundum entgraten“ (Spezifikation W-003, Stufe V4d; W-006, 4.1 Punkt 8 und 4.3.3):
An den Außenkanten der gewählten Flächen fährt ein Fasenfräser entlang – oder ein Kugelfräser
als Kantenbruch –, die Rundachse dreht mit (Manuel: „Und Entgraten nicht vergessen“).

- Kanten (kanten()): jede Kante, an der eine gewählte Fläche mit einer anderen – gewählt oder
  nicht – einen Knick nach außen bildet. Keine Innenkante (dort gibt es keinen Grat, und der
  Fräser käme nicht hin), keine Rundung, die tangential übergeht, keine Nahtkante eines
  Zylinders, und keine Kante an den Enden des Teils: Die Stirn vorne nimmt später das Planen,
  hinten das Abstechen – diese Kanten gibt es im Job noch nicht.
- Je Punkt der Kante steht der Fräser neben ihr auf der freien Seite (vierachs_entgratlage):
  der Fasenfräser so, dass seine Flanke schneidet und nie die Spitze, die Kugel mit ihrer Mitte
  zwischen den Normalen beider Flächen. Neben einer Kante rundum heißt längs, neben einer Kante
  längs dreht die Rundachse etwas weiter; an einer stumpfen Kante (Abflachung, Sechskant) braucht
  der Fasenfräser dafür die Querachse. Die breitere Seite der Fase ist `breite` breit. Kommt er dabei an
  etwas anderes als die Kante (hinter einem Absatz, in einer engen Nut, der Grund eines flachen
  Absatzes), lässt er den Punkt aus – eine Kante ganz ohne Punkte zählt als ausgelassen, und ein
  Satz sagt, was fehlt (Entgratbahn.rand_aus).
- Im Gleichlauf (P-2026-10-02-25): Je Kante liegt das Material dort, wohin die beiden Flächen
  von ihr weg zeigen (kanten(): `material`, im Rahmen an der Kante – radial, quer, längs);
  spindel.ist_gleichlauf sagt, ob die Fahrt in der Reihe ihrer Punkte für M3 Gleichlauf ist –
  sonst fährt jedes Stück andersherum (mit M4 umgekehrt). Die Richtung steht damit fest.
- Von Stück zu Stück im Eilgang auf dem Sicherheitsradius, immer zu dem, das am nächsten
  liegt, von seinem Anfang an (ohne feste Richtung: von dem Ende, das näher liegt); beginnt eines, wo das vorige endet (die Naht des
  Zylinders teilt einen Bogen), geht es ohne Abheben weiter. Hinein mit dem Eintauchvorschub
  senkrecht auf den ersten Punkt. Ein Ring rundum wird ganz gefahren und endet, wo er begann
  (die Rundachse dreht eine Umdrehung). Was gerade weitergeht, fasst die Bahn zusammen
  (vierachs_bahn._zusammengefasst), höchstens HOECHSTENS_GRAD Drehung je Satz.
- Eilgang mit Abstand (wie alle 4-Achs-Bahnen, vierachs_bahn.eilgaenge_sichern): hinab bis den
  Sicherheitsabstand über die Berührung, die sichere Höhe mit Reitstock über dem Schutz vor der
  Stange (vierachs_bahn.sicher_radius); zuletzt jeder Eilgang gegen das Teil mit dem um den
  Sicherheitsabstand größeren Fräser – was zu nah käme, fährt den Rest im Eintauchvorschub.
- Längs reicht die Bahn so weit wie die anderen Rundum-Bahnen: nicht näher ans Futter, als
  Fräser oder Halter mit Abstand erlauben (vierachs_bahn._ende).

Gerechnet in (a, q, r, φ) wie vierachs_bahn.Punkt. Läuft ohne Oberfläche.
"""

import math
from collections import OrderedDict
from dataclasses import dataclass, replace

import numpy as np

from . import shape_caches
from . import spindel as sp
from . import vierachs_bahn as vb
from . import vierachs_entgratlage as vl
from . import vierachs_huelle as vh
from .sprache import tr

BREITE = 0.3  # mm – die Fasenbreite, wenn nichts anderes gesagt ist (W-003 V4d)
SCHRITT = vh.SCHRITT_A  # mm – so dicht liegen die Punkte auf einer Kante
VORSCHAU_SCHRITT = 1.0  # mm – für die Vorschau im Assistenten
TOLERANZ = vh.TOLERANZ  # mm – so fein wird das Teil vernetzt
VORSCHAU_TOLERANZ = 0.05  # mm – für die Vorschau im Assistenten
MINDEST_KNICK = 10.0  # Grad – flacher gilt der Übergang als Rundung ohne Grat
FEHLT_AB = 1.0  # mm – so viel darf an den gefahrenen Kanten fehlen, ohne dass es ein Hinweis ist
ENDE_RAND = 1e-3  # mm – so nah an einem Ende des Teils liegt eine Kante auf seiner Stirn
_PROBE = 0.05  # mm – so weit neben der Kante prüft kanten(), ob der Knick nach außen geht
_GLEICH = 1e-6  # mm
SEITE_AB = 0.05  # mm – so weit neben der Kante sagt der Versatz, wo das Material liegt
A, Q, R, PHI, BERUEHRT = range(5)  # die Zeilen eines Stücks (_stuecke)


@dataclass
class Kante:
    """Eine Außenkante einer gewählten Fläche (kanten())."""

    name: str  # „Edge7“
    flaechen: tuple  # („Face3“, „Face1“): die gewählte Fläche und die andere
    laenge: float  # mm
    geschlossen: bool  # ein Ring: Anfang und Ende sind derselbe Punkt
    knick: float  # Grad zwischen den Normalen beider Flächen (90 an einer rechten Kante)
    punkte: np.ndarray  # (n, 3) im Job, der Reihe nach, etwa `schritt` auseinander
    # In der Mitte der Kante im Rahmen dort (radial, quer, längs): wohin sie in der Reihe der
    # Punkte läuft und wo das Material liegt – für den Gleichlauf; None: unbekannt.
    fahrt: tuple = None
    material: tuple = None
    # (n, 2, 3): je Punkt die Normalen beider Flächen (in die Luft), wie `flaechen` gereiht.
    normalen: np.ndarray = None


_KANTEN = OrderedDict()  # (Form, Achsen, Namen, …) -> [Kante]
shape_caches.register(_KANTEN)


def kanten(form, laengs, radial, namen, schritt=SCHRITT, mindest_knick=MINDEST_KNICK):
    """kanten_rechnen(), gemerkt je Form, Achsen, Namen und Werten – der 4-Achs-Assistent
    fragt beim Wechsel zu Schritt 2 danach (0,2 s, P-2026-10-11-55)."""
    namen = tuple(namen) if namen else namen
    schluessel = (
        vh.form_kennung(form),
        tuple(float(c) for c in laengs),
        tuple(float(c) for c in radial),
        tuple(namen or ()),
        float(schritt),
        float(mindest_knick),
    )
    return vh.gemerkt(
        _KANTEN,
        schluessel,
        lambda: kanten_rechnen(form, laengs, radial, namen, schritt, mindest_knick),
    )


def kanten_im_dokument(dokument, job, laengs, radial, namen, schritt=SCHRITT):
    """kanten() für den Nebenrechner: am Modell des Jobs `job` (Name) in der Kopie `dokument` –
    an Manuels Rundgewinde 3,9 s, die sonst bei „Weiter“ das Fenster anhielten."""
    from . import vierachs_rohteil as vr

    form = vr.modell(dokument.getObject(job)).Shape
    return kanten_rechnen(form, tuple(laengs), tuple(radial), list(namen), schritt)


def kanten_rechnen(form, laengs, radial, namen, schritt=SCHRITT, mindest_knick=MINDEST_KNICK):
    """[Kante] – die Außenkanten der Flächen `namen` („Face3“ …; leer: alle) von `form`
    (Part.Shape), jede einmal: wo eine gewählte Fläche mit einer anderen um mindestens
    `mindest_knick` Grad nach außen knickt. Nicht dabei: Innenkanten, tangentiale Übergänge,
    Nähte, und Kanten auf den Stirnen des Teils (vorne nimmt sie das Planen, hinten das
    Abstechen). `laengs` und `radial` wie in vierachs_huelle."""
    import Part

    from . import vierachs_flaechen as vf

    l_, _u, _v = vh.rahmen(laengs, radial)
    flaechen = form.Faces
    gewaehlt = set(vf.nummern(namen)) if namen else set(range(len(flaechen)))
    if not form.Vertexes:
        return []
    a_ecken = np.array([[v.X, v.Y, v.Z] for v in form.Vertexes], dtype=float) @ l_
    a_vorne, a_hinten = float(a_ecken.max()), float(a_ecken.min())
    an_kante = {}  # Kante (hashCode) -> Nummern der Flächen, zu denen sie gehört
    for nummer, flaeche in enumerate(flaechen):
        for kante in flaeche.Edges:
            an_kante.setdefault(kante.hashCode(), set()).add(nummer)
    ergebnis = []
    for i, kante in enumerate(form.Edges):
        nummern = sorted(an_kante.get(kante.hashCode(), ()))
        if len(nummern) != 2 or not any(n in gewaehlt for n in nummern):
            continue  # Naht, offene Kante – oder keine gewählte Fläche daran
        if kante.Length < schritt / 2:
            continue
        mitte = (kante.FirstParameter + kante.LastParameter) / 2
        p = kante.valueAt(mitte)
        e = kante.tangentAt(mitte)
        if e.Length < _GLEICH:
            continue
        e.normalize()
        normalen, hinein = [], []
        for nummer in nummern:
            flaeche = flaechen[nummer]
            normale = flaeche.normalAt(*flaeche.Surface.parameter(p))
            if normale.Length < _GLEICH:
                break
            normale.normalize()
            t = normale.cross(e)  # in der Fläche, quer zur Kante – welche Seite, sagt die Probe
            if t.Length < _GLEICH:
                break
            t.normalize()
            if (
                flaeche.distToShape(Part.Vertex(p - t * _PROBE))[0]
                < flaeche.distToShape(Part.Vertex(p + t * _PROBE))[0]
            ):
                t = -t
            normalen.append(normale)
            hinein.append(t)
        if len(normalen) != 2:
            continue
        knick = math.degrees(math.acos(max(-1.0, min(1.0, normalen[0].dot(normalen[1])))))
        if knick < mindest_knick:
            continue  # eine Rundung, die übergeht
        summe = hinein[0] + hinein[1]
        if summe.Length < _GLEICH:
            continue
        summe.normalize()
        if not form.isInside(p + summe * _PROBE, _GLEICH, True):
            continue  # Innenkante: zwischen den Flächen ist Luft
        punkte = np.array([[q.x, q.y, q.z] for q in kante.discretize(Distance=schritt)])
        if len(punkte) < 2:
            continue
        a = punkte @ l_
        if np.all(np.abs(a - a_vorne) < ENDE_RAND) or np.all(np.abs(a - a_hinten) < ENDE_RAND):
            continue  # auf der Stirn: die gibt es im Job noch nicht
        eigene = next(n for n in nummern if n in gewaehlt)
        andere = next(n for n in nummern if n != eigene)
        fahrt = material = None
        ort = np.array([p.x, p.y, p.z], dtype=float)
        quer_zur_achse = ort - l_ * float(ort @ l_)
        if np.linalg.norm(quer_zur_achse) > _GLEICH:
            e_r = quer_zur_achse / np.linalg.norm(quer_zur_achse)
            e_q = np.cross(l_, e_r)
            rahmen = (e_r, e_q, l_)
            fahrt = tuple(float(np.dot([e.x, e.y, e.z], achse)) for achse in rahmen)
            material = tuple(float(np.dot([summe.x, summe.y, summe.z], achse)) for achse in rahmen)
        je_flaeche = {
            nummer: _normalen(flaechen[nummer], normale, ort, punkte)
            for nummer, normale in zip(nummern, normalen, strict=True)
        }
        ergebnis.append(
            Kante(
                f"Edge{i + 1}",
                (f"Face{eigene + 1}", f"Face{andere + 1}"),
                float(kante.Length),
                bool(kante.isClosed()),
                knick,
                punkte,
                fahrt,
                material,
                np.stack([je_flaeche[eigene], je_flaeche[andere]], axis=1),
            )
        )
    return ergebnis


def _normalen(flaeche, normale, ort, punkte):
    """(n, 3): die Normale der Fläche (in die Luft) an jedem der `punkte`; `normale` ist die an
    der Stelle `ort`. Eben und Zylinder in einem Zug, sonst Punkt für Punkt; nan, wo sie fehlt."""
    import FreeCAD

    mitte = np.array([normale.x, normale.y, normale.z], dtype=float)
    art = type(flaeche.Surface).__name__
    if art == "Plane":
        return np.tile(mitte, (len(punkte), 1))
    if art == "Cylinder":
        achse, zentrum = flaeche.Surface.Axis, flaeche.Surface.Center
        h = np.array([achse.x, achse.y, achse.z], dtype=float)
        c = np.array([zentrum.x, zentrum.y, zentrum.z], dtype=float)

        def radial(p):
            weg = p - c
            weg = weg - np.outer(weg @ h, h)
            return weg / np.linalg.norm(weg, axis=1)[:, None]

        return radial(punkte) * math.copysign(1.0, float(radial(ort[None, :])[0] @ mitte))
    ergebnis = np.full((len(punkte), 3), np.nan)
    for i, p in enumerate(punkte.tolist()):
        try:
            n = flaeche.normalAt(*flaeche.Surface.parameter(FreeCAD.Vector(*p)))
        except Exception:  # noqa: BLE001 – eine Spitze der Fläche: dort ohne Fase
            continue
        if n.Length > _GLEICH:
            n.normalize()
            ergebnis[i] = n.x, n.y, n.z
    return ergebnis


@dataclass(frozen=True)
class Entgratwerte:
    """Was „Rundum entgraten“ braucht; Längen in mm, a längs der Stangenachse im Job."""

    form: object  # fraeserform.Form des Fräsers – Fasenfräser (Kegel) oder Kugel
    stange_radius: float
    breite: float  # die Fasenbreite (mm); beim Kugelfräser die Breite des Kantenbruchs
    a_stange_vorne: float
    a_futter: float
    sicherheit: float = vb.SICHERHEIT
    ueberlauf: float = None  # längs über das Teil hinaus; None: Vorschlag
    abstand_futter: float = vb.ABSTAND_FUTTER
    halter: float = 0.0  # wie bei vierachs_bahn.Schruppwerte
    gleichlauf: bool = True  # im Gleichlauf für M3 (spindel.fuer_m3); False: andersherum
    netz_hoehe: float = 0.0  # wie bei vierachs_bahn.Schruppwerte (vierachs_bahn.mit_netz_hoehe)
    # Die Ränder von Querbohrungen, die der Kugelfräser bei stehender Rundachse mit der Querachse
    # umfährt ([Bohrungsrand], bohrungsraender()) – außen von oben, innen durch die Bohrung.
    raender: tuple = ()
    # Hat die Maschine eine Querachse (Y)? Nur wo der Fasenfräser ohne sie nicht schräg genug an
    # eine Kante kommt, versetzt sie ihn (vierachs_entgratlage).
    querachse: bool = False
    # Hals über der Kugel (mm Radius; None: so dick wie die Kugel – kein Lollipop) und seine Länge
    # (0: unbekannt): Am inneren Rand steht der Hals in der Bohrung.
    hals: float = None
    hals_laenge: float = 0.0
    # > 0: An den Rändern von Querbohrungen zeilt die Kugel diesen Radius ab (rand_laeufe).
    radius: float = 0.0
    # Ein Fräser, der rückwärts schneidet (Schwalbenschwanz, Vor- und Rückwärtsentgrater):
    # (größter Radius, so viel wird er darüber je mm Höhe schmaler, Höhe dieses Kegels, so hoch
    # liegt seine breiteste Stelle über der Spitze) – er fast den INNEREN Rand einer Querbohrung
    # von unten. None: keiner.
    rueck: tuple = None


@dataclass
class Entgratbahn:
    """Ergebnis von entgraten()."""

    punkte: list  # [vierachs_bahn.Punkt], der erste ist der Start (Eilgang, vor der Stange)
    kanten: int  # so viele Kanten fährt sie (ganz oder zum Teil)
    ausgelassen: int  # so viele Kanten erreicht der Fräser nirgends
    laenge: float  # mm im Vorschub an den Kanten
    hinten_frei: float = 0.0  # wie bei vierachs_bahn.Bahn
    raender: int = 0  # so viele Ränder von Querbohrungen fährt sie (bohrungsraender)
    # Warum eine Kante oder ein Rand ausblieb: [(Kanten, Satz)] – der Satz sagt, was fehlt.
    rand_aus: tuple = ()
    fehlt: float = 0.0  # mm – so viel fehlt an den Kanten, die sie nur zum Teil fährt


# --- Ränder von Querbohrungen: mit dem Kugelfräser rundum, die Rundachse steht -----------------
# Forum (FreeCAD, deutsch, 2026-11-23, „mit CAM Workbench Bohrungen entgraten an Drehteil“): „an
# einem Drehteil radiale Bohrungen mittels Kugelfräser am Innen- und AussenØ zu entgraten …
# natürlich mit C-Y Achse“ – Manuel, 2026-11-28: „diese Aufgabenstellung bitte möglich machen …
# mit einem runden Fräser“. Mit drehender Rundachse (wie die anderen Kanten) bricht die Kugel den
# äußeren Rand; den inneren erreicht sie so nie (er liegt im Schatten). Hier steht die Rundachse
# auf der Bohrung, das Werkzeug in ihrer Achse, und Längs- und Querachse fahren mit der Höhe den
# Rand ab (eine Sattelkurve): außen von oben, innen mit einem Lollipop durch die Bohrung hindurch
# von unten gegen die Kante.

RAND_LUFT = 0.2  # mm – so viel Luft brauchen Kugel und Hals zur Wand der Bohrung
RAND_SCHRITT = 0.5  # mm – höchstens so weit liegen die Punkte auf dem Rand auseinander


@dataclass(frozen=True)
class Bohrungsrand:
    """Der Rand einer Querbohrung am Mantel oder an der Innenbohrung des Drehteils."""

    kanten: tuple  # („Edge7“, …) – die Kanten des Modells, aus denen er besteht (Naht: zwei)
    a: float  # mm – wo die Achse der Bohrung längs liegt
    phi: float  # Grad – dorthin stellt die Rundachse die Öffnung dem Werkzeug zu
    radius: float  # mm – der Bohrung
    mantel: float  # mm – Radius des Zylinders um die Stangenachse, den sie schneidet
    innen: bool  # der Rand an der Innenbohrung (die Kugel kommt durch die Bohrung von außen)
    aussen: float  # mm – so weit außen (Radius) beginnt die Bohrung auf dieser Seite
    # mm – eine im Modell schon gezeichnete Fase (ihre Größe an der Wand der Bohrung); 0: scharf.
    # Dann wird so breit gefast wie im Modell – nie tiefer als das Fertigteil.
    fase: float = 0.0


def bohrungsraender(form, laengs, radial, kanten_):
    """([Bohrungsrand], [Kante]): aus den Kanten `kanten_` (kanten()) die Ränder von
    Querbohrungen – eine Zylinderfläche, deren Achse die Stangenachse rechtwinklig schneidet,
    trifft einen Zylinder um die Stangenachse (Mantel oder Innenbohrung) – und die übrigen
    Kanten. Die beiden Hälften an der Naht eines Zylinders sind ein Rand. Ist die Fase (oder
    Rundung) am Rand schon modelliert – eine schmale Fläche zwischen Bohrung und Mantel, wie im
    Teil aus dem Forum (6 × Ø 6 im Rohr Ø 40 / Ø 26, Fase 0,1) –, gilt der Rand mit ihrer Größe
    (Bohrungsrand.fase), und ihre beiden Kanten gehören zu ihm."""
    from . import vierachs_flaechen as vf

    l_, u_, v_ = vh.rahmen(laengs, radial)
    flaechen = form.Faces
    nachbarn = {}  # Fläche -> Nachbarflächen (über eine gemeinsame Kante)
    an_kante = {}
    for nummer, flaeche in enumerate(flaechen):
        for kante in flaeche.Edges:
            an_kante.setdefault(kante.hashCode(), set()).add(nummer)
    for nummern in an_kante.values():
        for a in nummern:
            nachbarn.setdefault(a, set()).update(n for n in nummern if n != a)
    gefunden = OrderedDict()
    rest = []
    uebergang = {}  # Fläche der modellierten Fase -> Schlüssel ihres Rands
    for kante in kanten_:
        rand = schluessel = None
        nummern = vf.nummern(kante.flaechen)
        if len(nummern) == 2:
            for loch, anderer in (nummern, nummern[::-1]):
                rand = _rand_von(flaechen[loch], flaechen[anderer], kante, l_, u_, v_)
                if rand is not None:
                    schluessel = (loch, anderer, round(rand[1], 3))
                    break
                # Eine modellierte Fase dazwischen: `anderer` grenzt an einen Zylinder um die
                # Stangenachse, der mit der Bohrung einen Rand ergäbe.
                for mantel in sorted(nachbarn.get(anderer, ())):
                    if mantel == loch:
                        continue
                    rand = _rand_von(flaechen[loch], flaechen[mantel], kante, l_, u_, v_)
                    if rand is not None:
                        schluessel = (loch, mantel, round(rand[1], 3))
                        uebergang[anderer] = schluessel
                        rand = (*rand, _fase_im_modell(kante, rand, l_, u_, v_))
                        break
                if rand is not None:
                    break
        if rand is None:
            rest.append(kante)
            continue
        eintrag = gefunden.setdefault(schluessel, [[], rand])
        eintrag[0].append(kante.name)
        if len(rand) > 6 and len(eintrag[1]) > 6:
            eintrag[1] = (*eintrag[1][:6], max(eintrag[1][6], rand[6]))
    # Die andere Kante einer modellierten Fase (zum Mantel hin) gehört zum selben Rand.
    uebrig = []
    for kante in rest:
        nummern = vf.nummern(kante.flaechen)
        schluessel = next((uebergang[n] for n in nummern if n in uebergang), None)
        if schluessel is not None and schluessel in gefunden:
            gefunden[schluessel][0].append(kante.name)
        else:
            uebrig.append(kante)
    raender = [
        Bohrungsrand(tuple(namen), *werte[:6], fase=werte[6] if len(werte) > 6 else 0.0)
        for namen, werte in gefunden.values()
    ]
    return raender, uebrig


def _fase_im_modell(kante, rand, l_, u_, v_):
    """So weit (mm) liegt die Kante zwischen Bohrung und modellierter Fase unter (innen: über) dem
    Rand, den Bohrung und Mantel ohne Fase hätten – die Größe der Fase an der Wand der Bohrung."""
    a0, phi, _radius, mantel, innen, _aussen = rand
    c, s_ = math.cos(math.radians(phi)), math.sin(math.radians(phi))
    d = u_ * c + v_ * s_
    quer = kante.punkte @ np.cross(l_, d)
    hoch = np.sqrt(np.maximum(mantel * mantel - quer * quer, 0.0))
    unterschied = (kante.punkte @ d) - hoch if innen else hoch - (kante.punkte @ d)
    return max(float(np.median(unterschied)), 0.0)


def _rand_von(loch, anderer, kante, l_, u_, v_):
    """(a, φ, Radius, Mantelradius, innen, außen) – wenn `loch` eine Querbohrung ist und `anderer`
    ein Zylinder um die Stangenachse; sonst None."""
    f_loch, f_and = loch.Surface, anderer.Surface
    if type(f_loch).__name__ != "Cylinder" or type(f_and).__name__ != "Cylinder":
        return None
    h = np.array([f_loch.Axis.x, f_loch.Axis.y, f_loch.Axis.z], dtype=float)
    c = np.array([f_loch.Center.x, f_loch.Center.y, f_loch.Center.z], dtype=float)
    if abs(float(h @ l_)) > 1e-6:
        return None  # nicht rechtwinklig zur Stange
    if abs(float(c @ np.cross(l_, h))) > 1e-4:
        return None  # geht an der Stangenachse vorbei
    g = np.array([f_and.Axis.x, f_and.Axis.y, f_and.Axis.z], dtype=float)
    m = np.array([f_and.Center.x, f_and.Center.y, f_and.Center.z], dtype=float)
    if abs(abs(float(g @ l_)) - 1.0) > 1e-6 or np.linalg.norm(m - l_ * float(m @ l_)) > 1e-4:
        return None  # kein Zylinder um die Stangenachse
    mantel, radius = float(f_and.Radius), float(f_loch.Radius)
    if radius >= mantel - 1e-6:
        return None
    seite = float(np.mean(kante.punkte @ h))
    if abs(seite) < 1e-6:
        return None
    d = h if seite > 0 else -h
    # Innen: die Außennormale des anderen Zylinders zeigt an der Kante zur Stangenachse.
    p = kante.punkte[len(kante.punkte) // 2]
    import FreeCAD

    ort = FreeCAD.Vector(*[float(x) for x in p])
    normale = anderer.normalAt(*f_and.parameter(ort))
    quer = p - l_ * float(p @ l_)
    innen = float(np.array([normale.x, normale.y, normale.z]) @ quer) < 0
    ecken = np.array([[e.X, e.Y, e.Z] for e in loch.Vertexes], dtype=float)
    aussen = float((ecken @ d).max()) if len(ecken) else mantel
    phi = math.degrees(math.atan2(float(d @ v_), float(d @ u_)))
    return float(c @ l_), phi, radius, mantel, innen, max(aussen, mantel)


def _rand_abstand(kugel, breite, cos_halb, sin_halb):
    """So weit (mm) steht die Mitte der Kugel auf der Winkelhalbierenden vor der Kante, damit der
    Kantenbruch auf beiden Flächen `breite` breit wird: breite = √(R² − d² cos²) − d sin (der
    Schnittkreis in der Fläche, weniger so weit, wie sein Fußpunkt vor der Kante liegt)."""
    unten = np.zeros_like(cos_halb)
    oben = kugel / np.maximum(cos_halb, 1e-9)
    for _ in range(50):
        mitte = 0.5 * (unten + oben)
        b = np.sqrt(np.maximum(kugel**2 - (mitte * cos_halb) ** 2, 0.0)) - mitte * sin_halb
        unten = np.where(b > breite, mitte, unten)
        oben = np.where(b > breite, oben, mitte)
    return 0.5 * (unten + oben)


RAND_TIEFER = 0.5  # mm – so viel tiefer als die Fase steht die Spitze des Fasenfräsers
RAND_NEBEN = 0.2  # mm – so weit steht die Achse des Fasenfräsers mindestens neben der der Bohrung
RUECK_UEBER = 0.3  # mm – so weit über seiner Unterkante beginnt die Fase am Rückwärtsfräser
RAND_GRAT = 0.01  # mm – Grathöhe zwischen den Runden, wenn die Kugel einen Radius abzeilt


def rand_art(form):
    """Womit der Rand gefahren wird: „radien“ (Radienfräser: die Hohlkehle fräst den Radius),
    „fase“ (Fasenfräser: ein Kegel), „kugel“ – oder None (ebene Stirn: geht nicht)."""
    arten = [st.art for st in form.stuecke]
    if "hohl" in arten:
        return "radien"
    if form.nur_kugel:
        return "kugel"
    if any(st.art == "gerade" and st.z_bis > st.z_von + 1e-9 for st in form.stuecke):
        return "fase"
    return "kugel" if form.kugel > 0 else None


def _rand_kante(rand, theta):
    """(Kante, Normale der Bohrungswand, Normale des Mantels) rund um den Rand – im Rahmen (längs,
    quer, Werkzeugachse), die Normalen in die Luft."""
    rl, rm = rand.radius, rand.mantel
    cos, sin = np.cos(theta), np.sin(theta)
    hoch = np.sqrt(rm * rm - (rl * sin) ** 2)  # der Rand: so hoch über der Stangenachse
    kante = np.stack([rl * cos, rl * sin, hoch], axis=1)
    n_loch = np.stack([-cos, -sin, np.zeros_like(cos)], axis=1)  # zur Achse der Bohrung
    n_mantel = np.stack([np.zeros_like(cos), rl * sin / rm, hoch / rm], axis=1)
    if rand.innen:
        n_mantel = -n_mantel
    return kante, n_loch, n_mantel


def rand_laeufe(rand, w, schritt=RAND_SCHRITT):
    """[(a, q, r)] – die Runden der Spitze um den Rand, jede endet, wo sie begann; im Rahmen der
    Bohrung: längs, quer (längs × Richtung der Öffnung) und die Höhe längs der Werkzeugachse. Im
    Gleichlauf für M3 gegen den Uhrzeigersinn, von außen auf die Bohrung gesehen (das Material
    liegt außen um den Rand). Je nach Fräser (rand_art):

    - Kugel, ohne `w.radius`: eine Runde, der Kantenbruch `w.breite` breit.
    - Kugel mit `w.radius`: der Radius abgezeilt – Runden vom Mantel bis zur Wand der Bohrung,
      so dicht, dass RAND_GRAT stehen bleibt.
    - Fasenfräser (nur außen): eine Runde in der Bohrung, die Fase `w.breite` breit auf dem
      Mantel und breite ÷ tan(halber Spitzenwinkel) an der Wand hinab; die Spitze RAND_TIEFER
      tiefer (weniger, wenn die Bohrung dafür zu eng ist).
    - Radienfräser (nur außen): eine Runde, sein Profilradius an der Kante – die Führung an der
      Wand der Bohrung.

    ValueError mit einem Satz, wenn es nicht geht."""
    art = rand_art(w.form)
    if w.rueck and (rand.innen or art != "fase"):
        art = "rueck"  # der Doppelkegel fast außen mit seinem Kegel unten wie ein Fasenfräser
    if art is None:
        raise ValueError(tr("ve.rand.kugel"))
    if rand.fase > 0:
        # Im Modell gezeichnet: so breit wie dort, kein Radius darüber hinaus.
        w = replace(w, breite=rand.fase, radius=0.0)
    rl, rm = rand.radius, rand.mantel
    anzahl = max(24, int(math.ceil(2 * math.pi * rl / schritt)))
    theta = np.linspace(0.0, 2 * math.pi, anzahl + 1)
    if w.gleichlauf:
        theta = -theta  # von längs nach quer läuft es im Uhrzeigersinn (von außen gesehen)
    kante, n_loch, n_mantel = _rand_kante(rand, theta)
    cos, sin = np.cos(theta), np.sin(theta)

    def runde(neben, hoehe):
        """Die Achse `neben` (mm) neben der der Bohrung, in Richtung des Randpunkts."""
        return neben * cos + rand.a, neben * sin, hoehe

    if art == "rueck":
        # Rückwärts fasen (Manuel, 2026-11-28: „wenn es eine 45 Grad Fase ist muss das auch mit
        # einem Entgrater-Fräser gehen“): Der Fräser ist unten am breitesten und wird nach oben
        # schmaler. Er geht in der Achse durch die Bohrung, rückt unter der Wand zur Seite und
        # schneidet mit seinem Kegel von unten: die Fase `breite` breit auf der Innenbohrung und
        # breite ÷ Schräge an der Wand hinauf; die Fase beginnt RUECK_UEBER über seiner Unterkante.
        if not rand.innen:
            raise ValueError(tr("ve.rand.rueck_aussen"))
        unten, schmaler, schneide, ab = (float(x) for x in (*w.rueck, 0.0)[:4])
        hals = unten if w.hals is None else float(w.hals)
        if unten > rl - RAND_LUFT:
            raise ValueError(tr("ve.rand.passt_nicht", d=f"{2 * unten:g}", loch=f"{2 * rl:g}"))
        an_der_wand = w.breite / schmaler
        if RUECK_UEBER + an_der_wand > schneide + 1e-9:
            raise ValueError(
                tr("ve.rand.rueck_kurz", breite=f"{w.breite:g}", schneide=f"{schneide:g}")
            )
        neben = rl + w.breite - unten + schmaler * RUECK_UEBER
        if neben + hals > rl - RAND_LUFT:
            frei = 2 * (rl - RAND_LUFT - neben)
            raise ValueError(tr("ve.rand.hals", hals=f"{2 * hals:g}", frei=f"{max(frei, 0.0):.1f}"))
        if rm < unten + neben + 1.0 or 2 * rm < ab + RUECK_UEBER + 1.0:
            raise ValueError(tr("ve.rand.innen_eng", d=f"{2 * unten:g}", innen=f"{2 * rm:g}"))
        tief = rand.aussen - float(kante[:, 2].min())
        if w.hals_laenge > 0 and w.hals_laenge + schneide < tief + RUECK_UEBER:
            raise ValueError(
                tr("ve.rand.hals_kurz", lang=f"{w.hals_laenge:g}", noetig=f"{tief:.1f}")
            )
        # Die Spitze: RUECK_UEBER unter der Innenbohrung die breiteste Stelle, die Spitze `ab`
        # darunter (beim Doppelkegel sein Kegel nach unten).
        return [runde(neben, kante[:, 2] - RUECK_UEBER - ab)]
    if art == "radien":
        if rand.innen:
            raise ValueError(tr("ve.rand.innen_nur_kugel"))
        hohl = next(st for st in w.form.stuecke if st.art == "hohl")
        profil, spitze = float(hohl.radius), float(hohl.rho_von)
        if spitze >= rl - RAND_NEBEN:
            raise ValueError(tr("ve.rand.fuehrung", d=f"{2 * spitze:g}", loch=f"{2 * rl:g}"))
        # Die Mitte der Hohlkehle auf der Mitte des Radius: Profilradius neben der Wand und unter
        # dem Mantel – die Führung läuft an der Wand der Bohrung.
        return [runde(rl - spitze, kante[:, 2] - profil)]
    if art == "fase":
        if rand.innen:
            raise ValueError(tr("ve.rand.innen_nur_kugel"))
        gerade = next(st for st in w.form.stuecke if st.art == "gerade")
        steigung = (gerade.rho_bis - gerade.rho_von) / (gerade.z_bis - gerade.z_von)  # tan α
        spitze = gerade.rho_von - gerade.z_von * steigung  # der Kegel bis zur Spitze verlängert
        an_der_wand = w.breite / steigung  # so weit reicht die Fase an der Wand hinab
        # Die Spitze so viel tiefer, dass die Achse noch neben der der Bohrung steht – mindestens
        # so viel, dass die Fase über der Rundung der Platte liegt (fraeserform.kegel).
        tiefer = min(RAND_TIEFER, (rl - RAND_NEBEN - spitze) / steigung)
        if tiefer < gerade.z_von - 1e-9 or spitze + tiefer * steigung > rl:
            raise ValueError(
                tr("ve.rand.fase_spitze", d=f"{2 * max(spitze, 0.0):g}", loch=f"{2 * rl:g}")
            )
        oben = spitze + (tiefer + an_der_wand) * steigung  # so breit ist der Kegel oben an der Fase
        if oben > float(w.form.radius) + 1e-6:
            raise ValueError(
                tr("ve.rand.fase_gross", breite=f"{w.breite:g}", d=f"{2 * float(w.form.radius):g}")
            )
        neben = rl - spitze - tiefer * steigung
        return [runde(neben, kante[:, 2] - an_der_wand - tiefer)]
    kugel = float(w.form.kugel)
    hals = kugel if w.hals is None else float(w.hals)
    if rand.innen:
        if kugel > rl - RAND_LUFT:
            raise ValueError(tr("ve.rand.passt_nicht", d=f"{2 * kugel:g}", loch=f"{2 * rl:g}"))
        if rm < 2 * kugel + 1.0:
            raise ValueError(tr("ve.rand.innen_eng", d=f"{2 * kugel:g}", innen=f"{2 * rm:g}"))
    summe = n_loch + n_mantel
    halb = summe / np.linalg.norm(summe, axis=1)[:, None]
    cos_halb = np.einsum("ij,ij->i", halb, n_loch)
    sin_halb = np.sqrt(np.maximum(1.0 - cos_halb**2, 0.0))
    if w.radius > 0:
        # Der Radius an der Kante: seine Mitte im Material, `radius` von beiden Flächen; die Kugel
        # rollt außen darüber – von der Seite des Mantels bis zur Wand der Bohrung.
        mitte_rund = kante - halb * (w.radius / np.maximum(cos_halb, 1e-9))[:, None]
        wirksam = kugel * w.radius / (kugel + w.radius)
        bogen = float(np.max(2 * np.arccos(np.clip(cos_halb, -1.0, 1.0)))) * w.radius
        runden = max(3, int(math.ceil(bogen / (2 * math.sqrt(2 * wirksam * RAND_GRAT)))) + 1)
        mitten = []
        for anteil in np.linspace(0.0, 1.0, runden):
            richtung = (1.0 - anteil) * n_mantel + anteil * n_loch
            richtung /= np.linalg.norm(richtung, axis=1)[:, None]
            mitten.append(mitte_rund + richtung * (w.radius + kugel))
    else:
        mitten = [kante + halb * _rand_abstand(kugel, w.breite, cos_halb, sin_halb)[:, None]]
    if rand.innen:
        neben = max(float(np.hypot(m[:, 0], m[:, 1]).max()) for m in mitten)
        if neben + hals > rl - RAND_LUFT:
            if w.radius > 0:
                raise ValueError(tr("ve.rand.innen_radius"))
            frei = 2 * (rl - RAND_LUFT - neben)
            raise ValueError(tr("ve.rand.hals", hals=f"{2 * hals:g}", frei=f"{max(frei, 0.0):.1f}"))
        tief = rand.aussen - min(float(m[:, 2].min()) for m in mitten)
        if w.hals_laenge > 0 and w.hals_laenge < tief - math.sqrt(max(kugel**2 - hals**2, 0.0)):
            raise ValueError(
                tr("ve.rand.hals_kurz", lang=f"{w.hals_laenge:g}", noetig=f"{tief:.1f}")
            )
    return [(m[:, 0] + rand.a, m[:, 1], m[:, 2] - kugel) for m in mitten]


def _rand_fahren(punkte, rand, w, sicher):
    """Hängt die Fahrt um den Rand an `punkte`; gibt die Länge im Vorschub am Rand zurück (mm).
    Außen: über dem ersten Punkt hinab, rundum (mehrere Runden nacheinander, ohne abzuheben).
    Innen: in der Achse der Bohrung hinab (die Kugel passt hindurch), unten quer an die Kante,
    rundum, zurück in die Achse und hinauf."""
    laeufe = rand_laeufe(rand, w)
    a, q, r = laeufe[0]
    phi = rand.phi + 360.0 * round((punkte[-1].phi - rand.phi) / 360.0)
    oben = rand.aussen + w.sicherheit
    vb._eilgang(punkte, rand.a, sicher, phi)
    if rand.innen:
        punkte.append(vb.Punkt(True, rand.a, oben, phi))
        punkte.append(vb.Punkt(False, rand.a, float(r[0]), phi, True))
        punkte.append(vb.Punkt(False, float(a[0]), float(r[0]), phi, q=float(q[0])))
    else:
        punkte.append(vb.Punkt(True, float(a[0]), sicher, phi, q=float(q[0])))
        knapp = min(sicher, max(oben, float(r[0]) + w.sicherheit))
        punkte.append(vb.Punkt(True, float(a[0]), knapp, phi, q=float(q[0])))
        punkte.append(vb.Punkt(False, float(a[0]), float(r[0]), phi, True, q=float(q[0])))
    laenge = 0.0
    for nummer, (a, q, r) in enumerate(laeufe):
        for i in range(0 if nummer else 1, len(a)):
            punkt = vb.Punkt(False, float(a[i]), float(r[i]), phi, q=float(q[i]))
            laenge += vb._weg(punkte[-1], punkt)
            punkte.append(punkt)
    if rand.innen:
        punkte.append(vb.Punkt(False, rand.a, float(r[-1]), phi))
        punkte.append(vb.Punkt(False, rand.a, oben, phi, frei=True))
        punkte.append(vb.Punkt(True, rand.a, sicher, phi))
    else:
        punkte.append(vb.Punkt(True, float(a[-1]), sicher, phi, q=float(q[-1])))
        punkte.append(vb.Punkt(True, rand.a, sicher, phi))
    return laenge


def entgraten(netz, laengs, radial, werte, kanten_):
    """Die Bahn „Rundum entgraten“ (Entgratbahn) an den Kanten `kanten_` ([Kante]) mit den
    Werten `werte`; `netz` ist das ganze Teil (vierachs_huelle.vernetze), `laengs` und `radial`
    wie in vierachs_huelle. ValueError mit einem Satz, wenn es nicht geht."""
    w = vb.mit_netz_hoehe(werte, netz, laengs, radial)  # mit Reitstock: über dem Schutz
    form = w.form
    radius = form.radius
    if w.breite <= 0:
        raise ValueError(tr("ve.fehler.breite"))
    if not kanten_ and not w.raender:
        raise ValueError(tr("ve.fehler.keine_kanten"))
    a_teil = netz.punkte @ vh.rahmen(laengs, radial)[0]
    teil_vorne, teil_hinten = float(a_teil.max()), float(a_teil.min())
    ueberlauf = vb.ueberlauf_vorschlag(radius) if w.ueberlauf is None else w.ueberlauf
    a_anfang = w.a_stange_vorne + radius + w.sicherheit
    a_ende = vb._ende(teil_hinten, ueberlauf, radius, w)
    if a_ende >= teil_vorne + radius:
        raise ValueError(vb._kein_platz(radius, w))
    hinten_frei = max(0.0, a_ende - radius - teil_hinten)
    if kanten_ and (rand_art(form) == "radien" or (w.rueck and rand_art(form) != "fase")):
        raise ValueError(tr("ve.rand.radien_nur_bohrung"))
    if kanten_ and form.kugel <= 0 and vl.cone_of(form) is None:
        raise ValueError(tr("ve.fehler.form"))
    sicher = vb.sicher_radius(w)
    punkte = [vb.Punkt(True, a_anfang, sicher, 0.0)]
    stuecke = []  # (Zeilen a, q, r, φ in Grad, Berührung; Richtung fest) je Stück, das er fährt
    gefahren = ausgelassen = 0
    rand_aus = []
    fehlt = 0.0
    lage, nummer, innen = _lagen(netz, laengs, radial, w, kanten_, a_ende, a_anfang)
    for i, kante in enumerate(kanten_):
        k = np.flatnonzero(nummer == i)
        gut = lage.good[k]
        spalten = (lage.a[k], lage.q[k], lage.r[k], lage.phi[k], lage.contact[k])
        eigene = _stuecke(gut, np.stack(spalten), kante)
        if not eigene:
            ausgelassen += 1
            rand_aus.append(((kante.name,), _grund(lage, k, w, innen[k])))
            continue
        gefahren += 1
        fehlt += kante.laenge * float(1.0 - gut.mean())
        richtung = _richtung(kante, w.gleichlauf, lage.side[k][len(k) // 2])
        if richtung is not None:  # fest: in der Reihe der Punkte (True) oder andersherum
            eigene = [(s if richtung else s[:, ::-1], True) for s, _fest in eigene]
        stuecke += eigene
    # Die Ränder der Querbohrungen (bohrungsraender): je Rand, ob die Kugel ihn fahren kann.
    rand_gut = []
    kanten_aus = len(rand_aus)
    for rand in w.raender:
        try:
            rand_laeufe(rand, w)
        except ValueError as grund:
            rand_aus.append((rand.kanten, str(grund)))
            continue
        if a_ende - vb.GLEICH <= rand.a <= a_anfang + vb.GLEICH:
            rand_gut.append(rand)
        else:
            rand_aus.append((rand.kanten, tr("ve.rand.futter")))
    if gefahren == 0 and not rand_gut:
        raise ValueError(rand_aus[0][1] if rand_aus else tr("ve.fehler.nichts"))
    # Im Eilgang hinab bis den Sicherheitsabstand über die Berührung – bis 0.379 über die Spitze
    # in der Kante; die allgemeine Prüfung danach auch seitlich: An
    # der Abflachung auf der Welle Ø 36 kam die Flanke des Fasenfräsers dem Teil 0,24 mm zu nah,
    # wo eine Mantelnut die Abflachung kreuzt, 0,92 mm (eigene Messung, eilgang4).
    laenge = _fahrten(punkte, stuecke, sicher, w.sicherheit) if stuecke else 0.0
    punkte, _geaendert = vb.eilgaenge_am_teil(punkte, netz, laengs, radial, form, w.sicherheit)
    # Danach die Ränder, der nächste zuerst – ihre Wege in und über der Bohrung sind hier
    # gerechnet (rand_punkte: Kugel und Hals passen), die Eilgänge enden über dem Teil.
    offen = list(rand_gut)
    while offen:
        vorher = punkte[-1]
        naechster = min(
            offen,
            key=lambda r_: abs(r_.a - vorher.a)
            + abs((r_.phi - vorher.phi + 180.0) % 360.0 - 180.0) / 360.0,
        )
        offen.remove(naechster)
        laenge += _rand_fahren(punkte, naechster, w, sicher)
    letzter = punkte[-1]
    vb._eilgang(punkte, a_anfang, sicher, letzter.phi)
    return Entgratbahn(
        punkte,
        gefahren + len(rand_gut),
        ausgelassen + len(rand_aus) - kanten_aus,
        laenge,
        hinten_frei,
        raender=len(rand_gut),
        rand_aus=tuple(rand_aus),
        fehlt=fehlt,
    )


def _lagen(netz, laengs, radial, w, kanten_, a_ende, a_anfang):
    """(vierachs_entgratlage.Placed, Nummer der Kante je Punkt, zeigt sie dort zur Achse) – wo der
    Fräser an allen Punkten aller Kanten steht."""
    rahmen = np.stack(vh.rahmen(laengs, radial))
    if kanten_:
        punkte = np.concatenate([k.punkte for k in kanten_]) @ rahmen.T
        normalen = np.concatenate([k.normalen for k in kanten_]) @ rahmen.T
    else:
        punkte, normalen = np.zeros((0, 3)), np.zeros((0, 2, 3))
    nummer = np.repeat(np.arange(len(kanten_)), [len(k.punkte) for k in kanten_]).astype(int)
    phi, r = np.arctan2(punkte[:, 2], punkte[:, 1]), np.hypot(punkte[:, 1], punkte[:, 2])
    alle = vl.Edges(punkte, normalen[:, 0], normalen[:, 1], phi, r)
    return (
        vl.place(
            netz, laengs, radial, w.form, w.breite, w.querachse, alle, nummer, a_ende, a_anfang
        ),
        nummer,
        (normalen.sum(axis=1)[:, 1:] * punkte[:, 1:]).sum(axis=1) < 0,
    )


def _grund(lage, k, w, innen):
    """Der Satz, warum eine Kante (ihre Punkte `k`) ganz ausbleibt; `innen` je Punkt: zeigt sie
    dort zur Achse?"""
    if innen.mean() > 0.5:
        return tr("ve.kante.innen")
    if not lage.shape[k].any():
        if w.form.kugel > 0:
            return tr("ve.kante.kugel")
        return tr("ve.kante.flanke") if w.querachse else tr("ve.kante.querachse")
    if not lage.reach[k].any():
        return tr("ve.kante.futter")
    return tr("ve.kante.platz")


def _richtung(kante, gleichlauf, seite):
    """Fährt der Fräser die Kante in der Reihe ihrer Punkte im Gleichlauf (True), andersherum
    (False) – oder ist es unbekannt (None)? Das Werkzeug zeigt radial zur Achse; `seite`: von
    seiner Achse zur Kante (quer, längs) – dort liegt das Material."""
    if kante.fahrt is None or kante.material is None:
        return None
    material = kante.material
    if float(np.hypot(*seite)) > SEITE_AB:
        material = (0.0, float(seite[0]), float(seite[1]))
    return sp.ist_gleichlauf((-1.0, 0.0, 0.0), kante.fahrt, material) == bool(gleichlauf)


def _stuecke(gut, werte, kante):
    """[(Zeilen a, q, r, φ in Grad, Berührung; Richtung fest)] – die Stücke der Kante, die der
    Fräser fährt: die zusammenhängenden guten Punkte, mindestens zwei. Ein Ring, der ganz geht,
    ist ein Stück und endet, wo er begann; mit Lücke beginnt er hinter einer."""

    def in_grad(teil):
        teil = teil.copy()
        teil[PHI] = np.degrees(np.unwrap(teil[PHI]))
        return teil

    if kante.geschlossen and len(gut) > 2:
        if gut.all():
            return [(in_grad(werte), False)]
        # Ohne den doppelten Endpunkt, und so gedreht, dass es hinter einer Lücke beginnt.
        gut, werte = gut[:-1], werte[:, :-1]
        luecken = np.flatnonzero(~gut)
        erste_luecke = int(luecken[0]) if len(luecken) else 0
        reihe = (np.arange(len(gut)) + erste_luecke + 1) % len(gut)
        gut, werte = gut[reihe], werte[:, reihe]
    return [  # ein Punkt allein ist kein Stück
        (in_grad(werte[:, von:bis]), False) for von, bis in _laeufe(gut) if bis - von >= 2
    ]


def _laeufe(gut):
    """[(von, bis)] – die Läufe aufeinanderfolgender guter Punkte, `bis` ausschließlich."""
    if not len(gut):
        return []
    wechsel = np.flatnonzero(np.diff(gut.astype(np.int8)))
    anfaenge = np.concatenate([[0], wechsel + 1])
    enden = np.concatenate([wechsel + 1, [len(gut)]])
    return [(int(von), int(bis)) for von, bis in zip(anfaenge, enden, strict=True) if gut[von]]


def _fahrten(punkte, stuecke, sicher, sicherheit):
    """Die Stücke an die Bahn, immer das nächste zuerst: im Eilgang über das nähere Ende,
    `sicherheit` über die Berührung der Kante, mit dem Eintauchvorschub hinein, an der Kante
    entlang – ohne Abheben weiter, wo ein Stück beginnt, wo das vorige endet –, am Ende radial
    hinaus. Gibt die Länge im Vorschub an den Kanten zurück (mm)."""
    offen = list(stuecke)
    laenge = 0.0
    unten = False  # die Spitze steht an der Kante (noch nicht abgehoben)
    while offen:
        vorher = punkte[-1]
        # Das Stück, das am nächsten liegt – und von welchem Ende (beim Ring: welchem Punkt).
        beste = None
        for i, (s, fest) in enumerate(offen):
            abstaende = _abstand(vorher, s)
            ring = _ist_ring(s)
            enden = abstaende[[0]] if fest else abstaende[[0, -1]]  # fest: nur vom Anfang
            k = int(np.argmin(abstaende[:-1] if ring else enden))
            weit = float((abstaende[:-1] if ring else enden)[k])
            if beste is None or weit < beste[0]:
                beste = (weit, i, k, ring)
        weit, i, k, ring = beste
        s, _fest = offen.pop(i)
        if ring:
            reihe = (np.arange(s.shape[1] - 1) + k) % (s.shape[1] - 1)
            s = s[:, reihe]
            s[PHI] = np.degrees(np.unwrap(np.radians(s[PHI])))
            schluss = s[:, :1].copy()
            schluss[PHI] += math.copysign(360.0, (s[PHI, -1] - s[PHI, 0]) or 1.0)
            s = np.hstack([s, schluss])
        elif k == 1:
            s = s[:, ::-1].copy()
        # Der Winkel fortlaufend: so nah an dem, wo die Bahn steht, wie es geht.
        s[PHI] += 360.0 * round((vorher.phi - s[PHI, 0]) / 360.0)
        # Zusammenfassen, wo es gerade weitergeht – höchstens HOECHSTENS_GRAD Drehung je Satz.
        schritt = float(np.abs(np.diff(s[PHI])).max())
        hoechstens = max(1, int(vb.HOECHSTENS_GRAD / schritt)) if schritt > 1e-9 else s.shape[1]
        bleibt = _gerade_weiter(s, hoechstens)
        a0, q0, r0, phi0, beruehrt = (float(x) for x in s[:, 0])
        anschluss = unten and weit < SCHRITT and abs(r0 - vorher.r) < vb.BAHN_TOLERANZ
        if not anschluss:
            if unten:
                punkte.append(vb.Punkt(True, vorher.a, sicher, vorher.phi, q=vorher.q))
            vb._eilgang(punkte, a0, sicher, phi0)
            if q0:
                punkte.append(vb.Punkt(True, a0, sicher, phi0, q=q0))
            knapp = min(sicher, max(beruehrt, r0) + sicherheit)
            if knapp < sicher:
                punkte.append(vb.Punkt(True, a0, knapp, phi0, q=q0))
            punkte.append(vb.Punkt(False, a0, r0, phi0, True, q=q0))
        for i in bleibt[1:]:
            punkt = vb.Punkt(
                False, float(s[A, i]), float(s[R, i]), float(s[PHI, i]), q=float(s[Q, i])
            )
            laenge += vb._weg(punkte[-1], punkt)
            punkte.append(punkt)
        unten = True
    letzter = punkte[-1]
    punkte.append(vb.Punkt(True, letzter.a, sicher, letzter.phi, q=letzter.q))
    return laenge


def _gerade_weiter(s, hoechstens):
    """Die Punkte des Stücks, die bleiben: dazwischen laufen a, q, r und der Bogen auf dem Radius
    gerade – auf BAHN_TOLERANZ genau, die Höhe nie unter einem ausgelassenen Punkt. Höchstens
    `hoechstens` Punkte weit."""
    weite = np.maximum(np.abs(s[R]).max(), 1.0)
    werte = np.stack([s[A], s[Q], s[R], np.radians(s[PHI]) * weite])
    ab = np.array([vb.BAHN_TOLERANZ, vb.BAHN_TOLERANZ, 0.0, vb.BAHN_TOLERANZ]) + 1e-9
    auf = np.full(4, vb.BAHN_TOLERANZ)
    bleibt = [0]
    unten, oben = np.full(4, -np.inf), np.full(4, np.inf)  # erlaubte Steigung ab dem Anfang
    for i in range(1, werte.shape[1]):
        anfang = bleibt[-1]
        steigung = (werte[:, i] - werte[:, anfang]) / (i - anfang)
        if i - anfang > hoechstens or (steigung < unten).any() or (steigung > oben).any():
            anfang = i - 1
            bleibt.append(anfang)
            unten, oben = np.full(4, -np.inf), np.full(4, np.inf)
        weg = werte[:, i] - werte[:, anfang]
        unten = np.maximum(unten, (weg - ab) / (i - anfang))
        oben = np.minimum(oben, (weg + auf) / (i - anfang))
    if bleibt[-1] != werte.shape[1] - 1:
        bleibt.append(werte.shape[1] - 1)
    return bleibt


def _ist_ring(s):
    """Endet das Stück, wo es begann, eine Umdrehung weiter?"""
    return (
        s.shape[1] > 2
        and np.abs(s[:PHI, 0] - s[:PHI, -1]).max() < _GLEICH
        and abs(abs(s[PHI, -1] - s[PHI, 0]) - 360.0) < 1e-6
    )


def _abstand(punkt, s):
    """Wie weit (mm, grob) die Stellen des Stücks von `punkt` (vierachs_bahn.Punkt) liegen: längs
    und quer plus der Bogen auf dem Radius – um ganze Umdrehungen bereinigt."""
    dphi = np.radians((s[PHI] - punkt.phi + 180.0) % 360.0 - 180.0)
    return np.abs(s[A] - punkt.a) + np.abs(s[Q] - punkt.q) + np.abs(dphi) * np.maximum(s[R], 1.0)
