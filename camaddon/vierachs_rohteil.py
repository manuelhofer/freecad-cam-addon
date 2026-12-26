# SPDX-License-Identifier: LGPL-2.1-or-later
"""Teil in die Stange: Lage, Mitte und Stange für die 4-Achs-Bearbeitung
(Spezifikation W-003, Abschnitt 5).

Eine ebene Stirnfläche des Teils kommt vorne an eine runde Stange: Ihre
Außennormale wird zur Stangenachse nach vorne, und die Fläche liegt bei
a = 0 – wie Z0 an der Drehmaschine; das Teil liegt bei a ≤ 0. Mittig heißt
wahlweise „Mitte der runden Fläche“ oder „ganzes Teil möglichst mittig“ –
der kleinste Kreis um das Teil, in Achsrichtung gesehen. Wohin die
Stangenachse im Job zeigt, sagt die Maschine (vierachs_achsen) oder der
Buchstabe der Rundachse: A liegt in X, B in Y, C in Z (Abschnitt 4). So legt
FreeCADs Bahnanzeige spätere Bahnen von selbst richtig um das Teil – sie
dreht A um X, B um Y und C um Z.

Eine runde Fläche (Zylinder, Kegel, Kugel, Torus – ein Drehteil, V2b) geht auch: Ihre Achse
wird die Stangenachse, vorne liegt das Ende des Teils, an dem man geklickt hat (`nahe`), und
„Umdrehen“ tauscht die Enden; die Mitte der Fläche ist ihre Achse. Eine ebene Fläche „umgedreht“
liegt am Futter und wird abgestochen – vorne ist das andere Ende (eine Figur auf ihrer
Standfläche, etwa aus einem STL; P-2026-10-11-100).

Teuer ist nur das Vermessen einer Fläche (Tessellierung, Hülle, kleinster
Kreis); vermesse() macht es einmal, lage() rechnet daraus für jede Mitte,
Drehlage und Rundachse sofort – der Assistent ruft es bei jeder Eingabe.

richte_ein() baut daraus einen CAM-Job: Das Teil liegt im Modell-Klon des
Jobs an seiner Stelle, das Original bleibt, wo es ist; das Rohteil ist ein
Zylinder. Die Transaktion hält der Aufrufer (der Assistent in
gui_vierachs.py), damit ein Klick ein Schritt Rückgängig bleibt.

Läuft ohne Oberfläche.
"""

import math
import random
from dataclasses import dataclass

import FreeCAD
import Part

from . import formteile as ft
from . import shape_caches
from .job_operationen import operationen_von
from .sprache import tr

# Rundachse ohne Maschine → (Stangenachse nach vorne, woher das Werkzeug
# kommt), in den Achsen des Jobs.
ACHSEN = {
    "A": (FreeCAD.Vector(1, 0, 0), FreeCAD.Vector(0, 0, 1)),
    "B": (FreeCAD.Vector(0, 1, 0), FreeCAD.Vector(0, 0, 1)),
    "C": (FreeCAD.Vector(0, 0, 1), FreeCAD.Vector(1, 0, 0)),
}

MITTE_AUTO = "auto"  # die runde Fläche, wenn das Teil so passt – sonst das ganze Teil
MITTE_FLAECHE = "flaeche"
MITTE_TEIL = "teil"

# Vorschläge (Spezifikation W-003, Abschnitt 15) – im Assistenten einstellbar.
PLANAUFMASS = 1.0  # mm
ABSTECHBREITE = 3.0  # mm
SPANNLAENGE = 30.0  # mm
RUNDACHSE = "A"

# So tief steckt die Stange im Futter – am Job, damit „Auf der Maschine prüfen“ den
# Nullpunkt so vorschlägt (W-003 V2c); ausgeblendet.
EIGENSCHAFT_SPANNLAENGE = "CamAddonSpannlaenge"
# Die Vermessungen des Teils, am Job gemerkt (JSON, vermessungen_am_job_merken): An Manuels
# Rundgewinde kostet eine Vermessung 30 s – nach dem Laden der Datei rechnete einstellung() sie beim
# Ändern einer Operation und im Prüffenster im Fenster noch einmal (Manuel, 2026-11-27).
EIGENSCHAFT_VERMESSUNGEN = "CamAddonVermessungen"
# Die Abstechbreite – am Job, weil die Lücke hinter dem Teil auch größer sein kann (der
# Fräser braucht Platz, V3f): So rechnet einstellung() sie zurück; ausgeblendet.
EIGENSCHAFT_ABSTECHBREITE = "CamAddonAbstechbreite"
# In geschwenkter Lage (vierachs_achsen.geschwenkt, „C, A auf 90°“): die festen Rundachsen wie
# „A90“ – die Stange steht dann im Dreibackenfutter auf dem Rundtisch (spannung.tischfutter);
# ausgeblendet. Fehlt sie oder ist sie leer: die Stange steckt im Futter der Maschine.
EIGENSCHAFT_SCHWENK = "CamAddonSchwenk"
# … und wie die Steuerung die feste Stellung zeigt („A −90°“, DIN 66217 – vierachs_achsen
# Stangenachse.anzeige): für das Einrichtblatt, das die Maschine nicht kennt; ausgeblendet.
EIGENSCHAFT_SCHWENK_ANZEIGE = "CamAddonSchwenkAnzeige"
# Mit Reitstock (Manuel, 2026-11-15: „vll sogar mit einem reitstock stützen“): Die Spitze stützt
# die Stange vorn in einer Zentrierbohrung; am Job, damit Bahnen (reitstock.mit_schutz),
# Einrichtblatt und „Auf der Maschine prüfen“ (reitstock.anstellen) es wissen; ausgeblendet.
EIGENSCHAFT_REITSTOCK = "CamAddonReitstock"
# mm – so lang ist die Stange mit Reitstock mindestens vor dem Teil: die Zentrierbohrung
# DIN 332-1 A 4 × 8,5 reicht 3,9 mm (Senkung 60°) plus die Bohrung Ø 4 rund 4 mm hinein, dazu
# 2 mm Material bis zum Teil – sonst säße die Bohrung im fertigen Teil.
REITSTOCK_ZAPFEN = 10.0
# Ragt die Stange weiter als so viel mal ihr Ø aus dem Futter, ist „Mit Reitstock“ vorbelegt
# (Auftrag 2026-11-15: „an, wenn die Stange länger als 3 × Ø aus dem Futter ragt“) – die übliche
# Faustregel fürs Drehen und Fräsen zwischen Spitzen, sonst federt die Stange weg.
REITSTOCK_AB = 3.0

MIN_AUFMASS = 1.0  # mm am Radius, mindestens, beim Vorschlag für den Stangen-Ø
STUFE_MM = 5.0  # Stangen-Ø in 5-mm-Schritten …
STUFE_ZOLL = 25.4 / 8  # … oder in 1/8"
TESSELLIERUNG = 0.01  # mm – so nah folgen die Punkte gekrümmten Flächen
GENAU = 1e-6  # mm – kleiner als das gilt als gleich


@dataclass
class Vermessung:
    """Was an Teil und Stirnfläche teuer zu rechnen ist – einmal je Fläche (vermesse())."""

    normale: FreeCAD.Vector  # Außennormale der Fläche = Stangenachse nach vorne
    quer: tuple  # zwei Einheitsvektoren quer zur Achse (u, v)
    hoehe: float  # Lage der Fläche längs der Normale
    kreis: tuple  # (Mitte, Radius) der runden Fläche, oder None
    mitte_flaeche: tuple  # Mitte der Fläche, quer gesehen (x, y)
    mitte_teil: tuple  # Mitte des kleinsten Kreises um das Teil, quer gesehen (x, y)
    noetig: dict  # Ø, den die Stange je Mitte mindestens braucht (mm)
    vorne: float  # a des vordersten Punkts (meist 0)
    hinten: float  # a des hintersten Punkts (negativ)
    rund: bool = False  # eine runde Fläche (V2b): ihre Achse ist die Stangenachse

    @property
    def laenge(self):
        """Länge des Teils längs der Stange."""
        return self.vorne - self.hinten


@dataclass
class Lage:
    """Wo das Teil in der Stange liegt – Ergebnis von lage()."""

    placement: FreeCAD.Placement  # vom Teil (Weltkoordinaten) in den Job
    mitte: str  # MITTE_FLAECHE oder MITTE_TEIL – die, mit der gerechnet wurde
    vermessung: Vermessung

    @property
    def durchmesser(self):
        """Der Ø, den die Stange mit dieser Mitte mindestens braucht."""
        return self.vermessung.noetig[self.mitte]


