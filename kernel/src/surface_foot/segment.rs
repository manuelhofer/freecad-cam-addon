//! Distance of whole segments from the exact surfaces and edges of a part: for many
//! segments A–B in space the smallest distance between any point of the segment and the
//! part – or the honest answer "undecided". It is the foot search of `surface_foot.rs`
//! with one parameter more, the place t along the segment, on the part prepared there.
//!
//! The answers stand in for a CAD kernel's distance between a solid and an edge, which is
//! 0 for a segment that lies in the solid. So the answer says which side the segment is
//! on as well: "sure" means outside (or touching), "inside" is an answer of its own.
//!
//! **Per segment** (`run_on`):
//!
//! 1. `dm`, the distance between the segment and the closest triangle. Farther than
//!    `reach + τ`: "too far".
//! 2. Candidates: all triangles within `dm + 3 τ` of the segment, closest first – the same
//!    band as for points, for the same reason.
//! 3. The closest pair between the segment and every edge curve near it (`pair_search`
//!    over the curve's parameter and t), and the same from each end of the segment as in
//!    step 4. A boundary edge on no curve may hide a closer point, as for points.
//! 4. For each candidate triangle that could still hold a point as close as the best so
//!    far: start at the closest pair of segment and triangle and minimise
//!    `|S(u, v) − (A + t (B − A))|²` over (u, v, t) (`pair_search`). Then the same for
//!    each end of the segment, if the triangle could hold the closest point of that end:
//!    first the foot of the end itself (t fixed), from there on with t free ("A low
//!    point at each end" below). Every surface point found is judged like a foot
//!    (`classify`, with X(t) as the point it is the foot of): a point of the part, off
//!    the trimmed surface, or unknown.
//! 5. "Sure" needs all of: every search of steps 3 and 4 settled; a certain point of the
//!    part was found (a surface point inside its trimmed surface or on its border, a point
//!    of an edge curve), `best` being the closest of them; no unknown surface point is as
//!    close as `best`; no boundary edge without a curve is within reach of it; `best`
//!    agrees with the mesh (`|best − dm| <= 2 τ`); the two end points of the segment,
//!    asked on their own (steps 6 and 7), are not closer than `best`. Two points equally
//!    far are no obstacle – only the distance is asked for.
//!    A surface point off its trimmed surface that is closer than `best` does not spoil
//!    the answer, by the rule for points: the trimmed piece is then closest on its border,
//!    and every border near the segment was either searched as a curve or made the answer
//!    undecided.
//! 6. The ends: from the winning pair a plain foot search (t fixed) for A and for B on the
//!    same surface or curve. An end that comes out closer than `best` shows that the
//!    search over (u, v, t) stopped above the lowest point of its hollow: undecided.
//! 7. The ends once more, by the search for single points itself (`FootBase::ask`, all
//!    its candidates and rules): where it is sure, its foot is a point of the part, and
//!    no segment is farther from the part than one of its ends. `best` above that:
//!    undecided. After step 4 this should never happen; it is the guard that does not
//!    depend on the searches of this file.
//! 8. A certain point of the part within `TOUCH` (1e-9 mm) of the segment: the segment
//!    touches or pierces the part, distance 0 – sure whatever else was found, because a
//!    distance cannot be below 0.
//! 9. The side. A segment whose sure distance is above 4 τ does not meet the part, so it
//!    is on the side its first point A is on. A is in the part when a ray from A crosses
//!    the mesh an odd number of times (`inside`); that needs a closed mesh. Inside:
//!    status 4, distance 0. Outside: sure. Mesh not closed, the rays unclear, or a
//!    distance in (1e-9 mm, 4 τ]: undecided. A segment that is "too far" is asked for its
//!    side as well. Callers whose part is no solid switch this step off (`solid = false`).
//!
//! **The search for the closest pair** is the foot search with a third parameter: with
//! `r = S − X(t)` the gradient of `φ = |r|²/2` is `(r·S_u, r·S_v, −r·D)`, the Hessian
//! `S_i·S_j + r·S_ij` with the row of t being `(−S_u·D, −S_v·D, D·D)`. Levenberg–Marquardt
//! as there; a parameter at its border whose gradient pushes outwards is held (t held at 0
//! or 1 is the plain foot search of that end point). Settled when a pure Newton step moves
//! both points by less than the step tolerance. Three things differ from the foot search,
//! all because (u, v) and t move together along a valley that is nearly flat: the damping
//! starts small (1e-9, so that a step can still run the length of the segment); a step
//! that leaves the range is shortened as a whole until it ends on the border; and a short
//! damped step is taken even when rounding hides the drop of the distance.
//!
//! **A low point at each end.** Seen from its hollow side a surface is the farther away
//! the closer a point is to the middle of its curvature. Along a segment that passes its
//! closest place to that middle the distance has a hump, and a low point at each end –
//! two closest pairs, both with t held at its border. The start of step 4 leads to one
//! of them, and the flat triangles, which lean a little differently from the surface,
//! may pick the higher one. A start at the other end with (u, v) taken from the mesh is
//! no help: with (u, v) off the foot, the first step may move t and run into the same
//! hollow. So each end is searched as the point it is, and only from its foot does t
//! become free – a hollow at that end keeps the search, anything else lets it run on
//! to a lower pair. (Found on a real part: next to an outer edge the edge itself was
//! then the closest certain point, up to 1.9e-6 mm above the surface point just inside
//! the edge, and the ends of step 6 were asked on the edge only.)
//!
//! **The flat valley.** A segment parallel to a plane, along a cylinder or along a ruling
//! has no single closest pair: every t has its own, all equally far. The Hessian is then
//! singular along the valley, a pure Newton step does not exist and the test above never
//! passes. For the *distance* a second test stands in, at the point x the search has
//! reached, with every parameter measured in mm of movement (γ the gradient, H the
//! Hessian in these units, R = 2 |AB| + 4 τ):
//!
//! ```text
//! Σ |γ_k| · R  <=  tol / 2          and          H + (tol / R²) · I  positive definite
//! tol = d · 1e-10  (the change of φ that is 1e-10 mm of distance)
//! ```
//!
//! Then no point within R of x is lower than φ(x) − tol, as far as second derivatives
//! tell: a step s costs at least `γ·s + s·H·s / 2 >= −tol/2 − tol/2`. R covers the whole
//! segment and as much of the surface as lies under it. What the test cannot see are
//! third derivatives: a place where slope and curvature of the distance along the segment
//! vanish together to 1e-10, and the distance still falls farther on. On planes, cylinders
//! and rulings all higher derivatives vanish with them; elsewhere such a place is a
//! coincidence, and two more checks stand behind it: every triangle under the segment
//! that could be as close starts its own search (the one under the true closest point
//! among them), and the ends of the segment are asked separately (step 6).
//! t and the point of the part are then one pair out of many.
//!
//! **Inside or outside** (`inside`): rays from the point in fixed skew directions, counted
//! through the tree of triangles. A ray that passes within a hair (1e-8 of the part's
//! size) of a triangle's edge is thrown away; the first two clean rays must agree. The
//! mesh is closed when every edge, by the position of its ends (every surface brings its
//! own points), belongs to an even number of triangles (`closed`). The point asked is at
//! least τ away from the mesh, so the mesh and the true surfaces agree about its side.
//!
//! Parallel: the segments are independent; each thread takes its share and only reads the
//! prepared part.

use super::{
    allowances, blend, box_distance_squared, closest_on_triangle, curve_foot, distance, dot, foot,
    sub, Class, FootBase, Search, Tree, BOUNDARY_MARGIN, CANDIDATE_BAND, MATCH_BAND,
    MAX_CANDIDATES, MAX_STEPS, NO_FACE, SAME_FOOT, TIE_GAP, V,
};
use crate::capsules::{segment_segment_closest, segment_triangle_closest};
use crate::nurbs::Eval;
use rayon::prelude::*;

pub use super::{SURE, TOO_FAR, UNDECIDED};
/// The segment lies in the part; the distance is 0.
pub const INSIDE: u8 = 4;
/// Numbers per answer in `SegmentAnswer::row`.
pub const ROW: usize = 6;

/// A valley counts as its lowest point when nothing near is lower by this (mm of distance).
const VALUE_TOLERANCE: f64 = 1e-10;
/// A certain point of the part this close (mm) to the segment: they touch.
const TOUCH: f64 = 1e-9;
/// A segment shorter than this (mm) is a point.
const POINT: f64 = 1e-12;
/// The side of a segment is only asked when it is farther than this many τ from the part:
/// then its first point is at least 3 τ from the mesh, and mesh and surfaces agree.
const SIDE_BAND: f64 = 4.0;
/// An end of the segment closer than the answer by more than this (mm) spoils it.
const END_GAP: f64 = 1e-10;
/// The damping a search starts with when a pure Newton step fails. Small: along a valley
/// that is almost flat the Hessian is almost singular, and a step must still be able to
/// run the length of the segment (stronger damping creeps there and never arrives).
const FIRST_DAMPING: f64 = 1e-9;
/// Directions of the rays that count crossings: skew to the axes and to each other, so
/// that a ray seldom runs along an edge of a mesh that follows the axes.
const RAYS: [V; 8] = [
    [0.3713, 0.2117, 0.9041],
    [-0.5321, 0.7907, 0.3023],
    [0.8263, -0.4409, -0.3511],
    [-0.2531, -0.6173, 0.7448],
    [0.6947, 0.5839, -0.4201],
    [-0.9102, 0.1733, -0.3761],
    [0.1429, -0.8647, -0.4813],
    [-0.4127, 0.3301, -0.8489],
];

/// One answer.
#[derive(Clone, Copy, Debug)]
pub struct SegmentAnswer {
    pub status: u8,
    /// Sure: the distance. Inside: 0. Too far: +inf. Undecided: the best that was found,
    /// or NaN.
    pub distance: f64,
    /// Where along the segment (0 at A, 1 at B) it is closest, and the point of the part
    /// there. NaN unless the answer is sure (undecided: of the best that was found).
    pub t: f64,
    pub point: V,
}

impl SegmentAnswer {
    /// The answer as six numbers: status, distance, t, x, y, z of the point of the part.
    pub fn row(&self) -> [f64; ROW] {
        [
            self.status as f64,
            self.distance,
            self.t,
            self.point[0],
            self.point[1],
            self.point[2],
        ]
    }

    fn bare(status: u8, distance: f64) -> SegmentAnswer {
        SegmentAnswer {
            status,
            distance,
            t: f64::NAN,
            point: [f64::NAN; 3],
        }
    }
}

// ---------------------------------------------------------------------------------------
// The closest pair of a segment and one surface or curve
// ---------------------------------------------------------------------------------------

/// Result of one search for the closest pair.
struct Pair {
    /// (u, v, t); for a curve (parameter, unused, t).
    x: [f64; 3],
    /// The point of the surface or curve.
    point: V,
    distance: f64,
    /// A pure Newton step shorter than the tolerance ended the search, or the valley test
    /// passed, or every parameter is held at its border.
    settled: bool,
    /// The border of the parameter rectangle (u, v) held the search.
    held: bool,
}

