//! Tilted-tool stock removal on a regular height field (5-axis / 3+2 simulation).
//!
//! Used by the addon's tilted-tool preview (`schraeg_abtrag._abtragen`): sweeps a tilted
//! cylindrical or ball-end cutter along linear moves `(p0, a0) -> (p1, a1)` and updates the
//! height field `h[i * ny + j]` with the lowest z reached by the cutter over each cell.
//!
//! **Parallel without locks or `unsafe`:** The sub-step poses are expanded into a flat
//! `Vec<Pose>` with their XY bounding boxes, a block of at most `stock::BLOCK` at a time. For
//! each block the height field is split into coarse X row bands (`par_chunks_mut`) processed
//! in parallel on all cores, without heap allocations in the inner loop. The minimum per
//! cell does not depend on the order, so the blocks give the same field as all poses at
//! once – only the memory stays small.
//!
//! A request may ask for at most `stock::MAX_SUBSTEPS` poses in total; beyond that `run`
//! returns an error and leaves the field as it was.

use crate::stock::{check_substeps, substeps_of, BLOCK};
use rayon::prelude::*;

pub struct TiltedStockJob {
    pub x: Vec<f64>,
    pub y: Vec<f64>,
    /// Current heights (`x.len() * y.len()`, row-major `h[i * ny + j]`), updated in place.
    pub heights: Vec<f64>,
    pub z_min: f64,
    /// Maximum tip / flute-end travel per sub-step in mm (e.g. `restmaterial.TEILSCHRITT`).
    pub substep: f64,
    pub radius: f64,
    pub length: f64,
    pub ball: bool,
    /// Move start/end tip positions and unit tool axes (pointing from tip toward spindle, z > 0).
    pub p0: Vec<[f64; 3]>,
    pub p1: Vec<[f64; 3]>,
    pub a0: Vec<[f64; 3]>,
    pub a1: Vec<[f64; 3]>,
    pub threads: u32,
}

#[derive(Clone, Copy)]
struct Pose {
    foot: [f64; 3],
    axis: [f64; 3],
    cyl_len: f64,
    x_lo: f64,
    x_hi: f64,
    y_lo: f64,
    y_hi: f64,
    /// Precomputed `1.0 - dz * dz` and `inv_dz = 1.0 / dz` for cylinder evaluation.
    a_quad: f64,
    inv_dz: f64,
    inv_2a: f64,
}

#[inline]
fn cylinder_z(xv: f64, yv: f64, pose: &Pose, r_sq: f64) -> f64 {
    let wx = xv - pose.foot[0];
    let wy = yv - pose.foot[1];
    let s0 = wx * pose.axis[0] + wy * pose.axis[1];
    let von = -s0 * pose.inv_dz;
    let quer = wx * wx + wy * wy - s0 * s0 - r_sq;
    if pose.a_quad < 1e-12 {
        return if quer <= 0.0 {
            pose.foot[2] + von
        } else {
            f64::INFINITY
        };
    }
    let b = -2.0 * pose.axis[2] * s0;
    let disc = b * b - 4.0 * pose.a_quad * quer;
    if disc < 0.0 {
        return f64::INFINITY;
    }
    let root = disc.sqrt();
    let bis = (pose.cyl_len - s0) * pose.inv_dz;
    let unten = ((-b - root) * pose.inv_2a).max(von);
    let oben = ((-b + root) * pose.inv_2a).min(bis);
    if unten <= oben {
        pose.foot[2] + unten
    } else {
        f64::INFINITY
    }
}

/// The way that decides the number of sub-steps of move `m`: the travel of the tip or of
/// the far end of the flutes (`length` times the angle between the two axes), whichever
/// is longer – as `schraeg_abtrag._schraeg` in the addon.
fn way(job: &TiltedStockJob, m: usize) -> f64 {
    let (a, b, da, db) = (job.p0[m], job.p1[m], job.a0[m], job.a1[m]);
    let dot = (da[0] * db[0] + da[1] * db[1] + da[2] * db[2]).clamp(-1.0, 1.0);
    let angle = dot.acos();
    let dist = ((b[0] - a[0]).powi(2) + (b[1] - a[1]).powi(2) + (b[2] - a[2]).powi(2)).sqrt();
    dist.max(job.length * angle)
}

/// Applies all tilted moves in `job` to `job.heights` in place. An error (and an untouched
/// field) when the moves ask for more than `stock::MAX_SUBSTEPS` poses.
pub fn run(job: &mut TiltedStockJob) -> Result<(), String> {
    run_in_blocks(job, BLOCK)
}

