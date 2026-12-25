//! Drop cutter for free tool poses around a rotary axis (4-axis work).
//!
//! The mesh is given in the frame of the bar: `a` along the rotary axis, `u` and `v`
//! across it. A pose is `(phi, q, a)`: the tool comes from direction `phi` (radians,
//! measured from `u` towards `v`), its axis is shifted sideways by `q`, and it stands at
//! `a` along the bar. Looking from the tool, a mesh point has
//!
//! ```text
//! x = u·cos(phi) + v·sin(phi)      height along the tool axis
//! y = v·cos(phi) − u·sin(phi)      sideways
//! ```
//!
//! and the question is the same as for the plain drop cutter (`dropcutter.rs`) at the
//! single station `(a, q)` with `x` as the height: how far may the tip come in?
//!
//! Finding the few elements under the tool is most of the work. All elements – triangles,
//! edges and points – lie in one tree of boxes in the frame of the bar (`box_tree.rs`). Seen
//! from a pose, a box has a smallest distance from the tool axis and a greatest height, and
//! nothing in it can hold the tip higher than `greatest height − tool face at that distance`.
//! The search looks at the boxes with the highest bound first and leaves out every box that
//! cannot beat the best contact it has. One tree serves every direction and every tool.
//!
//! Two short cuts make most of the rest cheap: neighbouring poses mostly rest on the same
//! element, so each pose starts with the one that held the pose before; and the search along
//! an edge gives up as soon as it cannot beat the best contact (`golden_max_above`).
//!
//! Poses are independent. They are handed to the threads in fixed blocks of `BLOCK`, and
//! only within a block a pose starts from the one before it: which thread gets which block,
//! and how many there are, does not change a single bit of the result.
//!
//! This is the addon's `vierachs_huelle.je_stellung`.

use crate::box_tree::{self, box_of, Aabb, Pair, Tree};
use crate::profile::{golden_max_above, Profile};
use rayon::prelude::*;

pub const NO_HIT: f64 = f64::NEG_INFINITY;
const SEAM: f64 = 1e-9;
const INSIDE_SLACK: f64 = 1e-9;
/// A triangle whose normal is closer than this to "across the tool axis" stands on edge
/// for this pose: only its edges and points can touch.
const UPRIGHT: f64 = 1e-9;
/// Room in the height bound of a box: the contact inside a triangle comes from its plane's
/// equation and may lie some rounding steps above its corners.
const HEIGHT_SLACK: f64 = 1e-9;
/// So many poses in a row go to one thread (see the head of this file).
const BLOCK: usize = 32;

pub struct PosesJob {
    pub threads: u32,
    /// Mesh points as (a, u, v).
    pub points: Vec<[f64; 3]>,
    pub triangles: Vec<[u32; 3]>,
    /// Poses as (phi, q, a).
    pub poses: Vec<[f64; 3]>,
    pub profile: Profile,
}

/// What an element is: a triangle (index into the triangles), an edge or a point.
#[derive(Clone, Copy)]
enum Element {
    Triangle(u32),
    Edge(u32, u32),
    Point(u32),
}

/// Where an element lies: its extent along the bar and its circle across it.
#[derive(Clone, Copy)]
struct Place {
    a_from: f64,
    a_to: f64,
    u: f64,
    v: f64,
    radius: f64,
}

fn place(b: &Aabb) -> Place {
    Place {
        a_from: b[0][0],
        a_to: b[0][1],
        u: (b[1][0] + b[1][1]) / 2.0,
        v: (b[2][0] + b[2][1]) / 2.0,
        radius: (b[1][1] - b[1][0]).hypot(b[2][1] - b[2][0]) / 2.0,
    }
}

/// What a mesh needs for the poses, whatever the tool: its points and triangles, every
/// element (triangle, edge, point) with its place, and the tree of boxes over them. Owned,
/// so that the server mode can keep it between requests (op 11, `service.rs`).
pub struct PoseBase {
    points: Vec<[f64; 3]>,
    triangles: Vec<[u32; 3]>,
    elements: Vec<Element>,
    places: Vec<Place>,
    tree: Tree,
}

