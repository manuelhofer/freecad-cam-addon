//! Leaving out the points of a polyline that lie on the chord within a tolerance
//! (Douglas–Peucker; `raeumen_bahn._vereinfacht`, `schlichten3d_bahn._vereinfacht`,
//! `schlichten3d_bahn._vereinfacht3d`).
//!
//! **The question:** a polyline of `n` points in the plane or in space and a tolerance.
//! Which points have to stay so that no point left out is further than the tolerance from
//! the polyline through the points that stay? The answer is one flag per point – and it has
//! to be the *same* flags the addon's Python code gives, not merely an equally good choice:
//! the tool paths (and their reference files) are built from exactly these points.
//!
//! **The algorithm in words.** Both ends stay. For a span between two points that stay, the
//! distance of every point in between to the chord is taken; if the largest is above the
//! tolerance, the *first* point with that largest distance stays and the two halves are
//! looked at in the same way. A closed polyline is done as two halves (points `0..=n/2`, and
//! points `n/2..n` followed by point 0) so that the end cannot merge with the start.
//!
//! **Same points as Python – space (`dim = 3`).** Python computes everything with `+ − × ÷`
//! and `sqrt` on doubles (numpy, element by element). These are rounded the same way on
//! every machine, so the steps are simply repeated here in the same order: the chord `d`,
//! its length `sqrt((dx·dx + dy·dy) + dz·dz)`, the cross product with the vector to the
//! point, its length divided by the chord's; for a chord shorter than `short` the plain
//! distance to the first point. Rust never merges a product and a sum into one rounded step,
//! so every number is the same bit for bit, and with it the largest and the first index.
//!
//! **Same points as Python – plane (`dim = 2`).** Here Python takes the chord length with
//! `math.hypot`, whose last bit depends on the Python version (and for other callers on the
//! C library). It cannot be repeated step by step. Instead the decision is taken in a way
//! that does not depend on that last bit:
//!
//! * The numerators `c = |(x − px)·dy − (y − py)·dx|` are the same doubles as in Python.
//!   Python divides them all by the same length `L` and takes the first largest quotient;
//!   dividing by a positive number keeps the order, so the candidates are the points whose
//!   `c` is the largest or within a hair of it ([`MARGIN`]).
//! * The length is computed here as `L' = sqrt(dx·dx + dy·dy)`. That is at most two units
//!   in the last place from the true length, `math.hypot` at most one: Python's `L` is one
//!   of the doubles up to [`NEIGHBOURS`] steps next to `L'`. Where squares, sum and root
//!   are all exact (3-4-5 on a grid) or the chord runs along an axis, `L'` *is* the true length and
//!   `hypot` returns it too.
//! * A decision that could fall either way – the largest quotient against the tolerance, or
//!   which of several nearly equal points is the first largest – is evaluated for every one
//!   of these possible lengths. If they all agree, that is Python's answer. If they do not,
//!   or the chord is not clearly longer than `short` (Python then measures with numpy's
//!   `hypot`), the job ends **undecided** and the caller computes in Python. On real paths
//!   that is under one polyline in a hundred.
//!
//! So an answer given here is Python's answer on every platform; what cannot be guaranteed
//! is not answered.
//!
//! **Why no threads.** One polyline is a few hundred points; the answer takes microseconds.
//!
//! **No endless loop.** Like the Python code the search may look at a point once per level
//! (a zigzag: `n²/2` visits). More than [`MAX_VISITS`] end the job with an error.

/// Most point visits one job may need; this many take a few seconds.
pub const MAX_VISITS: u64 = 4_000_000_000;

/// Smallest tolerance accepted: far above the range where a quotient could lose bits by
/// underflow, far below anything a tool path uses.
pub const MIN_TOLERANCE: f64 = 1e-100;

/// Relative band around a threshold or the largest numerator inside which the last bit of
/// the chord length could matter (the true effect is below 1e-15; see the module text).
const MARGIN: f64 = 1e-14;

/// How many doubles to either side of `L'` Python's chord length can be (the bound is
/// three; one more for the half-size steps below a power of two).
const NEIGHBOURS: usize = 4;

pub struct SimplifyJob {
    /// 2: points `(x, y)`, plane rules. 3: points `(x, y, z)`, space rules.
    pub dim: usize,
    /// Closed polyline (the last point connects to the first): done as two halves.
    pub closed: bool,
    /// A point left out is at most this far from the chord.
    pub tolerance: f64,
    /// Chords shorter than this count as a point (distance to the point instead).
    pub short: f64,
    /// `n × dim` doubles, point after point.
    pub points: Vec<f64>,
}

