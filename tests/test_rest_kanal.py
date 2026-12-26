# Checks "Restmaterial" (rest material) where the large cutter never fitted in: it goes down next to
# the wall without a ramp, because the cutter before cleared there. Until 0.464.0 it assumed that
# everywhere: in a closed pocket 60 x 10 after a 12 mm cutter the 6 mm one rapided and plunged into
# solid material. And the other way round it said "the cutter before reached everywhere" in an open
# slot 10 wide, in a channel beside an island and next to a wall that is not selected. Now such
# places are reported instead – unless the material state says they have been cleared. Where there is a
# material state it decides, also where the large cutter would fit in but has not run yet.
import math
import os
import sys

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import numpy as np
import Part
import Path.Main.Job as PathJob

from camaddon import bahn as bn
from camaddon import fraeserform as ff
from camaddon import kontur as ko
from camaddon import kontur_bahn as kb
from camaddon import materialstand as mst
from camaddon import sprache

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)
        print("FAILED:", ascii(text))


V = FreeCAD.Vector
sprache.setze_sprache("de")
OBEN, BODEN = 20.0, 13.0
tief = OBEN - BODEN

teil = Part.makeBox(150, 150, OBEN)
teil = teil.cut(Part.makeBox(60, 10, tief, V(10, 10, BODEN)))  # closed, never entered
teil = teil.cut(Part.makeBox(10, 61, tief, V(100, -1, BODEN)))  # open slot
insel = Part.makeBox(60, 50, tief, V(10, 40, BODEN)).cut(
    Part.makeBox(20, 12, tief, V(18, 59, BODEN))
)
teil = teil.cut(insel)  # island: channel 8 x 12 on the left
teil = teil.cut(Part.makeBox(60, 40, tief, V(10, 100, BODEN))).removeSplitter()  # wide pocket
doc = FreeCAD.newDocument("Kanal")
objekt = doc.addObject("Part::Feature", "Teil")
objekt.Shape = teil
doc.recompute()
job = PathJob.Create("Job", [objekt])
job.Stock.ExtZpos = 0.0
doc.recompute()
form = job.Model.Group[0].Shape


def waende(x0, x1, y0, y1):
    ergebnis = []
    for i, f in enumerate(form.Faces):
        b = f.BoundBox
        if not kb.ist_wand(f) or b.ZMin < BODEN - 1e-3:
            continue
        if b.XMin > x0 and b.XMax < x1 and b.YMin > y0 and b.YMax < y1:
            ergebnis.append(f"Face{i + 1}")
    return ergebnis


def rest(namen, radius=3.0, **weiter):
    """(path, sentence, data of the error)"""
    try:
        bahn = ko.bahn_fuer(
            job, job.Model.Group, ff.scheibe(radius), 7.0, radius, 0.0, False, namen, breite=0.01,
            radius_davor=6.0, **weiter,
        )  # fmt: skip
    except ValueError as e:
        return None, str(e), getattr(e, "daten", None)
    return bahn, "", None


def ins_volle(bahn, stand, radius=3.0):
    """How deep (mm) the path goes down vertically or in rapid into what is still standing under
    the inner half of the cutter."""
    stand = kb._eigener_stand(stand)
    tiefste = 0.0
    for a, b in zip(bahn.punkte, bahn.punkte[1:], strict=False):
        senkrecht = math.hypot(b.x - a.x, b.y - a.y) < 1e-6 and b.z < a.z
        if b.eilgang or senkrecht:
            for t in (0.0, 0.5, 1.0):
                x, y = a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t
                tiefste = max(
                    tiefste, stand.hoechste_bei(x, y, radius / 2) - (a.z + (b.z - a.z) * t)
                )
        kb._abtragen(stand, [a, b], ff.scheibe(radius))
    return tiefste


rohteil = mst.fuer(job)
KAM = "kam überall hin"

# --- Closed pocket 60 x 10: the 12 mm cutter never got in -----------------------------------------
tasche = waende(9, 71, 9, 21)
pruefe(len(tasche) == 4, f"closed pocket: walls {tasche}")
bahn, satz, daten = rest(tasche)
if bahn is not None:
    pruefe(False, f"closed pocket: goes {ins_volle(bahn, rohteil):.1f} mm into solid material")
else:
    pruefe(
        "steht noch alles voll" in satz and "Ø 12" in satz and daten == {"raeumen": True},
        f"closed: {satz} {daten}",
    )

# --- Slot 10 x 60, open at one end: only its long walls, then with the wall at the end --------------
schlitz = waende(99, 111, -2, 61)
seiten = [n for n in schlitz if form.getElement(n).BoundBox.YLength > 50]
pruefe((len(schlitz), len(seiten)) == (3, 2), f"slot: walls {schlitz}")
for was, namen in (("long walls", seiten), ("all walls", schlitz)):
    bahn, satz, daten = rest(namen)
    if bahn is not None:
        pruefe(False, f"slot, {was}: goes {ins_volle(bahn, rohteil):.1f} mm into solid material")
    pruefe(bahn is None and KAM not in satz and daten, f"slot, {was}: {satz}")

