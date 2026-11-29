//! Exact sweep of a vertical ball or flat end mill along straight moves through a height
//! field – the material model of the addon's simultaneous comparison
//! (`simultan_abtrag.fahren`).
//!
//! Unlike `stock.rs` (any tool profile, stepped along the move in substeps) this takes the
//! **lowest point of the whole move** at each grid point in closed form, so no gaps open
//! between two path points:
//!
//! * ball (`kugelschnitt`): the move of the ball centre `a → b` (tip + radius); the lowest
//!   point of the swept ball above the ray at (x, y) is found by minimising
//!   `z(t) − sqrt(R² − |xy(t) − xy|²)` over 0 ≤ t ≤ 1 analytically;
//! * flat end (`schaftschnitt`): the end face of a vertical cylinder; the end face is a
//!   disc, the lowest point over (x, y) is where the disc first or last covers it.
//!
//! Each move lowers the heights to `max(z_from, lowest)` (never below the stock bottom)
//! and reports the volume it took. The terms are written as numpy evaluates them in the
//! addon, so the heights agree with the Python path (the volumes up to the order of the
//! sums).
//!
//! Parallel: what a move takes at a grid point depends only on that point's height before
//! – so each thread takes a band of rows and runs all moves, in order, over its band; the
//! volumes of the bands add up. This is the addon's `abtrag_streifen`.

use rayon::prelude::*;

pub struct SweepJob {
    pub threads: u32,
    /// Grid lines in x (rows) and y (columns), ascending.
    pub x: Vec<f64>,
    pub y: Vec<f64>,
    /// Heights, row-major (x.len() × y.len()); lowered in place.
    pub heights: Vec<f64>,
    /// The stock bottom: nothing is cut below this.
    pub z_from: f64,
    /// Grid spacing; a cell's volume is height × step².
    pub step: f64,
    /// Path points (tool tip x, y, z); move i goes from point i to point i + 1.
    pub points: Vec<[f64; 3]>,
    /// Tool radius.
    pub radius: f64,
    /// Ball end mill (true) or flat end mill (false).
    pub ball: bool,
}

/// Index of the first element ≥ `v` (numpy `searchsorted`, side "left").
fn left(values: &[f64], v: f64) -> usize {
    values.partition_point(|&e| e < v)
}

/// Lowest point of the moving ball over (x, y), or +inf when the ball never covers it.
/// `a` and `b_z` (its height) are the ball centres at both ends, `d` = b − a.
#[allow(clippy::too_many_arguments)]
#[inline]
fn ball(a: [f64; 3], b_z: f64, d: [f64; 3], quer2: f64, dd: f64, r2: f64, x: f64, y: f64) -> f64 {
    let dx = x - a[0];
    let dy = y - a[1];
    if quer2 < 1e-20 {
        let inner = r2 - dx * dx - dy * dy;
        let low = a[2].min(b_z);
        return if inner >= 0.0 {
            low - inner.max(0.0).sqrt()
        } else {
            f64::INFINITY
        };
    }
    let t0 = (dx * d[0] + dy * d[1]) / quer2;
    let rho2 = (dx * dx + dy * dy - t0 * t0 * quer2).max(0.0);
    let inner = r2 - rho2;
    let t = (t0 - d[2] * (inner.max(0.0) / (quer2 * dd)).sqrt()).clamp(0.0, 1.0);
    let ex = dx - t * d[0];
    let ey = dy - t * d[1];
    let inner = r2 - ex * ex - ey * ey;
    if inner >= 0.0 {
        a[2] + t * d[2] - inner.max(0.0).sqrt()
    } else {
        f64::INFINITY
    }
}

/// Lowest point of the moving flat end face over (x, y), or +inf.
#[inline]
fn flat(a: [f64; 3], b_z: f64, d: [f64; 3], quer2: f64, r2: f64, x: f64, y: f64) -> f64 {
    let dx = x - a[0];
    let dy = y - a[1];
    if quer2 < 1e-20 {
        return if dx * dx + dy * dy < r2 - 1e-8 {
            a[2].min(b_z)
        } else {
            f64::INFINITY
        };
    }
    let t0 = (dx * d[0] + dy * d[1]) / quer2;
    let rho2 = (dx * dx + dy * dy - t0 * t0 * quer2).max(0.0);
    let half = ((r2 - rho2).max(0.0) / quer2).sqrt();
    let t = (if d[2] < 0.0 { t0 + half } else { t0 - half }).clamp(0.0, 1.0);
    let nearest = t0.clamp(0.0, 1.0);
    let ex = dx - nearest * d[0];
    let ey = dy - nearest * d[1];
    if ex * ex + ey * ey < r2 - 1e-8 {
        a[2] + t * d[2]
    } else {
        f64::INFINITY
    }
}

