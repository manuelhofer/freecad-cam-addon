# Contour in pockets with islands and slots (2026-12-26), three things:
# - The pass along the pocket wall ends at an island that stands too close. Where it should have begun
#   the cutter had no room to go down – and the whole pass was dropped, without a word after clearing:
#   the pocket wall stayed unfinished all around. Now it begins at the next place that is clear, or
#   once the passes around the island have made room, and only the piece before is left.
# - Walls the cutter cannot reach (a slot narrower than the cutter), walls next to the selected ones and
#   the edges between them were taken out of the part the path keeps clear of: up to 5.9 mm into it.
# - What stays unfinished is said; "nothing left to do" only where nothing is left.
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import FreeCAD
import numpy as np
import Part
import Path.Main.Job as PathJob

from camaddon import fraeserform as ff
from camaddon import kontur as ko
from camaddon import kontur_bahn as kb
from camaddon import materialstand as mst
from camaddon import pruefstand as ps
from camaddon import raeumen as ra
from camaddon import sprache
from camaddon import werkzeuge as wz

V = FreeCAD.Vector
sprache.setze_sprache("de")
fehler = []
form = ff.von_werkzeug(wz.standardwerkzeug())
r = float(form.radius)
OBEN = 20.0


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)
        print("FAILED:", ascii(text))


def prisma(punkte, z):
    rand = [V(x, y, z) for x, y in punkte]
    return Part.Face(Part.makePolygon([*rand, rand[0]])).extrude(V(0, 0, OBEN - z))


def kasten(x, y, breite, tiefe, z, bis=OBEN):
    return Part.makeBox(breite, tiefe, bis - z, V(x, y, z))


def job_mit(koerper):
    doc = FreeCAD.newDocument("Anfang")
    teil = doc.addObject("Part::Feature", "Teil")
    teil.Shape = koerper.removeSplitter()
    doc.recompute()
    job = PathJob.Create("Job", [teil])
    for seite in ("ExtXneg", "ExtXpos", "ExtYneg", "ExtYpos", "ExtZneg", "ExtZpos"):
        setattr(job.Stock, seite, 0.0)
    doc.recompute()
    return job, job.Model.Group[0].Shape


def waende(shape, z, wahl=lambda b: True):
    return [
        f"Face{i + 1}"
        for i, f in enumerate(shape.Faces)
        if kb.ist_wand(f) and f.BoundBox.ZMin > z - 0.1 and wahl(f.BoundBox)
    ]


def kontur(job, namen, stand, **weiter):
    return ko.bahn_fuer(
        job, job.Model.Group, form, 25.0, 1.5, 0.3, True, namen, schneidenlaenge=26.0,
        eintauchwinkel=5.0, stand=stand, **weiter,
    )  # fmt: skip


def ins_volle(bahn, stand):
    """How much (mm) stands under the inner half of the face where it goes straight down or rapid."""
    feld, tiefste = kb._eigener_stand(stand), 0.0
    for a, b in zip(bahn.punkte, bahn.punkte[1:], strict=False):
        if b.eilgang or (math.hypot(b.x - a.x, b.y - a.y) < 1e-6 and b.z < a.z):
            tiefste = max(tiefste, feld.hoechste_bei(b.x, b.y, r / 2) - b.z)
        kb._abtragen(feld, [a, b], form)
    return tiefste


def einschnitt(bahn, shape):
    b = shape.BoundBox
    lauf = ps.Bahnlauf(bahn.punkte, 902.0, 270.0)
    grenzen = (b.XMin, b.XMax, b.YMin, b.YMax)
    return -ps.messen([lauf], shape, grenzen, OBEN, form, 1.5, 25.0, raster=0.25).einschnitt


def ungeschlichtet(bahn, x, y, breite, tiefe, z):
    """The share of the pocket's walls the cutter does not touch at the bottom."""
    n = np.arange(0.25, 1000.0, 0.5)
    lang, quer = n[n < breite], n[n < tiefe]
    qx = np.concatenate([x + lang, x + lang, 0 * quer + x, 0 * quer + x + breite])
    qy = np.concatenate([0 * lang + y, 0 * lang + y + tiefe, y + quer, y + quer])
    unten = [
        ([a.x, b.x], [a.y, b.y])
        for a, b in zip(bahn.punkte, bahn.punkte[1:], strict=False)
        if not b.eilgang and b.bogen is None and max(a.z, b.z) < z + 0.01
    ]
    return float((~kb._nah_an(qx, qy, kb._strecken(unten), r + 0.02)).mean())


