//! Adaptive clearing in the plane: tool paths that keep the cut area per distance constant
//! (a port of FreeCAD's `Adaptive2d`, `src/Mod/CAM/libarea/Adaptive.cpp`, © 2018 Kresimir
//! Tusek and the FreeCAD contributors, LGPL-2.1-or-later; state of FreeCAD main on
//! 2026-12-18, including "bad nesting check ruins area computation" of 2026-12-10).
//!
//! **The question:** polygons of the stock, polygons of the area to clear (outlines and
//! islands), a tool diameter and a step-over. Wanted: per connected region the moves of
//! the tool centre that clear it – cutting moves that never engage more than the step-over,
//! links through cleared area with the tool down, links that need a lift – and where the
//! region is entered (from the open side, or along a helix at a point given back).
//!
//! **Why here.** In the addon's "Räumen" this is the largest single computation (about
//! 25 s on the reference parts), the C++ original runs on one core, and it does not give
//! the same path twice for the same input (see *Deterministic* below).
//!
//! # The algorithm in words
//!
//! Everything is computed on an integer grid of `scale` units per mm (48 units are the
//! smallest step; `scale = 48 / tolerance / min(1, step_over · diameter)`), with polygon
//! operations (union, difference, offset) from the pure-Rust port of Clipper2.
//!
//! **Preparing the region** ([`run`]). The input outlines are cleaned, joined and united;
//! outer lines get positive, holes negative orientation. Every input point is marked
//! (z = 1) as "this wall needs a finishing pass". Unless `force_inside_out` is set, the
//! space outside the stock is added to the area the tool may use and to the area that
//! counts as cleared – its edges are marked z = 0 (no finishing pass along the edge of the
//! stock). Walls that run through area which is cleared already lose their mark as well.
//! The *tool bounds* – where the tool centre may be – are the input moved inwards by the
//! tool radius plus the finishing allowance (a tenth of the step-over). Every outer line
//! of the tool bounds with its holes is one region; regions are independent of each other
//! and are computed in parallel.
//!
//! **One region** (`region.rs`).
//!
//! 1. *Engage.* Candidates for the start of a pass lie on a line where the tool stands in
//!    cleared area and its edge just reaches into material. Walking along that line, the
//!    first point with a workable start direction is a candidate; the one with the
//!    cheapest way from the last position wins. If no pass has been cut yet and nothing
//!    is cleared, the region is entered along a helix instead: at the centre of what is
//!    left when the region is shrunk until it vanishes, with the largest radius between
//!    the minimum and the target that fits.
//! 2. *A pass.* Step by step (48 to 384 units) the tool turns by at most ±45° so that the
//!    area the step cuts – new tool circle minus old tool circle minus cleared area – per
//!    distance matches `step_over` of a full slot. The angle is found by a search that
//!    starts from the average of the last angles, tries both ends and then interpolates
//!    (`iterate_next_step`); the area itself is computed exactly from the polygons
//!    (`cleared.rs`, `calc_cut_area`). A step that would leave the tool bounds is turned
//!    along the boundary. The pass ends when no step cuts any more, cuts more than twice
//!    the target, or would be conventional milling.
//! 3. *Leaving and linking.* The pass gets a short curved way out into cleared area, the
//!    next one a curved way in (`make_lead_path`). Between them the tool stays down if a
//!    way through cleared area exists that is at most `keep_tool_down_dist_ratio` times
//!    the straight distance (`resolve_link_path`); otherwise the link is marked as one
//!    that needs a lift.
//! 4. Steps 1–3 repeat until no engagement is left.
//! 5. *Finishing.* One pass along every marked wall, nearest first, linked the same way.
//!
//! # Faithful to the original, with these differences
//!
//! * **Deterministic.** The original stops the search for a tool-down link after a fixed
//!   CPU time (`clock()`), so its result depends on the speed and load of the machine.
//!   Here the search stops after a fixed amount of counted work ([`LINK_WORK_LIMIT`]).
//!   There is no clock, no random number and no shared state between regions: the same
//!   job gives the same bytes on every run, with any number of threads.
//! * **Sorting.** Where the original sorts with `std::sort` (order of equal elements
//!   unspecified), equal elements keep their order here.
//! * **No progress callback, no cancel.** Work is bounded instead: a region may try at
//!   most [`MAX_STEPS`] tool steps, then the job ends with an error.
//! * **Only clearing inside** (`ClearingInside`). The other three modes of the original
//!   (clearing outside, profiling inside/outside) are rejected with an error.
//! * Undefined behaviour of the original on degenerate input (empty paths, division by a
//!   zero length) is an error or a skipped path here.
//!
//! # Parallel
//!
//! Regions share only read-only data (the settings, the stock, the initial cleared
//! area); each one owns its cleared area and its result. They are distributed with rayon
//! and collected in their fixed order, so threads change the time, never the result.
//!
//! # Faster where the result stays the same
//!
//! Two questions of the original cost most of its time on parts with many passes, and both
//! are asked of the whole cleared area although only its neighbourhood matters:
//!
//! * After every step of a way out of a cut the original offsets the whole cleared area
//!   inwards, only to ask whether the tool centre is inside. Here the distance of the
//!   centre from the nearest edge answers it, and the offset is computed only where that
//!   distance is within 4 units of the offset (`ClearedArea::contains_inward`).
//! * The search for a tool-down link tests hundreds of positions against the same cleared
//!   area, each with a polygon difference. A grid over the edges (`index.rs`) settles the
//!   positions that are far from close; the others go the original's way.
//!
//! Built with the feature `adaptive-verify`, every such answer is computed both ways and
//! compared (`examples/adaptive_corpus.rs` runs recorded jobs of the original with it).

