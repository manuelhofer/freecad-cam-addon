//! Stretches of a ball-cutter path that are not needed, because other stretches – earlier or
//! later ones – bring the same spots to the same final size anyway.
//!
//! Where it comes from: the rings of equidistant 3D finishing are contour lines of a distance
//! field on a grid. At a nearly vertical wall many of them run through the same grid cell,
//! hundredths of a millimetre side by side, and each climbs the whole wall and comes down
//! again. Leaving out only what *earlier* passes have finished does not help: every ring lies a
//! trace deeper than the one before and still takes a thousandth. The question that works is
//! whether *any other* stretch brings the spot to its final size.
//!
//! 1. Put samples on the triangles (`spacing` apart, with their normals), and one on every
//!    grid cell beside the part, where the ball rolls over an outer edge.
//! 2. For every sample look at the stations of the path (every `STATION` mm) that can reach it:
//!    the smallest distance along the normal between sample and ball is what the whole path
//!    leaves there. Remember every station that leaves at most `tolerance` more – those are the
//!    ones that finish the sample.
//! 3. A stretch may go if every sample keeps at least one station that finishes it. Two
//!    pointers find, for every start, the longest such stretch.
//! 4. Inside each stretch choose the two corners whose direct link – up, across just above the
//!    tool envelope, down – saves the most time; at least `min_gain` seconds, at most `max_link`
//!    across. The largest gain goes first; what it takes away is missing for the others.
//! 5. Look again with **other** samples than those that chose: a stretch that leaves more than
//!    `allowance` at one of them comes back. (With the same samples the check would only
//!    confirm the choice.)
//!
//! Only the lower half of the ball counts as finishing, not the shank: a sample above the
//! ball's centre is never called finished by it. That keeps more of the path, never less.
//!
//! Parallel: samples only read the stations and write their own list; candidates only read the
//! path. The choice itself is a plain loop, so the answer does not depend on the thread count.
//!
//! Memory: a request that would need too much of it is refused as a whole (`MAX_ITEMS`,
//! `MAX_PAIRS`, `MAX_FINISHERS`), and the caller keeps its path. Never go on with fewer samples
//! instead: a sample protects the path, one that is missing lets a needed stretch go.

use crate::raster::{self, MeshHeightsJob};
use rayon::prelude::*;
use std::sync::atomic::{AtomicUsize, Ordering};

/// Distance of the stations along the path when choosing, and half of it when checking (mm).
pub const STATION: f64 = 0.1;
/// A stretch begins and ends at corners of the path; long moves get a corner this often (mm).
const CORNER: f64 = 1.0;
/// What is left on a sample above this (mm) is not this path's business.
const REACH: f64 = 0.3;
/// So deep (mm) a ball may sit in a sample and still count as touching it.
const DEEP: f64 = 0.05;
/// Beside the part the height may differ by this (mm): stock there belongs to no surface.
const BESIDE: f64 = 0.02;
/// A surface whose normal points up less than this counts as a wall.
const STEEP: f64 = 0.05;
/// Columns of the station index (mm).
const COLUMN: f64 = 0.5;
/// At most so many corners of a stretch are tried as start and end of a link.
const TRIED: usize = 28;
/// Links higher than this go up as a rapid; from twice as high they come down as one until this
/// far above (mm) – as `schlichten3d_bahn._verbinden` drives them.
const RAPID_FROM: f64 = 2.0;
/// Rounds of choosing.
const ROUNDS: usize = 4;
/// Requests with more stations, samples or index columns than this are refused (memory).
pub const MAX_ITEMS: usize = 20_000_000;
/// The same for all pairs of a sample and a station that finishes it …
const MAX_PAIRS: usize = 100_000_000;
/// … and for the stations in question for a single sample (every thread holds one such list).
const MAX_FINISHERS: usize = 1_000_000;
const TOO_LARGE: &str = "path or part too large for this spacing";

pub const RAPID: u8 = 0;
pub const FEED: u8 = 1;
pub const PLUNGE: u8 = 2;

