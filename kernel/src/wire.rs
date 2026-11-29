//! Wire format between a caller and the program `cam-kernel`. Everything is
//! little-endian. One request on standard input, one reply on standard output.
//!
//! Every request starts with the same head; the body depends on the operation:
//!
//! ```text
//! magic      8 bytes  "CAMKERN1"
//! op         u32      which operation (see OPERATIONS below)
//! threads    u32      0 = all cores
//! flags      u32      meaning depends on the operation
//! reserved   u32      0
//! body       ...
//! ```
//!
//! **op 1 – drop cutter** (`dropcutter.rs`). flags bit 0: lines run along x.
//! ```text
//! n_points   u64
//! n_tris     u64
//! n_rows     u64      number of lines (v values)
//! count      u64      number of stations along each line
//! n_pieces   u64      pieces of the tool profile
//! u0         f64      first station along the line
//! step       f64      distance between stations
//! points     f64 × 3 × n_points   (x, y, z)
//! triangles  u32 × 3 × n_tris     (point indices)
//! rows       f64 × n_rows         (v of each line)
//! profile    f64 × 8 × n_pieces   (see below)
//! ```
//! Reply: grid `count × n_rows`, `-inf` where the tool touches nothing.
//!
//! **op 2 – cut stock** (`stock.rs`). flags: 0.
//! ```text
//! n_x        u64      cells along x
//! n_y        u64      cells along y
//! n_moves    u64      straight moves of the tool tip
//! n_pieces   u64
//! step       f64      distance between cells
//! substep    f64      largest distance between two pressed tool positions
//! x          f64 × n_x            cell centres
//! y          f64 × n_y
//! heights    f64 × n_x × n_y      heights[i * n_y + j]; -inf = no stock
//! moves      f64 × 6 × n_moves    (from x, y, z, to x, y, z)
//! profile    f64 × 8 × n_pieces
//! ```
//! Reply: grid `n_x × n_y`, the heights after cutting.
//!
//! **op 3 – mesh heights** (`raster.rs`). flags bit 0: a centre on an edge counts for no
//! triangle (inside only).
//! ```text
//! n_points   u64
//! n_tris     u64
//! n_x        u64
//! n_y        u64
//! points     f64 × 3 × n_points
//! triangles  u32 × 3 × n_tris
//! x          f64 × n_x            cell centres, ascending
//! y          f64 × n_y
//! ```
//! Reply: grid `n_x × n_y`, the top of the mesh above each centre; `-inf` where there is
//! none.
//!
//! **op 4 – drop cutter for poses** (`poses.rs`). flags: 0.
//! ```text
//! n_points   u64
//! n_tris     u64
//! n_poses    u64
//! n_pieces   u64
//! points     f64 × 3 × n_points   (a, u, v): along the rotary axis and across it
//! triangles  u32 × 3 × n_tris
//! poses      f64 × 3 × n_poses    (phi in radians, q sideways, a along)
//! profile    f64 × 8 × n_pieces
//! ```
//! Reply: grid `n_poses × 1`, the height of the tip along the tool axis; `-inf` where
//! the tool touches nothing.
//!
//! **op 5 – capsule distances** (`capsules.rs`). flags: 0.
//! ```text
//! n_points   u64
//! n_tris     u64
//! n_segments u64
//! reach      f64      triangles farther than this are not looked at
//! stop       f64      a segment may stop once below this (-inf: exact)
//! points     f64 × 3 × n_points
//! triangles  u32 × 3 × n_tris
//! segments   f64 × 8 × n_segments (from x, y, z, to x, y, z, radius, flat 0/1)
//! ```
//! Reply: grid `n_segments × 1`, the distance of each body from the mesh (negative: how
//! deep the mesh reaches into it), at most `reach − radius`.
//!
//! **op 6 – mesh section** (`section.rs`). flags: 0.
//! ```text
//! n_points   u64
//! n_tris     u64
//! n_planes   u64
//! points     f64 × 3 × n_points
//! triangles  u32 × 3 × n_tris
//! planes     f64 × 12 × n_planes  (origin 3, normal 3, u axis 3, v axis 3)
//! ```
//! Reply: grid `n_segments × 5`, one row per segment: plane index, u0, v0, u1, v1 – the
//! segments in the plane's own coordinates, not chained.
//!
//! **op 7 – voxel bar** (`voxelbar.rs`). flags bit 0: ball (otherwise flat end mill).
//! ```text
//! na         u64      slices along the bar
//! ny         u64      cells across (ny × ny)
//! n_moves    u64
//! radius     f64      bar radius
//! a_from     f64      start of the bar along the axis
//! h          f64      voxel size
//! tool       f64      tool radius
//! material   u8 × na × ny × ny   1 = stock; index (i·ny + j)·ny + k
//! moves      f64 × 4 × n_moves   (a, x, q, ψ in degrees)
//! ```
//! Reply: status 2 – grid `n_moves × 1` (voxels removed per move, the first 0) followed
//! by the bar afterwards as bytes.
//!
//! **op 8 – stock cut, measured** (`stock.rs`, `HeightField::cut_measured`). flags: 0.
//! The body of op 2, followed by `measured  u8 × n_moves` (1 = measure this move). The
//! moves run in order; reply: grid `(n_x · n_y + n_moves) × 1` – the heights afterwards,
//! then per move the weighted removed height sum (NaN where not measured).
//!
//! **op 9 – store a height field** (server mode only, `service.rs`). flags: 0.
//! ```text
//! key        u64      chosen by the caller
//! n_x, n_y   u64
//! step       f64
//! x, y       f64 × n_x, f64 × n_y
//! heights    f64 × n_x × n_y
//! ```
//! Reply: grid 1 × 1 (the key).
//!
//! **op 10 – cut the stored field** (server mode only). flags: 0.
//! ```text
//! key        u64
//! n_moves    u64
//! n_pieces   u64
//! substep    f64
//! moves      f64 × 6 × n_moves
//! profile    f64 × 8 × n_pieces
//! ```
//! Reply: grid `(4 + rows · columns) × 1` – i0, i1, j0, j1 of the window that may have
//! changed, then its heights row by row. Error "unknown field" when the key is not
//! (or no longer) stored – the caller stores it again.
//!
//! **op 11 – store a mesh for poses** (server mode only). flags: 0.
//! ```text
//! key        u64      chosen by the caller
//! n_points   u64
//! n_tris     u64
//! points     f64 × 3 × n_points   (a, u, v) as for op 4
//! triangles  u32 × 3 × n_tris
//! ```
//! Reply: grid 1 × 1 (the key).
//!
//! **op 12 – drop cutter for poses on the stored mesh** (server mode only). flags: 0.
//! ```text
//! key        u64
//! n_poses    u64
//! n_pieces   u64
//! poses      f64 × 3 × n_poses
//! profile    f64 × 8 × n_pieces
//! ```
//! Reply: as op 4. Error "unknown mesh" when the key is not (or no longer) stored.
//!
//! **op 13 – store a mesh for capsules** (server mode only). flags: 0.
//! ```text
//! key        u64
//! n_points   u64
//! n_tris     u64
//! points     f64 × 3 × n_points
//! triangles  u32 × 3 × n_tris
//! ```
//! Reply: grid 1 × 1 (the key).
//!
//! **op 14 – capsule distances on the stored mesh** (server mode only). flags: 0.
//! ```text
//! key        u64
//! n_segments u64
//! reach      f64
//! stop       f64
//! segments   f64 × 8 × n_segments
//! ```
//! Reply: as op 5. Error "unknown mesh" when the key is not (or no longer) stored.
//!
//! **op 15 – coverage of surface cells by capsules** (`src/coverage.rs`). flags: 0.
//! ```text
//! n_cells    u64
//! n_segments u64
//! cell       f64      size of the candidate grid in XY
//! reach      f64      how far a capsule reaches for the grid (ball radius)
//! covered    f64      radius a corner must lie within
//! lift       f64      corners are lifted by this in z
//! max_depth  u64      how often a cell may be split into four
//! cells      f64 × 9 × n_cells      three corners each
//! segments   f64 × 6 × n_segments   from, to
//! ```
//! Reply: grid n_cells × 1 – 1 where the cell is not covered, else 0.
//!
//! **op 16 – exact sweep of a ball or flat end mill through a height field**
//! (`src/sweep.rs`). flags: bit 0 = ball end mill (else flat end).
//! ```text
//! nx         u64
//! ny         u64
//! n_points   u64
//! z_from     f64      stock bottom
//! step       f64      grid spacing
//! radius     f64
//! x          f64 × nx
//! y          f64 × ny
//! heights    f64 × nx × ny      heights[ix * ny + iy]
//! points     f64 × 3 × n_points  tool tip; move i is point i → i + 1
//! ```
//! Reply: grid `(nx · ny + n_points − 1) × 1` – the heights after all moves, then the
//! volume each move took.
//!
//! **op 17 – contour lines of a grid field** (`src/contour.rs`). flags: bit 0 = a blocked
//! mask follows.
//! ```text
//! nx         u64
//! ny         u64
//! level      f64
//! xs         f64 × nx            evenly spaced
//! ys         f64 × ny            evenly spaced
//! field      f64 × nx × ny       field[ix * ny + iy]
//! blocked    u8 × nx × ny        only with flag bit 0; non-zero = blocked
//! ```
//! Reply: grid `k × 1` – the number of lines, then per line: number of points, closed
//! (0/1), x0, y0, x1, y1, …
//!
//! **Tool profile**, one piece = 8 doubles, from the tip outwards:
//! kind (0 flat, 1 line, 2 arc, 3 hollow), rho_from, rho_to, z_from, z_to, centre_rho,
//! centre_z, radius.
//!
//! **Reply**
//! ```text
//! magic   8 bytes "CAMKOUT1"
//! status  u32     0 = grid, 1 = error, 2 = grid followed by bytes
//! -- status 0 --
//! n_a     u64
//! n_b     u64
//! values  f64 × n_a × n_b      values[a * n_b + b]
//! -- status 1 --
//! length  u64
//! message UTF-8
//! -- status 2 --
//! as status 0, then
//! length  u64
//! bytes   u8 × length
//! ```
//!
//! ## Adding an operation
//!
//! 1. Write the computation as a module of the library (plain Rust, no I/O).
//! 2. Give it the next free number in `OPERATIONS`, describe its body above, add a
//!    variant to `Request` and a `parse_…` function below.
//! 3. Answer it in `src/main.rs` (one `match` arm).
//! 4. Offer it in `ffi.rs` and `include/cam_kernel.h` for C and C++ callers.
//! 5. Add the Python side in `camaddon/kern.py` and a comparison test in `tests/`.
//!
//! Numbers of operations and the layout of existing bodies never change; a new need gets
//! a new number. Old callers keep working with new kernels.

