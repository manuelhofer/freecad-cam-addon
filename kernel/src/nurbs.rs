//! Rational B-spline (NURBS) surfaces: checking what a caller sent, and the point with its
//! first and second derivatives at a parameter pair.
//!
//! A surface is given the way FreeCAD's `Part.BSplineSurface` gives it: degrees `p`, `q`;
//! the two knot sequences written out with their multiplicities (`UKnotSequence`,
//! `VKnotSequence`); a grid of `n_u × n_v` poles with one weight each; and the rectangle
//! of parameters that is in use. Periodic surfaces are not handled – their knot sequences
//! do not have `poles + degree + 1` entries and are refused.
//!
//! **Evaluation in words** (to carry over to another language):
//!
//! 1. Per direction find the knot span that holds the parameter: the last index `s` with
//!    `knots[s] <= t`, kept within `degree ..= poles − 1` and stepped back over empty spans,
//!    so that the right end of the range belongs to the last span.
//! 2. On that span exactly `degree + 1` basis functions are not zero. Their values come from
//!    the Cox–de Boor recurrence, built up degree by degree (Piegl & Tiller, "The NURBS
//!    Book", A2.2); the values of degree − 1 and degree − 2 are kept on the way.
//! 3. A derivative of a basis function of degree `d` is a difference of two functions of
//!    degree `d − 1`: `N'(i, d) = d · ( N(i, d−1) / (k[i+d] − k[i]) − N(i+1, d−1) /
//!    (k[i+d+1] − k[i+1]) )`. Applied once to the kept degree − 1 values it gives the first
//!    derivatives; applied to the kept degree − 2 values and then once more, the second.
//!    Only differences of knots that span the current knot span occur as divisors, so none
//!    of them is zero.
//! 4. The sums run over the `(p+1) × (q+1)` poles of the span, in homogeneous coordinates
//!    `(w·x, w·y, w·z, w)`: `A = Σ N_u N_v (w·P)`, `W = Σ N_u N_v w`, and the same with the
//!    derivatives of the basis functions.
//! 5. The point is `S = A / W`; its derivatives follow from differentiating `S·W = A`
//!    (quotient rule): `S_u = (A_u − W_u S) / W`, `S_uu = (A_uu − 2 W_u S_u − W_uu S) / W`,
//!    `S_uv = (A_uv − W_u S_v − W_v S_u − W_uv S) / W`, and alike for `v`. A surface whose
//!    weights are all the same skips the division.
//!
//! Nothing here allocates per evaluation; all tables live on the stack.

/// Highest degree taken (OpenCascade's own limit).
pub const MAX_DEGREE: usize = 25;
const ORDER: usize = MAX_DEGREE + 1;

type V = [f64; 3];

/// One surface, checked and ready for evaluation.
pub struct Surface {
    degree_u: usize,
    degree_v: usize,
    n_u: usize,
    n_v: usize,
    knots_u: Vec<f64>,
    knots_v: Vec<f64>,
    /// Poles as (w·x, w·y, w·z, w); pole (i, j) at `i * n_v + j`.
    homogeneous: Vec<[f64; 4]>,
    rational: bool,
    /// The parameter rectangle in use: (u from, u to, v from, v to).
    domain: [f64; 4],
}

/// Point and derivatives of a surface at one parameter pair.
#[derive(Clone, Copy, Debug)]
pub struct Eval {
    pub s: V,
    pub su: V,
    pub sv: V,
    pub suu: V,
    pub suv: V,
    pub svv: V,
}

