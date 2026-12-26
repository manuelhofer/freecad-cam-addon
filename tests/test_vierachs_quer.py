# The spiral with the cross axis never cuts into the finished part: a ring of three segments with
# slots between them. The slots reach below the axis, so the tip jumps by up to 30 mm at every
# edge – there a move went up to 0.7 mm into the part (tilted ball), 3 mm with the shank (ball on
# the normal). Every move of finishing (balls, torus and end mill, both options on and off) and of
# roughing without sectors is sampled densely, the tool against the part, measured square to the
# surface. Then keep_off alone at a wall: the foot of the wall stays, a gap beside the path stays
# closed, and a wall nobody can sample is driven over. And roughing a stepped shaft leaves Y alone.
import os
import sys
import time
from dataclasses import replace

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import numpy as np
import Part

from camaddon import fraeserform as ff
from camaddon import sprache
from camaddon import vierachs_bahn as vb
from camaddon import vierachs_huelle as vh
from camaddon import vierachs_quer as vq

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


V = FreeCAD.Vector
sprache.setze_sprache("de")
LAENGS, RADIAL = (0, 0, 1), (1, 0, 0)
ALLOWED = 0.01  # mm – as deep as that a move may lie in the part, measured square to its surface

ring = Part.makeCylinder(30, 8, V(0, 0, -8)).cut(Part.makeCylinder(16, 8, V(0, 0, -8)))
for grad in (45, 165, 285):  # three segments of 90 degrees, slots of 30 degrees between them
    slot = Part.makeBox(60, 60, 8, V(0, 0, -8))
    slot = slot.common(Part.makeCylinder(50, 8, V(0, 0, -8), V(0, 0, 1), 30))
    slot.rotate(V(0, 0, 0), V(0, 0, 1), grad)
    ring = ring.cut(slot)
netz = vh.vernetze(ring, vb.TOLERANZ_SCHLICHTEN)


def too_deep(punkte, geformt, abstand, spacing=0.03):
    """How many moves of the path touch the part, sampled every `spacing` mm with another tool than
    the one they are for: `geformt` is bigger by `abstand` (mm) all round – so much must stay –,
    or smaller, if that is negative: so much of a cut is allowed."""
    p = np.array([(q.a, q.r, q.q, q.phi) for q in punkte])
    cut = np.array([not q.eilgang for q in punkte[1:]])
    von, nach = p[:-1][cut], p[1:][cut]
    weg = np.abs(nach - von)
    reach = np.hypot(np.maximum(np.abs(von[:, 1]), np.abs(nach[:, 1])), 30.0)
    weit = np.hypot(np.hypot(weg[:, 0], weg[:, 2]), np.radians(weg[:, 3]) * reach)
    anzahl = np.maximum(2, np.ceil(weit / spacing)).astype(int)
    k = np.repeat(np.arange(len(von)), anzahl)
    t = (np.arange(len(k)) - np.repeat(np.cumsum(anzahl) - anzahl, anzahl)) / np.repeat(
        anzahl - 1, anzahl
    )
    a, r, q, phi = (von[k] + t[:, None] * (nach[k] - von[k])).T
    richtung = np.radians(np.round(np.mod(phi, 360.0), 3))
    hoehe = vh.je_stellung(netz, LAENGS, RADIAL, geformt, richtung, q, a)
    return len(np.unique(k[hoehe + abstand > r]))


# --- Finishing ------------------------------------------------------------------------------
werte = vb.Schlichtwerte(
    form=ff.kugel(3.0),
    stange_radius=32.0,
    schrittweite=0.8,
    aufmass=0.0,
    a_stange_vorne=1.0,
    a_futter=-30.0,
    querachse=True,
)
start = time.monotonic()
TOOLS = (
    ("ball R3", ff.kugel(3.0), ff.kugel(3.0 - ALLOWED)),
    ("ball R4", ff.kugel(4.0), ff.kugel(4.0 - ALLOWED)),
    ("torus", ff.torus(5.0, 1.0), ff.torus(5.0 - ALLOWED, 1.0 - ALLOWED)),
    ("end mill", ff.scheibe(5.0), ff.scheibe(5.0 - ALLOWED)),
)
for name, form, kleiner in TOOLS:
    for anstellen in (vb.ANSTELLEN_QUER, 0.0) if form.nur_kugel else (0.0,):
        for stetig in (True, False):
            bahn = vb.schlichten(
                netz, LAENGS, RADIAL, replace(werte, form=form, anstellen=anstellen, stetig=stetig)
            )
            saetze = too_deep(bahn.punkte, kleiner, -ALLOWED)
            pruefe(
                saetze == 0,
                f"{name}, tilted {anstellen:g}, C steady {stetig}: {saetze} moves cut into the part",
            )

