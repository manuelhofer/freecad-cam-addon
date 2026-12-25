# Checks machining around the part without the Y axis (C turns, X follows) on small turned parts
# whose cross-section can be calculated: the tool against the densely sampled outline, also
# between the points of the path.
# 1. Where the part rises towards its ends (cone, collar) the tool passes in front of and behind
#    it at the height exactly at the end: finishing as a spiral, in rows over chosen faces and in
#    lines along, plus roughing and finishing a helical groove with a collar at both ends. Where the
#    groove is open the tool runs out at its depth. Chosen faces all the way round: the rotary axis
#    turns in one direction only; where the spiral begins over the part it plunges at that feed.
# 2. Finishing a shaft with a step: a few moves per turn instead of one every 1–2°, and lines
#    along do not cut into the edge of the step – nor does the spiral between the fewer points.
# 3. Roughing a flat between two shoulders, later layers only where needed: rows right up to both
#    shoulders. With only the flat chosen, no layer drives where the one before already stood at the
#    height of the part.
import math
import os
import sys
from dataclasses import replace

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import numpy as np
import Part

from camaddon import fraeserform as ff
from camaddon import vierachs_bahn as vb
from camaddon import vierachs_flaechen as vf
from camaddon import vierachs_huelle as vh
from camaddon import vierachs_wendel as vw

errors = []


def check(condition, text):
    if not condition:
        errors.append(text)
        print("FEHLER:", ascii(text))


V = FreeCAD.Vector
ALONG, RADIAL = (0, 0, 1), (1, 0, 0)


def outline(corners, step=0.002):
    """Points (a, r) densely on the outline [(a, r), …] of a turned part."""
    parts = []
    for (a1, r1), (a2, r2) in zip(corners, corners[1:], strict=False):
        t = np.linspace(0.0, 1.0, max(2, int(math.hypot(a2 - a1, r2 - r1) / step) + 1))
        parts.append(np.column_stack([a1 + t * (a2 - a1), r1 + t * (r2 - r1)]))
    return np.concatenate(parts)


def feed_positions(path, up_to=math.inf, step=0.05):
    """The tip (a, r) every `step` mm along and every 0.5° of the feed moves of `path`, as far as
    C has turned less than `up_to` degrees."""
    a, r = [], []
    for start, end in zip(path.punkte, path.punkte[1:], strict=False):
        if end.eilgang or end.eintauchen or abs(end.phi - path.punkte[1].phi) > up_to:
            continue
        way = math.hypot(end.a - start.a, end.r - start.r)
        t = np.linspace(
            0.0, 1.0, 1 + max(1, math.ceil(way / step), int(abs(end.phi - start.phi) * 2))
        )
        a.append(start.a + t * (end.a - start.a))
        r.append(start.r + t * (end.r - start.r))
    return np.concatenate(a), np.concatenate(r)


def gouge(path, points, form, up_to=math.inf):
    """(depth in mm, a) – how deep the tool on `path` cuts into the turned part with the outline
    `points` (negative: how far it stays away). Seen along the tool axis, over the axis of the
    part – that is where a turned part is highest."""
    a, r = feed_positions(path, up_to)
    seen = np.unique(np.round(np.column_stack([a, r]), 4), axis=0)
    order = np.argsort(points[:, 0], kind="stable")
    along, high = points[order, 0], points[order, 1]
    worst, where = -math.inf, 0.0
    for stelle, tip in seen:
        i, j = np.searchsorted(along, [stelle - form.radius, stelle + form.radius])
        if i < j:
            beside = np.minimum(np.abs(along[i:j] - stelle), form.radius)
            deep = float(np.max(high[i:j] - form.hoehe(beside))) - tip
            if deep > worst:
                worst, where = deep, float(stelle)
    return worst, where