pub struct Simplified {
    /// False: a decision depended on the last bit of a chord length (plane only) – `keep`
    /// is then meaningless and the caller computes itself.
    pub decided: bool,
    /// Per point: stays.
    pub keep: Vec<bool>,
}

/// Checks sizes and numbers; `run` calls it too.
pub fn check(job: &SimplifyJob) -> Result<(), String> {
    if job.dim != 2 && job.dim != 3 {
        return Err(format!(
            "{} coordinates per point, 2 or 3 are known",
            job.dim
        ));
    }
    if job.points.len() / job.dim * job.dim != job.points.len() {
        return Err(format!(
            "{} numbers are not whole points of {} coordinates",
            job.points.len(),
            job.dim
        ));
    }
    if !(job.tolerance.is_finite() && job.tolerance >= MIN_TOLERANCE) {
        return Err(format!("tolerance {} is not usable", job.tolerance));
    }
    if !(job.short.is_finite() && job.short >= 0.0) {
        return Err(format!("short length {} is not usable", job.short));
    }
    if job.points.iter().any(|v| !v.is_finite()) {
        return Err("a coordinate is not finite".into());
    }
    Ok(())
}

/// What one span says.
enum Verdict {
    /// Nothing in between is above the tolerance.
    Flat,
    /// The point at this position stays, both halves follow.
    Split(usize),
    /// Python's answer depends on the last bit of the chord length.
    Undecided,
}

/// `a · b` as a double and the exact rest (Dekker): `a · b = product + rest`, only with
/// `+ − ×`. Valid while nothing overflows or underflows – the caller checks the range.
fn two_product(a: f64, b: f64) -> (f64, f64) {
    const SPLIT: f64 = 134_217_729.0; // 2^27 + 1
    let p = a * b;
    let t = a * SPLIT;
    let ah = t - (t - a);
    let al = a - ah;
    let t = b * SPLIT;
    let bh = t - (t - b);
    let bl = b - bh;
    (p, ((ah * bh - p) + ah * bl + al * bh) + al * bl)
}

/// Is `len` exactly the length of `(dx, dy)` – squares, sum and root all without rounding?
/// Then every `hypot` that is within one unit in the last place returns `len` itself.
pub(crate) fn exact_length(dx: f64, dy: f64, len: f64) -> bool {
    if !(len > 1e-100 && len < 1e100) {
        return false;
    }
    if dx == 0.0 || dy == 0.0 {
        // Along an axis: the root of a rounded square is the number itself.
        return true;
    }
    let (a, rest_a) = two_product(dx, dx);
    let (b, rest_b) = two_product(dy, dy);
    if rest_a != 0.0 || rest_b != 0.0 {
        return false;
    }
    let s = a + b;
    let bb = s - a;
    if (a - (s - bb)) + (b - bb) != 0.0 {
        return false;
    }
    let (p, rest) = two_product(len, len);
    p == s && rest == 0.0
}

/// The double next to a positive, finite `v`, upwards or downwards.
fn step(v: f64, up: bool) -> f64 {
    let bits = v.to_bits();
    f64::from_bits(if up { bits + 1 } else { bits - 1 })
}

/// The lengths Python's `hypot` can have returned for a chord whose `sqrt(dx² + dy²)` is
/// `len`: `len` alone where that is exact, else its neighbours too.
fn possible_lengths(dx: f64, dy: f64, len: f64) -> ([f64; 2 * NEIGHBOURS + 1], usize) {
    let mut all = [len; 2 * NEIGHBOURS + 1];
    if exact_length(dx, dy, len) {
        return (all, 1);
    }
    let (mut up, mut down) = (len, len);
    for k in 0..NEIGHBOURS {
        up = step(up, true);
        down = step(down, false);
        all[1 + 2 * k] = up;
        all[2 + 2 * k] = down;
    }
    (all, 2 * NEIGHBOURS + 1)
}

struct Plane<'a> {
    x: &'a [f64],
    y: &'a [f64],
    tolerance: f64,
    short: f64,
    /// The numerators of the span in work (reused).
    c: Vec<f64>,
}

