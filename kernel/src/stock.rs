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
//! locks, no copies of the field. The pressed positions are worked off in blocks of
//! `BLOCK`, so the memory for them stays small however long the path is.
//!
//! A request may press the tool at most `MAX_SUBSTEPS` times (`check_substeps`): a
//! broken request (coordinates like 1e300, a sub-step of 1e-300) gets an error message
//! instead of running for hours or asking for more memory than there is.
//!
//! This mirrors `Quader.fahre_stuecke` in the addon's `restmaterial.py` (same sub-steps,
//! same cells), so that both give the same field.

use crate::profile::Profile;
use rayon::prelude::*;

/// A cell at this distance beyond the radius (mm², as squared slack) still counts for a
/// flat tool – the same seam the addon uses.
const FLAT_SLACK: f64 = 1e-9;

/// So many pressed tool positions one request may ask for, summed over its moves. At
/// the addon's sub-step of 0.5 mm that is a path of 50 km – far beyond any program, and
/// close enough to stop a broken request (see the head of this file). Shared by the
/// other cutting operations (`tilted_stock.rs`, `bar_stock.rs`, `bar_rest.rs`).
pub const MAX_SUBSTEPS: f64 = 1e8;

/// So many pressed positions are collected before they are pressed into the field. The
/// minimum per cell does not depend on the order, so the blocks give the same field as
/// all positions at once.
pub(crate) const BLOCK: usize = 1 << 18;

/// The number of sub-steps of one move: `way / substep`, rounded up, at least 1 – as a
/// float, so that a broken request cannot overflow it.
#[inline]
pub fn substeps_of(way: f64, substep: f64) -> f64 {
    (way / substep).ceil().max(1.0)
}

/// Refuses a request whose moves ask for more than `MAX_SUBSTEPS` sub-steps in total
/// (`counts`: `substeps_of` per move), or for a number that is not finite.
pub fn check_substeps(counts: impl Iterator<Item = f64>) -> Result<(), String> {
    let total: f64 = counts.sum();
    if total <= MAX_SUBSTEPS {
        Ok(())
    } else {
        Err(format!(
            "too many sub-steps ({total:.3e}, at most {MAX_SUBSTEPS:.0e}): moves too long or sub-step too small"
        ))
    }
}

/// The index of the grid line nearest to `value`, kept far enough from the ends of i64
/// that adding the reach of a tool cannot overflow (coordinates far outside the field).
#[inline]
pub(crate) fn nearest(value: f64, first: f64, step: f64) -> i64 {
    const FAR: i64 = i64::MAX / 4;
    (((value - first) / step).round_ties_even() as i64).clamp(-FAR, FAR)
}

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

impl Move {
    /// The length of the move (mm).
    #[inline]
    pub fn length(&self) -> f64 {
        let d = [
            self.to[0] - self.from[0],
            self.to[1] - self.from[1],
            self.to[2] - self.from[2],
        ];
        (d[0] * d[0] + d[1] * d[1] + d[2] * d[2]).sqrt()
    }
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
    /// distance between two pressed positions. An error (and an untouched field) when
    /// the moves ask for more than `MAX_SUBSTEPS` positions.
    pub fn cut(&mut self, moves: &[Move], profile: &Profile, substep: f64) -> Result<(), String> {
        self.cut_in_blocks(moves, profile, substep, BLOCK)
    }

    /// `cut` with the size of the blocks given (the self-test checks that it does not
    /// matter).
    fn cut_in_blocks(
        &mut self,
        moves: &[Move],
        profile: &Profile,
        substep: f64,
        block: usize,
    ) -> Result<(), String> {
        check_substeps(moves.iter().map(|m| substeps_of(m.length(), substep)))?;
        let (n_x, n_y) = (self.x.len(), self.y.len());
        if n_x == 0 || n_y == 0 || moves.is_empty() {
            return Ok(());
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
            let parts = substeps_of(m.length(), substep) as usize;
            for part in 1..=parts {
                let t = part as f64 / parts as f64;
                let (x, y, z) = (
                    m.from[0] + t * d[0],
                    m.from[1] + t * d[1],
                    m.from[2] + t * d[2],
                );
                let i = nearest(x, x0, step);
                let j = nearest(y, y0, step);
                if i + reach < 0
                    || i - reach >= n_x as i64
                    || j + reach < 0
                    || j - reach >= n_y as i64
                {
                    continue;
                }
                stamps.push(Stamp { x, y, z, i, j });
                if stamps.len() >= block {
                    self.press(&mut stamps, profile, reach);
                }
            }
        }
        self.press(&mut stamps, profile, reach);
        Ok(())
    }

