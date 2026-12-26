//! Answering requests – once per process (the default: one request on standard input,
//! one reply on standard output) or many over one pipe (`cam-kernel --serve`).
//!
//! The server mode keeps state between requests: a height field stored under a key (op 9)
//! can then be cut move by move (op 10) without sending the field each time – only the
//! window that may have changed comes back; a mesh stored for poses (op 11) serves many
//! pose requests (op 12) without being sent and prepared again; the surfaces and the mesh of a part
//! (op 29 or 31) answer foot-point questions (op 30) and the distance of whole segments
//! (op 32). This is for callers that ask many small
//! questions in a row, like the free-move check of the addon (`freiwege._abfahren`), where
//! one sub-step in Python costs 0.2–2.5 ms but one fresh kernel process with the field
//! sent both ways 3.3 ms.
//!
//! Framing in server mode: each request and each reply is preceded by its length as a
//! little-endian u64. End of input ends the server.

use crate::capsules::CapsuleBase;
use crate::poses::PoseBase;
use crate::stock::HeightField;
use crate::surface_foot::{self, FootBase};
use crate::{
    adaptive, arcfit, bar_rest, bar_stock, capsules, contour, coverage, cross_chain, distance,
    dropcutter, envelope, free_moves, geodesic, harmonic, height_mesh, load_window, poses, raster,
    section, simplify, spare_passes, stencil, surface_points, sweep, tilted_stock, voxelbar, wire,
};
use std::collections::{HashMap, VecDeque};
use std::io::{self, Read, Write};

/// At most this many height fields are kept; the oldest goes first.
const FIELDS_KEPT: usize = 4;
/// At most this many meshes for poses (about 20 MB each for 68 000 triangles).
const MESHES_KEPT: usize = 2;
/// At most this many parts with their surfaces (about 150 MB per million triangles).
const SURFACE_SETS_KEPT: usize = 2;

/// The operation number of a request, for messages; 0 when the request is too short.
fn op_of(input: &[u8]) -> u32 {
    input
        .get(8..12)
        .map_or(0, |b| u32::from_le_bytes([b[0], b[1], b[2], b[3]]))
}

/// Runs `compute` and turns a panic in it into an error reply, so that one job that hits a
/// bug does not end a server that other jobs still need. The panic message itself goes to
/// standard error (the default hook). `compute` must not leave anything half changed that
/// is used again: the callers below see to that.
fn guarded(op: u32, compute: impl FnOnce() -> Vec<u8>) -> Vec<u8> {
    match std::panic::catch_unwind(std::panic::AssertUnwindSafe(compute)) {
        Ok(reply) => reply,
        Err(_) => wire::reply_error(&format!("internal error (panic) in operation {op}")),
    }
}

/// Answers one request that needs no state. A panic in the computation becomes an error
/// reply ([`guarded`]); these operations own all their data, so nothing is left behind.
pub fn answer(input: &[u8]) -> Vec<u8> {
    guarded(op_of(input), || answer_unguarded(input))
}

