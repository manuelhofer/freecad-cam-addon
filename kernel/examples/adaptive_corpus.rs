//! Compares `cam_kernel::adaptive` with recorded calls of FreeCAD's C++ `Adaptive2d`.
//!
//! ```text
//! cargo run --release --example adaptive_corpus -- [--dump DIR] [--runs N] CASE.json ...
//! ```
//!
//! A case file holds one call: `einstellungen` (durchmesser, genau, schritt, helix,
//! halten), `material` and `grenzen` (polygons in mm), `ergebnis` (what the C++ kernel
//! returned: per region start, mitte, stuecke = [{art, ecken}]) and `sekunden`.
//!
//! Per case one line: computing time, path lengths, and an independent check on a grid of
//! 0.05 mm that knows nothing of the algorithm – the tool (a disc) is moved along both
//! results cell by cell:
//!
//! * `deviation`: where both results have the same pieces, the largest difference of a
//!   coordinate between them (`other`: the pieces differ);
//! * `viol`: cells of material outside the allowed area that a disc 0.1 mm smaller than
//!   the tool touches (the tool centre left the inward offset of the boundary), in mm²;
//! * `left`: material inside the reachable area that is still standing afterwards, mm²;
//!   `only_cpp` / `only_rust`: material one result removes and the other leaves;
//! * `engage`: the largest newly removed area per mm of travel, taken over windows of
//!   1 mm (the nominal value is step-over × diameter).
//!
//! `--dump DIR` writes the Rust result of every case as JSON in the same form as
//! `ergebnis`. `--runs N` computes every case N times and checks that the results are
//! identical (the first run is the one that is timed and compared).

use cam_kernel::adaptive::{self, AdaptiveJob, MotionType, OperationType};
use serde_json::Value;
use std::time::Instant;

type Piece = (i64, Vec<(f64, f64)>);

fn polygons(v: &Value) -> Vec<Vec<[f64; 2]>> {
    v.as_array()
        .map(|paths| {
            paths
                .iter()
                .map(|path| {
                    path.as_array()
                        .map(|pts| {
                            pts.iter()
                                .map(|p| [p[0].as_f64().unwrap(), p[1].as_f64().unwrap()])
                                .collect()
                        })
                        .unwrap_or_default()
                })
                .collect()
        })
        .unwrap_or_default()
}

/// A grid of square cells; cell (i, j) has its centre at (x0 + i·h, y0 + j·h).
struct Grid {
    x0: f64,
    y0: f64,
    h: f64,
    nx: usize,
    ny: usize,
}

impl Grid {
    /// Cells whose centre lies inside the polygons (even-odd).
    fn fill(&self, polys: &[Vec<[f64; 2]>]) -> Vec<bool> {
        let mut mask = vec![false; self.nx * self.ny];
        let mut xs: Vec<f64> = Vec::new();
        for j in 0..self.ny {
            let y = self.y0 + j as f64 * self.h;
            xs.clear();
            for poly in polys {
                let n = poly.len();
                for k in 0..n {
                    let a = poly[k];
                    let b = poly[(k + 1) % n];
                    if (a[1] <= y) != (b[1] <= y) {
                        xs.push(a[0] + (y - a[1]) / (b[1] - a[1]) * (b[0] - a[0]));
                    }
                }
            }
            xs.sort_by(|a, b| a.total_cmp(b));
            for pair in xs.chunks(2).filter(|pair| pair.len() == 2) {
                let i0 = ((pair[0] - self.x0) / self.h).ceil().max(0.0) as usize;
                let i1 = ((pair[1] - self.x0) / self.h)
                    .floor()
                    .min(self.nx as f64 - 1.0);
                if i1 < 0.0 {
                    continue;
                }
                for i in i0..=i1 as usize {
                    mask[i * self.ny + j] = true;
                }
            }
        }
        mask
    }
}

struct Swept {
    /// Cells the disc has covered.
    covered: Vec<bool>,
    /// Largest new material per mm over windows of `WINDOW` mm.
    engage: f64,
}

const WINDOW: f64 = 1.0;

