//! 4-axis cylindrical bar stock removal (`restmaterial.Stange.fahre_stuecke`).
//!
//! The stock is a grid of radii `r[na][nphi]`: how far material still stands along the ray
//! at position `a` along the bar and angle `phi` around it. Each move
//! `(a0, r0, phi0_deg, q0) -> (a1, r1, phi1_deg, q1)` of the tool tip (`q`: offset of the tool
//! axis across the ray) is subdivided into substeps of at most `substep` mm (arc length
//! `|dphi| * max(r0, r1)` or linear `max(|da|, |dr|, |dq|)`, whichever is longer). At every
//! substep each ray near the tool is shortened to where it enters the tool:
//!
//! * flat end mill: the plane of the tip or, with an offset, the flank – closed form;
//! * ball-end mill (`Profile::ball_only`): the sphere around its centre – closed form;
//! * any other face: the distance from the tool axis at which the ray meets the face is
//!   searched from below (Newton for a convex face, fixed-point steps otherwise), at most
//!   `MAX_NEWTON_STEPS` times – the same search as the addon's `restmaterial._stirn`. The
//!   addon reads the face from a table of 4096 straight pieces there, this module from the
//!   exact profile; that is the whole difference between the two (a few µm·10⁻³).
//!
//! The substeps are worked off in blocks of at most `stock::BLOCK`; for each block the grid
//! is partitioned into disjoint axial row bands processed in parallel with rayon – no locks.
//! The minimum per ray does not depend on the order, so blocks and bands give the same grid
//! as one substep after the other.
//!
//! A request may ask for at most `stock::MAX_SUBSTEPS` substeps in total; beyond that `run`
//! returns an error and leaves the grid as it was.

use crate::profile::Profile;
use crate::stock::{check_substeps, substeps_of, BLOCK};
use rayon::prelude::*;
use std::f64::consts::{FRAC_PI_2, PI};

const MAX_NEWTON_STEPS: usize = 30;
const BAND_ROWS: usize = 8;

pub struct BarStockJob {
    pub threads: u32,
    pub a: Vec<f64>,
    pub nphi: usize,
    pub bar_radius: f64,
    pub r: Vec<f64>, // row-major na * nphi, updated in place
    pub moves: Vec<[f64; 8]>,
    pub substep: f64,
    pub profile: Profile,
    pub convex: bool,
}

#[derive(Clone, Copy)]
struct Substep {
    a_t: f64,
    r_t: f64,
    phi_t: f64,
    q_t: f64,
    c_start: isize,
    c_end: isize,
}

/// The way that decides the number of substeps of a move: along the arc or straight,
/// whichever is longer.
fn way(mv: &[f64; 8]) -> f64 {
    let [a0, r0, phi0_deg, q0, a1, r1, phi1_deg, q1] = *mv;
    let arc = (phi1_deg - phi0_deg).abs().to_radians() * r0.max(r1);
    let lin = (a1 - a0).abs().max((r1 - r0).abs()).max((q1 - q0).abs());
    arc.max(lin)
}

/// Applies all moves in `job` to `job.r` in place. An error (and an untouched grid) when
/// the moves ask for more than `stock::MAX_SUBSTEPS` substeps.
pub fn run(job: &mut BarStockJob) -> Result<(), String> {
    run_in_blocks(job, BLOCK)
}

