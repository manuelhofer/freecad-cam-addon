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
from . import shape_caches, uhren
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
# Schlüssel -> (die Form – festgehalten, damit OpenCascade ihre Nummer keiner anderen gibt: Die bekäme
# sonst die Randzüge dieser –, [Züge] oder die Fehlermeldung (ValueError)).
_zuege_gemerkt = {}
shape_caches.register(_zuege_gemerkt)


def _zuege(form, namen, radius, aufmass, schritt):
    """[[Punkt]] – je Draht der Flächen `namen` der Randzug (Spitze unter der Kugelmitte am
    Rand); ValueError wie bisher. Gemerkt: Der Simultanvergleich ruft das je Variante und Stufe
    mit derselben Form, demselben Fräser (am Freiformbeispiel 12 s je Bahn, davon 8 s
    `isInside`; P-2026-10-10-29) – auch ein Fehler bleibt gemerkt."""
    from . import vierachs_flaechen as vf

    schluessel = (vf.kennung(form), namen, float(radius), float(aufmass), float(schritt))
    gemerkt = _zuege_gemerkt.get(schluessel, (None, None))[1]
    if gemerkt is None:
        try:
            gemerkt = _zuege_rechnen(form, namen, radius, aufmass, schritt)
        except ValueError as fehler:
            gemerkt = fehler
        _zuege_gemerkt[schluessel] = (form, gemerkt)
        while len(_zuege_gemerkt) > ZUEGE_MERKEN:
            del _zuege_gemerkt[next(iter(_zuege_gemerkt))]
    if isinstance(gemerkt, ValueError):
        raise ValueError(str(gemerkt))
    return gemerkt


def _abstaende(form, mitten):
    """Je Mitte (FreeCAD.Vector) ihr Abstand zum Teil. Der Rechenkern beantwortet alle auf einmal
    (Rechnung 30, auch auf Kanten – dort liegen die Fußpunkte der Randzüge); was er offen lässt
    oder nicht bekommt, fragt wie bisher `distToShape` einzeln (0,3 ms je Mitte)."""
    werte = None
    if mitten:
        try:
            import numpy as np

            from . import angestellt, kern

            schluessel = angestellt._kern_schluessel(form)
            if schluessel is not None:
                werte = kern.fusspunkte(schluessel, np.array([(m.x, m.y, m.z) for m in mitten]))
        except Exception:  # der Kern ist nur der schnelle Weg
            werte = None
    abstaende = []
    for i, mitte in enumerate(mitten):
        if werte is not None and werte[i, 0] in (0, 3):  # kern.FUSS_SICHER, kern.FUSS_KANTE
            abstaende.append(float(werte[i, 1]))
        else:
            uhren.atmen()
            abstaende.append(form.distToShape(Part.Vertex(mitte))[0])
    return abstaende


def _zuege_rechnen(form, namen, radius, aufmass, schritt):
    # Erst alle Kugelmitten sammeln, dann ihre Abstände in einem Schwung holen und prüfen: Die
    # Meldung ist bei jedem Fehler dieselbe, die Reihenfolge der Prüfungen also gleichgültig.
    mitten_je_zug = []
    for name in namen:
        face = form.getElement(name)
        for wire in face.Wires:
            mitten = []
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
                    mitten.append(p + (radius + aufmass) * n)
                letzter_rand = orte[-1]
            mitten_je_zug.append(mitten)
    abstaende = iter(_abstaende(form, [m for mitten in mitten_je_zug for m in mitten]))
    zuege = []
    aussen = None  # (Mitte, ihr Abstand zum Teil): zuletzt mit isInside als außen belegt
    for mitten in mitten_je_zug:
        zug = []
        for mitte in mitten:
            abstand = next(abstaende)
            if abstand < radius + aufmass - 0.003:
                raise ValueError(tr("s5p.fehler.rand"))
            # Innen oder außen? Um eine Mitte mit Abstand d liegt im Umkreis d keine
            # Fläche: Alles dort ist auf derselben Seite wie sie. `isInside` (1,3 ms, am
            # Freiformbeispiel 8 von 10 s der Randzüge) braucht es darum nur, wenn die
            # letzte so geprüfte Mitte weiter weg ist (P-2026-12-12-22).
            if aussen is None or (mitte - aussen[0]).Length >= 0.9 * aussen[1]:
                uhren.atmen()
                if form.isInside(mitte, 1e-7, False):
                    raise ValueError(tr("s5p.fehler.rand"))
                aussen = (mitte, abstand)
            punkt = bn.Punkt(False, mitte.x, mitte.y, mitte.z - radius)
            if not zug or bn.weg(zug[-1], punkt) > 1e-6:
                zug.append(punkt)
        zuege.append(zug)
    return zuege
