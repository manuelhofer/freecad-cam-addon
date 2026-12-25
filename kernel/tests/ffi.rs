//! The C interface gives the same answers as the program (`service::answer`, the wire
//! protocol) – one check per function that is not covered elsewhere.

#![allow(clippy::chunks_exact_to_as_chunks)] // wie in lib.rs begründet

use cam_kernel::ffi;
use cam_kernel::service;

fn request(op: u32, flags: u32, body: &[u8]) -> Vec<f64> {
    let mut r = b"CAMKERN1".to_vec();
    for v in [op, 0, flags, 0] {
        r.extend_from_slice(&v.to_le_bytes());
    }
    r.extend_from_slice(body);
    let reply = service::answer(&r);
    assert_eq!(&reply[..8], b"CAMKOUT1");
    assert_eq!(
        u32::from_le_bytes(reply[8..12].try_into().unwrap()),
        0,
        "error reply"
    );
    reply[28..]
        .chunks_exact(8)
        .map(|c| f64::from_le_bytes(c.try_into().unwrap()))
        .collect()
}

fn put(body: &mut Vec<u8>, values: &[f64]) {
    for v in values {
        body.extend_from_slice(&v.to_le_bytes());
    }
}

fn path() -> Vec<[f64; 3]> {
    (0..120)
        .map(|i| {
            let t = i as f64 * 0.17;
            [
                5.0 + 4.0 * t.cos() + 0.02 * i as f64,
                5.0 + 3.0 * t.sin(),
                1.0 + 0.4 * (t * 0.7).sin(),
            ]
        })
        .collect()
}

#[test]
fn sweep_cut_matches_the_program() {
    let x: Vec<f64> = (0..101).map(|i| i as f64 * 0.1).collect();
    let y = x.clone();
    let heights = vec![2.0; x.len() * y.len()];
    let points = path();
    for ball in [true, false] {
        let mut body = Vec::new();
        for n in [x.len(), y.len(), points.len()] {
            body.extend_from_slice(&(n as u64).to_le_bytes());
        }
        put(&mut body, &[0.3, 0.1, 1.5]);
        put(&mut body, &x);
        put(&mut body, &y);
        put(&mut body, &heights);
        put(&mut body, &points.concat());
        let wire = request(16, ball as u32, &body);

        let mut h = heights.clone();
        let mut volumes = vec![0.0; points.len() - 1];
        let flat = points.concat();
        let status = unsafe {
            ffi::cam_kernel_sweep_cut(
                x.as_ptr(),
                x.len(),
                y.as_ptr(),
                y.len(),
                h.as_mut_ptr(),
                0.3,
                0.1,
                flat.as_ptr(),
                points.len(),
                1.5,
                ball as i32,
                0,
                volumes.as_mut_ptr(),
            )
        };
        assert_eq!(status, ffi::CAM_KERNEL_OK);
        assert_eq!(&wire[..h.len()], &h[..]);
        assert_eq!(&wire[h.len()..], &volumes[..]);
        assert!(volumes.iter().sum::<f64>() > 1.0);
    }
}

#[test]
fn capsule_coverage_matches_the_program() {
    let mut cells = Vec::new();
    for i in 0..40 {
        for j in 0..40 {
            let (a, b) = (i as f64 * 0.25, j as f64 * 0.25);
            cells.extend_from_slice(&[a, b, 0.0, a + 0.25, b, 0.0, a, b + 0.25, 0.0]);
        }
    }
    let n_cells = cells.len() / 9;
    let mut segments = Vec::new();
    let mut row = -1.0;
    while row < 11.0 {
        segments.extend_from_slice(&[-1.0, row, 2.0, 11.0, row, 2.0]);
        row += 0.55;
    }
    let n_segments = segments.len() / 6;
    let mut body = Vec::new();
    for n in [n_cells, n_segments] {
        body.extend_from_slice(&(n as u64).to_le_bytes());
    }
    put(&mut body, &[0.5, 2.0, 1.998, 0.02]);
    body.extend_from_slice(&6u64.to_le_bytes());
    put(&mut body, &cells);
    put(&mut body, &segments);
    let wire = request(15, 0, &body);

    let mut out = vec![9u8; n_cells];
    let status = unsafe {
        ffi::cam_kernel_capsule_coverage(
            cells.as_ptr(),
            n_cells,
            segments.as_ptr(),
            n_segments,
            0.5,
            2.0,
            1.998,
            0.02,
            6,
            0,
            out.as_mut_ptr(),
        )
    };
    assert_eq!(status, ffi::CAM_KERNEL_OK);
    let from_c: Vec<f64> = out.iter().map(|&b| b as f64).collect();
    assert_eq!(wire, from_c);
    let open = out.iter().filter(|&&b| b == 1).count();
    assert!(
        open > 0 && open < n_cells,
        "{open} of {n_cells} open – the check says nothing"
    );
}

#[test]
fn bad_arguments_are_refused() {
    let mut out = [0u8; 1];
    let cell = [0.0; 9];
    let seg = [0.0; 6];
    let status = unsafe {
        ffi::cam_kernel_capsule_coverage(
            cell.as_ptr(),
            1,
            seg.as_ptr(),
            1,
            0.0,
            1.0,
            1.0,
            0.0,
            6,
            0,
            out.as_mut_ptr(),
        )
    };
    assert_eq!(status, ffi::CAM_KERNEL_BAD_ARGUMENT);
    let mut h = [0.0; 1];
    let status = unsafe {
        ffi::cam_kernel_sweep_cut(
            [0.0].as_ptr(),
            1,
            [0.0].as_ptr(),
            1,
            h.as_mut_ptr(),
            0.0,
            0.1,
            [0.0; 3].as_ptr(),
            1,
            -1.0,
            1,
            0,
            std::ptr::null_mut(),
        )
    };
    assert_eq!(status, ffi::CAM_KERNEL_BAD_ARGUMENT);
}

#[test]
fn harmonic_matches_the_program() {
    let (nx, ny) = (40, 40);
    let mut values = vec![0.5; nx * ny];
    let mut unknown = vec![1u8; nx * ny];
    for i in 0..nx {
        for j in 0..ny {
            if i == 0 || i + 1 == nx || j == 0 || j + 1 == ny {
                values[i * ny + j] = 1.0;
                unknown[i * ny + j] = 0;
            } else if (15..25).contains(&i) && (15..25).contains(&j) {
                values[i * ny + j] = 0.0;
                unknown[i * ny + j] = 0;
            }
        }
    }
    let mut body = Vec::new();
    for n in [nx, ny, 0usize] {
        body.extend_from_slice(&(n as u64).to_le_bytes());
    }
    put(&mut body, &[1e-7]);
    put(&mut body, &values);
    body.extend_from_slice(&unknown);
    let wire = request(18, 0, &body);

    let mut out = values.clone();
    let status =
        unsafe { ffi::cam_kernel_harmonic(nx, ny, out.as_mut_ptr(), unknown.as_ptr(), 1e-7, 0, 0) };
    assert_eq!(status, ffi::CAM_KERNEL_OK);
    assert_eq!(wire, out);
    assert!((out[0] - 1.0).abs() < 1e-12);
    assert!(out[20 * ny + 20].abs() < 1e-12);
}

