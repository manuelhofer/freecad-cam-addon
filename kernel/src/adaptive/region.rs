//! One connected region of the adaptive clearing port: `Adaptive2d::ProcessPolyNode` of
//! `Adaptive.cpp` and everything it calls. See `adaptive.rs` for the algorithm in words.
//!
//! The original keeps the state of a region in local variables that its lambdas capture by
//! reference; here they are the fields of [`Region`]. A region reads the shared settings
//! ([`Params`]) and owns everything it changes, so regions run on different threads
//! without knowing of each other.

use super::cleared::{calc_cut_area, ClearedArea, CutAreaScratch};
use super::geom::*;
use super::index::EdgeGrid;
use super::{
    MotionType, RegionOutput, AREA_ERROR_FACTOR, FINISHING_THICKNESS_SCALE, MAX_ITERATIONS,
    MIN_STEP_CLIPPER,
};
use clipper2_rs::{get_bounds_paths, EndType, JoinType};
use std::f64::consts::PI;

/// Tolerance for cleaning a pass and a finishing pass (`CLEAN_PATH_TOLERANCE`,
/// `FINISHING_CLEAN_PATH_TOLERANCE`), a little above √2.
const CLEAN_PATH_TOLERANCE: f64 = 1.415;
const ANGLE_HISTORY_POINTS: usize = 3;
const DIRECTION_SMOOTHING_BUFLEN: usize = 3;

#[cfg(feature = "adaptive-timing")]
fn now() -> Option<std::time::Instant> {
    Some(std::time::Instant::now())
}
#[cfg(not(feature = "adaptive-timing"))]
fn now() -> Option<std::time::Instant> {
    None
}
fn since(start: Option<std::time::Instant>) -> u64 {
    start.map_or(0, |t| t.elapsed().as_nanos() as u64)
}
const T_CUT_AREA: usize = 0;
const T_EXPAND: usize = 1;
const T_CLEAR_PATH: usize = 2;
const T_ENGAGE: usize = 3;
const T_ENGAGE_OFFSETS: usize = 4;
const T_LEAD: usize = 5;
const T_LEAD_OFFSETS: usize = 6;
const T_LINK: usize = 7;
const T_ENTRY: usize = 8;
const T_PASS_STEPS: usize = 9;

/// Counted work of a clearance test of a link search that the grid over the edges settles
/// (see `adaptive::LINK_WORK_LIMIT`).
const LINK_GRID_COST: u64 = 64;
/// One round of the sideways scan of a link search costs the points of the cleared area
/// divided by this.
const LINK_SCAN_DIVISOR: u64 = 16;

/// True when both parts of a direction are numbers (not NaN, not infinite).
fn is_finite_dir(v: Vec2) -> bool {
    v.x.is_finite() && v.y.is_finite()
}

/// Settings shared by all regions of one job, in integer units.
pub struct Params {
    /// Integer units per mm (`scaleFactor`).
    pub scale: i64,
    pub tool_radius: i64,
    pub step_over_scaled: f64,
    pub helix_max_radius: i64,
    pub helix_min_radius: i64,
    pub optimal_cut_area_pd: f64,
    pub keep_tool_down_dist_ratio: f64,
    pub finishing_profile: bool,
    pub stock: Paths64,
    /// Most tool steps one region may try before the job ends with an error.
    pub max_steps: u64,
    /// Work one keep-tool-down link may cost before it is given up (see `resolve_link_path`).
    pub link_work_limit: u64,
}

/// A piece of the result in mm: what kind of move, and its points.
pub type TPath = (MotionType, Vec<(f64, f64)>);

/// `Interpolation`: the two best tries of the search for the step angle.
#[derive(Clone, Copy)]
struct InterpItem {
    angle: f64,
    pos: Point64,
    error: f64,
    is_conventional: bool,
}

#[derive(Default)]
struct Interpolation {
    /// The only valid try (climb milling, cuts too little); of two the one with the smaller
    /// error; without any the one with the lower signed error.
    best: Option<InterpItem>,
    /// The other try.
    bound: Option<InterpItem>,
}

const MIN_ANGLE: f64 = -PI / 4.0;
const MAX_ANGLE: f64 = PI / 4.0;

impl Interpolation {
    fn clear(&mut self) {
        self.best = None;
        self.bound = None;
    }

    fn both_sides(&self) -> bool {
        match (&self.best, &self.bound) {
            (Some(best), Some(bound)) => best.error < 0.0 && bound.error >= 0.0,
            _ => false,
        }
    }

    fn add_point(
        &mut self,
        error: f64,
        angle: f64,
        pos: Point64,
        allow_skip: bool,
        is_conventional: bool,
    ) {
        let new_item = InterpItem {
            angle,
            pos,
            error,
            is_conventional,
        };
        let is_valid = !is_conventional && error < 0.0;
        let best_is_valid = matches!(&self.best, Some(b) if !b.is_conventional && b.error < 0.0);
        let Some(best) = self.best else {
            self.best = Some(new_item);
            return;
        };
        let Some(bound) = self.bound else {
            let take_best = (is_valid && !best_is_valid)
                || (is_valid && best_is_valid && error.abs() < best.error.abs())
                || (!is_valid && !best_is_valid && error < best.error);
            if take_best {
                self.bound = self.best;
                self.best = Some(new_item);
            } else {
                self.bound = Some(new_item);
            }
            return;
        };
        // `a < b` on booleans: not conventional beats conventional
        let better = |than: &InterpItem| {
            (!is_conventional && than.is_conventional)
                || (is_conventional == than.is_conventional && error.abs() < than.error.abs())
        };
        let better_than_best = better(&best);
        let better_than_bound = better(&bound);
        if best_is_valid && !is_valid {
            if !allow_skip || better_than_bound {
                self.bound = Some(new_item);
            }
        } else if self.both_sides() {
            if error < 0.0 {
                if !allow_skip || better_than_best {
                    self.best = Some(new_item);
                }
            } else if !allow_skip || better_than_bound {
                self.bound = Some(new_item);
            }
        } else {
            let new_side = if error < 0.0 {
                best.error >= 0.0 && bound.error >= 0.0
            } else {
                best.error < 0.0 && bound.error < 0.0
            };
            if new_side || !allow_skip || better_than_best || better_than_bound {
                // drop the worse of the two, then sort the new one in
                if best.is_conventional ^ bound.is_conventional {
                    if best.is_conventional {
                        self.best = self.bound;
                    }
                } else if best.error.abs() > bound.error.abs() {
                    self.best = self.bound;
                }
                self.bound = None;
                self.add_point(error, angle, pos, false, is_conventional);
            }
        }
    }

    fn interpolate_angle(&self) -> f64 {
        let Some(best) = &self.best else {
            return MIN_ANGLE;
        };
        let Some(bound) = &self.bound else {
            return MAX_ANGLE;
        };
        let mut p = (0.0 - best.error) / (bound.error - best.error);
        // between bisection and following the straight line all the way
        const MIN_INTERP: f64 = 0.2;
        p = cmax(cmin(p, 1.0 - MIN_INTERP), MIN_INTERP);
        best.angle * (1.0 - p) + bound.angle * p
    }
}

fn clamp_angle(angle: f64) -> f64 {
    cmax(cmin(angle, MAX_ANGLE), MIN_ANGLE)
}

/// `IterateNextStepOutput`.
struct StepOutput {
    iteration_angle: Option<f64>,
    too_many_iterations: bool,
    failed: bool,
    area: f64,
    error_fraction: f64,
    new_tool_pos: Point64,
    new_tool_dir: Vec2,
}

/// An engagement: where the next pass starts, in which direction, and how to get there.
type Engage = (Point64, Vec2, Vec<TPath>);

pub struct Region<'a> {
    params: &'a Params,
    tool_bound_paths: Paths64,
    bound_paths: Paths64,
    tbp_minus: Paths64,
    cleared: ClearedArea,
    entry_point: Point64,
    to_clear_path: Path64,
    angle_history: Vec<f64>,
    angle: f64,
    interp: Interpolation,
    last_expand_tool_dir: Vec2,
    output: RegionOutput,
    scratch: CutAreaScratch,
    steps: u64,
    /// The version of the cleared area that the last clearance test saw, and the grid over
    /// its edges once a second test asked about the same area.
    clear_seen: Option<u64>,
    clear_grid: Option<(u64, Option<EdgeGrid>)>,
}

fn to_mm(params: &Params, path: &[Point64]) -> Vec<(f64, f64)> {
    let scale = params.scale as f64;
    path.iter()
        .map(|p| (p.x as f64 / scale, p.y as f64 / scale))
        .collect()
}

/// Back to integer units the way the original does it: multiplied and cut off (a point
/// that went out as `x / scale` may come back one unit lower).
fn to_units(params: &Params, path: &[(f64, f64)]) -> Path64 {
    let scale = params.scale as f64;
    path.iter()
        .map(|p| pt_trunc(p.0 * scale, p.1 * scale))
        .collect()
}