@dataclass
class Stange:
    """Die runde Stange: Ø und die Längen vor und hinter dem Teil (mm).

    Hinter dem Teil bis zur Spannfläche liegt die Lücke: die Abstechbreite – oder
    mehr, wenn ein Fräser dort Platz braucht (`frei_hinten`: Überlauf, Fräserradius
    und Abstand zum Futter, V3f).
    """

    durchmesser: float
    planaufmass: float = PLANAUFMASS
    abstechbreite: float = ABSTECHBREITE
    spannlaenge: float = SPANNLAENGE
    frei_hinten: float = 0.0
    reitstock: bool = False  # vorn stützt ein Reitstock (EIGENSCHAFT_REITSTOCK)

    @property
    def luecke(self):
        """Vom hinteren Ende des Teils bis zur Spannfläche (mm)."""
        return max(self.abstechbreite, self.frei_hinten)

    @property
    def vorn(self):
        """So weit reicht die Stange vor das Teil (mm): das Planaufmaß – mit Reitstock mindestens
        der Zapfen für die Zentrierbohrung (REITSTOCK_ZAPFEN)."""
        if self.reitstock:
            return max(self.planaufmass, REITSTOCK_ZAPFEN)
        return self.planaufmass


def ist_eben(flaeche):
    """Ist die Fläche eben? Auch eine eben liegende B-Spline-Fläche zählt."""
    return flaeche.findPlane() is not None


def aussennormale(flaeche):
    """Die Normale der ebenen Fläche, vom Material weg, als Einheitsvektor.

    `normalAt` beachtet die Orientierung der Fläche im Körper – an einer
    Unterseite zeigt sie nach unten (ausprobiert, P-2026-09-26-78).
    """
    u0, u1, v0, v1 = flaeche.ParameterRange
    normale = flaeche.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
    normale.normalize()
    return normale


def kreis_der_flaeche(flaeche):
    """(Mitte, Radius), wenn die Außenkante der Fläche ein Kreis ist – auch aus
    mehreren Bögen mit gleicher Mitte und gleichem Radius; sonst None."""
    kurven = [kante.Curve for kante in flaeche.OuterWire.Edges]
    if not kurven or not all(isinstance(kurve, Part.Circle) for kurve in kurven):
        return None
    mitte, radius = kurven[0].Center, kurven[0].Radius
    for kurve in kurven[1:]:
        if (kurve.Center - mitte).Length > GENAU or abs(kurve.Radius - radius) > GENAU:
            return None
    return FreeCAD.Vector(mitte), radius


def konvexe_huelle(punkte):
    """Die Ecken der konvexen Hülle ebener Punkte [(x, y), …], gegen den Uhrzeigersinn
    (Monotone Chain). Doppelte Punkte zählen einmal."""
    sortiert = sorted(set(punkte))
    if len(sortiert) <= 2:
        return sortiert

    def links_herum(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]) > 0

    unten, oben = [], []
    for punkt in sortiert:
        while len(unten) >= 2 and not links_herum(unten[-2], unten[-1], punkt):
            unten.pop()
        unten.append(punkt)
    for punkt in reversed(sortiert):
        while len(oben) >= 2 and not links_herum(oben[-2], oben[-1], punkt):
            oben.pop()
        oben.append(punkt)
    return unten[:-1] + oben[:-1]


def kleinster_kreis(punkte):
    """(x, y, r): der kleinste Kreis um ebene Punkte [(x, y), …].

    Welzl als Schleife statt Rekursion (Python stieße bei vielen Punkten an
    seine Rekursionsgrenze), in fester zufälliger Reihenfolge – dasselbe Teil
    gibt immer dasselbe Ergebnis. Für viele Punkte vorher konvexe_huelle():
    der Kreis ist derselbe, die Rechnung viel kürzer.
    """
    folge = list(punkte)
    if not folge:
        return 0.0, 0.0, 0.0
    random.Random(1).shuffle(folge)
    kreis = (folge[0][0], folge[0][1], 0.0)
    for i in range(1, len(folge)):
        if _im_kreis(kreis, folge[i]):
            continue
        kreis = (folge[i][0], folge[i][1], 0.0)
        for j in range(i):
            if _im_kreis(kreis, folge[j]):
                continue
            kreis = _kreis_durch_zwei(folge[i], folge[j])
            for k in range(j):
                if not _im_kreis(kreis, folge[k]):
                    kreis = _kreis_durch_drei(folge[i], folge[j], folge[k])
    return kreis


def _im_kreis(kreis, punkt):
    return math.hypot(punkt[0] - kreis[0], punkt[1] - kreis[1]) <= kreis[2] + GENAU


def _kreis_durch_zwei(a, b):
    """Der Kreis mit der Strecke a–b als Durchmesser."""
    x, y = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    return x, y, math.hypot(a[0] - x, a[1] - y)


def _kreis_durch_drei(a, b, c):
    """Der Umkreis dreier Punkte; liegen sie auf einer Geraden, der Kreis um die beiden
    äußersten."""
    bx, by = b[0] - a[0], b[1] - a[1]
    cx, cy = c[0] - a[0], c[1] - a[1]
    nenner = 2 * (bx * cy - by * cx)
    if abs(nenner) < 1e-12:
        return max(
            (_kreis_durch_zwei(*paar) for paar in ((a, b), (a, c), (b, c))),
            key=lambda kreis: kreis[2],
        )
    b2, c2 = bx * bx + by * by, cx * cx + cy * cy
    x = (cy * b2 - by * c2) / nenner
    y = (bx * c2 - cx * b2) / nenner
    return a[0] + x, a[1] + y, math.hypot(x, y)


def _quer(achse):
    """Zwei Einheitsvektoren quer zur Achse und rechtwinklig zueinander."""
    hilfe = FreeCAD.Vector(1, 0, 0) if abs(achse.x) < 0.9 else FreeCAD.Vector(0, 1, 0)
    u = achse.cross(hilfe)
    u.normalize()
    v = achse.cross(u)
    v.normalize()
    return u, v


def achse_der_runden(flaeche):
    """(Punkt auf der Achse, Richtung) einer runden Fläche – Zylinder, Kegel, Kugel, Torus –,
    sonst None."""
    flaeche_ = flaeche.Surface
    if not isinstance(flaeche_, (Part.Cylinder, Part.Cone, Part.Sphere, Part.Toroid)):
        return None
    richtung = FreeCAD.Vector(flaeche_.Axis)
    if richtung.Length < GENAU:
        return None
    richtung.normalize()
    return FreeCAD.Vector(flaeche_.Center), richtung


TURNED = 1.5  # up to this many times the radius of its mantle, a part counts as turned about it


def stirn_vorschlag(form):
    """The face to put at the front of the bar when nobody clicked one: at a part turned about one
    clear axis, the flat end face at the end towards +X, +Y or +Z – "FaceN" –, without a flat end
    its largest mantle face. None when no axis stands out (a block, a plate with a bore, two
    shafts crossing): then the user has to say which end is the front."""
    if len(form.Solids) != 1:
        return None
    achsen = []  # [direction, point, area, radius, (area, index) of the largest mantle face]
    for i, flaeche in enumerate(form.Faces):
        surface = flaeche.Surface
        if not isinstance(surface, (Part.Cylinder, Part.Cone)):
            continue
        punkt, richtung = achse_der_runden(flaeche)
        u0, u1, v0, v1 = flaeche.ParameterRange
        mitte = flaeche.valueAt((u0 + u1) / 2, (v0 + v1) / 2)
        quer = (mitte - punkt) - richtung * (mitte - punkt).dot(richtung)
        if flaeche.normalAt((u0 + u1) / 2, (v0 + v1) / 2).dot(quer) <= 0:
            continue  # a bore looks towards its axis
        for eintrag in achsen:
            versatz = punkt - eintrag[1]
            daneben = versatz - eintrag[0] * versatz.dot(eintrag[0])
            if abs(abs(eintrag[0].dot(richtung)) - 1.0) < 1e-6 and daneben.Length < 1e-3:
                break
        else:
            eintrag = [richtung, punkt, 0.0, 0.0, (0.0, 0)]
            achsen.append(eintrag)
        eintrag[2] += flaeche.Area
        eintrag[3] = max(eintrag[3], quer.Length)
        eintrag[4] = max(eintrag[4], (flaeche.Area, i))
    achsen.sort(key=lambda e: -e[2])
    if not achsen or (len(achsen) > 1 and achsen[1][2] > achsen[0][2] / 2):
        return None
    richtung, punkt, _flaeche, radius, groesste = achsen[0]
    if max(richtung, key=abs) < 0:
        richtung = richtung * -1.0
    for ecke in form.Vertexes:
        weg = ecke.Point - punkt
        if (weg - richtung * weg.dot(richtung)).Length > TURNED * radius:
            return None
    enden = []
    for i, flaeche in enumerate(form.Faces):
        if ist_eben(flaeche):
            entlang = aussennormale(flaeche).dot(richtung)
            if abs(abs(entlang) - 1.0) < 1e-6:
                hoehe = (flaeche.CenterOfMass - punkt).dot(richtung) * entlang
                enden.append((entlang > 0, hoehe, flaeche.Area, i))
    if not enden:
        return f"Face{groesste[1] + 1}"
    return f"Face{max(enden)[3] + 1}"


