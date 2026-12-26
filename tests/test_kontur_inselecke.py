# Contour next to an island (2026-12-26): a pocket 60 x 40 x 7 with an island 16 x 12, the channel
# beside it narrower than the cutter of 12 mm. The pass along the pocket wall went into the channel
# and 4.3 mm into the corners of the island: the distance to a wall was not measured at its ends,
# and the corner where two selected walls meet is the end of both.
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import FreeCAD
import Part
import Path.Main.Job as PathJob

from camaddon import fraeserform as ff
from camaddon import kontur as ko
from camaddon import kontur_bahn as kb
from camaddon import materialstand as mst
from camaddon import pruefstand as ps
from camaddon import werkzeuge as wz

V = FreeCAD.Vector
fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)
        print("FAILED:", ascii(text))


form = ff.von_werkzeug(wz.standardwerkzeug())
r = float(form.radius)
doc = FreeCAD.newDocument("Inselecke")
for kanal in (8.0, 12.1, 16.0):
    x0, x1, y0, y1 = 20.0 + kanal, 36.0 + kanal, 24.0, 36.0  # the island
    luft = Part.makeBox(60, 40, 7, V(20, 10, 13)).cut(Part.makeBox(16, 12, 7, V(x0, y0, 13)))
    teil = doc.addObject("Part::Feature", "Teil")
    teil.Shape = Part.makeBox(100, 60, 20).cut(luft).removeSplitter()
    doc.recompute()
    job = PathJob.Create("Job", [teil])
    job.Stock.ExtXneg = job.Stock.ExtXpos = job.Stock.ExtYneg = job.Stock.ExtYpos = 0.0
    job.Stock.ExtZneg = job.Stock.ExtZpos = 0.0
    doc.recompute()
    shape = job.Model.Group[0].Shape
    waende = [
        f"Face{i + 1}"
        for i, f in enumerate(shape.Faces)
        if kb.ist_wand(f) and f.BoundBox.ZMin > 12.9
    ]
    pruefe(len(waende) == 8, f"channel {kanal}: walls {waende}")
    bahn = ko.bahn_fuer(
        job, job.Model.Group, form, 25.0, 1.5, 0.3, True, waende, schneidenlaenge=26.0
    )
    nah = min(
        math.hypot(max(x0 - p.x, 0.0, p.x - x1), max(y0 - p.y, 0.0, p.y - y1))
        for p in bahn.punkte
        if p.z < 20.0 - 1e-6
    )
    pruefe(nah > r - 0.01, f"channel {kanal}: center {nah:.2f} mm from the island, radius {r}")
    k = ps.messen([ps.Bahnlauf(bahn.punkte, 902.0, 270.0)], shape, (0.0, 100.0, 0.0, 60.0), 20.0,
                  form, 1.5, 25.0, raster=0.25)  # fmt: skip
    pruefe(
        k.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"channel {kanal}: cuts {k.einschnitt:.2f} mm deep"
    )
    # Where the cutter fits all around, the island is still cut free: right, below and above it.
    # (At 8 mm the passes that end at the channel are left out: no room to ramp in, _lauf.)
    stand = mst.mit_bahn(mst.fuer(job), "K", bahn.punkte, form)
    for x, y in ((x1 + 2, 30.0), (x0 + 8, y0 - 2), (x0 + 8, y1 + 2)) if kanal > 2 * r else ():
        z = float(stand.hoechste_bei(x, y, 0.6))
        pruefe(abs(z - 13.0) < 0.1, f"channel {kanal}: material up to {z:.1f} at {x:.0f}, {y:.0f}")
    # What stays in the channel is said – and nothing where the cutter fits.
    satz = ko.nicht_ueberall(bahn)
    pruefe(bool(satz) == (kanal < 2 * r), f"channel {kanal}: says {satz!r}")
    print("channel", kanal, "nearest", round(nah, 2), "cut", round(k.einschnitt, 2), "rest",
          round(k.rest, 2), "passes", bahn.bahnen, "layers", bahn.lagen)  # fmt: skip

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