/// Runs every move over rows `rows` of the field (`band` holds just those rows); returns
/// the volume each move took there.
fn run_band(job: &SweepJob, rows: std::ops::Range<usize>, band: &mut [f64]) -> Vec<f64> {
    let ny = job.y.len();
    let nx = job.x.len();
    let r = job.radius;
    let r2 = r * r;
    let cell = job.step * job.step;
    let mut volumes = vec![0.0; job.points.len().saturating_sub(1)];
    for (i, w) in job.points.windows(2).enumerate() {
        let (p, q) = (w[0], w[1]);
        // The window of the move (± radius), as _ausschnitt_xy.
        let ix0 = left(&job.x, p[0].min(q[0]) - r);
        let ix1 = (left(&job.x, p[0].max(q[0]) + r) + 1).min(nx);
        let a = ix0.max(rows.start);
        let e = ix1.min(rows.end);
        if a >= e {
            continue;
        }
        let iy0 = left(&job.y, p[1].min(q[1]) - r);
        let iy1 = (left(&job.y, p[1].max(q[1]) + r) + 1).min(ny);
        if iy0 >= iy1 {
            continue;
        }
        let lift = if job.ball { r } else { 0.0 };
        let from = [p[0], p[1], p[2] + lift];
        let to = [q[0], q[1], q[2] + lift];
        let d = [to[0] - from[0], to[1] - from[1], to[2] - from[2]];
        let quer2 = d[0] * d[0] + d[1] * d[1];
        let dd = d[0] * d[0] + d[1] * d[1] + d[2] * d[2];
        let mut taken = 0.0;
        for ix in a..e {
            let x = job.x[ix];
            let row = &mut band[(ix - rows.start) * ny..(ix - rows.start + 1) * ny];
            for (iy, h) in row.iter_mut().enumerate().take(iy1).skip(iy0) {
                let y = job.y[iy];
                let low = if job.ball {
                    ball(from, to[2], d, quer2, dd, r2, x, y)
                } else {
                    flat(from, to[2], d, quer2, r2, x, y)
                };
                let new = h.min(job.z_from.max(low));
                taken += *h - new;
                *h = new;
            }
        }
        volumes[i] = taken * cell;
    }
    volumes
}

/// Cuts all moves in order; returns the volume per move, `job.heights` lowered.
pub fn run(job: &mut SweepJob) -> Vec<f64> {
    let nx = job.x.len();
    let ny = job.y.len();
    let moves = job.points.len().saturating_sub(1);
    if nx == 0 || ny == 0 || moves == 0 {
        return vec![0.0; moves];
    }
    let bands = (rayon::current_num_threads() * 4).clamp(1, nx);
    let per = nx.div_ceil(bands);
    let mut heights = std::mem::take(&mut job.heights);
    let parts: Vec<Vec<f64>> = heights
        .par_chunks_mut(per * ny)
        .enumerate()
        .map(|(k, band)| {
            let start = k * per;
            let end = (start + per).min(nx);
            run_band(job, start..end, band)
        })
        .collect();
    job.heights = heights;
    let mut volumes = vec![0.0; moves];
    for part in parts {
        for (v, p) in volumes.iter_mut().zip(part) {
            *v += p;
        }
    }
    volumes
}

#[cfg(test)]
mod tests {
    use super::*;

    fn field(n: usize) -> SweepJob {
        let x: Vec<f64> = (0..n).map(|i| i as f64 * 0.1).collect();
        SweepJob {
            threads: 0,
            y: x.clone(),
            heights: vec![1.0; n * n],
            x,
            z_from: 0.0,
            step: 0.1,
            points: vec![],
            radius: 1.0,
            ball: true,
        }
    }

    #[test]
    fn ball_cuts_a_groove_of_its_shape() {
        let mut job = field(41);
        job.points = vec![[0.0, 2.0, 0.5], [4.0, 2.0, 0.5]];
        let v = run(&mut job);
        // Under the path the tip is at 0.5; 0.6 beside it the ball is 1 − 0.8 = 0.2 higher.
        let at = |ix: usize, iy: usize| job.heights[ix * 41 + iy];
        assert!((at(20, 20) - 0.5).abs() < 1e-12);
        assert!((at(20, 26) - 0.7).abs() < 1e-12);
        assert_eq!(at(20, 40), 1.0);
        assert!(v[0] > 0.0);
    }

    #[test]
    fn bands_do_not_change_the_result() {
        let mut many = field(61);
        many.points = vec![
            [0.5, 0.5, 0.2],
            [5.5, 3.0, 0.4],
            [1.0, 5.5, 0.1],
            [3.0, 3.0, 0.9],
        ];
        let one = SweepJob {
            heights: many.heights.clone(),
            points: many.points.clone(),
            ..field(61)
        };
        let mut h_one = one.heights.clone();
        let v_one = run_band(&one, 0..61, &mut h_one);
        let v_many = run(&mut many);
        assert_eq!(h_one, many.heights);
        for (a, b) in v_one.iter().zip(&v_many) {
            assert!((a - b).abs() < 1e-9, "{a} {b}");
        }
    }

    #[test]
    fn flat_end_stays_on_the_bottom() {
        let mut job = field(41);
        job.ball = false;
        job.z_from = 0.3;
        job.points = vec![[2.0, 2.0, -1.0], [2.0, 2.0, -1.0]];
        run(&mut job);
        assert_eq!(job.heights[20 * 41 + 20], 0.3);
        assert_eq!(job.heights[0], 1.0);
    }
}
