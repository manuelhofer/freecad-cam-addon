//! Which points of a spiral with the cross axis stay when it is written as few straight
//! moves: the addon's `vierachs_bahn._zusammen_quer` (`zusammen_quer_kette`).
//!
//! Between two points of the program the machine moves its tip radius `x`, the cross axis `q`
//! and the rotary axis `psi` in straight lines at the same time. In the part the centre of the
//! ball (at `x + radius`) then runs on the curve
//!
//! ```text
//! rot(psi(t)) · (x(t) + radius, q(t))
//! ```
//!
//! A point may go if that curve passes it closely: along the normal of the surface at most
//! `tolerance` outside and `inside` below it, and at most `sideways` across it (across only
//! means: at another place of the same path).
//!
//! From each point that stays, the longest stretch that fits is searched by doubling and then
//! halving, at most `most` points long. Points in `fixed` always stay. Every step compares the
//! same numbers in the same order as Python, so the same points stay; only `sin` and `cos` come
//! from another library and may differ in the last digit, which matters where a deviation hits
//! a limit to 1e-15 mm.
//!
//! Parallel over the stretches between two fixed points: a chain depends on nothing but the
//! point it starts from.

use rayon::prelude::*;

pub struct CrossChainJob {
    /// Per point: radius of the tip, cross axis, rotary axis in degrees.
    pub x: Vec<f64>,
    pub q: Vec<f64>,
    pub psi: Vec<f64>,
    /// Per point: direction of the surface normal in the part (radians).
    pub normal: Vec<f64>,
    /// The points that stay in any case, ascending, the first and the last point included.
    pub fixed: Vec<usize>,
    /// Longest stretch in points (≥ 1).
    pub most: usize,
    pub radius: f64,
    pub tolerance: f64,
    pub inside: f64,
    pub sideways: f64,
}

pub fn check(job: &CrossChainJob) -> Result<(), String> {
    let n = job.x.len();
    if n < 2 || job.q.len() != n || job.psi.len() != n || job.normal.len() != n {
        return Err("at least two points, each with x, q, psi and normal".into());
    }
    if job.most < 1 {
        return Err("a stretch must be allowed at least one point".into());
    }
    let ascending = job.fixed.windows(2).all(|w| w[0] < w[1]);
    if !ascending || job.fixed.first() != Some(&0) || job.fixed.last() != Some(&(n - 1)) {
        return Err("fixed points must ascend from the first point to the last".into());
    }
    let limits = [job.radius, job.tolerance, job.inside, job.sideways];
    let points = [&job.x, &job.q, &job.psi, &job.normal];
    if limits
        .iter()
        .chain(points.into_iter().flatten())
        .any(|v| !v.is_finite())
    {
        return Err("points and limits must be finite".into());
    }
    Ok(())
}

/// The indices of the points that stay, ascending.
pub fn run(job: &CrossChainJob) -> Result<Vec<usize>, String> {
    check(job)?;
    let line = Line::new(job);
    let parts: Vec<Vec<usize>> = job
        .fixed
        .par_windows(2)
        .map(|w| line.chain(w[0], w[1]))
        .collect();
    let mut stay = vec![0];
    parts.iter().for_each(|part| stay.extend(part));
    Ok(stay)
}

struct Line<'a> {
    job: &'a CrossChainJob,
    /// Per point the centre of the ball in the part and the cosine and sine of its normal.
    centres: Vec<[f64; 4]>,
}

