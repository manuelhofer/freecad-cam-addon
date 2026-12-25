//! The smallest of "value on a line plus squared distance to that line", for every node of
//! a grid (`ringgrenze._quer`, `raeumen_bahn._Feld.abstand_zu`).
//!
//! **The question:** the addon measures how far every node of a grid is from a boundary.
//! It does so one axis after the other: first, along every grid line `j`, the squared
//! distance `g[i][j]` of node `i` to the nearest boundary point *on that line* (`+inf` when
//! the line has none). Then, for every node `(i, j')`, the smallest of
//! `g[i][j] + (y[j'] − y[j])²` over all lines `j` – the squared distance to the nearest
//! boundary point anywhere. This second step is the one done here. In Python it was a block
//! of `nodes × lines × lines` sums (3D roughing of a dome: 1254 fields of 200 × 200 nodes,
//! 3.3 s).
//!
//! **The algorithm in words.** For a node the search starts at its own line and walks
//! outwards, to the left and to the right. `(y[j'] − y[j])²` grows with every step (the
//! positions `y` ascend), and `g` is never negative – so as soon as the squared distance
//! to a line alone is not below the best sum found so far, no line further out can win,
//! and the walk in that direction ends. Two things make that early: the first sum tried is
//! that of the line which won for the node before (it nearly always wins again, or one next
//! to it does), and the lines go by in blocks of eight, each with its smallest `g` – a block
//! that cannot win even at its nearest line is passed over whole.
//!
//! **Exactly the same numbers as the plain search.** Every candidate is the same sum of
//! the same two doubles as in Python (`d = y[j'] − y[j]`, `d · d`, `g + d · d`), and the
//! answer is one of these sums, the smallest. The walk only leaves out candidates that
//! cannot be smaller: adding a number that is not negative never rounds below the other
//! summand. Where that argument does not hold – positions that do not ascend, a negative
//! `g` – every line is looked at (`plain`). NaN is refused: Python's minimum would carry it,
//! a comparison here would drop it.
//!
//! **Why it is safe in parallel.** Every row of nodes is its own piece of the output; the
//! threads only read `g` and `y`.
//!
//! **No endless loop.** At worst every node looks at every line: `rows × lines × lines`
//! sums. More than [`MAX_SUMS`] end the job with an error before any work starts.

use rayon::prelude::*;

/// Most sums one job may need in the worst case (rows × lines × lines); this many take a
/// few seconds on one core.
pub const MAX_SUMS: u64 = 8_000_000_000;

/// Below this many nodes the job runs on the calling thread: waking the pool costs more
/// than the search.
const PARALLEL_FROM: usize = 4096;

pub struct EnvelopeJob {
    /// Nodes along a line (rows of `g`).
    pub n: usize,
    /// Lines (columns of `g`).
    pub m: usize,
    /// `n × m` doubles, node `i` of line `j` at `i * m + j`; `+inf`: nothing on that line.
    pub g: Vec<f64>,
    /// Position of every line across (`m` doubles).
    pub y: Vec<f64>,
}

/// Checks sizes, the numbers and the amount of work; `run` calls it too.
pub fn check(job: &EnvelopeJob) -> Result<(), String> {
    let cells = job.n.checked_mul(job.m).ok_or("grid too large")?;
    if job.g.len() != cells {
        return Err(format!(
            "g has {} values, the grid {} × {}",
            job.g.len(),
            job.n,
            job.m
        ));
    }
    if job.y.len() != job.m {
        return Err(format!("{} positions for {} lines", job.y.len(), job.m));
    }
    if job.g.iter().any(|v| v.is_nan()) {
        return Err("g holds NaN".into());
    }
    if job.y.iter().any(|v| !v.is_finite()) {
        return Err("a line position is not finite".into());
    }
    let sums = (cells as u64).checked_mul(job.m as u64);
    if !matches!(sums, Some(s) if s <= MAX_SUMS) {
        return Err(format!(
            "{} × {} nodes and {} lines: more than {MAX_SUMS} sums",
            job.n, job.m, job.m
        ));
    }
    Ok(())
}

/// One row of nodes, every line looked at – the search as Python does it.
fn plain(g: &[f64], y: &[f64], out: &mut [f64]) {
    for (jp, best) in out.iter_mut().enumerate() {
        let mut smallest = f64::INFINITY;
        for (j, &value) in g.iter().enumerate() {
            let d = y[jp] - y[j];
            let sum = value + d * d;
            if sum < smallest {
                smallest = sum;
            }
        }
        *best = smallest;
    }
}

/// Lines per block of `outwards`.
const BLOCK: usize = 8;