#[test]
fn surface_distance_matches_the_program() {
    let (nx, ny) = (35, 35);
    let mut z = vec![0.0; nx * ny];
    let mut mask = vec![1u8; nx * ny];
    for i in 0..nx {
        for j in 0..ny {
            z[i * ny + j] = 2.0 * ((i as f64) * 0.2).sin() * ((j as f64) * 0.2).cos();
            if i == 0
                || i + 1 == nx
                || j == 0
                || j + 1 == ny
                || ((12..18).contains(&i) && (12..18).contains(&j))
            {
                mask[i * ny + j] = 0;
            }
        }
    }
    let mut body = Vec::new();
    for n in [nx, ny, 0usize] {
        body.extend_from_slice(&(n as u64).to_le_bytes());
    }
    put(&mut body, &[0.25, 0.25]);
    put(&mut body, &z);
    body.extend_from_slice(&mask);
    let wire = request(19, 0, &body);

    let mut out = vec![0.0; nx * ny];
    let status = unsafe {
        ffi::cam_kernel_surface_distance(
            nx,
            ny,
            0.25,
            0.25,
            z.as_ptr(),
            mask.as_ptr(),
            0,
            out.as_mut_ptr(),
        )
    };
    assert_eq!(status, ffi::CAM_KERNEL_OK);
    assert_eq!(wire, out);
    assert!(out[0].abs() < 1e-12);
    assert!(out[7 * ny + 17] > 1.0);
}

#[test]
fn geodesic_2d_matches_the_program() {
    let (nx, ny) = (30, 30);
    let mut start = vec![f64::INFINITY; nx * ny];
    let mut free = vec![1u8; nx * ny];
    start[..ny].fill(0.0);
    for i in 10..20 {
        for j in 5..25 {
            free[i * ny + j] = 0;
        }
    }
    let mut body = Vec::new();
    for n in [nx, ny, 0usize] {
        body.extend_from_slice(&(n as u64).to_le_bytes());
    }
    put(&mut body, &[0.5]);
    put(&mut body, &start);
    body.extend_from_slice(&free);
    let wire = request(20, 0, &body);

    let mut out = vec![0.0; nx * ny];
    let status = unsafe {
        ffi::cam_kernel_geodesic_2d(
            nx,
            ny,
            0.5,
            start.as_ptr(),
            free.as_ptr(),
            0,
            out.as_mut_ptr(),
        )
    };
    assert_eq!(status, ffi::CAM_KERNEL_OK);
    assert_eq!(wire, out);
    assert!(out[15 * ny + 15].is_infinite());
    assert!(out[25 * ny + 15].is_finite() && out[25 * ny + 15] > 12.5);
}

#[test]
fn tilted_stock_cut_matches_the_program() {
    let x: Vec<f64> = (0..41).map(|i| i as f64 * 0.5).collect();
    let y: Vec<f64> = (0..41).map(|i| i as f64 * 0.5).collect();
    let nx = x.len();
    let ny = y.len();
    let heights = vec![25.0; nx * ny];
    let tilt = 0.4_f64;
    let p0 = [5.0, 10.0, 8.0];
    let p1 = [15.0, 10.0, 8.0];
    let a0 = [tilt.sin(), 0.0, tilt.cos()];
    let a1 = [0.0, tilt.sin(), tilt.cos()];

    let mut body = Vec::new();
    for n in [nx, ny, 1usize] {
        body.extend_from_slice(&(n as u64).to_le_bytes());
    }
    put(&mut body, &[0.0, 0.25, 3.0, 18.0]);
    put(&mut body, &x);
    put(&mut body, &y);
    put(&mut body, &heights);
    put(&mut body, &p0);
    put(&mut body, &p1);
    put(&mut body, &a0);
    put(&mut body, &a1);
    let wire = request(21, 1, &body);

    let mut out = heights.clone();
    let status = unsafe {
        ffi::cam_kernel_tilted_stock_cut(
            nx,
            ny,
            x.as_ptr(),
            y.as_ptr(),
            out.as_mut_ptr(),
            0.0,
            0.25,
            3.0,
            18.0,
            1,
            1,
            p0.as_ptr(),
            p1.as_ptr(),
            a0.as_ptr(),
            a1.as_ptr(),
            0,
        )
    };
    assert_eq!(status, ffi::CAM_KERNEL_OK);
    assert_eq!(wire, out);
    assert!(out[20 * ny + 20] < 10.0);
    assert!((out[0] - 25.0).abs() < 1e-12);
}

#[test]
fn arc_fit_matches_the_program() {
    let n = 121usize;
    let mut pts = Vec::with_capacity(n * 3);
    for k in 0..n {
        let a = std::f64::consts::TAU * k as f64 / (n - 1) as f64;
        pts.extend_from_slice(&[12.0 * a.cos(), 12.0 * a.sin(), -1.5]);
    }
    let mut body = Vec::new();
    body.extend_from_slice(&(n as u64).to_le_bytes());
    put(&mut body, &[0.005]);
    put(&mut body, &pts);
    let wire = request(22, 0, &body);

    let mut out = vec![0.0; n * 4];
    let mut count = 0usize;
    let status =
        unsafe { ffi::cam_kernel_arc_fit(n, pts.as_ptr(), 0.005, out.as_mut_ptr(), &mut count) };
    assert_eq!(status, ffi::CAM_KERNEL_OK);
    assert_eq!(count, 2);
    assert_eq!(wire, out[..count * 4]);
}

#[test]
fn height_mesh_matches_the_program() {
    let x = [0.5, 1.5, 2.5];
    let y = [0.5, 1.5];
    let h = [4.0, 4.0, 2.0, f64::NEG_INFINITY, 3.0, 3.0];
    let mut body = Vec::new();
    body.extend_from_slice(&(x.len() as u64).to_le_bytes());
    body.extend_from_slice(&(y.len() as u64).to_le_bytes());
    body.extend_from_slice(&0.0f64.to_le_bytes());
    body.extend_from_slice(&1e-6f64.to_le_bytes());
    for &v in x.iter().chain(y.iter()).chain(h.iter()) {
        body.extend_from_slice(&v.to_le_bytes());
    }
    let mut req = Vec::with_capacity(24 + body.len());
    req.extend_from_slice(b"CAMKERN1");
    req.extend_from_slice(&23u32.to_le_bytes());
    req.extend_from_slice(&0u32.to_le_bytes());
    req.extend_from_slice(&0u32.to_le_bytes());
    req.extend_from_slice(&0u32.to_le_bytes());
    req.extend_from_slice(&body);
    let reply = cam_kernel::service::answer(&req);
    assert_eq!(&reply[0..8], b"CAMKOUT1");
    assert_eq!(u32::from_le_bytes(reply[8..12].try_into().unwrap()), 2);
    let n_pts = u64::from_le_bytes(reply[12..20].try_into().unwrap()) as usize;
    let cols = u64::from_le_bytes(reply[20..28].try_into().unwrap()) as usize;
    assert_eq!(cols, 3);
    let pts_end = 28 + n_pts * 3 * 8;
    let wire_pts: Vec<f64> = reply[28..pts_end]
        .chunks_exact(8)
        .map(|b| f64::from_le_bytes(b.try_into().unwrap()))
        .collect();
    let n_tri_bytes = u64::from_le_bytes(reply[pts_end..pts_end + 8].try_into().unwrap()) as usize;
    let wire_tris: Vec<i64> = reply[pts_end + 8..pts_end + 8 + n_tri_bytes]
        .chunks_exact(8)
        .map(|b| i64::from_le_bytes(b.try_into().unwrap()))
        .collect();

    let mut pts_out = vec![0.0; n_pts * 3];
    let mut tris_out = vec![0i64; wire_tris.len()];
    let mut out_n_pts = 0usize;
    let mut out_n_tris = 0usize;
    let status = unsafe {
        ffi::cam_kernel_height_mesh(
            x.len(),
            y.len(),
            x.as_ptr(),
            y.as_ptr(),
            h.as_ptr(),
            0.0,
            1e-6,
            pts_out.as_mut_ptr(),
            n_pts,
            &mut out_n_pts,
            tris_out.as_mut_ptr(),
            wire_tris.len() / 3,
            &mut out_n_tris,
            0,
        )
    };
    assert_eq!(status, ffi::CAM_KERNEL_OK);
    assert_eq!(out_n_pts, n_pts);
    assert_eq!(out_n_tris, wire_tris.len() / 3);
    assert_eq!(wire_pts, pts_out);
    assert_eq!(wire_tris, tris_out);
}

