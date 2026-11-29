//! cam-kernel – native compute worker for the FreeCAD CAM addon.
//!
//! The addon (Python, inside FreeCAD) starts this program, writes one request to its
//! standard input and reads one reply from its standard output. See `kernel/README.md`
//! for the reasons and for the wire format.
//!
//! Exit code 0: a reply was written (the reply itself says whether it is a result or an
//! error message). Any other exit code: the caller falls back to its Python path.

use cam_kernel::{dropcutter, wire};

use std::io::{self, Read, Write};

fn main() {
    if std::env::args().nth(1).as_deref() == Some("--version") {
        println!("cam-kernel {}", cam_kernel::VERSION);
        return;
    }
    let mut input = Vec::new();
    if let Err(error) = io::stdin().lock().read_to_end(&mut input) {
        eprintln!("cam-kernel: cannot read request: {error}");
        std::process::exit(2);
    }
    let reply = match wire::Request::parse(&input) {
        Ok(wire::Request::DropCutter(job)) => {
            if job.threads > 0 {
                // Ignore the error: a pool that already exists keeps its size.
                let _ = rayon::ThreadPoolBuilder::new()
                    .num_threads(job.threads as usize)
                    .build_global();
            }
            let heights = dropcutter::run(&job);
            wire::reply_grid(job.count, job.rows.len(), &heights)
        }
        Err(message) => wire::reply_error(&message),
    };
    let mut out = io::stdout().lock();
    if out.write_all(&reply).and_then(|_| out.flush()).is_err() {
        std::process::exit(3);
    }
}
