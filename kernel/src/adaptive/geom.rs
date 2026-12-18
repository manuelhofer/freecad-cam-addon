//! Geometry helpers of the adaptive clearing port (`adaptive.rs`): integer points, the
//! polygon operations as the original calls them, distances, path joining and smoothing.
//!
//! Everything here follows `Adaptive.cpp` function by function. Two things need care in a
//! port and are therefore spelled out as separate helpers:
//!
//! * **How a double becomes an integer.** The original uses two different conversions:
//!   `long(x)` cuts the fraction off ([`pt_trunc`]), while `Point64(double, double)` rounds
//!   to the nearest integer ([`pt_round`]). Which one a line uses decides the path.
//! * **Minimum and maximum of doubles.** `std::min`/`std::max` give back their first
//!   argument when a comparison with NaN fails; [`cmin`] and [`cmax`] do the same.

use clipper2_rs as c2;
use clipper2_rs::{ClipType, Clipper64, EndType, FillRule, JoinType, PointInPolygonResult};
pub use clipper2_rs::{Path64, Paths64, Point64};

/// Result of a computation step: the value, or why the job cannot be computed.
pub type R<T> = Result<T, String>;

/// Numeric tolerance of the original (`NTOL`).
pub const NTOL: f64 = 1.0e-7;
/// Two points closer than the root of this are the same point (`SAME_POINT_TOL_SQRD_SCALED`).
pub const SAME_POINT_TOL_SQRD_SCALED: f64 = 4.0;
/// Distance for cleaning polygons, a little above √2 (`CLEAN_POLYGONS_TOLERANCE`).
pub const CLEAN_POLYGONS_TOLERANCE: f64 = 1.415;

/// A direction or a point in doubles (`PointD`).
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Vec2 {
    pub x: f64,
    pub y: f64,
}

impl Vec2 {
    pub fn new(x: f64, y: f64) -> Self {
        Vec2 { x, y }
    }
}

/// `std::min(a, b)`: `b` only when it is smaller, so `a` when either is NaN.
#[inline]
pub fn cmin(a: f64, b: f64) -> f64 {
    if b < a {
        b
    } else {
        a
    }
}

/// `std::max(a, b)`: `b` only when it is larger, so `a` when either is NaN.
#[inline]
pub fn cmax(a: f64, b: f64) -> f64 {
    if a < b {
        b
    } else {
        a
    }
}

/// Integer point.
#[inline]
pub fn pt(x: i64, y: i64) -> Point64 {
    Point64::new(x, y)
}

/// `Point64(long(x), long(y))`: the fraction is cut off.
#[inline]
pub fn pt_trunc(x: f64, y: f64) -> Point64 {
    Point64::new(x as i64, y as i64)
}

/// `Point64(double x, double y)`: rounded to the nearest integer, halves away from zero.
#[inline]
pub fn pt_round(x: f64, y: f64) -> Point64 {
    Point64::new(x.round() as i64, y.round() as i64)
}

pub fn clip_err(error: c2::ClipperError) -> String {
    format!("polygon operation failed: {error:?}")
}

/// `Union(a, b, EvenOdd)`.
pub fn union2(a: &Paths64, b: &Paths64) -> R<Paths64> {
    c2::union(a, b, FillRule::EvenOdd).map_err(clip_err)
}

/// `Union(a, EvenOdd)`.
pub fn union1(a: &Paths64) -> R<Paths64> {
    c2::union_self(a, FillRule::EvenOdd).map_err(clip_err)
}

/// `Difference(a, b, EvenOdd)`.
pub fn difference(a: &Paths64, b: &Paths64) -> R<Paths64> {
    c2::difference(a, b, FillRule::EvenOdd).map_err(clip_err)
}

/// `Intersect(a, b, EvenOdd)`.
pub fn intersect(a: &Paths64, b: &Paths64) -> R<Paths64> {
    c2::intersect(a, b, FillRule::EvenOdd).map_err(clip_err)
}

/// `OffsetPaths`: offset with the arc tolerance the original fixes at 0.25 units.
pub fn offset_paths_with(
    paths: &Paths64,
    delta: f64,
    end_type: EndType,
    join_type: JoinType,
) -> R<Paths64> {
    c2::inflate_paths(paths, delta, join_type, end_type, 2.0, 0.25).map_err(clip_err)
}