/// Checks one knot sequence and returns nothing but an error text.
fn check_knots(name: &str, knots: &[f64], degree: usize, poles: usize) -> Result<(), String> {
    if !(1..=MAX_DEGREE).contains(&degree) {
        return Err(format!(
            "degree {degree} along {name}, 1 to {MAX_DEGREE} are known"
        ));
    }
    if poles < degree + 1 {
        return Err(format!(
            "{poles} poles along {name} are too few for degree {degree}"
        ));
    }
    if knots.len() != poles + degree + 1 {
        return Err(format!(
            "{} knots along {name}, but {poles} poles of degree {degree} need {} (periodic surfaces are not taken)",
            knots.len(),
            poles + degree + 1
        ));
    }
    if knots.iter().any(|k| !k.is_finite()) {
        return Err(format!("a knot along {name} is not finite"));
    }
    if knots.windows(2).any(|w| w[1] < w[0]) {
        return Err(format!("the knots along {name} do not ascend"));
    }
    // More than degree + 1 equal knots would leave a basis function without support.
    if knots.windows(degree + 2).any(|w| w[0] == w[degree + 1]) {
        return Err(format!(
            "a knot along {name} is repeated more than {} times",
            degree + 1
        ));
    }
    if !(knots[degree] < knots[poles]) {
        return Err(format!("the knots along {name} span no range"));
    }
    Ok(())
}

/// Fits the range in use into the range of the knots; a hair outside (rounding on the
/// caller's side) is pulled in, more is an error.
fn fit_range(name: &str, from: f64, to: f64, low: f64, high: f64) -> Result<(f64, f64), String> {
    if !from.is_finite() || !to.is_finite() || !(from < to) {
        return Err(format!(
            "the range in use along {name} is empty or not finite"
        ));
    }
    let slack = 1e-9 * (high - low);
    if from < low - slack || to > high + slack {
        return Err(format!(
            "the range in use along {name} ({from} to {to}) leaves the knots ({low} to {high})"
        ));
    }
    let (from, to) = (from.max(low), to.min(high));
    if !(from < to) {
        return Err(format!("the range in use along {name} is empty"));
    }
    Ok((from, to))
}

impl Surface {
    /// A surface from what the caller sent; every number is checked.
    ///
    /// `poles` and `weights` hold pole (i, j) – i along u, j along v – at `i * n_v + j`.
    #[allow(clippy::too_many_arguments)]
    pub fn new(
        degree_u: usize,
        degree_v: usize,
        n_u: usize,
        n_v: usize,
        knots_u: Vec<f64>,
        knots_v: Vec<f64>,
        poles: &[V],
        weights: &[f64],
        domain: [f64; 4],
    ) -> Result<Surface, String> {
        check_knots("u", &knots_u, degree_u, n_u)?;
        check_knots("v", &knots_v, degree_v, n_v)?;
        let count = n_u.checked_mul(n_v).ok_or("too many poles")?;
        if poles.len() != count || weights.len() != count {
            return Err(format!(
                "{} poles and {} weights, but the grid has {count}",
                poles.len(),
                weights.len()
            ));
        }
        if poles.iter().flatten().any(|c| !c.is_finite()) {
            return Err("a pole is not finite".into());
        }
        if weights.iter().any(|&w| !(w > 0.0) || !w.is_finite()) {
            return Err("a weight is not positive and finite".into());
        }
        let (u0, u1) = fit_range("u", domain[0], domain[1], knots_u[degree_u], knots_u[n_u])?;
        let (v0, v1) = fit_range("v", domain[2], domain[3], knots_v[degree_v], knots_v[n_v])?;
        let rational = weights.iter().any(|&w| w != weights[0]);
        let homogeneous = poles
            .iter()
            .zip(weights)
            .map(|(p, &w)| {
                if rational {
                    [p[0] * w, p[1] * w, p[2] * w, w]
                } else {
                    [p[0], p[1], p[2], 1.0]
                }
            })
            .collect();
        Ok(Surface {
            degree_u,
            degree_v,
            n_u,
            n_v,
            knots_u,
            knots_v,
            homogeneous,
            rational,
            domain: [u0, u1, v0, v1],
        })
    }

    /// The parameter rectangle in use: (u from, u to, v from, v to).
    pub fn domain(&self) -> [f64; 4] {
        self.domain
    }

