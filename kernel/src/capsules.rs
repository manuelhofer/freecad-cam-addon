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
//! This mirrors the addon's `netzabstand.Netz.kapseln` with `zylinder_schranke`. Unlike
//! the addon, the kernel never gives up on a crowded query – it keeps no table of all
//! pairs, only a grid of triangles.
//!
//! Parallel: segments are independent; each thread takes its share and only reads the
//! grid.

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
    let mut places: Vec<(f64, f64)> = (0..3).map(|i| (h[i], t[i])).collect();
    for (i, j) in [(0, 1), (1, 2), (2, 0)] {
        for plane in [0.0, length] {
            let (a, b) = (t[i] - plane, t[j] - plane);
            if a * b < 0.0 {
                let u = a / (a - b);
                places.push((h[i] + u * (h[j] - h[i]), plane));
            }
        }
    }
    let mut best = f64::NEG_INFINITY;
    for step in 0..=6 {
        let phi = (step as f64 * 15.0).to_radians();
        let (sin, cos) = phi.sin_cos();
        let low = places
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

/// Triangles filed into a uniform 3D grid (each into every cell its box touches).
struct Grid {
    origin: V,
    cell: f64,
    n: [usize; 3],
    offsets: Vec<u32>,
    members: Vec<u32>,
}

impl Grid {
    #[inline]
    fn index(&self, p: V, k: usize) -> usize {
        (((p[k] - self.origin[k]) / self.cell).floor().max(0.0) as usize).min(self.n[k] - 1)
    }
}

fn build(boxes: &[(V, V)]) -> Grid {
    let mut low = [f64::INFINITY; 3];
    let mut high = [f64::NEG_INFINITY; 3];
    for (lo, hi) in boxes {
        for k in 0..3 {
            low[k] = low[k].min(lo[k]);
            high[k] = high[k].max(hi[k]);
        }
    }
    let extent = (0..3).map(|k| high[k] - low[k]).fold(0.0, f64::max);
    // About 24 cells along the longest side, as in the addon (2 … 25 mm).
    let cell = (extent / 24.0).clamp(2.0, 25.0);
    let n = [0, 1, 2].map(|k| (((high[k] - low[k]) / cell).floor() as usize + 1).max(1));
    let mut grid = Grid {
        origin: low,
        cell,
        n,
        offsets: Vec::new(),
        members: Vec::new(),
    };
    let cells = n[0] * n[1] * n[2];
    let mut sizes = vec![0u32; cells + 1];
    let span = |g: &Grid, lo: V, hi: V| {
        (
            [0, 1, 2].map(|k| g.index(lo, k)),
            [0, 1, 2].map(|k| g.index(hi, k)),
        )
    };
    for (lo, hi) in boxes {
        let (a, b) = span(&grid, *lo, *hi);
        for i in a[0]..=b[0] {
            for j in a[1]..=b[1] {
                for k in a[2]..=b[2] {
                    sizes[(i * n[1] + j) * n[2] + k + 1] += 1;
                }
            }
        }
    }
    for c in 0..cells {
        sizes[c + 1] += sizes[c];
    }
    let mut next = sizes.clone();
    let mut members = vec![0u32; sizes[cells] as usize];
    for (t, (lo, hi)) in boxes.iter().enumerate() {
        let (a, b) = span(&grid, *lo, *hi);
        for i in a[0]..=b[0] {
            for j in a[1]..=b[1] {
                for k in a[2]..=b[2] {
                    let c = (i * n[1] + j) * n[2] + k;
                    members[next[c] as usize] = t as u32;
                    next[c] += 1;
                }
            }
        }
    }
    grid.offsets = sizes;
    grid.members = members;
    grid
}

/// Gap between two axis-aligned boxes (0 where they overlap).
#[inline]
fn box_gap(a_lo: V, a_hi: V, b_lo: V, b_hi: V) -> f64 {
    let mut s = 0.0;
    for k in 0..3 {
        let g = (a_lo[k] - b_hi[k]).max(b_lo[k] - a_hi[k]).max(0.0);
        s += g * g;
    }
    s.sqrt()
}

/// A triangle mesh prepared for capsule queries: corners, boxes and the grid. Owned, so
/// that the server mode can keep it between requests (op 13, `service.rs`) – the collision
/// check asks a few bodies per tool position, many positions in a row.
pub struct CapsuleBase {
    corners: Vec<[V; 3]>,
    boxes: Vec<(V, V)>,
    grid: Option<Grid>,
}

/// The base of a mesh for capsule queries.
pub fn base(points: &[[f64; 3]], triangles: &[[u32; 3]]) -> CapsuleBase {
    let corners: Vec<[V; 3]> = triangles
        .iter()
        .map(|t| {
            [
                points[t[0] as usize],
                points[t[1] as usize],
                points[t[2] as usize],
            ]
        })
        .collect();
    let boxes: Vec<(V, V)> = corners
        .iter()
        .map(|c| {
            let lo = [0, 1, 2].map(|k| c[0][k].min(c[1][k]).min(c[2][k]));
            let hi = [0, 1, 2].map(|k| c[0][k].max(c[1][k]).max(c[2][k]));
            (lo, hi)
        })
        .collect();
    let grid = if corners.is_empty() {
        None
    } else {
        Some(build(&boxes))
    };
    CapsuleBase {
        corners,
        boxes,
        grid,
    }
}

/// One value per segment.
pub fn run(job: &CapsulesJob) -> Vec<f64> {
    run_on(
        &base(&job.points, &job.triangles),
        &job.segments,
        job.reach,
        job.stop,
    )
}

/// One value per segment, on a base that may be kept between requests.
pub fn run_on(base: &CapsuleBase, segments: &[[f64; 8]], reach: f64, stop: f64) -> Vec<f64> {
    let (corners, boxes) = (&base.corners, &base.boxes);
    let grid = match &base.grid {
        None => return segments.iter().map(|s| reach - s[6]).collect(),
        Some(g) => g,
    };
    let m = corners.len();
    segments
        .par_iter()
        .map_init(
            || (vec![0u32; m], 0u32),
            |(seen, stamp), s| {
                *stamp = stamp.wrapping_add(1);
                if *stamp == 0 {
                    seen.iter_mut().for_each(|v| *v = 0);
                    *stamp = 1;
                }
                let (p0, p1, radius, flat) =
                    ([s[0], s[1], s[2]], [s[3], s[4], s[5]], s[6], s[7] != 0.0);
                let mut best = reach - radius;
                let seg_lo = [0, 1, 2].map(|k| p0[k].min(p1[k]));
                let seg_hi = [0, 1, 2].map(|k| p0[k].max(p1[k]));
                let axis = sub(p1, p0);
                let length = norm(axis);
                let unit = if length > 1e-12 {
                    scale(axis, 1.0 / length)
                } else {
                    [0.0; 3]
                };
                let lo = [0, 1, 2].map(|k| grid.index([seg_lo[k] - reach; 3], k));
                let hi = [0, 1, 2].map(|k| grid.index([seg_hi[k] + reach; 3], k));
                'cells: for i in lo[0]..=hi[0] {
                    for j in lo[1]..=hi[1] {
                        for k in lo[2]..=hi[2] {
                            let c = (i * grid.n[1] + j) * grid.n[2] + k;
                            for &t in &grid.members
                                [grid.offsets[c] as usize..grid.offsets[c + 1] as usize]
                            {
                                let t = t as usize;
                                if seen[t] == *stamp {
                                    continue;
                                }
                                seen[t] = *stamp;
                                let gap = box_gap(seg_lo, seg_hi, boxes[t].0, boxes[t].1);
                                if gap >= reach || gap - radius >= best {
                                    continue;
                                }
                                let [a, b, cc] = corners[t];
                                let mut slab = f64::NEG_INFINITY;
                                if flat {
                                    let st = [
                                        dot(sub(a, p0), unit),
                                        dot(sub(b, p0), unit),
                                        dot(sub(cc, p0), unit),
                                    ];
                                    let (smin, smax) =
                                        (st[0].min(st[1]).min(st[2]), st[0].max(st[1]).max(st[2]));
                                    slab = (-smax).max(smin - length);
                                    if slab >= best {
                                        continue;
                                    }
                                }
                                let mut d = (segment_triangle(p0, p1, a, b, cc) - radius).max(slab);
                                if flat {
                                    let sharper =
                                        cylinder_bound(p0, unit, length, radius, [a, b, cc]);
                                    if sharper > 0.0 {
                                        d = d.max(sharper);
                                    }
                                }
                                if d < best {
                                    best = d;
                                    if best < stop {
                                        break 'cells;
                                    }
                                }
                            }
                        }
                    }
                }
                best
            },
        )
        .collect()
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
