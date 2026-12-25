//! The tool profile: the face of a milling cutter as a rotationally symmetric curve
//! `z = height(rho)` – `rho` is the distance from the tool axis, `z` the height above the
//! tool tip. It is a sequence of pieces from the tip (rho = 0) outwards, exactly as the
//! addon describes it (`camaddon/fraeserform.py`, class `Form`):
//!
//! * `Flat`  – a disc at constant height (the end mill, the flat of a bull-nose cutter)
//! * `Line`  – a cone piece (chamfer cutter, taper)
//! * `Arc`   – the lower half of a circle (ball, corner radius)
//! * `Hollow` – the upper half of a circle (concave fillet; stock cutting only)
//!
//! The drop-cutter needs the profile to be convex (height grows at least linearly
//! outwards). The addon guarantees that by replacing hollow pieces with their chord
//! (`Form.aussen()`) before it sends the profile.

#[derive(Clone, Copy, Debug)]
pub enum Kind {
    Flat,
    Line,
    Arc,
    /// The upper half of a circle: a concave fillet (corner-rounding cutter). Allowed
    /// for cutting stock, where the true shape matters; the drop cutter needs a convex
    /// profile and gets such pieces replaced by their chord.
    Hollow,
}

#[derive(Clone, Copy, Debug)]
pub struct Segment {
    pub kind: Kind,
    pub rho_from: f64,
    pub rho_to: f64,
    pub z_from: f64,
    pub z_to: f64,
    pub centre_rho: f64,
    pub centre_z: f64,
    pub radius: f64,
}

impl Segment {
    pub fn from_wire(v: &[f64]) -> Result<Segment, String> {
        let kind = match v[0] as i64 {
            0 => Kind::Flat,
            1 => Kind::Line,
            2 => Kind::Arc,
            3 => Kind::Hollow,
            other => return Err(format!("unknown profile piece {other}")),
        };
        Ok(Segment {
            kind,
            rho_from: v[1],
            rho_to: v[2],
            z_from: v[3],
            z_to: v[4],
            centre_rho: v[5],
            centre_z: v[6],
            radius: v[7],
        })
    }

    /// Height of this piece at `rho`, which must lie on it.
    #[inline]
    pub(crate) fn height(&self, rho: f64) -> f64 {
        match self.kind {
            Kind::Flat => self.z_from,
            Kind::Line => {
                let width = self.rho_to - self.rho_from;
                if width <= 1e-9 {
                    self.z_from
                } else {
                    self.z_from + (rho - self.rho_from) * ((self.z_to - self.z_from) / width)
                }
            }
            Kind::Arc => {
                let d = rho - self.centre_rho;
                self.centre_z - (self.radius * self.radius - d * d).max(0.0).sqrt()
            }
            Kind::Hollow => {
                let d = rho - self.centre_rho;
                self.centre_z + (self.radius * self.radius - d * d).max(0.0).sqrt()
            }
        }
    }

    #[inline]
    fn height_and_slope(&self, rho: f64) -> (f64, f64) {
        match self.kind {
            Kind::Flat => (self.z_from, 0.0),
            Kind::Line => {
                let width = self.rho_to - self.rho_from;
                if width <= 1e-9 {
                    (self.z_from, 0.0)
                } else {
                    let slope = (self.z_to - self.z_from) / width;
                    (self.z_from + (rho - self.rho_from) * slope, slope)
                }
            }
            Kind::Arc => {
                let d = rho - self.centre_rho;
                let h = (self.radius * self.radius - d * d).max(0.0).sqrt();
                let slope = if h > 1e-12 { d / h } else { 1e12 };
                (self.centre_z - h, slope)
            }
            Kind::Hollow => {
                let d = rho - self.centre_rho;
                let h = (self.radius * self.radius - d * d).max(0.0).sqrt();
                let slope = if h > 1e-12 { -d / h } else { -1e12 };
                (self.centre_z + h, slope)
            }
        }
    }
}

#[derive(Clone, Debug)]
pub struct Profile {
    segments: Vec<Segment>,
    pub radius: f64,
    /// Only one flat disc: the plain end mill. Its edge contact has a closed form.
    pub flat_only: bool,
    /// Only one full ball arc centred on the axis: the ball-end mill (the addon's
    /// `Form.nur_kugel`). The bar stock (`bar_stock.rs`) cuts it as a sphere, like the
    /// addon does. The drop cutter does not use it: a closed form for the ball's edge
    /// contact was tried and removed, because at a tie (edge exactly one radius beside the
    /// axis) it left the result of the search every other tool shape goes through.
    pub ball_only: bool,
    /// Radius of an initial flat disc (0.0 if the tip is not flat), plus its height.
    pub flat_radius: f64,
    pub flat_z: f64,
}

