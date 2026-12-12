//! Foot points on the exact surfaces of a part: for many points in space the closest point
//! of the part, to better than 1e-9 mm – or the honest answer "undecided".
//!
//! The part comes twice: as its NURBS surfaces (`nurbs.rs`) and as a triangle mesh of the
//! whole part that strays at most `tolerance` (τ) from the true surfaces, every triangle
//! with the number of its surface. A surface counts only where its triangles cover it (it
//! is trimmed). The mesh finds where to look, Newton's method on the surface gives the
//! exact foot, and a set of checks decides whether that foot is certainly the closest
//! point of the whole part. Where they cannot, the answer is "undecided" and the caller
//! asks its CAD kernel for that one point: a wrong "sure" is an error, an "undecided" only
//! costs time.
//!
//! **Prepared once per part** (`base`):
//!
//! 1. A tree of boxes over the triangles (each node holds the box around its triangles,
//!    split at the median along the longest side) answers "closest triangle" and "all
//!    triangles within x" without looking at most of the mesh.
//! 2. Every triangle corner gets its parameters (u, v) on the triangle's surface. The
//!    surface is probed on a grid (a few probes per knot span); the probe closest to the
//!    triangle's centre starts a Newton search for the foot of the centre, and that foot
//!    starts the search for each corner. Going through the centre keeps the three corners
//!    on the same side of a seam. A foot farther than 2 τ from its mesh point is not
//!    believed; the triangle is then marked "parameters unknown".
//! 3. Per surface the neighbour across each triangle edge. An edge with no partner in the
//!    same surface is a boundary edge; all boundary edges go into a second tree.
//!
//! **Per point P** (`run_on`):
//!
//! 1. `dm`, the distance to the closest triangle. Farther than `reach + τ`: "too far".
//! 2. Candidates: all triangles within `dm + 3 τ`, closest first. The true closest point
//!    lies within τ of a triangle that is at most `dm + 2 τ` away, so it is among them.
//! 3. For each candidate that could still hold a point as close as the best foot so far
//!    (its mesh distance less τ is below that foot's distance): start at the triangle's
//!    closest point (parameters blended from the corners) and search the foot on the
//!    surface (`foot`, below). The search stays inside the surface's parameter rectangle.
//! 4. A foot is "inside" its trimmed surface when its (u, v) lies in a triangle of that
//!    surface (found by walking from the start triangle across edges in the parameter
//!    plane), the surface point is within 2 τ of that triangle's point at the same
//!    position, the search was not held by the rectangle's border, and no boundary edge of
//!    the surface is closer than `BOUNDARY_MARGIN` · τ to it.
//! 5. "Sure" needs all of: an inside foot exists; every candidate of step 3 gave a
//!    converged search; no other foot – inside or not – is closer than the best one plus
//!    `TIE_GAP`; the best distance agrees with the mesh (`|d − dm| <= 2 τ`). Otherwise
//!    "undecided": a search that did not settle, a candidate on a surface without NURBS or
//!    with unknown parameters, a closer foot outside the trimmed surface (the closest
//!    point is then on an edge), two feet at the same distance, too many candidates.
//!    A sure answer also carries the unit normal `S_u × S_v` at the foot (the caller reads
//!    the side P is on from the sign of `(P − F)·n`); where the tangents span no plane the
//!    answer is undecided.
//!
//!    A foot outside the trimmed surface that is *farther* than the best one does not
//!    spoil the answer: it is the lowest point of the untrimmed surface around its
//!    candidate, so the trimmed piece there cannot come closer either.
//!
//! **The foot search** minimises `f = |S(u, v) − P|²` (Levenberg–Marquardt): with
//! `r = S − P` the gradient is `(r·S_u, r·S_v)` and the Hessian
//! `[[S_u·S_u + r·S_uu, S_u·S_v + r·S_uv], [·, S_v·S_v + r·S_vv]]`, both exact. A step
//! solves `(H + λ·diag(S_u·S_u, S_v·S_v)) δ = −g`; λ starts at 0 (pure Newton), grows
//! while the matrix is not positive definite or the step does not lower `f`, and shrinks
//! after every good step. A parameter at the border of the rectangle whose gradient pushes
//! outwards is held there and the step is solved for the other one alone. The search has
//! settled when a pure Newton step (λ = 0, positive definite Hessian) moves the surface
//! point by less than `STEP_TOLERANCE`; because Newton's method squares its error per
//! step, the foot is then exact to rounding. A foot with an almost singular Hessian (P at
//! the centre of curvature) never passes this test and stays undecided – rightly, since
//! its direction is not determined.
//!
//! Parallel: the points are independent; each thread takes its share and only reads the
//! prepared data. Preparing probes and projects in parallel the same way.

//! **With the edges of the part** (`FootJob::curves`, op 31): the curves of the part's edges
//! come along, and feet on edges and close to the border of a surface are answered too.
//! Every boundary edge of the mesh is tied to the curve it lies on. Per point the foot on
//! every curve near it is searched as well (a point of a curve is a point of the part). A
//! surface foot closer than `BOUNDARY_MARGIN` · τ to the border of its surface is judged
//! by the exact curve: C, the closest point of the border to the foot G, is found on the
//! curve; no border lies between G and C, so G is on the side of the border that the
//! direction G − C shows – inside when it points the way the mesh triangle at the border
//! lies. A foot that is neither certainly on its trimmed surface nor certainly off it is
//! "unknown" and makes the answer undecided when it is as close as the best. The closest
//! of all certain points wins: a surface foot with status 0, a point on an edge with
//! status 3 (no surface, no normal). Without curves every border is "bare" and a point
//! whose answer could lie on one stays undecided, as before.
//!
//! **Whole segments** instead of points (op 32) are answered in `segment.rs`, on the same
//! prepared part. For them `base` also notes whether the mesh is a closed skin.
//!
use crate::nurbs::{Curve, Surface};
use rayon::prelude::*;

pub mod segment;

type V = [f64; 3];

/// The foot is the closest point of the part, exact to rounding.
pub const SURE: u8 = 0;
/// The kernel cannot vouch for a foot; distance and point are those of the mesh.
pub const UNDECIDED: u8 = 1;
/// The mesh is farther than `reach + tolerance`; nothing was computed.
pub const TOO_FAR: u8 = 2;
/// The closest point is certain, but it lies on an edge of the part (or where the surface
/// has no normal): distance and point are exact, there is no surface and no normal.
pub const SURE_EDGE: u8 = 3;
/// "No surface" in an answer.
pub const NO_FACE: u32 = u32::MAX;

/// Candidates reach this many τ beyond the closest triangle: the closest point of the part
/// is within τ of a triangle at most `dm + 2 τ` away, and an accepted foot may be up to
/// `dm + 2 τ` away itself, so everything within τ of it lies in triangles up to `dm + 3 τ`.
const CANDIDATE_BAND: f64 = 3.0;
/// An accepted foot is at most this many τ off the mesh distance (τ each for the mesh
/// being off the surface at the foot and at the closest mesh point).
const MATCH_BAND: f64 = 2.0;
/// A foot closer than this many τ to a boundary edge of its surface is not "inside". The
/// true edge curve sags up to τ from its mesh edge, and the triangles' parameters are
/// good to another τ; twice that as reserve.
const BOUNDARY_MARGIN: f64 = 4.0;
/// Two different feet whose distances differ by less than this (mm) are a tie.
const TIE_GAP: f64 = 1e-9;
/// Feet on the same surface closer together than this (mm) are the same foot. Searches
/// from different starts agree far better unless the foot is badly determined – and then
/// "two feet, a tie" is the right reading.
const SAME_FOOT: f64 = 1e-8;
/// Feet as close as the best count as the same answer when they are no farther apart than
/// this (mm): the two surfaces at an edge and the edge's own curve agree only to the
/// tolerance of the CAD kernel's edges.
const SAME_PLACE: f64 = 1e-6;
/// The direction from the border to a foot must lie at least this much (cosine) along or
/// against the inward direction of the mesh triangle there to say "inside" or "outside".
const SIDE_CLEAR: f64 = 0.5;
/// The search has settled when a pure Newton step moves the surface point by less than
/// this (mm), plus an allowance for rounding at the size of the part.
const STEP_TOLERANCE: f64 = 1e-11;
/// Pure Newton steps shorter than this (mm, at a part size of 100 mm) are taken even if
/// `f` does not drop: the drop is then below the rounding of `f` itself.
const SMALL_STEP: f64 = 1e-5;
/// A search gives up after this many steps (it normally needs 3 to 6).
const MAX_STEPS: usize = 60;
/// A point with more candidate triangles than this is undecided (it sits at a centre of
/// curvature, where a whole patch is equally far).
const MAX_CANDIDATES: usize = 512;
/// The walk through the parameter plane gives up after this many triangles.
const WALK_MAX: usize = 64;
/// A corner's or centre's foot is believed up to this many τ from the mesh point.
const PROJECT_BAND: f64 = 2.0;
/// The tangents S_u and S_v give no normal when the sine of the angle between them is
/// below this (or one of them has no length).
const FLAT_TANGENTS: f64 = 1e-9;
/// At most this many probes per surface for the start of the projection.
const PROBES_MAX: usize = 1 << 18;

