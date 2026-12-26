//! Which moves of a path run through air? The addon lets the tool go faster there
//! (`freiwege._abfahren`): every block of the path is judged against the stock that the blocks
//! before it left, then it cuts its own part away.
//!
//! The stock and the finished part are height fields on the same grid. A block comes as a row
//! of straight chords. For a chord from `a` to `b` with its tip at height `z` (the lower end)
//! the question is the addon's `_frei`: is there no cell, at most `width` away from the chord
//! (seen from above), that stands more than `level` above `z`? A cell that stands no higher
//! than the finished part there (plus `level`) is not stock but a finished wall; it counts
//! only within `width − margin + one cell`, where the wall may hide an allowance thinner than
//! the grid.
//!
//! In Python every block was one question to this program (cut, op 10) and one answered with
//! numpy in between – 123 000 of each for one clearing of a plate. Here a whole run of blocks
//! is one request. One thread: every block depends on the ones before it.
//!
//! **The same answer as Python, not nearly the same.** A chord that tips from "free" to "not
//! free" changes the feed of a block in the program. All steps are `+ − × ÷` on the same
//! doubles in the same order, so the numbers are the same – except the distance, for which
//! Python calls numpy's `hypot`: its last bit depends on the C library. So this module
//! decides only where every sound `hypot` gives the same answer: a distance within
//! `MARGIN` (relative) of the limit counts only when it is exact (`simplify::exact_length`:
//! along an axis, 3-4-5 on a grid – paths on a grid do sit exactly at the limit). If a chord
//! hangs on anything else, the run ends before its block, and the caller judges that one
//! block itself.

use crate::profile::Profile;
use crate::simplify::exact_length;
use crate::stock::{check_substeps, substeps_of, HeightField, Move};

/// Distances this close to the limit (relative) are not decided unless they are exact. Two
/// neighbouring doubles are 1.1e-16 to 2.2e-16 apart; a sound `hypot` is off by one or two.
const MARGIN: f64 = 1e-14;

/// So many cells the questions of one request may look at, summed up before it starts.
pub const MAX_LOOKS: f64 = 1e11;

/// One question: chord ends as seen from above, height of the tip, how far around must be free.
#[derive(Clone, Copy)]
pub struct Question {
    pub from: [f64; 2],
    pub to: [f64; 2],
    pub z: f64,
    /// Negative: nothing is asked for this chord (the answer is "not free").
    pub width: f64,
}

pub struct Limits {
    /// So much higher than the tip must a cell stand to count.
    pub level: f64,
    /// How far `width` goes beyond the radius of the tool.
    pub margin: f64,
    pub substep: f64,
}

/// What a run did.
pub struct Run {
    /// Blocks judged and cut; fewer than asked when a question could not be decided.
    pub blocks: usize,
    /// Per chord of these blocks: free?
    pub free: Vec<bool>,
    /// Rows i0..i1 and columns j0..j1 of the field that may have changed.
    pub window: (usize, usize, usize, usize),
}

#[derive(PartialEq, Clone, Copy, Debug)]
enum Verdict {
    Free,
    Blocked,
    /// Python's answer depends on the last bit of a distance.
    Undecided,
}

/// Judges and cuts block after block. `chords[k]` and `questions[k]` belong together;
/// `ends[b]` is the number of chords up to and including block `b`. An error leaves the field
/// untouched.
pub fn run(
    stock: &mut HeightField,
    part: Option<&HeightField>,
    chords: &[Move],
    questions: &[Question],
    ends: &[usize],
    profile: &Profile,
    limits: &Limits,
) -> Result<Run, String> {
    check(stock, part, chords, questions, ends, limits)?;
    let mut done = Run {
        blocks: 0,
        free: Vec::with_capacity(chords.len()),
        window: (0, 0, 0, 0),
    };
    let mut first = 0;
    'blocks: for &end in ends {
        for q in &questions[first..end] {
            match judge(stock, part, q, limits) {
                Verdict::Undecided => {
                    done.free.truncate(first);
                    break 'blocks;
                }
                verdict => done.free.push(verdict == Verdict::Free),
            }
        }
        let w = stock.cut_window(&chords[first..end], profile, limits.substep)?;
        done.window = join(done.window, w);
        done.blocks += 1;
        first = end;
    }
    Ok(done)
}