def vermesse(form, flaeche, nahe=None, umgedreht=False):
    """Vermisst Teil und Stirnfläche (Vermessung) – beide in Weltkoordinaten.

    Eine runde Fläche (achse_der_runden, V2b): ihre Achse wird die Stangenachse, nach vorne
    das Ende des Teils, das `nahe` (der angeklickte Punkt; ohne: die Mitte der Fläche) näher
    liegt – `umgedreht`: das andere. ValueError, wenn die Fläche weder eben noch rund ist.

    Gemerkt je Form, Fläche, `nahe` und `umgedreht` (VERMESSEN_GEMERKT): An Manuels Rundgewinde
    (8,2 Mio. Punkte) kostet eine Vermessung 30 s – der Assistent rechnet sie dort auf einem
    Nebenrechner (vermesse_im_dokument) und legt sie hier ab (merke_vermessung), so dass
    einstellung() und „Umdrehen“ zurück sie nicht noch einmal rechnen.
    """
    eben = ist_eben(flaeche)
    rund = None
    if not eben:
        rund = achse_der_runden(flaeche)
        if rund is None:
            raise ValueError("Die Stirnfläche ist weder eben noch rund.")
    schluessel = _vermessen_schluessel(form, flaeche, nahe, umgedreht, eben)
    gemerkt = _vermessen_gemerkt(schluessel, form, flaeche)
    if gemerkt is not None:
        return gemerkt
    if not eben:
        ergebnis = _vermesse_rund(form, flaeche, rund, nahe, umgedreht)
    else:
        ergebnis = _vermesse_eben(form, flaeche, umgedreht)
    _vermessen_merken(schluessel, form, flaeche, ergebnis)
    return _vermessung_kopie(ergebnis)


def _vermesse_eben(form, flaeche, umgedreht):
    """vermesse() für eine ebene Fläche."""
    normale = aussennormale(flaeche)
    if umgedreht:  # die Fläche liegt am Futter: Die Stange zeigt von ihr weg nach vorne
        normale = normale * -1
    u, v = _quer(normale)
    punkte = _punkte_feld(form)
    entlang = _skalar(punkte, normale)
    # Umgedreht ist vorne das andere Ende des Teils, sonst die Fläche selbst.
    hoehe = _groesstes(entlang) if umgedreht else flaeche.CenterOfMass.dot(normale)
    laengs = entlang - hoehe
    # Der weiteste Punkt von einer Mitte liegt immer auf der Hülle.
    huelle = _huelle(_skalar(punkte, u), _skalar(punkte, v))
    kreis = kreis_der_flaeche(flaeche)
    mitte = kreis[0] if kreis else flaeche.CenterOfMass
    mitte_flaeche = (mitte.dot(u), mitte.dot(v))
    x, y, r = kleinster_kreis(huelle)
    weitester = max(math.hypot(p[0] - mitte_flaeche[0], p[1] - mitte_flaeche[1]) for p in huelle)
    return Vermessung(
        normale=normale,
        quer=(u, v),
        hoehe=hoehe,
        kreis=kreis,
        mitte_flaeche=mitte_flaeche,
        mitte_teil=(x, y),
        noetig={MITTE_FLAECHE: 2 * weitester, MITTE_TEIL: 2 * r},
        vorne=_groesstes(laengs),
        hinten=_kleinstes(laengs),
    )


# --- Schnell und Zahl für Zahl wie bis 0.391.0 -----------------------------------------------
# Bis 0.391.0 rechnete vermesse() jeden Punkt in Python (p.dot(u) …, konvexe_huelle über alle): an
# Manuels Rundgewinde 2,4 s für die Projektionen und 14 s für die Hülle, nach 28 s Vernetzen. Jetzt
# rechnet numpy dieselben Produkte in derselben Reihenfolge, und die Hülle sieht nur die Punkte,
# die nicht klar innen liegen – dieselben Zahlen, Bit für Bit (geprüft an allen Flächen der
# Beispielteile und an Manuels Teil).

VERMESSEN_GEMERKT = 8  # so viele Vermessungen bleiben gemerkt
_VERMESSEN = {}  # Schlüssel → (Form, Fläche, Vermessung), die älteste zuerst
shape_caches.register(_VERMESSEN)
HUELLE_STUECKE = 4096  # in so viele Winkelstücke rundum teilt _huelle die Punkte
HUELLE_SPIEL = 1e-9  # so weit (mal die Größe) muss ein Punkt innen liegen, damit er wegfällt


def _skalar(punkte, richtung):
    """p.dot(richtung) für jede Zeile von `punkte` (n, 3) – wie FreeCAD.Vector.dot gerechnet:
    (x · rx + y · ry) + z · rz, ohne zusammengezogene Rundung."""
    return punkte[:, 0] * richtung.x + punkte[:, 1] * richtung.y + punkte[:, 2] * richtung.z


def _groesstes(werte):
    """max(werte) wie Python: bei Gleichstand der erste (+0,0 und −0,0 sind gleich)."""
    import numpy as np

    groesstes = werte.max()
    return float(werte[int(np.flatnonzero(werte == groesstes)[0])])


def _kleinstes(werte):
    """min(werte) wie Python: bei Gleichstand der erste."""
    import numpy as np

    kleinstes = werte.min()
    return float(werte[int(np.flatnonzero(werte == kleinstes)[0])])


def _huelle(x, y):
    """konvexe_huelle() der Punkte (x[i], y[i]) – dasselbe Ergebnis, aber gerechnet nur über die
    Punkte, die nicht klar innen liegen: Von einer Mitte aus gesehen liegt je Winkelstück
    (HUELLE_STUECKE rundum) der weiteste Punkt; das Vieleck um sie liegt in der Hülle, und was um
    mehr als HUELLE_SPIEL mal die Größe in ihm liegt, ist keine Ecke. Doppelte Punkte zählen
    einmal, in der Reihenfolge, in der sie zuerst kommen (wie set() in konvexe_huelle)."""
    import numpy as np

    nummern = np.arange(len(x))
    if len(x) > 4 * HUELLE_STUECKE:
        nummern = nummern[~_klar_innen(x, y)]
    paare = np.ascontiguousarray(np.column_stack((x[nummern], y[nummern])))
    _, erste = np.unique(paare.view(np.dtype((np.void, 16))).ravel(), return_index=True)
    nummern = nummern[np.sort(erste)]
    return konvexe_huelle(list(zip(x[nummern].tolist(), y[nummern].tolist(), strict=True)))


def _klar_innen(x, y):
    """Je Punkt: liegt er um mehr als HUELLE_SPIEL mal die Größe innen im Vieleck aus den
    weitesten Punkten je Winkelstück (_huelle)? Die Mitte ist die der äußersten Punkte in acht
    Richtungen – sie liegt in deren Hülle und so in der des Teils. Geprüft wird je Punkt nur die
    Kante seines Sektors um die Mitte; liegt die Mitte nicht klar innen, fällt kein Punkt weg."""
    import numpy as np

    nichts = np.zeros(len(x), dtype=bool)
    acht = [
        int(np.argmax(x * math.cos(w) + y * math.sin(w)))
        for w in (k * math.pi / 4 for k in range(8))
    ]
    mx, my = float(np.mean(x[acht])), float(np.mean(y[acht]))
    dx, dy = x - mx, y - my
    winkel = np.arctan2(dy, dx)
    abstand = np.hypot(dx, dy)
    stueck = np.minimum(
        ((winkel + math.pi) * (HUELLE_STUECKE / (2 * math.pi))).astype(np.int64), HUELLE_STUECKE - 1
    )
    weitester = np.full(HUELLE_STUECKE, -1.0)
    np.maximum.at(weitester, stueck, abstand)
    aussen = np.flatnonzero(abstand == weitester[stueck])
    ecken = konvexe_huelle([(float(x[i]), float(y[i])) for i in aussen])
    if len(ecken) < 3:
        return nichts
    ex = np.array([p[0] for p in ecken])
    ey = np.array([p[1] for p in ecken])
    alpha = np.arctan2(ey - my, ex - mx)
    erste = int(np.argmin(alpha))
    ex, ey, alpha = np.roll(ex, -erste), np.roll(ey, -erste), np.roll(alpha, -erste)
    if np.any(np.diff(alpha) <= 0):  # die Mitte liegt nicht klar innen
        return nichts
    k = np.searchsorted(alpha, winkel, side="right") - 1
    k[k < 0] = len(ex) - 1  # vor der ersten Ecke: der Sektor über −π
    ax, ay = ex[k], ey[k]
    bx, by = np.roll(ex, -1)[k], np.roll(ey, -1)[k]
    groesse = 1.0 + float(max(np.abs(x).max(), np.abs(y).max()))
    kreuz = (bx - ax) * (y - ay) - (by - ay) * (x - ax)
    return kreuz > HUELLE_SPIEL * groesse * np.hypot(bx - ax, by - ay)


