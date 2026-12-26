# cam-kernel

A small native program that does the heavy number work of the FreeCAD CAM addon:
one process, all CPU cores, one copy of the data in memory.

It is written in Rust. The addon itself stays a Python addon; it starts this program,
hands it numbers and gets numbers back. If the program is missing for a platform, the
addon computes the same thing in Python as before, only slower.

Status: the addon uses these operations through the bridge `camaddon/kern.py`:

| No. | Operation | Module | Replaces in the addon |
|---|---|---|---|
| 1 | drop cutter: tool envelope over a triangle mesh | `src/dropcutter.rs` | `hoehenfeld.zeilen_stueck` |
| 2 | cut stock: height field cut along tool moves | `src/stock.rs` | `restmaterial.Quader.fahre_stuecke` |
| 3 | mesh heights: top of a triangle mesh on a grid | `src/raster.rs` | `hoehenfeld.hoehen` |
| 4 | drop cutter for free poses around a rotary axis | `src/poses.rs` | `vierachs_huelle.je_stellung` |
| 5 | distance of capsules and flat-ended cylinders from a mesh | `src/capsules.rs` | `flanke_bahn.stoesst_an` (holder check) |
| 6 | section of a mesh with planes | `src/section.rs` | `rundgewinde.schnitte` for bodies made of triangles |
| 7 | bar as voxels, cut in order along 4-axis moves | `src/voxelbar.rs` | `voxelstange.Voxelstange.fahre` |
| 8 | stock cut move by move, removed volume per move | `src/stock.rs` (`cut_measured`) | `raeumen_bahn._last_volumen` (load of a clearing path) |
| 9, 10 | store a height field, cut it move by move (server mode) | `src/service.rs` | `freiwege._abfahren` (free-move check) |
| 11, 12 | store a mesh, poses on it (server mode) | `src/service.rs`, `src/poses.rs` (`PoseBase`) | `vierachs_huelle.je_stellung` and the envelopes around the axis |
| 13, 14 | store a mesh, capsule distances to it (server mode) | `src/service.rs`, `src/capsules.rs` (`CapsuleBase`) | `netzabstand.Netz.kapseln` (collision of tool and holder, 3+2) |
| 15 | coverage of surface cells by the capsules of a ball path | `src/coverage.rs` | `simultan_abtrag.deckung` (does a simultaneous finish leave cells uncut?) |
| 16 | exact sweep of a ball or flat end mill through a height field | `src/sweep.rs` | `simultan_abtrag.fahren` (material, load and air of a simultaneous path) |
| 17 | contour lines of a grid field (marching squares, chained) | `src/contour.rs` | `raeumen_bahn._hoehenlinien` (outlines of clearing, ring limit, 3D roughing) |
| 18 | harmonic field on a regular grid (red-black SOR) | `src/harmonic.rs` | `raeumen_bahn._harmonisch` (HSM morph clearing) |
| 19 | 3D surface distance field (16-direction chamfer sweep) | `src/distance.rs` | `schlichten3d_bahn._abstandsfeld` (equidistant 3D finishing) |
| 20 | 2D octagonal geodesic distance field with obstacles | `src/geodesic.rs` | `raeumen_bahn._geodaetisch` (clearing rings & obstacle avoidance) |
| 21 | tilted-tool stock cut on a height field (cylinder / ball) | `src/tilted_stock.rs` | `schraeg_abtrag._abtragen` (5-axis / 3+2 stock removal preview) |
| 22 | line & XY circular-arc fitting of a 3D polyline | `src/arcfit.rs` | `bogenfit.stuecke` (G1 → G2/G3 arc compression in postprocessor) |
| 23 | closed triangle mesh from a height field | `src/height_mesh.rs` | `fertigteil.netz_aus_hoehen` (finished part as a mesh) |
| 24 | bar stock (grid along the axis × angle) cut along 4-axis moves | `src/bar_stock.rs` | `restmaterial.Stange.fahre_stuecke` |
| 25 | cutting load of a path in a sliding window | `src/load_window.rs` | `raeumen_bahn._last_auswerten` (does a clearing path keep its load?) |
| 26 | set cells of a mask under a stencil, at many places | `src/stencil.rs` | `raeumen_bahn._Feld.ungeschnitten` (uncut stock under the tool face – may a lead-in go here?) |
| 27 | per grid node the smallest of "value on a line + squared distance to the line" | `src/envelope.rs` | `ringgrenze._quer`, `raeumen_bahn._Feld.abstand_zu` (distance of every node to a boundary, second axis) |
| 28 | points of a polyline that stay when it is simplified (Douglas–Peucker), plane and space | `src/simplify.rs` | `raeumen_bahn._vereinfacht`, `schlichten3d_bahn._vereinfacht`, `schlichten3d_bahn._vereinfacht3d` (fewer corners in outlines and finishing passes) |
| 29, 30 | store the NURBS surfaces and the mesh of a part, foot points on the exact surfaces (server mode) | `src/surface_foot.rs`, `src/nurbs.rs`, `src/service.rs` | `shape.distToShape(vertex)` of OpenCascade, point by point (distance and normal of a point to the exact part; not wired into the addon yet) |
| 33 | adaptive clearing: tool paths that clear an area of the plane with a constant cut – a port of FreeCAD's `Adaptive2d`, deterministic | `src/adaptive.rs`, `src/adaptive/` | `area.Adaptive2d(...).Execute(...)` of FreeCAD in `raeumen_bahn.adaptiv_kern` (bridge: `kern.adaptiv`) |
| 34 | set the cells of a mask under a stencil, at many places | `src/stencil.rs` (`set`) | `raeumen_bahn._Feld.merke` (the tool has passed here: what lay under its face is cut) |
| 35 | stock cut on a height field, probed in groups of moves (removed height sum, depth of cut) | `src/stock.rs` (`cut_probed`) | `pruefstand.messen` (the test bench: removed volume and width of cut of every block of a path) |
| 36 | what a roughing path around the rotary axis leaves on the bar | `src/bar_rest.rs` (`rest`) | `vierachs_schlichten.rest_nach` (rest that finishing and flat levels have to deal with) |
| 37 | points of a spiral with the cross axis that stay when it is written as few straight moves | `src/cross_chain.rs` | `vierachs_bahn._zusammen_quer` |
| 38 | how deep a tip may go over that rest | `src/bar_rest.rs` (`lowest`) | `vierachs_bahn.tiefste_stueck` (finishing never cuts into the rest it was not made for) |
| 39 | stretches of a ball path that other stretches make up for | `src/spare_passes.rs` | nothing: `schlichten3d_bahn._ohne_entbehrliches` leaves the path as it is without it (equidistant finishing, rings side by side on steep walls) |
| 40 | which chords of a path run free, over whole runs of moves of a stored height field (server mode) | `src/free_moves.rs` | `freiwege._abfahren` (free-move check; without it ops 9 and 10, move by move) |
| 41 | distance of flat-ended cylinders from a stored mesh (server mode) | `src/capsules.rs` (`cylinder_triangle`) | `netzabstand.Netz.kapseln` with `strecken`, `Netz.kapseln_weit` (collision check; without it the bound of op 14, and OpenCascade where that is not enough) |
| 42 | points and normals of a B-spline surface at many parameter pairs | `src/surface_points.rs` | `schlichten3d_bahn._FlussFlaeche` (finishing along the parameter lines of a face; without it OpenCascade's `valueAt` and `normalAt`, one by one) |

`cam-kernel --operations` lists what a given build knows.

## Three ways in

The kernel is a library first, so that it can serve more than this addon:

| Way in | For whom | What you get |
|---|---|---|
| **Rust crate** `cam_kernel` | Rust programs | `cam_kernel::dropcutter::run(&job)` |
| **C interface** `include/cam_kernel.h` | C, C++ (FreeCAD itself), Python via `ctypes`, anything that can call C | shared library `libcam_kernel.so` / `cam_kernel.dll` or static library; plain C types, caller-owned buffers, status codes, no panics across the boundary |
| **Program** `cam-kernel` | any language that can start a process | one binary request on standard input, one reply on standard output (`src/wire.rs`) |

The program also runs as a server (`cam-kernel --serve`): length-prefixed requests one
after the other over the same pipe, with state in between (a stored height field, ops 9
and 10). That is for many small questions in a row, where starting a process for each
would cost more than the question – the addon's free-move check sends only the moves of
each block and gets back only the window of the field that may have changed.

The addon uses the program: it needs no Python version to match, and a fault in the
kernel cannot take FreeCAD down with it. FreeCAD's C++ code could link the library and
call the same function directly, without a process and without copying the mesh.

The C interface offers every stateless operation: drop cutter, stock cut, mesh heights,
poses, capsule distance, mesh section, voxel bar, capsule coverage, sweep cut, harmonic
field, 3D surface distance, 2D geodesic distance, tilted-tool stock cut, arc fitting,
height-field mesh, bar stock cut, load window, stencil count, line envelope, polyline
simplification, adaptive clearing, stencil set, rest and lowest tip on the bar and the chain
with the cross axis (ops 1–7, 15, 16, 18–28, 33, 34, 36–38). The
measured and the probed stock cut (ops 8 and 35) are reached through the program and from
Rust (`HeightField::cut_measured`, `cut_probed`), and so are ops 39 and 42. The server operations
(9–14, 29, 30, 40, 41) keep state between calls; a C caller keeps its own
mesh and calls the stateless function instead. `tests/ffi.rs` checks that the C functions
give the same answers as the program, bit for bit (for ops 15, 16, 18–28, 33 and 34). Every function honours `threads`
(0 = all cores) – until 2026-11-29 the C functions accepted it but did not apply it.

New operations are added to the library once and are then reachable all three ways.

## Why this exists

### The problem

FreeCAD talks to addons through Python, and a Python program computes on one core at a
time. The interpreter has a single global lock (the GIL): only the thread holding it may
run Python code. That was a reasonable design in 1991 and is the reason Python cannot
use a modern CPU on its own.

The addon worked around it in two ways:

1. **numpy** – array maths in C. Fast, but still one core for most operations, and the
   algorithms have to be bent into array form ("spread every triangle onto the stations
   it can reach, in blocks of 8192 pairs"), which makes them hard to read and to change.
2. **A pool of FreeCADCmd processes** (`camaddon/nebenrechner.py`) – one full FreeCAD
   per core. Every process has its own copy of the mesh and of FreeCAD itself. On a
   24-thread machine that is 24 FreeCAD processes holding 1.5–2 GB together before any
   work starts, plus the cost of sending the data to each of them.

On 2026-11-28 a helper script that followed the same pattern (twelve Python processes,
each loading the whole data set) used 25 GB within 20 seconds; the system's memory
watchdog killed the whole desktop session four times that day. The root cause is not
that script: it is that "use all cores" in Python always means "hold everything in
memory several times".

### The decision

Move the pure number work out of Python into a program that can use threads:

* **One process, shared memory.** All cores read the same mesh. Nothing is copied,
  nothing is sent between processes.
* **Plain algorithms.** A loop over lines, a loop over triangles. No array gymnastics.
* **Not tied to FreeCAD's Python.** It is a separate executable, not a Python extension
  module, so it does not have to match the Python version of each FreeCAD build. One
  build per operating system is enough.
* **Optional.** The Python path stays. A platform without a build of the kernel loses
  speed, not function.

### Measured (2026-11-29, 12 cores / 24 threads, mesh of 68 242 triangles, 647 592 stations)

| Tool | cam-kernel | Python + 24 FreeCADCmd workers |
|---|---|---|
| end mill Ø 12 | 0.11 s | 5.43 s |
| ball Ø 6 | 0.27 s | 0.46 s |
| bull nose Ø 10 R 1 | 0.29 s | 7.46 s |
| memory | 0.10 GB | 1.8 GB (the workers) |

The kernel times include starting the process and passing the data through pipes.

Smaller jobs, same mesh and machine:

| Operation | cam-kernel | Python |
|---|---|---|
| cut stock: 20 298 moves (10.3 m), ball Ø 6, field 183 × 123 | 0.01 s | 0.13 s (with the worker pool) |
| mesh heights: 552 972 cells | 0.03 s | 0.08 s |
| poses around the bar: 200 000 poses in 20 000 directions, end mill Ø 12 | 2.0 s | 20.6 s (with the worker pool) |
| the same, ball Ø 6 | 1.1 s | 9.2 s |
| the same, bull nose Ø 10 R 1 | 1.9 s | 24.9 s |
| 200 000 poses in only 360 directions, end mill / ball / bull nose | 2.0 / 1.1 / 1.8 s | 4.7 / 1.2 / 6.0 s |

| holder check: 2 000 tool positions × 3 bodies against 68 242 triangles | 1.2 s | 37.7 s (one process) |

In the addon's window (4-axis assistant, the same mesh, from choosing the faces to "create",
roughing, semi-finishing and finishing): 118 s with the kernel (all envelopes around the
axis and the holder check), 440 s without, the same number of worker processes. The
roughing paths lie on top of each other: 99.9 % of the moves within 0.6 µm.

Results agree: identical for the end mill; for ball and bull nose 99.9 % of the stations
differ by less than 0.07 µm, the largest difference is 1.9 µm. At the stations with the
largest difference an independent brute-force check (dense sampling of the triangles)
shows the Python result slightly too low and the kernel result above the check's lower
bound – the kernel is the more exact of the two. Both are far inside the mesh tolerance
(20 µm).

### Why Rust and not C++

Both are equally fast. Rust was chosen because:

* The compiler rejects whole classes of mistakes that C++ accepts: use of freed memory,
  reads past the end of an array, two threads writing the same data. For a program that
  computes tool paths, a silently wrong number is worse than a crash; Rust rules out the
  usual sources of both.
* Spreading a loop over all cores is one line (`par_iter`), and the compiler checks
  that it is safe.
* Building the Windows program from Linux is a supported, routine step.
* One static executable without runtime dependencies is the normal result.

What speaks for C++: FreeCAD itself is C++, so FreeCAD developers can read it without
learning a second language, and code could move into FreeCAD directly. The kernel is
kept small and its algorithms are described in plain words in the source so that
porting a piece to C++ is a mechanical job if someone wants to adopt it.

### Why English here

The addon's Python code uses German names. The kernel does not: its names, comments and
this document are English, so that people from the FreeCAD project can read it and take
from it what they like. `camaddon/kern.py` is the only place where the two meet.

## What belongs in the kernel

Yes: everything that is only numbers – tool envelope over a mesh (drop cutter), stock
model, collision against a mesh, measuring air cuts, re-reading NC programs.

No: anything that needs OpenCascade (cutting solids, recognising faces). That stays in
FreeCAD.

## The drop cutter

Question: on a set of parallel lines over a triangle mesh, how deep may the tip of a
tool go at each station so that the tool face just touches the mesh from above?

The tool face is a profile `z = height(rho)` (`rho`: distance from the axis), made of
flat, conical and circular pieces – exactly the addon's `fraeserform.Form`. For one
station the answer is the highest of:

* a mesh point under the tool: `z_point − height(distance)`
* a mesh edge under the tool: the best point on the part of the edge under the tool
  (closed form for a flat face, golden-section search otherwise – the function is
  concave for a convex profile)
* the inside of a triangle: the point where the tool face is parallel to the triangle

Lines are independent, so they are computed in parallel. See `src/dropcutter.rs`.

## Poses around a rotary axis

For 4-axis work the tool does not come from above but from any direction around the
bar. The mesh is given in the frame of the bar (`a` along the axis, `u`, `v` across); a
pose is a direction, a sideways shift and a position along the bar. Seen from the tool
this is the plain drop cutter at one station. Finding the few elements under the tool is
most of the work: all triangles, edges and points lie in one tree of boxes in the frame
of the bar (`src/box_tree.rs`). Seen from a pose, nothing in a box can hold the tip higher
than the box's greatest height minus the tool face at the box's smallest distance from the
axis; the search takes the box with the highest bound first and leaves out what cannot beat
the best contact so far. See `src/poses.rs`.

Until 2026-12-23 directions were cut into 60 sectors, and each sector in use got its own
grid, built anew for every request. The tree is built once per mesh and serves every
direction and every tool. Measured on the 4-axis assistant's requests at a part of 68 242
triangles (234 requests, about 3.7 million poses, replayed):

| | sector grids | tree of boxes |
|---|---|---|
| wall clock, 24 threads | 15 s | 1.5 s |
| processor time | 300 s | 23 s |
| peak memory of the kernel | 474 MB | 45 MB |

The answers to those requests are the same bits. In general they may differ in the last
digits (up to 1.4e-14 mm on random meshes): which elements are skipped because they cannot
beat the best contact depends on the order in which they are looked at. With the tree that
order is fixed, whatever the number of threads.

## Free moves in one question (op 40)

The addon speeds a path up where nothing is in the way. It has to judge every chord (1 mm at
most) against the stock as it stands **before** that move, and cut the move afterwards. With
ops 9 and 10 that was one question per move and the judging stayed in Python. Op 40 takes a run
of up to 2000 moves: per move it judges all chords, then cuts, and it sends back one bit per
chord and the window that changed.

The answer hangs on "is this cell within reach": `hypot(…) <= width`. numpy's `hypot` and Rust's
may differ in the last bit. Where the distance is so close to the limit that the last bit
decides, and it is not exact (along an axis, 3-4-5), the kernel stops **before** that move and
says so; Python judges this one and hands the next run over. 57 249 chords of random paths: same
path, same answers, same field, bit for bit.

Measured (one process, 2026-12-26): finishing of a free-form face, ball Ø 6, 50 000 moves
3.96 → 0.46 s; clearing of a plate 300 × 200, 11 500 moves 1.76 → 0.19 s. The addon no longer
sends this to its FreeCAD worker processes, each of which held its own field.

## Distance of a flat end mill (op 41)

Op 14 answers for a flat-ended cylinder with a bound: the capsule around it, sharpened along
one direction per triangle. Beside a slope that bound can be 0 where the cutter is 0.9 mm away.
The collision check then asked OpenCascade, 0.07 to 0.15 s each time. Op 41 measures the
distance of the two convex bodies, cylinder and triangle (Gilbert, Johnson, Keerthi). Whatever the
search does, the answer is a lower bound: it is the position of a plane that has the whole
other body behind it. That holds only while the point farthest in a direction is found exactly.
Straight opposite an end face, a tool's everyday position over a face, the direction runs along
the axis and what is left of it across the axis is rounding; it is therefore made square to the
axis twice (without that the answer was too great by up to 12 mm at R 200). Against a dull
search on 320 000 random pairs, 200 000 of them opposite the end face, it is never above and at
most 0.03 µm below (the unit tests take 7000 of them).

Measured on the collision check of a 3D roughing path (free-form face 160 × 110, end mill Ø 12,
27 665 stations, one process, 2026-12-26): before, 70 s for 2.5 % of the path (458 questions to
OpenCascade took 65 s of it); now the whole path in 23 s with 84 such questions. The wide search
alone, with op 14: 16 % of the path in 70 s.

## Points and normals of a surface (op 42)

Finishing "along the face" follows the parameter lines of a face and needs point and normal
every half millimetre. The addon asked OpenCascade twice per place, and OpenCascade sets a
B-spline surface up anew for each question. Op 42 evaluates the surface (`src/nurbs.rs`, the
same code as ops 29 to 32) at all places of a face at once. Only B-spline surfaces go this way;
planes, cylinders and the like are quick to ask and stay with OpenCascade.

The answer agrees with OpenCascade to 1e-13 mm, not to the last bit. Before a face is handed over
the addon compares nine places with OpenCascade, and where a normal points up by just as much as
the limit asks for (within 1e-9), OpenCascade decides. At a pole one tangent is only rounding
noise: the kernel gives no normal there, and OpenCascade is asked.

Measured (same face, one process, 2026-12-26): finishing along the face with a ball Ø 6 12.6 → 3.3 s,
choosing the pattern 14.4 → 5.0 s, rest finishing with a ball Ø 3 16.3 → 3.1 s; every path with the
same number of points and equal to 4e-12 mm.

## Around the bar: rest, lowest tip, chain (ops 36–38)

Three pieces of the 4-axis paths that Python spread over its helper processes. All three work
on the raster of the bar (rows along the axis, columns around it) or on the points of a spiral.

- **op 36** walks the roughing path in steps no longer than the raster and notes per ray the
  smallest radius the face left. The worker threads share one raster in bands of rows; each
  walks the whole path and writes only its own rows. So nothing is copied per thread, and the
  result has the same bits for any number of threads.
- **op 38** is a drop cutter on that raster: per cell the highest contact with the rest under
  the face. The nearest cells are looked at first; one whose material cannot reach above what
  is already found is skipped without looking up the height of the face.
- **op 37** follows the addon's own rule for leaving out points (double the stretch until it no
  longer fits, then halve), number by number in the same order.

