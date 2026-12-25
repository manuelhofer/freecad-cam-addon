//! Heights of a triangle mesh on a grid: for every cell centre (x[i], y[j]) the top of
//! the mesh above it – the highest triangle under which the centre lies. Cells with no
//! triangle above them get `NO_HIT`.
//!
//! Vertical triangles contribute nothing. A centre exactly on an edge belongs to both
//! triangles – or, with `inside_only`, to neither (the caller then knows that such a
//! cell is ambiguous: at the foot of a wall the grid cannot say which face counts).
//!
//! The formulas and their order are the same as in the addon's `hoehenfeld.hoehen`, so
//! both give the same numbers.
//!
//! Parallel: the grid is split into bands of rows; every band is written by one thread
//! and looks only at the triangles that reach it.

use rayon::prelude::*;

pub const NO_HIT: f64 = f64::NEG_INFINITY;
/// A centre this far outside a triangle (in barycentric units) still counts as on its
/// edge; with `inside_only` it must be this far inside.
const EDGE: f64 = 1e-7;
/// Bounding boxes are widened by this (mm) before the cells are looked up.
const SEAM: f64 = 1e-9;
/// Triangles with a smaller projected area (as a determinant, mm²) count as vertical.
const MIN_DET: f64 = 1e-12;

pub struct MeshHeightsJob {
    pub threads: u32,
    pub points: Vec<[f64; 3]>,
    pub triangles: Vec<[u32; 3]>,
    /// Cell centres, ascending. They need not be evenly spaced.
    pub x: Vec<f64>,
    pub y: Vec<f64>,
    pub inside_only: bool,
}

struct Prepared {
    a: [f64; 3],
    v0: [f64; 3],
    v1: [f64; 3],
    det: f64,
    i_from: usize,
    i_to: usize,
    j_from: usize,
    j_to: usize,
}

/// So many cells a band of rows should have to test, to be worth a thread.
const BAND_WORK: usize = 100_000;

/// heights[i * y.len() + j]
pub fn run(job: &MeshHeightsJob) -> Vec<f64> {
    let (n_x, n_y) = (job.x.len(), job.y.len());
    let mut heights = vec![NO_HIT; n_x * n_y];
    if n_x == 0 || n_y == 0 || job.triangles.is_empty() {
        return heights;
    }
    let edge = if job.inside_only { -EDGE } else { EDGE };
    let (x, y) = (&job.x, &job.y);

    let prepared: Vec<Prepared> = job
        .triangles
        .par_iter()
        .with_min_len(8192)
        .filter_map(|t| {
            let (a, b, c) = (
                job.points[t[0] as usize],
                job.points[t[1] as usize],
                job.points[t[2] as usize],
            );
            let v0 = [b[0] - a[0], b[1] - a[1], b[2] - a[2]];
            let v1 = [c[0] - a[0], c[1] - a[1], c[2] - a[2]];
            let det = v0[0] * v1[1] - v1[0] * v0[1];
            let x_min = a[0].min(b[0]).min(c[0]) - SEAM;
            let x_max = a[0].max(b[0]).max(c[0]) + SEAM;
            let y_min = a[1].min(b[1]).min(c[1]) - SEAM;
            let y_max = a[1].max(b[1]).max(c[1]) + SEAM;
            let i_from = x.partition_point(|&v| v < x_min);
            let i_to = x.partition_point(|&v| v <= x_max);
            let j_from = y.partition_point(|&v| v < y_min);
            let j_to = y.partition_point(|&v| v <= y_max);
            if det.abs() <= MIN_DET || i_from >= i_to || j_from >= j_to {
                return None;
            }
            Some(Prepared {
                a,
                v0,
                v1,
                det,
                i_from,
                i_to,
                j_from,
                j_to,
            })
        })
        .collect();

    // Waking a thread costs more than a small share of the work: so many bands that each has
    // about `BAND_WORK` cells to test, but no more than keep all threads busy.
    let work: usize = prepared
        .iter()
        .map(|t| (t.i_to - t.i_from) * (t.j_to - t.j_from) + 4)
        .sum();
    let bands = (work / BAND_WORK).clamp(1, rayon::current_num_threads() * 4);
    let rows_per_band = n_x.div_ceil(bands).max(8);
    heights
        .par_chunks_mut(rows_per_band * n_y)
        .enumerate()
        .for_each(|(band, cells)| {
            let first = band * rows_per_band;
            let last = first + cells.len() / n_y; // one past the band's last row
            for t in &prepared {
                if t.i_to <= first || t.i_from >= last {
                    continue;
                }
                for i in t.i_from.max(first)..t.i_to.min(last) {
                    let px = x[i] - t.a[0];
                    let row = &mut cells[(i - first) * n_y..][..n_y];
                    for j in t.j_from..t.j_to {
                        let py = y[j] - t.a[1];
                        let l1 = (px * t.v1[1] - py * t.v1[0]) / t.det;
                        let l2 = (py * t.v0[0] - px * t.v0[1]) / t.det;
                        if l1 >= -edge && l2 >= -edge && l1 + l2 <= 1.0 + edge {
                            let z = t.a[2] + l1 * t.v0[2] + l2 * t.v1[2];
                            if z > row[j] {
                                row[j] = z;
                            }
                        }
                    }
                }
            }
        });
    heights
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A square from (0, 0) to (2, 2) at z = 5, as two triangles sharing the diagonal.
    fn job(inside_only: bool) -> MeshHeightsJob {
        MeshHeightsJob {
            threads: 1,
            points: vec![
                [0.0, 0.0, 5.0],
                [2.0, 0.0, 5.0],
                [2.0, 2.0, 5.0],
                [0.0, 2.0, 5.0],
            ],
            triangles: vec![[0, 1, 2], [0, 2, 3]],
            x: vec![-1.0, 0.5, 1.0, 3.0],
            y: vec![1.0, 1.5],
            inside_only,
        }
    }

    #[test]
    fn top_of_the_mesh() {
        let z = run(&job(false));
        assert_eq!(z, vec![NO_HIT, NO_HIT, 5.0, 5.0, 5.0, 5.0, NO_HIT, NO_HIT]);
    }

    #[test]
    fn a_centre_on_an_edge_belongs_to_no_triangle_when_inside_only() {
        let z = run(&job(true));
        // (1, 1) lies on the shared diagonal.
        assert_eq!(z[2 * 2], NO_HIT);
        assert_eq!(z[2 * 2 + 1], 5.0);
    }

    #[test]
    fn a_sloped_triangle_gives_its_plane() {
        let job = MeshHeightsJob {
            threads: 1,
            points: vec![[0.0, 0.0, 0.0], [4.0, 0.0, 4.0], [0.0, 4.0, 0.0]],
            triangles: vec![[0, 1, 2]],
            x: vec![1.0],
            y: vec![1.0],
            inside_only: false,
        };
        assert!((run(&job)[0] - 1.0).abs() < 1e-12);
    }
}
