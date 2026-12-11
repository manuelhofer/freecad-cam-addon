//! Closed, watertight triangle mesh from a 2D heightfield grid (`fertigteil.netz_aus_hoehen`).
//!
//! Each grid corner `(k, l)` touches at most 4 cells plus the bottom plane `bottom`, so it has
//! at most 5 distinct Z levels. Storing those levels in a fixed-size stack array per corner
//! eliminates all hash maps and lets vertex placement and triangle emission run lock-free across
//! all CPU cores with rayon.

use rayon::prelude::*;

pub struct HeightMeshJob {
    pub threads: u32,
    pub x: Vec<f64>,
    pub y: Vec<f64>,
    pub heights: Vec<f64>, // row-major n * m
    pub bottom: f64,
    pub eps: f64,
}

pub struct HeightMeshResult {
    /// Flat `[x0, y0, z0, x1, y1, z1, ...]` coordinates (`3 * n_points`).
    pub points: Vec<f64>,
    /// Flat `[a0, b0, c0, a1, b1, c1, ...]` triangle indices (`3 * n_tris`).
    pub triangles: Vec<i64>,
}

#[derive(Clone, Copy)]
struct Corner {
    count: u8,
    keys: [i64; 5],
    zs: [f64; 5],
}

impl Corner {
    const EMPTY: Self = Self {
        count: 0,
        keys: [0; 5],
        zs: [0.0; 5],
    };

    #[inline]
    fn insert(&mut self, key: i64, z: f64) {
        let n = self.count as usize;
        for i in 0..n {
            if self.keys[i] == key {
                return;
            }
            if self.keys[i] > key {
                // Shift right to keep sorted ascending.
                for s in (i..n).rev() {
                    self.keys[s + 1] = self.keys[s];
                    self.zs[s + 1] = self.zs[s];
                }
                self.keys[i] = key;
                self.zs[i] = z;
                self.count += 1;
                return;
            }
        }
        self.keys[n] = key;
        self.zs[n] = z;
        self.count += 1;
    }

    #[inline]
    fn find_key(&self, key: i64) -> usize {
        for (i, &k) in self.keys.iter().enumerate().take(self.count as usize) {
            if k == key {
                return i;
            }
        }
        0
    }
}

#[inline]
fn z_key(z: f64) -> i64 {
    (z * 1e6).round() as i64
}

