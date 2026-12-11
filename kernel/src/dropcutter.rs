//! Drop cutter: how deep may the tip of a tool go at each station of a set of parallel
//! lines, so that the tool face just touches a triangle mesh from above?
//!
//! For one station the answer is the highest of three kinds of contact:
//!
//! * a mesh **point** under the tool: `z_point - height(distance)`
//! * a mesh **edge** under the tool: the best point along the part of the edge that lies
//!   under the tool
//! * the **inside of a triangle**: the point where the tool face is parallel to the
//!   triangle's plane
//!
//! Work is spread over lines: every line is independent, so all cores compute at once
//! on the same mesh in memory (no copies, no locks). Within a line each mesh element is
//! "spread" onto the stations it can reach, which keeps memory access local.
//!
//! Names: `u` runs along a line, `v` across the lines, `z` is up.

use crate::profile::{golden_max, Profile};
use rayon::prelude::*;

/// Returned for a station where the tool touches nothing.
pub const NO_HIT: f64 = f64::NEG_INFINITY;

/// One drop-cutter task: a mesh, a tool and a set of parallel lines.
pub struct DropCutterJob {
    /// Worker threads; 0 = all cores.
    pub threads: u32,
    /// true: lines run along x and are spaced in y; false: the other way round.
    pub along_x: bool,
    /// Mesh points (x, y, z) in mm.
    pub points: Vec<[f64; 3]>,
    /// Triangles as indices into `points`.
    pub triangles: Vec<[u32; 3]>,
    /// Position of each line across (`v`).
    pub rows: Vec<f64>,
    /// Number of stations along each line.
    pub count: usize,
    /// First station along the line.
    pub u0: f64,
    /// Distance between stations.
    pub step: f64,
    /// The tool face.
    pub profile: Profile,
}
/// Triangles whose projection is thinner than this (mm²) count as vertical walls: only
/// their edges and points can touch the tool.
const MIN_AREA: f64 = 1e-12;
/// A contact point this far outside a triangle (in barycentric units) still counts –
/// the neighbouring triangle would report the same contact.
const INSIDE_SLACK: f64 = 1e-9;
/// A point or edge exactly at the rim of the tool counts as touched (the addon's Python
/// code does the same): the reach is the radius plus this seam (mm).
const SEAM: f64 = 1e-9;

struct Point {
    u: f64,
    v: f64,
    z: f64,
}

struct Edge {
    u0: f64,
    v0: f64,
    z0: f64,
    du: f64,
    dv: f64,
    dz: f64,
    len2: f64,
    u_min: f64,
    u_max: f64,
    v_min: f64,
    v_max: f64,
    z_max: f64,
}

struct Facet {
    // Corner a and the two edge vectors, projected.
    au: f64,
    av: f64,
    az: f64,
    e1u: f64,
    e1v: f64,
    e2u: f64,
    e2v: f64,
    inv_det: f64,
    // Plane slope and the fixed offset from the tool axis to the contact point.
    gu: f64,
    gv: f64,
    off_u: f64,
    off_v: f64,
    contact_height: f64,
    u_min: f64,
    u_max: f64,
    v_min: f64,
    v_max: f64,
}

struct Mesh {
    points: Vec<Point>,
    edges: Vec<Edge>,
    facets: Vec<Facet>,
}

