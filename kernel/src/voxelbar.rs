//! A bar as voxels, cut along tool moves around the rotary axis – an independent check
//! of the 4-axis paths: how much does each move remove? This is the addon's
//! `voxelstange.Voxelstange` (`_fahre_selbst`, `_stellung`), move for move with the same
//! sub-steps, cells and comparisons, so both give the same numbers.
//!
//! The bar: `na` slices along the axis × `ny` × `ny` cells across, `material[i, j, k]`
//! true where stock is. A move goes from one tool position to the next: (a along the bar,
//! x the tip's distance from the axis, q sideways, ψ the direction in degrees). It is
//! walked in sub-steps of at most half a voxel; at each sub-step the tool removes every
//! voxel whose centre lies inside it: a flat end mill (a cylinder of radius r along its
//! axis, from the tip outwards) or a ball with shank (sphere of radius r at r above the
//! tip, plus the cylinder).
//!
//! The count per move depends on what the moves before it removed – but only in the same
//! slice. So the bar is shared out in bands of slices: every thread runs all moves in order on
//! its own band, and the counts, whole numbers, add up to the same sums whoever is first. They
//! go into one shared list, once per move and band; nothing is copied per thread.

use crate::stock::{check_substeps, substeps_of};
use rayon::prelude::*;
use std::sync::atomic::{AtomicI64, Ordering};

pub struct VoxelBarJob {
    pub radius: f64,
    pub a_from: f64,
    pub h: f64,
    pub na: usize,
    pub ny: usize,
    /// `na * ny * ny` cells, index `(i * ny + j) * ny + k`.
    pub material: Vec<u8>,
    /// Tool positions as (a, x, q, ψ in degrees).
    pub moves: Vec<[f64; 4]>,
    pub tool_radius: f64,
    pub ball: bool,
}

/// Whole slices of the bar: `material` begins with slice `first`.
struct Band<'a> {
    material: &'a mut [u8],
    first: usize,
    slices: usize,
}

/// Removes what the tool touches at one position in this band; returns the number of voxels.
fn position(job: &VoxelBarJob, band: &mut Band, a: f64, x: f64, psi: f64, q: f64) -> i64 {
    let (h, rad, r) = (job.h, job.radius, job.tool_radius);
    if x >= rad {
        return 0;
    }
    // Python's int() truncates towards zero; `as i64` does the same.
    let i0 = (band.first as i64).max(((a - r - job.a_from) / h) as i64);
    let i1 = ((band.first + band.slices) as i64)
        .min((((a + r - job.a_from) / h) as i64).saturating_add(1));
    if i0 >= i1 {
        return 0;
    }
    let (s, c) = psi.sin_cos();
    let (ty, tz) = (x * c - q * s, x * s + q * c);
    let long = rad + r - x + 1.0;
    let ys = [
        ty + r * s,
        ty - r * s,
        ty + long * c + r * s,
        ty + long * c - r * s,
    ];
    let zs = [
        tz - r * c,
        tz + r * c,
        tz + long * s - r * c,
        tz + long * s + r * c,
    ];
    let fold_min = |v: [f64; 4]| v.iter().copied().fold(f64::INFINITY, f64::min);
    let fold_max = |v: [f64; 4]| v.iter().copied().fold(f64::NEG_INFINITY, f64::max);
    let j0 = 0.max(((fold_min(ys) + rad) / h) as i64);
    let j1 = (job.ny as i64).min((((fold_max(ys) + rad) / h) as i64).saturating_add(1));
    let k0 = 0.max(((fold_min(zs) + rad) / h) as i64);
    let k1 = (job.ny as i64).min((((fold_max(zs) + rad) / h) as i64).saturating_add(1));
    if j0 >= j1 || k0 >= k1 {
        return 0;
    }
    let ny = job.ny;
    let rr = r * r;
    let mut count = 0;
    for i in i0 as usize..i1 as usize {
        let w = job.a_from + (i as f64 + 0.5) * h - a;
        for j in j0 as usize..j1 as usize {
            let dy = -rad + (j as f64 + 0.5) * h - ty;
            let row = ((i - band.first) * ny + j) * ny;
            for k in k0 as usize..k1 as usize {
                if band.material[row + k] == 0 {
                    continue;
                }
                let dz = -rad + (k as f64 + 0.5) * h - tz;
                let t = dy * c + dz * s; // along the tool axis, outwards
                let across = -dy * s + dz * c;
                let inside = if job.ball {
                    let tm = t - r;
                    (tm * tm + across * across + w * w) <= rr
                        || (tm >= 0.0 && tm <= long && across * across + w * w <= rr)
                } else {
                    t >= 0.0 && t <= long && across * across + w * w <= rr
                };
                if inside {
                    band.material[row + k] = 0;
                    count += 1;
                }
            }
        }
    }
    count
}

/// Sub-steps from `p` to `n` (each at most half a voxel), as in the addon – as a float, so
/// that a broken request cannot overflow it.
fn steps(h: f64, p: [f64; 4], n: [f64; 4]) -> f64 {
    let (da, dx, dq) = (n[0] - p[0], n[1] - p[1], n[2] - p[2]);
    let dpsi = (n[3] - p[3]).to_radians();
    let length = da
        .abs()
        .max(dx.abs())
        .max(dq.abs())
        .max(dpsi.abs() * (p[1].abs().max(n[1].abs()) + 10.0));
    substeps_of(length, h * 0.5)
}