# --- Roughing: the allowance stays, too -----------------------------------------------------
for stetig in (True, False):
    grob = vb.schruppen(
        netz,
        LAENGS,
        RADIAL,
        vb.Schruppwerte(
            fraeser_radius=6.0,
            stange_radius=32.0,
            zustellung=3.0,
            steigung=4.8,
            aufmass=0.3,
            a_stange_vorne=1.0,
            a_futter=-30.0,
            querachse=True,
            stetig=stetig,
        ),
    )
    # Of the allowance of 0.3 mm the condensed path may use a tenth (schrupp_spiel).
    saetze = too_deep(grob.punkte, ff.scheibe(6.0 + 0.26), 0.26)
    pruefe(saetze == 0, f"roughing, C steady {stetig}: {saetze} moves cut into the allowance")
dauer = time.monotonic() - start

# --- Roughing a plain stepped shaft: Y as good as still --------------------------------------
# Along the spiral the envelope climbs at the shoulder in the steps of its raster; taken for a
# slope round the part, they made Y swing out and back 561 times, 569 mm in all, up to 4.5 mm.
# What is left (8 times, 3 mm) sits at the very front of the bar and right at the shoulder.
shaft = Part.makeCylinder(30, 40, V(0, 0, -80)).fuse(Part.makeCylinder(20, 40, V(0, 0, -40)))
wave = vb.schruppen(
    vh.vernetze(shaft.removeSplitter()),
    LAENGS,
    RADIAL,
    vb.Schruppwerte(
        fraeser_radius=6.0,
        stange_radius=35.0,
        zustellung=3.0,
        steigung=4.8,
        aufmass=0.3,
        a_stange_vorne=1.0,
        a_futter=-100.0,
        querachse=True,
    ),
)
y = np.array([p.q for p in wave.punkte])
turns = int(np.sum((np.diff(y)[1:] * np.diff(y)[:-1] < 0) & (np.abs(np.diff(y)[1:]) > 0.05)))
travel, out = float(np.abs(np.diff(y)).sum()), float(np.abs(y).max())
print(f"stepped shaft: Y turns back {turns} times, {travel:.1f} mm in all, at most {out:.2f} mm")
pruefe(turns < 20, f"shaft: Y turns back {turns} times")
pruefe(travel < 10.0 and out < 0.2, f"shaft: Y goes {travel:.1f} mm, out to {out:.2f} mm")


# --- keep_off alone: a wall at q = 1, 10 mm high --------------------------------------------
def wall(a, q, psi):  # noqa: ARG001
    return np.where(np.asarray(q) >= 1.0, 10.0, 0.0)


def path(q, x, free=(False, False)):
    q, x = np.array(q, dtype=float), np.array(x, dtype=float)
    a, x, q, _psi, free = vq.keep_off(
        np.zeros(len(q)), x, q, np.zeros(len(q)), free, 3.0, True, wall, wall
    )
    return q, x, free


q, x, _free = path((0.0, 2.0), (0.0, 10.0))
beim_fuss = float(np.interp(1.0 - 2 * vq.CHECK_JUMP, q, x))
pruefe(float(np.interp(1.0, q, x)) >= 10.0 - 1e-9, f"wall: not over it at its edge: {q} {x}")
pruefe(beim_fuss < 0.1, f"wall: at its foot {beim_fuss:.2f} mm stay")
q, x, frei = path((0.0, 2.0), (0.0, 10.0), (False, True))
pruefe(bool(frei[1:].all()), "a move through air is no longer free after the check")
pruefe(len(q) == 3, f"through air no point goes down to the foot of the wall: {q} {x}")
q, x, _free = path((0.0, 0.5), (0.0, 0.0))
pruefe(len(q) == 2, "a good path got points")
q, x, _free = path((0.0, 2.0), (5.0, 10.0))
pruefe(float(np.min(x)) >= 5.0, f"below the path a gap opened: {x}")

# What cannot be settled goes over the part: an envelope that is higher at every point asked for.
asked = [0]


def growing(a, q, psi):  # noqa: ARG001
    asked[0] += 1
    return np.where((np.asarray(q) > 0.0) & (np.asarray(q) < 2.0), 1.0 + 0.01 * asked[0], 0.0)


a, x, q, psi, _free = vq.keep_off(
    np.zeros(2), np.zeros(2), np.array([0.0, 2.0]), np.zeros(2), (False, False), 3.0, True,
    growing, lambda a, q, psi: np.zeros(len(a)),
)  # fmt: skip
pruefe(len(q) >= 4 and float(np.max(x)) > 1.0, f"what never fits is not driven over: {q} {x}")

print(f"{dauer:.1f} s")
pruefe(dauer < 120.0, f"too slow: {dauer:.1f} s")
if fehler:
    raise AssertionError("\n".join(fehler))
print()  # FreeCADCmd 1.1.3 schreibt Fortschritt ohne Zeilenende davor
print("OK", os.path.basename(__file__))