/// The base of a mesh (see `PoseBase`); None for a mesh without points.
pub fn base(points: Vec<[f64; 3]>, triangles: Vec<[u32; 3]>) -> Option<PoseBase> {
    if points.is_empty() {
        return None;
    }
    let mut edges: Vec<(u32, u32)> = Vec::with_capacity(triangles.len() * 3);
    for t in &triangles {
        for (p, q) in [(t[0], t[1]), (t[1], t[2]), (t[2], t[0])] {
            if p != q {
                edges.push((p.min(q), p.max(q)));
            }
        }
    }
    edges.par_sort_unstable();
    edges.dedup();

    let mut elements = Vec::with_capacity(triangles.len() + edges.len() + points.len());
    elements.extend((0..triangles.len() as u32).map(Element::Triangle));
    elements.extend(edges.iter().map(|&(i, j)| Element::Edge(i, j)));
    elements.extend((0..points.len() as u32).map(Element::Point));
    let around = |corners: &[u32]| box_of(corners.iter().map(|&i| points[i as usize]));
    let boxes: Vec<(Aabb, u32)> = elements
        .iter()
        .enumerate()
        .map(|(m, element)| {
            let b = match *element {
                Element::Triangle(t) => around(&triangles[t as usize]),
                Element::Edge(i, j) => around(&[i, j]),
                Element::Point(i) => around(&[i]),
            };
            (b, m as u32)
        })
        .collect();
    let places = boxes.iter().map(|(b, _)| place(b)).collect();
    let tree = box_tree::build(boxes)?;
    Some(PoseBase {
        points,
        triangles,
        elements,
        places,
        tree,
    })
}

/// One pose. Local coordinates of a mesh point: (along, side, height) =
/// (a − a_pose, y − q, x). `last`: the element that held the pose before (`u32::MAX`: none).
fn pose(mesh: &PoseBase, profile: &Profile, [phi, q, a0]: [f64; 3], last: &mut u32) -> f64 {
    let (sin, cos) = phi.sin_cos();
    let reach = profile.radius + SEAM;
    // A little more than the tool's reach: no element at its very rim may be left out because
    // the distance of its box was rounded the other way.
    let r = reach + 1e-9;
    let r2 = r * r;
    // Which end of a box in u and in v is high (its index), given the signs of cos and sin.
    // The bounds take the same products and sums as `element_contact` takes for a point;
    // those are monotone in floating point too, so a box is never below its points.
    let (su, sv) = ((sin >= 0.0) as usize, (cos >= 0.0) as usize);
    let bounds = |[a, u, v]: &Pair, best: f64| {
        let mut d2 = [0.0; 2];
        let mut x = [0.0; 2];
        for i in 0..2 {
            let along = (a[0][i] - a0).max(a0 - a[1][i]).max(0.0);
            let y_low = v[1 - sv][i] * cos - u[su][i] * sin - q;
            let y_high = v[sv][i] * cos - u[1 - su][i] * sin - q;
            let side = y_low.max(-y_high).max(0.0);
            d2[i] = along * along + side * side;
            x[i] = u[sv][i] * cos + v[su][i] * sin + HEIGHT_SLACK;
        }
        [0, 1].map(|i| {
            if d2[i] > r2 {
                NO_HIT
            } else if x[i] <= best {
                x[i]
            } else {
                x[i] - profile.height((d2[i].sqrt() - 1e-9).max(0.0))
            }
        })
    };
    let contact = |m: u32, best: f64| {
        element_contact(mesh, profile, m as usize, sin, cos, q, a0, reach, best)
    };
    let start = if *last == u32::MAX {
        NO_HIT
    } else {
        contact(*last, NO_HIT)
    };
    mesh.tree.highest(
        start,
        bounds,
        |m, best| {
            let z = contact(m, best);
            if z > best {
                *last = m;
                z
            } else {
                best
            }
        },
        |_| false,
    )
}