    /// Largest absolute coordinate of a pole – the size of the numbers the surface is
    /// made of, for rounding allowances.
    pub fn size(&self) -> f64 {
        self.homogeneous
            .iter()
            .map(|h| (h[0].abs()).max(h[1].abs()).max(h[2].abs()) / h[3])
            .fold(0.0, f64::max)
    }

    /// Parameters at which to probe the surface along one direction (0: u, 1: v): every
    /// knot span inside the range in use, cut into `pieces` equal parts, ends included.
    pub fn probes(&self, direction: usize, pieces: usize) -> Vec<f64> {
        let (knots, from, to) = if direction == 0 {
            (&self.knots_u, self.domain[0], self.domain[1])
        } else {
            (&self.knots_v, self.domain[2], self.domain[3])
        };
        let mut breaks = vec![from];
        for &k in knots {
            if k > *breaks.last().unwrap() && k < to {
                breaks.push(k);
            }
        }
        breaks.push(to);
        let pieces = pieces.max(1);
        let mut out = Vec::with_capacity((breaks.len() - 1) * pieces + 1);
        for w in breaks.windows(2) {
            for step in 0..pieces {
                out.push(w[0] + (w[1] - w[0]) * step as f64 / pieces as f64);
            }
        }
        out.push(to);
        out
    }

    /// Number of knot spans inside the range in use along one direction.
    pub fn spans(&self, direction: usize) -> usize {
        self.probes(direction, 1).len() - 1
    }

    pub fn degrees(&self) -> (usize, usize) {
        (self.degree_u, self.degree_v)
    }

    /// The point alone.
    pub fn point(&self, u: f64, v: f64) -> V {
        self.eval(u, v).s
    }

    /// Point, first and second derivatives at (u, v). Parameters outside the knots are
    /// evaluated on the first or last span (the polynomial there, continued).
    pub fn eval(&self, u: f64, v: f64) -> Eval {
        let (p, q) = (self.degree_u, self.degree_v);
        let span_u = span(&self.knots_u, p, self.n_u, u);
        let span_v = span(&self.knots_v, q, self.n_v, v);
        let bu = basis(&self.knots_u, span_u, p, u);
        let bv = basis(&self.knots_v, span_v, q, v);
        // Sums in the order S, d/du, d/dv, d²/du², d²/dudv, d²/dv².
        let mut sum = [[0.0_f64; 4]; 6];
        for i in 0..=p {
            let row = (span_u - p + i) * self.n_v + (span_v - q);
            // Along v first: value, first and second derivative of this row of poles.
            let mut along = [[0.0_f64; 4]; 3];
            for (j, pole) in self.homogeneous[row..=row + q].iter().enumerate() {
                for (d, part) in along.iter_mut().enumerate() {
                    let weight = bv[d][j];
                    for k in 0..4 {
                        part[k] += weight * pole[k];
                    }
                }
            }
            for k in 0..4 {
                sum[0][k] += bu[0][i] * along[0][k];
                sum[1][k] += bu[1][i] * along[0][k];
                sum[2][k] += bu[0][i] * along[1][k];
                sum[3][k] += bu[2][i] * along[0][k];
                sum[4][k] += bu[1][i] * along[1][k];
                sum[5][k] += bu[0][i] * along[2][k];
            }
        }
        let xyz = |a: &[f64; 4]| [a[0], a[1], a[2]];
        if !self.rational {
            return Eval {
                s: xyz(&sum[0]),
                su: xyz(&sum[1]),
                sv: xyz(&sum[2]),
                suu: xyz(&sum[3]),
                suv: xyz(&sum[4]),
                svv: xyz(&sum[5]),
            };
        }
        let w = sum[0][3];
        let (wu, wv, wuu, wuv, wvv) = (sum[1][3], sum[2][3], sum[3][3], sum[4][3], sum[5][3]);
        let mut e = Eval {
            s: [0.0; 3],
            su: [0.0; 3],
            sv: [0.0; 3],
            suu: [0.0; 3],
            suv: [0.0; 3],
            svv: [0.0; 3],
        };
        for k in 0..3 {
            let s = sum[0][k] / w;
            let su = (sum[1][k] - wu * s) / w;
            let sv = (sum[2][k] - wv * s) / w;
            e.s[k] = s;
            e.su[k] = su;
            e.sv[k] = sv;
            e.suu[k] = (sum[3][k] - 2.0 * wu * su - wuu * s) / w;
            e.suv[k] = (sum[4][k] - wu * sv - wv * su - wuv * s) / w;
            e.svv[k] = (sum[5][k] - 2.0 * wv * sv - wvv * s) / w;
        }
        e
    }
}