/// `OffsetPaths(paths, delta)`: closed polygons, round corners.
pub fn offset_paths(paths: &Paths64, delta: f64) -> R<Paths64> {
    offset_paths_with(paths, delta, EndType::Polygon, JoinType::Round)
}

/// `OffsetPath(path, delta, end_type)`: one path, round corners.
pub fn offset_path(path: &[Point64], delta: f64, end_type: EndType) -> R<Paths64> {
    offset_paths_with(&vec![path.to_vec()], delta, end_type, JoinType::Round)
}

/// `SimplifyPaths(paths, epsilon)` for closed paths.
pub fn simplify_paths(paths: &Paths64, epsilon: f64) -> Paths64 {
    c2::simplify_paths(paths, epsilon, true)
}

/// `SimplifyPathsFilterPancakes`: simplify, then drop what has fewer than three points.
pub fn simplify_filter_pancakes(paths: &Paths64, epsilon: f64) -> Paths64 {
    let mut result = c2::simplify_paths(paths, epsilon, true);
    result.retain(|p| p.len() >= 3);
    result
}

/// `SimplifyPath(path, epsilon, false)`: an open path.
pub fn simplify_open(path: &[Point64], epsilon: f64) -> Path64 {
    c2::simplify_path(path, epsilon, false)
}

pub fn area(path: &[Point64]) -> f64 {
    c2::area(path)
}

pub fn is_positive(path: &[Point64]) -> bool {
    c2::is_positive(path)
}

/// True unless the point is strictly outside the polygon (on the edge counts as inside).
#[inline]
pub fn not_outside(point: Point64, polygon: &[Point64]) -> bool {
    c2::point_in_polygon(point, polygon) != PointInPolygonResult::IsOutside
}

#[inline]
pub fn distance_sqrd(a: Point64, b: Point64) -> f64 {
    let dx = (a.x - b.x) as f64;
    let dy = (a.y - b.y) as f64;
    dx * dx + dy * dy
}

#[inline]
pub fn distance(a: Point64, b: Point64) -> f64 {
    distance_sqrd(a, b).sqrt()
}

/// `averageDV`.
pub fn average(values: &[f64]) -> f64 {
    if values.is_empty() {
        return 0.0;
    }
    let mut s = 0.0;
    for v in values {
        s += v;
    }
    s / values.len() as f64
}

/// `rotate`: the vector turned by `rad` (counter-clockwise).
#[inline]
pub fn rotate(v: Vec2, rad: f64) -> Vec2 {
    let c = rad.cos();
    let s = rad.sin();
    Vec2::new(c * v.x - s * v.y, s * v.x + c * v.y)
}

/// `PathLength` of an open path.
pub fn path_length(path: &[Point64]) -> f64 {
    let mut len = 0.0;
    for i in 1..path.len() {
        len += distance(path[i - 1], path[i]);
    }
    len
}

/// `DirectionV`: unit vector from `a` to `b`, (0, 0) for the same point.
pub fn direction(a: Point64, b: Point64) -> Vec2 {
    let dx = (b.x - a.x) as f64;
    let dy = (b.y - a.y) as f64;
    let l = (dx * dx + dy * dy).sqrt();
    if l < NTOL {
        return Vec2::new(0.0, 0.0);
    }
    Vec2::new(dx / l, dy / l)
}

/// `NormalizeV`.
pub fn normalize(v: &mut Vec2) {
    let len = (v.x * v.x + v.y * v.y).sqrt();
    if len > NTOL {
        v.x /= len;
        v.y /= len;
    }
}

/// `GetPathDirectionV`: direction of the segment that ends in point `index` (the segment
/// before point 0 comes from the last point).
pub fn path_direction(path: &[Point64], index: usize) -> Vec2 {
    if path.len() < 2 || index >= path.len() {
        return Vec2::new(0.0, 0.0);
    }
    let p1 = path[if index > 0 { index - 1 } else { path.len() - 1 }];
    direction(p1, path[index])
}

fn is_close(a: Point64, b: Point64) -> bool {
    (a.x - b.x).abs() <= 1 && (a.y - b.y).abs() <= 1
}