#[test]
fn bar_stock_cut_matches_the_program() {
    let a = [0.0, 5.0, 10.0, 15.0, 20.0];
    let nphi = 36usize;
    let radii = vec![10.0; a.len() * nphi];
    let moves = [10.0, 7.0, 0.0, 0.0, 10.0, 7.0, 180.0, 0.0];
    let piece = [0.0, 0.0, 3.0, 0.0, 0.0, 0.0, 0.0, 0.0];
    let mut body = Vec::new();
    for v in [a.len() as u64, nphi as u64, 1u64, 1u64] {
        body.extend_from_slice(&v.to_le_bytes());
    }
    put(&mut body, &[10.0, 0.25]);
    put(&mut body, &a);
    put(&mut body, &radii);
    put(&mut body, &moves);
    put(&mut body, &piece);
    let wire = request(24, 1, &body);

    let mut out = radii.clone();
    let status = unsafe {
        ffi::cam_kernel_bar_stock_cut(
            a.len(),
            nphi,
            a.as_ptr(),
            10.0,
            out.as_mut_ptr(),
            1,
            moves.as_ptr(),
            0.25,
            1,
            piece.as_ptr(),
            1,
            0,
        )
    };
    assert_eq!(status, ffi::CAM_KERNEL_OK);
    assert_eq!(wire, out);
}

#[test]
fn load_window_matches_the_program() {
    let lengths = [1.0, 1.0, 1.0, 1.0, 0.5, 0.5, 1.0, 1.0];
    let volumes = [10.0, 10.0, 10.0, 40.0, f64::NAN, 5.0, 10.0, 10.0];
    let blocks = [
        0.0,
        3.0,
        5.0,
        2.0,
        1.0, // counts
        3.0,
        6.0,
        5.0,
        2.0,
        0.95, // counts, a little slower
        6.0,
        6.0,
        f64::NAN,
        2.0,
        1.0, // a rapid without pieces
        6.0,
        8.0,
        5.0,
        2.0,
        1.0,
    ];
    let limits = [3.0, 3.0 * 0.999, 1e-9, 1.25, 1.7 * 1.06, 12.0];
    let mut body = Vec::new();
    for v in [lengths.len() as u64, 4u64] {
        body.extend_from_slice(&v.to_le_bytes());
    }
    put(&mut body, &limits);
    put(&mut body, &lengths);
    put(&mut body, &volumes);
    put(&mut body, &blocks);
    let wire = request(25, 1, &body);

    let mut head = [0.0; 2];
    let mut marked = [0.0; 8];
    let mut block_load = [0.0; 4];
    let status = unsafe {
        ffi::cam_kernel_load_window(
            lengths.len(),
            lengths.as_ptr(),
            volumes.as_ptr(),
            4,
            blocks.as_ptr(),
            limits.as_ptr(),
            1,
            head.as_mut_ptr(),
            marked.as_mut_ptr(),
            block_load.as_mut_ptr(),
            0,
        )
    };
    assert_eq!(status, ffi::CAM_KERNEL_OK);
    assert_eq!(wire.len(), 2 + 8 + 4);
    assert_eq!(&wire[..2], &head);
    assert_eq!(&wire[2..10], &marked);
    // NaN is not equal to itself: compare the bits.
    let bits = |v: &[f64]| v.iter().map(|x| x.to_bits()).collect::<Vec<_>>();
    assert_eq!(bits(&wire[10..]), bits(&block_load));
    assert!(
        head[0] > 1.7 * 1.06 && marked[3] == 1.0 && block_load[2].is_nan(),
        "{head:?} {marked:?} {block_load:?}"
    );
}

#[test]
fn stencil_count_matches_the_program() {
    let (nx, ny, side) = (9usize, 7usize, 5usize);
    // A mask with a pattern, a stencil with a hole in a row (two runs).
    let mask: Vec<u8> = (0..nx * ny).map(|k| u8::from(k % 3 != 0)).collect();
    let mut stencil = vec![1u8; side * side];
    stencil[2 * side + 2] = 0;
    stencil[0] = 0;
    let cells: Vec<i64> = vec![4, 3, 0, 0, 8, 6, -2, 3, 4, 30, 2, 5];
    let mut body = Vec::new();
    for v in [nx, ny, side, cells.len() / 2] {
        body.extend_from_slice(&(v as u64).to_le_bytes());
    }
    put(
        &mut body,
        &cells.iter().map(|&c| c as f64).collect::<Vec<_>>(),
    );
    body.extend_from_slice(&mask);
    body.extend_from_slice(&stencil);
    let wire = request(26, 0, &body);

    let mut counts = vec![-1.0; cells.len() / 2];
    let status = unsafe {
        ffi::cam_kernel_stencil_count(
            nx,
            ny,
            mask.as_ptr(),
            side,
            stencil.as_ptr(),
            counts.len(),
            cells.as_ptr(),
            counts.as_mut_ptr(),
            0,
        )
    };
    assert_eq!(status, ffi::CAM_KERNEL_OK);
    assert_eq!(wire, counts);
    // In the middle 23 stencil cells lie on the grid; a third of the mask is clear.
    assert!(
        counts[0] > 10.0 && counts[0] < 23.0 && counts[4] == 0.0,
        "{counts:?}"
    );
    // An even stencil is refused, not counted.
    let status = unsafe {
        ffi::cam_kernel_stencil_count(
            nx,
            ny,
            mask.as_ptr(),
            4,
            stencil.as_ptr(),
            counts.len(),
            cells.as_ptr(),
            counts.as_mut_ptr(),
            0,
        )
    };
    assert_eq!(status, ffi::CAM_KERNEL_BAD_ARGUMENT);
}

#[test]
fn stencil_set_matches_the_program() {
    let (nx, ny, side) = (9usize, 7usize, 5usize);
    let mask: Vec<u8> = (0..nx * ny).map(|k| u8::from(k % 5 == 0)).collect();
    let mut stencil = vec![1u8; side * side];
    stencil[2 * side + 2] = 0;
    stencil[0] = 0;
    let cells: Vec<i64> = vec![4, 3, 4, 3, 0, 0, -2, 3, 4, 30];
    let mut r = b"CAMKERN1".to_vec();
    for v in [34u32, 0, 0, 0] {
        r.extend_from_slice(&v.to_le_bytes());
    }
    for v in [nx, ny, side, cells.len() / 2] {
        r.extend_from_slice(&(v as u64).to_le_bytes());
    }
    put(&mut r, &cells.iter().map(|&c| c as f64).collect::<Vec<_>>());
    r.extend_from_slice(&mask);
    r.extend_from_slice(&stencil);
    // The reply of the program: status 2, a 1 × 1 grid, then the mask as bytes.
    let reply = service::answer(&r);
    assert_eq!(&reply[..8], b"CAMKOUT1");
    assert_eq!(u32::from_le_bytes(reply[8..12].try_into().unwrap()), 2);
    let newly_wire = f64::from_le_bytes(reply[28..36].try_into().unwrap());
    assert_eq!(
        u64::from_le_bytes(reply[36..44].try_into().unwrap()) as usize,
        nx * ny
    );
    let mask_wire = &reply[44..];

    let mut mask_c = mask.clone();
    let mut newly = 0u64;
    let status = unsafe {
        ffi::cam_kernel_stencil_set(
            nx,
            ny,
            mask_c.as_mut_ptr(),
            side,
            stencil.as_ptr(),
            cells.len() / 2,
            cells.as_ptr(),
            &mut newly,
        )
    };
    assert_eq!(status, ffi::CAM_KERNEL_OK);
    assert_eq!(mask_c, mask_wire);
    assert_eq!(newly as f64, newly_wire);
    let set = |m: &[u8]| m.iter().filter(|&&c| c != 0).count() as u64;
    assert_eq!(set(&mask_c) - set(&mask), newly);
    // The hole in the middle of the stencil stays as it was, its neighbour is set.
    assert_eq!(mask_c[4 * ny + 3], mask[4 * ny + 3]);
    assert_eq!(mask_c[4 * ny + 4], 1);
    assert!(newly > 20, "{newly}");
    // An even stencil is refused and the mask left alone.
    let mut untouched = mask.clone();
    let status = unsafe {
        ffi::cam_kernel_stencil_set(
            nx,
            ny,
            untouched.as_mut_ptr(),
            4,
            stencil.as_ptr(),
            cells.len() / 2,
            cells.as_ptr(),
            std::ptr::null_mut(),
        )
    };
    assert_eq!(status, ffi::CAM_KERNEL_BAD_ARGUMENT);
    assert_eq!(untouched, mask);
}