/// One row of nodes, walking outwards from the node's own line (see the module text).
/// Only for ascending `y` and `g` without negative values. `low` is working memory, reused
/// from row to row.
fn outwards(g: &[f64], y: &[f64], low: &mut Vec<f64>, out: &mut [f64]) {
    low.clear();
    low.extend(
        g.chunks(BLOCK)
            .map(|c| c.iter().copied().fold(f64::INFINITY, f64::min)),
    );
    let mut won = 0;
    for (jp, best) in out.iter_mut().enumerate() {
        let sum = |j: usize| {
            let d = y[jp] - y[j];
            g[j] + d * d
        };
        let mut smallest = sum(won);
        let mut look = |block: usize, smallest: &mut f64| {
            for j in block * BLOCK..((block + 1) * BLOCK).min(y.len()) {
                let s = sum(j);
                if s < *smallest {
                    (*smallest, won) = (s, j);
                }
            }
        };
        let own = jp / BLOCK;
        if low[own] < smallest {
            look(own, &mut smallest);
        }
        // Outwards block by block; the line of a block nearest to the node decides.
        let left = (0..own).rev().map(|b| (b, b * BLOCK + BLOCK - 1));
        let right = (own + 1..low.len()).map(|b| (b, b * BLOCK));
        for (block, nearest) in left {
            let d = y[jp] - y[nearest];
            if !(d * d < smallest) {
                break;
            }
            if low[block] + d * d < smallest {
                look(block, &mut smallest);
            }
        }
        for (block, nearest) in right {
            let d = y[jp] - y[nearest];
            if !(d * d < smallest) {
                break;
            }
            if low[block] + d * d < smallest {
                look(block, &mut smallest);
            }
        }
        *best = smallest;
    }
}