/// `filterCloseValues`: of two neighbours that coincide within one unit the first goes.
pub fn filter_close_values(paths: &mut Paths64) {
    for path in paths.iter_mut() {
        // One pass gives what the original's repeated search-and-erase gives: after an
        // erase the search starts over, finds nothing before the erased place and goes on
        // with the pair that is now adjacent there.
        let mut i = 0;
        while i + 1 < path.len() {
            if is_close(path[i], path[i + 1]) {
                path.remove(i);
                i = i.saturating_sub(1);
            } else {
                i += 1;
            }
        }
        while path.len() > 1 && is_close(path[0], path[path.len() - 1]) {
            path.pop();
        }
    }
}

/// Axis-parallel box (`BoundBox`).
#[derive(Clone, Copy, Debug, Default)]
pub struct BoundBox {
    pub min_x: i64,
    pub max_x: i64,
    pub min_y: i64,
    pub max_y: i64,
}

impl BoundBox {
    pub fn of_point(p: Point64) -> Self {
        BoundBox {
            min_x: p.x,
            max_x: p.x,
            min_y: p.y,
            max_y: p.y,
        }
    }
    pub fn of_circle(center: Point64, radius: i64) -> Self {
        BoundBox {
            min_x: center.x - radius,
            max_x: center.x + radius,
            min_y: center.y - radius,
            max_y: center.y + radius,
        }
    }
    pub fn of_path(path: &[Point64]) -> Self {
        let mut bb = BoundBox::of_point(path[0]);
        for &p in path {
            bb.add(p);
        }
        bb
    }
    pub fn add(&mut self, p: Point64) {
        self.min_x = self.min_x.min(p.x);
        self.max_x = self.max_x.max(p.x);
        self.min_y = self.min_y.min(p.y);
        self.max_y = self.max_y.max(p.y);
    }
    pub fn collides_with(&self, o: &BoundBox) -> bool {
        self.min_x <= o.max_x
            && self.max_x >= o.min_x
            && self.min_y <= o.max_y
            && self.max_y >= o.min_y
    }
    pub fn contains(&self, o: &BoundBox) -> bool {
        self.min_x <= o.min_x
            && self.max_x >= o.max_x
            && self.min_y <= o.min_y
            && self.max_y >= o.max_y
    }
}

/// `getPathNestingLevel`: in how many of `paths` the first point of `path` lies (a path
/// counts itself, its first point being on its own edge).
pub fn nesting_level(path: &[Point64], paths: &Paths64) -> usize {
    let mut nesting = 0;
    if path.is_empty() {
        return 0;
    }
    for other in paths {
        if not_outside(path[0], other) {
            nesting += 1;
        }
    }
    nesting
}

/// `AverageDirection`: the normalised sum (NaN when the sum is zero, as in the original;
/// whoever makes a point from a direction has to refuse that one first, see
/// `Region::iterate_next_step`).
pub fn average_direction(vectors: &[Vec2]) -> Vec2 {
    let mut out = Vec2::new(0.0, 0.0);
    for v in vectors {
        out.x += v.x;
        out.y += v.y;
    }
    let magnitude = (out.x * out.x + out.y * out.y).sqrt();
    out.x /= magnitude;
    out.y /= magnitude;
    out
}

/// `DistancePointToLineSegSquared`, clamped to the segment: squared distance, the closest
/// point (fraction cut off) and its parameter along the segment.
#[inline]
pub fn distance_point_to_segment_sqrd(
    p1: Point64,
    p2: Point64,
    point: Point64,
) -> (f64, Point64, f64) {
    let d21x = (p2.x - p1.x) as f64;
    let d21y = (p2.y - p1.y) as f64;
    let dp1x = (point.x - p1.x) as f64;
    let dp1y = (point.y - p1.y) as f64;
    let seg_len_sqr = d21x * d21x + d21y * d21y;
    if seg_len_sqr == 0.0 {
        return (dp1x * dp1x + dp1y * dp1y, p1, 0.0);
    }
    let mut parameter = dp1x * d21x + dp1y * d21y;
    if parameter < 0.0 {
        parameter = 0.0;
    } else if parameter > seg_len_sqr {
        parameter = seg_len_sqr;
    }
    let t = parameter / seg_len_sqr;
    let closest = pt_trunc(p1.x as f64 + t * d21x, p1.y as f64 + t * d21y);
    let dx = (point.x - closest.x) as f64;
    let dy = (point.y - closest.y) as f64;
    (dx * dx + dy * dy, closest, t)
}