# --- 1. The part rises towards both ends ------------------------------------------------------
# Ø 40, at both ends a cone up to Ø 60 over 5 mm. The depth in front of and behind the part came
# from the last turn inside the part instead of its end: up to 0.077 mm too deep.
CORNERS = [(0.0, 0.0), (0.0, 30.0), (-5.0, 20.0), (-35.13, 20.0), (-40.13, 30.0), (-40.13, 0.0)]
dumbbell = Part.makePolygon([V(r, 0, a) for a, r in [*CORNERS, CORNERS[0]]])
dumbbell = Part.Face(dumbbell).revolve(V(0, 0, 0), V(0, 0, 1), 360)
points = outline(CORNERS)
mesh = vh.vernetze(dumbbell, vb.TOLERANZ_SCHLICHTEN)
ball = ff.kugel(3.0)
values = vb.Schlichtwerte(ball, 35.0, 0.7, 0.0, 1.0, -60.0)
a_view, phi_view = vf.raster_a(-46.0, 5.0), vh.raster_phi()
view = vf.sicht(vf.vernetze(dumbbell), ALONG, RADIAL, a_view, phi_view)
region = vf.bereich(view, vf.mantelflaechen(view), ball.radius)
# Rows back and forth where the chosen faces do not go all the way round: here 40° are missing –
# and only on the front half, so that rows and full rings meet.
gap, half = region.drin.copy(), region.drin.copy()
missing = np.abs(np.degrees(phi_view) - 180.0) < 20.0
gap[:, missing] = False
half[np.ix_(a_view > -20.0, missing)] = False
finished = {
    "Spirale": vb.schlichten(mesh, ALONG, RADIAL, values),
    "Alle Flächen": vb.schlichten(mesh, ALONG, RADIAL, replace(values, bereich=region)),
    "Zeilen": vb.schlichten(
        mesh, ALONG, RADIAL, replace(values, bereich=replace(region, drin=gap))
    ),
    "Halb": vb.schlichten(mesh, ALONG, RADIAL, replace(values, bereich=replace(region, drin=half))),
}
for name, path in finished.items():
    deep, where = gouge(path, points, ball)
    print(ascii(f"{name}: {deep:+.4f} mm bei a {where:.2f}, {len(path.punkte)} Punkte"))
    check(deep <= 1e-3, f"{name}: {deep:.4f} mm ins Teil bei a {where:.2f}")


def turns_back(path, behind=math.inf):
    """How often the rotary axis turns against the direction of the spiral between two feed moves
    without lifting – only up to `behind` along the axis."""
    way = math.copysign(1.0, finished["Spirale"].punkte[-1].phi)
    return sum(
        not end.eilgang and not start.eilgang and way * (end.phi - start.phi) < -1e-6
        for start, end in zip(path.punkte, path.punkte[1:], strict=False)
        if max(start.a, end.a) < behind
    )


def first_down(path):
    """The first feed move straight down of `path`."""
    return next(
        end
        for start, end in zip(path.punkte, path.punkte[1:], strict=False)
        if not end.eilgang and end.r < start.r and end.a == start.a and end.phi == start.phi
    )


# Only the waist of the dumbbell chosen, or only a piece along: the spiral begins over the part
# (a shoulder in front of it) and goes down at the plunge feed. In front of the part it is air.
waist = np.where((a_view > -30.0) & (a_view < -10.0))[0]
drin = np.zeros_like(region.drin)
drin[waist] = True
inside = {
    "Mitte": replace(values, bereich=replace(region, drin=drin)),
    "Stück": replace(values, laengs_bereich=(-30.0, -10.0)),
}
for name, chosen in inside.items():
    path = vb.schlichten(mesh, ALONG, RADIAL, chosen)
    down = first_down(path)
    print(ascii(f"{name}: hinab bei a {down.a:.2f} auf r {down.r:.2f}, {down.eintauchen}"))
    check(-10.5 < down.a < -9.5 and down.r < 21.0, f"{name}: beginnt bei a {down.a:.2f}")
    check(down.eintauchen, f"{name}: mit dem Schnittvorschub senkrecht ins Teil")
    check(turns_back(path) == 0, f"{name}: {turns_back(path)} Sätze zurück")
    deep, where = gouge(path, points, ball)
    check(deep <= 1e-3, f"{name}: {deep:.4f} mm ins Teil bei a {where:.2f}")