pub fn run(job: &HeightMeshJob) -> HeightMeshResult {
    let n = job.x.len();
    let m = job.y.len();
    if n == 0 || m == 0 || job.heights.len() != n * m {
        return HeightMeshResult {
            points: Vec::new(),
            triangles: Vec::new(),
        };
    }

    let bottom = job.bottom;
    let eps = job.eps;
    let bottom_key = z_key(bottom);

    let sx = if n > 1 { job.x[1] - job.x[0] } else { 1.0 };
    let sy = if m > 1 { job.y[1] - job.y[0] } else { 1.0 };
    let x0 = job.x[0] - 0.5 * sx;
    let y0 = job.y[0] - 0.5 * sy;

    // Precompute material flag & clamped height per cell.
    let mut material = vec![0u8; n * m];
    let mut cell_h = vec![bottom; n * m];
    let mut any_material = false;
    for idx in 0..(n * m) {
        let z = job.heights[idx];
        if z.is_finite() && z > bottom + eps {
            material[idx] = 1;
            cell_h[idx] = z;
            any_material = true;
        }
    }
    if !any_material {
        return HeightMeshResult {
            points: Vec::new(),
            triangles: Vec::new(),
        };
    }

    let cols = m + 1;
    let rows = n + 1;

    // Pass 1: Build per-corner sorted unique height stacks in parallel over corner rows.
    let mut corners = vec![Corner::EMPTY; rows * cols];
    corners
        .par_chunks_mut(cols)
        .enumerate()
        .for_each(|(k, row)| {
            for (l, corner) in row.iter_mut().enumerate() {
                let mut touches_mat = false;
                let mut c = Corner::EMPTY;
                for di in 0..2usize {
                    let i_opt = if di == 0 { k.checked_sub(1) } else { Some(k) };
                    let Some(i) = i_opt else { continue };
                    if i >= n {
                        continue;
                    }
                    for dj in 0..2usize {
                        let j_opt = if dj == 0 { l.checked_sub(1) } else { Some(l) };
                        let Some(j) = j_opt else { continue };
                        if j >= m {
                            continue;
                        }
                        let idx = i * m + j;
                        if material[idx] != 0 {
                            touches_mat = true;
                            let z = cell_h[idx];
                            c.insert(z_key(z), z);
                        }
                    }
                }
                if touches_mat {
                    c.insert(bottom_key, bottom);
                    *corner = c;
                }
            }
        });

    // Prefix sum corner vertex counts -> global vertex offsets.
    let mut corner_base = vec![0i64; rows * cols];
    let mut row_pt_offsets = vec![0usize; rows + 1];
    let mut total_pts: usize = 0;
    for (k, row_off) in row_pt_offsets.iter_mut().enumerate().take(rows) {
        *row_off = total_pts;
        let row_start = k * cols;
        for l in 0..cols {
            let idx = row_start + l;
            corner_base[idx] = total_pts as i64;
            total_pts += corners[idx].count as usize;
        }
    }
    row_pt_offsets[rows] = total_pts;

    // Pass 2: Fill points array in parallel by row.
    let row_points: Vec<Vec<f64>> = (0..rows)
        .into_par_iter()
        .map(|k| {
            let count = row_pt_offsets[k + 1] - row_pt_offsets[k];
            let mut buf = Vec::with_capacity(count * 3);
            let xk = x0 + sx * (k as f64);
            let row_start = k * cols;
            for l in 0..cols {
                let c = &corners[row_start + l];
                let cnt = c.count as usize;
                if cnt == 0 {
                    continue;
                }
                let yl = y0 + sy * (l as f64);
                for &z in c.zs.iter().take(cnt) {
                    buf.push(xk);
                    buf.push(yl);
                    buf.push(z);
                }
            }
            buf
        })
        .collect();

    let mut points = Vec::with_capacity(total_pts * 3);
    for rp in row_points {
        points.extend_from_slice(&rp);
    }

    // Pass 3: Emit top/bottom caps and X/Y vertical walls in parallel over i in 0..=n.
    let emit_wall = |out: &mut Vec<i64>,
                     c1_idx: usize,
                     c2_idx: usize,
                     tief: f64,
                     hoch: f64,
                     innen_links: bool| {
        let c1 = &corners[c1_idx];
        let c2 = &corners[c2_idx];
        let b1 = corner_base[c1_idx];
        let b2 = corner_base[c2_idx];

        // The levels of a corner as the addon compares them: rounded to 1e-6 (the key), the
        // bottom as it is. Heights that count as equal (closer than 1e-6) then tie in the
        // ladder below and the rung goes to the left corner, as in `fertigteil.netz_aus_hoehen`
        // – with the stored, unrounded heights the two built different (equally valid)
        // triangles there.
        let level = |key: i64| {
            if key == bottom_key {
                bottom
            } else {
                key as f64 / 1e6
            }
        };

        let mut lz = [0.0f64; 5];
        let mut li = [0i64; 5];
        let mut ln = 0usize;
        for (p, &key) in c1.keys.iter().enumerate().take(c1.count as usize) {
            let z = level(key);
            if z >= tief - eps && z <= hoch + eps {
                lz[ln] = z;
                li[ln] = b1 + p as i64;
                ln += 1;
            }
        }

        let mut rz = [0.0f64; 5];
        let mut ri = [0i64; 5];
        let mut rn = 0usize;
        for (p, &key) in c2.keys.iter().enumerate().take(c2.count as usize) {
            let z = level(key);
            if z >= tief - eps && z <= hoch + eps {
                rz[rn] = z;
                ri[rn] = b2 + p as i64;
                rn += 1;
            }
        }

        let mut a = 0usize;
        let mut b = 0usize;
        while a + 1 < ln || b + 1 < rn {
            let (p, q, r) = if b + 1 >= rn || (a + 1 < ln && lz[a + 1] <= rz[b + 1]) {
                let tri = (li[a], ri[b], li[a + 1]);
                a += 1;
                tri
            } else {
                let tri = (li[a], ri[b], ri[b + 1]);
                b += 1;
                tri
            };
            if innen_links {
                out.push(p);
                out.push(q);
                out.push(r);
            } else {
                out.push(p);
                out.push(r);
                out.push(q);
            }
        }
    };

    let row_tris: Vec<Vec<i64>> = (0..rows)
        .into_par_iter()
        .map(|i| {
            let mut out = Vec::new();
            let hoehe_bei = |ci: isize, cj: isize| -> f64 {
                if ci >= 0 && (ci as usize) < n && cj >= 0 && (cj as usize) < m {
                    cell_h[(ci as usize) * m + (cj as usize)]
                } else {
                    bottom
                }
            };

            if i < n {
                // Top and bottom caps for material cells in row i.
                for j in 0..m {
                    let cell_idx = i * m + j;
                    if material[cell_idx] == 0 {
                        continue;
                    }
                    let z = cell_h[cell_idx];
                    let zk = z_key(z);
                    let c00 = i * cols + j;
                    let c10 = (i + 1) * cols + j;
                    let c11 = (i + 1) * cols + (j + 1);
                    let c01 = i * cols + (j + 1);

                    let a = corner_base[c00] + corners[c00].find_key(zk) as i64;
                    let b = corner_base[c10] + corners[c10].find_key(zk) as i64;
                    let c = corner_base[c11] + corners[c11].find_key(zk) as i64;
                    let d = corner_base[c01] + corners[c01].find_key(zk) as i64;
                    out.extend_from_slice(&[a, b, c, a, c, d]);

                    let a0 = corner_base[c00] + corners[c00].find_key(bottom_key) as i64;
                    let b0 = corner_base[c10] + corners[c10].find_key(bottom_key) as i64;
                    let c0 = corner_base[c11] + corners[c11].find_key(bottom_key) as i64;
                    let d0 = corner_base[c01] + corners[c01].find_key(bottom_key) as i64;
                    out.extend_from_slice(&[a0, c0, b0, a0, d0, c0]);
                }

                // Y-walls for row i (between j-1 and j, for j in 0..=m).
                for j in 0..=m {
                    let vorne = hoehe_bei(i as isize, j as isize - 1);
                    let hinten = hoehe_bei(i as isize, j as isize);
                    if (vorne - hinten).abs() <= eps {
                        continue;
                    }
                    let tief = vorne.min(hinten);
                    let hoch = vorne.max(hinten);
                    emit_wall(
                        &mut out,
                        i * cols + j,
                        (i + 1) * cols + j,
                        tief,
                        hoch,
                        hinten > vorne,
                    );
                }
            }

            // X-walls at column i (between i-1 and i, for j in 0..m).
            for j in 0..m {
                let links = hoehe_bei(i as isize - 1, j as isize);
                let rechts = hoehe_bei(i as isize, j as isize);
                if (links - rechts).abs() <= eps {
                    continue;
                }
                let tief = links.min(rechts);
                let hoch = links.max(rechts);
                emit_wall(
                    &mut out,
                    i * cols + j,
                    i * cols + (j + 1),
                    tief,
                    hoch,
                    links > rechts,
                );
            }

            out
        })
        .collect();

    let total_tri_indices: usize = row_tris.iter().map(|v| v.len()).sum();
    let mut triangles = Vec::with_capacity(total_tri_indices);
    for rt in row_tris {
        triangles.extend_from_slice(&rt);
    }

    HeightMeshResult { points, triangles }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn single_cell_is_closed_box_volume() {
        let job = HeightMeshJob {
            threads: 0,
            x: vec![0.5],
            y: vec![0.5],
            heights: vec![3.0],
            bottom: 0.0,
            eps: 1e-6,
        };
        let res = run(&job);
        assert_eq!(res.points.len(), 8 * 3);
        assert_eq!(res.triangles.len(), 12 * 3);
        // Signed volume of closed mesh = 1 * 1 * 3 = 3.0.
        let mut vol6 = 0.0;
        for tri in res.triangles.chunks_exact(3) {
            let p = |idx: i64| {
                let k = (idx as usize) * 3;
                [res.points[k], res.points[k + 1], res.points[k + 2]]
            };
            let a = p(tri[0]);
            let b = p(tri[1]);
            let c = p(tri[2]);
            let cx = b[1] * c[2] - b[2] * c[1];
            let cy = b[2] * c[0] - b[0] * c[2];
            let cz = b[0] * c[1] - b[1] * c[0];
            vol6 += a[0] * cx + a[1] * cy + a[2] * cz;
        }
        assert!((vol6 / 6.0 - 3.0).abs() < 1e-9);
    }

    #[test]
    fn empty_field_returns_empty_mesh() {
        let job = HeightMeshJob {
            threads: 0,
            x: vec![0.5, 1.5],
            y: vec![0.5, 1.5],
            heights: vec![f64::NEG_INFINITY; 4],
            bottom: 0.0,
            eps: 1e-6,
        };
        let res = run(&job);
        assert!(res.points.is_empty());
        assert!(res.triangles.is_empty());
    }
}
