//! Distance from bodies along a segment – capsules and flat-ended cylinders – to a
//! triangle mesh. This is the collision check of tool holder and shank against the part.
//!
//! For each segment (`from`, `to`, `radius`) the answer is the smallest, over all
//! triangles within reach, of
//!
//! ```text
//! distance(segment, triangle) − radius              the capsule
//! max(that, slab distance)                          a flat-ended cylinder (`flat`)
//! ```
//!
//! where the slab distance is how far the triangle lies entirely below the start plane or
//! entirely beyond the end plane of the cylinder. Negative values say how deep the mesh
//! reaches into the body. Results are capped at `reach − radius`: farther triangles are
//! not looked at.
//!
//! For a flat-ended cylinder the capsule overstates the body at its end edges (the
//! rounded end reaches where the flat end does not). Where a sharper lower bound
//! (`cylinder_bound`) proves the triangle stays clear of the true cylinder, that bound is
//! taken instead – even when the capsule said "inside".
//!
//! `cylinder_bound` looks along one direction per triangle only. Beside a slope it can be far
//! below the distance (0 instead of 0.9 mm at an end mill Ø 12 over a free-form face). With
//! `sharp` (op 41) a flat-ended cylinder gets its distance to the triangle itself, found by
//! approaching with the closest points of two convex bodies (`cylinder_triangle`).
//!
//! Without `sharp` this mirrors the addon's `netzabstand.Netz.kapseln` with `zylinder_schranke`. Unlike
//! the addon, the kernel never gives up on a crowded query – it keeps no table of all
//! pairs, only a tree of boxes over the triangles (`box_tree.rs`). The search follows the
//! box that can lie deepest in the body first; one that cannot lie deeper than what is
//! already found falls away with every triangle in it. The smallest distance does not depend
//! on the order of looking, except in its last digit: whether a triangle is worth a closer
//! look is decided by comparing rounded numbers.
//!
//! Parallel: segments are independent; each thread takes its share and only reads the
//! tree.

use crate::box_tree::{self, box_of, Aabb, Tree};
use rayon::prelude::*;

pub struct CapsulesJob {
    pub threads: u32,
    pub points: Vec<[f64; 3]>,
    pub triangles: Vec<[u32; 3]>,
    /// Segments as (from x, y, z, to x, y, z, radius, flat 0/1).
    pub segments: Vec<[f64; 8]>,
    /// Triangles farther than this from a segment are not looked at.
    pub reach: f64,
    /// A segment may stop searching once its distance is below this (−inf: exact).
    pub stop: f64,
}

type V = [f64; 3];

#[inline]
fn sub(a: V, b: V) -> V {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}
#[inline]
fn add(a: V, b: V) -> V {
    [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
}
#[inline]
fn scale(a: V, s: f64) -> V {
    [a[0] * s, a[1] * s, a[2] * s]
}
#[inline]
fn dot(a: V, b: V) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}
#[inline]
fn cross(a: V, b: V) -> V {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}
#[inline]
fn norm(a: V) -> f64 {
    dot(a, a).sqrt()
}

/// Closest point on triangle (a, b, c) to p (Ericson, Real-Time Collision Detection 5.1.5).
fn closest_on_triangle(p: V, a: V, b: V, c: V) -> V {
    let (ab, ac, ap) = (sub(b, a), sub(c, a), sub(p, a));
    let (d1, d2) = (dot(ab, ap), dot(ac, ap));
    if d1 <= 0.0 && d2 <= 0.0 {
        return a;
    }
    let bp = sub(p, b);
    let (d3, d4) = (dot(ab, bp), dot(ac, bp));
    if d3 >= 0.0 && d4 <= d3 {
        return b;
    }
    let vc = d1 * d4 - d3 * d2;
    if vc <= 0.0 && d1 >= 0.0 && d3 <= 0.0 {
        return add(a, scale(ab, d1 / (d1 - d3)));
    }
    let cp = sub(p, c);
    let (d5, d6) = (dot(ab, cp), dot(ac, cp));
    if d6 >= 0.0 && d5 <= d6 {
        return c;
    }
    let vb = d5 * d2 - d1 * d6;
    if vb <= 0.0 && d2 >= 0.0 && d6 <= 0.0 {
        return add(a, scale(ac, d2 / (d2 - d6)));
    }
    let va = d3 * d6 - d5 * d4;
    if va <= 0.0 && (d4 - d3) >= 0.0 && (d5 - d6) >= 0.0 {
        return add(b, scale(sub(c, b), (d4 - d3) / ((d4 - d3) + (d5 - d6))));
    }
    let denom = 1.0 / (va + vb + vc);
    add(a, add(scale(ab, vb * denom), scale(ac, vc * denom)))
}