/// Moves a disc of `radius` along the pieces (lifted links excluded) in steps of the cell
/// size and marks what it covers; `material` cells that are covered for the first time
/// count as cut.
fn sweep(
    grid: &Grid,
    material: &[bool],
    regions: &[Vec<Piece>],
    helices: &[(f64, f64, f64)],
    radius: f64,
) -> Swept {
    let mut covered = vec![false; grid.nx * grid.ny];
    let h = grid.h;
    let cell_area = h * h;
    let mut engage: f64 = 0.0;
    // (travel, cut area) of the last steps
    let mut window: std::collections::VecDeque<(f64, f64)> = std::collections::VecDeque::new();
    let mut window_len = 0.0;
    let mut window_cut = 0.0;
    // `prev`: the position stamped just before. Its disc is covered completely, so only
    // the cells of the new disc outside the old one are looked at (a thin crescent).
    let stamp = |covered: &mut Vec<bool>, x: f64, y: f64, prev: Option<(f64, f64)>| -> f64 {
        let mut cut = 0.0;
        let i0 = (((x - radius - grid.x0) / h).ceil().max(0.0)) as usize;
        let i1 = (((x + radius - grid.x0) / h)
            .floor()
            .min(grid.nx as f64 - 1.0))
        .max(0.0) as usize;
        let rows = |cy: f64, w: f64| -> Option<(usize, usize)> {
            let j0 = ((cy - w - grid.y0) / h).ceil().max(0.0);
            let j1 = ((cy + w - grid.y0) / h).floor().min(grid.ny as f64 - 1.0);
            if j1 < j0 {
                None
            } else {
                Some((j0 as usize, j1 as usize))
            }
        };
        for i in i0..=i1 {
            let cx = grid.x0 + i as f64 * h;
            let w2 = radius * radius - (cx - x) * (cx - x);
            if w2 < 0.0 {
                continue;
            }
            let Some((j0, j1)) = rows(y, w2.sqrt()) else {
                continue;
            };
            let old = prev.and_then(|(px, py)| {
                let pw2 = radius * radius - (cx - px) * (cx - px);
                if pw2 < 0.0 {
                    None
                } else {
                    rows(py, pw2.sqrt())
                }
            });
            let row = &mut covered[i * grid.ny..(i + 1) * grid.ny];
            let mat = &material[i * grid.ny..(i + 1) * grid.ny];
            let mut mark = |from: usize, to: usize| {
                for j in from..=to {
                    if !row[j] {
                        row[j] = true;
                        if mat[j] {
                            cut += cell_area;
                        }
                    }
                }
            };
            match old {
                None => mark(j0, j1),
                Some((p0, p1)) => {
                    if j0 < p0 {
                        mark(j0, j1.min(p0 - 1));
                    }
                    if j1 > p1 {
                        mark(j0.max(p1 + 1), j1);
                    }
                }
            }
        }
        cut
    };
    // The plunge is not among the moves (the caller adds the helix): what it clears – a
    // disc around its centre – is gone before the first move.
    for &(cx, cy, helix_radius) in helices {
        let n = ((2.0 * std::f64::consts::PI * helix_radius / h).ceil() as usize).max(1);
        for k in 0..n {
            let a = k as f64 / n as f64 * 2.0 * std::f64::consts::PI;
            stamp(
                &mut covered,
                cx + helix_radius * a.cos(),
                cy + helix_radius * a.sin(),
                None,
            );
        }
        stamp(&mut covered, cx, cy, None);
    }
    for pieces in regions {
        for (kind, points) in pieces {
            if *kind == 2 || points.is_empty() {
                window.clear();
                window_len = 0.0;
                window_cut = 0.0;
                continue;
            }
            stamp(&mut covered, points[0].0, points[0].1, None);
            let mut prev = points[0];
            for k in 1..points.len() {
                let (ax, ay) = points[k - 1];
                let (bx, by) = points[k];
                let len = ((bx - ax).powi(2) + (by - ay).powi(2)).sqrt();
                let n = (len / h).ceil().max(1.0) as usize;
                for s in 1..=n {
                    let t = s as f64 / n as f64;
                    let here = (ax + (bx - ax) * t, ay + (by - ay) * t);
                    let cut = stamp(&mut covered, here.0, here.1, Some(prev));
                    prev = here;
                    let ds = len / n as f64;
                    window.push_back((ds, cut));
                    window_len += ds;
                    window_cut += cut;
                    while window_len - window.front().map_or(0.0, |f| f.0) >= WINDOW {
                        let (d, c) = window.pop_front().unwrap();
                        window_len -= d;
                        window_cut -= c;
                    }
                    if window_len >= WINDOW * 0.999 {
                        engage = engage.max(window_cut / window_len);
                    }
                }
            }
        }
    }
    Swept { covered, engage }
}

