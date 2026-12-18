//! The cleared area of the adaptive clearing port and the area a tool step cuts
//! (`ClearedArea` and `Adaptive2d::CalcCutArea` of `Adaptive.cpp`).
//!
//! The cleared area is a set of polygons in integer units: everything the tool has swept so
//! far. It grows by the union with the offset of a piece of tool path. Asking how much a
//! step would cut needs only what lies near the tool, so the polygons are cut down to a
//! window around the tool and that window is kept until the tool leaves it or the area
//! changes.

use super::geom::*;
use clipper2_rs::EndType;

pub struct ClearedArea {
    cleared: Paths64,
    window: Paths64,
    clipped: Paths64,
    tool_radius: i64,
    bb_window: BoundBox,
    bb_focus: BoundBox,
    clipped_invalid: bool,
    /// Counts the changes of the area (for what is derived from it and kept).
    version: u64,
}

/// The window kept around the tool is this many times the size that was asked for.
const WINDOW_SCALE: i64 = 10;

fn square(center: Point64, half: i64) -> Path64 {
    vec![
        pt(center.x - half, center.y - half),
        pt(center.x + half, center.y - half),
        pt(center.x + half, center.y + half),
        pt(center.x - half, center.y + half),
    ]
}

impl ClearedArea {
    pub fn new(tool_radius: i64, paths: Paths64) -> Self {
        ClearedArea {
            cleared: paths,
            window: Vec::new(),
            clipped: Vec::new(),
            tool_radius,
            bb_window: BoundBox::default(),
            bb_focus: BoundBox::default(),
            clipped_invalid: true,
            version: 0,
        }
    }

    /// `AddClearedPaths`: union with polygons.
    pub fn add(&mut self, paths: &Paths64) -> R<()> {
        let joined = union2(&self.cleared, paths)?;
        self.cleared = simplify_filter_pancakes(&joined, CLEAN_POLYGONS_TOLERANCE);
        self.clipped_invalid = true;
        self.version += 1;
        Ok(())
    }

