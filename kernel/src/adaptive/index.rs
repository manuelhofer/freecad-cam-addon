//! A grid over the edges of the cleared area, for the one question that the search for a
//! link asks hundreds of times about the same area: does the tool fit here
//! (`Region::is_clear_path`)?
//!
//! The original answers it with a polygon difference of the tool shape and the whole
//! cleared area each time. Most of the answers are far from close: the tool is deep inside
//! the cleared area or its centre is well outside. The grid settles those with two cheap
//! questions – how far is the nearest edge, is this point inside – and says "do not know"
//! for everything within a few units of the limit, which then goes the original's way. So
//! the answers are the same as before, not merely close to them.

use super::geom::{pt, Paths64, Point64};

/// More grid entries per edge than this (long edges across many cells): no grid.
const MAX_ENTRIES_PER_EDGE: usize = 64;

pub struct EdgeGrid {
    edges: Vec<(Point64, Point64)>,
    min_x: i64,
    min_y: i64,
    cell: i64,
    nx: usize,
    ny: usize,
    /// Edges per cell (their bounding boxes), cell (i, j) at `j * nx + i`: `cell_edges`
    /// from `cell_start[c]` to `cell_start[c + 1]`.
    cell_start: Vec<u32>,
    cell_edges: Vec<u32>,
    /// Edges per horizontal band, for the inside test.
    row_start: Vec<u32>,
    row_edges: Vec<u32>,
}

/// The edge nearest to a segment.
#[derive(Clone, Copy)]
pub struct Nearest {
    pub dist: f64,
    /// The point of the edge that is nearest, and the edge.
    pub point: (f64, f64),
    pub edge: (Point64, Point64),
}

fn point_segment(px: f64, py: f64, a: Point64, b: Point64) -> (f64, (f64, f64)) {
    let (ax, ay, bx, by) = (a.x as f64, a.y as f64, b.x as f64, b.y as f64);
    let (dx, dy) = (bx - ax, by - ay);
    let len2 = dx * dx + dy * dy;
    let t = if len2 == 0.0 {
        0.0
    } else {
        (((px - ax) * dx + (py - ay) * dy) / len2).clamp(0.0, 1.0)
    };
    let (qx, qy) = (ax + t * dx, ay + t * dy);
    (((px - qx).powi(2) + (py - qy).powi(2)).sqrt(), (qx, qy))
}

/// Distance of a point from the segment (a, b).
pub fn point_segment_distance(p: Point64, a: Point64, b: Point64) -> f64 {
    point_segment(p.x as f64, p.y as f64, a, b).0
}

fn orientation(a: Point64, b: Point64, c: Point64) -> i128 {
    (b.x - a.x) as i128 * (c.y - a.y) as i128 - (b.y - a.y) as i128 * (c.x - a.x) as i128
}

/// Distance of the segments (a, b) and (c, d), and the point of (c, d) where it is reached.
fn segment_segment(a: Point64, b: Point64, c: Point64, d: Point64) -> (f64, (f64, f64)) {
    let (o1, o2, o3, o4) = (
        orientation(a, b, c),
        orientation(a, b, d),
        orientation(c, d, a),
        orientation(c, d, b),
    );
    if (o1 > 0) != (o2 > 0) && o1 != 0 && o2 != 0 && (o3 > 0) != (o4 > 0) && o3 != 0 && o4 != 0 {
        // they cross: the crossing point is not needed, any point of (c, d) at distance 0 does
        let t = o1 as f64 / (o1 - o2) as f64;
        return (
            0.0,
            (
                c.x as f64 + t * (d.x - c.x) as f64,
                c.y as f64 + t * (d.y - c.y) as f64,
            ),
        );
    }
    let mut best = point_segment(a.x as f64, a.y as f64, c, d);
    let other = point_segment(b.x as f64, b.y as f64, c, d);
    if other.0 < best.0 {
        best = other;
    }
    for p in [c, d] {
        let (dist, _) = point_segment(p.x as f64, p.y as f64, a, b);
        if dist < best.0 {
            best = (dist, (p.x as f64, p.y as f64));
        }
    }
    best
}

