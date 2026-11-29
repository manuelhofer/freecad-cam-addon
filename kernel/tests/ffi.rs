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