pub struct SparePassesJob {
    /// The tip, point after point.
    pub points: Vec<[f64; 3]>,
    /// How the tool gets to the point: `RAPID`, `FEED`, `PLUNGE`.
    pub kinds: Vec<u8>,
    pub vertices: Vec<[f64; 3]>,
    pub triangles: Vec<[u32; 3]>,
    pub nx: usize,
    pub ny: usize,
    pub x0: f64,
    pub y0: f64,
    pub sx: f64,
    pub sy: f64,
    /// Envelope of the tool tip on a grid, `hull[i * ny + j]`; very low where nothing is hit.
    pub hull: Vec<f64>,
    pub radius: f64,
    /// Speeds in mm/s, acceleration in mm/s².
    pub feed: f64,
    pub plunge: f64,
    pub rapid: f64,
    pub accel: f64,
    pub min_gain: f64,
    pub max_link: f64,
    /// A link crosses this far above the envelope.
    pub lift: f64,
    pub tolerance: f64,
    pub allowance: f64,
    pub spacing: f64,
}

/// A stretch to leave out: from a place on one move to a place on another (index of the point the
/// move goes to, share of the move 0 … 1), and the seconds it saves.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Spare {
    pub from: (usize, f64),
    pub to: (usize, f64),
    /// Tip height at which the link crosses.
    pub height: f64,
    pub seconds: f64,
}

struct Sample {
    p: [f64; 3],
    n: [f64; 3],
    beside: bool,
}

/// Small, fast, repeatable random numbers (splitmix64).
struct Random(u64);
impl Random {
    fn next(&mut self) -> f64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        ((z ^ (z >> 31)) >> 11) as f64 / (1u64 << 53) as f64
    }
}

fn sub(a: [f64; 3], b: [f64; 3]) -> [f64; 3] {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}
fn dot(a: [f64; 3], b: [f64; 3]) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}
fn length(a: [f64; 3]) -> f64 {
    dot(a, a).sqrt()
}
fn between(a: [f64; 3], b: [f64; 3], t: f64) -> [f64; 3] {
    [
        a[0] + t * (b[0] - a[0]),
        a[1] + t * (b[1] - a[1]),
        a[2] + t * (b[2] - a[2]),
    ]
}

/// The corners of the path (points, and places on long moves) and the stations between them.
struct Walk {
    /// Corner: the tip.
    at: Vec<[f64; 3]>,
    /// Corner: how the tool gets there.
    kind: Vec<u8>,
    /// Corner: (index of the point its move goes to, share of that move).
    place: Vec<(usize, f64)>,
    /// Ball centres of the stations.
    centre: Vec<[f64; 3]>,
    /// Corner k is reached after `upto[k]` stations.
    upto: Vec<usize>,
}

fn walk(job: &SparePassesJob, station: f64) -> Walk {
    let mut w = Walk {
        at: vec![job.points[0]],
        kind: vec![RAPID],
        place: vec![(0, 1.0)],
        centre: Vec::new(),
        upto: vec![0],
    };
    for i in 1..job.points.len() {
        let (a, b) = (job.points[i - 1], job.points[i]);
        let kind = job.kinds[i];
        let long = length(sub(b, a));
        let corners = if kind == RAPID {
            1
        } else {
            ((long / CORNER - 1e-9).ceil() as usize).max(1)
        };
        for c in 0..corners {
            if kind != RAPID {
                let n = ((long / corners as f64 / station - 1e-9).ceil() as usize).max(1);
                for q in 1..=n {
                    let t = (c as f64 + q as f64 / n as f64) / corners as f64;
                    let tip = between(a, b, t);
                    w.centre.push([tip[0], tip[1], tip[2] + job.radius]);
                }
            }
            let t = (c + 1) as f64 / corners as f64;
            w.at.push(if c + 1 == corners {
                b
            } else {
                between(a, b, t)
            });
            w.kind.push(kind);
            w.place.push((i, t));
            w.upto.push(w.centre.len());
        }
    }
    w
}

/// Cells of a grid that is so many steps long and wide; an error for more than `MAX_ITEMS`.
/// Compared as floating-point numbers: a path that goes far away overflows nothing.
fn grid(steps: [f64; 2]) -> Result<[usize; 2], String> {
    let cells = steps.map(|s| s.max(0.0).floor() + 1.0);
    // Written so that infinite and undefined numbers are refused, too.
    if steps.iter().all(|s| s.is_finite()) && cells[0] * cells[1] <= MAX_ITEMS as f64 {
        Ok(cells.map(|c| c as usize))
    } else {
        Err(TOO_LARGE.into())
    }
}

/// Stations by columns in the plane, within a column by height.
struct Index {
    x0: f64,
    y0: f64,
    nx: usize,
    ny: usize,
    from: Vec<u32>,
    /// (height of the centre, station)
    items: Vec<(f64, u32)>,
}

