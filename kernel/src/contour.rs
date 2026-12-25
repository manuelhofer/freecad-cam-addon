//! Contour lines of a grid field (marching squares) – the outlines the addon's clearing
//! (`raeumen_bahn._hoehenlinien`) follows: where may the tool centre go on this level, where
//! does the material end.
//!
//! The field is given at the nodes of a regular grid (`xs` × `ys`). Each grid cell whose
//! four corners are not all above or all below `level` contributes one or two segments;
//! their end points lie on the cell edges, linearly interpolated (half way when the two
//! corner values are equal within 1e-9). The two saddle cases (5 and 10) are resolved by the
//! mean of the corners. Cells with a corner in `blocked` contribute nothing – a line ends
//! in front of them.
//!
//! Segments that share an edge are chained into polylines; a polyline is closed when it
//! comes back to the edge it started from (then its repeated last point is dropped).
//!
//! **Same result as the addon, point for point and in the same order:** the cells are taken
//! row by row (x outer, y inner), segments in the order of the case table, chaining starts
//! at the first unused segment and takes, at every edge, the first unused segment that
//! touches it – forwards first, then backwards from the start. Infinite values count as
//! ±1e9, NaN as −1e9. The tests in `tests/test_kern.py` compare it with the Python path.
//!
//! Nearly every cell has four equal corners. So the comparison with the level is made once
//! per node, two rows of answers are kept, and eight equal cells are passed over in one step.

pub struct ContourJob {
    pub xs: Vec<f64>,
    pub ys: Vec<f64>,
    /// Field values, `field[ix * ny + iy]`.
    pub field: Vec<f64>,
    pub level: f64,
    /// Optional, `blocked[ix * ny + iy]`.
    pub blocked: Option<Vec<bool>>,
}

/// One polyline: points (x, y) and whether it is closed.
pub struct Line {
    pub points: Vec<[f64; 2]>,
    pub closed: bool,
}

const TINY: f64 = 1e-9;

/// The segments of each case: pairs of cell edges (0 bottom, 1 right, 2 top, 3 left).
fn case_pairs(case: u8, centre_above: bool) -> &'static [(usize, usize)] {
    match case {
        1 => &[(3, 0)],
        2 => &[(0, 1)],
        3 => &[(3, 1)],
        4 => &[(1, 2)],
        5 => {
            if centre_above {
                &[(3, 2), (0, 1)]
            } else {
                &[(3, 0), (1, 2)]
            }
        }
        6 => &[(0, 2)],
        7 => &[(3, 2)],
        8 => &[(2, 3)],
        9 => &[(0, 2)],
        10 => {
            if centre_above {
                &[(0, 1), (2, 3)]
            } else {
                &[(0, 3), (1, 2)]
            }
        }
        11 => &[(1, 2)],
        12 => &[(1, 3)],
        13 => &[(0, 1)],
        14 => &[(3, 0)],
        _ => &[],
    }
}

/// An edge of the grid: (0 horizontal / 1 vertical, i, j) – shared by neighbouring cells.
type Edge = (u8, usize, usize);

struct Segment {
    a: Edge,
    b: Edge,
    pa: [f64; 2],
    pb: [f64; 2],
}