use crate::capsules::CapsulesJob;
use crate::contour::ContourJob;
use crate::coverage::CoverageJob;
use crate::dropcutter::DropCutterJob;
use crate::poses::PosesJob;
use crate::profile::{Profile, Segment};
use crate::raster::MeshHeightsJob;
use crate::section::SectionJob;
use crate::stock::{HeightField, Move};
use crate::sweep::SweepJob;
use crate::voxelbar::VoxelBarJob;

pub const MAGIC_IN: &[u8; 8] = b"CAMKERN1";
pub const MAGIC_OUT: &[u8; 8] = b"CAMKOUT1";
/// (number, name) of every operation this kernel knows; `cam-kernel --operations` prints it.
pub const OPERATIONS: &[(u32, &str)] = &[
    (OP_DROPCUTTER, "dropcutter"),
    (OP_STOCK_CUT, "stock-cut"),
    (OP_MESH_HEIGHTS, "mesh-heights"),
    (OP_POSES, "dropcutter-poses"),
    (OP_CAPSULES, "capsule-distance"),
    (OP_SECTION, "mesh-section"),
    (OP_VOXEL_BAR, "voxel-bar"),
    (OP_STOCK_MEASURED, "stock-cut-measured"),
    (OP_STORE_FIELD, "store-field"),
    (OP_CUT_STORED, "cut-stored-field"),
    (OP_STORE_MESH, "store-mesh"),
    (OP_POSES_STORED, "dropcutter-poses-stored"),
    (OP_STORE_CAPSULE_MESH, "store-capsule-mesh"),
    (OP_CAPSULES_STORED, "capsule-distance-stored"),
    (OP_COVERAGE, "capsule-coverage"),
    (OP_SWEEP, "sweep-cut"),
    (OP_CONTOUR, "contour-lines"),
];
const OP_DROPCUTTER: u32 = 1;
const OP_STOCK_CUT: u32 = 2;
const OP_MESH_HEIGHTS: u32 = 3;
const OP_POSES: u32 = 4;
const OP_CAPSULES: u32 = 5;
const OP_SECTION: u32 = 6;
const OP_VOXEL_BAR: u32 = 7;
const OP_STOCK_MEASURED: u32 = 8;
const OP_STORE_FIELD: u32 = 9;
const OP_CUT_STORED: u32 = 10;
const OP_STORE_MESH: u32 = 11;
const OP_POSES_STORED: u32 = 12;
const OP_STORE_CAPSULE_MESH: u32 = 13;
const OP_CAPSULES_STORED: u32 = 14;
const OP_COVERAGE: u32 = 15;
const OP_SWEEP: u32 = 16;
const OP_CONTOUR: u32 = 17;

