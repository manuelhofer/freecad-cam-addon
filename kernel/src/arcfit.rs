//! Line and circular-arc fitting of a 3D polyline (`bogenfit.py`).
//!
//! Replaces chains of short G1 segments with as few lines and XY circular arcs (G2/G3) as
//! possible while staying within `tol` mm of every original segment. Scalar port of
//! `camaddon/bogenfit.py` (`_gerade_passt`, `_bogen_passt`, `_weitest`, `stuecke`) without
//! heap allocations inside the inner search loops.
//!
//! Not bit for bit: numpy adds the sums of the circle fit in another order. Measured in
//! `tests/test_kern.py`: the same pieces (end index and kind), the arc centres agree to
//! about 1e-7 mm. A piece that passes or fails `tol` by less than that could in principle
//! come out differently.

use std::f64::consts::PI;

const R_MIN: f64 = 0.2;
const R_MAX: f64 = 1000.0;
const MAX_SWEEP: f64 = 1.5 * PI;
const MIN_PIECES: usize = 3;
const MIN_CHORD: f64 = 0.1;
const FLAT_Z: f64 = 1e-6;

pub struct ArcFitJob {
    pub points: Vec<[f64; 3]>,
    pub tol: f64,
}

/// One fitted piece ending at `points[end]`:
/// `kind == 0.0` for a line (`mx = my = 0.0`), `kind == -1.0` for CW arc (G2), `kind == 1.0` for CCW arc (G3).
pub type Piece = [f64; 4];

fn line_fits(p: &[[f64; 3]], i: usize, j: usize, tol: f64) -> bool {
    if j <= i + 1 {
        return true;
    }
    let a = p[i];
    let b = p[j];
    let d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]];
    let l2 = d[0] * d[0] + d[1] * d[1] + d[2] * d[2];
    let tol2 = tol * tol;
    if l2 < 1e-18 {
        for pt in &p[i + 1..j] {
            let qx = pt[0] - a[0];
            let qy = pt[1] - a[1];
            let qz = pt[2] - a[2];
            if qx * qx + qy * qy + qz * qz > tol2 {
                return false;
            }
        }
        return true;
    }
    let inv_l2 = 1.0 / l2;
    let mut prev_t = f64::NEG_INFINITY;
    for (idx, pt) in p[i + 1..j].iter().enumerate() {
        let qx = pt[0] - a[0];
        let qy = pt[1] - a[1];
        let qz = pt[2] - a[2];
        let t = (qx * d[0] + qy * d[1] + qz * d[2]) * inv_l2;
        if idx == 0 && t < -1e-9 {
            return false;
        }
        if idx > 0 && t - prev_t < -1e-9 {
            return false;
        }
        prev_t = t;
        let lx = qx - t * d[0];
        let ly = qy - t * d[1];
        let lz = qz - t * d[2];
        if lx * lx + ly * ly + lz * lz > tol2 {
            return false;
        }
    }
    prev_t <= 1.0 + 1e-9
}

#[inline]
fn circle_3pts(a: [f64; 2], m: [f64; 2], b: [f64; 2]) -> Option<[f64; 2]> {
    let (ax, ay) = (a[0], a[1]);
    let (bx, by) = (m[0], m[1]);
    let (cx, cy) = (b[0], b[1]);
    let d = 2.0 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by));
    if d.abs() < 1e-12 {
        return None;
    }
    let a2 = ax * ax + ay * ay;
    let b2 = bx * bx + by * by;
    let c2 = cx * cx + cy * cy;
    Some([
        (a2 * (by - cy) + b2 * (cy - ay) + c2 * (ay - by)) / d,
        (a2 * (cx - bx) + b2 * (ax - cx) + c2 * (bx - ax)) / d,
    ])
}

