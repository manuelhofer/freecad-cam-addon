/* cam_kernel – C interface of the compute library of the FreeCAD CAM addon.
 *
 * Link against libcam_kernel (shared or static, built with `cargo build --release`).
 * All buffers belong to the caller. Every function returns a status code. */
#ifndef CAM_KERNEL_H
#define CAM_KERNEL_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define CAM_KERNEL_OK 0
#define CAM_KERNEL_BAD_ARGUMENT 1
#define CAM_KERNEL_INTERNAL 2

/* Version, e.g. "0.1.0". The string lives as long as the library. */
const char *cam_kernel_version(void);

/* Drop cutter: how deep may the tip of a tool go at each station of a set of parallel
 * lines so that the tool face just touches a triangle mesh from above?
 *
 * points      3 * n_points doubles (x, y, z), mm
 * triangles   3 * n_triangles indices into points
 * rows        n_rows positions of the lines across
 * u0, step    first station along a line and the distance between stations
 * count       stations per line
 * along_x     1: lines run along x (rows are y); 0: along y (rows are x)
 * segments    8 * n_segments doubles, the tool profile from the tip outwards:
 *             kind (0 flat, 1 line, 2 arc), rho_from, rho_to, z_from, z_to,
 *             centre_rho, centre_z, radius; the profile must be convex
 * threads     worker threads, 0 = all cores
 * out         count * n_rows doubles; out[k * n_rows + j] is station k on line j,
 *             -infinity where the tool touches nothing */
int32_t cam_kernel_drop_cutter(const double *points, size_t n_points,
                               const uint32_t *triangles, size_t n_triangles,
                               const double *rows, size_t n_rows,
                               double u0, double step, size_t count, int32_t along_x,
                               const double *segments, size_t n_segments,
                               uint32_t threads, double *out);

/* Cut stock: a height field seen from above (how high material still stands over each
 * cell of a regular grid), cut along straight moves of the tool tip.
 *
 * x, y        n_x and n_y cell centres, step apart
 * heights     n_x * n_y doubles, heights[i * n_y + j]; changed in place;
 *             -infinity = no stock in that cell
 * moves       6 * n_moves doubles (from x, y, z, to x, y, z)
 * substep     largest distance between two pressed tool positions
 * segments    tool profile as above; kind 3 (hollow: upper half of a circle) is
 *             allowed here */
int32_t cam_kernel_stock_cut(const double *x, size_t n_x, const double *y, size_t n_y,
                             double step, double *heights,
                             const double *moves, size_t n_moves, double substep,
                             const double *segments, size_t n_segments);

/* Mesh heights: the top of a triangle mesh above every cell centre of a grid.
 *
 * points, triangles   the mesh as above
 * x, y                n_x and n_y cell centres, ascending (need not be evenly spaced)
 * inside_only         non-zero: a centre exactly on an edge counts for no triangle
 * threads             worker threads, 0 = all cores
 * out                 n_x * n_y doubles, out[i * n_y + j]; -infinity where no triangle
 *                     lies above the centre */
int32_t cam_kernel_mesh_heights(const double *points, size_t n_points,
                                const uint32_t *triangles, size_t n_triangles,
                                const double *x, size_t n_x, const double *y, size_t n_y,
                                int32_t inside_only, uint32_t threads, double *out);

/* Drop cutter for free tool poses around a rotary axis (4-axis work).
 *
 * points      3 * n_points doubles (a, u, v): along the rotary axis and across it
 * triangles   3 * n_triangles indices into points
 * poses       3 * n_poses doubles (phi, q, a): the tool comes from direction phi
 *             (radians, from u towards v), its axis shifted sideways by q, at a along
 * segments    the convex tool profile as above
 * threads     worker threads, 0 = all cores
 * out         n_poses doubles: height of the tip along the tool axis; -infinity where
 *             the tool touches nothing */
int32_t cam_kernel_drop_cutter_poses(const double *points, size_t n_points,
                                     const uint32_t *triangles, size_t n_triangles,
                                     const double *poses, size_t n_poses,
                                     const double *segments, size_t n_segments,
                                     uint32_t threads, double *out);

/* Capsule distances: how far capsules and flat-ended cylinders (tool holder, shank) are
 * from a triangle mesh.
 *
 * points, triangles   the mesh
 * segments            8 * n_segments doubles: from x, y, z, to x, y, z, radius, flat (0/1)
 * reach               triangles farther than this are not looked at
 * stop                a segment may stop searching once below this (-infinity: exact)
 * threads             worker threads, 0 = all cores
 * out                 n_segments doubles: distance of each body from the mesh; negative
 *                     where the mesh reaches into it; at most reach - radius */
