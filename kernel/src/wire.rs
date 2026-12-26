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
//! Reply: grid `n_x × n_y`, the heights after cutting. An error when the moves ask for more
//! than `stock::MAX_SUBSTEPS` pressed positions in total (so do ops 8, 10, 21 and 24).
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
//! by the bar afterwards as bytes. An error for more than `stock::MAX_SUBSTEPS` sub-steps.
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
//! **op 18 – harmonic field** (`src/harmonic.rs`). flags: 0.
//! ```text
//! nx         u64
//! ny         u64
//! max_iter   u64      0 = 8 * max(nx, ny)
//! tol        f64      convergence tolerance (<= 0 = 1e-6)
//! values     f64 × nx × ny       initial values (fixed outside unknown)
//! unknown    u8 × nx × ny        non-zero = solve here
//! ```
//! Reply: grid `nx × ny`, the solved harmonic field.
//!
//! **op 19 – 3D surface distance field** (`src/distance.rs`). flags: 0.
//! ```text
//! nx         u64
//! ny         u64
//! rounds     u64      0 = default (12)
//! sx         f64      grid spacing along x (> 0)
//! sy         f64      grid spacing along y (> 0)
//! z          f64 × nx × ny       surface heights (non-finite = flat step)
//! mask       u8 × nx × ny        non-zero = measure here, 0 = seed (distance 0)
//! ```
//! Reply: grid `nx × ny`, shortest 3D surface distance from outside `mask`.
//!
//! **op 20 – 2D geodesic distance field** (`src/geodesic.rs`). flags: 0.
//! ```text
//! nx         u64
//! ny         u64
//! rounds     u64      0 = default (16)
//! step       f64      grid spacing (> 0)
//! start      f64 × nx × ny       initial distances (+inf = not a seed)
//! free       u8 × nx × ny        non-zero = passable, 0 = obstacle
//! ```
//! Reply: grid `nx × ny`, shortest octagonal distance through `free` cells.
//!
//! **op 21 – tilted-tool stock cut** (`src/tilted_stock.rs`). flags bit 0: ball-end cutter.
//! ```text
//! nx         u64
//! ny         u64
//! n_moves    u64
//! z_min      f64      floor of the stock
//! substep    f64      max tip / flute-end travel per sub-step (> 0)
//! radius     f64      tool radius (> 0)
//! length     f64      flute length (>= 0)
//! x          f64 × nx            cell centres, ascending
//! y          f64 × ny
//! heights    f64 × nx × ny       current heights (row-major)
//! p0         f64 × 3 × n_moves   move start tips
//! p1         f64 × 3 × n_moves   move end tips
//! a0         f64 × 3 × n_moves   move start unit axes (towards spindle, z > 0)
//! a1         f64 × 3 × n_moves   move end unit axes
//! ```
//! Reply: grid `nx × ny`, heights after cutting (never below `z_min`). The number of
//! sub-steps of a move is `max(|p1 − p0|, length · angle between a0 and a1) / substep`,
//! rounded up; an error when all moves together ask for more than `stock::MAX_SUBSTEPS`.
//!
//! **op 22 – line & circular-arc fitting** (`src/arcfit.rs`). flags: 0.
//! ```text
//! n_points   u64
//! tol        f64      maximum deviation from original polyline (> 0)
//! points     f64 × 3 × n_points
//! ```
//! Reply: grid `n_pieces × 4`, each row `[end_index, kind, mx, my]` (`kind`: 0 = line, -1 = CW, 1 = CCW).
//!
//! **op 23 – closed mesh from a height field** (`src/height_mesh.rs`). flags: 0.
//! ```text
//! n_x        u64
//! n_y        u64
//! bottom     f64      z of the bottom plane
//! eps        f64      heights closer than this count as equal (>= 0)
//! x          f64 × n_x           cell centres, evenly spaced
//! y          f64 × n_y
//! heights    f64 × n_x × n_y     heights[i * n_y + j]; not above `bottom + eps`: no column
//! ```
//! Reply: status 2 – grid `n_points × 3` (the corners x, y, z) followed by the triangles as
//! bytes: `i64 × 3 × n_triangles`, little-endian point indices, outward orientation. One
//! column per cell (the cell centre ± half a step), its top at the cell's height; walls where
//! neighbours differ; the bottom at `bottom`.
//!
//! **op 24 – cut round bar stock** (`src/bar_stock.rs`). flags bit 0: the profile is convex
//! (no hollow piece) – the search for the contact may then use Newton steps.
//! ```text
//! n_a        u64      rows along the bar
//! n_phi      u64      rays around it (evenly spaced over 360°, the first at 0)
//! n_moves    u64
//! n_pieces   u64
//! bar_radius f64      a tool tip at or beyond this radius cuts nothing
//! substep    f64      largest way between two pressed tool positions (> 0)
//! a          f64 × n_a           positions along the bar, ascending
//! radii      f64 × n_a × n_phi   radii[i * n_phi + j]: how far stock stands along ray j
//! moves      f64 × 8 × n_moves   (from a, r, phi in degrees, q, to a, r, phi, q) of the tip;
//!                                q: offset of the tool axis across the ray
//! profile    f64 × 8 × n_pieces  the true tool face (hollow pieces as they are)
//! ```
//! Reply: grid `n_a × n_phi`, the radii after cutting. The way of a move is the longer of its
//! arc (`|Δphi| · max(r)`) and its straight part (`max(|Δa|, |Δr|, |Δq|)`); an error when all
//! moves together ask for more than `stock::MAX_SUBSTEPS` sub-steps.
//!
//! **op 25 – load in a sliding window** (`src/load_window.rs`). flags bit 0: the caller's
//! Python sums floats compensated (Python 3.12 and newer), otherwise plainly.
//! ```text
//! n_pieces   u64
//! n_blocks   u64
//! window     f64      length of the window in mm
//! window_min f64      a shorter window is not evaluated yet (> 0)
//! tiny       f64      a piece not longer than this has no raw load
//! sustained  f64      above this load the run of "too much" grows
//! peak       f64      above this load a piece is marked
//! long       f64      a run longer than this (mm) marks the piece
//! lengths    f64 × n_pieces      length of each piece in the plane, as the caller measures it
//! volumes    f64 × n_pieces      volume each piece removed; NaN: skip the piece
//! blocks     f64 × 5 × n_blocks  (first piece, end piece, depth, ae, feed share) per move, in
//!                                the order of the path; depth NaN: the move does not count
//! ```
//! Reply: grid `(2 + n_pieces + n_blocks) × 1` – the largest load, the longest run above
//! `sustained` (mm), per piece 1 where the load breaks the limits (else 0), per block the
//! largest raw load it had in such a window (NaN: it was in none). An error when the blocks
//! do not ascend, `ae · depth` of a counting block is 0, or the windows need more than
//! `load_window::MAX_WINDOW_WORK` additions.
//!
//! **op 26 – set cells of a mask under a stencil** (`src/stencil.rs`).
//! ```text
//! nx         u64
//! ny         u64
//! side       u64      edge length of the stencil in cells (odd)
//! n_places   u64
//! cells      f64 × 2 × n_places  (i, j) of the cell under the middle of the stencil, whole
//!                                numbers; may lie outside the grid
//! mask       u8 × nx × ny        row i first (cell (i, j) at i · ny + j); not 0: set
//! stencil    u8 × side × side    row first; not 0: set
//! ```
//! Reply: grid `n_places × 1` – per place the number of set mask cells under set stencil
//! cells (what hangs over the edge of the grid counts nothing). An error for an even
//! `side`, a cell index that is not a whole number, or more than
//! `stencil::MAX_ROW_VISITS` row visits (`n_places · side`).
//!
//! **op 27 – smallest of "value on a line plus squared distance to the line"**
//! (`src/envelope.rs`).
//! ```text
//! n          u64      nodes along a line
//! m          u64      lines
//! g          f64 × n × m   g[i · m + j]: value of node i on line j, +inf: nothing there
//! y          f64 × m       position of every line across
//! ```
//! Reply: grid `n × m` – per node `(i, j')` the smallest of `g[i][j] + (y[j'] − y[j])²` over
//! the lines `j`, bit for bit what the plain search over all lines gives. An error for NaN
//! in `g`, a position that is not finite, or more than `envelope::MAX_SUMS` sums in the
//! worst case (`n · m · m`).
//!
//! **op 28 – points of a polyline that stay when it is simplified** (`src/simplify.rs`).
//! ```text
//! n          u64      points
//! dim        u64      2: points (x, y), plane rules; 3: points (x, y, z), space rules
//! closed     u64      1: closed polyline (done as two halves), 0: open
//! tolerance  f64      a point left out is at most this far from the chord
//! short      f64      a chord shorter than this counts as a point
//! points     f64 × n × dim
//! ```
//! Reply: grid `(1 + n) × 1` – first `1` (decided) or `0` (undecided), then per point `1`
//! (stays) or `0`. Decided answers are the points the addon's Python code keeps, bit for
//! bit. Undecided (only `dim = 2`): a decision hung on the last bit of a chord length, which
//! Python takes with `math.hypot` – the caller computes itself; the flags are all `0` then.
//! An error for another `dim`, a coordinate that is not finite, a tolerance below
//! `simplify::MIN_TOLERANCE` or more than `simplify::MAX_VISITS` point visits.
//!
//! **op 29 – store the surfaces and the mesh of a part** (server mode only,
//! `src/surface_foot.rs`, `src/nurbs.rs`). flags: 0.
//! ```text
//! key        u64      chosen by the caller
//! n_surfaces u64
//! n_points   u64
//! n_tris     u64
//! n_numbers  u64      length of `numbers`
//! tolerance  f64      the mesh strays at most this far (mm) from the true surfaces (> 0)
//! shapes     u64 × 4 × n_surfaces   per surface: degree along u, degree along v, poles
//!                                   along u (n_u), poles along v (n_v)
//! numbers    f64 × n_numbers        per surface, one after the other:
//!                                     u_from, u_to, v_from, v_to   the rectangle in use
//!                                     knots along u   (n_u + degree_u + 1, written out
//!                                                      with their multiplicities)
//!                                     knots along v   (n_v + degree_v + 1)
//!                                     poles           (3 × n_u × n_v: x, y, z; pole (i, j),
//!                                                      i along u, at i · n_v + j)
//!                                     weights         (n_u × n_v, same order)
//! points     f64 × 3 × n_points
//! triangles  u32 × 3 × n_tris
//! faces      u32 × n_tris           per triangle the index of its surface; any number
//!                                   that is no index (≥ n_surfaces, e.g. 0xFFFFFFFF): the
//!                                   triangle's surface was not sent
//! ```
//! Reply: grid 3 × 1 – the key, the number of triangles on sent surfaces, and how many of
//! those got no parameters (points near them will be undecided). An error for a surface
//! that is not a sound non-periodic B-spline (knot count ≠ poles + degree + 1, knots not
//! ascending, degree outside 1 … 25, a weight ≤ 0, the rectangle outside the knots),
//! numbers that are not finite, a tolerance that is not positive.
//!
//! **op 30 – foot points on the stored surfaces** (server mode only). flags: 0.
//! ```text
//! key        u64
//! n_queries  u64
//! reach      f64      points whose mesh distance is above reach + tolerance are "too far"
//!                     (≥ 0; +inf: none is)
//! queries    f64 × 3 × n_queries
//! ```
//! Reply: grid `n_queries × 11`, per point: status, distance, foot x, y, z, surface index,
//! u, v, normal x, y, z. Status 0 = sure: the foot is the closest point of the part, the
//! distance exact to rounding; the normal is the unit vector along `S_u × S_v` there.
//! Status 1 = undecided: distance and foot are those of the closest *mesh* point (within
//! the tolerance of the truth), surface −1, u, v and normal NaN – ask the CAD kernel.
//! Status 2 = too far: distance +inf, surface −1, everything else NaN. Error "unknown
//! surfaces" when the key is not (or no longer) stored – the caller stores it again.
//!
//! **op 31 – store the surfaces, the edge curves and the mesh of a part** (server mode
//! only). Like op 29, with the curves of the part's edges; op 30 then also answers points
//! whose closest point lies on an edge or close to the border of a surface. flags: 0.
//! ```text
//! key        u64
//! n_surfaces u64
//! n_points   u64
//! n_tris     u64
//! n_numbers  u64
//! n_curves   u64
//! n_curve_numbers u64   length of `curve numbers`
//! tolerance  f64
//! shapes     u64 × 4 × n_surfaces   as in op 29
//! numbers    f64 × n_numbers        as in op 29
//! curve shapes  u64 × 2 × n_curves  per curve: degree, poles (n)
//! curve numbers f64 × n_curve_numbers   per curve, one after the other:
//!                                     t_from, t_to   the range in use
//!                                     knots          (n + degree + 1, written out)
//!                                     poles          (3 × n: x, y, z)
//!                                     weights        (n)
//! points     f64 × 3 × n_points
//! triangles  u32 × 3 × n_tris
//! faces      u32 × n_tris           as in op 29
//! ```
//! Reply: grid 5 × 1 – the key, the triangles on sent surfaces, those without parameters,
//! the boundary edges of the mesh (seams not counted) and those of them that lie on none
//! of the curves (points near them stay undecided). Errors as for op 29, and for a curve
//! that is no sound non-periodic B-spline.
//! After op 31, op 30 knows a fourth status: 3 = sure, on an edge – distance and foot are
//! exact (to the tolerance of the CAD kernel's edges), surface −1, u, v and normal NaN.
//! Callers that stored with op 29 never get it.
//!
//! **op 32 – distance of segments from the stored surfaces** (server mode only,
//! `src/surface_foot/segment.rs`): per segment the smallest distance between any of its
//! points and the part stored with op 29 or 31, on the exact surfaces and edges.
//! flags bit 0: the part is no solid (a shell, single faces) – the side is not asked, see
//! below. Other bits: 0.
//! ```text
//! key        u64
//! n_segments u64
//! reach      f64      segments whose mesh distance is above reach + tolerance are "too
//!                     far" (≥ 0; +inf: none is)
//! segments   f64 × 6 × n_segments   (from x, y, z, to x, y, z)
//! ```
//! Reply: grid `n_segments × 6`, per segment: status, distance, t (where along the segment
//! it is closest, 0 … 1), x, y, z of the closest point of the part.
//! Status 0 = sure: the segment is outside the part (or touches it), the distance is
//! exact to rounding (0 to 1e-9 mm where it touches or pierces); where a whole stretch is
//! equally far, t and the point are one pair out of many.
//! Status 1 = undecided – ask the CAD kernel; distance, t and point are the best that was
//! found (not to be used), or NaN.
//! Status 2 = too far: the segment is outside, distance +inf, the rest NaN.
//! Status 4 = inside: the whole segment lies in the part; distance 0 (what a CAD kernel
//! answers for a solid), t and point NaN.
//! The side needs a mesh that is a closed skin; on any other mesh every segment that does
//! not touch the part is undecided. So is a segment closer than 4 tolerances that does not
//! touch. With flags bit 0 the side is not asked: status 0 is then the distance to the
//! surfaces, whichever side, status 2 only says "far from the surfaces", status 4 never
//! comes. A segment shorter than 1e-12 mm is a point (t = 0).
//! Parts stored with op 29 (no curves) leave every segment undecided whose closest point
//! lies on an edge or near the border of a surface, as op 30 does for points.
//! Errors: "unknown surfaces" as for op 30, a coordinate that is not finite, a negative
//! reach, flags other than bit 0.
//!
//! **op 33 – adaptive clearing** (`src/adaptive.rs`): tool paths that clear an area of the
//! plane with a constant cut, a port of FreeCAD's `Adaptive2d`. flags bit 0: the tool never
//! uses the space outside the stock (`forceInsideOut`); bit 1: finishing passes along the
//! walls (`finishingProfile`). Other bits: 0.
//! ```text
//! n_stock    u64      polygons of the stock
//! n_area     u64      polygons of the area to clear (outlines and islands)
//! n_cleared  u64      polygons of what is cleared already
//! n_points   u64      points of all polygons together
//! op_type    u64      0 clearing inside; the original's other modes (1–3) are refused
//! diameter   f64      tool diameter (> 0)
//! step_over  f64      fraction of the diameter (0 < f ≤ 1)
//! tolerance  f64      (> 0; held between 0.01 and 1)
//! helix      f64      diameter of the plunge helix the tool centre runs on; 0: the tool's
//! helix_min  f64      smallest such diameter that is accepted
//! leave      f64      stock to leave (≥ 0)
//! keep_down  f64      a link keeps the tool down up to this many times the straight way
//! counts     u64 × (n_stock + n_area + n_cleared)   points per polygon, in that order
//! points     f64 × 2 × n_points                     (x, y) in mm, polygon after polygon
//! ```
//! Reply: grid `n × 1`, one row of numbers (`adaptive::flatten`): the number of regions;
//! per region start x, y, helix centre x, y, return motion, cleared area in mm², warning
//! bits, number of pieces; per piece its kind (0 cutting, 1 link with the tool down, 2 link
//! that needs a lift), its number of points and their x, y. The same request gives the
//! same reply, bit for bit, with any number of threads. An error for another op_type, a
//! number that is not finite or out of range, counts that do not add up to n_points, more
//! than `adaptive::MAX_POINTS` points, or a region that needs more than
//! `adaptive::MAX_STEPS` tool steps.
//!
//! **op 34 – set the cells of a mask under a stencil** (`src/stencil.rs`, `stencil::set`).
//! The body of op 26. Reply: status 2 – grid `1 × 1` (the number of cells that were 0 and
//! are set now) followed by the mask afterwards as `nx · ny` bytes: every cell under a set
//! stencil cell at one of the places is 1, all other bytes are as they came. An error as
//! for op 26, or for more than `stencil::MAX_CELL_WRITES` cell writes
//! (`n_places · side · side`).
//!
//! **op 35 – stock cut, probed in groups** (`stock.rs`, `HeightField::cut_probed`).
//! flags: 0. The body of op 2, followed by
//! ```text
//! counted_from f64             a cell counts as cut when it sank by more than this (≥ 0)
//! starts       u8 × n_moves    1: this move begins a new group (the first always does)
//! ```
//! The moves run in order. Reply: grid `(n_x · n_y + 3 · n_groups) × 1` – the heights
//! afterwards, then per group: the sum of (height before − height after) over the cells,
//! the highest height before and the lowest height after over the cells that count as cut
//! (both NaN when none does).
//!
//! **op 36 – rest on a bar after roughing** (`src/bar_rest.rs`, `rest`). flags: 0.
//! ```text
//! na         u64      rows along the bar
//! nphi       u64      columns over the full turn
//! n_points   u64
//! n_pieces   u64
//! stock      f64      radius of the bar
//! a_from     f64      place of the first row
//! da         f64      distance of the rows; also the longest step along the bar and sideways
//! arc        f64      longest step around the bar (mm)
//! path       f64 × 4 × n_points   (a, radius of the tip, phi in radians, q); a row whose
//!                                 first number is NaN: nothing is cut from the point before
//!                                 it to the one after it
//! profile    f64 × 8 × n_pieces
//! ```
//! Reply: grid `na × nphi`: per cell the radius that is left on its ray, `stock` where the
//! tool never came. An error for more than `bar_rest::MAX_CELLS` cells, more than
//! `stock::MAX_SUBSTEPS` steps or more than `bar_rest::MAX_WORK` looks at a cell.
//!
//! **op 37 – points of a cross-axis spiral that stay** (`src/cross_chain.rs`). flags: 0.
//! ```text
//! n          u64      points (≥ 2)
//! n_fixed    u64
//! most       u64      longest stretch in points (≥ 1)
//! radius     f64      ball radius: the point that is watched, above the tip
//! tolerance  f64      so far outside, along the normal, a point left out may be missed
//! inside     f64      so far inside
//! sideways   f64      so far across the normal
//! x          f64 × n  radius of the tip
//! q          f64 × n  cross axis
//! psi        f64 × n  rotary axis in degrees
//! normal     f64 × n  direction of the surface normal in the part, radians
//! fixed      u64 × n_fixed   points that stay, ascending from 0 to n − 1
//! ```
//! Reply: grid `n_stay × 1`, the indices of the points that stay, ascending.
//!
//! **op 38 – how deep a tip may go over that rest** (`src/bar_rest.rs`, `lowest`). flags: 0.
//! ```text
//! na         u64
//! nphi       u64
//! around     u64      columns looked at to either side (≤ nphi)
//! n_pieces   u64
//! da         f64      distance of the rows
//! dphi       f64      angle between two columns, radians
//! rest       f64 × na × nphi     as op 36 answers it
//! profile    f64 × 8 × n_pieces
//! ```
//! Reply: grid `na × nphi`: the lowest radius of the tip at which the tool, standing over that
//! cell, does not cut into the rest; `-inf` where nothing is under it. Limits as for op 36.
//!
//! **op 39 – stretches of a ball path that other stretches make up for** (`src/spare_passes.rs`).
//! flags: 0.
//! ```text
//! n_points   u64
//! n_vertices u64
//! n_tris     u64
//! nx         u64
//! ny         u64
//! numbers    f64 × 16   grid x0, y0, sx, sy; ball radius; feed, plunge feed, rapid (mm/s),
//!                       acceleration (mm/s²); least gain (s); longest link (mm); height of a
//!                       link above the envelope; tolerance and allowance (mm); spacing of the
//!                       samples (mm); 0
//! points     f64 × 3 × n_points   the tip
//! kinds      u8 × n_points        how the tool gets there: 0 rapid, 1 feed, 2 plunge feed
//! vertices   f64 × 3 × n_vertices the part
//! triangles  u32 × 3 × n_tris     either way round
//! envelope   f64 × nx × ny        height of the tip over the grid, finite
//! ```
//! Reply: grid `n × 6`, one row per stretch, in path order, not overlapping: index of the point
//! whose move it begins on, share of that move (0 … 1), the same for its end, tip height at
//! which the link crosses, seconds saved.
//! An error for more than `spare_passes::MAX_ITEMS` stations, samples or columns of 0.5 mm under the
//! path (one that goes far away counts all the way there), and for too many pairs of the two.
//!
//! **op 40 – which moves run through air, and cut them** (server mode, `src/free_moves.rs`). Works
//! on a field stored with op 9, block after block. flags: 0.
//! ```text
//! key        u64      the stock
//! part_key   u64      the finished part on the same grid, stored with op 9; 0 = none
//! n_chords   u64
//! n_blocks   u64
//! n_pieces   u64
//! level      f64      so much higher than the tip must a cell stand to count
//! margin     f64      how far the asked width goes beyond the radius of the tool
//! substep    f64
//! chords     f64 × 9 × n_chords    from x, y, z, to x, y, z (what is cut); from z, to z of the
//!                                  question; width around the chord that must be free, negative:
//!                                  not asked
//! ends       u64 × n_blocks        number of chords up to and including each block
//! profile    f64 × 8 × n_pieces    the tool that cuts
//! ```
//! Reply: one column: blocks done, i0, i1, j0, j1 (rows and columns that may have changed), then
//! per chord of these blocks 1 (free) or 0, then the heights of that window. Fewer blocks than
//! asked: the next one hangs on the last bit of a distance, the caller judges it itself. An error
//! for more than `free_moves::MAX_LOOKS` cells to look at or `stock::MAX_SUBSTEPS` positions.
//!
//! **op 41 – distance of flat-ended cylinders from a stored mesh** (server mode,
//! `src/capsules.rs`, `sharp`). Body and reply as op 14. Capsules get the same answer as there;
//! a flat-ended cylinder that is clear of the mesh gets its distance to it, where op 14 gives a
//! bound that can be far below.
//!
//! **op 42 – points and normals of a B-spline surface** (`src/surface_points.rs`). flags: 0.
//! ```text
//! n_numbers  u64
//! n_pairs    u64
//! shape      u64 × 4             as one surface of op 29: degrees u, v; poles along u, v
//! numbers    f64 × n_numbers     as there: range in use, knots, poles, weights
//! pairs      f64 × 2 × n_pairs   (u, v), within the range in use
//! ```
//! Reply: grid `n_pairs × 6`: x, y, z, unit normal `S_u × S_v` (NaN where there is none).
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
//! 3. Answer it in `src/service.rs`, function `answer` (one `match` arm).
//! 4. Offer it in `ffi.rs` and `include/cam_kernel.h` for C and C++ callers.
//! 5. Add the Python side in `camaddon/kern.py` and a comparison test in `tests/`.
//!
//! Numbers of operations and the layout of existing bodies never change; a new need gets
//! a new number. Old callers keep working with new kernels.