check(not first_down(finished["Spirale"]).eintauchen, "Spirale: taucht vor dem Teil ein")
check(first_down(finished["Alle Flächen"]).eintauchen, "Alle Flächen: Schnittvorschub hinab")
# Chosen faces all the way round: one spiral in one direction instead of back and forth. Partly
# round: the full rings in the direction of the spiral, the other rows back and forth.
rough_all = vb.Schruppwerte(6.0, 35.0, 5.0, 4.0, 0.3, 1.0, -60.0, bereich=region)
roughed = vb.schruppen(vh.vernetze(dumbbell), ALONG, RADIAL, rough_all)
counts = {name: turns_back(path) for name, path in finished.items()}
counts["Halb, Ringe"] = turns_back(finished["Halb"], -21.0)
print(ascii(f"Zurückgedreht: {counts}"))
check(counts["Alle Flächen"] == 0, f"alle Flächen: {counts['Alle Flächen']} Sätze zurück")
check(counts["Halb, Ringe"] == 0, f"Ringe: {counts['Halb, Ringe']} Sätze zurück")
check(counts["Zeilen"] > 0 and counts["Halb"] > 0, "Zeilen fahren nicht mehr hin und her")
# Roughing: only the ramps into the material go back and forth.
ways = [
    end.phi - start.phi
    for start, end in zip(roughed.punkte, roughed.punkte[1:], strict=False)
    if not end.eilgang
]
back = 100.0 * min(-sum(x for x in ways if x < 0), sum(x for x in ways if x > 0))
back /= sum(abs(x) for x in ways)
print(ascii(f"Schruppen, alle Flächen: {back:.1f} % des Drehwegs zurück"))
check(back < 10.0, f"Schruppen, alle Flächen: {back:.1f} % des Drehwegs zurück")
# Lines along: in front of and behind the part exactly at the height of its end.
lines = vb.schlichten(mesh, ALONG, RADIAL, replace(values, muster=vb.LINIEN))
beyond = [p for p in lines.punkte if not p.eilgang and not -40.13 < p.a < 0.0]
low = min(p.r for p in beyond)
check(low >= 30.0, f"Linien: neben dem Teil bis r {low:.4f} statt 30")

# A helical groove on Ø 60, pitch 40, 6 deep, with a collar of 5 mm at the front and the back:
# Beyond the part the tool ran at the depth of the groove one pitch further in – 6 mm through the
# collar.
a_grid, phi_grid = vh.raster_a(-60.0, 0.0, 0.5), np.radians(np.arange(0.0, 360.0, 2.0))
A, PHI = np.meshgrid(a_grid, phi_grid, indexing="ij")
off = (A - 40.0 * PHI / (2 * math.pi) + 20.0) % 40.0 - 20.0
R = np.where((np.abs(off) < 7.0) & (A < -5.0) & (A > -55.0), 24.0, 30.0)
grid = np.column_stack([(R * np.cos(PHI)).ravel(), (R * np.sin(PHI)).ravel(), A.ravel()])
n_a, n_phi = A.shape
i, j = np.meshgrid(np.arange(n_a - 1), np.arange(n_phi), indexing="ij")
p00, p01 = i * n_phi + j, i * n_phi + (j + 1) % n_phi
triangles = np.concatenate(
    [
        np.stack([p00, p01, p00 + n_phi], axis=-1).reshape(-1, 3),
        np.stack([p01, p01 + n_phi, p00 + n_phi], axis=-1).reshape(-1, 3),
    ]
)
grooved = vh.Netz(grid, triangles, 0.005)
groove = vw.Wendel(steigung=40.0, a0=0.0, gaenge=1, breite=14.0, tiefe=6.0, r_aussen=30.0)
milled = {
    "geschlichtet": vb.schlichten(
        grooved, ALONG, RADIAL, replace(values, muster=vb.WENDEL, wendel=groove, stange_radius=30.0)
    ),
    "geschruppt": vb.schruppen(
        grooved, ALONG, RADIAL, vb.Schruppwerte(5.0, 30.0, 2.0, 4.0, 0.3, 1.0, -80.0, wendel=groove)
    ),
}
for name, path in milled.items():
    beyond = [p.r for p in path.punkte if not p.eilgang and not -60.0 < p.a < 0.0]
    in_groove = min(p.r for p in path.punkte if not p.eilgang)
    print(
        ascii(f"Wendelnut {name}: tiefste Spitze {in_groove:.2f}, neben dem Teil {min(beyond):.2f}")
    )
    check(in_groove < 25.0, f"Wendelnut {name}: nur bis r {in_groove:.2f}")
    check(min(beyond) >= 30.0, f"Wendelnut {name}: r {min(beyond):.3f} am Bund statt 30")