Measured (2026-12-23) against the addon's Python code on 1 800 invented roughing paths
(cylinder spirals, straight passes, gaps, tips beyond the axis, a shifted tool axis; end mills,
balls, bull noses, cones, corner-rounding cutters): op 36 differs by at most 6.5e-13 mm (rays
almost at right angles to the tip, where the tangent is large), op 38 by at most 3.3e-14 mm on
800 of them, op 37 keeps the same points in all 800 chains. Wall clock on a busy machine, one
Python process against the kernel with 24 threads: op 36 91 s → 4.4 s (600 paths), op 38 350 s
→ 6.2 s, op 37 10 s → 0.6 s (400 each). On four real 4-axis parts the finished tool paths are
identical, block by block.

A request is refused when it asks for more than 2e7 cells, 1e8 steps or 1e13 looks at a cell –
the raster of op 36 is not part of the request, so a broken number could otherwise ask for any
amount of memory.

## Holder and shank against the part

Tool holder, collet and shank are bodies along the tool axis: capsules or flat-ended
cylinders. For each body the kernel finds the closest triangle through the tree of boxes
(`src/box_tree.rs`, the one behind the poses) and the exact segment–triangle distance; for a
flat-ended cylinder a sharper bound at the end edges keeps it from reporting contact the rounded capsule end would invent. The addon's
Python version built, for 16 tool positions at a time, a table of all body segments ×
all triangles in their box – 447 MB at once on a 68 000-triangle mesh – and gave up
("undecided", counted as clear) beyond 60 000 pairs. See `src/capsules.rs`.