impl Plane<'_> {
    fn span(&mut self, i: usize, j: usize) -> Verdict {
        let (px, py) = (self.x[i], self.y[i]);
        let (dx, dy) = (self.x[j] - px, self.y[j] - py);
        let len = (dx * dx + dy * dy).sqrt();
        // Not clearly a chord with a length: Python measures to the point with numpy's
        // hypot, or its `len <= short` hangs on the last bit.
        if !(len.is_finite() && len > self.short * (1.0 + MARGIN)) {
            return Verdict::Undecided;
        }
        self.c.clear();
        let mut largest = -1.0;
        let mut at = 0;
        for m in i + 1..j {
            let c = ((self.x[m] - px) * dy - (self.y[m] - py) * dx).abs();
            if c > largest {
                largest = c;
                at = self.c.len();
            }
            self.c.push(c);
        }
        // An overflow (inf, or NaN from inf − inf) – not a path; let Python have it.
        if !largest.is_finite() || self.c.iter().any(|c| c.is_nan()) {
            return Verdict::Undecided;
        }
        let ratio = largest / len;
        if ratio < self.tolerance * (1.0 - MARGIN) {
            return Verdict::Flat;
        }
        let (lengths, count) = possible_lengths(dx, dy, len);
        let lengths = &lengths[..count];
        if !(ratio > self.tolerance * (1.0 + MARGIN)) {
            // At the tolerance: above it for every possible length, or for none?
            let above = largest / lengths[0] > self.tolerance;
            if lengths[1..]
                .iter()
                .any(|l| (largest / l > self.tolerance) != above)
            {
                return Verdict::Undecided;
            }
            if !above {
                return Verdict::Flat;
            }
        }
        // The first largest quotient. Points whose numerator is clearly smaller cannot
        // reach it; `at` is the first with the largest numerator and always reaches it.
        let near = largest * (1.0 - MARGIN);
        let first_near = self.c[..at].iter().position(|&c| c >= near);
        let Some(first_near) = first_near else {
            return Verdict::Split(i + 1 + at);
        };
        // Nearly equal numerators before it: after the division they may or may not round
        // to the same quotient. Ask every possible length.
        let mut chosen = None;
        for &l in lengths {
            let top = largest / l;
            let mut first = at;
            for (k, &c) in self.c[first_near..at].iter().enumerate() {
                if c >= near && c / l == top {
                    first = first_near + k;
                    break;
                }
            }
            match chosen {
                None => chosen = Some(first),
                Some(before) if before != first => return Verdict::Undecided,
                _ => {}
            }
        }
        Verdict::Split(i + 1 + chosen.unwrap_or(at))
    }
}

struct Space<'a> {
    x: &'a [f64],
    y: &'a [f64],
    z: &'a [f64],
    tolerance: f64,
    short: f64,
}

impl Space<'_> {
    /// Step for step what `schlichten3d_bahn._vereinfacht3d` computes for one span.
    fn span(&self, i: usize, j: usize) -> Verdict {
        let (px, py, pz) = (self.x[i], self.y[i], self.z[i]);
        let (ex, ey, ez) = (self.x[j] - px, self.y[j] - py, self.z[j] - pz);
        let len = (ex * ex + ey * ey + ez * ez).sqrt();
        let short = len < self.short;
        let mut largest = f64::NEG_INFINITY;
        let mut at = i + 1;
        for m in i + 1..j {
            let (qx, qy, qz) = (self.x[m] - px, self.y[m] - py, self.z[m] - pz);
            let distance = if short {
                (qx * qx + qy * qy + qz * qz).sqrt()
            } else {
                let k0 = qy * ez - qz * ey;
                let k1 = qz * ex - qx * ez;
                let k2 = qx * ey - qy * ex;
                (k0 * k0 + k1 * k1 + k2 * k2).sqrt() / len
            };
            if distance.is_nan() {
                // numpy's largest of the span is then NaN, and NaN is not above anything.
                return Verdict::Flat;
            }
            if distance > largest {
                largest = distance;
                at = m;
            }
        }
        if largest > self.tolerance {
            Verdict::Split(at)
        } else {
            Verdict::Flat
        }
    }
}