def _vermessen_schluessel(form, flaeche, nahe, umgedreht, eben):
    """Was eine Vermessung bestimmt – an einer ebenen Fläche zählt `nahe` nicht."""
    wo = None if eben or nahe is None else tuple(float(w) for w in FreeCAD.Vector(nahe))
    return (form.hashCode(), flaeche.hashCode(), wo, bool(umgedreht))


def _vermessen_gemerkt(schluessel, form, flaeche):
    eintrag = _VERMESSEN.get(schluessel)
    if eintrag is None or not eintrag[0].isSame(form) or not eintrag[1].isSame(flaeche):
        return None
    _VERMESSEN[schluessel] = _VERMESSEN.pop(schluessel)  # zuletzt gebraucht: bleibt am längsten
    return _vermessung_kopie(eintrag[2])


def _vermessen_merken(schluessel, form, flaeche, vermessung):
    _VERMESSEN.pop(schluessel, None)
    _VERMESSEN[schluessel] = (form, flaeche, _vermessung_kopie(vermessung))
    while len(_VERMESSEN) > VERMESSEN_GEMERKT:
        _VERMESSEN.pop(next(iter(_VERMESSEN)))


def vermessung_als_daten(vermessung):
    """Die Vermessung als Tupel aus Zahlen – zum Verschicken (FreeCAD.Vector lässt sich nicht
    pickeln); vermessung_aus_daten() macht wieder eine daraus."""
    v = vermessung
    kreis = None if v.kreis is None else (tuple(v.kreis[0]), v.kreis[1])
    return (
        tuple(v.normale),
        (tuple(v.quer[0]), tuple(v.quer[1])),
        v.hoehe,
        kreis,
        tuple(v.mitte_flaeche),
        tuple(v.mitte_teil),
        dict(v.noetig),
        v.vorne,
        v.hinten,
        v.rund,
    )


def vermessung_aus_daten(daten):
    """Die Vermessung aus vermessung_als_daten()."""
    normale, quer, hoehe, kreis, mitte_flaeche, mitte_teil, noetig, vorne, hinten, rund = daten
    return Vermessung(
        normale=FreeCAD.Vector(*normale),
        quer=(FreeCAD.Vector(*quer[0]), FreeCAD.Vector(*quer[1])),
        hoehe=hoehe,
        kreis=None if kreis is None else (FreeCAD.Vector(*kreis[0]), kreis[1]),
        mitte_flaeche=tuple(mitte_flaeche),
        mitte_teil=tuple(mitte_teil),
        noetig=dict(noetig),
        vorne=vorne,
        hinten=hinten,
        rund=rund,
    )


def _vermessung_kopie(vermessung):
    """Eine eigene Kopie – wer die Vektoren darin ändert, ändert nicht die gemerkte."""
    return vermessung_aus_daten(vermessung_als_daten(vermessung))


def merke_vermessung(form, flaeche, nahe, umgedreht, vermessung):
    """Legt eine Vermessung ab, die anderswo gerechnet wurde (ein Nebenrechner an derselben Form):
    vermesse() gibt sie danach zurück, ohne zu rechnen."""
    schluessel = _vermessen_schluessel(form, flaeche, nahe, umgedreht, ist_eben(flaeche))
    _vermessen_merken(schluessel, form, flaeche, vermessung)


def _form_kennung(form):
    """Ein Text, der die Form auch nach Speichern und Laden wiedererkennt
    (rundgewinde_operation.modellkennung)."""
    from . import rundgewinde_operation as ro

    return ro.modellkennung(form)


def vermessungen_am_job_merken(job, form):
    """Schreibt die gemerkten Vermessungen von `form` (vermesse, merke_vermessung) an den Job –
    vermessungen_vom_job() legt sie nach dem Laden der Datei wieder ab, statt neu zu vernetzen.
    Ändert den Job nur, wenn sich etwas geändert hat."""
    import json

    flaechen = form.Faces
    eintraege = []
    for schluessel, (gemerkte_form, flaeche, vermessung) in _VERMESSEN.items():
        if not gemerkte_form.isSame(form):
            continue
        nummer = next((i for i, f in enumerate(flaechen, 1) if f.isSame(flaeche)), None)
        if nummer is None:
            continue
        _form, _flaeche, wo, umgedreht = schluessel
        eintraege.append([nummer, wo, umgedreht, vermessung_als_daten(vermessung)])
    if not eintraege:
        return
    text = json.dumps({"form": _form_kennung(form), "vermessungen": eintraege})
    if EIGENSCHAFT_VERMESSUNGEN not in job.PropertiesList:
        job.addProperty(
            "App::PropertyString",
            EIGENSCHAFT_VERMESSUNGEN,
            "CAM-Addon",
            tr("va.eigenschaft.vermessungen"),
        )
        job.setEditorMode(EIGENSCHAFT_VERMESSUNGEN, 2)  # ausgeblendet – das Addon nutzt sie
    if getattr(job, EIGENSCHAFT_VERMESSUNGEN) != text:
        setattr(job, EIGENSCHAFT_VERMESSUNGEN, text)


def vermessungen_vom_job(job, form):
    """Legt die am Job gemerkten Vermessungen für `form` ab (merke_vermessung) – nur, wenn die
    Form noch dieselbe ist (_form_kennung). Wie viele; ändert nichts am Dokument."""
    import json

    text = getattr(job, EIGENSCHAFT_VERMESSUNGEN, "") or ""
    if not text:
        return 0
    try:
        daten = json.loads(text)
        if daten.get("form") != _form_kennung(form):
            return 0
        anzahl = 0
        for nummer, wo, umgedreht, vermessung in daten.get("vermessungen", ()):
            flaeche = form.getElement(f"Face{int(nummer)}")
            nahe = None if wo is None else FreeCAD.Vector(*wo)
            if vermessung_gemerkt(form, flaeche, nahe, umgedreht) is None:
                merke_vermessung(form, flaeche, nahe, umgedreht, vermessung_aus_daten(vermessung))
            anzahl += 1
        return anzahl
    except Exception as fehler:  # noqa: BLE001 – unlesbar: dann wird eben neu vermessen
        FreeCAD.Console.PrintLog(f"CAM-Addon: gemerkte Vermessung nicht lesbar: {fehler}\n")
        return 0


def vermesse_im_dokument(dokument, teil, flaeche, nahe=None, umgedreht=False):
    """vermesse() für den Nebenrechner: das Teil `teil` (Name) in der Kopie `dokument`, seine
    Fläche `flaeche` („FaceN“) – zurück vermessung_als_daten(). ValueError wie vermesse()."""
    form = dokument.getObject(teil).Shape
    vermessung = vermesse(form, form.getElement(flaeche), nahe, umgedreht)
    # Das feine Netz als Python-Liste (an Manuels Rundgewinde 8,2 Mio. Punkte, 16,4 Mio. Dreiecke:
    # über 3 GB) braucht der Arbeiter nicht mehr – die Punkte hält _netz_feld als Feld (0,2 GB)
    # für „Umdrehen“.
    ft.vernetzt_vergessen(form, TESSELLIERUNG)
    return vermessung_als_daten(vermessung)


def vermessung_gemerkt(form, flaeche, nahe=None, umgedreht=False):
    """Die gemerkte Vermessung wie vermesse() – oder None, ohne zu rechnen."""
    schluessel = _vermessen_schluessel(form, flaeche, nahe, umgedreht, ist_eben(flaeche))
    return _vermessen_gemerkt(schluessel, form, flaeche)


# So viele Punkte hat das grobe Netz (GROB_MM) eines Teils mindestens, dessen Vermessung und Sicht
# der Assistent auf einem Nebenrechner rechnet (gross()): Das feine Netz (TESSELLIERUNG) hat das
# 200- bis 400-Fache – an Manuels Rundgewinde 20 847 grob, 8,2 Mio. fein (30 s Vermessen), am
# Rundgewinde der Prüfung (tests/rundgewinde_teil.py, Ø 40 × 30) 4 083 grob, 0,87 Mio. fein (3,1 s);
# unter 500 grob (höchstens 0,2 Mio. fein) bleibt es unter einer halben Sekunde.
GROSS_AB = 500
GROB_MM = 1.0


