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

#ifdef __cplusplus
}
#endif

#endif /* CAM_KERNEL_H */