/// Closest place on a set of closed paths (`DistancePointToPathsSqrd`).
#[derive(Clone, Copy, Debug)]
pub struct Closest {
    pub dist_sqrd: f64,
    pub point: Point64,
    pub path: usize,
    pub segment: usize,
    /// False when there was no segment at all; `path` and `segment` mean nothing then.
    pub found: bool,
}

/// `DistancePointToPathsSqrd`: the first closest segment of all paths (segment `j` runs from
/// point `j − 1` to point `j`, segment 0 from the last point).
pub fn distance_point_to_paths_sqrd(paths: &Paths64, point: Point64) -> Closest {
    let mut best = Closest {
        dist_sqrd: f64::MAX,
        point: pt(0, 0),
        path: 0,
        segment: 0,
        found: false,
    };
    for (i, path) in paths.iter().enumerate() {
        let size = path.len();
        for j in 0..size {
            let (d, clp, _) = distance_point_to_segment_sqrd(
                path[if j > 0 { j - 1 } else { size - 1 }],
                path[j],
                point,
            );
            if d < best.dist_sqrd {
                best = Closest {
                    dist_sqrd: d,
                    point: clp,
                    path: i,
                    segment: j,
                    found: true,
                };
            }
        }
    }
    best
}

/// Direction of the boundary at a closest place; (0, 0) when nothing was found.
pub fn boundary_direction(paths: &Paths64, closest: &Closest) -> Vec2 {
    if !closest.found {
        return Vec2::new(0.0, 0.0);
    }
    path_direction(&paths[closest.path], closest.segment)
}

/// `Circle2CircleIntersect`: the two crossings of two circles of the same radius.
pub fn circle_circle_intersect(c1: Point64, c2: Point64, radius: f64) -> Option<(Vec2, Vec2)> {
    let dx = (c2.x - c1.x) as f64;
    let dy = (c2.y - c1.y) as f64;
    let d = (dx * dx + dy * dy).sqrt();
    if d < NTOL {
        return None;
    }
    if d >= radius {
        // as in the original: this test is against the radius, not the diameter
        return None;
    }
    let a_2 = (4.0 * radius * radius - d * d).sqrt() / 2.0;
    let mx = 0.5 * (c1.x + c2.x) as f64;
    let my = 0.5 * (c1.y + c2.y) as f64;
    Some((
        Vec2::new(mx - dy * a_2 / d, my + dx * a_2 / d),
        Vec2::new(mx + dy * a_2 / d, my - dx * a_2 / d),
    ))
}

/// `Compute2DPolygonCentroid` (fraction cut off).
pub fn centroid(vertices: &[Point64]) -> Point64 {
    let mut cx = 0.0;
    let mut cy = 0.0;
    let mut signed_area = 0.0;
    let size = vertices.len();
    for i in 0..size {
        let x0 = vertices[i].x as f64;
        let y0 = vertices[i].y as f64;
        let x1 = vertices[(i + 1) % size].x as f64;
        let y1 = vertices[(i + 1) % size].y as f64;
        let a = x0 * y1 - x1 * y0;
        signed_area += a;
        cx += (x0 + x1) * a;
        cy += (y0 + y1) * a;
    }
    signed_area *= 0.5;
    cx /= 6.0 * signed_area;
    cy /= 6.0 * signed_area;
    pt_trunc(cx, cy)
}

/// `IsPointWithinCutRegion`: inside an odd number of the paths (edges count as inside).
pub fn is_point_within_cut_region(paths: &Paths64, point: Point64) -> bool {
    let mut inside = false;
    for path in paths {
        if not_outside(point, path) {
            inside = !inside;
        }
    }
    inside
}

