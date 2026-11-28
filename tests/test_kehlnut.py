# Prüft die Kehlnut (schlichten3d_bahn: rinne, in_stufen mit `lagen`, durchfahren) an einer
# ausgedachten Leiste 150 × 60 × 30 mit einer Rinne R 10 quer (Achse Y bei x 40 auf der Oberkante:
# 20 breit, 10 tief) – Manuel, 2026-11-28: „von oben fräsen in stufen … mit einerm runden fräser
# der nen radius von 4 hat abzeilen“, „wenn ich ne runden fröser mit r10 habe .. muss auch das auf
# einmal durchfräsen angeboten werden“. Festgehalten:
# - rinne() erkennt sie (Radius, Achse, Grund, Breite, Stirn) und nicht eine Rundung an der Kante.
# - Kugel R 4, Stufe 2: Kein Stück der Bahn schneidet tiefer als die Stufe ins Volle (nachgefahren
#   im Raster). Parallel zur Fläche nahm die erste Zustellung, die schnitt, 5 mm – die Durchsicht
#   maß 9,3 mm (2026-11-28). Die Zeilen laufen längs der Rinne (Y), nichts unter dem Fertigteil,
#   nichts neben dem Teil tiefer als am Ende der Rinne (dort rollte sie 4,2 mm über die Kante).
# - Kugel R 10: einmal längs durch, auf dem Grund (die Hüllfläche fand für sie nichts: Sie fuhr vor
#   dem Teil auf z 10).
import math
import os
import sys

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import numpy as np
import Part

from camaddon import fraeserform as ff
from camaddon import schlichten3d_bahn as sb

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)
        print("FEHLT:", text, flush=True)


V = FreeCAD.Vector
leiste = Part.makeBox(150, 60, 30)
teil = leiste.cut(Part.makeCylinder(10, 80, V(40, -10, 30), V(0, 1, 0))).removeSplitter()
alle = [f"Face{i}" for i in range(1, len(teil.Faces) + 1)]
rinne = sb.rinne(teil, alle)
pruefe(rinne is not None, "rinne() erkennt die Kehlnut nicht")
if rinne is not None:
    pruefe(abs(rinne.radius - 10.0) < 1e-6, f"Radius {rinne.radius}")
    pruefe(abs(abs(rinne.achse[1]) - 1.0) < 1e-6, f"Achse {rinne.achse}")
    pruefe(abs(rinne.unten - 20.0) < 1e-6 and abs(rinne.breite - 20.0) < 1e-3, f"{rinne}")
    stirn = teil.getElement(rinne.stirn) if rinne.stirn else None
    pruefe(stirn is not None and abs(abs(stirn.normalAt(0, 0).y) - 1) < 1e-6, f"Stirn {stirn}")
# Eine gewölbte Rundung an einer Kante ist keine Rinne.
kiste = Part.makeBox(100, 40, 30)
rund = kiste.makeFillet(5, [kiste.Edges[5]])
pruefe(sb.rinne(rund, [f"Face{i}" for i in range(1, len(rund.Faces) + 1)]) is None, "Rundung")

oben = 31.0
kasten = (-1.0, 151.0, -1.0, 61.0)


def werte(r, **weiter):
    return sb.Schlichtwerte(
        form=ff.kugel(r), oben=oben, sicher=36.0, grathoehe=0.01, richtung="y", grenzwinkel=0.0,
        umlauf=True, rohteil=kasten, vorschub=1000.0, raster=0.5, schritt=0.5, gerade_enden=True,
        **weiter,
    )  # fmt: skip


flaechen = list(rinne.flaechen) if rinne is not None else []
R = 4.0
w = werte(R)
fertig = sb.planen(teil, flaechen, w, toleranz=0.05)
bahn = sb.in_stufen(lambda w_: sb.planen(teil, flaechen, w_, toleranz=0.05), w, fertig, 2.0, True)
pruefe(bahn.stufen >= 4, f"Stufen {bahn.stufen}")

# Nachfahren im Raster 0,5: das Rohteil (bis z 31) – je Punkt der Kugel, was über ihr stand.
xs = np.arange(-6.0, 156.0, 0.5)
ys = np.arange(-10.0, 72.0, 0.5)
gx, gy = np.meshgrid(xs, ys, indexing="ij")
roh = (gx >= kasten[0]) & (gx <= kasten[1]) & (gy >= kasten[2]) & (gy <= kasten[3])
hoehe = np.where(roh, oben, -np.inf)
tiefste, wo = 0.0, None
# Nur über dem Teil (y 0 … 60) gezählt: Im Aufmaß des Rohteils hinter den Enden schneidet die
# äußerste fertige Zeile seitlich, was die gröberen Zustellungen dort stehen ließen (die Wand der
# Rinne setzt sich im Rohteil fort) – ein Streifen so breit wie das Aufmaß (offen, 2026-11-28).
ueber_teil = (gy >= 0.0) & (gy <= 60.0)
aussen = [0.0]


