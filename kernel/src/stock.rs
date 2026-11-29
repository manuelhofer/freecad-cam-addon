//! Stock as a height field: how high does material still stand above each cell of a
//! regular grid, seen from above? A tool that comes from above never leaves an overhang,
//! so for 3-axis work (and for each fixed tool direction of 3+2 work) this is exact up
//! to the grid.
//!
//! Cutting: the tool tip moves along straight moves. Each move is walked in sub-steps;
//! at every sub-step the tool face is pressed into the field:
//!
//! ```text
//! height[cell] = min(height[cell], z_tip + profile.height(distance of cell from axis))
//! ```
//!
//! The minimum does not depend on the order, so the grid is cut in bands of rows, one
//! band per thread, and every band only looks at the tool positions that reach it. No
//! locks, no copies of the field.
//!
//! This mirrors `Quader.fahre_stuecke` in the addon's `restmaterial.py` (same sub-steps,
//! same cells), so that both give the same field.

use crate::profile::Profile;
use rayon::prelude::*;

/// A cell at this distance beyond the radius (mm², as squared slack) still counts for a
/// flat tool – the same seam the addon uses.
const FLAT_SLACK: f64 = 1e-9;

pub struct HeightField {
    /// Cell centres along x and along y (regular, `step` apart).
    pub x: Vec<f64>,
    pub y: Vec<f64>,
    pub step: f64,
    /// Heights, `heights[i * y.len() + j]` for cell (x[i], y[j]). `-inf`: no stock there.
    pub heights: Vec<f64>,
}

/// One straight move of the tool tip.
#[derive(Clone, Copy)]
pub struct Move {
    pub from: [f64; 3],
    pub to: [f64; 3],
}

struct Stamp {
    x: f64,
    y: f64,
    z: f64,
    /// Index of the grid row nearest to x.
    i: i64,
    j: i64,
}

impl HeightField {
    /// Cuts away what the tool touches on its way along `moves`. The start of a move is
    /// not pressed in (it is the end of the move before); `substep` is the largest
    /// distance between two pressed positions.
    pub fn cut(&mut self, moves: &[Move], profile: &Profile, substep: f64) {
        let (n_x, n_y) = (self.x.len(), self.y.len());
        if n_x == 0 || n_y == 0 || moves.is_empty() {
            return;
        }
        let (x0, y0, step) = (self.x[0], self.y[0], self.step);
        let radius = profile.radius;
        let reach = (radius / step + 1e-9).ceil() as i64;

        let mut stamps = Vec::new();
        for m in moves {
            let d = [m.to[0] - m.from[0], m.to[1] - m.from[1], m.to[2] - m.from[2]];
            let length = (d[0] * d[0] + d[1] * d[1] + d[2] * d[2]).sqrt();
            let parts = ((length / substep).ceil() as usize).max(1);
            for part in 1..=parts {
                let t = part as f64 / parts as f64;
                let (x, y, z) = (m.from[0] + t * d[0], m.from[1] + t * d[1], m.from[2] + t * d[2]);
                let i = ((x - x0) / step).round_ties_even() as i64;
                let j = ((y - y0) / step).round_ties_even() as i64;
                if i + reach < 0 || i - reach >= n_x as i64 || j + reach < 0 || j - reach >= n_y as i64 {
                    continue;
                }
                stamps.push(Stamp { x, y, z, i, j });
            }
        }
        if stamps.is_empty() {
            return;
        }
        // Sorted by row, so that each band finds its stamps with two binary searches.
        stamps.par_sort_unstable_by_key(|s| s.i);

        let rows_per_band = (n_x / (rayon::current_num_threads() * 4)).max(8);
        let (xs, ys) = (&self.x, &self.y);
        let r2 = radius * radius;
        let flat = profile.flat_only;
        self.heights
            .par_chunks_mut(rows_per_band * n_y)
            .enumerate()
            .for_each(|(band, cells)| {
                let first_row = (band * rows_per_band) as i64;
                let last_row = first_row + (cells.len() / n_y) as i64 - 1;
                let from = stamps.partition_point(|s| s.i < first_row - reach);
                let to = stamps.partition_point(|s| s.i <= last_row + reach);
                for s in &stamps[from..to] {
                    let i_from = (s.i - reach).max(first_row);
                    let i_to = (s.i + reach).min(last_row);
                    let j_from = (s.j - reach).max(0);
                    let j_to = (s.j + reach).min(n_y as i64 - 1);
                    for i in i_from..=i_to {
                        let dx = xs[i as usize] - s.x;
                        let row = &mut cells[(i - first_row) as usize * n_y..][..n_y];
                        for j in j_from..=j_to {
                            let dy = ys[j as usize] - s.y;
                            let l2 = dx * dx + dy * dy;
                            let depth = if flat {
                                if l2 > r2 + FLAT_SLACK {
                                    continue;
                                }
                                s.z
                            } else {
                                let l = l2.sqrt();
                                if l > radius {
                                    continue;
                                }
                                s.z + profile.height(l)
                            };
                            let cell = &mut row[j as usize];
                            if depth < *cell {
                                *cell = depth;
                            }
                        }
                    }
                }
            });
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::profile::{Kind, Segment};

    fn field() -> HeightField {
        let x: Vec<f64> = (0..41).map(|i| i as f64 * 0.5).collect();
        let y = x.clone();
        HeightField { heights: vec![10.0; x.len() * y.len()], x, y, step: 0.5 }
    }

    fn piece(kind: Kind, rho_to: f64, centre_z: f64, radius: f64) -> Segment {
        Segment { kind, rho_from: 0.0, rho_to, z_from: 0.0, z_to: 0.0, centre_rho: 0.0, centre_z, radius }
    }

    #[test]
    fn end_mill_cuts_a_slot() {
        let flat = Profile::new(vec![piece(Kind::Flat, 3.0, 0.0, 0.0)]).unwrap();
        let mut f = field();
        f.cut(&[Move { from: [0.0, 10.0, 4.0], to: [20.0, 10.0, 4.0] }], &flat, 0.5);
        let at = |i: usize, j: usize| f.heights[i * 41 + j];
        assert_eq!(at(20, 20), 4.0); // on the axis
        assert_eq!(at(20, 26), 4.0); // 3 mm beside: the rim
        assert_eq!(at(20, 27), 10.0); // 3.5 mm beside: untouched
    }

    #[test]
    fn ball_leaves_a_round_groove() {
        let ball = Profile::new(vec![piece(Kind::Arc, 3.0, 3.0, 3.0)]).unwrap();
        let mut f = field();
        f.cut(&[Move { from: [0.0, 10.0, 4.0], to: [20.0, 10.0, 4.0] }], &ball, 0.5);
        let at = |i: usize, j: usize| f.heights[i * 41 + j];
        assert!((at(20, 20) - 4.0).abs() < 1e-12);
        let expected = 4.0 + 3.0 - (9.0f64 - 4.0).sqrt(); // 2 mm beside the axis
        assert!((at(20, 24) - expected).abs() < 1e-12);
    }

    #[test]
    fn no_stock_stays_no_stock() {
        let flat = Profile::new(vec![piece(Kind::Flat, 3.0, 0.0, 0.0)]).unwrap();
        let mut f = field();
        f.heights[20 * 41 + 20] = f64::NEG_INFINITY;
        f.cut(&[Move { from: [0.0, 10.0, 4.0], to: [20.0, 10.0, 4.0] }], &flat, 0.5);
        assert_eq!(f.heights[20 * 41 + 20], f64::NEG_INFINITY);
    }
}