/// Where segments p0–p1 and q0–q1 are closest: the places (s, t) along each, 0 … 1
/// (Ericson 5.1.9).
fn segment_segment_at(p0: V, p1: V, q0: V, q1: V) -> (f64, f64) {
    let (d1, d2, r) = (sub(p1, p0), sub(q1, q0), sub(p0, q0));
    let (a, e, f) = (dot(d1, d1), dot(d2, d2), dot(d2, r));
    if a <= 1e-24 && e <= 1e-24 {
        return (0.0, 0.0);
    }
    if a <= 1e-24 {
        return (0.0, (f / e).clamp(0.0, 1.0));
    }
    let c = dot(d1, r);
    if e <= 1e-24 {
        return ((-c / a).clamp(0.0, 1.0), 0.0);
    }
    let b = dot(d1, d2);
    let denom = a * e - b * b;
    let mut s = if denom > 1e-24 {
        ((b * f - c * e) / denom).clamp(0.0, 1.0)
    } else {
        0.0
    };
    let mut t = (b * s + f) / e;
    if t < 0.0 {
        t = 0.0;
        s = (-c / a).clamp(0.0, 1.0);
    } else if t > 1.0 {
        t = 1.0;
        s = ((b - c) / a).clamp(0.0, 1.0);
    }
    (s, t)
}

/// Distance between segments p0–p1 and q0–q1, with the places (s, t) along each where
/// they are closest.
pub fn segment_segment_closest(p0: V, p1: V, q0: V, q1: V) -> (f64, f64, f64) {
    let (s, t) = segment_segment_at(p0, p1, q0, q1);
    let (d1, d2) = (sub(p1, p0), sub(q1, q0));
    (
        norm(sub(add(p0, scale(d1, s)), add(q0, scale(d2, t)))),
        s,
        t,
    )
}

/// Distance between segments p0–p1 and q0–q1.
fn segment_segment(p0: V, p1: V, q0: V, q1: V) -> f64 {
    segment_segment_closest(p0, p1, q0, q1).0
}

/// Where segment p0–p1 passes through triangle (a, b, c): the place along the segment,
/// 0 … 1; None where it does not. (Möller–Trumbore.)
fn segment_crosses_triangle(p0: V, p1: V, a: V, b: V, c: V) -> Option<f64> {
    let dir = sub(p1, p0);
    let (e1, e2) = (sub(b, a), sub(c, a));
    let h = cross(dir, e2);
    let det = dot(e1, h);
    if det.abs() < 1e-15 {
        return None;
    }
    let inv = 1.0 / det;
    let s = sub(p0, a);
    let u = inv * dot(s, h);
    if !(0.0..=1.0).contains(&u) {
        return None;
    }
    let q = cross(s, e1);
    let v = inv * dot(dir, q);
    if v < 0.0 || u + v > 1.0 {
        return None;
    }
    let t = inv * dot(e2, q);
    (0.0..=1.0).contains(&t).then_some(t)
}

/// Exact distance between a segment and a triangle; 0 where it passes through.
pub fn segment_triangle(p0: V, p1: V, a: V, b: V, c: V) -> f64 {
    if segment_crosses_triangle(p0, p1, a, b, c).is_some() {
        return 0.0;
    }
    let mut d = norm(sub(p0, closest_on_triangle(p0, a, b, c)));
    d = d.min(norm(sub(p1, closest_on_triangle(p1, a, b, c))));
    d = d.min(segment_segment(p0, p1, a, b));
    d = d.min(segment_segment(p0, p1, b, c));
    d.min(segment_segment(p0, p1, c, a))
}

/// As `segment_triangle`, with the closest pair: the distance, the place along the
/// segment (0 … 1) and the point of the triangle. Where several pairs are equally close
/// (a segment parallel to the triangle) it is one of them.
pub fn segment_triangle_closest(p0: V, p1: V, a: V, b: V, c: V) -> (f64, f64, V) {
    if let Some(t) = segment_crosses_triangle(p0, p1, a, b, c) {
        return (0.0, t, add(p0, scale(sub(p1, p0), t)));
    }
    let on = closest_on_triangle(p0, a, b, c);
    let mut best = (norm(sub(p0, on)), 0.0, on);
    let on = closest_on_triangle(p1, a, b, c);
    let d = norm(sub(p1, on));
    if d < best.0 {
        best = (d, 1.0, on);
    }
    for (q0, q1) in [(a, b), (b, c), (c, a)] {
        let (d, s, t) = segment_segment_closest(p0, p1, q0, q1);
        if d < best.0 {
            best = (d, s, add(q0, scale(sub(q1, q0), t)));
        }
    }
    best
}

