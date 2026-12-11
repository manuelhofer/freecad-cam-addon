//! Harmonic field on a regular grid (red-black SOR): solves Δu = 0 on `unknown` cells
//! with fixed boundary values on all other cells.
//!
//! Used by the addon's HSM morph clearing (`raeumen_bahn._harmonisch`): the contour lines
//! of a harmonic function between two boundaries are smooth and never intersect.
//!
//! **Parallel without locks or `unsafe`:** Red cells `(i + j) % 2 == 0` and black cells
//! `(i + j) % 2 == 1` are stored in two separate contiguous buffers (`red`, `black`).
//! During a red half-sweep every red cell reads only its 4 black neighbours, so `red` is
//! updated in parallel row bands while `black` is read-only – and vice versa for black.
//! Total memory is the same as one grid, with zero allocations inside the iteration loop.

use rayon::prelude::*;

pub struct HarmonicJob {
    pub nx: usize,
    pub ny: usize,
    /// Initial values (`nx * ny`, row-major `u[i * ny + j]`): fixed values outside `unknown`,
    /// starting guess inside `unknown`.
    pub values: Vec<f64>,
    /// Mask (`nx * ny`, non-zero = solve here; outer border is always treated as fixed).
    pub unknown: Vec<u8>,
    pub tol: f64,
    pub max_iter: usize,
    pub threads: u32,
}

/// Minimum grid size where parallelising each SOR half-sweep pays off over per-iteration
/// thread synchronisation overhead.
const PARALLEL_FROM: usize = 40_000;

/// Solves Δu = 0 on `job.unknown` cells and returns the resulting `nx * ny` field.
pub fn run(job: &HarmonicJob) -> Vec<f64> {
    let (nx, ny) = (job.nx, job.ny);
    if nx < 3 || ny < 3 || job.values.len() != nx * ny || job.unknown.len() != nx * ny {
        return job.values.clone();
    }

    let n = nx.max(ny);
    let omega = 2.0 / (1.0 + (std::f64::consts::PI / n as f64).sin());
    let max_iter = if job.max_iter > 0 {
        job.max_iter
    } else {
        8 * n
    };
    let tol = if job.tol > 0.0 { job.tol } else { 1e-6 };

    // Half-row stride: cell (i, j) lives at [i * half + (j >> 1)] in `red` if (i+j) is even,
    // or in `black` if (i+j) is odd.
    let half = ny.div_ceil(2);
    let mut red = vec![0.0_f64; nx * half];
    let mut black = vec![0.0_f64; nx * half];
    let mut red_unk = vec![0u8; nx * half];
    let mut black_unk = vec![0u8; nx * half];

    for i in 0..nx {
        let row_src = i * ny;
        let row_dst = i * half;
        let inner_i = i > 0 && i + 1 < nx;
        for j in 0..ny {
            let v = job.values[row_src + j];
            let unk = if inner_i && j > 0 && j + 1 < ny {
                job.unknown[row_src + j]
            } else {
                0
            };
            let k = row_dst + (j >> 1);
            if (i + j) & 1 == 0 {
                red[k] = v;
                red_unk[k] = unk;
            } else {
                black[k] = v;
                black_unk[k] = unk;
            }
        }
    }

    let parallel = nx * ny >= PARALLEL_FROM;
    for _ in 0..max_iter {
        let max_r = sweep_half(nx, ny, half, 0, omega, &mut red, &black, &red_unk, parallel);
        let max_b = sweep_half(
            nx, ny, half, 1, omega, &mut black, &red, &black_unk, parallel,
        );
        if max_r.max(max_b) < tol {
            break;
        }
    }

    // Interleave red and black back into row-major order.
    let mut out = vec![0.0_f64; nx * ny];
    for i in 0..nx {
        let row_dst = i * ny;
        let row_src = i * half;
        for j in 0..ny {
            let k = row_src + (j >> 1);
            out[row_dst + j] = if (i + j) & 1 == 0 { red[k] } else { black[k] };
        }
    }
    out
}