impl Index {
    /// An error if the path spreads over more than `MAX_ITEMS` columns.
    fn new(centre: &[[f64; 3]]) -> Result<Self, String> {
        let (mut lo, mut hi) = ([f64::INFINITY; 2], [f64::NEG_INFINITY; 2]);
        for c in centre {
            for k in 0..2 {
                lo[k] = lo[k].min(c[k]);
                hi[k] = hi[k].max(c[k]);
            }
        }
        let [nx, ny] = grid([(hi[0] - lo[0]) / COLUMN, (hi[1] - lo[1]) / COLUMN])?;
        let column = |c: &[f64; 3]| {
            let i = (((c[0] - lo[0]) / COLUMN) as usize).min(nx - 1);
            let j = (((c[1] - lo[1]) / COLUMN) as usize).min(ny - 1);
            i * ny + j
        };
        let mut from = vec![0u32; nx * ny + 1];
        for c in centre {
            from[column(c) + 1] += 1;
        }
        for k in 0..nx * ny {
            from[k + 1] += from[k];
        }
        let mut next = from.clone();
        let mut items = vec![(0.0, 0u32); centre.len()];
        for (s, c) in centre.iter().enumerate() {
            let k = column(c);
            items[next[k] as usize] = (c[2], s as u32);
            next[k] += 1;
        }
        for k in 0..nx * ny {
            items[from[k] as usize..from[k + 1] as usize].sort_by(|a, b| a.0.total_cmp(&b.0));
        }
        Ok(Index {
            x0: lo[0],
            y0: lo[1],
            nx,
            ny,
            from,
            items,
        })
    }

    /// Calls `f(station)` for every station that could leave less than `REACH` on the sample.
    fn near(&self, s: &Sample, radius: f64, mut f: impl FnMut(u32)) {
        let far = radius + if s.beside { 0.0 } else { REACH };
        let close = (radius - DEEP).max(0.0);
        let clamp = |v: f64, n: usize| (v.max(0.0) as usize).min(n - 1);
        if s.p[0] + far < self.x0 || s.p[1] + far < self.y0 {
            return;
        }
        let i0 = clamp((s.p[0] - far - self.x0) / COLUMN, self.nx);
        let i1 = clamp((s.p[0] + far - self.x0) / COLUMN, self.nx);
        let j0 = clamp((s.p[1] - far - self.y0) / COLUMN, self.ny);
        let j1 = clamp((s.p[1] + far - self.y0) / COLUMN, self.ny);
        for i in i0..=i1 {
            let a = self.x0 + i as f64 * COLUMN - s.p[0];
            let (dx0, dx1) = (
                a.max(-(a + COLUMN)).max(0.0),
                a.abs().max((a + COLUMN).abs()),
            );
            for j in j0..=j1 {
                let b = self.y0 + j as f64 * COLUMN - s.p[1];
                let (dy0, dy1) = (
                    b.max(-(b + COLUMN)).max(0.0),
                    b.abs().max((b + COLUMN).abs()),
                );
                let nearest = dx0 * dx0 + dy0 * dy0;
                if nearest > far * far {
                    continue;
                }
                let k = i * self.ny + j;
                let column = &self.items[self.from[k] as usize..self.from[k + 1] as usize];
                if s.beside {
                    column.iter().for_each(|&(_, st)| f(st));
                    continue;
                }
                let up = s.p[2] + (far * far - nearest).sqrt();
                let low = s.p[2] + (close * close - dx1 * dx1 - dy1 * dy1).max(0.0).sqrt() - 1e-9;
                let start = column.partition_point(|c| c.0 < low);
                for &(z, st) in &column[start..] {
                    if z > up {
                        break;
                    }
                    f(st);
                }
            }
        }
    }
}

/// What the ball with this centre leaves on the sample, along its normal; infinite where it
/// does not pass over it.
fn left(s: &Sample, c: [f64; 3], radius: f64) -> f64 {
    let v = sub(c, s.p);
    if s.beside {
        let q = v[0] * v[0] + v[1] * v[1];
        return if q < radius * radius {
            c[2] - (radius * radius - q).sqrt()
        } else {
            f64::INFINITY
        };
    }
    let b = dot(v, s.n);
    let q = dot(v, v) - b * b;
    if q < radius * radius && b > 0.0 {
        b - (radius * radius - q).sqrt()
    } else {
        f64::INFINITY
    }
}