#[test]
fn line_envelope_matches_the_program() {
    let (n, m) = (6usize, 9usize);
    // Lines 1, 4 and 7 carry points; the others are empty (+inf).
    let g: Vec<f64> = (0..n * m)
        .map(|k| {
            if k % m % 3 == 1 {
                ((k * 7) % 11) as f64 * 0.37
            } else {
                f64::INFINITY
            }
        })
        .collect();
    let y: Vec<f64> = (0..m).map(|j| -1.0 + 0.3 * j as f64).collect();
    let mut body = Vec::new();
    for v in [n, m] {
        body.extend_from_slice(&(v as u64).to_le_bytes());
    }
    put(&mut body, &g);
    put(&mut body, &y);
    let wire = request(27, 0, &body);

    let mut out = vec![-1.0; n * m];
    let status =
        unsafe { ffi::cam_kernel_line_envelope(n, m, g.as_ptr(), y.as_ptr(), out.as_mut_ptr(), 0) };
    assert_eq!(status, ffi::CAM_KERNEL_OK);
    assert_eq!(wire, out);
    // On a line with points the node keeps its own value unless a neighbour line is nearer.
    assert!(
        out[1] <= g[1] && out.iter().all(|v| v.is_finite()),
        "{out:?}"
    );
    // The plain search, here: every line for node (2, 5).
    let expected = (0..m)
        .map(|j| g[2 * m + j] + (y[5] - y[j]) * (y[5] - y[j]))
        .fold(f64::INFINITY, f64::min);
    assert_eq!(out[2 * m + 5].to_bits(), expected.to_bits());
    // NaN is refused, not carried.
    let mut bad = g.clone();
    bad[3] = f64::NAN;
    let status = unsafe {
        ffi::cam_kernel_line_envelope(n, m, bad.as_ptr(), y.as_ptr(), out.as_mut_ptr(), 0)
    };
    assert_eq!(status, ffi::CAM_KERNEL_BAD_ARGUMENT);
}

#[test]
fn polyline_simplify_matches_the_program() {
    // A wavy line in space and its projection into the plane, open and closed.
    let space: Vec<f64> = path().iter().flatten().copied().collect();
    let plane: Vec<f64> = path().iter().flat_map(|p| [p[0], p[1]]).collect();
    for (dim, points) in [(3usize, &space), (2usize, &plane)] {
        let n = points.len() / dim;
        for closed in [0u64, 1] {
            let mut body = Vec::new();
            for v in [n as u64, dim as u64, closed] {
                body.extend_from_slice(&v.to_le_bytes());
            }
            put(&mut body, &[0.2, 1e-9]);
            put(&mut body, points);
            let wire = request(28, 0, &body);
            assert_eq!(wire.len(), 1 + n);

            let mut keep = vec![9u8; n];
            let mut decided = -1;
            let status = unsafe {
                ffi::cam_kernel_polyline_simplify(
                    n,
                    dim,
                    closed as i32,
                    0.2,
                    1e-9,
                    points.as_ptr(),
                    keep.as_mut_ptr(),
                    &mut decided,
                )
            };
            assert_eq!(status, ffi::CAM_KERNEL_OK);
            assert_eq!(decided, 1);
            assert_eq!(wire[0], 1.0);
            let flags: Vec<u8> = wire[1..].iter().map(|&v| v as u8).collect();
            assert_eq!(flags, keep);
            // Both ends stay, some points go, some in between stay.
            let staying = keep.iter().filter(|&&k| k == 1).count();
            assert!(keep[0] == 1 && (closed == 1 || keep[n - 1] == 1));
            assert!(staying > 4 && staying < n, "{staying} of {n}");
        }
    }
    // Refused: four coordinates per point.
    let mut keep = vec![0u8; 2];
    let mut decided = 0;
    let status = unsafe {
        ffi::cam_kernel_polyline_simplify(
            2,
            4,
            0,
            0.02,
            1e-9,
            space.as_ptr(),
            keep.as_mut_ptr(),
            &mut decided,
        )
    };
    assert_eq!(status, ffi::CAM_KERNEL_BAD_ARGUMENT);
}