The tree replaced a 3D grid on 2026-12-23. The holder check of the same mesh, 14 requests with
1.7 million bodies in all: 53 s → 0.9 s of processor time, the same decision for every body.
(A yes/no question passes a bound, `stop`: a body found to be deeper than that is settled, and
its distance is then only known to be below the bound. All other distances are the same.) The
addon now stores the mesh once (op 13) and sends the bodies in blocks of 50 000, which takes
the peak memory of the kernel from 177 to 21 MB.

## Cutting stock

Stock is a height field: how high material still stands above each cell of a regular
grid, seen from above. The tool tip moves along straight moves; each move is walked in
sub-steps, and at every sub-step the tool face is pressed into the field
(`height = min(height, z_tip + profile(distance))`). The minimum does not depend on the
order, so the grid is cut in bands of rows, one band per thread. The sub-steps and cells
are the same as in the addon's Python code, and both agree to 1e-9 mm against an exact
check. See `src/stock.rs`.

The same holds for the tilted tool (op 21, `src/tilted_stock.rs`) and the bar (op 24,
`src/bar_stock.rs`). The bar differs from Python in one point, on purpose: Python reads
the tool face from a table of 4096 pieces, the kernel computes it exactly. For a shank
and a ball there is no difference (below 1e-9 mm); for a bull nose the kernel is the
more exact one, by up to about 1e-5 mm (`tests/test_kern.py` checks both: against the
table to 1e-5, against the exact face to 1e-9).

