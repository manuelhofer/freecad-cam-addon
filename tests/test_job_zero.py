# Checks the job's own zero (weekly build 2026-12-16 and later, camaddon/job_zero.py): a plate with
# a chamfer (add-on), a contour (add-on), FreeCAD's own profile and a swivelled plane. The zero is
# moved exactly as FreeCAD's "Set origin" does. Afterwards every path must lie on the part where it
# lay before, the program must count from the new zero, and one undo must bring everything back.
# A turned zero must keep the operations out of the program. Versions without a job zero: skipped.
import os
import pathlib
import sys
import tempfile

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import Part
import Path.Main.Job as PathJob
import Path.Op.Profile as PathProfile
from Path.Tool.camassets import user_asset_store
from PySide import QtCore

from camaddon import entgraten as eg
from camaddon import job_schnittwerte as js
from camaddon import job_zero, sprache
from camaddon import kontur as ko
from camaddon import postprozessor as pp
from camaddon import schwenken as sw
from camaddon import uebergabe_werkzeuge as ue
from camaddon import vierachs_rohteil as vr
from camaddon import werkzeuge as wz

errors = []
V = FreeCAD.Vector


def check(condition, text):
    if not condition:
        errors.append(text)


def coordinates(operation):
    """Every X, Y, Z word of the path, in order."""
    return [
        (axis, c.Parameters[axis]) for c in operation.Path.Commands for axis in "XYZ"
        if axis in c.Parameters
    ]  # fmt: skip


def compare(name, before, after, shift):
    """Is `after` the path `before`, moved by -shift?"""
    check(len(before) > 5, f"{name}: hardly any path ({len(before)} words)")
    check(len(before) == len(after), f"{name}: {len(before)} -> {len(after)} words")
    off = dict(zip("XYZ", shift, strict=True))
    worst = max(
        (abs(b - off[axis] - a) if axis == other else 1e9)
        for (axis, b), (other, a) in zip(before, after, strict=False)
    )
    check(worst < 1e-4, f"{name}: up to {worst:.4f} mm away from its place on the part")


sprache.setze_sprache("de")
user_asset_store.set_dir(pathlib.Path(tempfile.mkdtemp()))
cutter = wz.standardwerkzeug()
chamfer = wz.Werkzeug(
    nummer=3, name="Fase 90", art=wz.FASENFRAESER, durchmesser=10.0, schneiden=2,
    schneidenlaenge=5.0, spitzenwinkel=90.0, spitzen_d=0.0, schneidstoff=wz.VHM,
)  # fmt: skip
chamfer.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.FASEN, vc=100.0, fz=0.05)]
ue.uebergeben(wz.Bibliothek([cutter, chamfer]))

doc = FreeCAD.newDocument("Zero")
doc.UndoMode = 1
part = doc.addObject("Part::Feature", "Plate")
part.Shape = Part.makeBox(80, 50, 20, V(3, 4, 0)).cut(Part.makeBox(30, 50, 8, V(3, 4, 12)))
doc.recompute()
job = PathJob.Create("Job", [part])
doc.recompute()

if not hasattr(job, "Zero"):
    check(not job_zero.reset_zero(job), "without a job zero nothing may happen")
    if errors:
        raise AssertionError("\n".join(errors))
    print()
    print(f"UEBERSPRUNGEN {os.path.basename(__file__)}: this FreeCAD has no job zero", flush=True)
    sys.exit()

use = next(iter(cutter.schnittwerte.values()))[0]
tc = js.controller_ohne_transaktion(doc, job, cutter, use)
tc3 = js.controller_ohne_transaktion(doc, job, chamfer, chamfer.schnittwerte[wz.ALLE][0])
profile = PathProfile.Create("Profile")
profile.ToolController = tc
wall = next(
    f"Face{i + 1}"
    for i, f in enumerate(part.Shape.Faces)
    if abs(f.CenterOfMass.x - 33) < 0.1 and f.BoundBox.XLength < 1e-6
)
contour = ko.lege_an(job, tc, 5.0, 3.0, flaechen=[wall])
top = next(f"Face{i + 1}" for i, f in enumerate(part.Shape.Faces) if f.CenterOfMass.z > 19.9)
side = next(f"Face{i + 1}" for i, f in enumerate(part.Shape.Faces) if f.CenterOfMass.x > 82.9)
edge = eg.lege_an(job, tc3, flaechen=[top])
doc.recompute()
plane = sw.lege_an(job, side)
doc.recompute()