# Without the collars the groove is open at both ends: There the tool runs out at its depth – raised
# to the height of the end at the angle of the moment it left 3 mm of the groove.
R = np.where(np.abs(off) < 7.0, 24.0, 30.0)
grid = np.column_stack([(R * np.cos(PHI)).ravel(), (R * np.sin(PHI)).ravel(), A.ravel()])
path = vb.schlichten(
    vh.Netz(grid, triangles, 0.005),
    ALONG,
    RADIAL,
    replace(values, muster=vb.WENDEL, wendel=groove, stange_radius=30.0, a_futter=-80.0),
)
a, r = feed_positions(path)
for end, beyond in (("vorn", a - 0.0), ("hinten", -60.0 - a)):
    near = (beyond > 0.5) & (beyond < 2.0)
    deepest, high = r[near].min(), np.median(r[near])
    print(ascii(f"Wendelnut offen, {end} aus dem Teil: Spitze {deepest:.2f}, Mitte {high:.2f}"))
    check(high < 24.1, f"Wendelnut offen: {end} hebt der Fräser auf r {high:.2f}")

# --- 2. A shaft with a step: few moves, and never into the part ---------------------------------
# Ø 60 with a step to Ø 40. The hull follows the facets of the mesh by ±0.0004 mm; merged without
# any play a move stayed every 1–2° (58000 points here). Along, the straight line between two points
# 0.25 mm apart cut 0.037 mm into the edge of the step.
STEP = [(0.0, 0.0), (0.0, 20.0), (-20.0, 20.0), (-20.0, 30.0), (-40.0, 30.0), (-40.0, 0.0)]
stepped = Part.Face(Part.makePolygon([V(r, 0, a) for a, r in [*STEP, STEP[0]]]))
stepped = stepped.revolve(V(0, 0, 0), V(0, 0, 1), 360)
step_points = outline(STEP)
step_mesh = vh.vernetze(stepped, vb.TOLERANZ_SCHLICHTEN)
spiral = vb.schlichten(step_mesh, ALONG, RADIAL, replace(values, schrittweite=0.35))
deep, where = gouge(spiral, step_points, ball)
turns = spiral.umdrehungen
print(
    ascii(f"Absatz, Spirale: {deep:+.4f} mm, {len(spiral.punkte)} Punkte, {turns:.0f} Umdrehungen")
)
check(len(spiral.punkte) < 15 * turns, f"Absatz: {len(spiral.punkte)} Punkte in {turns:.0f} Umdr.")
check(deep <= 1e-3, f"Absatz, Spirale: {deep:.4f} mm ins Teil bei a {where:.2f}")
high = max(p.r for p in spiral.punkte if not p.eilgang and -39.0 < p.a < -24.0)
check(high < 30.0 + 0.005 + 0.004, f"Absatz, Spirale: bis {high - 30.0:.4f} mm über Ø 60")
lines = vb.schlichten(
    step_mesh, ALONG, RADIAL, replace(values, schrittweite=0.35, muster=vb.LINIEN)
)
deep, where = gouge(lines, step_points, ball, up_to=5.0)
print(ascii(f"Absatz, Linien: {deep:+.4f} mm bei a {where:.2f}, {len(lines.punkte)} Punkte"))
check(deep <= 1e-3, f"Absatz, Linien: {deep:.4f} mm ins Teil bei a {where:.2f}")