#[test]
fn surface_foot_matches_the_program() {
    // A flat floor (bilinear, 40 × 30 at z = 0) and a quarter cylinder standing on it
    // (radius 20 around z, a rational quadratic), each meshed on a grid of its parameters.
    let w = std::f64::consts::FRAC_1_SQRT_2;
    let shapes: Vec<u64> = vec![1, 1, 2, 2, 2, 1, 3, 2];
    let mut numbers: Vec<f64> = Vec::new();
    numbers.extend([0.0, 1.0, 0.0, 1.0]); // rectangle
    numbers.extend([0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 1.0, 1.0]); // knots u, v
    numbers.extend([
        0.0, 0.0, 0.0, 0.0, 30.0, 0.0, 40.0, 0.0, 0.0, 40.0, 30.0, 0.0,
    ]);
    numbers.extend([1.0; 4]);
    numbers.extend([0.0, 1.0, 0.0, 1.0]);
    numbers.extend([0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 0.0, 0.0, 1.0, 1.0]);
    numbers.extend([20.0, 0.0, 0.0, 20.0, 0.0, 25.0, 20.0, 20.0, 0.0]);
    numbers.extend([20.0, 20.0, 25.0, 0.0, 20.0, 0.0, 0.0, 20.0, 25.0]);
    numbers.extend([1.0, 1.0, w, w, 1.0, 1.0]);
    let mut points: Vec<f64> = Vec::new();
    let mut triangles: Vec<u32> = Vec::new();
    let mut faces: Vec<u32> = Vec::new();
    let mut grid = |face: u32, nu: usize, nv: usize, at: &dyn Fn(f64, f64) -> [f64; 3]| {
        let first = (points.len() / 3) as u32;
        for i in 0..=nu {
            for j in 0..=nv {
                points.extend(at(i as f64 / nu as f64, j as f64 / nv as f64));
            }
        }
        for i in 0..nu {
            for j in 0..nv {
                let k = |a: usize, b: usize| first + (a * (nv + 1) + b) as u32;
                triangles.extend([k(i, j), k(i + 1, j), k(i + 1, j + 1)]);
                triangles.extend([k(i, j), k(i + 1, j + 1), k(i, j + 1)]);
                faces.extend([face, face]);
            }
        }
    };
    grid(0, 4, 3, &|u, v| [40.0 * u, 30.0 * v, 0.0]);
    grid(1, 64, 2, &|u, v| {
        // The arc at parameter u of the rational quadratic, not at the angle u.
        let (a, b, c) = ((1.0 - u) * (1.0 - u), 2.0 * u * (1.0 - u) * w, u * u);
        let sum = a + b + c;
        [20.0 * (a + b) / sum, 20.0 * (b + c) / sum, 25.0 * v]
    });
    let tolerance = 0.01;
    let queries: Vec<f64> = vec![
        30.0, 5.0, 3.0, // over the floor
        20.0, 20.0, 12.0, // outside the cylinder: 20·√2 − 20 away
        7.0, 7.0, 12.0, // inside it
        0.0, 0.0, 12.0, // on the axis: undecided
        30.0, 5.0, 300.0, // too far
    ];
    let n_queries = queries.len() / 3;
    let reach = 50.0;

    // The program: store under a key, then ask.
    let frame = |op: u32, body: &[u8]| {
        let mut r = b"CAMKERN1".to_vec();
        for v in [op, 0, 0, 0] {
            r.extend_from_slice(&v.to_le_bytes());
        }
        r.extend_from_slice(body);
        r
    };
    let values = |reply: &[u8]| -> Vec<f64> {
        assert_eq!(&reply[..12], b"CAMKOUT1\0\0\0\0", "error reply");
        reply[28..]
            .chunks_exact(8)
            .map(|c| f64::from_le_bytes(c.try_into().unwrap()))
            .collect()
    };
    let is_error = |reply: &[u8]| u32::from_le_bytes(reply[8..12].try_into().unwrap()) == 1;
    let n_tris = triangles.len() / 3;
    let store = |tolerance: f64, numbers: &[f64]| {
        let mut body = Vec::new();
        for n in [77, 2, points.len() / 3, n_tris, numbers.len()] {
            body.extend_from_slice(&(n as u64).to_le_bytes());
        }
        put(&mut body, &[tolerance]);
        for v in &shapes {
            body.extend_from_slice(&v.to_le_bytes());
        }
        put(&mut body, numbers);
        put(&mut body, &points);
        for v in triangles.iter().chain(&faces) {
            body.extend_from_slice(&v.to_le_bytes());
        }
        frame(29, &body)
    };
    let mut ask = Vec::new();
    for n in [77, n_queries] {
        ask.extend_from_slice(&(n as u64).to_le_bytes());
    }
    put(&mut ask, &[reach]);
    put(&mut ask, &queries);
    let ask = frame(30, &ask);

    let mut server = service::Server::default();
    assert!(is_error(&server.answer(&ask)), "nothing stored yet");
    assert!(is_error(&service::answer(&ask)), "needs the server mode");
    assert_eq!(
        values(&server.answer(&store(tolerance, &numbers))),
        [77.0, n_tris as f64, 0.0]
    );
    let wire = values(&server.answer(&ask));
    assert_eq!(wire.len(), n_queries * 11);

    // The C interface.
    let mut out = vec![0.0; n_queries * 11];
    let call = |tolerance: f64, numbers: &[f64], out: &mut [f64]| unsafe {
        ffi::cam_kernel_surface_foot(
            shapes.as_ptr(),
            2,
            numbers.as_ptr(),
            numbers.len(),
            points.as_ptr(),
            points.len() / 3,
            triangles.as_ptr(),
            faces.as_ptr(),
            n_tris,
            tolerance,
            queries.as_ptr(),
            n_queries,
            reach,
            out.as_mut_ptr(),
            0,
        )
    };
    assert_eq!(call(tolerance, &numbers, &mut out), ffi::CAM_KERNEL_OK);
    for (a, b) in wire.iter().zip(&out) {
        assert!(a == b || (a.is_nan() && b.is_nan()), "{wire:?} vs {out:?}");
    }

    // What the answers must be.
    let row = |k: usize| out[k * 11..(k + 1) * 11].to_vec();
    let close = |got: &[f64], want: &[f64]| {
        got.len() == want.len() && got.iter().zip(want).all(|(a, b)| (a - b).abs() < 1e-10)
    };
    let half = 0.5_f64.sqrt();
    let floor = [
        0.0,
        3.0,
        30.0,
        5.0,
        0.0,
        0.0,
        0.75,
        1.0 / 6.0,
        0.0,
        0.0,
        1.0,
    ];
    assert!(close(&row(0), &floor), "{:?}", row(0));
    let d = 20.0 * 2.0_f64.sqrt() - 20.0;
    let outside = [0.0, d, 20.0 * half, 20.0 * half, 12.0, 1.0];
    assert!(close(&row(1)[..6], &outside), "{:?}", row(1));
    assert!(close(&row(1)[6..], &[0.5, 12.0 / 25.0, half, half, 0.0]));
    let d = 20.0 - 7.0 * 2.0_f64.sqrt();
    let inside = [0.0, d, 20.0 * half, 20.0 * half, 12.0, 1.0];
    assert!(close(&row(2)[..6], &inside), "{:?}", row(2));
    // Inside the cylinder the normal still points outwards: (P − F)·n is negative.
    assert!(close(&row(2)[8..], &[half, half, 0.0]));
    assert_eq!((row(3)[0], row(3)[5]), (1.0, -1.0));
    assert!(row(3)[8].is_nan());
    assert_eq!(
        (row(4)[0], row(4)[1], row(4)[5]),
        (2.0, f64::INFINITY, -1.0)
    );

    // Broken requests: an error, by both ways in.
    let mut bad = numbers.clone();
    bad[5] = -1.0; // knots of the floor no longer ascend
    assert!(is_error(&server.answer(&store(tolerance, &bad))));
    assert_eq!(
        call(tolerance, &bad, &mut out),
        ffi::CAM_KERNEL_BAD_ARGUMENT
    );
    assert!(is_error(&server.answer(&store(0.0, &numbers))));
    assert_eq!(call(0.0, &numbers, &mut out), ffi::CAM_KERNEL_BAD_ARGUMENT);
    assert!(is_error(&server.answer(&store(tolerance, &numbers[..40]))));
    let whole = store(tolerance, &numbers);
    assert!(is_error(&server.answer(&whole[..whole.len() - 5])));
    // The good part is still stored and answers as before.
    assert_eq!(values(&server.answer(&ask)).len(), n_queries * 11);
}