fn check(
    stock: &HeightField,
    part: Option<&HeightField>,
    chords: &[Move],
    questions: &[Question],
    ends: &[usize],
    limits: &Limits,
) -> Result<(), String> {
    if chords.len() != questions.len()
        || ends.last().copied().unwrap_or(0) != chords.len()
        || ends.windows(2).any(|w| w[0] > w[1])
    {
        return Err("chords, questions and blocks do not match".into());
    }
    if part.is_some_and(|p| p.x != stock.x || p.y != stock.y) {
        return Err("stock and part do not share a grid".into());
    }
    if stock.x.len() < 2 || stock.y.len() < 2 {
        return Err("the field needs two cells each way".into());
    }
    if ![limits.level, limits.margin].iter().all(|v| v.is_finite()) || !(limits.substep > 0.0) {
        return Err("limits must be finite, substep positive".into());
    }
    if questions.iter().any(|q| {
        ![q.from[0], q.from[1], q.to[0], q.to[1], q.z, q.width]
            .iter()
            .all(|v| v.is_finite())
    }) {
        return Err("a question is not finite".into());
    }
    check_substeps(
        chords
            .iter()
            .map(|m| substeps_of(m.length(), limits.substep)),
    )?;
    let looks: f64 = questions
        .iter()
        .filter(|q| q.width >= 0.0)
        .map(|q| {
            let (i, j) = cells(stock, q);
            i.len() as f64 * j.len() as f64
        })
        .sum();
    if looks > MAX_LOOKS {
        return Err(format!("too many cells to look at ({looks:.3e})"));
    }
    Ok(())
}

/// Rows and columns inside the box of the chord, widened by `width` – both ends count.
fn cells(field: &HeightField, q: &Question) -> (std::ops::Range<usize>, std::ops::Range<usize>) {
    let along = |axis: &[f64], a: f64, b: f64| {
        let (low, high) = (a.min(b) - q.width, a.max(b) + q.width);
        let from = axis.partition_point(|&v| v < low);
        from..axis.partition_point(|&v| v <= high).max(from)
    };
    (
        along(&field.x, q.from[0], q.to[0]),
        along(&field.y, q.from[1], q.to[1]),
    )
}

fn judge(
    stock: &HeightField,
    part: Option<&HeightField>,
    q: &Question,
    limits: &Limits,
) -> Verdict {
    if q.width < 0.0 {
        return Verdict::Blocked;
    }
    let (rows, columns) = cells(stock, q);
    if rows.is_empty() || columns.is_empty() {
        return Verdict::Free; // beside the stock
    }
    let n_y = stock.y.len();
    let (dx, dy) = (q.to[0] - q.from[0], q.to[1] - q.from[1]);
    let length2 = dx * dx + dy * dy;
    let high = q.z + limits.level;
    let near = (q.width - limits.margin).max(0.0) + (stock.x[1] - stock.x[0]);
    let ys = &stock.y[columns.clone()];
    let mut undecided = false;
    for i in rows {
        let line = i * n_y + columns.start..i * n_y + columns.end;
        let heights = &stock.heights[line.clone()];
        // Most rows hold nothing above the tip: seen without a branch per cell.
        if heights.iter().fold(false, |any, &h| any | (h > high)) {
            let walls = part.map(|p| &p.heights[line]);
            let gx = stock.x[i];
            for (j, (&h, &gy)) in heights.iter().zip(ys).enumerate() {
                if !(h > high) {
                    continue;
                }
                let limit = match walls {
                    Some(w) if !(h > w[j] + limits.level) => near,
                    _ => q.width,
                };
                let t = if length2 > 1e-12 {
                    (((gx - q.from[0]) * dx + (gy - q.from[1]) * dy) / length2).clamp(0.0, 1.0)
                } else {
                    0.0
                };
                let ex = gx - (q.from[0] + t * dx);
                let ey = gy - (q.from[1] + t * dy);
                match within(ex, ey, limit) {
                    Some(true) => return Verdict::Blocked,
                    Some(false) => {}
                    None => undecided = true,
                }
            }
        }
    }
    if undecided {
        Verdict::Undecided
    } else {
        Verdict::Free
    }
}