fn answer_unguarded(input: &[u8]) -> Vec<u8> {
    match wire::Request::parse(input) {
        Ok(wire::Request::DropCutter(job)) => {
            threads(job.threads);
            let heights = dropcutter::run(&job);
            wire::reply_grid(job.count, job.rows.len(), &heights)
        }
        Ok(wire::Request::StockCut(mut job)) => {
            threads(job.threads);
            match job.field.cut(&job.moves, &job.profile, job.substep) {
                Ok(()) => {
                    wire::reply_grid(job.field.x.len(), job.field.y.len(), &job.field.heights)
                }
                Err(message) => wire::reply_error(&message),
            }
        }
        Ok(wire::Request::MeshHeights(job)) => {
            threads(job.threads);
            let heights = raster::run(&job);
            wire::reply_grid(job.x.len(), job.y.len(), &heights)
        }
        Ok(wire::Request::Poses(job)) => {
            threads(job.threads);
            let heights = poses::run(&job);
            wire::reply_grid(job.poses.len(), 1, &heights)
        }
        Ok(wire::Request::Capsules(job)) => {
            threads(job.threads);
            let distances = capsules::run(&job);
            wire::reply_grid(job.segments.len(), 1, &distances)
        }
        Ok(wire::Request::Section(job)) => {
            threads(job.threads);
            let segments = section::run(&job);
            let flat: Vec<f64> = segments.iter().flatten().copied().collect();
            wire::reply_grid(segments.len(), 5, &flat)
        }
        Ok(wire::Request::VoxelBar(mut job, count)) => {
            threads(count);
            match voxelbar::run(&mut job) {
                Ok(removed) => {
                    let values: Vec<f64> = removed.iter().map(|&v| v as f64).collect();
                    wire::reply_grid_bytes(values.len(), 1, &values, &job.material)
                }
                Err(message) => wire::reply_error(&message),
            }
        }
        Ok(wire::Request::StockMeasured(mut job, measured)) => {
            match job
                .field
                .cut_measured(&job.moves, &measured, &job.profile, job.substep)
            {
                Ok(volumes) => {
                    // The field is not needed again: its heights become the reply.
                    let mut values = std::mem::take(&mut job.field.heights);
                    values.extend_from_slice(&volumes);
                    wire::reply_grid(values.len(), 1, &values)
                }
                Err(message) => wire::reply_error(&message),
            }
        }
        Ok(wire::Request::Coverage(job)) => {
            threads(job.threads);
            let failed = coverage::run(&job);
            wire::reply_grid(failed.len(), 1, &failed)
        }
        Ok(wire::Request::Sweep(mut job)) => {
            threads(job.threads);
            let volumes = sweep::run(&mut job);
            let mut values = std::mem::take(&mut job.heights);
            values.extend_from_slice(&volumes);
            wire::reply_grid(values.len(), 1, &values)
        }
        Ok(wire::Request::Contour(job)) => {
            let lines = contour::run(&job);
            let mut values = vec![lines.len() as f64];
            for line in &lines {
                values.push(line.points.len() as f64);
                values.push(line.closed as u8 as f64);
                values.extend(line.points.iter().flatten());
            }
            wire::reply_grid(values.len(), 1, &values)
        }
        Ok(wire::Request::Harmonic(job)) => {
            threads(job.threads);
            let values = harmonic::run(&job);
            wire::reply_grid(job.nx, job.ny, &values)
        }
        Ok(wire::Request::SurfaceDistance(job)) => {
            let distances = distance::run(&job);
            wire::reply_grid(job.nx, job.ny, &distances)
        }
        Ok(wire::Request::Geodesic(job)) => {
            let distances = geodesic::run(&job);
            wire::reply_grid(job.nx, job.ny, &distances)
        }
        Ok(wire::Request::TiltedStockCut(mut job)) => {
            threads(job.threads);
            match tilted_stock::run(&mut job) {
                Ok(()) => wire::reply_grid(job.x.len(), job.y.len(), &job.heights),
                Err(message) => wire::reply_error(&message),
            }
        }
        Ok(wire::Request::ArcFit(job)) => {
            let pieces = arcfit::run(&job);
            let flat: Vec<f64> = pieces.iter().flatten().copied().collect();
            wire::reply_grid(pieces.len(), 4, &flat)
        }
        Ok(wire::Request::HeightMesh(job)) => {
            threads(job.threads);
            let res = height_mesh::run(&job);
            let mut tri_bytes = Vec::with_capacity(res.triangles.len() * 8);
            for &idx in &res.triangles {
                tri_bytes.extend_from_slice(&idx.to_le_bytes());
            }
            wire::reply_grid_bytes(res.points.len() / 3, 3, &res.points, &tri_bytes)
        }
        Ok(wire::Request::BarStockCut(mut job)) => {
            threads(job.threads);
            match bar_stock::run(&mut job) {
                Ok(()) => wire::reply_grid(job.a.len(), job.nphi, &job.r),
                Err(message) => wire::reply_error(&message),
            }
        }
        Ok(wire::Request::LoadWindow(job, count)) => {
            threads(count);
            match load_window::run(&job) {
                Ok(result) => {
                    let mut values = vec![result.largest, result.longest];
                    values.extend_from_slice(&result.marked);
                    values.extend_from_slice(&result.block_load);
                    wire::reply_grid(values.len(), 1, &values)
                }
                Err(message) => wire::reply_error(&message),
            }
        }
        Ok(wire::Request::StencilCount(job, count)) => {
            threads(count);
            match stencil::run(&job) {
                Ok(counts) => wire::reply_grid(counts.len(), 1, &counts),
                Err(message) => wire::reply_error(&message),
            }
        }
        Ok(wire::Request::Envelope(job, count)) => {
            threads(count);
            match envelope::run(&job) {
                Ok(values) => wire::reply_grid(job.n, job.m, &values),
                Err(message) => wire::reply_error(&message),
            }
        }
        Ok(wire::Request::Simplify(job)) => match simplify::run(&job) {
            Ok(result) => {
                // One column: decided (1 or 0), then one flag per point.
                let mut values = Vec::with_capacity(1 + result.keep.len());
                values.push(if result.decided { 1.0 } else { 0.0 });
                values.extend(result.keep.iter().map(|&k| if k { 1.0 } else { 0.0 }));
                wire::reply_grid(values.len(), 1, &values)
            }
            Err(message) => wire::reply_error(&message),
        },
        Ok(wire::Request::Adaptive(job, count)) => {
            threads(count);
            match adaptive::run(&job) {
                Ok(regions) => {
                    let values = adaptive::flatten(&regions);
                    wire::reply_grid(values.len(), 1, &values)
                }
                Err(message) => wire::reply_error(&message),
            }
        }
        Ok(wire::Request::StencilSet(job)) => match stencil::set(job) {
            Ok((mask, newly)) => wire::reply_grid_bytes(1, 1, &[newly as f64], &mask),
            Err(message) => wire::reply_error(&message),
        },
        Ok(wire::Request::StockProbed(mut job, starts, counted_from)) => {
            match job
                .field
                .cut_probed(&job.moves, &starts, &job.profile, job.substep, counted_from)
            {
                Ok(probes) => {
                    // The field is not needed again: its heights become the reply.
                    // Exactly the room for the probes: a plain `extend` would double the
                    // capacity of the whole field for a few numbers.
                    let mut values = std::mem::take(&mut job.field.heights);
                    values.reserve_exact(3 * probes.len());
                    values.extend(probes.iter().flatten());
                    wire::reply_grid(values.len(), 1, &values)
                }
                Err(message) => wire::reply_error(&message),
            }
        }
        Ok(wire::Request::BarRest(job, count)) => {
            threads(count);
            match bar_rest::rest(&job) {
                Ok(radii) => wire::reply_grid(job.raster.na, job.raster.nphi, &radii),
                Err(message) => wire::reply_error(&message),
            }
        }
        Ok(wire::Request::CrossChain(job, count)) => {
            threads(count);
            match cross_chain::run(&job) {
                Ok(stay) => {
                    let values: Vec<f64> = stay.iter().map(|&k| k as f64).collect();
                    wire::reply_grid(values.len(), 1, &values)
                }
                Err(message) => wire::reply_error(&message),
            }
        }
        Ok(wire::Request::BarLowest(job, count)) => {
            threads(count);
            match bar_rest::lowest(&job) {
                Ok(tips) => wire::reply_grid(job.na, job.nphi, &tips),
                Err(message) => wire::reply_error(&message),
            }
        }
        Ok(wire::Request::SparePasses(job, count)) => {
            threads(count);
            match spare_passes::run(&job) {
                Ok(spare) => {
                    let flat: Vec<f64> = spare
                        .iter()
                        .flat_map(|s| {
                            let (from, to) = (s.from, s.to);
                            [
                                from.0 as f64,
                                from.1,
                                to.0 as f64,
                                to.1,
                                s.height,
                                s.seconds,
                            ]
                        })
                        .collect();
                    wire::reply_grid(spare.len(), 6, &flat)
                }
                Err(message) => wire::reply_error(&message),
            }
        }
        Ok(wire::Request::SurfacePoints(surface, pairs, count)) => {
            threads(count);
            match surface_points::run(&surface, &pairs) {
                Ok(rows) => wire::reply_grid(pairs.len(), 6, &rows),
                Err(message) => wire::reply_error(&message),
            }
        }
        Err(message) => wire::reply_error(&message),
    }
}

