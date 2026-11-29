//! C interface. Declared for C and C++ in `include/cam_kernel.h`.
//!
//! Rules of this interface:
//! * plain C types and caller-owned buffers only – the library never hands out memory
//!   that the caller would have to free
//! * every function returns a status code; 0 is success
//! * a panic inside the library never crosses into the caller: it becomes
//!   `CAM_KERNEL_INTERNAL`

use crate::capsules::{self, CapsulesJob};
use crate::coverage::{self, CoverageJob};
use crate::dropcutter::{self, DropCutterJob};
use crate::poses::{self, PosesJob};
use crate::profile::{Profile, Segment};
use crate::raster::{self, MeshHeightsJob};
use crate::section::{self, SectionJob};
use crate::stock::{HeightField, Move};
use crate::sweep::{self, SweepJob};
use crate::voxelbar::{self, VoxelBarJob};
use std::os::raw::c_char;

pub const CAM_KERNEL_OK: i32 = 0;
pub const CAM_KERNEL_BAD_ARGUMENT: i32 = 1;
pub const CAM_KERNEL_INTERNAL: i32 = 2;

/// Version as a NUL-terminated string that lives as long as the library.
#[no_mangle]
pub extern "C" fn cam_kernel_version() -> *const c_char {
    concat!(env!("CARGO_PKG_VERSION"), "\0").as_ptr() as *const c_char
}