#[inline]
fn sub(a: V, b: V) -> V {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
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
fn distance(a: V, b: V) -> f64 {
    let d = sub(a, b);
    dot(d, d).sqrt()
}
#[inline]
fn blend(corners: &[V; 3], w: [f64; 3]) -> V {
    [0, 1, 2].map(|k| corners[0][k] * w[0] + corners[1][k] * w[1] + corners[2][k] * w[2])
}

/// Closest point of segment a–b to p.
fn closest_on_segment(p: V, a: V, b: V) -> V {
    let ab = sub(b, a);
    let length = dot(ab, ab);
    let t = if length > 0.0 {
        (dot(sub(p, a), ab) / length).clamp(0.0, 1.0)
    } else {
        0.0
    };
    [0, 1, 2].map(|k| a[k] + ab[k] * t)
}

/// Closest point of triangle (a, b, c) to p, as weights of the corners (Ericson, Real-Time
/// Collision Detection 5.1.5). A triangle without area falls back to its edges.
fn closest_on_triangle(p: V, [a, b, c]: [V; 3]) -> [f64; 3] {
    let weights = (|| {
        let (ab, ac, ap) = (sub(b, a), sub(c, a), sub(p, a));
        let (d1, d2) = (dot(ab, ap), dot(ac, ap));
        if d1 <= 0.0 && d2 <= 0.0 {
            return [1.0, 0.0, 0.0];
        }
        let bp = sub(p, b);
        let (d3, d4) = (dot(ab, bp), dot(ac, bp));
        if d3 >= 0.0 && d4 <= d3 {
            return [0.0, 1.0, 0.0];
        }
        let vc = d1 * d4 - d3 * d2;
        if vc <= 0.0 && d1 >= 0.0 && d3 <= 0.0 {
            let v = d1 / (d1 - d3);
            return [1.0 - v, v, 0.0];
        }
        let cp = sub(p, c);
        let (d5, d6) = (dot(ab, cp), dot(ac, cp));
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
        let scale = 1.0 / (va + vb + vc);
        let (v, w) = (vb * scale, vc * scale);
        [1.0 - v - w, v, w]
    })();
    if weights.iter().all(|w| w.is_finite()) {
        return weights;
    }
    // No area: the closest of the three edges, as weights.
    let mut best = ([1.0, 0.0, 0.0], f64::INFINITY);
    for (i, j) in [(0, 1), (1, 2), (2, 0)] {
        let corners = [a, b, c];
        let ab = sub(corners[j], corners[i]);
        let length = dot(ab, ab);
        let t = if length > 0.0 {
            (dot(sub(p, corners[i]), ab) / length).clamp(0.0, 1.0)
        } else {
            0.0
        };
        let mut w = [0.0; 3];
        w[i] = 1.0 - t;
        w[j] = t;
        let d = distance(p, blend(&corners, w));
        if d < best.1 {
            best = (w, d);
        }
    }
    best.0
}

// ---------------------------------------------------------------------------------------
// The tree of boxes
// ---------------------------------------------------------------------------------------

/// Marks a leaf in `Node::b`; the rest of `b` is then the number of items.
const LEAF: u32 = 1 << 31;
/// A node with at most this many items is not split further.
const LEAF_ITEMS: usize = 4;
/// Halves of at least this many items are built on two threads.
const PARALLEL_FROM: usize = 1 << 15;

/// Inner node: `a`, `b` are the two children. Leaf: `a` is the first place in `order`,
/// `b` the number of items with `LEAF` set.
struct Node {
    low: V,
    high: V,
    a: u32,
    b: u32,
}

/// Boxes sorted into a binary tree: every node holds the box around all its items and is
/// split at the median of the box centres along the longest side.
struct Tree {
    nodes: Vec<Node>,
    order: Vec<u32>,
}

fn bounds(boxes: &[(V, V)], items: &[u32]) -> (V, V) {
    let mut low = [f64::INFINITY; 3];
    let mut high = [f64::NEG_INFINITY; 3];
    for &i in items {
        let (lo, hi) = boxes[i as usize];
        for k in 0..3 {
            low[k] = low[k].min(lo[k]);
            high[k] = high[k].max(hi[k]);
        }
    }
    (low, high)
}

/// Sorts `items` so that the half with the smaller box centres along the longest side of
/// the node comes first; returns where the second half starts.
fn split(boxes: &[(V, V)], items: &mut [u32], low: V, high: V) -> usize {
    let axis = (0..3)
        .max_by(|&a, &b| (high[a] - low[a]).total_cmp(&(high[b] - low[b])))
        .unwrap();
    let centre = |i: u32| boxes[i as usize].0[axis] + boxes[i as usize].1[axis];
    let mid = items.len() / 2;
    items.select_nth_unstable_by(mid, |&a, &b| centre(a).total_cmp(&centre(b)));
    mid
}

/// Builds the subtree of `items` (which start at place `first` of the whole order) at the
/// end of `nodes`; returns its index there.
fn grow(nodes: &mut Vec<Node>, boxes: &[(V, V)], items: &mut [u32], first: usize) -> u32 {
    let (low, high) = bounds(boxes, items);
    let index = nodes.len();
    if items.len() <= LEAF_ITEMS {
        nodes.push(Node {
            low,
            high,
            a: first as u32,
            b: items.len() as u32 | LEAF,
        });
        return index as u32;
    }
    let mid = split(boxes, items, low, high);
    nodes.push(Node {
        low,
        high,
        a: 0,
        b: 0,
    });
    let (left, right) = items.split_at_mut(mid);
    let a = grow(nodes, boxes, left, first);
    let b = grow(nodes, boxes, right, first + mid);
    nodes[index].a = a;
    nodes[index].b = b;
    index as u32
}

/// As `grow`, but large halves on two threads; the subtree comes back as its own list with
/// the root first, and is appended to the parent's list with its child indices shifted.
fn grow_parallel(boxes: &[(V, V)], items: &mut [u32], first: usize) -> Vec<Node> {
    if items.len() < PARALLEL_FROM {
        let mut nodes = Vec::with_capacity(items.len() / 2 + 1);
        grow(&mut nodes, boxes, items, first);
        return nodes;
    }
    let (low, high) = bounds(boxes, items);
    let mid = split(boxes, items, low, high);
    let (left, right) = items.split_at_mut(mid);
    let (left, right) = rayon::join(
        || grow_parallel(boxes, left, first),
        || grow_parallel(boxes, right, first + mid),
    );
    let mut nodes = Vec::with_capacity(1 + left.len() + right.len());
    nodes.push(Node {
        low,
        high,
        a: 1,
        b: 1 + left.len() as u32,
    });
    for (part, shift) in [(left, 1u32), (right, nodes[0].b)] {
        nodes.extend(part.into_iter().map(|mut node| {
            if node.b & LEAF == 0 {
                node.a += shift;
                node.b += shift;
            }
            node
        }));
    }
    nodes
}

#[inline]
fn box_distance_squared(p: V, low: V, high: V) -> f64 {
    let mut sum = 0.0;
    for k in 0..3 {
        let gap = (low[k] - p[k]).max(p[k] - high[k]).max(0.0);
        sum += gap * gap;
    }
    sum
}

impl Tree {
    fn build(boxes: &[(V, V)]) -> Tree {
        let mut order: Vec<u32> = (0..boxes.len() as u32).collect();
        let nodes = if boxes.is_empty() {
            Vec::new()
        } else {
            grow_parallel(boxes, &mut order, 0)
        };
        Tree { nodes, order }
    }

    fn items(&self, node: &Node) -> &[u32] {
        let first = node.a as usize;
        &self.order[first..first + (node.b & !LEAF) as usize]
    }

    /// The item with the smallest `measure` not above `limit`. Nodes whose box is farther
    /// than the best so far are skipped; of two children the closer is searched first.
    fn nearest(&self, p: V, limit: f64, measure: impl FnMut(u32) -> f64) -> Option<(f64, u32)> {
        self.nearest_by(
            |low, high| box_distance_squared(p, low, high),
            limit,
            measure,
        )
    }

    /// As `nearest`, for anything that can say how far (squared, never too much) it is
    /// from a box.
    fn nearest_by(
        &self,
        apart: impl Fn(V, V) -> f64,
        limit: f64,
        mut measure: impl FnMut(u32) -> f64,
    ) -> Option<(f64, u32)> {
        if self.nodes.is_empty() {
            return None;
        }
        let mut best = limit;
        let mut found = None;
        // Deep enough: the tree halves its items at every level.
        let mut stack = [(0u32, 0.0_f64); 72];
        let mut top = 1;
        stack[0] = (0, apart(self.nodes[0].low, self.nodes[0].high));
        while top > 0 {
            top -= 1;
            let (index, gap) = stack[top];
            if gap > best * best {
                continue;
            }
            let node = &self.nodes[index as usize];
            if node.b & LEAF != 0 {
                for &item in self.items(node) {
                    let d = measure(item);
                    if d <= best {
                        best = d;
                        found = Some((d, item));
                    }
                }
                continue;
            }
            let (na, nb) = (&self.nodes[node.a as usize], &self.nodes[node.b as usize]);
            let ga = apart(na.low, na.high);
            let gb = apart(nb.low, nb.high);
            let (near, far) = if ga <= gb {
                ((node.a, ga), (node.b, gb))
            } else {
                ((node.b, gb), (node.a, ga))
            };
            stack[top] = far;
            stack[top + 1] = near;
            top += 2;
        }
        found
    }

    /// Calls `visit` for every item whose box is within `radius` of p.
    fn within(&self, p: V, radius: f64, visit: impl FnMut(u32)) {
        let limit = radius * radius;
        self.reached(
            |low, high| box_distance_squared(p, low, high) <= limit,
            visit,
        );
    }

    /// Calls `visit` for every item in a box that `reaches` says could matter.
    fn reached(&self, reaches: impl Fn(V, V) -> bool, mut visit: impl FnMut(u32)) {
        if self.nodes.is_empty() {
            return;
        }
        let mut stack = [0u32; 72];
        let mut top = 1;
        while top > 0 {
            top -= 1;
            let node = &self.nodes[stack[top] as usize];
            if !reaches(node.low, node.high) {
                continue;
            }
            if node.b & LEAF != 0 {
                for &item in self.items(node) {
                    visit(item);
                }
                continue;
            }
            stack[top] = node.a;
            stack[top + 1] = node.b;
            top += 2;
        }
    }
}

// ---------------------------------------------------------------------------------------
// The foot search on one surface
// ---------------------------------------------------------------------------------------

/// Result of one foot search.
#[derive(Clone, Copy, Debug)]
pub struct Search {
    pub uv: [f64; 2],
    pub point: V,
    pub distance: f64,
    /// A pure Newton step shorter than the tolerance ended the search.
    pub settled: bool,
    /// The border of the parameter rectangle held the search (the point found is the
    /// lowest of the rectangle there, but no foot of a perpendicular).
    pub held: bool,
}

/// Searches the foot of `p` on `surface` from `start` (see the head comment). `stride`
/// limits how far one step may move each parameter; `tolerance` is the step length (mm)
/// that counts as settled, `small` the one below which pure Newton steps are taken blindly.
pub fn foot(
    surface: &Surface,
    p: V,
    start: [f64; 2],
    stride: [f64; 2],
    tolerance: f64,
    small: f64,
) -> Search {
    let domain = surface.domain();
    let (low, high) = ([domain[0], domain[2]], [domain[1], domain[3]]);
    let mut uv = [
        start[0].clamp(low[0], high[0]),
        start[1].clamp(low[1], high[1]),
    ];
    let mut e = surface.eval(uv[0], uv[1]);
    let mut r = sub(e.s, p);
    let mut f = dot(r, r);
    let mut lambda = 0.0_f64;
    let failed = |uv: [f64; 2], point: V, f: f64| Search {
        uv,
        point,
        distance: f.sqrt(),
        settled: false,
        held: false,
    };
    for _ in 0..MAX_STEPS {
        let g = [dot(r, e.su), dot(r, e.sv)];
        let metric = [dot(e.su, e.su), dot(e.su, e.sv), dot(e.sv, e.sv)];
        let h = [
            metric[0] + dot(r, e.suu),
            metric[1] + dot(r, e.suv),
            metric[2] + dot(r, e.svv),
        ];
        // A parameter at the border whose downhill direction leaves the rectangle is held.
        let hold =
            [0, 1].map(|k| (uv[k] <= low[k] && g[k] > 0.0) || (uv[k] >= high[k] && g[k] < 0.0));
        if hold[0] && hold[1] {
            return Search {
                uv,
                point: e.s,
                distance: f.sqrt(),
                settled: true,
                held: true,
            };
        }
        // Try steps with growing damping until one lowers f.
        loop {
            // The damping weighs each parameter by how far it moves the surface point; a
            // trace of the other one keeps a parameter that moves nothing (at a pole)
            // from making the matrix singular.
            let trace = 1e-9 * (metric[0] + metric[2]);
            let (a11, a12, a22) = (
                h[0] + lambda * (metric[0] + trace),
                h[1],
                h[2] + lambda * (metric[2] + trace),
            );
            let step = if hold[0] {
                (a22 > 0.0).then(|| [0.0, -g[1] / a22])
            } else if hold[1] {
                (a11 > 0.0).then(|| [-g[0] / a11, 0.0])
            } else {
                let det = a11 * a22 - a12 * a12;
                (a11 > 0.0 && a22 > 0.0 && det > 1e-10 * a11 * a22).then(|| {
                    [
                        (-g[0] * a22 + g[1] * a12) / det,
                        (-g[1] * a11 + g[0] * a12) / det,
                    ]
                })
            };
            let Some(mut step) = step.filter(|s| s[0].is_finite() && s[1].is_finite()) else {
                lambda = (lambda * 10.0).max(1e-3);
                if lambda > 1e12 {
                    return failed(uv, e.s, f);
                }
                continue;
            };
            // How far the surface point moves with this step.
            let moved = |s: [f64; 2]| {
                (metric[0] * s[0] * s[0] + 2.0 * metric[1] * s[0] * s[1] + metric[2] * s[1] * s[1])
                    .max(0.0)
                    .sqrt()
            };
            let length = moved(step);
            let last = lambda == 0.0 && length <= tolerance;
            if !last {
                let shrink = (stride[0] / step[0].abs())
                    .min(stride[1] / step[1].abs())
                    .min(1.0);
                if shrink < 1.0 {
                    step = [step[0] * shrink, step[1] * shrink];
                }
            }
            let wanted = [uv[0] + step[0], uv[1] + step[1]];
            let next = [
                wanted[0].clamp(low[0], high[0]),
                wanted[1].clamp(low[1], high[1]),
            ];
            let e_next = surface.eval(next[0], next[1]);
            let r_next = sub(e_next.s, p);
            let f_next = dot(r_next, r_next);
            if last {
                return Search {
                    uv: next,
                    point: e_next.s,
                    distance: f_next.sqrt(),
                    settled: true,
                    held: hold[0] || hold[1] || next != wanted,
                };
            }
            let blind = lambda == 0.0 && length <= small;
            // A step that only reaches the border (a start a rounding away from it) need
            // not lower f: from the border on, the parameter is held.
            let to_border = next != wanted && f_next <= f;
            if next != uv && (f_next < f || blind || to_border) {
                uv = next;
                e = e_next;
                r = r_next;
                f = f_next;
                lambda *= 0.1;
                if lambda < 1e-6 {
                    lambda = 0.0;
                }
                break;
            }
            lambda = (lambda * 10.0).max(1e-3);
            if lambda > 1e12 {
                return failed(uv, e.s, f);
            }
        }
    }
    failed(uv, e.s, f)
}

/// Result of one foot search on a curve.
#[derive(Clone, Copy, Debug)]
struct CurveSearch {
    t: f64,
    point: V,
    distance: f64,
    settled: bool,
    /// The search ended at an end of the curve (the point is the closest of the curve
    /// there, but no foot of a perpendicular).
    end: bool,
}

/// Searches the point of `curve` closest to `p` from `start` – the foot search of the
/// surfaces with one parameter: `f = |C(t) − P|²`, gradient `r·C'`, Hessian
/// `C'·C' + r·C''`, damped where a step does not lower `f`, held at the ends of the range.
fn curve_foot(
    curve: &Curve,
    p: V,
    start: f64,
    stride: f64,
    tolerance: f64,
    small: f64,
) -> CurveSearch {
    let [low, high] = curve.range();
    let mut t = start.clamp(low, high);
    let (mut c, mut c1, mut c2) = curve.eval(t);
    let mut r = sub(c, p);
    let mut f = dot(r, r);
    let mut lambda = 0.0_f64;
    let failed = |t: f64, point: V, f: f64| CurveSearch {
        t,
        point,
        distance: f.sqrt(),
        settled: false,
        end: false,
    };
    for _ in 0..MAX_STEPS {
        let g = dot(r, c1);
        let metric = dot(c1, c1);
        let h = metric + dot(r, c2);
        if (t <= low && g > 0.0) || (t >= high && g < 0.0) {
            return CurveSearch {
                t,
                point: c,
                distance: f.sqrt(),
                settled: true,
                end: true,
            };
        }
        loop {
            let a = h + lambda * metric.max(f64::MIN_POSITIVE);
            let step = -g / a;
            if !(a > 0.0) || !step.is_finite() {
                lambda = (lambda * 10.0).max(1e-3);
                if lambda > 1e12 {
                    return failed(t, c, f);
                }
                continue;
            }
            let length = step.abs() * metric.sqrt();
            let last = lambda == 0.0 && length <= tolerance;
            let step = if last {
                step
            } else {
                step.clamp(-stride, stride)
            };
            let wanted = t + step;
            let next = wanted.clamp(low, high);
            let (c_next, c1_next, c2_next) = curve.eval(next);
            let r_next = sub(c_next, p);
            let f_next = dot(r_next, r_next);
            if last {
                return CurveSearch {
                    t: next,
                    point: c_next,
                    distance: f_next.sqrt(),
                    settled: true,
                    end: next != wanted,
                };
            }
            let blind = lambda == 0.0 && length <= small;
            let to_end = next != wanted && f_next <= f;
            if next != t && (f_next < f || blind || to_end) {
                t = next;
                c = c_next;
                c1 = c1_next;
                c2 = c2_next;
                r = r_next;
                f = f_next;
                lambda *= 0.1;
                if lambda < 1e-6 {
                    lambda = 0.0;
                }
                break;
            }
            lambda = (lambda * 10.0).max(1e-3);
            if lambda > 1e12 {
                return failed(t, c, f);
            }
        }
    }
    failed(t, c, f)
}

// ---------------------------------------------------------------------------------------
// Preparing a part
// ---------------------------------------------------------------------------------------

/// What a caller sends to prepare a part.
pub struct FootJob {
    pub surfaces: Vec<Surface>,
    pub points: Vec<V>,
    pub triangles: Vec<[u32; 3]>,
    /// Per triangle the number of its surface; a number that is no index into `surfaces`
    /// (any, e.g. `u32::MAX`) marks a triangle on a surface that was not sent.
    pub faces: Vec<u32>,
    /// The mesh strays at most this far (mm) from the true surfaces.
    pub tolerance: f64,
    /// The curves of the part's edges; empty: none were sent (every border stays bare).
    pub curves: Vec<Curve>,
}

/// A boundary edge of the mesh: one side of a triangle with no neighbour in its surface.
struct Border {
    a: V,
    b: V,
    face: u32,
    /// The third corner of its triangle – it lies on the inner side.
    third: V,
    /// The curve it lies on; `NO_FACE`: none (bare).
    curve: u32,
    /// Parameter of the curve at the middle, and how much parameter the edge spans.
    t: f64,
    dt: f64,
    /// Another boundary edge of the same surface lies exactly on it: a seam, where the
    /// surface goes on.
    seam: bool,
}

/// A part prepared for foot queries. Owned, so that the server mode can keep it between
/// requests (ops 29 and 30, `service.rs`).
pub struct FootBase {
    surfaces: Vec<Surface>,
    corners: Vec<[V; 3]>,
    faces: Vec<u32>,
    tolerance: f64,
    /// Parameters of the three corners of every triangle on its surface; NaN: unknown.
    uv: Vec<[[f64; 2]; 3]>,
    /// The triangle across the edge from corner k to corner k + 1; `NO_FACE`: none.
    neighbours: Vec<[u32; 3]>,
    tree: Tree,
    /// Boundary edges of the mesh (without those of no length).
    edges: Vec<Border>,
    edge_tree: Tree,
    curves: Vec<Curve>,
    /// Largest absolute coordinate of the part.
    size: f64,
    /// Triangles on surfaces that were sent, and those of them with unknown parameters.
    pub with_surface: usize,
    pub unknown: usize,
    /// Boundary edges of the mesh (seams not counted), and those of them on no curve.
    pub borders: usize,
    pub bare: usize,
    /// The whole mesh is a closed skin (`segment.rs`): only then can a point be said to
    /// lie in the part or outside it.
    pub closed: bool,
}

/// One answer.
#[derive(Clone, Copy, Debug)]
pub struct Foot {
    pub status: u8,
    pub distance: f64,
    pub point: V,
    pub face: u32,
    pub uv: [f64; 2],
    /// Unit normal of the surface at the foot, `S_u × S_v` – the side the surface's own
    /// parametrisation calls "up"; NaN unless the answer is sure.
    pub normal: V,
}

/// Numbers per answer in `Foot::row`.
pub const ROW: usize = 11;

impl Foot {
    /// The answer as eleven numbers: status, distance, x, y, z of the foot, surface
    /// (−1: none), u, v, x, y, z of the normal.
    pub fn row(&self) -> [f64; ROW] {
        [
            self.status as f64,
            self.distance,
            self.point[0],
            self.point[1],
            self.point[2],
            if self.face == NO_FACE {
                -1.0
            } else {
                self.face as f64
            },
            self.uv[0],
            self.uv[1],
            self.normal[0],
            self.normal[1],
            self.normal[2],
        ]
    }
}

/// The probes of one surface: a grid of surface points and a tree over them.
struct Probes {
    us: Vec<f64>,
    vs: Vec<f64>,
    points: Vec<V>,
    tree: Tree,
}

fn probe(surface: &Surface) -> Probes {
    let (p, q) = surface.degrees();
    // Degree + 1 probes per span, and at least eight intervals along each side.
    let pieces = |direction: usize, degree: usize| {
        (degree + 1).max(8usize.div_ceil(surface.spans(direction)))
    };
    let mut us = surface.probes(0, pieces(0, p));
    let mut vs = surface.probes(1, pieces(1, q));
    // Too many: drop every second one along the longer list (the ends stay).
    while us.len() * vs.len() > PROBES_MAX {
        let list = if us.len() >= vs.len() {
            &mut us
        } else {
            &mut vs
        };
        let last = *list.last().unwrap();
        let mut thinned: Vec<f64> = list.iter().copied().step_by(2).collect();
        if *thinned.last().unwrap() != last {
            thinned.push(last);
        }
        *list = thinned;
    }
    let points: Vec<V> = us
        .par_iter()
        .flat_map_iter(|&u| vs.iter().map(move |&v| surface.point(u, v)))
        .collect();
    let boxes: Vec<(V, V)> = points.iter().map(|&p| (p, p)).collect();
    Probes {
        tree: Tree::build(&boxes),
        us,
        vs,
        points,
    }
}

const UNKNOWN: [[f64; 2]; 3] = [[f64::NAN; 2]; 3];

/// Parameters of the three corners of one triangle (step 2 of preparing).
fn project(
    surface: &Surface,
    probes: &Probes,
    corners: &[V; 3],
    band: f64,
    tolerance: f64,
    small: f64,
) -> [[f64; 2]; 3] {
    let domain = surface.domain();
    let whole = [domain[1] - domain[0], domain[3] - domain[2]];
    let centre = blend(corners, [1.0 / 3.0; 3]);
    let at = |item: u32| {
        let item = item as usize;
        [
            probes.us[item / probes.vs.len()],
            probes.vs[item % probes.vs.len()],
        ]
    };
    let measure = |item: u32| distance(centre, probes.points[item as usize]);
    let Some((first_distance, first)) = probes.tree.nearest(centre, f64::INFINITY, measure) else {
        return UNKNOWN;
    };
    let from = |start: [f64; 2]| -> Option<[[f64; 2]; 3]> {
        let middle = foot(surface, centre, start, whole, tolerance, small);
        if !(middle.distance <= band) {
            return None;
        }
        let mut uv = UNKNOWN;
        for (slot, &corner) in uv.iter_mut().zip(corners) {
            let found = foot(surface, corner, middle.uv, whole, tolerance, small);
            if !(found.distance <= band) {
                return None;
            }
            *slot = found.uv;
        }
        Some(uv)
    };
    if let Some(uv) = from(at(first)) {
        return uv;
    }
    // The closest probe led astray: try the next ones around it, closest first.
    let mut others: Vec<(f64, u32)> = Vec::new();
    probes
        .tree
        .within(centre, 2.0 * first_distance + band, |item| {
            if item != first {
                others.push((measure(item), item));
            }
        });
    others.sort_by(|a, b| a.0.total_cmp(&b.0));
    others
        .iter()
        .take(16)
        .find_map(|&(_, item)| from(at(item)))
        .unwrap_or(UNKNOWN)
}

/// Checks a job and prepares it for queries.
pub fn base(job: FootJob) -> Result<FootBase, String> {
    let FootJob {
        surfaces,
        points,
        triangles,
        faces,
        tolerance,
        curves,
    } = job;
    if !(tolerance > 0.0) || !tolerance.is_finite() {
        return Err("the mesh tolerance must be positive and finite".into());
    }
    if faces.len() != triangles.len() {
        return Err(format!(
            "{} surface numbers for {} triangles",
            faces.len(),
            triangles.len()
        ));
    }
    if triangles.len() >= LEAF as usize || surfaces.len() >= NO_FACE as usize {
        return Err("too many triangles or surfaces".into());
    }
    if points.iter().flatten().any(|c| !c.is_finite()) {
        return Err("a point of the mesh is not finite".into());
    }
    if let Some(bad) = triangles
        .iter()
        .flatten()
        .find(|&&i| i as usize >= points.len())
    {
        return Err(format!(
            "triangle refers to point {bad}, but there are {}",
            points.len()
        ));
    }
    let corners: Vec<[V; 3]> = triangles
        .iter()
        .map(|t| t.map(|i| points[i as usize]))
        .collect();
    let size = points
        .iter()
        .flatten()
        .fold(0.0_f64, |m, c| m.max(c.abs()))
        .max(surfaces.iter().map(Surface::size).fold(0.0, f64::max))
        .max(curves.iter().map(Curve::size).fold(0.0, f64::max));
    let (step, small) = allowances(size);

    // The tree over all triangles.
    let boxes: Vec<(V, V)> = corners
        .par_iter()
        .map(|c| {
            (
                [0, 1, 2].map(|k| c[0][k].min(c[1][k]).min(c[2][k])),
                [0, 1, 2].map(|k| c[0][k].max(c[1][k]).max(c[2][k])),
            )
        })
        .collect();
    let tree = Tree::build(&boxes);
    drop(boxes);
    let closed = segment::closed(&corners, &tree, 1e-9 * (1.0 + size));

    // Parameters of the corners: probes per surface that has triangles, then every
    // triangle on its own.
    let mut used = vec![false; surfaces.len()];
    for &face in &faces {
        if let Some(flag) = used.get_mut(face as usize) {
            *flag = true;
        }
    }
    let probes: Vec<Option<Probes>> = surfaces
        .par_iter()
        .zip(&used)
        .map(|(surface, &used)| used.then(|| probe(surface)))
        .collect();
    let band = PROJECT_BAND * tolerance;
    let uv: Vec<[[f64; 2]; 3]> = corners
        .par_iter()
        .zip(&faces)
        .map(|(triangle, &face)| match probes.get(face as usize) {
            Some(Some(probes)) => project(
                &surfaces[face as usize],
                probes,
                triangle,
                band,
                step,
                small,
            ),
            _ => UNKNOWN,
        })
        .collect();
    drop(probes);
    let with_surface = faces
        .iter()
        .filter(|&&f| (f as usize) < surfaces.len())
        .count();
    let unknown = uv
        .iter()
        .zip(&faces)
        .filter(|(uv, &f)| (f as usize) < surfaces.len() && uv[0][0].is_nan())
        .count();

    // Neighbours: every edge of a triangle with a surface as (surface, smaller point,
    // larger point, triangle, which edge), sorted – equal edges then lie side by side.
    let mut sides: Vec<(u32, u32, u32, u32, u8)> = Vec::with_capacity(with_surface * 3);
    for (t, (triangle, &face)) in triangles.iter().zip(&faces).enumerate() {
        if (face as usize) < surfaces.len() {
            for k in 0..3 {
                let (a, b) = (triangle[k], triangle[(k + 1) % 3]);
                sides.push((face, a.min(b), a.max(b), t as u32, k as u8));
            }
        }
    }
    sides.par_sort_unstable();
    let mut neighbours = vec![[NO_FACE; 3]; triangles.len()];
    let mut edges: Vec<Border> = Vec::new();
    let mut from = 0;
    while from < sides.len() {
        let key = (sides[from].0, sides[from].1, sides[from].2);
        let mut to = from + 1;
        while to < sides.len() && (sides[to].0, sides[to].1, sides[to].2) == key {
            to += 1;
        }
        if to - from == 2 {
            let (one, two) = (sides[from], sides[from + 1]);
            neighbours[one.3 as usize][one.4 as usize] = two.3;
            neighbours[two.3 as usize][two.4 as usize] = one.3;
        } else {
            // Alone: the surface ends here. Three or more: no clear neighbour – treated as
            // a boundary too, which only makes more points undecided.
            let (a, b) = (points[key.1 as usize], points[key.2 as usize]);
            if distance(a, b) > 0.0 {
                let owner = sides[from];
                edges.push(Border {
                    a,
                    b,
                    face: key.0,
                    third: corners[owner.3 as usize][(owner.4 as usize + 2) % 3],
                    curve: NO_FACE,
                    t: f64::NAN,
                    dt: f64::NAN,
                    seam: false,
                });
            }
        }
        from = to;
    }
    let edge_boxes: Vec<(V, V)> = edges
        .iter()
        .map(|e| {
            (
                [0, 1, 2].map(|k| e.a[k].min(e.b[k])),
                [0, 1, 2].map(|k| e.a[k].max(e.b[k])),
            )
        })
        .collect();
    let edge_tree = Tree::build(&edge_boxes);
    // Seams: two boundary edges of one surface with the same ends.
    let same = 1e-9 * (1.0 + size);
    let seams: Vec<bool> = edges
        .par_iter()
        .enumerate()
        .map(|(i, e)| {
            let middle = [0, 1, 2].map(|k| (e.a[k] + e.b[k]) / 2.0);
            let mut seam = false;
            edge_tree.within(middle, same, |item| {
                let o = &edges[item as usize];
                if item as usize != i
                    && o.face == e.face
                    && ((distance(o.a, e.a) <= same && distance(o.b, e.b) <= same)
                        || (distance(o.a, e.b) <= same && distance(o.b, e.a) <= same))
                {
                    seam = true;
                }
            });
            seam
        })
        .collect();
    // The curve of every boundary edge.
    let curve_probes = probe_curves(&curves);
    let attached: Vec<Option<(u32, f64, f64)>> = edges
        .par_iter()
        .map(|e| attach(&curves, &curve_probes, e.a, e.b, band, step, small))
        .collect();
    drop(curve_probes);
    for ((e, seam), attached) in edges.iter_mut().zip(seams).zip(attached) {
        e.seam = seam;
        if let Some((curve, t, dt)) = attached {
            e.curve = curve;
            e.t = t;
            e.dt = dt;
        }
    }
    let borders = edges.iter().filter(|e| !e.seam).count();
    let bare = edges
        .iter()
        .filter(|e| !e.seam && e.curve == NO_FACE)
        .count();

    Ok(FootBase {
        surfaces,
        corners,
        faces,
        tolerance,
        uv,
        neighbours,
        tree,
        edges,
        edge_tree,
        curves,
        size,
        with_surface,
        unknown,
        borders,
        bare,
        closed,
    })
}

/// Points along all curves and a tree over them, to find the curve of a boundary edge.
struct CurveProbes {
    owner: Vec<(u32, f64)>,
    points: Vec<V>,
    tree: Tree,
}

fn probe_curves(curves: &[Curve]) -> CurveProbes {
    let mut owner = Vec::new();
    let mut points = Vec::new();
    for (index, curve) in curves.iter().enumerate() {
        let pieces = (curve.degree() + 1).max(8usize.div_ceil(curve.spans()));
        for t in curve.probes(pieces) {
            owner.push((index as u32, t));
            points.push(curve.eval(t).0);
        }
    }
    let boxes: Vec<(V, V)> = points.iter().map(|&p| (p, p)).collect();
    CurveProbes {
        tree: Tree::build(&boxes),
        owner,
        points,
    }
}

/// The curve a boundary edge (a, b) of the mesh lies on: the one closest to its middle
/// among those that pass within `band` of the middle and of both ends. With it the
/// parameter at the middle and the parameter the edge spans.
fn attach(
    curves: &[Curve],
    probes: &CurveProbes,
    a: V,
    b: V,
    band: f64,
    tolerance: f64,
    small: f64,
) -> Option<(u32, f64, f64)> {
    let middle = [0, 1, 2].map(|k| (a[k] + b[k]) / 2.0);
    let measure = |item: u32| distance(middle, probes.points[item as usize]);
    let (first, _) = probes.tree.nearest(middle, f64::INFINITY, measure)?;
    // Per curve near the middle its closest probe.
    let mut starts: Vec<(f64, u32, f64)> = Vec::new();
    probes
        .tree
        .within(middle, 2.0 * first + band + distance(a, b), |item| {
            let d = measure(item);
            let (curve, t) = probes.owner[item as usize];
            match starts.iter_mut().find(|s| s.1 == curve) {
                Some(s) => {
                    if d < s.0 {
                        *s = (d, curve, t);
                    }
                }
                None => starts.push((d, curve, t)),
            }
        });
    starts.sort_by(|x, y| x.0.total_cmp(&y.0));
    let mut best: Option<(f64, u32, f64, f64)> = None;
    for &(_, index, start) in starts.iter().take(16) {
        let curve = &curves[index as usize];
        let range = curve.range();
        let whole = range[1] - range[0];
        let at_middle = curve_foot(curve, middle, start, whole, tolerance, small);
        if !(at_middle.distance <= band) {
            continue;
        }
        let at_a = curve_foot(curve, a, at_middle.t, whole, tolerance, small);
        let at_b = curve_foot(curve, b, at_middle.t, whole, tolerance, small);
        if !(at_a.distance <= band && at_b.distance <= band) {
            continue;
        }
        if best.is_none_or(|x| at_middle.distance < x.0) {
            best = Some((
                at_middle.distance,
                index,
                at_middle.t,
                (at_b.t - at_a.t).abs(),
            ));
        }
    }
    best.map(|(_, curve, t, dt)| (curve, t, dt))
}

/// Step length that counts as settled and the one below which steps are taken blindly, for
/// numbers of the given size: rounding moves a surface point by a few 1e-16 of its size.
fn allowances(size: f64) -> (f64, f64) {
    (
        STEP_TOLERANCE + 64.0 * f64::EPSILON * size,
        SMALL_STEP * (1.0 + size / 100.0),
    )
}

// ---------------------------------------------------------------------------------------
// Asking
// ---------------------------------------------------------------------------------------

/// Twice the signed area of (a, b, c) in the parameter plane.
#[inline]
fn turn(a: [f64; 2], b: [f64; 2], c: [f64; 2]) -> f64 {
    (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
}

/// What is known about a settled surface foot.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum Class {
    /// A point of the part: inside its trimmed surface.
    Valid,
    /// A point of the part on the border of its surface – on an edge.
    Border,
    /// Certainly beyond the border of its surface: no point of the part.
    Outside,
    Unknown,
}

struct Found {
    face: u32,
    uv: [f64; 2],
    point: V,
    distance: f64,
    class: Class,
}

struct EdgeFound {
    curve: u32,
    point: V,
    distance: f64,
}

/// Work lists of one thread, reused from point to point.
#[derive(Default)]
struct Scratch {
    candidates: Vec<(f64, u32, [f64; 3])>,
    feet: Vec<Found>,
    edge_feet: Vec<EdgeFound>,
}

impl FootBase {
    /// The triangle of `face` whose parameter triangle holds `uv`, with the weights of its
    /// corners there – found by walking from `start` across the edge the point lies
    /// farthest beyond. None: the walk left the surface, met unknown parameters or a
    /// triangle without area in the parameter plane, or took too long.
    fn locate(&self, start: u32, uv: [f64; 2]) -> Option<(u32, [f64; 3])> {
        let mut t = start;
        for _ in 0..WALK_MAX {
            let c = self.uv[t as usize];
            let area = turn(c[0], c[1], c[2]);
            if !(area.abs() > 0.0) || !area.is_finite() {
                return None;
            }
            // Weight of corner k: the area opposite it, over the whole.
            let w = [
                turn(c[1], c[2], uv) / area,
                turn(c[2], c[0], uv) / area,
                turn(c[0], c[1], uv) / area,
            ];
            // The edge from corner k to k + 1 lies opposite corner k + 2.
            let (edge, lowest) = (0..3)
                .map(|k| (k, w[(k + 2) % 3]))
                .min_by(|a, b| a.1.total_cmp(&b.1))
                .unwrap();
            if lowest >= -1e-9 {
                return Some((t, w));
            }
            t = self.neighbours[t as usize][edge];
            if t == NO_FACE {
                return None;
            }
        }
        None
    }

    /// The stride of a curve search started at a boundary edge.
    fn curve_stride(&self, border: &Border) -> f64 {
        let range = self.curves[border.curve as usize].range();
        (2.0 * border.dt).max(1e-3 * (range[1] - range[0]))
    }

    /// Does the direction from the mesh corner at `corner` to `g` point into one of the
    /// triangles of `face` there? None: no triangle of the surface has a corner there.
    fn in_fan(&self, face: u32, corner: V, g: V) -> Option<bool> {
        let same = 1e-6 * (1.0 + self.size);
        let d = sub(g, corner);
        let mut any = false;
        let mut inside = false;
        self.tree.within(corner, same, |t| {
            if inside || self.faces[t as usize] != face {
                return;
            }
            let c = &self.corners[t as usize];
            let Some(k) = (0..3).find(|&k| distance(c[k], corner) <= same) else {
                return;
            };
            any = true;
            let (a, b) = (sub(c[(k + 1) % 3], c[k]), sub(c[(k + 2) % 3], c[k]));
            // d = alpha · a + beta · b + a part across the triangle.
            let (aa, ab, bb) = (dot(a, a), dot(a, b), dot(b, b));
            let det = aa * bb - ab * ab;
            if !(det > 1e-12 * aa * bb) {
                return;
            }
            let (da, db) = (dot(d, a), dot(d, b));
            let alpha = (da * bb - db * ab) / det;
            let beta = (db * aa - da * ab) / det;
            let flat = [0, 1, 2].map(|i| alpha * a[i] + beta * b[i]);
            let slack = 0.1; // of the triangle's sides, about six degrees
            if dot(flat, flat) >= 0.25 * dot(d, d)
                && alpha * aa.sqrt() >= -slack * dot(flat, flat).sqrt()
                && beta * bb.sqrt() >= -slack * dot(flat, flat).sqrt()
            {
                inside = true;
            }
        });
        any.then_some(inside)
    }

    /// Is this settled foot a point of the part – inside its trimmed surface? (Step 4 of
    /// the head comment, and "with the edges of the part" there.)
    fn classify(
        &self,
        p: V,
        face: u32,
        start: u32,
        search: &Search,
        step: f64,
        small: f64,
    ) -> Class {
        let g = search.point;
        let margin = BOUNDARY_MARGIN * self.tolerance;
        let band = MATCH_BAND * self.tolerance;
        // The border of the surface near the foot: the closest point of its curves.
        let mut near = false;
        let mut bare = false;
        let mut closest: Option<(CurveSearch, u32)> = None;
        self.edge_tree.within(g, margin, |item| {
            let border = &self.edges[item as usize];
            if border.face != face
                || border.seam
                || distance(g, closest_on_segment(g, border.a, border.b)) > margin
            {
                return;
            }
            near = true;
            if border.curve == NO_FACE {
                bare = true;
                return;
            }
            let curve = &self.curves[border.curve as usize];
            let found = curve_foot(curve, g, border.t, self.curve_stride(border), step, small);
            if !found.settled {
                bare = true;
            } else if closest
                .as_ref()
                .is_none_or(|c| found.distance < c.0.distance)
            {
                closest = Some((found, item));
            }
        });
        // Stopped by the rectangle of the parameters before the line to p stood on the
        // surface: no foot. (Stopped exactly where it stands on it – on a seam – is one.)
        let stopped_short = search.held && {
            let e = self.surfaces[face as usize].eval(search.uv[0], search.uv[1]);
            let r = sub(e.s, p);
            let upright = |tangent: V| {
                dot(r, tangent).abs() <= 1e-9 * (dot(r, r) * dot(tangent, tangent)).sqrt()
            };
            !(upright(e.su) && upright(e.sv))
        };
        if !near {
            // Well away from every border: the walk through the parameter plane decides.
            if !search.held {
                if let Some((triangle, weights)) = self.locate(start, search.uv) {
                    let on_mesh = blend(&self.corners[triangle as usize], weights);
                    if distance(on_mesh, g) <= band + TIE_GAP {
                        return Class::Valid;
                    }
                }
            }
            // Not found by walking, or stopped by the rectangle of the parameters. Off the
            // surface for certain when none of its triangles is near (the mesh covers the
            // trimmed surface to τ).
            let mut covered = false;
            self.tree.within(g, band, |t| {
                if !covered && self.faces[t as usize] == face {
                    let corners = &self.corners[t as usize];
                    let on_mesh = blend(corners, closest_on_triangle(g, *corners));
                    covered = distance(g, on_mesh) <= band;
                }
            });
            if !covered {
                return Class::Outside;
            }
            // On the surface, but stopped short: the surface goes on there (a seam), and
            // the foot is found from the other side.
            return if stopped_short {
                Class::Unknown
            } else {
                Class::Valid
            };
        }
        let Some((on_border, item)) = closest.filter(|_| !bare) else {
            return Class::Unknown;
        };
        if on_border.distance <= TIE_GAP {
            return Class::Border;
        }
        if on_border.end {
            // The closest border point is a corner of the surface. The foot is at least a
            // right angle away from both borders that meet there (else one of them would
            // be closer): inside exactly when it lies in the fan of triangles at the corner.
            return match self.in_fan(face, on_border.point, g) {
                Some(true) if !stopped_short => Class::Valid,
                Some(false) => Class::Outside,
                _ => Class::Unknown,
            };
        }
        // Nothing of the border lies between the foot and its closest border point: the
        // foot is on the side its direction from there shows.
        let border = &self.edges[item as usize];
        let along = sub(border.b, border.a);
        let reach = dot(sub(border.third, border.a), along) / dot(along, along);
        let inward = sub(
            border.third,
            [0, 1, 2].map(|k| border.a[k] + reach * along[k]),
        );
        let off = sub(g, on_border.point);
        let cosine = dot(off, inward) / (dot(off, off) * dot(inward, inward)).sqrt();
        if cosine >= SIDE_CLEAR {
            // Inside – but a search stopped short there (at a seam) found no foot.
            if stopped_short {
                Class::Unknown
            } else {
                Class::Valid
            }
        } else if cosine <= -SIDE_CLEAR {
            Class::Outside
        } else {
            Class::Unknown
        }
    }

    fn ask(&self, p: V, reach: f64, scratch: &mut Scratch) -> Foot {
        let tau = self.tolerance;
        let nothing = |status: u8, distance: f64, point: V| Foot {
            status,
            distance,
            point,
            face: NO_FACE,
            uv: [f64::NAN; 2],
            normal: [f64::NAN; 3],
        };
        if p.iter().any(|c| !c.is_finite()) {
            return nothing(UNDECIDED, f64::NAN, [f64::NAN; 3]);
        }
        let closest = |t: u32| {
            let corners = &self.corners[t as usize];
            let weights = closest_on_triangle(p, *corners);
            (distance(p, blend(corners, weights)), weights)
        };
        // 1. The closest triangle.
        let Some((dm, near)) = self.tree.nearest(p, reach + tau, |t| closest(t).0) else {
            return nothing(TOO_FAR, f64::INFINITY, [f64::NAN; 3]);
        };
        let near_corners = &self.corners[near as usize];
        let undecided = nothing(UNDECIDED, dm, blend(near_corners, closest(near).1));

        // 2. The candidates, closest first.
        let radius = dm + CANDIDATE_BAND * tau + TIE_GAP * (1.0 + dm);
        let candidates = &mut scratch.candidates;
        candidates.clear();
        self.tree.within(p, radius, |t| {
            let (d, weights) = closest(t);
            if d <= radius {
                candidates.push((d, t, weights));
            }
        });
        if candidates.len() > MAX_CANDIDATES {
            return undecided;
        }
        candidates.sort_by(|a, b| a.0.total_cmp(&b.0).then(a.1.cmp(&b.1)));

        let extent = p.iter().fold(self.size, |m, c| m.max(c.abs()));
        let (step, small) = allowances(extent);

        // 3. The closest point of every edge curve near p – points of the part for
        //    certain. A boundary edge on no curve may hide a closer point.
        let edge_feet = &mut scratch.edge_feet;
        edge_feet.clear();
        let mut bare = f64::INFINITY;
        let mut unsettled = false;
        self.edge_tree.within(p, radius, |item| {
            let border = &self.edges[item as usize];
            let d = distance(p, closest_on_segment(p, border.a, border.b));
            if d > radius {
                return;
            }
            if border.curve == NO_FACE {
                if !border.seam {
                    bare = bare.min(d);
                }
                return;
            }
            let curve = &self.curves[border.curve as usize];
            let found = curve_foot(curve, p, border.t, self.curve_stride(border), step, small);
            if !found.settled {
                unsettled = true;
            } else if !edge_feet
                .iter()
                .any(|e| e.curve == border.curve && distance(e.point, found.point) <= SAME_FOOT)
            {
                edge_feet.push(EdgeFound {
                    curve: border.curve,
                    point: found.point,
                    distance: found.distance,
                });
            }
        });
        if unsettled {
            return undecided;
        }
        let mut best = edge_feet
            .iter()
            .map(|e| e.distance)
            .fold(f64::INFINITY, f64::min);

        // 4. A foot search per candidate triangle that could still matter.
        let feet = &mut scratch.feet;
        feet.clear();
        for &(d, t, weights) in candidates.iter() {
            if d - tau >= best + TIE_GAP {
                break;
            }
            let face = self.faces[t as usize];
            let Some(surface) = self.surfaces.get(face as usize) else {
                return undecided;
            };
            let c = self.uv[t as usize];
            if c[0][0].is_nan() {
                return undecided;
            }
            let start =
                [0, 1].map(|k| c[0][k] * weights[0] + c[1][k] * weights[1] + c[2][k] * weights[2]);
            // One step may cross about two triangles; never less than a thousandth of the
            // rectangle, so that a triangle without width in (u, v) does not stall it.
            let domain = surface.domain();
            let stride = [0, 1].map(|k| {
                let low = c[0][k].min(c[1][k]).min(c[2][k]);
                let high = c[0][k].max(c[1][k]).max(c[2][k]);
                (2.0 * (high - low)).max(1e-3 * (domain[2 * k + 1] - domain[2 * k]))
            });
            let search = foot(surface, p, start, stride, step, small);
            if !search.settled {
                return undecided;
            }
            if feet
                .iter()
                .any(|k| k.face == face && distance(k.point, search.point) <= SAME_FOOT)
            {
                continue;
            }
            let class = self.classify(p, face, t, &search, step, small);
            if class == Class::Valid || class == Class::Border {
                best = best.min(search.distance);
            }
            feet.push(Found {
                face,
                uv: search.uv,
                point: search.point,
                distance: search.distance,
                class,
            });
        }

        // 5. The verdict: the closest certain point, if nothing uncertain is as close.
        if !best.is_finite()
            || bare - tau < best + TIE_GAP
            || !((best - dm).abs() <= MATCH_BAND * tau)
        {
            return undecided;
        }
        // The closest certain point is the answer. Around a foot the distance grows only
        // with the square of the way along the surface: other points as close as the best
        // (to `TIE_GAP`) within `flat` of it are its own surroundings, no second answer.
        let flat = 2.0 * (TIE_GAP * (1.0 + extent)).sqrt();
        let closest_of = |class: Class| {
            feet.iter()
                .filter(|f| f.class == class)
                .min_by(|a, b| a.distance.total_cmp(&b.distance))
        };
        let on_surface = closest_of(Class::Valid).filter(|f| f.distance <= best);
        let on_edge = edge_feet
            .iter()
            .min_by(|a, b| a.distance.total_cmp(&b.distance))
            .filter(|e| e.distance <= best);
        let on_border = closest_of(Class::Border).filter(|f| f.distance <= best);
        let (place, distance_there) = match (on_surface, on_edge, on_border) {
            (Some(f), _, _) => (f.point, f.distance),
            (None, Some(e), _) => (e.point, e.distance),
            (None, None, Some(f)) => (f.point, f.distance),
            (None, None, None) => return undecided,
        };
        // Everything else that is as close must lie there too; an unknown foot must not
        // be closer at all.
        for f in feet.iter().filter(|f| f.class != Class::Outside) {
            if f.distance < best - TIE_GAP
                || (f.distance < best + TIE_GAP && distance(f.point, place) > flat)
            {
                return undecided;
            }
        }
        if edge_feet
            .iter()
            .any(|e| e.distance < best + TIE_GAP && distance(e.point, place) > flat)
        {
            return undecided;
        }
        // A surface foot a hair farther than a point on its border, at the same place: the
        // surface foot, for its normal.
        let on_surface = on_surface.or_else(|| {
            closest_of(Class::Valid)
                .filter(|f| f.distance < best + TIE_GAP && distance(f.point, place) <= SAME_PLACE)
        });
        // The normal of the surface at the foot, S_u × S_v; where the two tangents do not
        // span a plane (a pole, a crease of the parametrisation) there is none.
        if let Some(winner) = on_surface {
            let e = self.surfaces[winner.face as usize].eval(winner.uv[0], winner.uv[1]);
            let across = cross(e.su, e.sv);
            let length = dot(across, across).sqrt();
            if length > FLAT_TANGENTS * (dot(e.su, e.su) * dot(e.sv, e.sv)).sqrt() {
                return Foot {
                    status: SURE,
                    distance: winner.distance,
                    point: winner.point,
                    face: winner.face,
                    uv: winner.uv,
                    normal: across.map(|c| c / length),
                };
            }
            if self.curves.is_empty() {
                return undecided; // callers of the first kind know no status 3
            }
        }
        nothing(SURE_EDGE, distance_there, place)
    }
}

/// One answer per point, on a prepared part. Points farther than `reach` (plus the mesh
/// tolerance) from the mesh are "too far" and cost almost nothing.
pub fn run_on(base: &FootBase, queries: &[V], reach: f64) -> Vec<Foot> {
    queries
        .par_iter()
        .map_init(Scratch::default, |scratch, &p| base.ask(p, reach, scratch))
        .collect()
}

/// Prepares the part and answers in one go (for callers that ask once).
pub fn run(job: FootJob, queries: &[V], reach: f64) -> Result<Vec<Foot>, String> {
    check_reach(reach)?;
    Ok(run_on(&base(job)?, queries, reach))
}

/// The reach may be anything from 0 up, also infinite; not NaN.
pub fn check_reach(reach: f64) -> Result<(), String> {
    if reach >= 0.0 {
        Ok(())
    } else {
        Err("the reach must not be negative".into())
    }
}

#[cfg(test)]
pub(crate) mod tests {
    use super::*;
    use crate::nurbs::tests::wavy;
    use std::f64::consts::FRAC_1_SQRT_2;

    /// A part put together surface by surface; every surface is meshed on a grid of its
    /// parameters, with its own points.
    #[derive(Default)]
    pub(crate) struct Part {
        pub(crate) surfaces: Vec<Surface>,
        pub(crate) points: Vec<V>,
        pub(crate) triangles: Vec<[u32; 3]>,
        pub(crate) faces: Vec<u32>,
        pub(crate) curves: Vec<Curve>,
    }

    impl Part {
        /// Meshes `surface` with `nu × nv` cells, two triangles each; a cell stays when
        /// `keep` says so for its middle. Returns how far the triangles stray from the
        /// surface (measured at the middles of triangles and edges, at equal parameters).
        pub(crate) fn add(
            &mut self,
            surface: Surface,
            nu: usize,
            nv: usize,
            keep: impl Fn(f64, f64) -> bool,
        ) -> f64 {
            let d = surface.domain();
            let face = self.surfaces.len() as u32;
            let first = self.points.len() as u32;
            let at = |i: usize, j: usize| {
                [
                    d[0] + (d[1] - d[0]) * i as f64 / nu as f64,
                    d[2] + (d[3] - d[2]) * j as f64 / nv as f64,
                ]
            };
            for i in 0..=nu {
                for j in 0..=nv {
                    let uv = at(i, j);
                    self.points.push(surface.point(uv[0], uv[1]));
                }
            }
            let mut stray = 0.0_f64;
            let index = |i: usize, j: usize| first + (i * (nv + 1) + j) as u32;
            for i in 0..nu {
                for j in 0..nv {
                    let middle = [
                        (at(i, j)[0] + at(i + 1, j)[0]) / 2.0,
                        (at(i, j)[1] + at(i, j + 1)[1]) / 2.0,
                    ];
                    if !keep(middle[0], middle[1]) {
                        continue;
                    }
                    for corners in [
                        [(i, j), (i + 1, j), (i + 1, j + 1)],
                        [(i, j), (i + 1, j + 1), (i, j + 1)],
                    ] {
                        self.triangles.push(corners.map(|(a, b)| index(a, b)));
                        self.faces.push(face);
                        let uv = corners.map(|(a, b)| at(a, b));
                        let xyz = corners.map(|(a, b)| self.points[index(a, b) as usize]);
                        for w in [
                            [1.0 / 3.0; 3],
                            [0.5, 0.5, 0.0],
                            [0.0, 0.5, 0.5],
                            [0.5, 0.0, 0.5],
                        ] {
                            let u = uv[0][0] * w[0] + uv[1][0] * w[1] + uv[2][0] * w[2];
                            let v = uv[0][1] * w[0] + uv[1][1] * w[1] + uv[2][1] * w[2];
                            stray = stray.max(distance(surface.point(u, v), blend(&xyz, w)));
                        }
                    }
                }
            }
            self.surfaces.push(surface);
            stray
        }

        pub(crate) fn base(self, tolerance: f64) -> FootBase {
            base(FootJob {
                surfaces: self.surfaces,
                points: self.points,
                triangles: self.triangles,
                faces: self.faces,
                tolerance,
                curves: self.curves,
            })
            .unwrap()
        }
    }

    /// A flat rectangle from `origin`, spanned by `a` (along u) and `b` (along v).
    pub(crate) fn plane(origin: V, a: V, b: V) -> Surface {
        let add = |p: V, q: V| [p[0] + q[0], p[1] + q[1], p[2] + q[2]];
        Surface::new(
            1,
            1,
            2,
            2,
            vec![0.0, 0.0, 1.0, 1.0],
            vec![0.0, 0.0, 1.0, 1.0],
            &[
                origin,
                add(origin, b),
                add(origin, a),
                add(add(origin, a), b),
            ],
            &[1.0; 4],
            [0.0, 1.0, 0.0, 1.0],
        )
        .unwrap()
    }

    /// Quarter of a cylinder around z: radius, height; u runs around, v along.
    pub(crate) fn cylinder(radius: f64, height: f64) -> Surface {
        let r = radius;
        Surface::new(
            2,
            1,
            3,
            2,
            vec![0.0, 0.0, 0.0, 1.0, 1.0, 1.0],
            vec![0.0, 0.0, 1.0, 1.0],
            &[
                [r, 0.0, 0.0],
                [r, 0.0, height],
                [r, r, 0.0],
                [r, r, height],
                [0.0, r, 0.0],
                [0.0, r, height],
            ],
            &[1.0, 1.0, FRAC_1_SQRT_2, FRAC_1_SQRT_2, 1.0, 1.0],
            [0.0, 1.0, 0.0, 1.0],
        )
        .unwrap()
    }

    /// An eighth of a sphere around the origin: u runs around z, v from the equator to the
    /// pole (where a whole edge of the rectangle is one point).
    pub(crate) fn sphere(radius: f64) -> Surface {
        let r = radius;
        let w = FRAC_1_SQRT_2;
        let equator = [[r, 0.0, 0.0], [r, r, 0.0], [0.0, r, 0.0]];
        let around = [1.0, w, 1.0];
        let mut poles = Vec::new();
        let mut weights = Vec::new();
        for i in 0..3 {
            let e = equator[i];
            poles.extend([e, [e[0], e[1], r], [0.0, 0.0, r]]);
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

    /// Numbers in 0 … 1, the same on every run.
    pub(crate) struct Dice(pub(crate) u64);
    impl Dice {
        pub(crate) fn next(&mut self) -> f64 {
            self.0 = self
                .0
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            (self.0 >> 11) as f64 / (1u64 << 53) as f64
        }
        pub(crate) fn between(&mut self, low: f64, high: f64) -> f64 {
            low + (high - low) * self.next()
        }
    }

    /// The closest point of the whole rectangle of a surface, found the dull way: a dense
    /// grid of points, then around each of the best grid hollows a small grid that is
    /// drawn tighter and tighter. Uses nothing but the points of the surface.
    fn dull_foot(surface: &Surface, p: V) -> (f64, [f64; 2]) {
        let d = surface.domain();
        let n = 160;
        let at = |i: usize, j: usize| {
            [
                d[0] + (d[1] - d[0]) * i as f64 / n as f64,
                d[2] + (d[3] - d[2]) * j as f64 / n as f64,
            ]
        };
        let far = |uv: [f64; 2]| distance(p, surface.point(uv[0], uv[1]));
        let grid: Vec<f64> = (0..=n)
            .flat_map(|i| (0..=n).map(move |j| (i, j)))
            .map(|(i, j)| far(at(i, j)))
            .collect();
        let value = |i: usize, j: usize| grid[i * (n + 1) + j];
        let mut hollows = Vec::new();
        for i in 0..=n {
            for j in 0..=n {
                let lowest = (i.saturating_sub(1)..=(i + 1).min(n)).all(|a| {
                    (j.saturating_sub(1)..=(j + 1).min(n)).all(|b| value(a, b) >= value(i, j))
                });
                if lowest {
                    hollows.push((value(i, j), at(i, j)));
                }
            }
        }
        hollows.sort_by(|a, b| a.0.total_cmp(&b.0));
        let mut best = (f64::INFINITY, [0.0; 2]);
        for &(_, start) in hollows.iter().take(6) {
            let mut centre = start;
            let mut half = [
                1.5 * (d[1] - d[0]) / n as f64,
                1.5 * (d[3] - d[2]) / n as f64,
            ];
            let mut here = far(centre);
            for _ in 0..70 {
                let middle = centre;
                for a in -4..=4 {
                    for b in -4..=4 {
                        let uv = [
                            (middle[0] + half[0] * a as f64 / 4.0).clamp(d[0], d[1]),
                            (middle[1] + half[1] * b as f64 / 4.0).clamp(d[2], d[3]),
                        ];
                        let value = far(uv);
                        if value < here {
                            here = value;
                            centre = uv;
                        }
                    }
                }
                half = [half[0] * 0.45, half[1] * 0.45];
            }
            if here < best.0 {
                best = (here, centre);
            }
        }
        best
    }

    #[test]
    fn plane_gives_the_height() {
        let mut part = Part::default();
        part.add(
            plane([0.0; 3], [40.0, 0.0, 0.0], [0.0, 30.0, 0.0]),
            1,
            1,
            |_, _| true,
        );
        let base = part.base(1e-3);
        assert_eq!((base.with_surface, base.unknown), (2, 0));
        let answers = run_on(
            &base,
            &[
                [10.0, 12.0, 7.5],
                [33.0, 3.0, -2.0],
                [20.0, 15.0, 0.0],
                [20.0, 15.0, 50.0],
            ],
            20.0,
        );
        for (answer, (d, x, y)) in
            answers
                .iter()
                .zip([(7.5, 10.0, 12.0), (2.0, 33.0, 3.0), (0.0, 20.0, 15.0)])
        {
            assert_eq!(answer.status, SURE, "{answer:?}");
            assert!((answer.distance - d).abs() < 1e-12);
            assert!(distance(answer.point, [x, y, 0.0]) < 1e-12);
            assert_eq!(answer.face, 0);
            assert!((answer.uv[0] - x / 40.0).abs() < 1e-13);
            assert!((answer.uv[1] - y / 30.0).abs() < 1e-13);
            // u runs along x, v along y: the normal is +z, above and below alike.
            assert!(distance(answer.normal, [0.0, 0.0, 1.0]) < 1e-15);
        }
        // 50 above with a reach of 20: not looked at.
        assert_eq!(answers[3].status, TOO_FAR);
        let row = answers[3].row();
        assert_eq!((row[0], row[5]), (2.0, -1.0));
        assert!(row[8].is_nan());
        assert_eq!(answers[0].row()[8..], [0.0, 0.0, 1.0]);
    }

    #[test]
    fn cylinder_gives_the_radial_distance() {
        let mut part = Part::default();
        let stray = part.add(cylinder(20.0, 30.0), 48, 4, |_, _| true);
        let base = part.base(1.5 * stray);
        assert_eq!(base.unknown, 0);
        let mut dice = Dice(1);
        let mut queries = Vec::new();
        let mut exact = Vec::new();
        for _ in 0..2000 {
            let angle = dice.between(0.1, 1.47);
            let rho = dice.between(6.0, 40.0);
            let z = dice.between(3.0, 27.0);
            queries.push([rho * angle.cos(), rho * angle.sin(), z]);
            exact.push((
                (rho - 20.0).abs(),
                [20.0 * angle.cos(), 20.0 * angle.sin(), z],
                [angle.cos(), angle.sin(), 0.0],
            ));
        }
        let answers = run_on(&base, &queries, f64::INFINITY);
        let mut sure = 0;
        for (answer, (d, foot, normal)) in answers.iter().zip(&exact) {
            assert_ne!(answer.status, TOO_FAR);
            if answer.status == SURE {
                sure += 1;
                assert!((answer.distance - d).abs() < 1e-10, "{answer:?} vs {d}");
                assert!(
                    distance(answer.point, *foot) < 1e-9,
                    "{answer:?} vs {foot:?}"
                );
                // Around from x to y, then along z: the normal points away from the axis.
                assert!(distance(answer.normal, *normal) < 1e-9, "{answer:?}");
            } else {
                // Undecided answers carry the mesh distance, good to the tolerance.
                assert!((answer.distance - d).abs() <= 1.5 * stray + 1e-12);
                assert!(answer.normal[0].is_nan());
            }
        }
        assert!(sure >= 1900, "only {sure} of 2000 sure");
    }

    #[test]
    fn sphere_gives_the_distance_to_the_centre_less_the_radius() {
        let surface = sphere(25.0);
        for (u, v) in [(0.0, 0.0), (0.3, 0.6), (1.0, 0.2), (0.5, 1.0)] {
            let s = surface.point(u, v);
            assert!((dot(s, s).sqrt() - 25.0).abs() < 1e-13);
        }
        let mut part = Part::default();
        let stray = part.add(surface, 40, 40, |_, _| true);
        let base = part.base(1.5 * stray);
        let mut dice = Dice(2);
        let mut queries = Vec::new();
        let mut exact = Vec::new();
        for _ in 0..2000 {
            let (around, up) = (dice.between(0.15, 1.42), dice.between(0.1, 1.3));
            let rho = dice.between(8.0, 45.0);
            let direction = [up.cos() * around.cos(), up.cos() * around.sin(), up.sin()];
            queries.push(direction.map(|c| c * rho));
            exact.push(((rho - 25.0).abs(), direction));
        }
        // Straight above the pole, where the parameters collapse: any answer but a wrong one.
        queries.push([0.01, 0.01, 30.0]);
        exact.push(((0.01f64 * 0.01 * 2.0 + 900.0).sqrt() - 25.0, [f64::NAN; 3]));
        let answers = run_on(&base, &queries, f64::INFINITY);
        let mut sure = 0;
        for (answer, (d, direction)) in answers.iter().zip(&exact) {
            if answer.status == SURE {
                sure += 1;
                assert!((answer.distance - d).abs() < 1e-10, "{answer:?} vs {d}");
                if direction[0].is_finite() {
                    let foot = direction.map(|c| c * 25.0);
                    assert!(
                        distance(answer.point, foot) < 1e-9,
                        "{answer:?} vs {foot:?}"
                    );
                    // Around z, then towards the pole: the normal points outwards.
                    assert!(distance(answer.normal, *direction) < 1e-9, "{answer:?}");
                }
            }
        }
        assert!(sure >= 1900, "only {sure} of 2001 sure");
    }

    #[test]
    fn wavy_surface_matches_the_dull_search() {
        for rational in [false, true] {
            let twin = wavy(9, rational);
            let mut part = Part::default();
            let stray = part.add(wavy(9, rational), 160, 160, |_, _| true);
            let base = part.base(1.5 * stray);
            assert_eq!(base.unknown, 0);
            let mut dice = Dice(3 + rational as u64);
            let queries: Vec<V> = (0..150)
                .map(|_| {
                    let on = twin.point(dice.between(0.0, 1.0), dice.between(0.0, 1.0));
                    [
                        on[0] + dice.between(-3.0, 3.0),
                        on[1] + dice.between(-3.0, 3.0),
                        on[2] + dice.between(-9.0, 9.0),
                    ]
                })
                .collect();
            let answers = run_on(&base, &queries, f64::INFINITY);
            let (mut sure, mut inner, mut worst) = (0, 0, 0.0_f64);
            for (answer, &p) in answers.iter().zip(&queries) {
                let (d, uv) = dull_foot(&twin, p);
                let deep = uv.iter().all(|&t| t > 0.03 && t < 0.97);
                inner += deep as usize;
                if answer.status == SURE {
                    sure += deep as usize;
                    worst = worst.max((answer.distance - d).abs());
                    assert!(
                        (answer.distance - d).abs() < 1e-9,
                        "{p:?}: {answer:?} vs {d} at {uv:?}"
                    );
                    assert!(
                        (answer.uv[0] - uv[0]).abs() < 1e-6 && (answer.uv[1] - uv[1]).abs() < 1e-6
                    );
                    assert!(distance(twin.point(answer.uv[0], answer.uv[1]), answer.point) < 1e-12);
                    // The line from the foot to the point runs along the normal.
                    let along = dot(sub(p, answer.point), answer.normal).abs();
                    assert!((along - answer.distance).abs() < 1e-9, "{answer:?}");
                    assert!((dot(answer.normal, answer.normal) - 1.0).abs() < 1e-14);
                } else if deep {
                    assert!((answer.distance - d).abs() <= 1.5 * stray + 1e-12);
                }
            }
            println!(
                "wavy (rational {rational}): {sure} of {inner} inner points sure, worst {worst:e}"
            );
            assert!(sure * 100 >= inner * 95, "only {sure} of {inner} sure");
        }
    }

    #[test]
    fn coarse_meshes_and_far_points_are_never_wrong() {
        // Coarse meshes (a large tolerance, many candidates) and points far above the
        // waves, where several hollows of the distance compete: fewer answers are sure,
        // but every sure one must be the closest point of the whole surface.
        for (cells, rational) in [(16, false), (40, true), (90, false)] {
            let twin = wavy(9, rational);
            let mut part = Part::default();
            let stray = part.add(wavy(9, rational), cells, cells, |_, _| true);
            let base = part.base(1.5 * stray);
            let mut dice = Dice(40 + cells as u64);
            let queries: Vec<V> = (0..250)
                .map(|_| {
                    let on = twin.point(dice.between(0.0, 1.0), dice.between(0.0, 1.0));
                    let far = if dice.next() < 0.5 { 60.0 } else { 12.0 };
                    [
                        on[0] + dice.between(-10.0, 10.0),
                        on[1] + dice.between(-10.0, 10.0),
                        on[2] + dice.between(-far, far),
                    ]
                })
                .collect();
            let answers = run_on(&base, &queries, f64::INFINITY);
            let mut sure = 0;
            for (answer, &p) in answers.iter().zip(&queries) {
                if answer.status == SURE {
                    sure += 1;
                    let (d, uv) = dull_foot(&twin, p);
                    assert!(
                        (answer.distance - d).abs() < 1e-9,
                        "{cells} cells, {p:?}: {answer:?} vs {d} at {uv:?}"
                    );
                }
            }
            println!(
                "{cells} cells, tolerance {:.3} mm: {sure} of 250 sure",
                1.5 * stray
            );
            assert!(sure >= 100, "{cells} cells: only {sure} sure");
        }
    }

    #[test]
    fn smooth_joint_between_two_faces_is_never_wrong() {
        // The wavy surface as two faces that meet smoothly at u = 0.5 (each face is the
        // whole surface, trimmed to its half). Close to the joint answers may be
        // undecided; a sure one names the right face and the right distance.
        let twin = wavy(9, false);
        let mut part = Part::default();
        let one = part.add(wavy(9, false), 100, 100, |u, _| u < 0.5);
        let two = part.add(wavy(9, false), 100, 100, |u, _| u > 0.5);
        let base = part.base(1.5 * one.max(two));
        let mut dice = Dice(77);
        let queries: Vec<V> = (0..600)
            .map(|_| {
                let on = twin.point(dice.between(0.44, 0.56), dice.between(0.1, 0.9));
                [on[0], on[1], on[2] + dice.between(-6.0, 6.0)]
            })
            .collect();
        let answers = run_on(&base, &queries, f64::INFINITY);
        let mut sure = 0;
        for (answer, &p) in answers.iter().zip(&queries) {
            if answer.status == SURE {
                sure += 1;
                let (d, uv) = dull_foot(&twin, p);
                assert!((answer.distance - d).abs() < 1e-9, "{p:?}: {answer:?}");
                assert_eq!(answer.face, (uv[0] > 0.5) as u32, "{p:?}: {answer:?}");
            }
        }
        println!("smooth joint: {sure} of 600 sure");
        assert!(sure > 300, "{sure}");
    }

    #[test]
    fn over_the_rim_of_a_trimmed_surface_is_undecided() {
        // Only a disc of the wavy surface belongs to the part.
        let twin = wavy(9, false);
        let mut part = Part::default();
        let disc = |u: f64, v: f64| (u - 0.5).hypot(v - 0.5) < 0.3;
        let stray = part.add(wavy(9, false), 120, 120, disc);
        let base = part.base(1.5 * stray);
        let above = |u: f64, v: f64, h: f64| {
            let s = twin.point(u, v);
            [s[0], s[1], s[2] + h]
        };
        let queries = [
            above(0.5, 0.5, 4.0),   // deep inside
            above(0.4, 0.62, -3.0), // inside, below
            above(0.9, 0.5, 4.0),   // over the part of the surface that was cut away
            above(0.5, 0.1, 2.0),   // the same
        ];
        let answers = run_on(&base, &queries, f64::INFINITY);
        let status: Vec<u8> = answers.iter().map(|a| a.status).collect();
        assert_eq!(status, [SURE, SURE, UNDECIDED, UNDECIDED]);
        for (answer, &p) in answers.iter().zip(&queries).take(2) {
            assert!((answer.distance - dull_foot(&twin, p).0).abs() < 1e-9);
        }
        // Along a line across the rim: no answer may be sure once the foot on the whole
        // surface lies outside the disc, and every sure one is right.
        let line: Vec<V> = (0..400)
            .map(|k| above(0.7 + 0.2 * k as f64 / 400.0, 0.5, 3.0))
            .collect();
        let mut sure = 0;
        for (answer, &p) in run_on(&base, &line, f64::INFINITY).iter().zip(&line) {
            let (d, uv) = dull_foot(&twin, p);
            if answer.status == SURE {
                sure += 1;
                assert!(disc(uv[0], uv[1]), "{p:?}: sure, but the foot is at {uv:?}");
                assert!((answer.distance - d).abs() < 1e-9);
            }
        }
        assert!(sure > 100, "{sure}");
    }

    /// A groove: two flat flanks under 45° that meet along the y axis.
    fn groove() -> Part {
        let mut part = Part::default();
        part.add(
            plane([-10.0, -10.0, 10.0], [10.0, 0.0, -10.0], [0.0, 20.0, 0.0]),
            6,
            4,
            |_, _| true,
        );
        part.add(
            plane([0.0, -10.0, 0.0], [10.0, 0.0, 10.0], [0.0, 20.0, 0.0]),
            6,
            4,
            |_, _| true,
        );
        part
    }

    #[test]
    fn groove_takes_the_closer_flank() {
        let base = groove().base(1e-3);
        let queries = [
            [-2.0, 1.0, 3.0],    // clearly the left flank
            [-0.001, -3.0, 1.0], // a hair left of the middle: both flanks are candidates
            [0.001, 2.0, 1.0],   // a hair right
            [0.0, 0.5, 1.0],     // the middle: both the same
            [0.0, 0.0, 0.004],   // in the bottom of the groove
        ];
        let answers = run_on(&base, &queries, f64::INFINITY);
        let half = FRAC_1_SQRT_2;
        for (answer, (face, d)) in
            answers
                .iter()
                .zip([(0, 1.0 * half), (0, 0.999 * half), (1, 0.999 * half)])
        {
            assert_eq!(answer.status, SURE, "{answer:?}");
            assert_eq!(answer.face, face);
            assert!((answer.distance - d).abs() < 1e-12, "{answer:?} vs {d}");
        }
        assert!((answers[1].point[0] + 0.5005).abs() < 1e-12);
        assert_eq!(answers[3].status, UNDECIDED);
        assert_eq!(answers[4].status, UNDECIDED);
    }

    #[test]
    fn outer_edge_is_undecided_but_not_the_face_beside_it() {
        // Top of a block (z = 0, x < 0) and its side wall (x = 0, z < 0).
        let mut part = Part::default();
        part.add(
            plane([-20.0, -10.0, 0.0], [20.0, 0.0, 0.0], [0.0, 20.0, 0.0]),
            5,
            5,
            |_, _| true,
        );
        part.add(
            plane([0.0, -10.0, -20.0], [0.0, 0.0, 20.0], [0.0, 20.0, 0.0]),
            5,
            5,
            |_, _| true,
        );
        let base = part.base(1e-3);
        let queries = [
            [0.5, 0.0, 0.5],    // the edge is the closest point
            [-0.05, 1.0, 0.5],  // over the top, close to the edge: the wall is a candidate too
            [0.5, -2.0, -0.05], // beside the wall, close to the edge
            [-0.002, 1.0, 0.5], // over the top, but within the margin of the edge
        ];
        let answers = run_on(&base, &queries, f64::INFINITY);
        assert_eq!(answers[0].status, UNDECIDED);
        assert!((answers[0].distance - 0.5 * 2.0_f64.sqrt()).abs() < 1e-12);
        assert_eq!((answers[1].status, answers[1].face), (SURE, 0));
        assert!((answers[1].distance - 0.5).abs() < 1e-12);
        assert_eq!((answers[2].status, answers[2].face), (SURE, 1));
        assert!((answers[2].distance - 0.5).abs() < 1e-12);
        assert_eq!(answers[3].status, UNDECIDED);
    }

    /// A straight edge from `a` to `b` as a curve.
    pub(crate) fn line(a: V, b: V) -> Curve {
        Curve::new(1, vec![0.0, 0.0, 1.0, 1.0], &[a, b], &[1.0; 2], [0.0, 1.0]).unwrap()
    }

    #[test]
    fn outer_edge_with_its_curve_is_answered() {
        // The block of the test above, now with the curve of the edge between top and wall
        // and the two edges of the top that run away from it.
        let mut part = Part::default();
        part.add(
            plane([-20.0, -10.0, 0.0], [20.0, 0.0, 0.0], [0.0, 20.0, 0.0]),
            5,
            5,
            |_, _| true,
        );
        part.add(
            plane([0.0, -10.0, -20.0], [0.0, 0.0, 20.0], [0.0, 20.0, 0.0]),
            5,
            5,
            |_, _| true,
        );
        part.curves.push(line([0.0, -10.0, 0.0], [0.0, 10.0, 0.0]));
        part.curves.push(line([-20.0, 10.0, 0.0], [0.0, 10.0, 0.0]));
        part.curves.push(line([0.0, 10.0, -20.0], [0.0, 10.0, 0.0]));
        let base = part.base(1e-3);
        assert!(base.bare > 0 && base.bare < base.borders);
        let queries = [
            [0.5, 0.0, 0.5],      // the edge is the closest point
            [-0.002, 1.0, 0.5],   // over the top, within the margin of the edge
            [0.5, -2.0, -0.0005], // beside the wall, within the margin
            [1e-12, 3.0, 0.5],    // over the edge itself
            [0.3, 10.4, 0.2],     // the corner of the block is the closest point
            [-5.0, 10.3, 0.4],    // the edge at y = 10 of the top
            [-19.9995, 0.0, 0.5], // over the top close to an edge without a curve
            [-20.5, 0.0, 0.5],    // that edge is the closest
        ];
        let answers = run_on(&base, &queries, f64::INFINITY);
        let near = |a: f64, b: f64| (a - b).abs() < 1e-12;
        assert_eq!(answers[0].status, SURE_EDGE, "{:?}", answers[0]);
        assert!(near(answers[0].distance, 0.5 * 2.0_f64.sqrt()));
        assert!(distance(answers[0].point, [0.0, 0.0, 0.0]) < 1e-12);
        assert_eq!(
            (answers[1].status, answers[1].face),
            (SURE, 0),
            "{:?}",
            answers[1]
        );
        assert!(near(answers[1].distance, 0.5));
        assert_eq!(
            (answers[2].status, answers[2].face),
            (SURE, 1),
            "{:?}",
            answers[2]
        );
        assert!(near(answers[2].distance, 0.5));
        assert!(answers[3].status == SURE || answers[3].status == SURE_EDGE);
        assert!(near(answers[3].distance, 0.5), "{:?}", answers[3]);
        assert_eq!(answers[4].status, SURE_EDGE, "{:?}", answers[4]);
        assert!(near(answers[4].distance, (0.09_f64 + 0.16 + 0.04).sqrt()));
        assert!(distance(answers[4].point, [0.0, 10.0, 0.0]) < 1e-12);
        assert_eq!(answers[5].status, SURE_EDGE, "{:?}", answers[5]);
        assert!(near(answers[5].distance, 0.5));
        assert_eq!(answers[6].status, UNDECIDED, "{:?}", answers[6]);
        assert_eq!(answers[7].status, UNDECIDED, "{:?}", answers[7]);
    }

    #[test]
    fn across_an_outer_edge_every_answer_is_right() {
        // Points on a circle around the edge of the block: the distance is known in every
        // direction, and with the curve none may stay undecided away from the ends.
        let mut part = Part::default();
        part.add(
            plane([-20.0, -10.0, 0.0], [20.0, 0.0, 0.0], [0.0, 20.0, 0.0]),
            40,
            7,
            |_, _| true,
        );
        part.add(
            plane([0.0, -10.0, -20.0], [0.0, 0.0, 20.0], [0.0, 20.0, 0.0]),
            40,
            7,
            |_, _| true,
        );
        part.curves.push(line([0.0, -10.0, 0.0], [0.0, 10.0, 0.0]));
        let base = part.base(0.02);
        let mut dice = Dice(5);
        let mut sure = 0;
        for k in 0..2000 {
            // From straight above the top round the edge to straight beside the wall,
            // and on into the block (where both faces are equally far on the bisector).
            let angle = -0.4 + 2.4 * k as f64 / 2000.0;
            let r = dice.between(0.05, 3.0);
            let p = [r * angle.sin(), dice.between(-8.0, 8.0), r * angle.cos()];
            let truth = if p[0] <= 0.0 && p[2] >= 0.0 {
                p[2]
            } else if p[0] >= 0.0 && p[2] <= 0.0 {
                p[0]
            } else if p[0] > 0.0 {
                p[0].hypot(p[2])
            } else {
                (-p[0]).min(-p[2])
            };
            let answer = run_on(&base, &[p], f64::INFINITY)[0];
            if answer.status == SURE || answer.status == SURE_EDGE {
                sure += 1;
                assert!(
                    (answer.distance - truth).abs() < 1e-11,
                    "{p:?}: {answer:?} vs {truth}"
                );
                assert!((distance(answer.point, p) - truth).abs() < 1e-11);
            } else {
                assert!(
                    p[0] < 0.0 && p[2] < 0.0,
                    "undecided outside the block: {p:?}"
                );
            }
        }
        assert!(sure > 1700, "{sure}");
    }

    #[test]
    fn smooth_joint_with_its_curve_leaves_nothing_undecided() {
        // A quarter cylinder that runs into a flat face tangentially, the joint as a curve.
        let (r, h) = (10.0, 20.0);
        let round = cylinder(r, h);
        let start = round.point(round.domain()[0], round.domain()[2]);
        let end = round.point(round.domain()[1], round.domain()[2]);
        // The flat face continues the quarter beyond its start, against the sense of u.
        let after = round.point(round.domain()[0] + 1e-6, round.domain()[2]);
        let sense = [0, 1, 2].map(|k| (after[k] - start[k]) / distance(after, start));
        let mut part = Part::default();
        part.add(cylinder(r, h), 64, 4, |_, _| true);
        part.add(
            plane(
                [0, 1, 2].map(|k| start[k] - 15.0 * sense[k]),
                sense.map(|c| 15.0 * c),
                [0.0, 0.0, h],
            ),
            8,
            4,
            |_, _| true,
        );
        part.curves
            .push(line(start, [start[0], start[1], start[2] + h]));
        let base = part.base(0.02);
        let outward = [0, 1, 2].map(|k| start[k] / r * [1.0, 1.0, 0.0][k]);
        let mut dice = Dice(11);
        let mut on_edge = 0;
        for _ in 0..3000 {
            let (along, out) = (dice.between(-0.3, 0.3), dice.between(0.01, 4.0));
            let z = dice.between(2.0, h - 2.0);
            let p = [0, 1, 2]
                .map(|k| start[k] + along * sense[k] + out * outward[k] + [0.0, 0.0, z][k]);
            let truth = if along <= 0.0 {
                out
            } else {
                p[0].hypot(p[1]) - r
            };
            let answer = run_on(&base, &[p], f64::INFINITY)[0];
            assert!(
                answer.status == SURE || answer.status == SURE_EDGE,
                "{p:?}: {answer:?}"
            );
            on_edge += (answer.status == SURE_EDGE) as usize;
            assert!(
                (answer.distance - truth).abs() < 1e-10,
                "{p:?}: {answer:?} vs {truth}"
            );
        }
        let _ = end;
        println!("smooth joint with curve: {on_edge} of 3000 on the edge");
    }

    #[test]
    fn triangles_without_a_surface_make_their_surroundings_undecided() {
        let mut part = Part::default();
        part.add(
            plane([0.0; 3], [40.0, 0.0, 0.0], [0.0, 30.0, 0.0]),
            4,
            4,
            |_, _| true,
        );
        // A wall at x = 40 that comes without a surface.
        let first = part.points.len() as u32;
        part.points.extend([
            [40.0, 0.0, 0.0],
            [40.0, 30.0, 0.0],
            [40.0, 30.0, 20.0],
            [40.0, 0.0, 20.0],
        ]);
        part.triangles
            .extend([[first, first + 1, first + 2], [first, first + 2, first + 3]]);
        part.faces.extend([u32::MAX, 7]);
        let base = part.base(1e-3);
        assert_eq!((base.with_surface, base.unknown), (32, 0));
        let answers = run_on(
            &base,
            &[[10.0, 10.0, 3.0], [39.0, 10.0, 3.0], [38.0, 20.0, 2.0005]],
            f64::INFINITY,
        );
        assert_eq!(answers[0].status, SURE);
        assert_eq!(answers[1].status, UNDECIDED); // the wall is closer
        assert_eq!(answers[2].status, UNDECIDED); // the wall is as close as the floor
        assert!((answers[1].distance - 1.0).abs() < 1e-12);
    }

    #[test]
    fn centre_of_curvature_is_undecided() {
        let mut part = Part::default();
        let stray = part.add(cylinder(20.0, 30.0), 48, 4, |_, _| true);
        let base = part.base(1.5 * stray);
        let answers = run_on(
            &base,
            &[[0.0, 0.0, 15.0], [1e-7, 1e-7, 15.0]],
            f64::INFINITY,
        );
        assert_eq!(answers[0].status, UNDECIDED);
        assert_eq!(answers[1].status, UNDECIDED);
    }

    #[test]
    fn broken_jobs_are_refused() {
        let small = || {
            let mut part = Part::default();
            part.add(
                plane([0.0; 3], [4.0, 0.0, 0.0], [0.0, 3.0, 0.0]),
                2,
                2,
                |_, _| true,
            );
            part
        };
        let job = |change: &dyn Fn(&mut FootJob)| {
            let part = small();
            let mut job = FootJob {
                surfaces: part.surfaces,
                points: part.points,
                triangles: part.triangles,
                faces: part.faces,
                tolerance: 1e-3,
                curves: Vec::new(),
            };
            change(&mut job);
            base(job).is_err()
        };
        assert!(!job(&|_| {}));
        assert!(job(&|j| j.tolerance = 0.0));
        assert!(job(&|j| j.tolerance = f64::NAN));
        assert!(job(&|j| j.tolerance = f64::INFINITY));
        assert!(job(&|j| j.faces.truncate(3)));
        assert!(job(&|j| j.triangles[2][1] = 99));
        assert!(job(&|j| j.points[4][2] = f64::NAN));
        assert!(check_reach(-1.0).is_err() && check_reach(f64::NAN).is_err());
        assert!(check_reach(0.0).is_ok() && check_reach(f64::INFINITY).is_ok());
        // An empty part and points that are not numbers: answers, no crash.
        let empty = base(FootJob {
            surfaces: Vec::new(),
            points: Vec::new(),
            triangles: Vec::new(),
            faces: Vec::new(),
            tolerance: 0.01,
            curves: Vec::new(),
        })
        .unwrap();
        assert_eq!(run_on(&empty, &[[0.0; 3]], 5.0)[0].status, TOO_FAR);
        let answers = run_on(
            &small().base(1e-3),
            &[[f64::NAN, 0.0, 1.0], [1.0, f64::INFINITY, 1.0]],
            5.0,
        );
        assert!(answers.iter().all(|a| a.status == UNDECIDED));
    }

    #[test]
    fn mesh_with_needles_is_no_problem() {
        // A plane whose mesh also has triangles without area.
        let mut part = Part::default();
        part.add(
            plane([0.0; 3], [10.0, 0.0, 0.0], [0.0, 10.0, 0.0]),
            3,
            3,
            |_, _| true,
        );
        let n = part.points.len() as u32;
        part.points.push([5.0, 5.0, 0.0]);
        part.triangles.push([n, n, 0]);
        part.faces.push(0);
        part.triangles.push([n, n, n]);
        part.faces.push(0);
        let base = part.base(1e-3);
        let answers = run_on(&base, &[[2.0, 7.0, 1.0], [5.0, 5.0, 1.0]], f64::INFINITY);
        assert_eq!(answers[0].status, SURE);
        assert!((answers[0].distance - 1.0).abs() < 1e-12);
        // Next to the needle anything goes but a wrong distance.
        if answers[1].status == SURE {
            assert!((answers[1].distance - 1.0).abs() < 1e-12);
        }
    }

    /// Times a part of a million triangles:
    /// `cargo test --release --lib million -- --ignored --nocapture`.
    #[test]
    #[ignore]
    fn million_triangles_timed() {
        let twin = wavy(12, false);
        let mut part = Part::default();
        let stray = part.add(wavy(12, false), 708, 708, |_, _| true);
        let triangles = part.triangles.len();
        let started = std::time::Instant::now();
        let base = part.base(1.5 * stray);
        let prepared = started.elapsed();
        let mut dice = Dice(9);
        let queries: Vec<V> = (0..100_000)
            .map(|_| {
                let on = twin.point(dice.between(0.02, 0.98), dice.between(0.02, 0.98));
                [
                    on[0] + dice.between(-1.0, 1.0),
                    on[1] + dice.between(-1.0, 1.0),
                    on[2] + dice.between(-8.0, 8.0),
                ]
            })
            .collect();
        let started = std::time::Instant::now();
        let answers = run_on(&base, &queries, 6.0);
        let asked = started.elapsed();
        let count = |status: u8| answers.iter().filter(|a| a.status == status).count();
        println!(
            "{triangles} triangles, tolerance {:.2e} mm, {} threads: prepared in {prepared:.2?} \
             ({} unknown), 100 000 points in {asked:.2?}: {} sure, {} undecided, {} too far",
            1.5 * stray,
            rayon::current_num_threads(),
            base.unknown,
            count(SURE),
            count(UNDECIDED),
            count(TOO_FAR),
        );
        // A sample of the sure ones against the dull search.
        let mut worst = 0.0_f64;
        for (answer, &p) in answers
            .iter()
            .zip(&queries)
            .filter(|(a, _)| a.status == SURE)
            .step_by(997)
        {
            worst = worst.max((answer.distance - dull_foot(&twin, p).0).abs());
        }
        println!("largest difference to the dull search in the sample: {worst:e} mm");
        assert!(worst < 1e-9);
    }
}