mod cleared;
mod geom;
mod index;
mod region;
#[cfg(test)]
mod tests;

use clipper2_rs::{ClipType, Clipper64, ClipperOffset, EndType, FillRule, JoinType};
use geom::*;
use rayon::prelude::*;
use std::cell::RefCell;
use std::collections::{BTreeMap, BTreeSet};
use std::rc::Rc;

/// Smallest tool step in integer units (`MIN_STEP_CLIPPER`; derivation in `Adaptive.hpp`).
pub(crate) const MIN_STEP_CLIPPER: f64 = 16.0 * 3.0;
/// Most tries of the angle search per step.
pub(crate) const MAX_ITERATIONS: i32 = 30;
/// How close the cut area has to be to the target: 5 %.
pub(crate) const AREA_ERROR_FACTOR: f64 = 0.05;
/// The finishing pass takes this fraction of the step-over.
pub(crate) const FINISHING_THICKNESS_SCALE: f64 = 1.0 / 10.0;

/// Most tool steps a region may try (each one is up to 30 area computations); more end the
/// job with an error. Measured 2026-12-19: 6 000 to 14 000 steps per second, and the largest
/// region of the recorded jobs takes 33 691 steps – so this bound is some minutes of work,
/// sixty times the largest region known.
pub const MAX_STEPS: u64 = 2_000_000;
/// Work a single tool-down link may cost before it is given up. Counted is what the search
/// really does: a clearance test that goes the original's way (a polygon difference) costs
/// the number of points of the cleared area plus 64; one that the grid over the edges
/// settles costs 64; one round of the sideways scan costs a sixteenth of the points. This
/// is the limit at a keep-tool-down ratio of up to 3; above, it grows with the ratio as
/// the original's time limit does.
///
/// Chosen so that the search ends after about the original's half second of CPU time –
/// of this port's own time, so it gets further in that time than the original where the
/// grid answers. Measured on the recorded jobs (2026-12-19, 12 cores / 24 threads): the
/// original's way of testing takes 70 to 160 ns per unit; the searches of this port, all
/// work counted as above, take 56 to 130 ns per unit (the jobs with more than 20 000
/// units; one job 39), so the limit is 0.3 to 0.65 s. No recorded job comes near it: the
/// largest search costs 181 598 units, under 4 % of the limit, and none of the 19 jobs
/// ends a search at the limit. (Until 2026-12-19 every test was counted the long way,
/// which ended searches that the grid answers in a few hundredths of a second.)
pub const LINK_WORK_LIMIT: u64 = 5_000_000;
/// Most points of all input polygons together. The polygon operations hold several copies
/// of them at once (estimated: 1 to 2 GB at 4 million points), so the bound is set for a
/// machine with little memory; real jobs have a few thousand.
pub const MAX_POINTS: usize = 500_000;
/// Largest tool radius in integer units: its square, and four times its square, are
/// computed in integers and have to fit (i64 holds the square up to 3.03e9).
pub const MAX_RADIUS_UNITS: f64 = 2.0e9;
/// Largest coordinate in integer units (far below what the polygon library can hold, so
/// that offsets by a hundred tool radii stay in range).
pub const MAX_UNITS: f64 = 1.0e13;

