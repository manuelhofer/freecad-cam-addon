//! cam-kernel – native compute worker for the FreeCAD CAM addon.
//!
//! The addon (Python, inside FreeCAD) starts this program, writes one request to its
//! standard input and reads one reply from its standard output. With `--serve` it stays
//! and answers length-prefixed requests one after the other, keeping state in between
//! (`src/service.rs`). See `kernel/README.md` for the reasons and for the wire format.
//!
//! Exit code 0: a reply was written (the reply itself says whether it is a result or an
//! error message). Any other exit code: the caller falls back to its Python path.

use cam_kernel::{service, wire};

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
        Some("--serve") => {
            if service::serve().is_err() {
                std::process::exit(3);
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
    let reply = service::answer(&input);
    let mut out = io::stdout().lock();
    if out.write_all(&reply).and_then(|_| out.flush()).is_err() {
        std::process::exit(3);
    }
}