# --- 3. Roughing a flat between two shoulders -----------------------------------------------------
# Ø 60 with a flat at 21 mm from a -20 to -60, end mill Ø 12, stock allowance 0.3: The middle of the
# tool may go from -26.3 to -53.7. The rows were spaced from the front of the whole layer, the
# front one in the flat lay at -30.4: a strip of up to 8 mm height stayed there.
flat = Part.makeCylinder(30, 80, V(0, 0, -80)).cut(Part.makeBox(40, 80, 40, V(21, -40, -60)))
flat_mesh = vh.vernetze(flat)
rough = vb.Schruppwerte(6.0, 35.0, 2.0, 4.8, 0.3, 1.0, -120.0, ueberlauf=0.0, nur_noetig=True)
path = vb.schruppen(flat_mesh, ALONG, RADIAL, rough)
layers = {}
for p in path.punkte:
    if not p.eilgang and 21.29 < p.r < 29.0 and -60.0 < p.a < -20.0:
        layers.setdefault(35.0 - 2.0 * math.ceil((35.0 - p.r) / 2.0 - 1e-6), []).append(p.a)
for layer, stellen in sorted(layers.items()):
    print(ascii(f"Abflachung, Lage {layer:g}: a {min(stellen):.2f} bis {max(stellen):.2f}"))
    check(max(stellen) > -26.3 - 1.3, f"Abflachung, Lage {layer:g}: vorn nur {max(stellen):.2f}")
    check(min(stellen) < -53.7 + 0.6, f"Abflachung, Lage {layer:g}: hinten {min(stellen):.2f}")
    check(min(stellen) > -53.71 and max(stellen) < -26.29, f"Lage {layer:g}: in der Schulter")
check(len(layers) >= 3, f"Abflachung: nur {len(layers)} Lagen")


def nothing_to_cut(path, top, step):
    """Share of the feed path (%) where the tool stands above the depth of the layer before – the
    part held it at the same height there already."""
    below, total, idle = top, 0.0, 0.0
    for start, end in zip(path.punkte, path.punkte[1:], strict=False):
        if end.eilgang:
            continue
        below = min(below, end.r)
        layer = math.ceil((top - below) / step - 1e-6)
        r = 0.5 * (start.r + end.r)
        way = math.hypot(end.a - start.a, r * math.radians(end.phi - start.phi))
        total += way
        idle += way if r > top - (layer - 1) * step + 0.01 else 0.0
    return 100.0 * idle / total


a_grid, phi_grid = vf.raster_a(-87.0, 8.0), vh.raster_phi()
view = vf.sicht(vf.vernetze(flat), ALONG, RADIAL, a_grid, phi_grid)
chosen = [
    i
    for i, face in enumerate(flat.Faces)
    if isinstance(face.Surface, Part.Plane) and (face.CenterOfMass - V(21, 0, -40)).Length < 1e-3
]
region = vf.bereich(view, chosen, 6.0)
for climb in (False, True):
    path = vb.schruppen(
        flat_mesh, ALONG, RADIAL, replace(rough, bereich=region, nur_gleichlauf=climb)
    )
    idle = nothing_to_cut(path, 35.0, 2.0)
    deepest = min(p.r for p in path.punkte if not p.eilgang)
    print(ascii(f"Abflachung gewählt, nur Gleichlauf {climb}: {idle:.1f} % ohne Material"))
    check(len(chosen) == 1 and deepest < 21.5, f"Abflachung gewählt: nur bis r {deepest:.2f}")
    check(idle < 10.0, f"Abflachung gewählt: {idle:.1f} % des Wegs ohne Material")

if errors:
    print(f"{len(errors)} Fehler", flush=True)  # freecadcmd drops what is still buffered
    sys.exit(1)
print("OK test_vierachs_umfang")