/// The knot span that holds `t`: the last index `s` in `degree ..= poles − 1` with
/// `knots[s] <= t`, stepped back over empty spans (the right end belongs to the last span).
fn span(knots: &[f64], degree: usize, poles: usize, t: f64) -> usize {
    let (mut low, mut high) = (degree, poles);
    while high - low > 1 {
        let mid = (low + high) / 2;
        if knots[mid] <= t {
            low = mid;
        } else {
            high = mid;
        }
    }
    while low > degree && knots[low] >= knots[low + 1] {
        low -= 1;
    }
    low
}

/// Derivatives of the `d + 1` basis functions of degree `d` on a span, from the `d` values
/// (or derivatives) of degree `d − 1` there – step 3 of the head comment.
fn differentiate(knots: &[f64], span: usize, d: usize, lower: &[f64; ORDER]) -> [f64; ORDER] {
    let mut out = [0.0; ORDER];
    for (a, slot) in out.iter_mut().enumerate().take(d + 1) {
        // Function a is N(i, d) with i = span − d + a.
        let mut value = 0.0;
        if a >= 1 {
            value += lower[a - 1] / (knots[span + a] - knots[span + a - d]);
        }
        if a < d {
            value -= lower[a] / (knots[span + a + 1] - knots[span + a + 1 - d]);
        }
        *slot = d as f64 * value;
    }
    out
}

/// Values, first and second derivatives of the `degree + 1` basis functions that are not
/// zero on `span`, at `t`.
fn basis(knots: &[f64], span: usize, degree: usize, t: f64) -> [[f64; ORDER]; 3] {
    let mut n = [0.0; ORDER];
    let mut one_lower = [0.0; ORDER];
    let mut two_lower = [0.0; ORDER];
    let mut left = [0.0; ORDER];
    let mut right = [0.0; ORDER];
    n[0] = 1.0;
    for j in 1..=degree {
        // Here `n` holds the functions of degree j − 1.
        if j == degree {
            one_lower = n;
        } else if j + 1 == degree {
            two_lower = n;
        }
        left[j] = t - knots[span + 1 - j];
        right[j] = knots[span + j] - t;
        let mut saved = 0.0;
        for r in 0..j {
            let part = n[r] / (right[r + 1] + left[j - r]);
            n[r] = saved + right[r + 1] * part;
            saved = left[j - r] * part;
        }
        n[j] = saved;
    }
    let first = differentiate(knots, span, degree, &one_lower);
    let second = if degree >= 2 {
        let lower_first = differentiate(knots, span, degree - 1, &two_lower);
        differentiate(knots, span, degree, &lower_first)
    } else {
        [0.0; ORDER]
    };
    [n, first, second]
}