int32_t cam_kernel_capsule_distance(const double *points, size_t n_points,
                                    const uint32_t *triangles, size_t n_triangles,
                                    const double *segments, size_t n_segments,
                                    double reach, double stop, uint32_t threads,
                                    double *out);

/* Mesh section: the segments where planes cut a mesh, in each plane's 2D coordinates.
 *
 * points, triangles   the mesh
 * planes              12 * n_planes doubles: origin 3, normal 3, u axis 3, v axis 3
 * threads             worker threads, 0 = all cores
 * out, capacity       room for `capacity` segments of 5 doubles:
 *                     plane index, u0, v0, u1, v1
 * count               set to the number of segments; if larger than capacity, only the
 *                     first `capacity` were written – call again with a larger buffer */
int32_t cam_kernel_mesh_section(const double *points, size_t n_points,
                                const uint32_t *triangles, size_t n_triangles,
                                const double *planes, size_t n_planes, uint32_t threads,
                                double *out, size_t capacity, size_t *count);

/* Voxel bar: a bar as voxels, cut in order along tool moves around the rotary axis.
 *
 * radius, a_from, h   bar radius, start along the axis, voxel size
 * na, ny              slices along the bar, cells across (ny x ny)
 * material            na * ny * ny bytes, 1 = stock, index (i * ny + j) * ny + k;
 *                     changed in place to the bar afterwards
 * moves               4 * n_moves doubles: a, x (tip from the axis), q (sideways), psi (deg)
 * tool_radius, ball   the tool; ball non-zero: ball with shank, otherwise flat end mill
 * removed             n_moves values: voxels removed per move (the first is 0) */
int32_t cam_kernel_voxel_bar(double radius, double a_from, double h, size_t na, size_t ny,
                             uint8_t *material, const double *moves, size_t n_moves,
                             double tool_radius, int32_t ball, int64_t *removed);

/* Coverage of surface cells by the capsules of a ball path: which cells a finishing path
 * leaves uncut within tolerance (one capsule must hold all three lifted corners; otherwise
 * the cell is split into four, down to max_depth).
 *
 * cells               9 * n_cells doubles: three corners per cell (unlifted)
 * segments            6 * n_segments doubles: from x, y, z, to x, y, z (ball centres)
 * cell, reach         size of the candidate grid in XY, how far a capsule reaches for it
 * covered, lift       radius a corner must lie within; corners are lifted by lift in z
 * max_depth           how often a cell may be split into four (at most 12)
 * threads             worker threads, 0 = all cores
 * out                 n_cells bytes: 1 where the cell is not covered, else 0 */
int32_t cam_kernel_capsule_coverage(const double *cells, size_t n_cells,
                                    const double *segments, size_t n_segments,
                                    double cell, double reach, double covered, double lift,
                                    uint32_t max_depth, uint32_t threads, uint8_t *out);

/* Exact sweep of a vertical ball or flat end mill along straight moves through a height
 * field: the lowest point of each whole move in closed form, never below z_from.
 *
 * x, y                grid lines, ascending
 * heights             n_x * n_y doubles, heights[ix * n_y + iy]; lowered in place
 * z_from, step        stock bottom; grid spacing (a cell's volume is height * step^2)
 * points              3 * n_points doubles: tool tip; move i goes from point i to i + 1
 * radius, ball        the tool; ball non-zero: ball end mill, otherwise flat end
 * threads             worker threads, 0 = all cores
 * volumes             n_points - 1 doubles: the volume each move took */
int32_t cam_kernel_sweep_cut(const double *x, size_t n_x, const double *y, size_t n_y,
                             double *heights, double z_from, double step,
                             const double *points, size_t n_points, double radius,
                             int32_t ball, uint32_t threads, double *volumes);

/* Harmonic field on a regular grid: solves Δu = 0 on `unknown` cells with fixed values
 * on all other cells (red-black SOR).
 *
 * nx, ny              grid dimensions
 * values              nx * ny doubles, values[i * ny + j]; updated in place
 * unknown             nx * ny bytes, non-zero = solve here
 * tol                 convergence tolerance (<= 0 uses 1e-6)
 * max_iter            iteration limit (0 uses 8 * max(nx, ny))
 * threads             worker threads, 0 = all cores */