**A request must not be able to hang the kernel.** The number of sub-steps comes from the
request (way / sub-step). Ops 2, 7, 8, 10, 21, 24 and 36 add them up before they start and
refuse the request with an error answer when the sum is not finite or exceeds
`stock::MAX_SUBSTEPS` (1e8) – a broken number (sub-step 1e-300, a way of 1e300) used to
keep all cores busy without end, or to ask for memory that does not exist. The
sub-steps are worked in blocks of `stock::BLOCK`, so memory does not grow with the
request; because the minimum does not depend on the order, blocks give the same field
bit for bit (unit tests in the three modules).

**Probed in groups (op 35).** The addon's test bench (`pruefstand.messen`) judges a tool
path block by block: how much did this block remove, and how deep was its cut (from the
highest stock that fell to the lowest new floor)? Arcs are asked chord by chord. In Python
that was one small cut per block with a copy of the window before and a comparison after –
316 000 calls for one run of `tests/test_pruefstand.py`. `HeightField::cut_probed` takes all
moves at once with a flag per move "a new group starts here", cuts them in order exactly as
`cut_measured` does (same sub-steps, same cells) and answers per group the sum of the
lowered heights and the two heights the depth is made of. The bookkeeping of the bench
(sliding window, thresholds, counters) stays in Python and reads these numbers.
What is equal: for a flat end mill the heights are the same bit for bit and so is the depth;
the sum is added row by row here and pairwise by numpy, so it agrees to its rounding
(about 1e-13 relative; the test asks for 1e-9). For shaped tools the known difference of
op 2 applies (Python reads the face from a table); the known tipping point with shaped
tools comes from there and was present before op 35. `starts` must have one entry per move (the first move begins a group whatever its
entry says); anything else is an error and the field stays untouched. Measured
(2026-12-19): `tests/test_pruefstand.py` 23 s → 12 s; every figure the test prints is
unchanged. Cross-check old against new kernel: 970 of 970 fields equal, 79 of 79
measurements with flat end mills within the limit.

## The load of a path

Operation 8 says how much every piece of a clearing path removes. Operation 25
(`src/load_window.rs`) turns that into the load: the removed cross-section per mm of path,
divided by `ae · depth`, averaged over the last 3 mm – the largest value, the longest run
above the limit, the places and the moves that break it. In Python this was a loop over
every piece with a list as the window.

It is the one operation that has to give Python's answer **bit for bit**. Whether a piece
leaves the window is a `>=` on a sum of piece lengths, and paths are made of pieces of
equal length (0.25, 0.5, 1 mm), so the sum hits the 3 mm exactly. One bit off, and the
window holds one piece more or less – the load then differs by percent, not by 1e-15. So
the kernel takes the lengths as the caller measured them (`math.dist`), does the same
operations in the same order and adds like Python's `sum()`: compensated (Neumaier) since
Python 3.12, plain before; the caller says which (flag bit 0). `tests/test_kern.py`
compares 400 random paths and the edge cases without any tolerance.

Windows never reach across a move that does not count (rapid, plunge, ramp); the path is
split there and the runs are evaluated in parallel. Pieces of length 0 never leave a
window, so the additions are counted and a request beyond `MAX_WINDOW_WORK` (2e9) gets
an error answer instead of a long wait.

Measured (2026-12-11, test part of the 3-axis mill, `tests/test_testteil.py`, 41 calls):
2.54 s → 0.29 s under the profiler in one process; the whole test 16.7 s → 16.2 s.

## Stock under the tool face

Before the clearing lets the tool enter a ring it asks, for every sample of the lead-in it
tries: how much uncut stock lies under the tool face here? That is a count – cells of the
mask "stock and not yet cut" under a round stencil – and Python did it one window at a
time. One such question is cheap (3 µs); but a ring around an island that has no free
entrance anywhere tries up to eight lead-ins at every millimetre, each with 14 to 40
samples: 108 000 questions for one 3D roughing.

Operation 26 (`src/stencil.rs`) counts for many places in one call: runs per stencil row,
running sums per mask row, one subtraction per run. The answer is a whole number, so the
decision made from it (`count / cells of the stencil <= limit`, done by the caller) is the
one Python makes, bit for bit.

The mask is **not** stored in the server. The addon changes it all the time and in many
places (every pass marks what it cut; the stock state and the rounds of 3D roughing rewrite
it); a stored copy would have to follow every one of them. The caller sends the window
around the places instead – that is always the state of now, and it is small.

