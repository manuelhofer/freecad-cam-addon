//! Coverage of surface cells by the sweep of a ball – does a finishing path leave any
//! cell of the surface uncut within tolerance?
//!
//! The path is a chain of capsules (segments `from` → `to` of ball centres). A cell is a
//! triangle of the surface, lifted by `lift` (the allowed height of the scallop). It
//! counts as covered when **one** capsule holds all three lifted corners: capsules are
//! convex, so then every point of the cell lies inside. That is conservative – a cell that
//! several capsules cover together may fail – and it never trusts a sample in the middle.
//!
//! When no single capsule holds the cell, but each corner lies in some capsule, the cell is
//! split into four (corner midpoints) and the parts are checked again, down to
//! `max_depth` splits. A cell fails when a part has a corner outside every capsule, or is
//! still open at the deepest level.
//!
//! **Candidates.** Which capsules a cell is checked against comes from a grid of square
//! cells of size `cell` in XY: each capsule is listed in every grid cell its XY bounding
//! box, grown by `reach`, touches; a (part) cell takes the list of the grid cell its
//! centroid lies in. This is exactly the addon's `simultan_abtrag.deckung_stueck` (also
//! its candidate grid), so both give the same count; only the order of the checks
//! differs, and the answer does not depend on it.
//!
//! Parallel: cells are independent; each thread checks its share of the original cells
//! (all splits of one cell stay on its thread) and only reads the capsules and the grid.

use rayon::prelude::*;
use std::collections::HashMap;

pub struct CoverageJob {
    pub threads: u32,
    /// Cells as triangles (three corners x, y, z each), unlifted.
    pub cells: Vec<[[f64; 3]; 3]>,
    /// Capsules as (from x, y, z, to x, y, z) – the ball centres.
    pub segments: Vec<[f64; 6]>,
    /// Size of the candidate grid in XY.
    pub cell: f64,
    /// How far a capsule reaches in XY for the candidate grid (the ball radius).
    pub reach: f64,
    /// Radius a corner must lie within (the ball radius less the reserves).
    pub covered: f64,
    /// The corners are lifted by this in z before the check.
    pub lift: f64,
    /// How often a cell may be split into four.
    pub max_depth: u32,
}

struct Capsule {
    from: [f64; 3],
    along: [f64; 3],
    /// |along|², at least 1e-20.
    square: f64,
}

impl Capsule {
    /// Squared distance of `p` to the segment – term by term as numpy computes it in the
    /// addon, so both agree to the last bit.
    #[inline]
    fn distance2(&self, p: [f64; 3]) -> f64 {
        let d = [
            p[0] - self.from[0],
            p[1] - self.from[1],
            p[2] - self.from[2],
        ];
        let dot = d[0] * self.along[0] + d[1] * self.along[1] + d[2] * self.along[2];
        let t = (dot / self.square).clamp(0.0, 1.0);
        let e = [
            d[0] - t * self.along[0],
            d[1] - t * self.along[1],
            d[2] - t * self.along[2],
        ];
        e[0] * e[0] + e[1] * e[1] + e[2] * e[2]
    }
}

struct Search<'a> {
    capsules: &'a [Capsule],
    grid: &'a HashMap<(i64, i64), Vec<u32>>,
    cell: f64,
    limit: f64,
    lift: f64,
    max_depth: u32,
}

impl Search<'_> {
    /// Does (part) cell `t` fail – at split level `depth`?
    fn fails(&self, t: &[[f64; 3]; 3], depth: u32) -> bool {
        let cx = (t[0][0] + t[1][0] + t[2][0]) / 3.0;
        let cy = (t[0][1] + t[1][1] + t[2][1]) / 3.0;
        let key = (
            (cx / self.cell).floor() as i64,
            (cy / self.cell).floor() as i64,
        );
        let Some(list) = self.grid.get(&key) else {
            return true; // no capsule near: uncut
        };
        let corners = t.map(|p| [p[0], p[1], p[2] + self.lift]);
        let mut corner_in = [false; 3];
        for &k in list {
            let c = &self.capsules[k as usize];
            let d = corners.map(|p| c.distance2(p) <= self.limit);
            if d[0] && d[1] && d[2] {
                return false; // one capsule holds the whole cell
            }
            for i in 0..3 {
                corner_in[i] |= d[i];
            }
        }
        if !(corner_in[0] && corner_in[1] && corner_in[2]) || depth >= self.max_depth {
            return true;
        }
        let [a, b, c] = *t;
        let mid = |p: [f64; 3], q: [f64; 3]| {
            [
                (p[0] + q[0]) / 2.0,
                (p[1] + q[1]) / 2.0,
                (p[2] + q[2]) / 2.0,
            ]
        };
        let (ab, bc, ca) = (mid(a, b), mid(b, c), mid(c, a));
        [[a, ab, ca], [ab, b, bc], [ca, bc, c], [ab, bc, ca]]
            .iter()
            .any(|part| self.fails(part, depth + 1))
    }
}

