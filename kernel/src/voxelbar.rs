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
//! The count per move depends on what the moves before it removed, so the moves run in
//! order – one thread. In Python this was a loop with a few numpy operations per
//! sub-step; compiled, each sub-step is a small triple loop.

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

/// Removes what the tool touches at one position; returns the number of voxels.
fn position(job: &mut VoxelBarJob, a: f64, x: f64, psi: f64, q: f64) -> i64 {
    let (h, rad, r) = (job.h, job.radius, job.tool_radius);
    if x >= rad {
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
    // Python's int() truncates towards zero; `as i64` does the same.
    let i0 = 0.max(((a - r - job.a_from) / h) as i64);
    let i1 = (job.na as i64).min(((a + r - job.a_from) / h) as i64 + 1);
    let j0 = 0.max(((fold_min(ys) + rad) / h) as i64);
    let j1 = (job.ny as i64).min(((fold_max(ys) + rad) / h) as i64 + 1);
    let k0 = 0.max(((fold_min(zs) + rad) / h) as i64);
    let k1 = (job.ny as i64).min(((fold_max(zs) + rad) / h) as i64 + 1);
    if i0 >= i1 || j0 >= j1 || k0 >= k1 {
        return 0;
    }
    let ny = job.ny;
    let rr = r * r;
    let mut count = 0;
    for i in i0 as usize..i1 as usize {
        let w = job.a_from + (i as f64 + 0.5) * h - a;
        for j in j0 as usize..j1 as usize {
            let dy = -rad + (j as f64 + 0.5) * h - ty;
            let row = (i * ny + j) * ny;
            for k in k0 as usize..k1 as usize {
                if job.material[row + k] == 0 {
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
                    job.material[row + k] = 0;
                    count += 1;
                }
            }
        }
    }
    count
}

/// Sub-steps from `p` to `n` (each at most half a voxel), as in the addon.
fn steps(h: f64, p: [f64; 4], n: [f64; 4]) -> usize {
    let (da, dx, dq) = (n[0] - p[0], n[1] - p[1], n[2] - p[2]);
    let dpsi = (n[3] - p[3]).to_radians();
    let length = da
        .abs()
        .max(dx.abs())
        .max(dq.abs())
        .max(dpsi.abs() * (p[1].abs().max(n[1].abs()) + 10.0));
    ((length / (h * 0.5)).ceil() as usize).max(1)
}

/// Voxels removed per move (the first entry is 0: the first position is only the start).
/// `job.material` holds the bar afterwards.
pub fn run(job: &mut VoxelBarJob) -> Vec<i64> {
    let moves = std::mem::take(&mut job.moves);
    let mut removed = vec![0i64; moves.len()];
    for i in 1..moves.len() {
        let (p, n) = (moves[i - 1], moves[i]);
        let (da, dx, dq) = (n[0] - p[0], n[1] - p[1], n[2] - p[2]);
        let dpsi = (n[3] - p[3]).to_radians();
        let count = steps(job.h, p, n);
        for k in 1..=count {
            let t = k as f64 / count as f64;
            removed[i] += position(
                job,
                p[0] + t * da,
                p[1] + t * dx,
                p[3].to_radians() + t * dpsi,
                p[2] + t * dq,
            );
        }
    }
    job.moves = moves;
    removed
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
        let removed = run(&mut job);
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
}