/// The spans of one open piece, given as the positions of its points in the whole polyline.
fn piece(
    job: &SimplifyJob,
    order: &[usize],
    keep: &mut [bool],
    visits: &mut u64,
) -> Result<bool, String> {
    let n = order.len();
    if n == 0 {
        return Ok(true);
    }
    keep[order[0]] = true;
    keep[order[n - 1]] = true;
    if n < 3 {
        return Ok(true);
    }
    let column =
        |k: usize| -> Vec<f64> { order.iter().map(|&p| job.points[p * job.dim + k]).collect() };
    let (x, y) = (column(0), column(1));
    let z = if job.dim == 3 { column(2) } else { Vec::new() };
    let mut plane = Plane {
        x: &x,
        y: &y,
        tolerance: job.tolerance,
        short: job.short,
        c: Vec::new(),
    };
    let space = Space {
        x: &x,
        y: &y,
        z: &z,
        tolerance: job.tolerance,
        short: job.short,
    };
    let mut open = vec![(0usize, n - 1)];
    while let Some((i, j)) = open.pop() {
        if j <= i + 1 {
            continue;
        }
        *visits += (j - i - 1) as u64;
        if *visits > MAX_VISITS {
            return Err(format!("more than {MAX_VISITS} point visits"));
        }
        let verdict = if job.dim == 3 {
            space.span(i, j)
        } else {
            plane.span(i, j)
        };
        match verdict {
            Verdict::Flat => {}
            Verdict::Split(m) => {
                keep[order[m]] = true;
                open.push((i, m));
                open.push((m, j));
            }
            Verdict::Undecided => return Ok(false),
        }
    }
    Ok(true)
}