/// `run` with the size of the blocks given (the self-test checks that it does not matter).
fn run_in_blocks(job: &mut TiltedStockJob, block: usize) -> Result<(), String> {
    let nx = job.x.len();
    let ny = job.y.len();
    let n_moves = job.p0.len();
    if nx == 0
        || ny == 0
        || n_moves == 0
        || job.heights.len() != nx * ny
        || job.p1.len() != n_moves
        || job.a0.len() != n_moves
        || job.a1.len() != n_moves
        || !(job.substep > 0.0)
        || !(job.radius > 0.0)
        || !(job.length >= 0.0)
    {
        return Ok(());
    }
    check_substeps((0..n_moves).map(|m| substeps_of(way(job, m), job.substep)))?;

    let radius = job.radius;
    let r_sq = radius * radius;
    let length = job.length;
    let ball = job.ball;
    let substep = job.substep;
    let z_min = job.z_min;
    let x_grid_min = job.x[0];
    let x_grid_max = job.x[nx - 1];
    let y_grid_min = job.y[0];
    let y_grid_max = job.y[ny - 1];

    let grid = Grid {
        x: &job.x,
        y: &job.y,
        ball,
        r_sq,
        z_min,
    };

    // Expand the moves into discrete poses with XY bounding boxes, block by block.
    let mut poses = Vec::new();
    for m in 0..n_moves {
        let a = job.p0[m];
        let b = job.p1[m];
        let da = job.a0[m];
        let db = job.a1[m];
        let steps = substeps_of(way(job, m), substep) as usize;
        let inv_steps = 1.0 / steps as f64;
        for s in 1..=steps {
            let t = s as f64 * inv_steps;
            let tip = [
                a[0] + t * (b[0] - a[0]),
                a[1] + t * (b[1] - a[1]),
                a[2] + t * (b[2] - a[2]),
            ];
            let ax = da[0] + t * (db[0] - da[0]);
            let ay = da[1] + t * (db[1] - da[1]);
            let az = da[2] + t * (db[2] - da[2]);
            let norm = (ax * ax + ay * ay + az * az).sqrt();
            if !(norm > 1e-12) {
                continue;
            }
            let axis = [ax / norm, ay / norm, az / norm];
            if !(axis[2] > 1e-9) {
                continue;
            }
            let end = [
                tip[0] + length * axis[0],
                tip[1] + length * axis[1],
                tip[2] + length * axis[2],
            ];
            let x_lo = tip[0].min(end[0]) - radius;
            let x_hi = tip[0].max(end[0]) + radius;
            let y_lo = tip[1].min(end[1]) - radius;
            let y_hi = tip[1].max(end[1]) + radius;
            if x_hi < x_grid_min || x_lo > x_grid_max || y_hi < y_grid_min || y_lo > y_grid_max {
                continue;
            }
            let (foot, cyl_len) = if ball {
                (
                    [
                        tip[0] + radius * axis[0],
                        tip[1] + radius * axis[1],
                        tip[2] + radius * axis[2],
                    ],
                    (length - radius).max(0.0),
                )
            } else {
                (tip, length)
            };
            let a_quad = 1.0 - axis[2] * axis[2];
            let inv_dz = 1.0 / axis[2];
            let inv_2a = if a_quad >= 1e-12 { 0.5 / a_quad } else { 0.0 };
            poses.push(Pose {
                foot,
                axis,
                cyl_len,
                x_lo,
                x_hi,
                y_lo,
                y_hi,
                a_quad,
                inv_dz,
                inv_2a,
            });
            if poses.len() >= block {
                press(&mut job.heights, &poses, &grid);
                poses.clear();
            }
        }
    }
    press(&mut job.heights, &poses, &grid);
    Ok(())
}

/// What `press` needs to know about the field and the tool.
struct Grid<'a> {
    x: &'a [f64],
    y: &'a [f64],
    ball: bool,
    r_sq: f64,
    z_min: f64,
}