/// What a piece of the result is (`MotionType` of the original, same numbers).
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum MotionType {
    /// Cutting move (also the curved ways in and out).
    #[default]
    Cutting = 0,
    /// Link through cleared area: the tool may stay down.
    LinkClear = 1,
    /// Link over material: the tool has to lift.
    LinkNotClear = 2,
}

/// `OperationType` of the original; only [`OperationType::ClearingInside`] is computed.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum OperationType {
    ClearingInside = 0,
    ClearingOutside = 1,
    ProfilingInside = 2,
    ProfilingOutside = 3,
}

/// A polygon or polyline in mm.
pub type DPath = Vec<[f64; 2]>;

/// One job: the settings of `Adaptive2d` and the three polygon sets of `Execute`.
#[derive(Clone, Debug)]
pub struct AdaptiveJob {
    pub tool_diameter: f64,
    /// Diameter of the helix the tool centre runs on when plunging; 0: the tool diameter.
    pub helix_ramp_target_diameter: f64,
    /// Smallest such diameter that is still accepted (at least an eighth of the tool).
    pub helix_ramp_min_diameter: f64,
    /// Step-over as a fraction of the tool diameter (0 < f ≤ 1).
    pub step_over_factor: f64,
    /// Accuracy; held between 0.01 and 1. Smaller: finer grid, shorter steps.
    pub tolerance: f64,
    pub stock_to_leave: f64,
    /// True: the tool never uses the space outside the stock.
    pub force_inside_out: bool,
    pub finishing_profile: bool,
    pub keep_tool_down_dist_ratio: f64,
    pub op_type: OperationType,
    /// Outline of the material.
    pub stock_paths: Vec<DPath>,
    /// Outlines and islands of the area to clear.
    pub paths: Vec<DPath>,
    /// What is cleared already.
    pub cleared_paths: Vec<DPath>,
}

/// Warnings of the original, per region.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Flags {
    pub start_point_not_found: bool,
    pub lead_path_failed: bool,
    pub too_many_failed_engagements: bool,
    pub uncleared_area_remains: bool,
    pub failed_to_set_up_finishing_pass: bool,
    pub finishing_lead_in_failed: bool,
}

/// Counted work of a region; for measuring, never for decisions.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Stats {
    pub passes: u64,
    pub steps_taken: u64,
    pub steps_exceeded: u64,
    pub iterations: u64,
    pub cut_area_calls: u64,
    pub expand_calls: u64,
    pub clear_path_calls: u64,
    pub engage_tries: u64,
    pub links_tried: u64,
    pub links_over_limit: u64,
    /// Clearance tests that the grid over the cleared area could not settle.
    pub clear_path_exact: u64,
    /// Work of the most expensive link search (in the units of [`LINK_WORK_LIMIT`]).
    pub link_work_max: u64,
    /// Work of all link searches together.
    pub link_work_total: u64,
    /// Nanoseconds per kind of work ([`TIMED`]); all 0 unless built with the feature
    /// `adaptive-timing`. The kinds overlap (a lead contains cut areas).
    pub nanos: [u64; 10],
}

/// What [`Stats::nanos`] counts, in order.
pub const TIMED: [&str; 10] = [
    "cut-area",
    "expand",
    "clear-path",
    "engage",
    "engage-offsets",
    "lead",
    "lead-offsets",
    "link",
    "entry",
    "pass-steps",
];

