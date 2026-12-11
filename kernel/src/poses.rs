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
//! Finding the few elements under the tool is most of the work. Two facts make an index
//! possible that serves every direction:
//!
//! * the coordinate `a` does not change with the direction;
//! * across the bar, an element is a circle (centre and radius in the u-v plane), and for
//!   directions close to each other its sideways position `y` changes by at most
//!   (distance from the axis) × (difference of the angles).
//!
//! So the full turn is cut into 60 sectors of 6°. For each sector that is actually used,
//! the elements are filed once into a grid over (`a`, `y` at the middle of the sector),
//! each widened by what the angle can shift it, and every cell is sorted by an upper bound
//! on how high its elements can reach seen from that sector. A pose looks only at the
//! cells under its tool and stops reading a cell as soon as that bound falls below the
//! best contact it already has – with a large tool (a holder, radius 32 mm) this took one
//! request from 12 s to 0.8 s with the same result. Sectors are built on first use, by
//! whichever thread gets there first – but only for sectors with enough poses to pay for
//! it (`GRID_FROM_SCANS`, depending on the tool's size): the others use a plain list of the
//! elements sorted along the bar (`pose_scan`), which costs no building at all. Poses are independent – every thread takes its share and writes
//! its own results.
//!
//! This is the addon's `vierachs_huelle.je_stellung`.

use crate::profile::{golden_max, Profile};
use rayon::prelude::*;

pub const NO_HIT: f64 = f64::NEG_INFINITY;
const SEAM: f64 = 1e-9;
const INSIDE_SLACK: f64 = 1e-9;
/// A triangle whose normal is closer than this to "across the tool axis" stands on edge
/// for this pose: only its edges and points can touch.
const UPRIGHT: f64 = 1e-9;
/// Sectors over a full turn (6° each). Each sector sorts its cells by how high an element
/// can reach seen from that sector, so it is not shared with the opposite direction.
const SECTORS: usize = 60;
/// At most this many cells per grid direction.
const MAX_CELLS: usize = 2048;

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
    /// Distance of the farthest point of the circle from the axis.
    far: f64,
}

fn place(points: &[[f64; 3]], corners: &[u32]) -> Place {
    let mut low = [f64::INFINITY; 3];
    let mut high = [f64::NEG_INFINITY; 3];
    for &i in corners {
        let p = points[i as usize];
        for k in 0..3 {
            low[k] = low[k].min(p[k]);
            high[k] = high[k].max(p[k]);
        }
    }
    let (u, v) = ((low[1] + high[1]) / 2.0, (low[2] + high[2]) / 2.0);
    let radius = (high[1] - low[1]).hypot(high[2] - low[2]) / 2.0;
    Place {
        a_from: low[0],
        a_to: high[0],
        u,
        v,
        radius,
        far: u.hypot(v) + radius,
    }
}

/// The grid of one sector: cells over (a, y); an element is listed in every cell its
/// widened box overlaps. `first` remembers its first cell, so that a query that covers
/// several of its cells takes it exactly once.
struct Grid {
    y_start: f64,
    n_y: usize,
    /// members[offsets[c]..offsets[c + 1]] are the elements of cell c = ia * n_y + iy.
    offsets: Vec<u32>,
    members: Vec<u32>,
    first: Vec<(u16, u16)>,
    /// Per element: an upper bound on its height seen from this sector (see `build`).
    bound: Vec<f32>,
}

/// What a mesh needs for the poses, whatever the tool: its points and triangles, every
/// element (triangle, edge, point) with its place, and a list sorted along the bar. Owned,
/// so that the server mode can keep it between requests (op 11, `service.rs`).
pub struct PoseBase {
    points: Vec<[f64; 3]>,
    triangles: Vec<[u32; 3]>,
    elements: Vec<Element>,
    places: Vec<Place>,
    a_start: f64,
    a_end: f64,
    /// Largest distance of any element from the axis.
    far: f64,
    /// All elements sorted by where they start along the bar, and the longest extent –
    /// for poses in sectors that get no grid (`pose_scan`).
    by_a: std::sync::OnceLock<(Vec<u32>, f64)>,
    /// The longest extent of any element along the bar.
    longest: f64,
}