/// Sine and cosine of the angles of `cylinder_bound`, computed once.
static ANGLES: std::sync::OnceLock<[(f64, f64); 7]> = std::sync::OnceLock::new();

/// Lower bound on the distance from a triangle to the flat-ended cylinder (axis from
/// `start` along the unit vector `axis`, `length` long, `radius`), sharper than the
/// capsule at the end edges.
///
/// For a point q the distance to the cylinder is √(x² + e²): x = max(ρ − r, 0) with ρ the
/// distance from the axis, e the overhang beyond the end planes. For any direction n
/// across the axis ρ ≥ n·(q − start), and for any angle φ in [0°, 90°]
/// √(x² + e²) ≥ x·cos φ + e·sin φ. The right side is piecewise linear on the triangle
/// (kinks at the end planes), so its minimum lies at a corner or where an edge crosses an
/// end plane. n is the triangle's normal made perpendicular to the axis, pointing towards
/// the triangle; a triangle across the axis (a floor) gives no n – then −inf.
/// Angles 0°, 15°, …, 90°, as in the addon.
fn cylinder_bound(start: V, axis: V, length: f64, radius: f64, tri: [V; 3]) -> f64 {
    let rel = tri.map(|c| sub(c, start));
    let t = rel.map(|r| dot(r, axis));
    let across = [0, 1, 2].map(|i| sub(rel[i], scale(axis, t[i])));
    let mut n = cross(sub(tri[1], tri[0]), sub(tri[2], tri[0]));
    let size = norm(n);
    n = scale(n, 1.0 / if size > 1e-15 { size } else { 1.0 });
    n = sub(n, scale(axis, dot(n, axis)));
    let size = norm(n);
    if size <= 1e-6 {
        return f64::NEG_INFINITY;
    }
    n = scale(n, 1.0 / size);
    let mut h = across.map(|q| dot(q, n));
    let sign = if (h[0] + h[1] + h[2]) / 3.0 < 0.0 {
        -1.0
    } else {
        1.0
    };
    h = h.map(|v| v * sign - radius);
    // Places: the corners, and where each edge crosses an end plane.
    let mut places = [(0.0, 0.0); 9];
    for i in 0..3 {
        places[i] = (h[i], t[i]);
    }
    let mut count = 3;
    for (i, j) in [(0, 1), (1, 2), (2, 0)] {
        for plane in [0.0, length] {
            let (a, b) = (t[i] - plane, t[j] - plane);
            if a * b < 0.0 {
                let u = a / (a - b);
                places[count] = (h[i] + u * (h[j] - h[i]), plane);
                count += 1;
            }
        }
    }
    let mut best = f64::NEG_INFINITY;
    for &(sin, cos) in ANGLES
        .get_or_init(|| [0, 1, 2, 3, 4, 5, 6].map(|k| (k as f64 * 15.0).to_radians().sin_cos()))
    {
        let low = places[..count]
            .iter()
            .map(|&(hh, tt)| {
                let e = (-tt).max(tt - length).max(0.0);
                hh * cos + e * sin
            })
            .fold(f64::INFINITY, f64::min);
        best = best.max(low);
    }
    best
}

/// Rounds of `cylinder_triangle` at most; it needs a handful.
const ROUNDS: usize = 64;
/// It ends when the distance is known this closely (mm).
const CLOSE_ENOUGH: f64 = 1e-7;

/// The weights of the point of triangle (a, b, c) closest to the origin (the same regions as
/// `closest_on_triangle`).
fn closest_weights(a: V, b: V, c: V) -> V {
    let (ab, ac) = (sub(b, a), sub(c, a));
    let (d1, d2) = (-dot(ab, a), -dot(ac, a));
    if d1 <= 0.0 && d2 <= 0.0 {
        return [1.0, 0.0, 0.0];
    }
    let (d3, d4) = (-dot(ab, b), -dot(ac, b));
    if d3 >= 0.0 && d4 <= d3 {
        return [0.0, 1.0, 0.0];
    }
    let vc = d1 * d4 - d3 * d2;
    if vc <= 0.0 && d1 >= 0.0 && d3 <= 0.0 {
        let w = d1 / (d1 - d3);
        return [1.0 - w, w, 0.0];
    }
    let (d5, d6) = (-dot(ab, c), -dot(ac, c));
    if d6 >= 0.0 && d5 <= d6 {
        return [0.0, 0.0, 1.0];
    }
    let vb = d5 * d2 - d1 * d6;
    if vb <= 0.0 && d2 >= 0.0 && d6 <= 0.0 {
        let w = d2 / (d2 - d6);
        return [1.0 - w, 0.0, w];
    }
    let va = d3 * d6 - d5 * d4;
    if va <= 0.0 && (d4 - d3) >= 0.0 && (d5 - d6) >= 0.0 {
        let w = (d4 - d3) / ((d4 - d3) + (d5 - d6));
        return [0.0, 1.0 - w, w];
    }
    let sum = va + vb + vc;
    [va / sum, vb / sum, vc / sum]
}