/// Result of one region (`AdaptiveOutput`).
#[derive(Clone, Debug, Default, PartialEq)]
pub struct RegionOutput {
    /// Centre of the plunge helix (or the start of the first way in).
    pub helix_center: (f64, f64),
    /// Where the tool starts.
    pub start: (f64, f64),
    /// The moves in order, in mm.
    pub paths: Vec<(MotionType, Vec<(f64, f64)>)>,
    /// How the tool may go back from the end to the start.
    pub return_motion: MotionType,
    /// Newly cleared area in mm².
    pub cleared_area: f64,
    pub flags: Flags,
    pub stats: Stats,
}

/// The regions as one row of numbers – the reply of the program and of the C interface:
///
/// ```text
/// n_regions
/// per region:  start x, start y, helix centre x, y, return motion (0, 1, 2),
///              cleared area (mm²), warnings (bits, see below), n_pieces
///   per piece: kind (0 cutting, 1 link tool down, 2 link with lift), n_points,
///              x, y of every point
/// ```
/// Warning bits: 1 no start point found, 2 a way in or out failed, 4 too many failed
/// engagements, 8 uncleared area remains, 16 a finishing cut may be deeper than planned,
/// 32 no way into a finishing pass.
pub fn flatten(regions: &[RegionOutput]) -> Vec<f64> {
    let mut out = vec![regions.len() as f64];
    for r in regions {
        let f = r.flags;
        let bits = u32::from(f.start_point_not_found)
            | u32::from(f.lead_path_failed) << 1
            | u32::from(f.too_many_failed_engagements) << 2
            | u32::from(f.uncleared_area_remains) << 3
            | u32::from(f.failed_to_set_up_finishing_pass) << 4
            | u32::from(f.finishing_lead_in_failed) << 5;
        out.extend_from_slice(&[
            r.start.0,
            r.start.1,
            r.helix_center.0,
            r.helix_center.1,
            r.return_motion as i32 as f64,
            r.cleared_area,
            bits as f64,
            r.paths.len() as f64,
        ]);
        for (kind, points) in &r.paths {
            out.push(*kind as i32 as f64);
            out.push(points.len() as f64);
            for p in points {
                out.push(p.0);
                out.push(p.1);
            }
        }
    }
    out
}

fn check_paths(name: &str, paths: &[DPath], scale: f64, total: &mut usize) -> Result<(), String> {
    for path in paths {
        *total += path.len();
        for p in path {
            if !(p[0].is_finite() && p[1].is_finite()) {
                return Err(format!("adaptive: a coordinate of {name} is not finite"));
            }
            if !((p[0] * scale).abs() <= MAX_UNITS && (p[1] * scale).abs() <= MAX_UNITS) {
                return Err(format!(
                    "adaptive: a coordinate of {name} is too large for this accuracy"
                ));
            }
        }
    }
    Ok(())
}

/// Integer units per mm for a job (`scaleFactor`), after the tolerance was clamped.
fn scale_of(job: &AdaptiveJob) -> f64 {
    let tolerance = cmin(cmax(job.tolerance, 0.01), 1.0);
    (MIN_STEP_CLIPPER / tolerance / cmin(1.0, job.step_over_factor * job.tool_diameter)).trunc()
}