/// The base seen with a tool of a given size: the cell size of the sector grids and the
/// grids themselves, built on demand and dropped with the view (they take 275–475 MB on a
/// 68 000-triangle mesh – too much to keep).
struct Mesh<'a> {
    base: &'a PoseBase,
    n_a: usize,
    cell: f64,
    sectors: Vec<std::sync::OnceLock<Grid>>,
}

impl std::ops::Deref for Mesh<'_> {
    type Target = PoseBase;
    fn deref(&self) -> &PoseBase {
        self.base
    }
}

impl Mesh<'_> {
    #[inline]
    fn a_cell(&self, a: f64) -> usize {
        (((a - self.a_start) / self.cell).floor().max(0.0) as usize).min(self.n_a - 1)
    }

    /// Middle direction of a sector and half its width, in radians.
    fn sector_angle(index: usize) -> (f64, f64) {
        let width = 2.0 * std::f64::consts::PI / SECTORS as f64;
        ((index as f64 + 0.5) * width, width / 2.0)
    }

    fn build(&self, sector: usize) -> Grid {
        let (middle, half) = Self::sector_angle(sector);
        let (sin, cos) = middle.sin_cos();
        // x = u·cos + v·sin is the height seen from the direction, y = v·cos − u·sin sideways.
        // Seen from any direction of the sector, y stays within ±(far + shift).
        let reach = self.far * (1.0 + half) + self.cell;
        let n_y = (((2.0 * reach) / self.cell).ceil() as usize).clamp(1, MAX_CELLS);
        let y_start = -reach;
        let y_cell = |y: f64| (((y - y_start) / self.cell).floor().max(0.0) as usize).min(n_y - 1);
        // How high an element can reach seen from any direction of this sector: x of its
        // circle's centre at the middle direction, plus its radius, plus what the angle can
        // add (|dx/dφ| ≤ distance from the axis).
        let bound: Vec<f32> = self
            .places
            .iter()
            .map(|p| {
                let x = p.u * cos + p.v * sin + p.radius + p.far * half;
                // Rounded up, so that the f32 never says less than the truth.
                (x as f32).next_up()
            })
            .collect();
        let boxes: Vec<(usize, usize, usize, usize)> = self
            .places
            .iter()
            .map(|p| {
                let y = p.v * cos - p.u * sin;
                let wide = p.radius + p.far * half;
                (
                    self.a_cell(p.a_from),
                    self.a_cell(p.a_to),
                    y_cell(y - wide),
                    y_cell(y + wide),
                )
            })
            .collect();
        let mut sizes = vec![0u32; self.n_a * n_y + 1];
        for &(a0, a1, y0, y1) in &boxes {
            for ia in a0..=a1 {
                for iy in y0..=y1 {
                    sizes[ia * n_y + iy + 1] += 1;
                }
            }
        }
        for c in 0..self.n_a * n_y {
            sizes[c + 1] += sizes[c];
        }
        let offsets = sizes.clone();
        let mut next = sizes;
        let mut members = vec![0u32; offsets[self.n_a * n_y] as usize];
        let mut first = Vec::with_capacity(boxes.len());
        for (index, &(a0, a1, y0, y1)) in boxes.iter().enumerate() {
            first.push((a0 as u16, y0 as u16));
            for ia in a0..=a1 {
                for iy in y0..=y1 {
                    let c = ia * n_y + iy;
                    members[next[c] as usize] = index as u32;
                    next[c] += 1;
                }
            }
        }
        // Within each cell the elements that can reach highest come first, so a pose can
        // stop reading a cell as soon as `bound` drops to what it already has. With a large
        // tool (a holder, radius 32 mm) almost the whole part lies under it, and without
        // this every pose read almost every element (12 s for one request).
        for c in 0..self.n_a * n_y {
            let cell = &mut members[offsets[c] as usize..offsets[c + 1] as usize];
            cell.sort_unstable_by(|&x, &y| bound[y as usize].total_cmp(&bound[x as usize]));
        }
        Grid {
            y_start,
            n_y,
            offsets,
            members,
            first,
            bound,
        }
    }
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

    // Triangles first: they lay down the surface, so that most edges and points of the
    // same cell can be skipped.
    let mut elements = Vec::with_capacity(triangles.len() + edges.len() + points.len());
    let mut places = Vec::with_capacity(elements.capacity());
    for (index, t) in triangles.iter().enumerate() {
        elements.push(Element::Triangle(index as u32));
        places.push(place(&points, t));
    }
    for &(i, j) in &edges {
        elements.push(Element::Edge(i, j));
        places.push(place(&points, &[i, j]));
    }
    for index in 0..points.len() as u32 {
        elements.push(Element::Point(index));
        places.push(place(&points, &[index]));
    }
    let a_start = places
        .iter()
        .map(|p| p.a_from)
        .fold(f64::INFINITY, f64::min);
    let a_end = places
        .iter()
        .map(|p| p.a_to)
        .fold(f64::NEG_INFINITY, f64::max);
    let far = places.iter().map(|p| p.far).fold(0.0, f64::max);
    let longest = places.iter().map(|p| p.a_to - p.a_from).fold(0.0, f64::max);
    Some(PoseBase {
        points,
        triangles,
        elements,
        places,
        a_start,
        a_end,
        far,
        by_a: std::sync::OnceLock::new(),
        longest,
    })
}