impl<'a> Line<'a> {
    fn new(job: &'a CrossChainJob) -> Line<'a> {
        let centres = (0..job.x.len())
            .map(|k| {
                let (sin, cos) = job.psi[k].to_radians().sin_cos();
                let (normal_sin, normal_cos) = job.normal[k].sin_cos();
                let (x, q) = (job.x[k] + job.radius, job.q[k]);
                [x * cos - q * sin, x * sin + q * cos, normal_cos, normal_sin]
            })
            .collect();
        Line { job, centres }
    }

    /// May every point between `i` and `j` go?
    fn fits(&self, i: usize, j: usize) -> bool {
        let job = self.job;
        let (dx, dq) = (job.x[j] - job.x[i], job.q[j] - job.q[i]);
        let dpsi = job.psi[j] - job.psi[i];
        let passes = |k: usize| {
            let t = (k - i) as f64 / (j - i) as f64;
            let (sin, cos) = (job.psi[i] + t * dpsi).to_radians().sin_cos();
            let (x, q) = (job.x[i] + t * dx + job.radius, job.q[i] + t * dq);
            let [centre_x, centre_y, normal_cos, normal_sin] = self.centres[k];
            let (ex, ey) = (x * cos - q * sin - centre_x, x * sin + q * cos - centre_y);
            let along = ex * normal_cos + ey * normal_sin;
            let across = ey * normal_cos - ex * normal_sin;
            along <= job.tolerance && along >= -job.inside && across.abs() <= job.sideways
        };
        // The middle first: a stretch that is too long mostly fails there.
        j <= i + 1 || (passes((i + j) / 2) && (i + 1..j).all(passes))
    }

    /// The points that stay after `start` up to and including `to`.
    fn chain(&self, mut start: usize, to: usize) -> Vec<usize> {
        let mut stay = Vec::new();
        while start < to {
            let end = to.min(start.saturating_add(self.job.most));
            let (mut good, mut bad, mut step) = (start + 1, None, 1);
            while bad.is_none() {
                let j = (good + step).min(end);
                if self.fits(start, j) {
                    good = j;
                    if j == end {
                        break;
                    }
                    step *= 2;
                } else {
                    bad = Some(j);
                }
            }
            while let Some(b) = bad.filter(|b| b - good > 1) {
                let j = (good + b) / 2;
                if self.fits(start, j) {
                    good = j;
                } else {
                    bad = Some(j);
                }
            }
            stay.push(good);
            start = good;
        }
        stay
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn job(x: Vec<f64>, q: Vec<f64>, psi: Vec<f64>) -> CrossChainJob {
        let n = x.len();
        CrossChainJob {
            normal: psi.iter().map(|p| p.to_radians()).collect(),
            x,
            q,
            psi,
            fixed: vec![0, n - 1],
            most: 1000,
            radius: 3.0,
            tolerance: 0.002,
            inside: 0.001,
            sideways: 0.5,
        }
    }

    /// A cylinder (only the rotary axis turns) and a plane (only the cross axis moves) are one
    /// move each; the corner between them stays.
    #[test]
    fn a_corner_stays_and_nothing_else() {
        let n = 101;
        let x = vec![20.0; 2 * n];
        let q = (0..2 * n)
            .map(|k| k.saturating_sub(n - 1) as f64 * 0.1)
            .collect();
        let psi = (0..2 * n).map(|k| k.min(n - 1) as f64).collect();
        let mut job = job(x, q, psi);
        assert_eq!(run(&job).unwrap(), vec![0, n - 1, 2 * n - 1]);
        // At most so many points in one stretch, and fixed points stay.
        job.most = 40;
        assert_eq!(run(&job).unwrap(), vec![0, 40, 80, 100, 140, 180, 201]);
        job.fixed = vec![0, 7, 201];
        assert_eq!(run(&job).unwrap(), vec![0, 7, 47, 87, 100, 140, 180, 201]);
        job.most = 1;
        assert_eq!(run(&job).unwrap().len(), 202);
        job.most = usize::MAX;
        assert_eq!(run(&job).unwrap(), vec![0, 7, 100, 201]);
    }

    #[test]
    fn broken_requests_are_refused() {
        let good = || job(vec![20.0; 5], vec![0.0; 5], vec![0.0; 5]);
        let refused = |change: &dyn Fn(&mut CrossChainJob)| {
            let mut j = good();
            change(&mut j);
            run(&j).is_err()
        };
        assert!(run(&good()).is_ok());
        assert!(refused(&|j| j.most = 0)); // would never get on
        assert!(refused(&|j| j.fixed = vec![0, 3]));
        assert!(refused(&|j| j.fixed = vec![0, 2, 2, 4]));
        assert!(refused(&|j| j.fixed = vec![0, 9]));
        assert!(refused(&|j| j.fixed.clear()));
        assert!(refused(&|j| j.q.truncate(4)));
        assert!(refused(&|j| j.normal[2] = f64::NAN));
        assert!(refused(&|j| j.tolerance = f64::NAN));
        assert!(refused(&|j| j.psi[1] = f64::INFINITY));
        assert!(run(&job(vec![1.0], vec![1.0], vec![1.0])).is_err());
    }
}