int32_t cam_kernel_harmonic(size_t nx, size_t ny, double *values, const uint8_t *unknown,
                            double tol, size_t max_iter, uint32_t threads);

/* 3D surface distance field on a regular grid (16-direction chamfer sweep): shortest
 * distance along z(x, y) from outside `mask` to every cell inside `mask`.
 *
 * nx, ny              grid dimensions
 * sx, sy              grid spacings along x and y (> 0)
 * z                   nx * ny doubles, surface heights (non-finite = flat step)
 * mask                nx * ny bytes, non-zero = measure here, 0 = seed (distance 0)
 * rounds              maximum sweep rounds (0 uses 12)
 * out                 nx * ny doubles receiving the distances */
int32_t cam_kernel_surface_distance(size_t nx, size_t ny, double sx, double sy,
                                    const double *z, const uint8_t *mask, size_t rounds,
                                    double *out);

/* 2D octagonal geodesic distance field on a regular grid with obstacles.
 *
 * nx, ny              grid dimensions
 * step                grid spacing (> 0)
 * start               nx * ny doubles, initial distances (+infinity = not a seed)
 * free                nx * ny bytes, non-zero = passable, 0 = obstacle
 * rounds              maximum sweep rounds (0 uses 16)
 * out                 nx * ny doubles receiving the distances */
int32_t cam_kernel_geodesic_2d(size_t nx, size_t ny, double step, const double *start,
                               const uint8_t *free, size_t rounds, double *out);

/* Tilted-tool stock cut on a regular height field (5-axis / 3+2 simulation).
 *
 * nx, ny              grid dimensions
 * x, y                cell centres, ascending (nx and ny doubles)
 * heights             nx * ny doubles, updated in place
 * z_min               floor of the stock
 * substep             max tip / flute-end travel per sub-step (> 0)
 * radius, length      tool radius (> 0) and flute length (>= 0)
 * ball                non-zero for ball-end cutter, 0 for flat cylinder
 * n_moves             number of moves
 * p0, p1              n_moves * 3 doubles: start and end tip positions
 * a0, a1              n_moves * 3 doubles: start and end unit tool axes (z > 0)
 * threads             worker threads, 0 = all cores */
int32_t cam_kernel_tilted_stock_cut(size_t nx, size_t ny, const double *x, const double *y,
                                    double *heights, double z_min, double substep, double radius,
                                    double length, int32_t ball, size_t n_moves, const double *p0,
                                    const double *p1, const double *a0, const double *a1,
                                    uint32_t threads);

/* Line and XY circular-arc fitting of a 3D polyline.
 *
 * n_points            number of polyline vertices
 * points              n_points * 3 doubles (x, y, z)
 * tol                 positive maximum deviation from original segments
 * out                 caller buffer of at least n_points * 4 doubles:
 *                     [end_index, kind, mx, my] per piece (kind: 0 line, -1 CW, 1 CCW)
 * out_count           receives the number of fitted pieces written to `out` */
int32_t cam_kernel_arc_fit(size_t n_points, const double *points, double tol, double *out,
                           size_t *out_count);

/* Closed, watertight triangle mesh from a 2D heightfield (fertigteil.netz_aus_hoehen).
 *
 * nx, ny              grid dimensions
 * x, y                cell centers (nx, ny doubles)
 * heights             nx * ny row-major cell heights (-inf or <= bottom + eps: empty)
 * bottom, eps         bottom Z plane and non-negative comparison tolerance
 * points_out          caller buffer for points_cap * 3 doubles; out_n_points receives count
 * tris_out            caller buffer for tris_cap * 3 int64s; out_n_tris receives count
 * threads             worker count, 0 for all cores */
int32_t cam_kernel_height_mesh(size_t nx, size_t ny, const double *x, const double *y,
                               const double *heights, double bottom, double eps,
                               double *points_out, size_t points_cap, size_t *out_n_points,
                               int64_t *tris_out, size_t tris_cap, size_t *out_n_tris,
                               uint32_t threads);

