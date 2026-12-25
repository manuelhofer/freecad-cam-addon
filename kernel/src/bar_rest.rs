//! What stands on a bar after roughing around the rotary axis, and how deep the next tool may
//! go over it. Both work on the raster of the bar: rows along the axis (`a`), columns around it
//! (`phi`), per cell the radius up to which material still stands on that ray.
//!
//! * [`rest`] – how far the face of a roughing tool came along its path: per cell the smallest
//!   radius (the addon's `vierachs_schlichten._im_vorschub` and `_rest_stirn`);
//! * [`lowest`] – per cell the depth of the tip at which a tool above that ray touches the rest
//!   but does not cut into it (`vierachs_bahn.tiefste_stueck`).
//!
//! **The rest.** The path is walked in steps no longer than the raster. The tip stands at the
//! radius `tip` in the direction `phi`, the tool axis shifted sideways by `q`. A ray at the
//! angle `delta` beside the tip meets the face where the sideways distance from the axis of the
//! bar is `(tip + h) · tan(delta)`, `h` being the height of the face there; the material left
//! on the ray ends at `(tip + h) / cos(delta)`. The height decides where the ray meets the face
//! and the other way round, so it is looked up twice and the higher one counts (the tool then
//! seems to have left more, never less). Only the own side counts, `delta` below 90°: what a
//! face takes away beyond the axis is, on the rays there, a hollow core, and one outer radius
//! per ray cannot say that.
//!
//! Parallel over bands of rows: every thread walks the whole path but writes only its own
//! rows, straight into the result – no copy of the raster per thread. The minimum per cell does
//! not depend on who computes what. The face is nowhere below its lowest point; a cell that is
//! already lower than that point would leave is skipped, which is most of them on a finished
//! spiral.
//!
//! **The tip over the rest.** Per cell the highest contact with any cell of the rest under the
//! face, as in a drop cutter on a height field, only around the axis. Rows are independent.
//!
//! A request may ask for at most `stock::MAX_SUBSTEPS` steps, `MAX_CELLS` cells and `MAX_WORK`
//! looks at a cell; beyond that it is refused instead of keeping the kernel busy for hours.

use crate::profile::{Kind, Segment};
use crate::stock::{check_substeps, nearest, substeps_of};
use rayon::prelude::*;
use std::f64::consts::{FRAC_PI_2, PI};

/// Cells of one raster at most: 160 MB. A bar 1 m long at 0.5 mm × 0.5° has 1.4 million.
pub const MAX_CELLS: usize = 20_000_000;
/// So many times one request may look at a cell. The 4-axis test parts ask for 1e9 to 1e10.
pub const MAX_WORK: f64 = 1e13;
/// The tolerance at the seams between two pieces of the profile, as in the addon.
const SEAM: f64 = 1e-9;

/// The raster: `na` rows, the first at `a_from`, `da` apart; `nphi` columns over the full turn.
#[derive(Clone, Copy)]
pub struct Raster {
    pub na: usize,
    pub nphi: usize,
    pub a_from: f64,
    pub da: f64,
}

pub struct RestJob {
    pub raster: Raster,
    /// Radius of the bar: what stands where no tool came.
    pub stock: f64,
    /// Longest step around the bar (mm of arc); along the bar and sideways it is `da`.
    pub arc: f64,
    /// The path in feed as (a, radius of the tip, phi in radians, q). A row whose first number
    /// is NaN separates stretches: from the point before it to the one after it nothing is cut.
    pub path: Vec<[f64; 4]>,
    pub form: Vec<Segment>,
}

pub struct LowestJob {
    pub na: usize,
    pub nphi: usize,
    pub da: f64,
    /// Angle between two columns (radians).
    pub dphi: f64,
    /// So many columns to either side are looked at.
    pub around: usize,
    /// `rest[i * nphi + j]`: the radius up to which material stands.
    pub rest: Vec<f64>,
    pub form: Vec<Segment>,
}