operations = {"contour": contour, "deburr": edge, "profile": profile}
before = {name: coordinates(op) for name, op in operations.items()}
plane_model = FreeCAD.Placement(vr.modell(plane).Placement)
stock = FreeCAD.BoundBox(job.Stock.Shape.BoundBox)
check(job_zero.has_own_operations(job), "operations of the add-on not recognised")
check(not job_zero.reset_zero(job), "a zero at the origin was touched")


def set_origin(x, y, z):
    """What FreeCAD's "Set origin" does (Path/Main/Gui/Job.py, setZero)."""
    old = FreeCAD.Placement(job.Zero.Placement)
    new = FreeCAD.Placement(V(x, y, z), old.Rotation)
    job.Zero.Placement = new
    PathJob.carryOperationsToZero(job, new.inverse().multiply(old))


# --- Move the zero to the upper front left corner of the part ---------------------------------
SHIFT = (3.0, 4.0, 20.0)
timers = []  # without a window no event loop runs the timer of the observer: run it by hand
QtCore.QTimer.singleShot = lambda _delay, call: timers.append(call)
job_zero.observe()
set_origin(*SHIFT)
check(len(timers) == 1, f"the observer noticed the moved zero {len(timers)} times")
for call in timers:
    call()
timers.clear()

check(job_zero.moved_zero(job) is None, "the zero is not at the origin")
model = vr.modell(job).Shape.BoundBox
for got, want, name in ((model.XMin, 0, "X"), (model.YMin, 0, "Y"), (model.ZMax, 0, "Z")):
    check(abs(got - want) < 1e-6, f"model {name}: {got}")
moved = job.Stock.Shape.BoundBox
for axis, shift in zip("XYZ", SHIFT, strict=True):
    for end in ("Min", "Max"):
        away = getattr(stock, axis + end) - shift - getattr(moved, axis + end)
        check(abs(away) < 1e-6, f"stock {axis}{end}: {away} mm off")
for name in ("contour", "deburr"):
    compare(name, before[name], coordinates(operations[name]), SHIFT)
# FreeCAD starts its profile where the outline is nearest to the origin – the outline must be the
# same, its first point need not.
for axis, shift in zip("XYZ", SHIFT, strict=True):
    for end in (min, max):
        old = end(value for name, value in before["profile"] if name == axis)
        new = end(value for name, value in coordinates(profile) if name == axis)
        check(abs(old - shift - new) < 1e-4, f"profile {axis}: {old} -> {new}")
check(vr.modell(plane).Placement.isSame(plane_model, 1e-7), "the swivelled plane moved on the part")
in_base = FreeCAD.Placement(plane.Ebene).multiply(vr.modell(plane).Placement)
check(in_base.isSame(vr.modell(job).Placement, 1e-7), "the plane lost its place in the base job")

sections = pp.abschnitte(job, mit_ebenen=False)
check(len(sections) == 3 and all(s.befehle for s in sections), "operations missing in the program")

# --- One undo step brings back everything the add-on moved --------------------------------------
doc.undo()
for call in timers:
    call()
check(job_zero.moved_zero(job) is not None, "undo did not bring back the moved zero")
check(abs(vr.modell(job).Shape.BoundBox.ZMax - 20.0) < 1e-6, "undo did not bring back the part")

# --- A turned zero: nothing moves, the program leaves the operations out ------------------------
job.Zero.Placement = FreeCAD.Placement(V(3, 4, 20), FreeCAD.Rotation(V(0, 0, 1), 90))
check(not job_zero.reset_zero(job), "a turned zero was reset")
sections = pp.abschnitte(job, mit_ebenen=False)
check(
    sections and not any(s.befehle for s in sections) and all(s.hinweis for s in sections),
    "a turned zero got into the program",
)

if errors:
    raise AssertionError("\n".join(errors))
print()
print("OK", os.path.basename(__file__))