/// The surfaces of one request, from the two flat lists the wire format and the C interface
/// use: per surface four counts (degree u, degree v, poles along u, poles along v), and one
/// run of numbers – per surface the range in use (u from, u to, v from, v to), the knots
/// along u, the knots along v, the poles (x, y, z; pole (i, j) at `i * n_v + j`), the
/// weights in the same order.
pub fn unpack(shapes: &[[u64; 4]], numbers: &[f64]) -> Result<Vec<Surface>, String> {
    let mut at = 0usize;
    let mut take = |count: usize| -> Result<&[f64], String> {
        let end = at
            .checked_add(count)
            .filter(|&end| end <= numbers.len())
            .ok_or("the numbers of the surfaces end too early")?;
        let part = &numbers[at..end];
        at = end;
        Ok(part)
    };
    let mut surfaces = Vec::with_capacity(shapes.len());
    for (index, shape) in shapes.iter().enumerate() {
        let named = |message: String| format!("surface {index}: {message}");
        let small = |v: u64| usize::try_from(v).ok().filter(|&v| v <= 1 << 24);
        let (Some(degree_u), Some(degree_v), Some(n_u), Some(n_v)) = (
            small(shape[0]),
            small(shape[1]),
            small(shape[2]),
            small(shape[3]),
        ) else {
            return Err(named("degrees or pole counts out of range".into()));
        };
        let count = n_u.checked_mul(n_v).ok_or("too many poles")?;
        let domain = take(4)?;
        let domain = [domain[0], domain[1], domain[2], domain[3]];
        let knots_u = take(n_u + degree_u + 1)?.to_vec();
        let knots_v = take(n_v + degree_v + 1)?.to_vec();
        let poles: Vec<V> = take(count.checked_mul(3).ok_or("too many poles")?)?
            .chunks_exact(3)
            .map(|c| [c[0], c[1], c[2]])
            .collect();
        let weights = take(count)?;
        surfaces.push(
            Surface::new(
                degree_u, degree_v, n_u, n_v, knots_u, knots_v, &poles, weights, domain,
            )
            .map_err(named)?,
        );
    }
    if at != numbers.len() {
        return Err(format!(
            "{} numbers are left over after the last surface",
            numbers.len() - at
        ));
    }
    Ok(surfaces)
}

/// One curve in space (an edge of the part), checked and ready for evaluation. Kept as a
/// surface that does not change along v (every pole twice, degree 1 there), so that curves
/// and surfaces are evaluated by the same code.
pub struct Curve {
    ruled: Surface,
}

impl Curve {
    /// A curve from what the caller sent; every number is checked. `range`: the part of
    /// the parameter in use (from, to).
    pub fn new(
        degree: usize,
        knots: Vec<f64>,
        poles: &[V],
        weights: &[f64],
        range: [f64; 2],
    ) -> Result<Curve, String> {
        if poles.len() != weights.len() {
            return Err(format!(
                "{} poles, but {} weights",
                poles.len(),
                weights.len()
            ));
        }
        let twice: Vec<V> = poles.iter().flat_map(|&p| [p, p]).collect();
        let weights_twice: Vec<f64> = weights.iter().flat_map(|&w| [w, w]).collect();
        let ruled = Surface::new(
            degree,
            1,
            poles.len(),
            2,
            knots,
            vec![0.0, 0.0, 1.0, 1.0],
            &twice,
            &weights_twice,
            [range[0], range[1], 0.0, 1.0],
        )?;
        Ok(Curve { ruled })
    }

    /// The part of the parameter in use: (from, to).
    pub fn range(&self) -> [f64; 2] {
        let d = self.ruled.domain();
        [d[0], d[1]]
    }

    /// Largest absolute coordinate of a pole.
    pub fn size(&self) -> f64 {
        self.ruled.size()
    }

    /// Parameters at which to probe the curve: every knot span in use cut into `pieces`.
    pub fn probes(&self, pieces: usize) -> Vec<f64> {
        self.ruled.probes(0, pieces)
    }

    pub fn spans(&self) -> usize {
        self.ruled.spans(0)
    }

    pub fn degree(&self) -> usize {
        self.ruled.degrees().0
    }

    /// Point, first and second derivative at `t`.
    pub fn eval(&self, t: f64) -> (V, V, V) {
        let e = self.ruled.eval(t, 0.0);
        (e.s, e.su, e.suu)
    }
}

