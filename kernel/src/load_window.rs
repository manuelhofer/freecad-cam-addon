//! Cutting load of a roughing path, averaged over a sliding window
//! (`raeumen_bahn._last_auswerten`).
//!
//! **The question:** a path was driven through the stock piece by piece (operation 8 gave the
//! volume every piece removed). How high is the load – removed cross-section per mm of path,
//! divided by `ae · depth of the layer` – averaged over the last `window` mm, where is it above
//! the limits, and which moves (blocks) took part in such a window?
//!
//! **The algorithm in words.** The pieces are visited block by block (a block is one move of
//! the path; it owns the pieces `first .. end`). A block that does not count (a rapid, a plunge,
//! a ramp – its depth is NaN) empties the window and the run of "too much". For every other
//! piece with a volume (NaN: the piece lies beside the grid and is skipped):
//!
//! 1. append `(length, volume · min(feed share, 1), block, raw load)` to the window, where the
//!    raw load is `volume / length / (ae · depth)` (0 for a piece shorter than `tiny`);
//! 2. sum the lengths in the window; drop pieces from its front as long as what remains is at
//!    least `window` long (the running length is reduced by subtraction, not summed again);
//! 3. if the window is still shorter than `window_min`, go on;
//! 4. the load here is `sum of the volumes / length / (ae · depth)`. It raises the largest
//!    load; while it is above `sustained` the length of the newest piece adds to the run of
//!    "too much", otherwise the run starts again at 0; the longest run is kept;
//! 5. if the load is above `peak` or the run is longer than `long`, the piece is marked and
//!    every block in the window keeps the largest raw load seen for it.
//!
//! **Bit for bit like Python.** Whether a piece leaves the window is decided by comparing a sum
//! of lengths with `window` – paths are full of pieces of exactly equal length, so the last bit
//! of that sum decides, and one piece more or less in the window changes the load by percent.
//! The module therefore repeats the Python arithmetic exactly: the same operations in the same
//! order, the lengths as the caller computed them (`math.dist`), and Python's `sum()` – which
//! since Python 3.12 is a compensated (Neumaier) sum; older Pythons add plainly. The caller
//! says which one its Python uses (`compensated`).
//!
//! **Why it is safe in parallel.** Windows never reach across a block that does not count.
//! The blocks are split at those into runs; every run is evaluated on its own and writes only
//! its own marks. The results are merged in order afterwards.
//!
//! **No endless loop.** The window can grow with the request (pieces of length 0 never leave
//! it), and every piece sums its whole window. The additions are counted; more than
//! [`MAX_WINDOW_WORK`] of them end the job with an error instead of a long wait.

use rayon::prelude::*;
use std::sync::atomic::{AtomicU64, Ordering};

/// Most additions over window entries one job may ask for. A real path needs a few
/// million (a window holds a handful of pieces); this many take a few seconds.
pub const MAX_WINDOW_WORK: u64 = 2_000_000_000;

/// One move of the path: its pieces `first .. end` and the values of its layer.
#[derive(Clone, Copy, Debug)]
pub struct Block {
    pub first: usize,
    pub end: usize,
    /// Depth of the layer in mm; NaN: the move does not count and empties the window.
    pub depth: f64,
    /// Stepover of the layer in mm.
    pub ae: f64,
    /// Feed of the move as a share of the full feed.
    pub feed_share: f64,
}

pub struct LoadWindowJob {
    /// Length of every piece in the plane (mm), as the caller measures it.
    pub lengths: Vec<f64>,
    /// Volume every piece removed (mm³); NaN: skip the piece.
    pub volumes: Vec<f64>,
    /// The moves in the order of the path; their pieces ascend and do not overlap.
    pub blocks: Vec<Block>,
    /// Length of the window (mm).
    pub window: f64,
    /// A window shorter than this is not evaluated yet (mm, > 0).
    pub window_min: f64,
    /// A piece not longer than this has no raw load of its own (mm).
    pub tiny: f64,
    /// Above this load the run of "too much" grows.
    pub sustained: f64,
    /// Above this load a piece is marked at once.
    pub peak: f64,
    /// A run of "too much" longer than this marks the piece (mm).
    pub long: f64,
    /// Python's `sum()` is compensated (Python 3.12 and newer).
    pub compensated: bool,
}

pub struct LoadWindowResult {
    /// Largest load of any evaluated window.
    pub largest: f64,
    /// Longest run above `sustained` (mm).
    pub longest: f64,
    /// Per piece: 1.0 where the load breaks the limits, else 0.0.
    pub marked: Vec<f64>,
    /// Per block: the largest raw load it had in a marked window; NaN if it was in none.
    pub block_load: Vec<f64>,
}