/// Voxels removed per move (the first entry is 0: the first position is only the start).
/// `job.material` holds the bar afterwards. An error for more than `stock::MAX_SUBSTEPS`
/// sub-steps.
pub fn run(job: &mut VoxelBarJob) -> Result<Vec<i64>, String> {
    check_substeps(job.moves.windows(2).map(|m| steps(job.h, m[0], m[1])))?;
    let area = job.ny * job.ny;
    let removed: Vec<AtomicI64> = job.moves.iter().map(|_| AtomicI64::new(0)).collect();
    if job.na > 0 && area > 0 {
        let mut material = std::mem::take(&mut job.material);
        // More bands than threads: the tool is not everywhere along the bar for equally long.
        let each = (job.na / (rayon::current_num_threads() * 3)).max(2);
        let shared = &*job;
        material
            .par_chunks_mut(each * area)
            .enumerate()
            .for_each(|(n, material)| {
                let slices = material.len() / area;
                let first = n * each;
                cut_band(
                    shared,
                    Band {
                        material,
                        first,
                        slices,
                    },
                    &removed,
                )
            });
        job.material = material;
    }
    Ok(removed.into_iter().map(AtomicI64::into_inner).collect())
}

/// Runs all moves in order on one band and adds what each took away to `removed`.
fn cut_band(job: &VoxelBarJob, mut band: Band, removed: &[AtomicI64]) {
    // A move that stays clear of the band by more than two voxels is passed over.
    let margin = job.tool_radius + 2.0 * job.h;
    let low = job.a_from + band.first as f64 * job.h - margin;
    let high = job.a_from + (band.first + band.slices) as f64 * job.h + margin;
    for (m, removed) in job.moves.windows(2).zip(removed.iter().skip(1)) {
        let (p, n) = (m[0], m[1]);
        if p[0].max(n[0]) < low || p[0].min(n[0]) > high {
            continue;
        }
        let (da, dx, dq) = (n[0] - p[0], n[1] - p[1], n[2] - p[2]);
        let dpsi = (n[3] - p[3]).to_radians();
        let count = steps(job.h, p, n);
        let mut here = 0;
        for k in 1..=count as usize {
            let t = k as f64 / count;
            here += position(
                job,
                &mut band,
                p[0] + t * da,
                p[1] + t * dx,
                p[3].to_radians() + t * dpsi,
                p[2] + t * dq,
            );
        }
        if here > 0 {
            removed.fetch_add(here, Ordering::Relaxed);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A bar of radius 10, 20 long, 1 mm voxels; an end mill of radius 2 plunging to 8 mm
    /// from the axis from above removes the voxels of a 2 mm deep round pocket.
    #[test]
    fn plunge_removes_the_top() {
        let (radius, h) = (10.0, 1.0);
        let (na, ny) = (20, 20);
        let mut material = vec![0u8; na * ny * ny];
        for i in 0..na {
            for j in 0..ny {
                for k in 0..ny {
                    let (y, z) = (
                        -radius + (j as f64 + 0.5) * h,
                        -radius + (k as f64 + 0.5) * h,
                    );
                    material[(i * ny + j) * ny + k] = (y * y + z * z <= radius * radius) as u8;
                }
            }
        }
        let before: usize = material.iter().map(|&v| v as usize).sum();
        let mut job = VoxelBarJob {
            radius,
            a_from: 0.0,
            h,
            na,
            ny,
            material,
            moves: vec![[10.0, 12.0, 0.0, 0.0], [10.0, 8.0, 0.0, 0.0]],
            tool_radius: 2.0,
            ball: false,
        };
        let removed = run(&mut job).unwrap();
        let after: usize = job.material.iter().map(|&v| v as usize).sum();
        assert_eq!(removed[0], 0);
        assert!(removed[1] > 0);
        assert_eq!(before - after, removed[1] as usize);
        // Nothing removed closer to the axis than 8 mm.
        for i in 0..na {
            for j in 0..ny {
                for k in 0..ny {
                    let y = -radius + (j as f64 + 0.5) * h;
                    if y < 7.5 && job.material[(i * ny + j) * ny + k] == 0 {
                        let z = -radius + (k as f64 + 0.5) * h;
                        assert!(y * y + z * z > radius * radius, "removed inside at y {y}");
                    }
                }
            }
        }
    }
    /// The same voxels and counts whoever takes which slices; and moves without end are
    /// refused, not walked.
    #[test]
    fn the_number_of_threads_changes_nothing() {
        let job = |ball| VoxelBarJob {
            radius: 10.0,
            a_from: -2.0,
            h: 0.4,
            na: 77,
            ny: 50,
            material: vec![1; 77 * 50 * 50],
            moves: (0..200)
                .map(|k| {
                    let t = k as f64 * 0.13;
                    [
                        t * 1.3 - 4.0,
                        7.0 + 3.0 * t.sin(),
                        (t * 0.7).cos(),
                        t * 90.0,
                    ]
                })
                .collect(),
            tool_radius: 2.5,
            ball,
        };
        for ball in [false, true] {
            let with = |threads: usize| {
                let pool = rayon::ThreadPoolBuilder::new().num_threads(threads).build();
                let mut job = job(ball);
                let removed = pool.unwrap().install(|| run(&mut job)).unwrap();
                (removed, job.material)
            };
            let one = with(1);
            assert!(one.0.iter().filter(|&&n| n > 0).count() > 100);
            let gone = one.1.iter().filter(|&&v| v == 0).count();
            assert_eq!(one.0.iter().sum::<i64>(), gone as i64);
            assert!(with(3) == one && with(24) == one);
        }
        let mut endless = job(false);
        endless.moves[5][3] = 1e300;
        assert!(run(&mut endless).is_err());
        let mut empty = job(false);
        empty.moves.clear();
        assert!(run(&mut empty).unwrap().is_empty());
        (empty.na, empty.material) = (0, Vec::new());
        assert!(run(&mut empty).is_ok());
    }
}