/// The curves of one request from two flat lists: per curve two counts (degree, poles), and
/// one run of numbers – per curve the range in use (from, to), the knots (poles + degree +
/// 1), the poles (x, y, z), the weights.
pub fn unpack_curves(shapes: &[[u64; 2]], numbers: &[f64]) -> Result<Vec<Curve>, String> {
    let mut at = 0usize;
    let mut take = |count: usize| -> Result<&[f64], String> {
        let end = at
            .checked_add(count)
            .filter(|&end| end <= numbers.len())
            .ok_or("the numbers of the curves end too early")?;
        let part = &numbers[at..end];
        at = end;
        Ok(part)
    };
    let mut curves = Vec::with_capacity(shapes.len());
    for (index, shape) in shapes.iter().enumerate() {
        let named = |message: String| format!("curve {index}: {message}");
        let small = |v: u64| usize::try_from(v).ok().filter(|&v| v <= 1 << 24);
        let (Some(degree), Some(n)) = (small(shape[0]), small(shape[1])) else {
            return Err(named("degree or pole count out of range".into()));
        };
        let range = take(2)?;
        let range = [range[0], range[1]];
        let knots = take(n + degree + 1)?.to_vec();
        let poles: Vec<V> = take(n.checked_mul(3).ok_or("too many poles")?)?
            .chunks_exact(3)
            .map(|c| [c[0], c[1], c[2]])
            .collect();
        let weights = take(n)?;
        curves.push(Curve::new(degree, knots, &poles, weights, range).map_err(named)?);
    }
    if at != numbers.len() {
        return Err(format!(
            "{} numbers are left over after the last curve",
            numbers.len() - at
        ));
    }
    Ok(curves)
}

#[cfg(test)]
pub(crate) mod tests {
    use super::*;

    /// Clamped knots with evenly spaced inner ones over 0 … 1.
    pub fn clamped(degree: usize, poles: usize) -> Vec<f64> {
        let inner = poles - degree - 1;
        let mut knots = vec![0.0; degree + 1];
        for i in 1..=inner {
            knots.push(i as f64 / (inner + 1) as f64);
        }
        knots.extend(std::iter::repeat_n(1.0, degree + 1));
        knots
    }

    /// A wavy bicubic surface over 0 … 100 mm × 0 … 80 mm, `n × n` poles, a few weights
    /// off 1 when `rational`.
    pub fn wavy(n: usize, rational: bool) -> Surface {
        let mut poles = Vec::new();
        let mut weights = Vec::new();
        for i in 0..n {
            for j in 0..n {
                let (a, b) = (i as f64 / (n - 1) as f64, j as f64 / (n - 1) as f64);
                poles.push([
                    100.0 * a + 2.0 * (7.0 * b).sin(),
                    80.0 * b + 1.5 * (5.0 * a).cos(),
                    6.0 * (4.0 * a).sin() * (3.0 * b).cos() + 3.0 * a * b,
                ]);
                weights.push(if rational {
                    1.0 + 0.4 * ((i * 3 + j * 5) % 4) as f64
                } else {
                    1.0
                });
            }
        }
        Surface::new(
            3,
            3,
            n,
            n,
            clamped(3, n),
            clamped(3, n),
            &poles,
            &weights,
            [0.0, 1.0, 0.0, 1.0],
        )
        .unwrap()
    }

    /// One basis function by the textbook recursion – slow, and written without looking at
    /// `basis` above.
    fn cox_de_boor(knots: &[f64], i: usize, d: usize, t: f64, last: bool) -> f64 {
        if d == 0 {
            let inside = knots[i] <= t && t < knots[i + 1];
            let at_end = last && t == knots[i + 1] && knots[i] < knots[i + 1];
            return if inside || at_end { 1.0 } else { 0.0 };
        }
        let mut value = 0.0;
        let a = knots[i + d] - knots[i];
        if a > 0.0 {
            value += (t - knots[i]) / a * cox_de_boor(knots, i, d - 1, t, last);
        }
        let b = knots[i + d + 1] - knots[i + 1];
        if b > 0.0 {
            value += (knots[i + d + 1] - t) / b * cox_de_boor(knots, i + 1, d - 1, t, last);
        }
        value
    }

