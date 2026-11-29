//! Wire format between the addon and the worker. Everything is little-endian.
//!
//! Request:
//! ```text
//! magic      8 bytes  "CAMKERN1"
//! op         u32      1 = drop cutter
//! threads    u32      0 = all cores
//! along_x    u32      1 = lines run along x (v is y), 0 = along y (v is x)
//! reserved   u32
//! n_points   u64
//! n_tris     u64
//! n_rows     u64      number of lines (v values)
//! count      u64      number of stations along each line
//! n_segments u64      pieces of the tool profile
//! u0         f64      first station along the line
//! step       f64      distance between stations
//! points     f64 × 3 × n_points   (x, y, z)
//! triangles  u32 × 3 × n_tris     (point indices)
//! rows       f64 × n_rows         (v of each line)
//! segments   f64 × 8 × n_segments (kind, rho_from, rho_to, z_from, z_to,
//!                                  centre_rho, centre_z, radius)
//! ```
//! Reply:
//! ```text
//! magic   8 bytes "CAMKOUT1"
//! status  u32     0 = result, 1 = error
//! -- status 0 --
//! count   u64
//! rows    u64
//! heights f64 × count × rows   heights[k * rows + j]; -inf = the tool touches nothing
//! -- status 1 --
//! length  u64
//! message UTF-8
//! ```

use crate::profile::{Profile, Segment};

pub const MAGIC_IN: &[u8; 8] = b"CAMKERN1";
pub const MAGIC_OUT: &[u8; 8] = b"CAMKOUT1";
const OP_DROPCUTTER: u32 = 1;

pub struct DropCutterJob {
    pub threads: u32,
    pub along_x: bool,
    pub points: Vec<[f64; 3]>,
    pub triangles: Vec<[u32; 3]>,
    pub rows: Vec<f64>,
    pub count: usize,
    pub u0: f64,
    pub step: f64,
    pub profile: Profile,
}

pub enum Request {
    DropCutter(DropCutterJob),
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
    fn u32s(&mut self, n: usize) -> Result<Vec<u32>, String> {
        let bytes = self.take(n.checked_mul(4).ok_or("request too large")?)?;
        Ok(bytes
            .chunks_exact(4)
            .map(|c| u32::from_le_bytes(c.try_into().unwrap()))
            .collect())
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
        let along_x = r.u32()? != 0;
        let _reserved = r.u32()?;
        if op != OP_DROPCUTTER {
            return Err(format!("unknown operation {op}"));
        }
        let n_points = r.u64()? as usize;
        let n_tris = r.u64()? as usize;
        let n_rows = r.u64()? as usize;
        let count = r.u64()? as usize;
        let n_segments = r.u64()? as usize;
        let u0 = r.f64()?;
        let step = r.f64()?;
        let flat = r.f64s(n_points.checked_mul(3).ok_or("request too large")?)?;
        let points: Vec<[f64; 3]> = flat.chunks_exact(3).map(|c| [c[0], c[1], c[2]]).collect();
        let flat = r.u32s(n_tris.checked_mul(3).ok_or("request too large")?)?;
        let triangles: Vec<[u32; 3]> = flat.chunks_exact(3).map(|c| [c[0], c[1], c[2]]).collect();
        if let Some(bad) = triangles.iter().flatten().find(|&&i| i as usize >= n_points) {
            return Err(format!("triangle refers to point {bad}, but there are {n_points}"));
        }
        let rows = r.f64s(n_rows)?;
        let flat = r.f64s(n_segments.checked_mul(8).ok_or("request too large")?)?;
        let segments: Vec<Segment> = flat
            .chunks_exact(8)
            .map(Segment::from_wire)
            .collect::<Result<_, _>>()?;
        let profile = Profile::new(segments)?;
        if !(step > 0.0) || !u0.is_finite() {
            return Err("step must be positive and u0 finite".into());
        }
        Ok(Request::DropCutter(DropCutterJob {
            threads,
            along_x,
            points,
            triangles,
            rows,
            count,
            u0,
            step,
            profile,
        }))
    }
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
