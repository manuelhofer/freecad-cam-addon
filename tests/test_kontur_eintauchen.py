# Contour next to islands (2026-12-26): passes that would run through an island are left out or cut
# short. The contour still took their band for cleared and went straight down next to it: here 14 mm
# into solid material with a third of the face, elsewhere with the whole face. Now it looks at what
# is really left under the cutter before it goes down – ramp, helix or not at all, and it says so.
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import FreeCAD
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

V = FreeCAD.Vector
sprache.setze_sprache("de")
fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)
        print("FAILED:", ascii(text))


def prisma(punkte, hoehe):
    rand = [V(x, y, 6) for x, y in punkte]
    return Part.Face(Part.makePolygon([*rand, rand[0]])).extrude(V(0, 0, hoehe))


def vieleck(x, y, radius, ecken, dreh, hoehe):
    winkel = [dreh + 2 * math.pi * i / ecken for i in range(ecken)]
    return prisma([(x + radius * math.cos(w), y + radius * math.sin(w)) for w in winkel], hoehe)


def ins_volle(bahn, stand):
    """Straight down or in rapid nothing may stand under the inner half of the face: how much does,
    and where."""
    feld = kb._eigener_stand(stand)
    tiefste, wo = 0.0, None
    for a, b in zip(bahn.punkte, bahn.punkte[1:], strict=False):
        hinab = math.hypot(b.x - a.x, b.y - a.y) < 1e-6 and b.z < a.z
        if hinab or b.eilgang:
            tief = feld.hoechste_bei(b.x, b.y, r / 2) - b.z
            if tief > tiefste:
                tiefste, wo = tief, (round(b.x, 1), round(b.y, 1), round(b.z, 1))
        kb._abtragen(feld, [a, b], form)
    return tiefste, wo


tasche = Part.makeBox(67.5862, 61.2683, 14, V(15, 10, 6))
inseln = tasche.cut(Part.makeCylinder(8.7428, 14, V(25.6943, 43.706, 6)))
inseln = inseln.cut(vieleck(39.0767, 25.4703, 10.0804, 5, 1.7591, 5))
inseln = inseln.cut(vieleck(70.4072, 60.5079, 5.2603, 3, 0.097, 9))
inseln = inseln.fuse(Part.makeBox(11.0778, 90, 14, V(45.2144, -1, 6)))
# Two islands grown together, close to both long walls: the way behind them is too narrow
eng = Part.makeBox(76.6, 36, 14, V(15, 10, 6)).cut(Part.makeCylinder(12.3, 9, V(62.94, 31.19, 6)))
eng = eng.cut(prisma([(41.69, 39.31), (36.41, 21.04), (54.68, 15.75), (59.97, 34.03)], 14))
form = ff.von_werkzeug(wz.standardwerkzeug())
r = float(form.radius)
doc = FreeCAD.newDocument("Eintauchen")
for name, luft in (("islands", inseln), ("narrow", eng), ("plain", tasche)):
    teil = doc.addObject("Part::Feature", "Teil")
    teil.Shape = Part.makeBox(140, 90, 20).cut(luft).removeSplitter()
    doc.recompute()
    job = PathJob.Create("Job", [teil])
    for seite in ("ExtXneg", "ExtXpos", "ExtYneg", "ExtYpos", "ExtZneg", "ExtZpos"):
        setattr(job.Stock, seite, 0.0)
    doc.recompute()
    shape = job.Model.Group[0].Shape
    waende = [
        f"Face{i + 1}"
        for i, f in enumerate(shape.Faces)
        if kb.ist_wand(f) and f.BoundBox.ZMin > 5.9
    ]
    for stand in (mst.fuer(job), None):
        was = f"{name}, {'material state' if stand else 'no material state'}"
        bahn = ko.bahn_fuer(
            job, job.Model.Group, form, 25.0, 1.5, 0.3, True, waende, schneidenlaenge=26.0,
            eintauchwinkel=5.0, stand=stand,
        )  # fmt: skip
        tiefste, wo = ins_volle(bahn, mst.fuer(job))
        pruefe(tiefste < 0.1, f"{was}: straight down {tiefste:.1f} mm into solid material at {wo}")
        k = ps.messen([ps.Bahnlauf(bahn.punkte, 902.0, 270.0)], shape, (0.0, 140.0, 0.0, 90.0),
                      20.0, form, 1.5, 25.0, raster=0.25)  # fmt: skip
        pruefe(k.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"{was}: cuts {k.einschnitt:.2f} mm deep")
        # It says so where something is left: no room to go down, or a slot narrower than the cutter
        satz = ko.nicht_ueberall(bahn)
        erwartet = {"narrow": "zu eng", "islands": "kommt dieser Fräser"}.get(name, "")
        pruefe(erwartet in satz and bool(satz) == bool(erwartet), f"{was}: says {satz!r}")
        if stand is None:
            continue
        # „Breite“ says: beside the wall it is free. The material state knows better.
        bahn = ko.bahn_fuer(
            job, job.Model.Group, form, 25.0, 1.5, 0.3, True, waende, breite=0.3,
            schneidenlaenge=26.0, eintauchwinkel=5.0, stand=stand,
        )  # fmt: skip
        tiefste = ins_volle(bahn, stand)[0]
        pruefe(tiefste < 0.1, f"{was}, width 0.3: straight down {tiefste:.1f} mm")
        print(was, "passes", bahn.bahnen, "layers", bahn.lagen, "left out", bahn.ausgelassen)

# A bore hardly larger than the cutter: no room for a helix, and the way around is only a wiggle. In
# solid material it stays out and says so; with a hole drilled before it goes down through that.
teil = doc.addObject("Part::Feature", "Teil")
teil.Shape = Part.makeBox(40, 40, 20).cut(Part.makeCylinder(6.3, 14, V(20, 20, 6)))
doc.recompute()
job = PathJob.Create("Job", [teil])
for seite in ("ExtXneg", "ExtXpos", "ExtYneg", "ExtYpos", "ExtZneg", "ExtZpos"):
    setattr(job.Stock, seite, 0.0)
doc.recompute()
wand = [
    f"Face{i + 1}"
    for i, f in enumerate(job.Model.Group[0].Shape.Faces)
    if isinstance(f.Surface, Part.Cylinder)
]
voll = mst.fuer(job)
loch = [bn.Punkt(True, 20, 20, 30), bn.Punkt(False, 20, 20, 6, True)]
gebohrt = mst.mit_bahn(voll, "Bohren", loch, ff.scheibe(4.0))
for was, stand in (("solid", voll), ("drilled", gebohrt), ("no material state", None)):
    bahn = ko.bahn_fuer(
        job, job.Model.Group, form, 25.0, 1.5, 0.3, True, wand, schneidenlaenge=26.0, stand=stand
    )
    satz = ko.nicht_ueberall(bahn)
    pruefe((bahn.bahnen > 0) == (was == "drilled"), f"bore, {was}: {bahn.bahnen} passes")
    pruefe(bool(satz) == (was != "drilled"), f"bore, {was}: says {satz!r}")

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