/// Returns `Some((mx, my, clockwise))` if a single XY circular arc from `p[i]` to `p[j]`
/// stays within `tol` of all original segments in `p[i..=j]`.
fn arc_fits(p: &[[f64; 3]], i: usize, j: usize, tol: f64) -> Option<(f64, f64, bool)> {
    if j - i < MIN_PIECES {
        return None;
    }
    let slice = &p[i..=j];
    let z0 = slice[0][2];
    for pt in &slice[1..] {
        if (pt[2] - z0).abs() > FLAT_Z {
            return None;
        }
    }
    let a = [slice[0][0], slice[0][1]];
    let b = [slice[slice.len() - 1][0], slice[slice.len() - 1][1]];
    let dx_ab = b[0] - a[0];
    let dy_ab = b[1] - a[1];
    let chord = dx_ab.hypot(dy_ab);
    if chord < MIN_CHORD {
        return None;
    }
    let mid_pt = slice[slice.len() / 2];
    let init_c = circle_3pts(a, [mid_pt[0], mid_pt[1]], b)?;

    // Slide the centre along the perpendicular bisector of a-b (3 Gauss-Newton steps).
    let m0 = [0.5 * (a[0] + b[0]), 0.5 * (a[1] + b[1])];
    let n = [-dy_ab / chord, dx_ab / chord];
    let mut t = (init_c[0] - m0[0]) * n[0] + (init_c[1] - m0[1]) * n[1];

    for _ in 0..3 {
        let dt = 1e-3 * t.abs().max(1.0);
        let c0 = [m0[0] + t * n[0], m0[1] + t * n[1]];
        let r0 = (a[0] - c0[0]).hypot(a[1] - c0[1]);
        let c1 = [m0[0] + (t + dt) * n[0], m0[1] + (t + dt) * n[1]];
        let r1 = (a[0] - c1[0]).hypot(a[1] - c1[1]);
        let inv_dt = 1.0 / dt;
        let mut gg = 0.0_f64;
        let mut gd = 0.0_f64;
        for pt in slice {
            let d0 = (pt[0] - c0[0]).hypot(pt[1] - c0[1]) - r0;
            let d1 = (pt[0] - c1[0]).hypot(pt[1] - c1[1]) - r1;
            let g = (d1 - d0) * inv_dt;
            gg += g * g;
            gd += g * d0;
        }
        if gg < 1e-18 {
            break;
        }
        t -= gd / gg;
    }

    let c = [m0[0] + t * n[0], m0[1] + t * n[1]];
    let r = (a[0] - c[0]).hypot(a[1] - c[1]);
    if !(R_MIN..=R_MAX).contains(&r) {
        return None;
    }
    // Check all vertices against the circle.
    for pt in slice {
        if ((pt[0] - c[0]).hypot(pt[1] - c[1]) - r).abs() > tol {
            return None;
        }
    }
    // Check the closest point on every original segment to the centre.
    for w in slice.windows(2) {
        let vx = w[0][0];
        let vy = w[0][1];
        let sx = w[1][0] - vx;
        let sy = w[1][1] - vy;
        let l2 = (sx * sx + sy * sy).max(1e-18);
        let s = (((c[0] - vx) * sx + (c[1] - vy) * sy) / l2).clamp(0.0, 1.0);
        let fx = vx + sx * s;
        let fy = vy + sy * s;
        if ((fx - c[0]).hypot(fy - c[1]) - r).abs() > tol {
            return None;
        }
    }
    // Unwrap angles around `c` on the fly (tracking integer 2*pi wraps like np.unwrap so
    // rounding errors never accumulate over long chains) and check sweep + monotonicity.
    let a0 = (slice[0][1] - c[1]).atan2(slice[0][0] - c[0]);
    let mut prev_raw = a0;
    let mut turns: i64 = 0;
    let mut min_step = f64::INFINITY;
    let mut max_step = f64::NEG_INFINITY;
    for pt in &slice[1..] {
        let raw = (pt[1] - c[1]).atan2(pt[0] - c[0]);
        let mut da = raw - prev_raw;
        if da > PI {
            da -= 2.0 * PI;
            turns -= 1;
        } else if da < -PI {
            da += 2.0 * PI;
            turns += 1;
        }
        prev_raw = raw;
        if da < min_step {
            min_step = da;
        }
        if da > max_step {
            max_step = da;
        }
    }
    let total = (prev_raw - a0) + (turns as f64) * (2.0 * PI);
    if total.abs() > MAX_SWEEP || total.abs() < 1e-9 {
        return None;
    }
    if total > 0.0 {
        if min_step < -1e-9 {
            return None;
        }
    } else if max_step > 1e-9 {
        return None;
    }
    Some((c[0], c[1], total < 0.0))
}

