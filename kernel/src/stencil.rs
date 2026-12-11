//! Set cells of a mask under a stencil, at many places at once
//! (`raeumen_bahn._Feld.ungeschnitten`).
//!
//! **The question:** a mask says for every cell of a grid whether uncut stock stands there.
//! A stencil (the footprint of the tool face in cells, `side × side`, `side` odd) is laid
//! with its middle on a cell. How many set cells of the mask lie under set cells of the
//! stencil? The clearing asks this for every sample of every lead-in it tries ("may the
//! tool enter here, or is too much stock under its face?") – in Python a loop over the
//! samples with one window sum each, more than 70 000 times for one 3D roughing.
//!
//! **The algorithm in words.** The stencil is turned into runs: for every stencil row the
//! stretches of consecutive set cells. The mask is turned into running sums along its
//! second axis: `sums[i][j]` = number of set cells in row `i` before column `j`. The set
//! cells of row `i` under one run are then one subtraction. A place visits each stencil
//! row that lies inside the grid, cuts each run to the grid and adds the differences.
//! The part of the stencil that hangs over the edge of the grid counts nothing – as in
//! Python, where the window is cut to the grid.
//!
//! **Exact.** The answer is a whole number; there is no rounding anywhere. The caller
//! divides it by the number of set stencil cells and compares – that stays on its side,
//! so the decision cannot differ from the Python loop.
//!
//! **Why it is safe in parallel.** The running sums are built row by row, each thread
//! writes its own rows. The places only read the sums and write their own count.
//!
//! **No endless loop.** `places × side` row visits are counted before the work starts;
//! more than [`MAX_ROW_VISITS`] end the job with an error.

use rayon::prelude::*;

/// Most stencil rows one job may visit (places × side). A lead-in asks for a few
/// thousand; this many take about a second on one core.
pub const MAX_ROW_VISITS: u64 = 4_000_000_000;

/// Below this many places the job runs on the calling thread: waking the pool costs
/// more than the counting.
const PARALLEL_FROM: usize = 2048;

pub struct StencilCountJob {
    pub nx: usize,
    pub ny: usize,
    /// `nx × ny` bytes, cell `(i, j)` at `i * ny + j`; not 0: set.
    pub mask: Vec<u8>,
    /// Edge length of the stencil in cells (odd).
    pub side: usize,
    /// `side × side` bytes, row first as the mask; not 0: set.
    pub stencil: Vec<u8>,
    /// The cell under the middle of the stencil, per place. May lie outside the grid.
    pub cells: Vec<[i64; 2]>,
}

/// Checks sizes and the amount of work; `run` calls it too.
pub fn check(job: &StencilCountJob) -> Result<(), String> {
    let cells = job.nx.checked_mul(job.ny).ok_or("grid too large")?;
    if job.mask.len() != cells {
        return Err(format!(
            "mask has {} cells, the grid {} × {}",
            job.mask.len(),
            job.nx,
            job.ny
        ));
    }
    if job.side & 1 == 0 {
        return Err("the stencil needs an odd edge length".into());
    }
    if job.side.checked_mul(job.side) != Some(job.stencil.len()) {
        return Err(format!(
            "stencil has {} cells, its edge is {}",
            job.stencil.len(),
            job.side
        ));
    }
    if job.ny >= u32::MAX as usize {
        return Err("grid too large".into());
    }
    let visits = (job.cells.len() as u64).checked_mul(job.side as u64);
    if !matches!(visits, Some(v) if v <= MAX_ROW_VISITS) {
        return Err(format!(
            "{} places with a stencil of {} rows: more than {MAX_ROW_VISITS} row visits",
            job.cells.len(),
            job.side
        ));
    }
    Ok(())
}

/// The runs of set cells per stencil row: `(row, first column, end column)`.
fn runs(side: usize, stencil: &[u8]) -> Vec<(usize, usize, usize)> {
    let mut out = Vec::new();
    for (row, cells) in stencil.chunks_exact(side.max(1)).enumerate() {
        let mut start = None;
        for (col, &cell) in cells.iter().enumerate() {
            match (cell != 0, start) {
                (true, None) => start = Some(col),
                (false, Some(first)) => {
                    out.push((row, first, col));
                    start = None;
                }
                _ => {}
            }
        }
        if let Some(first) = start {
            out.push((row, first, side));
        }
    }
    out
}