pub struct StockCutJob {
    pub threads: u32,
    pub field: HeightField,
    pub moves: Vec<Move>,
    pub substep: f64,
    pub profile: Profile,
}

pub enum Request {
    DropCutter(DropCutterJob),
    StockCut(StockCutJob),
    MeshHeights(MeshHeightsJob),
    Poses(PosesJob),
    Capsules(CapsulesJob),
    Section(SectionJob),
    VoxelBar(VoxelBarJob),
    StockMeasured(StockCutJob, Vec<bool>),
    Coverage(CoverageJob),
    Sweep(SweepJob),
    Contour(ContourJob),
}

struct Reader<'a> {
    data: &'a [u8],
    at: usize,
}

impl<'a> Reader<'a> {
    fn take(&mut self, n: usize) -> Result<&'a [u8], String> {
        let end = self.at.checked_add(n).ok_or("request too large")?;
        if end > self.data.len() {
            return Err(format!(
                "request truncated: need {end} bytes, got {}",
                self.data.len()
            ));
        }
        let part = &self.data[self.at..end];
        self.at = end;
        Ok(part)
    }
    fn u32(&mut self) -> Result<u32, String> {
        Ok(u32::from_le_bytes(self.take(4)?.try_into().unwrap()))
    }
    fn u64(&mut self) -> Result<u64, String> {
        Ok(u64::from_le_bytes(self.take(8)?.try_into().unwrap()))
    }
    fn f64(&mut self) -> Result<f64, String> {
        Ok(f64::from_le_bytes(self.take(8)?.try_into().unwrap()))
    }
    fn f64s(&mut self, n: usize) -> Result<Vec<f64>, String> {
        let bytes = self.take(n.checked_mul(8).ok_or("request too large")?)?;
        Ok(bytes
            .chunks_exact(8)
            .map(|c| f64::from_le_bytes(c.try_into().unwrap()))
            .collect())
    }
    fn u32s(&mut self, n: usize) -> Result<Vec<u32>, String> {
        let bytes = self.take(n.checked_mul(4).ok_or("request too large")?)?;
        Ok(bytes
            .chunks_exact(4)
            .map(|c| u32::from_le_bytes(c.try_into().unwrap()))
            .collect())
    }
}