    fn slow_point(s: &Surface, u: f64, v: f64) -> V {
        let (mut sum, mut weight) = ([0.0; 3], 0.0);
        let end_u = u == *s.knots_u.last().unwrap();
        let end_v = v == *s.knots_v.last().unwrap();
        for i in 0..s.n_u {
            let nu = cox_de_boor(&s.knots_u, i, s.degree_u, u, end_u);
            if nu == 0.0 {
                continue;
            }
            for j in 0..s.n_v {
                let b = nu * cox_de_boor(&s.knots_v, j, s.degree_v, v, end_v);
                let h = s.homogeneous[i * s.n_v + j];
                for k in 0..3 {
                    sum[k] += b * h[k];
                }
                weight += b * h[3];
            }
        }
        [sum[0] / weight, sum[1] / weight, sum[2] / weight]
    }

    #[test]
    fn point_matches_the_textbook_recursion() {
        for rational in [false, true] {
            let s = wavy(9, rational);
            for a in 0..=20 {
                for b in 0..=20 {
                    let (u, v) = (a as f64 / 20.0, b as f64 / 20.0);
                    let (fast, slow) = (s.point(u, v), slow_point(&s, u, v));
                    for k in 0..3 {
                        assert!(
                            (fast[k] - slow[k]).abs() < 1e-12,
                            "({u}, {v}): {fast:?} vs {slow:?}"
                        );
                    }
                }
            }
        }
    }

    #[test]
    fn derivatives_match_differences() {
        // Central differences of the slow point against the analytic derivatives.
        for rational in [false, true] {
            let s = wavy(8, rational);
            let h = 1e-4;
            for (u, v) in [(0.13, 0.71), (0.5, 0.5), (0.87, 0.09), (0.31, 0.33)] {
                let e = s.eval(u, v);
                let p = |du: f64, dv: f64| slow_point(&s, u + du, v + dv);
                for k in 0..3 {
                    let su = (p(h, 0.0)[k] - p(-h, 0.0)[k]) / (2.0 * h);
                    let sv = (p(0.0, h)[k] - p(0.0, -h)[k]) / (2.0 * h);
                    let suu = (p(h, 0.0)[k] - 2.0 * p(0.0, 0.0)[k] + p(-h, 0.0)[k]) / (h * h);
                    let svv = (p(0.0, h)[k] - 2.0 * p(0.0, 0.0)[k] + p(0.0, -h)[k]) / (h * h);
                    let suv =
                        (p(h, h)[k] - p(h, -h)[k] - p(-h, h)[k] + p(-h, -h)[k]) / (4.0 * h * h);
                    let scale = 1.0 + e.suu[k].abs() + e.svv[k].abs();
                    assert!((e.su[k] - su).abs() < 1e-4 * scale, "su {} {}", e.su[k], su);
                    assert!((e.sv[k] - sv).abs() < 1e-4 * scale, "sv {} {}", e.sv[k], sv);
                    assert!(
                        (e.suu[k] - suu).abs() < 2e-3 * scale,
                        "suu {} {suu}",
                        e.suu[k]
                    );
                    assert!(
                        (e.svv[k] - svv).abs() < 2e-3 * scale,
                        "svv {} {svv}",
                        e.svv[k]
                    );
                    assert!(
                        (e.suv[k] - suv).abs() < 2e-3 * scale,
                        "suv {} {suv}",
                        e.suv[k]
                    );
                }
            }
        }
    }