def gross(form):
    """Ist das Teil so fein zu vernetzen, dass Vermessen und Sicht eine spürbare Zeit brauchen?
    Geschätzt am groben Netz (GROB_MM) – das rechnet OpenCascade allein, an Manuels Rundgewinde
    in 0,23 s. Ein Körper aus einem STL ist es nie (er bringt sein Netz mit)."""
    from . import stl_teil

    try:
        if stl_teil.netz_fuer(form) is not None:
            return False
        import MeshPart

        netz = MeshPart.meshFromShape(Shape=form.copy(False, False), LinearDeflection=GROB_MM)
    except Exception:  # noqa: BLE001 – ohne grobes Netz: wie bisher hier rechnen
        return False
    return netz.CountPoints >= GROSS_AB


TEILACHSEN = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}  # statt einer Fläche (W-017)


def vermesse_achse(form, achse, umgedreht=False):
    """Vermisst das Teil, das mit seiner Achse `achse` („X“, „Y“, „Z“ – TEILACHSEN) längs der
    Stange liegt, ihr Plus-Ende vorne (`umgedreht`: das Minus-Ende) – ohne eine Fläche (Manuel,
    2026-10-11, zu einem STL: „X, Y oder Z zur Wahl – beides ja“). Vorne ist das vorderste Ende
    des Teils; die Mitte ist die des ganzen Teils."""
    normale = FreeCAD.Vector(*TEILACHSEN[achse])
    if umgedreht:
        normale = normale * -1
    u, v = _quer(normale)
    punkte = _punkte_feld(form)
    entlang = _skalar(punkte, normale)
    hoehe = _groesstes(entlang)
    laengs = entlang - hoehe
    huelle = _huelle(_skalar(punkte, u), _skalar(punkte, v))
    x, y, r = kleinster_kreis(huelle)
    return Vermessung(
        normale=normale,
        quer=(u, v),
        hoehe=hoehe,
        kreis=None,
        mitte_flaeche=(x, y),
        mitte_teil=(x, y),
        noetig={MITTE_FLAECHE: 2 * r, MITTE_TEIL: 2 * r},
        vorne=_groesstes(laengs),
        hinten=_kleinstes(laengs),
    )


def zylinder_um(form, oben=0.0, seite=0.0, unten=0.0):
    """(Mitte x, Mitte y, Radius, z unten, Höhe) des stehenden Zylinders um das Teil – der
    kleinste Kreis um seinen Umriss von oben, mit Aufmaß `seite` am Umfang, `oben` und `unten` in
    der Höhe (W-021; Manuel, 2026-10-12: „ich kann auch auf der fräsmaschine ein dreibacken futter
    einspannen und somit runde rohteile haben“)."""
    punkte = _punkte_feld(form)
    x, y, r = kleinster_kreis(_huelle(punkte[:, 0], punkte[:, 1]))
    bb = form.BoundBox
    return x, y, r + seite, bb.ZMin - unten, bb.ZLength + oben + unten


def _vernetzt(form):
    """(Punkte, Dreiecke) der Form mit TESSELLIERUNG – an einer Kopie, gemerkt
    (formteile.vernetzt; P-2026-10-18-68/-71)."""
    return ft.vernetzt(form, TESSELLIERUNG)


def _punkte_feld(form):
    """Punkte des Teils für Umriss und Länge als numpy-Feld (n, 3): die Tessellierung mit Ecken
    und Kanten – für den Umriss reicht das. Ein Körper aus einem STL hat sie schon
    (stl_teil.netz_fuer): genau, ohne 68.242 Flächen zu vernetzen (2,4 s beim Anklicken,
    P-2026-10-11-100)."""
    import numpy as np

    from . import stl_teil

    aus_stl = stl_teil.netz_fuer(form)
    if aus_stl is not None:
        return np.asarray(aus_stl[0], dtype=float).reshape(-1, 3)
    return _netz_feld(form)


def _netz_feld(form):
    """Die Punkte der Tessellierung (TESSELLIERUNG) und die Ecken der Form als numpy-Feld (n, 3),
    in dieser Reihenfolge – das letzte gemerkt (dieselbe Form: isSame), „Umdrehen“ fragt wieder.
    """
    import numpy as np

    gemerkt = _FELD.get("form")
    if gemerkt is not None and gemerkt[0].isSame(form):
        return gemerkt[1]
    punkte, _dreiecke = _vernetzt(form)
    punkte = list(punkte) + [ecke.Point for ecke in form.Vertexes]
    # Je Achse für sich (fromiter): an Manuels Rundgewinde 1,8 s statt 4,4 s über eine Liste aus
    # Tupeln.
    feld = np.empty((len(punkte), 3))
    for spalte, achse in enumerate("xyz"):
        feld[:, spalte] = np.fromiter((getattr(p, achse) for p in punkte), float, len(punkte))
    _FELD["form"] = (form, feld)
    return feld


_FELD = {}  # _netz_feld: "form" → (Form, Feld) – das zuletzt gerechnete
shape_caches.register(_FELD)


def _vermesse_rund(form, flaeche, rund, nahe, umgedreht):
    """vermesse() für eine runde Fläche mit der Achse `rund` (Punkt, Richtung)."""
    auf_der_achse, achse = rund
    punkte = _netz_feld(form)
    t = (
        (punkte[:, 0] - auf_der_achse.x) * achse.x
        + (punkte[:, 1] - auf_der_achse.y) * achse.y
        + (punkte[:, 2] - auf_der_achse.z) * achse.z
    )
    bezug = FreeCAD.Vector(nahe) if nahe is not None else flaeche.CenterOfMass
    vorne_plus = (bezug - auf_der_achse).dot(achse) >= (float(t.min()) + float(t.max())) / 2
    normale = achse if vorne_plus != bool(umgedreht) else achse * -1
    u, v = _quer(normale)
    entlang = _skalar(punkte, normale)
    hoehe = _groesstes(entlang)  # das vordere Ende des Teils
    laengs = entlang - hoehe
    huelle = _huelle(_skalar(punkte, u), _skalar(punkte, v))
    mitte_flaeche = (auf_der_achse.dot(u), auf_der_achse.dot(v))
    x, y, r = kleinster_kreis(huelle)
    weitester = max(math.hypot(p[0] - mitte_flaeche[0], p[1] - mitte_flaeche[1]) for p in huelle)
    eigene, _ = _vernetzt(flaeche)
    radius = max(
        ((p - auf_der_achse) - normale * (p - auf_der_achse).dot(normale)).Length
        for p in list(eigene) + [ecke.Point for ecke in flaeche.Vertexes]
    )
    return Vermessung(
        normale=normale,
        quer=(u, v),
        hoehe=hoehe,
        kreis=(auf_der_achse + normale * (hoehe - auf_der_achse.dot(normale)), radius),
        mitte_flaeche=mitte_flaeche,
        mitte_teil=(x, y),
        noetig={MITTE_FLAECHE: 2 * weitester, MITTE_TEIL: 2 * r},
        vorne=_groesstes(laengs),
        hinten=_kleinstes(laengs),
        rund=True,
    )


def laengs_von(achse):
    """Die Stangenachse nach vorne, in den Achsen des Jobs: aus dem Buchstaben A, B, C
    (ohne Maschine), aus einer vierachs_achsen.Stangenachse oder die Richtung selbst."""
    if isinstance(achse, str):
        return ACHSEN[achse][0]
    if isinstance(achse, FreeCAD.Vector):
        return achse
    return achse.laengs


def welche_mitte(vermessung, mitte=MITTE_AUTO, durchmesser=0.0):
    """Die Mitte, mit der gerechnet wird. MITTE_AUTO: die runde Fläche, wenn es eine ist
    und das Teil so in eine Stange mit `durchmesser` passt (0: noch keiner gewählt) –
    sonst das ganze Teil."""
    if mitte != MITTE_AUTO:
        return mitte
    passt = durchmesser <= 0 or vermessung.noetig[MITTE_FLAECHE] <= durchmesser + GENAU
    return MITTE_FLAECHE if vermessung.kreis and passt else MITTE_TEIL


def lage(vermessung, achse, mitte=MITTE_AUTO, drehlage=0.0, durchmesser=0.0):
    """Die Lage des Teils in der Stange (Lage) für die Rundachse `achse` – ein Buchstabe
    (A, B, C) oder eine Stangenachse der Maschine (laengs_von).

    Die Stirnfläche kommt auf a = 0, die gewählte Mitte auf die Achse, die
    Normale auf die Stangenachse nach vorne; `drehlage` dreht das Teil um sie
    (Grad).
    """
    gewaehlt = welche_mitte(vermessung, mitte, durchmesser)
    x, y = vermessung.mitte_flaeche if gewaehlt == MITTE_FLAECHE else vermessung.mitte_teil
    u, v = vermessung.quer
    auf_der_achse = u * x + v * y + vermessung.normale * vermessung.hoehe
    laengs = laengs_von(achse)
    drehung = FreeCAD.Rotation(laengs, drehlage).multiply(
        FreeCAD.Rotation(vermessung.normale, laengs)
    )
    placement = FreeCAD.Placement(drehung.multVec(auf_der_achse) * -1, drehung)
    return Lage(placement, gewaehlt, vermessung)