pub fn run(job: &ContourJob) -> Vec<Line> {
    let nx = job.xs.len();
    let ny = job.ys.len();
    if nx < 2 || ny < 2 {
        return Vec::new();
    }
    let level = job.level;
    let f = |i: usize, j: usize| {
        let v = job.field[i * ny + j];
        if v.is_finite() {
            v
        } else if v > 0.0 {
            1e9
        } else {
            -1e9
        }
    };
    let share = |a: f64, b: f64| {
        let d = b - a;
        if d.abs() > TINY {
            ((level - a) / d).clamp(0.0, 1.0)
        } else {
            0.5
        }
    };
    let sx = job.xs[1] - job.xs[0];
    let sy = job.ys[1] - job.ys[0];
    let mut segments = Vec::new();
    // Per node of a row: 1 where the value is above the level (as `f(i, j) > level`).
    let (far_up, far_down) = ((1e9 > level) as u8, (-1e9 > level) as u8);
    let mark = |i: usize, row: &mut Vec<u8>| {
        row.clear();
        row.extend(job.field[i * ny..(i + 1) * ny].iter().map(|&v| {
            let far = if v > 0.0 { far_up } else { far_down };
            if v.is_finite() {
                (v > level) as u8
            } else {
                far
            }
        }));
    };
    let (mut here, mut next) = (Vec::with_capacity(ny), Vec::with_capacity(ny));
    mark(0, &mut next);
    for i in 0..nx - 1 {
        std::mem::swap(&mut here, &mut next);
        mark(i + 1, &mut next);
        let mut j = 0;
        while j < ny - 1 {
            let equal = equal_cells(&here, &next, j);
            if equal > 0 {
                j += equal;
                continue;
            }
            let (f00, f10, f11, f01) = (f(i, j), f(i + 1, j), f(i + 1, j + 1), f(i, j + 1));
            let case = (f00 > level) as u8
                | ((f10 > level) as u8) << 1
                | ((f11 > level) as u8) << 2
                | ((f01 > level) as u8) << 3;
            let k = i * ny + j;
            j += 1;
            if let Some(b) = &job.blocked {
                if b[k] || b[k + ny] || b[k + ny + 1] || b[k + 1] {
                    continue;
                }
            }
            let j = k % ny;
            let x = [
                job.xs[i] + sx * share(f00, f10),
                job.xs[i + 1],
                job.xs[i] + sx * share(f01, f11),
                job.xs[i],
            ];
            let y = [
                job.ys[j],
                job.ys[j] + sy * share(f10, f11),
                job.ys[j + 1],
                job.ys[j] + sy * share(f00, f01),
            ];
            let edge: [Edge; 4] = [(0, i, j), (1, i + 1, j), (0, i, j + 1), (1, i, j)];
            let centre_above = (f00 + f10 + f11 + f01) / 4.0 > level;
            for &(a, b) in case_pairs(case, centre_above) {
                segments.push(Segment {
                    a: edge[a],
                    b: edge[b],
                    pa: [x[a], y[a]],
                    pb: [x[b], y[b]],
                });
            }
        }
    }
    chain(&segments)
}

/// How many cells from cell `j` on certainly have four equal corners: 8, 1 or 0. `here` and
/// `next` are the marks (0 or 1) of the two rows of nodes.
#[inline]
fn equal_cells(here: &[u8], next: &[u8], j: usize) -> usize {
    if let (Some(a), Some(b)) = (here.get(j..j + 9), next.get(j..j + 9)) {
        let all = [a[0]; 8];
        if a[..8] == all && a[1..] == all && b[..8] == all && b[1..] == all {
            return 8;
        }
    }
    let first = here[j];
    (first == here[j + 1] && first == next[j] && first == next[j + 1]) as usize
}

const NONE: u32 = u32::MAX;

/// The segments at every grid edge, in the order they were found. An edge belongs to two
/// cells and no cell uses it twice, so there are at most two. Open addressing in one block of
/// memory: a hash map with a list per edge spent most of its time allocating.
struct EdgeTable {
    /// Key (0: empty) and segments (`NONE`: no more).
    slots: Vec<(u64, [u32; 2])>,
    mask: usize,
}

impl EdgeTable {
    /// Which slot holds this edge, or the empty one where it belongs.
    fn slot(&self, (kind, i, j): Edge) -> (usize, u64) {
        // Never 0. Rows and columns stay below 2^31: more nodes do not fit into memory.
        let key = 1 + (kind as u64 | (i as u64) << 1 | (j as u64) << 32);
        let mut at = (key.wrapping_mul(0x9E37_79B9_7F4A_7C15) >> 32) as usize & self.mask;
        while self.slots[at].0 != 0 && self.slots[at].0 != key {
            at = (at + 1) & self.mask;
        }
        (at, key)
    }

    fn of(segments: &[Segment]) -> EdgeTable {
        // At most two edges per segment, so a third of the slots stays empty.
        let size = (segments.len() * 3).next_power_of_two().max(16);
        let mut table = EdgeTable {
            slots: vec![(0, [NONE; 2]); size],
            mask: size - 1,
        };
        for (n, s) in segments.iter().enumerate() {
            for edge in [s.a, s.b] {
                let (at, key) = table.slot(edge);
                let (kept, pair) = &mut table.slots[at];
                *kept = key;
                let free = (pair[0] != NONE) as usize;
                debug_assert!(pair[free] == NONE, "a third segment at one edge");
                pair[free] = n as u32;
            }
        }
        table
    }