/// `IntersectionPoint` of two segments: whether they cross.
pub fn segments_intersect(s1p1: Point64, s1p2: Point64, s2p1: Point64, s2p2: Point64) -> bool {
    let s1dx = (s1p2.x - s1p1.x) as f64;
    let s1dy = (s1p2.y - s1p1.y) as f64;
    let s2dx = (s2p2.x - s2p1.x) as f64;
    let s2dy = (s2p2.y - s2p1.y) as f64;
    let d = s1dy * s2dx - s2dy * s1dx;
    if d.abs() < NTOL {
        return false;
    }
    let lpdx = (s1p1.x - s2p1.x) as f64;
    let lpdy = (s1p1.y - s2p1.y) as f64;
    let p1d = s2dy * lpdx - s2dx * lpdy;
    let p2d = s1dy * lpdx - s1dx * lpdy;
    if d < 0.0 && (p1d < d || p1d > 0.0 || p2d < d || p2d > 0.0) {
        return false;
    }
    if d > 0.0 && (p1d < 0.0 || p1d > d || p2d < 0.0 || p2d > d) {
        return false;
    }
    true
}

/// `SmoothPaths`: rounds the corners of connected open paths by averaging neighbouring
/// points. The paths are scaled by 1000, resampled near their corners in steps of
/// `step_size`, every point replaced `iterations` times by the mean of itself and
/// `point_count` neighbours on each side, then simplified and scaled back.
pub fn smooth_paths(paths: &mut Paths64, step_size: f64, point_count: i64, iterations: i64) {
    const SCALE: i64 = 1000;
    let step_scaled = step_size * SCALE as f64;
    let mut output: Paths64 = vec![Vec::new(); paths.len()];
    for path in paths.iter_mut() {
        for p in path.iter_mut() {
            p.x *= SCALE;
            p.y *= SCALE;
        }
    }
    let mut points: Vec<(usize, Point64)> = Vec::new();
    for (i, path) in paths.iter().enumerate() {
        for &p in path {
            if points.is_empty() {
                points.push((i, p));
                continue;
            }
            let back = *points.last().unwrap();
            let last_pt = back.1;
            let l = distance(last_pt, p);
            if l < 0.5 * step_scaled {
                if points.len() > 1 {
                    points.pop();
                }
                points.push((i, p));
                continue;
            }
            let last_path_index = back.0;
            let steps = ((l / step_scaled) as i64).max(1);
            let left = point_count * iterations * 2;
            let right = steps - point_count * iterations * 2;
            let mut idx: i64 = 0;
            while idx <= steps {
                if idx > left && idx < right {
                    // the original sets the counter to `right` and continues, so the loop's
                    // own increment skips `right` itself
                    idx = right + 1;
                    continue;
                }
                let par = idx as f64 / steps as f64;
                let ptx = pt_trunc(
                    last_pt.x as f64 + (p.x - last_pt.x) as f64 * par,
                    last_pt.y as f64 + (p.y - last_pt.y) as f64 * par,
                );
                if idx == 0 && distance_sqrd(back.1, ptx) < SCALE as f64 && points.len() > 1 {
                    points.pop();
                }
                if par < 0.5 {
                    points.push((last_path_index, ptx));
                } else {
                    points.push((i, ptx));
                }
                idx += 1;
            }
        }
    }
    if points.is_empty() {
        return;
    }
    let size = points.len() as i64;
    for _ in 0..iterations {
        for i in 1..size - 1 {
            let cp = points[i as usize].1;
            let mut sum_x = cp.x;
            let mut sum_y = cp.y;
            let mut cnt: i64 = 1;
            let mut to_average = point_count;
            if i <= to_average {
                to_average = (i - 1).max(0);
            } else if i + to_average >= size - 1 {
                to_average = size - 1 - i;
            }
            for j in i - to_average..=i + to_average {
                if j == i {
                    continue;
                }
                let index = j.clamp(0, size - 1);
                let p = points[index as usize].1;
                sum_x += p.x;
                sum_y += p.y;
                cnt += 1;
            }
            points[i as usize].1.x = sum_x / cnt;
            points[i as usize].1.y = sum_y / cnt;
        }
    }
    for &(index, p) in &points {
        output[index].push(p);
    }
    for (i, path) in paths.iter_mut().enumerate() {
        *path = c2::simplify_path(&output[i], 1.4 * SCALE as f64, false);
        for p in path.iter_mut() {
            p.x /= SCALE;
            p.y /= SCALE;
        }
    }
}