fn lengths(regions: &[Vec<Piece>]) -> [f64; 3] {
    let mut out = [0.0; 3];
    for pieces in regions {
        for (kind, points) in pieces {
            let mut len = 0.0;
            for k in 1..points.len() {
                len += ((points[k].0 - points[k - 1].0).powi(2)
                    + (points[k].1 - points[k - 1].1).powi(2))
                .sqrt();
            }
            out[(*kind).clamp(0, 2) as usize] += len;
        }
    }
    out
}

fn count(mask: impl Iterator<Item = bool>, cell_area: f64) -> f64 {
    mask.filter(|&b| b).count() as f64 * cell_area
}

fn main() {
    let mut files = Vec::new();
    let mut dump: Option<String> = None;
    let mut runs = 1;
    let mut args = std::env::args().skip(1);
    while let Some(arg) = args.next() {
        match arg.as_str() {
            "--dump" => dump = args.next(),
            "--runs" => runs = args.next().and_then(|n| n.parse().ok()).unwrap_or(1),
            _ => files.push(arg),
        }
    }
    println!(
        "case\tregions c++/rust\tpieces c++/rust\ts c++\ts rust\tcut mm c++\tcut mm rust\tlink-down mm c++/rust\tlink-lift mm c++/rust\tlifts c++/rust\tdeviation mm\tviol mm2 c++/rust\tleft mm2 c++/rust\tonly_cpp mm2\tonly_rust mm2\tengage c++\tengage rust\tnominal\tflags\tstats"
    );
    for file in &files {
        let text = std::fs::read_to_string(file).expect("cannot read case");
        let case: Value = serde_json::from_str(&text).expect("not JSON");
        let e = &case["einstellungen"];
        let diameter = e["durchmesser"].as_f64().unwrap();
        let step = e["schritt"].as_f64().unwrap();
        let job = AdaptiveJob {
            tool_diameter: diameter,
            helix_ramp_target_diameter: e["helix"].as_f64().unwrap(),
            helix_ramp_min_diameter: e["helix"].as_f64().unwrap(),
            step_over_factor: step,
            tolerance: e["genau"].as_f64().unwrap(),
            stock_to_leave: 0.0,
            force_inside_out: false,
            finishing_profile: true,
            keep_tool_down_dist_ratio: e["halten"].as_f64().unwrap_or(3.0),
            op_type: OperationType::ClearingInside,
            stock_paths: polygons(&case["material"]),
            paths: polygons(&case["grenzen"]),
            cleared_paths: Vec::new(),
        };
        let name = std::path::Path::new(file)
            .file_stem()
            .unwrap()
            .to_string_lossy()
            .to_string();
        let start = Instant::now();
        let result = match adaptive::run(&job) {
            Ok(result) => result,
            Err(message) => {
                println!("{name}\tERROR {message}");
                continue;
            }
        };
        let seconds = start.elapsed().as_secs_f64();
        let mut same = true;
        for _ in 1..runs {
            same &= adaptive::run(&job).as_ref() == Ok(&result);
        }

        let rust: Vec<Vec<Piece>> = result
            .iter()
            .map(|r| {
                r.paths
                    .iter()
                    .filter(|p| !p.1.is_empty())
                    .map(|p| (p.0 as i64, p.1.clone()))
                    .collect()
            })
            .collect();
        let cpp: Vec<Vec<Piece>> = case["ergebnis"]
            .as_array()
            .map(|regions| {
                regions
                    .iter()
                    .map(|r| {
                        r["stuecke"]
                            .as_array()
                            .unwrap()
                            .iter()
                            .map(|s| {
                                (
                                    s["art"].as_i64().unwrap(),
                                    s["ecken"]
                                        .as_array()
                                        .unwrap()
                                        .iter()
                                        .map(|p| (p[0].as_f64().unwrap(), p[1].as_f64().unwrap()))
                                        .collect(),
                                )
                            })
                            .collect()
                    })
                    .collect()
            })
            .unwrap_or_default();

        if let Some(dir) = &dump {
            let regions: Vec<Value> = result
                .iter()
                .map(|r| {
                    serde_json::json!({
                        "start": [r.start.0, r.start.1],
                        "mitte": [r.helix_center.0, r.helix_center.1],
                        "stuecke": r.paths.iter().map(|p| serde_json::json!({
                            "art": p.0 as i64,
                            "ecken": p.1.iter().map(|q| vec![q.0, q.1]).collect::<Vec<_>>(),
                        })).collect::<Vec<_>>(),
                    })
                })
                .collect();
            std::fs::create_dir_all(dir).expect("cannot create the dump folder");
            std::fs::write(
                format!("{dir}/{name}.json"),
                serde_json::to_string(
                    &serde_json::json!({"ergebnis": regions, "sekunden": seconds}),
                )
                .unwrap(),
            )
            .expect("cannot write dump");
        }

        // the grid: everything that is touched, plus the tool
        let radius = diameter / 2.0;
        let (mut lo, mut hi) = ([f64::MAX; 2], [f64::MIN; 2]);
        let mut see = |x: f64, y: f64| {
            lo = [lo[0].min(x), lo[1].min(y)];
            hi = [hi[0].max(x), hi[1].max(y)];
        };
        for p in job.stock_paths.iter().chain(job.paths.iter()).flatten() {
            see(p[0], p[1]);
        }
        for p in rust
            .iter()
            .chain(cpp.iter())
            .flatten()
            .flat_map(|piece| piece.1.iter())
        {
            see(p.0, p.1);
        }
        let mut h = 0.05;
        let margin = radius + 1.0;
        while ((hi[0] - lo[0] + 2.0 * margin) / h) * ((hi[1] - lo[1] + 2.0 * margin) / h) > 4.0e7 {
            h *= 2.0;
        }
        let grid = Grid {
            x0: lo[0] - margin,
            y0: lo[1] - margin,
            h,
            nx: ((hi[0] - lo[0] + 2.0 * margin) / h).ceil() as usize + 1,
            ny: ((hi[1] - lo[1] + 2.0 * margin) / h).ceil() as usize + 1,
        };
        let cell_area = h * h;
        let stock = grid.fill(&job.stock_paths);
        let allowed = grid.fill(&job.paths);
        let forbidden: Vec<bool> = stock.iter().zip(&allowed).map(|(&s, &a)| s && !a).collect();
        let material: Vec<bool> = stock.iter().zip(&allowed).map(|(&s, &a)| s && a).collect();

        let helix = |start: (f64, f64), centre: (f64, f64)| {
            (
                centre.0,
                centre.1,
                ((start.0 - centre.0).powi(2) + (start.1 - centre.1).powi(2)).sqrt(),
            )
        };
        let helices_rust: Vec<_> = result
            .iter()
            .filter(|r| !r.paths.is_empty())
            .map(|r| helix(r.start, r.helix_center))
            .collect();
        let pair = |v: &Value| (v[0].as_f64().unwrap(), v[1].as_f64().unwrap());
        let helices_cpp: Vec<_> = case["ergebnis"]
            .as_array()
            .map(|regions| {
                regions
                    .iter()
                    .filter(|r| r["stuecke"].as_array().is_some_and(|s| !s.is_empty()))
                    .map(|r| helix(pair(&r["start"]), pair(&r["mitte"])))
                    .collect()
            })
            .unwrap_or_default();
        let sweep_cpp = sweep(&grid, &stock, &cpp, &helices_cpp, radius);
        let sweep_rust = sweep(&grid, &stock, &rust, &helices_rust, radius);
        let small_cpp = sweep(&grid, &stock, &cpp, &helices_cpp, radius - 0.1);
        let small_rust = sweep(&grid, &stock, &rust, &helices_rust, radius - 0.1);
        // Where both results have the same pieces with the same numbers of points: how far
        // the points are apart at most (0: the same path).
        let same_shape = cpp.len() == rust.len()
            && cpp.iter().zip(&rust).all(|(a, b)| {
                a.len() == b.len()
                    && a.iter()
                        .zip(b)
                        .all(|(p, q)| p.0 == q.0 && p.1.len() == q.1.len())
            });
        let deviation = if same_shape {
            let mut worst: f64 = 0.0;
            for (p, q) in cpp.iter().flatten().zip(rust.iter().flatten()) {
                for (a, b) in p.1.iter().zip(&q.1) {
                    worst = worst.max((a.0 - b.0).abs()).max((a.1 - b.1).abs());
                }
            }
            format!("{worst:.2e}")
        } else {
            "other".to_string()
        };
        let viol = |s: &Swept| {
            count(
                s.covered.iter().zip(&forbidden).map(|(&c, &f)| c && f),
                cell_area,
            )
        };
        // reachable: what either result removed (the far corners no tool reaches are left out)
        let left = |s: &Swept, other: &Swept| {
            count(
                (0..material.len()).map(|k| material[k] && !s.covered[k] && other.covered[k]),
                cell_area,
            )
        };
        let only_cpp = left(&sweep_rust, &sweep_cpp);
        let only_rust = left(&sweep_cpp, &sweep_rust);
        let standing = |s: &Swept| {
            count(
                (0..material.len()).map(|k| material[k] && !s.covered[k]),
                cell_area,
            )
        };

        let lc = lengths(&cpp);
        let lr = lengths(&rust);
        let lifts = |regions: &[Vec<Piece>]| regions.iter().flatten().filter(|p| p.0 == 2).count();
        let pieces = |regions: &[Vec<Piece>]| regions.iter().map(|r| r.len()).sum::<usize>();
        let mut flags = String::new();
        for (i, r) in result.iter().enumerate() {
            let f = r.flags;
            for (set, text) in [
                (f.start_point_not_found, "no-start"),
                (f.lead_path_failed, "lead-failed"),
                (f.too_many_failed_engagements, "engage-failed"),
                (f.uncleared_area_remains, "uncleared"),
                (f.failed_to_set_up_finishing_pass, "finish-setup"),
                (f.finishing_lead_in_failed, "finish-lead"),
            ] {
                if set {
                    flags.push_str(&format!("{i}:{text} "));
                }
            }
            let _ = r.return_motion == MotionType::Cutting;
        }
        if !same {
            flags.push_str("NOT-DETERMINISTIC ");
        }
        let mut stats = adaptive::Stats::default();
        for r in &result {
            let s = r.stats;
            stats.passes += s.passes;
            stats.steps_taken += s.steps_taken;
            stats.iterations += s.iterations;
            stats.cut_area_calls += s.cut_area_calls;
            stats.expand_calls += s.expand_calls;
            stats.clear_path_calls += s.clear_path_calls;
            stats.engage_tries += s.engage_tries;
            stats.links_tried += s.links_tried;
            stats.links_over_limit += s.links_over_limit;
            stats.clear_path_exact += s.clear_path_exact;
            stats.link_work_max = stats.link_work_max.max(s.link_work_max);
            stats.link_work_total += s.link_work_total;
            for (sum, part) in stats.nanos.iter_mut().zip(s.nanos) {
                *sum += part;
            }
        }
        println!(
            "{name}\t{}/{}\t{}/{}\t{:.2}\t{:.2}\t{:.0}\t{:.0}\t{:.0}/{:.0}\t{:.0}/{:.0}\t{}/{}\t{}\t{:.2}/{:.2}\t{:.1}/{:.1}\t{:.2}\t{:.2}\t{:.3}\t{:.3}\t{:.3}\t{}\tpasses {} steps {} iter {} area {} expand {} clear {} (exact {}) engage {} links {} over {} link-work {} of {}{}",
            cpp.len(),
            rust.len(),
            pieces(&cpp),
            pieces(&rust),
            case["sekunden"].as_f64().unwrap_or(f64::NAN),
            seconds,
            lc[0],
            lr[0],
            lc[1],
            lr[1],
            lc[2],
            lr[2],
            lifts(&cpp),
            lifts(&rust),
            deviation,
            viol(&small_cpp),
            viol(&small_rust),
            standing(&sweep_cpp),
            standing(&sweep_rust),
            only_cpp,
            only_rust,
            sweep_cpp.engage,
            sweep_rust.engage,
            step * diameter,
            flags.trim(),
            stats.passes,
            stats.steps_taken,
            stats.iterations,
            stats.cut_area_calls,
            stats.expand_calls,
            stats.clear_path_calls,
            stats.clear_path_exact,
            stats.engage_tries,
            stats.links_tried,
            stats.links_over_limit,
            stats.link_work_max,
            stats.link_work_total,
            if stats.nanos.iter().any(|&n| n > 0) {
                adaptive::TIMED
                    .iter()
                    .zip(stats.nanos)
                    .map(|(name, n)| format!(" {name} {:.3}", n as f64 * 1e-9))
                    .collect::<String>()
            } else {
                String::new()
            },
        );
    }
}