On the Python side the search for an entrance (`_Lage._eingang_irgendwo`) therefore
collects the lead-ins of many places of the ring into one question (`_Lage.frei_viele`)
instead of asking them one by one; the checks that are not a count (inside the grid,
allowed cells, the exact limit of the layer) stay in Python, in the same order as before.

Measured (2026-12-11): 200 places 0.67 ms → 0.07 ms, 2000 places 6.6 ms → 0.18 ms; a
single lead-in (13 places) is as fast in Python and stays there.

**Setting instead of counting (op 34).** The counterpart: after a pass the clearing marks
what the tool face covered (`_Feld.merke`) – the same stencil at every sample of the pass,
but now the cells under it become set. `stencil::set` fills the runs of the stencil rows,
cut to the grid; a sample in the same cell as the one before is skipped. Only truth values,
no arithmetic: the mask is equal to the Python loop cell by cell. As for counting, the
caller sends the window around the places and gets it back; passes with fewer than 40
samples, or few samples spread wide, stay in Python. Measured (2026-12-19, all calls of
`tests/test_raeumen.py` in one process: 8619 calls, 1.1 million samples): 2.25 s → 0.74 s.
Cross-check old against new kernel: 122 of 122 clearing paths identical. No places, or a
mask without cells: the mask comes back as it went in.

## Distance to a boundary, second axis

The clearing needs, for every node of its grid, the distance to the nearest point of a
boundary (the exact limit of a layer, the edge of what is forbidden). Python does this one
axis after the other: first along every grid line the squared distance to the nearest
boundary point on that line, then for every node the smallest of "that value on line j
plus the squared distance to line j" over all lines. The second step was a block of
`nodes × lines × lines` sums in numpy – 1254 fields of about 200 × 200 nodes for one 3D
roughing.

Operation 27 (`src/envelope.rs`) does the second step. For a node it walks outwards from
its own line and stops in a direction as soon as the squared distance to the next line
alone is not below the best sum so far – no line further out can win then. It starts with
the line that won for the node before and passes over lines in blocks of eight. Every
candidate is the same sum of the same two doubles as in numpy, and the result is the
smallest of them: the answer is the same **bit for bit** (`tests/test_kern.py` compares
the bytes; where the short cut does not hold – positions that do not ascend, negative
values – every line is looked at). NaN is refused, the caller then computes in Python.

Measured 2026-12-12 on whole test files, every field computed twice: 1814 fields of
`ringgrenze._quer` and 782 of `_Feld.abstand_zu`, none different. `_quer` for one 3D roughing
(1254 fields, 52 million nodes): 5.3 s as one numpy block, 3.3 s line by line in numpy, 1.05 s
here. `abstand_zu` for one clearing test (297 fields): 1.53 s → 0.43 s. The start with the last
winner and the blocks came on 2026-12-23: 6288 recorded fields 60 → 29 s of processor time,
every answer the same bytes.

## Bar as voxels, contour lines, mesh heights: sharing out the work

Three operations whose answer did not change on 2026-12-23, only the way there. All recorded
answers of the old and the new kernel are the same bytes.

- **Op 7** (`src/voxelbar.rs`): how many voxels a move removes depends on the moves before it,
  but only within the same slice of the bar. So every thread runs all moves in order on its own
  slices, and the counts go into one shared list. Five requests of a real part: 1.08 s →
  0.15 s of wall clock with 24 threads, processor time 1.1 → 1.8 s, the same peak memory.
- **Op 17** (`src/contour.rs`): nearly every cell has four corners on the same side of the
  level. Each node is compared once, eight equal cells are passed over in one step, and the
  segments at an edge sit in one flat table instead of a hash map of lists. 3D roughing:
  processor time 5.8 → 3.4 s.
- **Op 3** (`src/raster.rs`): small requests were spread over all threads, and waking them cost
  more than the work. Now there is one band of rows per 100 000 cells to test. 3D roughing:
  processor time 7.3 → 0.4 s, wall clock 1.28 → 0.34 s.

## Simplifying a polyline

Outlines from a grid and finishing passes come as dense polylines; before they become tool
moves, the points that lie on the chord within a tolerance are left out (Douglas–Peucker).
In Python that is a loop of small numpy calls per span – 0.1 to 1 ms per polyline, and a
3D finishing job has ten thousand of them.

Operation 28 (`src/simplify.rs`) answers which points stay. The condition is harder than
"an equally good choice": the tool paths and their reference files are built from exactly
the points Python keeps, so the answer has to be the same points.

* **In space** (`dim = 3`, `schlichten3d_bahn._vereinfacht3d`) Python uses only `+ − × ÷`
  and `sqrt` on doubles. Those round the same way everywhere; the kernel repeats the steps
  in the same order and gets the same numbers bit for bit.