/// `PopNextFinishingPass`: takes the finishing pass that starts closest to `p1` out of the
/// lists. A closed pass may start at any of its points and is turned so that it starts
/// `extra_distance_around` further along than the closest one; an open pass only starts at
/// its first point. Returns the pass and whether it is closed.
pub fn pop_next_finishing_pass(
    closed: &mut Paths64,
    open: &mut Paths64,
    p1: Point64,
    mut extra_distance_around: f64,
) -> (Path64, bool) {
    if closed.is_empty() && open.is_empty() {
        return (Vec::new(), false);
    }
    let mut min_dist = f64::MAX;
    let mut closest_path = 0;
    let mut closest_point = 0;
    let mut closest_is_closed = !closed.is_empty();
    for (path_index, path) in closed.iter().enumerate() {
        for (i, &p) in path.iter().enumerate() {
            let dist = distance_sqrd(p1, p);
            if dist < min_dist {
                min_dist = dist;
                closest_path = path_index;
                closest_point = i;
                closest_is_closed = true;
            }
        }
    }
    for (path_index, path) in open.iter().enumerate() {
        if let Some(&first) = path.first() {
            let dist = distance_sqrd(p1, first);
            if dist < min_dist {
                min_dist = dist;
                closest_path = path_index;
                closest_point = 0;
                closest_is_closed = false;
            }
        }
    }
    if !closest_is_closed {
        if closest_path >= open.len() {
            // only empty open passes are left
            open.clear();
            return (Vec::new(), false);
        }
        return (open.remove(closest_path), false);
    }
    let path = closed.remove(closest_path);
    let mut result = Vec::new();
    if path.is_empty() {
        return (result, true);
    }
    // A pass without length would never use the distance up: the original loops forever.
    let mut perimeter = 0.0;
    for i in 0..path.len() {
        perimeter += distance(path[i], path[(i + 1) % path.len()]);
    }
    if !(perimeter > 0.0) {
        extra_distance_around = 0.0;
    }
    while extra_distance_around > 0.0 {
        let next = (closest_point + 1) % path.len();
        let a = path[closest_point];
        let b = path[next];
        let dist_to_next = distance(a, b);
        closest_point = next;
        if dist_to_next <= extra_distance_around {
            extra_distance_around -= dist_to_next;
        } else {
            let interp = extra_distance_around / dist_to_next;
            let mut p = pt_trunc(
                a.x as f64 * (1.0 - interp) + b.x as f64 * interp,
                a.y as f64 * (1.0 - interp) + b.y as f64 * interp,
            );
            p.z = a.z;
            result.push(p);
            extra_distance_around = 0.0;
        }
    }
    for offset in 0..path.len() {
        result.push(path[(closest_point + offset) % path.len()]);
    }
    (result, true)
}

/// `DeduplicatePaths`: a path all of whose points lie on an earlier path is left out.
pub fn deduplicate_paths(inputs: &Paths64) -> Paths64 {
    let mut outputs: Paths64 = Vec::new();
    for new_path in inputs {
        let mut duplicate = false;
        for old_path in &outputs {
            let all_exist = new_path.iter().all(|&p1| {
                old_path
                    .iter()
                    .any(|&p2| distance_sqrd(p1, p2) < SAME_POINT_TOL_SQRD_SCALED)
            });
            if all_exist {
                duplicate = true;
                break;
            }
        }
        if !duplicate && !new_path.is_empty() {
            outputs.push(new_path.clone());
        }
    }
    outputs
}

/// `ConnectPaths`: joins paths whose ends meet into longer ones.
pub fn connect_paths(mut input: Paths64) -> Paths64 {
    let mut output: Paths64 = Vec::new();
    let mut new_path = true;
    let mut joined: Path64 = Vec::new();
    input.retain(|p| !p.is_empty());
    while !input.is_empty() {
        if new_path {
            if !joined.is_empty() {
                output.push(std::mem::take(&mut joined));
            }
            joined = input.remove(0);
            new_path = false;
        }
        let mut any_match = false;
        for i in 0..input.len() {
            let front = input[i][0];
            let back = input[i][input[i].len() - 1];
            let j_front = joined[0];
            let j_back = joined[joined.len() - 1];
            if distance_sqrd(front, j_back) < SAME_POINT_TOL_SQRD_SCALED {
                let n = input.remove(i);
                joined.extend(n);
                any_match = true;
                break;
            } else if distance_sqrd(back, j_back) < SAME_POINT_TOL_SQRD_SCALED {
                let mut n = input.remove(i);
                n.reverse();
                joined.extend(n);
                any_match = true;
                break;
            } else if distance_sqrd(front, j_front) < SAME_POINT_TOL_SQRD_SCALED {
                // every point goes in front of the ones before it: the piece ends up reversed
                let mut n = input.remove(i);
                n.reverse();
                n.extend(std::mem::take(&mut joined));
                joined = n;
                any_match = true;
                break;
            } else if distance_sqrd(back, j_front) < SAME_POINT_TOL_SQRD_SCALED {
                let mut n = input.remove(i);
                n.extend(std::mem::take(&mut joined));
                joined = n;
                any_match = true;
                break;
            }
        }
        if !any_match {
            new_path = true;
        }
    }
    if !joined.is_empty() {
        output.push(joined);
    }
    output
}