/* Bar stock cut along 4-axis moves, in place (restmaterial.Stange.fahre_stuecke).
 *
 * na, nphi            grid: stations along the bar axis × angles (phi_k = 2 pi k / nphi)
 * a                   na ascending stations along the axis
 * bar_radius          radius of the uncut bar
 * radii_inout         na * nphi doubles, radii[i * nphi + k]; changed in place
 * moves               8 * n_moves doubles, as in wire.rs, op 24
 * substep             largest way between two pressed tool positions (> 0)
 * pieces              tool face, 8 * n_pieces doubles (as in wire.rs, op 24)
 * convex              non-zero: the face is convex (restmaterial `Form.konvex`)
 * threads             worker count, 0 for all cores
 *
 * Like cam_kernel_stock_cut and cam_kernel_tilted_stock_cut it answers
 * CAM_KERNEL_BAD_ARGUMENT when the moves ask for more than 1e8 sub-steps. */
int32_t cam_kernel_bar_stock_cut(size_t na, size_t nphi, const double *a, double bar_radius,
                                 double *radii_inout, size_t n_moves, const double *moves,
                                 double substep, size_t n_pieces, const double *pieces,
                                 int32_t convex, uint32_t threads);

/* Cutting load of a path, averaged over a sliding window (raeumen_bahn._last_auswerten).
 *
 * n_pieces            pieces of the path, in order
 * lengths             n_pieces doubles: length of each piece in the plane (mm)
 * volumes             n_pieces doubles: volume each piece removed (NaN: skip the piece)
 * blocks              5 * n_blocks doubles per move: first piece, end piece, depth of the
 *                     layer (NaN: the move does not count), ae, feed share
 * limits              6 doubles: window, window_min, tiny, sustained, peak, long
 *                     (as in wire.rs, op 25)
 * compensated         non-zero: sums like Python 3.12+ (compensated), else plain
 * out_largest_longest 2 doubles: largest load, longest run above `sustained` (mm)
 * marked_out          n_pieces doubles: 1 where the load breaks the limits
 * block_load_out      n_blocks doubles: largest raw load in such a window, NaN: none
 * threads             worker count, 0 for all cores
 *
 * CAM_KERNEL_BAD_ARGUMENT for blocks that do not ascend, ae * depth == 0 in a counting
 * block, or windows that need more than 2e9 additions. */
int32_t cam_kernel_load_window(size_t n_pieces, const double *lengths, const double *volumes,
                               size_t n_blocks, const double *blocks, const double *limits,
                               int32_t compensated, double *out_largest_longest,
                               double *marked_out, double *block_load_out, uint32_t threads);

/* Set cells of a mask under a stencil, at many places (raeumen_bahn._Feld.ungeschnitten:
 * how much uncut stock lies under the tool face?).
 *
 * nx, ny      size of the grid
 * mask        nx * ny bytes, cell (i, j) at i * ny + j; not 0: set
 * side        edge length of the stencil in cells (odd)
 * stencil     side * side bytes, row first; not 0: set
 * n_places    places to count at
 * cells       2 * n_places whole numbers: (i, j) of the cell under the middle of the
 *             stencil; may lie outside the grid (what hangs over counts nothing)
 * counts_out  n_places doubles: set mask cells under set stencil cells
 * threads     worker count, 0 for all cores
 *
 * CAM_KERNEL_BAD_ARGUMENT for an even side or more than 4e9 row visits
 * (n_places * side). */
int32_t cam_kernel_stencil_count(size_t nx, size_t ny, const uint8_t *mask, size_t side,
                                 const uint8_t *stencil, size_t n_places,
                                 const int64_t *cells, double *counts_out, uint32_t threads);

/* Set the cells of a mask under a stencil, at many places (raeumen_bahn._Feld.merke: the
 * tool has passed here, what lay under its face is cut). The mask is changed in place.
 *
 * nx, ny      size of the grid
 * mask        nx * ny bytes, cell (i, j) at i * ny + j; not 0: set. Afterwards every cell
 *             under a set stencil cell at one of the places is 1, the others are untouched
 * side        edge length of the stencil in cells (odd)
 * stencil     side * side bytes, row first; not 0: set
 * n_places    places to stamp
 * cells       2 * n_places whole numbers: (i, j) of the cell under the middle of the
 *             stencil; may lie outside the grid (what hangs over sets nothing)
 * newly_out   one number: the cells that were 0 and are set now; may be NULL
 *
 * CAM_KERNEL_BAD_ARGUMENT for an even side or more than 4e10 cell writes
 * (n_places * side * side). */
int32_t cam_kernel_stencil_set(size_t nx, size_t ny, uint8_t *mask, size_t side,
                               const uint8_t *stencil, size_t n_places, const int64_t *cells,
                               uint64_t *newly_out);