/// Checks what [`run`] relies on; the wire parser and the C interface call it.
pub fn check(job: &LoadWindowJob) -> Result<(), String> {
    let n = job.lengths.len();
    if job.volumes.len() != n {
        return Err("lengths and volumes must have the same size".into());
    }
    if !(job.window_min > 0.0) || !job.window_min.is_finite() || !job.window.is_finite() {
        return Err("window and window_min must be finite, window_min positive".into());
    }
    if job.tiny.is_nan() || job.sustained.is_nan() || job.peak.is_nan() || job.long.is_nan() {
        return Err("limits must not be NaN".into());
    }
    if job.lengths.iter().any(|v| !v.is_finite() || *v < 0.0) {
        return Err("lengths must be finite and not negative".into());
    }
    let mut at = 0usize;
    for block in &job.blocks {
        if block.first < at || block.end < block.first || block.end > n {
            return Err("blocks must ascend, not overlap and stay inside the pieces".into());
        }
        at = block.end;
        if block.depth.is_nan() {
            continue;
        }
        let area = block.ae * block.depth;
        // Python divides by ae · depth: zero raises there, so it is no job for the kernel.
        if !area.is_finite() || area == 0.0 || !block.feed_share.is_finite() {
            return Err("ae · depth must be finite and not zero, the feed share finite".into());
        }
    }
    Ok(())
}

/// One entry of the window.
#[derive(Clone, Copy)]
struct Entry {
    length: f64,
    volume: f64,
    block: usize,
    raw: f64,
}

/// Python's `sum()` over floats: plain addition from the left before Python 3.12, since then
/// Neumaier's compensated sum exactly as `builtin_sum` in CPython does it (the first value
/// starts the sum, the correction is added once at the end if it is finite and not zero).
fn python_sum(values: impl Iterator<Item = f64>, compensated: bool) -> f64 {
    if !compensated {
        return values.fold(0.0, |sum, x| sum + x);
    }
    let mut sum = 0.0_f64;
    let mut correction = 0.0_f64;
    for x in values {
        let t = sum + x;
        if sum.abs() >= x.abs() {
            correction += (sum - t) + x;
        } else {
            correction += (x - t) + sum;
        }
        sum = t;
    }
    if correction != 0.0 && correction.is_finite() {
        sum += correction;
    }
    sum
}

/// What one run of counting blocks found.
struct RunResult {
    largest: f64,
    longest: f64,
    marked: Vec<usize>,
    block_load: Vec<(usize, f64)>,
}

/// Evaluates the blocks `blocks[from .. to]` (all counting) with an empty window at the start.
fn run_blocks(
    job: &LoadWindowJob,
    from: usize,
    to: usize,
    work: &AtomicU64,
) -> Result<RunResult, String> {
    let mut result = RunResult {
        largest: 0.0,
        longest: 0.0,
        marked: Vec::new(),
        block_load: Vec::new(),
    };
    // The window as a growing list with a moving start: dropping from the front costs nothing.
    let mut entries: Vec<Entry> = Vec::new();
    let mut start = 0usize;
    let mut over = 0.0_f64;
    // Largest raw load per block of this run, NaN: none yet (index: block − from).
    let mut loads = vec![f64::NAN; to - from];
    for (index, block) in job.blocks[from..to].iter().enumerate() {
        let area = block.ae * block.depth;
        let share = if 1.0 < block.feed_share {
            1.0
        } else {
            block.feed_share
        };
        for i in block.first..block.end {
            let volume = job.volumes[i];
            if volume.is_nan() {
                continue;
            }
            let length = job.lengths[i];
            let raw = if length > job.tiny {
                volume / length / area
            } else {
                0.0
            };
            entries.push(Entry {
                length,
                volume: volume * share,
                block: index,
                raw,
            });
            let in_window = (entries.len() - start) as u64;
            if work.fetch_add(2 * in_window, Ordering::Relaxed) > MAX_WINDOW_WORK {
                return Err(format!(
                    "the windows need more than {MAX_WINDOW_WORK} additions"
                ));
            }
            let mut way = python_sum(entries[start..].iter().map(|e| e.length), job.compensated);
            while entries.len() - start > 1 && way - entries[start].length >= job.window {
                way -= entries[start].length;
                start += 1;
            }
            if way < job.window_min {
                continue;
            }
            let volume_sum = python_sum(entries[start..].iter().map(|e| e.volume), job.compensated);
            let load = volume_sum / way / area;
            if load > result.largest {
                result.largest = load;
            }
            over = if load > job.sustained {
                over + length
            } else {
                0.0
            };
            if over > result.longest {
                result.longest = over;
            }
            if load > job.peak || over > job.long {
                result.marked.push(i);
                for e in &entries[start..] {
                    let slot = &mut loads[e.block];
                    // NaN (none yet) loses every comparison, so the first value is taken.
                    if !(*slot >= e.raw) {
                        *slot = e.raw;
                    }
                }
            }
        }
    }
    result.block_load = loads
        .iter()
        .enumerate()
        .filter(|(_, v)| !v.is_nan())
        .map(|(k, v)| (from + k, *v))
        .collect();
    Ok(result)
}