/// Runs one region. `bound_paths`: what the interior clearing has to clear; `tool_bound_paths`:
/// where the tool centre may be; `finishing_paths`: the passes along the walls, z = 1 on
/// every point that needs one.
pub fn process(
    params: &Params,
    bound_paths: Paths64,
    tool_bound_paths: Paths64,
    finishing_paths: Paths64,
    initial_cleared: &Paths64,
) -> R<RegionOutput> {
    let tool_bound_paths = union1(&simplify_paths(&tool_bound_paths, CLEAN_POLYGONS_TOLERANCE))?;
    let bound_paths = union1(&simplify_paths(&bound_paths, CLEAN_POLYGONS_TOLERANCE))?;
    // the tool bounds shrunk by √2 each for a difference and an offset
    let tbp_minus = offset_paths(&tool_bound_paths, -(2.0 * std::f64::consts::SQRT_2).ceil())?;
    let tbp_minus = union1(&simplify_paths(&tbp_minus, CLEAN_POLYGONS_TOLERANCE))?;
    let mut region = Region {
        params,
        tool_bound_paths,
        bound_paths,
        tbp_minus,
        cleared: ClearedArea::new(params.tool_radius, initial_cleared.clone()),
        entry_point: pt(0, 0),
        to_clear_path: Vec::new(),
        angle_history: Vec::new(),
        angle: PI,
        interp: Interpolation::default(),
        last_expand_tool_dir: Vec2::new(0.0, 0.0),
        output: RegionOutput::default(),
        scratch: CutAreaScratch::default(),
        clear_seen: None,
        clear_grid: None,
        steps: 0,
    };
    region.run(finishing_paths, initial_cleared)?;
    Ok(region.output)
}

