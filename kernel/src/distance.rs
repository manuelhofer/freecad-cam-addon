//! 3D surface distance field on a regular grid (16-direction chamfer sweep).
//!
//! Used by the addon's equidistant 3D finishing (`schlichten3d_bahn._abstandsfeld`): computes
//! the shortest distance along the tool-envelope surface `z(x, y)` from outside `mask` to every
//! cell inside `mask`, measuring steps in 3D `(dx, dy, dz)` across the 16 knight/king
//! directions (at most 2.7 % longer than true Euclidean geodesic distance).
//!
//! Zero allocations inside the sweep loop, early exit when a round changes no cell, and
//! skips `sqrt` whenever a neighbour is still at `+infinity`.

/// Default maximum number of forward+backward sweep rounds (matches `ABSTAND_RUNDEN`).
const DEFAULT_ROUNDS: usize = 12;

pub struct SurfaceDistanceJob {
    pub nx: usize,
    pub ny: usize,
    pub sx: f64,
    pub sy: f64,
    /// Surface heights (`nx * ny`, row-major `z[i * ny + j]`); non-finite means flat (`dz = 0`).
    pub z: Vec<f64>,
    /// Mask (`nx * ny`, non-zero = inside region to measure, 0 = seed at distance 0).
    pub mask: Vec<u8>,
    pub rounds: usize,
}

#[inline]
fn step_len(z1: f64, z2: f64, base_sq: f64) -> f64 {
    let dz = if z1.is_finite() && z2.is_finite() {
        z2 - z1
    } else {
        0.0
    };
    (base_sq + dz * dz).sqrt()
}

/// Computes the 3D surface distance field (`nx * ny`, row-major).
pub fn run(job: &SurfaceDistanceJob) -> Vec<f64> {
    let (nx, ny) = (job.nx, job.ny);
    let cells = nx.saturating_mul(ny);
    if nx == 0 || ny == 0 || job.z.len() != cells || job.mask.len() != cells {
        return Vec::new();
    }

    let mut d: Vec<f64> = job
        .mask
        .iter()
        .map(|&m| if m != 0 { f64::INFINITY } else { 0.0 })
        .collect();

    let (sx, sy) = (job.sx, job.sy);
    let sy_sq = sy * sy;
    // Along-row step lengths: along[i * ny + j] = distance from (i, j-1) to (i, j) for j >= 1.
    let mut along = vec![0.0_f64; cells];
    for i in 0..nx {
        let row = i * ny;
        for j in 1..ny {
            along[row + j] = step_len(job.z[row + j - 1], job.z[row + j], sy_sq);
        }
    }

    // 7 cross-row offsets (di > 0, dj in -2..=2) with precomputed horizontal squared distance.
    let offsets: [(isize, isize, f64); 7] = [
        (1, 0, sx * sx),
        (1, 1, sx * sx + sy * sy),
        (1, -1, sx * sx + sy * sy),
        (1, 2, sx * sx + 4.0 * sy * sy),
        (1, -2, sx * sx + 4.0 * sy * sy),
        (2, 1, 4.0 * sx * sx + sy * sy),
        (2, -1, 4.0 * sx * sx + sy * sy),
    ];

    let rounds = if job.rounds > 0 {
        job.rounds
    } else {
        DEFAULT_ROUNDS
    };

    for _ in 0..rounds {
        let mut changed = false;
        for dir in [1_isize, -1_isize] {
            for step_i in 0..nx {
                let i = if dir == 1 { step_i } else { nx - 1 - step_i };
                let row_i = i * ny;

                // Cross-row relaxations from already-swept rows.
                for &(di, dj, base_sq) in &offsets {
                    let k_signed = i as isize - dir * di;
                    if k_signed < 0 || k_signed >= nx as isize {
                        continue;
                    }
                    let row_k = (k_signed as usize) * ny;
                    let (j_start, j_end) = if dj >= 0 {
                        (0, ny.saturating_sub(dj as usize))
                    } else {
                        ((-dj) as usize, ny)
                    };
                    for j in j_start..j_end {
                        let q = (j as isize + dj) as usize;
                        let src = d[row_k + q];
                        if !src.is_finite() {
                            continue;
                        }
                        let cand = src + step_len(job.z[row_i + j], job.z[row_k + q], base_sq);
                        if cand < d[row_i + j] {
                            d[row_i + j] = cand;
                            changed = true;
                        }
                    }
                }

                // Along-row forward pass.
                for j in 1..ny {
                    let prev = d[row_i + j - 1];
                    if prev.is_finite() {
                        let cand = prev + along[row_i + j];
                        if cand < d[row_i + j] {
                            d[row_i + j] = cand;
                            changed = true;
                        }
                    }
                }
                // Along-row backward pass.
                for j in (0..ny.saturating_sub(1)).rev() {
                    let next = d[row_i + j + 1];
                    if next.is_finite() {
                        let cand = next + along[row_i + j + 1];
                        if cand < d[row_i + j] {
                            d[row_i + j] = cand;
                            changed = true;
                        }
                    }
                }
            }
        }
        if !changed {
            break;
        }
    }

    d
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn flat_square_distance_matches_geometry() {
        let (nx, ny) = (21, 21);
        let z = vec![0.0; nx * ny];
        let mut mask = vec![1u8; nx * ny];
        for i in 0..nx {
            for j in 0..ny {
                if i == 0 || i + 1 == nx || j == 0 || j + 1 == ny {
                    mask[i * ny + j] = 0;
                }
            }
        }
        let job = SurfaceDistanceJob {
            nx,
            ny,
            sx: 0.5,
            sy: 0.5,
            z,
            mask,
            rounds: 0,
        };
        let d = run(&job);
        // Centre (10, 10) is 10 cells * 0.5 mm = 5.0 mm from the border.
        assert!((d[10 * ny + 10] - 5.0).abs() < 1e-12);
        assert!(d[0].abs() < 1e-12);
    }

    #[test]
    fn sloped_surface_uses_3d_length() {
        // Plane z = x (45 deg slope): distance along x is sqrt(2) * dx.
        let (nx, ny) = (11, 5);
        let mut z = vec![0.0; nx * ny];
        let mut mask = vec![1u8; nx * ny];
        for i in 0..nx {
            for j in 0..ny {
                z[i * ny + j] = i as f64;
                if i == 0 {
                    mask[i * ny + j] = 0;
                }
            }
        }
        let job = SurfaceDistanceJob {
            nx,
            ny,
            sx: 1.0,
            sy: 1.0,
            z,
            mask,
            rounds: 0,
        };
        let d = run(&job);
        let expected = 10.0 * std::f64::consts::SQRT_2;
        assert!((d[10 * ny + 2] - expected).abs() < 1e-12);
    }
}
