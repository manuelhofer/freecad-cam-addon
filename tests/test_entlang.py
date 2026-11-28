# Prüft „entlang fahren, in Zustellungen“ (schlichten3d_bahn: laengsrichtung, _im_umlauf, _ums_ende,
# in_stufen) an einer ausgedachten Leiste 100 × 15 × 40 mit Dach (First längs X, Traufe 35,
# First 40) und dem Torus Ø 12 R 3 – Manuel, 2026-11-28: „einfach entlang der schräge fahren“,
# „in einem U … im gleichlauf“. Festgehalten (Durchsicht 2026-11-28 an seiner Leiste):
# - Die Zeilen laufen längs X; keine Zeile, deren Fräser das Rohteil nicht einmal erreicht (die
#   Zeilen auf y ±13,5 fuhren je Stufe 110–125 mm Luft im Arbeitsvorschub).
# - Das U um das Ende: quer waagrecht, neben dem Rohteil mehr als freiwege.RAND weit weg – sonst
#   fährt freiwege es im Arbeitsvorschub.
# - in_stufen rechnet die Unterkante nur für die fertige Bahn (je Stufe das ganze Raster:
#   81 → 15 s).
# - Kein Vorschub über dem Rohteil, alle Zustellungen unter der Oberkante.
import math
import os
import sys

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import Part

from camaddon import fraeserform as ff
from camaddon import freiwege as fw
from camaddon import schlichten3d_bahn as sb

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)
        print("FEHLT:", text, flush=True)


V = FreeCAD.Vector
profil = Part.makePolygon(
    [V(0, 0, 0), V(0, 15, 0), V(0, 15, 35), V(0, 7.5, 40), V(0, 0, 35), V(0, 0, 0)]
)
leiste = Part.Face(Part.Wire(profil)).extrude(V(100, 0, 0))
dach = [
    f"Face{i}"
    for i, f in enumerate(leiste.Faces, 1)
    if f.normalAt(0, 0).z > 0.1 and f.BoundBox.ZMax > 36
]
pruefe(len(dach) == 2, f"zwei Dachflächen: {dach}")
pruefe(sb.laengsrichtung(leiste, dach) is not None, "laengsrichtung kennt das Dach")
pruefe(abs(sb.laengsrichtung(leiste, dach) % 180.0) < 0.5, "längs X")

R = 6.0
werte = sb.Schlichtwerte(
    form=ff.torus(R, 3.0),
    oben=40.0,
    sicher=45.0,
    grathoehe=0.01,
    richtung="x",
    grenzwinkel=0.0,
    umlauf=True,
    rohteil=(0.0, 100.0, 0.0, 15.0),
    vorschub=1000.0,
    raster=0.5,
    schritt=0.5,
)

# Zählen, wie oft das ganze Raster gerechnet wird.
raster_mal = [0]
_raster = sb._raster


def gezaehlt(*a, **k):
    raster_mal[0] += 1
    return _raster(*a, **k)


sb._raster = gezaehlt
fertig = sb.planen(leiste, dach, werte, toleranz=0.05)
mal_fertig = raster_mal[0]
bahn = sb.in_stufen(lambda w_: sb.planen(leiste, dach, w_, toleranz=0.05), werte, fertig, 2.0)
sb._raster = _raster
pruefe(bahn.stufen >= 2, f"Zustellungen: {bahn.stufen}")
pruefe(
    raster_mal[0] == mal_fertig,
    f"Raster je Stufe gerechnet: {raster_mal[0]} mal (fertig allein {mal_fertig})",
)

vorschub = [(a, b) for a, b in zip(bahn.punkte, bahn.punkte[1:], strict=False) if not b.eilgang]
ueber = sum(
    math.dist((a.x, a.y, a.z), (b.x, b.y, b.z))
    for a, b in vorschub
    # Der First liegt genau auf der Oberkante; das Eintauchen am Anfang endet knapp darüber.
    if min(a.z, b.z) > werte.oben + 0.05 and not b.eintauchen
)
pruefe(ueber < 1e-6, f"Vorschub über dem Rohteil: {ueber:.1f} mm")
aussen = [b for _a, b in vorschub if b.y <= 0.0 - R + 0.05 or b.y >= 15.0 + R - 0.05]
pruefe(not aussen, f"Zeilen neben dem Rohteil: {len(aussen)} Punkte, z. B. {aussen[:1]}")

# Das U: Jedes Stück neben dem Ende des Rohteils (x < 0 oder > 100) quer zur Zeile ist waagrecht
# und so weit weg, dass freiwege es frei sieht.
quer = [
    (a, b)
    for a, b in vorschub
    if abs(b.y - a.y) > 1.0 and (min(a.x, b.x) < -R or max(a.x, b.x) > 100.0 + R)
]
pruefe(bool(quer), "das U quer neben dem Rohteil")
for a, b in quer:
    pruefe(abs(a.z - b.z) < 1e-9, f"U quer schräg: z {a.z:.2f} → {b.z:.2f}")
    abstand = min(abs(a.x - 0.0), abs(a.x - 100.0))
    pruefe(abstand > R + fw.RAND + 0.25, f"U quer zu nah am Rohteil: {abstand:.2f} mm")

# _ohne_luft: Über dem Rohteil geradewegs dorthin, wo die Bahn wieder hineinkommt – nicht die
# ausgelassene Bahn im Eilgang ab (an der Leiste 47 + 17 + 47 mm statt 17).
eil_xy = sum(
    math.hypot(b.x - a.x, b.y - a.y)
    for a, b in zip(bahn.punkte, bahn.punkte[1:], strict=False)
    if b.eilgang
)
print(f"Eilgang quer: {eil_xy:.1f} mm")
pruefe(eil_xy < 80.0, f"Eilgang quer {eil_xy:.1f} mm (bis 0.401.0: 155,8; jetzt 40,7)")

if fehler:
    raise AssertionError("\n".join(fehler))
print(f"Stufen {bahn.stufen}, {len(bahn.punkte)} Punkte, {bahn.zeit:.2f} min, {len(quer)} U quer")
print("OK", os.path.basename(__file__))