/// The distance between a flat-ended cylinder and a triangle, never more than the true one and
/// normally within `CLOSE_ENOUGH` below it; 0 where they touch. `enough`: once the distance is
/// known to be at least this, it need not be known better.
///
/// Both bodies are convex, so all differences "point of the triangle − point of the cylinder"
/// form a convex body too, and the distance is how far that body is from the origin. The search
/// (Gilbert, Johnson, Keerthi 1988) holds up to four points of it, takes the point v closest to
/// the origin between them, and adds the point farthest from there towards the origin. What
/// makes it safe: for **any** direction n the plane across n through that farthest point has the
/// whole body behind it, so `n · w` is a lower bound of the distance however well the search
/// goes. The greatest of these bounds is the answer, a nanometre taken off for rounding.
fn cylinder_triangle(start: V, axis: V, length: f64, radius: f64, tri: [V; 3], enough: f64) -> f64 {
    let rel = tri.map(|c| sub(c, start));
    // The point of (triangle − cylinder) farthest against n.
    let farthest = |n: V| {
        let corner = rel
            .into_iter()
            .min_by(|p, q| dot(*p, n).total_cmp(&dot(*q, n)))
            .unwrap_or(rel[0]);
        let along = dot(n, axis);
        // Where n runs almost along the axis, what this leaves is mostly rounding and need not be
        // square to the axis; stretched to the radius it would end up off the end face, and the
        // bound above the distance. Taking the part along the axis off once more makes it square.
        let across = sub(n, scale(axis, along));
        let across = sub(across, scale(axis, dot(across, axis)));
        let size = norm(across);
        let end = if along > 0.0 { length } else { 0.0 };
        let mut body = scale(axis, end);
        if size > 1e-15 * norm(n) {
            body = add(body, scale(across, radius / size));
        }
        sub(corner, body)
    };
    let mut points: Vec4 = [[0.0; 3]; 4];
    points[0] = farthest(sub(rel[0], scale(axis, 0.5 * length)));
    let mut count = 1;
    let mut v = points[0];
    let mut low = 0.0f64;
    for _ in 0..ROUNDS {
        let size = norm(v);
        if size < CLOSE_ENOUGH {
            break; // touching, as far as can be told
        }
        let w = farthest(v);
        low = low.max(dot(v, w) / size);
        if size - low < CLOSE_ENOUGH || low - 1e-9 >= enough || points[..count].contains(&w) {
            break;
        }
        points[count] = w;
        count += 1;
        // The closest point among the faces of what is held; its corners stay.
        let mut best = (f64::INFINITY, [0usize; 3], [0.0; 3]);
        let faces: &[[usize; 3]] = match count {
            2 => &[[0, 1, 1]],
            3 => &[[0, 1, 2]],
            _ => &[[0, 1, 3], [0, 2, 3], [1, 2, 3], [0, 1, 2]],
        };
        for face in faces {
            let [a, b, c] = face.map(|k| points[k]);
            let weights = closest_weights(a, b, c);
            let at = add(
                scale(a, weights[0]),
                add(scale(b, weights[1]), scale(c, weights[2])),
            );
            let d = dot(at, at);
            if d < best.0 {
                best = (d, *face, weights);
                v = at;
            }
        }
        if !best.0.is_finite() {
            break; // a face without area gave no answer: what is known so far holds
        }
        // (Four points almost in a plane can seem to; a distance once proven stands.)
        if count == 4 && low <= 1e-9 && encloses_origin(&points) {
            return 0.0;
        }
        let old = points;
        count = 0;
        for (k, weight) in best.1.into_iter().zip(best.2) {
            if weight > 0.0 {
                points[count] = old[k];
                count += 1;
            }
        }
    }
    (low - 1e-9).max(0.0)
}

type Vec4 = [V; 4];

/// Does the tetrahedron hold the origin? For every face the origin must be on the side of the
/// fourth corner.
fn encloses_origin(p: &Vec4) -> bool {
    [[0, 1, 2, 3], [0, 1, 3, 2], [0, 2, 3, 1], [1, 2, 3, 0]]
        .iter()
        .all(|&[a, b, c, d]| {
            let n = cross(sub(p[b], p[a]), sub(p[c], p[a]));
            let (fourth, origin) = (dot(n, sub(p[d], p[a])), -dot(n, p[a]));
            fourth * origin > 0.0
        })
}

