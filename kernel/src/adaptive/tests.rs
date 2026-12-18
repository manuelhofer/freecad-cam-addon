//! Checks of the adaptive clearing on cases that can be verified by hand: the tool stays
//! where it may be, everything it can reach is cleared, the same job gives the same bytes.

use super::cleared::{calc_cut_area, ClearedArea, CutAreaScratch};
use super::geom::pt;
use super::*;

fn rect(x0: f64, y0: f64, x1: f64, y1: f64) -> DPath {
    vec![[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
}

fn job(stock: Vec<DPath>, area: Vec<DPath>) -> AdaptiveJob {
    AdaptiveJob {
        tool_diameter: 6.0,
        helix_ramp_target_diameter: 4.0,
        helix_ramp_min_diameter: 4.0,
        step_over_factor: 0.2,
        tolerance: 0.1,
        stock_to_leave: 0.0,
        force_inside_out: false,
        finishing_profile: true,
        keep_tool_down_dist_ratio: 3.0,
        op_type: OperationType::ClearingInside,
        stock_paths: stock,
        paths: area,
        cleared_paths: Vec::new(),
    }
}

type Segment = ((f64, f64), (f64, f64));

/// Distance of a point from a segment.
fn seg_dist(p: (f64, f64), a: (f64, f64), b: (f64, f64)) -> f64 {
    let (dx, dy) = (b.0 - a.0, b.1 - a.1);
    let len2 = dx * dx + dy * dy;
    let t = if len2 == 0.0 {
        0.0
    } else {
        (((p.0 - a.0) * dx + (p.1 - a.1) * dy) / len2).clamp(0.0, 1.0)
    };
    ((p.0 - a.0 - t * dx).powi(2) + (p.1 - a.1 - t * dy).powi(2)).sqrt()
}

/// Every move with the tool down, as segments.
fn tool_down_segments(regions: &[RegionOutput]) -> Vec<Segment> {
    let mut out = Vec::new();
    for r in regions {
        for (kind, points) in &r.paths {
            if *kind == MotionType::LinkNotClear {
                continue;
            }
            for w in points.windows(2) {
                out.push((w[0], w[1]));
            }
        }
    }
    out
}

/// Distance from a point to an axis-parallel rectangle (0 inside).
fn rect_dist(p: (f64, f64), r: [f64; 4]) -> f64 {
    let dx = (r[0] - p.0).max(p.0 - r[2]).max(0.0);
    let dy = (r[1] - p.1).max(p.1 - r[3]).max(0.0);
    (dx * dx + dy * dy).sqrt()
}

/// Largest distance of the sample points (grid of 0.5 mm inside `inner` grown by `reach`)
/// from the tool-down moves.
fn farthest_sample(
    segments: &[Segment],
    inner: [f64; 4],
    reach: f64,
    skip: impl Fn((f64, f64)) -> bool,
) -> f64 {
    let mut worst: f64 = 0.0;
    let mut y = inner[1] - reach;
    while y <= inner[3] + reach {
        let mut x = inner[0] - reach;
        while x <= inner[2] + reach {
            let p = (x, y);
            if rect_dist(p, inner) <= reach && !skip(p) {
                let d = segments
                    .iter()
                    .map(|s| seg_dist(p, s.0, s.1))
                    .fold(f64::MAX, f64::min);
                worst = worst.max(d);
            }
            x += 0.5;
        }
        y += 0.5;
    }
    worst
}

#[test]
fn cut_area_of_a_step_into_the_full() {
    // nothing cleared: the step cuts the new circle minus the old one
    let r: i64 = 1000;
    let mut cleared = ClearedArea::new(r, Vec::new());
    let mut scratch = CutAreaScratch::default();
    for (dx, dy) in [(100, 0), (0, 100), (-60, 80), (300, -400)] {
        let (area, conventional) = calc_cut_area(
            pt(5000, 7000),
            pt(5000 + dx, 7000 + dy),
            r,
            &mut cleared,
            &mut scratch,
        )
        .unwrap();
        let d = ((dx * dx + dy * dy) as f64).sqrt();
        let rf = r as f64;
        let lens =
            2.0 * rf * rf * (d / (2.0 * rf)).acos() - d / 2.0 * (4.0 * rf * rf - d * d).sqrt();
        let expected = std::f64::consts::PI * rf * rf - lens;
        assert!(
            (area - expected).abs() < expected * 1e-3,
            "{area} vs {expected}"
        );
        // symmetric about the direction of travel: half of it is on the left
        assert!(
            (conventional - expected / 2.0).abs() < expected * 2e-3,
            "{conventional}"
        );
    }
    // everything cleared: nothing is cut
    let all = vec![vec![pt(0, 0), pt(20000, 0), pt(20000, 20000), pt(0, 20000)]];
    let mut cleared = ClearedArea::new(r, all);
    let (area, _) = calc_cut_area(
        pt(5000, 7000),
        pt(5100, 7000),
        r,
        &mut cleared,
        &mut scratch,
    )
    .unwrap();
    assert!(area.abs() < 1.0, "{area}");
    // the upper half plane cleared, moving along its edge: half of the crescent is cut
    let upper = vec![vec![
        pt(0, 7000),
        pt(20000, 7000),
        pt(20000, 20000),
        pt(0, 20000),
    ]];
    let mut cleared = ClearedArea::new(r, upper);
    let (area, conventional) = calc_cut_area(
        pt(5000, 7000),
        pt(5100, 7000),
        r,
        &mut cleared,
        &mut scratch,
    )
    .unwrap();
    let rf = r as f64;
    let lens = 2.0 * rf * rf * (100.0 / (2.0 * rf)).acos() - 50.0 * (4.0 * rf * rf - 1.0e4).sqrt();
    let half = (std::f64::consts::PI * rf * rf - lens) / 2.0;
    assert!((area - half).abs() < half * 1e-3, "{area} vs {half}");
    // the material is on the right of the travel: climb milling, nothing conventional
    assert!(conventional.abs() < half * 1e-3, "{conventional}");
}

#[test]
fn closed_pocket_is_cleared_inside_its_walls() {
    // a pocket 40 × 30 in a larger block: no way in from the side, so a helix
    let job = job(
        vec![rect(-20.0, -20.0, 60.0, 50.0)],
        vec![rect(0.0, 0.0, 40.0, 30.0)],
    );
    let regions = run(&job).unwrap();
    assert_eq!(regions.len(), 1);
    let region = &regions[0];
    assert_eq!(region.flags, Flags::default());
    assert!(!region.paths.is_empty());
    let radius = 3.0;
    // the tool centre stays a radius away from every wall
    for (_, points) in &region.paths {
        for p in points {
            assert!(
                p.0 >= radius - 0.02 && p.0 <= 40.0 - radius + 0.02,
                "x {}",
                p.0
            );
            assert!(
                p.1 >= radius - 0.02 && p.1 <= 30.0 - radius + 0.02,
                "y {}",
                p.1
            );
        }
    }
    // the plunge: the start lies on the helix (diameter 4) around its centre, inside
    let (cx, cy) = region.helix_center;
    assert!(
        cx > radius + 2.0
            && cx < 40.0 - radius - 2.0
            && cy > radius + 2.0
            && cy < 30.0 - radius - 2.0
    );
    let start_dist = ((region.start.0 - cx).powi(2) + (region.start.1 - cy).powi(2)).sqrt();
    assert!((start_dist - 2.0).abs() < 0.01, "{start_dist}");
    // everything the tool can reach is cleared: no point further than a radius from a move.
    // The helix itself is not among the moves (the caller makes it): its disc is left out.
    let segments = tool_down_segments(&regions);
    let inner = [radius, radius, 40.0 - radius, 30.0 - radius];
    let worst = farthest_sample(&segments, inner, radius - 0.05, |p| {
        ((p.0 - cx).powi(2) + (p.1 - cy).powi(2)).sqrt() <= 2.0 + radius
    });
    assert!(
        worst <= radius + 0.02,
        "a point {worst} mm from the nearest move"
    );
    // the cleared area reported is close to that of the pocket with rounded corners
    let expected = 40.0 * 30.0 - (4.0 - std::f64::consts::PI) * radius * radius;
    assert!(
        (region.cleared_area - expected).abs() < 2.0,
        "{}",
        region.cleared_area
    );
    // and no move with the tool down engages more than twice the step-over at a time: the
    // paths of a pass are at most about a step-over (1.2 mm) apart – checked through the
    // length: clearing 1200 mm² at 1.2 mm takes about 1000 mm, never less
    let cut_length: f64 = segments.iter().map(|s| seg_dist(s.0, s.1, s.1)).sum();
    assert!(cut_length > expected / (0.2 * 6.0) * 0.9, "{cut_length}");
}

#[test]
fn pocket_with_island_keeps_off_the_island() {
    let island = [15.0, 10.0, 25.0, 20.0];
    let job = job(
        vec![rect(-20.0, -20.0, 60.0, 50.0)],
        vec![
            rect(0.0, 0.0, 40.0, 30.0),
            rect(island[0], island[1], island[2], island[3]),
        ],
    );
    let regions = run(&job).unwrap();
    assert_eq!(regions.len(), 1);
    assert_eq!(regions[0].flags, Flags::default());
    let radius = 3.0;
    for (_, points) in &regions[0].paths {
        for &p in points {
            assert!(
                rect_dist(p, island) >= radius - 0.02,
                "{p:?} cuts into the island"
            );
            assert!(
                p.0 >= radius - 0.02
                    && p.0 <= 40.0 - radius + 0.02
                    && p.1 >= radius - 0.02
                    && p.1 <= 30.0 - radius + 0.02
            );
        }
    }
    // cleared all around: every point of the ring that the tool reaches
    let segments = tool_down_segments(&regions);
    let (cx, cy) = regions[0].helix_center;
    let inner = [radius, radius, 40.0 - radius, 30.0 - radius];
    let worst = farthest_sample(&segments, inner, radius - 0.05, |p| {
        rect_dist(p, island) < 2.0 * radius
            || ((p.0 - cx).powi(2) + (p.1 - cy).powi(2)).sqrt() <= 2.0 + radius
    });
    assert!(
        worst <= radius + 0.02,
        "a point {worst} mm from the nearest move"
    );
    // the wall of the island got its finishing pass: some move runs a radius from each side
    for probe in [
        (20.0, 10.0 - radius),
        (20.0, 20.0 + radius),
        (15.0 - radius, 15.0),
        (25.0 + radius, 15.0),
    ] {
        let d = segments
            .iter()
            .map(|s| seg_dist(probe, s.0, s.1))
            .fold(f64::MAX, f64::min);
        assert!(d < 0.05, "no pass along the island at {probe:?}: {d}");
    }
}

#[test]
fn open_slot_is_entered_from_outside() {
    // a slot through the whole block: the area reaches past the stock on both sides
    let stock = [0.0, 0.0, 40.0, 20.0];
    let job = job(
        vec![rect(stock[0], stock[1], stock[2], stock[3])],
        vec![rect(-10.0, 5.0, 50.0, 15.0)],
    );
    let regions = run(&job).unwrap();
    assert_eq!(regions.len(), 1);
    let region = &regions[0];
    assert_eq!(region.flags, Flags::default());
    let radius = 3.0;
    // entered from the open: at the start the tool does not touch the stock
    assert!(
        rect_dist(region.start, stock) >= radius - 0.05,
        "start {:?}",
        region.start
    );
    // inside the block the centre keeps to the slot
    for (_, points) in &region.paths {
        for p in points {
            if p.0 > 0.0 && p.0 < 40.0 {
                assert!(
                    p.1 >= 5.0 + radius - 0.02 && p.1 <= 15.0 - radius + 0.02,
                    "{p:?}"
                );
            }
        }
    }
    // the slot is cleared over the whole block
    let segments = tool_down_segments(&regions);
    let worst = farthest_sample(
        &segments,
        [0.0, 5.0 + radius, 40.0, 15.0 - radius],
        radius - 0.05,
        |p| p.0 < 0.0 || p.0 > 40.0,
    );
    assert!(
        worst <= radius + 0.02,
        "a point {worst} mm from the nearest move"
    );
}

#[test]
fn same_job_same_bytes_with_any_number_of_threads() {
    // two pockets far apart: two regions, computed side by side
    let job = job(
        vec![rect(-20.0, -20.0, 120.0, 50.0)],
        vec![rect(0.0, 0.0, 30.0, 25.0), rect(60.0, 0.0, 95.0, 20.0)],
    );
    let bytes = |threads: usize| -> Vec<u8> {
        let pool = rayon::ThreadPoolBuilder::new()
            .num_threads(threads)
            .build()
            .unwrap();
        let regions = pool.install(|| run(&job)).unwrap();
        assert_eq!(regions.len(), 2);
        flatten(&regions)
            .iter()
            .flat_map(|v| v.to_le_bytes())
            .collect()
    };
    let one = bytes(1);
    assert_eq!(one, bytes(1), "two runs differ");
    assert_eq!(one, bytes(4), "one thread and four differ");
    // the regions come in the order of the tool bounds, whatever finishes first
    let regions = run(&job).unwrap();
    let xs: Vec<f64> = regions.iter().map(|r| r.helix_center.0).collect();
    let pool = rayon::ThreadPoolBuilder::new()
        .num_threads(3)
        .build()
        .unwrap();
    let again: Vec<f64> = pool
        .install(|| run(&job))
        .unwrap()
        .iter()
        .map(|r| r.helix_center.0)
        .collect();
    assert_eq!(xs, again);
}

#[test]
fn bad_jobs_are_refused() {
    let good = job(
        vec![rect(-20.0, -20.0, 60.0, 50.0)],
        vec![rect(0.0, 0.0, 40.0, 30.0)],
    );
    assert!(check(&good).is_ok());
    let mut bad = good.clone();
    bad.op_type = OperationType::ProfilingOutside;
    assert!(run(&bad).unwrap_err().contains("clearing inside"));
    for op in [
        OperationType::ClearingOutside,
        OperationType::ProfilingInside,
    ] {
        let mut bad = good.clone();
        bad.op_type = op;
        assert!(run(&bad).is_err());
    }
    let mut bad = good.clone();
    bad.tool_diameter = 0.0;
    assert!(run(&bad).is_err());
    let mut bad = good.clone();
    bad.tool_diameter = f64::NAN;
    assert!(run(&bad).is_err());
    let mut bad = good.clone();
    bad.step_over_factor = 1.5;
    assert!(run(&bad).is_err());
    let mut bad = good.clone();
    bad.step_over_factor = 1e-12; // would need a grid finer than the numbers can hold
    assert!(run(&bad).is_err());
    let mut bad = good.clone();
    bad.paths[0][2] = [f64::INFINITY, 3.0];
    assert!(run(&bad).is_err());
    let mut bad = good.clone();
    bad.paths[0][2] = [1.0e12, 3.0];
    assert!(run(&bad).is_err());
    let mut bad = good.clone();
    bad.keep_tool_down_dist_ratio = -1.0;
    assert!(run(&bad).is_err());
    // a tool whose radius squared would not fit the integers (2.4e9 units at 4800 per mm)
    let mut bad = good.clone();
    bad.tool_diameter = 1.0e6;
    bad.tolerance = 0.01;
    let error = check(&bad).unwrap_err();
    assert!(error.contains("tool radius"), "{error}");
    // more points than are taken
    let mut bad = good.clone();
    bad.cleared_paths = vec![vec![[1.0, 1.0]; MAX_POINTS + 1]];
    let error = check(&bad).unwrap_err();
    assert!(error.contains("points"), "{error}");
}

#[test]
fn nothing_to_do_gives_no_regions() {
    // no area at all, an area too narrow for the tool, an area outside the stock
    let stock = vec![rect(0.0, 0.0, 40.0, 30.0)];
    assert!(run(&job(stock.clone(), Vec::new())).unwrap().is_empty());
    assert!(run(&job(
        vec![rect(-20.0, -20.0, 60.0, 50.0)],
        vec![rect(0.0, 0.0, 40.0, 4.0)]
    ))
    .unwrap()
    .is_empty());
    assert!(
        run(&job(stock.clone(), vec![rect(100.0, 100.0, 140.0, 130.0)]))
            .unwrap()
            .iter()
            .all(|r| r.paths.is_empty())
    );
    // degenerate polygons do not hang or crash
    let _ = run(&job(
        stock.clone(),
        vec![vec![[1.0, 1.0]], vec![[2.0, 2.0], [30.0, 2.0]], Vec::new()],
    ));
    let _ = run(&job(Vec::new(), vec![rect(0.0, 0.0, 40.0, 30.0)]));
}

#[test]
fn bounded_work_ends_with_an_error_or_a_lift_not_a_hang() {
    let pocket = job(
        vec![rect(-20.0, -20.0, 60.0, 50.0)],
        vec![rect(0.0, 0.0, 40.0, 30.0)],
    );
    // too few tool steps allowed: an error that says so
    let error = run_bounded(&pocket, 100, u64::MAX).unwrap_err();
    assert!(error.contains("steps"), "{error}");
    // with enough, the same job runs
    assert!(run_bounded(&pocket, 1_000_000, u64::MAX).is_ok());

    // Two arms joined by a bar (an H): the links between the arms have to search their way
    // around. With no work allowed every link that needs a search lifts the tool instead;
    // the job still ends, clears the same, and gives the same bytes on every run.
    let h = vec![vec![
        [0.0, 0.0],
        [12.0, 0.0],
        [12.0, 20.0],
        [28.0, 20.0],
        [28.0, 0.0],
        [40.0, 0.0],
        [40.0, 50.0],
        [28.0, 50.0],
        [28.0, 30.0],
        [12.0, 30.0],
        [12.0, 50.0],
        [0.0, 50.0],
    ]];
    let job = job(vec![rect(-20.0, -20.0, 60.0, 70.0)], h);
    let lifts = |regions: &[RegionOutput]| {
        regions
            .iter()
            .flat_map(|r| &r.paths)
            .filter(|(kind, _)| *kind == MotionType::LinkNotClear)
            .count()
    };
    let free = run_bounded(&job, MAX_STEPS, u64::MAX).unwrap();
    let none = run_bounded(&job, MAX_STEPS, 0).unwrap();
    assert!(
        lifts(&none) >= lifts(&free),
        "{} lifts without search, {} with",
        lifts(&none),
        lifts(&free)
    );
    assert_eq!(
        flatten(&none),
        flatten(&run_bounded(&job, MAX_STEPS, 0).unwrap())
    );
    assert_eq!(
        flatten(&free),
        flatten(&run(&job).unwrap()),
        "the standard limit cuts a search short here"
    );
    let over: u64 = none.iter().map(|r| r.stats.links_over_limit).sum();
    let tried: u64 = none.iter().map(|r| r.stats.links_tried).sum();
    assert!(
        tried > 0 && over > 0,
        "{over} of {tried} link searches ended at the limit"
    );
    let total = |regions: &[RegionOutput]| regions.iter().map(|r| r.cleared_area).sum::<f64>();
    assert!(
        (total(&none) - total(&free)).abs() < 5.0,
        "{} vs {}",
        total(&none),
        total(&free)
    );
}