    /// Presses the collected tool positions into the field and empties the list.
    fn press(&mut self, stamps: &mut Vec<Stamp>, profile: &Profile, reach: i64) {
        if stamps.is_empty() {
            return;
        }
        let (n_x, n_y) = (self.x.len(), self.y.len());
        let radius = profile.radius;
        // Sorted by row, so that each band finds its stamps with two binary searches.
        stamps.par_sort_unstable_by_key(|s| s.i);
        let stamps_done = &*stamps;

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
                let from = stamps_done.partition_point(|s| s.i < first_row - reach);
                let to = stamps_done.partition_point(|s| s.i <= last_row + reach);
                for s in &stamps_done[from..to] {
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
        stamps.clear();
    }
}

impl HeightField {
    /// Like `cut`, but move by move in order, and for every move marked `measured` the volume
    /// it removes: Σ (height before − height after) · weight over the cells, where the weight
    /// is 1 inside the field and halved on each border row and column (corners: a quarter) –
    /// as the addon's `raeumen_bahn._last_volumen` measures the load of a clearing path.
    /// Returns per move that sum (multiply by the cell area for mm³), NaN for moves not
    /// measured. One thread: each volume depends on what the moves before it removed.
    /// An error (and an untouched field) when the moves ask for more than `MAX_SUBSTEPS`
    /// positions.
    pub fn cut_measured(
        &mut self,
        moves: &[Move],
        measured: &[bool],
        profile: &Profile,
        substep: f64,
    ) -> Result<Vec<f64>, String> {
        check_substeps(moves.iter().map(|m| substeps_of(m.length(), substep)))?;
        let (n_x, n_y) = (self.x.len(), self.y.len());
        let mut volumes = vec![f64::NAN; moves.len()];
        if n_x == 0 || n_y == 0 {
            return Ok(volumes);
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
            let parts = substeps_of(m.length(), substep) as usize;
            let mut removed = 0.0;
            for part in 1..=parts {
                let t = part as f64 / parts as f64;
                let (x, y, z) = (
                    m.from[0] + t * d[0],
                    m.from[1] + t * d[1],
                    m.from[2] + t * d[2],
                );
                let ci = nearest(x, x0, step);
                let cj = nearest(y, y0, step);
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
        Ok(volumes)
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
    ) -> Result<(usize, usize, usize, usize), String> {
        check_substeps(moves.iter().map(|m| substeps_of(m.length(), substep)))?;
        let (n_x, n_y) = (self.x.len(), self.y.len());
        if n_x == 0 || n_y == 0 || moves.is_empty() {
            return Ok((0, 0, 0, 0));
        }
        let flags = vec![false; moves.len()];
        let (x0, y0, step) = (self.x[0], self.y[0], self.step);
        let reach = (profile.radius / step + 1e-9).ceil() as i64;
        let (mut i_lo, mut i_hi, mut j_lo, mut j_hi) = (i64::MAX, i64::MIN, i64::MAX, i64::MIN);
        for m in moves {
            for p in [m.from, m.to] {
                let ci = nearest(p[0], x0, step);
                let cj = nearest(p[1], y0, step);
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
            return Ok((0, 0, 0, 0));
        }
        self.cut_measured(moves, &flags, profile, substep)?;
        Ok((i0, i1, j0, j1))
    }
}

impl HeightField {
    /// Like `cut`, move by move in order, but probed in groups: consecutive moves form a
    /// group (`starts[k]`: move `k` begins a new one; the first move always does), and for
    /// every group the answer says what it did to the field as a whole –
    ///
    /// * `[0]` Σ (height before the group − height after it) over the cells, unweighted
    ///   (multiply by the cell area for mm³),
    /// * `[1]` the highest height before, and `[2]` the lowest height after, over the cells
    ///   the group lowered by more than `counted_from` – both NaN when it lowered none.
    ///
    /// This is what the addon's test bench asks per block (`pruefstand.messen`: removed
    /// volume and depth of cut of every block of a path, arcs chord by chord).
    ///
    /// **The algorithm in words.** The cells a group can touch lie in the box of the ends
    /// of its moves, widened by the reach of the tool. That box is copied, the moves are
    /// cut exactly as `cut_measured` cuts them (same sub-steps, same cells), then the box is
    /// compared with its copy, row by row. Cells outside the box cannot have changed. A
    /// cell without stock (−inf) gives −inf − (−inf) = NaN in the sum – as the same
    /// subtraction does in numpy; callers do not probe such fields.
    ///
    /// One thread: every group depends on what the groups before it removed. An error (and
    /// an untouched field) when `starts` has not one entry per move, or when the moves ask
    /// for more than `MAX_SUBSTEPS` positions.
    pub fn cut_probed(
        &mut self,
        moves: &[Move],
        starts: &[bool],
        profile: &Profile,
        substep: f64,
        counted_from: f64,
    ) -> Result<Vec<[f64; 3]>, String> {
        if starts.len() != moves.len() {
            return Err(format!(
                "{} group starts for {} moves: one per move is needed",
                starts.len(),
                moves.len()
            ));
        }
        check_substeps(moves.iter().map(|m| substeps_of(m.length(), substep)))?;
        let n_y = self.y.len();
        let mut probes = Vec::new();
        let mut copy: Vec<f64> = Vec::new();
        let mut first = 0;
        while first < moves.len() {
            let mut end = first + 1;
            while end < moves.len() && !starts[end] {
                end += 1;
            }
            let group = &moves[first..end];
            first = end;
            let (i0, i1, j0, j1) = self.reach_box(group, profile);
            copy.clear();
            for i in i0..i1 {
                copy.extend_from_slice(&self.heights[i * n_y + j0..i * n_y + j1]);
            }
            if i0 < i1 && j0 < j1 {
                self.cut_measured(group, &[], profile, substep)?;
            }
            let (mut removed, mut top, mut bottom) = (0.0, f64::NAN, f64::NAN);
            let width = j1 - j0;
            for i in i0..i1 {
                let after = &self.heights[i * n_y + j0..i * n_y + j1];
                let before = &copy[(i - i0) * width..][..width];
                for (b, a) in before.iter().zip(after) {
                    let lowered = b - a;
                    removed += lowered;
                    if lowered > counted_from {
                        // f64::max and min skip the NaN the two start with.
                        top = top.max(*b);
                        bottom = bottom.min(*a);
                    }
                }
            }
            probes.push([removed, top, bottom]);
        }
        Ok(probes)
    }

    /// The box of cells the tool can touch on `moves`: rows i0..i1, columns j0..j1 – empty
    /// (all 0) when nothing is in reach. The sub-steps lie on the straight move between
    /// its ends, so the box of the ends (widened by the reach, plus one cell for the
    /// rounding) holds every touched cell.
    fn reach_box(&self, moves: &[Move], profile: &Profile) -> (usize, usize, usize, usize) {
        let (n_x, n_y) = (self.x.len(), self.y.len());
        if n_x == 0 || n_y == 0 || moves.is_empty() {
            return (0, 0, 0, 0);
        }
        let (x0, y0, step) = (self.x[0], self.y[0], self.step);
        let reach = (profile.radius / step + 1e-9).ceil() as i64;
        let (mut i_lo, mut i_hi, mut j_lo, mut j_hi) = (i64::MAX, i64::MIN, i64::MAX, i64::MIN);
        for m in moves {
            for p in [m.from, m.to] {
                let ci = nearest(p[0], x0, step);
                let cj = nearest(p[1], y0, step);
                i_lo = i_lo.min(ci - reach);
                i_hi = i_hi.max(ci + reach);
                j_lo = j_lo.min(cj - reach);
                j_hi = j_hi.max(cj + reach);
            }
        }
        let i0 = (i_lo - 1).max(0) as usize;
        let i1 = ((i_hi + 2).min(n_x as i64)).max(0) as usize;
        let j0 = (j_lo - 1).max(0) as usize;
        let j1 = ((j_hi + 2).min(n_y as i64)).max(0) as usize;
        if i0 >= i1 || j0 >= j1 {
            return (0, 0, 0, 0);
        }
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
        )
        .unwrap();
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
        )
        .unwrap();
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
        )
        .unwrap();
        assert_eq!(f.heights[20 * 41 + 20], f64::NEG_INFINITY);
    }