/// Solves `a · x = b` for the `free` parameters by Cholesky's method. None unless `a` is
/// positive definite there, each pivot above `floor` times its diagonal entry.
fn solve(a: &[[f64; 3]; 3], b: [f64; 3], free: [bool; 3], floor: f64) -> Option<[f64; 3]> {
    let mut index = [0usize; 3];
    let mut n = 0;
    for (k, &is_free) in free.iter().enumerate() {
        if is_free {
            index[n] = k;
            n += 1;
        }
    }
    let mut l = [[0.0_f64; 3]; 3];
    for i in 0..n {
        for k in 0..=i {
            let mut sum = a[index[i]][index[k]];
            for q in 0..k {
                sum -= l[i][q] * l[k][q];
            }
            if i == k {
                if !(sum > 0.0 && sum > floor * a[index[i]][index[i]]) {
                    return None;
                }
                l[i][i] = sum.sqrt();
            } else {
                l[i][k] = sum / l[k][k];
            }
        }
    }
    let mut y = [0.0_f64; 3];
    for i in 0..n {
        let mut sum = b[index[i]];
        for q in 0..i {
            sum -= l[i][q] * y[q];
        }
        y[i] = sum / l[i][i];
    }
    let mut z = [0.0_f64; 3];
    for i in (0..n).rev() {
        let mut sum = y[i];
        for q in i + 1..n {
            sum -= l[q][i] * z[q];
        }
        z[i] = sum / l[i][i];
    }
    let mut x = [0.0_f64; 3];
    for i in 0..n {
        x[index[i]] = z[i];
    }
    Some(x)
}

/// The valley test of the head comment: gradient `g` and Hessian `h` of φ = f / 2 at the
/// point reached, `metric` the squared mm one unit of each parameter moves its point.
fn flat(
    g: [f64; 3],
    h: &[[f64; 3]; 3],
    metric: [f64; 3],
    free: [bool; 3],
    f: f64,
    around: f64,
) -> bool {
    let tol = f.sqrt() * VALUE_TOLERANCE + 0.5 * VALUE_TOLERANCE * VALUE_TOLERANCE;
    // A parameter that moves nothing (at a pole) has no say.
    let live = [0, 1, 2].map(|k| free[k] && metric[k] > 0.0);
    let gap: f64 = (0..3)
        .filter(|&k| live[k])
        .map(|k| g[k].abs() / metric[k].sqrt() * around)
        .sum();
    if !(gap <= 0.5 * tol) {
        return false;
    }
    let mut scaled = [[0.0_f64; 3]; 3];
    for i in 0..3 {
        for k in 0..3 {
            if live[i] && live[k] {
                scaled[i][k] = h[i][k] / (metric[i] * metric[k]).sqrt();
            }
        }
        scaled[i][i] += tol / (around * around);
    }
    solve(&scaled, [0.0; 3], live, 0.0).is_some()
}

/// Searches the closest pair of the segment `a + t · d` (t in 0 … 1) and a surface (or a
/// curve, as a surface that does not depend on v) from `start` = (u, v, t) – see the head
/// comment. `frozen` parameters stay where they start; `stride` limits one step of u and
/// v; `tolerance` and `small` as for `foot`; `around` is R of the valley test.
#[allow(clippy::too_many_arguments)]
fn pair_search(
    eval: impl Fn(f64, f64) -> Eval,
    a: V,
    d: V,
    start: [f64; 3],
    low: [f64; 3],
    high: [f64; 3],
    frozen: [bool; 3],
    stride: [f64; 2],
    tolerance: f64,
    small: f64,
    around: f64,
) -> Pair {
    let on_segment = |t: f64| [0, 1, 2].map(|k| a[k] + d[k] * t);
    let back = [-d[0], -d[1], -d[2]];
    let mut x = [0, 1, 2].map(|k| start[k].clamp(low[k], high[k]));
    let mut e = eval(x[0], x[1]);
    let mut r = sub(e.s, on_segment(x[2]));
    let mut f = dot(r, r);
    let mut lambda = 0.0_f64;
    let done = |x: [f64; 3], point: V, f: f64, settled: bool, held: bool| Pair {
        x,
        point,
        distance: f.sqrt(),
        settled,
        held,
    };
    for _ in 0..MAX_STEPS {
        let j = [e.su, e.sv, back];
        let g = [0, 1, 2].map(|k| dot(r, j[k]));
        let mut h = [[0.0_f64; 3]; 3];
        for i in 0..3 {
            for k in 0..3 {
                h[i][k] = dot(j[i], j[k]);
            }
        }
        let metric = [h[0][0], h[1][1], h[2][2]];
        h[0][0] += dot(r, e.suu);
        h[0][1] += dot(r, e.suv);
        h[1][0] = h[0][1];
        h[1][1] += dot(r, e.svv);
        // A parameter at its border whose downhill direction leaves the range is held.
        let hold = [0, 1, 2].map(|k| {
            frozen[k] || (x[k] <= low[k] && g[k] > 0.0) || (x[k] >= high[k] && g[k] < 0.0)
        });
        let free = hold.map(|held| !held);
        let at_border = (hold[0] && !frozen[0]) || (hold[1] && !frozen[1]);
        if !free.contains(&true) {
            return done(x, e.s, f, true, at_border);
        }
        let mut valley_asked = false;
        // Try steps with growing damping until one lowers f.
        loop {
            let trace = 1e-9 * (metric[0] + metric[1] + metric[2]);
            let mut damped = h;
            for k in 0..3 {
                damped[k][k] += lambda * (metric[k] + trace);
            }
            let step = solve(&damped, g.map(|c| -c), free, 1e-10)
                .filter(|s| s.iter().all(|c| c.is_finite()));
            // How far the two points move with this step.
            let moved = |s: [f64; 3]| {
                let on = [0, 1, 2].map(|k| e.su[k] * s[0] + e.sv[k] * s[1]);
                (dot(on, on) + metric[2] * s[2] * s[2]).sqrt()
            };
            let last = lambda == 0.0 && step.is_some_and(|s| moved(s) <= tolerance);
            if !last && !valley_asked {
                valley_asked = true;
                if flat(g, &h, metric, free, f, around) {
                    return done(x, e.s, f, true, at_border);
                }
            }
            let Some(mut step) = step else {
                lambda = (lambda * 10.0).max(FIRST_DAMPING);
                if lambda > 1e12 {
                    return done(x, e.s, f, false, false);
                }
                continue;
            };
            let length = moved(step);
            if !last {
                let shrink = (stride[0] / step[0].abs())
                    .min(stride[1] / step[1].abs())
                    .min(1.0);
                if shrink < 1.0 {
                    step = step.map(|c| c * shrink);
                }
                // A step that leaves the range ends on its border, every parameter
                // shortened alike: along a valley (u, v) and t move together, and a t
                // stopped alone at its end would leave (u, v) far beyond their place.
                let mut cut = 1.0_f64;
                for k in 0..3 {
                    let to = x[k] + step[k];
                    if to > high[k] {
                        cut = cut.min((high[k] - x[k]) / step[k]);
                    } else if to < low[k] {
                        cut = cut.min((low[k] - x[k]) / step[k]);
                    }
                }
                // (A parameter on its border that is pushed out stays there alone.)
                if cut < 1.0 && cut > 1e-6 {
                    step = step.map(|c| c * cut);
                }
            }
            let wanted = [0, 1, 2].map(|k| x[k] + step[k]);
            let next = [0, 1, 2].map(|k| wanted[k].clamp(low[k], high[k]));
            let e_next = eval(next[0], next[1]);
            let r_next = sub(e_next.s, on_segment(next[2]));
            let f_next = dot(r_next, r_next);
            if last {
                let clamped = next[0] != wanted[0] || next[1] != wanted[1];
                return done(next, e_next.s, f_next, true, at_border || clamped);
            }
            // A short step is taken without a drop of f: the drop is below the rounding of
            // f. (It is a step downhill – the damped matrix is positive definite – and
            // nothing is believed before one of the two tests passes.)
            let blind = length <= small;
            let to_border = next != wanted && f_next <= f;
            if next != x && (f_next < f || blind || to_border) {
                x = next;
                e = e_next;
                r = r_next;
                f = f_next;
                lambda *= 0.1;
                if lambda < 1e-6 {
                    lambda = 0.0;
                }
                break;
            }
            lambda = (lambda * 10.0).max(FIRST_DAMPING);
            if lambda > 1e12 {
                return done(x, e.s, f, false, false);
            }
        }
    }
    done(x, e.s, f, false, false)
}

// ---------------------------------------------------------------------------------------
// Closed mesh, inside and outside
// ---------------------------------------------------------------------------------------

/// Is the mesh a closed skin: does every edge, by the position of its ends, belong to an
/// even number of triangles? Corners closer together than `same` are one point (every
/// surface brings its own); edges without length do not count.
pub(super) fn closed(corners: &[[V; 3]], tree: &Tree, same: f64) -> bool {
    if corners.is_empty() {
        return false;
    }
    type Place = [u64; 3];
    // Every corner stands for the smallest corner (x, then y, then z) within `same` of it.
    let smaller = |a: V, b: V| {
        a[0].total_cmp(&b[0])
            .then(a[1].total_cmp(&b[1]))
            .then(a[2].total_cmp(&b[2]))
            .is_lt()
    };
    let places: Vec<[Place; 3]> = corners
        .par_iter()
        .map(|triangle| {
            triangle.map(|p| {
                let mut first = p;
                tree.within(p, same, |t| {
                    for q in corners[t as usize] {
                        if distance(p, q) <= same && smaller(q, first) {
                            first = q;
                        }
                    }
                });
                first.map(|c| (c + 0.0).to_bits())
            })
        })
        .collect();
    let mut sides: Vec<(Place, Place)> = Vec::with_capacity(corners.len() * 3);
    for triangle in &places {
        for k in 0..3 {
            let (a, b) = (triangle[k], triangle[(k + 1) % 3]);
            if a != b {
                sides.push((a.min(b), a.max(b)));
            }
        }
    }
    if sides.is_empty() {
        return false;
    }
    sides.par_sort_unstable();
    let mut from = 0;
    while from < sides.len() {
        let mut to = from + 1;
        while to < sides.len() && sides[to] == sides[from] {
            to += 1;
        }
        if (to - from) % 2 != 0 {
            return false;
        }
        from = to;
    }
    true
}