/// A triangle mesh prepared for capsule queries. Owned, so that the server mode can keep it
/// between requests (op 13, `service.rs`) – the collision check asks a few bodies per tool
/// position, many positions in a row.
pub struct CapsuleBase {
    corners: Vec<[V; 3]>,
    tree: Option<Tree>,
}

/// The base of a mesh for capsule queries.
pub fn base(points: &[[f64; 3]], triangles: &[[u32; 3]]) -> CapsuleBase {
    let corners: Vec<[V; 3]> = triangles
        .iter()
        .map(|t| t.map(|p| points[p as usize]))
        .collect();
    let tree = box_tree::build(
        corners
            .iter()
            .zip(0..)
            .map(|(c, t)| (box_of(c.iter().copied()), t))
            .collect(),
    );
    CapsuleBase { corners, tree }
}

/// One value per segment.
pub fn run(job: &CapsulesJob) -> Vec<f64> {
    run_on(
        &base(&job.points, &job.triangles),
        &job.segments,
        job.reach,
        job.stop,
        false,
    )
}

/// One value per segment, on a base that may be kept between requests. `sharp`: the distance
/// of flat-ended cylinders to the triangles themselves (head of this file).
pub fn run_on(
    base: &CapsuleBase,
    segments: &[[f64; 8]],
    reach: f64,
    stop: f64,
    sharp: bool,
) -> Vec<f64> {
    segments
        .par_iter()
        .map(|s| {
            let body = Body {
                sharp,
                ..Body::new(s)
            };
            let nothing = reach - body.radius;
            let Some(tree) = &base.tree else {
                return nothing;
            };
            // The tree looks for the greatest value: how deep a triangle lies in the body.
            -tree.highest(
                -nothing,
                |pair, _| {
                    [0, 1].map(|c| -body.box_at_least(&pair.map(|k| [k[0][c], k[1][c]]), reach))
                },
                |t, deepest| -body.triangle(base.corners[t as usize], reach, -deepest),
                |deepest| -deepest < stop || deepest >= body.radius,
            )
        })
        .collect()
}

/// One segment with what every triangle needs of it.
struct Body {
    p0: V,
    p1: V,
    radius: f64,
    flat: bool,
    sharp: bool,
    /// Unit vector along the segment; 0 for a point.
    unit: V,
    length: f64,
    /// Smallest and largest coordinates.
    low: V,
    high: V,
}

impl Body {
    fn new(s: &[f64; 8]) -> Body {
        let (p0, p1) = ([s[0], s[1], s[2]], [s[3], s[4], s[5]]);
        let axis = sub(p1, p0);
        let length = norm(axis);
        Body {
            p0,
            p1,
            radius: s[6],
            flat: s[7] != 0.0,
            sharp: false,
            unit: if length > 1e-12 {
                scale(axis, 1.0 / length)
            } else {
                [0.0; 3]
            },
            length,
            low: [0, 1, 2].map(|k| p0[k].min(p1[k])),
            high: [0, 1, 2].map(|k| p0[k].max(p1[k])),
        }
    }

    /// Gap between a box and the box around the segment (0 where they overlap).
    #[inline]
    fn gap(&self, b: &Aabb) -> f64 {
        let mut s = 0.0;
        for k in 0..3 {
            let g = (self.low[k] - b[k][1]).max(b[k][0] - self.high[k]).max(0.0);
            s += g * g;
        }
        s.sqrt()
    }

    /// No triangle in the box gives `triangle` a value below this. A point of the box is off
    /// the segment by at least the gap between the boxes, and by the gaps in two directions at
    /// right angles: along the segment (`beyond` its ends) and across it, towards the middle of
    /// the box. A nanometre is taken off for rounding.
    #[inline]
    fn box_at_least(&self, b: &Aabb, reach: f64) -> f64 {
        let gap = self.gap(b);
        if gap >= reach {
            return f64::INFINITY;
        }
        let half = b.map(|[low, high]| (high - low) * 0.5);
        let extent = |n: V| half[0] * n[0].abs() + half[1] * n[1].abs() + half[2] * n[2].abs();
        let middle = sub(b.map(|[low, high]| (high + low) * 0.5), self.p0);
        let along = dot(middle, self.unit);
        let wide = extent(self.unit);
        let beyond = (-(along + wide)).max(along - wide - self.length);
        let out = sub(middle, scale(self.unit, along));
        let size = norm(out);
        let across = if size > 1e-9 {
            (size - extent(scale(out, 1.0 / size))).max(0.0)
        } else {
            0.0
        };
        let end = beyond.max(0.0);
        if self.flat && self.sharp && across > self.radius && end > 0.0 {
            // Beside and beyond the end at once: the nearest place is the edge of the end.
            let beside = across - self.radius;
            return (beside * beside + end * end).sqrt().max(gap - self.radius) - 1e-9;
        }
        let d = (across * across + end * end).sqrt().max(gap) - self.radius;
        (if self.flat { d.max(beyond) } else { d }) - 1e-9
    }