/// Limits the worker threads; 0 keeps the default (all cores).
pub fn threads(count: u32) {
    if count > 0 {
        // Ignore the error: a pool that already exists keeps its size.
        let _ = rayon::ThreadPoolBuilder::new()
            .num_threads(count as usize)
            .build_global();
    }
}

/// State of the server mode.
#[derive(Default)]
pub struct Server {
    fields: HashMap<u64, HeightField>,
    order: VecDeque<u64>,
    meshes: HashMap<u64, PoseBase>,
    mesh_order: VecDeque<u64>,
    capsule_meshes: HashMap<u64, CapsuleBase>,
    capsule_order: VecDeque<u64>,
    surface_sets: HashMap<u64, FootBase>,
    surface_order: VecDeque<u64>,
    /// The key of the stored field that is being cut right now (ops 10 and 40), if any.
    cutting: Option<u64>,
}

impl Server {
    /// Answers one request; ops 9 and 10 use and change the stored fields.
    ///
    /// A panic in any operation becomes an error reply and the server lives on
    /// ([`guarded`]). The stored state stays whole: the operations that store something
    /// compute first and store afterwards, those that ask only read – and the one that
    /// changes a stored thing in place (ops 10 and 40, cutting a stored field) loses that field
    /// if it panics half way, so the next request for it gets "unknown field" instead of a
    /// field that is cut in part.
    pub fn answer(&mut self, input: &[u8]) -> Vec<u8> {
        self.cutting = None;
        let reply = guarded(op_of(input), || self.answer_unguarded(input));
        if let Some(key) = self.cutting.take() {
            self.fields.remove(&key);
            self.order.retain(|&k| k != key);
        }
        reply
    }