fn farthest<F: FnMut(usize) -> bool>(mut fits: F, i: usize, n: usize) -> usize {
    let mut good = i + 1;
    let mut step = 1usize;
    let mut bad = loop {
        let j = (good + step).min(n - 1);
        if j == good {
            return good;
        }
        if !fits(j) {
            break j;
        }
        good = j;
        step *= 2;
    };
    while bad - good > 1 {
        let mid = (good + bad) / 2;
        if fits(mid) {
            good = mid;
        } else {
            bad = mid;
        }
    }
    good
}

/// Fits lines and XY circular arcs to `job.points` within `job.tol`.
pub fn run(job: &ArcFitJob) -> Vec<Piece> {
    let p = &job.points;
    let n = p.len();
    let tol = job.tol;
    if n < 2 || !(tol > 0.0) || !tol.is_finite() {
        return Vec::new();
    }
    let mut out = Vec::with_capacity(n / 4 + 1);
    let mut i = 0usize;
    while i < n - 1 {
        let j_line = farthest(|j| line_fits(p, i, j, tol), i, n);
        let mut best_arc: Option<(usize, (f64, f64, bool))> = None;
        let j_arc = farthest(
            |j| {
                if j - i < MIN_PIECES {
                    return true;
                }
                if let Some(arc) = arc_fits(p, i, j, tol) {
                    if best_arc.is_none_or(|(prev_j, _)| j > prev_j) {
                        best_arc = Some((j, arc));
                    }
                    true
                } else {
                    false
                }
            },
            i,
            n,
        );
        if j_arc > j_line {
            if let Some((bj, (mx, my, cw))) = best_arc {
                if bj == j_arc {
                    out.push([j_arc as f64, if cw { -1.0 } else { 1.0 }, mx, my]);
                    i = j_arc;
                    continue;
                }
            }
        }
        out.push([j_line as f64, 0.0, 0.0, 0.0]);
        i = j_line;
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn circle_becomes_two_arcs() {
        // 100 points on a radius-10 circle: MAX_SWEEP = 1.5*pi -> 2 CCW arcs.
        let pts: Vec<[f64; 3]> = (0..=100)
            .map(|k| {
                let a = 2.0 * PI * k as f64 / 100.0;
                [10.0 * a.cos(), 10.0 * a.sin(), -2.0]
            })
            .collect();
        let pieces = run(&ArcFitJob {
            points: pts,
            tol: 0.005,
        });
        assert_eq!(pieces.len(), 2);
        assert_eq!(pieces[0][1], 1.0); // CCW
        assert_eq!(pieces[1][1], 1.0);
        assert!(pieces[0][2].abs() < 1e-6 && pieces[0][3].abs() < 1e-6);
        assert_eq!(pieces.last().unwrap()[0] as usize, 100);
    }

    #[test]
    fn straight_chain_becomes_one_line() {
        let pts: Vec<[f64; 3]> = (0..50).map(|k| [k as f64 * 0.5, 1.0, -3.0]).collect();
        let pieces = run(&ArcFitJob {
            points: pts,
            tol: 0.005,
        });
        assert_eq!(pieces.len(), 1);
        assert_eq!(pieces[0][0] as usize, 49);
        assert_eq!(pieces[0][1], 0.0);
    }
}