    /// `ExpandCleared`: union with what the tool sweeps along a path (one unit more than
    /// the radius).
    pub fn expand(&mut self, tool_path: &[Point64]) -> R<()> {
        if tool_path.is_empty() {
            return Ok(());
        }
        let cover = offset_path(tool_path, (self.tool_radius + 1) as f64, EndType::Round)?;
        // DBGTMP begin
        fn dbg_hash(ps: &Paths64) -> u64 { let mut h: u64 = 1469598103934665603; for p in ps { h = (h ^ 0xff).wrapping_mul(1099511628211); for q in p { h = (h ^ q.x as u64).wrapping_mul(1099511628211); h = (h ^ q.y as u64).wrapping_mul(1099511628211); } } h }
        fn dbg_dump(n: &str, ps: &Paths64) { for (i, p) in ps.iter().enumerate() { eprintln!("{} {} n {}", n, i, p.len()); for q in p { eprintln!("{} {} {}", n, q.x, q.y); } } }
        static C: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);
        let dbg_exp = C.fetch_add(1, std::sync::atomic::Ordering::SeqCst) + 1;
        let full = std::env::var("DBG_EXP").ok().and_then(|v| v.parse::<usize>().ok()) == Some(dbg_exp);
        let (h0, h1) = (dbg_hash(&self.cleared), dbg_hash(&cover));
        if full { dbg_dump("BEFORE", &self.cleared); dbg_dump("TOOLPATH", &vec![tool_path.to_vec()]); dbg_dump("COVER", &cover); }
        let joined = union2(&self.cleared, &cover)?;
        let h2 = dbg_hash(&joined);
        if full { dbg_dump("UNION", &joined); }
        let after = simplify_filter_pancakes(&joined, CLEAN_POLYGONS_TOLERANCE);
        if full { dbg_dump("AFTER", &after); }
        eprintln!("EXP {} before {:016x} cover {:016x} union {:016x} after {:016x}", dbg_exp, h0, h1, h2, dbg_hash(&after));
        // DBGTMP end
        self.add(&cover)
    }

    pub fn get(&self) -> &Paths64 {
        &self.cleared
    }

    pub fn version(&self) -> u64 {
        self.version
    }

    /// Whether `point` lies in the area moved inwards by `inward` (> 0) – what the
    /// original asks of the offset of the whole area after every step of a way out.
    ///
    /// The offset polygons follow the true offset to within two units (corners rounded to
    /// the grid, arcs as chords 0.25 units off). So the distance of the point from the
    /// nearest edge settles it wherever it is more than 4 units away from `inward`; only
    /// in between is the offset computed, as in the original. (Cutting the area to a
    /// window around the point and offsetting that is *not* the same: where the cut
    /// shortens a long edge, the offset of the edge moves by a fraction of a unit.)
    pub fn contains_inward(&self, point: Point64, inward: f64) -> R<bool> {
        const SURE: f64 = 4.0;
        let nearest = distance_point_to_paths_sqrd(&self.cleared, point)
            .dist_sqrd
            .sqrt();
        if nearest < inward - SURE {
            return Ok(false);
        }
        if nearest > inward + SURE {
            return Ok(nesting_level(&[point], &self.cleared) % 2 == 1);
        }
        let moved = offset_paths(&self.cleared, -inward)?;
        Ok(nesting_level(&[point], &moved) % 2 == 1)
    }

    /// `GetBoundedClearedAreaClipped`: the cleared polygons inside the square of half side
    /// `delta` around the tool. Served from the last answer while the square asked for
    /// lies inside the last one; otherwise cut out of a ten times larger window, which is
    /// itself only cut anew when the tool leaves it.
    fn bounded(&mut self, tool_pos: Point64, delta: i64) -> R<&Paths64> {
        let tool_bb = BoundBox::of_circle(tool_pos, delta);
        if !self.clipped_invalid && self.bb_focus.contains(&tool_bb) {
            return Ok(&self.clipped);
        }
        if self.clipped_invalid || !self.bb_window.contains(&tool_bb) {
            let delta_window = delta * WINDOW_SCALE;
            self.bb_window = BoundBox::of_circle(tool_pos, delta_window);
            self.window = intersect(&vec![square(tool_pos, delta_window)], &self.cleared)?;
        }
        self.bb_focus = BoundBox::of_circle(tool_pos, delta);
        self.clipped = intersect(&vec![square(tool_pos, delta)], &self.window)?;
        self.clipped_invalid = false;
        Ok(&self.clipped)
    }
}

/// Buffers of [`calc_cut_area`], kept between calls so that the innermost loop of the
/// whole computation does not allocate.
#[derive(Default)]
pub struct CutAreaScratch {
    polygons: Vec<Vec<Vec2>>,
    used: usize,
    xs: Vec<f64>,
    ys: Vec<(f64, usize, usize)>,
    outside: Vec<bool>,
}

/// `Line2CircleIntersect`, clamped to the segment: appends the x of every crossing.
#[inline]
fn line_circle_xs(c: Point64, radius: f64, p1: Vec2, p2: Vec2, xs: &mut Vec<f64>) {
    let dx = p2.x - p1.x;
    let dy = p2.y - p1.y;
    let lcx = p1.x - c.x as f64;
    let lcy = p1.y - c.y as f64;
    let a = dx * dx + dy * dy;
    let b = 2.0 * dx * lcx + 2.0 * dy * lcy;
    let cc = lcx * lcx + lcy * lcy - radius * radius;
    let mut sq = b * b - 4.0 * a * cc;
    if sq < 0.0 {
        return;
    }
    sq = sq.sqrt();
    let t1 = (-b - sq) / (2.0 * a);
    let t2 = (-b + sq) / (2.0 * a);
    if (0.0..=1.0).contains(&t1) {
        xs.push(p1.x + t1 * dx);
    }
    if (0.0..=1.0).contains(&t2) {
        xs.push(p1.x + t2 * dx);
    }
}

#[inline]
fn interp_x(p0: Vec2, p1: Vec2, x: f64) -> f64 {
    let interp = (x - p0.x) / (p1.x - p0.x);
    (p1.y * interp) + (p0.y * (1.0 - interp))
}