/// All samples or an error – never only some of them.
fn samples(
    job: &SparePassesJob,
    seed: u64,
    lo: [f64; 2],
    hi: [f64; 2],
) -> Result<Vec<Sample>, String> {
    // Beside the part: one sample per cell, shifted by the seed.
    let first = lo.map(|v| v + random_share(seed) * job.spacing);
    let cells = grid([0, 1].map(|k| (hi[k] - first[k]) / job.spacing))?;
    let mut random = Random(seed);
    let mut out = Vec::new();
    for t in &job.triangles {
        let [a, b, c] = [0, 1, 2].map(|k| job.vertices[t[k] as usize]);
        // Only what lies under the path.
        if (0..2).any(|k| a[k].max(b[k]).max(c[k]) < lo[k] || a[k].min(b[k]).min(c[k]) > hi[k]) {
            continue;
        }
        let (u, v) = (sub(b, a), sub(c, a));
        let n = [
            u[1] * v[2] - u[2] * v[1],
            u[2] * v[0] - u[0] * v[2],
            u[0] * v[1] - u[1] * v[0],
        ];
        let twice = length(n);
        if twice < 1e-9 {
            continue;
        }
        // Which side is outside is not taken from the mesh (a scan may be inside out): the tool
        // comes from above, and a wall is looked at from both sides. A sample seen from the
        // wrong side is never reached and binds nothing.
        let n = n.map(|x| x / twice * if n[2] < 0.0 { -1.0 } else { 1.0 });
        let count = (twice / 2.0 / (job.spacing * job.spacing) + random.next()).floor();
        let sides = if n[2] < STEEP { 2.0 } else { 1.0 };
        if !(out.len() as f64 + sides * count <= MAX_ITEMS as f64) {
            return Err(TOO_LARGE.into());
        }
        for _ in 0..count as usize {
            let (mut p, mut q) = (random.next(), random.next());
            if p + q > 1.0 {
                (p, q) = (1.0 - p, 1.0 - q);
            }
            let at = [0, 1, 2].map(|k| a[k] + p * u[k] + q * v[k]);
            out.push(Sample {
                p: at,
                n,
                beside: false,
            });
            if n[2] < STEEP {
                out.push(Sample {
                    p: at,
                    n: n.map(|x| -x),
                    beside: false,
                });
            }
        }
    }
    let [x, y] = [0, 1].map(|k| {
        (0..cells[k])
            .map(|i| first[k] + i as f64 * job.spacing)
            .collect::<Vec<f64>>()
    });
    let heights = raster::run(&MeshHeightsJob {
        threads: 0,
        points: job.vertices.clone(),
        triangles: job.triangles.clone(),
        x: x.clone(),
        y: y.clone(),
        inside_only: false,
    });
    if out.len() + heights.iter().filter(|h| !h.is_finite()).count() > MAX_ITEMS {
        return Err(TOO_LARGE.into());
    }
    for (i, &px) in x.iter().enumerate() {
        for (j, &py) in y.iter().enumerate() {
            if !heights[i * y.len() + j].is_finite() {
                out.push(Sample {
                    p: [px, py, 0.0],
                    n: [0.0, 0.0, 1.0],
                    beside: true,
                });
            }
        }
    }
    Ok(out)
}

fn random_share(seed: u64) -> f64 {
    Random(seed ^ 0x55).next()
}

/// Standing start to standing stop.
fn rapid_time(way: f64, v: f64, a: f64) -> f64 {
    if way >= v * v / a {
        way / v + v / a
    } else {
        2.0 * (way / a).sqrt()
    }
}

struct Times<'a> {
    job: &'a SparePassesJob,
}