impl FootBase {
    /// Does the ray from `p` along `direction` (a unit vector) cross the mesh an odd
    /// number of times? None: it passes within `hair` of an edge of a triangle, or starts
    /// on one – this ray tells nothing.
    fn crossings_odd(&self, p: V, direction: V, hair: f64) -> Option<bool> {
        let inverse = direction.map(|c| 1.0 / c);
        let mut odd = false;
        let mut unclear = false;
        self.tree.reached(
            |low, high| {
                let (mut from, mut to) = (0.0_f64, f64::INFINITY);
                for k in 0..3 {
                    let one = (low[k] - hair - p[k]) * inverse[k];
                    let two = (high[k] + hair - p[k]) * inverse[k];
                    from = from.max(one.min(two));
                    to = to.min(one.max(two));
                }
                from <= to
            },
            |t| {
                if unclear {
                    return;
                }
                let [a, b, c] = self.corners[t as usize].map(|q| sub(q, p));
                if dot(a, direction) < -hair
                    && dot(b, direction) < -hair
                    && dot(c, direction) < -hair
                {
                    return; // behind the start
                }
                // On which side of each edge the line passes: the volume it spans with it.
                let (mut plus, mut minus) = (0, 0);
                for (q, s) in [(a, b), (b, c), (c, a)] {
                    let volume = dot(direction, super::cross(q, s));
                    let allowance = hair * distance(q, s) + 1e-13 * (dot(q, q) * dot(s, s)).sqrt();
                    if volume > allowance {
                        plus += 1;
                    } else if volume < -allowance {
                        minus += 1;
                    }
                }
                if plus > 0 && minus > 0 {
                    return; // the line passes beside the triangle
                }
                if plus + minus < 3 {
                    unclear = true; // within a hair of an edge
                    return;
                }
                let normal = super::cross(sub(b, a), sub(c, a));
                let along = dot(normal, a) / dot(normal, direction);
                if along > hair {
                    odd = !odd;
                } else if !(along < -hair) {
                    unclear = true;
                }
            },
        );
        (!unclear).then_some(odd)
    }

    /// Is `p` in the part? Needs a closed mesh and a point that is not on it. None: the
    /// rays do not tell (no two clean ones, or two that disagree).
    fn inside(&self, p: V) -> Option<bool> {
        let hair = 1e-8 * (1.0 + self.size);
        let mut first = None;
        for ray in RAYS {
            let length = dot(ray, ray).sqrt();
            let Some(odd) = self.crossings_odd(p, ray.map(|c| c / length), hair) else {
                continue;
            };
            match first {
                None => first = Some(odd),
                Some(before) => return (before == odd).then_some(odd),
            }
        }
        None
    }
}

// ---------------------------------------------------------------------------------------
// Asking
// ---------------------------------------------------------------------------------------

/// A certain or uncertain point of the part found for one segment.
struct Found {
    /// The surface, or `NO_FACE` for a point of an edge curve (then `curve`).
    face: u32,
    curve: u32,
    /// (u, v, t), or (curve parameter, unused, t).
    x: [f64; 3],
    point: V,
    distance: f64,
    /// For a point of a curve: `Class::Border`.
    class: Class,
}

/// Work lists of one thread, reused from segment to segment.
#[derive(Default)]
struct Scratch {
    candidates: Vec<(f64, u32, f64, V)>,
    found: Vec<Found>,
    points: super::Scratch,
}

/// Where along the segment the searches from one triangle or border edge start: at the
/// closest pair of the two (place `place`, the point `on` of the triangle), and at both
/// ends of the segment (the point of the triangle is then still to be found). A point
/// has one start.
fn starts(place: f64, on: V, point_like: bool) -> impl Iterator<Item = (f64, Option<V>)> {
    [
        Some((place, Some(on))),
        (!point_like).then_some((0.0, None)),
        (!point_like).then_some((1.0, None)),
    ]
    .into_iter()
    .flatten()
}

impl FootBase {
    fn ask_segment(
        &self,
        a: V,
        b: V,
        reach: f64,
        solid: bool,
        scratch: &mut Scratch,
    ) -> SegmentAnswer {
        let tau = self.tolerance;
        if a.iter().chain(&b).any(|c| !c.is_finite()) {
            return SegmentAnswer::bare(UNDECIDED, f64::NAN);
        }
        // A segment without length is a point: t stays 0.
        let point_like = distance(a, b) < POINT;
        let b = if point_like { a } else { b };
        let d = sub(b, a);
        let length = dot(d, d).sqrt();
        let on_segment = |t: f64| [0, 1, 2].map(|k| a[k] + d[k] * t);

        // How far a box is from the segment at least (squared): from the box around the
        // segment, and from its middle less half its length.
        let middle = on_segment(0.5);
        let seg_low = [0, 1, 2].map(|k| a[k].min(b[k]));
        let seg_high = [0, 1, 2].map(|k| a[k].max(b[k]));
        let gap = |low: V, high: V| {
            let round = (box_distance_squared(middle, low, high).sqrt() - 0.5 * length).max(0.0);
            let mut boxes = 0.0;
            for k in 0..3 {
                let apart = (low[k] - seg_high[k]).max(seg_low[k] - high[k]).max(0.0);
                boxes += apart * apart;
            }
            boxes.max(round * round)
        };
        let closest = |t: u32| {
            let [p, q, r] = self.corners[t as usize];
            segment_triangle_closest(a, b, p, q, r)
        };

        // 1. The closest triangle.
        let Some((dm, near)) = self.tree.nearest_by(gap, reach + tau, |t| closest(t).0) else {
            // Too far to compute anything – but a segment deep in the part is inside.
            if !solid {
                return SegmentAnswer::bare(TOO_FAR, f64::INFINITY);
            }
            return match self.inside(a).filter(|_| self.closed) {
                Some(true) => SegmentAnswer::bare(INSIDE, 0.0),
                Some(false) => SegmentAnswer::bare(TOO_FAR, f64::INFINITY),
                None => SegmentAnswer::bare(UNDECIDED, f64::NAN),
            };
        };
        let (_, t_near, on_near) = closest(near);
        let undecided = |distance: f64, t: f64, point: V| SegmentAnswer {
            status: UNDECIDED,
            distance,
            t,
            point,
        };
        let of_mesh = undecided(dm, t_near, on_near);

        // 2. The candidates, closest first.
        let radius = dm + CANDIDATE_BAND * tau + TIE_GAP * (1.0 + dm);
        let candidates = &mut scratch.candidates;
        candidates.clear();
        self.tree.reached(
            |low, high| gap(low, high) <= radius * radius,
            |t| {
                let (distance, place, on) = closest(t);
                if distance <= radius {
                    candidates.push((distance, t, place, on));
                }
            },
        );
        if candidates.len() > MAX_CANDIDATES {
            return of_mesh;
        }
        candidates.sort_by(|x, y| x.0.total_cmp(&y.0).then(x.1.cmp(&y.1)));

        let extent = a.iter().chain(&b).fold(self.size, |m, c| m.max(c.abs()));
        let (step, small) = allowances(extent);
        let around = 2.0 * length + BOUNDARY_MARGIN * tau;
        let touching = |found: &Found| SegmentAnswer {
            status: SURE,
            distance: found.distance,
            t: found.x[2],
            point: found.point,
        };

        // 3. The closest pair with every edge curve near the segment.
        let found = &mut scratch.found;
        found.clear();
        let mut bare = f64::INFINITY;
        let mut unsettled = false;
        self.edge_tree.reached(
            |low, high| gap(low, high) <= radius * radius,
            |item| {
                let border = &self.edges[item as usize];
                let (apart, place, _) = segment_segment_closest(a, b, border.a, border.b);
                if apart > radius {
                    return;
                }
                if border.curve == NO_FACE {
                    if !border.seam {
                        bare = bare.min(apart);
                    }
                    return;
                }
                let curve = &self.curves[border.curve as usize];
                let range = curve.range();
                let search = |from: [f64; 3], fixed: bool| {
                    pair_search(
                        |s, _| {
                            let (c, c1, c2) = curve.eval(s);
                            Eval {
                                s: c,
                                su: c1,
                                sv: [0.0; 3],
                                suu: c2,
                                suv: [0.0; 3],
                                svv: [0.0; 3],
                            }
                        },
                        a,
                        d,
                        from,
                        [range[0], 0.0, 0.0],
                        [range[1], 0.0, 1.0],
                        [false, true, fixed],
                        [self.curve_stride(border), 0.0],
                        step,
                        small,
                        around,
                    )
                };
                for (from, on) in starts(place, [0.0; 3], point_like) {
                    let mut pair = search([border.t, 0.0, from], point_like || on.is_none());
                    if on.is_none() && pair.settled {
                        pair = search(pair.x, false);
                    }
                    if !pair.settled {
                        unsettled = true;
                    } else if !found.iter().any(|k| {
                        k.curve == border.curve && distance(k.point, pair.point) <= SAME_FOOT
                    }) {
                        found.push(Found {
                            face: NO_FACE,
                            curve: border.curve,
                            x: pair.x,
                            point: pair.point,
                            distance: pair.distance,
                            class: Class::Border,
                        });
                    }
                }
            },
        );
        if let Some(touch) = found.iter().find(|k| k.distance <= TOUCH) {
            return touching(touch);
        }
        if unsettled {
            return of_mesh;
        }
        let mut best = found
            .iter()
            .map(|k| k.distance)
            .fold(f64::INFINITY, f64::min);

        // 4. A search per candidate triangle that could still matter.
        for &(apart, t, place, on) in candidates.iter() {
            if apart - tau >= best + TIE_GAP {
                break;
            }
            let face = self.faces[t as usize];
            let Some(surface) = self.surfaces.get(face as usize) else {
                return of_mesh;
            };
            let c = self.uv[t as usize];
            if c[0][0].is_nan() {
                return of_mesh;
            }
            let domain = surface.domain();
            let stride = [0, 1].map(|k| {
                let low = c[0][k].min(c[1][k]).min(c[2][k]);
                let high = c[0][k].max(c[1][k]).max(c[2][k]);
                (2.0 * (high - low)).max(1e-3 * (domain[2 * k + 1] - domain[2 * k]))
            });
            // From the closest pair of segment and triangle, and for each end of the
            // segment from its own foot (see "A low point at each end" in the head
            // comment).
            for (from, on) in starts(place, on, point_like) {
                let at_end = on.is_none();
                let on = match on {
                    Some(on) => on,
                    None => {
                        // As for a point at this end: only triangles that could hold
                        // its closest point.
                        let corners = &self.corners[t as usize];
                        let end = on_segment(from);
                        let on = blend(corners, closest_on_triangle(end, *corners));
                        if distance(on, end) - tau >= best + TIE_GAP {
                            continue;
                        }
                        on
                    }
                };
                let weights = closest_on_triangle(on, self.corners[t as usize]);
                let start = [0, 1]
                    .map(|k| c[0][k] * weights[0] + c[1][k] * weights[1] + c[2][k] * weights[2]);
                let search = |from: [f64; 3], fixed: bool| {
                    pair_search(
                        |u, v| surface.eval(u, v),
                        a,
                        d,
                        from,
                        [domain[0], domain[2], 0.0],
                        [domain[1], domain[3], 1.0],
                        [false, false, fixed],
                        stride,
                        step,
                        small,
                        around,
                    )
                };
                let mut pair = search([start[0], start[1], from], point_like || at_end);
                if at_end && pair.settled {
                    pair = search(pair.x, false);
                }
                if !pair.settled {
                    return of_mesh;
                }
                if found
                    .iter()
                    .any(|k| k.face == face && distance(k.point, pair.point) <= SAME_FOOT)
                {
                    continue;
                }
                let search = Search {
                    uv: [pair.x[0], pair.x[1]],
                    point: pair.point,
                    distance: pair.distance,
                    settled: true,
                    held: pair.held,
                };
                let class = self.classify(on_segment(pair.x[2]), face, t, &search, step, small);
                let this = Found {
                    face,
                    curve: NO_FACE,
                    x: pair.x,
                    point: pair.point,
                    distance: pair.distance,
                    class,
                };
                if class == Class::Valid || class == Class::Border {
                    if this.distance <= TOUCH {
                        return touching(&this);
                    }
                    best = best.min(this.distance);
                }
                found.push(this);
            }
        }

        // 5. The verdict on the distance: the closest certain point, if nothing uncertain
        //    is as close.
        let Some(winner) = found
            .iter()
            .filter(|k| k.class == Class::Valid || k.class == Class::Border)
            .min_by(|x, y| x.distance.total_cmp(&y.distance))
        else {
            return of_mesh;
        };
        let doubtful = undecided(winner.distance, winner.x[2], winner.point);
        if bare - tau < best + TIE_GAP
            || !((best - dm).abs() <= MATCH_BAND * tau)
            || found
                .iter()
                .any(|k| k.class == Class::Unknown && k.distance < best + TIE_GAP)
        {
            return doubtful;
        }
        // 6. The ends of the segment on their own, from the winner.
        if !point_like {
            for end in [0.0, 1.0] {
                if winner.x[2] == end {
                    continue;
                }
                let p = on_segment(end);
                let there = if winner.curve != NO_FACE {
                    let curve = &self.curves[winner.curve as usize];
                    let range = curve.range();
                    curve_foot(curve, p, winner.x[0], range[1] - range[0], step, small).distance
                } else {
                    let surface = &self.surfaces[winner.face as usize];
                    let domain = surface.domain();
                    let whole = [domain[1] - domain[0], domain[3] - domain[2]];
                    foot(surface, p, [winner.x[0], winner.x[1]], whole, step, small).distance
                };
                if !(there >= best - END_GAP) {
                    return doubtful;
                }
            }
        }
        // 7. The ends once more, by the search for points with all it looks at: whatever it
        //    vouches for is a point of the part, and no segment is farther than its ends.
        for p in [a, b].into_iter().take(if point_like { 1 } else { 2 }) {
            let foot = self.ask(p, f64::INFINITY, &mut scratch.points);
            if (foot.status == SURE || foot.status == super::SURE_EDGE)
                && !(foot.distance >= best - END_GAP)
            {
                return doubtful;
            }
        }
        let sure = SegmentAnswer {
            status: SURE,
            distance: best,
            t: winner.x[2],
            point: winner.point,
        };
        // 9. The side.
        if !solid {
            return sure;
        }
        if !(best > SIDE_BAND * tau) || !self.closed {
            return doubtful;
        }
        match self.inside(a) {
            Some(true) => SegmentAnswer::bare(INSIDE, 0.0),
            Some(false) => sure,
            None => doubtful,
        }
    }
}