/// Is `hypot(ex, ey) <= limit`? None where that hangs on the last bit of `hypot`.
fn within(ex: f64, ey: f64, limit: f64) -> Option<bool> {
    let d = (ex * ex + ey * ey).sqrt();
    if (d - limit).abs() > MARGIN * limit || exact_length(ex, ey, d) {
        Some(d <= limit)
    } else {
        None
    }
}

type Window = (usize, usize, usize, usize);

fn join(a: Window, b: Window) -> Window {
    let empty = |w: Window| w.0 >= w.1 || w.2 >= w.3;
    if empty(a) {
        b
    } else if empty(b) {
        a
    } else {
        (a.0.min(b.0), a.1.max(b.1), a.2.min(b.2), a.3.max(b.3))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::profile::Segment;

    fn field(value: impl Fn(f64, f64) -> f64) -> HeightField {
        let x: Vec<f64> = (0..81).map(|i| i as f64 * 0.5).collect();
        let y = x.clone();
        let heights = x
            .iter()
            .flat_map(|&a| y.iter().map(move |&b| (a, b)))
            .map(|(a, b)| value(a, b))
            .collect();
        HeightField {
            x,
            y,
            step: 0.5,
            heights,
        }
    }

    fn end_mill(radius: f64) -> Profile {
        Profile::new(vec![Segment::from_wire(&[
            0.0, 0.0, radius, 0.0, 0.0, 0.0, 0.0, 0.0,
        ])
        .unwrap()])
        .unwrap()
    }

    const LIMITS: Limits = Limits {
        level: 0.05,
        margin: 1.0,
        substep: 0.5,
    };

    fn ask(from: [f64; 3], to: [f64; 3], width: f64) -> (Move, Question) {
        (
            Move { from, to },
            Question {
                from: [from[0], from[1]],
                to: [to[0], to[1]],
                z: from[2].min(to[2]),
                width,
            },
        )
    }

    #[test]
    fn the_second_pass_over_the_same_place_is_free() {
        let mut stock = field(|_, _| 10.0);
        let (m, q) = ask([5.0, 20.0, 5.0], [6.0, 20.0, 5.0], 4.0);
        // A cut 3 mm wide leaves stock within 4 mm; a second one 4.5 mm wide does not.
        let wide = end_mill(4.5);
        let r = run(&mut stock, None, &[m, m], &[q, q], &[1, 2], &wide, &LIMITS).unwrap();
        // The start of a move is not pressed in, so the cell row behind the start stays.
        assert_eq!((r.blocks, r.free[0]), (2, false));
        let (m, q) = ask([6.0, 20.0, 5.0], [6.0, 20.0, 5.0], 4.0);
        let r = run(&mut stock, None, &[m], &[q], &[1], &wide, &LIMITS).unwrap();
        assert_eq!(r.free, [true]);
        assert!(r.window.0 < r.window.1);
    }

    #[test]
    fn a_finished_wall_only_counts_close_by() {
        // Wall from x = 20 on, finished: stock and part are the same there, free floor before it.
        let wall = |x: f64, _: f64| if x >= 20.0 { 10.0 } else { 0.0 };
        let part = field(wall);
        for (at, free) in [(15.0, true), (15.4, true), (15.5, false), (16.0, false)] {
            // radius 4: near = 5 − 1 + 0.5 = 4.5, exactly reached at 15.5
            let (m, q) = ask([at, 10.0, 1.0], [at, 11.0, 1.0], 5.0);
            let r = run(
                &mut field(wall),
                Some(&part),
                &[m],
                &[q],
                &[1],
                &end_mill(4.0),
                &LIMITS,
            );
            assert_eq!(r.unwrap().free, [free], "{at}");
            // without the finished part the wall counts as stock within the whole width
            let r = run(
                &mut field(wall),
                None,
                &[m],
                &[q],
                &[1],
                &end_mill(4.0),
                &LIMITS,
            );
            assert_eq!(r.unwrap().free, [false], "{at}");
        }
    }

    #[test]
    fn the_last_bit_ends_the_run_and_an_exact_hit_does_not() {
        // One cell stands at (20, 20).
        let post = |x: f64, y: f64| if x == 20.0 && y == 20.0 { 10.0 } else { 0.0 };
        let point = |x: f64, y: f64, width: f64| ask([x, y, 1.0], [x, y, 1.0], width);
        // 3-4-5: exactly at the limit, counts as within.
        let (m, q) = point(17.0, 16.0, 5.0);
        let r = run(
            &mut field(post),
            None,
            &[m],
            &[q],
            &[1],
            &end_mill(1.0),
            &LIMITS,
        )
        .unwrap();
        assert_eq!((r.blocks, r.free), (1, vec![false]));
        // √2 is not exact: the run ends before the second block, the first one is answered.
        let (m1, q1) = point(5.0, 5.0, 2.0);
        let (m2, q2) = point(19.0, 19.0, 2f64.sqrt());
        let r = run(
            &mut field(post),
            None,
            &[m1, m2],
            &[q1, q2],
            &[1, 2],
            &end_mill(1.0),
            &LIMITS,
        )
        .unwrap();
        assert_eq!((r.blocks, r.free), (1, vec![true]));
    }

    #[test]
    fn beside_the_stock_is_free_and_not_asked_is_not() {
        let (m, mut q) = ask([-50.0, 0.0, -5.0], [-49.0, 0.0, -5.0], 4.0);
        let r = run(
            &mut field(|_, _| 10.0),
            None,
            &[m],
            &[q],
            &[1],
            &end_mill(3.0),
            &LIMITS,
        )
        .unwrap();
        assert_eq!(r.free, [true]);
        assert_eq!(r.window, (0, 0, 0, 0));
        q.width = -1.0;
        let r = run(
            &mut field(|_, _| 10.0),
            None,
            &[m],
            &[q],
            &[1],
            &end_mill(3.0),
            &LIMITS,
        )
        .unwrap();
        assert_eq!(r.free, [false]);
    }

    #[test]
    fn broken_requests_are_refused() {
        let (m, q) = ask([5.0, 5.0, 5.0], [6.0, 5.0, 5.0], 4.0);
        let mill = end_mill(3.0);
        let mut stock = field(|_, _| 10.0);
        let before = stock.heights.clone();
        let nan = Question { z: f64::NAN, ..q };
        assert!(run(&mut stock, None, &[m], &[nan], &[1], &mill, &LIMITS).is_err());
        assert!(run(&mut stock, None, &[m], &[q], &[2], &mill, &LIMITS).is_err());
        assert!(run(&mut stock, None, &[m], &[q, q], &[1], &mill, &LIMITS).is_err());
        let far = Move {
            from: m.from,
            to: [1e300, 0.0, 0.0],
        };
        assert!(run(&mut stock, None, &[far], &[q], &[1], &mill, &LIMITS).is_err());
        let mut other = field(|_, _| 0.0);
        other.x[3] += 0.1;
        assert!(run(&mut stock, Some(&other), &[m], &[q], &[1], &mill, &LIMITS).is_err());
        assert_eq!(stock.heights, before);
    }
}