impl Times<'_> {
    fn move_to(&self, a: [f64; 3], b: [f64; 3], kind: u8) -> f64 {
        let d = sub(b, a);
        let way = length(d);
        match kind {
            RAPID => rapid_time(
                d.iter().fold(0.0, |m: f64, v| m.max(v.abs())),
                self.job.rapid,
                self.job.accel,
            ),
            FEED => way / self.job.feed,
            // The free part of a plunge is driven as a rapid later on.
            _ => {
                let slow = way.min(RAPID_FROM);
                slow / self.job.plunge + rapid_time(way - slow, self.job.rapid, self.job.accel)
            }
        }
    }

    /// Highest envelope under the straight way from `a` to `b` (nodes around it).
    fn highest(&self, a: [f64; 3], b: [f64; 3]) -> f64 {
        let job = self.job;
        let way = (b[0] - a[0]).hypot(b[1] - a[1]);
        let n = (way / (0.5 * job.sx.min(job.sy))).ceil() as usize + 1;
        let mut top = f64::NEG_INFINITY;
        for k in 0..=n {
            let t = k as f64 / n as f64;
            let fx = ((a[0] + t * (b[0] - a[0]) - job.x0) / job.sx).clamp(0.0, (job.nx - 1) as f64);
            let fy = ((a[1] + t * (b[1] - a[1]) - job.y0) / job.sy).clamp(0.0, (job.ny - 1) as f64);
            let (i, j) = (fx as usize, fy as usize);
            for (p, q) in [(i, j), (i + 1, j), (i, j + 1), (i + 1, j + 1)] {
                if p < job.nx && q < job.ny {
                    top = top.max(job.hull[p * job.ny + q]);
                }
            }
        }
        top
    }

    /// Up, across above the envelope, down again; infinite where it is too far.
    fn link(&self, a: [f64; 3], b: [f64; 3]) -> f64 {
        let job = self.job;
        let way = (b[0] - a[0]).hypot(b[1] - a[1]);
        if way > job.max_link {
            return f64::INFINITY;
        }
        let height = self.height(a, b);
        let (up, down) = (height - a[2], height - b[2]);
        let rapid = |h: f64| rapid_time(h, job.rapid, job.accel);
        let up = if up > RAPID_FROM {
            rapid(up)
        } else {
            up / job.feed
        };
        let down = if down > 2.0 * RAPID_FROM {
            rapid(down - RAPID_FROM) + RAPID_FROM / job.feed
        } else {
            down / job.feed
        };
        up + way / job.feed + down
    }

    fn height(&self, a: [f64; 3], b: [f64; 3]) -> f64 {
        self.highest(a, b).max(a[2]).max(b[2]) + self.job.lift
    }
}

pub fn run(job: &SparePassesJob) -> Result<Vec<Spare>, String> {
    if job.points.len() < 3 || job.triangles.is_empty() {
        return Ok(Vec::new());
    }
    let feed_way: f64 = (1..job.points.len())
        .filter(|&i| job.kinds[i] != RAPID)
        .map(|i| length(sub(job.points[i], job.points[i - 1])))
        .sum();
    let area: f64 = job
        .triangles
        .iter()
        .map(|t| {
            let [a, b, c] = [0, 1, 2].map(|k| job.vertices[t[k] as usize]);
            let (u, v) = (sub(b, a), sub(c, a));
            (dot(u, u) * dot(v, v) - dot(u, v).powi(2)).max(0.0).sqrt() / 2.0
        })
        .sum();
    if feed_way / STATION * 2.0 + 2.0 * job.points.len() as f64 > MAX_ITEMS as f64
        || area / (job.spacing * job.spacing) > MAX_ITEMS as f64
    {
        return Err(TOO_LARGE.into());
    }

    let w = walk(job, STATION);
    if w.centre.is_empty() {
        return Ok(Vec::new());
    }
    let index = Index::new(&w.centre)?;
    let (mut lo, mut hi) = ([f64::INFINITY; 2], [f64::NEG_INFINITY; 2]);
    for c in &w.centre {
        for k in 0..2 {
            lo[k] = lo[k].min(c[k] - job.radius);
            hi[k] = hi[k].max(c[k] + job.radius);
        }
    }

    // Which stations finish each sample – and, turned round, which samples each station finishes.
    let found = finishers(&samples(job, 1, lo, hi)?, &index, &w, job, MAX_PAIRS)?;
    drop(index);
    let stations = w.centre.len();
    let mut from = vec![0usize; stations + 1];
    for &st in found.iter().flat_map(|part| &part.stations) {
        from[st as usize + 1] += 1;
    }
    for k in 0..stations {
        from[k + 1] += from[k];
    }
    let mut next = from.clone();
    let mut finished = vec![0u32; from[stations]];
    let mut count: Vec<u32> = found
        .iter()
        .flat_map(|part| &part.counts)
        .copied()
        .collect();
    let mut stations_of = found.iter().flat_map(|part| &part.stations);
    for (s, &n) in count.iter().enumerate() {
        for &st in stations_of.by_ref().take(n as usize) {
            finished[next[st as usize]] = s as u32;
            next[st as usize] += 1;
        }
    }
    drop((found, next));

    let times = Times { job };
    let corners = w.at.len();
    let mut clock = vec![0.0; corners];
    for k in 1..corners {
        clock[k] = clock[k - 1] + times.move_to(w.at[k - 1], w.at[k], w.kind[k]);
    }
    let mut taken = vec![false; corners];
    // piece of each station (index into `chosen`), for the check at the end
    let mut chosen: Vec<(usize, usize, f64)> = Vec::new();

    for _ in 0..ROUNDS {
        let ends = longest(&w, &from, &finished, &mut count, &taken);
        let mut stretches = Vec::new();
        let mut last = 0;
        for (a, &b) in ends.iter().enumerate() {
            if b > last && b >= a + 2 && clock[b] - clock[a] >= job.min_gain {
                stretches.push((a, b));
            }
            last = last.max(b);
        }
        let mut best: Vec<(f64, usize, usize)> = stretches
            .par_iter()
            .filter_map(|&(a, b)| best_link(&times, &w, &clock, a, b))
            .collect();
        best.sort_by(|p, q| q.0.total_cmp(&p.0).then(p.1.cmp(&q.1)));
        let mut new = 0;
        for (gain, a, b) in best {
            // The corners at both ends stay and may be shared with a neighbour's link.
            if taken[a + 1..b].iter().any(|&t| t) || taken[a] || taken[b] {
                continue;
            }
            if !take(w.upto[a], w.upto[b], &from, &finished, &mut count) {
                continue;
            }
            taken[a..=b].iter_mut().for_each(|t| *t = true);
            chosen.push((a, b, gain));
            new += 1;
        }
        if new == 0 {
            break;
        }
    }

    chosen.sort_by_key(|c| c.0);
    drop((from, finished, count));
    let kept = checked(job, &w, &chosen, lo, hi)?;
    Ok(chosen
        .iter()
        .zip(kept)
        .filter(|(_, ok)| *ok)
        .map(|(&(a, b, seconds), _)| Spare {
            from: w.place[a],
            to: w.place[b],
            height: times.height(w.at[a], w.at[b]),
            seconds,
        })
        .collect())
}