/// Contact of one element with the tool at a pose, or NO_HIT. `best` is what the pose has so
/// far; an element that cannot beat it may be skipped (NO_HIT), which does not change the
/// maximum.
#[inline]
#[allow(clippy::too_many_arguments)]
fn element_contact(
    mesh: &PoseBase,
    profile: &Profile,
    m: usize,
    sin: f64,
    cos: f64,
    q: f64,
    a0: f64,
    reach: f64,
    best: f64,
) -> f64 {
    let place = &mesh.places[m];
    if place.a_from - a0 > reach || a0 - place.a_to > reach {
        return NO_HIT;
    }
    if (place.v * cos - place.u * sin - q).abs() > place.radius + reach {
        return NO_HIT;
    }
    let local = |i: u32| -> [f64; 3] {
        let p = mesh.points[i as usize];
        [
            p[0] - a0,
            p[2] * cos - p[1] * sin - q,
            p[1] * cos + p[2] * sin,
        ]
    };
    match mesh.elements[m] {
        Element::Triangle(index) => {
            let t = mesh.triangles[index as usize];
            inside_of_triangle(profile, local(t[0]), local(t[1]), local(t[2]))
        }
        Element::Point(index) => {
            let p = local(index);
            if p[2] <= best {
                return NO_HIT; // the tip never gets higher than the point itself
            }
            let d = p[0].hypot(p[1]);
            if d > reach {
                return NO_HIT;
            }
            p[2] - profile.height(d)
        }
        Element::Edge(i, j) => along_edge(profile, local(i), local(j), reach * reach, best),
    }
}

/// Contact inside a triangle: the point where the tool face is parallel to its plane.
#[inline]
fn inside_of_triangle(profile: &Profile, a: [f64; 3], b: [f64; 3], c: [f64; 3]) -> f64 {
    let (e1, e2) = (
        [b[0] - a[0], b[1] - a[1], b[2] - a[2]],
        [c[0] - a[0], c[1] - a[1], c[2] - a[2]],
    );
    let det = e1[0] * e2[1] - e1[1] * e2[0];
    // The normal's part along the tool axis is `det`; compare it with the whole normal.
    let n0 = e1[1] * e2[2] - e1[2] * e2[1];
    let n1 = e1[2] * e2[0] - e1[0] * e2[2];
    let whole = (n0 * n0 + n1 * n1 + det * det).sqrt();
    if det.abs() <= UPRIGHT * whole.max(1e-12) {
        return NO_HIT;
    }
    let inv = 1.0 / det;
    let g0 = (e1[2] * e2[1] - e2[2] * e1[1]) * inv;
    let g1 = (e2[2] * e1[0] - e1[2] * e2[0]) * inv;
    let slope = g0.hypot(g1);
    let rho = profile.contact_rho(slope);
    let (o0, o1) = if slope > 0.0 {
        (rho * g0 / slope, rho * g1 / slope)
    } else {
        (0.0, 0.0)
    };
    // The contact point, relative to corner a.
    let (d0, d1) = (o0 - a[0], o1 - a[1]);
    let s = (d0 * e2[1] - d1 * e2[0]) * inv;
    let t = (d1 * e1[0] - d0 * e1[1]) * inv;
    if s < -INSIDE_SLACK || t < -INSIDE_SLACK || s + t > 1.0 + INSIDE_SLACK {
        return NO_HIT;
    }
    a[2] + g0 * d0 + g1 * d1 - profile.height(rho)
}