* **In the plane** (`dim = 2`, `raeumen_bahn._vereinfacht`, `schlichten3d_bahn._vereinfacht`)
  Python takes the chord length with `math.hypot`, whose last bit depends on the Python
  version and cannot be reproduced reliably (the C library's `hypot` – which Rust's
  `f64::hypot` calls – differs again, per platform). So the kernel does not try. It
  computes the length as `sqrt(dx² + dy²)`, which is provably within a few neighbouring
  doubles of any sound `hypot`, and takes a decision only where it is the same for all of
  them: the numerators of the distances are the same doubles as in Python, dividing them by
  one positive length keeps their order, and only a point within 1e-14 of the tolerance or
  of the largest distance can fall either way. Those cases are evaluated for every
  possible length (just one where the length is exact: along an axis, or 3-4-5 on a grid);
  if the lengths disagree, the reply says **undecided** and the addon computes that one
  polyline in Python. A chord without length (Python then uses numpy's `hypot`) is
  undecided too.

An answer is therefore Python's answer on every platform, without relying on any `hypot`.

Measured 2026-12-12, every call of five test files computed both ways inside the run:
32 384 polylines with 5.75 million points, all with the same points; of 30 697 questions the
kernel answered 30 645 and left 52 undecided. `math.hypot` against `sqrt(dx² + dy²)` on 5.8
million chords (Python 3.13 and 3.14): never more than one neighbouring double apart (the
kernel allows four). Time for the 23 486 polylines of four test files: 9.4 s in Python,
1.2 s through the kernel (0.03–0.05 ms per question up to 256 points). Below 32 points in
the plane (16 for a finishing row, 8 in space) Python is as fast and keeps the work.

## Foot points on the exact surfaces

Simultaneous finishing asks, for hundreds of thousands of points in space, for the closest
point of the part – its distance and the direction to it. A triangle mesh is not enough
(the distance is needed to better than 1e-6 mm), so the addon asked OpenCascade point by
point: `shape.distToShape(vertex)`, 124 s on the free-form example.

Operations 29 and 30 (`src/surface_foot.rs`, `src/nurbs.rs`) take the part twice: its
surfaces as NURBS (degrees, knots, poles, weights, the rectangle of parameters in use) and
a mesh of the whole part with the number of the surface under every triangle and the
tolerance τ the mesh keeps. Op 29 prepares and stores that; op 30 answers points.

* The mesh says where to look: a tree of boxes gives the closest triangle (distance `dm`)
  and every triangle within `dm + 3 τ` – the true closest point is near one of them.
* From each such triangle a Newton search (damped: Levenberg–Marquardt, exact first and
  second derivatives of the rational surface, kept inside the parameter rectangle) finds
  the foot on the surface. It has settled when a pure Newton step moves the point by less
  than 1e-11 mm.
* A surface counts only where its triangles cover it. A foot is "inside" when its
  parameters fall into a triangle of that surface and no boundary edge of the surface is
  within 4 τ.
* The answer is **sure** only if an inside foot exists, every search settled, no other
  foot is as close (1e-9 mm) and the distance agrees with the mesh within 2 τ. Everything
  else is **undecided**: the closest point is on an edge, on a surface that was not sent,
  two surfaces are equally far, the point sits at a centre of curvature. The caller then
  asks its CAD kernel for that one point. A wrong "sure" would be an error; an "undecided"
  only costs time.

A sure answer carries the distance, the foot, the surface and its (u, v), and the unit
normal `S_u × S_v` there (which side of the surface the point is on).

Along every edge of the part a band stays undecided, about `√(4 τ d)` wide for a point at
distance `d`: within it the mesh cannot tell the two faces apart. A finer mesh narrows it.

Checked in `cargo test` against values that do not use this search: planes, a cylinder and
a sphere as rational surfaces (distance and normal known in closed form, 2000 points each,
agreement below 1e-10 mm), and wavy bicubic surfaces, plain and rational, against a dense
grid of surface points drawn tighter around its best hollows (differences up to 2e-14 mm).
Coarse meshes, points far above the waves, a trimmed disc, a groove, an outer edge and a
smooth joint between two faces: fewer sure answers, none wrong.

Measured 2026-12-12 (12 cores / 24 threads, `million_triangles_timed` in
`src/surface_foot.rs`): a wavy bicubic surface with 1 002 528 triangles (τ = 0.0012 mm) is
prepared in 0.36 s (4.6 s on one thread); 100 000 points, 76 000 of them within reach, take
0.10 s (1.7 s on one thread), all within reach sure.

### With the edges of the part (op 31)

Without the edges every point whose closest point lies on an edge, or near the border of a
surface, stays undecided – on a real part that is most of them (a dome from FreeCAD: 5 739
of 15 627 points sure). Op 31 stores the same as op 29 plus the curves of the part's edges
as NURBS (degree, knots, poles, weights, the range of the parameter in use). Op 30 then

* ties every boundary edge of the mesh to the curve it lies on,
* searches the foot on every curve near the point as well (a point of an edge is a point
  of the part),
* judges a surface foot close to the border by the exact curve instead of the mesh: the
  closest border point C to the foot G is found on the curve, and G is inside when G − C
  points the way the mesh triangle at the border lies; at a corner of a surface the fan of
  triangles around the corner decides.

A fourth status appears: **3 = sure, on an edge**. Distance and foot are exact; surface is
−1 and u, v and the normal are NaN (an edge has no single normal – the direction to the
foot is the caller's to use). Callers that stored with op 29 never get status 3. The reply
of op 31 has five counts: the key, the triangles on sent surfaces, those without
parameters, the boundary edges of the mesh, and those of them on none of the curves
(points near these stay undecided).

Still undecided: points at the pole of a spherical surface (the search does not settle
there), two feet equally close, mesh borders without a curve.

Measured 2026-12-12 on a dome built in FreeCAD, every answer compared with OpenCascade's
`distToShape`: of 15 627 points 14 775 sure on a surface, 337 sure on an edge, 183
undecided, 332 too far. Distances agree within 1.2e-14 mm on surfaces and 4.6e-8 mm on
edges. The larger figure is OpenCascade's: at edges `distToShape` is only good to about
1e-7 mm and sometimes reports the edge point although a surface point is 6e-8 mm closer.

### Whole segments (op 32)

Checking how deep a finishing pass cut into the part asks for the distance between the
part and every *segment* of the ball centre's path – `shape.distToShape(edge)`, 34 000
segments, 16 s. Op 32 (`src/surface_foot/segment.rs`) answers that on a part stored with
op 29 or 31: per segment the smallest distance between any of its points and the part, the
place t along the segment and the point of the part.

* The foot search gets a third parameter: `|S(u, v) − (A + t (B − A))|²` is minimised over
  (u, v, t) from every triangle near the segment, and over (curve parameter, t) for every
  edge curve near it; t stays in 0 … 1. The points found are judged as op 30 judges feet.
* A path segment usually runs *parallel* to the surface – over a plane, along a cylinder –
  and then has no single closest pair. Newton's test for "settled" never passes there, so
  a second one stands in for the distance: the gradient, measured in mm, times the reach
  R = 2 |AB| + 4 τ stays below what 1e-10 mm of distance is worth, and the Hessian is
  positive semidefinite to the same measure. As far as second derivatives tell, nothing
  within R is then lower by more than 1e-10 mm. Behind it stand a search from every
  triangle that could be as close, and a plain foot search for each end of the segment,
  which must not come out closer than the answer.
* Seen from its hollow side a surface is farthest from the place of the segment that is
  closest to the middle of its curvature: the distance along the segment has a hump and
  a low point at *each end*. The mesh, whose flat triangles lean a little differently,
  may lead to the higher one. So every triangle that could hold the closest point of an
  end is also searched for that end as a point (t fixed), and from its foot on with t
  free; the same for the edge curves. As a guard that does not depend on these searches,
  both ends are finally asked as op 30 asks points: where that is sure and closer than
  the answer, the answer is undecided. (A real part showed it: 34 of 75 718 segments
  next to outer edges were "sure" up to 1.9e-6 mm too far – the edge was the closest
  point found, the surface point just inside the edge was lower.)
* **Sure** (status 0) needs: every search settled; a certain point of the part found; no
  uncertain point as close; no mesh border without a curve within reach; agreement with
  the mesh within 2 τ. Two points equally far are no obstacle here – only the distance is
  asked for. A certain point within 1e-9 mm means the segment touches or pierces the
  part: distance 0, sure whatever else was found.
* **Inside** (status 4). A CAD kernel answers 0 for an edge that lies in a solid, so the
  side is part of the answer: a segment more than 4 τ from the surfaces is on the side of
  its first point, and that point is in the part when rays from it cross the mesh an odd
  number of times (two rays in skew directions must agree; one that passes within a hair
  of a triangle's edge is thrown away). This needs a mesh that is a closed skin – every
  edge, by the position of its ends, in an even number of triangles; `base` checks that
  once. On any other mesh every segment that does not touch the part is undecided, and so
  is one closer than 4 τ that does not touch. Callers whose part is no solid set flags
  bit 0: then only the distance to the surfaces is asked.

Checked in `cargo test` against values that do not use this search: a plane, a cylinder
and a sphere (closed forms; among them segments parallel to the plane, along the cylinder,
chords around its axis and chords on a shell around the sphere – 1500 each, all but one
sure, agreement below 2e-14 mm); a wavy bicubic surface, plain and rational, with segments
of an offset path against 65 point answers of op 30 along each segment, drawn tighter by
the plain foot search (800 segments, all sure, 7e-15 mm); coarse meshes and far or long
segments against a dull search over (u, v, t) that uses only surface points (354 sure of
450, 3e-13 mm); over an outer edge, a corner and the rim of a trimmed disc (with curves
all sure and right, without them undecided); a block and a sphere as closed bodies (inside
→ status 4, outside → the distance, piercing → 0, the block without its top → undecided);
a coarsely meshed hollow cylinder next to an outer edge with segments built so that the
mesh leads to the higher end (1500, all sure, 2e-15 mm; without the searches per end 388
of them are wrong by up to 6e-5 mm); and segments around an edge, a corner and a rim
against op 30 itself: no sure answer above the least point answer at 65 places.

Measured 2026-12-12 (12 cores / 24 threads, `segments_timed`): a closed body under the wavy
surface, 1 449 600 triangles (τ = 0.0017 mm), 35 000 segments of 0.25 mm on a path 3 mm
above it: 0.26 s (4.5 s on one thread), 34 992 sure, 8 undecided (searches that crept along
an almost flat valley and ran out of steps). Of that the searches per end are 0.08 s
(1.3 s) and the guard by op 30 at both ends 0.06 s (1.1 s); counting the ray crossings is
below 2 %. Noting whether the mesh is closed adds 0.09 s to preparing a million triangles.

## Adaptive clearing (op 33)

`src/adaptive.rs` is a port of FreeCAD's adaptive clearing, `Adaptive2d` in
`src/Mod/CAM/libarea/Adaptive.cpp` (FreeCAD main of 2026-12-18, with the fix "bad nesting
check ruins area computation" of 2026-12-10). The algorithm in words is at the top of the
module. The port follows the original statement by statement – the same constants, the same
order of operations, rounding where the original rounds and cutting off where it casts – so
that it gives the same tool path. It differs where the original cannot be relied on:

* **The same job gives the same path.** The original stops the search for a tool-down link
  after half a second of CPU time (`clock()`), so a slower or busier machine lifts the tool
  where a faster one finds a way. Here the search stops after a counted amount of work
  (`LINK_WORK_LIMIT`: a test that the edge grid settles counts little, one that goes the
  original's way counts by the size of the cleared area; chosen to end after about the
  original's half second of this port's own time – measured 56 to 130 ns per counted unit,
  the largest search of the recorded jobs uses under 4 % of the limit).
  There is no clock, no random number and nothing shared between regions: the reply is the
  same, bit for bit, on every run and with any number of threads (tests in
  `src/adaptive/tests.rs` and `tests/ffi.rs`; the comparison program runs every job three
  times).
* **Regions run side by side.** Separate regions (pockets that do not touch) share only
  read-only data and are collected in a fixed order. Twelve pockets with islands: 12.8 s on
  one thread, 6.6 s on two, 3.3 s on four, 1.2 s on all 24 – the same bytes each time.
* **Bounded.** No progress callback and no cancel; instead a region may take at most
  2 million tool steps (sixty times the largest recorded region; minutes of work at the
  measured 6 000 to 14 000 steps per second), then the job ends with an error. Input is
  checked first: numbers that are not finite or out of range (a tool radius above 2e9 grid
  units among them) and more than 500 000 points are refused – the polygon operations hold
  several copies of the input, and the bound keeps that small on a machine with little
  memory.
* **Only clearing inside.** The original's other three modes (clearing outside, profiling
  inside and outside) are refused with an error; the addon does not use them.

Two questions of the original are answered a shorter way, with the same answer:

* After every step of a way out of a cut the original offsets the whole cleared area inwards
  and asks whether the tool centre is inside. Here the distance of the centre from the
  nearest edge decides, and the offset is computed only where that distance is within
  4 grid units of the offset (the offset polygon follows the true offset to within two).
* The link search tests hundreds of positions against the same cleared area, each with a
  polygon difference. A grid over the edges (`src/adaptive/index.rs`) settles the positions
  where the tool is clearly inside or clearly not; what is close goes the original's way
  (on the recorded jobs between 1 test in 100 and, on a narrow open slot, 1 in 3).

Built with the feature `adaptive-verify`, every such answer is computed both ways and the
program stops where they differ. (That is how a first attempt was caught: cutting the
cleared area to a window around the tool before offsetting it looks equivalent and is not –
where the window shortens a long edge, the offset of that edge moves by a fraction of a
unit, and one step in a few thousand decided differently.)

### Polygon library

The original computes with Clipper2 (C++, with a user value `z` per point that it uses to
mark the walls that need a finishing pass). The kernel must stay free of C and C++ – it is
built for Linux as a static program and for Windows by CI, without a C compiler or CMake.
Three crates were looked at:

| Crate | What it is | Verdict |
|---|---|---|
| `clipper2-rs` 0.3.2 | pure Rust, `#![forbid(unsafe_code)]`, no dependencies, no build script; a port of Clipper2 **2.0.1** – the version FreeCAD ships – with the `z` value and its callback (feature `usingz`), about 5 800 lines, Boost licence | taken |
| `clipper2-rust` 2.0.4 | pure Rust; a port of Clipper2 3.0.0, about 26 000 lines | not taken: another version of the algorithm than the original runs on, so rounding and vertex order can differ |
| `clipper2` 0.6.1 | wraps the C++ library (`clipper2c-sys`) | not taken: needs a C++ compiler to build |

The same version matters more than it seems: the adaptive algorithm makes thousands of
yes/no decisions on areas and distances a fraction of a grid unit apart, and one decision
that falls the other way changes the rest of the path.

### Compared with the original

`examples/adaptive_corpus.rs` runs jobs that were recorded from FreeCAD's own kernel (weekly
build 2026-12-16: the polygons, the settings, the result and the time of `Execute`) and
compares. Besides lengths and counts it sweeps both tool paths over a raster of 0.05 mm of
its own: where the tool cuts into what it must keep, what stays uncleared, and the largest
area cut per millimetre of travel. 19 jobs from the addon's tests (2026-12-19, 12 cores /
24 threads, one job at a time):

| Job | regions | pieces | C++ s | Rust s | cut mm | links tool-down / lifted mm | uncleared mm² | engagement mm²/mm (planned) |
|---|---|---|---|---|---|---|---|---|
| `nut_offen_f63d` | 1 | 969 | 5.06 | 2.13 | 1146 | 276 / 15 | 1.3 | 1.432 (1.350) |
| `raeumen_201d` | 1 | 11 | 0.20 | 0.16 | 2045 | 0 / 0 | 0.0 | 1.440 (1.350) |
| `raeumen_3604` | 1 | 94 | 0.21 | 0.12 | 453 | 138 / 0 | 2.3 | 1.903 (1.800) |
| `raeumen_3699` | 1 | 102 | 0.45 | 0.26 | 543 | 153 / 0 | 1.1 | 1.891 (1.800) |
| `raeumen_7e20` | 1 | 39 | 0.24 | 0.16 | 1130 | 34 / 0 | 0.0 | 1.447 (1.350) |
| `raeumen_8247` | 1 | 134 | 0.58 | 0.33 | 668 | 202 / 0 | 1.1 | 1.419 (1.350) |
| `raeumen_8923` | 19 | 0 | 0.01 | 0.01 | 0 | 0 / 0 | 2274.3 | 0.000 (1.350) |
| `raeumen_8d65` | 19 | 0 | 0.01 | 0.01 | 0 | 0 / 0 | 2274.3 | 0.000 (1.350) |
| `raeumen_94d6` | 1 | 15 | 0.20 | 0.16 | 2047 | 1 / 0 | 0.0 | 1.447 (1.350) |
| `raeumen_abb6` | 1 | 118 | 0.26 | 0.16 | 551 | 182 / 0 | 2.1 | 1.457 (1.350) |
| `raeumen_be93` | 1 | 134 | 0.55 | 0.33 | 667 | 203 / 0 | 1.1 | 1.425 (1.350) |
| `raeumen_ded2` | 2 | 355 | 2.37 | 1.09 | 1815 | 528 / 20 | 2.6 | 1.520 (1.350) |
| `testteil_12ca` | 1 | 123 | 1.71 | 0.45 | 2244 | 1753 / 0 | 0.7 | 1.436 (1.350) |
| `testteil_1488` | 1 | 29 | 0.06 | 0.03 | 179 | 20 / 0 | 0.0 | 8.357 (5.400) |
| `testteil_6ee0` | 1 | 126 | 0.44 | 0.25 | 96 | 28 / 0 | 1.4 | 0.567 (0.540) |
| `testteil_aeb5` | 1 | 155 | 1.22 | 0.63 | 5452 | 852 / 0 | 0.3 | 1.451 (1.350) |
| `testteil_d97b` | 1 | 3 | 0.14 | 0.11 | 1941 | 0 / 0 | 0.0 | 5.622 (5.400) |
| `testteil_f62c` | 1 | 0 | 0.00 | 0.01 | 0 | 0 / 0 | 95.5 | 0.000 (0.540) |
| `testteil_fd85` | 1 | 139 | 2.21 | 0.79 | 7414 | 2032 / 0 | 0.1 | 1.451 (1.350) |
| all 19 | | | 15.92 | 7.19 | | | | |

One number per row means: the same for the original and the port. That holds for every row
– the port produces the original's path: the same pieces with the same number of points,
and no coordinate further than 3.6e-15 mm from the recorded one (the last bit; the bridge
`kern.adaptiv`, which reads the recorded numbers exactly, finds them equal). Nowhere does
either tool path cut into the boundary (0.00 mm² on every job, with a disc 0.1 mm smaller
than the tool). The three jobs without pieces have nothing the tool fits into, for the
original as for the port. The largest engagement is above the planned one in the same
places as the original's (first cut of a pass, way in).

The times of the original were taken inside FreeCAD, those of the port in the comparison
program – the same machine, but not the same minute. Before the two shortcuts above, the
port took between 0.7 and 1.0 times the original's time (13.0 s against 15.9 s over all
jobs); where the remaining time goes is printed by a build with the feature
`adaptive-timing` (about a third each: the area of a step, the engagement search with its
offsets, ways in and out).

