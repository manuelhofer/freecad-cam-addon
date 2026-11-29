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

    #[inline]
    fn height(&self, rho: f64) -> f64 {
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
}

#[derive(Clone, Debug)]
pub struct Profile {
    segments: Vec<Segment>,
    pub radius: f64,
    /// Only one flat disc: the plain end mill. Its edge contact has a closed form.
    pub flat_only: bool,
}

impl Profile {
    pub fn new(segments: Vec<Segment>) -> Result<Profile, String> {
        let last = segments.last().ok_or("tool profile is empty")?;
        let radius = last.rho_to;
        if !(radius > 0.0) {
            return Err("tool radius must be positive".into());
        }
        let flat_only = segments.len() == 1 && matches!(segments[0].kind, Kind::Flat);
        Ok(Profile {
            segments,
            radius,
            flat_only,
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

    /// The distance from the axis at which a plane with slope `gradient` (rise per mm)
    /// touches the tool face: where `gradient * rho - height(rho)` is largest. That
    /// expression is concave for a convex profile, so a golden-section search finds it.
    pub fn contact_rho(&self, gradient: f64) -> f64 {
        if self.flat_only {
            return if gradient > 0.0 { self.radius } else { 0.0 };
        }
        golden_max(0.0, self.radius, |rho| gradient * rho - self.height(rho)).0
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