/// Which stations finish the samples of one part of the list: how many for each sample, and all of
/// them one after the other.
struct Finishers {
    counts: Vec<u32>,
    stations: Vec<u32>,
}

/// The finishers of all samples, in their order; an error for more than `max_pairs` in all.
fn finishers(
    samples: &[Sample],
    index: &Index,
    w: &Walk,
    job: &SparePassesJob,
    max_pairs: usize,
) -> Result<Vec<Finishers>, String> {
    let pairs = AtomicUsize::new(0);
    samples
        .par_chunks(1024)
        .map(|part| {
            let mut out = Finishers {
                counts: Vec::with_capacity(part.len()),
                stations: Vec::new(),
            };
            let mut found: Vec<(f64, u32)> = Vec::new();
            for s in part {
                let more = if s.beside { BESIDE } else { job.tolerance };
                let mut least = if s.beside { f64::INFINITY } else { REACH };
                let mut too_many = false;
                found.clear();
                index.near(s, job.radius, |st| {
                    let g = left(s, w.centre[st as usize], job.radius);
                    if g <= least + more && g.is_finite() {
                        if g < least {
                            least = g;
                        }
                        if found.len() == found.capacity() {
                            found.retain(|f| f.0 <= least + more);
                        }
                        if found.len() < MAX_FINISHERS {
                            found.push((g, st));
                        } else {
                            too_many = true;
                        }
                    }
                });
                found.retain(|f| f.0 <= least + more);
                // The sum does not depend on the order in which the threads get here.
                let sum = pairs.fetch_add(found.len(), Ordering::Relaxed) + found.len();
                if too_many || sum > max_pairs {
                    return Err("too many stations finish the same samples".into());
                }
                out.counts.push(found.len() as u32);
                out.stations.extend(found.iter().map(|f| f.1));
            }
            Ok(out)
        })
        .collect()
}

/// For every corner the last corner up to which the path could go without a sample losing its
/// last finisher (two pointers; `count` is the same afterwards). Never across a taken corner.
fn longest(
    w: &Walk,
    from: &[usize],
    finished: &[u32],
    count: &mut [u32],
    taken: &[bool],
) -> Vec<usize> {
    let corners = w.at.len();
    let mut ends = vec![0; corners];
    let mut end = 0; // everything between the corners start and end is taken out at the moment
    for start in 0..corners {
        if end < start {
            end = start;
        }
        if taken[start] {
            // Put back whatever is out: nothing may span a taken corner.
            put(w.upto[start], w.upto[end], from, finished, count);
            end = start;
            ends[start] = start;
            continue;
        }
        while end + 1 < corners
            && !taken[end + 1]
            && take(w.upto[end], w.upto[end + 1], from, finished, count)
        {
            end += 1;
        }
        ends[start] = end;
        if end > start {
            put(w.upto[start], w.upto[start + 1], from, finished, count);
        }
    }
    ends
}

