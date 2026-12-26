# SPDX-License-Identifier: LGPL-2.1-or-later
"""Where the cutter stands while it breaks an ordinary outside edge (“Rundum entgraten”).

Until 0.463 the tip stood exactly over the edge and only sank deeper. That is wrong for both kinds
of cutter: the flat tip of a chamfer mill cut its own radius too far into the face it stood on
(tip Ø 1, chamfer 0.4: 0.88 mm), and a ball only grazed the wall of a right-angled edge and took
nothing off the other face. Here the cutter stands beside the edge, on the free side:

- Chamfer mill (cone_poses): the flank does the work, never the tip. The chamfer plane has to lie
  between the two faces, and the edge has to stand above the tip by RAND_TIEFER.
- Ball (ball_poses): its centre stands in front of the edge between the two face normals, as at
  the rims of cross bores (vierachs_entgratbahn._rand_abstand).

Beside an edge that runs around the part means along the bar. Beside an edge that runs along the
bar means turning the rotary axis a little further; that also leans the faces the wrong way, so
at a blunt edge (a flat on a shaft, a hexagon) the chamfer mill needs the cross axis (Y). The wider side of the chamfer is as wide as asked for, the other never wider.

free_poses() then asks the envelope of the whole part whether anything but the edge is in the
way: above the chamfer, below it (the floor of a shallow step), or hit before the edge. Such a
point is left out – the finished part is never damaged.

Frame of every array: (along the bar, u, v) as in vierachs_huelle.rahmen; angles in rad.
Runs without the user interface.
"""

import functools
import math
from dataclasses import dataclass

import numpy as np

from . import fraeserform as ff
from . import vierachs_bahn as vb
from . import vierachs_huelle as vh

DEEPER = (0.5, 0.25)  # mm – the chamfer starts this far above the end of the cone (first that fits)
TURN_STEP = 5.0  # degrees – with the cross axis: how far the rotary axis is turned per try
TURN_MAX = 80.0
SHARES = (0.5, 0.35, 0.2)  # ball: the centre this share of the way between the face normals
WORTH = (
    0.1  # a lopsided chamfer replaces an even one only when it reaches this much more of the edge
)
NARROWEST = 0.3  # ball: the narrower side is at least this share of the asked width
EVEN = (
    0.4  # chamfer mill: first a chamfer about in the middle – this share of the bend to each face
)
MARGIN = math.radians(15.0)  # … then any that keeps this angle to both faces (or a quarter)
SHADOW = 0.05  # mm – the first contact may be this much above the edge (meshing)
GAP = 5.0  # the check above the chamfer starts this many mesh tolerances away from it
BELOW = 0.6  # the check below it covers this share of the height from the tip to the cut
_EPS = 1e-9


@dataclass
class Edges:
    """All points of all edges at once (k = one point)."""

    point: np.ndarray  # (k, 3)
    n1: np.ndarray  # (k, 3) normal of the first face, into the air
    n2: np.ndarray
    phi: np.ndarray  # rad – the direction of the point
    r: np.ndarray  # mm – its distance from the axis

    def __post_init__(self):
        cross = np.cross(self.n1, self.n2)
        size = np.linalg.norm(cross, axis=1)
        with np.errstate(invalid="ignore", divide="ignore"):
            self.along = cross / size[:, None]  # the edge; from n1 to n2 it turns positively
        self.bend = np.arctan2(size, _dot(self.n1, self.n2))
        self.away1 = np.cross(self.n1, self.along)  # in the first face, away from the edge
        self.away2 = np.cross(self.along, self.n2)

    def take(self, which):
        return Edges(
            self.point[which], self.n1[which], self.n2[which], self.phi[which], self.r[which]
        )