impl Profile {
    pub fn new(segments: Vec<Segment>) -> Result<Profile, String> {
        let last = segments.last().ok_or("tool profile is empty")?;
        let radius = last.rho_to;
        if !(radius > 0.0) {
            return Err("tool radius must be positive".into());
        }
        let flat_only = segments.len() == 1 && matches!(segments[0].kind, Kind::Flat);
        let ball_only = segments.len() == 1
            && matches!(segments[0].kind, Kind::Arc)
            && segments[0].centre_rho.abs() < 1e-12
            && (segments[0].radius - radius).abs() < 1e-12;
        let (flat_radius, flat_z) = if matches!(segments[0].kind, Kind::Flat) {
            (segments[0].rho_to, segments[0].z_from)
        } else {
            (0.0, 0.0)
        };
        Ok(Profile {
            segments,
            radius,
            flat_only,
            ball_only,
            flat_radius,
            flat_z,
        })
    }

    /// Height of the tool face above the tip at distance `rho` from the axis
    /// (`rho` is clamped to the tool radius).
    #[inline]
    pub fn height(&self, rho: f64) -> f64 {
        let rho = rho.min(self.radius);
        for segment in &self.segments {
            if rho <= segment.rho_to {
                return segment.height(rho);
            }
        }
        self.segments[self.segments.len() - 1].height(rho)
    }

    /// Height and radial derivative `dz/drho` at distance `rho` from the axis.
    /// Returns `(f64::INFINITY, 0.0)` when `rho > self.radius`.
    #[inline]
    pub fn height_and_slope(&self, rho: f64) -> (f64, f64) {
        if rho > self.radius {
            return (f64::INFINITY, 0.0);
        }
        for segment in &self.segments {
            if rho <= segment.rho_to {
                return segment.height_and_slope(rho);
            }
        }
        self.segments[self.segments.len() - 1].height_and_slope(rho)
    }

    /// The distance from the axis at which a plane with slope `gradient` (rise per mm)
    /// touches the tool face: where `gradient * rho - height(rho)` is largest. For a
    /// convex profile the slope of the face only grows outwards, so the contact is where
    /// that slope reaches `gradient` – found piece by piece in closed form.
    pub fn contact_rho(&self, gradient: f64) -> f64 {
        if !(gradient > 0.0) {
            return 0.0;
        }
        for s in &self.segments {
            match s.kind {
                Kind::Flat => {}
                Kind::Line => {
                    let width = s.rho_to - s.rho_from;
                    if width > 1e-9 && (s.z_to - s.z_from) / width >= gradient {
                        return s.rho_from;
                    }
                }
                Kind::Arc | Kind::Hollow => {
                    // Slope of the lower half of a circle at rho: d / sqrt(r² - d²).
                    let slope = |rho: f64| {
                        let d = rho - s.centre_rho;
                        let under = (s.radius * s.radius - d * d).max(0.0).sqrt();
                        if under > 0.0 {
                            d / under
                        } else if d > 0.0 {
                            f64::INFINITY
                        } else {
                            0.0
                        }
                    };
                    if slope(s.rho_from) >= gradient {
                        return s.rho_from;
                    }
                    if slope(s.rho_to) > gradient {
                        let rho =
                            s.centre_rho + s.radius * gradient / (1.0 + gradient * gradient).sqrt();
                        return rho.clamp(s.rho_from, s.rho_to);
                    }
                }
            }
        }
        self.radius
    }
}

const GOLDEN: f64 = 0.618_033_988_749_894_9;
/// 48 steps narrow the interval by 0.618^48 ≈ 1e-10 of its length.
const GOLDEN_STEPS: usize = 48;

/// Maximum of a concave function on [a, b]: (argument, value). The ends are checked too.
#[inline]
pub fn golden_max(mut a: f64, mut b: f64, f: impl Fn(f64) -> f64) -> (f64, f64) {
    let (a0, b0) = (a, b);
    let mut c = b - GOLDEN * (b - a);
    let mut d = a + GOLDEN * (b - a);
    let (mut fc, mut fd) = (f(c), f(d));
    for _ in 0..GOLDEN_STEPS {
        if fc > fd {
            b = d;
            d = c;
            fd = fc;
            c = b - GOLDEN * (b - a);
            fc = f(c);
        } else {
            a = c;
            c = d;
            fc = fd;
            d = a + GOLDEN * (b - a);
            fd = f(d);
        }
    }
    let mut best = if fc > fd { (c, fc) } else { (d, fd) };
    for end in [a0, b0] {
        let value = f(end);
        if value > best.1 {
            best = (end, value);
        }
    }
    best
}

