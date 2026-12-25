//! A tree of boxes over the elements of a mesh – the index behind the poses around a rotary
//! axis (`poses.rs`) and the distance of capsules (`capsules.rs`).
//!
//! Both ask the same kind of question: which element gives the greatest value (how high does
//! the tool rest on it, how deep does it reach into the body)? For a box around some elements
//! an upper bound of that value is quickly computed. The search walks down from the root, the
//! child with the higher bound first, so that a good value is found early; a box whose bound
//! is not above the best value so far falls away with everything in it.
//!
//! The boxes are in the frame of the mesh. One tree therefore serves every direction and
//! every tool, and stays with the mesh between requests (a few MB for 68 000 triangles). The
//! grids it replaced were built per direction and per tool size and took up to 475 MB.
//!
//! Building: the elements are split at the median along the axis on which their centres lie
//! farthest apart, down to leaves of at most four. The tree is always balanced, whatever the
//! mesh looks like: its depth is the logarithm of the number of elements.

/// Elements per leaf at most.
const LEAF: usize = 4;
/// Marks a child that is a leaf: `LEAF_BIT | (count - 1) << COUNT_SHIFT | first element`.
const LEAF_BIT: u32 = 1 << 31;
const COUNT_SHIFT: u32 = 28;
const FIRST_MASK: u32 = (1 << COUNT_SHIFT) - 1;
/// From this many elements on both halves are built side by side.
const PARALLEL_FROM: usize = 8192;
/// Room for the boxes still to be looked at: one per level, and there are at most 28.
const STACK: usize = 32;

/// [low, high] per coordinate.
pub type Aabb = [[f64; 2]; 3];
/// The boxes of both children of a node: `[coordinate][low/high][child]`, so that the bounds
/// of both are computed side by side.
pub type Pair = [[[f64; 2]; 2]; 3];

const EMPTY: Aabb = [[f64::INFINITY, f64::NEG_INFINITY]; 3];

/// The box around some points.
pub fn box_of(points: impl Iterator<Item = [f64; 3]>) -> Aabb {
    points.fold(EMPTY, |b, p| {
        [0, 1, 2].map(|k| [b[k][0].min(p[k]), b[k][1].max(p[k])])
    })
}

fn join(a: &Aabb, b: &Aabb) -> Aabb {
    [0, 1, 2].map(|k| [a[k][0].min(b[k][0]), a[k][1].max(b[k][1])])
}

#[derive(Clone)]
struct Node {
    boxes: Pair,
    /// Index of the child node, or a leaf (`LEAF_BIT`).
    child: [u32; 2],
}

pub struct Tree {
    nodes: Vec<Node>,
    /// The elements in the order of the leaves.
    order: Vec<u32>,
    root: u32,
}

/// How many nodes stand over `n` elements: one less than there are leaves. All leaves but the
/// last are full, because `split` always gives a multiple of `LEAF` to the left.
fn nodes_over(n: usize) -> usize {
    n.div_ceil(LEAF).saturating_sub(1)
}

/// Fills `nodes` (as many as `nodes_over` says) with the tree over `items`: first the topmost
/// node, then those of its left half, then those of its right one. `first` and `at` are the
/// places of `items[0]` in the order of the leaves and of `nodes[0]` in the whole tree. Gives
/// back the number under which a parent finds this part, and the box around it.
fn split(items: &mut [(Aabb, u32)], nodes: &mut [Node], first: usize, at: usize) -> (u32, Aabb) {
    let n = items.len();
    if n <= LEAF {
        let leaf = LEAF_BIT | ((n as u32 - 1) << COUNT_SHIFT) | first as u32;
        return (leaf, items.iter().fold(EMPTY, |b, i| join(&b, &i.0)));
    }
    // Twice the centre: only compared, never used as a place.
    let centre = |b: &Aabb, k: usize| b[k][0] + b[k][1];
    let centres = box_of(items.iter().map(|(b, _)| [0, 1, 2].map(|k| centre(b, k))));
    let wide = [0, 1, 2].map(|k| centres[k][1] - centres[k][0]);
    let k = if wide[0] >= wide[1] && wide[0] >= wide[2] {
        0
    } else if wide[1] >= wide[2] {
        1
    } else {
        2
    };
    let middle = (n / 2).div_ceil(LEAF) * LEAF;
    items.select_nth_unstable_by(middle, |x, y| centre(&x.0, k).total_cmp(&centre(&y.0, k)));
    let (left, right) = items.split_at_mut(middle);
    let (own, below) = nodes
        .split_first_mut()
        .expect("a node for more than a leaf");
    let on_the_left = nodes_over(middle);
    let (nodes_l, nodes_r) = below.split_at_mut(on_the_left);
    let mut build_l = || split(left, nodes_l, first, at + 1);
    let mut build_r = || split(right, nodes_r, first + middle, at + 1 + on_the_left);
    let ((l, box_l), (r, box_r)) = if n > PARALLEL_FROM {
        rayon::join(build_l, build_r)
    } else {
        (build_l(), build_r())
    };
    *own = Node {
        boxes: [0, 1, 2].map(|k| [0, 1].map(|s| [box_l[k][s], box_r[k][s]])),
        child: [l, r],
    };
    (at as u32, join(&box_l, &box_r))
}