/// One answer per segment (from x, y, z, to x, y, z), on a prepared part. `solid`: the
/// part is a solid – a segment in it is "inside", and no answer is sure unless the mesh is
/// closed. Without it only the distance to the surfaces is asked.
pub fn run_on(
    base: &FootBase,
    segments: &[[f64; 6]],
    reach: f64,
    solid: bool,
) -> Vec<SegmentAnswer> {
    segments
        .par_iter()
        .map_init(Scratch::default, |scratch, s| {
            base.ask_segment(
                [s[0], s[1], s[2]],
                [s[3], s[4], s[5]],
                reach,
                solid,
                scratch,
            )
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::nurbs::tests::{clamped, wavy};
    use crate::nurbs::{Curve, Surface};
    use crate::surface_foot::tests::{cylinder, line, plane, sphere, Dice, Part};
    use crate::surface_foot::{self, SURE_EDGE};
    use std::f64::consts::FRAC_1_SQRT_2;

    type Segment = [f64; 6];

    fn segment(a: V, b: V) -> Segment {
        [a[0], a[1], a[2], b[0], b[1], b[2]]
    }

    fn at(s: &Segment, t: f64) -> V {
        [0, 1, 2].map(|k| s[k] + (s[k + 3] - s[k]) * t)
    }

    /// The lowest value of `far` over 0 … 1, found the dull way: many samples, then every
    /// hollow of the samples drawn tighter by thirds.
    fn lowest(far: impl Fn(f64) -> f64) -> f64 {
        let n = 256usize;
        let values: Vec<f64> = (0..=n).map(|i| far(i as f64 / n as f64)).collect();
        let mut best = values.iter().copied().fold(f64::INFINITY, f64::min);
        for i in 0..=n {
            let before = values[i.saturating_sub(1)];
            let after = values[(i + 1).min(n)];
            if values[i] > before || values[i] > after {
                continue;
            }
            let mut low = i.saturating_sub(1) as f64 / n as f64;
            let mut high = (i + 1).min(n) as f64 / n as f64;
            for _ in 0..90 {
                let (one, two) = (low + (high - low) / 3.0, high - (high - low) / 3.0);
                if far(one) <= far(two) {
                    high = two;
                } else {
                    low = one;
                }
            }
            best = best.min(far(0.5 * (low + high)));
        }
        best
    }

    /// How many answers are sure, and the largest error of a sure one against `truth`.
    /// Every sure answer must be right to 1e-9 mm, and its pair must be that far apart.
    fn judge(
        answers: &[SegmentAnswer],
        segments: &[Segment],
        truth: impl Fn(&Segment) -> f64,
    ) -> (usize, f64) {
        let (mut sure, mut worst) = (0, 0.0_f64);
        for (answer, s) in answers.iter().zip(segments) {
            if answer.status != SURE {
                continue;
            }
            sure += 1;
            let want = truth(s);
            let error = (answer.distance - want).abs();
            assert!(error < 1e-9, "{s:?}: {answer:?} vs {want}");
            assert!((0.0..=1.0).contains(&answer.t), "{answer:?}");
            let pair = distance(at(s, answer.t), answer.point);
            assert!((pair - answer.distance).abs() < 1e-9, "{s:?}: {answer:?}");
            worst = worst.max(error);
        }
        (sure, worst)
    }

    #[test]
    fn plane_gives_the_lower_end() {
        let mut part = Part::default();
        part.add(
            plane([0.0; 3], [40.0, 0.0, 0.0], [0.0, 30.0, 0.0]),
            4,
            4,
            |_, _| true,
        );
        let base = part.base(1e-3);
        assert!(!base.closed);
        let mut dice = Dice(21);
        let mut any = Vec::new();
        let mut level = Vec::new();
        for _ in 0..1500 {
            let mut end = || {
                [
                    dice.between(2.0, 38.0),
                    dice.between(2.0, 28.0),
                    dice.between(-8.0, 8.0),
                ]
            };
            any.push(segment(end(), end()));
        }
        for _ in 0..1500 {
            let a = [
                dice.between(2.0, 36.0),
                dice.between(2.0, 26.0),
                dice.between(-6.0, 6.0),
            ];
            let turn = dice.between(0.0, std::f64::consts::TAU);
            let long = dice.between(0.05, 2.0);
            level.push(segment(
                a,
                [a[0] + long * turn.cos(), a[1] + long * turn.sin(), a[2]],
            ));
        }
        let truth = |s: &Segment| {
            if s[2] * s[5] <= 0.0 {
                0.0
            } else {
                s[2].abs().min(s[5].abs())
            }
        };
        let (sure, worst) = judge(&run_on(&base, &any, f64::INFINITY, false), &any, truth);
        println!("plane, any direction: {sure} of 1500 sure, worst {worst:e}");
        assert!(sure >= 1490, "{sure}");
        let (sure, worst) = judge(&run_on(&base, &level, f64::INFINITY, false), &level, truth);
        println!("plane, parallel: {sure} of 1500 sure, worst {worst:e}");
        assert!(sure >= 1490, "{sure}");
        // A part that is no closed skin cannot say "outside": as a solid, nothing is sure
        // but a segment that pierces it.
        let through = segment([10.0, 10.0, 2.0], [11.0, 12.0, -1.0]);
        let answers = run_on(&base, &[any[0], level[0], through], f64::INFINITY, true);
        assert_eq!(answers[1].status, UNDECIDED);
        assert!((answers[1].distance - level[0][2].abs()).abs() < 1e-12);
        assert_eq!(answers[2].status, SURE);
        assert!(answers[2].distance < 1e-9);
        assert!((answers[2].t - 2.0 / 3.0).abs() < 1e-9);
        assert!(distance(answers[2].point, at(&through, 2.0 / 3.0)) < 1e-9);
    }

    #[test]
    fn cylinder_along_around_and_across() {
        let (r, height) = (20.0, 30.0);
        let mut part = Part::default();
        let stray = part.add(cylinder(r, height), 64, 6, |_, _| true);
        let base = part.base(1.5 * stray);
        let polar = |angle: f64, rho: f64, z: f64| [rho * angle.cos(), rho * angle.sin(), z];
        let mut dice = Dice(22);
        let mut any = Vec::new();
        let mut along = Vec::new();
        let mut around = Vec::new();
        let mut around_truth = Vec::new();
        for _ in 0..1500 {
            let mut end = || {
                polar(
                    dice.between(0.15, 1.42),
                    dice.between(6.0, 40.0),
                    dice.between(3.0, 27.0),
                )
            };
            any.push(segment(end(), end()));
        }
        for k in 0..1500 {
            // The path of a ball's centre: 2 … 6 mm off the wall, outside and inside.
            let off = dice.between(2.0, 6.0) * if k % 2 == 0 { 1.0 } else { -1.0 };
            let (angle, z) = (dice.between(0.15, 1.42), dice.between(3.0, 25.0));
            let long = dice.between(0.05, 2.0);
            along.push(segment(
                polar(angle, r + off, z),
                polar(angle, r + off, z + long),
            ));
            let rho = r + off;
            let turn = long / rho;
            let from = dice.between(0.15, 1.42 - turn);
            around.push(segment(polar(from, rho, z), polar(from + turn, rho, z)));
            around_truth.push(if off > 0.0 {
                rho * (turn / 2.0).cos() - r
            } else {
                r - rho
            });
        }
        let radial = |s: &Segment| {
            lowest(|t| {
                let p = at(s, t);
                (p[0].hypot(p[1]) - r).abs()
            })
        };
        let answers = run_on(&base, &any, f64::INFINITY, false);
        let (sure, worst) = judge(&answers, &any, radial);
        println!("cylinder, any direction: {sure} of 1500 sure, worst {worst:e}");
        assert!(sure >= 1400, "{sure}");
        let answers = run_on(&base, &along, f64::INFINITY, false);
        let (sure, worst) = judge(&answers, &along, |s| (s[0].hypot(s[1]) - r).abs());
        println!("cylinder, along the axis: {sure} of 1500 sure, worst {worst:e}");
        assert!(sure >= 1490, "{sure}");
        let answers = run_on(&base, &around, f64::INFINITY, false);
        let (sure, worst) = judge(&answers, &around, |s| {
            around_truth[around.iter().position(|o| o == s).unwrap()]
        });
        println!("cylinder, chords around the axis: {sure} of 1500 sure, worst {worst:e}");
        assert!(sure >= 1490, "{sure}");
    }

    /// Distance of the origin from a segment.
    fn from_origin(s: &Segment) -> f64 {
        let (a, b) = (at(s, 0.0), at(s, 1.0));
        let d = sub(b, a);
        let t = (-dot(a, d) / dot(d, d)).clamp(0.0, 1.0);
        let p = at(s, t);
        dot(p, p).sqrt()
    }

    /// Distance of a segment from the sphere of radius `r` around the origin.
    fn from_sphere(s: &Segment, r: f64) -> f64 {
        let near = from_origin(s);
        let far = [0.0, 1.0]
            .map(|t| dot(at(s, t), at(s, t)).sqrt())
            .into_iter()
            .fold(0.0, f64::max);
        if near > r {
            near - r
        } else if far < r {
            r - far
        } else {
            0.0
        }
    }

    #[test]
    fn sphere_chords_and_shells() {
        let r = 25.0;
        let mut part = Part::default();
        let stray = part.add(sphere(r), 48, 48, |_, _| true);
        let base = part.base(1.5 * stray);
        let towards = |around: f64, up: f64, rho: f64| {
            [up.cos() * around.cos(), up.cos() * around.sin(), up.sin()].map(|c| c * rho)
        };
        let mut dice = Dice(23);
        let mut any = Vec::new();
        let mut shell = Vec::new();
        for _ in 0..1500 {
            let mut end = || {
                towards(
                    dice.between(0.2, 1.37),
                    dice.between(0.15, 1.25),
                    dice.between(8.0, 45.0),
                )
            };
            any.push(segment(end(), end()));
        }
        for k in 0..1500 {
            // Chords on a shell 2 … 6 mm off the sphere, outside and inside.
            let rho = r + dice.between(2.0, 6.0) * if k % 2 == 0 { 1.0 } else { -1.0 };
            let (around, up) = (dice.between(0.25, 1.3), dice.between(0.2, 1.15));
            let long = dice.between(0.05, 2.0) / rho;
            let turn = dice.between(0.0, std::f64::consts::TAU);
            shell.push(segment(
                towards(around, up, rho),
                towards(
                    around + long * turn.cos() / up.cos(),
                    up + long * turn.sin(),
                    rho,
                ),
            ));
        }
        let (sure, worst) = judge(&run_on(&base, &any, f64::INFINITY, false), &any, |s| {
            from_sphere(s, r)
        });
        println!("sphere, any direction: {sure} of 1500 sure, worst {worst:e}");
        assert!(sure >= 1400, "{sure}");
        let answers = run_on(&base, &shell, f64::INFINITY, false);
        let (sure, worst) = judge(&answers, &shell, |s| from_sphere(s, r));
        println!("sphere, chords on a shell: {sure} of 1500 sure, worst {worst:e}");
        assert!(sure >= 1490, "{sure}");
    }

    /// A point `off` mm above the surface at (u, v), along `S_u × S_v`.
    fn lifted(surface: &Surface, u: f64, v: f64, off: f64) -> V {
        let e = surface.eval(u, v);
        let n = surface_foot::cross(e.su, e.sv);
        let length = dot(n, n).sqrt();
        [0, 1, 2].map(|k| e.s[k] + off * n[k] / length)
    }

    /// The distance of a segment from a part by the foot search for points alone: 65
    /// points of the segment asked one by one (all must be sure), then the hollows between
    /// them drawn tighter with the plain foot search from the best sample's parameters.
    /// None: a sample was not sure.
    fn by_points(base: &FootBase, twin: &Surface, s: &Segment) -> Option<f64> {
        let n = 64usize;
        let samples: Vec<V> = (0..=n).map(|i| at(s, i as f64 / n as f64)).collect();
        let feet = surface_foot::run_on(base, &samples, f64::INFINITY);
        if feet.iter().any(|f| f.status != SURE) {
            return None;
        }
        let domain = twin.domain();
        let whole = [domain[1] - domain[0], domain[3] - domain[2]];
        let mut best = feet
            .iter()
            .map(|f| f.distance)
            .fold(f64::INFINITY, f64::min);
        for i in 0..=n {
            let before = feet[i.saturating_sub(1)].distance;
            let after = feet[(i + 1).min(n)].distance;
            if feet[i].distance > before || feet[i].distance > after {
                continue;
            }
            let far = |t: f64| foot(twin, at(s, t), feet[i].uv, whole, 1e-12, 1e-5).distance;
            let mut low = i.saturating_sub(1) as f64 / n as f64;
            let mut high = (i + 1).min(n) as f64 / n as f64;
            for _ in 0..90 {
                let (one, two) = (low + (high - low) / 3.0, high - (high - low) / 3.0);
                if far(one) <= far(two) {
                    high = two;
                } else {
                    low = one;
                }
            }
            best = best.min(far(0.5 * (low + high)));
        }
        Some(best)
    }

    /// Segments of a ball's centre path over a surface: chords between points `off` above
    /// it, along straight lines in its parameters.
    fn offset_path(surface: &Surface, dice: &mut Dice, count: usize, off: f64) -> Vec<Segment> {
        let mut segments = Vec::new();
        while segments.len() < count {
            let (u, v) = (dice.between(0.06, 0.94), dice.between(0.06, 0.94));
            let turn = dice.between(0.0, std::f64::consts::TAU);
            // About 100 mm across: a step of 0.0005 … 0.02 in the parameters.
            let long = dice.between(0.0005, 0.02);
            let (u2, v2) = (u + long * turn.cos(), v + long * turn.sin());
            if !(0.05..=0.95).contains(&u2) || !(0.05..=0.95).contains(&v2) {
                continue;
            }
            segments.push(segment(
                lifted(surface, u, v, off),
                lifted(surface, u2, v2, off),
            ));
        }
        segments
    }

    #[test]
    fn wavy_surface_matches_the_points_along_the_segment() {
        for (rational, off) in [(false, 3.0), (true, -4.0)] {
            let twin = wavy(9, rational);
            let mut part = Part::default();
            let stray = part.add(wavy(9, rational), 200, 200, |_, _| true);
            let base = part.base(1.5 * stray);
            let mut dice = Dice(24 + rational as u64);
            let segments = offset_path(&twin, &mut dice, 400, off);
            let answers = run_on(&base, &segments, f64::INFINITY, false);
            let (mut sure, mut compared, mut worst) = (0, 0, 0.0_f64);
            for (answer, s) in answers.iter().zip(&segments) {
                sure += (answer.status == SURE) as usize;
                let Some(truth) = by_points(&base, &twin, s) else {
                    continue;
                };
                if answer.status == SURE {
                    compared += 1;
                    let error = (answer.distance - truth).abs();
                    assert!(error < 1e-9, "{s:?}: {answer:?} vs {truth}");
                    worst = worst.max(error);
                }
            }
            println!(
                "wavy (rational {rational}), offset {off}: {sure} of 400 sure, \
                 {compared} compared, worst {worst:e}"
            );
            assert!(sure >= 380 && compared >= 370, "{sure}, {compared}");
        }
    }

    /// The distance between a segment and the whole rectangle of a surface, found the dull
    /// way: a grid over (u, v, t), then around each of the best hollows of the grid a small
    /// grid that is drawn tighter and tighter. Uses nothing but the points of the surface.
    fn dull_pair(surface: &Surface, s: &Segment) -> f64 {
        let d = surface.domain();
        let (n, m) = (80usize, 64usize);
        let uv = |i: usize, j: usize| {
            [
                d[0] + (d[1] - d[0]) * i as f64 / n as f64,
                d[2] + (d[3] - d[2]) * j as f64 / n as f64,
            ]
        };
        let far = |x: [f64; 3]| distance(surface.point(x[0], x[1]), at(s, x[2]));
        let on: Vec<V> = (0..=n)
            .flat_map(|i| (0..=n).map(move |j| (i, j)))
            .map(|(i, j)| surface.point(uv(i, j)[0], uv(i, j)[1]))
            .collect();
        let along: Vec<V> = (0..=m).map(|k| at(s, k as f64 / m as f64)).collect();
        let value = |i: usize, j: usize, k: usize| distance(on[i * (n + 1) + j], along[k]);
        let around = |i: usize, top: usize| i.saturating_sub(1)..=(i + 1).min(top);
        let mut hollows = Vec::new();
        for i in 0..=n {
            for j in 0..=n {
                for k in 0..=m {
                    let here = value(i, j, k);
                    let lowest = around(i, n).all(|a| {
                        around(j, n).all(|b| around(k, m).all(|c| value(a, b, c) >= here))
                    });
                    if lowest {
                        hollows.push((here, [uv(i, j)[0], uv(i, j)[1], k as f64 / m as f64]));
                    }
                }
            }
        }
        hollows.sort_by(|a, b| a.0.total_cmp(&b.0));
        let (low, high) = ([d[0], d[2], 0.0], [d[1], d[3], 1.0]);
        let mut best = f64::INFINITY;
        for &(_, start) in hollows.iter().take(8) {
            let mut centre = start;
            let mut half = [
                1.5 * (d[1] - d[0]) / n as f64,
                1.5 * (d[3] - d[2]) / n as f64,
                1.5 / m as f64,
            ];
            let mut here = far(centre);
            // The net moves to its lowest point as long as there is a lower one, and is
            // drawn tighter where there is none.
            for _ in 0..2000 {
                if half.iter().all(|&h| h < 1e-15) {
                    break;
                }
                let middle = centre;
                for a in -2..=2 {
                    for b in -2..=2 {
                        for c in -2..=2 {
                            let offsets = [a, b, c];
                            let x = [0, 1, 2].map(|k| {
                                (middle[k] + half[k] * offsets[k] as f64 / 2.0)
                                    .clamp(low[k], high[k])
                            });
                            let value = far(x);
                            if value < here {
                                here = value;
                                centre = x;
                            }
                        }
                    }
                }
                if centre == middle {
                    half = half.map(|h| h * 0.5);
                    continue;
                }
                // On along the way just gone, as long as it leads down (a valley askew to
                // the net is slow otherwise).
                let mut way = [0, 1, 2].map(|k| centre[k] - middle[k]);
                loop {
                    let x = [0, 1, 2].map(|k| (centre[k] + way[k]).clamp(low[k], high[k]));
                    let value = far(x);
                    if !(value < here) {
                        break;
                    }
                    here = value;
                    centre = x;
                    way = way.map(|w| w * 2.0);
                }
            }
            best = best.min(here);
        }
        best
    }

    #[test]
    fn coarse_meshes_and_far_segments_are_never_wrong() {
        // As for points: coarse meshes (a large tolerance, many candidates), segments far
        // above the waves and long ones across several of them, where hollows of the
        // distance compete. Fewer answers are sure; every sure one must be the distance
        // to the whole surface.
        for (cells, rational) in [(16, false), (40, true), (90, false)] {
            let twin = wavy(9, rational);
            let mut part = Part::default();
            let stray = part.add(wavy(9, rational), cells, cells, |_, _| true);
            let base = part.base(1.5 * stray);
            let mut dice = Dice(60 + cells as u64);
            let segments: Vec<Segment> = (0..150)
                .map(|k| {
                    let on = twin.point(dice.between(0.0, 1.0), dice.between(0.0, 1.0));
                    let far = if dice.next() < 0.5 { 60.0 } else { 12.0 };
                    let a = [
                        on[0] + dice.between(-10.0, 10.0),
                        on[1] + dice.between(-10.0, 10.0),
                        on[2] + dice.between(-far, far),
                    ];
                    let long = [0.5, 3.0, 25.0][k % 3];
                    segment(a, [0, 1, 2].map(|i| a[i] + dice.between(-long, long)))
                })
                .collect();
            let answers = run_on(&base, &segments, f64::INFINITY, false);
            let checked: Vec<(f64, f64)> = answers
                .par_iter()
                .zip(&segments)
                .filter(|(answer, _)| answer.status == SURE)
                .map(|(answer, s)| (answer.distance, dull_pair(&twin, s)))
                .collect();
            let mut worst = 0.0_f64;
            for (got, truth) in &checked {
                assert!(
                    (got - truth).abs() < 1e-9,
                    "{cells} cells: {got} vs {truth}"
                );
                worst = worst.max((got - truth).abs());
            }
            println!(
                "{cells} cells, tolerance {:.3} mm: {} of 150 segments sure, worst {worst:e}",
                1.5 * stray,
                checked.len()
            );
            assert!(checked.len() >= 50, "{cells} cells: only {}", checked.len());
        }
    }

    /// Distance of a point from a flat rectangle `low … high` (one of the three ranges
    /// has no width).
    fn from_box(p: V, low: V, high: V) -> f64 {
        box_distance_squared(p, low, high).sqrt()
    }

    /// Top of a block (z = 0, x < 0) and its side wall (x = 0, z < 0), with the edge
    /// between them and the two edges that run away from its end at y = 10 – or without.
    fn block(curves: bool) -> FootBase {
        let mut part = Part::default();
        part.add(
            plane([-20.0, -10.0, 0.0], [20.0, 0.0, 0.0], [0.0, 20.0, 0.0]),
            10,
            10,
            |_, _| true,
        );
        part.add(
            plane([0.0, -10.0, -20.0], [0.0, 0.0, 20.0], [0.0, 20.0, 0.0]),
            10,
            10,
            |_, _| true,
        );
        if curves {
            part.curves.push(line([0.0, -10.0, 0.0], [0.0, 10.0, 0.0]));
            part.curves.push(line([-20.0, 10.0, 0.0], [0.0, 10.0, 0.0]));
            part.curves.push(line([0.0, 10.0, -20.0], [0.0, 10.0, 0.0]));
        }
        part.base(1e-3)
    }

    fn from_block(s: &Segment) -> f64 {
        let top = lowest(|t| from_box(at(s, t), [-20.0, -10.0, 0.0], [0.0, 10.0, 0.0]));
        let wall = lowest(|t| from_box(at(s, t), [0.0, -10.0, -20.0], [0.0, 10.0, 0.0]));
        top.min(wall)
    }

    #[test]
    fn over_an_outer_edge_and_a_corner() {
        let mut dice = Dice(25);
        // Over the edge: every point of the segment is closest to the edge itself.
        let mut over_edge = Vec::new();
        // Anywhere around the edge, also from over the top to beside the wall.
        let mut around = Vec::new();
        // Beyond the end of the edge: the corner is the closest point.
        let mut over_corner = Vec::new();
        for _ in 0..600 {
            let mut end = |y_low: f64, y_high: f64| {
                [
                    dice.between(0.05, 3.0),
                    dice.between(y_low, y_high),
                    dice.between(0.05, 3.0),
                ]
            };
            over_edge.push(segment(end(-8.0, 8.0), end(-8.0, 8.0)));
            over_corner.push(segment(end(10.05, 12.0), end(10.05, 12.0)));
            let mut end = || {
                let (angle, r) = (dice.between(-0.6, 2.2), dice.between(0.05, 3.0));
                [r * angle.sin(), dice.between(-8.0, 8.0), r * angle.cos()]
            };
            around.push(segment(end(), end()));
        }
        let with = block(true);
        let without = block(false);
        for (name, segments, at_least) in [
            ("over the edge", &over_edge, 590),
            ("around the edge", &around, 500),
            ("over the corner", &over_corner, 590),
        ] {
            let answers = run_on(&with, segments, f64::INFINITY, false);
            let (sure, worst) = judge(&answers, segments, from_block);
            let bare = run_on(&without, segments, f64::INFINITY, false);
            let (sure_bare, worst_bare) = judge(&bare, segments, from_block);
            println!(
                "{name}: with curves {sure} of 600 sure (worst {worst:e}), \
                 without {sure_bare} (worst {worst_bare:e})"
            );
            assert!(sure >= at_least, "{name}: {sure}");
            if name != "around the edge" {
                assert_eq!(sure_bare, 0, "{name}");
            }
        }
        // Over an edge that came without its curve: undecided, with curves or without.
        let lost = segment([-20.5, 0.0, 0.5], [-20.3, 1.0, 0.4]);
        assert_eq!(
            run_on(&with, &[lost], f64::INFINITY, false)[0].status,
            UNDECIDED
        );
    }

    /// How many of `segments` are answered "sure" – none of them farther than the least
    /// of what the search for points vouches for at 65 places along it.
    fn never_above_its_points(base: &FootBase, segments: &[Segment]) -> usize {
        let places = 65usize;
        let samples: Vec<V> = segments
            .iter()
            .flat_map(|s| (0..places).map(move |i| at(s, i as f64 / (places - 1) as f64)))
            .collect();
        let feet = surface_foot::run_on(base, &samples, f64::INFINITY);
        let answers = run_on(base, segments, f64::INFINITY, false);
        let mut sure = 0;
        for (k, answer) in answers.iter().enumerate() {
            if answer.status != SURE {
                assert_eq!(answer.status, UNDECIDED, "{answer:?}");
                continue;
            }
            sure += 1;
            let least = feet[k * places..(k + 1) * places]
                .iter()
                .filter(|f| f.status == SURE || f.status == SURE_EDGE)
                .map(|f| f.distance)
                .fold(f64::INFINITY, f64::min);
            assert!(
                answer.distance <= least + 1e-9,
                "{:?}: {answer:?}, but a point of it is at {least}",
                segments[k]
            );
        }
        sure
    }

    /// A quarter of a cylinder of radius 5 around the z axis, seen from its hollow side
    /// and meshed coarsely; at the x axis it ends in an outer edge (with its curve), where
    /// a wall leads away from it.
    fn coarse_hollow() -> FootBase {
        let mut part = Part::default();
        let stray = part.add(cylinder(5.0, 10.0), 4, 3, |_, _| true);
        part.add(
            plane([5.0, 0.0, 0.0], [3.0, -3.0, 0.0], [0.0, 0.0, 10.0]),
            3,
            3,
            |_, _| true,
        );
        part.curves.push(line([5.0, 0.0, 0.0], [5.0, 0.0, 10.0]));
        part.base(1.5 * stray)
    }

    /// The case of a real part. Seen from its hollow side a surface is the farther the
    /// closer a point is to the middle of its curvature, so along a segment that passes
    /// its closest place to that middle the distance has a hump and a low point at each
    /// end. The mesh may lead to the wrong one – its flat triangles lean a little
    /// differently – and next to an outer edge the winner is then the edge, which knows
    /// nothing of the surface. Here the segments are short, 2 mm from the cylinder; the
    /// first 500 are made for the trap, the others lie anywhere over the edge.
    #[test]
    fn a_hollow_surface_is_lowest_at_an_end() {
        let base = coarse_hollow();
        let mut dice = Dice(41);
        let mut segments = Vec::new();
        for _ in 0..500 {
            // Across the direction to the axis: A a little before the closest place to
            // the axis, B farther behind it and just inside the edge (by `inside` rad).
            // The triangle under both leans by 11° and makes A the closer end.
            let (rho, before) = (dice.between(2.9, 3.1), dice.between(0.003, 0.015));
            let (behind, inside) = (dice.between(0.03, 0.05), dice.between(0.0002, 0.004));
            let turn = behind / rho + inside;
            let middle = [rho * turn.cos(), rho * turn.sin()];
            let along = [-turn.sin(), turn.cos()];
            let z = dice.between(2.0, 8.0);
            segments.push(segment(
                [
                    middle[0] + before * along[0],
                    middle[1] + before * along[1],
                    z,
                ],
                [
                    middle[0] - behind * along[0],
                    middle[1] - behind * along[1],
                    z + dice.between(-0.01, 0.01),
                ],
            ));
        }
        for _ in 0..1000 {
            let (rho, angle) = (dice.between(2.9, 3.1), dice.between(-0.02, 0.1));
            let a = [rho * angle.cos(), rho * angle.sin(), dice.between(2.0, 8.0)];
            let b = a.map(|c| c + dice.between(-0.05, 0.05));
            segments.push(segment(a, b));
        }
        let sure = never_above_its_points(&base, &segments);
        println!("hollow: {sure} of 1500 sure");
        assert!(sure >= 1000, "{sure}");
        // The truth is known as well: nothing but the cylinder or its edge is closest.
        let answers = run_on(&base, &segments, f64::INFINITY, false);
        let (_, worst) = judge(&answers, &segments, |s| {
            lowest(|t| {
                let p = at(s, t);
                if p[1] >= 0.0 {
                    5.0 - p[0].hypot(p[1])
                } else {
                    (5.0 - p[0]).hypot(p[1])
                }
            })
        });
        println!("hollow: worst {worst:e}");
    }

    /// Edge, corner and rim once more, against the search for points itself.
    #[test]
    fn sure_segments_are_never_above_their_points() {
        let mut dice = Dice(42);
        let block = block(true);
        let mut segments = Vec::new();
        for _ in 0..800 {
            // Around the edge between top and wall, and around its end at y = 10.
            let mut end = || {
                let (angle, r) = (dice.between(-0.6, 2.2), dice.between(0.05, 3.0));
                [r * angle.sin(), dice.between(7.0, 12.0), r * angle.cos()]
            };
            segments.push(segment(end(), end()));
        }
        let sure = never_above_its_points(&block, &segments);
        println!("edge and corner: {sure} of 800 sure");
        assert!(sure >= 500, "{sure}");

        let (disc, _) = disc(true);
        let mut segments = Vec::new();
        for k in 0..800 {
            let (angle, turn) = (0.5 + 5.0 * k as f64 / 800.0, dice.between(-0.08, 0.08));
            let mut end = |angle: f64| {
                let rho = dice.between(11.0, 18.0);
                [
                    rho * angle.cos(),
                    rho * angle.sin(),
                    dice.between(0.05, 3.0) * if dice.next() < 0.5 { 1.0 } else { -1.0 },
                ]
            };
            segments.push(segment(end(angle), end(angle + turn)));
        }
        let sure = never_above_its_points(&disc, &segments);
        println!("rim: {sure} of 800 sure");
        assert!(sure >= 400, "{sure}");
    }

    /// A full circle of radius `r` around the z axis in the plane z = 0.
    fn circle(r: f64) -> Curve {
        let w = FRAC_1_SQRT_2;
        let corners = [
            [1.0, 0.0],
            [1.0, 1.0],
            [0.0, 1.0],
            [-1.0, 1.0],
            [-1.0, 0.0],
            [-1.0, -1.0],
            [0.0, -1.0],
            [1.0, -1.0],
            [1.0, 0.0],
        ];
        let poles: Vec<V> = corners.iter().map(|c| [r * c[0], r * c[1], 0.0]).collect();
        let weights: Vec<f64> = (0..9).map(|i| if i % 2 == 0 { 1.0 } else { w }).collect();
        let knots = vec![
            0.0, 0.0, 0.0, 0.25, 0.25, 0.5, 0.5, 0.75, 0.75, 1.0, 1.0, 1.0,
        ];
        Curve::new(2, knots, &poles, &weights, [0.0, 1.0]).unwrap()
    }

    /// A flat disc of radius 15 around the origin, cut out of a larger plane and meshed
    /// in rings; with the circle of its rim or without. Returns the mesh tolerance too.
    fn disc(curve: bool) -> (FootBase, f64) {
        let (r, spokes, rings) = (15.0, 120usize, 6usize);
        let mut part = Part::default();
        part.surfaces.push(plane(
            [-20.0, -20.0, 0.0],
            [40.0, 0.0, 0.0],
            [0.0, 40.0, 0.0],
        ));
        part.points.push([0.0; 3]);
        for ring in 1..=rings {
            for spoke in 0..spokes {
                let angle = std::f64::consts::TAU * spoke as f64 / spokes as f64;
                let rho = r * ring as f64 / rings as f64;
                part.points
                    .push([rho * angle.cos(), rho * angle.sin(), 0.0]);
            }
        }
        let index = |ring: usize, spoke: usize| (1 + (ring - 1) * spokes + spoke % spokes) as u32;
        for spoke in 0..spokes {
            part.triangles
                .push([0, index(1, spoke), index(1, spoke + 1)]);
            for ring in 1..rings {
                let (a, b) = (index(ring, spoke), index(ring, spoke + 1));
                let (c, d) = (index(ring + 1, spoke), index(ring + 1, spoke + 1));
                part.triangles.extend([[a, c, d], [a, d, b]]);
            }
        }
        part.faces = vec![0; part.triangles.len()];
        if curve {
            part.curves.push(circle(r));
        }
        // The rim sags from the circle by the height of its chords.
        let sag = r * (1.0 - (std::f64::consts::PI / spokes as f64).cos());
        (part.base(1.5 * sag), 1.5 * sag)
    }

    #[test]
    fn over_the_rim_of_a_trimmed_disc() {
        let r = 15.0;
        let from_disc = |s: &Segment| {
            lowest(|t| {
                let p = at(s, t);
                let rho = p[0].hypot(p[1]);
                if rho <= r {
                    p[2].abs()
                } else {
                    (rho - r).hypot(p[2])
                }
            })
        };
        let mut dice = Dice(26);
        let mut over_rim = Vec::new();
        let mut across = Vec::new();
        for _ in 0..600 {
            let mut end = |angle: f64, low: f64, high: f64| {
                let rho = dice.between(low, high);
                [
                    rho * angle.cos(),
                    rho * angle.sin(),
                    dice.between(0.3, 3.0) * if dice.next() < 0.5 { 1.0 } else { -1.0 },
                ]
            };
            let angle = 0.5 + 5.0 * over_rim.len() as f64 / 600.0;
            over_rim.push(segment(
                end(angle, r + 0.3, r + 3.0),
                end(angle + 0.05, r + 0.3, r + 3.0),
            ));
            across.push(segment(
                end(angle, r - 4.0, r - 0.2),
                end(angle + 0.05, r + 0.2, r + 4.0),
            ));
        }
        let (with, _) = disc(true);
        let (without, _) = disc(false);
        // (A few rim edges at the start of the circle find no curve: the closest probe
        // there may be the circle's other end. The segments keep away from them.)
        assert!(with.bare <= 6 && with.borders == 120, "{}", with.bare);
        for (name, segments, at_least) in [
            ("over the rim", &over_rim, 590),
            ("across the rim", &across, 450),
        ] {
            let (sure, worst) = judge(
                &run_on(&with, segments, f64::INFINITY, false),
                segments,
                from_disc,
            );
            let (sure_bare, _) = judge(
                &run_on(&without, segments, f64::INFINITY, false),
                segments,
                from_disc,
            );
            println!(
                "{name}: with the circle {sure} of 600 sure (worst {worst:e}), without {sure_bare}"
            );
            assert!(sure >= at_least, "{name}: {sure}");
            if name == "over the rim" {
                assert_eq!(sure_bare, 0);
            }
        }
    }

    /// A block 30 × 20 × 10 from six flat faces with its twelve edges; `open` leaves the
    /// top away.
    fn cuboid(open: bool) -> FootBase {
        let (x, y, z) = (30.0, 20.0, 10.0);
        let mut part = Part::default();
        let mut face = |origin: V, a: V, b: V| {
            part.add(plane(origin, a, b), 6, 6, |_, _| true);
        };
        face([0.0; 3], [x, 0.0, 0.0], [0.0, y, 0.0]);
        face([0.0; 3], [x, 0.0, 0.0], [0.0, 0.0, z]);
        face([0.0, y, 0.0], [x, 0.0, 0.0], [0.0, 0.0, z]);
        face([0.0; 3], [0.0, y, 0.0], [0.0, 0.0, z]);
        face([x, 0.0, 0.0], [0.0, y, 0.0], [0.0, 0.0, z]);
        if !open {
            face([0.0, 0.0, z], [x, 0.0, 0.0], [0.0, y, 0.0]);
        }
        for (i, j) in [(0.0, 0.0), (0.0, 1.0), (1.0, 0.0), (1.0, 1.0)] {
            part.curves
                .push(line([0.0, i * y, j * z], [x, i * y, j * z]));
            part.curves
                .push(line([i * x, 0.0, j * z], [i * x, y, j * z]));
            part.curves
                .push(line([i * x, j * y, 0.0], [i * x, j * y, z]));
        }
        part.base(1e-3)
    }

    #[test]
    fn inside_a_closed_block_is_its_own_answer() {
        let (low, high) = ([0.0; 3], [30.0, 20.0, 10.0]);
        let closed = cuboid(false);
        let open = cuboid(true);
        assert!(closed.closed && !open.closed);
        assert_eq!(closed.bare, 0);
        let mut dice = Dice(27);
        let mut within = Vec::new();
        let mut outside = Vec::new();
        let mut through = Vec::new();
        for _ in 0..500 {
            let mut end = |margin: f64| [0, 1, 2].map(|k| dice.between(margin, high[k] - margin));
            within.push(segment(end(0.5), end(0.5)));
            // Outside: both ends beyond the same face, up to 8 mm off, anywhere along it –
            // also over its edges and corners.
            let axis = (dice.next() * 3.0) as usize;
            let up = dice.next() < 0.5;
            let mut end = || {
                let mut p = [0, 1, 2].map(|k| dice.between(-6.0, high[k] + 6.0));
                let off = dice.between(0.05, 8.0);
                p[axis] = if up { high[axis] + off } else { -off };
                p
            };
            outside.push(segment(end(), end()));
            let mut out = end();
            out[(axis + 1) % 3] = dice.between(1.0, high[(axis + 1) % 3] - 1.0);
            out[(axis + 2) % 3] = dice.between(1.0, high[(axis + 2) % 3] - 1.0);
            let inner = [0, 1, 2].map(|k| dice.between(1.0, high[k] - 1.0));
            through.push(segment(out, inner));
        }
        // In the block: status 4, distance 0.
        let answers = run_on(&closed, &within, f64::INFINITY, true);
        let inside = answers.iter().filter(|a| a.status == INSIDE).count();
        println!("block: {inside} of 500 inner segments answered \"inside\"");
        assert!(inside >= 495, "{inside}");
        for answer in &answers {
            assert!(answer.status == INSIDE || answer.status == UNDECIDED);
            if answer.status == INSIDE {
                assert_eq!(answer.distance, 0.0);
            }
        }
        // Asked as a part that is no solid, the same segments have a distance to the walls.
        let walls = |s: &Segment| {
            lowest(|t| {
                let p = at(s, t);
                (0..3)
                    .map(|k| p[k].min(high[k] - p[k]))
                    .fold(f64::INFINITY, f64::min)
            })
        };
        let (sure, worst) = judge(
            &run_on(&closed, &within, f64::INFINITY, false),
            &within,
            walls,
        );
        println!("block, inner segments to the walls: {sure} of 500 sure, worst {worst:e}");
        assert!(sure >= 300, "{sure}");
        // Without its top the block has no inside: undecided.
        for answer in run_on(&open, &within, f64::INFINITY, true) {
            assert_eq!(answer.status, UNDECIDED, "{answer:?}");
        }
        // Outside: the plain distance, also over edges and corners.
        let from_block = |s: &Segment| lowest(|t| from_box(at(s, t), low, high));
        let answers = run_on(&closed, &outside, f64::INFINITY, true);
        let (sure, worst) = judge(&answers, &outside, from_block);
        println!("block, outside: {sure} of 500 sure, worst {worst:e}");
        assert!(sure >= 480, "{sure}");
        assert!(answers.iter().all(|a| a.status != INSIDE));
        for answer in run_on(&open, &outside, f64::INFINITY, true) {
            assert_eq!(answer.status, UNDECIDED, "{answer:?}");
        }
        // From outside into the block: distance 0, never "inside", never a distance.
        let answers = run_on(&closed, &through, f64::INFINITY, true);
        let touching = answers.iter().filter(|a| a.status == SURE).count();
        println!("block, piercing: {touching} of 500 sure");
        assert!(touching >= 490, "{touching}");
        for answer in &answers {
            assert!(answer.status == SURE || answer.status == UNDECIDED);
            if answer.status == SURE {
                assert!(answer.distance <= TOUCH, "{answer:?}");
            }
        }
        // Too far to look at: outside stays "too far", deep inside is "inside".
        let far = run_on(
            &closed,
            &[
                segment([15.0, 10.0, 30.0], [16.0, 10.0, 31.0]),
                segment([15.0, 10.0, 5.0], [16.0, 10.0, 5.5]),
            ],
            1.0,
            true,
        );
        assert_eq!((far[0].status, far[0].distance), (TOO_FAR, f64::INFINITY));
        assert_eq!((far[1].status, far[1].distance), (INSIDE, 0.0));
        let far = run_on(
            &open,
            &[segment([15.0, 10.0, 5.0], [16.0, 10.0, 5.5])],
            1.0,
            true,
        );
        assert_eq!(far[0].status, UNDECIDED);
        // Closer than 4 τ without touching: the side is not certain.
        let close = segment([10.0, 10.0, 10.002], [11.0, 10.0, 10.002]);
        assert_eq!(
            run_on(&closed, &[close], f64::INFINITY, true)[0].status,
            UNDECIDED
        );
        let answer = run_on(&closed, &[close], f64::INFINITY, false)[0];
        assert_eq!(answer.status, SURE);
        assert!((answer.distance - 0.002).abs() < 1e-12);
    }

    /// An eighth of a sphere as `surface_foot::tests::sphere`, mirrored by `signs`.
    fn octant(r: f64, signs: V) -> Surface {
        let w = FRAC_1_SQRT_2;
        let equator = [[r, 0.0, 0.0], [r, r, 0.0], [0.0, r, 0.0]];
        let around = [1.0, w, 1.0];
        let mut poles = Vec::new();
        let mut weights = Vec::new();
        for i in 0..3 {
            let e = equator[i];
            for p in [e, [e[0], e[1], r], [0.0, 0.0, r]] {
                poles.push([0, 1, 2].map(|k| p[k] * signs[k]));
            }
            weights.extend([around[i], around[i] * w, around[i]]);
        }
        let knots = vec![0.0, 0.0, 0.0, 1.0, 1.0, 1.0];
        Surface::new(
            2,
            2,
            3,
            3,
            knots.clone(),
            knots,
            &poles,
            &weights,
            [0.0, 1.0, 0.0, 1.0],
        )
        .unwrap()
    }

    #[test]
    fn inside_a_closed_sphere() {
        let r = 25.0;
        let mut part = Part::default();
        let mut stray = 0.0_f64;
        for x in [1.0, -1.0] {
            for y in [1.0, -1.0] {
                for z in [1.0, -1.0] {
                    stray = stray.max(part.add(octant(r, [x, y, z]), 32, 32, |_, _| true));
                }
            }
        }
        let base = part.base(1.5 * stray);
        assert!(base.closed);
        let mut dice = Dice(28);
        let ball = |dice: &mut Dice, low: f64, high: f64| loop {
            let p = [0, 1, 2].map(|_| dice.between(-high, high));
            let rho = dot(p, p).sqrt();
            if rho > low && rho < high {
                return p;
            }
        };
        let within: Vec<Segment> = (0..500)
            .map(|_| segment(ball(&mut dice, 0.0, r - 0.5), ball(&mut dice, 0.0, r - 0.5)))
            .collect();
        let answers = run_on(&base, &within, f64::INFINITY, true);
        let inside = answers.iter().filter(|a| a.status == INSIDE).count();
        println!("sphere: {inside} of 500 inner segments answered \"inside\"");
        assert!(inside >= 300, "{inside}");
        assert!(answers
            .iter()
            .all(|a| a.status == INSIDE || a.status == UNDECIDED));
        // With a reach of 2 mm the deep ones are not even measured – and still inside.
        let answers = run_on(&base, &within, 2.0, true);
        assert!(answers.iter().filter(|a| a.status == INSIDE).count() >= 400);
        assert!(answers
            .iter()
            .all(|a| a.status == INSIDE || a.status == UNDECIDED));
        // Outside: short chords 2 … 6 mm off; near the joints of the eighths (which came
        // without curves) undecided, nowhere wrong, nowhere inside.
        let outside: Vec<Segment> = (0..500)
            .map(|_| {
                let a = ball(&mut dice, r + 2.0, r + 6.0);
                let b = [0, 1, 2].map(|k| a[k] + dice.between(-1.0, 1.0));
                segment(a, b)
            })
            .collect();
        let answers = run_on(&base, &outside, f64::INFINITY, true);
        let (sure, worst) = judge(&answers, &outside, |s| from_sphere(s, r));
        println!("sphere, outside: {sure} of 500 sure, worst {worst:e}");
        assert!(sure >= 250, "{sure}");
        assert!(answers.iter().all(|a| a.status != INSIDE));
    }

    #[test]
    fn a_segment_without_length_is_a_point() {
        let base = cuboid(false);
        let mut dice = Dice(29);
        let points: Vec<V> = (0..600)
            .map(|_| {
                [
                    dice.between(-5.0, 35.0),
                    dice.between(-5.0, 25.0),
                    dice.between(-5.0, 15.0),
                ]
            })
            .collect();
        let feet = surface_foot::run_on(&base, &points, f64::INFINITY);
        for long in [0.0, 1e-13] {
            let segments: Vec<Segment> = points
                .iter()
                .map(|&p| segment(p, [p[0] + long, p[1], p[2]]))
                .collect();
            let answers = run_on(&base, &segments, f64::INFINITY, false);
            let mut both = 0;
            for (answer, foot) in answers.iter().zip(&feet) {
                if foot.status == SURE || foot.status == SURE_EDGE {
                    // Whatever the point search vouches for, the segment search finds too.
                    assert_eq!(answer.status, SURE, "{foot:?} vs {answer:?}");
                    both += 1;
                }
                if answer.status == SURE {
                    assert_eq!(answer.t, 0.0);
                    assert!((answer.distance - foot.distance).abs() < 1e-12);
                    if foot.status != UNDECIDED {
                        assert!(distance(answer.point, foot.point) < 1e-9);
                    }
                }
            }
            assert!(both >= 400, "{both}");
        }
    }

    #[test]
    fn broken_segments_and_empty_parts_are_answered() {
        let base = cuboid(false);
        let answers = run_on(
            &base,
            &[
                [f64::NAN, 0.0, 12.0, 1.0, 1.0, 12.0],
                [0.0, 0.0, 12.0, 1.0, f64::INFINITY, 12.0],
            ],
            f64::INFINITY,
            true,
        );
        for answer in answers {
            assert_eq!(answer.status, UNDECIDED);
            assert!(answer.distance.is_nan() && answer.t.is_nan());
        }
        let empty = surface_foot::base(surface_foot::FootJob {
            surfaces: Vec::new(),
            points: Vec::new(),
            triangles: Vec::new(),
            faces: Vec::new(),
            tolerance: 0.01,
            curves: Vec::new(),
        })
        .unwrap();
        assert!(!empty.closed);
        let s = [segment([0.0; 3], [1.0, 0.0, 0.0])];
        assert_eq!(run_on(&empty, &s, 5.0, false)[0].status, TOO_FAR);
        assert_eq!(run_on(&empty, &s, 5.0, true)[0].status, UNDECIDED);
        assert_eq!(run_on(&base, &[], 5.0, true).len(), 0);
        assert_eq!(SegmentAnswer::bare(INSIDE, 0.0).row()[..2], [4.0, 0.0]);
    }

    /// The wavy surface as the top of a closed body: walls down to a flat bottom whose
    /// outline is the surface's own, every face meshed with `cells` along each side.
    fn wavy_body(n: usize, cells: usize) -> (Part, Surface, f64) {
        let mut poles = Vec::new();
        for i in 0..n {
            for j in 0..n {
                let (a, b) = (i as f64 / (n - 1) as f64, j as f64 / (n - 1) as f64);
                poles.push([
                    100.0 * a + 2.0 * (7.0 * b).sin(),
                    80.0 * b + 1.5 * (5.0 * a).cos(),
                    6.0 * (4.0 * a).sin() * (3.0 * b).cos() + 3.0 * a * b,
                ]);
            }
        }
        let floor = -25.0;
        let sheet = |poles: &[V]| {
            Surface::new(
                3,
                3,
                n,
                n,
                clamped(3, n),
                clamped(3, n),
                poles,
                &vec![1.0; n * n],
                [0.0, 1.0, 0.0, 1.0],
            )
            .unwrap()
        };
        let flat: Vec<V> = poles.iter().map(|p| [p[0], p[1], floor]).collect();
        let mut part = Part::default();
        let stray = part.add(sheet(&poles), cells, cells, |_, _| true);
        part.add(sheet(&flat), cells, cells, |_, _| true);
        // A wall under one side of the sheet: its poles, and the same on the floor.
        let mut wall = |side: Vec<V>| {
            let both: Vec<V> = side
                .iter()
                .flat_map(|p| [[p[0], p[1], floor], *p])
                .collect();
            let surface = Surface::new(
                3,
                1,
                n,
                2,
                clamped(3, n),
                vec![0.0, 0.0, 1.0, 1.0],
                &both,
                &vec![1.0; 2 * n],
                [0.0, 1.0, 0.0, 1.0],
            )
            .unwrap();
            part.add(surface, cells, 2, |_, _| true);
        };
        wall((0..n).map(|i| poles[i * n]).collect());
        wall((0..n).map(|i| poles[i * n + n - 1]).collect());
        wall((0..n).map(|j| poles[j]).collect());
        wall((0..n).map(|j| poles[(n - 1) * n + j]).collect());
        (part, sheet(&poles), stray)
    }

    #[test]
    fn wavy_body_inside_and_outside() {
        let (part, twin, stray) = wavy_body(9, 120);
        let same = wavy(9, false);
        for (u, v) in [(0.0, 0.3), (0.7, 1.0), (0.41, 0.77)] {
            assert!(distance(twin.point(u, v), same.point(u, v)) < 1e-12);
        }
        let base = part.base(1.5 * stray);
        assert!(base.closed);
        let mut dice = Dice(30);
        let above = offset_path(&twin, &mut dice, 300, 3.0);
        let below = offset_path(&twin, &mut dice, 300, -3.0);
        let answers = run_on(&base, &above, f64::INFINITY, true);
        let sure = answers.iter().filter(|a| a.status == SURE).count();
        assert!(answers.iter().all(|a| a.status != INSIDE));
        let answers = run_on(&base, &below, f64::INFINITY, true);
        let inside = answers.iter().filter(|a| a.status == INSIDE).count();
        assert!(answers.iter().all(|a| a.status != SURE));
        println!("wavy body: {sure} of 300 above sure, {inside} of 300 below inside");
        assert!(sure >= 285 && inside >= 285, "{sure}, {inside}");
    }

    /// Times 35 000 short segments of a ball's path over a finely meshed closed body:
    /// `cargo test --release --lib segments_timed -- --ignored --nocapture`.
    #[test]
    #[ignore]
    fn segments_timed() {
        let (part, twin, stray) = wavy_body(12, 600);
        let triangles = part.triangles.len();
        let started = std::time::Instant::now();
        let base = part.base(1.5 * stray);
        let prepared = started.elapsed();
        assert!(base.closed);
        // Lines along u, 3 mm above the surface, a step of about 0.25 mm.
        let (rows, steps) = (100, 350);
        let mut segments = Vec::new();
        for row in 0..rows {
            let v = 0.04 + 0.92 * row as f64 / (rows - 1) as f64;
            let station = |k: usize| lifted(&twin, 0.04 + 0.92 * k as f64 / steps as f64, v, 3.0);
            for k in 0..steps {
                segments.push(segment(station(k), station(k + 1)));
            }
        }
        let timed = |solid: bool| {
            let started = std::time::Instant::now();
            let answers = run_on(&base, &segments, f64::INFINITY, solid);
            (answers, started.elapsed())
        };
        let (answers, all) = timed(true);
        let (_, all_no_side) = timed(false);
        let single = rayon::ThreadPoolBuilder::new()
            .num_threads(1)
            .build()
            .unwrap();
        let (_, one) = single.install(|| timed(true));
        let (_, one_no_side) = single.install(|| timed(false));
        let count = |status: u8| answers.iter().filter(|a| a.status == status).count();
        println!(
            "{triangles} triangles, tolerance {:.2e} mm, prepared in {prepared:.2?}; {} segments: \
             {all:.2?} on {} threads ({all_no_side:.2?} without the side), {one:.2?} on one \
             ({one_no_side:.2?} without the side); {} sure, {} undecided, {} inside",
            1.5 * stray,
            segments.len(),
            rayon::current_num_threads(),
            count(SURE),
            count(UNDECIDED),
            count(INSIDE),
        );
        let mut worst = 0.0_f64;
        let mut compared = 0;
        for (answer, s) in answers.iter().zip(&segments).step_by(499) {
            if answer.status != SURE {
                continue;
            }
            if let Some(truth) = by_points(&base, &twin, s) {
                worst = worst.max((answer.distance - truth).abs());
                compared += 1;
            }
        }
        println!("largest difference to the points along {compared} segments: {worst:e} mm");
        assert!(worst < 1e-9);
    }
}