impl EdgeGrid {
    /// `None` when a grid would not pay (no edges, or edges so long that the grid would be
    /// large); the caller then asks the polygons as before.
    pub fn new(paths: &Paths64, cell_wanted: i64) -> Option<EdgeGrid> {
        let mut edges = Vec::new();
        for path in paths {
            for i in 0..path.len() {
                let (a, b) = (path[i], path[(i + 1) % path.len()]);
                if a != b {
                    edges.push((pt(a.x, a.y), pt(b.x, b.y)));
                }
            }
        }
        if edges.is_empty() || edges.len() > u32::MAX as usize / 2 {
            return None;
        }
        let (mut min_x, mut min_y, mut max_x, mut max_y) = (i64::MAX, i64::MAX, i64::MIN, i64::MIN);
        for (a, b) in &edges {
            min_x = min_x.min(a.x).min(b.x);
            min_y = min_y.min(a.y).min(b.y);
            max_x = max_x.max(a.x).max(b.x);
            max_y = max_y.max(a.y).max(b.y);
        }
        let mut cell = cell_wanted.max(16);
        let dims = |cell: i64| {
            (
                ((max_x - min_x) / cell + 1) as usize,
                ((max_y - min_y) / cell + 1) as usize,
            )
        };
        let (mut nx, mut ny) = dims(cell);
        while nx.saturating_mul(ny) > 4 * edges.len() + 1024 {
            cell *= 2;
            (nx, ny) = dims(cell);
        }
        let mut grid = EdgeGrid {
            edges,
            min_x,
            min_y,
            cell,
            nx,
            ny,
            cell_start: Vec::new(),
            cell_edges: Vec::new(),
            row_start: Vec::new(),
            row_edges: Vec::new(),
        };
        // count, then fill (two passes over the edges, no list per cell)
        let mut cell_count = vec![0u32; nx * ny + 1];
        let mut row_count = vec![0u32; ny + 1];
        let mut entries = 0usize;
        for &(a, b) in &grid.edges {
            let (i0, i1, j0, j1) =
                grid.cells_of(a.x.min(b.x), a.x.max(b.x), a.y.min(b.y), a.y.max(b.y));
            entries += (i1 - i0 + 1) * (j1 - j0 + 1);
            for j in j0..=j1 {
                row_count[j + 1] += 1;
                for i in i0..=i1 {
                    cell_count[j * nx + i + 1] += 1;
                }
            }
        }
        if entries > MAX_ENTRIES_PER_EDGE * grid.edges.len() + 4096 {
            return None;
        }
        for k in 1..cell_count.len() {
            cell_count[k] += cell_count[k - 1];
        }
        for k in 1..row_count.len() {
            row_count[k] += row_count[k - 1];
        }
        let mut cell_edges = vec![0u32; cell_count[nx * ny] as usize];
        let mut row_edges = vec![0u32; row_count[ny] as usize];
        let mut cell_at = cell_count.clone();
        let mut row_at = row_count.clone();
        for (index, &(a, b)) in grid.edges.iter().enumerate() {
            let (i0, i1, j0, j1) =
                grid.cells_of(a.x.min(b.x), a.x.max(b.x), a.y.min(b.y), a.y.max(b.y));
            for j in j0..=j1 {
                row_edges[row_at[j] as usize] = index as u32;
                row_at[j] += 1;
                for i in i0..=i1 {
                    let c = j * nx + i;
                    cell_edges[cell_at[c] as usize] = index as u32;
                    cell_at[c] += 1;
                }
            }
        }
        grid.cell_start = cell_count;
        grid.cell_edges = cell_edges;
        grid.row_start = row_count;
        grid.row_edges = row_edges;
        Some(grid)
    }

    /// The cells that a box touches, cut to the grid: (i0, i1, j0, j1), inclusive.
    fn cells_of(&self, x0: i64, x1: i64, y0: i64, y1: i64) -> (usize, usize, usize, usize) {
        let clamp = |v: i64, origin: i64, n: usize| -> usize {
            (v.saturating_sub(origin).div_euclid(self.cell)).clamp(0, n as i64 - 1) as usize
        };
        (
            clamp(x0, self.min_x, self.nx),
            clamp(x1, self.min_x, self.nx),
            clamp(y0, self.min_y, self.ny),
            clamp(y1, self.min_y, self.ny),
        )
    }

    /// The edge nearest to the segment (a, b), looking no further than `reach`: `None`
    /// when every edge is further away than that.
    pub fn nearest(&self, a: Point64, b: Point64, reach: f64) -> Option<Nearest> {
        let grow = reach.ceil() as i64 + 1;
        let (x0, x1) = (
            a.x.min(b.x).saturating_sub(grow),
            a.x.max(b.x).saturating_add(grow),
        );
        let (y0, y1) = (
            a.y.min(b.y).saturating_sub(grow),
            a.y.max(b.y).saturating_add(grow),
        );
        let max_x = self.min_x + self.cell * self.nx as i64;
        let max_y = self.min_y + self.cell * self.ny as i64;
        if x1 < self.min_x || y1 < self.min_y || x0 > max_x || y0 > max_y {
            return None;
        }
        let (i0, i1, j0, j1) = self.cells_of(x0, x1, y0, y1);
        let mut best: Option<Nearest> = None;
        for j in j0..=j1 {
            for i in i0..=i1 {
                let c = j * self.nx + i;
                for &index in
                    &self.cell_edges[self.cell_start[c] as usize..self.cell_start[c + 1] as usize]
                {
                    let edge = self.edges[index as usize];
                    let (dist, point) = segment_segment(a, b, edge.0, edge.1);
                    if dist <= reach && best.is_none_or(|n| dist < n.dist) {
                        best = Some(Nearest { dist, point, edge });
                    }
                }
            }
        }
        best
    }

