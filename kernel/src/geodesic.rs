//! 2D octagonal geodesic distance field on a regular grid with obstacles.
//!
//! Used by the addon's clearing strategies (`raeumen_bahn._geodaetisch`): computes the shortest
//! path through `free` cells (orthogonal step `step`, diagonal step `sqrt(2) * step`) from
//! initial seed distances `start` (`+infinity` = not a seed). Cells where `free == 0` remain
//! `+infinity` and block paths.
//!
//! Zero allocations inside the sweep loop, early exit when a round changes no cell.

/// Default maximum number of forward+backward sweep rounds (matches `GEODAETISCH_UMLAEUFE`).
const DEFAULT_ROUNDS: usize = 16;

pub struct GeodesicJob {
    pub nx: usize,
    pub ny: usize,
    pub step: f64,
    /// Initial distances (`nx * ny`, row-major `start[i * ny + j]`; `+infinity` = not a seed).
    pub start: Vec<f64>,
    /// Free mask (`nx * ny`, non-zero = passable, 0 = obstacle).
    pub free: Vec<u8>,
    pub rounds: usize,
}

/// Computes the 2D octagonal geodesic distance field (`nx * ny`, row-major).
pub fn run(job: &GeodesicJob) -> Vec<f64> {
    let (nx, ny) = (job.nx, job.ny);
    let cells = nx.saturating_mul(ny);
    if nx == 0 || ny == 0 || job.start.len() != cells || job.free.len() != cells {
        return Vec::new();
    }

    let mut g: Vec<f64> = job
        .start
        .iter()
        .zip(&job.free)
        .map(|(&v, &f)| if f != 0 { v } else { f64::INFINITY })
        .collect();

    let s = job.step;
    let sd = s * std::f64::consts::SQRT_2;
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
                let row = i * ny;
                if step_i > 0 {
                    let prev_row = ((i as isize - dir) as usize) * ny;
                    for j in 0..ny {
                        if job.free[row + j] == 0 {
                            continue;
                        }
                        let mut best = g[row + j];
                        let p0 = g[prev_row + j];
                        if p0.is_finite() {
                            let c = p0 + s;
                            if c < best {
                                best = c;
                            }
                        }
                        if j > 0 {
                            let pl = g[prev_row + j - 1];
                            if pl.is_finite() {
                                let c = pl + sd;
                                if c < best {
                                    best = c;
                                }
                            }
                        }
                        if j + 1 < ny {
                            let pr = g[prev_row + j + 1];
                            if pr.is_finite() {
                                let c = pr + sd;
                                if c < best {
                                    best = c;
                                }
                            }
                        }
                        if best < g[row + j] {
                            g[row + j] = best;
                            changed = true;
                        }
                    }
                }
                // Along-row forward pass.
                for j in 1..ny {
                    if job.free[row + j] != 0 {
                        let prev = g[row + j - 1];
                        if prev.is_finite() {
                            let c = prev + s;
                            if c < g[row + j] {
                                g[row + j] = c;
                                changed = true;
                            }
                        }
                    }
                }
                // Along-row backward pass.
                for j in (0..ny.saturating_sub(1)).rev() {
                    if job.free[row + j] != 0 {
                        let next = g[row + j + 1];
                        if next.is_finite() {
                            let c = next + s;
                            if c < g[row + j] {
                                g[row + j] = c;
                                changed = true;
                            }
                        }
                    }
                }
            }
        }
        if !changed {
            break;
        }
    }

    g
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn goes_around_wall() {
        // 11x11 grid with a vertical wall at i=5, j=0..8 (opening at j=9, 10).
        let (nx, ny) = (11, 11);
        let mut start = vec![f64::INFINITY; nx * ny];
        let mut free = vec![1u8; nx * ny];
        start[0] = 0.0;
        for j in 0..9 {
            free[5 * ny + j] = 0;
        }
        let job = GeodesicJob {
            nx,
            ny,
            step: 1.0,
            start,
            free,
            rounds: 0,
        };
        let g = run(&job);
        assert!(g[5 * ny + 2].is_infinite());
        // Must go around j=9: significantly longer than straight 10.0.
        assert!(g[10 * ny] > 15.0 && g[10 * ny].is_finite());
    }
}