/// `run` with the size of the blocks given (the self-test checks that it does not matter).
fn run_in_blocks(job: &mut BarStockJob, block: usize) -> Result<(), String> {
    let na = job.a.len();
    let nphi = job.nphi;
    if na == 0 || nphi == 0 || job.moves.is_empty() || job.r.len() != na * nphi {
        return Ok(());
    }

    let radius = job.profile.radius;
    if !(radius > 0.0) {
        return Ok(());
    }
    check_substeps(job.moves.iter().map(|mv| substeps_of(way(mv), job.substep)))?;

    let step_phi = (2.0 * PI) / (nphi as f64);
    let inv_step_phi = 1.0 / step_phi;
    let ball_only = job.profile.ball_only;
    let bar_radius = job.bar_radius;
    let substep = job.substep;
    let a_min_all = job.a[0] - radius;
    let a_max_all = job.a[na - 1] + radius;

    let tool = Tool {
        a: &job.a,
        nphi,
        profile: &job.profile,
        convex: job.convex,
    };

    // Expand the moves into filtered substeps, block by block.
    let mut substeps: Vec<Substep> = Vec::new();
    for mv in &job.moves {
        let [a0, r0, phi0_deg, q0, a1, r1, phi1_deg, q1] = *mv;
        let steps = substeps_of(way(mv), substep) as usize;
        let inv_steps = 1.0 / (steps as f64);
        let da = a1 - a0;
        let dr = r1 - r0;
        let dphi = phi1_deg - phi0_deg;
        let dq = q1 - q0;

        for s in 1..=steps {
            let t = (s as f64) * inv_steps;
            let a_t = a0 + t * da;
            if a_t < a_min_all || a_t > a_max_all {
                continue;
            }
            let mut r_t = r0 + t * dr;
            let mut phi_t = (phi0_deg + t * dphi).to_radians();
            let mut q_t = q0 + t * dq;

            if ball_only {
                let (sin_p, cos_p) = phi_t.sin_cos();
                let center_r = r_t + radius;
                let mx = center_r * cos_p - q_t * sin_p;
                let my = center_r * sin_p + q_t * cos_p;
                r_t = mx.hypot(my) - radius;
                phi_t = my.atan2(mx);
                q_t = 0.0;
            }

            if !(r_t < bar_radius) {
                continue;
            }
            let r_clamped = r_t.max(1e-6);
            let von_w = ((q_t - radius) / r_clamped).atan().min(0.0);
            let bis_w = ((q_t + radius) / r_clamped).atan().max(0.0);
            let c_start = ((phi_t + von_w) * inv_step_phi).floor() as isize;
            let c_end = ((phi_t + bis_w) * inv_step_phi).ceil() as isize + 1;

            substeps.push(Substep {
                a_t,
                r_t: r_clamped,
                phi_t,
                q_t,
                c_start,
                c_end,
            });
            if substeps.len() >= block {
                press(&mut job.r, &substeps, &tool);
                substeps.clear();
            }
        }
    }
    press(&mut job.r, &substeps, &tool);
    Ok(())
}

/// What `press` needs to know about the grid and the tool.
struct Tool<'a> {
    a: &'a [f64],
    nphi: usize,
    profile: &'a Profile,
    convex: bool,
}