/* Per node of a grid the smallest of "value on a line plus squared distance to the line"
 * (ringgrenze._quer: the second half of a distance field done one axis after the other).
 *
 * n, m     nodes along a line, lines
 * g        n * m doubles, node i of line j at i * m + j; +inf: nothing on that line there
 * y        m doubles: the position of every line across
 * out      n * m doubles: per node (i, j') the smallest of g[i][j] + (y[j'] - y[j])^2 over
 *          the lines j - bit for bit the plain search over all lines
 * threads  worker count, 0 for all cores
 *
 * CAM_KERNEL_BAD_ARGUMENT for NaN in g, a position that is not finite, or more than 8e9
 * sums in the worst case (n * m * m). */
int32_t cam_kernel_line_envelope(size_t n, size_t m, const double *g, const double *y,
                                 double *out, uint32_t threads);

/* Which points of a polyline stay when it is simplified (Douglas-Peucker;
 * raeumen_bahn._vereinfacht, schlichten3d_bahn._vereinfacht3d).
 *
 * n, dim        points; coordinates per point: 2 (plane) or 3 (space)
 * closed        not 0: closed polyline, done as two halves
 * tolerance     a point left out is at most this far from the chord
 * short_length  a chord shorter than this counts as a point
 * points        n * dim doubles, point after point
 * keep_out      n bytes: 1 = the point stays
 * decided_out   1: keep_out is the answer - the points the addon's Python code keeps.
 *               0 (dim 2 only): a decision hung on the last bit of a chord length, which
 *               Python takes with math.hypot; keep_out is all 0, compute it yourself.
 *
 * CAM_KERNEL_BAD_ARGUMENT for another dim, a coordinate that is not finite, a tolerance
 * below 1e-100 or more than 4e9 point visits. */
int32_t cam_kernel_polyline_simplify(size_t n, size_t dim, int32_t closed, double tolerance,
                                     double short_length, const double *points,
                                     uint8_t *keep_out, int32_t *decided_out);

/* Foot points on the exact surfaces of a part: per point in space the closest point of the
 * part, its distance and the surface normal there, to rounding - or "undecided" where the
 * kernel cannot vouch for it (near edges, on surfaces that were not sent, at ties, at a
 * centre of curvature); the caller then asks its CAD kernel for that one point. Replaces
 * hundreds of thousands of OpenCascade distToShape calls. Prepares the part and answers
 * in one call; the program's server mode (ops 29 and 30) keeps the prepared part.
 *
 * shapes       4 * n_surfaces counts - per surface: degree along u, degree along v, poles
 *              along u (n_u), poles along v (n_v). Non-periodic B-spline surfaces only.
 * numbers      n_numbers doubles - per surface, one after the other: the parameter
 *              rectangle in use (u from, u to, v from, v to); the knots along u
 *              (n_u + degree_u + 1, written out with multiplicities); the knots along v;
 *              the poles (x, y, z; pole (i, j), i along u, at i * n_v + j); the weights
 *              (same order)
 * points       3 * n_points doubles, triangles 3 * n_triangles point indices: the mesh of
 *              the whole part
 * faces        n_triangles numbers: the index of each triangle's surface; any number that
 *              is no index (e.g. 0xFFFFFFFF) for a surface that was not sent. A surface
 *              counts only where its triangles cover it.
 * tolerance    the mesh strays at most this far from the true surfaces (> 0)
 * queries      3 * n_queries doubles
 * reach        points whose mesh distance is above reach + tolerance are "too far" and
 *              cost almost nothing (>= 0, may be infinite)
 * out          11 * n_queries doubles, per point: status, distance, foot x, y, z, surface
 *              index, u, v, normal x, y, z.
 *              status 0 (sure): the foot is the closest point of the part; the normal is
 *              the unit vector along S_u x S_v at the foot.
 *              status 1 (undecided): distance and foot of the closest mesh point (within
 *              the tolerance of the truth); surface -1; u, v, normal NaN.
 *              status 2 (too far): distance +inf, surface -1, the rest NaN.
 * threads      worker count, 0 for all cores
 *
 * CAM_KERNEL_BAD_ARGUMENT for a surface that is not sound (knot count, knots not
 * ascending, degree outside 1 ... 25, weight <= 0, rectangle outside the knots), numbers
 * that are not finite, a triangle index out of range, a tolerance that is not positive,
 * a negative reach. */
