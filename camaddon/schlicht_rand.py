# SPDX-License-Identifier: LGPL-2.1-or-later
"""Genauer Randgang an Freiformflächen: die Kugel berührt die BRep-Fläche am Rand.

Das Flächenraster erreicht einen offenen Rand nicht immer bis zur verlangten
Grathöhe. Hier kommt die Kugelmitte aus Punkt + Radius mal Flächennormale,
unabhängig vom Raster. Eine Gegenfläche, die die Kugel dabei schneidet, führt
zu einem Fehler; ein zu großer Fräser wird nicht durch Hochsetzen beschönigt.
"""

import copy
import math

import Part

from . import bahn as bn
from . import uhren
from .sprache import tr

SCHRITT = 0.2


def ergaenzen(
    bahn,
    form,
    namen,
    radius,
    aufmass,
    sicher,
    oben,
    sicherheit,
    vorschub,
    eintauchen,
    schritt=SCHRITT,
):
    """Randzüge ergänzen; Spitze senkrecht gespeichert, die Kugelmitte exakt am Rand."""
    punkte = list(bahn.punkte)
    for zug in _zuege(form, tuple(namen), radius, aufmass, schritt):
        if len(zug) < 2:
            continue
        erster = zug[0]
        if punkte:
            letzter = punkte[-1]
            punkte.append(bn.Punkt(True, letzter.x, letzter.y, sicher))
        punkte.append(bn.Punkt(True, erster.x, erster.y, sicher))
        punkte.append(
            bn.Punkt(True, erster.x, erster.y, min(sicher, max(oben, erster.z) + sicherheit))
        )
        punkte.extend(copy.copy(p) for p in zug)  # gemerkte Punkte bleiben unberührt
        letzter = punkte[-1]
        punkte.append(bn.Punkt(True, letzter.x, letzter.y, sicher))
        bahn.umlaeufe += 1
    bahn.punkte = punkte
    bahn.laenge = sum(
        bn.weg(a, b) for a, b in zip(punkte, punkte[1:], strict=False) if not b.eilgang
    )
    bahn.zeit = bn.zeit(punkte, vorschub, eintauchen)
    return bahn


ZUEGE_MERKEN = 4  # so viele Randzüge bleiben gemerkt (Form, Flächen, Fräser, Schritt)
_zuege_gemerkt = {}  # Schlüssel -> [Züge] oder die Fehlermeldung (ValueError)


def _zuege(form, namen, radius, aufmass, schritt):
    """[[Punkt]] – je Draht der Flächen `namen` der Randzug (Spitze unter der Kugelmitte am
    Rand); ValueError wie bisher. Gemerkt: Der Simultanvergleich ruft das je Variante und Stufe
    mit derselben Form, demselben Fräser (am Freiformbeispiel 12 s je Bahn, davon 8 s
    `isInside`; P-2026-10-10-29) – auch ein Fehler bleibt gemerkt."""
    from . import vierachs_flaechen as vf

    schluessel = (vf.kennung(form), namen, float(radius), float(aufmass), float(schritt))
    gemerkt = _zuege_gemerkt.get(schluessel)
    if gemerkt is None:
        try:
            gemerkt = _zuege_rechnen(form, namen, radius, aufmass, schritt)
        except ValueError as fehler:
            gemerkt = fehler
        _zuege_gemerkt[schluessel] = gemerkt
        while len(_zuege_gemerkt) > ZUEGE_MERKEN:
            del _zuege_gemerkt[next(iter(_zuege_gemerkt))]
    if isinstance(gemerkt, ValueError):
        raise ValueError(str(gemerkt))
    return gemerkt


def _zuege_rechnen(form, namen, radius, aufmass, schritt):
    zuege = []
    aussen = None  # (Mitte, ihr Abstand zum Teil): zuletzt mit isInside als außen belegt
    for name in namen:
        face = form.getElement(name)
        for wire in face.Wires:
            zug = []
            letzter_rand = None
            for edge in wire.OrderedEdges:
                if edge.Length < 1e-9:
                    continue  # analytische Kugelflächen haben am Pol eine entartete Kante
                anzahl = max(2, int(math.ceil(edge.Length / schritt)) + 1)
                orte = edge.discretize(Number=anzahl)
                # discretize folgt der Kurvenparametrisierung, nicht der Orientierung
                # im Draht. Sonst verbinden Geraden gegenüberliegende Randpunkte.
                if edge.Orientation == "Reversed":
                    orte.reverse()
                if letzter_rand is not None and (orte[0] - letzter_rand).Length > 1e-5:
                    raise ValueError(tr("s5p.fehler.rand"))
                for p in orte:
                    uhren.atmen()
                    u, v = face.Surface.parameter(p)
                    n = face.normalAt(u, v)
                    if n.z < 0:
                        n = -n
                    if n.z < 1e-5:
                        raise ValueError(tr("s5p.fehler.rand"))
                    n.normalize()
                    mitte = p + (radius + aufmass) * n
                    abstand = form.distToShape(Part.Vertex(mitte))[0]
                    if abstand < radius + aufmass - 0.003:
                        raise ValueError(tr("s5p.fehler.rand"))
                    # Innen oder außen? Um eine Mitte mit Abstand d liegt im Umkreis d keine
                    # Fläche: Alles dort ist auf derselben Seite wie sie. `isInside` (1,3 ms, am
                    # Freiformbeispiel 8 von 10 s der Randzüge) braucht es darum nur, wenn die
                    # letzte so geprüfte Mitte weiter weg ist (P-2026-12-12-22).
                    if aussen is None or (mitte - aussen[0]).Length >= 0.9 * aussen[1]:
                        if form.isInside(mitte, 1e-7, False):
                            raise ValueError(tr("s5p.fehler.rand"))
                        aussen = (mitte, abstand)
                    punkt = bn.Punkt(False, mitte.x, mitte.y, mitte.z - radius)
                    if not zug or bn.weg(zug[-1], punkt) > 1e-6:
                        zug.append(punkt)
                letzter_rand = orte[-1]
            zuege.append(zug)
    return zuege