/// Height of the tool face at `rho` as the addon's `fraeserform.Form.hoehe`: infinite outside
/// the tool, the lower piece where two meet.
#[inline]
fn face_height(form: &[Segment], rho: f64) -> f64 {
    let mut z = f64::INFINITY;
    for s in form {
        if rho >= s.rho_from - SEAM && rho <= s.rho_to + SEAM {
            z = z.min(s.height(rho.max(s.rho_from).min(s.rho_to)));
        }
    }
    z
}

/// No point of the face is lower than this (0 for every tool whose tip is its lowest point).
fn lowest_of(form: &[Segment]) -> f64 {
    form.iter()
        .map(|s| match s.kind {
            Kind::Arc => s.centre_z - s.radius,
            _ => s.z_from.min(s.z_to),
        })
        .fold(f64::INFINITY, f64::min)
}

fn check_form(form: &[Segment]) -> Result<f64, String> {
    let radius = form.last().ok_or("tool profile is empty")?.rho_to;
    let finite = form.iter().all(|s| {
        [
            s.rho_from,
            s.rho_to,
            s.z_from,
            s.z_to,
            s.centre_rho,
            s.centre_z,
            s.radius,
        ]
        .iter()
        .all(|v| v.is_finite())
    });
    if !finite || !(radius > 0.0) || form.iter().any(|s| !(s.rho_from <= s.rho_to)) {
        return Err("the tool profile must be finite and run outwards".into());
    }
    Ok(radius)
}

fn check_raster(na: usize, nphi: usize, da: f64) -> Result<usize, String> {
    let cells = na.checked_mul(nphi).ok_or("raster too large")?;
    if cells == 0 || cells > MAX_CELLS {
        return Err(format!(
            "{cells} cells, between 1 and {MAX_CELLS} are taken"
        ));
    }
    if !(da > 0.0) || !da.is_finite() {
        return Err("the distance of the rows must be positive and finite".into());
    }
    Ok(cells)
}

fn check_work(work: f64) -> Result<(), String> {
    if work <= MAX_WORK {
        Ok(())
    } else {
        Err(format!(
            "too much work ({work:.1e} cells, at most {MAX_WORK:.0e})"
        ))
    }
}

/// So many rows to either side a tool reaches (`rest`: it may stand far beside the raster and
/// still reach into it); kept so far from the ends of i64 that a sum cannot overflow.
fn rows_reached(radius: f64, da: f64) -> i64 {
    ((radius / da).ceil() as i64).min(i64::MAX / 4)
}

/// Steps from one point of the path to the next.
fn steps(p: &[f64; 4], n: &[f64; 4], longest: f64) -> f64 {
    let around = (n[2] - p[2]).abs() * n[1].abs().max(p[1].abs()).max(1.0);
    let way = (n[0] - p[0]).abs().max((n[3] - p[3]).abs()).max(around);
    substeps_of(way, longest)
}

/// The path as pieces (from, to, steps); the first point of a stretch is a piece of its own.
fn pieces(job: &RestJob) -> impl Iterator<Item = ([f64; 4], [f64; 4], f64)> + '_ {
    let longest = job.raster.da.min(job.arc);
    let mut before: Option<[f64; 4]> = None;
    job.path.iter().filter_map(move |&n| {
        let p = std::mem::replace(&mut before, (!n[0].is_nan()).then_some(n));
        if n[0].is_nan() {
            return None;
        }
        Some(match p {
            None => (n, n, 1.0),
            Some(p) => (p, n, steps(&p, &n, longest)),
        })
    })
}