use crate::adaptive::{self, AdaptiveJob, OperationType};
use crate::arcfit::ArcFitJob;
use crate::bar_rest::{self, LowestJob, Raster, RestJob};
use crate::bar_stock::BarStockJob;
use crate::capsules::CapsulesJob;
use crate::contour::ContourJob;
use crate::coverage::CoverageJob;
use crate::cross_chain::{self, CrossChainJob};
use crate::distance::SurfaceDistanceJob;
use crate::dropcutter::DropCutterJob;
use crate::envelope::{self, EnvelopeJob};
use crate::free_moves::{Limits, Question};
use crate::geodesic::GeodesicJob;
use crate::harmonic::HarmonicJob;
use crate::height_mesh::HeightMeshJob;
use crate::load_window::{self, Block, LoadWindowJob};
use crate::nurbs;
use crate::poses::PosesJob;
use crate::profile::{Profile, Segment};
use crate::raster::MeshHeightsJob;
use crate::section::SectionJob;
use crate::simplify::{self, SimplifyJob};
use crate::spare_passes::{self, SparePassesJob};
use crate::stencil::{self, StencilCountJob};
use crate::stock::{HeightField, Move};
use crate::surface_foot::{self, FootJob};
use crate::sweep::SweepJob;
use crate::tilted_stock::TiltedStockJob;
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
    (OP_HARMONIC, "harmonic"),
    (OP_SURFACE_DISTANCE, "surface-distance"),
    (OP_GEODESIC, "geodesic-2d"),
    (OP_TILTED_STOCK_CUT, "tilted-stock-cut"),
    (OP_ARC_FIT, "arc-fit"),
    (OP_HEIGHT_MESH, "height-mesh"),
    (OP_BAR_STOCK_CUT, "bar-stock-cut"),
    (OP_LOAD_WINDOW, "load-window"),
    (OP_STENCIL_COUNT, "stencil-count"),
    (OP_ENVELOPE, "line-envelope"),
    (OP_SIMPLIFY, "polyline-simplify"),
    (OP_STORE_SURFACES, "store-surfaces"),
    (OP_FOOT_STORED, "surface-foot-stored"),
    (OP_STORE_SURFACES_EDGES, "store-surfaces-edges"),
    (OP_SEGMENTS_STORED, "segment-distance-stored"),
    (OP_ADAPTIVE, "adaptive-clearing"),
    (OP_STENCIL_SET, "stencil-set"),
    (OP_STOCK_PROBED, "stock-cut-probed"),
    (OP_BAR_REST, "bar-rest"),
    (OP_CROSS_CHAIN, "cross-axis-chain"),
    (OP_BAR_LOWEST, "bar-lowest-tip"),
    (OP_SPARE_PASSES, "spare-passes"),
    (OP_FREE_MOVES, "free-moves-stored"),
    (OP_CYLINDERS_STORED, "cylinder-distance-stored"),
    (OP_SURFACE_POINTS, "surface-points"),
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
const OP_HARMONIC: u32 = 18;
const OP_SURFACE_DISTANCE: u32 = 19;
const OP_GEODESIC: u32 = 20;
const OP_TILTED_STOCK_CUT: u32 = 21;
const OP_ARC_FIT: u32 = 22;
const OP_HEIGHT_MESH: u32 = 23;
const OP_BAR_STOCK_CUT: u32 = 24;
const OP_LOAD_WINDOW: u32 = 25;
const OP_STENCIL_COUNT: u32 = 26;
const OP_ENVELOPE: u32 = 27;
const OP_SIMPLIFY: u32 = 28;
const OP_STORE_SURFACES: u32 = 29;
const OP_FOOT_STORED: u32 = 30;
const OP_STORE_SURFACES_EDGES: u32 = 31;
const OP_SEGMENTS_STORED: u32 = 32;
const OP_ADAPTIVE: u32 = 33;
const OP_STENCIL_SET: u32 = 34;
const OP_STOCK_PROBED: u32 = 35;
const OP_BAR_REST: u32 = 36;
const OP_CROSS_CHAIN: u32 = 37;
const OP_BAR_LOWEST: u32 = 38;
const OP_SPARE_PASSES: u32 = 39;
const OP_FREE_MOVES: u32 = 40;
const OP_CYLINDERS_STORED: u32 = 41;
const OP_SURFACE_POINTS: u32 = 42;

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
    VoxelBar(VoxelBarJob, u32),
    StockMeasured(StockCutJob, Vec<bool>),
    Coverage(CoverageJob),
    Sweep(SweepJob),
    Contour(ContourJob),
    Harmonic(HarmonicJob),
    SurfaceDistance(SurfaceDistanceJob),
    Geodesic(GeodesicJob),
    TiltedStockCut(TiltedStockJob),
    ArcFit(ArcFitJob),
    HeightMesh(HeightMeshJob),
    BarStockCut(BarStockJob),
    LoadWindow(LoadWindowJob, u32),
    StencilCount(StencilCountJob, u32),
    Envelope(EnvelopeJob, u32),
    Simplify(SimplifyJob),
    Adaptive(AdaptiveJob, u32),
    StencilSet(StencilCountJob),
    /// The cut, per move whether it begins a group, and from which lowering a cell counts.
    StockProbed(StockCutJob, Vec<bool>, f64),
    BarRest(RestJob, u32),
    CrossChain(CrossChainJob, u32),
    BarLowest(LowestJob, u32),
    SparePasses(SparePassesJob, u32),
    /// Op 42: surface, pairs (u, v), threads.
    SurfacePoints(nurbs::Surface, Vec<[f64; 2]>, u32),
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
    fn f64_arrays<const K: usize>(&mut self, n: usize) -> Result<Vec<[f64; K]>, String> {
        let stride = K * 8;
        let bytes = self.take(n.checked_mul(stride).ok_or("request too large")?)?;
        let mut out = Vec::with_capacity(n);
        for chunk in bytes.chunks_exact(stride) {
            let mut item = [0.0_f64; K];
            for (slot, b) in item.iter_mut().zip(chunk.chunks_exact(8)) {
                *slot = f64::from_le_bytes(b.try_into().unwrap());
            }
            out.push(item);
        }
        Ok(out)
    }
    fn u32_arrays<const K: usize>(&mut self, n: usize) -> Result<Vec<[u32; K]>, String> {
        let stride = K * 4;
        let bytes = self.take(n.checked_mul(stride).ok_or("request too large")?)?;
        let mut out = Vec::with_capacity(n);
        for chunk in bytes.chunks_exact(stride) {
            let mut item = [0u32; K];
            for (slot, b) in item.iter_mut().zip(chunk.chunks_exact(4)) {
                *slot = u32::from_le_bytes(b.try_into().unwrap());
            }
            out.push(item);
        }
        Ok(out)
    }
    fn u64_arrays<const K: usize>(&mut self, n: usize) -> Result<Vec<[u64; K]>, String> {
        let stride = K * 8;
        let bytes = self.take(n.checked_mul(stride).ok_or("request too large")?)?;
        let mut out = Vec::with_capacity(n);
        for chunk in bytes.chunks_exact(stride) {
            let mut item = [0u64; K];
            for (slot, b) in item.iter_mut().zip(chunk.chunks_exact(8)) {
                *slot = u64::from_le_bytes(b.try_into().unwrap());
            }
            out.push(item);
        }
        Ok(out)
    }
    fn moves(&mut self, n: usize) -> Result<(Vec<Move>, bool), String> {
        let bytes = self.take(n.checked_mul(48).ok_or("request too large")?)?;
        let mut out = Vec::with_capacity(n);
        let mut all_finite = true;
        for chunk in bytes.chunks_exact(48) {
            let mut v = [0.0_f64; 6];
            for (slot, b) in v.iter_mut().zip(chunk.chunks_exact(8)) {
                let x = f64::from_le_bytes(b.try_into().unwrap());
                if !x.is_finite() {
                    all_finite = false;
                }
                *slot = x;
            }
            out.push(Move {
                from: [v[0], v[1], v[2]],
                to: [v[3], v[4], v[5]],
            });
        }
        Ok((out, all_finite))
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
        let points = self.f64_arrays::<3>(n_points)?;
        let triangles = self.u32_arrays::<3>(n_tris)?;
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
    fn segments(&mut self, pieces: usize) -> Result<Vec<Segment>, String> {
        let flat = self.f64s(pieces.checked_mul(8).ok_or("request too large")?)?;
        flat.chunks_exact(8).map(Segment::from_wire).collect()
    }
    fn profile(&mut self, pieces: usize) -> Result<Profile, String> {
        Profile::new(self.segments(pieces)?)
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
            OP_VOXEL_BAR => {
                parse_voxel_bar(&mut r, flags).map(|job| Request::VoxelBar(job, threads))
            }
            OP_STOCK_MEASURED => {
                let job = parse_stock_cut(&mut r, threads)?;
                let measured = r.take(job.moves.len())?.iter().map(|&b| b != 0).collect();
                Ok(Request::StockMeasured(job, measured))
            }
            OP_COVERAGE => parse_coverage(&mut r, threads).map(Request::Coverage),
            OP_SWEEP => parse_sweep(&mut r, threads, flags).map(Request::Sweep),
            OP_CONTOUR => parse_contour(&mut r, flags).map(Request::Contour),
            OP_HARMONIC => parse_harmonic(&mut r, threads).map(Request::Harmonic),
            OP_SURFACE_DISTANCE => parse_surface_distance(&mut r).map(Request::SurfaceDistance),
            OP_GEODESIC => parse_geodesic(&mut r).map(Request::Geodesic),
            OP_TILTED_STOCK_CUT => {
                parse_tilted_stock_cut(&mut r, threads, flags).map(Request::TiltedStockCut)
            }
            OP_ARC_FIT => parse_arc_fit(&mut r).map(Request::ArcFit),
            OP_HEIGHT_MESH => parse_height_mesh(&mut r, threads).map(Request::HeightMesh),
            OP_BAR_STOCK_CUT => {
                parse_bar_stock_cut(&mut r, threads, flags).map(Request::BarStockCut)
            }
            OP_LOAD_WINDOW => {
                parse_load_window(&mut r, flags).map(|job| Request::LoadWindow(job, threads))
            }
            OP_STENCIL_COUNT => {
                parse_stencil_count(&mut r).map(|job| Request::StencilCount(job, threads))
            }
            OP_ENVELOPE => parse_envelope(&mut r).map(|job| Request::Envelope(job, threads)),
            OP_SIMPLIFY => parse_simplify(&mut r).map(Request::Simplify),
            OP_ADAPTIVE => parse_adaptive(&mut r, flags).map(|job| Request::Adaptive(job, threads)),
            OP_STENCIL_SET => {
                let job = parse_stencil_count(&mut r)?;
                stencil::check_set(&job)?;
                Ok(Request::StencilSet(job))
            }
            OP_STOCK_PROBED => {
                let job = parse_stock_cut(&mut r, threads)?;
                let counted_from = r.f64()?;
                if !(counted_from >= 0.0) {
                    return Err("counted_from must not be negative".into());
                }
                let starts = r.take(job.moves.len())?.iter().map(|&b| b != 0).collect();
                Ok(Request::StockProbed(job, starts, counted_from))
            }
            OP_BAR_REST => parse_bar_rest(&mut r).map(|job| Request::BarRest(job, threads)),
            OP_CROSS_CHAIN => {
                parse_cross_chain(&mut r).map(|job| Request::CrossChain(job, threads))
            }
            OP_BAR_LOWEST => parse_bar_lowest(&mut r).map(|job| Request::BarLowest(job, threads)),
            OP_SPARE_PASSES => {
                parse_spare_passes(&mut r).map(|job| Request::SparePasses(job, threads))
            }
            OP_SURFACE_POINTS => parse_surface_points(&mut r)
                .map(|(surface, pairs)| Request::SurfacePoints(surface, pairs, threads)),
            OP_STORE_FIELD
            | OP_CUT_STORED
            | OP_FREE_MOVES
            | OP_STORE_MESH
            | OP_POSES_STORED
            | OP_STORE_CAPSULE_MESH
            | OP_CAPSULES_STORED
            | OP_CYLINDERS_STORED
            | OP_STORE_SURFACES
            | OP_STORE_SURFACES_EDGES
            | OP_FOOT_STORED
            | OP_SEGMENTS_STORED => Err("this operation needs the server mode (--serve)".into()),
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
    let (moves, moves_finite) = r.moves(n_moves)?;
    let profile = r.profile(n_pieces)?;
    if !(step > 0.0) || !(substep > 0.0) {
        return Err("step and substep must be positive".into());
    }
    if !moves_finite {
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
    let poses = r.f64_arrays::<3>(n_poses)?;
    if poses.iter().flatten().any(|v| !v.is_finite()) {
        return Err("a pose is not finite".into());
    }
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
    let segments = r.f64_arrays::<8>(n_segments)?;
    if segments.iter().flatten().any(|v| !v.is_finite()) || !(reach > 0.0) || stop.is_nan() {
        return Err("segments and reach must be finite, reach positive".into());
    }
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
    let cell_bytes = r.take(n_cells.checked_mul(72).ok_or("request too large")?)?;
    let mut cells = Vec::with_capacity(n_cells);
    let mut all_finite = true;
    for chunk in cell_bytes.chunks_exact(72) {
        let mut c = [[0.0_f64; 3]; 3];
        for (corner, cb) in c.iter_mut().zip(chunk.chunks_exact(24)) {
            for (slot, b) in corner.iter_mut().zip(cb.chunks_exact(8)) {
                let x = f64::from_le_bytes(b.try_into().unwrap());
                if !x.is_finite() {
                    all_finite = false;
                }
                *slot = x;
            }
        }
        cells.push(c);
    }
    let segments = r.f64_arrays::<6>(n_segments)?;
    if !all_finite
        || segments.iter().flatten().any(|v| !v.is_finite())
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
    if segments
        .iter()
        .any(|s| span(s[0], s[3]) * span(s[1], s[4]) > 1.0e6)
    {
        return Err("a capsule spans more than a million grid cells".into());
    }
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
    let points = r.f64_arrays::<3>(n_points)?;
    if !(radius > 0.0) || !(step > 0.0) || z_from.is_nan() {
        return Err("radius and step must be positive".into());
    }
    if x.iter()
        .chain(&y)
        .chain(points.iter().flatten())
        .any(|v| !v.is_finite())
    {
        return Err("grid lines and points must be finite".into());
    }
    if x.windows(2).any(|w| w[0] > w[1]) || y.windows(2).any(|w| w[0] > w[1]) {
        return Err("grid lines must ascend".into());
    }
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

fn parse_harmonic(r: &mut Reader, threads: u32) -> Result<HarmonicJob, String> {
    let nx = r.count()?;
    let ny = r.count()?;
    let max_iter = r.count()?;
    let tol = r.f64()?;
    let cells = nx.checked_mul(ny).ok_or("request too large")?;
    let values = r.f64s(cells)?;
    let unknown = r.take(cells)?.to_vec();
    if tol.is_nan() || values.iter().any(|v| !v.is_finite()) {
        return Err("values and tol must be finite".into());
    }
    Ok(HarmonicJob {
        nx,
        ny,
        values,
        unknown,
        tol,
        max_iter,
        threads,
    })
}

fn parse_surface_distance(r: &mut Reader) -> Result<SurfaceDistanceJob, String> {
    let nx = r.count()?;
    let ny = r.count()?;
    let rounds = r.count()?;
    let sx = r.f64()?;
    let sy = r.f64()?;
    let cells = nx.checked_mul(ny).ok_or("request too large")?;
    let z = r.f64s(cells)?;
    let mask = r.take(cells)?.to_vec();
    if !(sx > 0.0) || !(sy > 0.0) || !sx.is_finite() || !sy.is_finite() {
        return Err("sx and sy must be positive and finite".into());
    }
    Ok(SurfaceDistanceJob {
        nx,
        ny,
        sx,
        sy,
        z,
        mask,
        rounds,
    })
}

fn parse_surface_points(r: &mut Reader) -> Result<(nurbs::Surface, Vec<[f64; 2]>), String> {
    let n_numbers = r.count()?;
    let n_pairs = r.count()?;
    let shape = r.u64_arrays::<4>(1)?;
    let numbers = r.f64s(n_numbers)?;
    let pairs = r.f64_arrays::<2>(n_pairs)?;
    let surface = nurbs::unpack(&shape, &numbers)?.pop().ok_or("no surface")?;
    Ok((surface, pairs))
}

fn parse_spare_passes(r: &mut Reader) -> Result<SparePassesJob, String> {
    let n_points = r.count()?;
    let n_vertices = r.count()?;
    let n_tris = r.count()?;
    let nx = r.count()?;
    let ny = r.count()?;
    let cells = nx.checked_mul(ny).ok_or("request too large")?;
    let numbers = r.f64s(16)?;
    let points = r.f64_arrays::<3>(n_points)?;
    let kinds = r.take(n_points)?.to_vec();
    let (vertices, triangles) = r.mesh(n_vertices, n_tris)?;
    let hull = r.f64s(cells)?;
    let [x0, y0, sx, sy, radius, feed, plunge, rapid, accel, min_gain, max_link, lift, tolerance, allowance, spacing, reserved] =
        numbers[..]
    else {
        return Err("sixteen numbers expected".into());
    };
    if numbers.iter().any(|v| !v.is_finite())
        || [sx, sy, radius, feed, plunge, rapid, accel, spacing]
            .iter()
            .any(|&v| !(v > 0.0))
        || [min_gain, max_link, lift, tolerance, allowance]
            .iter()
            .any(|&v| !(v >= 0.0))
        || reserved != 0.0
    {
        return Err("steps, speeds, radius and spacing must be positive and finite".into());
    }
    if nx == 0
        || ny == 0
        || points.iter().flatten().any(|v| !v.is_finite())
        || hull.iter().any(|v| !v.is_finite())
        || kinds.iter().any(|&k| k > spare_passes::PLUNGE)
    {
        return Err("path and envelope must be finite, kinds 0 to 2".into());
    }
    Ok(SparePassesJob {
        points,
        kinds,
        vertices,
        triangles,
        nx,
        ny,
        x0,
        y0,
        sx,
        sy,
        hull,
        radius,
        feed,
        plunge,
        rapid,
        accel,
        min_gain,
        max_link,
        lift,
        tolerance,
        allowance,
        spacing,
    })
}

fn parse_geodesic(r: &mut Reader) -> Result<GeodesicJob, String> {
    let nx = r.count()?;
    let ny = r.count()?;
    let rounds = r.count()?;
    let step = r.f64()?;
    let cells = nx.checked_mul(ny).ok_or("request too large")?;
    let start = r.f64s(cells)?;
    let free = r.take(cells)?.to_vec();
    if !(step > 0.0) || !step.is_finite() {
        return Err("step must be positive and finite".into());
    }
    Ok(GeodesicJob {
        nx,
        ny,
        step,
        start,
        free,
        rounds,
    })
}

fn parse_tilted_stock_cut(
    r: &mut Reader,
    threads: u32,
    flags: u32,
) -> Result<TiltedStockJob, String> {
    let nx = r.count()?;
    let ny = r.count()?;
    let n_moves = r.count()?;
    let z_min = r.f64()?;
    let substep = r.f64()?;
    let radius = r.f64()?;
    let length = r.f64()?;
    let x = r.f64s(nx)?;
    let y = r.f64s(ny)?;
    let cells = nx.checked_mul(ny).ok_or("request too large")?;
    let heights = r.f64s(cells)?;
    let p0 = r.f64_arrays::<3>(n_moves)?;
    let p1 = r.f64_arrays::<3>(n_moves)?;
    let a0 = r.f64_arrays::<3>(n_moves)?;
    let a1 = r.f64_arrays::<3>(n_moves)?;
    if !z_min.is_finite()
        || !(substep > 0.0)
        || !substep.is_finite()
        || !(radius > 0.0)
        || !radius.is_finite()
        || !(length >= 0.0)
        || !length.is_finite()
    {
        return Err("tilted stock parameters must be finite and valid".into());
    }
    if x.iter().chain(&y).chain(&heights).any(|v| !v.is_finite())
        || p0
            .iter()
            .chain(&p1)
            .chain(&a0)
            .chain(&a1)
            .flatten()
            .any(|v| !v.is_finite())
    {
        return Err("grid and moves must be finite".into());
    }
    Ok(TiltedStockJob {
        x,
        y,
        heights,
        z_min,
        substep,
        radius,
        length,
        ball: flags & 1 != 0,
        p0,
        p1,
        a0,
        a1,
        threads,
    })
}

fn parse_arc_fit(r: &mut Reader) -> Result<ArcFitJob, String> {
    let n_points = r.count()?;
    let tol = r.f64()?;
    let points = r.f64_arrays::<3>(n_points)?;
    if !(tol > 0.0) || !tol.is_finite() {
        return Err("tol must be positive and finite".into());
    }
    if points.iter().flatten().any(|v| !v.is_finite()) {
        return Err("points must be finite".into());
    }
    Ok(ArcFitJob { points, tol })
}

fn parse_height_mesh(r: &mut Reader, threads: u32) -> Result<HeightMeshJob, String> {
    let n = r.count()?;
    let m = r.count()?;
    let bottom = r.f64()?;
    let eps = r.f64()?;
    let x = r.f64s(n)?;
    let y = r.f64s(m)?;
    let nm = n.checked_mul(m).ok_or("grid too large")?;
    let heights = r.f64s(nm)?;
    if !bottom.is_finite() || !(eps >= 0.0) || !eps.is_finite() {
        return Err("bottom and eps must be finite, eps non-negative".into());
    }
    if x.iter().any(|v| !v.is_finite()) || y.iter().any(|v| !v.is_finite()) {
        return Err("grid axes must be finite".into());
    }
    Ok(HeightMeshJob {
        threads,
        x,
        y,
        heights,
        bottom,
        eps,
    })
}

fn parse_bar_stock_cut(r: &mut Reader, threads: u32, flags: u32) -> Result<BarStockJob, String> {
    let na = r.count()?;
    let nphi = r.count()?;
    let n_moves = r.count()?;
    let n_pieces = r.count()?;
    let bar_radius = r.f64()?;
    let substep = r.f64()?;
    let a = r.f64s(na)?;
    let n_cells = na.checked_mul(nphi).ok_or("bar grid too large")?;
    let radii = r.f64s(n_cells)?;
    let moves = r.f64_arrays::<8>(n_moves)?;
    let profile = r.profile(n_pieces)?;
    if !bar_radius.is_finite() || !(substep > 0.0) || !substep.is_finite() {
        return Err("bar_radius must be finite, substep positive and finite".into());
    }
    if a.iter().any(|v| !v.is_finite()) || moves.iter().flatten().any(|v| !v.is_finite()) {
        return Err("bar axes and moves must be finite".into());
    }
    Ok(BarStockJob {
        threads,
        a,
        nphi,
        bar_radius,
        r: radii,
        moves,
        substep,
        profile,
        convex: (flags & 1) != 0,
    })
}

fn parse_load_window(r: &mut Reader, flags: u32) -> Result<LoadWindowJob, String> {
    let n_pieces = r.count()?;
    let n_blocks = r.count()?;
    let window = r.f64()?;
    let window_min = r.f64()?;
    let tiny = r.f64()?;
    let sustained = r.f64()?;
    let peak = r.f64()?;
    let long = r.f64()?;
    let lengths = r.f64s(n_pieces)?;
    let volumes = r.f64s(n_pieces)?;
    let rows = r.f64_arrays::<5>(n_blocks)?;
    let mut blocks = Vec::with_capacity(n_blocks);
    for row in &rows {
        // Piece indices travel as doubles: whole, not negative, inside the pieces.
        let index = |v: f64| -> Result<usize, String> {
            if v >= 0.0 && v <= n_pieces as f64 && v.fract() == 0.0 {
                Ok(v as usize)
            } else {
                Err(format!(
                    "a block refers to piece {v}, but there are {n_pieces}"
                ))
            }
        };
        blocks.push(Block {
            first: index(row[0])?,
            end: index(row[1])?,
            depth: row[2],
            ae: row[3],
            feed_share: row[4],
        });
    }
    let job = LoadWindowJob {
        lengths,
        volumes,
        blocks,
        window,
        window_min,
        tiny,
        sustained,
        peak,
        long,
        compensated: (flags & 1) != 0,
    };
    load_window::check(&job)?;
    Ok(job)
}

fn parse_stencil_count(r: &mut Reader) -> Result<StencilCountJob, String> {
    let nx = r.count()?;
    let ny = r.count()?;
    let side = r.count()?;
    let n_places = r.count()?;
    let rows = r.f64_arrays::<2>(n_places)?;
    let mask = r
        .take(nx.checked_mul(ny).ok_or("request too large")?)?
        .to_vec();
    let stencil = r
        .take(side.checked_mul(side).ok_or("request too large")?)?
        .to_vec();
    let mut cells = Vec::with_capacity(n_places);
    for row in &rows {
        // Cell indices travel as doubles: whole numbers, small enough to be exact.
        let whole = |v: f64| v.fract() == 0.0 && v.abs() <= 9.0e15;
        if !whole(row[0]) || !whole(row[1]) {
            return Err(format!("a place names the cell ({}, {})", row[0], row[1]));
        }
        cells.push([row[0] as i64, row[1] as i64]);
    }
    let job = StencilCountJob {
        nx,
        ny,
        mask,
        side,
        stencil,
        cells,
    };
    stencil::check(&job)?;
    Ok(job)
}

fn parse_envelope(r: &mut Reader) -> Result<EnvelopeJob, String> {
    let n = r.count()?;
    let m = r.count()?;
    let g = r.f64s(n.checked_mul(m).ok_or("request too large")?)?;
    let y = r.f64s(m)?;
    let job = EnvelopeJob { n, m, g, y };
    envelope::check(&job)?;
    Ok(job)
}

fn parse_simplify(r: &mut Reader) -> Result<SimplifyJob, String> {
    let n = r.count()?;
    let dim = r.count()?;
    let closed = r.u64()?;
    let tolerance = r.f64()?;
    let short = r.f64()?;
    if dim != 2 && dim != 3 {
        return Err(format!("{dim} coordinates per point, 2 or 3 are known"));
    }
    if closed > 1 {
        return Err(format!("closed is {closed}, 0 or 1 are known"));
    }
    let points = r.f64s(n.checked_mul(dim).ok_or("request too large")?)?;
    let job = SimplifyJob {
        dim,
        closed: closed == 1,
        tolerance,
        short,
        points,
    };
    simplify::check(&job)?;
    Ok(job)
}

fn parse_adaptive(r: &mut Reader, flags: u32) -> Result<AdaptiveJob, String> {
    let n_stock = r.count()?;
    let n_area = r.count()?;
    let n_cleared = r.count()?;
    let n_points = r.count()?;
    let op_type = r.u64()?;
    let numbers = r.f64s(7)?;
    if flags > 3 {
        return Err(format!("flags {flags}, only bits 0 and 1 are known"));
    }
    if op_type != 0 {
        return Err(format!(
            "operation type {op_type}: only clearing inside (0) is computed here"
        ));
    }
    if n_points > adaptive::MAX_POINTS {
        return Err(format!(
            "{n_points} points, at most {} are taken",
            adaptive::MAX_POINTS
        ));
    }
    let n_polygons = n_stock
        .checked_add(n_area)
        .and_then(|n| n.checked_add(n_cleared))
        .ok_or("request too large")?;
    let counts = r.u64_arrays::<1>(n_polygons)?;
    let mut total: u64 = 0;
    for c in &counts {
        total = total.checked_add(c[0]).ok_or("request too large")?;
    }
    if total != n_points as u64 {
        return Err(format!(
            "the polygons have {total} points together, the request says {n_points}"
        ));
    }
    let points = r.f64_arrays::<2>(n_points)?;
    let mut at = 0;
    let mut polygons = counts.iter().map(|c| {
        let path = points[at..at + c[0] as usize].to_vec();
        at += c[0] as usize;
        path
    });
    let stock_paths: Vec<_> = polygons.by_ref().take(n_stock).collect();
    let paths: Vec<_> = polygons.by_ref().take(n_area).collect();
    let cleared_paths: Vec<_> = polygons.collect();
    let job = AdaptiveJob {
        tool_diameter: numbers[0],
        step_over_factor: numbers[1],
        tolerance: numbers[2],
        helix_ramp_target_diameter: numbers[3],
        helix_ramp_min_diameter: numbers[4],
        stock_to_leave: numbers[5],
        keep_tool_down_dist_ratio: numbers[6],
        force_inside_out: flags & 1 != 0,
        finishing_profile: flags & 2 != 0,
        op_type: OperationType::ClearingInside,
        stock_paths,
        paths,
        cleared_paths,
    };
    adaptive::check(&job)?;
    Ok(job)
}

fn parse_bar_rest(r: &mut Reader) -> Result<RestJob, String> {
    let (na, nphi) = (r.count()?, r.count()?);
    let (n_points, n_pieces) = (r.count()?, r.count()?);
    let stock = r.f64()?;
    let a_from = r.f64()?;
    let da = r.f64()?;
    let arc = r.f64()?;
    let job = RestJob {
        raster: Raster {
            na,
            nphi,
            a_from,
            da,
        },
        stock,
        arc,
        path: r.f64_arrays::<4>(n_points)?,
        form: r.segments(n_pieces)?,
    };
    bar_rest::check_rest(&job)?;
    Ok(job)
}

fn parse_cross_chain(r: &mut Reader) -> Result<CrossChainJob, String> {
    let (n, n_fixed) = (r.count()?, r.count()?);
    // More than all points is as good as all points.
    let most = usize::try_from(r.u64()?).unwrap_or(usize::MAX);
    let radius = r.f64()?;
    let tolerance = r.f64()?;
    let inside = r.f64()?;
    let sideways = r.f64()?;
    let (x, q, psi, normal) = (r.f64s(n)?, r.f64s(n)?, r.f64s(n)?, r.f64s(n)?);
    let fixed = r
        .u64_arrays::<1>(n_fixed)?
        .iter()
        .map(|f| usize::try_from(f[0]).map_err(|_| "a fixed point is out of range".to_string()))
        .collect::<Result<_, _>>()?;
    let job = CrossChainJob {
        x,
        q,
        psi,
        normal,
        fixed,
        most,
        radius,
        tolerance,
        inside,
        sideways,
    };
    cross_chain::check(&job)?;
    Ok(job)
}

fn parse_bar_lowest(r: &mut Reader) -> Result<LowestJob, String> {
    let (na, nphi) = (r.count()?, r.count()?);
    let (around, n_pieces) = (r.count()?, r.count()?);
    let da = r.f64()?;
    let dphi = r.f64()?;
    let job = LowestJob {
        na,
        nphi,
        da,
        dphi,
        around,
        rest: r.f64s(na.checked_mul(nphi).ok_or("request too large")?)?,
        form: r.segments(n_pieces)?,
    };
    bar_rest::check_lowest(&job)?;
    Ok(job)
}

fn parse_section(r: &mut Reader, threads: u32) -> Result<SectionJob, String> {
    let n_points = r.count()?;
    let n_tris = r.count()?;
    let n_planes = r.count()?;
    let (points, triangles) = r.mesh(n_points, n_tris)?;
    let planes = r.f64_arrays::<12>(n_planes)?;
    if planes.iter().flatten().any(|v| !v.is_finite()) {
        return Err("a plane is not finite".into());
    }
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
    let moves = r.f64_arrays::<4>(n_moves)?;
    if !(h > 0.0) || !(radius > 0.0) || !(tool_radius > 0.0) || !a_from.is_finite() {
        return Err("bar and tool sizes must be positive".into());
    }
    if moves.iter().flatten().any(|v| !v.is_finite()) {
        return Err("a move is not finite".into());
    }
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
    FreeMoves {
        key: u64,
        part: Option<u64>,
        chords: Vec<Move>,
        questions: Vec<Question>,
        ends: Vec<usize>,
        profile: Profile,
        limits: Limits,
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
        /// Op 41: flat-ended cylinders get their distance, not a bound.
        sharp: bool,
    },
    StoreSurfaces {
        key: u64,
        job: FootJob,
    },
    FootStored {
        key: u64,
        queries: Vec<[f64; 3]>,
        reach: f64,
    },
    SegmentsStored {
        key: u64,
        segments: Vec<[f64; 6]>,
        reach: f64,
        /// The part is a solid: a segment in it is "inside".
        solid: bool,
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
            OP_FREE_MOVES,
            OP_STORE_MESH,
            OP_POSES_STORED,
            OP_STORE_CAPSULE_MESH,
            OP_CAPSULES_STORED,
            OP_CYLINDERS_STORED,
            OP_STORE_SURFACES,
            OP_STORE_SURFACES_EDGES,
            OP_FOOT_STORED,
            OP_SEGMENTS_STORED,
        ];
        if !state.contains(&op) {
            return None;
        }
        let _threads = r.u32().ok()?;
        let flags = r.u32().ok()?;
        let _reserved = r.u32().ok()?;
        Some(match op {
            OP_STORE_FIELD => parse_store_field(&mut r),
            OP_CUT_STORED => parse_cut_stored(&mut r),
            OP_FREE_MOVES => parse_free_moves(&mut r),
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
            OP_STORE_SURFACES => parse_store_surfaces(&mut r),
            OP_STORE_SURFACES_EDGES => parse_store_surfaces_edges(&mut r),
            OP_FOOT_STORED => parse_foot_stored(&mut r),
            OP_SEGMENTS_STORED => parse_segments_stored(&mut r, flags),
            _ => parse_capsules_stored(&mut r, op == OP_CYLINDERS_STORED),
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
    let poses = r.f64_arrays::<3>(n_poses)?;
    if poses.iter().flatten().any(|v| !v.is_finite()) {
        return Err("a pose is not finite".into());
    }
    let profile = r.profile(n_pieces)?;
    Ok(StateRequest::PosesStored {
        key,
        poses,
        profile,
    })
}

fn parse_capsules_stored(r: &mut Reader, sharp: bool) -> Result<StateRequest, String> {
    let key = r.u64()?;
    let n_segments = r.count()?;
    let reach = r.f64()?;
    let stop = r.f64()?;
    let segments = r.f64_arrays::<8>(n_segments)?;
    if segments.iter().flatten().any(|v| !v.is_finite()) || !(reach > 0.0) || stop.is_nan() {
        return Err("segments and reach must be finite, reach positive".into());
    }
    Ok(StateRequest::CapsulesStored {
        key,
        segments,
        reach,
        stop,
        sharp,
    })
}

fn parse_store_surfaces(r: &mut Reader) -> Result<StateRequest, String> {
    let key = r.u64()?;
    let n_surfaces = r.count()?;
    let n_points = r.count()?;
    let n_tris = r.count()?;
    let n_numbers = r.count()?;
    let tolerance = r.f64()?;
    let shapes = r.u64_arrays::<4>(n_surfaces)?;
    let numbers = r.f64s(n_numbers)?;
    let (points, triangles) = r.mesh(n_points, n_tris)?;
    let faces = r
        .u32_arrays::<1>(n_tris)?
        .into_iter()
        .map(|f| f[0])
        .collect();
    let surfaces = nurbs::unpack(&shapes, &numbers)?;
    // Everything else (tolerance, finite points) is checked where the job is prepared.
    Ok(StateRequest::StoreSurfaces {
        key,
        job: FootJob {
            surfaces,
            points,
            triangles,
            faces,
            tolerance,
            curves: Vec::new(),
        },
    })
}

fn parse_store_surfaces_edges(r: &mut Reader) -> Result<StateRequest, String> {
    let key = r.u64()?;
    let n_surfaces = r.count()?;
    let n_points = r.count()?;
    let n_tris = r.count()?;
    let n_numbers = r.count()?;
    let n_curves = r.count()?;
    let n_curve_numbers = r.count()?;
    let tolerance = r.f64()?;
    let shapes = r.u64_arrays::<4>(n_surfaces)?;
    let numbers = r.f64s(n_numbers)?;
    let curve_shapes = r.u64_arrays::<2>(n_curves)?;
    let curve_numbers = r.f64s(n_curve_numbers)?;
    let (points, triangles) = r.mesh(n_points, n_tris)?;
    let faces = r
        .u32_arrays::<1>(n_tris)?
        .into_iter()
        .map(|f| f[0])
        .collect();
    let surfaces = nurbs::unpack(&shapes, &numbers)?;
    let curves = nurbs::unpack_curves(&curve_shapes, &curve_numbers)?;
    Ok(StateRequest::StoreSurfaces {
        key,
        job: FootJob {
            surfaces,
            points,
            triangles,
            faces,
            tolerance,
            curves,
        },
    })
}

fn parse_foot_stored(r: &mut Reader) -> Result<StateRequest, String> {
    let key = r.u64()?;
    let n_queries = r.count()?;
    let reach = r.f64()?;
    let queries = r.f64_arrays::<3>(n_queries)?;
    surface_foot::check_reach(reach)?;
    if queries.iter().flatten().any(|v| !v.is_finite()) {
        return Err("a query point is not finite".into());
    }
    Ok(StateRequest::FootStored {
        key,
        queries,
        reach,
    })
}

fn parse_segments_stored(r: &mut Reader, flags: u32) -> Result<StateRequest, String> {
    if flags > 1 {
        return Err(format!("unknown flags {flags} for the segment distance"));
    }
    let key = r.u64()?;
    let n_segments = r.count()?;
    let reach = r.f64()?;
    let segments = r.f64_arrays::<6>(n_segments)?;
    surface_foot::check_reach(reach)?;
    if segments.iter().flatten().any(|v| !v.is_finite()) {
        return Err("a segment is not finite".into());
    }
    Ok(StateRequest::SegmentsStored {
        key,
        segments,
        reach,
        solid: flags & 1 == 0,
    })
}

fn parse_cut_stored(r: &mut Reader) -> Result<StateRequest, String> {
    let key = r.u64()?;
    let n_moves = r.count()?;
    let n_pieces = r.count()?;
    let substep = r.f64()?;
    let (moves, moves_finite) = r.moves(n_moves)?;
    if !moves_finite || !(substep > 0.0) {
        return Err("moves must be finite, substep positive".into());
    }
    let profile = r.profile(n_pieces)?;
    Ok(StateRequest::CutStored {
        key,
        moves,
        profile,
        substep,
    })
}

fn parse_free_moves(r: &mut Reader) -> Result<StateRequest, String> {
    let key = r.u64()?;
    let part = Some(r.u64()?).filter(|&k| k != 0);
    let n_chords = r.count()?;
    let n_blocks = r.count()?;
    let n_pieces = r.count()?;
    let limits = Limits {
        level: r.f64()?,
        margin: r.f64()?,
        substep: r.f64()?,
    };
    let rows = r.f64_arrays::<9>(n_chords)?;
    if rows.iter().flatten().any(|v| !v.is_finite()) {
        return Err("chords must be finite".into());
    }
    let ends = r
        .u64_arrays::<1>(n_blocks)?
        .iter()
        .map(|e| usize::try_from(e[0]).map_err(|_| "request too large".to_string()))
        .collect::<Result<_, _>>()?;
    let profile = r.profile(n_pieces)?;
    Ok(StateRequest::FreeMoves {
        key,
        part,
        chords: rows
            .iter()
            .map(|c| Move {
                from: [c[0], c[1], c[2]],
                to: [c[3], c[4], c[5]],
            })
            .collect(),
        questions: rows
            .iter()
            .map(|c| Question {
                from: [c[0], c[1]],
                to: [c[3], c[4]],
                z: c[6].min(c[7]),
                width: c[8],
            })
            .collect(),
        ends,
        profile,
        limits,
    })
}

pub fn reply_grid_bytes(count: usize, rows: usize, values: &[f64], bytes: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(28 + values.len() * 8 + 8 + bytes.len());
    out.extend_from_slice(MAGIC_OUT);
    out.extend_from_slice(&2u32.to_le_bytes());
    out.extend_from_slice(&(count as u64).to_le_bytes());
    out.extend_from_slice(&(rows as u64).to_le_bytes());
    for v in values {
        out.extend_from_slice(&v.to_le_bytes());
    }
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