    fn answer_unguarded(&mut self, input: &[u8]) -> Vec<u8> {
        match wire::StateRequest::parse(input) {
            Some(Ok(wire::StateRequest::StoreField { key, field })) => {
                self.fields.insert(key, field);
                self.order.retain(|&k| k != key);
                self.order.push_back(key);
                while self.order.len() > FIELDS_KEPT {
                    if let Some(old) = self.order.pop_front() {
                        self.fields.remove(&old);
                    }
                }
                wire::reply_grid(1, 1, &[key as f64])
            }
            Some(Ok(wire::StateRequest::CutStored {
                key,
                moves,
                profile,
                substep,
            })) => match self.fields.get_mut(&key) {
                None => wire::reply_error("unknown field"),
                Some(field) => {
                    // marked while the field is being changed: see `answer`
                    self.cutting = Some(key);
                    let window = field.cut_window(&moves, &profile, substep);
                    self.cutting = None;
                    let window = match window {
                        Ok(window) => window,
                        Err(message) => return wire::reply_error(&message),
                    };
                    let mut values = vec![
                        window.0 as f64,
                        window.1 as f64,
                        window.2 as f64,
                        window.3 as f64,
                    ];
                    let n_y = field.y.len();
                    for i in window.0..window.1 {
                        values.extend_from_slice(
                            &field.heights[i * n_y + window.2..i * n_y + window.3],
                        );
                    }
                    wire::reply_grid(values.len(), 1, &values)
                }
            },
            Some(Ok(wire::StateRequest::FreeMoves {
                key,
                part,
                chords,
                questions,
                ends,
                profile,
                limits,
            })) => {
                // The stock leaves the map while it is cut (so the part can be read beside it)
                // and comes back whole or not at all: see `answer`.
                let Some(mut field) = self.fields.remove(&key) else {
                    return wire::reply_error("unknown field");
                };
                self.cutting = Some(key);
                let wall = part.map(|k| self.fields.get(&k));
                let result = if matches!(wall, Some(None)) {
                    Err("unknown field of the part".to_string())
                } else {
                    let wall = wall.flatten();
                    free_moves::run(
                        &mut field, wall, &chords, &questions, &ends, &profile, &limits,
                    )
                };
                let reply = match &result {
                    Err(message) => wire::reply_error(message),
                    Ok(done) => {
                        let (i0, i1, j0, j1) = done.window;
                        let mut values: Vec<f64> =
                            [done.blocks, i0, i1, j0, j1].map(|v| v as f64).to_vec();
                        values.reserve_exact(done.free.len() + (i1 - i0) * (j1 - j0));
                        values.extend(done.free.iter().map(|&f| f64::from(u8::from(f))));
                        let n_y = field.y.len();
                        for i in i0..i1 {
                            values.extend_from_slice(&field.heights[i * n_y + j0..i * n_y + j1]);
                        }
                        wire::reply_grid(values.len(), 1, &values)
                    }
                };
                self.fields.insert(key, field);
                self.cutting = None;
                reply
            }
            Some(Ok(wire::StateRequest::StoreMesh {
                key,
                points,
                triangles,
            })) => match poses::base(points, triangles) {
                None => wire::reply_error("empty mesh"),
                Some(b) => {
                    self.meshes.insert(key, b);
                    self.mesh_order.retain(|&k| k != key);
                    self.mesh_order.push_back(key);
                    while self.mesh_order.len() > MESHES_KEPT {
                        if let Some(old) = self.mesh_order.pop_front() {
                            self.meshes.remove(&old);
                        }
                    }
                    wire::reply_grid(1, 1, &[key as f64])
                }
            },
            Some(Ok(wire::StateRequest::PosesStored {
                key,
                poses: list,
                profile,
            })) => match self.meshes.get(&key) {
                None => wire::reply_error("unknown mesh"),
                Some(b) => {
                    let heights = poses::run_on(b, &list, &profile);
                    wire::reply_grid(list.len(), 1, &heights)
                }
            },
            Some(Ok(wire::StateRequest::StoreCapsuleMesh {
                key,
                points,
                triangles,
            })) => {
                self.capsule_meshes
                    .insert(key, capsules::base(&points, &triangles));
                self.capsule_order.retain(|&k| k != key);
                self.capsule_order.push_back(key);
                while self.capsule_order.len() > MESHES_KEPT {
                    if let Some(old) = self.capsule_order.pop_front() {
                        self.capsule_meshes.remove(&old);
                    }
                }
                wire::reply_grid(1, 1, &[key as f64])
            }
            Some(Ok(wire::StateRequest::CapsulesStored {
                key,
                segments,
                reach,
                stop,
                sharp,
            })) => match self.capsule_meshes.get(&key) {
                None => wire::reply_error("unknown mesh"),
                Some(b) => {
                    let distances = capsules::run_on(b, &segments, reach, stop, sharp);
                    wire::reply_grid(segments.len(), 1, &distances)
                }
            },
            Some(Ok(wire::StateRequest::StoreSurfaces { key, job })) => {
                let with_curves = !job.curves.is_empty();
                match surface_foot::base(job) {
                    Err(message) => wire::reply_error(&message),
                    Ok(b) => {
                        // Op 29 is answered with three counts, op 31 (with curves) with five.
                        let all = [
                            key as f64,
                            b.with_surface as f64,
                            b.unknown as f64,
                            b.borders as f64,
                            b.bare as f64,
                        ];
                        let counts = if with_curves { &all[..] } else { &all[..3] };
                        self.surface_sets.insert(key, b);
                        self.surface_order.retain(|&k| k != key);
                        self.surface_order.push_back(key);
                        while self.surface_order.len() > SURFACE_SETS_KEPT {
                            if let Some(old) = self.surface_order.pop_front() {
                                self.surface_sets.remove(&old);
                            }
                        }
                        wire::reply_grid(counts.len(), 1, counts)
                    }
                }
            }
            Some(Ok(wire::StateRequest::FootStored {
                key,
                queries,
                reach,
            })) => match self.surface_sets.get(&key) {
                None => wire::reply_error("unknown surfaces"),
                Some(b) => {
                    let feet = surface_foot::run_on(b, &queries, reach);
                    let values: Vec<f64> = feet.iter().flat_map(|f| f.row()).collect();
                    wire::reply_grid(feet.len(), surface_foot::ROW, &values)
                }
            },
            Some(Ok(wire::StateRequest::SegmentsStored {
                key,
                segments,
                reach,
                solid,
            })) => match self.surface_sets.get(&key) {
                None => wire::reply_error("unknown surfaces"),
                Some(b) => {
                    let answers = surface_foot::segment::run_on(b, &segments, reach, solid);
                    let values: Vec<f64> = answers.iter().flat_map(|a| a.row()).collect();
                    wire::reply_grid(answers.len(), surface_foot::segment::ROW, &values)
                }
            },
            Some(Err(message)) => wire::reply_error(&message),
            None => answer_unguarded(input),
        }
    }
}