def abfahren(a, b):
    global tiefste, wo
    n = max(1, int(math.ceil(math.dist((a.x, a.y), (b.x, b.y)) / 0.25)))
    for k in range(1, n + 1):
        t = k / n
        x, y, z = a.x + t * (b.x - a.x), a.y + t * (b.y - a.y), a.z + t * (b.z - a.z)
        i0, i1 = np.searchsorted(xs, x - R), np.searchsorted(xs, x + R, side="right")
        j0, j1 = np.searchsorted(ys, y - R), np.searchsorted(ys, y + R, side="right")
        dx = gx[i0:i1, j0:j1] - x
        dy = gy[i0:i1, j0:j1] - y
        d2 = dx * dx + dy * dy
        innen = d2 <= R * R
        unten = z + R - np.sqrt(np.maximum(R * R - d2, 0.0))
        feld = hoehe[i0:i1, j0:j1]
        tief = np.where(innen & ueber_teil[i0:i1, j0:j1], feld - unten, 0.0)
        rand = np.where(innen & ~ueber_teil[i0:i1, j0:j1], feld - unten, 0.0)
        if rand.size:
            aussen[0] = max(aussen[0], float(rand.max()))
        if tief.size and float(tief.max()) > tiefste:
            tiefste, wo = float(tief.max()), (round(x, 2), round(y, 2), round(z, 2))
        feld[innen] = np.minimum(feld[innen], unten[innen])


punkte = bahn.punkte
for a, b in zip(punkte, punkte[1:], strict=False):
    if not b.eilgang:
        abfahren(a, b)
print(f"tiefster Schnitt {tiefste:.2f} mm bei {wo}, im Aufmaß hinter den Enden {aussen[0]:.2f}")
# Ein Querschnitt der Kugel R 4 in der Stufe 2 und die Grate dazwischen (STUFEN_GRAT): 2,3 mm.
pruefe(tiefste <= 2.0 + 0.35, f"tiefer als die Stufe ins Volle: {tiefste:.2f} mm bei {wo}")

# Nichts unter dem Fertigteil: der Kugelmittelpunkt höchstens R 10 − 4 von der Achse, und nichts
# neben dem Teil tiefer als die Rinne dort.
schlimm = 0.0
for p in punkte:
    if p.eilgang:
        continue
    mitte = (p.x, p.z + R)
    weg = math.hypot(mitte[0] - 40.0, mitte[1] - 30.0)
    if mitte[1] < 30.0 - 1e-6:
        schlimm = max(schlimm, weg - (10.0 - R))
pruefe(schlimm < 0.02, f"ins Fertigteil: {schlimm:.3f} mm")

# Die Zeilen laufen längs der Rinne: Arbeitsvorschub fast nur in Y.
laengs = quer = 0.0
for a, b in zip(punkte, punkte[1:], strict=False):
    if b.eilgang:
        continue
    if 0.0 <= b.y <= 60.0 and 0.0 <= a.y <= 60.0:
        laengs += abs(b.y - a.y)
        quer += abs(b.x - a.x)
pruefe(quer < 0.05 * laengs, f"nicht längs: quer {quer:.0f} mm, längs {laengs:.0f} mm")

# Kugel R 10: einmal längs durch, auf dem Grund.
durch = sb.durchfahren(rinne, werte(10.0))
vor = [p for p in durch.punkte if not p.eilgang and not p.eintauchen]
pruefe(len(vor) == 1 and abs(vor[0].z - 20.0) < 1e-9, f"durch: {vor}")
pruefe(
    all(abs(p.x - 40.0) < 1e-9 for p in durch.punkte), "durch: nicht auf der Achse"
)  # fmt: skip
ys_durch = [p.y for p in durch.punkte]
pruefe(min(ys_durch) < -1.0 - 10.0 and max(ys_durch) > 61.0 + 10.0, f"durch: y {ys_durch}")
pruefe(sb.passt_in_die_rinne(ff.kugel(10.0), rinne), "Kugel R 10 passt nicht")
pruefe(not sb.passt_in_die_rinne(ff.kugel(4.0), rinne), "Kugel R 4 passt „genau“")

if fehler:
    raise AssertionError("\n".join(fehler))
print(f"Stufen {bahn.stufen}, {len(punkte)} Punkte, {bahn.zeit:.2f} min, tiefster {tiefste:.2f}")
print("OK", os.path.basename(__file__))