/// The load of the path; an error for a job [`check`] refuses or one that asks for more
/// than [`MAX_WINDOW_WORK`] additions.
pub fn run(job: &LoadWindowJob) -> Result<LoadWindowResult, String> {
    check(job)?;
    // Runs of counting blocks: a block that does not count empties window and run.
    let mut runs: Vec<(usize, usize)> = Vec::new();
    let mut from = None;
    for (k, block) in job.blocks.iter().enumerate() {
        match (block.depth.is_nan(), from) {
            (true, Some(f)) => {
                runs.push((f, k));
                from = None;
            }
            (false, None) => from = Some(k),
            _ => {}
        }
    }
    if let Some(f) = from {
        runs.push((f, job.blocks.len()));
    }
    let work = AtomicU64::new(0);
    let parts: Vec<Result<RunResult, String>> = runs
        .par_iter()
        .map(|&(f, t)| run_blocks(job, f, t, &work))
        .collect();
    let mut result = LoadWindowResult {
        largest: 0.0,
        longest: 0.0,
        marked: vec![0.0; job.lengths.len()],
        block_load: vec![f64::NAN; job.blocks.len()],
    };
    for part in parts {
        let part = part?;
        if part.largest > result.largest {
            result.largest = part.largest;
        }
        if part.longest > result.longest {
            result.longest = part.longest;
        }
        for i in part.marked {
            result.marked[i] = 1.0;
        }
        for (k, v) in part.block_load {
            result.block_load[k] = v;
        }
    }
    Ok(result)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn job(lengths: Vec<f64>, volumes: Vec<f64>, blocks: Vec<Block>) -> LoadWindowJob {
        LoadWindowJob {
            lengths,
            volumes,
            blocks,
            window: 3.0,
            window_min: 3.0 * 0.999,
            tiny: 1e-9,
            sustained: 1.25,
            peak: 1.7 * 1.06,
            long: 12.0,
            compensated: true,
        }
    }

    fn block(first: usize, end: usize, depth: f64) -> Block {
        Block {
            first,
            end,
            depth,
            ae: 2.0,
            feed_share: 1.0,
        }
    }

    #[test]
    fn steady_cut_has_load_one() {
        // 10 pieces of 1 mm, each removes ae · depth · length = 2 · 5 · 1 = 10 mm³.
        let j = job(vec![1.0; 10], vec![10.0; 10], vec![block(0, 10, 5.0)]);
        let r = run(&j).unwrap();
        assert_eq!(r.largest, 1.0);
        assert_eq!(r.longest, 0.0);
        assert!(r.marked.iter().all(|&m| m == 0.0));
        assert!(r.block_load[0].is_nan());
    }

    #[test]
    fn window_is_not_evaluated_before_it_is_full() {
        // Two pieces of 1 mm with a huge volume: the window never reaches 3 mm.
        let j = job(vec![1.0; 2], vec![1000.0; 2], vec![block(0, 2, 5.0)]);
        let r = run(&j).unwrap();
        assert_eq!(r.largest, 0.0);
        assert!(r.marked.iter().all(|&m| m == 0.0));
    }

    #[test]
    fn peak_marks_the_piece_and_its_blocks() {
        // The fourth piece removes four times as much: the window (pieces 2..=4, 3 mm) holds
        // 10 + 10 + 40 = 60 mm³ → 60 / 3 / 10 = 2.0 > 1.802.
        let mut volumes = vec![10.0; 6];
        volumes[3] = 40.0;
        let j = job(
            vec![1.0; 6],
            volumes,
            vec![block(0, 3, 5.0), block(3, 6, 5.0)],
        );
        let r = run(&j).unwrap();
        assert_eq!(r.largest, 2.0);
        assert_eq!(r.marked, vec![0.0, 0.0, 0.0, 1.0, 1.0, 1.0]);
        // Block 0 was in the marked windows with raw load 1, block 1 with 4.
        assert_eq!(r.block_load, vec![1.0, 4.0]);
        // Three pieces in a row above 1.25: the run is 3 mm long.
        assert_eq!(r.longest, 3.0);
    }

    #[test]
    fn a_block_that_does_not_count_empties_the_window() {
        let mut volumes = vec![10.0; 8];
        volumes[2] = 100.0;
        // Pieces 0..3 count, 3..4 is a rapid, 4..8 count again: the heavy piece 2 is alone
        // with two others (3 mm, 120 mm³ → 4.0) and must not reach into the second run.
        let j = job(
            vec![1.0; 8],
            volumes,
            vec![block(0, 3, 5.0), block(3, 4, f64::NAN), block(4, 8, 5.0)],
        );
        let r = run(&j).unwrap();
        assert_eq!(r.largest, 4.0);
        assert_eq!(r.marked, vec![0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0]);
        assert!(r.block_load[1].is_nan() && r.block_load[2].is_nan());
    }

    #[test]
    fn pieces_without_volume_are_skipped_and_slow_feed_counts_less() {
        let mut volumes = vec![10.0; 6];
        volumes[1] = f64::NAN;
        let mut b = block(0, 6, 5.0);
        b.feed_share = 0.5;
        let r = run(&job(vec![1.0; 6], volumes, vec![b])).unwrap();
        // Half the feed: half the load per time.
        assert_eq!(r.largest, 0.5);
        // A share above 1 counts as 1.
        b.feed_share = 3.0;
        let r = run(&job(vec![1.0; 6], vec![10.0; 6], vec![b])).unwrap();
        assert_eq!(r.largest, 1.0);
    }

    #[test]
    fn compensated_sum_is_pythons() {
        // sum([1e100, 1.0, -1e100]) is 1.0 in Python 3.12+, 0.0 before.
        let values = [1e100, 1.0, -1e100];
        assert_eq!(python_sum(values.iter().copied(), true), 1.0);
        assert_eq!(python_sum(values.iter().copied(), false), 0.0);
        // sum([0.1] * 10) is exactly 1.0 compensated, 0.9999999999999999 plain.
        assert_eq!(python_sum([0.1; 10].iter().copied(), true), 1.0);
        assert_eq!(
            python_sum([0.1; 10].iter().copied(), false),
            0.999_999_999_999_999_9
        );
        assert_eq!(python_sum(std::iter::empty(), true), 0.0);
    }

    #[test]
    fn bad_jobs_are_refused() {
        let good = || job(vec![1.0; 4], vec![1.0; 4], vec![block(0, 4, 5.0)]);
        let mut j = good();
        j.volumes.pop();
        assert!(run(&j).is_err());
        let mut j = good();
        j.blocks[0].end = 5;
        assert!(run(&j).is_err());
        let mut j = good();
        j.blocks.push(block(2, 4, 5.0)); // overlaps
        assert!(run(&j).is_err());
        let mut j = good();
        j.blocks[0].ae = 0.0;
        assert!(run(&j).is_err());
        let mut j = good();
        j.window_min = 0.0;
        assert!(run(&j).is_err());
        let mut j = good();
        j.lengths[1] = f64::INFINITY;
        assert!(run(&j).is_err());
    }

    #[test]
    fn a_window_that_never_empties_ends_with_an_error() {
        // Pieces of length 0 never leave the window: n² / 2 additions per sum.
        let n = 70_000;
        let j = job(vec![0.0; n], vec![1.0; n], vec![block(0, n, 5.0)]);
        let error = run(&j).err().unwrap();
        assert!(error.contains("additions"), "{error}");
    }

    #[test]
    fn runs_in_parallel_give_the_same_as_one_after_the_other() {
        // Many runs separated by rapids, pseudo-random volumes: the merged result must be the
        // one of each run alone.
        let mut lengths = Vec::new();
        let mut volumes = Vec::new();
        let mut blocks = Vec::new();
        let mut seed = 12345_u64;
        let mut next = || {
            seed = seed
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            ((seed >> 33) as f64) / (1u64 << 31) as f64
        };
        for k in 0..200 {
            let first = lengths.len();
            let n = 5 + (k % 7);
            for _ in 0..n {
                lengths.push(0.25 + next());
                volumes.push(30.0 * next());
            }
            blocks.push(block(first, lengths.len(), 5.0));
            if k % 3 == 2 {
                blocks.push(block(lengths.len(), lengths.len(), f64::NAN));
            }
        }
        let whole = run(&job(lengths.clone(), volumes.clone(), blocks.clone())).unwrap();
        let work = AtomicU64::new(0);
        let mut largest = 0.0_f64;
        let mut marked = vec![0.0; lengths.len()];
        let j = job(lengths, volumes, blocks.clone());
        let mut from = 0;
        for k in 0..=blocks.len() {
            if k == blocks.len() || blocks[k].depth.is_nan() {
                if k > from {
                    let part = run_blocks(&j, from, k, &work).unwrap();
                    largest = largest.max(part.largest);
                    for i in part.marked {
                        marked[i] = 1.0;
                    }
                }
                from = k + 1;
            }
        }
        assert_eq!(whole.largest, largest);
        assert_eq!(whole.marked, marked);
        assert!(whole.marked.contains(&1.0));
    }
}