/// The candidate grid: every capsule in each grid cell its XY box, grown by `reach`, touches.
fn grid(segments: &[[f64; 6]], cell: f64, reach: f64) -> HashMap<(i64, i64), Vec<u32>> {
    let mut grid: HashMap<(i64, i64), Vec<u32>> = HashMap::new();
    for (k, s) in segments.iter().enumerate() {
        let lo = |i: usize| ((s[i].min(s[i + 3]) - reach) / cell).floor() as i64;
        let hi = |i: usize| ((s[i].max(s[i + 3]) + reach) / cell).floor() as i64;
        for ix in lo(0)..=hi(0) {
            for iy in lo(1)..=hi(1) {
                grid.entry((ix, iy)).or_default().push(k as u32);
            }
        }
    }
    grid
}

/// Per cell 1.0 when it fails (not covered), else 0.0.
pub fn run(job: &CoverageJob) -> Vec<f64> {
    let capsules: Vec<Capsule> = job
        .segments
        .iter()
        .map(|s| {
            let along = [s[3] - s[0], s[4] - s[1], s[5] - s[2]];
            let square =
                (along[0] * along[0] + along[1] * along[1] + along[2] * along[2]).max(1e-20);
            Capsule {
                from: [s[0], s[1], s[2]],
                along,
                square,
            }
        })
        .collect();
    let grid = grid(&job.segments, job.cell, job.reach);
    let covered = job.covered.max(0.0);
    let search = Search {
        capsules: &capsules,
        grid: &grid,
        cell: job.cell,
        limit: covered * covered,
        lift: job.lift,
        max_depth: job.max_depth,
    };
    job.cells
        .par_iter()
        .map(|t| if search.fails(t, 0) { 1.0 } else { 0.0 })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    fn job(cells: Vec<[[f64; 3]; 3]>, segments: Vec<[f64; 6]>) -> CoverageJob {
        CoverageJob {
            threads: 0,
            cells,
            segments,
            cell: 0.5,
            reach: 2.0,
            covered: 1.998,
            lift: 0.0,
            max_depth: 6,
        }
    }

    #[test]
    fn small_cell_under_the_path_is_covered() {
        let t = [[0.0, 0.0, 0.0], [0.2, 0.0, 0.0], [0.0, 0.2, 0.0]];
        let r = run(&job(vec![t], vec![[-5.0, 0.0, 1.0, 5.0, 0.0, 1.0]]));
        assert_eq!(r, vec![0.0]);
    }

    #[test]
    fn cell_far_from_the_path_fails() {
        let t = [[0.0, 10.0, 0.0], [0.2, 10.0, 0.0], [0.0, 10.2, 0.0]];
        let r = run(&job(vec![t], vec![[-5.0, 0.0, 1.0, 5.0, 0.0, 1.0]]));
        assert_eq!(r, vec![1.0]);
    }

    #[test]
    fn cell_between_two_paths_is_split() {
        // Two parallel rows 1 mm apart; a cell spanning both is held by neither alone.
        let t = [[0.0, -0.9, 0.0], [0.5, 1.9, 0.0], [-0.5, 1.9, 0.0]];
        let rows = vec![
            [-5.0, 0.0, 1.0, 5.0, 0.0, 1.0],
            [-5.0, 1.0, 1.0, 5.0, 1.0, 1.0],
        ];
        let r = run(&job(vec![t], rows));
        assert_eq!(r, vec![0.0]);
    }
}