# --- Pocket with an island: corners are cut, the channel is reported --------------------------------
mit_insel = waende(9, 71, 39, 91)
pruefe(len(mit_insel) == 8, f"island: walls {mit_insel}")
bahn, satz, _daten = rest(mit_insel)
pruefe(bahn is not None, f"island: {satz}")
gross = ko.bahn_fuer(
    job, job.Model.Group, ff.scheibe(6.0), 6.0, 6.0, 0.0, True, mit_insel, schneidenlaenge=26.0
)
nach_gross = mst.mit_bahn(rohteil, "Kontur", gross.punkte, ff.scheibe(6.0))
if bahn is not None:
    pruefe(getattr(bahn, "nicht_da", 0) > 0, "island: the channel 8 wide is not reported")
    rechts = [b for b in bahn.punkte if b.x > 60 and not b.eilgang and b.z < BODEN + 0.1]
    pruefe({b.y > 65 for b in rechts} == {True, False}, "island: the two right corners are missing")
    pruefe(ins_volle(bahn, nach_gross) < 0.5, f"island: {ins_volle(bahn, nach_gross):.1f} mm deep")

# --- Next to a wall that is not selected ------------------------------------------------------------
weit = waende(9, 71, 99, 141)
pruefe(len(weit) == 4, f"wide pocket: walls {weit}")
bahn, satz, daten = rest(weit[:1])
pruefe(bahn is None and KAM not in satz and daten, f"one wall: {satz or bahn.bahnen}")
bahn, satz, _daten = rest(weit)
pruefe(
    bahn is not None and (bahn.lagen, bahn.bahnen) == (1, 4),
    f"wide pocket: {satz or (bahn.lagen, bahn.bahnen)}",
)
pruefe(bahn is not None and not getattr(bahn, "nicht_da", 0), "wide pocket: something reported")

# --- Outside nothing remains ------------------------------------------------------------------------
aussen = [
    f"Face{i + 1}"
    for i, f in enumerate(form.Faces)
    if kb.ist_wand(f) and f.BoundBox.ZMin < 1e-6 and f.BoundBox.XMin > 149
]
bahn, satz, _daten = rest(aussen)
pruefe(bahn is None and KAM in satz, f"outside: {satz}")

# --- Cleared before with a smaller cutter: it runs as before ------------------------------------------
zeile = [
    bn.Punkt(True, 14, 15, 30),
    bn.Punkt(False, 14, 15, BODEN, True),
    bn.Punkt(False, 66, 15, BODEN),
]
geraeumt = mst.mit_bahn(rohteil, "Räumen", zeile, ff.scheibe(4.0))
bahn, satz, _daten = rest(tasche, stand_davor=geraeumt)
pruefe(bahn is not None and bahn.nicht_da == 0, f"after clearing: {satz}")
if bahn is not None:
    pruefe(ins_volle(bahn, geraeumt) < 0.5, f"after clearing: {ins_volle(bahn, geraeumt):.1f} mm")
    x = np.array([b.x for b in bahn.punkte if not b.eilgang])
    pruefe(x.min() < 13.1 and x.max() > 66.9, f"after clearing: x {x.min():.1f} ... {x.max():.1f}")
bahn, satz, _daten = rest(tasche, stand_davor=rohteil)
pruefe(bahn is None and "zuerst räumen" in satz, f"with the full stock: {satz}")

# --- Cleared with an 8 mm cutter, allowance 0.3, the cutter named before still 12 mm: the rounding it
# leaves in the corners is what the rest material is for. It used to drop the whole path there.
runde = [bn.Punkt(True, 14.3, 14.3, 30), bn.Punkt(False, 14.3, 14.3, BODEN, True)]
runde += [
    bn.Punkt(False, x, y, BODEN)
    for x, y in ((65.7, 14.3), (65.7, 15.7), (14.3, 15.7), (14.3, 14.3))
]
geraeumt = mst.mit_bahn(rohteil, "Räumen", runde, ff.scheibe(4.0))
for radius in (2.0, 1.5):
    bahn, satz, _daten = rest(tasche, radius, stand_davor=geraeumt)
    pruefe(bahn is not None and bahn.nicht_da == 0, f"cleared with 8, then {2 * radius}: {satz}")
    if bahn is not None:
        tief = ins_volle(bahn, geraeumt, radius)
        pruefe(tief < 0.5, f"cleared with 8, then {2 * radius}: {tief:.1f} mm into solid material")
        nachher = mst.mit_bahn(geraeumt, "Rest", bahn.punkte, ff.scheibe(radius))
        for x, y in ((11, 11), (69, 11), (69, 19), (11, 19)):
            z = float(nachher.hoechste_bei(x, y, 0.3))
            pruefe(z < BODEN + 0.1, f"cleared with 8, then {2 * radius}: corner {x}, {y} up to {z}")

# --- Two pockets, the 12 mm cutter only ran in one: in the other one all is still solid. It fits in
# there, so the geometry alone says "free" – the material state knows better.
gross = ko.bahn_fuer(
    job, job.Model.Group, ff.scheibe(6.0), 6.0, 6.0, 0.0, True, weit, schneidenlaenge=26.0
)
nur_eine = mst.mit_bahn(rohteil, "Kontur", gross.punkte, ff.scheibe(6.0))
bahn, satz, _daten = rest(weit + mit_insel, stand_davor=nur_eine)
pruefe(bahn is not None and bahn.nicht_da > 0, f"two pockets: {satz or 'nothing reported'}")
if bahn is not None:
    pruefe(ins_volle(bahn, nur_eine) < 0.5, f"two pockets: {ins_volle(bahn, nur_eine):.1f} mm deep")
    y = [b.y for b in bahn.punkte if not b.eilgang]
    pruefe(min(y) > 99 and bahn.bahnen == 4, f"two pockets: {bahn.bahnen} runs from y {min(y):.0f}")

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
