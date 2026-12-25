//! C interface. Declared for C and C++ in `include/cam_kernel.h`.
//!
//! Rules of this interface:
//! * plain C types and caller-owned buffers only – the library never hands out memory
//!   that the caller would have to free
//! * every function returns a status code; 0 is success
//! * a panic inside the library never crosses into the caller: it becomes
//!   `CAM_KERNEL_INTERNAL`

use crate::adaptive::{self, AdaptiveJob, OperationType};
use crate::arcfit::{self, ArcFitJob};
use crate::bar_rest::{self, LowestJob, Raster, RestJob};
use crate::bar_stock::{self, BarStockJob};
use crate::capsules::{self, CapsulesJob};
use crate::coverage::{self, CoverageJob};
use crate::cross_chain::{self, CrossChainJob};
use crate::distance::{self, SurfaceDistanceJob};
use crate::dropcutter::{self, DropCutterJob};
use crate::envelope::{self, EnvelopeJob};
use crate::geodesic::{self, GeodesicJob};
use crate::harmonic::{self, HarmonicJob};
use crate::height_mesh::{self, HeightMeshJob};
use crate::load_window::{self, Block, LoadWindowJob};
use crate::nurbs;
use crate::poses::{self, PosesJob};
use crate::profile::{Profile, Segment};
use crate::raster::{self, MeshHeightsJob};
use crate::section::{self, SectionJob};
use crate::simplify::{self, SimplifyJob};
use crate::stencil::{self, StencilCountJob};
use crate::stock::{HeightField, Move};
use crate::surface_foot::{self, FootJob};
use crate::sweep::{self, SweepJob};
use crate::tilted_stock::{self, TiltedStockJob};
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
        field.cut(&moves, &profile, substep).map_err(|_| ())?;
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
        let counts = voxelbar::run(&mut job).map_err(|_| ())?;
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

