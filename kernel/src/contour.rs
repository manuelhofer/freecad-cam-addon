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

use std::collections::HashMap;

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
    for i in 0..nx - 1 {
        for j in 0..ny - 1 {
            let (f00, f10, f11, f01) = (f(i, j), f(i + 1, j), f(i + 1, j + 1), f(i, j + 1));
            let case = (f00 > level) as u8
                | ((f10 > level) as u8) << 1
                | ((f11 > level) as u8) << 2
                | ((f01 > level) as u8) << 3;
            if case == 0 || case == 15 {
                continue;
            }
            if let Some(b) = &job.blocked {
                if b[i * ny + j]
                    || b[(i + 1) * ny + j]
                    || b[(i + 1) * ny + j + 1]
                    || b[i * ny + j + 1]
                {
                    continue;
                }
            }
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

/// Chains segments into polylines (the addon's `_verketten`).
fn chain(segments: &[Segment]) -> Vec<Line> {
    let mut at_edge: HashMap<Edge, Vec<usize>> = HashMap::new();
    for (n, s) in segments.iter().enumerate() {
        at_edge.entry(s.a).or_default().push(n);
        at_edge.entry(s.b).or_default().push(n);
    }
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
                    .get(&edge)
                    .and_then(|list| list.iter().copied().find(|&n| !used[n]));
                let Some(n) = next else { break };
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