@dataclass
class Poses:
    """One pose per point: the tip, the edge and the chamfer on the cutter."""

    a: np.ndarray  # along the bar
    q: np.ndarray  # across
    r: np.ndarray  # height of the tip along the tool axis
    phi: np.ndarray  # rad
    valid: np.ndarray  # does the geometry work out here?
    contact: np.ndarray  # height of the tip when the cutter just touches the edge
    low: np.ndarray  # height above the tip where the cut begins (inf: nothing below it)
    high: np.ndarray  # … and where it ends
    side: np.ndarray  # (k, 2) from the tool axis towards the edge: (across, along)


def _dot(a, b):
    return np.einsum("ij,ij->i", a, b)


def _axis(phi):
    """(tool axis, across) for the angles `phi`."""
    zero = np.zeros_like(phi)
    c, s = np.cos(phi), np.sin(phi)
    return np.stack([zero, c, s], axis=1), np.stack([zero, -s, c], axis=1)


def cone_of(form):
    """The straight flank of a chamfer mill as (radius at height 0 of the extended cone, tan of
    the half angle, height where it starts, largest radius) – None without one."""
    flank = next((s for s in form.stuecke if s.art == ff.GERADE and s.z_bis > s.z_von + _EPS), None)
    if flank is None:
        return None
    slope = (flank.rho_bis - flank.rho_von) / (flank.z_bis - flank.z_von)
    if slope <= _EPS:
        return None
    return flank.rho_von - flank.z_von * slope, slope, flank.z_von, flank.rho_bis


def _cone_at(edges, cone, width, deeper, sign, margin, phi):
    """The cutter turned to `phi`: (side a, side q, distance of its axis from the edge, height of
    the tip, valid, low, high)."""
    tip, slope, z_start, widest = cone
    alpha = math.atan(slope)
    d, e_q = _axis(phi)
    up = _dot(edges.along, d)
    e_a, e_c = edges.along[:, 0], _dot(edges.along, e_q)
    flat = np.hypot(e_a, e_c)
    with np.errstate(invalid="ignore", divide="ignore"):
        k = slope * up / flat
        rest = np.sqrt(1.0 - k * k)
        # From the tool axis to the edge, so that the flank there holds the edge's direction.
        g_a = k * e_a / flat - sign * rest * e_c / flat
        g_q = k * e_c / flat + sign * rest * e_a / flat
    toward = np.stack([g_a, np.zeros_like(g_a), np.zeros_like(g_a)], axis=1) + g_q[:, None] * e_q
    plane = -math.cos(alpha) * toward + math.sin(alpha) * d  # normal of the chamfer
    beta1 = np.arctan2(_dot(np.cross(edges.n1, plane), edges.along), _dot(edges.n1, plane))
    beta2 = edges.bend - beta1
    with np.errstate(invalid="ignore"):
        valid = (beta1 > margin) & (beta2 > margin)
    s1 = np.where(valid, np.sin(beta1), 1.0)
    s2 = np.where(valid, np.sin(beta2), 1.0)
    depth = width * np.minimum(s1, s2)
    ends = [edges.away1 * (depth / s1)[:, None], edges.away2 * (depth / s2)[:, None]]
    heights = np.stack([_dot(e, d) for e in ends])
    lateral = np.stack([_dot(e, toward) for e in ends])
    down = z_start + deeper - heights.min(axis=0)  # the tip this far below the edge
    beside = tip + slope * (down - depth / math.sin(alpha))
    with np.errstate(invalid="ignore"):
        valid &= (beside > _EPS) & (beside + lateral.max(axis=0) <= widest + 1e-6)
    low = down + heights.min(axis=0)
    high = down + np.maximum(heights.max(axis=0), 0.0)
    return g_a, g_q, beside, down, valid, low, high, d, e_q