/// Which points stay. An error for numbers that are not usable or too much work.
pub fn run(job: &SimplifyJob) -> Result<Simplified, String> {
    check(job)?;
    let n = job.points.len() / job.dim;
    if n < 3 {
        return Ok(Simplified {
            decided: true,
            keep: vec![true; n],
        });
    }
    let mut keep = vec![false; n];
    let mut visits = 0u64;
    let decided = if job.closed {
        // Two halves, the second back to the first point (as Python does it): the ends of
        // each half stay, so point 0 and point n/2 always do.
        let half = n / 2;
        let first: Vec<usize> = (0..=half).collect();
        let second: Vec<usize> = (half..n).chain(std::iter::once(0)).collect();
        piece(job, &first, &mut keep, &mut visits)? && piece(job, &second, &mut keep, &mut visits)?
    } else {
        let all: Vec<usize> = (0..n).collect();
        piece(job, &all, &mut keep, &mut visits)?
    };
    if !decided {
        keep.iter_mut().for_each(|k| *k = false);
    }
    Ok(Simplified { decided, keep })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn job(dim: usize, closed: bool, tolerance: f64, points: &[f64]) -> SimplifyJob {
        SimplifyJob {
            dim,
            closed,
            tolerance,
            short: 1e-9,
            points: points.to_vec(),
        }
    }

    fn kept(result: &Simplified) -> Vec<usize> {
        assert!(result.decided);
        (0..result.keep.len()).filter(|&i| result.keep[i]).collect()
    }

    #[test]
    fn a_straight_line_keeps_its_ends() {
        let points: Vec<f64> = (0..10).flat_map(|i| [i as f64 * 0.7, 2.0]).collect();
        assert_eq!(kept(&run(&job(2, false, 0.01, &points)).unwrap()), [0, 9]);
        let points: Vec<f64> = (0..10)
            .flat_map(|i| [i as f64 * 0.7, 2.0, i as f64 * 0.1])
            .collect();
        assert_eq!(kept(&run(&job(3, false, 0.01, &points)).unwrap()), [0, 9]);
    }

    #[test]
    fn a_corner_stays_and_a_small_bump_goes() {
        // 0.004 off the line: gone at 0.01, kept at 0.002. The corner always stays.
        let points = [0.0, 0.0, 5.0, 0.004, 10.0, 0.0, 10.0, 6.0];
        assert_eq!(
            kept(&run(&job(2, false, 0.01, &points)).unwrap()),
            [0, 2, 3]
        );
        assert_eq!(
            kept(&run(&job(2, false, 0.002, &points)).unwrap()),
            [0, 1, 2, 3]
        );
        let points = [
            0.0, 0.0, 1.0, 5.0, 0.0, 1.004, 10.0, 0.0, 1.0, 10.0, 6.0, 1.0,
        ];
        assert_eq!(
            kept(&run(&job(3, false, 0.01, &points)).unwrap()),
            [0, 2, 3]
        );
        assert_eq!(
            kept(&run(&job(3, false, 0.002, &points)).unwrap()),
            [0, 1, 2, 3]
        );
    }

    #[test]
    fn the_first_of_equal_distances_wins() {
        // Two points exactly 1 above an axis-parallel chord: the first one is taken, then
        // the second is still 1 from the new chords' line … both stay; with a tolerance of
        // 2 none does.
        let points = [0.0, 0.0, 2.0, 1.0, 6.0, 1.0, 8.0, 0.0];
        assert_eq!(
            kept(&run(&job(2, false, 0.5, &points)).unwrap()),
            [0, 1, 2, 3]
        );
        assert_eq!(kept(&run(&job(2, false, 2.0, &points)).unwrap()), [0, 3]);
    }

    #[test]
    fn exactly_at_the_tolerance_is_decided_where_the_length_is_exact() {
        // Chord (4, −3), length exactly 5; the point has numerator exactly 2, distance
        // 2 / 5 – the double 0.4 itself: not above 0.4, so it goes – for every hypot,
        // since 5 is exact.
        let points = [0.0, 3.0, 2.0, 2.0, 4.0, 0.0];
        assert_eq!(kept(&run(&job(2, false, 0.4, &points)).unwrap()), [0, 2]);
        assert!(exact_length(4.0, -3.0, 5.0));
        assert!(exact_length(0.0, -0.3, 0.3));
        assert!(!exact_length(1.0, 1.0, 2f64.sqrt()));
    }

    #[test]
    fn a_decision_on_the_last_bit_is_not_taken() {
        // Chord (1, 1): its length is not a double. A point whose quotient is the tolerance
        // itself for one neighbour of the length and not for another stays open.
        let len = 2f64.sqrt();
        let tolerance = 0.3 / len;
        let points = [0.0, 0.0, 0.3, 0.0, 1.0, 1.0];
        let result = run(&job(2, false, tolerance, &points)).unwrap();
        assert!(!result.decided);
        assert!(result.keep.iter().all(|k| !k));
        // Clearly away from the tolerance it is decided.
        assert_eq!(
            kept(&run(&job(2, false, tolerance * 0.999, &points)).unwrap()),
            [0, 1, 2]
        );
        assert_eq!(
            kept(&run(&job(2, false, tolerance * 1.001, &points)).unwrap()),
            [0, 2]
        );
    }

    #[test]
    fn a_chord_without_length_is_left_to_python_in_the_plane() {
        // Start and end are the same point: Python measures with numpy's hypot.
        let points = [0.0, 0.0, 1.0, 1.0, 0.0, 0.0];
        assert!(!run(&job(2, false, 0.01, &points)).unwrap().decided);
        // In space the distance to the point is plain arithmetic.
        let points = [0.0, 0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0];
        assert_eq!(
            kept(&run(&job(3, false, 0.01, &points)).unwrap()),
            [0, 1, 2]
        );
    }

    #[test]
    fn a_closed_square_keeps_its_corners() {
        // Four corners and the middles of the sides, closed.
        let points = [
            0.0, 0.0, 5.0, 0.0, 10.0, 0.0, 10.0, 5.0, 10.0, 10.0, 5.0, 10.0, 0.0, 10.0, 0.0, 5.0,
        ];
        assert_eq!(
            kept(&run(&job(2, true, 0.01, &points)).unwrap()),
            [0, 2, 4, 6]
        );
        // Open, the last middle stays as the end.
        assert_eq!(
            kept(&run(&job(2, false, 0.01, &points)).unwrap()),
            [0, 2, 4, 6, 7]
        );
    }

    #[test]
    fn few_points_all_stay() {
        assert_eq!(
            kept(&run(&job(2, true, 0.01, &[0.0, 0.0, 1.0, 1.0])).unwrap()),
            [0, 1]
        );
        assert_eq!(
            kept(&run(&job(3, false, 0.01, &[])).unwrap()),
            Vec::<usize>::new()
        );
    }

    #[test]
    fn bad_numbers_are_refused() {
        assert!(run(&job(4, false, 0.01, &[0.0; 8])).is_err());
        assert!(run(&job(2, false, 0.01, &[0.0; 7])).is_err());
        assert!(run(&job(2, false, 0.0, &[0.0; 8])).is_err());
        assert!(run(&job(2, false, f64::NAN, &[0.0; 8])).is_err());
        let mut points = [0.0; 8];
        points[3] = f64::INFINITY;
        assert!(run(&job(2, false, 0.01, &points)).is_err());
    }
}
