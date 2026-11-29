//! Sections of a triangle mesh with planes: for each plane, the segments where it cuts
//! the mesh, in the plane's own 2D coordinates.
//!
//! A plane is given by a point on it, its normal and two axes in it (`u`, `v`); a point
//! p of the plane has the coordinates (u·(p − origin), v·(p − origin)). Every triangle
//! whose corners lie on both sides of the plane contributes one segment between the two
//! points where its edges cross it. A corner exactly on the plane counts as above it, so
//! every crossing triangle gives exactly one segment and neighbouring triangles agree on
//! their shared crossing point – the segments of a closed mesh join up into closed loops.
//! A triangle lying in the plane gives nothing.
//!
//! The segments are not chained; a caller that needs polylines joins them by their equal
//! end points. Uses in the addon: the thread recognition cuts the part with planes
//! through the rotary axis (`rundgewinde.schnitte`); a waterline would cut it with
//! horizontal planes.
//!
//! Parallel: planes are independent; each thread takes its share of planes and builds
//! its own list of segments.

use rayon::prelude::*;

pub struct SectionJob {
    pub threads: u32,
    pub points: Vec<[f64; 3]>,
    pub triangles: Vec<[u32; 3]>,
    /// Planes as (origin 3, normal 3, u axis 3, v axis 3).
    pub planes: Vec<[f64; 12]>,
}

/// Segments as (plane index, u0, v0, u1, v1).
pub fn run(job: &SectionJob) -> Vec<[f64; 5]> {
    let per_plane: Vec<Vec<[f64; 5]>> = job
        .planes
        .par_iter()
        .enumerate()
        .map(|(index, plane)| cut(job, index, plane))
        .collect();
    per_plane.into_iter().flatten().collect()
}

fn cut(job: &SectionJob, index: usize, plane: &[f64; 12]) -> Vec<[f64; 5]> {
    let origin = [plane[0], plane[1], plane[2]];
    let normal = [plane[3], plane[4], plane[5]];
    let axis_u = [plane[6], plane[7], plane[8]];
    let axis_v = [plane[9], plane[10], plane[11]];
    let rel = |p: [f64; 3]| [p[0] - origin[0], p[1] - origin[1], p[2] - origin[2]];
    let dot = |a: [f64; 3], b: [f64; 3]| a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    // Signed distance of every point once.
    let height: Vec<f64> = job.points.iter().map(|&p| dot(rel(p), normal)).collect();
    let mut segments = Vec::new();
    for t in &job.triangles {
        let h = t.map(|i| height[i as usize]);
        let above = h.map(|x| x >= 0.0);
        if above[0] == above[1] && above[1] == above[2] {
            continue;
        }
        let mut ends = [[0.0; 2]; 2];
        let mut found = 0;
        for (i, j) in [(0, 1), (1, 2), (2, 0)] {
            if above[i] != above[j] && found < 2 {
                let (pi, pj) = (job.points[t[i] as usize], job.points[t[j] as usize]);
                let s = h[i] / (h[i] - h[j]);
                let p = [
                    pi[0] + s * (pj[0] - pi[0]),
                    pi[1] + s * (pj[1] - pi[1]),
                    pi[2] + s * (pj[2] - pi[2]),
                ];
                ends[found] = [dot(rel(p), axis_u), dot(rel(p), axis_v)];
                found += 1;
            }
        }
        if found == 2 {
            segments.push([index as f64, ends[0][0], ends[0][1], ends[1][0], ends[1][1]]);
        }
    }
    segments
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A unit cube cut by the plane z = 0.5: a square loop of 8 segments (two per side).
    #[test]
    fn cube_gives_a_closed_square() {
        let points = vec![
            [0.0, 0.0, 0.0],
            [1.0, 0.0, 0.0],
            [1.0, 1.0, 0.0],
            [0.0, 1.0, 0.0],
            [0.0, 0.0, 1.0],
            [1.0, 0.0, 1.0],
            [1.0, 1.0, 1.0],
            [0.0, 1.0, 1.0],
        ];
        let triangles = vec![
            [0, 1, 5],
            [0, 5, 4],
            [1, 2, 6],
            [1, 6, 5],
            [2, 3, 7],
            [2, 7, 6],
            [3, 0, 4],
            [3, 4, 7],
            [0, 2, 1],
            [0, 3, 2],
            [4, 5, 6],
            [4, 6, 7],
        ];
        let job = SectionJob {
            threads: 1,
            points,
            triangles,
            planes: vec![[0.0, 0.0, 0.5, 0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0]],
        };
        let segments = run(&job);
        assert_eq!(segments.len(), 8);
        let length: f64 = segments
            .iter()
            .map(|s| (s[3] - s[1]).hypot(s[4] - s[2]))
            .sum();
        assert!((length - 4.0).abs() < 1e-12, "{length}");
        for s in &segments {
            for (u, v) in [(s[1], s[2]), (s[3], s[4])] {
                let on_side = [u, v]
                    .iter()
                    .any(|&c| c.abs() < 1e-12 || (c - 1.0).abs() < 1e-12);
                assert!(on_side, "({u}, {v}) not on the square");
            }
        }
    }
}