impl<'a> Reader<'a> {
    fn count(&mut self) -> Result<usize, String> {
        usize::try_from(self.u64()?).map_err(|_| "request too large".to_string())
    }
    /// Points and triangles of a mesh; every triangle index is checked.
    #[allow(clippy::type_complexity)]
    fn mesh(
        &mut self,
        n_points: usize,
        n_tris: usize,
    ) -> Result<(Vec<[f64; 3]>, Vec<[u32; 3]>), String> {
        let flat = self.f64s(n_points.checked_mul(3).ok_or("request too large")?)?;
        let points: Vec<[f64; 3]> = flat.chunks_exact(3).map(|c| [c[0], c[1], c[2]]).collect();
        let flat = self.u32s(n_tris.checked_mul(3).ok_or("request too large")?)?;
        let triangles: Vec<[u32; 3]> = flat.chunks_exact(3).map(|c| [c[0], c[1], c[2]]).collect();
        if let Some(bad) = triangles
            .iter()
            .flatten()
            .find(|&&i| i as usize >= n_points)
        {
            return Err(format!(
                "triangle refers to point {bad}, but there are {n_points}"
            ));
        }
        Ok((points, triangles))
    }
    fn profile(&mut self, pieces: usize) -> Result<Profile, String> {
        let flat = self.f64s(pieces.checked_mul(8).ok_or("request too large")?)?;
        let segments: Vec<Segment> = flat
            .chunks_exact(8)
            .map(Segment::from_wire)
            .collect::<Result<_, _>>()?;
        Profile::new(segments)
    }
}

impl Request {
    pub fn parse(data: &[u8]) -> Result<Request, String> {
        let mut r = Reader { data, at: 0 };
        if r.take(8)? != MAGIC_IN {
            return Err("not a cam-kernel request (wrong magic)".into());
        }
        let op = r.u32()?;
        let threads = r.u32()?;
        let flags = r.u32()?;
        let _reserved = r.u32()?;
        match op {
            OP_DROPCUTTER => parse_drop_cutter(&mut r, threads, flags).map(Request::DropCutter),
            OP_STOCK_CUT => parse_stock_cut(&mut r, threads).map(Request::StockCut),
            OP_MESH_HEIGHTS => parse_mesh_heights(&mut r, threads, flags).map(Request::MeshHeights),
            OP_POSES => parse_poses(&mut r, threads).map(Request::Poses),
            OP_CAPSULES => parse_capsules(&mut r, threads).map(Request::Capsules),
            OP_SECTION => parse_section(&mut r, threads).map(Request::Section),
            OP_VOXEL_BAR => parse_voxel_bar(&mut r, flags).map(Request::VoxelBar),
            OP_STOCK_MEASURED => {
                let job = parse_stock_cut(&mut r, threads)?;
                let measured = r.take(job.moves.len())?.iter().map(|&b| b != 0).collect();
                Ok(Request::StockMeasured(job, measured))
            }
            OP_COVERAGE => parse_coverage(&mut r, threads).map(Request::Coverage),
            OP_SWEEP => parse_sweep(&mut r, threads, flags).map(Request::Sweep),
            OP_CONTOUR => parse_contour(&mut r, flags).map(Request::Contour),
            OP_STORE_FIELD
            | OP_CUT_STORED
            | OP_STORE_MESH
            | OP_POSES_STORED
            | OP_STORE_CAPSULE_MESH
            | OP_CAPSULES_STORED => Err("this operation needs the server mode (--serve)".into()),
            other => Err(format!("unknown operation {other}")),
        }
    }
}