/// `CalcCutArea`: the area inside the tool circle at `c2` that is neither inside the tool
/// circle at `c1` nor cleared – what a step from `c1` to `c2` removes – and the part of it
/// left of the direction of travel (conventional milling).
///
/// In words: take the cleared polygons near the tool and turn everything so that the step
/// points up. Collect every x where something changes (polygon corners, crossings of
/// polygon edges with either circle, crossings of the two circles, the circles' left and
/// right ends, the centre of the new circle) and sort them. Between two neighbouring x
/// nothing changes its order from bottom to top, so on a vertical line through the middle
/// of each strip the crossings with all shapes are sorted by y and walked upwards, keeping
/// count of how many shapes the line is currently "outside" of (outside the new circle,
/// inside the old one, inside a cleared polygon). Where the count reaches zero the strip
/// is being cut; the area below the boundary crossed there is subtracted, the area below
/// the boundary where the count leaves zero is added (trapezoid for a polygon edge,
/// trapezoid plus circle segment for a circle).
pub fn calc_cut_area(
    mut c1: Point64,
    mut c2: Point64,
    tool_radius: i64,
    cleared: &mut ClearedArea,
    scratch: &mut CutAreaScratch,
) -> R<(f64, f64)> {
    let dist = distance(c1, c2);
    if dist < NTOL {
        return Ok((0.0, 0.0));
    }
    let r = tool_radius as f64;
    // the original squares the integer radius and halves it as an integer
    let r_sq = (tool_radius * tool_radius) as f64;
    let r_sq_half = ((tool_radius * tool_radius) / 2) as f64;

    // 0) the cleared polygons close enough to matter
    let c2_bb = BoundBox::of_circle(c2, tool_radius);
    let use_c2 = dist > 2.0 * r;
    let bounded = cleared.bounded(
        if use_c2 { c2 } else { c1 },
        tool_radius + if use_c2 { 0 } else { dist as i64 } + 4,
    )?;

    // 0.5) turn everything so that the step points up (y+)
    let angle = std::f64::consts::PI / 2.0 - ((c2.y - c1.y) as f64).atan2((c2.x - c1.x) as f64);
    let ca = angle.cos();
    let sa = angle.sin();
    scratch.used = 0;
    for path in bounded {
        if path.is_empty() {
            continue;
        }
        if !BoundBox::of_path(path).collides_with(&c2_bb) {
            continue;
        }
        if scratch.polygons.len() == scratch.used {
            scratch.polygons.push(Vec::new());
        }
        let polygon = &mut scratch.polygons[scratch.used];
        scratch.used += 1;
        polygon.clear();
        polygon.extend(path.iter().map(|p| {
            let (x, y) = (p.x as f64, p.y as f64);
            Vec2::new(ca * x - sa * y, sa * x + ca * y)
        }));
    }
    let polygons = &scratch.polygons[..scratch.used];
    c1 = pt_trunc(
        ca * c1.x as f64 - sa * c1.y as f64,
        sa * c1.x as f64 + ca * c1.y as f64,
    );
    c2 = pt_trunc(
        ca * c2.x as f64 - sa * c2.y as f64,
        sa * c2.x as f64 + ca * c2.y as f64,
    );

    // 1) every x of interest
    let xmin = c2.x as f64 - r;
    let xmax = c2.x as f64 + r;
    let xs = &mut scratch.xs;
    xs.clear();
    for polygon in polygons {
        for p in polygon {
            xs.push(p.x);
        }
        for i in 0..polygon.len() {
            let p0 = polygon[i];
            let p1 = polygon[(i + 1) % polygon.len()];
            line_circle_xs(c1, r, p0, p1, xs);
            line_circle_xs(c2, r, p0, p1, xs);
        }
    }
    if let Some((a, b)) = circle_circle_intersect(c1, c2, r) {
        xs.push(a.x);
        xs.push(b.x);
    }
    xs.push(c1.x as f64 - r);
    xs.push(c1.x as f64 + r);
    xs.push(xmin);
    xs.push(xmax);
    xs.push(c2.x as f64);

    // 2) sorted, only inside the new circle
    xs.retain(|&x| xmin <= x && x <= xmax);
    xs.sort_by(|a, b| a.total_cmp(b));

    // 3) strip by strip
    let n_poly = polygons.len();
    let circles = [
        Vec2::new(c2.x as f64, c2.y as f64),
        Vec2::new(c1.x as f64, c1.y as f64),
    ];
    let mut area = 0.0;
    let mut conventional_area = 0.0;
    let ys = &mut scratch.ys;
    let outside = &mut scratch.outside;
    for ix in 0..xs.len().saturating_sub(1) {
        let x0 = xs[ix];
        let x1 = xs[ix + 1];
        if x0 == x1 {
            continue;
        }
        let xtest = (x0 + x1) / 2.0;

        // 3.a) crossings of the vertical line with every shape
        ys.clear();
        for (ipolygon, polygon) in polygons.iter().enumerate() {
            let n = polygon.len();
            for iedge in 0..n {
                let p0 = polygon[iedge];
                let p1 = polygon[(iedge + 1) % n];
                // a vertical edge (p0.x == p1.x == xtest) is skipped
                if cmin(p0.x, p1.x) < xtest && cmax(p0.x, p1.x) > xtest {
                    ys.push((interp_x(p0, p1, xtest), ipolygon, iedge));
                }
            }
        }
        for (icircle, c) in circles.iter().enumerate() {
            let dx = (xtest - c.x).abs();
            if dx < r {
                let dy = (r_sq - dx * dx).sqrt();
                ys.push((c.y + dy, n_poly + icircle, 0));
                ys.push((c.y - dy, n_poly + icircle, 1));
            }
        }

        // 3.b) from bottom to top; equal heights stay in the order they were found
        ys.sort_by(|a, b| a.0.partial_cmp(&b.0).unwrap_or(std::cmp::Ordering::Equal));

        // 3.c) walk up; at the start the line is outside the new circle only
        outside.clear();
        outside.resize(n_poly + 2, false);
        outside[n_poly] = true;
        let mut outside_count: i32 = 1;
        for &(_, ishape, ipart) in ys.iter() {
            let prev_outside = outside[ishape];
            let prev_count = outside_count;
            outside[ishape] = !prev_outside;
            outside_count += if prev_outside { -1 } else { 1 };
            let sign = if prev_outside { -1.0 } else { 1.0 };
            if outside_count == 0 || prev_count == 0 {
                let new_area = if ishape < n_poly {
                    let polygon = &polygons[ishape];
                    let p0 = polygon[ipart];
                    let p1 = polygon[(ipart + 1) % polygon.len()];
                    let y0 = interp_x(p0, p1, x0);
                    let y1 = interp_x(p0, p1, x1);
                    (y0 + y1) / 2.0 * (x1 - x0)
                } else {
                    let c = circles[ishape - n_poly];
                    let circle_sign = if ipart == 0 { 1.0 } else { -1.0 };
                    let clamp = |a: f64| cmax(-1.0, cmin(1.0, a));
                    let phi0 = clamp((x0 - c.x) / r).acos() * circle_sign;
                    let phi1 = clamp((x1 - c.x) / r).acos() * circle_sign;
                    let area_sector = r_sq_half * (phi1 - phi0).abs();
                    let y0 = c.y + circle_sign * (r_sq - (x0 - c.x) * (x0 - c.x)).sqrt();
                    let y1 = c.y + circle_sign * (r_sq - (x1 - c.x) * (x1 - c.x)).sqrt();
                    let tbase = ((x1 - x0) * (x1 - x0) + (y1 - y0) * (y1 - y0)).sqrt();
                    let tmidx = (x0 + x1) / 2.0;
                    let tmidy = (y0 + y1) / 2.0;
                    let th = ((tmidx - c.x) * (tmidx - c.x) + (tmidy - c.y) * (tmidy - c.y)).sqrt();
                    let area_triangle = tbase * th / 2.0;
                    let area_segment = area_sector - area_triangle;
                    let area_trapezoid = (x1 - x0) * (y0 + y1) / 2.0;
                    (circle_sign * area_segment) + area_trapezoid
                };
                area += sign * new_area;
                if xtest < c2.x as f64 {
                    conventional_area += sign * new_area;
                }
            }
        }
    }
    Ok((area, conventional_area))
}