/// Is this a request [`rest`] can answer (see the head of this file)?
pub fn check_rest(job: &RestJob) -> Result<(), String> {
    let Raster {
        na,
        nphi,
        a_from,
        da,
    } = job.raster;
    check_raster(na, nphi, da)?;
    let radius = check_form(&job.form)?;
    if !job.stock.is_finite() || !a_from.is_finite() || !(job.arc > 0.0) || !job.arc.is_finite() {
        return Err("stock, start and arc must be finite, arc positive".into());
    }
    if job
        .path
        .iter()
        .any(|p| !p[0].is_nan() && p.iter().any(|v| !v.is_finite()))
    {
        return Err("a point of the path is not finite".into());
    }
    check_substeps(pieces(job).map(|p| p.2))?;
    let count: f64 = pieces(job).map(|p| p.2).sum();
    let rows = (2.0 * rows_reached(radius, da) as f64 + 1.0).min(na as f64);
    check_work(count * rows * (nphi / 2 + 1) as f64)
}

/// Per cell (`i * nphi + j`) the smallest radius the face left, `stock` where it never came.
pub fn rest(job: &RestJob) -> Result<Vec<f64>, String> {
    check_rest(job)?;
    let Raster { na, nphi, .. } = job.raster;
    // More bands than threads: the tool is not everywhere along the bar for equally long.
    let rows = na.div_ceil(rayon::current_num_threads() * 4);
    let walk = Walk::new(job);
    let mut all = vec![job.stock; na * nphi];
    all.par_chunks_mut(rows * nphi)
        .enumerate()
        .for_each(|(n, band)| walk.cut(band, (n * rows) as i64));
    Ok(all)
}

/// What every band needs of the job, computed once.
struct Walk<'a> {
    job: &'a RestJob,
    radius: f64,
    lowest: f64,
    reach: i64,
    dphi: f64,
    /// Columns on the own side: |delta| up to a quarter turn; per column (tan, cos).
    quarter: i64,
    slopes: Vec<(f64, f64)>,
}