/// `PathIntersectArea`: the parts of a path (closed: the last point joins the first) that
/// lie inside an area, as open paths in the direction of the path; a part that runs
/// through the start of a closed path comes back as one piece.
///
/// The polygon library has no such operation for directed paths. Every point of the path is
/// numbered in its z value (`2·i + 1`); a new point where the path crosses the area gets
/// the even number between its neighbours. From the numbers the direction of every piece
/// and the two pieces around the start are recognised.
pub fn path_intersect_area(subject: &[Point64], area: &Paths64, is_closed: bool) -> R<Paths64> {
    if subject.is_empty() {
        return Ok(Vec::new());
    }
    let mut indexed: Path64 = subject.to_vec();
    if is_closed {
        indexed.push(indexed[0]);
    }
    for (i, p) in indexed.iter_mut().enumerate() {
        p.z = (i * 2 + 1) as i64;
    }
    let mut clip_obj = area.clone();
    for path in clip_obj.iter_mut() {
        for p in path.iter_mut() {
            p.z = 0;
        }
    }
    let mut clip = Clipper64::new();
    clip.set_z_callback(Some(Box::new(
        |e1b: Point64, e1t: Point64, e2b: Point64, e2t: Point64, p: &mut Point64| {
            if e1b.z != 0 && e1b.x == p.x && e1b.y == p.y {
                p.z = e1b.z;
            } else if e1t.z != 0 && e1t.x == p.x && e1t.y == p.y {
                p.z = e1t.z;
            } else if e2b.z != 0 && e2b.x == p.x && e2b.y == p.y {
                p.z = e2b.z;
            } else if e2t.z != 0 && e2t.x == p.x && e2t.y == p.y {
                p.z = e2t.z;
            } else if e1b.z != 0 && e1t.z != 0 {
                p.z = (e1b.z + e1t.z) / 2;
            } else if e2b.z != 0 && e2t.z != 0 {
                p.z = (e2b.z + e2t.z) / 2;
            }
        },
    )));
    let n_indexed = indexed.len();
    clip.add_open_subject(&vec![indexed]);
    clip.add_clip(&clip_obj);
    let mut diff = clip
        .execute(ClipType::Intersection, FillRule::EvenOdd)
        .map_err(clip_err)?
        .open;
    diff.retain(|p| !p.is_empty());

    // restore the direction of the path
    for p in diff.iter_mut() {
        for i in 0..p.len() - 1 {
            if p[i].z != 0 && p[i + 1].z != 0 {
                if p[i].z + 1 != p[i + 1].z && p[i].z + 2 != p[i + 1].z {
                    p.reverse();
                }
                break;
            }
        }
    }

    // collect, joining the piece that ends at the end with the piece that starts at the start
    let z_start: i64 = 1;
    let z_end: i64 = (n_indexed * 2 - 1) as i64;
    let mut start: Option<Path64> = None;
    let mut end: Option<Path64> = None;
    let mut result: Paths64 = Vec::new();
    for p in diff {
        if p[0].z == z_start {
            start = Some(p);
        } else if p[p.len() - 1].z == z_end {
            end = Some(p);
        } else {
            result.push(p);
        }
    }
    match (start, end) {
        (Some(start), Some(mut end)) => {
            end.extend_from_slice(&start[1..]);
            result.push(end);
        }
        (start, end) => {
            if let Some(start) = start {
                result.push(start);
            }
            if let Some(end) = end {
                result.push(end);
            }
        }
    }
    Ok(result)
}