/// Contact along an edge from `p` to `e`: the best point of the part under the tool.
/// `best` is what the pose has reached so far – an edge that cannot beat it is skipped.
#[inline]
fn along_edge(profile: &Profile, p: [f64; 3], e: [f64; 3], r2: f64, best: f64) -> f64 {
    let z_max = p[2].max(e[2]);
    if z_max <= best {
        return NO_HIT;
    }
    let (d0, d1, d2) = (e[0] - p[0], e[1] - p[1], e[2] - p[2]);
    let len2 = d0 * d0 + d1 * d1;
    if len2 < 1e-24 {
        return NO_HIT; // along the tool axis: its two points say everything
    }
    let b = p[0] * d0 + p[1] * d1;
    let c = p[0] * p[0] + p[1] * p[1] - r2;
    let disc = b * b - len2 * c;
    if disc < 0.0 {
        return NO_HIT;
    }
    let root = disc.sqrt();
    let t_from = ((-b - root) / len2).max(0.0);
    let t_to = ((-b + root) / len2).min(1.0);
    if t_to < t_from {
        return NO_HIT;
    }
    if profile.flat_only {
        return (p[2] + t_from * d2).max(p[2] + t_to * d2);
    }
    let z_part_max = (p[2] + t_from * d2).max(p[2] + t_to * d2);
    if profile.flat_radius > 0.0 {
        let fr2 = profile.flat_radius * profile.flat_radius;
        let d_from2 = (p[0] + t_from * d0).powi(2) + (p[1] + t_from * d1).powi(2);
        let d_to2 = (p[0] + t_to * d0).powi(2) + (p[1] + t_to * d1).powi(2);
        if d_from2 <= fr2 && d_to2 <= fr2 {
            return z_part_max - profile.flat_z;
        }
    }
    let t_near = (-b / len2).clamp(t_from, t_to);
    let near = (p[0] + t_near * d0).hypot(p[1] + t_near * d1);
    if z_part_max - profile.height(near) <= best {
        return NO_HIT;
    }
    golden_max_above(t_from, t_to, best, |t| {
        p[2] + t * d2 - profile.height((p[0] + t * d0).hypot(p[1] + t * d1))
    })
    .1
}

/// One height per pose.
pub fn run(job: &PosesJob) -> Vec<f64> {
    match base(job.points.clone(), job.triangles.clone()) {
        None => vec![NO_HIT; job.poses.len()],
        Some(b) => run_on(&b, &job.poses, &job.profile),
    }
}