    #[test]
    fn broken_request_is_refused_and_blocks_change_nothing() {
        let ball = Profile::new(vec![piece(Kind::Arc, 3.0, 3.0, 3.0)]).unwrap();
        let path = |to: f64| {
            [Move {
                from: [0.0, 10.0, 4.0],
                to: [to, 12.0, 5.0],
            }]
        };
        // A sub-step of 1e-300 or a move to 1e300: an error, the field as it was –
        // for the plain cut, the measured cut and the cut of the server mode.
        for (moves, substep) in [(path(20.0), 1e-300), (path(1e300), 0.5)] {
            let mut f = field();
            assert!(f.cut(&moves, &ball, substep).is_err());
            assert!(f.cut_measured(&moves, &[true], &ball, substep).is_err());
            assert!(f.cut_window(&moves, &ball, substep).is_err());
            assert!(f.heights.iter().all(|&h| h == 10.0));
        }
        // A move far outside the field (1e300, but short) touches nothing and does not fail.
        let mut f = field();
        let far = [Move {
            from: [1e300, 1e300, 4.0],
            to: [1e300, 1e300, 4.0],
        }];
        f.cut(&far, &ball, 0.5).unwrap();
        f.cut_measured(&far, &[true], &ball, 0.5).unwrap();
        assert!(f.heights.iter().all(|&h| h == 10.0));
        // Small blocks give exactly the field of one block.
        let mut whole = field();
        whole.cut(&path(20.0), &ball, 0.5).unwrap();
        let mut pieces = field();
        pieces.cut_in_blocks(&path(20.0), &ball, 0.5, 3).unwrap();
        assert!(whole.heights.iter().any(|&h| h < 10.0));
        assert_eq!(whole.heights, pieces.heights);
    }