int32_t cam_kernel_surface_foot(const uint64_t *shapes, size_t n_surfaces,
                                const double *numbers, size_t n_numbers,
                                const double *points, size_t n_points,
                                const uint32_t *triangles, const uint32_t *faces,
                                size_t n_triangles, double tolerance,
                                const double *queries, size_t n_queries, double reach,
                                double *out, uint32_t threads);

/* Distance of whole segments from the exact surfaces and edges of a part: per segment the
 * smallest distance between any of its points and the part - or "undecided", or "inside".
 * Prepares the part and answers in one call; callers that ask often use the program's
 * server mode (ops 29 or 31, then 32), which keeps the prepared part.
 *
 * shapes, numbers, points, triangles, faces, tolerance
 *              the surfaces and the mesh, as for cam_kernel_surface_foot
 * curve_shapes 2 * n_curves counts - per edge curve: degree, poles (n). Non-periodic
 *              B-spline curves only. n_curves may be 0: segments whose closest point lies
 *              on an edge or near the border of a surface are then undecided.
 * curve_numbers n_curve_numbers doubles - per curve, one after the other: the range of
 *              the parameter in use (from, to); the knots (n + degree + 1, written out);
 *              the poles (x, y, z); the weights
 * segments     6 * n_segments doubles (from x, y, z, to x, y, z). A segment shorter than
 *              1e-12 is a point.
 * reach        segments whose mesh distance is above reach + tolerance are "too far"
 *              (>= 0, may be infinite)
 * solid        not 0: the part is a solid. A segment in it is "inside" (distance 0, as a
 *              CAD kernel answers); the mesh must then be a closed skin, or every segment
 *              that does not touch the part is undecided.
 *              0: the part is a shell or single faces - only the distance to the surfaces
 *              is asked, whichever side.
 * out          6 * n_segments doubles, per segment: status, distance, t (where along the
 *              segment it is closest, 0 ... 1), x, y, z of the closest point of the part.
 *              status 0 (sure): outside or touching; the distance is exact to rounding
 *              (0 to 1e-9 where the segment touches or pierces the part).
 *              status 1 (undecided): ask the CAD kernel; the numbers are the best that
 *              was found, or NaN.
 *              status 2 (too far): distance +inf, the rest NaN.
 *              status 4 (inside): distance 0, t and point NaN.
 * threads      worker count, 0 for all cores
 *
 * CAM_KERNEL_BAD_ARGUMENT as for cam_kernel_surface_foot, and for a curve that is not
 * sound or a segment that is not finite. */
int32_t cam_kernel_segment_distance(const uint64_t *shapes, size_t n_surfaces,
                                    const double *numbers, size_t n_numbers,
                                    const uint64_t *curve_shapes, size_t n_curves,
                                    const double *curve_numbers, size_t n_curve_numbers,
                                    const double *points, size_t n_points,
                                    const uint32_t *triangles, const uint32_t *faces,
                                    size_t n_triangles, double tolerance,
                                    const double *segments, size_t n_segments,
                                    double reach, int32_t solid, double *out,
                                    uint32_t threads);

/* Adaptive clearing: tool paths that clear an area of the plane with a constant cut - a
 * port of FreeCAD's Adaptive2d (src/Mod/CAM/libarea/Adaptive.cpp). Unlike the original it
 * gives the same result for the same input, on every run and with any number of threads,
 * and computes separate regions in parallel.
 *
 * counts       n_stock + n_area + n_cleared point counts: the polygons of the stock, of
 *              the area to clear (outlines and islands) and of what is cleared already
 * points       2 * n_points doubles (x, y) in mm, polygon after polygon; n_points is the
 *              sum of counts
 * op_type      0 = clearing inside; the original's other modes (1-3) are refused
 * tool_diameter, step_over_factor (fraction of the diameter, 0 < f <= 1), tolerance
 *              (held between 0.01 and 1), stock_to_leave, keep_tool_down_dist_ratio,
 *              force_inside_out, finishing_profile: as the attributes of Adaptive2d
 * helix_diameter, helix_min_diameter
 *              target and smallest diameter of the plunge helix (helixRampTargetDiameter,
 *              helixRampMinDiameter); 0 for the target: the tool diameter
 * threads      worker count, 0 for all cores
 * out, capacity  room for `capacity` doubles. The result is one row of numbers:
 *                n_regions
 *                per region:  start x, start y, helix centre x, y, return motion,
 *                             cleared area (mm^2), warning bits, n_pieces
 *                  per piece: kind (0 cutting, 1 link with the tool down, 2 link that
 *                             needs a lift), n_points, x and y of every point
 *              Warning bits: 1 no start point found, 2 a way in or out failed, 4 too many
 *              failed engagements, 8 uncleared area remains, 16 a finishing cut may be
 *              deeper than planned, 32 no way into a finishing pass.
 * count        set to the length of the result; if larger than capacity, nothing was
 *              written - call again with a larger buffer
 *
 * CAM_KERNEL_BAD_ARGUMENT for another op_type, a number that is not finite or out of
 * range (a tool radius above 2e9 grid units among them), counts that do not add up, more
 * than 500 000 points, or a region that needs more than 2 000 000 tool steps. */