fn parse_drop_cutter(r: &mut Reader, threads: u32, flags: u32) -> Result<DropCutterJob, String> {
    let n_points = r.count()?;
    let n_tris = r.count()?;
    let n_rows = r.count()?;
    let count = r.count()?;
    let n_pieces = r.count()?;
    let u0 = r.f64()?;
    let step = r.f64()?;
    let (points, triangles) = r.mesh(n_points, n_tris)?;
    let rows = r.f64s(n_rows)?;
    let profile = r.profile(n_pieces)?;
    if !(step > 0.0) || !u0.is_finite() {
        return Err("step must be positive and u0 finite".into());
    }
    Ok(DropCutterJob {
        threads,
        along_x: flags & 1 != 0,
        points,
        triangles,
        rows,
        count,
        u0,
        step,
        profile,
    })
}

fn parse_stock_cut(r: &mut Reader, threads: u32) -> Result<StockCutJob, String> {
    let n_x = r.count()?;
    let n_y = r.count()?;
    let n_moves = r.count()?;
    let n_pieces = r.count()?;
    let step = r.f64()?;
    let substep = r.f64()?;
    let x = r.f64s(n_x)?;
    let y = r.f64s(n_y)?;
    let heights = r.f64s(n_x.checked_mul(n_y).ok_or("request too large")?)?;
    let flat = r.f64s(n_moves.checked_mul(6).ok_or("request too large")?)?;
    let moves: Vec<Move> = flat
        .chunks_exact(6)
        .map(|c| Move {
            from: [c[0], c[1], c[2]],
            to: [c[3], c[4], c[5]],
        })
        .collect();
    let profile = r.profile(n_pieces)?;
    if !(step > 0.0) || !(substep > 0.0) {
        return Err("step and substep must be positive".into());
    }
    if flat.iter().any(|v| !v.is_finite()) {
        return Err("a move is not finite".into());
    }
    Ok(StockCutJob {
        threads,
        field: HeightField {
            x,
            y,
            step,
            heights,
        },
        moves,
        substep,
        profile,
    })
}

fn parse_mesh_heights(r: &mut Reader, threads: u32, flags: u32) -> Result<MeshHeightsJob, String> {
    let n_points = r.count()?;
    let n_tris = r.count()?;
    let n_x = r.count()?;
    let n_y = r.count()?;
    let (points, triangles) = r.mesh(n_points, n_tris)?;
    let x = r.f64s(n_x)?;
    let y = r.f64s(n_y)?;
    if x.windows(2).any(|w| !(w[0] <= w[1])) || y.windows(2).any(|w| !(w[0] <= w[1])) {
        return Err("cell centres must be ascending".into());
    }
    Ok(MeshHeightsJob {
        threads,
        points,
        triangles,
        x,
        y,
        inside_only: flags & 1 != 0,
    })
}

fn parse_poses(r: &mut Reader, threads: u32) -> Result<PosesJob, String> {
    let n_points = r.count()?;
    let n_tris = r.count()?;
    let n_poses = r.count()?;
    let n_pieces = r.count()?;
    let (points, triangles) = r.mesh(n_points, n_tris)?;
    let flat = r.f64s(n_poses.checked_mul(3).ok_or("request too large")?)?;
    if flat.iter().any(|v| !v.is_finite()) {
        return Err("a pose is not finite".into());
    }
    let poses: Vec<[f64; 3]> = flat.chunks_exact(3).map(|c| [c[0], c[1], c[2]]).collect();
    let profile = r.profile(n_pieces)?;
    Ok(PosesJob {
        threads,
        points,
        triangles,
        poses,
        profile,
    })
}

