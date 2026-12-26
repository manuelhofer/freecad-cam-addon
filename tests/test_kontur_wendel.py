# Checks how deep the contour goes per lap when it clears a narrow pocket on its own (only the
# walls selected, nothing machined before): with the standard cutter 12 mm it ramps in along the
# closed wall, and every lap cuts the step of the lap before in full width. Until 0.464.0 that
# step grew with the length of the pocket – 100 x 12 x 14: 11.5 mm at 5 degrees, 9.2 at 3. Now at
# most the full-slot depth (nut_bahn.voll_ap, 6 mm). A short pocket, a pocket already cleared in
# the middle and an outside contour keep their path. In a recognised slot the layers also hold
# after facing (until 0.464.0 only while the whole stock was still there).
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
from camaddon import pruefstand as ps
from camaddon import sprache
from camaddon import werkzeuge as wz

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)
        print("FAILED:", ascii(text))


V = FreeCAD.Vector
sprache.setze_sprache("de")
form = ff.von_werkzeug(wz.standardwerkzeug())
TIEF = 14.0
TASCHEN = {(40, 12): 10.0, (100, 12): 40.0, (100, 13): 70.0}  # length, width: y of the lower wall

teil = Part.makeBox(120, 130, 20)
for (lang, breit), y in TASCHEN.items():
    teil = teil.cut(Part.makeBox(lang, breit, TIEF, V(10, y, 20 - TIEF)))
schlitz = Part.makeBox(122, 12, TIEF, V(-1, 100, 20 - TIEF))  # open slot, as wide as the cutter
teil = teil.cut(schlitz).removeSplitter()
doc = FreeCAD.newDocument("Wendel")
objekt = doc.addObject("Part::Feature", "Teil")
objekt.Shape = teil
doc.recompute()
job = PathJob.Create("Job", [objekt])
job.Stock.ExtZpos = 0.0
doc.recompute()
im_job = job.Model.Group[0].Shape


def waende(y_von, y_bis):
    """The walls between these y above the bottom of the pockets."""
    return [
        f"Face{i + 1}"
        for i, f in enumerate(im_job.Faces)
        if kb.ist_wand(f)
        and f.BoundBox.ZMin > 20 - TIEF - 1e-3
        and f.BoundBox.YMin > y_von - 1e-3
        and f.BoundBox.YMax < y_bis + 1e-3
    ]


def bahn_an(namen, winkel=5.0, **weiter):
    return ko.bahn_fuer(
        job, job.Model.Group, form, 25.0, 1.5, 0.3, True, namen, schneidenlaenge=26.0,
        eintauchwinkel=winkel, **weiter,
    )  # fmt: skip


def tiefste_stufe(punkte, nah=0.7, schritt=0.5, eben=10):
    """How far the cutter goes down at most below what it cut itself before at the same place – not
    counting the last `eben` steps, which are the ramp it is just on."""
    x, y, z = [], [], []
    for a, b in zip(punkte, punkte[1:], strict=False):
        if b.eilgang:
            continue
        n = max(1, int(math.ceil(bn.weg(a, b) / schritt)))
        for i in range(1, n + 1):
            x.append(a.x + (b.x - a.x) * i / n)
            y.append(a.y + (b.y - a.y) * i / n)
            z.append(a.z + (b.z - a.z) * i / n)
    x, y, z = np.array(x), np.array(y), np.array(z)
    stufe = 0.0
    for i in range(len(x)):
        k = max(i - eben, 0)
        davor = np.hypot(x[:k] - x[i], y[:k] - y[i]) < nah
        stufe = max(stufe, (z[:k][davor].min() if davor.any() else 20.0) - z[i])
    return stufe