/// Drop cutter over a triangle mesh.
///
/// * `points`: `3 * n_points` doubles (x, y, z)
/// * `triangles`: `3 * n_triangles` point indices
/// * `rows`: `n_rows` positions of the lines across
/// * `segments`: `8 * n_segments` doubles describing the tool profile from the tip
///   outwards: kind (0 flat, 1 line, 2 arc), rho_from, rho_to, z_from, z_to,
///   centre_rho, centre_z, radius
/// * `out`: `count * n_rows` doubles, filled as `out[k * n_rows + j]` (station k on
///   line j); `-inf` where the tool touches nothing
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
pub unsafe extern "C" fn cam_kernel_drop_cutter(
    points: *const f64,
    n_points: usize,
    triangles: *const u32,
    n_triangles: usize,
    rows: *const f64,
    n_rows: usize,
    u0: f64,
    step: f64,
    count: usize,
    along_x: i32,
    segments: *const f64,
    n_segments: usize,
    threads: u32,
    out: *mut f64,
) -> i32 {
    if points.is_null()
        || triangles.is_null()
        || rows.is_null()
        || segments.is_null()
        || out.is_null()
    {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    crate::service::threads(threads);
    let result = std::panic::catch_unwind(|| {
        let points = std::slice::from_raw_parts(points, n_points * 3);
        let triangles = std::slice::from_raw_parts(triangles, n_triangles * 3);
        let rows = std::slice::from_raw_parts(rows, n_rows);
        let segments = std::slice::from_raw_parts(segments, n_segments * 8);
        if triangles.iter().any(|&i| i as usize >= n_points) || !(step > 0.0) || !u0.is_finite() {
            return Err(());
        }
        let pieces: Vec<Segment> = segments
            .chunks_exact(8)
            .map(Segment::from_wire)
            .collect::<Result<_, _>>()
            .map_err(|_| ())?;
        let job = DropCutterJob {
            threads,
            along_x: along_x != 0,
            points: points.chunks_exact(3).map(|c| [c[0], c[1], c[2]]).collect(),
            triangles: triangles
                .chunks_exact(3)
                .map(|c| [c[0], c[1], c[2]])
                .collect(),
            rows: rows.to_vec(),
            count,
            u0,
            step,
            profile: Profile::new(pieces).map_err(|_| ())?,
        };
        Ok(dropcutter::run(&job))
    });
    match result {
        Ok(Ok(heights)) => {
            std::slice::from_raw_parts_mut(out, count * n_rows).copy_from_slice(&heights);
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// Cuts stock (a height field seen from above) along straight moves of the tool tip.
///
/// * `x`, `y`: `n_x` and `n_y` cell centres, `step` apart
/// * `heights`: `n_x * n_y` doubles, `heights[i * n_y + j]`; changed in place;
///   `-inf` = no stock in that cell
/// * `moves`: `6 * n_moves` doubles (from x, y, z, to x, y, z)
/// * `substep`: largest distance between two pressed tool positions
/// * `segments`: the tool profile as in `cam_kernel_drop_cutter`; kind 3 (hollow) is
///   allowed here
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
pub unsafe extern "C" fn cam_kernel_stock_cut(
    x: *const f64,
    n_x: usize,
    y: *const f64,
    n_y: usize,
    step: f64,
    heights: *mut f64,
    moves: *const f64,
    n_moves: usize,
    substep: f64,
    segments: *const f64,
    n_segments: usize,
) -> i32 {
    if x.is_null() || y.is_null() || heights.is_null() || moves.is_null() || segments.is_null() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    if !(step > 0.0) || !(substep > 0.0) {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    let result = std::panic::catch_unwind(|| {
        let pieces: Vec<Segment> = std::slice::from_raw_parts(segments, n_segments * 8)
            .chunks_exact(8)
            .map(Segment::from_wire)
            .collect::<Result<_, _>>()
            .map_err(|_| ())?;
        let profile = Profile::new(pieces).map_err(|_| ())?;
        let moves: Vec<Move> = std::slice::from_raw_parts(moves, n_moves * 6)
            .chunks_exact(6)
            .map(|c| Move {
                from: [c[0], c[1], c[2]],
                to: [c[3], c[4], c[5]],
            })
            .collect();
        let cells = std::slice::from_raw_parts_mut(heights, n_x * n_y);
        let mut field = HeightField {
            x: std::slice::from_raw_parts(x, n_x).to_vec(),
            y: std::slice::from_raw_parts(y, n_y).to_vec(),
            step,
            heights: cells.to_vec(),
        };
        field.cut(&moves, &profile, substep);
        cells.copy_from_slice(&field.heights);
        Ok::<(), ()>(())
    });
    match result {
        Ok(Ok(())) => CAM_KERNEL_OK,
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// Heights of a triangle mesh on a grid: the top of the mesh above every cell centre.
///
/// * `points`, `triangles`: the mesh as in `cam_kernel_drop_cutter`
/// * `x`, `y`: `n_x` and `n_y` cell centres, ascending
/// * `inside_only`: non-zero – a centre exactly on an edge counts for no triangle
/// * `out`: `n_x * n_y` doubles, `out[i * n_y + j]`; `-inf` where no triangle is above
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
pub unsafe extern "C" fn cam_kernel_mesh_heights(
    points: *const f64,
    n_points: usize,
    triangles: *const u32,
    n_triangles: usize,
    x: *const f64,
    n_x: usize,
    y: *const f64,
    n_y: usize,
    inside_only: i32,
    threads: u32,
    out: *mut f64,
) -> i32 {
    if points.is_null() || triangles.is_null() || x.is_null() || y.is_null() || out.is_null() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    crate::service::threads(threads);
    let result = std::panic::catch_unwind(|| {
        let points = std::slice::from_raw_parts(points, n_points * 3);
        let triangles = std::slice::from_raw_parts(triangles, n_triangles * 3);
        if triangles.iter().any(|&i| i as usize >= n_points) {
            return Err(());
        }
        let job = MeshHeightsJob {
            threads,
            points: points.chunks_exact(3).map(|c| [c[0], c[1], c[2]]).collect(),
            triangles: triangles
                .chunks_exact(3)
                .map(|c| [c[0], c[1], c[2]])
                .collect(),
            x: std::slice::from_raw_parts(x, n_x).to_vec(),
            y: std::slice::from_raw_parts(y, n_y).to_vec(),
            inside_only: inside_only != 0,
        };
        Ok(raster::run(&job))
    });
    match result {
        Ok(Ok(heights)) => {
            std::slice::from_raw_parts_mut(out, n_x * n_y).copy_from_slice(&heights);
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// Drop cutter for free tool poses around a rotary axis.
///
/// * `points`: `3 * n_points` doubles (a, u, v) – along the rotary axis and across it
/// * `triangles`: `3 * n_triangles` point indices
/// * `poses`: `3 * n_poses` doubles (phi in radians, q sideways, a along)
/// * `segments`: the convex tool profile as in `cam_kernel_drop_cutter`
/// * `out`: `n_poses` doubles – the height of the tip along the tool axis; `-inf` where
///   the tool touches nothing
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
pub unsafe extern "C" fn cam_kernel_drop_cutter_poses(
    points: *const f64,
    n_points: usize,
    triangles: *const u32,
    n_triangles: usize,
    poses: *const f64,
    n_poses: usize,
    segments: *const f64,
    n_segments: usize,
    threads: u32,
    out: *mut f64,
) -> i32 {
    if points.is_null()
        || triangles.is_null()
        || poses.is_null()
        || segments.is_null()
        || out.is_null()
    {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    crate::service::threads(threads);
    let result = std::panic::catch_unwind(|| {
        let points = std::slice::from_raw_parts(points, n_points * 3);
        let triangles = std::slice::from_raw_parts(triangles, n_triangles * 3);
        let poses = std::slice::from_raw_parts(poses, n_poses * 3);
        if triangles.iter().any(|&i| i as usize >= n_points) || poses.iter().any(|v| !v.is_finite())
        {
            return Err(());
        }
        let pieces: Vec<Segment> = std::slice::from_raw_parts(segments, n_segments * 8)
            .chunks_exact(8)
            .map(Segment::from_wire)
            .collect::<Result<_, _>>()
            .map_err(|_| ())?;
        let job = PosesJob {
            threads,
            points: points.chunks_exact(3).map(|c| [c[0], c[1], c[2]]).collect(),
            triangles: triangles
                .chunks_exact(3)
                .map(|c| [c[0], c[1], c[2]])
                .collect(),
            poses: poses.chunks_exact(3).map(|c| [c[0], c[1], c[2]]).collect(),
            profile: Profile::new(pieces).map_err(|_| ())?,
        };
        Ok(poses::run(&job))
    });
    match result {
        Ok(Ok(heights)) => {
            std::slice::from_raw_parts_mut(out, n_poses).copy_from_slice(&heights);
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// Distance of capsules and flat-ended cylinders from a triangle mesh (collision of tool
/// holder and shank with the part).
///
/// * `points`, `triangles`: the mesh
/// * `segments`: `8 * n_segments` doubles (from x, y, z, to x, y, z, radius, flat 0/1)
/// * `reach`: triangles farther than this are not looked at
/// * `stop`: a segment may stop searching once its distance is below this (`-inf`: exact)
/// * `out`: `n_segments` doubles – distance of each body from the mesh, negative where
///   the mesh reaches into it, at most `reach - radius`
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
pub unsafe extern "C" fn cam_kernel_capsule_distance(
    points: *const f64,
    n_points: usize,
    triangles: *const u32,
    n_triangles: usize,
    segments: *const f64,
    n_segments: usize,
    reach: f64,
    stop: f64,
    threads: u32,
    out: *mut f64,
) -> i32 {
    if points.is_null() || triangles.is_null() || segments.is_null() || out.is_null() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    if !(reach > 0.0) || stop.is_nan() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    crate::service::threads(threads);
    let result = std::panic::catch_unwind(|| {
        let points = std::slice::from_raw_parts(points, n_points * 3);
        let triangles = std::slice::from_raw_parts(triangles, n_triangles * 3);
        let segments = std::slice::from_raw_parts(segments, n_segments * 8);
        if triangles.iter().any(|&i| i as usize >= n_points)
            || segments.iter().any(|v| !v.is_finite())
        {
            return Err(());
        }
        let job = CapsulesJob {
            threads,
            points: points.chunks_exact(3).map(|c| [c[0], c[1], c[2]]).collect(),
            triangles: triangles
                .chunks_exact(3)
                .map(|c| [c[0], c[1], c[2]])
                .collect(),
            segments: segments
                .chunks_exact(8)
                .map(|c| [c[0], c[1], c[2], c[3], c[4], c[5], c[6], c[7]])
                .collect(),
            reach,
            stop,
        };
        Ok(capsules::run(&job))
    });
    match result {
        Ok(Ok(distances)) => {
            std::slice::from_raw_parts_mut(out, n_segments).copy_from_slice(&distances);
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// Sections of a mesh with planes: the segments where each plane cuts the mesh.
///
/// * `points`, `triangles`: the mesh
/// * `planes`: `12 * n_planes` doubles (origin 3, normal 3, u axis 3, v axis 3)
/// * `out`: room for `capacity` segments of 5 doubles (plane index, u0, v0, u1, v1)
/// * `count`: set to the number of segments – if it is larger than `capacity`, only the
///   first `capacity` were written; call again with a larger buffer
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
pub unsafe extern "C" fn cam_kernel_mesh_section(
    points: *const f64,
    n_points: usize,
    triangles: *const u32,
    n_triangles: usize,
    planes: *const f64,
    n_planes: usize,
    threads: u32,
    out: *mut f64,
    capacity: usize,
    count: *mut usize,
) -> i32 {
    if points.is_null() || triangles.is_null() || planes.is_null() || count.is_null() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    if capacity > 0 && out.is_null() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    crate::service::threads(threads);
    let result = std::panic::catch_unwind(|| {
        let points = std::slice::from_raw_parts(points, n_points * 3);
        let triangles = std::slice::from_raw_parts(triangles, n_triangles * 3);
        let planes = std::slice::from_raw_parts(planes, n_planes * 12);
        if triangles.iter().any(|&i| i as usize >= n_points)
            || planes.iter().any(|v| !v.is_finite())
        {
            return Err(());
        }
        let job = SectionJob {
            threads,
            points: points.chunks_exact(3).map(|c| [c[0], c[1], c[2]]).collect(),
            triangles: triangles
                .chunks_exact(3)
                .map(|c| [c[0], c[1], c[2]])
                .collect(),
            planes: planes
                .chunks_exact(12)
                .map(|c| {
                    let mut p = [0.0; 12];
                    p.copy_from_slice(c);
                    p
                })
                .collect(),
        };
        Ok(section::run(&job))
    });
    match result {
        Ok(Ok(segments)) => {
            *count = segments.len();
            let n = segments.len().min(capacity);
            if n > 0 {
                let target = std::slice::from_raw_parts_mut(out, n * 5);
                for (row, s) in target.chunks_exact_mut(5).zip(&segments) {
                    row.copy_from_slice(s);
                }
            }
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// A bar as voxels, cut along tool moves around the rotary axis, in order.
///
/// * `material`: `na * ny * ny` bytes, 1 = stock, index `(i * ny + j) * ny + k`; changed in
///   place to the bar afterwards
/// * `moves`: `4 * n_moves` doubles (a, x, q, ψ in degrees)
/// * `ball`: non-zero for a ball with shank, otherwise a flat end mill
/// * `removed`: `n_moves` values – voxels removed per move (the first 0)
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
pub unsafe extern "C" fn cam_kernel_voxel_bar(
    radius: f64,
    a_from: f64,
    h: f64,
    na: usize,
    ny: usize,
    material: *mut u8,
    moves: *const f64,
    n_moves: usize,
    tool_radius: f64,
    ball: i32,
    removed: *mut i64,
) -> i32 {
    if material.is_null() || moves.is_null() || removed.is_null() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    if !(h > 0.0) || !(radius > 0.0) || !(tool_radius > 0.0) || !a_from.is_finite() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    let result = std::panic::catch_unwind(|| {
        let cells = std::slice::from_raw_parts_mut(material, na * ny * ny);
        let flat = std::slice::from_raw_parts(moves, n_moves * 4);
        if flat.iter().any(|v| !v.is_finite()) {
            return Err(());
        }
        let mut job = VoxelBarJob {
            radius,
            a_from,
            h,
            na,
            ny,
            material: cells.to_vec(),
            moves: flat
                .chunks_exact(4)
                .map(|c| [c[0], c[1], c[2], c[3]])
                .collect(),
            tool_radius,
            ball: ball != 0,
        };
        let counts = voxelbar::run(&mut job);
        cells.copy_from_slice(&job.material);
        Ok(counts)
    });
    match result {
        Ok(Ok(counts)) => {
            std::slice::from_raw_parts_mut(removed, n_moves).copy_from_slice(&counts);
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// Coverage of surface cells by the capsules of a ball path (`coverage.rs`): which cells a
/// finishing path leaves uncut within tolerance.
///
/// * `cells`: `9 * n_cells` doubles – three corners per cell (unlifted)
/// * `segments`: `6 * n_segments` doubles – capsule axes (from x, y, z, to x, y, z), the
///   ball centres
/// * `cell`, `reach`: size of the candidate grid in XY and how far a capsule reaches for it
/// * `covered`: radius a corner must lie within; `lift`: corners are lifted by this in z
/// * `max_depth`: how often a cell may be split into four (at most 12)
/// * `out`: `n_cells` bytes – 1 where the cell is not covered, else 0
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn cam_kernel_capsule_coverage(
    cells: *const f64,
    n_cells: usize,
    segments: *const f64,
    n_segments: usize,
    cell: f64,
    reach: f64,
    covered: f64,
    lift: f64,
    max_depth: u32,
    threads: u32,
    out: *mut u8,
) -> i32 {
    if cells.is_null() || segments.is_null() || out.is_null() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    if !(cell > 0.0)
        || !(reach >= 0.0)
        || !covered.is_finite()
        || !lift.is_finite()
        || max_depth > 12
    {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    crate::service::threads(threads);
    let result = std::panic::catch_unwind(|| {
        let flat = std::slice::from_raw_parts(cells, n_cells * 9);
        let seg = std::slice::from_raw_parts(segments, n_segments * 6);
        if flat.iter().chain(seg.iter()).any(|v| !v.is_finite()) {
            return Err(());
        }
        let job = CoverageJob {
            threads,
            cells: flat
                .chunks_exact(9)
                .map(|c| [[c[0], c[1], c[2]], [c[3], c[4], c[5]], [c[6], c[7], c[8]]])
                .collect(),
            segments: seg
                .chunks_exact(6)
                .map(|c| [c[0], c[1], c[2], c[3], c[4], c[5]])
                .collect(),
            cell,
            reach,
            covered,
            lift,
            max_depth,
        };
        Ok(coverage::run(&job))
    });
    match result {
        Ok(Ok(failed)) => {
            let out = std::slice::from_raw_parts_mut(out, n_cells);
            for (o, f) in out.iter_mut().zip(failed) {
                *o = (f > 0.5) as u8;
            }
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// Exact sweep of a vertical ball or flat end mill along straight moves through a height
/// field (`sweep.rs`).
///
/// * `x`, `y`: grid lines (ascending); `heights`: `n_x * n_y` doubles, `heights[ix * n_y +
///   iy]`, lowered in place
/// * `z_from`: stock bottom; `step`: grid spacing (a cell's volume is height × step²)
/// * `points`: `3 * n_points` doubles – tool tip; move i goes from point i to i + 1
/// * `radius`, `ball`: the tool (ball non-zero: ball end mill, otherwise flat end)
/// * `volumes`: `n_points - 1` doubles – the volume each move took
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn cam_kernel_sweep_cut(
    x: *const f64,
    n_x: usize,
    y: *const f64,
    n_y: usize,
    heights: *mut f64,
    z_from: f64,
    step: f64,
    points: *const f64,
    n_points: usize,
    radius: f64,
    ball: i32,
    threads: u32,
    volumes: *mut f64,
) -> i32 {
    if x.is_null() || y.is_null() || heights.is_null() || points.is_null() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    if n_points > 1 && volumes.is_null() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    if !(radius > 0.0) || !(step > 0.0) || z_from.is_nan() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    crate::service::threads(threads);
    let result = std::panic::catch_unwind(|| {
        let xs = std::slice::from_raw_parts(x, n_x).to_vec();
        let ys = std::slice::from_raw_parts(y, n_y).to_vec();
        let flat = std::slice::from_raw_parts(points, n_points * 3);
        if xs.iter().chain(&ys).chain(flat).any(|v| !v.is_finite())
            || xs.windows(2).any(|w| w[0] > w[1])
            || ys.windows(2).any(|w| w[0] > w[1])
        {
            return Err(());
        }
        let mut job = SweepJob {
            threads,
            x: xs,
            y: ys,
            heights: std::slice::from_raw_parts(heights, n_x * n_y).to_vec(),
            z_from,
            step,
            points: flat.chunks_exact(3).map(|c| [c[0], c[1], c[2]]).collect(),
            radius,
            ball: ball != 0,
        };
        let v = sweep::run(&mut job);
        Ok((job.heights, v))
    });
    match result {
        Ok(Ok((h, v))) => {
            std::slice::from_raw_parts_mut(heights, n_x * n_y).copy_from_slice(&h);
            if n_points > 1 {
                std::slice::from_raw_parts_mut(volumes, n_points - 1).copy_from_slice(&v);
            }
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}