fn parse_capsules(r: &mut Reader, threads: u32) -> Result<CapsulesJob, String> {
    let n_points = r.count()?;
    let n_tris = r.count()?;
    let n_segments = r.count()?;
    let reach = r.f64()?;
    let stop = r.f64()?;
    let (points, triangles) = r.mesh(n_points, n_tris)?;
    let flat = r.f64s(n_segments.checked_mul(8).ok_or("request too large")?)?;
    if flat.iter().any(|v| !v.is_finite()) || !(reach > 0.0) || stop.is_nan() {
        return Err("segments and reach must be finite, reach positive".into());
    }
    let segments: Vec<[f64; 8]> = flat
        .chunks_exact(8)
        .map(|c| [c[0], c[1], c[2], c[3], c[4], c[5], c[6], c[7]])
        .collect();
    Ok(CapsulesJob {
        threads,
        points,
        triangles,
        segments,
        reach,
        stop,
    })
}

fn parse_coverage(r: &mut Reader, threads: u32) -> Result<CoverageJob, String> {
    let n_cells = r.count()?;
    let n_segments = r.count()?;
    let cell = r.f64()?;
    let reach = r.f64()?;
    let covered = r.f64()?;
    let lift = r.f64()?;
    let max_depth = u32::try_from(r.u64()?).map_err(|_| "max_depth too large".to_string())?;
    let flat = r.f64s(n_cells.checked_mul(9).ok_or("request too large")?)?;
    let cells: Vec<[[f64; 3]; 3]> = flat
        .chunks_exact(9)
        .map(|c| [[c[0], c[1], c[2]], [c[3], c[4], c[5]], [c[6], c[7], c[8]]])
        .collect();
    let seg = r.f64s(n_segments.checked_mul(6).ok_or("request too large")?)?;
    if flat.iter().chain(seg.iter()).any(|v| !v.is_finite())
        || !(cell > 0.0)
        || !(reach >= 0.0)
        || !covered.is_finite()
        || !lift.is_finite()
        || max_depth > 12
    {
        return Err(
            "cells and capsules must be finite, cell positive, max_depth at most 12".into(),
        );
    }
    // A capsule spanning too many grid cells would blow up the grid.
    let span = |a: f64, b: f64| ((a - b).abs() + 2.0 * reach) / cell + 2.0;
    if seg
        .chunks_exact(6)
        .any(|s| span(s[0], s[3]) * span(s[1], s[4]) > 1.0e6)
    {
        return Err("a capsule spans more than a million grid cells".into());
    }
    let segments: Vec<[f64; 6]> = seg
        .chunks_exact(6)
        .map(|c| [c[0], c[1], c[2], c[3], c[4], c[5]])
        .collect();
    Ok(CoverageJob {
        threads,
        cells,
        segments,
        cell,
        reach,
        covered,
        lift,
        max_depth,
    })
}

fn parse_sweep(r: &mut Reader, threads: u32, flags: u32) -> Result<SweepJob, String> {
    let nx = r.count()?;
    let ny = r.count()?;
    let n_points = r.count()?;
    let z_from = r.f64()?;
    let step = r.f64()?;
    let radius = r.f64()?;
    let x = r.f64s(nx)?;
    let y = r.f64s(ny)?;
    let heights = r.f64s(nx.checked_mul(ny).ok_or("request too large")?)?;
    let flat = r.f64s(n_points.checked_mul(3).ok_or("request too large")?)?;
    if !(radius > 0.0) || !(step > 0.0) || z_from.is_nan() {
        return Err("radius and step must be positive".into());
    }
    if x.iter().chain(&y).chain(&flat).any(|v| !v.is_finite()) {
        return Err("grid lines and points must be finite".into());
    }
    if x.windows(2).any(|w| w[0] > w[1]) || y.windows(2).any(|w| w[0] > w[1]) {
        return Err("grid lines must ascend".into());
    }
    let points = flat.chunks_exact(3).map(|c| [c[0], c[1], c[2]]).collect();
    Ok(SweepJob {
        threads,
        x,
        y,
        heights,
        z_from,
        step,
        points,
        radius,
        ball: flags & 1 != 0,
    })
}

fn parse_contour(r: &mut Reader, flags: u32) -> Result<ContourJob, String> {
    let nx = r.count()?;
    let ny = r.count()?;
    let level = r.f64()?;
    let xs = r.f64s(nx)?;
    let ys = r.f64s(ny)?;
    let cells = nx.checked_mul(ny).ok_or("request too large")?;
    let field = r.f64s(cells)?;
    let blocked = if flags & 1 != 0 {
        Some(r.take(cells)?.iter().map(|&b| b != 0).collect())
    } else {
        None
    };
    if !level.is_finite() || xs.iter().chain(&ys).any(|v| !v.is_finite()) {
        return Err("level and grid lines must be finite".into());
    }
    Ok(ContourJob {
        xs,
        ys,
        field,
        level,
        blocked,
    })
}