fn view(base: &PoseBase, radius: f64) -> Mesh<'_> {
    // Cells half a tool radius wide: a tool covers about 5 × 5 of them.
    let extent = (base.a_end - base.a_start).max(2.0 * base.far);
    let cell = (radius / 2.0).max(extent / MAX_CELLS as f64).max(1e-6);
    let n_a = ((((base.a_end - base.a_start) / cell).floor() as usize) + 1).clamp(1, MAX_CELLS);
    Mesh {
        base,
        n_a,
        cell,
        sectors: (0..SECTORS).map(|_| std::sync::OnceLock::new()).collect(),
    }
}

/// One pose. Local coordinates of a mesh point: (along, side, height) =
/// (a − a_pose, y − q, x).
fn pose(mesh: &Mesh, profile: &Profile, phi: f64, q: f64, a0: f64) -> f64 {
    let (sin, cos) = phi.sin_cos();
    let reach = profile.radius + SEAM;

    // The sector of this direction.
    let sector = sector_of(phi);
    let grid = mesh.sectors[sector].get_or_init(|| mesh.build(sector));
    let centre = q;
    if a0 + reach < mesh.a_start || a0 - reach > mesh.a_start + mesh.cell * mesh.n_a as f64 {
        return NO_HIT;
    }
    let (ia0, ia1) = (mesh.a_cell(a0 - reach), mesh.a_cell(a0 + reach));
    let y_cell =
        |y: f64| (((y - grid.y_start) / mesh.cell).floor().max(0.0) as usize).min(grid.n_y - 1);
    if centre - reach > grid.y_start + mesh.cell * grid.n_y as f64 || centre + reach < grid.y_start
    {
        return NO_HIT;
    }
    let (iy0, iy1) = (y_cell(centre - reach), y_cell(centre + reach));

    let mut best = NO_HIT;
    for ia in ia0..=ia1 {
        for iy in iy0..=iy1 {
            let c = ia * grid.n_y + iy;
            for &m in &grid.members[grid.offsets[c] as usize..grid.offsets[c + 1] as usize] {
                // Sorted by `bound`, highest first: the rest of the cell cannot beat `best`.
                if (grid.bound[m as usize] as f64) <= best {
                    break;
                }
                // Listed in several cells: take it in the first one of this query.
                let (fa, fy) = grid.first[m as usize];
                if (fa as usize).max(ia0) != ia || (fy as usize).max(iy0) != iy {
                    continue;
                }
                let z = element_contact(mesh, profile, m as usize, sin, cos, q, a0, reach, best);
                if z > best {
                    best = z;
                }
            }
        }
    }
    best
}