    #[test]
    fn a_rational_arc_is_a_circle() {
        // Quarter circle of radius 5 as a rational quadratic, swept 3 along z.
        let w = std::f64::consts::FRAC_1_SQRT_2;
        let poles = [
            [5.0, 0.0, 0.0],
            [5.0, 0.0, 3.0],
            [5.0, 5.0, 0.0],
            [5.0, 5.0, 3.0],
            [0.0, 5.0, 0.0],
            [0.0, 5.0, 3.0],
        ];
        let s = Surface::new(
            2,
            1,
            3,
            2,
            vec![0.0, 0.0, 0.0, 1.0, 1.0, 1.0],
            vec![0.0, 0.0, 1.0, 1.0],
            &poles,
            &[1.0, 1.0, w, w, 1.0, 1.0],
            [0.0, 1.0, 0.0, 1.0],
        )
        .unwrap();
        for a in 0..=10 {
            let e = s.eval(a as f64 / 10.0, 0.3);
            let radius = (e.s[0] * e.s[0] + e.s[1] * e.s[1]).sqrt();
            assert!((radius - 5.0).abs() < 1e-14 && (e.s[2] - 0.9).abs() < 1e-14);
            // The tangent along u is square to the radius, the curvature points inwards.
            assert!((e.su[0] * e.s[0] + e.su[1] * e.s[1]).abs() < 1e-12);
            assert!((e.sv[2] - 3.0).abs() < 1e-13);
        }
    }

    #[test]
    fn broken_surfaces_are_refused() {
        let plane = |knots_u: Vec<f64>, weights: [f64; 4], domain: [f64; 4], pole: f64| {
            Surface::new(
                1,
                1,
                2,
                2,
                knots_u,
                vec![0.0, 0.0, 1.0, 1.0],
                &[
                    [0.0, 0.0, 0.0],
                    [0.0, 1.0, 0.0],
                    [1.0, 0.0, 0.0],
                    [1.0, 1.0, pole],
                ],
                &weights,
                domain,
            )
            .is_err()
        };
        let good = vec![0.0, 0.0, 1.0, 1.0];
        let unit = [0.0, 1.0, 0.0, 1.0];
        assert!(!plane(good.clone(), [1.0; 4], unit, 0.0));
        assert!(plane(vec![0.0, 0.0, 1.0], [1.0; 4], unit, 0.0)); // a knot is missing
        assert!(plane(vec![0.0, 1.0, 0.5, 1.0], [1.0; 4], unit, 0.0)); // not ascending
        assert!(plane(vec![0.0, 0.0, 0.0, 0.0], [1.0; 4], unit, 0.0)); // no range
        assert!(plane(vec![0.0, f64::NAN, 1.0, 1.0], [1.0; 4], unit, 0.0));
        assert!(plane(good.clone(), [1.0, 0.0, 1.0, 1.0], unit, 0.0)); // weight 0
        assert!(plane(good.clone(), [1.0, -1.0, 1.0, 1.0], unit, 0.0));
        assert!(plane(good.clone(), [1.0; 4], [0.0, 2.0, 0.0, 1.0], 0.0)); // range leaves knots
        assert!(plane(good.clone(), [1.0; 4], [0.5, 0.5, 0.0, 1.0], 0.0)); // empty range
        assert!(plane(good.clone(), [1.0; 4], unit, f64::INFINITY));
        // Flat lists: too few numbers, numbers left over, absurd counts.
        let numbers = [
            0.0, 1.0, 0.0, 1.0, 0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0,
            0.0, 1.0, 0.0, 0.0, 1.0, 1.0, 0.0, 1.0, 1.0, 1.0, 1.0,
        ];
        assert_eq!(unpack(&[[1, 1, 2, 2]], &numbers).unwrap().len(), 1);
        assert!(unpack(&[[1, 1, 2, 2]], &numbers[..27]).is_err());
        assert!(unpack(&[[1, 1, 2, 2]], &[&numbers[..], &[0.0]].concat()).is_err());
        assert!(unpack(&[[1, 1, u64::MAX, 2]], &numbers).is_err());
        assert!(unpack(&[[99, 1, 2, 2]], &numbers).is_err());
    }
}