/// Checks a job; [`run`] calls it, a parser may call it first to answer early.
pub fn check(job: &AdaptiveJob) -> Result<(), String> {
    if job.op_type != OperationType::ClearingInside {
        return Err("adaptive: only clearing inside is computed here (operation type 0)".into());
    }
    let positive = |name: &str, v: f64| {
        if v.is_finite() && v > 0.0 {
            Ok(())
        } else {
            Err(format!("adaptive: {name} is {v}, it has to be above 0"))
        }
    };
    let not_negative = |name: &str, v: f64| {
        if v.is_finite() && v >= 0.0 {
            Ok(())
        } else {
            Err(format!("adaptive: {name} is {v}, it must not be negative"))
        }
    };
    positive("the tool diameter", job.tool_diameter)?;
    positive("the tolerance", job.tolerance)?;
    positive("the step-over", job.step_over_factor)?;
    if job.step_over_factor > 1.0 {
        return Err(format!(
            "adaptive: the step-over is {}, it is a fraction of the diameter (at most 1)",
            job.step_over_factor
        ));
    }
    not_negative("the helix diameter", job.helix_ramp_target_diameter)?;
    not_negative("the smallest helix diameter", job.helix_ramp_min_diameter)?;
    not_negative("the stock to leave", job.stock_to_leave)?;
    not_negative("the keep-tool-down ratio", job.keep_tool_down_dist_ratio)?;
    let scale = scale_of(job);
    if !(1.0..=1.0e7).contains(&scale) {
        return Err(format!(
            "adaptive: {scale} grid units per mm, 1 to 10 000 000 are possible"
        ));
    }
    let tool_radius = (job.tool_diameter * scale / 2.0).trunc();
    if !(16.0..=MAX_RADIUS_UNITS).contains(&tool_radius) {
        return Err(format!(
            "adaptive: a tool radius of {tool_radius} grid units, 16 to {MAX_RADIUS_UNITS:e} are \
             possible (a larger tool needs a coarser tolerance)"
        ));
    }
    let mut total = 0;
    check_paths("the stock", &job.stock_paths, scale, &mut total)?;
    check_paths("the area", &job.paths, scale, &mut total)?;
    check_paths("the cleared area", &job.cleared_paths, scale, &mut total)?;
    if total > MAX_POINTS {
        return Err(format!(
            "adaptive: {total} points in the polygons, at most {MAX_POINTS} are taken"
        ));
    }
    Ok(())
}

fn to_units(paths: &[DPath], scale: f64) -> Paths64 {
    paths
        .iter()
        .map(|path| {
            path.iter()
                .map(|p| pt_trunc(p[0] * scale, p[1] * scale))
                .collect()
        })
        .collect()
}

/// The z of a new point of a union: 1 (needs finishing) when either of the two crossing
/// edges has it on both ends.
fn keep_finishing_mark(e1b: Point64, e1t: Point64, e2b: Point64, e2t: Point64, p: &mut Point64) {
    let edge1 = e1b.z == 1 && e1t.z == 1;
    let edge2 = e2b.z == 1 && e2t.z == 1;
    p.z = if edge1 || edge2 { 1 } else { 0 };
}

/// `ApplyStockToLeave`.
fn apply_stock_to_leave(paths: Paths64, stock_to_leave: f64, scale: f64) -> R<Paths64> {
    if stock_to_leave > NTOL {
        return offset_paths(&paths, -stock_to_leave * scale);
    }
    // no offset, but a minimal smoothing
    let mut paths = offset_paths(&paths, -1.0)?;
    filter_close_values(&mut paths);
    let mut paths = offset_paths(&paths, 1.0)?;
    filter_close_values(&mut paths);
    Ok(paths)
}

