//! Points and normals of one B-spline surface at many parameter pairs.
//!
//! Flowline finishing drives along the parameter lines of a face and asks for point and normal
//! every half millimetre. Asked one by one, OpenCascade sets the surface up anew each time
//! (20 µs per place, a million places on a face of 160 × 110 mm).
//!
//! **In words:** evaluate the surface (`nurbs.rs`) and its two tangents `S_u`, `S_v` at every
//! pair; the normal is `S_u × S_v` scaled to length 1. Where one tangent vanishes against the
//! other (the pole of a dome) or they run along each other, their product says nothing: three
//! NaN, the caller asks elsewhere. At a pole the tangent is not 0 but rounding noise of any
//! direction, so it is measured as a way across the whole surface, not on its own. The side of
//! the normal is that of the surface; a face that uses the surface the other way round turns it
//! over itself.

use crate::nurbs::{Eval, Surface};
use rayon::prelude::*;

/// Most pairs in one request (0.8 GB of answers would follow from more).
pub const MAX_PAIRS: usize = 1 << 24;
/// Pairs one thread takes at a time; fewer than two of these wake no thread.
const BLOCK: usize = 2048;
/// No normal when the sine of the angle between the tangents is below this.
const FLAT_TANGENTS: f64 = 1e-9;

/// A tangent this much shorter than the other (each times its range of the parameter) is none.
const NO_TANGENT: f64 = 1e-7;
/// Neither is one, times its range, below this share of the coordinates: only rounding is left.
const ROUNDING: f64 = 1e-12;

/// Point and unit normal at (u, v); `ranges`: how far u and v run on the surface.
fn point_and_normal(surface: &Surface, ranges: [f64; 2], u: f64, v: f64) -> [f64; 6] {
    let Eval { s, su, sv, .. } = surface.eval(u, v);
    let n = [
        su[1] * sv[2] - su[2] * sv[1],
        su[2] * sv[0] - su[0] * sv[2],
        su[0] * sv[1] - su[1] * sv[0],
    ];
    let length = |a: [f64; 3]| (a[0] * a[0] + a[1] * a[1] + a[2] * a[2]).sqrt();
    let size = length(n);
    let (along_u, along_v) = (length(su) * ranges[0], length(sv) * ranges[1]);
    let (short, long) = (along_u.min(along_v), along_u.max(along_v));
    let sound = short > NO_TANGENT * long
        && long > ROUNDING * length(s)
        && size > FLAT_TANGENTS * length(su) * length(sv);
    if !sound {
        return [s[0], s[1], s[2], f64::NAN, f64::NAN, f64::NAN];
    }
    [s[0], s[1], s[2], n[0] / size, n[1] / size, n[2] / size]
}

/// One row (x, y, z, normal x, y, z) per pair, in order.
pub fn run(surface: &Surface, pairs: &[[f64; 2]]) -> Result<Vec<f64>, String> {
    if pairs.len() > MAX_PAIRS {
        return Err("too many places in one request".into());
    }
    let [u0, u1, v0, v1] = surface.domain();
    let ranges = [u1 - u0, v1 - v0];
    let slack = [1e-9 * (u1 - u0), 1e-9 * (v1 - v0)];
    let inside = |&[u, v]: &[f64; 2]| {
        u >= u0 - slack[0] && u <= u1 + slack[0] && v >= v0 - slack[1] && v <= v1 + slack[1]
    };
    if !pairs.iter().all(inside) {
        return Err("a place lies outside the surface".into());
    }
    let mut rows = vec![0.0; pairs.len() * 6];
    let fill = |(rows, pairs): (&mut [f64], &[[f64; 2]])| {
        for (row, &[u, v]) in rows.chunks_exact_mut(6).zip(pairs) {
            row.copy_from_slice(&point_and_normal(surface, ranges, u, v));
        }
    };
    if pairs.len() < 2 * BLOCK {
        fill((&mut rows, pairs));
    } else {
        rows.par_chunks_mut(6 * BLOCK)
            .zip(pairs.par_chunks(BLOCK))
            .for_each(fill);
    }
    Ok(rows)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// z = x · y over (0, 0) to (4, 2): the normal is (−y, −x, 1) / length.
    fn saddle() -> Surface {
        let (knots_u, knots_v) = (vec![0.0, 0.0, 4.0, 4.0], vec![0.0, 0.0, 2.0, 2.0]);
        let poles = [
            [0.0, 0.0, 0.0],
            [0.0, 2.0, 0.0],
            [4.0, 0.0, 0.0],
            [4.0, 2.0, 8.0],
        ];
        Surface::new(
            1,
            1,
            2,
            2,
            knots_u,
            knots_v,
            &poles,
            &[1.0; 4],
            [0.0, 4.0, 0.0, 2.0],
        )
        .unwrap()
    }

    #[test]
    fn a_saddle() {
        let pairs: Vec<[f64; 2]> = (0..9000)
            .map(|k| [(k % 97) as f64 / 24.0, (k % 89) as f64 / 44.0])
            .collect();
        let rows = run(&saddle(), &pairs).unwrap();
        for (row, [x, y]) in rows.chunks(6).zip(&pairs) {
            let size = (x * x + y * y + 1.0).sqrt();
            let want = [*x, *y, x * y, -y / size, -x / size, 1.0 / size];
            assert!(row.iter().zip(want).all(|(a, b)| (a - b).abs() < 1e-14));
        }
        // Few at a time, on one thread: the same bits.
        let few: Vec<f64> = pairs
            .chunks(700)
            .flat_map(|p| run(&saddle(), p).unwrap())
            .collect();
        assert_eq!(rows, few);
    }

    #[test]
    fn a_pole_has_no_normal() {
        let mut poles = [[0.0; 3]; 4];
        poles[1] = [0.0, 1.0, 0.0];
        poles[3] = [1.0, 0.0, 0.0];
        let k = vec![0.0, 0.0, 1.0, 1.0];
        let fan = |poles: &[[f64; 3]]| {
            let (k, domain) = (k.clone(), [0.0, 1.0, 0.0, 1.0]);
            Surface::new(1, 1, 2, 2, k.clone(), k, poles, &[1.0; 4], domain).unwrap()
        };
        let rows = run(&fan(&poles), &[[0.5, 0.0], [0.5, 0.5]]).unwrap();
        assert!(rows[..3] == [0.0; 3] && rows[3..6].iter().all(|v| v.is_nan()));
        assert!((rows[11] - 1.0).abs() < 1e-15);
        // Not quite 0 there, as after rounding: still none.
        poles[2] = [0.0, 0.0, 1e-15];
        let rows = run(&fan(&poles), &[[0.5, 0.0], [0.5, 1e-3]]).unwrap();
        assert!(rows[3..6].iter().all(|v| v.is_nan()) && rows[9..].iter().all(|v| v.is_finite()));
    }

    #[test]
    fn outside_and_not_finite_are_refused() {
        for bad in [
            [f64::NAN, 0.0],
            [5.0, 0.0],
            [0.0, -0.1],
            [f64::INFINITY, 0.0],
        ] {
            assert!(run(&saddle(), &[[1.0, 1.0], bad]).is_err());
        }
        assert_eq!(run(&saddle(), &[]).unwrap().len(), 0);
    }
}