/// Harmonic field on a regular grid (`harmonic.rs`): solves Δu = 0 on `unknown` cells with
/// fixed values on all other cells (red-black SOR).
///
/// * `values`: `nx * ny` doubles, `values[i * ny + j]`; initial guess on `unknown` cells,
///   fixed boundary values elsewhere; updated in place
/// * `unknown`: `nx * ny` bytes, non-zero = solve here
/// * `tol`: convergence tolerance (`<= 0` uses `1e-6`)
/// * `max_iter`: iteration limit (`0` uses `8 * max(nx, ny)`)
/// * `threads`: worker threads (`0` = all cores)
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
pub unsafe extern "C" fn cam_kernel_harmonic(
    nx: usize,
    ny: usize,
    values: *mut f64,
    unknown: *const u8,
    tol: f64,
    max_iter: usize,
    threads: u32,
) -> i32 {
    if values.is_null() || unknown.is_null() || tol.is_nan() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    let Some(cells) = nx.checked_mul(ny) else {
        return CAM_KERNEL_BAD_ARGUMENT;
    };
    crate::service::threads(threads);
    let result = std::panic::catch_unwind(|| {
        let vals = std::slice::from_raw_parts(values, cells);
        let unk = std::slice::from_raw_parts(unknown, cells);
        if vals.iter().any(|v| !v.is_finite()) {
            return Err(());
        }
        let job = HarmonicJob {
            nx,
            ny,
            values: vals.to_vec(),
            unknown: unk.to_vec(),
            tol,
            max_iter,
            threads,
        };
        Ok(harmonic::run(&job))
    });
    match result {
        Ok(Ok(solved)) => {
            std::slice::from_raw_parts_mut(values, cells).copy_from_slice(&solved);
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// 3D surface distance field on a regular grid (`distance.rs`): shortest distance along the
/// surface `z(x, y)` from outside `mask` to every cell inside `mask` (16-direction chamfer).
///
/// * `nx`, `ny`: grid dimensions; `sx`, `sy`: positive grid spacings
/// * `z`: `nx * ny` doubles, surface heights (non-finite treated as flat step)
/// * `mask`: `nx * ny` bytes, non-zero = measure here, 0 = seed (distance 0)
/// * `rounds`: sweep limit (`0` uses 12)
/// * `out`: `nx * ny` doubles receiving the distances
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn cam_kernel_surface_distance(
    nx: usize,
    ny: usize,
    sx: f64,
    sy: f64,
    z: *const f64,
    mask: *const u8,
    rounds: usize,
    out: *mut f64,
) -> i32 {
    if z.is_null() || mask.is_null() || out.is_null() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    if !(sx > 0.0) || !(sy > 0.0) || !sx.is_finite() || !sy.is_finite() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    let Some(cells) = nx.checked_mul(ny) else {
        return CAM_KERNEL_BAD_ARGUMENT;
    };
    let result = std::panic::catch_unwind(|| {
        let job = SurfaceDistanceJob {
            nx,
            ny,
            sx,
            sy,
            z: std::slice::from_raw_parts(z, cells).to_vec(),
            mask: std::slice::from_raw_parts(mask, cells).to_vec(),
            rounds,
        };
        distance::run(&job)
    });
    match result {
        Ok(distances) => {
            std::slice::from_raw_parts_mut(out, cells).copy_from_slice(&distances);
            CAM_KERNEL_OK
        }
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// 2D octagonal geodesic distance field on a regular grid with obstacles (`geodesic.rs`).
///
/// * `nx`, `ny`: grid dimensions; `step`: positive grid spacing
/// * `start`: `nx * ny` doubles, initial distances (`+infinity` = not a seed)
/// * `free`: `nx * ny` bytes, non-zero = passable, 0 = obstacle
/// * `rounds`: sweep limit (`0` uses 16)
/// * `out`: `nx * ny` doubles receiving the distances
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
pub unsafe extern "C" fn cam_kernel_geodesic_2d(
    nx: usize,
    ny: usize,
    step: f64,
    start: *const f64,
    free: *const u8,
    rounds: usize,
    out: *mut f64,
) -> i32 {
    if start.is_null() || free.is_null() || out.is_null() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    if !(step > 0.0) || !step.is_finite() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    let Some(cells) = nx.checked_mul(ny) else {
        return CAM_KERNEL_BAD_ARGUMENT;
    };
    let result = std::panic::catch_unwind(|| {
        let job = GeodesicJob {
            nx,
            ny,
            step,
            start: std::slice::from_raw_parts(start, cells).to_vec(),
            free: std::slice::from_raw_parts(free, cells).to_vec(),
            rounds,
        };
        geodesic::run(&job)
    });
    match result {
        Ok(distances) => {
            std::slice::from_raw_parts_mut(out, cells).copy_from_slice(&distances);
            CAM_KERNEL_OK
        }
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// Tilted-tool stock cut on a regular height field (`tilted_stock.rs`).
///
/// * `nx`, `ny`: grid dimensions; `x` (`nx`), `y` (`ny`): ascending cell centres
/// * `heights`: `nx * ny` doubles, updated in place
/// * `z_min`: floor of the stock; `substep`: positive max travel per sub-step
/// * `radius`, `length`: tool radius (> 0) and flute length (>= 0); `ball`: non-zero for ball end
/// * `p0`, `p1`, `a0`, `a1`: `n_moves * 3` doubles each (start/end tips and unit tool axes)
/// * `threads`: worker threads (`0` = all cores)
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn cam_kernel_tilted_stock_cut(
    nx: usize,
    ny: usize,
    x: *const f64,
    y: *const f64,
    heights: *mut f64,
    z_min: f64,
    substep: f64,
    radius: f64,
    length: f64,
    ball: i32,
    n_moves: usize,
    p0: *const f64,
    p1: *const f64,
    a0: *const f64,
    a1: *const f64,
    threads: u32,
) -> i32 {
    if x.is_null()
        || y.is_null()
        || heights.is_null()
        || (n_moves > 0 && (p0.is_null() || p1.is_null() || a0.is_null() || a1.is_null()))
    {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    if !z_min.is_finite()
        || !(substep > 0.0)
        || !substep.is_finite()
        || !(radius > 0.0)
        || !radius.is_finite()
        || !(length >= 0.0)
        || !length.is_finite()
    {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    let Some(cells) = nx.checked_mul(ny) else {
        return CAM_KERNEL_BAD_ARGUMENT;
    };
    let Some(move_floats) = n_moves.checked_mul(3) else {
        return CAM_KERNEL_BAD_ARGUMENT;
    };
    let result = std::panic::catch_unwind(|| {
        let xs = std::slice::from_raw_parts(x, nx).to_vec();
        let ys = std::slice::from_raw_parts(y, ny).to_vec();
        let hs = std::slice::from_raw_parts(heights, cells).to_vec();
        let to_vec3 = |ptr: *const f64| -> Vec<[f64; 3]> {
            if n_moves == 0 {
                return Vec::new();
            }
            std::slice::from_raw_parts(ptr, move_floats)
                .chunks_exact(3)
                .map(|c| [c[0], c[1], c[2]])
                .collect()
        };
        let p0_v = to_vec3(p0);
        let p1_v = to_vec3(p1);
        let a0_v = to_vec3(a0);
        let a1_v = to_vec3(a1);
        if xs.iter().chain(&ys).chain(&hs).any(|v| !v.is_finite())
            || p0_v
                .iter()
                .chain(&p1_v)
                .chain(&a0_v)
                .chain(&a1_v)
                .flatten()
                .any(|v| !v.is_finite())
        {
            return Err(());
        }
        crate::service::threads(threads);
        let mut job = TiltedStockJob {
            x: xs,
            y: ys,
            heights: hs,
            z_min,
            substep,
            radius,
            length,
            ball: ball != 0,
            p0: p0_v,
            p1: p1_v,
            a0: a0_v,
            a1: a1_v,
            threads,
        };
        tilted_stock::run(&mut job).map_err(|_| ())?;
        Ok(job.heights)
    });
    match result {
        Ok(Ok(out)) => {
            std::slice::from_raw_parts_mut(heights, cells).copy_from_slice(&out);
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// Line and circular-arc fitting of a 3D polyline (`arcfit.rs`).
///
/// * `points`: `n_points * 3` doubles (`x, y, z`)
/// * `tol`: positive maximum deviation from original segments
/// * `out`: caller buffer of at least `n_points * 4` doubles (each fitted piece is
///   `[end_index, kind, mx, my]`, with `kind` = 0 line, -1 CW arc, 1 CCW arc)
/// * `out_count`: receives the number of fitted pieces written to `out`
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
pub unsafe extern "C" fn cam_kernel_arc_fit(
    n_points: usize,
    points: *const f64,
    tol: f64,
    out: *mut f64,
    out_count: *mut usize,
) -> i32 {
    if out_count.is_null() || (n_points > 0 && (points.is_null() || out.is_null())) {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    if !(tol > 0.0) || !tol.is_finite() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    let Some(floats) = n_points.checked_mul(3) else {
        return CAM_KERNEL_BAD_ARGUMENT;
    };
    let result = std::panic::catch_unwind(|| {
        let pts: Vec<[f64; 3]> = if n_points == 0 {
            Vec::new()
        } else {
            std::slice::from_raw_parts(points, floats)
                .chunks_exact(3)
                .map(|c| [c[0], c[1], c[2]])
                .collect()
        };
        if pts.iter().flatten().any(|v| !v.is_finite()) {
            return Err(());
        }
        Ok(arcfit::run(&ArcFitJob { points: pts, tol }))
    });
    match result {
        Ok(Ok(pieces)) => {
            *out_count = pieces.len();
            if !pieces.is_empty() {
                let dst = std::slice::from_raw_parts_mut(out, pieces.len() * 4);
                for (i, piece) in pieces.iter().enumerate() {
                    dst[i * 4..i * 4 + 4].copy_from_slice(piece);
                }
            }
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// Builds a closed, watertight triangle mesh from a 2D heightfield (`fertigteil.netz_aus_hoehen`).
///
/// * `nx`, `ny`: grid dimensions
/// * `x`, `y`: cell centers (`nx`, `ny` doubles)
/// * `heights`: `nx * ny` row-major cell heights (`-inf` or `<= bottom + eps` means empty)
/// * `bottom`: bottom Z plane; `eps`: height comparison tolerance (`>= 0`)
/// * `points_out`: caller buffer for `points_cap * 3` doubles; `out_n_points`: receives count
/// * `tris_out`: caller buffer for `tris_cap * 3` int64s; `out_n_tris`: receives count
/// * `threads`: worker count, `0` for all cores
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn cam_kernel_height_mesh(
    nx: usize,
    ny: usize,
    x: *const f64,
    y: *const f64,
    heights: *const f64,
    bottom: f64,
    eps: f64,
    points_out: *mut f64,
    points_cap: usize,
    out_n_points: *mut usize,
    tris_out: *mut i64,
    tris_cap: usize,
    out_n_tris: *mut usize,
    threads: u32,
) -> i32 {
    if out_n_points.is_null() || out_n_tris.is_null() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    if (nx > 0 && x.is_null()) || (ny > 0 && y.is_null()) || (nx > 0 && ny > 0 && heights.is_null())
    {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    if !bottom.is_finite() || !(eps >= 0.0) || !eps.is_finite() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    let Some(nm) = nx.checked_mul(ny) else {
        return CAM_KERNEL_BAD_ARGUMENT;
    };
    let result = std::panic::catch_unwind(|| {
        let xv = if nx == 0 {
            Vec::new()
        } else {
            std::slice::from_raw_parts(x, nx).to_vec()
        };
        let yv = if ny == 0 {
            Vec::new()
        } else {
            std::slice::from_raw_parts(y, ny).to_vec()
        };
        let hv = if nm == 0 {
            Vec::new()
        } else {
            std::slice::from_raw_parts(heights, nm).to_vec()
        };
        if xv.iter().any(|v| !v.is_finite()) || yv.iter().any(|v| !v.is_finite()) {
            return Err(());
        }
        crate::service::threads(threads);
        Ok(height_mesh::run(&HeightMeshJob {
            threads,
            x: xv,
            y: yv,
            heights: hv,
            bottom,
            eps,
        }))
    });
    match result {
        Ok(Ok(res)) => {
            let n_pts = res.points.len() / 3;
            let n_tris = res.triangles.len() / 3;
            *out_n_points = n_pts;
            *out_n_tris = n_tris;
            if n_pts > points_cap || n_tris > tris_cap {
                return CAM_KERNEL_BAD_ARGUMENT;
            }
            if n_pts > 0 {
                if points_out.is_null() {
                    return CAM_KERNEL_BAD_ARGUMENT;
                }
                std::slice::from_raw_parts_mut(points_out, res.points.len())
                    .copy_from_slice(&res.points);
            }
            if n_tris > 0 {
                if tris_out.is_null() {
                    return CAM_KERNEL_BAD_ARGUMENT;
                }
                std::slice::from_raw_parts_mut(tris_out, res.triangles.len())
                    .copy_from_slice(&res.triangles);
            }
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// Cuts 4-axis cylindrical bar stock in place (`restmaterial.Stange.fahre_stuecke`).
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn cam_kernel_bar_stock_cut(
    na: usize,
    nphi: usize,
    a: *const f64,
    bar_radius: f64,
    radii_inout: *mut f64,
    n_moves: usize,
    moves: *const f64,
    substep: f64,
    n_pieces: usize,
    pieces: *const f64,
    convex: i32,
    threads: u32,
) -> i32 {
    if (na > 0 && a.is_null())
        || (na > 0 && nphi > 0 && radii_inout.is_null())
        || (n_moves > 0 && moves.is_null())
        || pieces.is_null()
        || n_pieces == 0
    {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    if !bar_radius.is_finite() || !(substep > 0.0) || !substep.is_finite() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    let Some(n_cells) = na.checked_mul(nphi) else {
        return CAM_KERNEL_BAD_ARGUMENT;
    };
    let Some(n_move_floats) = n_moves.checked_mul(8) else {
        return CAM_KERNEL_BAD_ARGUMENT;
    };
    let Some(n_piece_floats) = n_pieces.checked_mul(8) else {
        return CAM_KERNEL_BAD_ARGUMENT;
    };
    let result = std::panic::catch_unwind(|| {
        let av = if na == 0 {
            Vec::new()
        } else {
            std::slice::from_raw_parts(a, na).to_vec()
        };
        let rv = if n_cells == 0 {
            Vec::new()
        } else {
            std::slice::from_raw_parts(radii_inout, n_cells).to_vec()
        };
        let mv: Vec<[f64; 8]> = if n_moves == 0 {
            Vec::new()
        } else {
            std::slice::from_raw_parts(moves, n_move_floats)
                .chunks_exact(8)
                .map(|c| [c[0], c[1], c[2], c[3], c[4], c[5], c[6], c[7]])
                .collect()
        };
        if av.iter().any(|v| !v.is_finite()) || mv.iter().flatten().any(|v| !v.is_finite()) {
            return Err(());
        }
        let segs: Result<Vec<Segment>, String> = std::slice::from_raw_parts(pieces, n_piece_floats)
            .chunks_exact(8)
            .map(Segment::from_wire)
            .collect();
        let profile = segs.and_then(Profile::new).map_err(|_| ())?;
        crate::service::threads(threads);
        let mut job = BarStockJob {
            threads,
            a: av,
            nphi,
            bar_radius,
            r: rv,
            moves: mv,
            substep,
            profile,
            convex: convex != 0,
        };
        bar_stock::run(&mut job).map_err(|_| ())?;
        Ok(job.r)
    });
    match result {
        Ok(Ok(out)) => {
            if n_cells > 0 {
                std::slice::from_raw_parts_mut(radii_inout, n_cells).copy_from_slice(&out);
            }
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// Cutting load of a path in a sliding window (`load_window.rs`,
/// `raeumen_bahn._last_auswerten`).
///
/// * `lengths`, `volumes`: `n_pieces` doubles each (NaN volume: skip the piece)
/// * `blocks`: `n_blocks * 5` doubles (first piece, end piece, depth, ae, feed share)
/// * `limits`: 6 doubles (window, window_min, tiny, sustained, peak, long)
/// * `compensated`: non-zero: sums as Python 3.12+ (`sum()` compensated)
/// * `out_largest_longest`: 2 doubles; `marked_out`: `n_pieces`; `block_load_out`: `n_blocks`
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn cam_kernel_load_window(
    n_pieces: usize,
    lengths: *const f64,
    volumes: *const f64,
    n_blocks: usize,
    blocks: *const f64,
    limits: *const f64,
    compensated: i32,
    out_largest_longest: *mut f64,
    marked_out: *mut f64,
    block_load_out: *mut f64,
    threads: u32,
) -> i32 {
    if limits.is_null()
        || out_largest_longest.is_null()
        || (n_pieces > 0 && (lengths.is_null() || volumes.is_null() || marked_out.is_null()))
        || (n_blocks > 0 && (blocks.is_null() || block_load_out.is_null()))
    {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    let Some(n_block_floats) = n_blocks.checked_mul(5) else {
        return CAM_KERNEL_BAD_ARGUMENT;
    };
    let result = std::panic::catch_unwind(|| {
        let take = |p: *const f64, n: usize| -> Vec<f64> {
            if n == 0 {
                Vec::new()
            } else {
                std::slice::from_raw_parts(p, n).to_vec()
            }
        };
        let limit = std::slice::from_raw_parts(limits, 6);
        let mut rows = Vec::with_capacity(n_blocks);
        for c in take(blocks, n_block_floats).chunks_exact(5) {
            // Piece indices travel as doubles, as in the wire format.
            let whole = |v: f64| v >= 0.0 && v <= n_pieces as f64 && v.fract() == 0.0;
            if !whole(c[0]) || !whole(c[1]) {
                return Err(());
            }
            rows.push(Block {
                first: c[0] as usize,
                end: c[1] as usize,
                depth: c[2],
                ae: c[3],
                feed_share: c[4],
            });
        }
        let job = LoadWindowJob {
            lengths: take(lengths, n_pieces),
            volumes: take(volumes, n_pieces),
            blocks: rows,
            window: limit[0],
            window_min: limit[1],
            tiny: limit[2],
            sustained: limit[3],
            peak: limit[4],
            long: limit[5],
            compensated: compensated != 0,
        };
        crate::service::threads(threads);
        load_window::run(&job).map_err(|_| ())
    });
    match result {
        Ok(Ok(found)) => {
            let head = std::slice::from_raw_parts_mut(out_largest_longest, 2);
            head[0] = found.largest;
            head[1] = found.longest;
            if n_pieces > 0 {
                std::slice::from_raw_parts_mut(marked_out, n_pieces).copy_from_slice(&found.marked);
            }
            if n_blocks > 0 {
                std::slice::from_raw_parts_mut(block_load_out, n_blocks)
                    .copy_from_slice(&found.block_load);
            }
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// Set cells of a mask under a stencil, at many places (`stencil.rs`,
/// `raeumen_bahn._Feld.ungeschnitten`).
///
/// * `mask`: `nx * ny` bytes, cell `(i, j)` at `i * ny + j`; not 0: set
/// * `stencil`: `side * side` bytes (`side` odd), row first; not 0: set
/// * `cells`: `n_places * 2` whole numbers (i, j) – the cell under the middle of the stencil
/// * `counts_out`: `n_places` doubles
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn cam_kernel_stencil_count(
    nx: usize,
    ny: usize,
    mask: *const u8,
    side: usize,
    stencil: *const u8,
    n_places: usize,
    cells: *const i64,
    counts_out: *mut f64,
    threads: u32,
) -> i32 {
    let (Some(n_mask), Some(n_stencil), Some(n_cells)) = (
        nx.checked_mul(ny),
        side.checked_mul(side),
        n_places.checked_mul(2),
    ) else {
        return CAM_KERNEL_BAD_ARGUMENT;
    };
    if (n_mask > 0 && mask.is_null())
        || (n_stencil > 0 && stencil.is_null())
        || (n_places > 0 && (cells.is_null() || counts_out.is_null()))
    {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    let result = std::panic::catch_unwind(|| {
        let bytes = |p: *const u8, n: usize| -> Vec<u8> {
            if n == 0 {
                Vec::new()
            } else {
                std::slice::from_raw_parts(p, n).to_vec()
            }
        };
        let places = if n_places == 0 {
            Vec::new()
        } else {
            std::slice::from_raw_parts(cells, n_cells)
                .chunks_exact(2)
                .map(|c| [c[0], c[1]])
                .collect()
        };
        let job = StencilCountJob {
            nx,
            ny,
            mask: bytes(mask, n_mask),
            side,
            stencil: bytes(stencil, n_stencil),
            cells: places,
        };
        crate::service::threads(threads);
        stencil::run(&job).map_err(|_| ())
    });
    match result {
        Ok(Ok(counts)) => {
            if n_places > 0 {
                std::slice::from_raw_parts_mut(counts_out, n_places).copy_from_slice(&counts);
            }
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// Sets the cells of a mask under a stencil, at many places (`stencil.rs`, `stencil::set`;
/// `raeumen_bahn._Feld.merke`). The mask is changed in place.
///
/// * `mask`: `nx * ny` bytes, cell `(i, j)` at `i * ny + j`; not 0: set. Afterwards every
///   cell under a set stencil cell at one of the places is 1, the others are untouched
/// * `stencil`: `side * side` bytes (`side` odd), row first; not 0: set
/// * `cells`: `n_places * 2` whole numbers (i, j) – the cell under the middle of the stencil
/// * `newly_out`: one number – the cells that were 0 and are set now (may be null)
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
pub unsafe extern "C" fn cam_kernel_stencil_set(
    nx: usize,
    ny: usize,
    mask: *mut u8,
    side: usize,
    stencil: *const u8,
    n_places: usize,
    cells: *const i64,
    newly_out: *mut u64,
) -> i32 {
    let (Some(n_mask), Some(n_stencil), Some(n_cells)) = (
        nx.checked_mul(ny),
        side.checked_mul(side),
        n_places.checked_mul(2),
    ) else {
        return CAM_KERNEL_BAD_ARGUMENT;
    };
    if (n_mask > 0 && mask.is_null())
        || (n_stencil > 0 && stencil.is_null())
        || (n_places > 0 && cells.is_null())
    {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    let result = std::panic::catch_unwind(|| {
        let bytes = |p: *const u8, n: usize| -> Vec<u8> {
            if n == 0 {
                Vec::new()
            } else {
                std::slice::from_raw_parts(p, n).to_vec()
            }
        };
        let places = if n_places == 0 {
            Vec::new()
        } else {
            std::slice::from_raw_parts(cells, n_cells)
                .chunks_exact(2)
                .map(|c| [c[0], c[1]])
                .collect()
        };
        let job = StencilCountJob {
            nx,
            ny,
            mask: bytes(mask, n_mask),
            side,
            stencil: bytes(stencil, n_stencil),
            cells: places,
        };
        stencil::set(job).map_err(|_| ())
    });
    match result {
        Ok(Ok((after, newly))) => {
            if n_mask > 0 {
                std::slice::from_raw_parts_mut(mask, n_mask).copy_from_slice(&after);
            }
            if !newly_out.is_null() {
                *newly_out = newly;
            }
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// Per node the smallest of "value on a line plus squared distance to the line"
/// (`envelope.rs`, `ringgrenze._quer`).
///
/// * `g`: `n * m` doubles, node `i` of line `j` at `i * m + j`; `+inf`: nothing there
/// * `y`: `m` doubles, the position of every line across
/// * `out`: `n * m` doubles, node `(i, j')` at `i * m + j'`
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
pub unsafe extern "C" fn cam_kernel_line_envelope(
    n: usize,
    m: usize,
    g: *const f64,
    y: *const f64,
    out: *mut f64,
    threads: u32,
) -> i32 {
    let Some(cells) = n.checked_mul(m) else {
        return CAM_KERNEL_BAD_ARGUMENT;
    };
    if (cells > 0 && (g.is_null() || out.is_null())) || (m > 0 && y.is_null()) {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    let result = std::panic::catch_unwind(|| {
        let doubles = |p: *const f64, count: usize| -> Vec<f64> {
            if count == 0 {
                Vec::new()
            } else {
                std::slice::from_raw_parts(p, count).to_vec()
            }
        };
        let job = EnvelopeJob {
            n,
            m,
            g: doubles(g, cells),
            y: doubles(y, m),
        };
        crate::service::threads(threads);
        envelope::run(&job).map_err(|_| ())
    });
    match result {
        Ok(Ok(values)) => {
            if cells > 0 {
                std::slice::from_raw_parts_mut(out, cells).copy_from_slice(&values);
            }
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// Which points of a polyline stay when it is simplified (`simplify.rs`,
/// `raeumen_bahn._vereinfacht`, `schlichten3d_bahn._vereinfacht3d`).
///
/// * `points`: `n * dim` doubles, point after point; `dim` 2 (plane) or 3 (space)
/// * `keep_out`: `n` bytes, 1 = the point stays
/// * `decided_out`: 1 = `keep_out` is the answer; 0 = a decision hung on the last bit of a
///   chord length (plane only) – compute it yourself, `keep_out` is all 0
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
pub unsafe extern "C" fn cam_kernel_polyline_simplify(
    n: usize,
    dim: usize,
    closed: i32,
    tolerance: f64,
    short_length: f64,
    points: *const f64,
    keep_out: *mut u8,
    decided_out: *mut i32,
) -> i32 {
    let Some(count) = n.checked_mul(dim) else {
        return CAM_KERNEL_BAD_ARGUMENT;
    };
    if (count > 0 && points.is_null()) || (n > 0 && keep_out.is_null()) || decided_out.is_null() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    let result = std::panic::catch_unwind(|| {
        let job = SimplifyJob {
            dim,
            closed: closed != 0,
            tolerance,
            short: short_length,
            points: if count == 0 {
                Vec::new()
            } else {
                std::slice::from_raw_parts(points, count).to_vec()
            },
        };
        simplify::run(&job).map_err(|_| ())
    });
    match result {
        Ok(Ok(answer)) => {
            if n > 0 {
                let out = std::slice::from_raw_parts_mut(keep_out, n);
                for (slot, &keep) in out.iter_mut().zip(&answer.keep) {
                    *slot = u8::from(keep);
                }
            }
            *decided_out = i32::from(answer.decided);
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// Foot points on the exact surfaces of a part (`surface_foot.rs`): per point the closest
/// point of the part, its distance and the surface normal there – or "undecided". Prepares
/// the part and answers in one call; callers that ask often use the program's server mode
/// (ops 29 and 30), which keeps the prepared part.
///
/// * `shapes`: `4 * n_surfaces` counts – per surface degree along u, degree along v, poles
///   along u, poles along v
/// * `numbers`: `n_numbers` doubles – per surface the rectangle in use (u from, u to, v
///   from, v to), the knots along u, the knots along v, the poles (x, y, z; pole (i, j) at
///   `i * n_v + j`), the weights
/// * `points`, `triangles`: the mesh of the whole part; `faces`: per triangle the index of
///   its surface, any other number for a surface that was not sent
/// * `tolerance`: the mesh strays at most this far from the true surfaces
/// * `queries`: `3 * n_queries` doubles; `reach`: farther points are "too far"
/// * `out`: `11 * n_queries` doubles – status (0 sure, 1 undecided, 2 too far), distance,
///   foot x, y, z, surface (−1: none), u, v, normal x, y, z
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
pub unsafe extern "C" fn cam_kernel_surface_foot(
    shapes: *const u64,
    n_surfaces: usize,
    numbers: *const f64,
    n_numbers: usize,
    points: *const f64,
    n_points: usize,
    triangles: *const u32,
    faces: *const u32,
    n_triangles: usize,
    tolerance: f64,
    queries: *const f64,
    n_queries: usize,
    reach: f64,
    out: *mut f64,
    threads: u32,
) -> i32 {
    let (Some(shape_count), Some(point_count), Some(corner_count), Some(query_count)) = (
        n_surfaces.checked_mul(4),
        n_points.checked_mul(3),
        n_triangles.checked_mul(3),
        n_queries.checked_mul(3),
    ) else {
        return CAM_KERNEL_BAD_ARGUMENT;
    };
    if (n_surfaces > 0 && shapes.is_null())
        || (n_numbers > 0 && numbers.is_null())
        || (n_points > 0 && points.is_null())
        || (n_triangles > 0 && (triangles.is_null() || faces.is_null()))
        || (n_queries > 0 && (queries.is_null() || out.is_null()))
    {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    crate::service::threads(threads);
    let result = std::panic::catch_unwind(|| {
        // An empty list may come with any pointer; never build a slice from it.
        unsafe fn list<'a, T>(p: *const T, count: usize) -> &'a [T] {
            if count == 0 {
                &[]
            } else {
                std::slice::from_raw_parts(p, count)
            }
        }
        let shapes: Vec<[u64; 4]> = list(shapes, shape_count)
            .chunks_exact(4)
            .map(|c| [c[0], c[1], c[2], c[3]])
            .collect();
        let triples = |flat: &[f64]| -> Vec<[f64; 3]> {
            flat.chunks_exact(3).map(|c| [c[0], c[1], c[2]]).collect()
        };
        let job = FootJob {
            surfaces: nurbs::unpack(&shapes, list(numbers, n_numbers)).map_err(|_| ())?,
            points: triples(list(points, point_count)),
            triangles: list(triangles, corner_count)
                .chunks_exact(3)
                .map(|c| [c[0], c[1], c[2]])
                .collect(),
            faces: list(faces, n_triangles).to_vec(),
            tolerance,
            curves: Vec::new(),
        };
        let queries = triples(list(queries, query_count));
        if queries.iter().flatten().any(|v| !v.is_finite()) {
            return Err(());
        }
        surface_foot::run(job, &queries, reach).map_err(|_| ())
    });
    match result {
        Ok(Ok(feet)) => {
            if n_queries > 0 {
                let out = std::slice::from_raw_parts_mut(out, n_queries * surface_foot::ROW);
                for (slot, foot) in out.chunks_exact_mut(surface_foot::ROW).zip(&feet) {
                    slot.copy_from_slice(&foot.row());
                }
            }
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// Distance of whole segments from the exact surfaces and edges of a part
/// (`surface_foot/segment.rs`): per segment the smallest distance between any of its
/// points and the part – or "undecided", or "inside". Prepares the part and answers in one
/// call; callers that ask often use the program's server mode (ops 29 or 31, then 32),
/// which keeps the prepared part.
///
/// * `shapes`, `numbers`, `points`, `triangles`, `faces`, `tolerance`: the surfaces and
///   the mesh, as for `cam_kernel_surface_foot`
/// * `curve_shapes`: `2 * n_curves` counts – per edge curve degree and poles;
///   `curve_numbers`: `n_curve_numbers` doubles – per curve the range in use (from, to),
///   the knots, the poles (x, y, z), the weights. `n_curves` may be 0: segments whose
///   closest point lies on an edge are then undecided
/// * `segments`: `6 * n_segments` doubles (from x, y, z, to x, y, z); `reach`: farther
///   segments are "too far"
/// * `solid`: not 0 – the part is a solid: a segment in it is "inside", and the mesh must
///   be a closed skin for any answer but "touches"; 0 – only the distance to the surfaces
/// * `out`: `6 * n_segments` doubles – status (0 sure, 1 undecided, 2 too far, 4 inside),
///   distance, t along the segment, x, y, z of the closest point of the part
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
pub unsafe extern "C" fn cam_kernel_segment_distance(
    shapes: *const u64,
    n_surfaces: usize,
    numbers: *const f64,
    n_numbers: usize,
    curve_shapes: *const u64,
    n_curves: usize,
    curve_numbers: *const f64,
    n_curve_numbers: usize,
    points: *const f64,
    n_points: usize,
    triangles: *const u32,
    faces: *const u32,
    n_triangles: usize,
    tolerance: f64,
    segments: *const f64,
    n_segments: usize,
    reach: f64,
    solid: i32,
    out: *mut f64,
    threads: u32,
) -> i32 {
    let (
        Some(shape_count),
        Some(curve_count),
        Some(point_count),
        Some(corner_count),
        Some(segment_count),
    ) = (
        n_surfaces.checked_mul(4),
        n_curves.checked_mul(2),
        n_points.checked_mul(3),
        n_triangles.checked_mul(3),
        n_segments.checked_mul(6),
    )
    else {
        return CAM_KERNEL_BAD_ARGUMENT;
    };
    if (n_surfaces > 0 && shapes.is_null())
        || (n_numbers > 0 && numbers.is_null())
        || (n_curves > 0 && curve_shapes.is_null())
        || (n_curve_numbers > 0 && curve_numbers.is_null())
        || (n_points > 0 && points.is_null())
        || (n_triangles > 0 && (triangles.is_null() || faces.is_null()))
        || (n_segments > 0 && (segments.is_null() || out.is_null()))
    {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    crate::service::threads(threads);
    let result = std::panic::catch_unwind(|| {
        // An empty list may come with any pointer; never build a slice from it.
        unsafe fn list<'a, T>(p: *const T, count: usize) -> &'a [T] {
            if count == 0 {
                &[]
            } else {
                std::slice::from_raw_parts(p, count)
            }
        }
        let shapes: Vec<[u64; 4]> = list(shapes, shape_count)
            .chunks_exact(4)
            .map(|c| [c[0], c[1], c[2], c[3]])
            .collect();
        let curve_shapes: Vec<[u64; 2]> = list(curve_shapes, curve_count)
            .chunks_exact(2)
            .map(|c| [c[0], c[1]])
            .collect();
        let job = FootJob {
            surfaces: nurbs::unpack(&shapes, list(numbers, n_numbers)).map_err(|_| ())?,
            points: list(points, point_count)
                .chunks_exact(3)
                .map(|c| [c[0], c[1], c[2]])
                .collect(),
            triangles: list(triangles, corner_count)
                .chunks_exact(3)
                .map(|c| [c[0], c[1], c[2]])
                .collect(),
            faces: list(faces, n_triangles).to_vec(),
            tolerance,
            curves: nurbs::unpack_curves(&curve_shapes, list(curve_numbers, n_curve_numbers))
                .map_err(|_| ())?,
        };
        let segments: Vec<[f64; 6]> = list(segments, segment_count)
            .chunks_exact(6)
            .map(|c| [c[0], c[1], c[2], c[3], c[4], c[5]])
            .collect();
        if segments.iter().flatten().any(|v| !v.is_finite()) {
            return Err(());
        }
        surface_foot::check_reach(reach).map_err(|_| ())?;
        let base = surface_foot::base(job).map_err(|_| ())?;
        Ok(surface_foot::segment::run_on(
            &base,
            &segments,
            reach,
            solid != 0,
        ))
    });
    match result {
        Ok(Ok(answers)) => {
            if n_segments > 0 {
                let row = surface_foot::segment::ROW;
                let out = std::slice::from_raw_parts_mut(out, n_segments * row);
                for (slot, answer) in out.chunks_exact_mut(row).zip(&answers) {
                    slot.copy_from_slice(&answer.row());
                }
            }
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// Adaptive clearing (`adaptive.rs`, a port of FreeCAD's `Adaptive2d`): tool paths that
/// clear an area of the plane with a constant cut.
///
/// * `counts`: `n_stock + n_area + n_cleared` point counts – the polygons of the stock, of
///   the area to clear and of what is cleared already, in that order
/// * `points`: `2 * n_points` doubles (x, y) in mm, polygon after polygon; `n_points` is
///   the sum of `counts`
/// * `op_type`: 0 (clearing inside); the original's other modes are refused
/// * `out`, `capacity`: room for `capacity` doubles; the result as one row of numbers
///   (`adaptive::flatten`, described in the header)
/// * `count`: set to the length of the result; if larger than `capacity`, nothing was
///   written – call again with a larger buffer (the same job gives the same result)
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn cam_kernel_adaptive_clearing(
    counts: *const u64,
    n_stock: usize,
    n_area: usize,
    n_cleared: usize,
    points: *const f64,
    n_points: usize,
    op_type: u32,
    tool_diameter: f64,
    step_over_factor: f64,
    tolerance: f64,
    helix_diameter: f64,
    helix_min_diameter: f64,
    stock_to_leave: f64,
    keep_tool_down_dist_ratio: f64,
    force_inside_out: i32,
    finishing_profile: i32,
    threads: u32,
    out: *mut f64,
    capacity: usize,
    count: *mut usize,
) -> i32 {
    let Some(n_polygons) = n_stock
        .checked_add(n_area)
        .and_then(|n| n.checked_add(n_cleared))
    else {
        return CAM_KERNEL_BAD_ARGUMENT;
    };
    if count.is_null()
        || (n_polygons > 0 && counts.is_null())
        || (n_points > 0 && points.is_null())
        || (capacity > 0 && out.is_null())
        || op_type != 0
        || n_points > adaptive::MAX_POINTS
    {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    let result = std::panic::catch_unwind(|| {
        let counts: &[u64] = if n_polygons == 0 {
            &[]
        } else {
            std::slice::from_raw_parts(counts, n_polygons)
        };
        let mut total: u64 = 0;
        for &c in counts {
            total = total.checked_add(c).ok_or(())?;
        }
        if total != n_points as u64 {
            return Err(());
        }
        let flat: &[f64] = if n_points == 0 {
            &[]
        } else {
            std::slice::from_raw_parts(points, n_points * 2)
        };
        let mut at = 0;
        let mut polygons = counts.iter().map(|&c| {
            let path: Vec<[f64; 2]> = flat[at * 2..(at + c as usize) * 2]
                .chunks_exact(2)
                .map(|p| [p[0], p[1]])
                .collect();
            at += c as usize;
            path
        });
        let stock_paths: Vec<_> = polygons.by_ref().take(n_stock).collect();
        let paths: Vec<_> = polygons.by_ref().take(n_area).collect();
        let cleared_paths: Vec<_> = polygons.collect();
        let job = AdaptiveJob {
            tool_diameter,
            helix_ramp_target_diameter: helix_diameter,
            helix_ramp_min_diameter: helix_min_diameter,
            step_over_factor,
            tolerance,
            stock_to_leave,
            force_inside_out: force_inside_out != 0,
            finishing_profile: finishing_profile != 0,
            keep_tool_down_dist_ratio,
            op_type: OperationType::ClearingInside,
            stock_paths,
            paths,
            cleared_paths,
        };
        crate::service::threads(threads);
        adaptive::run(&job)
            .map(|regions| adaptive::flatten(&regions))
            .map_err(|_| ())
    });
    match result {
        Ok(Ok(values)) => {
            *count = values.len();
            if values.len() <= capacity && !values.is_empty() {
                std::slice::from_raw_parts_mut(out, values.len()).copy_from_slice(&values);
            }
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// The pieces of a tool profile, 8 doubles each.
unsafe fn segments_of(segments: *const f64, n_segments: usize) -> Result<Vec<Segment>, ()> {
    let n = n_segments.checked_mul(8).ok_or(())?;
    std::slice::from_raw_parts(segments, n)
        .chunks_exact(8)
        .map(|c| Segment::from_wire(c).map_err(|_| ()))
        .collect()
}

/// What a roughing path around the rotary axis leaves on the bar (`bar_rest.rs`,
/// `vierachs_schlichten.rest_nach`).
///
/// * `path`: `4 * n_points` doubles (a, radius of the tip, phi in radians, q); a row whose
///   first number is NaN separates stretches
/// * `segments`: the tool profile as in `cam_kernel_stock_cut`
/// * `out`: `na * nphi` doubles
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn cam_kernel_bar_rest(
    na: usize,
    nphi: usize,
    stock: f64,
    a_from: f64,
    da: f64,
    arc: f64,
    path: *const f64,
    n_points: usize,
    segments: *const f64,
    n_segments: usize,
    threads: u32,
    out: *mut f64,
) -> i32 {
    if (n_points > 0 && path.is_null()) || segments.is_null() || out.is_null() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    let result = std::panic::catch_unwind(|| {
        let n = n_points.checked_mul(4).ok_or(())?;
        let path = if n == 0 {
            &[]
        } else {
            std::slice::from_raw_parts(path, n)
        };
        let job = RestJob {
            raster: Raster {
                na,
                nphi,
                a_from,
                da,
            },
            stock,
            arc,
            path: path
                .chunks_exact(4)
                .map(|c| [c[0], c[1], c[2], c[3]])
                .collect(),
            form: segments_of(segments, n_segments)?,
        };
        crate::service::threads(threads);
        bar_rest::rest(&job).map_err(|_| ())
    });
    match result {
        Ok(Ok(radii)) => {
            std::slice::from_raw_parts_mut(out, radii.len()).copy_from_slice(&radii);
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// How deep the tip of a tool may go over a rest on the bar (`bar_rest.rs`,
/// `vierachs_bahn.tiefste_stueck`).
///
/// * `rest`, `out`: `na * nphi` doubles
/// * `dphi`: angle between two columns (radians); `around`: columns looked at to either side
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn cam_kernel_bar_lowest_tip(
    na: usize,
    nphi: usize,
    da: f64,
    dphi: f64,
    around: usize,
    rest: *const f64,
    segments: *const f64,
    n_segments: usize,
    threads: u32,
    out: *mut f64,
) -> i32 {
    if rest.is_null() || segments.is_null() || out.is_null() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    let result = std::panic::catch_unwind(|| {
        let cells = na.checked_mul(nphi).ok_or(())?;
        let job = LowestJob {
            na,
            nphi,
            da,
            dphi,
            around,
            rest: std::slice::from_raw_parts(rest, cells).to_vec(),
            form: segments_of(segments, n_segments)?,
        };
        crate::service::threads(threads);
        bar_rest::lowest(&job).map_err(|_| ())
    });
    match result {
        Ok(Ok(tips)) => {
            std::slice::from_raw_parts_mut(out, tips.len()).copy_from_slice(&tips);
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}

/// Which points of a spiral with the cross axis stay (`cross_chain.rs`,
/// `vierachs_bahn._zusammen_quer`).
///
/// * `x`, `q`, `psi`, `normal`: `n` doubles each (radius of the tip, cross axis, rotary axis
///   in degrees, direction of the surface normal in the part in radians)
/// * `fixed`: `n_fixed` indices that stay, ascending from 0 to `n - 1`
/// * `limits`: 4 doubles (ball radius, tolerance outside, inside, sideways)
/// * `most`: longest stretch in points
/// * `keep_out`: `n` bytes, 1 where the point stays
///
/// # Safety
/// All pointers must be valid for the sizes given above.
#[no_mangle]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn cam_kernel_cross_axis_chain(
    n: usize,
    x: *const f64,
    q: *const f64,
    psi: *const f64,
    normal: *const f64,
    fixed: *const u64,
    n_fixed: usize,
    limits: *const f64,
    most: usize,
    threads: u32,
    keep_out: *mut u8,
) -> i32 {
    if [x, q, psi, normal, limits].iter().any(|p| p.is_null())
        || fixed.is_null()
        || keep_out.is_null()
    {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
    let result = std::panic::catch_unwind(|| {
        let take = |p: *const f64| std::slice::from_raw_parts(p, n).to_vec();
        let limits = std::slice::from_raw_parts(limits, 4);
        let job = CrossChainJob {
            x: take(x),
            q: take(q),
            psi: take(psi),
            normal: take(normal),
            fixed: std::slice::from_raw_parts(fixed, n_fixed)
                .iter()
                .map(|&f| usize::try_from(f).map_err(|_| ()))
                .collect::<Result<_, _>>()?,
            most,
            radius: limits[0],
            tolerance: limits[1],
            inside: limits[2],
            sideways: limits[3],
        };
        crate::service::threads(threads);
        cross_chain::run(&job).map_err(|_| ())
    });
    match result {
        Ok(Ok(stay)) => {
            let keep = std::slice::from_raw_parts_mut(keep_out, n);
            keep.fill(0);
            stay.iter().for_each(|&k| keep[k] = 1);
            CAM_KERNEL_OK
        }
        Ok(Err(())) => CAM_KERNEL_BAD_ARGUMENT,
        Err(_) => CAM_KERNEL_INTERNAL,
    }
}