/// Per node the smallest of `g[i][j] + (y[j'] − y[j])²` over the lines `j`: `n × m`
/// doubles, node `(i, j')` at `i * m + j'`.
pub fn run(job: &EnvelopeJob) -> Result<Vec<f64>, String> {
    check(job)?;
    let (n, m) = (job.n, job.m);
    let mut out = vec![f64::INFINITY; n * m];
    if n == 0 || m == 0 {
        return Ok(out);
    }
    // The short cut needs both: lines in ascending order (equal positions are fine) and
    // no negative value (−0.0 counts as 0).
    let ascending = job.y.windows(2).all(|pair| pair[0] <= pair[1]);
    let row = |low: &mut Vec<f64>, (g, out): (&[f64], &mut [f64])| {
        if ascending && g.iter().all(|&v| v >= 0.0) {
            outwards(g, &job.y, low, out);
        } else {
            plain(g, &job.y, out);
        }
    };
    if n * m >= PARALLEL_FROM {
        job.g
            .par_chunks_exact(m)
            .zip(out.par_chunks_exact_mut(m))
            .with_min_len((PARALLEL_FROM / 2).div_ceil(m))
            .for_each_init(Vec::new, row);
    } else {
        let mut low = Vec::new();
        for pair in job.g.chunks_exact(m).zip(out.chunks_exact_mut(m)) {
            row(&mut low, pair);
        }
    }
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Every line for every node, as the Python code does it.
    fn slow(job: &EnvelopeJob) -> Vec<f64> {
        let mut out = vec![f64::INFINITY; job.n * job.m];
        for (g, out) in job
            .g
            .chunks_exact(job.m.max(1))
            .zip(out.chunks_exact_mut(job.m.max(1)))
        {
            plain(g, &job.y, out);
        }
        out
    }

    /// A small generator, so that the test needs no crate: the same numbers every run.
    fn noise(seed: &mut u64) -> u64 {
        *seed ^= *seed << 13;
        *seed ^= *seed >> 7;
        *seed ^= *seed << 17;
        *seed
    }

    fn unit(seed: &mut u64) -> f64 {
        (noise(seed) >> 11) as f64 / (1u64 << 53) as f64
    }

    fn bits(values: &[f64]) -> Vec<u64> {
        values.iter().map(|v| v.to_bits()).collect()
    }

    #[test]
    fn one_point_gives_the_squared_distance() {
        // 3 nodes along, 5 lines 0.5 apart; only line 1 has a point, 2 away from node 0.
        let inf = f64::INFINITY;
        let mut g = vec![inf; 15];
        g[1] = 4.0;
        g[5 + 1] = 1.0;
        g[10 + 1] = 0.0;
        let job = EnvelopeJob {
            n: 3,
            m: 5,
            g,
            y: vec![0.0, 0.5, 1.0, 1.5, 2.0],
        };
        let found = run(&job).unwrap();
        assert_eq!(found[0], 4.25);
        assert_eq!(found[1], 4.0);
        assert_eq!(found[4], 4.0 + 1.5 * 1.5);
        assert_eq!(found[10], 0.25);
        assert_eq!(found[10 + 3], 1.0);
        assert_eq!(bits(&found), bits(&slow(&job)));
    }

    #[test]
    fn random_fields_match_the_plain_search_bit_for_bit() {
        let mut seed = 0x9E37_79B9_7F4A_7C15_u64;
        // (rows, lines, share of lines with points, scale of g)
        for (n, m, share, scale) in [
            (1, 1, 1.0, 1.0),
            (7, 3, 1.0, 5.0),
            (40, 55, 0.4, 300.0),
            (90, 70, 0.05, 2000.0),
            (64, 64, 1.0, 0.001),
            (30, 90, 0.0, 1.0),
            (70, 70, 0.6, 1e-30),
        ] {
            let with_points: Vec<bool> = (0..m).map(|_| unit(&mut seed) < share).collect();
            let g: Vec<f64> = (0..n * m)
                .map(|k| {
                    if !with_points[k % m] {
                        f64::INFINITY
                    } else if noise(&mut seed) % 17 < 1 {
                        0.0
                    } else {
                        unit(&mut seed) * scale
                    }
                })
                .collect();
            // Uneven steps, with a doubled position now and then.
            let mut at = -3.7;
            let y: Vec<f64> = (0..m)
                .map(|_| {
                    if noise(&mut seed) % 9 < 8 {
                        at += 0.05 + unit(&mut seed);
                    }
                    at
                })
                .collect();
            let job = EnvelopeJob { n, m, g, y };
            assert_eq!(
                bits(&run(&job).unwrap()),
                bits(&slow(&job)),
                "{n} × {m}, share {share}"
            );
        }
    }

    #[test]
    fn unsorted_lines_and_negative_values_take_the_plain_search() {
        let mut seed = 77u64;
        let (n, m) = (20, 30);
        let g: Vec<f64> = (0..n * m).map(|_| unit(&mut seed) * 9.0 - 2.0).collect();
        let y: Vec<f64> = (0..m).map(|_| unit(&mut seed) * 12.0).collect();
        let job = EnvelopeJob { n, m, g, y };
        assert_eq!(bits(&run(&job).unwrap()), bits(&slow(&job)));
        // Sorted lines, but negative values: a line further out can still win.
        let mut sorted = EnvelopeJob {
            n: 1,
            m: 3,
            g: vec![0.5, 9.0, -50.0],
            y: vec![0.0, 1.0, 2.0],
        };
        assert_eq!(run(&sorted).unwrap(), vec![-46.0, -49.0, -50.0]);
        sorted.g[2] = -0.0;
        assert_eq!(bits(&run(&sorted).unwrap()), bits(&slow(&sorted)));
    }

    #[test]
    fn large_fields_run_in_parallel_with_the_same_result() {
        let mut seed = 5u64;
        let (n, m) = (150, 120);
        let g: Vec<f64> = (0..n * m)
            .map(|k| {
                if k % m % 4 == 1 {
                    unit(&mut seed) * 400.0
                } else {
                    f64::INFINITY
                }
            })
            .collect();
        let y: Vec<f64> = (0..m).map(|j| 1.25 + 0.3 * j as f64).collect();
        let job = EnvelopeJob { n, m, g, y };
        assert!(n * m >= PARALLEL_FROM);
        assert_eq!(bits(&run(&job).unwrap()), bits(&slow(&job)));
    }

    #[test]
    fn empty_grids_bad_sizes_nan_and_too_much_work() {
        let empty = EnvelopeJob {
            n: 0,
            m: 3,
            g: Vec::new(),
            y: vec![0.0, 1.0, 2.0],
        };
        assert!(run(&empty).unwrap().is_empty());
        let good = || EnvelopeJob {
            n: 2,
            m: 2,
            g: vec![1.0, f64::INFINITY, 0.0, 2.0],
            y: vec![0.0, 1.0],
        };
        assert_eq!(run(&good()).unwrap(), vec![1.0, 2.0, 0.0, 1.0]);
        let mut job = good();
        job.g.pop();
        assert!(run(&job).is_err());
        let mut job = good();
        job.y.push(2.0);
        assert!(run(&job).is_err());
        let mut job = good();
        job.g[0] = f64::NAN;
        assert!(run(&job).is_err());
        let mut job = good();
        job.y[1] = f64::INFINITY;
        assert!(run(&job).is_err());
        // Sizes fit, but the worst case would need more than MAX_SUMS sums.
        let (n, m) = (1000usize, 3000usize);
        let job = EnvelopeJob {
            n,
            m,
            g: vec![0.0; n * m],
            y: vec![0.0; m],
        };
        let message = check(&job).unwrap_err();
        assert!(message.contains("sums"), "{message}");
        let job = EnvelopeJob {
            n: 800,
            m,
            g: vec![0.0; 800 * m],
            y: vec![0.0; m],
        };
        assert!(check(&job).is_ok());
    }
}