def cone_poses(edges, cone, width, deeper, sign, even=True, turn=None):
    """Poses for the flank of a chamfer mill. `sign` (±1) picks the side of the edge. Without
    `turn` the tool axis points at the bar's axis (no cross axis): the rotary axis turns on until
    the edge lies beside it. With `turn` (rad) the rotary axis stands that far from the edge and
    the cross axis moves the cutter beside it."""
    margin = EVEN * edges.bend if even else np.minimum(MARGIN, edges.bend / 4)
    phi = edges.phi + (0.0 if turn is None else turn)
    if turn is None:
        for _ in range(12):
            _ga, g_q, beside, *_rest = _cone_at(edges, cone, width, deeper, sign, margin, phi)
            with np.errstate(invalid="ignore", divide="ignore"):
                sine = np.nan_to_num(g_q * beside / edges.r, nan=0.0)
            phi = edges.phi - np.arcsin(np.clip(sine, -0.95, 0.95))
    g_a, g_q, beside, down, valid, low, high, d, e_q = _cone_at(
        edges, cone, width, deeper, sign, margin, phi
    )
    a = edges.point[:, 0] - g_a * beside
    q = _dot(edges.point, e_q) - g_q * beside
    if turn is None:
        with np.errstate(invalid="ignore"):
            valid &= np.abs(q) < 1e-4
        q = np.zeros_like(q)
    height = _dot(edges.point, d)
    return Poses(
        a,
        q,
        height - down,
        phi,
        valid,
        height - (beside - cone[0]) / cone[1],
        low,
        high,
        np.stack([g_q, g_a], axis=1),
    )


def ball_poses(edges, radius, width, share, group):
    """Poses for a ball: its centre in front of the edge, `share` of the way from the normal that
    points more towards the tool to the other one (per edge the same face: `group`); so far away
    that the wider side of the broken edge is `width` wide. It needs no cross axis: the rotary axis
    turns the centre under the spindle."""
    d0, _e_q = _axis(edges.phi)
    lean = np.zeros(group.max() + 1 if len(group) else 0)
    np.add.at(lean, group, np.nan_to_num(_dot(edges.n1 - edges.n2, d0)))
    first = lean[group] >= 0
    with np.errstate(invalid="ignore"):
        angle1 = np.where(first, share, 1.0 - share) * edges.bend  # from n1
        across = np.cross(edges.along, edges.n1)
        ahead = np.cos(angle1)[:, None] * edges.n1 + np.sin(angle1)[:, None] * across
        angles = np.stack([angle1, edges.bend - angle1])
        cos, sin = np.cos(angles), np.sin(angles)

        def widths(far):
            return np.sqrt(np.maximum(radius**2 - (far * cos) ** 2, 0.0)) - far * sin

        near, far = np.zeros(len(angle1)), np.full(len(angle1), float(radius))
        for _ in range(50):
            middle = 0.5 * (near + far)
            wide = widths(middle).max(axis=0) > width
            near, far = np.where(wide, middle, near), np.where(wide, far, middle)
        distance = 0.5 * (near + far)
        both = np.maximum(widths(distance), 0.0)
        centre = edges.point + ahead * distance[:, None]
        phi = np.arctan2(centre[:, 2], centre[:, 1])
        d, e_q = _axis(phi)
        r = _dot(centre, d) - radius
        side_q, side_a = -_dot(ahead, e_q) * distance, -ahead[:, 0] * distance
        aside = np.hypot(side_q, side_a)
        on_ball = np.sqrt(np.maximum(radius**2 - aside**2, 0.0))
        height = _dot(edges.point, d)
        ends = np.stack(
            [
                _dot(edges.point + away * both[i][:, None], d) - r
                for i, away in enumerate((edges.away1, edges.away2))
            ]
        )
        # Where the ball reaches the edge with its very tip, nothing of it lies below the cut.
        to_edge = -_dot(ahead, e_q)[:, None] * e_q
        to_edge[:, 0] = -ahead[:, 0]
        beside = np.stack(
            [
                _dot(to_edge, to_edge) * distance + _dot(away, to_edge) * both[i]
                for i, away in enumerate((edges.away1, edges.away2))
            ]
        ).min(axis=0)
        low = np.where(beside <= 0.0, np.inf, ends.min(axis=0))
        valid = (
            (both.min(axis=0) >= NARROWEST * width)
            & (edges.bend < math.pi)
            & (aside < radius)
            & (ends.min(axis=0) < radius)  # the cut begins on the ball, not on the shank
        )
    return Poses(
        centre[:, 0],
        np.zeros_like(r),
        r,
        phi,
        valid & np.isfinite(r),
        height - radius + on_ball,
        low,
        np.maximum(ends.max(axis=0), height - r),
        np.stack([side_q, side_a], axis=1),
    )