fn parse_section(r: &mut Reader, threads: u32) -> Result<SectionJob, String> {
    let n_points = r.count()?;
    let n_tris = r.count()?;
    let n_planes = r.count()?;
    let (points, triangles) = r.mesh(n_points, n_tris)?;
    let flat = r.f64s(n_planes.checked_mul(12).ok_or("request too large")?)?;
    if flat.iter().any(|v| !v.is_finite()) {
        return Err("a plane is not finite".into());
    }
    let planes: Vec<[f64; 12]> = flat
        .chunks_exact(12)
        .map(|c| {
            let mut p = [0.0; 12];
            p.copy_from_slice(c);
            p
        })
        .collect();
    Ok(SectionJob {
        threads,
        points,
        triangles,
        planes,
    })
}

fn parse_voxel_bar(r: &mut Reader, flags: u32) -> Result<VoxelBarJob, String> {
    let na = r.count()?;
    let ny = r.count()?;
    let n_moves = r.count()?;
    let radius = r.f64()?;
    let a_from = r.f64()?;
    let h = r.f64()?;
    let tool_radius = r.f64()?;
    let cells = na
        .checked_mul(ny)
        .and_then(|v| v.checked_mul(ny))
        .ok_or("request too large")?;
    let material = r.take(cells)?.to_vec();
    let flat = r.f64s(n_moves.checked_mul(4).ok_or("request too large")?)?;
    if !(h > 0.0) || !(radius > 0.0) || !(tool_radius > 0.0) || !a_from.is_finite() {
        return Err("bar and tool sizes must be positive".into());
    }
    if flat.iter().any(|v| !v.is_finite()) {
        return Err("a move is not finite".into());
    }
    let moves: Vec<[f64; 4]> = flat
        .chunks_exact(4)
        .map(|c| [c[0], c[1], c[2], c[3]])
        .collect();
    Ok(VoxelBarJob {
        radius,
        a_from,
        h,
        na,
        ny,
        material,
        moves,
        tool_radius,
        ball: flags & 1 != 0,
    })
}

/// Status 2: a grid followed by bytes (the voxel bar after cutting).
/// Requests that use the state of the server mode (`service::Server`).
pub enum StateRequest {
    StoreField {
        key: u64,
        field: HeightField,
    },
    CutStored {
        key: u64,
        moves: Vec<Move>,
        profile: Profile,
        substep: f64,
    },
    StoreMesh {
        key: u64,
        points: Vec<[f64; 3]>,
        triangles: Vec<[u32; 3]>,
    },
    PosesStored {
        key: u64,
        poses: Vec<[f64; 3]>,
        profile: Profile,
    },
    StoreCapsuleMesh {
        key: u64,
        points: Vec<[f64; 3]>,
        triangles: Vec<[u32; 3]>,
    },
    CapsulesStored {
        key: u64,
        segments: Vec<[f64; 8]>,
        reach: f64,
        stop: f64,
    },
}

impl StateRequest {
    /// None when the request is not one of these (answer it without state).
    pub fn parse(data: &[u8]) -> Option<Result<StateRequest, String>> {
        let mut r = Reader { data, at: 0 };
        if r.take(8).ok()? != MAGIC_IN {
            return None;
        }
        let op = r.u32().ok()?;
        let state = [
            OP_STORE_FIELD,
            OP_CUT_STORED,
            OP_STORE_MESH,
            OP_POSES_STORED,
            OP_STORE_CAPSULE_MESH,
            OP_CAPSULES_STORED,
        ];
        if !state.contains(&op) {
            return None;
        }
        let _threads = r.u32().ok()?;
        let _flags = r.u32().ok()?;
        let _reserved = r.u32().ok()?;
        Some(match op {
            OP_STORE_FIELD => parse_store_field(&mut r),
            OP_CUT_STORED => parse_cut_stored(&mut r),
            OP_STORE_MESH => parse_store_mesh(&mut r),
            OP_POSES_STORED => parse_poses_stored(&mut r),
            OP_STORE_CAPSULE_MESH => parse_store_mesh(&mut r).map(|s| match s {
                StateRequest::StoreMesh {
                    key,
                    points,
                    triangles,
                } => StateRequest::StoreCapsuleMesh {
                    key,
                    points,
                    triangles,
                },
                other => other,
            }),
            _ => parse_capsules_stored(&mut r),
        })
    }
}