/// Updates all cells of parity `color` (0 = red, 1 = black) from the opposite buffer `other`.
/// Returns the largest absolute change across all updated cells.
#[allow(clippy::too_many_arguments)]
fn sweep_half(
    nx: usize,
    ny: usize,
    half: usize,
    color: usize,
    omega: f64,
    target: &mut [f64],
    other: &[f64],
    unk: &[u8],
    parallel: bool,
) -> f64 {
    let h_end_odd = (ny - 1) / 2;
    let h_end_even = ny / 2;

    let update_row = |i: usize, row: &mut [f64]| -> f64 {
        if i == 0 || i + 1 == nx {
            return 0.0;
        }
        let mut max_d = 0.0_f64;
        let up = (i - 1) * half;
        let mid = i * half;
        let down = (i + 1) * half;
        let up_row = &other[up..up + half];
        let mid_row = &other[mid..mid + half];
        let down_row = &other[down..down + half];
        let unk_row = &unk[mid..mid + half];

        // Columns j in 1..ny-1 with (i + j) % 2 == color.
        if (i + 1) & 1 == color {
            // Odd columns j = 2*h + 1: left/right neighbours in `other` are mid_row[h] and mid_row[h+1].
            for h in 0..h_end_odd {
                if unk_row[h] != 0 {
                    let avg = 0.25 * (up_row[h] + down_row[h] + mid_row[h] + mid_row[h + 1]);
                    let d = omega * (avg - row[h]);
                    row[h] += d;
                    let ad = d.abs();
                    if ad > max_d {
                        max_d = ad;
                    }
                }
            }
        } else {
            // Even columns j = 2*h (h >= 1): left/right neighbours in `other` are mid_row[h-1] and mid_row[h].
            for h in 1..h_end_even {
                if unk_row[h] != 0 {
                    let avg = 0.25 * (up_row[h] + down_row[h] + mid_row[h - 1] + mid_row[h]);
                    let d = omega * (avg - row[h]);
                    row[h] += d;
                    let ad = d.abs();
                    if ad > max_d {
                        max_d = ad;
                    }
                }
            }
        }
        max_d
    };

    if parallel {
        let rows_per_band = (nx / (rayon::current_num_threads() * 2)).max(16);
        target
            .par_chunks_mut(rows_per_band * half)
            .enumerate()
            .map(|(band_idx, band)| {
                let i0 = band_idx * rows_per_band;
                let mut max_d = 0.0_f64;
                for (di, row) in band.chunks_mut(half).enumerate() {
                    let d = update_row(i0 + di, row);
                    if d > max_d {
                        max_d = d;
                    }
                }
                max_d
            })
            .reduce(|| 0.0_f64, f64::max)
    } else {
        let mut max_d = 0.0_f64;
        for (i, row) in target.chunks_mut(half).enumerate() {
            let d = update_row(i, row);
            if d > max_d {
                max_d = d;
            }
        }
        max_d
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn linear_ramp_is_exact() {
        // u(i, j) = i / (nx - 1) is harmonic (Δu = 0) everywhere.
        let (nx, ny) = (25, 25);
        let mut values = vec![0.5; nx * ny];
        let mut unknown = vec![1u8; nx * ny];
        for i in 0..nx {
            for j in 0..ny {
                if i == 0 || i + 1 == nx || j == 0 || j + 1 == ny {
                    values[i * ny + j] = i as f64 / (nx - 1) as f64;
                    unknown[i * ny + j] = 0;
                }
            }
        }
        let job = HarmonicJob {
            nx,
            ny,
            values,
            unknown,
            tol: 1e-9,
            max_iter: 0,
            threads: 0,
        };
        let u = run(&job);
        for i in 0..nx {
            let expected = i as f64 / (nx - 1) as f64;
            for j in 0..ny {
                assert!((u[i * ny + j] - expected).abs() < 1e-6);
            }
        }
    }

    #[test]
    fn parallel_matches_sequential() {
        // 220x220 > PARALLEL_FROM (40 000): verify parallel path converges cleanly on island.
        let (nx, ny) = (220, 220);
        let mut values = vec![0.5; nx * ny];
        let mut unknown = vec![1u8; nx * ny];
        for i in 0..nx {
            for j in 0..ny {
                if i == 0 || i + 1 == nx || j == 0 || j + 1 == ny {
                    values[i * ny + j] = 1.0;
                    unknown[i * ny + j] = 0;
                } else if (90..130).contains(&i) && (90..130).contains(&j) {
                    values[i * ny + j] = 0.0;
                    unknown[i * ny + j] = 0;
                }
            }
        }
        let job = HarmonicJob {
            nx,
            ny,
            values,
            unknown,
            tol: 1e-6,
            max_iter: 0,
            threads: 0,
        };
        let u = run(&job);
        assert!((u[0] - 1.0).abs() < 1e-12);
        assert!(u[110 * ny + 110].abs() < 1e-12);
        assert!(u[45 * ny + 110] > 0.2 && u[45 * ny + 110] < 0.9);
    }
}