#[test]
fn segment_distance_matches_the_program() {
    // A block 30 × 20 × 10: six flat faces (bilinear), each meshed on a grid of its own
    // points, and its twelve edges as straight curves.
    let size = [30.0, 20.0, 10.0];
    let mut shapes: Vec<u64> = Vec::new();
    let mut numbers: Vec<f64> = Vec::new();
    let mut points: Vec<f64> = Vec::new();
    let mut triangles: Vec<u32> = Vec::new();
    let mut faces: Vec<u32> = Vec::new();
    let mut n_faces = 0u32;
    for axis in 0..3 {
        for side in [0.0, 1.0] {
            let (a, b) = ((axis + 1) % 3, (axis + 2) % 3);
            let at = |u: f64, v: f64| {
                let mut p = [0.0; 3];
                p[axis] = side * size[axis];
                p[a] = u * size[a];
                p[b] = v * size[b];
                p
            };
            shapes.extend([1, 1, 2, 2]);
            numbers.extend([0.0, 1.0, 0.0, 1.0]);
            numbers.extend([0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 1.0, 1.0]);
            for (u, v) in [(0.0, 0.0), (0.0, 1.0), (1.0, 0.0), (1.0, 1.0)] {
                numbers.extend(at(u, v));
            }
            numbers.extend([1.0; 4]);
            let (first, n) = ((points.len() / 3) as u32, 4usize);
            for i in 0..=n {
                for j in 0..=n {
                    points.extend(at(i as f64 / n as f64, j as f64 / n as f64));
                }
            }
            for i in 0..n {
                for j in 0..n {
                    let k = |a: usize, b: usize| first + (a * (n + 1) + b) as u32;
                    triangles.extend([k(i, j), k(i + 1, j), k(i + 1, j + 1)]);
                    triangles.extend([k(i, j), k(i + 1, j + 1), k(i, j + 1)]);
                    faces.extend([n_faces, n_faces]);
                }
            }
            n_faces += 1;
        }
    }
    let mut curve_shapes: Vec<u64> = Vec::new();
    let mut curve_numbers: Vec<f64> = Vec::new();
    for axis in 0..3 {
        for (i, j) in [(0.0, 0.0), (0.0, 1.0), (1.0, 0.0), (1.0, 1.0)] {
            let mut from = [0.0; 3];
            from[(axis + 1) % 3] = i * size[(axis + 1) % 3];
            from[(axis + 2) % 3] = j * size[(axis + 2) % 3];
            let mut to = from;
            to[axis] = size[axis];
            curve_shapes.extend([1, 2]);
            curve_numbers.extend([0.0, 1.0, 0.0, 0.0, 1.0, 1.0]);
            curve_numbers.extend(from);
            curve_numbers.extend(to);
            curve_numbers.extend([1.0, 1.0]);
        }
    }
    let tolerance = 1e-3;
    let segments: Vec<f64> = vec![
        5.0, 5.0, 13.0, 7.0, 6.0, 12.0, // above the top: 2 away at its end
        5.0, 5.0, 5.0, 8.0, 6.0, 4.0, // in the block
        5.0, 5.0, 12.0, 5.0, 5.0, 8.0, // through the top
        32.0, 10.0, 12.0, 33.0, 11.0, 13.0, // beyond an edge: 2·√2 away at its start
        5.0, 5.0, 300.0, 6.0, 5.0, 300.0, // too far
        5.0, 5.0, 13.0, 5.0, 5.0, 13.0, // a point
    ];
    let n_segments = segments.len() / 6;
    let reach = 50.0;
    let n_tris = triangles.len() / 3;

    let frame = |op: u32, flags: u32, body: &[u8]| {
        let mut r = b"CAMKERN1".to_vec();
        for v in [op, 0, flags, 0] {
            r.extend_from_slice(&v.to_le_bytes());
        }
        r.extend_from_slice(body);
        r
    };
    let values = |reply: &[u8]| -> Vec<f64> {
        assert_eq!(&reply[..12], b"CAMKOUT1\0\0\0\0", "error reply");
        let rows = u64::from_le_bytes(reply[20..28].try_into().unwrap());
        assert_eq!(rows, 6);
        reply[28..]
            .chunks_exact(8)
            .map(|c| f64::from_le_bytes(c.try_into().unwrap()))
            .collect()
    };
    let is_error = |reply: &[u8]| u32::from_le_bytes(reply[8..12].try_into().unwrap()) == 1;
    let mut store = Vec::new();
    for n in [
        5,
        6,
        points.len() / 3,
        n_tris,
        numbers.len(),
        12,
        curve_numbers.len(),
    ] {
        store.extend_from_slice(&(n as u64).to_le_bytes());
    }
    put(&mut store, &[tolerance]);
    for v in &shapes {
        store.extend_from_slice(&v.to_le_bytes());
    }
    put(&mut store, &numbers);
    for v in &curve_shapes {
        store.extend_from_slice(&v.to_le_bytes());
    }
    put(&mut store, &curve_numbers);
    put(&mut store, &points);
    for v in triangles.iter().chain(&faces) {
        store.extend_from_slice(&v.to_le_bytes());
    }
    let store = frame(31, 0, &store);
    let ask = |key: u64, flags: u32, reach: f64, segments: &[f64]| {
        let mut body = Vec::new();
        for n in [key, (segments.len() / 6) as u64] {
            body.extend_from_slice(&n.to_le_bytes());
        }
        put(&mut body, &[reach]);
        put(&mut body, segments);
        frame(32, flags, &body)
    };

    let mut server = service::Server::default();
    assert!(
        is_error(&server.answer(&ask(5, 0, reach, &segments))),
        "nothing stored yet"
    );
    assert!(
        is_error(&service::answer(&ask(5, 0, reach, &segments))),
        "needs the server mode"
    );
    let stored = server.answer(&store);
    assert_eq!(&stored[..12], b"CAMKOUT1\0\0\0\0");
    let call = |solid: i32, reach: f64, segments: &[f64], out: &mut [f64]| unsafe {
        ffi::cam_kernel_segment_distance(
            shapes.as_ptr(),
            6,
            numbers.as_ptr(),
            numbers.len(),
            curve_shapes.as_ptr(),
            12,
            curve_numbers.as_ptr(),
            curve_numbers.len(),
            points.as_ptr(),
            points.len() / 3,
            triangles.as_ptr(),
            faces.as_ptr(),
            n_tris,
            tolerance,
            segments.as_ptr(),
            segments.len() / 6,
            reach,
            solid,
            out.as_mut_ptr(),
            0,
        )
    };
    let close = |got: &[f64], want: &[f64]| {
        got.len() == want.len() && got.iter().zip(want).all(|(a, b)| (a - b).abs() < 1e-9)
    };
    for (flags, solid) in [(0, 1), (1, 0)] {
        let wire = values(&server.answer(&ask(5, flags, reach, &segments)));
        assert_eq!(wire.len(), n_segments * 6);
        let mut out = vec![0.0; n_segments * 6];
        assert_eq!(call(solid, reach, &segments, &mut out), ffi::CAM_KERNEL_OK);
        for (a, b) in wire.iter().zip(&out) {
            assert!(a == b || (a.is_nan() && b.is_nan()), "{wire:?} vs {out:?}");
        }
        let row = |k: usize| out[k * 6..(k + 1) * 6].to_vec();
        assert!(
            close(&row(0), &[0.0, 2.0, 1.0, 7.0, 6.0, 10.0]),
            "{:?}",
            row(0)
        );
        if solid == 1 {
            assert_eq!(row(1)[..2], [4.0, 0.0], "{:?}", row(1));
            assert!(row(1)[2].is_nan());
        } else {
            // Asked without its inside, the same segment is 4 above the bottom at its end.
            assert!(
                close(&row(1), &[0.0, 4.0, 1.0, 8.0, 6.0, 0.0]),
                "{:?}",
                row(1)
            );
        }
        assert!(
            close(&row(2), &[0.0, 0.0, 0.5, 5.0, 5.0, 10.0]),
            "{:?}",
            row(2)
        );
        let d = 2.0 * 2.0_f64.sqrt();
        assert!(
            close(&row(3), &[0.0, d, 0.0, 30.0, 10.0, 10.0]),
            "{:?}",
            row(3)
        );
        assert_eq!(row(4)[..2], [2.0, f64::INFINITY]);
        assert!(
            close(&row(5), &[0.0, 3.0, 0.0, 5.0, 5.0, 10.0]),
            "{:?}",
            row(5)
        );
    }

    // Broken requests: an error, by both ways in.
    let mut out = vec![0.0; n_segments * 6];
    let mut bad = segments.clone();
    bad[7] = f64::NAN;
    assert!(is_error(&server.answer(&ask(5, 0, reach, &bad))));
    assert_eq!(call(1, reach, &bad, &mut out), ffi::CAM_KERNEL_BAD_ARGUMENT);
    assert!(is_error(&server.answer(&ask(5, 0, -1.0, &segments))));
    assert_eq!(
        call(1, -1.0, &segments, &mut out),
        ffi::CAM_KERNEL_BAD_ARGUMENT
    );
    assert!(is_error(&server.answer(&ask(5, 0, f64::NAN, &segments))));
    assert!(is_error(&server.answer(&ask(6, 0, reach, &segments))));
    assert!(is_error(&server.answer(&ask(5, 2, reach, &segments))));
    let whole = ask(5, 0, reach, &segments);
    assert!(is_error(&server.answer(&whole[..whole.len() - 8])));
    // No segments: an empty answer; an infinite reach is fine.
    assert_eq!(values(&server.answer(&ask(5, 0, reach, &[]))).len(), 0);
    let wire = values(&server.answer(&ask(5, 0, f64::INFINITY, &segments)));
    assert_eq!(wire[4 * 6], 0.0);
    assert!((wire[4 * 6 + 1] - 290.0).abs() < 1e-9);
}