    /// Whether a point is inside the polygons, by the even-odd rule. For a point on an
    /// edge the answer is one or the other; the callers only ask for points that are
    /// units away from every edge.
    pub fn contains(&self, p: Point64) -> bool {
        if p.y < self.min_y || p.y >= self.min_y + self.cell * self.ny as i64 {
            return false;
        }
        let j = ((p.y - self.min_y) / self.cell) as usize;
        let mut inside = false;
        for &index in &self.row_edges[self.row_start[j] as usize..self.row_start[j + 1] as usize] {
            let (a, b) = self.edges[index as usize];
            if (a.y > p.y) != (b.y > p.y) {
                // does the edge pass on the right of the point? Exact: the sign of a product.
                let side = orientation(a, b, p);
                if (side > 0) == (b.y > a.y) && side != 0 {
                    inside = !inside;
                }
            }
        }
        inside
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn ring() -> Paths64 {
        // a square 0…1000 with a square hole 400…600 (hole wound the other way)
        vec![
            vec![pt(0, 0), pt(1000, 0), pt(1000, 1000), pt(0, 1000)],
            vec![pt(400, 400), pt(400, 600), pt(600, 600), pt(600, 400)],
        ]
    }

    #[test]
    fn inside_and_nearest_on_a_ring() {
        for cell in [16, 100, 5000] {
            let grid = EdgeGrid::new(&ring(), cell).unwrap();
            assert!(grid.contains(pt(100, 100)));
            assert!(grid.contains(pt(900, 500)));
            assert!(!grid.contains(pt(500, 500)), "in the hole");
            assert!(!grid.contains(pt(-5, 500)));
            assert!(!grid.contains(pt(1005, 500)));
            assert!(!grid.contains(pt(500, 1200)));
            assert!(!grid.contains(pt(500, -1)));
            let n = grid.nearest(pt(200, 500), pt(200, 500), 300.0).unwrap();
            assert!((n.dist - 200.0).abs() < 1e-9);
            assert!((n.point.0 - 0.0).abs() < 1e-9 && (n.point.1 - 500.0).abs() < 1e-9);
            // a segment towards the hole: nearest is the hole's left side
            let n = grid.nearest(pt(200, 500), pt(350, 500), 300.0).unwrap();
            assert!((n.dist - 50.0).abs() < 1e-9);
            assert_eq!(n.point, (400.0, 500.0));
            // crossing an edge: distance 0
            let n = grid.nearest(pt(350, 500), pt(450, 500), 10.0).unwrap();
            assert_eq!(n.dist, 0.0);
            // nothing within reach
            assert!(grid.nearest(pt(200, 200), pt(200, 200), 150.0).is_none());
            assert!(grid
                .nearest(pt(5000, 5000), pt(5000, 5000), 100.0)
                .is_none());
        }
    }

    #[test]
    fn agrees_with_brute_force() {
        // a jagged polygon; every answer against a search over all edges
        let n = 97;
        let path: Vec<Point64> = (0..n)
            .map(|i| {
                let a = i as f64 / n as f64 * std::f64::consts::TAU;
                let r = 3000.0 + 1200.0 * (7.0 * a).sin() + 300.0 * (i % 3) as f64;
                pt((5000.0 + r * a.cos()) as i64, (4000.0 + r * a.sin()) as i64)
            })
            .collect();
        let paths = vec![path.clone()];
        let grid = EdgeGrid::new(&paths, 200).unwrap();
        let mut state = 12345u64;
        let mut next = || {
            state = state
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            ((state >> 33) % 11000) as i64 - 500
        };
        for _ in 0..2000 {
            let (a, b) = (pt(next(), next()), pt(next(), next()));
            let b = if a.x % 3 == 0 {
                a
            } else {
                pt(a.x + (b.x % 700) - 350, a.y + (b.y % 700) - 350)
            };
            let mut brute = f64::MAX;
            for i in 0..n {
                brute = brute.min(segment_segment(a, b, path[i], path[(i + 1) % n]).0);
            }
            match grid.nearest(a, b, 900.0) {
                Some(found) => assert_eq!(found.dist, brute),
                None => assert!(brute > 900.0, "{brute}"),
            }
            let inside = clipper2_rs::point_in_polygon(a, &path);
            if inside != clipper2_rs::PointInPolygonResult::IsOn {
                assert_eq!(
                    grid.contains(a),
                    inside == clipper2_rs::PointInPolygonResult::IsInside
                );
            }
        }
    }
}