def below(form, z):
    """The cutter up to the height `z` above its tip (from there on straight up) – None when
    nothing of it is left."""
    if z <= _EPS:
        return None
    parts = []
    for s in form.stuecke:
        top = float(s.hoehe(s.rho_bis))
        if top <= z + _EPS:
            parts.append(s)
            continue
        rho = _radius_at(s, z)
        if rho > s.rho_von + _EPS:
            parts.append(ff.Stueck(s.art, s.rho_von, rho, s.z_von, z, s.mitte, s.radius))
        break
    return ff.Form(tuple(parts)) if parts else None


def above(form, z):
    """The cutter from the height `z` above its tip on, closed there with a disc; its own z = 0 is
    at `z`."""
    if z >= form.hoehe_rand - _EPS:
        return ff.scheibe(form.radius)
    parts = []
    for s in form.stuecke:
        if float(s.hoehe(s.rho_bis)) <= z + _EPS:
            continue
        start = max(_radius_at(s, z), s.rho_von)
        if not parts:
            if start > _EPS:
                parts.append(ff.Stueck(ff.EBEN, 0.0, start))
            s = ff.Stueck(
                s.art, start, s.rho_bis, float(s.hoehe(start)), s.z_bis, s.mitte, s.radius
            )
        parts.append(ff._gehoben(s, -z))
    return ff.Form(tuple(parts))


def _radius_at(piece, z):
    """The radius at which a rising piece of the profile reaches the height `z`."""
    if piece.art == ff.GERADE:
        share = (z - piece.z_von) / (piece.z_bis - piece.z_von)
        return piece.rho_von + share * (piece.rho_bis - piece.rho_von)
    if piece.art == ff.BOGEN:
        return piece.mitte[0] + math.sqrt(max(piece.radius**2 - (z - piece.mitte[1]) ** 2, 0.0))
    return piece.rho_von  # flat: at its height all at once


def free_poses(net, laengs, radial, form, poses, which):
    """Per pose of `which` (bool): does the cutter touch nothing but the edge there? Against the
    whole part: the first contact is the edge, and neither the cutter below the chamfer nor the
    one above it touches anything."""
    free = np.zeros(len(which), dtype=bool)
    index = np.flatnonzero(which)
    if not len(index):
        return free
    tolerance = min(net.toleranz, vh.TOLERANZ)  # the coarse mesh of the preview: no stricter
    gap = GAP * tolerance

    def height(shape, k, grow=tolerance):
        grown = shape.mit_aufmass(grow)
        return (
            vh.je_stellung(net, laengs, radial, grown, poses.phi[k], poses.q[k], poses.a[k]) + grow
        )

    free[index] = height(form, index) <= poses.contact[index] + SHADOW
    # The slices in steps, always the smaller part of the cutter: few shapes to roll. Below the cut
    # only its lower BELOW is checked: next to the cut a wall that leans over the cutter is closer
    # than the mesh is exact – and what is under the lower part is under the rest as well. Where
    # hardly anything is below the cut (a ball almost over the edge), it is checked as it is.
    index = index[free[index]]
    index = index[np.isfinite(poses.low[index])]
    low = poses.low[index]
    near = low < 2 * gap
    fine = tolerance / 4
    steps = BELOW * low / fine + _EPS
    for n in np.unique(steps.astype(int)):
        for close in (False, True):
            k = index[(steps.astype(int) == n) & (near == close)]
            if len(k):
                shape = below(form, n * fine)
                grow = 0.0 if close else tolerance
                free[k] &= shape is not None and height(shape, k, grow) <= poses.r[k] + 1e-6
    index = np.flatnonzero(free)
    slices = np.ceil((poses.high[index] + gap) / gap).astype(int)
    for n in np.unique(slices):
        k = index[slices == n]
        free[k] &= height(above(form, n * gap), k) <= poses.r[k] + n * gap + _EPS
    return free


