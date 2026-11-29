//! cam-kernel – native compute worker for the FreeCAD CAM addon.
//!
//! The addon (Python, inside FreeCAD) starts this program, writes one request to its
//! standard input and reads one reply from its standard output. See `kernel/README.md`
//! for the reasons and for the wire format.
//!
//! Exit code 0: a reply was written (the reply itself says whether it is a result or an
//! error message). Any other exit code: the caller falls back to its Python path.

use cam_kernel::{capsules, dropcutter, poses, raster, section, voxelbar, wire};

use std::io::{self, Read, Write};

fn main() {
    match std::env::args().nth(1).as_deref() {
        Some("--version") => {
            println!("cam-kernel {}", cam_kernel::VERSION);
            return;
        }
        Some("--operations") => {
            for (number, name) in wire::OPERATIONS {
                println!("{number} {name}");
            }
            return;
        }
        _ => {}
    }
    let mut input = Vec::new();
    if let Err(error) = io::stdin().lock().read_to_end(&mut input) {
        eprintln!("cam-kernel: cannot read request: {error}");
        std::process::exit(2);
    }
    let reply = match wire::Request::parse(&input) {
        Ok(wire::Request::DropCutter(job)) => {
            threads(job.threads);
            let heights = dropcutter::run(&job);
            wire::reply_grid(job.count, job.rows.len(), &heights)
        }
        Ok(wire::Request::StockCut(mut job)) => {
            threads(job.threads);
            job.field.cut(&job.moves, &job.profile, job.substep);
            wire::reply_grid(job.field.x.len(), job.field.y.len(), &job.field.heights)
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
        Ok(wire::Request::VoxelBar(mut job)) => {
            let removed = voxelbar::run(&mut job);
            let values: Vec<f64> = removed.iter().map(|&v| v as f64).collect();
            wire::reply_grid_bytes(values.len(), 1, &values, &job.material)
        }
        Ok(wire::Request::StockMeasured(mut job, measured)) => {
            let volumes = job.field.cut_measured(&job.moves, &measured, &job.profile, job.substep);
            let mut values = job.field.heights.clone();
            values.extend_from_slice(&volumes);
            wire::reply_grid(values.len(), 1, &values)
        }
        Err(message) => wire::reply_error(&message),
    };
    let mut out = io::stdout().lock();
    if out.write_all(&reply).and_then(|_| out.flush()).is_err() {
        std::process::exit(3);
    }
}

/// Limits the worker threads; 0 keeps the default (all cores).
fn threads(count: u32) {
    if count > 0 {
        // Ignore the error: a pool that already exists keeps its size.
        let _ = rayon::ThreadPoolBuilder::new()
            .num_threads(count as usize)
            .build_global();
    }
}