fn prepare(job: &DropCutterJob) -> Mesh {
    let profile = &job.profile;
    let points: Vec<Point> = job
        .points
        .iter()
        .map(|p| {
            if job.along_x {
                Point {
                    u: p[0],
                    v: p[1],
                    z: p[2],
                }
            } else {
                Point {
                    u: p[1],
                    v: p[0],
                    z: p[2],
                }
            }
        })
        .collect();

    // Every edge once, however many triangles share it.
    let mut pairs: Vec<(u32, u32)> = Vec::with_capacity(job.triangles.len() * 3);
    for t in &job.triangles {
        for (a, b) in [(t[0], t[1]), (t[1], t[2]), (t[2], t[0])] {
            if a != b {
                pairs.push((a.min(b), a.max(b)));
            }
        }
    }
    pairs.par_sort_unstable();
    pairs.dedup();
    let edges: Vec<Edge> = pairs
        .iter()
        .filter_map(|&(a, b)| {
            let (p, q) = (&points[a as usize], &points[b as usize]);
            let (du, dv) = (q.u - p.u, q.v - p.v);
            let len2 = du * du + dv * dv;
            if len2 < 1e-24 {
                return None; // vertical: its two points say everything
            }
            Some(Edge {
                u0: p.u,
                v0: p.v,
                z0: p.z,
                du,
                dv,
                dz: q.z - p.z,
                len2,
                u_min: p.u.min(q.u),
                u_max: p.u.max(q.u),
                v_min: p.v.min(q.v),
                v_max: p.v.max(q.v),
                z_max: p.z.max(q.z),
            })
        })
        .collect();

    let facets: Vec<Facet> = job
        .triangles
        .iter()
        .filter_map(|t| {
            let (a, b, c) = (
                &points[t[0] as usize],
                &points[t[1] as usize],
                &points[t[2] as usize],
            );
            let (e1u, e1v, e1z) = (b.u - a.u, b.v - a.v, b.z - a.z);
            let (e2u, e2v, e2z) = (c.u - a.u, c.v - a.v, c.z - a.z);
            let det = e1u * e2v - e1v * e2u;
            if det.abs() < MIN_AREA {
                return None;
            }
            let inv_det = 1.0 / det;
            // z = az + gu * (u - au) + gv * (v - av)
            let gu = (e1z * e2v - e2z * e1v) * inv_det;
            let gv = (e2z * e1u - e1z * e2u) * inv_det;
            let slope = gu.hypot(gv);
            let rho = profile.contact_rho(slope);
            let (off_u, off_v) = if slope > 0.0 {
                (rho * gu / slope, rho * gv / slope)
            } else {
                (0.0, 0.0)
            };
            Some(Facet {
                au: a.u,
                av: a.v,
                az: a.z,
                e1u,
                e1v,
                e2u,
                e2v,
                inv_det,
                gu,
                gv,
                off_u,
                off_v,
                contact_height: profile.height(rho),
                u_min: a.u.min(b.u).min(c.u),
                u_max: a.u.max(b.u).max(c.u),
                v_min: a.v.min(b.v).min(c.v),
                v_max: a.v.max(b.v).max(c.v),
            })
        })
        .collect();

    Mesh {
        points,
        edges,
        facets,
    }
}

/// Station indices whose position lies in [from, to].
#[inline]
fn stations(from: f64, to: f64, u0: f64, step: f64, count: usize) -> std::ops::Range<usize> {
    let first = ((from - u0) / step).ceil().max(0.0);
    let last = ((to - u0) / step).floor();
    if last < first || first >= count as f64 {
        return 0..0;
    }
    (first as usize)..((last as usize).min(count - 1) + 1)
}

fn line(mesh: &Mesh, profile: &Profile, v: f64, u0: f64, step: f64, count: usize) -> Vec<f64> {
    let radius = profile.radius + SEAM;
    let mut column = vec![NO_HIT; count];

    // 1. Triangle insides: cheap, and they lay down the surface, so that most points and
    //    edges can be skipped afterwards.
    for f in &mesh.facets {
        if v + f.off_v < f.v_min - 1e-9 || v + f.off_v > f.v_max + 1e-9 {
            continue;
        }
        let dv = v + f.off_v - f.av;
        for k in stations(f.u_min - f.off_u, f.u_max - f.off_u, u0, step, count) {
            let du = u0 + k as f64 * step + f.off_u - f.au;
            let s = (du * f.e2v - dv * f.e2u) * f.inv_det;
            let t = (dv * f.e1u - du * f.e1v) * f.inv_det;
            if s < -INSIDE_SLACK || t < -INSIDE_SLACK || s + t > 1.0 + INSIDE_SLACK {
                continue;
            }
            let z = f.az + f.gu * du + f.gv * dv - f.contact_height;
            if z > column[k] {
                column[k] = z;
            }
        }
    }

    // 2. Points.
    for p in &mesh.points {
        let dv = p.v - v;
        if dv.abs() > radius {
            continue;
        }
        let half = (radius * radius - dv * dv).sqrt();
        for k in stations(p.u - half, p.u + half, u0, step, count) {
            if p.z <= column[k] {
                continue; // the tip never gets higher than the point itself
            }
            let du = p.u - (u0 + k as f64 * step);
            let z = p.z - profile.height(du.hypot(dv));
            if z > column[k] {
                column[k] = z;
            }
        }
    }

    // 3. Edges. An edge exactly at the rim of the tool counts as touched, for every tool
    //    shape: a ball one radius beside a wall rests on the wall's top edge with its
    //    equator. That is the safe reading of a tie, and the tool paths of the addon rely
    //    on it (a station exactly one radius beside a wall must not drop to the floor).
    let r2 = radius * radius;
    for e in &mesh.edges {
        if e.v_min - v > radius || v - e.v_max > radius {
            continue;
        }
        for k in stations(e.u_min - radius, e.u_max + radius, u0, step, count) {
            if e.z_max <= column[k] {
                continue;
            }
            let u = u0 + k as f64 * step;
            // The part of the edge under the tool: |p0 + t·e - station| <= radius.
            let (wu, wv) = (e.u0 - u, e.v0 - v);
            let b = wu * e.du + wv * e.dv;
            let c = wu * wu + wv * wv - r2;
            let disc = b * b - e.len2 * c;
            if disc < 0.0 {
                continue;
            }
            let root = disc.sqrt();
            let t_from = ((-b - root) / e.len2).max(0.0);
            let t_to = ((-b + root) / e.len2).min(1.0);
            if t_to < t_from {
                continue;
            }
            let z = if profile.flat_only {
                // Flat face: the higher end of that part.
                (e.z0 + t_from * e.dz).max(e.z0 + t_to * e.dz)
            } else {
                // Tighter bound: nothing on the part [t_from, t_to] is higher than z_part_max,
                // and the tool face is nowhere lower than at the closest point of that part.
                let z_part_max = (e.z0 + t_from * e.dz).max(e.z0 + t_to * e.dz);
                if profile.flat_radius > 0.0 {
                    let fr2 = profile.flat_radius * profile.flat_radius;
                    let d_from2 = (wu + t_from * e.du).powi(2) + (wv + t_from * e.dv).powi(2);
                    let d_to2 = (wu + t_to * e.du).powi(2) + (wv + t_to * e.dv).powi(2);
                    if d_from2 <= fr2 && d_to2 <= fr2 {
                        let z_flat = z_part_max - profile.flat_z;
                        if z_flat > column[k] {
                            column[k] = z_flat;
                        }
                        continue;
                    }
                }
                let t_near = (-b / e.len2).clamp(t_from, t_to);
                let near = (wu + t_near * e.du).hypot(wv + t_near * e.dv);
                if z_part_max - profile.height(near) <= column[k] {
                    continue;
                }
                golden_max(t_from, t_to, |t| {
                    let d = (wu + t * e.du).hypot(wv + t * e.dv);
                    e.z0 + t * e.dz - profile.height(d)
                })
                .1
            };
            if z > column[k] {
                column[k] = z;
            }
        }
    }
    column
}