    /// The plain way: copy the whole field, cut the group, compare every cell.
    fn probe_plainly(
        f: &mut HeightField,
        group: &[Move],
        profile: &Profile,
        counted_from: f64,
    ) -> [f64; 3] {
        let before = f.heights.clone();
        f.cut(group, profile, 0.5).unwrap();
        let (mut removed, mut top, mut bottom) = (0.0, f64::NAN, f64::NAN);
        for (b, a) in before.iter().zip(&f.heights) {
            removed += b - a;
            if b - a > counted_from {
                top = top.max(*b);
                bottom = bottom.min(*a);
            }
        }
        [removed, top, bottom]
    }

    #[test]
    fn probed_groups_match_cutting_group_by_group() {
        let flat = Profile::new(vec![piece(Kind::Flat, 3.0, 0.0, 0.0)]).unwrap();
        let ball = Profile::new(vec![piece(Kind::Arc, 4.0, 4.0, 4.0)]).unwrap();
        for profile in [&flat, &ball] {
            let moves = vec![
                Move {
                    from: [-5.0, 10.0, 8.0],
                    to: [10.0, 10.0, 8.0],
                },
                Move {
                    from: [10.0, 10.0, 8.0],
                    to: [14.0, 13.0, 7.0],
                },
                Move {
                    from: [14.0, 13.0, 7.0],
                    to: [14.0, 13.0, 3.0],
                },
                Move {
                    from: [14.0, 13.0, 12.0],
                    to: [2.0, 13.0, 12.0],
                }, // above the stock: nothing
                Move {
                    from: [500.0, 500.0, 0.0],
                    to: [510.0, 500.0, 0.0],
                }, // far outside
                Move {
                    from: [20.0, 0.0, 5.0],
                    to: [20.0, 20.0, 5.0],
                },
                Move {
                    from: [20.0, 20.0, 5.0],
                    to: [0.0, 20.0, 9.9999995],
                }, // rises until it lowers by less than 1e-6
            ];
            let starts = [true, false, true, true, true, true, false];
            let mut probed = field();
            let found = probed
                .cut_probed(&moves, &starts, profile, 0.5, 1e-6)
                .unwrap();
            let mut plain = field();
            let groups: [&[Move]; 5] = [
                &moves[0..2],
                &moves[2..3],
                &moves[3..4],
                &moves[4..5],
                &moves[5..7],
            ];
            assert_eq!(found.len(), groups.len());
            for (k, group) in groups.iter().enumerate() {
                let want = probe_plainly(&mut plain, group, profile, 1e-6);
                // The sums run over other cells (the box, not the field): zeros in between
                // do not change a sum, so they are equal to the last bit all the same.
                assert_eq!(found[k][0], want[0], "group {k}: sum");
                for c in 1..3 {
                    assert!(
                        found[k][c] == want[c] || (found[k][c].is_nan() && want[c].is_nan()),
                        "group {k}, value {c}: {} against {}",
                        found[k][c],
                        want[c]
                    );
                }
            }
            assert_eq!(probed.heights, plain.heights);
            // The first group cuts from the full height 10 down to its lowest point.
            assert_eq!(found[0][1], 10.0);
            assert!(found[0][2] <= 8.0 && found[0][0] > 0.0);
            // Group 2 runs above the stock, group 3 far outside the field.
            assert!(found[2][0] == 0.0 && found[2][1].is_nan() && found[2][2].is_nan());
            assert!(found[3][0] == 0.0 && found[3][1].is_nan());
        }
    }