/// Presses one block of poses into the field: bands of rows, one band per thread.
fn press(heights: &mut [f64], poses: &[Pose], grid: &Grid) {
    if poses.is_empty() {
        return;
    }
    let (x, y, ball, r_sq, z_min) = (grid.x, grid.y, grid.ball, grid.r_sq, grid.z_min);
    let (nx, ny) = (x.len(), y.len());
    let parallel = nx >= 32 && poses.len() >= 16;
    let rows_per_band = if parallel {
        (nx / (rayon::current_num_threads() * 2)).max(8)
    } else {
        nx
    };

    let apply_band = |band_idx: usize, band: &mut [f64]| {
        let i0 = band_idx * rows_per_band;
        let band_rows = band.len() / ny;
        let i1 = i0 + band_rows;
        let bx_lo = x[i0];
        let bx_hi = x[i1 - 1];
        let x_band = &x[i0..i1];

        for pose in poses {
            if pose.x_hi < bx_lo || pose.x_lo > bx_hi {
                continue;
            }
            let ix_start = x_band.partition_point(|&v| v < pose.x_lo);
            let ix_stop = x_band.partition_point(|&v| v <= pose.x_hi);
            if ix_start >= ix_stop {
                continue;
            }
            let iy_start = y.partition_point(|&v| v < pose.y_lo);
            let iy_stop = y.partition_point(|&v| v <= pose.y_hi);
            if iy_start >= iy_stop {
                continue;
            }
            for di in ix_start..ix_stop {
                let xv = x_band[di];
                let row = &mut band[di * ny..(di + 1) * ny];
                if ball {
                    let dx_m = xv - pose.foot[0];
                    let dx_m2 = dx_m * dx_m;
                    for j in iy_start..iy_stop {
                        let yv = y[j];
                        let dy_m = yv - pose.foot[1];
                        let r2 = dx_m2 + dy_m * dy_m;
                        let unten = if r2 <= r_sq {
                            pose.foot[2] - (r_sq - r2).max(0.0).sqrt()
                        } else {
                            f64::INFINITY
                        };
                        let schaft = cylinder_z(xv, yv, pose, r_sq);
                        let z = unten.min(schaft);
                        if z.is_finite() {
                            let clamped = z.max(z_min);
                            if clamped < row[j] {
                                row[j] = clamped;
                            }
                        }
                    }
                } else {
                    for j in iy_start..iy_stop {
                        let z = cylinder_z(xv, y[j], pose, r_sq);
                        if z.is_finite() {
                            let clamped = z.max(z_min);
                            if clamped < row[j] {
                                row[j] = clamped;
                            }
                        }
                    }
                }
            }
        }
    };

    if parallel {
        heights
            .par_chunks_mut(rows_per_band * ny)
            .enumerate()
            .for_each(|(band_idx, band)| apply_band(band_idx, band));
    } else {
        apply_band(0, heights);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn tilted_cylinder_and_ball_cut_groove() {
        let x: Vec<f64> = (0..61).map(|i| i as f64 * 0.5).collect();
        let y: Vec<f64> = (0..61).map(|i| i as f64 * 0.5).collect();
        let tilt = 0.4_f64;
        let axis = [tilt.sin(), 0.0, tilt.cos()];

        for ball in [false, true] {
            let mut job = TiltedStockJob {
                x: x.clone(),
                y: y.clone(),
                heights: vec![30.0; x.len() * y.len()],
                z_min: 0.0,
                substep: 0.25,
                radius: 4.0,
                length: 20.0,
                ball,
                p0: vec![[10.0, 15.0, 10.0]],
                p1: vec![[20.0, 15.0, 10.0]],
                a0: vec![axis],
                a1: vec![axis],
                threads: 0,
            };
            run(&mut job).unwrap();
            // At the centre of the move (15.0, 15.0): a tilted flat cylinder dips by r * sin(tilt)
            // below the tip; a ball cutter dips by r * (1 - cos(tilt)).
            let centre = job.heights[30 * y.len() + 30];
            let expected_low = if ball {
                10.0 - 4.0 * (1.0 - tilt.cos())
            } else {
                10.0 - 4.0 * tilt.sin()
            };
            assert!(
                centre >= expected_low - 0.05 && centre <= 10.05,
                "ball={ball} centre={centre} expected_low={expected_low}"
            );
            // Far from the move (0.0, 0.0), stock must remain untouched at 30 mm.
            assert!((job.heights[0] - 30.0).abs() < 1e-12);
        }
    }

    #[test]
    fn broken_request_is_refused_and_blocks_change_nothing() {
        let x: Vec<f64> = (0..41).map(|i| i as f64 * 0.5).collect();
        let axis = [0.3_f64.sin(), 0.0, 0.3_f64.cos()];
        let job = |substep: f64, to: f64| TiltedStockJob {
            x: x.clone(),
            y: x.clone(),
            heights: vec![30.0; x.len() * x.len()],
            z_min: 0.0,
            substep,
            radius: 3.0,
            length: 12.0,
            ball: true,
            p0: vec![[2.0, 10.0, 8.0]],
            p1: vec![[to, 10.0, 8.0]],
            a0: vec![axis],
            a1: vec![axis],
            threads: 0,
        };
        // A sub-step of 1e-300 or a move to 1e300: an error, the field as it was.
        for mut broken in [job(1e-300, 18.0), job(0.25, 1e300)] {
            assert!(run(&mut broken).is_err());
            assert!(broken.heights.iter().all(|&h| h == 30.0));
        }
        // Small blocks give exactly the field of one block.
        let mut whole = job(0.25, 18.0);
        run(&mut whole).unwrap();
        let mut pieces = job(0.25, 18.0);
        run_in_blocks(&mut pieces, 7).unwrap();
        assert!(whole.heights.iter().any(|&h| h < 30.0));
        assert_eq!(whole.heights, pieces.heights);
    }
}