# --- An island close to the wall ---------------------------------------------------------------------
# (the largest share of the pocket's walls left: beside the island and in its corners it cannot be 0)
X, Y, L, B, Z = 15.0, 10.0, 86.0, 36.0, 6.0
inseln = {
    "round": (Part.makeCylinder(9.0, 14.0, V(45, 28, Z)), 0.4),
    "triangle": (prisma([(42.5, 27.2), (23.5, 36.3), (25.2, 15.3)], Z), 0.45),
    "block": (kasten(23, 21, 16, 12, Z), 0.42),
}
for name, (insel, hoechstens) in inseln.items():
    job, shape = job_mit(Part.makeBox(140, 90, OBEN).cut(kasten(X, Y, L, B, Z).cut(insel)))
    namen = waende(shape, Z)
    boden = [
        f"Face{i + 1}"
        for i, f in enumerate(shape.Faces)
        if f.BoundBox.ZLength < 1e-6 and abs(f.BoundBox.ZMin - Z) < 1e-6
    ]
    voll = mst.fuer(job)
    raeumen = ra.bahn_fuer(
        job, job.Model.Group, form, 14.0, 1.5, 0.3, boden, variante="ringe",
        schneidenlaenge=26.0, stand=voll,
    )  # fmt: skip
    geraeumt = mst.mit_bahn(voll, "Räumen", raeumen.punkte, form)
    for was, stand, breite in (("alone", voll, 0.0), ("after clearing", geraeumt, 0.3)):
        was = f"{name}, {was}"
        try:
            bahn = kontur(job, namen, stand, breite=breite)
        except ValueError as f:
            pruefe(False, f"{was}: {f}")
            continue
        fehlt = ungeschlichtet(bahn, X, Y, L, B, Z)
        tief, ins_teil = ins_volle(bahn, stand), einschnitt(bahn, shape)
        pruefe(fehlt < hoechstens, f"{was}: {fehlt:.0%} of the pocket's walls not finished")
        pruefe(tief < 0.1, f"{was}: straight down {tief:.1f} mm into solid material")
        pruefe(ins_teil < ps.EINSCHNITT_ZULAESSIG, f"{was}: cuts {ins_teil:.2f} mm deep")
        satz = ko.nicht_ueberall(bahn)
        pruefe("kommt dieser Fräser" in satz, f"{was}: says {satz!r}")
        print(was, f"not finished {fehlt:.0%}", "passes", bahn.bahnen, "left out", bahn.ausgelassen)

# --- With a width but without the material state: until 2026-12-26 it crashed where it had no room -------
bahn = kontur(job, namen, None, breite=5.0)
pruefe(bahn.bahnen > 0, f"width 5, no material state: {bahn.bahnen} passes")

# --- Without an island nothing is said ------------------------------------------------------------------
job, shape = job_mit(Part.makeBox(140, 90, OBEN).cut(kasten(X, Y, L, B, Z)))
bahn = kontur(job, waende(shape, Z), mst.fuer(job))
pruefe(ko.nicht_ueberall(bahn) == "", f"plain pocket: says {ko.nicht_ueberall(bahn)!r}")
nachher = mst.mit_bahn(mst.fuer(job), "Kontur", bahn.punkte, form)
try:
    satz = ko.nicht_ueberall(kontur(job, waende(shape, Z), nachher, breite=0.3))
except mst.SchonWeg:
    satz = ""
pruefe(satz == "", f"plain pocket, a second time: says {satz!r}")

# --- Nothing fits in: that is not "nothing left to do" ------------------------------------------------
job, shape = job_mit(
    Part.makeBox(140, 90, OBEN)
    .cut(Part.makeCylinder(6.3, 14, V(20, 20, Z)))
    .cut(kasten(60, 20, 40, 40, Z))
)
bohrung = [n for n in waende(shape, Z) if isinstance(shape.getElement(n).Surface, Part.Cylinder)]
plan = mst.mit_bahn(
    mst.fuer(job), "Planfräsen",
    [kb.bn.Punkt(True, -9, 20, 30), kb.bn.Punkt(False, -9, 20, 19), kb.bn.Punkt(False, 50, 20, 19)],
    ff.scheibe(8.0),
)  # fmt: skip
try:
    kontur(job, bohrung, plan)
except mst.SchonWeg as f:
    pruefe(False, f"bore in solid material: {f}")
except ValueError as f:
    pruefe("zu eng" in str(f), f"bore in solid material: {f}")
else:
    pruefe(False, "bore in solid material: goes in")

# --- Not into the part ----------------------------------------------------------------------------------
block = Part.makeBox(140, 90, OBEN)
tasche = kasten(20, 20, 70, 40, 11)
ecke = kasten(20, 20, 50, 40, Z)  # with a step on the left, cut across its edge


def an(achse, wert):
    return lambda b: (
        getattr(b, f"{achse}Length") < 0.01 and abs(getattr(b, f"{achse}Min") - wert) < 0.01
    )


sechseck = [
    (71.808, 24.4703), (74.1753, 15.8844), (82.7945, 13.6416), (89.0465, 19.9847),
    (86.6791, 28.5706), (78.0599, 30.8134),
]  # fmt: skip
fuenfeck = [
    (75.0333, 27.6921),
    (81.6944, 30.8419),
    (80.7571, 38.1503),
    (73.5167, 39.5173),
    (69.9792, 33.0538),
]
schlitz = kasten(15, 10, 80.18, 37.01, Z).cut(prisma(sechseck, Z))
schlitz = schlitz.cut(prisma(fuenfeck, Z).common(kasten(0, 0, 140, 90, Z, 11)))
schlitz = schlitz.cut(
    prisma([(73.4325, 25.3553), (72.5712, 40.9983), (56.9283, 40.1369), (57.7896, 24.494)], Z)
).fuse(kasten(77.5549, -1, 13.9981, 92, Z))
teile = [
    ("slot 3 along the wall", tasche.fuse(kasten(87, 20, 3, 40, 6)), None),
    ("slot 5 along the wall", tasche.fuse(kasten(85, 20, 5, 40, 6)), None),
    ("three islands and a slot", schlitz, None),
    ("step, only the walls left and right", ecke.fuse(kasten(-2, -2, 30, 94, 12)),
     (an("X", 20), an("X", 28), an("X", 70))),
]  # fmt: skip
for name, luft, wahl in teile:
    job, shape = job_mit(block.cut(luft))
    namen = waende(shape, Z, lambda b, w=wahl: w is None or any(f(b) for f in w))
    voll = mst.fuer(job)
    for was, breite in (("alone", 0.0), ("width 0.3", 0.3)):
        stand = voll if breite <= 0 else None
        tief = einschnitt(kontur(job, namen, stand, breite=breite), shape)
        pruefe(tief < ps.EINSCHNITT_ZULAESSIG, f"{name}, {was}: cuts {tief:.2f} mm deep")
        print(name, was, "cuts", round(tief, 2))

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