def berechne(form, flaeche, achse, mitte=MITTE_AUTO, drehlage=0.0, durchmesser=0.0):
    """vermesse() und lage() in einem – für einmalige Rechnungen."""
    return lage(vermesse(form, flaeche), achse, mitte, drehlage, durchmesser)


def aufmass(lage_, durchmesser):
    """So viel bleibt rundum mindestens stehen (mm); negativ: das Teil passt nicht. Reste der
    Rechnung (das Teil braucht 40,00000000000001) zählen nicht: genau so groß passt (Manuel,
    2026-10-05: Scheibe Ø 40 in der Stange Ø 40 – „passt nicht“)."""
    rest = (durchmesser - lage_.durchmesser) / 2
    return 0.0 if abs(rest) < GENAU else rest


def vorschlag_durchmesser(noetig, zoll=False):
    """Vorschlag für den Stangen-Ø in mm: der nächste 5-mm-Schritt (in Zoll 1/8"), der
    rundum mindestens MIN_AUFMASS lässt."""
    stufe = STUFE_ZOLL if zoll else STUFE_MM
    return math.ceil((noetig + 2 * MIN_AUFMASS) / stufe - 1e-9) * stufe


def stangenlaenge(vermessung, stange):
    """Länge der Stange: Planaufmaß, Teil, Lücke (Stange.luecke) und Spannlänge."""
    return ausspannlaenge(vermessung, stange) + stange.spannlaenge


def ausspannlaenge(vermessung, stange):
    """So weit ragt die Stange aus dem Futter: Planaufmaß (mit Reitstock der Zapfen, Stange.vorn),
    Teil und Lücke."""
    return stange.vorn + vermessung.laenge + stange.luecke


def reitstock_vorgabe(vermessung, stange):
    """Ist „Mit Reitstock“ vorbelegt? Wenn die Stange weiter als REITSTOCK_AB × Ø aus dem Futter
    ragt (ohne Reitstock gerechnet)."""
    ohne = Stange(
        stange.durchmesser,
        stange.planaufmass,
        stange.abstechbreite,
        stange.spannlaenge,
        stange.frei_hinten,
    )
    return ausspannlaenge(vermessung, ohne) > REITSTOCK_AB * stange.durchmesser + GENAU


def stangen_placement(vermessung, stange, achse):
    """Die Lage des Zylinders im Job. CAM baut ihn ab seinem Ursprung entlang +Z – hier
    gedreht auf die Stangenachse, mit dem Ursprung hinter der Spannlänge."""
    laengs = laengs_von(achse)
    hinten = vermessung.hinten - stange.luecke - stange.spannlaenge
    return FreeCAD.Placement(laengs * hinten, FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1), laengs))


def original(objekt):
    """Das Teil hinter einem Modell-Klon eines Jobs – sonst das Objekt selbst."""
    if getattr(objekt, "PathResource", "") == "Model" and getattr(objekt, "Objects", None):
        return objekt.Objects[0]
    return objekt


def modell(job):
    """Der Modell-Klon des Jobs – das Teil, wie es im Job liegt."""
    return job.Model.Group[0]


def richte_ein(dokument, teil, lage_, stange, achse, job=None, beschriftung=None):
    """Legt einen CAM-Job an (oder nimmt `job`) und legt das Teil in die Stange.

    Das Teil liegt danach im Modell-Klon des Jobs an seiner Stelle; das
    Original bleibt, wo es ist. Gerechnet wird immer vom Original aus
    (Klon = Lage · Original), so häufen sich Änderungen nicht an – der Klon
    liegt beim Anlegen genau wie das Original (ausprobiert in 1.1.3 und im
    Wochen-Build, P-2026-09-26-78). Das Rohteil wird ein Zylinder, wie ihn
    FreeCADs Job-Dialog anlegt. Keine eigene Transaktion. Gibt den Job zurück.
    """
    import Path.Main.Job as PathJob
    import Path.Main.Stock as PathStock

    # Job.Create und CreateCylinder legen im aktiven Dokument an.
    FreeCAD.setActiveDocument(dokument.Name)
    if job is None:
        job = PathJob.Create("Job", [teil])
    if beschriftung:
        job.Label = beschriftung
    modell(job).Placement = lage_.placement.multiply(teil.Placement)

    laenge = stangenlaenge(lage_.vermessung, stange)
    platz = stangen_placement(lage_.vermessung, stange, achse)
    rohteil = job.Stock
    if (
        rohteil is not None
        and PathStock.StockType.FromStock(rohteil) == PathStock.StockType.CreateCylinder
    ):
        rohteil.Radius = stange.durchmesser / 2
        rohteil.Height = laenge
        rohteil.Placement = platz
    else:
        neu = PathStock.CreateCylinder(job, stange.durchmesser / 2, laenge, platz)
        # Wie FreeCADs Job-Dialog (StockEdit.setStock): erst das alte weg, dann das neue.
        if rohteil is not None:
            dokument.removeObject(rohteil.Name)
        job.Stock = neu
    _merke(job, EIGENSCHAFT_SPANNLAENGE, stange.spannlaenge, tr("va.eigenschaft.spannlaenge"))
    vermessungen_am_job_merken(job, teil.Shape)
    _merke(job, EIGENSCHAFT_ABSTECHBREITE, stange.abstechbreite, tr("va.eigenschaft.abstechbreite"))
    _merke_reitstock(job, stange.reitstock)
    _merke_schwenk(job, achse)
    dokument.recompute()
    return job


def auf_achse_umstellen(job, achse):
    """Legt das Teil eines Jobs des Assistenten für eine andere Rundachse `achse`
    (vierachs_achsen.Stangenachse) neu in die Stange – Lage und Rohteil wie richte_ein, mit
    derselben Stirnfläche, Mitte, Drehlage und Stange –, und die 4-Achs-Operationen des Jobs
    bekommen die Achse (vierachs_operation.setze_achse). Keine eigene Transaktion. ValueError mit
    einem Satz, wenn der Job nicht so aussieht, wie der Assistent ihn anlegt.

    Manuel (2026-10-12): den Job ohne Maschine angelegt (die Stange längs X, A), die CLX550
    danach geladen – „Auf der Maschine prüfen“ legte die Stange quer auf den Tisch und ließ beide
    Operationen aus („Die Maschine hat diese Rundachsen nicht: A“)."""
    from . import vierachs_operation as vo

    e = einstellung(job)
    if e is None:
        raise ValueError(tr("vr.umstellen.fehler"))
    neu = lage(e.vermessung, achse, e.mitte, e.drehlage, e.stange.durchmesser)
    richte_ein(job.Document, e.teil, neu, e.stange, achse, job=job)
    for op in operationen_von(job):
        if vo.ist_rundum(op) and "Rundachse" in op.PropertiesList:
            vo.setze_achse(op, achse)
    job.Document.recompute()


@dataclass
class Einstellung:
    """Wie der Assistent einen Job eingerichtet hat – aus dem Job zurückgerechnet
    (einstellung())."""

    teil: object  # das Original
    flaeche: str  # „FaceN“ – die Stirnfläche
    vermessung: Vermessung
    laengs: FreeCAD.Vector  # die Stangenachse nach vorne, in den Achsen des Jobs
    mitte: str  # MITTE_FLAECHE oder MITTE_TEIL
    drehlage: float  # Grad, 0 … 360
    stange: Stange
    umgedreht: bool = False  # eine runde Fläche (V2b): mit „Umdrehen“ vermessen