fn parse_store_field(r: &mut Reader) -> Result<StateRequest, String> {
    let key = r.u64()?;
    let n_x = r.count()?;
    let n_y = r.count()?;
    let step = r.f64()?;
    let x = r.f64s(n_x)?;
    let y = r.f64s(n_y)?;
    let heights = r.f64s(n_x.checked_mul(n_y).ok_or("request too large")?)?;
    if !(step > 0.0) {
        return Err("step must be positive".into());
    }
    Ok(StateRequest::StoreField {
        key,
        field: HeightField {
            x,
            y,
            step,
            heights,
        },
    })
}

fn parse_store_mesh(r: &mut Reader) -> Result<StateRequest, String> {
    let key = r.u64()?;
    let n_points = r.count()?;
    let n_tris = r.count()?;
    let (points, triangles) = r.mesh(n_points, n_tris)?;
    if points.iter().flatten().any(|v| !v.is_finite()) {
        return Err("a point is not finite".into());
    }
    Ok(StateRequest::StoreMesh {
        key,
        points,
        triangles,
    })
}

fn parse_poses_stored(r: &mut Reader) -> Result<StateRequest, String> {
    let key = r.u64()?;
    let n_poses = r.count()?;
    let n_pieces = r.count()?;
    let flat = r.f64s(n_poses.checked_mul(3).ok_or("request too large")?)?;
    if flat.iter().any(|v| !v.is_finite()) {
        return Err("a pose is not finite".into());
    }
    let poses = flat.chunks_exact(3).map(|c| [c[0], c[1], c[2]]).collect();
    let profile = r.profile(n_pieces)?;
    Ok(StateRequest::PosesStored {
        key,
        poses,
        profile,
    })
}

fn parse_capsules_stored(r: &mut Reader) -> Result<StateRequest, String> {
    let key = r.u64()?;
    let n_segments = r.count()?;
    let reach = r.f64()?;
    let stop = r.f64()?;
    let flat = r.f64s(n_segments.checked_mul(8).ok_or("request too large")?)?;
    if flat.iter().any(|v| !v.is_finite()) || !(reach > 0.0) || stop.is_nan() {
        return Err("segments and reach must be finite, reach positive".into());
    }
    let segments = flat
        .chunks_exact(8)
        .map(|c| [c[0], c[1], c[2], c[3], c[4], c[5], c[6], c[7]])
        .collect();
    Ok(StateRequest::CapsulesStored {
        key,
        segments,
        reach,
        stop,
    })
}

fn parse_cut_stored(r: &mut Reader) -> Result<StateRequest, String> {
    let key = r.u64()?;
    let n_moves = r.count()?;
    let n_pieces = r.count()?;
    let substep = r.f64()?;
    let flat = r.f64s(n_moves.checked_mul(6).ok_or("request too large")?)?;
    if flat.iter().any(|v| !v.is_finite()) || !(substep > 0.0) {
        return Err("moves must be finite, substep positive".into());
    }
    let moves = flat
        .chunks_exact(6)
        .map(|c| Move {
            from: [c[0], c[1], c[2]],
            to: [c[3], c[4], c[5]],
        })
        .collect();
    let profile = r.profile(n_pieces)?;
    Ok(StateRequest::CutStored {
        key,
        moves,
        profile,
        substep,
    })
}

pub fn reply_grid_bytes(count: usize, rows: usize, values: &[f64], bytes: &[u8]) -> Vec<u8> {
    let mut out = reply_grid(count, rows, values);
    out[8..12].copy_from_slice(&2u32.to_le_bytes());
    out.extend_from_slice(&(bytes.len() as u64).to_le_bytes());
    out.extend_from_slice(bytes);
    out
}

pub fn reply_grid(count: usize, rows: usize, heights: &[f64]) -> Vec<u8> {
    let mut out = Vec::with_capacity(28 + heights.len() * 8);
    out.extend_from_slice(MAGIC_OUT);
    out.extend_from_slice(&0u32.to_le_bytes());
    out.extend_from_slice(&(count as u64).to_le_bytes());
    out.extend_from_slice(&(rows as u64).to_le_bytes());
    for h in heights {
        out.extend_from_slice(&h.to_le_bytes());
    }
    out
}

pub fn reply_error(message: &str) -> Vec<u8> {
    let mut out = Vec::with_capacity(20 + message.len());
    out.extend_from_slice(MAGIC_OUT);
    out.extend_from_slice(&1u32.to_le_bytes());
    out.extend_from_slice(&(message.len() as u64).to_le_bytes());
    out.extend_from_slice(message.as_bytes());
    out
}