/// heights[k * rows + j] for station k on line j.
pub fn run(job: &DropCutterJob) -> Vec<f64> {
    let mesh = prepare(job);
    let rows = job.rows.len();
    let columns: Vec<Vec<f64>> = job
        .rows
        .par_iter()
        .map(|&v| line(&mesh, &job.profile, v, job.u0, job.step, job.count))
        .collect();
    let mut heights = vec![NO_HIT; job.count * rows];
    for (j, column) in columns.iter().enumerate() {
        for (k, &z) in column.iter().enumerate() {
            heights[k * rows + j] = z;
        }
    }
    heights
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::profile::{Kind, Profile, Segment};

    fn segment(kind: Kind, rho_to: f64, centre_z: f64, radius: f64) -> Segment {
        Segment {
            kind,
            rho_from: 0.0,
            rho_to,
            z_from: 0.0,
            z_to: 0.0,
            centre_rho: 0.0,
            centre_z,
            radius,
        }
    }

    /// One horizontal square at z = 10 from (0, 0) to (10, 10), one line through its middle.
    fn job(profile: Profile) -> DropCutterJob {
        DropCutterJob {
            threads: 1,
            along_x: true,
            points: vec![
                [0.0, 0.0, 10.0],
                [10.0, 0.0, 10.0],
                [10.0, 10.0, 10.0],
                [0.0, 10.0, 10.0],
            ],
            triangles: vec![[0, 1, 2], [0, 2, 3]],
            rows: vec![5.0],
            count: 5,
            u0: -4.0,
            step: 2.0, // stations at u = -4, -2, 0, 2, 4
            profile,
        }
    }

    #[test]
    fn flat_end_mill_rests_on_the_edge() {
        let flat = Profile::new(vec![segment(Kind::Flat, 3.0, 0.0, 0.0)]).unwrap();
        let z = run(&job(flat));
        assert_eq!(z[0], NO_HIT); // 4 mm outside, radius 3
        for (k, zk) in z.iter().enumerate().take(5).skip(1) {
            assert!((zk - 10.0).abs() < 1e-12, "station {k}: {zk}");
        }
    }

    #[test]
    fn ball_rolls_over_the_edge() {
        let ball = Profile::new(vec![segment(Kind::Arc, 3.0, 3.0, 3.0)]).unwrap();
        let z = run(&job(ball));
        assert_eq!(z[0], NO_HIT);
        // 2 mm outside the edge: the ball touches it 2 mm off its axis.
        let expected = 10.0 - (3.0 - (9.0f64 - 4.0).sqrt());
        assert!((z[1] - expected).abs() < 1e-9, "{} vs {expected}", z[1]);
        for (k, zk) in z.iter().enumerate().take(5).skip(2) {
            assert!((zk - 10.0).abs() < 1e-9, "station {k}: {zk}");
        }
    }
}