def einstellung(job):
    """Rechnet aus einem Job des Assistenten zurück, wie er eingerichtet ist (Einstellung) –
    None, wenn er nicht (mehr) so aussieht, wie richte_ein() ihn anlegt: kein Zylinder,
    Klon verschoben, Stirnfläche nicht vorne.

    Am Job gemerkt ist nur die Spannlänge; alles andere steht im Job selbst: Der
    Klon liegt bei Lage · Original, die Stirnfläche bei a = 0 mit der
    Außennormale längs, der Zylinder reicht vom Futter bis vor das Planaufmaß.
    So gilt, was im Job steht – auch für Jobs aus älteren Versionen.
    """
    rohteil = getattr(job, "Stock", None)
    spann = spannlaenge(job)
    if not ist_stange(job, rohteil):
        return None
    try:
        klon = modell(job)
    except (AttributeError, IndexError):
        return None
    teil = original(klon)
    form = getattr(teil, "Shape", None)
    if teil is klon or form is None or form.isNull():
        return None
    laengs = rohteil.Placement.Rotation.multVec(FreeCAD.Vector(0, 0, 1))
    platz = klon.Placement.multiply(teil.Placement.inverse())  # Welt → Job
    vermessungen_vom_job(job, form)  # nach dem Laden: nicht neu vernetzen
    aus_netz = _ebenen_aus_netz(form, platz, laengs)
    if aus_netz:  # ein Körper aus einem STL: über sein Netz, nicht Fläche für Fläche
        flaeche, umgedreht = aus_netz
        vermessung = vermesse(form, form.getElement(flaeche), None, umgedreht)
    elif aus_netz is False:  # aus einem STL, ohne passende ebene Fläche: eine Achse des Teils
        gefunden = _teilachse_laengs(form, platz, laengs)
        if gefunden is None:
            return None
        flaeche, vermessung, umgedreht = gefunden
    elif (flaeche := _stirnflaeche(form, platz, laengs)) is not None:
        umgedreht = False
        vermessung = vermesse(form, form.getElement(flaeche))
    else:  # ein Drehteil ohne ebene Stirnfläche vorne (V2b): die runde Fläche längs
        gefunden = (
            _runde_laengs(form, platz, laengs)
            or _ebene_am_futter(form, platz, laengs)
            or _teilachse_laengs(form, platz, laengs)
        )
        if gefunden is None:
            return None
        flaeche, vermessung, umgedreht = gefunden
    drehlage = _drehlage(platz, vermessung.normale, laengs)
    if drehlage is None:
        return None
    groesse = max(1.0, form.BoundBox.DiagonalLength)
    mitte = next(
        (
            m
            for m in (MITTE_FLAECHE, MITTE_TEIL)
            if (lage(vermessung, laengs, m, drehlage).placement.Base - platz.Base).Length
            < 1e-7 * groesse
        ),
        None,
    )
    a_hinten = rohteil.Placement.Base.dot(laengs)
    planaufmass = a_hinten + float(rohteil.Height) - vermessung.vorne
    luecke = round(vermessung.hinten - a_hinten - spann, 6)
    if mitte is None or planaufmass < -GENAU or luecke < -GENAU:
        return None
    # Ohne gemerkte Abstechbreite (Jobs bis 0.26) ist die ganze Lücke die Abstechbreite.
    abstechbreite = float(getattr(job, EIGENSCHAFT_ABSTECHBREITE, luecke))
    stange = Stange(
        round(2 * float(rohteil.Radius), 6),
        round(max(0.0, planaufmass), 6),
        round(max(0.0, min(abstechbreite, luecke)), 6),
        spann,
        luecke if luecke > abstechbreite + GENAU else 0.0,
        mit_reitstock(job),
    )
    return Einstellung(teil, flaeche, vermessung, laengs, mitte, drehlage, stange, umgedreht)


def _stirnflaeche(form, platz, laengs):
    """„FaceN“ der ebenen Fläche, die nach `platz` vorne an der Stange liegt – Außennormale
    längs, bei a = 0 –, oder None."""
    for nummer, flaeche in enumerate(form.Faces, start=1):
        if not ist_eben(flaeche):
            continue
        normale = platz.Rotation.multVec(aussennormale(flaeche))
        if (normale - laengs).Length < 1e-6 and abs(
            platz.multVec(flaeche.CenterOfMass).dot(laengs)
        ) < 1e-6 * max(1.0, form.BoundBox.DiagonalLength):
            return f"Face{nummer}"
    return None


def _ebenen_aus_netz(form, platz, laengs):
    """(„FaceN“, umgedreht) für einen Körper aus einem STL – die ebene Fläche am Futter
    (Außennormale gegen die Stange, am hinteren Ende), sonst die vorne (längs, bei a = 0) –,
    gefunden in seinem Netz (stl_teil.netz_fuer) und nur ihr Name von OpenCascade: am Geist 0,1
    statt 17 s Fläche für Fläche. None, wenn es kein solcher Körper ist; False, wenn keine passt."""
    import numpy as np
    import Part

    from . import stl_teil

    aus_stl = stl_teil.netz_fuer(form)
    if aus_stl is None:
        return None
    punkte, dreiecke = aus_stl
    matrix = np.array(platz.toMatrix().A, dtype=float).reshape(4, 4)
    im_job = punkte @ matrix[:3, :3].T + matrix[:3, 3]
    l_ = np.array(tuple(laengs), dtype=float)
    a = im_job @ l_
    p0, p1, p2 = (im_job[dreiecke[:, k]] for k in range(3))
    normalen = np.cross(p1 - p0, p2 - p0)
    laenge = np.linalg.norm(normalen, axis=1)
    quer = np.where(laenge > 1e-12, (normalen @ l_) / np.maximum(laenge, 1e-300), 0.0)
    mitte = (p0 + p1 + p2) @ l_ / 3.0
    toleranz = max(1e-6 * max(1.0, form.BoundBox.DiagonalLength), TESSELLIERUNG)
    for umgedreht, richtung, wo in ((True, -1.0, float(a.min())), (False, 1.0, 0.0)):
        passend = np.flatnonzero((np.abs(quer - richtung) < 1e-6) & (np.abs(mitte - wo) < toleranz))
        for k in passend[:3]:
            ecken = [FreeCAD.Vector(*punkte[i]) for i in dreiecke[k]]
            dreieck = Part.Face(Part.makePolygon([*ecken, ecken[0]]))
            gefunden = form.findSubShapesWithSharedVertex(
                dreieck, needName=True, checkGeometry=False
            )
            if gefunden:
                return gefunden[0][0], umgedreht
    return False


def _teilachse_laengs(form, platz, laengs):
    """(„X“/„Y“/„Z“, Vermessung, umgedreht), wenn nach `platz` eine Achse des Teils längs der
    Stange liegt (vermesse_achse) – oder None."""
    im_teil = platz.Rotation.inverted().multVec(laengs)
    for achse, richtung in TEILACHSEN.items():
        anteil = im_teil.dot(FreeCAD.Vector(*richtung))
        if abs(abs(anteil) - 1) < 1e-9:
            return achse, vermesse_achse(form, achse, anteil < 0), anteil < 0
    return None


def _ebene_am_futter(form, platz, laengs):
    """(„FaceN“, Vermessung, True) der ebenen Fläche, die nach `platz` hinten am Futter liegt –
    Außennormale gegen die Stange, am hinteren Ende des Teils („Umdrehen“ an einer ebenen
    Fläche) –, oder None."""
    punkte, _dreiecke = _vernetzt(form)
    hinten = min(platz.multVec(p).dot(laengs) for p in punkte)
    toleranz = 1e-6 * max(1.0, form.BoundBox.DiagonalLength)
    for nummer, flaeche in enumerate(form.Faces, start=1):
        if not ist_eben(flaeche):
            continue
        normale = platz.Rotation.multVec(aussennormale(flaeche))
        if (normale + laengs).Length < 1e-6 and abs(
            platz.multVec(flaeche.CenterOfMass).dot(laengs) - hinten
        ) < max(toleranz, TESSELLIERUNG):
            return f"Face{nummer}", vermesse(form, flaeche, None, True), True
    return None


def _runde_laengs(form, platz, laengs):
    """(„FaceN“, Vermessung, umgedreht) der ersten runden Fläche, deren Achse nach `platz` längs
    der Stange liegt und vermessen nach vorne zeigt – oder None."""
    for nummer, flaeche in enumerate(form.Faces, start=1):
        rund = achse_der_runden(flaeche)
        if rund is None or abs(abs(platz.Rotation.multVec(rund[1]).dot(laengs)) - 1) > 1e-6:
            continue
        for umgedreht in (False, True):
            vermessung = vermesse(form, flaeche, None, umgedreht)
            if (platz.Rotation.multVec(vermessung.normale) - laengs).Length < 1e-6:
                return f"Face{nummer}", vermessung, umgedreht
    return None


def _drehlage(platz, normale, laengs):
    """Um wie viel Grad lage() das Teil um die Stangenachse gedreht hat (0 … 360) – None,
    wenn die Drehung von `platz` nicht so zustande kommt."""
    rest = platz.Rotation.multiply(FreeCAD.Rotation(normale, laengs).inverted())
    if (rest.multVec(laengs) - laengs).Length > 1e-6:
        return None
    quer = _quer(laengs)[0]
    gedreht = rest.multVec(quer)
    winkel = math.degrees(math.atan2(quer.cross(gedreht).dot(laengs), quer.dot(gedreht)))
    winkel = round(winkel % 360.0, 6)
    return 0.0 if winkel >= 360.0 else winkel


def abstechbreite(job):
    """Die Abstechbreite des Jobs (mm) – ohne gemerkte die Vorgabe."""
    return float(getattr(job, EIGENSCHAFT_ABSTECHBREITE, ABSTECHBREITE) or ABSTECHBREITE)