    fn get(&self, edge: Edge) -> [u32; 2] {
        self.slots[self.slot(edge).0].1
    }
}

/// Chains segments into polylines (the addon's `_verketten`).
fn chain(segments: &[Segment]) -> Vec<Line> {
    let at_edge = EdgeTable::of(segments);
    let mut used = vec![false; segments.len()];
    let mut lines = Vec::new();
    for start in 0..segments.len() {
        if used[start] {
            continue;
        }
        used[start] = true;
        let s = &segments[start];
        let mut forward = vec![s.pa, s.pb];
        let mut backward: Vec<[f64; 2]> = Vec::new(); // points put in front, in reverse
        let mut closed = false;
        for direction in [1, -1] {
            let mut edge = if direction == 1 { s.b } else { s.a };
            let goal = if direction == 1 { s.a } else { s.b };
            loop {
                let next = at_edge
                    .get(edge)
                    .into_iter()
                    .find(|&n| n != NONE && !used[n as usize]);
                let Some(n) = next.map(|n| n as usize) else {
                    break;
                };
                used[n] = true;
                let t = &segments[n];
                let point;
                if t.a == edge {
                    point = t.pb;
                    edge = t.b;
                } else {
                    point = t.pa;
                    edge = t.a;
                }
                if direction == 1 {
                    forward.push(point);
                } else {
                    backward.push(point);
                }
                if edge == goal {
                    closed = true;
                    break;
                }
            }
            if closed {
                break;
            }
        }
        backward.reverse();
        backward.extend(forward);
        let mut points = backward;
        if closed && points.len() > 1 {
            let (p, q) = (points[0], points[points.len() - 1]);
            if (p[0] - q[0]).hypot(p[1] - q[1]) <= TINY {
                points.pop();
            }
        }
        lines.push(Line { points, closed });
    }
    lines
}

#[cfg(test)]
mod tests {
    use super::*;

    fn bump(n: usize) -> ContourJob {
        let xs: Vec<f64> = (0..n).map(|i| i as f64).collect();
        let c = (n - 1) as f64 / 2.0;
        let field = (0..n * n)
            .map(|k| {
                let (i, j) = ((k / n) as f64 - c, (k % n) as f64 - c);
                5.0 - (i * i + j * j).sqrt()
            })
            .collect();
        ContourJob {
            ys: xs.clone(),
            xs,
            field,
            level: 2.0,
            blocked: None,
        }
    }

    #[test]
    fn a_bump_gives_one_closed_ring() {
        let lines = run(&bump(11));
        assert_eq!(lines.len(), 1);
        assert!(lines[0].closed);
        for p in &lines[0].points {
            let r = (p[0] - 5.0).hypot(p[1] - 5.0);
            assert!((r - 3.0).abs() < 0.2, "{r}");
        }
    }

    /// Eight equal cells are passed over in one step: a single high or low node must not be
    /// lost, wherever it lies in its row – including beside the edges and in short rows.
    #[test]
    fn a_single_node_is_found_everywhere() {
        for ny in [2usize, 3, 8, 9, 10, 17, 26] {
            for at in 0..ny {
                for other in [1.0, f64::INFINITY, -1.0, f64::NAN] {
                    let level = if other > 0.0 { 0.5 } else { -0.5 };
                    let mut field = vec![0.0; 3 * ny];
                    field[ny + at] = other;
                    let lines = run(&ContourJob {
                        xs: vec![0.0, 1.0, 2.0],
                        ys: (0..ny).map(|j| j as f64).collect(),
                        field,
                        level,
                        blocked: None,
                    });
                    let inner = at > 0 && at < ny - 1;
                    assert_eq!(lines.len(), 1, "{ny} nodes, {other} at {at}");
                    assert_eq!(lines[0].closed, inner);
                    assert_eq!(lines[0].points.len(), if inner { 4 } else { 3 });
                }
            }
        }
    }

    #[test]
    fn a_blocked_corner_opens_the_ring() {
        let mut job = bump(11);
        let mut blocked = vec![false; 121];
        blocked[5 * 11 + 8] = true; // on the ring, right of the centre
        job.blocked = Some(blocked);
        let lines = run(&job);
        assert_eq!(lines.len(), 1);
        assert!(!lines[0].closed);
    }
}
