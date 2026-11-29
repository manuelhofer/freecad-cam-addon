//! C interface. Declared for C and C++ in `include/cam_kernel.h`.
//!
//! Rules of this interface:
//! * plain C types and caller-owned buffers only – the library never hands out memory
//!   that the caller would have to free
//! * every function returns a status code; 0 is success
//! * a panic inside the library never crosses into the caller: it becomes
//!   `CAM_KERNEL_INTERNAL`

use crate::dropcutter::{self, DropCutterJob};
use crate::profile::{Profile, Segment};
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
    if points.is_null() || triangles.is_null() || rows.is_null() || segments.is_null() || out.is_null() {
        return CAM_KERNEL_BAD_ARGUMENT;
    }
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
            triangles: triangles.chunks_exact(3).map(|c| [c[0], c[1], c[2]]).collect(),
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