/// The cases of a real part where op 32 once called a distance sure that was too large
/// (the closest point lay just inside a face, the answer named the edge beside it). Needs
/// the directory with `teil_op31.bin` (a whole op 31 request) and `faelle.txt` (per line a
/// segment, then after `|` what was answered then, then the smallest of 65 point answers):
/// `CAM_KERNEL_SEGMENT_CASES=<dir> cargo test --release --test ffi real_part -- --ignored --nocapture`.
#[test]
#[ignore]
fn real_part_segments_are_not_above_their_points() {
    let Ok(dir) = std::env::var("CAM_KERNEL_SEGMENT_CASES") else {
        println!("CAM_KERNEL_SEGMENT_CASES is not set: nothing checked");
        return;
    };
    let store = std::fs::read(format!("{dir}/teil_op31.bin")).unwrap();
    let text = std::fs::read_to_string(format!("{dir}/faelle.txt")).unwrap();
    let key: u64 = text
        .lines()
        .next()
        .and_then(|l| l.split_whitespace().nth(2))
        .and_then(|k| k.parse().ok())
        .expect("the first line names the key");
    let mut segments: Vec<f64> = Vec::new();
    let mut wanted: Vec<f64> = Vec::new();
    for line in text.lines().skip(1).filter(|l| !l.trim().is_empty()) {
        let parts: Vec<Vec<f64>> = line
            .split('|')
            .map(|p| p.split_whitespace().map(|v| v.parse().unwrap()).collect())
            .collect();
        segments.extend(&parts[0]);
        wanted.push(parts[2][0]);
    }
    let frame = |op: u32, body: &[u8]| {
        let mut r = b"CAMKERN1".to_vec();
        for v in [op, 0, 0, 0] {
            r.extend_from_slice(&v.to_le_bytes());
        }
        r.extend_from_slice(body);
        r
    };
    let values = |reply: &[u8]| -> Vec<f64> {
        assert_eq!(&reply[..12], b"CAMKOUT1\0\0\0\0", "error reply");
        reply[28..]
            .chunks_exact(8)
            .map(|c| f64::from_le_bytes(c.try_into().unwrap()))
            .collect()
    };
    let ask = |op: u32, numbers: &[f64], each: usize| {
        let mut body = Vec::new();
        for n in [key, (numbers.len() / each) as u64] {
            body.extend_from_slice(&n.to_le_bytes());
        }
        put(&mut body, &[f64::INFINITY]);
        put(&mut body, numbers);
        frame(op, &body)
    };
    let mut server = service::Server::default();
    println!("stored: {:?}", values(&server.answer(&store)));
    let answers = values(&server.answer(&ask(32, &segments, 6)));
    let ends = values(&server.answer(&ask(30, &segments, 3)));
    let (mut right, mut lower, mut undecided) = (0, 0, 0);
    for (k, want) in wanted.iter().enumerate() {
        let row = &answers[k * 6..(k + 1) * 6];
        // Whatever the point search vouches for at the two ends bounds the answer.
        for end in 0..2 {
            let foot = &ends[(2 * k + end) * 11..(2 * k + end + 1) * 11];
            if row[0] == 0.0 && (foot[0] == 0.0 || foot[0] == 3.0) {
                assert!(
                    row[1] <= foot[1] + 1e-9,
                    "case {k}: {row:?} vs end {foot:?}"
                );
            }
        }
        if row[0] == 0.0 {
            // The list holds the least of the point answers at 65 places; where the
            // point search is undecided at the closest place, the segment may be lower.
            assert!(row[1] <= want + 1e-9, "case {k}: {row:?} vs {want}");
            if row[1] < want - 1e-9 {
                lower += 1;
            }
            right += 1;
        } else {
            assert_eq!(row[0], 1.0, "case {k}: {row:?}");
            undecided += 1;
        }
    }
    println!(
        "{} cases: {right} right ({lower} of them below the list), {undecided} undecided",
        wanted.len()
    );
}

/// One request of op 33 and the same job for the C function: a pocket with an island in a
/// block, and beside it a slot that is open at one end.
fn adaptive_case() -> (Vec<u64>, Vec<f64>, [f64; 7]) {
    let polygons: [&[[f64; 2]]; 4] = [
        &[[-10.0, -10.0], [90.0, -10.0], [90.0, 40.0], [-10.0, 40.0]],
        &[[0.0, 0.0], [40.0, 0.0], [40.0, 30.0], [0.0, 30.0]],
        &[[15.0, 10.0], [25.0, 10.0], [25.0, 20.0], [15.0, 20.0]],
        &[[60.0, 5.0], [100.0, 5.0], [100.0, 15.0], [60.0, 15.0]],
    ];
    let counts = polygons.iter().map(|p| p.len() as u64).collect();
    let points = polygons
        .iter()
        .flat_map(|p| p.iter().flatten().copied())
        .collect();
    // diameter, step-over, tolerance, helix, smallest helix, stock to leave, keep-down ratio
    (counts, points, [6.0, 0.2, 0.1, 4.0, 4.0, 0.0, 3.0])
}

fn adaptive_body(counts: &[u64], points: &[f64], numbers: &[f64; 7], op_type: u64) -> Vec<u8> {
    let mut body = Vec::new();
    for n in [
        1,
        counts.len() as u64 - 1,
        0,
        points.len() as u64 / 2,
        op_type,
    ] {
        body.extend_from_slice(&n.to_le_bytes());
    }
    put(&mut body, numbers);
    for c in counts {
        body.extend_from_slice(&c.to_le_bytes());
    }
    put(&mut body, points);
    body
}

#[allow(clippy::too_many_arguments)]
fn adaptive_c(
    counts: &[u64],
    points: &[f64],
    n: &[f64; 7],
    op_type: u32,
    out: &mut [f64],
    count: &mut usize,
) -> i32 {
    unsafe {
        ffi::cam_kernel_adaptive_clearing(
            counts.as_ptr(),
            1,
            counts.len() - 1,
            0,
            points.as_ptr(),
            points.len() / 2,
            op_type,
            n[0],
            n[1],
            n[2],
            n[3],
            n[4],
            n[5],
            n[6],
            0,
            1,
            0,
            out.as_mut_ptr(),
            out.len(),
            count,
        )
    }
}

#[test]
fn adaptive_clearing_matches_the_program() {
    let (counts, points, numbers) = adaptive_case();
    let expected = request(33, 2, &adaptive_body(&counts, &points, &numbers, 0));
    // two regions, each with pieces; the row adds up
    assert_eq!(expected[0], 2.0);
    let mut at = 1;
    for _ in 0..2 {
        let pieces = expected[at + 7] as usize;
        assert!(pieces > 0);
        at += 8;
        for _ in 0..pieces {
            assert!([0.0, 1.0, 2.0].contains(&expected[at]));
            at += 2 + 2 * expected[at + 1] as usize;
        }
    }
    assert_eq!(at, expected.len());
    // the same request again: the same bytes
    assert_eq!(
        expected.iter().map(|v| v.to_bits()).collect::<Vec<_>>(),
        request(33, 2, &adaptive_body(&counts, &points, &numbers, 0))
            .iter()
            .map(|v| v.to_bits())
            .collect::<Vec<_>>()
    );

    // too small a buffer: only the length comes back, nothing is written
    let mut small = [7.0; 4];
    let mut count = 0usize;
    assert_eq!(
        adaptive_c(&counts, &points, &numbers, 0, &mut small, &mut count),
        ffi::CAM_KERNEL_OK
    );
    assert_eq!(count, expected.len());
    assert_eq!(small, [7.0; 4]);
    let mut out = vec![0.0; count];
    assert_eq!(
        adaptive_c(&counts, &points, &numbers, 0, &mut out, &mut count),
        ffi::CAM_KERNEL_OK
    );
    assert_eq!(count, expected.len());
    for (a, b) in out.iter().zip(&expected) {
        assert_eq!(a.to_bits(), b.to_bits());
    }
}