for (lang, breit), y in TASCHEN.items():
    namen = waende(y, y + breit)
    pruefe(len(namen) == 4, f"{lang} x {breit}: walls {namen}")
    for winkel in (5.0, 3.0):
        bahn = bahn_an(namen, winkel)
        k = ps.messen(
            [ps.Bahnlauf(bahn.punkte, 902.0, 300.0)],
            im_job,
            (0, 120, 0, 130),
            20.0,
            form,
            1.5,
            25.0,
        )
        stufe = tiefste_stufe(bahn.punkte)
        print(
            f"{lang} x {breit}, {winkel:g} deg: step {stufe:.2f} mm, {bahn.laenge:.0f} mm = "
            f"{bahn.laenge / 902:.2f} min, into the part {-k.einschnitt:.3f}"
        )
        pruefe(stufe <= 6.0 + 0.1, f"{lang} x {breit} at {winkel} deg: step {stufe:.2f} mm")
        pruefe(k.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"{lang} x {breit}: into the part")
        pruefe(k.eilgang_abtrag <= 1e-9, f"{lang} x {breit}: rapid through material")
        if lang == 40 and winkel == 5.0:
            pruefe(abs(bahn.laenge - 227.0) < 4.0, f"40 x 12 changed: {bahn.laenge:.0f} mm")

# --- Already cleared in the middle: no flat ramp through the air ----------------------------------
rohteil = mst.fuer(job)
y = TASCHEN[(100, 12)]
allein = bahn_an(waende(y, y + 12))
leer = [
    bn.Punkt(True, 16, y + 6, 25),
    bn.Punkt(False, 16, y + 6, 20 - TIEF, True),
    bn.Punkt(False, 104, y + 6, 20 - TIEF),
]
geraeumt = mst.mit_bahn(rohteil, "Räumen", leer, ff.scheibe(5.7))
danach = bahn_an(waende(y, y + 12), stand=geraeumt)
print(f"alone {allein.laenge:.0f} mm, after clearing {danach.laenge:.0f} mm")
pruefe(danach.laenge < allein.laenge - 300, f"after clearing: {danach.laenge:.0f} mm")

# --- After facing the pocket is as full as before -------------------------------------------------
planen = [bn.Punkt(True, 0, 0, 25)]
for i, yy in enumerate(np.arange(0.0, 131.0, 5.0)):
    enden = (-5.0, 125.0) if i % 2 == 0 else (125.0, -5.0)
    planen += [bn.Punkt(False, enden[0], yy, 19.5), bn.Punkt(False, enden[1], yy, 19.5)]
geplant = mst.mit_bahn(rohteil, "Planfräsen", planen, ff.scheibe(6.0))
stufe = tiefste_stufe(bahn_an(waende(y, y + 12), stand=geplant).punkte)
print(f"after facing: step {stufe:.2f} mm")
pruefe(stufe <= 6.1, f"pocket after facing: step {stufe:.2f} mm")
nut = waende(100, 112)
pruefe(len(nut) == 2, f"slot: walls {nut}")
for was, stand in (("stock", None), ("after facing", geplant)):
    lagen = sorted(
        {
            round(b.z, 2)
            for a, b in zip(*(lambda p: (p, p[1:]))(bahn_an(nut, stand=stand).punkte), strict=False)
            if not b.eilgang and abs(a.z - b.z) < 1e-6 and abs(a.x - b.x) > 30
        }
    )
    print(f"slot, {was}: layers {lagen}")
    stufen = [b - a for a, b in zip(lagen, lagen[1:] + [20.0], strict=False)]
    pruefe(lagen and max(stufen) <= 6.0 + 1e-6, f"slot {was}: layers {lagen}")

# --- Which side is free ---------------------------------------------------------------------------
block = Part.makeBox(60, 40, 20)
loch = block.cut(Part.makeBox(30, 12, 20, V(15, 14, 0))).removeSplitter()
innen = [f"Face{i + 1}" for i, f in enumerate(loch.Faces) if 1 < f.BoundBox.YMin < 39]
rund = [
    f"Face{i + 1}"
    for i, f in enumerate(loch.Faces)
    if kb.ist_wand(f) and f"Face{i + 1}" not in innen
]
seiten = [
    [kb._freie_seite_innen(k) for k in kb.konturen(loch, namen)]
    for namen in ([n for n in innen if kb.waende(loch, [n])], rund)
]
pruefe(seiten == [[True], [False]], f"free side: opening, outside {seiten}")

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