/// Takes the stations a..b out if every sample keeps a finisher; otherwise changes nothing.
fn take(a: usize, b: usize, from: &[usize], finished: &[u32], count: &mut [u32]) -> bool {
    let list = &finished[from[a]..from[b]];
    for (k, &s) in list.iter().enumerate() {
        count[s as usize] -= 1;
        if count[s as usize] == 0 {
            for &s in &list[..=k] {
                count[s as usize] += 1;
            }
            return false;
        }
    }
    true
}

fn put(a: usize, b: usize, from: &[usize], finished: &[u32], count: &mut [u32]) {
    for &s in &finished[from[a]..from[b]] {
        count[s as usize] += 1;
    }
}

/// The two corners between a and b whose link saves the most time: (seconds, from, to).
fn best_link(
    times: &Times,
    w: &Walk,
    clock: &[f64],
    a: usize,
    b: usize,
) -> Option<(f64, usize, usize)> {
    let cutting: Vec<usize> = (a..=b).filter(|&k| w.kind[k] == FEED).collect();
    let tried: Vec<usize> = if cutting.len() > TRIED {
        let mut t: Vec<usize> = (0..TRIED)
            .map(|k| cutting[k * (cutting.len() - 1) / (TRIED - 1)])
            .collect();
        t.extend_from_slice(&cutting[..3]);
        t.extend_from_slice(&cutting[cutting.len() - 3..]);
        t.sort_unstable();
        t.dedup();
        t
    } else {
        cutting
    };
    let mut best: Option<(f64, usize, usize)> = None;
    for (n, &p) in tried.iter().enumerate() {
        for &q in &tried[n + 1..] {
            let away = clock[q] - clock[p];
            let floor = best.map_or(times.job.min_gain, |b| b.0);
            if away <= floor {
                continue;
            }
            let gain = away - times.link(w.at[p], w.at[q]);
            if gain > floor {
                best = Some((gain, p, q));
            }
        }
    }
    best
}