def ist_stange(job, rohteil=None):
    """Hat der Job eine Stange aus dem Assistenten – ein Rohteil mit Radius (`rohteil`, ohne: das
    des Jobs) und die gemerkte Spannlänge? Ob sie gemerkt ist, nicht ihr Wert: Auch Spannlänge 0
    ist eine Stange (richte_ein merkt sie immer; P-2026-10-18-65/-70)."""
    if rohteil is None:
        rohteil = getattr(job, "Stock", None)
    return hasattr(rohteil, "Radius") and hasattr(job, EIGENSCHAFT_SPANNLAENGE)


def spannlaenge_fuer_bahn(job):
    """Wie tief die Stange im Futter steckt, für die Bahnen (mm): die gemerkte Spannlänge – auch 0 –,
    nur ohne gemerkte (Jobs bis 2026-09-26) die Vorgabe SPANNLAENGE. Vorher galt 0 als „keine“ und
    wurde 30 mm, während Einrichtblatt und Einstellung mit 0 rechneten (Gegenleser zu P-74,
    P-2026-10-18-75)."""
    return spannlaenge(job) if hasattr(job, EIGENSCHAFT_SPANNLAENGE) else SPANNLAENGE


def spannlaenge(job):
    """Wie tief die Stange eines Jobs aus dem Assistenten im Futter steckt (mm), sonst 0."""
    return float(getattr(job, EIGENSCHAFT_SPANNLAENGE, 0.0) or 0.0)


def schwenk_text(job):
    """Die festen Rundachsen, mit denen die Stange des Jobs geschwenkt steht („A90“) – leer, wenn
    sie im Futter der Maschine steckt (EIGENSCHAFT_SCHWENK)."""
    return str(getattr(job, EIGENSCHAFT_SCHWENK, "") or "")


def schwenk_anzeige(job):
    """Die feste Stellung, wie die Steuerung sie zeigt („A −90°“) – sonst wie das Gelenk („A90“),
    leer ohne geschwenkte Lage."""
    return str(getattr(job, EIGENSCHAFT_SCHWENK_ANZEIGE, "") or "") or schwenk_text(job)


def schwenk_als_text(schwenk):
    """((Buchstabe, Stellung), …) als Text: (("A", 90.0),) → „A90“; leer: ""."""
    return " ".join(f"{b}{float(w):g}" for b, w in (schwenk or ()))


def im_tischfutter(job):
    """Steht die Stange des Jobs im Dreibackenfutter auf dem Rundtisch – in geschwenkter Lage
    („C, A auf 90°“)?"""
    return bool(schwenk_text(job)) and ist_stange(job)


def mantel_oben(job):
    """Wie hoch der Mantel der liegenden Stange über ihrer Achse steht (mm, der Radius des
    Rohteils) – None, wenn der Job keine Stange quer zu Z hat (längs X oder Y, an der 4. Achse)
    oder sie im Futter auf dem Rundtisch steht.

    An der 4. Achse richtet Manuel so ein (2026-11-15: „bei einer 4ten achse … da ist mittig vom
    rohr 0 und in z richtung der höchste punkt und länge meist x eine seite 0“): Y 0 auf der Achse,
    Z 0 oben auf dem Mantel, X 0 an der Stirn. Der Job behält seinen Nullpunkt auf der Achse (so
    rechnen alle Bahnen um sie); das Programm zählt Z um diesen Wert tiefer
    (reichweite.Pruefung.versatz, postprozessor.vierte_achse)."""
    if not ist_stange(job) or im_tischfutter(job):
        return None
    rohteil = job.Stock
    laengs = rohteil.Placement.Rotation.multVec(FreeCAD.Vector(0, 0, 1))
    if abs(laengs.z) > 1e-6:
        return None
    return float(rohteil.Radius)


def stirn_oben(job):
    """Wie weit die Stirn der Stange im Futter auf dem Rundtisch über dem Nullpunkt des Jobs (der
    Stirn des Teils) steht (mm, längs ihrer Achse) – das Planaufmaß; None ohne diese Lage.

    Ungeschwenkt richtet Manuel dort Z 0 ein (2026-11-15: „dann ist z0 vom tisch die entfernteste
    stelle .. und wenn das rohr senkrecht … ist mittig im rohr xy0“) – unter der
    5-Achs-Transformation der Steuerung (postprozessor.rohr_unter_transformation)."""
    if not im_tischfutter(job):
        return None
    rohteil = job.Stock
    laengs = rohteil.Placement.Rotation.multVec(FreeCAD.Vector(0, 0, 1))
    return rohteil.Placement.Base.dot(laengs) + float(rohteil.Height)


def stirn_weg(job):
    """Der Weg (dx, dy, dz in mm, im Job) vom Nullpunkt des Jobs zur Stirn der Stange im Futter
    auf dem Rundtisch, längs ihrer Achse (laengs · stirn_oben) – None ohne diese Lage. Dort liegt
    G54 unter der 5-Achs-Transformation (schwenken.lage_unter_transformation); auch wenn das
    Rohteil im Job gedreht ist, nicht nur längs Job-Z (Zweifler 2026-11-15)."""
    oben = stirn_oben(job)
    if oben is None:
        return None
    laengs = job.Stock.Placement.Rotation.multVec(FreeCAD.Vector(0, 0, 1))
    return (float(laengs.x) * oben, float(laengs.y) * oben, float(laengs.z) * oben)


def vorn_laenge(job):
    """So weit reicht die Stange des Jobs vor die Stirn des Teils (mm) – Stange.vorn, wie der Job
    sie hat: mit Reitstock der Zapfen für die Zentrierbohrung. Aus einstellung(); sieht der Job
    nicht mehr so aus, ab a = 0 (dort legt richte_ein die Stirn des Teils hin)."""
    eingestellt = einstellung(job)
    if eingestellt is not None:
        return eingestellt.stange.planaufmass
    rohteil = job.Stock
    laengs = rohteil.Placement.Rotation.multVec(FreeCAD.Vector(0, 0, 1))
    return max(0.0, rohteil.Placement.Base.dot(laengs) + float(rohteil.Height))


def mit_reitstock(job):
    """Stützt ein Reitstock die Stange des Jobs vorn (EIGENSCHAFT_REITSTOCK)?"""
    return bool(getattr(job, EIGENSCHAFT_REITSTOCK, False)) and ist_stange(job)


def _merke_reitstock(job, an):
    """Merkt am Job, ob ein Reitstock die Stange stützt – ohne Eigenschaft und ohne Reitstock legt
    es keine an (Jobs ohne bleiben, wie sie waren)."""
    if EIGENSCHAFT_REITSTOCK not in job.PropertiesList:
        if not an:
            return
        job.addProperty(
            "App::PropertyBool", EIGENSCHAFT_REITSTOCK, "CAM-Addon", tr("va.eigenschaft.reitstock")
        )
        job.setEditorMode(EIGENSCHAFT_REITSTOCK, 2)  # ausgeblendet – das Addon nutzt sie
    if bool(getattr(job, EIGENSCHAFT_REITSTOCK)) != bool(an):
        setattr(job, EIGENSCHAFT_REITSTOCK, bool(an))


def _merke_schwenk(job, achse):
    """Merkt am Job die feste Schwenkstellung der Stangenachse `achse` (vierachs_achsen) – nur,
    wenn es eine gibt oder schon eine gemerkt war."""
    text = schwenk_als_text(getattr(achse, "schwenk", ()))
    if EIGENSCHAFT_SCHWENK not in job.PropertiesList:
        if not text:
            return
        text_ = tr("va.eigenschaft.schwenk")
        job.addProperty("App::PropertyString", EIGENSCHAFT_SCHWENK, "CAM-Addon", text_)
        job.setEditorMode(EIGENSCHAFT_SCHWENK, 2)  # ausgeblendet – das Addon nutzt sie
    if getattr(job, EIGENSCHAFT_SCHWENK) != text:
        setattr(job, EIGENSCHAFT_SCHWENK, text)
    anzeige = str(getattr(achse, "anzeige", "") or "") if text else ""
    if EIGENSCHAFT_SCHWENK_ANZEIGE not in job.PropertiesList:
        if not anzeige:
            return
        job.addProperty("App::PropertyString", EIGENSCHAFT_SCHWENK_ANZEIGE, "CAM-Addon", "")
        job.setEditorMode(EIGENSCHAFT_SCHWENK_ANZEIGE, 2)
    if getattr(job, EIGENSCHAFT_SCHWENK_ANZEIGE) != anzeige:
        setattr(job, EIGENSCHAFT_SCHWENK_ANZEIGE, anzeige)


def _merke(job, eigenschaft, wert, text):
    """Merkt `wert` (mm) am Job in der ausgeblendeten Eigenschaft `eigenschaft`."""
    if eigenschaft not in job.PropertiesList:
        job.addProperty("App::PropertyFloat", eigenschaft, "CAM-Addon", text)
        job.setEditorMode(eigenschaft, 2)  # ausgeblendet – das Addon nutzt sie
    if getattr(job, eigenschaft) != float(wert):
        setattr(job, eigenschaft, float(wert))