/// One height per pose, on a base that may be kept between requests.
pub fn run_on(base: &PoseBase, poses: &[[f64; 3]], profile: &Profile) -> Vec<f64> {
    let mut heights = vec![NO_HIT; poses.len()];
    heights
        .par_chunks_mut(BLOCK)
        .zip(poses.par_chunks(BLOCK))
        .for_each(|(heights, poses)| {
            let mut last = u32::MAX;
            for (height, &p) in heights.iter_mut().zip(poses) {
                *height = pose(base, profile, p, &mut last);
            }
        });
    heights
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::profile::{Kind, Segment};

    /// A square bar along a: 20 long, from -5 to 5 in u and v (only the four long sides).
    fn bar() -> (Vec<[f64; 3]>, Vec<[u32; 3]>) {
        let mut points = Vec::new();
        for a in [0.0, 20.0] {
            for (u, v) in [(-5.0, -5.0), (5.0, -5.0), (5.0, 5.0), (-5.0, 5.0)] {
                points.push([a, u, v]);
            }
        }
        let mut triangles = Vec::new();
        for k in 0..4u32 {
            let n = (k + 1) % 4;
            triangles.push([k, n, n + 4]);
            triangles.push([k, n + 4, k + 4]);
        }
        (points, triangles)
    }

    fn flat(radius: f64) -> Profile {
        Profile::new(vec![Segment {
            kind: Kind::Flat,
            rho_from: 0.0,
            rho_to: radius,
            z_from: 0.0,
            z_to: 0.0,
            centre_rho: 0.0,
            centre_z: 0.0,
            radius: 0.0,
        }])
        .unwrap()
    }

    #[test]
    fn square_bar_from_the_side_and_from_the_corner() {
        let (points, triangles) = bar();
        let quarter = std::f64::consts::FRAC_PI_4;
        let job = PosesJob {
            threads: 1,
            points,
            triangles,
            poses: vec![
                [0.0, 0.0, 10.0],     // onto a flat side: 5 above the axis
                [quarter, 0.0, 10.0], // onto a corner: 5·√2
                [0.0, 0.0, 40.0],     // beside the bar
                [0.0, 7.0, 10.0],     // 7 sideways, radius 1: misses
            ],
            profile: flat(1.0),
        };
        let z = run(&job);
        assert!((z[0] - 5.0).abs() < 1e-12, "{}", z[0]);
        assert!((z[1] - 50f64.sqrt()).abs() < 1e-12, "{}", z[1]);
        assert_eq!(z[2], NO_HIT);
        assert_eq!(z[3], NO_HIT);
    }

    fn ball_nose(radius: f64, corner: f64) -> Profile {
        let flat = radius - corner;
        let mut pieces = Vec::new();
        if flat > 0.0 {
            pieces.push(Segment {
                kind: Kind::Flat,
                rho_from: 0.0,
                rho_to: flat,
                z_from: 0.0,
                z_to: 0.0,
                centre_rho: 0.0,
                centre_z: 0.0,
                radius: 0.0,
            });
        }
        pieces.push(Segment {
            kind: Kind::Arc,
            rho_from: flat,
            rho_to: radius,
            z_from: 0.0,
            z_to: corner,
            centre_rho: flat,
            centre_z: corner,
            radius: corner,
        });
        Profile::new(pieces).unwrap()
    }

    /// A wavy tube of 2·n·m triangles, poses all around it, on its corners and beside it.
    fn tube(n: u32, m: u32) -> (PoseBase, Vec<[f64; 3]>) {
        let turn = 2.0 * std::f64::consts::PI;
        let mut points = Vec::new();
        for i in 0..=m {
            for k in 0..n {
                let angle = k as f64 / n as f64 * turn;
                let r = 15.0 + 3.0 * (3.0 * angle).sin() + (i as f64 * 0.7).cos();
                points.push([i as f64 * 1.3, r * angle.cos(), r * angle.sin()]);
            }
        }
        let mut triangles = Vec::new();
        for i in 0..m {
            for k in 0..n {
                let (a, b) = (i * n + k, i * n + (k + 1) % n);
                triangles.push([a, b, b + n]);
                triangles.push([a, b + n, a + n]);
            }
        }
        let poses = (0..500)
            .map(|k| {
                let phi = (k * 7 % 48) as f64 / 48.0 * turn - 1.0;
                let q = [0.0, 0.0, 4.5, -11.0, 19.0][k % 5];
                [phi, q, (k * 13 % 101) as f64 * 0.3 - 2.0]
            })
            .collect();
        (base(points, triangles).unwrap(), poses)
    }

    /// The tree leaves nothing out: every pose against all elements one by one.
    #[test]
    fn the_tree_finds_what_a_look_at_everything_finds() {
        let (mesh, poses) = tube(40, 20);
        for profile in [flat(6.0), ball_nose(3.0, 3.0), ball_nose(5.0, 1.0)] {
            let reach = profile.radius + SEAM;
            let mut hits = 0;
            for (got, [phi, q, a]) in run_on(&mesh, &poses, &profile).into_iter().zip(&poses) {
                let (sin, cos) = phi.sin_cos();
                let all = (0..mesh.elements.len())
                    .map(|m| element_contact(&mesh, &profile, m, sin, cos, *q, *a, reach, NO_HIT))
                    .fold(NO_HIT, f64::max);
                assert!(
                    got == all || (got - all).abs() < 1e-13,
                    "{got} against {all}"
                );
                hits += (got > NO_HIT) as usize;
            }
            assert!(hits > 300, "only {hits} poses hit");
        }
    }

    /// The same bits with one thread and with many, however the work was shared out.
    #[test]
    fn the_number_of_threads_changes_nothing() {
        let (mesh, poses) = tube(60, 30);
        let profile = ball_nose(5.0, 1.0);
        let with = |threads: usize| {
            let pool = rayon::ThreadPoolBuilder::new().num_threads(threads).build();
            pool.unwrap().install(|| run_on(&mesh, &poses, &profile))
        };
        let one = with(1);
        for _ in 0..5 {
            assert_eq!(one, with(7));
        }
    }
}