/// Step 5: which of the chosen stretches stand up to other samples and closer stations.
fn checked(
    job: &SparePassesJob,
    w: &Walk,
    chosen: &[(usize, usize, f64)],
    lo: [f64; 2],
    hi: [f64; 2],
) -> Result<Vec<bool>, String> {
    let mut ok = vec![true; chosen.len()];
    if chosen.is_empty() {
        return Ok(ok);
    }
    let fine = walk(job, STATION / 2.0); // the same corners, twice as many stations
    debug_assert_eq!(fine.at.len(), w.at.len());
    let mut piece = vec![u32::MAX; fine.centre.len()];
    for (n, &(a, b, _)) in chosen.iter().enumerate() {
        piece[fine.upto[a]..fine.upto[b]]
            .iter_mut()
            .for_each(|p| *p = n as u32);
    }
    let index = Index::new(&fine.centre)?;
    let bad: Vec<u32> = samples(job, 2, lo, hi)?
        .par_iter()
        .with_min_len(256)
        .filter_map(|s| {
            let limit = if s.beside { f64::INFINITY } else { REACH };
            let (mut all, mut by, mut rest) = (limit, u32::MAX, limit);
            index.near(s, job.radius, |st| {
                let g = left(s, fine.centre[st as usize], job.radius);
                let p = piece[st as usize];
                if g < all || (g == all && p < by) {
                    (all, by) = (g, p);
                }
                if p == u32::MAX && g < rest {
                    rest = g;
                }
            });
            let more = if s.beside {
                job.allowance.max(2.0 * BESIDE)
            } else {
                job.allowance
            };
            (rest > all + more && by != u32::MAX).then_some(by)
        })
        .collect();
    for p in bad {
        ok[p as usize] = false;
    }
    Ok(ok)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A flat plate 40 × 20, a ball R 3 in lines 0.5 apart; `twice`: every line driven twice.
    fn plate(twice: bool) -> SparePassesJob {
        let (mut points, mut kinds) = (vec![[0.0, 5.0, 10.0]], vec![RAPID]);
        for k in 0..20 {
            let y = 5.0 + 0.5 * k as f64;
            for pass in 0..if twice { 3 } else { 1 } {
                let (a, b) = if (k + pass) % 2 == 0 {
                    (5.0, 35.0)
                } else {
                    (35.0, 5.0)
                };
                points.push([a, y, 0.0]);
                kinds.push(FEED);
                points.push([b, y, 0.0]);
                kinds.push(FEED);
            }
        }
        SparePassesJob {
            points,
            kinds,
            vertices: vec![
                [0.0, 0.0, 0.0],
                [40.0, 0.0, 0.0],
                [40.0, 20.0, 0.0],
                [0.0, 20.0, 0.0],
            ],
            triangles: vec![[0, 1, 2], [0, 2, 3]],
            nx: 41,
            ny: 21,
            x0: 0.0,
            y0: 0.0,
            sx: 1.0,
            sy: 1.0,
            hull: vec![0.0; 41 * 21],
            radius: 3.0,
            feed: 10.0,
            plunge: 3.0,
            rapid: 160.0,
            accel: 1000.0,
            min_gain: 1.0,
            max_link: 12.0,
            lift: 0.1,
            tolerance: 0.004,
            allowance: 0.01,
            spacing: 0.2,
        }
    }

    #[test]
    fn a_path_without_repeats_stays() {
        assert_eq!(run(&plate(false)).unwrap(), Vec::new());
    }

    #[test]
    fn repeated_lines_go() {
        let job = plate(true);
        let spare = run(&job).unwrap();
        // Two of three passes per line are spare: there and back, 60 mm at 10 mm/s.
        let seconds: f64 = spare.iter().map(|s| s.seconds).sum();
        assert!(seconds > 0.8 * 20.0 * 6.0, "{seconds}");
        for pair in spare.windows(2) {
            assert!(pair[0].to <= pair[1].from, "{pair:?}");
        }
    }

    #[test]
    fn same_answer_on_one_thread() {
        let job = plate(true);
        let many = run(&job).unwrap();
        let one = rayon::ThreadPoolBuilder::new()
            .num_threads(1)
            .build()
            .unwrap()
            .install(|| run(&job).unwrap());
        assert_eq!(many, one);
    }

    /// The plate, then a rapid far away and 5 mm of feed there.
    fn goes_far(to: f64) -> SparePassesJob {
        let mut job = plate(true);
        for (point, kind) in [
            ([to, to, 10.0], RAPID),
            ([to, to, 0.0], FEED),
            ([to + 5.0, to, 0.0], FEED),
        ] {
            job.points.push(point);
            job.kinds.push(kind);
        }
        job
    }

    #[test]
    fn a_path_that_goes_far_away_is_refused() {
        assert!(!run(&goes_far(60.0)).unwrap().is_empty());
        // From 1000 mm on the samples beside the part are too many. (They were left out: then
        // nothing kept the stretches beside the part.) Further out the index took 18 GB.
        for to in [1e3, 2e4, 1e6, 1e9, 1e18, 1e300, -1.7e308] {
            assert!(run(&goes_far(to)).is_err(), "{to}");
        }
        // Wide spacing: few samples, but the columns of the index stay 0.5 mm wide.
        let mut job = goes_far(1e5);
        job.spacing = 50.0;
        assert!(run(&job).is_err());
    }

    #[test]
    fn a_part_with_too_many_samples_is_refused() {
        let mut job = plate(true);
        job.spacing = 1e-3;
        assert!(run(&job).is_err());
        // A triangle whose area overflows: no number of samples, not "none needed".
        let mut job = plate(true);
        job.vertices.push([1e200, 1e200, 0.0]);
        job.vertices.push([-1e200, 1e200, 1e200]);
        job.triangles.push([0, 4, 5]);
        assert!(run(&job).is_err());
    }

    #[test]
    fn too_many_pairs_are_refused_on_any_number_of_threads() {
        let job = plate(true);
        let w = walk(&job, STATION);
        let index = Index::new(&w.centre).unwrap();
        let samples = samples(&job, 1, [2.0, 2.0], [38.0, 18.0]).unwrap();
        let all = |limit| finishers(&samples, &index, &w, &job, limit);
        let pairs: usize = all(MAX_PAIRS)
            .unwrap()
            .iter()
            .map(|f| f.stations.len())
            .sum();
        assert!(pairs > samples.len());
        assert!(all(pairs).is_ok());
        assert!(all(pairs - 1).is_err());
    }
}