/// The tree over elements given as (box, number); `None` without elements.
///
/// More elements than the numbering holds (2^28, a mesh of tens of GB) are a panic, which
/// callers get as an error: an index that silently left some out could miss a collision.
pub fn build(mut items: Vec<(Aabb, u32)>) -> Option<Tree> {
    if items.is_empty() {
        return None;
    }
    assert!(items.len() <= FIRST_MASK as usize, "too many elements");
    let empty = Node {
        boxes: [[[0.0; 2]; 2]; 3],
        child: [0; 2],
    };
    let mut nodes = vec![empty; nodes_over(items.len())];
    let (root, _) = split(&mut items, &mut nodes, 0, 0);
    Some(Tree {
        nodes,
        order: items.into_iter().map(|i| i.1).collect(),
        root,
    })
}

impl Tree {
    /// The greatest value of any element, or `best` if none is above it.
    ///
    /// * `bounds(boxes, best)`: per child an upper bound of the value of everything in its
    ///   box; one that is not above `best` anyway need not be exact
    /// * `visit(element, best)`: the greater of `best` and the value of this element
    /// * `done(best)`: nothing above this value is possible or wanted – stop here
    #[inline(always)]
    pub fn highest(
        &self,
        mut best: f64,
        bounds: impl Fn(&Pair, f64) -> [f64; 2],
        mut visit: impl FnMut(u32, f64) -> f64,
        done: impl Fn(f64) -> bool,
    ) -> f64 {
        let mut stack = [(0u32, 0f64); STACK];
        let mut top = 0;
        let mut node = self.root;
        loop {
            if node & LEAF_BIT != 0 {
                let from = (node & FIRST_MASK) as usize;
                let count = ((node & !LEAF_BIT) >> COUNT_SHIFT) as usize + 1;
                for &element in &self.order[from..from + count] {
                    best = visit(element, best);
                    if done(best) {
                        return best;
                    }
                }
            } else {
                let n = &self.nodes[node as usize];
                let [x, y] = bounds(&n.boxes, best);
                let (near, far) = if x >= y {
                    ((n.child[0], x), (n.child[1], y))
                } else {
                    ((n.child[1], y), (n.child[0], x))
                };
                if far.1 > best {
                    stack[top] = far;
                    top += 1;
                }
                if near.1 > best {
                    node = near.0;
                    continue;
                }
            }
            // The next box that can still beat `best`.
            loop {
                if top == 0 {
                    return best;
                }
                top -= 1;
                if stack[top].1 > best {
                    node = stack[top].0;
                    break;
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Points on a line, value = −|x − at|: the nearest one wins, for every size of tree,
    /// and every element is in the tree exactly once.
    #[test]
    fn finds_the_best_element() {
        for n in [1usize, 2, 4, 5, 6, 9, 63, 64, 65, 1000, 20_000] {
            let x = |i: u32| ((i as u64 * 7919) % n as u64) as f64;
            let items = (0..n as u32)
                .map(|i| (box_of([[x(i), 0.0, 3.0]].into_iter()), i))
                .collect();
            let tree = build(items).unwrap();
            let mut order = tree.order.clone();
            order.sort_unstable();
            assert!(order.iter().copied().eq(0..n as u32), "{n} elements");
            for at in [-3.0, 0.2, n as f64 / 3.0, n as f64 + 5.0] {
                let mut looked = 0;
                let best = tree.highest(
                    f64::NEG_INFINITY,
                    |[a, ..], _| [0, 1].map(|c| -(a[0][c] - at).max(at - a[1][c]).max(0.0)),
                    |i, best| {
                        looked += 1;
                        best.max(-(x(i) - at).abs())
                    },
                    |_| false,
                );
                let plain = (0..n).fold(f64::INFINITY, |b, k| b.min((k as f64 - at).abs()));
                assert_eq!(best, -plain, "{n} elements, at {at}");
                assert!(looked <= 16, "{n} elements: {looked} looked at");
            }
        }
    }

    #[test]
    fn stops_when_done_and_keeps_a_better_start() {
        let items = (0..100u32)
            .map(|i| (box_of([[i as f64, 0.0, 0.0]].into_iter()), i))
            .collect();
        let tree = build(items).unwrap();
        let bounds = |b: &Pair, _: f64| [b[0][1][0], b[0][1][1]];
        let visit = |i: u32, best: f64| best.max(i as f64);
        assert_eq!(tree.highest(-1.0, bounds, visit, |_| false), 99.0);
        assert!(tree.highest(-1.0, bounds, visit, |v| v >= 90.0) >= 90.0);
        assert_eq!(tree.highest(500.0, bounds, visit, |_| false), 500.0);
        assert!(build(Vec::new()).is_none());
    }
}