Not measured: Windows (CI builds and tests it; nothing here ran there), and whether Linux
and Windows give the same path as each other – they need not, the path depends on the last
bit of `acos` and `powf`, which the two systems' maths libraries may round differently.
Each system gives the same path every time.

### Where the tool path is not the original's, corner for corner

64 further shapes (narrow slots, combs, stars, several islands, tiny and huge parts, degenerate
input; 2026-12-19) were run through both kernels inside FreeCAD: no boundary violation, no
tool-down link through standing material, the same uncleared area and no crash in any of them.
61 give the original's path corner for corner, 3 a different, equally valid one. Both causes are
known and deliberately left alone:

- **Ties in the polygon library.** `clipper2-rs` sorts the intersection nodes of a scanline with
  a stable sort, Clipper2 with `std::sort`, which is not stable from 17 elements on in
  libstdc++. Two nodes at the same point then leave in the other order, a union has one vertex
  more or less, and the entry point of a link moves by one unit (0.002 mm); later pieces differ
  from there. A copy of the library that replays libstdc++'s `std::sort` gives 64 of 64. It is
  not used: it would mean carrying a patched library, and it would match FreeCAD on Linux only –
  MSVC and libc++ break the same ties differently, so the original is not the same path on
  every system either.
- **The last bit of the maths library.** `cos` in `calc_cut_area` differs in its last bit
  between glibc and musl; after rounding to whole units that can choose another entry
  direction. So "the same input gives the same path" holds per program file, not between a
  Linux and a Windows build.