/// Shortens the rays for one block of substeps: bands of rows, one band per thread.
fn press(r: &mut [f64], substeps: &[Substep], tool: &Tool) {
    if substeps.is_empty() {
        return;
    }
    let (a_slice, nphi, profile, convex) = (tool.a, tool.nphi, tool.profile, tool.convex);
    let radius = profile.radius;
    let (ball_only, flat_only) = (profile.ball_only, profile.flat_only);
    let step_phi = (2.0 * PI) / (nphi as f64);
    let r2 = radius * radius;
    let limit_delta = FRAC_PI_2 - 1e-9;

    // Partition `r` into disjoint axial row bands and process in parallel.
    let band_rows = BAND_ROWS.max(1);
    r.par_chunks_mut(band_rows * nphi)
        .enumerate()
        .for_each(|(band_idx, r_band)| {
            let i0 = band_idx * band_rows;
            let rows_here = r_band.len() / nphi;
            let i1 = i0 + rows_here;
            let a_lo = a_slice[i0] - radius;
            let a_hi = a_slice[i1 - 1] + radius;

            for st in substeps {
                if st.a_t < a_lo || st.a_t > a_hi {
                    continue;
                }
                let mut i_start = a_slice[i0..i1].partition_point(|&av| av < st.a_t - radius) + i0;
                if i_start > i0 && (a_slice[i_start - 1] - st.a_t).abs() <= radius {
                    i_start -= 1;
                }
                let mut i_end = i_start;
                while i_end < i1 && a_slice[i_end] <= st.a_t + radius {
                    i_end += 1;
                }
                if i_start >= i_end {
                    continue;
                }

                for col in st.c_start..=st.c_end {
                    let delta = (col as f64) * step_phi - st.phi_t;
                    if delta.abs() >= limit_delta {
                        continue;
                    }
                    let j = col.rem_euclid(nphi as isize) as usize;
                    let (sin_d, cos_d) = delta.sin_cos();

                    if flat_only {
                        let ab_spitze = st.r_t / cos_d;
                        let small_sin = sin_d.abs() < 1e-12;
                        let inv_sin = if small_sin { 0.0 } else { 1.0 / sin_d };
                        for i in i_start..i_end {
                            let cell = &mut r_band[(i - i0) * nphi + j];
                            if ab_spitze >= *cell {
                                continue;
                            }
                            let d = a_slice[i] - st.a_t;
                            let seitlich = (r2 - d * d).max(0.0).sqrt();
                            let (von, bis) = if small_sin {
                                if st.q_t - seitlich < 0.0 && st.q_t + seitlich > 0.0 {
                                    (f64::NEG_INFINITY, f64::INFINITY)
                                } else {
                                    (f64::INFINITY, f64::NEG_INFINITY)
                                }
                            } else {
                                let g1 = (st.q_t - seitlich) * inv_sin;
                                let g2 = (st.q_t + seitlich) * inv_sin;
                                (g1.min(g2), g1.max(g2))
                            };
                            let eintritt = ab_spitze.max(von);
                            if eintritt <= bis + 1e-9 && eintritt < *cell {
                                *cell = eintritt;
                            }
                        }
                    } else if ball_only {
                        let mitte = st.r_t + radius;
                        let entlang = mitte * cos_d + st.q_t * sin_d;
                        let quer = mitte * sin_d - st.q_t * cos_d;
                        let quer2 = quer * quer;
                        if quer2 > r2 {
                            continue;
                        }
                        for i in i_start..i_end {
                            let d = a_slice[i] - st.a_t;
                            // In this order, as the addon computes it: where the sphere only
                            // touches the ray (a tie), the last bit decides, and the two must
                            // decide alike. `(r2 - quer2) - d * d` took 3 mm off a ray that
                            // the addon left standing.
                            let innen = r2 - d * d - quer2;
                            if innen >= 0.0 {
                                let bis_hier = entlang - innen.sqrt();
                                let cell = &mut r_band[(i - i0) * nphi + j];
                                if bis_hier < *cell {
                                    *cell = bis_hier;
                                }
                            }
                        }
                    } else {
                        let inv_cos = 1.0 / cos_d;
                        let ab_spitze = st.r_t * inv_cos;
                        let tan_d = sin_d * inv_cos;
                        let base_s = st.r_t * tan_d - st.q_t;
                        let base_s2 = base_s * base_s;
                        for i in i_start..i_end {
                            let cell = &mut r_band[(i - i0) * nphi + j];
                            let steht = *cell;
                            if ab_spitze >= steht {
                                continue;
                            }
                            let d = a_slice[i] - st.a_t;
                            let d2 = d * d;
                            let mut ell = (d2 + base_s2).sqrt();
                            if ell > radius {
                                continue;
                            }
                            for _ in 0..MAX_NEWTON_STEPS {
                                let (z, slope) = profile.height_and_slope(ell);
                                if !z.is_finite() {
                                    break;
                                }
                                let hoch = st.r_t + z;
                                let rho = hoch * inv_cos;
                                if rho >= steht {
                                    break;
                                }
                                let seitlich = hoch * tan_d - st.q_t;
                                let weiter = (d2 + seitlich * seitlich).sqrt();
                                let g = weiter - ell;
                                if g <= 1e-9 {
                                    if rho < *cell {
                                        *cell = rho;
                                    }
                                    break;
                                }
                                let neu = if convex {
                                    let faellt = if weiter > 1e-15 {
                                        1.0 - seitlich * tan_d * slope / weiter
                                    } else {
                                        1.0
                                    };
                                    if faellt <= 1e-12 {
                                        break;
                                    }
                                    ell + g / faellt
                                } else {
                                    weiter
                                };
                                if !(neu <= radius) {
                                    break;
                                }
                                ell = neu;
                            }
                        }
                    }
                }
            }
        });
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::profile::{Kind, Segment};

    fn flat_profile(r: f64) -> Profile {
        Profile::new(vec![Segment {
            kind: Kind::Flat,
            rho_from: 0.0,
            rho_to: r,
            z_from: 0.0,
            z_to: 0.0,
            centre_rho: 0.0,
            centre_z: 0.0,
            radius: 0.0,
        }])
        .unwrap()
    }

    fn ball_profile(r: f64) -> Profile {
        Profile::new(vec![Segment {
            kind: Kind::Arc,
            rho_from: 0.0,
            rho_to: r,
            z_from: 0.0,
            z_to: r,
            centre_rho: 0.0,
            centre_z: r,
            radius: r,
        }])
        .unwrap()
    }

    #[test]
    fn flat_and_ball_cut_groove_in_bar() {
        let a: Vec<f64> = (0..41).map(|i| i as f64 * 0.5).collect();
        let nphi = 360;
        let mut job = BarStockJob {
            threads: 0,
            a: a.clone(),
            nphi,
            bar_radius: 10.0,
            r: vec![10.0; a.len() * nphi],
            moves: vec![[10.0, 7.0, 0.0, 0.0, 10.0, 7.0, 360.0, 0.0]],
            substep: 0.25,
            profile: flat_profile(3.0),
            convex: true,
        };
        run(&mut job).unwrap();
        // At a = 10.0 (index 20), all angles should be cut to ~7.0 (polygon chord within 0.002 mm).
        for j in 0..nphi {
            let v = job.r[20 * nphi + j];
            assert!((7.0 - 1e-9..=7.002).contains(&v), "j={j} v={v}");
        }
        // Outside groove (index 0, a = 0.0) untouched at 10.0.
        assert!((job.r[0] - 10.0).abs() < 1e-9);

        // Ball mill cuts groove to 6.0 at center.
        let mut bjob = BarStockJob {
            threads: 0,
            a,
            nphi,
            bar_radius: 10.0,
            r: vec![10.0; 41 * nphi],
            moves: vec![[10.0, 6.0, 0.0, 0.0, 10.0, 6.0, 0.0, 0.0]],
            substep: 0.25,
            profile: ball_profile(3.0),
            convex: true,
        };
        run(&mut bjob).unwrap();
        assert!((bjob.r[20 * nphi] - 6.0).abs() < 1e-6);
    }

    #[test]
    fn ball_that_only_touches_a_ray_leaves_it() {
        // The ball (R 3) turns at a = 22, tip at r = 6: its centre is at r = 9. The rays at
        // a = 19 are exactly one radius away along the bar – the sphere touches the ray at
        // 200° (where the move ends) in one point and cuts nothing there. The addon leaves
        // that ray standing (`restmaterial._stirn`), and so must this.
        let a: Vec<f64> = (0..53).map(|i| i as f64 * 0.5).collect();
        let nphi = 360;
        let mut job = BarStockJob {
            threads: 0,
            a: a.clone(),
            nphi,
            bar_radius: 12.0,
            r: vec![12.0; a.len() * nphi],
            moves: vec![[22.0, 6.0, 90.0, 0.0, 22.0, 6.0, 200.0, 0.0]],
            substep: 0.5,
            profile: ball_profile(3.0),
            convex: true,
        };
        run(&mut job).unwrap();
        assert_eq!(job.r[38 * nphi + 200], 12.0); // a = 19: only touched
        assert!((job.r[44 * nphi + 200] - 6.0).abs() < 1e-9); // a = 22: the full depth
    }

    #[test]
    fn broken_request_is_refused() {
        let a: Vec<f64> = (0..41).map(|i| i as f64 * 0.5).collect();
        let job = |substep: f64, to: f64| BarStockJob {
            threads: 0,
            a: a.clone(),
            nphi: 90,
            bar_radius: 10.0,
            r: vec![10.0; a.len() * 90],
            moves: vec![[10.0, 7.0, 0.0, 0.0, to, 7.0, 90.0, 0.0]],
            substep,
            profile: flat_profile(3.0),
            convex: true,
        };
        // A substep of 1e-300 or a move to 1e300: an error, the grid as it was.
        for mut broken in [job(1e-300, 10.0), job(0.25, 1e300)] {
            assert!(run(&mut broken).is_err());
            assert!(broken.r.iter().all(|&v| v == 10.0));
        }
        // Small blocks give exactly the grid of one block.
        let mut whole = job(0.25, 10.0);
        run(&mut whole).unwrap();
        let mut pieces = job(0.25, 10.0);
        run_in_blocks(&mut pieces, 5).unwrap();
        assert!(whole.r.iter().any(|&v| v < 10.0));
        assert_eq!(whole.r, pieces.r);
    }
}