#[test]
fn adaptive_clearing_refuses_what_it_does_not_compute() {
    let (counts, points, numbers) = adaptive_case();
    let answer = |body: &[u8], flags: u32| -> String {
        let mut r = b"CAMKERN1".to_vec();
        for v in [33u32, 0, flags, 0] {
            r.extend_from_slice(&v.to_le_bytes());
        }
        r.extend_from_slice(body);
        let reply = service::answer(&r);
        assert_eq!(
            u32::from_le_bytes(reply[8..12].try_into().unwrap()),
            1,
            "no error reply"
        );
        String::from_utf8_lossy(&reply[12..]).into_owned()
    };
    // the original's other modes
    for op_type in 1..=4 {
        assert!(
            answer(&adaptive_body(&counts, &points, &numbers, op_type), 2)
                .contains("clearing inside")
        );
    }
    // unknown flags, a cut-off request, counts that do not add up, numbers out of range
    let good = adaptive_body(&counts, &points, &numbers, 0);
    answer(&good, 4);
    answer(&good[..good.len() - 8], 2);
    answer(&good[..40], 2);
    let mut wrong = counts.clone();
    wrong[1] += 1;
    answer(&adaptive_body(&wrong, &points, &numbers, 0), 2);
    for (index, value) in [
        (0, 0.0),
        (0, f64::NAN),
        (1, 0.0),
        (1, 1.5),
        (2, -1.0),
        (3, f64::INFINITY),
        (5, -0.1),
        (6, -1.0),
    ] {
        let mut bad = numbers;
        bad[index] = value;
        answer(&adaptive_body(&counts, &points, &bad, 0), 2);
        let mut count = 0usize;
        let mut out = [0.0; 4];
        assert_eq!(
            adaptive_c(&counts, &points, &bad, 0, &mut out, &mut count),
            ffi::CAM_KERNEL_BAD_ARGUMENT
        );
    }
    let mut bad_points = points.clone();
    bad_points[5] = f64::NAN;
    answer(&adaptive_body(&counts, &bad_points, &numbers, 0), 2);
    // the C function: another mode, a null pointer
    let mut count = 0usize;
    let mut out = [0.0; 4];
    assert_eq!(
        adaptive_c(&counts, &points, &numbers, 1, &mut out, &mut count),
        ffi::CAM_KERNEL_BAD_ARGUMENT
    );
    let status = unsafe {
        ffi::cam_kernel_adaptive_clearing(
            counts.as_ptr(),
            1,
            3,
            0,
            points.as_ptr(),
            points.len() / 2,
            0,
            6.0,
            0.2,
            0.1,
            4.0,
            4.0,
            0.0,
            3.0,
            0,
            1,
            0,
            out.as_mut_ptr(),
            4,
            std::ptr::null_mut(),
        )
    };
    assert_eq!(status, ffi::CAM_KERNEL_BAD_ARGUMENT);
}

/// A torus end mill: flat to 2 mm, then a corner of 1 mm.
const TORUS: [f64; 16] = [
    0.0, 0.0, 2.0, 0.0, 0.0, 0.0, 0.0, 0.0, //
    2.0, 2.0, 3.0, 0.0, 1.0, 2.0, 1.0, 1.0,
];

#[test]
fn bar_rest_and_lowest_tip_match_the_program() {
    let (na, nphi) = (24usize, 180usize);
    let mut path: Vec<f64> = (0..300)
        .flat_map(|k| {
            let t = k as f64 * 0.11;
            [t * 0.25, 9.0 + (t * 1.7).sin(), t, 0.8 * t.cos()]
        })
        .collect();
    path[4 * 150] = f64::NAN; // a gap
    let mut body = Vec::new();
    for v in [na, nphi, path.len() / 4, 2] {
        body.extend_from_slice(&(v as u64).to_le_bytes());
    }
    put(&mut body, &[12.0, 0.0, 0.5, 0.4]);
    put(&mut body, &path);
    put(&mut body, &TORUS);
    let wire = request(36, 0, &body);
    let mut rest = vec![0.0; na * nphi];
    let status = unsafe {
        ffi::cam_kernel_bar_rest(
            na,
            nphi,
            12.0,
            0.0,
            0.5,
            0.4,
            path.as_ptr(),
            path.len() / 4,
            TORUS.as_ptr(),
            2,
            0,
            rest.as_mut_ptr(),
        )
    };
    assert_eq!(status, ffi::CAM_KERNEL_OK);
    assert_eq!(wire, rest);
    let cut = rest.iter().filter(|&&r| r < 12.0).count();
    assert!(cut > 1000 && cut < na * nphi, "{cut} cells cut");

    let dphi = 2f64.to_radians();
    let mut body = Vec::new();
    for v in [na, nphi, 12, 2] {
        body.extend_from_slice(&(v as u64).to_le_bytes());
    }
    put(&mut body, &[0.5, dphi]);
    put(&mut body, &rest);
    put(&mut body, &TORUS);
    let wire = request(38, 0, &body);
    let mut tips = vec![0.0; na * nphi];
    let mut call = |da: f64| unsafe {
        ffi::cam_kernel_bar_lowest_tip(
            na,
            nphi,
            da,
            dphi,
            12,
            rest.as_ptr(),
            TORUS.as_ptr(),
            2,
            0,
            tips.as_mut_ptr(),
        )
    };
    assert_eq!(call(f64::NAN), ffi::CAM_KERNEL_BAD_ARGUMENT);
    assert_eq!(call(0.5), ffi::CAM_KERNEL_OK);
    assert_eq!(wire, tips);
    // The tip never goes below what stands right under it.
    assert!(tips.iter().zip(&rest).all(|(t, r)| t >= r && *t <= 12.0));
}

#[test]
fn cross_axis_chain_matches_the_program() {
    let n = 400usize;
    let psi: Vec<f64> = (0..n).map(|k| k as f64 * 0.9).collect();
    let normal: Vec<f64> = psi.iter().map(|p| p.to_radians()).collect();
    let x: Vec<f64> = normal.iter().map(|w| 15.0 + (3.0 * w).sin()).collect();
    let q: Vec<f64> = normal.iter().map(|w| 0.7 * (2.0 * w).cos()).collect();
    let fixed = [0u64, 77, n as u64 - 1];
    let limits = [3.0, 0.002, 0.001, 0.5];
    let mut body = Vec::new();
    for v in [n as u64, 3, 60] {
        body.extend_from_slice(&v.to_le_bytes());
    }
    put(&mut body, &limits);
    for row in [&x, &q, &psi, &normal] {
        put(&mut body, row);
    }
    for v in fixed {
        body.extend_from_slice(&v.to_le_bytes());
    }
    let wire: Vec<usize> = request(37, 0, &body).iter().map(|&v| v as usize).collect();

    let mut keep = vec![9u8; n];
    let mut call = |most: usize| unsafe {
        ffi::cam_kernel_cross_axis_chain(
            n,
            x.as_ptr(),
            q.as_ptr(),
            psi.as_ptr(),
            normal.as_ptr(),
            fixed.as_ptr(),
            3,
            limits.as_ptr(),
            most,
            0,
            keep.as_mut_ptr(),
        )
    };
    assert_eq!(call(0), ffi::CAM_KERNEL_BAD_ARGUMENT);
    assert_eq!(call(60), ffi::CAM_KERNEL_OK);
    let staying: Vec<usize> = (0..n).filter(|&k| keep[k] == 1).collect();
    assert_eq!(wire, staying);
    assert!(staying.contains(&77) && staying.len() > 20 && staying.len() < n / 2);
}