def _ball_candidate(radius, width, share, edges, group):
    return ball_poses(edges, radius, width, share, group)


def candidates(form, width, cross_axis):
    """The poses to try, best first: (even?, function (Edges, group) -> Poses)."""
    if form.kugel > 0:
        for share in SHARES:
            yield share == SHARES[0], functools.partial(_ball_candidate, form.kugel, width, share)
        return
    cone = cone_of(form)
    if cone is None:
        return
    turns = [TURN_STEP * i for i in range(int(TURN_MAX / TURN_STEP) + 1)]
    turns = [math.radians(t) for turn in turns for t in dict.fromkeys((turn, -turn))]
    tries = [(z, even, None) for even in (True, False) for z in DEEPER]
    if cross_axis:
        tries += [(z, even, t) for even in (True, False) for z in DEEPER for t in turns]
    for deeper, even, turn in tries:
        for sign in (1.0, -1.0):
            yield even, functools.partial(_cone_candidate, cone, width, deeper, sign, even, turn)


def _cone_candidate(cone, width, deeper, sign, even, turn, edges, _group):
    return cone_poses(edges, cone, width, deeper, sign, even, turn)


@dataclass
class Placed:
    """The chosen poses for all points: one candidate per edge."""

    a: np.ndarray
    q: np.ndarray
    r: np.ndarray
    phi: np.ndarray
    contact: np.ndarray
    side: np.ndarray
    good: np.ndarray  # the cutter may go there
    shape: np.ndarray  # it could, if nothing were in the way
    reach: np.ndarray  # … and it is within the reach along the bar


def place(net, laengs, radial, form, width, cross_axis, edges, group, a_low, a_high):
    """Placed: per edge (`group`: the number of the edge of each point) the first candidate that
    reaches all its points – or the one that reaches most."""
    n = len(group)
    count = int(group.max()) + 1 if n else 0
    size = np.bincount(group, minlength=count)
    best = np.zeros(count, dtype=int)
    out = Placed(
        *(np.zeros(n) for _ in range(5)), np.zeros((n, 2)), *(np.zeros(n, bool) for _ in range(3))
    )
    known = np.isfinite(edges.along).all(axis=1) & (edges.r > _EPS)
    for even, candidate in candidates(form, width, cross_axis):
        needed = best if even else np.where(best > 0, best + WORTH * size, best)
        k = np.flatnonzero(known & (needed < size)[group])
        if not len(k):
            continue
        own = group[k]
        poses = candidate(edges.take(k), own)
        reach = poses.valid & (poses.a >= a_low - vb.GLEICH) & (poses.a <= a_high + vb.GLEICH)
        with np.errstate(invalid="ignore"):
            reach &= poses.r > vb.GLEICH
        out.shape[k] |= poses.valid
        out.reach[k] |= reach
        hopeful = np.bincount(own[reach], minlength=count) > needed
        if not hopeful.any():
            continue
        good = free_poses(net, laengs, radial, form, poses, reach & hopeful[own])
        reached = np.bincount(own[good], minlength=count)
        better = reached > needed
        best = np.where(better, reached, best)
        take = better[own]
        for name in ("a", "q", "r", "phi", "contact", "side"):
            getattr(out, name)[k[take]] = getattr(poses, name)[take]
        out.good[k[take]] = good[take]
    return out