/// Step 5e of the original: takes the finishing mark (z = 1) off those parts of an input
/// outline that run through cleared area.
///
/// The outline is cut, as an open line, with the area that is not cleared. To recognise
/// its points afterwards they are numbered in z (`i + 1`); a new point where the outline
/// enters or leaves gets a fresh number, and for it the position along the outline (a
/// number between those of its neighbours) and whether its edge was marked are noted.
/// Then the outline is put together again in order: a point missing from the cut is in
/// cleared area (z = 0); a new point takes the mark of its edge; a point in both keeps
/// its mark.
fn unmark_cleared_walls(path: &Path64, noncleared: &Paths64) -> R<Path64> {
    let n = path.len();
    if n == 0 {
        return Ok(Vec::new());
    }
    let mut indexed: Path64 = path
        .iter()
        .enumerate()
        .map(|(i, p)| Point64::new_z(p.x, p.y, (i + 1) as i64))
        .collect();
    // closed explicitly, because it is cut as an open line
    indexed.push(indexed[0]);

    struct NewPoints {
        next_z: i64,
        position: BTreeMap<i64, f64>,
        needs_finishing: BTreeMap<i64, i64>,
    }
    let first_new_z = n as i64 + 2;
    let state = Rc::new(RefCell::new(NewPoints {
        next_z: first_new_z,
        position: BTreeMap::new(),
        needs_finishing: BTreeMap::new(),
    }));
    let marks: Vec<i64> = path.iter().map(|p| p.z).collect();

    let mut clip = Clipper64::new();
    {
        let state = Rc::clone(&state);
        let n = n as i64;
        clip.set_z_callback(Some(Box::new(
            move |e1b: Point64, e1t: Point64, _e2b: Point64, _e2t: Point64, p: &mut Point64| {
                // a point exactly on an end of its edge is that end
                if p.x == e1b.x && p.y == e1b.y {
                    p.z = e1b.z;
                    return;
                }
                if p.x == e1t.x && p.y == e1t.y {
                    p.z = e1t.z;
                    return;
                }
                let mut state = state.borrow_mut();
                p.z = state.next_z;
                state.next_z += 1;
                let dx_total = (e1t.x - e1b.x) as f64;
                let dy_total = (e1t.y - e1b.y) as f64;
                let dist_total = (dx_total * dx_total + dy_total * dy_total).sqrt();
                let dx = (p.x - e1b.x) as f64;
                let dy = (p.y - e1b.y) as f64;
                let dist = (dx * dx + dy * dy).sqrt();
                // the closing edge runs from n to 1: count its far end as n + 1
                let bot = if e1b.z == 1 && e1t.z == n {
                    (n + 1) as f64
                } else {
                    e1b.z as f64
                };
                let top = if e1t.z == 1 && e1b.z == n {
                    (n + 1) as f64
                } else {
                    e1t.z as f64
                };
                let interp = dist / dist_total;
                state.position.insert(p.z, bot + interp * (top - bot));
                let mut mark_of = |z: i64| -> i64 {
                    if z >= 1 && z <= n {
                        marks[(z - 1) as usize]
                    } else {
                        *state.needs_finishing.entry(z).or_insert(0)
                    }
                };
                let both = mark_of(e1b.z) != 0 && mark_of(e1t.z) != 0;
                state.needs_finishing.insert(p.z, i64::from(both));
            },
        )));
    }
    clip.add_open_subject(&vec![indexed]);
    clip.add_clip(noncleared);
    let solution = clip
        .execute(ClipType::Intersection, FillRule::EvenOdd)
        .map_err(clip_err)?;
    drop(clip);
    let state = state.borrow();

    // every point of the cut once, in the order along the outline
    let mut seen: BTreeSet<i64> = BTreeSet::new();
    let mut points: Vec<(f64, Point64)> = Vec::new();
    for open in &solution.open {
        for &p in open {
            if seen.insert(p.z) {
                let position = if p.z >= first_new_z {
                    *state
                        .position
                        .get(&p.z)
                        .ok_or("adaptive: a point of the cut outline has no position")?
                } else {
                    p.z as f64
                };
                points.push((position, p));
            }
        }
    }
    points.sort_by(|a, b| a.0.partial_cmp(&b.0).unwrap_or(std::cmp::Ordering::Equal));

    let mut updated: Path64 = Vec::with_capacity(n + points.len());
    let mut i_path = 0;
    let mut i_cut = 0;
    while i_path < n || i_cut < points.len() {
        let next_cut = if i_cut < points.len() {
            points[i_cut].0
        } else {
            f64::MAX
        };
        let next_path = if i_path < n {
            (i_path + 1) as f64
        } else {
            f64::MAX
        };
        if next_path < next_cut {
            // only in the outline: in cleared area
            let mut p = path[i_path];
            p.z = 0;
            updated.push(p);
            i_path += 1;
        } else if next_cut < next_path {
            // only in the cut: a new point, marked like its edge
            let mut p = points[i_cut].1;
            p.z = *state
                .needs_finishing
                .get(&p.z)
                .ok_or("adaptive: a point of the cut outline has no finishing mark")?;
            updated.push(p);
            i_cut += 1;
        } else {
            if i_path >= n {
                return Err("adaptive: the cut outline cannot be put in order".into());
            }
            updated.push(path[i_path]);
            i_path += 1;
            i_cut += 1;
        }
    }
    Ok(updated)
}