impl Region<'_> {
    fn cut_area(&mut self, c1: Point64, c2: Point64) -> R<(f64, f64)> {
        self.output.stats.cut_area_calls += 1;
        let t = now();
        let result = calc_cut_area(
            c1,
            c2,
            self.params.tool_radius,
            &mut self.cleared,
            &mut self.scratch,
        );
        self.output.stats.nanos[T_CUT_AREA] += since(t);
        result
    }

    fn expand_cleared(&mut self, path: &[Point64]) -> R<()> {
        self.output.stats.expand_calls += 1;
        let t = now();
        let result = self.cleared.expand(path);
        self.output.stats.nanos[T_EXPAND] += since(t);
        result
    }

    /// The step search of the original (`iterateNextStep`): from `tool_pos` heading
    /// `tool_dir`, find the turn of at most ±45° whose step cuts the wanted area per
    /// distance. Tries the angle predicted from the last steps, then the two ends of the
    /// range, then interpolates between the two best tries until the error is within 5 %,
    /// two tries are neighbouring integer points, or 30 tries are used up.
    fn iterate_next_step(&mut self, tool_pos: Point64, tool_dir: Vec2) -> R<StepOutput> {
        self.steps += 1;
        if self.steps > self.params.max_steps {
            return Err(format!(
                "adaptive: more than {} tool steps in one region",
                self.params.max_steps
            ));
        }
        let params = self.params;
        let r = params.tool_radius;
        let mut out = StepOutput {
            iteration_angle: None,
            too_many_iterations: false,
            failed: false,
            area: 0.0,
            error_fraction: 1.0,
            new_tool_pos: pt(0, 0),
            new_tool_dir: Vec2::new(0.0, 0.0),
        };

        let closest = distance_point_to_paths_sqrd(&self.tool_bound_paths, tool_pos);
        let distance_to_boundary = closest.dist_sqrd.sqrt();
        let boundary_dir = boundary_direction(&self.tool_bound_paths, &closest);
        let distance_to_engage = distance(tool_pos, self.entry_point);
        let target_area_pd = params.optimal_cut_area_pd;

        // the step: 1 to 8 times the base size
        let slow_down_distance = cmax(r as f64 / 4.0, MIN_STEP_CLIPPER * 8.0);
        let mut nominal_step: i64 = if distance_to_boundary < slow_down_distance
            || distance_to_engage < slow_down_distance
        {
            MIN_STEP_CLIPPER as i64
        } else if self.angle.abs() > NTOL {
            (MIN_STEP_CLIPPER / self.angle.abs()) as i64
        } else {
            (MIN_STEP_CLIPPER * 8.0) as i64
        };
        let step_cap = (r / 4).min((MIN_STEP_CLIPPER * 8.0) as i64);
        if nominal_step > step_cap {
            nominal_step = step_cap;
        }
        if (nominal_step as f64) < MIN_STEP_CLIPPER {
            nominal_step = MIN_STEP_CLIPPER as i64;
        }
        let step = nominal_step as f64;

        let predicted_angle = average(&self.angle_history);
        let max_error = AREA_ERROR_FACTOR * params.optimal_cut_area_pd;
        let mut error_fraction = 1.0;
        let mut area = 0.0;
        let mut is_conventional = false;
        const CONVENTIONAL_CUTOFF: f64 = 0.51;
        let mut area_pd = 0.0;
        self.interp.clear();
        let mut point_not_interp;
        let mut found_area = false;
        let mut new_tool_pos = pt(0, 0);
        let mut new_tool_dir = Vec2::new(0.0, 0.0);
        for iteration in 0..MAX_ITERATIONS {
            self.output.stats.iterations += 1;
            if iteration == 0 {
                self.angle = predicted_angle;
                point_not_interp = true;
            } else if iteration == 1 {
                self.angle = MIN_ANGLE; // deepest cut
                point_not_interp = true;
            } else if iteration == 2 {
                if self.interp.both_sides() {
                    self.angle = self.interp.interpolate_angle();
                    point_not_interp = false;
                } else {
                    self.angle = MAX_ANGLE; // shallowest cut
                    point_not_interp = true;
                }
            } else if iteration == 3 && !found_area {
                // Nothing cut so far: bring the cleared area up to date and aim at the
                // nearest uncleared spot ahead.
                let path = std::mem::take(&mut self.to_clear_path);
                self.expand_cleared(&path)?;
                self.last_expand_tool_dir = tool_dir;
                // 1.5 > √2, so the triangle holds every possible step
                let dist = (step + r as f64) * 1.5;
                let left = rotate(tool_dir, -PI / 4.0);
                let right = rotate(tool_dir, PI / 4.0);
                let triangle = vec![
                    tool_pos,
                    pt_trunc(
                        tool_pos.x as f64 + right.x * dist,
                        tool_pos.y as f64 + right.y * dist,
                    ),
                    pt_trunc(
                        tool_pos.x as f64 + left.x * dist,
                        tool_pos.y as f64 + left.y * dist,
                    ),
                ];
                let uncleared = difference(&vec![triangle], self.cleared.get())?;
                if uncleared.is_empty() {
                    continue;
                }
                let clp = distance_point_to_paths_sqrd(&uncleared, tool_pos).point;
                let dy = (clp.y - tool_pos.y) as f64;
                let dx = (clp.x - tool_pos.x) as f64;
                let len = (dx * dx + dy * dy).sqrt();
                self.angle = ((dy * tool_dir.x - dx * tool_dir.y) / len).asin();
                point_not_interp = true;
            } else if !found_area {
                // if the last try cut nothing, nothing will
                self.angle = 0.0;
                area = 0.0;
                area_pd = 0.0;
                break;
            } else {
                self.angle = self.interp.interpolate_angle();
                point_not_interp = false;
            }
            self.angle = clamp_angle(self.angle);
            let angle = self.angle;

            new_tool_dir = rotate(tool_dir, angle);
            if !is_finite_dir(new_tool_dir) {
                // No direction (the mean of directions that cancel out, a segment of
                // length 0, an angle from a distance of 0). The original turns the NaN
                // into the far corner of the integer range: the step "cuts" a full tool
                // circle out there and is then refused for lying outside the tool bounds.
                // The same outcome without the detour: failed, with an area that is not 0.
                out.failed = true;
                out.area = PI * (r as f64) * (r as f64);
                out.new_tool_pos = tool_pos;
                out.new_tool_dir = new_tool_dir;
                return Ok(out);
            }
            new_tool_pos = pt_trunc(
                tool_pos.x as f64 + new_tool_dir.x * step,
                tool_pos.y as f64 + new_tool_dir.y * step,
            );

            // an integer point that was tried already is not tried again
            let mut int_repeat = false;
            if let Some(best) = &mut self.interp.best {
                if new_tool_pos == best.pos {
                    best.angle = angle;
                    best.pos = new_tool_pos;
                    int_repeat = true;
                }
            }
            if let Some(bound) = &mut self.interp.bound {
                if new_tool_pos == bound.pos {
                    bound.angle = angle;
                    bound.pos = new_tool_pos;
                    int_repeat = true;
                }
            }
            if int_repeat {
                if let (Some(best), Some(bound)) = (self.interp.best, self.interp.bound) {
                    if (best.pos.x - bound.pos.x).abs() <= 1
                        && (best.pos.y - bound.pos.y).abs() <= 1
                    {
                        if point_not_interp {
                            // means nothing while the ends of the range are tried
                            continue;
                        }
                        // down to neighbouring integers: take the better one
                        new_tool_dir = rotate(tool_dir, best.angle);
                        new_tool_pos = best.pos;
                        is_conventional = best.is_conventional;
                        area_pd = best.error + target_area_pd;
                        area = area_pd * distance(tool_pos, new_tool_pos);
                        out.iteration_angle = Some(angle);
                        break;
                    }
                }
                continue;
            }

            let (cut, conventional_area) = self.cut_area(tool_pos, new_tool_pos)?;
            area = cut;
            let fraction_conventional = if area == 0.0 {
                0.0
            } else {
                conventional_area / area
            };
            is_conventional = fraction_conventional >= CONVENTIONAL_CUTOFF;
            if area > 0.0 {
                found_area = true;
            }
            area_pd = area / distance(tool_pos, new_tool_pos);
            let error = area_pd - target_area_pd;
            error_fraction = (error / params.optimal_cut_area_pd).abs();
            self.interp.add_point(
                error,
                angle,
                new_tool_pos,
                point_not_interp,
                is_conventional,
            );
            if error.abs() < max_error && !is_conventional {
                out.iteration_angle = Some(angle);
                break;
            }
            if iteration == MAX_ITERATIONS - 1 {
                out.too_many_iterations = true;
            }
        }

        if area > 0.0 {
            // a step that left the tool bounds is turned along the boundary until it is back
            let mut recalc_area = false;
            let mut rotate_step = 0;
            let rotate_increment = {
                let boundary_angle = boundary_dir.y.atan2(boundary_dir.x);
                let tool_angle = new_tool_dir.y.atan2(new_tool_dir.x);
                let mut delta = boundary_angle - tool_angle;
                if delta > PI {
                    delta -= 2.0 * PI;
                }
                if delta < -PI {
                    delta += 2.0 * PI;
                }
                (if delta > 0.0 { 1.0 } else { -1.0 }) * PI / 90.0
            };
            while !is_point_within_cut_region(&self.tool_bound_paths, new_tool_pos)
                && rotate_step < 180
            {
                rotate_step += 1;
                recalc_area = true;
                new_tool_dir = rotate(new_tool_dir, rotate_increment);
                new_tool_pos = pt_trunc(
                    tool_pos.x as f64 + new_tool_dir.x * step,
                    tool_pos.y as f64 + new_tool_dir.y * step,
                );
            }
            if rotate_step >= 180 {
                out.failed = true;
            }
            if recalc_area {
                let (cut, conventional_area) = self.cut_area(tool_pos, new_tool_pos)?;
                area = cut;
                area_pd = area / distance(tool_pos, new_tool_pos);
                let error = area_pd - target_area_pd;
                error_fraction = (error / params.optimal_cut_area_pd).abs();
                let fraction_conventional = if area == 0.0 {
                    0.0
                } else {
                    conventional_area / area
                };
                is_conventional = fraction_conventional >= CONVENTIONAL_CUTOFF;
            }
            // safety: never more than twice the wanted cut
            if area > distance(tool_pos, new_tool_pos) * params.optimal_cut_area_pd
                && area_pd > 2.0 * params.optimal_cut_area_pd
            {
                out.failed = true;
            }
        }

        out.area = area;
        out.failed |= is_conventional;
        out.failed |= area < 1.0;
        out.new_tool_pos = new_tool_pos;
        out.new_tool_dir = new_tool_dir;
        out.error_fraction = error_fraction;
        Ok(out)
    }

    /// `initToolDir`: of the four directions along and across `base_dir` the one whose first
    /// step fits best; if none cuts anything but the cleared area is within a radius, the
    /// direction to the centre of the nearest cleared polygon.
    fn init_tool_dir(&mut self, tool_pos: Point64, base_dir: Vec2) -> R<Option<Vec2>> {
        let test_dirs = [
            Vec2::new(base_dir.x, base_dir.y),
            Vec2::new(-base_dir.y, base_dir.x),
            Vec2::new(-base_dir.x, -base_dir.y),
            Vec2::new(base_dir.y, -base_dir.x),
        ];
        let mut best_dir: Option<(Vec2, f64)> = None;
        let mut all_zero = true;
        for test_dir in test_dirs {
            let it = self.iterate_next_step(tool_pos, test_dir)?;
            if it.area != 0.0 {
                all_zero = false;
            }
            if !it.failed && best_dir.is_none_or(|(_, e)| it.error_fraction < e) {
                best_dir = Some((it.new_tool_dir, it.error_fraction));
            }
        }
        if let Some((dir, _)) = best_dir {
            return Ok(Some(dir));
        }
        if all_zero {
            let r = self.params.tool_radius;
            let closest = distance_point_to_paths_sqrd(self.cleared.get(), tool_pos);
            if closest.found && closest.dist_sqrd < (r * r) as f64 {
                let p2 = centroid(&self.cleared.get()[closest.path]);
                return Ok(Some(direction(tool_pos, p2)));
            }
        }
        Ok(None)
    }

    /// `_getEngagePoint`: where to start the next pass. Candidates lie on the cleared area
    /// moved inwards by the tool radius and out again by a little more – there the tool
    /// stands in the open and its edge just reaches into material. Each such closed line is
    /// cut to the tool bounds and walked in small steps from the point closest to the last
    /// position until a start direction is found; then the candidate with the cheapest way
    /// there (a link that keeps the tool down counts as its length, one that lifts as 10 m
    /// more) wins.
    fn get_engage_point_at(
        &mut self,
        prev_pos: Option<Point64>,
        protrusion: i64,
    ) -> R<Option<Engage>> {
        let params = self.params;
        let r = params.tool_radius;
        let mut engage_points: Vec<(Point64, Vec2, f64)> = Vec::new();

        // +radius and −radius again; 2 units smooth the rounding of the two offsets
        const ENGAGE_BUFFER: i64 = 2;
        let t = now();
        let pre_engage = offset_paths(self.cleared.get(), -((r + ENGAGE_BUFFER) as f64))?;
        let engage_paths = offset_paths(&pre_engage, (ENGAGE_BUFFER + protrusion) as f64)?;
        self.output.stats.nanos[T_ENGAGE_OFFSETS] += since(t);
        // DBGTMP
        let dbg_call = { use std::sync::atomic::{AtomicUsize, Ordering}; static C: AtomicUsize = AtomicUsize::new(0); C.fetch_add(1, Ordering::SeqCst) + 1 };
        eprintln!("CALL {} prev {} {} cleared {} pre {} eng {}", dbg_call, prev_pos.map_or(0, |p| p.x), prev_pos.map_or(0, |p| p.y), self.cleared.get().len(), pre_engage.len(), engage_paths.len());
        if std::env::var("DBG_FULL").ok().and_then(|v| v.parse::<usize>().ok()) == Some(dbg_call) {
            let dump = |n: &str, ps: &Paths64| { for (i, p) in ps.iter().enumerate() { eprintln!("{} {} n {}", n, i, p.len()); for q in p { eprintln!("{} {} {}", n, q.x, q.y); } } };
            dump("CLEARED", self.cleared.get()); dump("PRE", &pre_engage); dump("ENG", &engage_paths); dump("TBPM", &self.tbp_minus);
        }

        for engage_path in &engage_paths {
            if engage_path.is_empty() {
                continue;
            }
            let rotated: Path64 = match prev_pos {
                None => engage_path.clone(),
                Some(prev) => {
                    let mut i_closest = 0;
                    let mut dsq_closest = f64::MAX;
                    for (i, &p) in engage_path.iter().enumerate() {
                        let dsq = distance_sqrd(prev, p);
                        if dsq < dsq_closest {
                            dsq_closest = dsq;
                            i_closest = i;
                        }
                    }
                    let n = engage_path.len();
                    (0..n).map(|i| engage_path[(i + i_closest) % n]).collect()
                }
            };
            // cut with the shrunk tool bounds, so that no point is rounded to outside them
            let open_paths = path_intersect_area(&rotated, &self.tbp_minus, true)?;
            eprintln!(" path n {} first {} {} rot0 {} {} open {}", engage_path.len(), engage_path[0].x, engage_path[0].y, rotated[0].x, rotated[0].y, open_paths.len()); // DBGTMP
            for o in &open_paths { eprintln!("  open n {} first {} {} last {} {}", o.len(), o[0].x, o[0].y, o[o.len()-1].x, o[o.len()-1].y); } // DBGTMP
            for open in &open_paths {
                let mut added = false;
                let mut d_to_go = 0.0; // the first step is the start point itself
                let mut seg = 0;
                let mut seg_d = 0.0;
                while !added && seg + 1 < open.len() {
                    let mut p;
                    let mut seg_dir;
                    loop {
                        let p1 = open[seg];
                        let p2 = open[seg + 1];
                        let seg_len = distance(p1, p2);
                        seg_dir = Vec2::new(
                            (p2.x - p1.x) as f64 / seg_len,
                            (p2.y - p1.y) as f64 / seg_len,
                        );
                        if seg_len - seg_d > d_to_go {
                            seg_d += d_to_go;
                            d_to_go = 0.0;
                            let interp = seg_d / seg_len;
                            p = pt_trunc(
                                p2.x as f64 * interp + p1.x as f64 * (1.0 - interp),
                                p2.y as f64 * interp + p1.y as f64 * (1.0 - interp),
                            );
                        } else {
                            d_to_go -= seg_len - seg_d;
                            seg_d = 0.0;
                            seg += 1;
                            p = p2; // so that the end point is tried too
                        }
                        if !(d_to_go > 0.0 && seg + 1 < open.len()) {
                            break;
                        }
                    }
                    self.output.stats.engage_tries += 1;
                    if let Some(tool_dir) = self.init_tool_dir(p, seg_dir)? {
                        let cost_mm = match prev_pos {
                            Some(prev) => distance(prev, p) / params.scale as f64,
                            None => 0.0,
                        };
                        engage_points.push((p, tool_dir, cost_mm));
                        eprintln!("  ep {} {} dir {:?} {:?} seg {}", p.x, p.y, tool_dir.x, tool_dir.y, seg); // DBGTMP
                        added = true;
                    }
                    d_to_go = MIN_STEP_CLIPPER;
                }
            }
        }

        // nearest first; equal distances stay in the order they were found
        engage_points.sort_by(|a, b| a.2.partial_cmp(&b.2).unwrap_or(std::cmp::Ordering::Equal));

        let mut best_cost = f64::MAX;
        let mut best: Option<Engage> = None;
        for &(pos, dir, heuristic) in &engage_points {
            if heuristic < best_cost {
                let Some(link) = self.find_link_path(prev_pos, pos, dir)? else {
                    continue;
                };
                let mut cost_mm = 0.0;
                let scale = params.scale as f64;
                let mut prev: Option<(f64, f64)> =
                    prev_pos.map(|p| (p.x as f64 / scale, p.y as f64 / scale));
                for (motion, points) in &link {
                    if *motion == MotionType::LinkNotClear {
                        cost_mm += 10000.0; // prefer links that do not lift
                    }
                    for &cur in points {
                        if let Some(prev) = prev {
                            let dx = cur.0 - prev.0;
                            let dy = cur.1 - prev.1;
                            cost_mm += (dx * dx + dy * dy).sqrt();
                        }
                        prev = Some(cur);
                    }
                }
                if cost_mm < best_cost {
                    best_cost = cost_mm;
                    eprintln!("  best {} {} cost {:?}", pos.x, pos.y, cost_mm); // DBGTMP
                    best = Some((pos, dir, link));
                }
            }
        }
        Ok(best)
    }

    /// `getEngagePoint`: the next engagement, and the cleared area grown by the cutting
    /// moves that lead to it.
    fn get_engage_point(&mut self, prev_pos: Option<Point64>) -> R<Option<Engage>> {
        let t = now();
        let result = self.get_engage_point_untimed(prev_pos);
        self.output.stats.nanos[T_ENGAGE] += since(t);
        result
    }

    fn get_engage_point_untimed(&mut self, prev_pos: Option<Point64>) -> R<Option<Engage>> {
        let params = self.params;
        let r = params.tool_radius as f64;
        // How far into the material the first engagement should reach: the circle segment
        // with the area of one smallest step, A = R²/2·(θ − sin θ) ≈ R²·θ³/12.
        let target_area = params.optimal_cut_area_pd * MIN_STEP_CLIPPER;
        let theta = (12.0 * target_area / r / r).powf(1.0 / 3.0);
        let protrusion = r - (theta / 2.0).cos() * r;
        let engagement_protrusion = cmin(
            protrusion,
            params.step_over_scaled * FINISHING_THICKNESS_SCALE,
        ) as i64;
        let result = self.get_engage_point_at(prev_pos, engagement_protrusion)?;
        if let Some((_, _, link)) = &result {
            for (motion, points) in link {
                if *motion == MotionType::Cutting {
                    let p = to_units(params, points);
                    self.expand_cleared(&p)?;
                }
            }
        }
        Ok(result)
    }

    /// `FindEntryPoint`: where to plunge when nothing can be entered from the side. The
    /// uncleared tool bounds are shrunk in steps until nothing is left; the centre of the
    /// last piece is the plunge point, if the helix with the smallest allowed radius stays
    /// inside the region there. The largest helix up to the target radius that fits is
    /// taken. If the centre lies in a hole (symmetric regions), the search is repeated on
    /// the lower left quarter of the bounds, up to ten times.
    fn find_entry_point(&mut self) -> R<Option<(Point64, Vec2)>> {
        let t = now();
        let result = self.find_entry_point_untimed();
        self.output.stats.nanos[T_ENTRY] += since(t);
        result
    }

    fn find_entry_point_untimed(&mut self) -> R<Option<(Point64, Vec2)>> {
        let params = self.params;
        let r = params.tool_radius;
        let mut last_valid_offset: Paths64 = Vec::new();
        let mut found = false;
        let mut helix_radius = 0;
        let mut entry_point = self.entry_point;
        let mut check_paths = difference(&self.tool_bound_paths, self.cleared.get())?;

        for _ in 0..10 {
            let step = MIN_STEP_CLIPPER;
            let mut current_delta = -1.0;
            let mut inc_offset = offset_paths_with(
                &check_paths,
                current_delta,
                EndType::Polygon,
                JoinType::Square,
            )?;
            while !inc_offset.is_empty() {
                inc_offset = offset_paths_with(
                    &check_paths,
                    current_delta,
                    EndType::Polygon,
                    JoinType::Square,
                )?;
                if !inc_offset.is_empty() {
                    last_valid_offset = inc_offset.clone();
                }
                current_delta -= step;
            }
            for path in &last_valid_offset {
                if !path.is_empty() {
                    entry_point = centroid(path);
                    found = true;
                    break;
                }
            }
            // the start must be inside the outline and in none of the holes
            for (j, path) in check_paths.iter().enumerate() {
                let inside = not_outside(entry_point, path);
                if (j == 0 && !inside) || (j > 0 && inside) {
                    found = false;
                    break;
                }
            }
            let mut helix_cleared: Paths64 = Vec::new();
            if found {
                let bound_paths = &self.bound_paths;
                let mut helix_fits = |radius: i64| -> R<bool> {
                    let circle = offset_path(&[entry_point], (radius + r) as f64, EndType::Round)?;
                    helix_cleared = simplify_paths(&circle, CLEAN_POLYGONS_TOLERANCE);
                    Ok(difference(&helix_cleared, bound_paths)?.is_empty())
                };
                if !helix_fits(params.helix_min_radius)? {
                    found = false;
                } else {
                    // min: largest radius known to fit; max: largest that may fit
                    let mut min_size = params.helix_min_radius;
                    let mut max_size = params.helix_max_radius;
                    while min_size < max_size {
                        let test_size = (min_size + max_size + 1) / 2;
                        if helix_fits(test_size)? {
                            min_size = test_size;
                        } else {
                            max_size = test_size - 1;
                        }
                    }
                    helix_radius = min_size;
                    helix_fits(helix_radius)?;
                }
            }
            if found {
                self.cleared.add(&helix_cleared)?;
                break;
            }
            // break the symmetry and try again
            if check_paths.is_empty() {
                break;
            }
            let bounds = get_bounds_paths(&check_paths);
            let rect = vec![
                pt(bounds.left, bounds.bottom),
                pt(bounds.left, (bounds.top + bounds.bottom) / 2),
                pt(
                    (bounds.left + bounds.right) / 2,
                    (bounds.top + bounds.bottom) / 2,
                ),
                pt((bounds.left + bounds.right) / 2, bounds.bottom),
            ];
            check_paths = intersect(&vec![rect], &check_paths)?;
        }
        if !found {
            self.output.flags.start_point_not_found = true;
            return Ok(None);
        }
        self.entry_point = entry_point;
        Ok(Some((
            pt(entry_point.x, entry_point.y - helix_radius),
            Vec2::new(1.0, 0.0),
        )))
    }

    /// `IsClearPath`: true when the tool, `safety` wider than it is, sweeps only cleared
    /// area along the path (less than one square unit of anything else).
    fn is_clear_path(&mut self, path: &[Point64], safety: f64) -> R<bool> {
        self.output.stats.clear_path_calls += 1;
        let t = now();
        let result = self.is_clear_path_untimed(path, safety);
        self.output.stats.nanos[T_CLEAR_PATH] += since(t);
        result
    }

    fn is_clear_path_untimed(&mut self, path: &[Point64], safety: f64) -> R<bool> {
        let quick = self.is_clear_path_quick(path, safety);
        #[cfg(feature = "adaptive-verify")]
        if let Some(answer) = quick {
            assert_eq!(
                answer,
                self.is_clear_path_exact(path, safety)?,
                "clearance shortcut is wrong"
            );
        }
        match quick {
            Some(answer) => Ok(answer),
            None => {
                self.output.stats.clear_path_exact += 1;
                self.is_clear_path_exact(path, safety)
            }
        }
    }

    /// The answer of [`Self::is_clear_path_exact`] where it is far from close, `None`
    /// where it has to be computed. The search for a link asks hundreds of times about the
    /// same cleared area; from the second question on a grid over its edges answers how
    /// far the nearest edge is and whether a point is inside.
    ///
    /// The tool shape that the original builds is a polygon inside the circle (or the
    /// slot) of radius ρ = radius + safety around the path and contains the one of radius
    /// ρ − 2. With d the distance of the path from the nearest edge:
    /// * d > ρ + 3: no edge touches the shape – it is all inside (clear) or all outside;
    /// * the first point outside and d > 3: a disc of radius 3 around it is uncleared and
    ///   part of the shape – far more than the one square unit that is allowed;
    /// * inside and d < ρ − 4: an edge runs through the shape. That is no proof yet (a
    ///   crack thinner than a unit would be allowed), so a point 3 units beyond the edge
    ///   is looked at: outside, with no edge within 2 units, and at least 4 units inside
    ///   the shape – then a disc of radius 2 is uncleared.
    fn is_clear_path_quick(&mut self, path: &[Point64], safety: f64) -> Option<bool> {
        let rho = self.params.tool_radius as f64 + safety;
        if path.is_empty() || path.len() > 2 || !(rho >= 16.0) {
            return None;
        }
        let version = self.cleared.version();
        if self.clear_grid.as_ref().is_none_or(|(v, _)| *v != version) {
            if self.clear_seen != Some(version) {
                self.clear_seen = Some(version);
                return None; // asked once about this area so far: a grid would not pay
            }
            let grid = EdgeGrid::new(self.cleared.get(), self.params.tool_radius);
            self.clear_grid = Some((version, grid));
        }
        let grid = self.clear_grid.as_ref()?.1.as_ref()?;
        let (a, b) = (path[0], path[path.len() - 1]);
        let inside = grid.contains(a);
        let Some(near) = grid.nearest(a, b, rho + 4.0) else {
            return Some(inside);
        };
        if near.dist > rho + 3.0 {
            return Some(inside);
        }
        if !inside {
            return if grid.nearest(a, a, 4.0).is_none() {
                Some(false)
            } else {
                None
            };
        }
        if near.dist < rho - 4.0 {
            let (ex, ey) = (
                (near.edge.1.x - near.edge.0.x) as f64,
                (near.edge.1.y - near.edge.0.y) as f64,
            );
            let len = (ex * ex + ey * ey).sqrt();
            if !(len > 0.0) {
                return None; // an edge without length has no side to probe
            }
            for sign in [1.0, -1.0] {
                let probe = pt_round(
                    near.point.0 - sign * 3.0 * ey / len,
                    near.point.1 + sign * 3.0 * ex / len,
                );
                // (a, b) is a segment or a point: the distance of the probe from it
                let reach = super::index::point_segment_distance(probe, a, b);
                if reach <= rho - 6.0
                    && !grid.contains(probe)
                    && grid.nearest(probe, probe, 3.0).is_none_or(|n| n.dist > 2.0)
                {
                    return Some(false);
                }
            }
        }
        None
    }

    fn is_clear_path_exact(&mut self, path: &[Point64], safety: f64) -> R<bool> {
        let tool_shape = offset_path(
            path,
            self.params.tool_radius as f64 + safety,
            EndType::Round,
        )?;
        let crossing = difference(&tool_shape, self.cleared.get())?;
        let mut collision_area = 0.0;
        for p in &crossing {
            collision_area += area(p);
        }
        Ok(collision_area < 1.0)
    }

    /// `IsAllowedToCutTrough`: true when a straight move from `p1` to `p2` stays inside the
    /// tool bounds and no sub-step of it cuts more than `area_factor` times the wanted area.
    fn is_allowed_to_cut_through(
        &mut self,
        p1: Point64,
        p2: Point64,
        cleared: Option<&mut ClearedArea>,
        tool_bound_paths: &Paths64,
    ) -> R<bool> {
        let params = self.params;
        let mut area_factor = 1.5;
        if !is_point_within_cut_region(tool_bound_paths, p2) {
            return Ok(false);
        }
        if !is_point_within_cut_region(tool_bound_paths, p1) {
            return Ok(false);
        }
        let dist = distance(p1, p2);
        let mut step_size = cmin(0.5 * params.step_over_scaled, 8.0 * MIN_STEP_CLIPPER);
        if dist < step_size / 2.0 {
            return Ok(true); // not a cut worth the name
        }
        if dist < step_size {
            area_factor *= 2.0; // small distances are numerically shaky
        }
        let mut local = cleared;
        let mut tool_pos1 = p1;
        let steps = (dist / step_size) as i64 + 1;
        step_size = dist / steps as f64;
        for i in 1..=steps {
            let p = i as f64 / steps as f64;
            let tool_pos2 = pt_trunc(
                p1.x as f64 + (p2.x - p1.x) as f64 * p,
                p1.y as f64 + (p2.y - p1.y) as f64 * p,
            );
            self.output.stats.cut_area_calls += 1;
            let t = now();
            let area = match local.as_deref_mut() {
                Some(c) => {
                    calc_cut_area(
                        tool_pos1,
                        tool_pos2,
                        params.tool_radius,
                        c,
                        &mut self.scratch,
                    )?
                    .0
                }
                None => {
                    calc_cut_area(
                        tool_pos1,
                        tool_pos2,
                        params.tool_radius,
                        &mut self.cleared,
                        &mut self.scratch,
                    )?
                    .0
                }
            };
            self.output.stats.nanos[T_CUT_AREA] += since(t);
            if area > area_factor * step_size * params.optimal_cut_area_pd {
                return Ok(false);
            }
            if !is_point_within_cut_region(tool_bound_paths, tool_pos2) {
                return Ok(false);
            }
            tool_pos1 = tool_pos2;
        }
        Ok(true)
    }

    /// `ResolveLinkPath`: a way from `start` to `end` through cleared area only, so that
    /// the tool can stay down. The straight line is tried first; a piece that is not clear
    /// is split at a point found by scanning sideways from its middle in small steps (on
    /// the side nearer to the boundary of the cleared area first), and both halves are
    /// treated the same way. Gives up when the way gets longer than
    /// `keep_tool_down_dist_ratio` times the straight distance, crosses itself, needs more
    /// than 10 000 pieces – or costs too much work.
    ///
    /// **Difference from the original:** there the search ends after a fixed CPU time
    /// (`clock()`, half a second at the usual ratio), which makes the result depend on the
    /// speed and the load of the machine. Here the work is counted instead: a clearance
    /// test that goes the original's way costs the number of points of the cleared area
    /// plus a constant, one that the grid over the edges settles costs a small constant,
    /// and the search ends at `Params::link_work_limit`.
    fn resolve_link_path(&mut self, start: Point64, end: Point64) -> R<Option<Path64>> {
        let t = now();
        let result = self.resolve_link_path_untimed(start, end);
        self.output.stats.nanos[T_LINK] += since(t);
        result
    }

    /// Adds to the counted work of a link search.
    fn count_link_work(&mut self, cost: u64, work: &mut u64) {
        *work += cost;
        let stats = &mut self.output.stats;
        stats.link_work_max = stats.link_work_max.max(*work);
        stats.link_work_total += cost;
    }

    /// [`Self::is_clear_path`] for a link search: counts `exact_cost` when the answer took
    /// the original's way and [`LINK_GRID_COST`] when the grid settled it.
    fn is_clear_path_counted(
        &mut self,
        path: &[Point64],
        safety: f64,
        exact_cost: u64,
        work: &mut u64,
    ) -> R<bool> {
        let exact_before = self.output.stats.clear_path_exact;
        let clear = self.is_clear_path(path, safety)?;
        let cost = if self.output.stats.clear_path_exact != exact_before {
            exact_cost
        } else {
            LINK_GRID_COST
        };
        self.count_link_work(cost, work);
        Ok(clear)
    }

    fn resolve_link_path_untimed(&mut self, start: Point64, end: Point64) -> R<Option<Path64>> {
        let params = self.params;
        let scale = params.scale as f64;
        let mut queue: Vec<(Point64, Point64)> = vec![(start, end)];
        let mut total_length = 0.0;
        let direct_distance = distance(start, end);
        let mut link_paths: Paths64 = Vec::new();

        let mut scan_step = 2.0 * MIN_STEP_CLIPPER;
        if scan_step > scale * 0.1 {
            scan_step = scale * 0.1;
        }
        if scan_step < scale * 0.01 {
            scan_step = scale * 0.01;
        }
        const LIMIT: i64 = 10000;
        let mut clearance = params.step_over_scaled;
        let mut off_clearance = 2.0 * params.step_over_scaled;
        if off_clearance > direct_distance / 2.0 {
            off_clearance = direct_distance / 2.0;
            clearance = 0.0;
        }
        let mut cnt = 0;
        let mut work: u64 = 0;
        let points = self
            .cleared
            .get()
            .iter()
            .map(|p| p.len() as u64)
            .sum::<u64>();
        // What the three kinds of work of this search cost, in the units of
        // `LINK_WORK_LIMIT` (see there for the measurement): a clearance test the long way,
        // and one round of the sideways scan (two passes over all edges for the nearest).
        let exact_cost = points + 64;
        let scan_cost = points / LINK_SCAN_DIVISOR;
        self.output.stats.links_tried += 1;

        while let Some((first, second)) = queue.pop() {
            if work > params.link_work_limit {
                self.output.stats.links_over_limit += 1;
                return Ok(None);
            }
            cnt += 1;
            if cnt > LIMIT {
                return Ok(None);
            }
            // a link that crosses itself is discarded
            for link in &link_paths {
                let (lf, lb) = (link[0], link[link.len() - 1]);
                if lf != first
                    && lb != first
                    && lf != second
                    && lb != second
                    && segments_intersect(lf, lb, first, second)
                {
                    return Ok(None);
                }
            }
            let dir = direction(first, second);
            let mut check_path: Path64 = Vec::with_capacity(2);
            if first == start {
                check_path.push(pt_round(
                    first.x as f64 + off_clearance * dir.x,
                    first.y as f64 + off_clearance * dir.y,
                ));
            } else {
                check_path.push(first);
            }
            if second == end {
                check_path.push(pt_round(
                    second.x as f64 - off_clearance * dir.x,
                    second.y as f64 - off_clearance * dir.y,
                ));
            } else {
                check_path.push(second);
            }
            if self.is_clear_path_counted(&check_path, clearance, exact_cost, &mut work)? {
                total_length += distance(first, second);
                if total_length > params.keep_tool_down_dist_ratio * direct_distance {
                    return Ok(None);
                }
                link_paths.push(vec![first, second]);
            } else {
                if distance(first, second) < 4.0 {
                    return Ok(None); // too short and still not clear
                }
                let p_dir = Vec2::new(-dir.y, dir.x);
                let mid = pt_round(
                    0.5 * (first.x + second.x) as f64,
                    0.5 * (first.y + second.y) as f64,
                );
                let mut i: i64 = 1;
                loop {
                    if work > params.link_work_limit {
                        self.output.stats.links_over_limit += 1;
                        return Ok(None);
                    }
                    let offset = i as f64 * scan_step;
                    let mut check1 = pt_round(
                        mid.x as f64 + offset * p_dir.x,
                        mid.y as f64 + offset * p_dir.y,
                    );
                    let mut check2 = pt_round(
                        mid.x as f64 - offset * p_dir.x,
                        mid.y as f64 - offset * p_dir.y,
                    );
                    if distance_point_to_paths_sqrd(self.cleared.get(), check1).dist_sqrd
                        < distance_point_to_paths_sqrd(self.cleared.get(), check2).dist_sqrd
                    {
                        std::mem::swap(&mut check1, &mut check2);
                    }
                    // (the two nearest-edge scans above are part of every round)
                    self.count_link_work(scan_cost, &mut work);
                    if self.is_clear_path_counted(
                        &[check1],
                        clearance + 1.0,
                        exact_cost,
                        &mut work,
                    )? {
                        queue.push((first, check1));
                        queue.push((check1, second));
                        break;
                    }
                    if self.is_clear_path_counted(
                        &[check2],
                        clearance + 1.0,
                        exact_cost,
                        &mut work,
                    )? {
                        queue.push((first, check2));
                        queue.push((check2, second));
                        break;
                    }
                    if offset > params.keep_tool_down_dist_ratio * direct_distance {
                        return Ok(None); // no way that keeps the tool down
                    }
                    i += 1;
                }
            }
        }
        if link_paths.is_empty() {
            return Ok(None);
        }
        let mut connected = connect_paths(link_paths);
        Ok(Some(connected.swap_remove(0)))
    }

    /// `MakeLeadPath`: a short curved move in small steps from `start` in direction
    /// `start_dir` that bends towards the `beacon` (a point in the open), turning away
    /// wherever a step would cut too much or leave the tool bounds. Used forwards as the
    /// way out of a cut (the cleared area then grows with every step) and, planned
    /// backwards from the start of a cut, as the way into it. `None` when no such move
    /// reaches cleared area.
    fn make_lead_path(
        &mut self,
        lead_in: bool,
        start: Point64,
        start_dir: Vec2,
        beacon: Point64,
        tool_bound_paths: &Paths64,
    ) -> R<Option<Path64>> {
        let t = now();
        let result =
            self.make_lead_path_untimed(lead_in, start, start_dir, beacon, tool_bound_paths);
        self.output.stats.nanos[T_LEAD] += since(t);
        result
    }

    fn make_lead_path_untimed(
        &mut self,
        lead_in: bool,
        start: Point64,
        start_dir: Vec2,
        mut beacon: Point64,
        tool_bound_paths: &Paths64,
    ) -> R<Option<Path64>> {
        let params = self.params;
        let r = params.tool_radius;
        let mut output = vec![start];
        let step_size = cmin(MIN_STEP_CLIPPER * 8.0, 0.2 * params.step_over_scaled + 1.0);

        // The lead works on its own copy of the cleared area (a way out grows it step by
        // step), with its own window around the tool, as in the original.
        let mut local = ClearedArea::new(r, self.cleared.get().clone());

        // where the tool may end: the cleared area moved inwards by radius and step
        let inward = -(r as f64 + step_size);
        let t = now();
        let cleared = offset_paths(local.get(), inward)?;
        self.output.stats.nanos[T_LEAD_OFFSETS] += since(t);
        if cleared.is_empty() {
            return Ok(None);
        }
        if nesting_level(&[beacon], &cleared) % 2 != 1 {
            beacon = distance_point_to_paths_sqrd(&cleared, beacon).point;
        }

        let mut current = start;
        let distance_to_beacon = distance(start, beacon);
        let min_exit_length = cmin(
            r as f64 / 5.0,
            cmin(params.step_over_scaled, distance_to_beacon / 2.0),
        );
        let max_length = cmax(distance_to_beacon * 2.0, step_size * 10.0);
        let mut cleared_start_len: Option<f64> = None;
        let mut next_dir = start_dir;
        if !is_finite_dir(next_dir) {
            // No direction: in the original every step then aims at the far corner of the
            // integer range, lies outside the tool bounds and is refused – no lead.
            return Ok(None);
        }
        let mut next = pt_round(
            current.x as f64 + next_dir.x * step_size,
            current.y as f64 + next_dir.y * step_size,
        );
        let mut check_path = vec![current];
        const ADAPT_FACTOR: f64 = 0.4;
        let alfa = PI / 64.0;
        let mut path_len = 0.0;
        for _ in 0..10000 {
            if self.is_allowed_to_cut_through(current, next, Some(&mut local), tool_bound_paths)? {
                if !lead_in {
                    check_path.push(next);
                    self.output.stats.expand_calls += 1;
                    local.expand(&check_path)?;
                    check_path.clear();
                    check_path.push(next);
                }
                output.push(next);
                current = next;
                path_len += step_size;
                let target_dir = direction(current, beacon);
                next_dir = Vec2::new(
                    next_dir.x + ADAPT_FACTOR * target_dir.x,
                    next_dir.y + ADAPT_FACTOR * target_dir.y,
                );
                normalize(&mut next_dir);
                if !is_finite_dir(next_dir) {
                    return Ok(None); // as above
                }

                // Reached what was cleared before this way out? A way in asks the area as
                // it was (it does not grow); a way out asks the area as it is now – the
                // original offsets all of it after every step, here only where it is close.
                let t = now();
                let reached = if lead_in {
                    nesting_level(&[current], &cleared) % 2 == 1
                } else {
                    let near = local.contains_inward(current, -inward)?;
                    #[cfg(feature = "adaptive-verify")]
                    assert_eq!(
                        near,
                        nesting_level(&[current], &offset_paths(local.get(), inward)?) % 2 == 1,
                        "shortcut of the way out is wrong"
                    );
                    near
                };
                self.output.stats.nanos[T_LEAD_OFFSETS] += self::since(t);
                if reached {
                    let since = *cleared_start_len.get_or_insert(path_len);
                    if path_len > min_exit_length && path_len - since > MIN_STEP_CLIPPER {
                        return Ok(Some(output));
                    }
                } else {
                    cleared_start_len = None;
                }
                // too far without reaching cleared area
                if path_len > max_length {
                    if nesting_level(&[current], local.get()) % 2 == 1 {
                        return Ok(Some(output));
                    }
                    self.output.flags.lead_path_failed = true;
                    return Ok(None);
                }
            } else {
                next_dir = rotate(next_dir, if lead_in { -alfa } else { alfa });
            }
            next = pt_round(
                current.x as f64 + next_dir.x * step_size,
                current.y as f64 + next_dir.y * step_size,
            );
        }
        Ok(None)
    }

    /// `FindLinkPath`: the moves from the last position to the start of a cut: the link
    /// (tool down through cleared area if such a way exists, otherwise a straight move at
    /// clearance height) and the curved way into the cut. `None` when no way in exists.
    fn find_link_path_in(
        &mut self,
        prev_point: Option<Point64>,
        path_start: Point64,
        path_dir: Vec2,
        tool_bound_paths: &Paths64,
    ) -> R<Option<Vec<TPath>>> {
        let params = self.params;
        let mut result: Vec<TPath> = Vec::new();
        let end_point = path_start;
        // a very short link needs nothing special
        let link_distance = match prev_point {
            Some(prev) => distance(prev, end_point),
            None => params.step_over_scaled,
        };
        if link_distance < NTOL {
            return Ok(Some(result));
        }
        let beacon_offset = cmax(
            cmin(params.step_over_scaled, link_distance / 2.0) * 1.5,
            8.0 * MIN_STEP_CLIPPER,
        );

        // the way in is planned as a way out in the opposite direction
        let closest = distance_point_to_paths_sqrd(tool_bound_paths, end_point);
        let rev_end_dir = Vec2::new(-path_dir.x, -path_dir.y);
        let mut end_boundary_dir = boundary_direction(tool_bound_paths, &closest);
        // (the original compares the squared distance with the offset here)
        if closest.dist_sqrd > beacon_offset {
            end_boundary_dir = path_dir; // boundary far away: the beacon leads off the path
        }
        let mut end_beacon_dir = Vec2::new(
            rev_end_dir.x - end_boundary_dir.y,
            rev_end_dir.y + end_boundary_dir.x,
        );
        normalize(&mut end_beacon_dir);
        if !is_finite_dir(end_beacon_dir) {
            return Ok(None); // no direction, no way in
        }
        let end_beacon = pt_round(
            end_point.x as f64 + beacon_offset * end_beacon_dir.x,
            end_point.y as f64 + beacon_offset * end_beacon_dir.y,
        );

        let Some(mut lead_in_path) =
            self.make_lead_path(true, end_point, rev_end_dir, end_beacon, tool_bound_paths)?
        else {
            return Ok(None);
        };
        lead_in_path.reverse();

        let mut link_path: Path64 = Vec::new();
        let mut link_type = MotionType::Cutting;
        if let Some(prev) = prev_point {
            if let Some(resolved) = self.resolve_link_path(prev, lead_in_path[0])? {
                link_path = resolved;
                link_type = MotionType::LinkClear;
                // The last half step-over of the link is handed to the way in (and counts
                // as cutting), for as long as that piece is not clear.
                let mut remaining = params.step_over_scaled / 2.0;
                while link_path.len() >= 2 && remaining > NTOL {
                    let p1 = link_path[link_path.len() - 2];
                    let p2 = link_path[link_path.len() - 1];
                    let l = distance(p1, p2);
                    if l >= remaining {
                        let split = pt_round(
                            p1.x as f64 + (p2.x - p1.x) as f64 * (l - remaining) / l,
                            p1.y as f64 + (p2.y - p1.y) as f64 * (l - remaining) / l,
                        );
                        link_path.pop();
                        link_path.push(split);
                        lead_in_path.insert(0, split);
                        remaining = 0.0;
                        if !self.is_clear_path(&[p2, split], 0.0)? {
                            remaining = params.step_over_scaled / 2.0;
                        }
                    } else {
                        link_path.pop();
                        lead_in_path.insert(0, p1);
                        remaining -= l;
                        if remaining < NTOL && !self.is_clear_path(&[p2, p1], 0.0)? {
                            remaining = params.step_over_scaled / 2.0;
                        }
                    }
                }
            } else {
                link_type = MotionType::LinkNotClear;
                let front = lead_in_path[0];
                let dist = distance(prev, front);
                // (dist 0: no direction – the original's two points then lie at the far
                // corner of the integer range, outside the bounds: not allowed)
                if dist > 0.0
                    && dist < 2.0 * params.step_over_scaled
                    && self.is_allowed_to_cut_through(
                        pt_round(
                            prev.x as f64 + (front.x - prev.x) as f64 / dist,
                            prev.y as f64 + (front.y - prev.y) as f64 / dist,
                        ),
                        pt_round(
                            front.x as f64 - (front.x - prev.x) as f64 / dist,
                            front.y as f64 - (front.y - prev.y) as f64 / dist,
                        ),
                        None,
                        tool_bound_paths,
                    )?
                {
                    link_type = MotionType::Cutting;
                }
                // a straight move at clearance height
                link_path = vec![prev, front];
            }
        }

        let mut link_paths = vec![link_path, lead_in_path];
        if link_type == MotionType::LinkClear {
            smooth_paths(&mut link_paths, 0.1 * params.step_over_scaled, 1, 4);
        }
        let lead_in_path = link_paths.pop().unwrap();
        let link_path = link_paths.pop().unwrap();
        if prev_point.is_some() {
            result.push((link_type, to_mm(params, &link_path)));
        }
        result.push((MotionType::Cutting, to_mm(params, &lead_in_path)));
        Ok(Some(result))
    }

    fn find_link_path(
        &mut self,
        prev: Option<Point64>,
        start: Point64,
        dir: Vec2,
    ) -> R<Option<Vec<TPath>>> {
        let bounds = std::mem::take(&mut self.tool_bound_paths);
        let result = self.find_link_path_in(prev, start, dir, &bounds);
        self.tool_bound_paths = bounds;
        result
    }

    /// `AppendToolPath`: puts the link and the pass into the result and adds a way out of
    /// the cut. Returns the position and direction after the way out, if there is one.
    fn append_tool_path(
        &mut self,
        pass: &[Point64],
        link: &[TPath],
        tool_bound_paths: &Paths64,
    ) -> R<Option<(Point64, Vec2)>> {
        let params = self.params;
        for lp in link {
            self.output.paths.push(lp.clone());
        }
        if pass.is_empty() {
            return Ok(None);
        }
        self.output
            .paths
            .push((MotionType::Cutting, to_mm(params, pass)));
        if pass.len() < 2 {
            return Ok(None);
        }
        let prev_point = pass[pass.len() - 1];
        let prev_dir = path_direction(pass, pass.len() - 1);
        let closest = distance_point_to_paths_sqrd(tool_bound_paths, prev_point);
        let mut boundary_dir = boundary_direction(tool_bound_paths, &closest);
        let beacon_offset = cmax(
            cmin(params.step_over_scaled, path_length(pass) / 2.0) * 1.5,
            8.0 * MIN_STEP_CLIPPER,
        );
        // (squared distance against the offset, as in the original)
        if closest.dist_sqrd > beacon_offset {
            boundary_dir = prev_dir;
        }
        let mut beacon_dir = Vec2::new(prev_dir.x - boundary_dir.y, prev_dir.y + boundary_dir.x);
        normalize(&mut beacon_dir);
        if !is_finite_dir(beacon_dir) {
            return Ok(None); // no direction, no way out
        }
        let beacon = pt_round(
            prev_point.x as f64 + beacon_offset * beacon_dir.x,
            prev_point.y as f64 + beacon_offset * beacon_dir.y,
        );
        let Some(lead_out) =
            self.make_lead_path(false, prev_point, prev_dir, beacon, tool_bound_paths)?
        else {
            return Ok(None);
        };
        let mut lead_out_paths = vec![lead_out];
        smooth_paths(&mut lead_out_paths, 0.1 * params.step_over_scaled, 1, 4);
        let lead_out = lead_out_paths.pop().unwrap();
        self.output
            .paths
            .push((MotionType::Cutting, to_mm(params, &lead_out)));
        self.expand_cleared(&lead_out)?;
        let Some(&p2) = lead_out.last() else {
            return Ok(None);
        };
        let p1 = if lead_out.len() >= 2 {
            lead_out[lead_out.len() - 2]
        } else {
            prev_point
        };
        Ok(Some((p2, direction(p1, p2))))
    }

    /// `ProcessPolyNode`: the passes of the interior clearing, then the finishing passes.
    fn run(&mut self, finishing_paths: Paths64, initial_cleared: &Paths64) -> R<()> {
        let params = self.params;
        let r = params.tool_radius;
        let scale = params.scale as f64;
        let mut tool_pos;
        let mut tool_dir;
        let mut pass_tool_path: Path64 = Vec::new();
        let mut gyro: Vec<Vec2> = Vec::new();
        let mut cleared_before_pass: Paths64 = self.cleared.get().clone();
        let mut link_path: Vec<TPath>;

        match self.get_engage_point(None)? {
            Some((pos, dir, link)) => {
                tool_pos = pos;
                tool_dir = dir;
                self.entry_point = match link.first().and_then(|l| l.1.first()) {
                    Some(&(x, y)) => pt_trunc(x * scale, y * scale),
                    None => tool_pos,
                };
                self.output.start = (
                    self.entry_point.x as f64 / scale,
                    self.entry_point.y as f64 / scale,
                );
                link_path = link;
            }
            None => {
                // no way in from the side: plunge along a helix
                let Some((pos, dir)) = self.find_entry_point()? else {
                    return Ok(());
                };
                tool_pos = pos;
                tool_dir = dir;
                self.output.start = (tool_pos.x as f64 / scale, tool_pos.y as f64 / scale);
                link_path = Vec::new();
            }
        }
        self.output.return_motion = MotionType::Cutting;
        self.output.helix_center = (
            self.entry_point.x as f64 / scale,
            self.entry_point.y as f64 / scale,
        );

        let mut bad_engage_count = 0;
        loop {
            self.output.stats.passes += 1;
            pass_tool_path.clear();
            self.to_clear_path.clear();
            self.angle_history.clear();
            self.angle_history.push(0.0);

            // the link belongs to the cleared area
            for (motion, points) in &link_path.clone() {
                if *motion == MotionType::Cutting || *motion == MotionType::LinkClear {
                    let p = to_units(params, points);
                    self.expand_cleared(&p)?;
                }
            }

            self.angle = PI / 4.0; // first angle of a pass
            gyro.clear();
            for _ in 0..DIRECTION_SMOOTHING_BUFLEN {
                gyro.push(tool_dir);
            }

            // the points of the pass
            loop {
                tool_dir = average_direction(&gyro);
                let t = now();
                let it = self.iterate_next_step(tool_pos, tool_dir)?;
                self.output.stats.nanos[T_PASS_STEPS] += since(t);
                if it.too_many_iterations {
                    self.output.stats.steps_exceeded += 1;
                }
                if it.failed {
                    break;
                }
                self.output.stats.steps_taken += 1;
                if let Some(angle) = it.iteration_angle {
                    self.angle_history.push(angle);
                    if self.angle_history.len() > ANGLE_HISTORY_POINTS {
                        self.angle_history.remove(0);
                    }
                }
                // After a turn of more than 45° since the cleared area was last brought up
                // to date, the next step could look more than 90° away from that direction:
                // bring it up to date.
                if self.last_expand_tool_dir.x * it.new_tool_dir.x
                    + self.last_expand_tool_dir.y * it.new_tool_dir.y
                    < (PI / 4.0).cos()
                {
                    let path = std::mem::take(&mut self.to_clear_path);
                    self.expand_cleared(&path)?;
                    self.last_expand_tool_dir = tool_dir;
                }
                if self.to_clear_path.is_empty() {
                    self.to_clear_path.push(tool_pos);
                }
                self.to_clear_path.push(it.new_tool_pos);
                if pass_tool_path.is_empty() {
                    pass_tool_path.push(tool_pos);
                }
                pass_tool_path.push(it.new_tool_pos);
                tool_pos = it.new_tool_pos;
                gyro.push(it.new_tool_dir);
                gyro.remove(0);
            }

            if !self.to_clear_path.is_empty() {
                let path = std::mem::take(&mut self.to_clear_path);
                self.expand_cleared(&path)?;
            }

            let newly_cleared = difference(self.cleared.get(), &cleared_before_pass)?;
            let mut cumulative_cut_area = 0.0;
            for a in &newly_cleared {
                cumulative_cut_area += area(a);
            }
            if cumulative_cut_area >= 1.0 {
                let cleaned = simplify_open(&pass_tool_path, CLEAN_PATH_TOLERANCE);
                let bounds = std::mem::take(&mut self.tool_bound_paths);
                let new_pos = self.append_tool_path(&cleaned, &link_path, &bounds);
                self.tool_bound_paths = bounds;
                // (the original also takes over the direction; the engagement below sets it anew)
                if let Some((pos, _)) = new_pos? {
                    tool_pos = pos;
                }
                bad_engage_count = 0;
            } else {
                bad_engage_count += 1;
            }
            if bad_engage_count > 10000 {
                self.output.flags.too_many_failed_engagements = true;
                break;
            }

            cleared_before_pass = self.cleared.get().clone();
            match self.get_engage_point(Some(tool_pos))? {
                Some((pos, dir, link)) => {
                    tool_pos = pos;
                    tool_dir = dir;
                    link_path = link;
                    self.last_expand_tool_dir = tool_dir;
                }
                None => {
                    // is anything left uncleared?
                    let remaining = self.cleared.get().iter().any(|p| {
                        !p.is_empty()
                            && is_point_within_cut_region(&self.tool_bound_paths, p[0])
                            && distance_point_to_paths_sqrd(&self.bound_paths, p[0]).dist_sqrd
                                > (4 * i128::from(r) * i128::from(r)) as f64
                    });
                    if remaining {
                        self.output.flags.uncleared_area_remains = true;
                    }
                    break;
                }
            }
        }

        // would a finishing cut be deeper than planned anywhere?
        let cleared_locations = offset_paths(self.cleared.get(), -(r as f64))?;
        let tbp_shrink = offset_paths(
            &self.tool_bound_paths,
            ((-params.step_over_scaled * FINISHING_THICKNESS_SCALE - MIN_STEP_CLIPPER) as i64)
                as f64,
        )?;
        if !difference(&tbp_shrink, &cleared_locations)?.is_empty() {
            self.output.flags.failed_to_set_up_finishing_pass = true;
        }

        if params.finishing_profile {
            self.finish(finishing_paths, &mut tool_pos)?;
            self.output.return_motion = if self.is_clear_path(&[tool_pos, self.entry_point], 0.0)? {
                MotionType::LinkClear
            } else {
                MotionType::LinkNotClear
            };
        }

        let mut initial_area = 0.0;
        for path in initial_cleared {
            initial_area += area(path);
        }
        let mut final_area = 0.0;
        for path in self.cleared.get() {
            final_area += area(path);
        }
        self.output.cleared_area = (final_area - initial_area) / (scale * scale);
        Ok(())
    }

    /// The finishing passes: along every wall once, at a tenth of the step-over, nearest
    /// first. Walls that need no pass (z = 0: the edge of the stock, or cleared before) are
    /// left out, so a line around the region may fall into several open passes.
    fn finish(&mut self, finishing_paths: Paths64, tool_pos: &mut Point64) -> R<()> {
        let params = self.params;
        // the tool bounds now follow the finishing passes (3 units wider)
        let mut tbp_modified: Paths64 = Vec::new();
        for fp in &finishing_paths {
            let offset = if nesting_level(fp, &finishing_paths) % 2 == 1 {
                3.0
            } else {
                -3.0
            };
            let out = offset_path(fp, offset, EndType::Polygon)?;
            let orientation = is_positive(fp);
            for mut p in out {
                if is_positive(&p) != orientation {
                    p.reverse();
                }
                tbp_modified.push(p);
            }
        }
        let tool_bound_paths = tbp_modified;

        // closed passes (every point z = 1) and open ones (runs of z = 1)
        let mut closed_passes: Paths64 = Vec::new();
        let mut open_passes: Paths64 = Vec::new();
        for p in &finishing_paths {
            let start_idx = p.iter().position(|q| q.z == 0).unwrap_or(0);
            let mut current: Path64 = Vec::new();
            for offset in 0..p.len() {
                let q = p[(start_idx + offset) % p.len()];
                if q.z == 1 {
                    current.push(q);
                } else if !current.is_empty() {
                    open_passes.push(std::mem::take(&mut current));
                }
            }
            if current.len() == p.len() {
                closed_passes.push(p.clone());
            } else if !current.is_empty() {
                open_passes.push(current);
            }
        }

        // a pass further than a tool radius outside the stock cuts nothing
        let stock_expanded = offset_paths(&params.stock, params.tool_radius as f64)?;

        while !closed_passes.is_empty() || !open_passes.is_empty() {
            let (shifted, is_closed) = pop_next_finishing_pass(
                &mut closed_passes,
                &mut open_passes,
                *tool_pos,
                params.step_over_scaled,
            );
            if shifted.is_empty() {
                continue;
            }
            if path_intersect_area(&shifted, &stock_expanded, is_closed)?.is_empty() {
                continue;
            }
            let mut cleaned = simplify_open(&shifted, CLEAN_PATH_TOLERANCE);
            if cleaned.is_empty() {
                continue;
            }
            // the pass must end where it should, but not with a very short last piece
            let end_point = if is_closed {
                cleaned[0]
            } else {
                shifted[shifted.len() - 1]
            };
            if cleaned[cleaned.len() - 1] != end_point {
                if distance(end_point, cleaned[cleaned.len() - 1]) < CLEAN_PATH_TOLERANCE {
                    cleaned.pop();
                }
                cleaned.push(end_point);
            }
            let link = self.find_link_path_in(
                Some(*tool_pos),
                cleaned[0],
                path_direction(&cleaned, 1),
                &tool_bound_paths,
            )?;
            let Some(link) = link else {
                self.output.flags.finishing_lead_in_failed = true;
                continue;
            };
            match self.append_tool_path(&cleaned, &link, &tool_bound_paths)? {
                Some((pos, _)) => *tool_pos = pos,
                None => *tool_pos = cleaned[cleaned.len() - 1],
            }
            self.expand_cleared(&cleaned)?;
            for (motion, points) in &link {
                if *motion == MotionType::Cutting {
                    let p = to_units(params, points);
                    self.expand_cleared(&p)?;
                }
            }
        }
        Ok(())
    }
}