/// Requests up to this size reuse the server's input buffer; larger ones shrink back afterwards
/// so one huge mesh upload does not pin megabytes of idle RAM forever.
const REUSE_REQUEST_MAX: usize = 4 * 1024 * 1024;

/// The server loop: length-prefixed requests until the input ends.
pub fn serve() -> io::Result<()> {
    let mut server = Server::default();
    let stdin = io::stdin();
    let stdout = io::stdout();
    let mut input = stdin.lock();
    let mut output = io::BufWriter::new(stdout.lock());
    let mut request = Vec::new();
    loop {
        let mut length = [0u8; 8];
        match input.read_exact(&mut length) {
            Ok(()) => {}
            Err(error) if error.kind() == io::ErrorKind::UnexpectedEof => return Ok(()),
            Err(error) => return Err(error),
        }
        let length = u64::from_le_bytes(length) as usize;
        request.resize(length, 0);
        input.read_exact(&mut request)?;
        let reply = server.answer(&request);
        if request.capacity() > REUSE_REQUEST_MAX {
            request = Vec::new();
        }
        output.write_all(&(reply.len() as u64).to_le_bytes())?;
        output.write_all(&reply)?;
        output.flush()?;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A reply that is an error with this text.
    fn is_error(reply: &[u8], text: &str) -> bool {
        reply == wire::reply_error(text).as_slice()
    }

    #[test]
    fn a_panic_becomes_an_error_reply() {
        let reply = guarded(33, || panic!("made up for this test"));
        assert!(is_error(&reply, "internal error (panic) in operation 33"));
        // ... and what does not panic passes through
        assert_eq!(guarded(33, || vec![1, 2, 3]), vec![1, 2, 3]);
    }

    #[test]
    fn the_server_answers_after_a_refused_request() {
        let mut server = Server::default();
        let first = server.answer(b"nonsense");
        let second = server.answer(b"nonsense");
        assert_eq!(first, second);
        assert_eq!(op_of(b"short"), 0);
    }
}