impl<'a> Walk<'a> {
    fn new(job: &'a RestJob) -> Walk<'a> {
        let Raster { nphi, da, .. } = job.raster;
        let radius = job.form[job.form.len() - 1].rho_to;
        // As Python computes it: the step in degrees first, then radians.
        let dphi = PI / 180.0 * (360.0 / nphi as f64);
        let quarter = (nphi / 4) as i64;
        Walk {
            job,
            radius,
            lowest: lowest_of(&job.form),
            reach: rows_reached(radius, da),
            dphi,
            quarter,
            slopes: (-quarter..=quarter)
                .map(|j| j as f64 * dphi)
                .map(|delta| (delta.tan(), delta.cos()))
                .collect(),
        }
    }

    /// Walks the whole path and cuts the rows of `band`, the first of which is row `first`.
    fn cut(&self, band: &mut [f64], first: i64) {
        let Raster {
            nphi, a_from, da, ..
        } = self.job.raster;
        let end = first + (band.len() / nphi) as i64;
        // A piece that stays clear of the band by more than a row is passed over whole.
        let margin = self.radius + 2.0 * da;
        let low = a_from + first as f64 * da - margin;
        let high = a_from + end as f64 * da + margin;
        for (p, n, count) in pieces(self.job) {
            if p[0].max(n[0]) < low || p[0].min(n[0]) > high {
                continue;
            }
            for m in 1..=count as usize {
                let t = m as f64 / count;
                let at = |k: usize| p[k] + t * (n[k] - p[k]);
                self.press(band, first, end, [at(0), at(1), at(2), at(3)]);
            }
        }
    }

    /// The tool at one place.
    #[inline]
    fn press(&self, band: &mut [f64], first: i64, end: i64, [a, tip, phi, q]: [f64; 4]) {
        let Raster {
            nphi, a_from, da, ..
        } = self.job.raster;
        let form = &self.job.form;
        let row = nearest(a, a_from, da);
        let (from, to) = (
            (row - self.reach).max(first),
            (row + self.reach + 1).min(end),
        );
        if from >= to {
            return;
        }
        let column = nearest(phi, 0.0, self.dphi);
        let (low, high) = if tip > 0.0 {
            let height = tip.max(1e-9);
            (
                (q - self.radius).atan2(height),
                (q + self.radius).atan2(height),
            )
        } else {
            (-FRAC_PI_2, FRAC_PI_2)
        };
        // One column more on either side: the comparison below decides, not the rounding here.
        let j_from = ((low / self.dphi).floor() as i64 - 1).max(-self.quarter);
        let j_to = ((high / self.dphi).ceil() as i64 + 1).min(self.quarter);
        for j in j_from..=j_to {
            let delta = j as f64 * self.dphi;
            let (tan, cos) = self.slopes[(j + self.quarter) as usize];
            if cos < 1e-6 || !(delta >= low - 1e-9 && delta <= high + 1e-9) {
                continue;
            }
            // Above the axis along the ray; a tip beyond the axis leaves nothing (negative,
            // like the tip itself).
            let on_the_ray = |top: f64| if top > 0.0 { top / cos } else { top };
            let least = on_the_ray(tip + self.lowest);
            let k = (column + j).rem_euclid(nphi as i64) as usize;
            let side = tip.max(0.0) * tan - q;
            for i in from..to {
                let cell = &mut band[(i - first) as usize * nphi + k];
                if least >= *cell {
                    continue;
                }
                let along = (i - row) as f64 * da;
                let h = face_height(form, along.hypot(side));
                let risen = tip + if h.is_finite() { h } else { 0.0 };
                let h = h.max(face_height(form, along.hypot(risen.max(0.0) * tan - q)));
                if h.is_finite() {
                    *cell = cell.min(on_the_ray(tip + h));
                }
            }
        }
    }
}

/// Is this a request [`lowest`] can answer (see the head of this file)?
pub fn check_lowest(job: &LowestJob) -> Result<(), String> {
    let cells = check_raster(job.na, job.nphi, job.da)?;
    let radius = check_form(&job.form)?;
    if job.rest.len() != cells {
        return Err(format!("{} radii for {cells} cells", job.rest.len()));
    }
    if !job.dphi.is_finite() || job.rest.iter().any(|v| !v.is_finite()) {
        return Err("the rest and the angle between columns must be finite".into());
    }
    if job.around > job.nphi {
        return Err("more columns around than there are".into());
    }
    let rows = (2.0 * rows_reached(radius, job.da) as f64 + 1.0).min(job.na as f64);
    check_work(cells as f64 * rows * (2 * job.around + 1) as f64)
}

/// Per cell the lowest place of the tip at which the tool does not cut into the rest;
/// `-inf` where nothing is under it. A cell exactly at the rim of the tool is only touched and
/// does not count.
pub fn lowest(job: &LowestJob) -> Result<Vec<f64>, String> {
    check_lowest(job)?;
    let (nphi, form) = (job.nphi, &job.form[..]);
    let radius = form[form.len() - 1].rho_to;
    let floor = lowest_of(form);
    let reach = rows_reached(radius, job.da).min(job.na as i64);
    // The nearest columns and rows first: they mostly decide, and the rest falls away.
    let around = job.around as i64;
    let mut turns: Vec<i64> = (-around..=around).collect();
    turns.sort_by_key(|j| j.abs());
    let turns: Vec<(usize, f64, f64)> = turns
        .into_iter()
        .map(|j| {
            let delta = j as f64 * job.dphi;
            let k = j.rem_euclid(nphi as i64) as usize;
            (k, delta.sin().abs(), delta.cos())
        })
        .collect();
    let mut rows: Vec<i64> = (-reach..=reach).collect();
    rows.sort_by_key(|i| i.abs());
    let mut out = vec![f64::NEG_INFINITY; job.rest.len()];
    out.par_chunks_mut(nphi).enumerate().for_each(|(row, out)| {
        for i in &rows {
            let Ok(z) = usize::try_from(row as i64 + i) else {
                continue;
            };
            if z >= job.na {
                continue;
            }
            let line = &job.rest[z * nphi..(z + 1) * nphi];
            let along = *i as f64 * job.da;
            let along = along * along;
            for &(turn, sin, cos) in &turns {
                // Column k looks at column k + turn, around the end once.
                let (head, tail) = line.split_at(turn);
                for (best, &r) in out.iter_mut().zip(tail.iter().chain(head)) {
                    // The face only takes away from this.
                    if r * cos - floor <= *best {
                        continue;
                    }
                    let side = r * sin;
                    let rho = (along + side * side).sqrt();
                    if rho < radius - SEAM {
                        *best = best.max(r * cos - face_height(form, rho));
                    }
                }
            }
        }
    });
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn flat(radius: f64) -> Vec<Segment> {
        vec![Segment::from_wire(&[0.0, 0.0, radius, 0.0, 0.0, 0.0, 0.0, 0.0]).unwrap()]
    }

    fn ball(radius: f64) -> Vec<Segment> {
        vec![Segment::from_wire(&[2.0, 0.0, radius, 0.0, radius, 0.0, radius, radius]).unwrap()]
    }

    fn job(path: Vec<[f64; 4]>, form: Vec<Segment>) -> RestJob {
        RestJob {
            raster: Raster {
                na: 41,
                nphi: 360,
                a_from: 0.0,
                da: 0.5,
            },
            stock: 20.0,
            arc: 0.3,
            path,
            form,
        }
    }

    /// An end mill standing at one place cuts a plane: r = tip / cos(delta) on every ray under
    /// its face, nothing beside it.
    #[test]
    fn an_end_mill_leaves_a_plane() {
        let r = rest(&job(vec![[10.0, 15.0, 0.0, 0.0]], flat(6.0))).unwrap();
        let at = |i: usize, j: i64| r[i * 360 + j.rem_euclid(360) as usize];
        for j in -21..=21 {
            let expected = 15.0 / (j as f64).to_radians().cos();
            assert!((at(20, j) - expected).abs() < 1e-12, "column {j}");
        }
        // atan(6 / 15) = 21.8°: column 22 is beside the tool; 6 mm = 12 rows along the bar.
        assert_eq!(at(20, 22), 20.0);
        // Beside the end of a bar shorter than the tool is wide, it still cuts what it covers.
        let mut short = job(vec![[-4.0, 15.0, 0.0, 0.0]], flat(6.0));
        short.raster.na = 3;
        let s = rest(&short).unwrap();
        assert_eq!((s[0], s[360], s[720]), (15.0, 15.0, 15.0));
        assert!(at(32, 0) == 15.0 && at(33, 0) == 20.0 && at(8, 0) == 15.0 && at(7, 0) == 20.0);
    }

    /// A gap is not cut across; without it the same two points are joined.
    #[test]
    fn a_gap_separates_stretches() {
        let ends = [[2.0, 12.0, 0.0, 0.0], [18.0, 12.0, 0.0, 0.0]];
        let gap = [f64::NAN; 4];
        let open = rest(&job(vec![ends[0], gap, gap, ends[1]], flat(1.0))).unwrap();
        let joined = rest(&job(ends.to_vec(), flat(1.0))).unwrap();
        assert_eq!((open[20 * 360], joined[20 * 360]), (20.0, 12.0));
        assert_eq!((open[4 * 360], open[36 * 360]), (12.0, 12.0));
        // Nothing but gaps: the bar.
        let nothing = rest(&job(vec![gap; 3], flat(1.0))).unwrap();
        assert!(nothing.iter().all(|&v| v == 20.0));
    }

    /// Same bits however the rows are shared out.
    #[test]
    fn the_number_of_threads_changes_nothing() {
        let path = (0..400)
            .map(|k| {
                let t = k as f64 * 0.21;
                [t * 0.24, 13.0 + 2.0 * (t * 0.9).sin(), t, 1.5 * t.cos()]
            })
            .collect();
        let job = job(path, ball(3.0));
        let with = |threads: usize| {
            let pool = rayon::ThreadPoolBuilder::new().num_threads(threads).build();
            pool.unwrap().install(|| rest(&job).unwrap())
        };
        let one = with(1);
        assert!(one.iter().filter(|&&v| v < 20.0).count() > 10_000);
        assert_eq!(one, with(5));
        assert_eq!(one, with(16));
    }

    /// Over a round bar the tip of any tool rests on its radius; over one high cell the end
    /// mill stands on that cell as long as it is under the face.
    #[test]
    fn the_tip_rests_on_the_highest_cell() {
        let (na, nphi) = (30, 360);
        let mut rest = vec![10.0; na * nphi];
        let job = |rest: &[f64], form: Vec<Segment>| LowestJob {
            na,
            nphi,
            da: 0.5,
            dphi: 1f64.to_radians(),
            around: 25,
            rest: rest.to_vec(),
            form,
        };
        for form in [flat(4.0), ball(4.0)] {
            let out = lowest(&job(&rest, form)).unwrap();
            assert!(out.iter().all(|&v| v == 10.0));
        }
        rest[15 * nphi + 5] = 14.0;
        let out = lowest(&job(&rest, flat(4.0))).unwrap();
        assert_eq!(out[15 * nphi + 5], 14.0);
        assert_eq!(out[22 * nphi + 5], 14.0); // 3.5 mm along the bar
        assert_eq!(out[23 * nphi + 5], 10.0); // 4 mm: only touched at the rim
        let turned = 14.0 * 10f64.to_radians().cos();
        assert!((out[15 * nphi + 355] - turned).abs() < 1e-12); // around the end of the row
        assert_eq!(out[15 * nphi + 345], 10.0); // 14 · sin 20° = 4.8 mm aside
    }

    #[test]
    fn broken_requests_are_refused() {
        let good = || {
            job(
                vec![[1.0, 15.0, 0.0, 0.0], [9.0, 15.0, 1.0, 0.0]],
                flat(6.0),
            )
        };
        let refused = |change: &dyn Fn(&mut RestJob)| {
            let mut j = good();
            change(&mut j);
            rest(&j).is_err()
        };
        assert!(rest(&good()).is_ok());
        assert!(refused(&|j| j.raster.na = 0));
        assert!(refused(&|j| j.raster.na = usize::MAX / 2));
        assert!(refused(&|j| j.raster.nphi = MAX_CELLS));
        assert!(refused(&|j| j.raster.da = 0.0));
        assert!(refused(&|j| j.raster.da = f64::NAN));
        assert!(refused(&|j| j.arc = -1.0));
        assert!(refused(&|j| j.stock = f64::INFINITY));
        assert!(refused(&|j| j.path[1][2] = f64::NAN));
        assert!(refused(&|j| j.path[1][0] = f64::INFINITY));
        assert!(refused(&|j| j.path[1][0] = 1e300)); // too many steps
        assert!(refused(&|j| j.arc = 1e-12));
        assert!(refused(&|j| j.form.clear()));
        assert!(refused(&|j| j.form[0].rho_to = f64::NAN));
        // Coordinates far beside the raster are no error: the tool is just not there.
        let mut far = good();
        far.path = vec![[1e17, 15.0, 1e18, 0.0]];
        assert!(rest(&far).unwrap().iter().all(|&v| v == 20.0));

        let low = |rest: Vec<f64>, na, around, da| {
            let (form, dphi) = (flat(2.0), 1f64.to_radians());
            lowest(&LowestJob {
                na,
                nphi: 360,
                da,
                dphi,
                around,
                rest,
                form,
            })
        };
        assert!(low(vec![5.0; 720], 2, 3, 0.5).is_ok());
        assert!(low(vec![5.0; 720], 3, 3, 0.5).is_err());
        assert!(low(vec![5.0; 720], 2, 361, 0.5).is_err());
        assert!(low(vec![5.0; 720], 2, 3, 0.0).is_err());
        assert!(low(vec![f64::NAN; 720], 2, 3, 0.5).is_err());
        // A tiny row distance asks for no more rows than there are.
        assert!(low(vec![5.0; 720], 2, 3, 1e-300).is_ok());
    }
}