/// Contact of one element with the tool at a pose, or NO_HIT – what `pose` and `pose_scan`
/// do for every element they look at. `best` is what the pose has so far; an element that
/// cannot beat it may be skipped (NO_HIT), which does not change the maximum.
#[inline]
#[allow(clippy::too_many_arguments)]
fn element_contact(
    mesh: &Mesh,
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

/// The same as `pose`, without the grid of a sector: every element whose extent along the
/// bar comes within reach, from a list sorted along the bar. Cheaper than building a
/// sector's grid when only a few poses look that way (`run`).
fn pose_scan(mesh: &Mesh, profile: &Profile, phi: f64, q: f64, a0: f64) -> f64 {
    let (sin, cos) = phi.sin_cos();
    let reach = profile.radius + SEAM;
    let (by_a, longest) = mesh.by_a.get_or_init(|| {
        let mut order: Vec<u32> = (0..mesh.places.len() as u32).collect();
        order.sort_unstable_by(|&x, &y| {
            mesh.places[x as usize]
                .a_from
                .total_cmp(&mesh.places[y as usize].a_from)
        });
        let longest = mesh
            .places
            .iter()
            .map(|p| p.a_to - p.a_from)
            .fold(0.0, f64::max);
        (order, longest)
    });
    // Elements starting in [a0 − reach − longest, a0 + reach] can reach the tool.
    let from = by_a.partition_point(|&m| mesh.places[m as usize].a_from < a0 - reach - longest);
    let to = by_a.partition_point(|&m| mesh.places[m as usize].a_from <= a0 + reach);
    let mut best = NO_HIT;
    for &m in &by_a[from..to] {
        let place = &mesh.places[m as usize];
        // x of anything in the element is at most its circle's x plus its radius.
        if place.u * cos + place.v * sin + place.radius <= best {
            continue;
        }
        let z = element_contact(mesh, profile, m as usize, sin, cos, q, a0, reach, best);
        if z > best {
            best = z;
        }
    }
    best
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
    golden_max(t_from, t_to, |t| {
        p[2] + t * d2 - profile.height((p[0] + t * d0).hypot(p[1] + t * d1))
    })
    .1
}

/// When a sector gets its grid. Measured on a 68 000-triangle mesh: building a sector's
/// grid costs about 20 ms; `pose_scan` costs about 7 µs per pose with a small tool, whose
/// window along the bar holds 8 % of the elements – about 0.1 µs per element looked at.
/// A sector gets its grid when its poses would look at more than this many times the
/// elements of the whole mesh: poses × window share > GRID_FROM_SCANS.
const GRID_FROM_SCANS: f64 = 200.0;
/// Never fewer poses than this for a grid.
const GRID_FROM_POSES: usize = 100;

#[inline]
fn sector_of(phi: f64) -> usize {
    let turn = phi.rem_euclid(2.0 * std::f64::consts::PI);
    ((turn / (2.0 * std::f64::consts::PI) * SECTORS as f64) as usize).min(SECTORS - 1)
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
    let mesh = view(base, profile.radius);
    let mut count = [0usize; SECTORS];
    for p in poses {
        count[sector_of(p[0])] += 1;
    }
    // Share of the elements a scanned pose looks at: its window along the bar.
    let length = (mesh.cell * mesh.n_a as f64).max(1e-9);
    let reach = profile.radius + SEAM;
    let share = ((2.0 * reach + mesh.longest) / length).min(1.0);
    let from = ((GRID_FROM_SCANS / share).ceil() as usize).max(GRID_FROM_POSES);
    poses
        .par_iter()
        .map(|p| {
            if count[sector_of(p[0])] >= from {
                pose(&mesh, profile, p[0], p[1], p[2])
            } else {
                pose_scan(&mesh, profile, p[0], p[1], p[2])
            }
        })
        .collect()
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
}
