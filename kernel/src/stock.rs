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
            let d = [
                m.to[0] - m.from[0],
                m.to[1] - m.from[1],
                m.to[2] - m.from[2],
            ];
            let length = (d[0] * d[0] + d[1] * d[1] + d[2] * d[2]).sqrt();
            let parts = ((length / substep).ceil() as usize).max(1);
            for part in 1..=parts {
                let t = part as f64 / parts as f64;
                let (x, y, z) = (
                    m.from[0] + t * d[0],
                    m.from[1] + t * d[1],
                    m.from[2] + t * d[2],
                );
                let i = ((x - x0) / step).round_ties_even() as i64;
                let j = ((y - y0) / step).round_ties_even() as i64;
                if i + reach < 0
                    || i - reach >= n_x as i64
                    || j + reach < 0
                    || j - reach >= n_y as i64
                {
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

impl HeightField {
    /// Like `cut`, but move by move in order, and for every move marked `measured` the volume
    /// it removes: Σ (height before − height after) · weight over the cells, where the weight
    /// is 1 inside the field and halved on each border row and column (corners: a quarter) –
    /// as the addon's `raeumen_bahn._last_volumen` measures the load of a clearing path.
    /// Returns per move that sum (multiply by the cell area for mm³), NaN for moves not
    /// measured. One thread: each volume depends on what the moves before it removed.
    pub fn cut_measured(
        &mut self,
        moves: &[Move],
        measured: &[bool],
        profile: &Profile,
        substep: f64,
    ) -> Vec<f64> {
        let (n_x, n_y) = (self.x.len(), self.y.len());
        let mut volumes = vec![f64::NAN; moves.len()];
        if n_x == 0 || n_y == 0 {
            return volumes;
        }
        let (x0, y0, step) = (self.x[0], self.y[0], self.step);
        let radius = profile.radius;
        let reach = (radius / step + 1e-9).ceil() as i64;
        let r2 = radius * radius;
        let weight = |i: usize, j: usize| {
            let mut w = 1.0;
            if i == 0 || i == n_x - 1 {
                w *= 0.5;
            }
            if j == 0 || j == n_y - 1 {
                w *= 0.5;
            }
            w
        };
        for (index, m) in moves.iter().enumerate() {
            let d = [
                m.to[0] - m.from[0],
                m.to[1] - m.from[1],
                m.to[2] - m.from[2],
            ];
            let length = (d[0] * d[0] + d[1] * d[1] + d[2] * d[2]).sqrt();
            let parts = ((length / substep).ceil() as usize).max(1);
            let mut removed = 0.0;
            for part in 1..=parts {
                let t = part as f64 / parts as f64;
                let (x, y, z) = (
                    m.from[0] + t * d[0],
                    m.from[1] + t * d[1],
                    m.from[2] + t * d[2],
                );
                let ci = ((x - x0) / step).round_ties_even() as i64;
                let cj = ((y - y0) / step).round_ties_even() as i64;
                for i in (ci - reach).max(0)..=(ci + reach).min(n_x as i64 - 1) {
                    let dx = self.x[i as usize] - x;
                    for j in (cj - reach).max(0)..=(cj + reach).min(n_y as i64 - 1) {
                        let dy = self.y[j as usize] - y;
                        let l2 = dx * dx + dy * dy;
                        let depth = if profile.flat_only {
                            if l2 > r2 + 1e-9 {
                                continue;
                            }
                            z
                        } else {
                            let l = l2.sqrt();
                            if l > radius {
                                continue;
                            }
                            z + profile.height(l)
                        };
                        let cell = &mut self.heights[i as usize * n_y + j as usize];
                        if depth < *cell {
                            if cell.is_finite() {
                                removed += (*cell - depth) * weight(i as usize, j as usize);
                            }
                            *cell = depth;
                        }
                    }
                }
            }
            if measured.get(index).copied().unwrap_or(false) {
                volumes[index] = removed;
            }
        }
        volumes
    }
}

impl HeightField {
    /// `cut`, returning the window of cells that may have changed: rows i0..i1, columns
    /// j0..j1 (empty when nothing was in reach). One thread – meant for the many small cuts
    /// of the server mode, where starting threads would cost more than the cut.
    pub fn cut_window(
        &mut self,
        moves: &[Move],
        profile: &Profile,
        substep: f64,
    ) -> (usize, usize, usize, usize) {
        let (n_x, n_y) = (self.x.len(), self.y.len());
        if n_x == 0 || n_y == 0 || moves.is_empty() {
            return (0, 0, 0, 0);
        }
        let flags = vec![false; moves.len()];
        let (x0, y0, step) = (self.x[0], self.y[0], self.step);
        let reach = (profile.radius / step + 1e-9).ceil() as i64;
        let (mut i_lo, mut i_hi, mut j_lo, mut j_hi) = (i64::MAX, i64::MIN, i64::MAX, i64::MIN);
        for m in moves {
            for p in [m.from, m.to] {
                let ci = ((p[0] - x0) / step).round_ties_even() as i64;
                let cj = ((p[1] - y0) / step).round_ties_even() as i64;
                i_lo = i_lo.min(ci - reach);
                i_hi = i_hi.max(ci + reach);
                j_lo = j_lo.min(cj - reach);
                j_hi = j_hi.max(cj + reach);
            }
        }
        // The sub-steps lie on the straight move between its ends, so the box of the ends
        // (widened by the reach, plus one cell for the rounding) holds every touched cell.
        let i0 = (i_lo - 1).max(0) as usize;
        let i1 = ((i_hi + 2).min(n_x as i64)).max(0) as usize;
        let j0 = (j_lo - 1).max(0) as usize;
        let j1 = ((j_hi + 2).min(n_y as i64)).max(0) as usize;
        if i0 >= i1 || j0 >= j1 {
            return (0, 0, 0, 0);
        }
        self.cut_measured(moves, &flags, profile, substep);
        (i0, i1, j0, j1)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::profile::{Kind, Segment};

    fn field() -> HeightField {
        let x: Vec<f64> = (0..41).map(|i| i as f64 * 0.5).collect();
        let y = x.clone();
        HeightField {
            heights: vec![10.0; x.len() * y.len()],
            x,
            y,
            step: 0.5,
        }
    }

    fn piece(kind: Kind, rho_to: f64, centre_z: f64, radius: f64) -> Segment {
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

    #[test]
    fn end_mill_cuts_a_slot() {
        let flat = Profile::new(vec![piece(Kind::Flat, 3.0, 0.0, 0.0)]).unwrap();
        let mut f = field();
        f.cut(
            &[Move {
                from: [0.0, 10.0, 4.0],
                to: [20.0, 10.0, 4.0],
            }],
            &flat,
            0.5,
        );
        let at = |i: usize, j: usize| f.heights[i * 41 + j];
        assert_eq!(at(20, 20), 4.0); // on the axis
        assert_eq!(at(20, 26), 4.0); // 3 mm beside: the rim
        assert_eq!(at(20, 27), 10.0); // 3.5 mm beside: untouched
    }

    #[test]
    fn ball_leaves_a_round_groove() {
        let ball = Profile::new(vec![piece(Kind::Arc, 3.0, 3.0, 3.0)]).unwrap();
        let mut f = field();
        f.cut(
            &[Move {
                from: [0.0, 10.0, 4.0],
                to: [20.0, 10.0, 4.0],
            }],
            &ball,
            0.5,
        );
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
        f.cut(
            &[Move {
                from: [0.0, 10.0, 4.0],
                to: [20.0, 10.0, 4.0],
            }],
            &flat,
            0.5,
        );
        assert_eq!(f.heights[20 * 41 + 20], f64::NEG_INFINITY);
    }
}
