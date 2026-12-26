//! cam_kernel – the compute library of the FreeCAD CAM addon.
//!
//! Heavy numeric work on all cores in one process, with one copy of the data. The same
//! code can be reached in three ways:
//!
//! * **from Rust** – use this crate: [`dropcutter::run`], [`stock::HeightField`],
//!   [`raster::run`], [`poses::run`], [`capsules::run`],
//!   [`section::run`], [`voxelbar::run`], [`coverage::run`], [`sweep::run`], [`contour::run`], [`load_window::run`],
//!   [`stencil::run`], [`envelope::run`], [`simplify::run`], [`surface_foot::run`],
//!   [`surface_foot::segment::run_on`], [`adaptive::run`], [`bar_rest::rest`],
//!   [`bar_rest::lowest`], [`cross_chain::run`], [`free_moves::run`],
//!   [`surface_points::run`]
//! * **from C, C++ or anything that can call C** (FreeCAD itself, Python via ctypes) –
//!   the functions in [`ffi`], declared in `include/cam_kernel.h`; build the shared or
//!   static library
//! * **as a separate program** – `cam-kernel` (`src/main.rs`) reads one request from
//!   standard input and writes one reply to standard output ([`wire`]); this is what the
//!   addon uses, because it needs no matching Python version and cannot crash FreeCAD
//!
//! See `README.md` for the reasons behind the design.

// Two lints are off on purpose:
// * `!(x > 0.0)` instead of `x <= 0.0` is how this crate rejects NaN together with the bad
//   values – the negated form is the correct one for floats, not a style slip.
// * `chunks_exact(3)` over flat arrays of triples reads as what the wire format is; the newer
//   `as_chunks` gives the same code and would only churn every parser.
#![allow(clippy::neg_cmp_op_on_partial_ord, clippy::chunks_exact_to_as_chunks)]

pub mod adaptive;
pub mod arcfit;
pub mod bar_rest;
pub mod bar_stock;
pub mod box_tree;
pub mod capsules;
pub mod contour;
pub mod coverage;
pub mod cross_chain;
pub mod distance;
pub mod dropcutter;
pub mod envelope;
pub mod ffi;
pub mod free_moves;
pub mod geodesic;
pub mod harmonic;
pub mod height_mesh;
pub mod load_window;
pub mod nurbs;
pub mod poses;
pub mod profile;
pub mod raster;
pub mod section;
pub mod service;
pub mod simplify;
pub mod spare_passes;
pub mod stencil;
pub mod stock;
pub mod surface_foot;
pub mod surface_points;
pub mod sweep;
pub mod tilted_stock;
pub mod voxelbar;
pub mod wire;

/// Version of the library; `cam-kernel --version` and `cam_kernel_version()` report it.
pub const VERSION: &str = env!("CARGO_PKG_VERSION");
