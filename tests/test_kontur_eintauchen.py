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


def ins_volle(bahn, stand, form):
    """Straight down or in rapid nothing may stand under the inner half of the face: how much does,
    and where."""
    feld, r = kb._eigener_stand(stand), float(form.radius)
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
        tiefste, wo = ins_volle(bahn, mst.fuer(job), form)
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
        tiefste = ins_volle(bahn, stand, form)[0]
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

# A plain round or square pocket, no island: the innermost ring is often hardly more than a point.
# The helix was dropped because of the way from it to that ring, and then it went straight down there.
klein = ff.von_werkzeug(wz.Werkzeug(nummer=8, name="VHM 8", durchmesser=8.0, schneidenlaenge=26.0))
quadrat = Part.makeBox(43, 43, 14, V(48.5, 23.5, 6))
senkrecht = [e for e in quadrat.Edges if abs(e.BoundBox.ZLength - 14) < 1e-6]
quadrat = quadrat.makeFillet(7.0, senkrecht)
for name, luft, fraeser in (
    ("square 43", quadrat, form),
    ("round 37", Part.makeCylinder(18.5, 14, V(70, 45, 6)), form),
    ("round 30, cutter 8", Part.makeCylinder(15, 12, V(70, 45, 8)), klein),
):
    teil = doc.addObject("Part::Feature", "Teil")
    teil.Shape = Part.makeBox(140, 90, 20).cut(luft)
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
    voll = mst.fuer(job)
    # With a hole drilled in the middle before, straight down through it stays right
    loch = [bn.Punkt(True, 70, 45, 30), bn.Punkt(False, 70, 45, luft.BoundBox.ZMin, True)]
    gebohrt = mst.mit_bahn(voll, "Bohren", loch, ff.scheibe(fraeser.radius))
    laengen = {}
    for was, stand in (("solid", voll), ("no material state", None), ("drilled", gebohrt)):
        bahn = ko.bahn_fuer(
            job, job.Model.Group, fraeser, 25.0, 1.5, 0.3, True, waende, schneidenlaenge=26.0,
            eintauchwinkel=5.0, stand=stand,
        )  # fmt: skip
        was = f"{name}, {was}"
        tiefste, wo = ins_volle(bahn, stand or voll, fraeser)
        pruefe(tiefste < 0.1, f"{was}: straight down {tiefste:.1f} mm into solid material at {wo}")
        k = ps.messen([ps.Bahnlauf(bahn.punkte, 902.0, 270.0)], shape, (0.0, 140.0, 0.0, 90.0),
                      20.0, fraeser, 1.5, 25.0, raster=0.25)  # fmt: skip
        pruefe(k.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"{was}: cuts {k.einschnitt:.2f} mm deep")
        satz = ko.nicht_ueberall(bahn)
        pruefe(satz == "" and bahn.ausgelassen == 0, f"{was}: says {satz!r}")
        laengen[was] = bahn.laenge
        print(was, "passes", bahn.bahnen, "length", round(bahn.laenge), "down", round(tiefste, 2))
    solid, _ohne, frei = laengen.values()
    pruefe(frei < solid - 50, f"{name}: drilled {frei:.0f} mm, solid {solid:.0f} mm")

# A pass of 0.08 mm beside the corner of an island: the ramp went to and fro 400 times, then straight
# down the last 8 mm. It stays out; the passes around it take what is there.
luft = Part.makeBox(96.63, 59.28, 11, V(21.685, 15.36, 9))
luft = luft.makeFillet(8.0, [e for e in luft.Edges if abs(e.BoundBox.ZLength - 11) < 1e-6])
insel = Part.makeBox(20.8864045, 18.7537244, 11, V(-10.44320225, -9.3768622, 9))
insel.rotate(V(0, 0, 0), V(0, 0, 1), math.degrees(2.483271505752683))
insel.translate(V(70, 45, 0))
teil = doc.addObject("Part::Feature", "Teil")
teil.Shape = Part.makeBox(140, 90, 20).cut(luft.cut(insel))
doc.recompute()
job = PathJob.Create("Job", [teil])
for seite in ("ExtXneg", "ExtXpos", "ExtYneg", "ExtYpos", "ExtZneg", "ExtZpos"):
    setattr(job.Stock, seite, 0.0)
doc.recompute()
shape = job.Model.Group[0].Shape
waende = [
    f"Face{i + 1}" for i, f in enumerate(shape.Faces) if kb.ist_wand(f) and f.BoundBox.ZMin > 8.9
]
voll = mst.fuer(job)
bahn = ko.bahn_fuer(
    job, job.Model.Group, klein, 25.0, 3.2, 0.0, True, waende, schneidenlaenge=26.0,
    eintauchwinkel=3.0, stand=voll,
)  # fmt: skip
tiefste, wo = ins_volle(bahn, voll, klein)
pruefe(tiefste < 0.1, f"tiny pass: straight down {tiefste:.1f} mm into solid material at {wo}")
pruefe(ko.nicht_ueberall(bahn) == "", f"tiny pass: says {ko.nicht_ueberall(bahn)!r}")
print("tiny pass: passes", bahn.bahnen, "down", round(tiefste, 2))

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