/// What one region needs: the area to clear, the tool bounds, the finishing passes.
struct RegionInput {
    bound_paths: Paths64,
    tool_bound_paths: Paths64,
    finishing_paths: Paths64,
}

/// Computes a job: the regions in the order the original finds them. Uses rayon's current
/// thread pool; the result does not depend on the number of threads.
pub fn run(job: &AdaptiveJob) -> Result<Vec<RegionOutput>, String> {
    // The original gives a link search max(ratio, 3) / 6 seconds.
    let link_work = LINK_WORK_LIMIT as f64 * cmax(job.keep_tool_down_dist_ratio, 3.0) / 3.0;
    run_bounded(
        job,
        MAX_STEPS,
        if link_work.is_finite() {
            link_work as u64
        } else {
            u64::MAX
        },
    )
}

/// [`run`] with the two bounds of the work given: tool steps per region (more: an error)
/// and work per link search (more: that link lifts the tool).
pub(crate) fn run_bounded(
    job: &AdaptiveJob,
    max_steps: u64,
    link_work_limit: u64,
) -> Result<Vec<RegionOutput>, String> {
    check(job)?;
    let scale_f = scale_of(job);
    let scale = scale_f as i64;
    let tool_radius = (job.tool_diameter * scale_f / 2.0) as i64;
    let step_over_scaled = tool_radius as f64 * job.step_over_factor;

    let mut helix_target = job.helix_ramp_target_diameter;
    if helix_target < NTOL {
        helix_target = job.tool_diameter;
    }
    helix_target = cmin(helix_target, job.tool_diameter);
    let helix_min = cmax(job.helix_ramp_min_diameter, job.tool_diameter / 8.0);
    helix_target = cmax(helix_target, helix_min);
    let finish_pass_offset = if job.finishing_profile {
        (step_over_scaled * FINISHING_THICKNESS_SCALE) as i64
    } else {
        0
    };

    // the reference: what a tool cuts that moves half its radius into the full
    let tool_geometry = offset_path(&[pt(0, 0)], tool_radius as f64, EndType::Round)?;
    let tool_geometry = tool_geometry
        .first()
        .ok_or("adaptive: no tool outline")?
        .clone();
    let slot_cut = clipper2_rs::translate_path(&tool_geometry, tool_radius / 2, 0);
    let crossing = difference(&vec![tool_geometry], &vec![slot_cut])?;
    let reference_cut_area = area(crossing.first().ok_or("adaptive: no reference cut")?).abs();
    let optimal_cut_area_pd = 2.0 * job.step_over_factor * reference_cut_area / tool_radius as f64;

    // input outlines
    let converted: Paths64 = to_units(&job.paths, scale_f)
        .iter()
        .map(|path| simplify_open(path, 1.415))
        .collect();
    let input_paths = connect_paths(deduplicate_paths(&converted));
    let input_paths = union1(&input_paths)?;
    let mut input_paths = apply_stock_to_leave(input_paths, job.stock_to_leave, scale_f)?;

    let stock = union1(&to_units(&job.stock_paths, scale_f))?;
    let mut initial_cleared = union1(&to_units(&job.cleared_paths, scale_f))?;

    // 2) orientation: outer lines positive (the count includes the path itself)
    for i in 0..input_paths.len() {
        let nesting = nesting_level(&input_paths[i], &input_paths);
        if (nesting % 2 == 1) ^ is_positive(&input_paths[i]) {
            input_paths[i].reverse();
        }
    }
    // 3) every input wall needs a finishing pass
    for path in input_paths.iter_mut() {
        for p in path.iter_mut() {
            p.z = 1;
        }
    }

    // 5) the space outside the stock may be used and counts as cleared; its edges get z = 0
    if !job.force_inside_out {
        // 5a) shrunk a little, so that it overlaps input that ends on the edge of the stock
        let mut stock_rev = offset_paths(&stock, -2.0)?;
        for p in stock_rev.iter_mut() {
            p.reverse();
        }
        // 5b) a band of two tool diameters around the stock
        let overshoot = 4.0 * tool_radius as f64 + job.stock_to_leave * scale_f;
        let outside = offset_paths_with(&stock, overshoot, EndType::Polygon, JoinType::Square)?;
        // 5c) united with the input
        let mut clip = Clipper64::new();
        clip.set_z_callback(Some(Box::new(keep_finishing_mark)));
        clip.add_subject(&input_paths);
        clip.add_clip(&stock_rev);
        clip.add_clip(&outside);
        input_paths = clip
            .execute(ClipType::Union, FillRule::EvenOdd)
            .map_err(clip_err)?
            .closed;
        // 5d) and, much wider, with the cleared area
        let outside = offset_paths_with(
            &stock,
            100.0 * tool_radius as f64,
            EndType::Polygon,
            JoinType::Square,
        )?;
        clip.clear();
        clip.add_subject(&initial_cleared);
        clip.add_clip(&stock_rev);
        clip.add_clip(&outside);
        initial_cleared = clip
            .execute(ClipType::Union, FillRule::EvenOdd)
            .map_err(clip_err)?
            .closed;
    }

    // 5e) walls in cleared area need no finishing pass
    {
        let noncleared = difference(&stock, &initial_cleared)?;
        let mut updated = Vec::with_capacity(input_paths.len());
        for path in &input_paths {
            updated.push(unmark_cleared_walls(path, &noncleared)?);
        }
        input_paths = updated;
    }

    // 6) tool bounds: the input moved inwards by radius and finishing allowance; the marks
    //    travel along (collinear points are kept for that)
    let mut clipof = ClipperOffset::new(2.0, 0.25, true, false);
    clipof.set_z_callback(Some(Box::new(keep_finishing_mark)));
    clipof.add_paths(&input_paths, JoinType::Round, EndType::Polygon);
    let tool_bounds = clipof
        .execute(-((tool_radius + finish_pass_offset) as f64))
        .map_err(clip_err)?;

    // 7) every outer line of the tool bounds with the holes directly inside it is a region
    let mut regions: Vec<RegionInput> = Vec::new();
    for current in &tool_bounds {
        if current.is_empty() {
            continue;
        }
        let nesting = nesting_level(current, &tool_bounds);
        if nesting % 2 != 1 {
            continue; // a hole
        }
        let mut current_tbp: Paths64 = vec![current.clone()];
        for other in &tool_bounds {
            if !other.is_empty()
                && not_outside(other[0], current)
                && nesting_level(other, &tool_bounds) == nesting + 1
            {
                current_tbp.push(other.clone());
            }
        }
        // 8) the finishing passes: outwards again by the allowance (from the tool bounds,
        //    not from the input, so that no pass runs through a channel the clearing
        //    could not enter)
        clipof.clear();
        clipof.add_paths(&current_tbp, JoinType::Round, EndType::Polygon);
        let finishing_paths = clipof
            .execute(finish_pass_offset as f64)
            .map_err(clip_err)?;
        // 9) what the clearing has to clear: the tool bounds widened by the radius, less
        //    3·√2 units for the rounding of three offsets
        let bound_paths = offset_paths(
            &current_tbp,
            tool_radius as f64 - (3.0 * std::f64::consts::SQRT_2).ceil(),
        )?;
        if difference(&bound_paths, &initial_cleared)?.is_empty() {
            continue; // cleared already
        }
        regions.push(RegionInput {
            bound_paths,
            tool_bound_paths: current_tbp,
            finishing_paths,
        });
    }
    drop(clipof);

    let params = region::Params {
        scale,
        tool_radius,
        step_over_scaled,
        helix_max_radius: (helix_target * scale_f / 2.0) as i64,
        helix_min_radius: (helix_min * scale_f / 2.0) as i64,
        optimal_cut_area_pd,
        keep_tool_down_dist_ratio: job.keep_tool_down_dist_ratio,
        finishing_profile: job.finishing_profile,
        stock,
        max_steps,
        link_work_limit,
    };

    // 10) the regions, each on its own; collected in their order
    regions
        .into_par_iter()
        .map(|input| {
            region::process(
                &params,
                input.bound_paths,
                input.tool_bound_paths,
                input.finishing_paths,
                &initial_cleared,
            )
        })
        .collect()
}