## Extending the kernel

The kernel is built to grow. A new operation is one module in the library, one number
in the table `OPERATIONS`, one parser, one `match` arm, one C function and one small
Python function – the exact steps are at the top of `src/wire.rs`. Rules that keep it
easy to extend:

* computations live in the library and do no input or output
* the wire format only grows: numbers and layouts of existing operations never change,
  so old callers work with new kernels, and a caller that asks an old kernel for a new
  operation gets a clean error and falls back
* work is split so that every thread writes only to its own part (lines, bands of a
  grid) – no locks around data

What could be built on this next (the addon's own plan and order, in German:
`docs/rechenkern_plan.md`):

* the comparison "stock left above the finished part" (mesh heights are there, op 3)
* air cuts and rapid moves through material, per tool-path block
* holder and shank against the stock left over (the part is there, op 5)
* the remaining envelopes around a rotary axis on a grid of angles (free poses are there, op 4)
* stock as a bar (grid along the axis × angle) and for fixed tilted tool directions
* waterline: contour lines of the envelope – the plane section (op 6) is the first half;
  with the drop cutter this is the pair that FreeCAD's own "3D Surface" and "Waterline"
  operations need
* re-reading NC programs into tool paths and comparing them with the job
* other operations on the stored mesh (drop cutter, capsules) – the store is there (op 11)

## Wire format

One request on standard input, one reply on standard output, little-endian binary.
The exact layout is documented at the top of `src/wire.rs`; the Python side is
`camaddon/kern.py`.

## Building

```
cargo build --release      # target/release/cam-kernel, libcam_kernel.so, libcam_kernel.a
cargo test --release

# the program as shipped for Linux: static, runs on any distribution
rustup target add x86_64-unknown-linux-musl
cargo build --release --target x86_64-unknown-linux-musl
```

To try it from the addon without installing: set `CAMADDON_KERN` to the path of the
built program. `CAMADDON_KERN=aus` switches the kernel off.

Shipped builds live in `camaddon/bin/<system>-<machine>/`. Users never build anything:
the finished program comes with the addon. The Linux build is in the repository; the
Windows build is produced by the CI job `.github/workflows/kernel.yml` from this source,
so that everyone can see what the shipped programs are made from.

## A tie is a hit

A station exactly one tool radius beside a wall touches the wall. The kernel counts
that as contact (the tool rests on the wall's top edge) for every tool shape. It is the
safe reading, and the addon's tool paths rely on it.