    /// The smaller of `best` and the distance of this triangle (head of this file).
    #[inline]
    fn triangle(&self, corners: [V; 3], reach: f64, best: f64) -> f64 {
        let gap = self.gap(&box_of(corners.into_iter()));
        if gap >= reach || gap - self.radius >= best {
            return best;
        }
        let [a, b, c] = corners;
        let mut slab = f64::NEG_INFINITY;
        if self.flat {
            let t = corners.map(|p| dot(sub(p, self.p0), self.unit));
            let (first, last) = (t[0].min(t[1]).min(t[2]), t[0].max(t[1]).max(t[2]));
            slab = (-last).max(first - self.length);
            if slab >= best {
                return best;
            }
        }
        let mut d = (segment_triangle(self.p0, self.p1, a, b, c) - self.radius).max(slab);
        if d >= best {
            return best; // the sharper bound only raises it
        }
        if self.flat {
            let sharper = cylinder_bound(self.p0, self.unit, self.length, self.radius, corners);
            if sharper > 0.0 {
                d = d.max(sharper);
            }
            if self.sharp && d < best {
                let own =
                    cylinder_triangle(self.p0, self.unit, self.length, self.radius, corners, best);
                if own > 0.0 {
                    d = d.max(own);
                }
            }
        }
        best.min(d)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A floor at z = 0 from (−10, −10) to (10, 10).
    fn floor() -> (Vec<[f64; 3]>, Vec<[u32; 3]>) {
        (
            vec![
                [-10.0, -10.0, 0.0],
                [10.0, -10.0, 0.0],
                [10.0, 10.0, 0.0],
                [-10.0, 10.0, 0.0],
            ],
            vec![[0, 1, 2], [0, 2, 3]],
        )
    }

    #[test]
    fn capsule_and_cylinder_over_a_floor() {
        let (points, triangles) = floor();
        let job = CapsulesJob {
            threads: 1,
            points,
            triangles,
            segments: vec![
                [0.0, 0.0, 5.0, 0.0, 0.0, 15.0, 2.0, 0.0], // capsule 5 above: 3 away
                [0.0, 0.0, 1.0, 0.0, 0.0, 15.0, 2.0, 0.0], // capsule reaching 1 below: −1
                [0.0, 0.0, 1.0, 0.0, 0.0, 15.0, 2.0, 1.0], // flat cylinder 1 above: the slab, 1
                [-5.0, 0.0, -1.0, 5.0, 0.0, -1.0, 0.5, 0.0], // lying 1 below, through nothing: 0.5
                [0.0, 0.0, -1.0, 0.0, 0.0, 1.0, 0.5, 0.0], // through the floor: −0.5
                [50.0, 0.0, 5.0, 50.0, 0.0, 6.0, 1.0, 0.0], // far away: reach − radius
            ],
            reach: 10.0,
            stop: f64::NEG_INFINITY,
        };
        let d = run(&job);
        let expected = [3.0, -1.0, 1.0, 0.5, -0.5, 9.0];
        for (k, (got, want)) in d.iter().zip(expected).enumerate() {
            assert!((got - want).abs() < 1e-12, "segment {k}: {got} vs {want}");
        }
    }

    /// Against a look at every triangle: the same bits, for a crowd of loose triangles and
    /// bodies of every kind; with `stop` the same answer to "is it below?".
    #[test]
    fn the_tree_finds_what_a_look_at_everything_finds() {
        let mut state = 7u64;
        let mut random = |scale: f64| {
            state = state
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            ((state >> 33) as f64 / (1u64 << 31) as f64 * 2.0 - 1.0) * scale
        };
        let mut points = Vec::new();
        for _ in 0..900 {
            let at = [random(40.0), random(40.0), random(10.0)];
            for _ in 0..3 {
                points.push(at.map(|v| v + random(3.0)));
            }
        }
        let triangles: Vec<[u32; 3]> = (0..900).map(|t| [3 * t, 3 * t + 1, 3 * t + 2]).collect();
        let segments: Vec<[f64; 8]> = (0..600)
            .map(|k| {
                let p = [random(50.0), random(50.0), random(20.0)];
                let long = [0.0, 1.0, 30.0][k % 3];
                let q = p.map(|v| v + random(long));
                let flat = (k % 2) as f64;
                [p[0], p[1], p[2], q[0], q[1], q[2], random(3.0).abs(), flat]
            })
            .collect();
        let base = base(&points, &triangles);
        let reach = 8.0;
        let plain: Vec<f64> = segments
            .iter()
            .map(|s| {
                let body = Body::new(s);
                (base.corners.iter()).fold(reach - s[6], |best, &c| body.triangle(c, reach, best))
            })
            .collect();
        assert_eq!(
            run_on(&base, &segments, reach, f64::NEG_INFINITY, false),
            plain
        );
        for stop in [0.0, 1.5] {
            let quick = run_on(&base, &segments, reach, stop, false);
            let below = plain.iter().filter(|&&d| d < stop).count();
            assert!(below > 50 && below < 550, "{below} below {stop}");
            for (q, d) in quick.iter().zip(&plain) {
                assert!(if *d < stop {
                    *q < stop && q >= d
                } else {
                    q == d
                });
            }
        }
    }

    /// Numbers from −scale to scale, the same ones at every run.
    fn numbers(mut state: u64) -> impl FnMut(f64) -> f64 {
        move |scale| {
            state = state
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            ((state >> 33) as f64 / (1u64 << 31) as f64 * 2.0 - 1.0) * scale
        }
    }

    /// The distance of a cylinder and a triangle by a dull search: the function "distance of a
    /// point to the cylinder" is convex, so thirds of the triangle fall away until a point is
    /// left, first along one side, for each place there along the other. What it finds is taken
    /// at a point of the triangle, so it is never below the true distance.
    fn searched(segment: &[f64; 8], tri: [V; 3]) -> f64 {
        let body = Body::new(segment);
        let to_cylinder = |x: V| {
            let r = sub(x, body.p0);
            let t = dot(r, body.unit);
            let rho = norm(sub(r, scale(body.unit, t)));
            let (beside, beyond) = (rho - body.radius, (-t).max(t - body.length));
            (beside.max(0.0).powi(2) + beyond.max(0.0).powi(2)).sqrt()
        };
        let (one, two) = (sub(tri[1], tri[0]), sub(tri[2], tri[0]));
        lowest(1.0, &|u| {
            let from = add(tri[0], scale(one, u));
            lowest(1.0 - u, &|v| to_cylinder(add(from, scale(two, v))))
        })
    }

    /// The smallest value of a convex function from 0 to `high`.
    fn lowest(mut high: f64, f: &dyn Fn(f64) -> f64) -> f64 {
        let mut low = 0.0;
        let mut best = f(low).min(f(high));
        for _ in 0..70 {
            let third = (high - low) / 3.0;
            let (a, b) = (f(low + third), f(high - third));
            best = best.min(a).min(b);
            if a < b {
                high -= third;
            } else {
                low += third;
            }
        }
        best
    }

    /// `cylinder_triangle` for a segment as the requests give it.
    fn sharp_distance(segment: &[f64; 8], tri: [V; 3]) -> f64 {
        let body = Body::new(segment);
        cylinder_triangle(
            body.p0,
            body.unit,
            body.length,
            body.radius,
            tri,
            f64::INFINITY,
        )
    }

    /// Against the dull search, in every position.
    #[test]
    fn the_sharp_distance_is_the_distance() {
        let mut random = numbers(11);
        let (mut apart, mut raised, mut touching, mut loose) = (0, 0, 0, 0);
        for case in 0..4000 {
            let at = [random(12.0), random(12.0), random(12.0)];
            let wide = [0.3, 3.0, 40.0][case % 3];
            let tri = [0; 3].map(|_| at.map(|v| v + random(wide)));
            let p = [random(3.0), random(3.0), random(3.0)];
            let q = if case % 2 == 0 {
                [p[0], p[1], p[2] + 1.0 + random(1.0).abs() * 20.0]
            } else {
                p.map(|v| v + random(9.0))
            };
            let radius = 0.2 + random(6.0).abs();
            let segment = [p[0], p[1], p[2], q[0], q[1], q[2], radius, 1.0];
            let best = searched(&segment, tri);
            let got = sharp_distance(&segment, tri);
            assert!(got <= best + 1e-9, "case {case}: {got} above {best}");
            if best > 1e-5 {
                apart += 1;
                assert!(got > best - 1e-5, "case {case}: {got} far below {best}");
                // The search can stall on a needle of a simplex: rare, and on the safe side.
                loose += usize::from(got < best - 1e-6);
            } else {
                touching += 1;
            }
            // Through the tree: never below what is said without `sharp`, never above the truth.
            let one = base(&tri, &[[0, 1, 2]]);
            let plain = run_on(&one, &[segment], 100.0, f64::NEG_INFINITY, false)[0];
            let sharp = run_on(&one, &[segment], 100.0, f64::NEG_INFINITY, true)[0];
            assert!(sharp >= plain && (sharp <= best + 1e-9 || best == 0.0));
            raised += usize::from(sharp > plain + 0.01);
        }
        assert!(
            apart > 1500 && touching > 200 && raised > 100 && loose < 8,
            "{apart} {touching} {raised} {loose}"
        );
    }

    /// The end of a tilted cylinder straight opposite a triangle, the everyday position of a tool
    /// over a face: the search then looks almost exactly along the axis, and what is left of that
    /// direction across the axis is rounding. The distance must not come out too great there.
    #[test]
    fn the_sharp_distance_opposite_the_end() {
        // Found by a comparison with OpenCascade: 21.18240, once 21.18783.
        let segment = [
            -0.10736289852235359,
            -1.129393988776799,
            1.426180637785551,
            -44.21116287252108,
            35.108093013991784,
            9.024126493143374,
            6.008488663188493,
            1.0,
        ];
        let tri = [
            [-61.04284300675262, 49.39123668108457, 10.078153842315183],
            [-60.31642484221037, 48.972499298717736, 9.955134343706026],
            [-60.561614514673735, 49.47026946804649, 9.93818262254989],
        ];
        let got = sharp_distance(&segment, tri);
        assert!((got - 21.18240).abs() < 1e-5, "{got}");

        let mut random = numbers(5);
        let (mut above, mut below) = (0.0f64, 0.0f64);
        for case in 0..3000 {
            let axis = [0; 3].map(|_| random(1.0));
            let axis = scale(axis, 1.0 / norm(axis));
            let side = cross(axis, [0; 3].map(|_| random(1.0)));
            let side = scale(side, 1.0 / norm(side));
            let other = cross(axis, side);
            let length = [1.0, 20.0, 60.0][case % 3];
            let radius = [0.5, 3.0, 31.5, 200.0][case % 4];
            // Square to the axis, but for a slope from nothing to a little.
            let slope = [0.0, 1e-13, 1e-10, 1e-6, 1e-2][case % 5];
            let gap = [0.01, 1.0, 30.0, 400.0][case % 7 % 4];
            let wide = radius * [0.1, 1.0, 8.0][case / 3 % 3];
            let p = [0; 3].map(|_| random(80.0));
            let far = add(p, scale(axis, length));
            let tri = [0; 3].map(|_| {
                let (x, y) = (random(wide), random(wide));
                let out = add(scale(side, x), scale(other, y));
                add(add(far, out), scale(axis, gap + slope * (x + wide)))
            });
            let segment = [p[0], p[1], p[2], far[0], far[1], far[2], radius, 1.0];
            let off = sharp_distance(&segment, tri) - searched(&segment, tri);
            above = above.max(off);
            below = below.min(off);
        }
        assert!(above < 1e-9, "{above} mm too much");
        assert!(below > -1e-5, "{below} mm too little");
    }

    /// Many triangles at once: the tree gives the smallest of the single answers.
    #[test]
    fn the_tree_is_sharp_too() {
        let points: Vec<V> = (0..1200)
            .map(|k| {
                let (i, j) = ((k / 30) as f64, (k % 30) as f64);
                [i, j, 3.0 * (i * 0.3).sin() * (j * 0.4).cos()]
            })
            .collect();
        let mut triangles = Vec::new();
        for i in 0..39u32 {
            for j in 0..29u32 {
                let a = i * 30 + j;
                triangles.push([a, a + 1, a + 30]);
                triangles.push([a + 1, a + 31, a + 30]);
            }
        }
        let base = base(&points, &triangles);
        for k in 0..400 {
            let (x, y) = ((k % 37) as f64 + 0.3, (k % 23) as f64 + 0.7);
            let z = 1.0 + (k % 7) as f64;
            let s = [x, y, z, x, y, z + 20.0, 5.0, 1.0];
            let body = Body {
                sharp: true,
                ..Body::new(&s)
            };
            let plain = (base.corners.iter()).fold(25.0, |best, &c| body.triangle(c, 30.0, best));
            let tree = run_on(&base, &[s], 30.0, f64::NEG_INFINITY, true)[0];
            assert!((tree - plain).abs() < 2e-7, "{k}: {tree} and {plain}");
        }
    }

    #[test]
    fn segment_segment_crossing_and_parallel() {
        assert!(
            segment_segment(
                [0.0, -1.0, 0.0],
                [0.0, 1.0, 0.0],
                [-1.0, 0.0, 2.0],
                [1.0, 0.0, 2.0]
            ) - 2.0
                < 1e-12
        );
        let d = segment_segment(
            [0.0, 0.0, 0.0],
            [1.0, 0.0, 0.0],
            [0.0, 1.0, 0.0],
            [1.0, 1.0, 0.0],
        );
        assert!((d - 1.0).abs() < 1e-12);
    }
}