/// Per place the number of set mask cells under set stencil cells.
pub fn run(job: &StencilCountJob) -> Result<Vec<f64>, String> {
    check(job)?;
    let (nx, ny, side) = (job.nx, job.ny, job.side);
    if job.cells.is_empty() {
        return Ok(Vec::new());
    }
    if nx == 0 || ny == 0 {
        return Ok(vec![0.0; job.cells.len()]);
    }
    let width = ny + 1;
    let mut sums = vec![0u32; nx * width];
    let fill = |(row, out): (&[u8], &mut [u32])| {
        let mut total = 0u32;
        for (j, &cell) in row.iter().enumerate() {
            total += u32::from(cell != 0);
            out[j + 1] = total;
        }
    };
    let many = job.cells.len() >= PARALLEL_FROM;
    if many {
        job.mask
            .par_chunks_exact(ny)
            .zip(sums.par_chunks_exact_mut(width))
            .for_each(fill);
    } else {
        job.mask
            .chunks_exact(ny)
            .zip(sums.chunks_exact_mut(width))
            .for_each(fill);
    }
    let runs = runs(side, &job.stencil);
    let half = (side / 2) as i64;
    let count = |cell: &[i64; 2]| -> f64 {
        // Cells far outside cannot overflow: saturating keeps them outside.
        let i0 = cell[0].saturating_sub(half);
        let j0 = cell[1].saturating_sub(half);
        let mut total = 0u64;
        for &(row, first, end) in &runs {
            let i = i0.saturating_add(row as i64);
            if i < 0 || i >= nx as i64 {
                continue;
            }
            let from = j0.saturating_add(first as i64).max(0);
            let to = j0.saturating_add(end as i64).min(ny as i64);
            if to <= from {
                continue;
            }
            let base = i as usize * width;
            total += u64::from(sums[base + to as usize] - sums[base + from as usize]);
        }
        total as f64
    };
    Ok(if many {
        job.cells.par_iter().map(count).collect()
    } else {
        job.cells.iter().map(count).collect()
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The plain double loop, as the Python code does it.
    fn slow(job: &StencilCountJob) -> Vec<f64> {
        let half = (job.side / 2) as i64;
        job.cells
            .iter()
            .map(|c| {
                let mut total = 0.0;
                for a in 0..job.side as i64 {
                    for b in 0..job.side as i64 {
                        let (i, j) = (c[0] - half + a, c[1] - half + b);
                        if i < 0 || j < 0 || i >= job.nx as i64 || j >= job.ny as i64 {
                            continue;
                        }
                        let m = job.mask[i as usize * job.ny + j as usize] != 0;
                        let s = job.stencil[a as usize * job.side + b as usize] != 0;
                        if m && s {
                            total += 1.0;
                        }
                    }
                }
                total
            })
            .collect()
    }

    fn disc(side: usize) -> Vec<u8> {
        let half = (side / 2) as i64;
        let mut out = Vec::new();
        for a in 0..side as i64 {
            for b in 0..side as i64 {
                let (da, db) = (a - half, b - half);
                out.push(u8::from(da * da + db * db <= half * half));
            }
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

    #[test]
    fn full_mask_counts_the_stencil() {
        let stencil = disc(5);
        let set = stencil.iter().filter(|&&c| c != 0).count() as f64;
        let job = StencilCountJob {
            nx: 20,
            ny: 30,
            mask: vec![1; 600],
            side: 5,
            stencil,
            cells: vec![[10, 15], [0, 0], [19, 29], [-3, 5], [10, 40]],
        };
        let found = run(&job).unwrap();
        assert_eq!(found[0], set); // 13 cells of the disc, all on the grid
        assert_eq!(found[1], 6.0); // a corner: the quarter with both axes
        assert_eq!(found[2], 6.0);
        assert_eq!(found[3], 0.0); // three cells outside: the disc of radius 2 misses
        assert_eq!(found[4], 0.0);
        assert_eq!(found, slow(&job));
    }

    #[test]
    fn random_masks_match_the_plain_loop() {
        let mut seed = 0x9E37_79B9_7F4A_7C15_u64;
        for (nx, ny, side) in [(1, 1, 1), (7, 3, 5), (40, 55, 9), (64, 64, 25), (30, 90, 3)] {
            let mask: Vec<u8> = (0..nx * ny)
                .map(|_| u8::from(noise(&mut seed) % 3 < 1) * 255)
                .collect();
            // Not a disc: holes inside a row give several runs.
            let stencil: Vec<u8> = (0..side * side)
                .map(|_| u8::from(noise(&mut seed) & 3 != 0))
                .collect();
            let cells: Vec<[i64; 2]> = (0..3000)
                .map(|_| {
                    [
                        (noise(&mut seed) % (nx as u64 + 40)) as i64 - 20,
                        (noise(&mut seed) % (ny as u64 + 40)) as i64 - 20,
                    ]
                })
                .collect();
            let job = StencilCountJob {
                nx,
                ny,
                mask,
                side,
                stencil,
                cells,
            };
            assert_eq!(
                run(&job).unwrap(),
                slow(&job),
                "{nx} × {ny}, stencil {side}"
            );
        }
    }

    #[test]
    fn far_cells_and_empty_grids_count_nothing() {
        let job = StencilCountJob {
            nx: 4,
            ny: 4,
            mask: vec![1; 16],
            side: 3,
            stencil: vec![1; 9],
            cells: vec![[i64::MAX, 0], [i64::MIN, i64::MIN], [0, i64::MAX], [1, 1]],
        };
        assert_eq!(run(&job).unwrap(), vec![0.0, 0.0, 0.0, 9.0]);
        let empty = StencilCountJob {
            nx: 0,
            ny: 5,
            mask: Vec::new(),
            side: 3,
            stencil: vec![1; 9],
            cells: vec![[0, 0]],
        };
        assert_eq!(run(&empty).unwrap(), vec![0.0]);
    }

    #[test]
    fn bad_sizes_and_too_much_work_are_errors() {
        let good = || StencilCountJob {
            nx: 4,
            ny: 4,
            mask: vec![1; 16],
            side: 3,
            stencil: vec![1; 9],
            cells: vec![[1, 1]],
        };
        let mut job = good();
        job.mask.pop();
        assert!(run(&job).is_err());
        let mut job = good();
        job.side = 4;
        job.stencil = vec![1; 16];
        assert!(run(&job).is_err());
        let mut job = good();
        job.stencil.push(1);
        assert!(run(&job).is_err());
        // Sizes fit, but the places would visit more than MAX_ROW_VISITS stencil rows.
        let mut job = good();
        job.side = 4001;
        job.stencil = vec![0; 4001 * 4001];
        job.cells = vec![[0, 0]; 1_000_000];
        let message = check(&job).unwrap_err();
        assert!(message.contains("row visits"), "{message}");
        job.cells.truncate(999_000);
        assert!(check(&job).is_ok());
    }
}