    #[test]
    fn probed_refuses_a_broken_request_untouched() {
        let flat = Profile::new(vec![piece(Kind::Flat, 3.0, 0.0, 0.0)]).unwrap();
        let mut f = field();
        let before = f.heights.clone();
        let moves = [
            Move {
                from: [0.0, 10.0, 5.0],
                to: [20.0, 10.0, 5.0],
            },
            Move {
                from: [0.0, 0.0, 0.0],
                to: [1e300, 0.0, 0.0],
            },
        ];
        assert!(f
            .cut_probed(&moves, &[true, true], &flat, 0.5, 1e-6)
            .is_err());
        assert_eq!(f.heights, before);
        // No moves: no groups.
        assert!(f.cut_probed(&[], &[], &flat, 0.5, 1e-6).unwrap().is_empty());
        // Fewer (or more) group starts than moves: an error, not "one group".
        for starts in [&[true][..], &[][..], &[true, false, true][..]] {
            let message = f
                .cut_probed(&moves[..1].repeat(2), starts, &flat, 0.5, 1e-6)
                .unwrap_err();
            assert!(message.contains("group starts"), "{message}");
            assert_eq!(f.heights, before);
        }
    }

    #[test]
    fn probed_first_move_always_begins_a_group() {
        let flat = Profile::new(vec![piece(Kind::Flat, 3.0, 0.0, 0.0)]).unwrap();
        let moves = [
            Move {
                from: [0.0, 5.0, 6.0],
                to: [20.0, 5.0, 6.0],
            },
            Move {
                from: [20.0, 5.0, 6.0],
                to: [20.0, 15.0, 6.0],
            },
            Move {
                from: [20.0, 15.0, 4.0],
                to: [0.0, 15.0, 4.0],
            },
        ];
        let mut marked = field();
        let with_start = marked
            .cut_probed(&moves, &[true, false, true], &flat, 0.5, 1e-6)
            .unwrap();
        let mut unmarked = field();
        let without = unmarked
            .cut_probed(&moves, &[false, false, true], &flat, 0.5, 1e-6)
            .unwrap();
        assert_eq!(with_start.len(), 2);
        assert_eq!(with_start, without);
        assert_eq!(marked.heights, unmarked.heights);
        assert_eq!(with_start[0][1..], [10.0, 6.0]);
        assert_eq!(with_start[1][1..], [10.0, 4.0]);
    }

    #[test]
    fn probed_with_a_tool_wider_than_the_field() {
        // Radius 100 on a field of 20 × 20 mm: the box of every group is the whole field.
        let wide = Profile::new(vec![piece(Kind::Flat, 100.0, 0.0, 0.0)]).unwrap();
        let ball = Profile::new(vec![piece(Kind::Arc, 100.0, 100.0, 100.0)]).unwrap();
        let moves = [
            Move {
                from: [-150.0, 10.0, 9.0],
                to: [-90.0, 10.0, 9.0],
            }, // comes into reach from outside
            Move {
                from: [10.0, 10.0, 7.0],
                to: [12.0, 11.0, 7.0],
            },
            Move {
                from: [400.0, 400.0, 0.0],
                to: [401.0, 400.0, 0.0],
            }, // out of reach
        ];
        for profile in [&wide, &ball] {
            let mut probed = field();
            let found = probed
                .cut_probed(&moves, &[true, true, true], profile, 0.5, 1e-6)
                .unwrap();
            let mut plain = field();
            assert_eq!(found.len(), 3);
            for (k, m) in moves.iter().enumerate() {
                let want = probe_plainly(&mut plain, std::slice::from_ref(m), profile, 1e-6);
                assert_eq!(found[k][0], want[0], "move {k}: sum");
                for c in 1..3 {
                    assert!(
                        found[k][c] == want[c] || (found[k][c].is_nan() && want[c].is_nan()),
                        "move {k}, value {c}: {} against {}",
                        found[k][c],
                        want[c]
                    );
                }
            }
            assert_eq!(probed.heights, plain.heights);
            assert!(found[1][0] > 0.0 && found[1][2] >= 7.0);
            assert!(found[2][0] == 0.0 && found[2][1].is_nan());
        }
        // The flat tool covers the whole field at once: every cell is at 7 afterwards.
        let mut f = field();
        let found = f
            .cut_probed(&moves[1..2], &[true], &wide, 0.5, 1e-6)
            .unwrap();
        assert!(f.heights.iter().all(|&h| h == 7.0));
        assert_eq!(found[0], [3.0 * 41.0 * 41.0, 10.0, 7.0]);
    }
}