int32_t cam_kernel_adaptive_clearing(const uint64_t *counts, size_t n_stock, size_t n_area,
                                     size_t n_cleared, const double *points, size_t n_points,
                                     uint32_t op_type, double tool_diameter,
                                     double step_over_factor, double tolerance,
                                     double helix_diameter, double helix_min_diameter,
                                     double stock_to_leave, double keep_tool_down_dist_ratio,
                                     int32_t force_inside_out, int32_t finishing_profile,
                                     uint32_t threads, double *out, size_t capacity,
                                     size_t *count);

/* What a roughing path around the rotary axis leaves on the bar
 * (vierachs_schlichten.rest_nach): per cell the radius up to which material still stands.
 *
 * na, nphi    rows along the bar and columns over the full turn
 * stock       radius of the bar: what stands where no tool came
 * a_from, da  place of the first row, distance of the rows; da is also the longest step
 *             along the bar and sideways
 * arc         longest step around the bar (mm)
 * path        4 * n_points doubles: a, radius of the tip, phi in radians, q (tool axis off the
 *             axis of the bar); a row whose first number is NaN: nothing is cut from the point
 *             before it to the one after it
 * segments    tool profile, hollow pieces allowed (as cam_kernel_stock_cut)
 * out         na * nphi doubles, cell (i, j) at i * nphi + j
 * threads     worker count, 0 for all cores
 *
 * CAM_KERNEL_BAD_ARGUMENT for numbers that are not finite, more than 2e7 cells, more than 1e8
 * steps or more than 1e13 looks at a cell. */
int32_t cam_kernel_bar_rest(size_t na, size_t nphi, double stock, double a_from, double da,
                            double arc, const double *path, size_t n_points,
                            const double *segments, size_t n_segments, uint32_t threads,
                            double *out);

/* How deep the tip of a tool may go over such a rest without cutting into it
 * (vierachs_bahn.tiefste_stueck).
 *
 * na, nphi, da  the raster as above
 * dphi          angle between two columns (radians)
 * around        columns looked at to either side (at most nphi)
 * rest          na * nphi doubles, finite
 * segments      tool profile, hollow pieces allowed
 * out           na * nphi doubles: the lowest radius of the tip over that cell; -infinity
 *               where nothing is under the tool
 *
 * CAM_KERNEL_BAD_ARGUMENT as above. */
int32_t cam_kernel_bar_lowest_tip(size_t na, size_t nphi, double da, double dphi, size_t around,
                                  const double *rest, const double *segments, size_t n_segments,
                                  uint32_t threads, double *out);

/* Which points of a spiral with the cross axis stay when it is written as few straight moves
 * (vierachs_bahn._zusammen_quer).
 *
 * n          points (at least 2)
 * x, q, psi  n doubles each: radius of the tip, cross axis, rotary axis in degrees
 * normal     n doubles: direction of the surface normal in the part (radians)
 * fixed      n_fixed indices that stay, ascending from 0 to n - 1
 * limits     4 doubles: ball radius, tolerance outside, inside, sideways
 * most       longest stretch in points, at least 1
 * keep_out   n bytes: 1 = the point stays
 *
 * CAM_KERNEL_BAD_ARGUMENT for numbers that are not finite or fixed points out of order. */
int32_t cam_kernel_cross_axis_chain(size_t n, const double *x, const double *q,
                                    const double *psi, const double *normal,
                                    const uint64_t *fixed, size_t n_fixed, const double *limits,
                                    size_t most, uint32_t threads, uint8_t *keep_out);

#ifdef __cplusplus
}
#endif

#endif /* CAM_KERNEL_H */