/// As `golden_max`, for a caller that only wants a maximum above `best`: gives up (−∞) as
/// soon as the maximum provably stays below it. A concave function lies below the line
/// through any two of its points outside of them. With the four places a < c < d < b of the
/// search this bounds it everywhere: left of c and right of d by the line through c and d,
/// between them by the lines a–c and b–d; the ratios of the distances are the golden ones at
/// every step. A search that is not given up runs the same steps as `golden_max` and gives
/// the same bits.
#[inline]
pub fn golden_max_above(mut a: f64, mut b: f64, best: f64, f: impl Fn(f64) -> f64) -> (f64, f64) {
    // Later the interval is too short for the ratios (rounding), and little is left to save.
    const BOUNDED_STEPS: usize = 20;
    // 1.618 and 0.618, rounded up, and room for the rounding of the values.
    const OUTSIDE: f64 = 1.62;
    const BETWEEN: f64 = 0.62;
    const SLACK: f64 = 1e-6;
    let mut c = b - GOLDEN * (b - a);
    let mut d = a + GOLDEN * (b - a);
    let (mut fc, mut fd) = (f(c), f(d));
    let ends = [(a, f(a)), (b, f(b))];
    let (mut fa, mut fb) = (ends[0].1, ends[1].1);
    for step in 0..GOLDEN_STEPS {
        if step < BOUNDED_STEPS {
            let outside = fc.max(fd) + OUTSIDE * (fc - fd).abs();
            let between =
                (fc + BETWEEN * (fc - fa).max(0.0)).min(fd + BETWEEN * (fd - fb).max(0.0));
            if outside.max(between) + SLACK <= best {
                return (a, f64::NEG_INFINITY);
            }
        }
        if fc > fd {
            b = d;
            fb = fd;
            d = c;
            fd = fc;
            c = b - GOLDEN * (b - a);
            fc = f(c);
        } else {
            a = c;
            fa = fc;
            c = d;
            fc = fd;
            d = a + GOLDEN * (b - a);
            fd = f(d);
        }
    }
    let mut top = if fc > fd { (c, fc) } else { (d, fd) };
    for end in ends {
        if end.1 > top.1 {
            top = end;
        }
    }
    top
}

#[cfg(test)]
mod tests {
    use super::*;

    fn piece(
        kind: Kind,
        from: f64,
        to: f64,
        z_from: f64,
        z_to: f64,
        c: (f64, f64),
        r: f64,
    ) -> Segment {
        Segment {
            kind,
            rho_from: from,
            rho_to: to,
            z_from,
            z_to,
            centre_rho: c.0,
            centre_z: c.1,
            radius: r,
        }
    }

    /// The closed form must agree with a plain search, for every kind of tool.
    #[test]
    fn contact_matches_a_search() {
        let tools = vec![
            vec![piece(Kind::Flat, 0.0, 6.0, 0.0, 0.0, (0.0, 0.0), 0.0)],
            vec![piece(Kind::Arc, 0.0, 3.0, 0.0, 3.0, (0.0, 3.0), 3.0)],
            vec![
                piece(Kind::Flat, 0.0, 4.0, 0.0, 0.0, (0.0, 0.0), 0.0),
                piece(Kind::Arc, 4.0, 5.0, 0.0, 1.0, (4.0, 1.0), 1.0),
            ],
            vec![
                piece(Kind::Flat, 0.0, 0.5, 0.0, 0.0, (0.0, 0.0), 0.0),
                piece(Kind::Line, 0.5, 4.0, 0.0, 3.5, (0.0, 0.0), 0.0),
            ],
        ];
        for pieces in tools {
            let profile = Profile::new(pieces).unwrap();
            for step in 0..200 {
                let g = step as f64 * 0.05;
                let exact = profile.contact_rho(g);
                let searched = golden_max(0.0, profile.radius, |rho| g * rho - profile.height(rho));
                let value = g * exact - profile.height(exact);
                assert!(
                    (value - searched.1).abs() < 1e-9,
                    "slope {g}: {value} vs {}",
                    searched.1
                );
            }
        }
    }

    /// Same bits as the plain search where the maximum is above `best`, and never given up
    /// there – for concave functions of every slope, with the maximum inside or at an end.
    #[test]
    fn giving_up_never_costs_a_maximum() {
        let profile = Profile::new(vec![
            piece(Kind::Flat, 0.0, 2.0, 0.0, 0.0, (0.0, 0.0), 0.0),
            piece(Kind::Arc, 2.0, 5.0, 0.0, 3.0, (2.0, 3.0), 3.0),
        ])
        .unwrap();
        let mut given_up = 0;
        for k in 0..4000 {
            let (rise, off) = ((k % 41) as f64 * 0.15 - 3.0, (k % 53) as f64 * 0.1);
            let half = (25.0 - off * off).max(0.0).sqrt();
            let (from, to) = (
                -half * ((k % 7) as f64 / 6.0),
                half * ((k % 5) as f64 / 4.0),
            );
            let f = |t: f64| t * rise - profile.height(t.hypot(off));
            let plain = golden_max(from, to, f);
            for above in [-1.0, -1e-3, -1e-9, 0.0, 1e-9, 1e-3, 1.0, f64::NEG_INFINITY] {
                let best = plain.1 + above;
                let got = golden_max_above(from, to, best, f);
                if got.1 == f64::NEG_INFINITY {
                    given_up += 1;
                    assert!(plain.1 <= best, "case {k}: {} given up for {best}", plain.1);
                } else {
                    assert_eq!(got, plain, "case {k}");
                }
            }
        }
        assert!(given_up > 4000, "given up only {given_up} times");
    }
}
