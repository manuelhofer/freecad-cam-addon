# SPDX-License-Identifier: LGPL-2.1-or-later
"""Which part and stock an operation was calculated from.

FreeCAD does not recalculate the operations of the add-on when the part changes: they know their
faces by number, not by link. So each operation stores, in the hidden property “Modellstand”, the
signatures of the part and the stock it was calculated from (form_signatur) and a description of
its faces (flaechen_steckbrief). outdated() compares them with the job as it is now; “Write
program” shows it (gui_meldungen), recalculate() brings everything up to date.

Part and faces are described in the coordinates of the body, its position in the job is kept beside
them: “Set origin”, turning the setup or choosing another rotary axis moves the body but changes
nothing on it. Its faces then keep their names; only depths and paths are calculated again.

When an operation is calculated again and the part has changed, the faces are looked up first:
renumbered ones are followed, and if one cannot be found the operation gets no path – it must not
mill another face. Then the final depth is taken from the faces again.

FreeCAD's own operations that the add-on creates (drilling, tapping) do follow the part by
themselves, but with a fixed depth and with faces by number. recalculate() moves their depth along
with the holes. Pilot holes for clearing have free positions and cannot follow.

Operations from files that do not have the property yet are “unknown”: they are calculated as before
and store it then. Runs without the user interface.
"""

import json
import sys
from collections import Counter, OrderedDict

from . import flaechen_steckbrief as sb
from . import form_signatur as fs
from .job_operationen import job_von, operationen_von
from .sprache import tr

PROPERTY = "Modellstand"
LOST = "FlaechenVerloren"  # the chosen faces that are not in the part any more
MAIN_LIST = "Flaechen"
FACE_LISTS = (MAIN_LIST, "RestFlaechen", "RestWaende", "GrosseFasen")
CYCLE_LIST = "Base"  # where the descriptions of the holes of a drilling cycle are stored
START_FROM_FLOOR = "StartVomBoden"  # the start depth belongs to the floor and goes down with it

_IN_BODY = OrderedDict()  # (hashCode, position) -> (shape, the same in the coordinates of the body)
IN_BODY_AT_MOST = 8

_following = []  # not empty while follow() itself writes the face lists


# --- Reading ------------------------------------------------------------------------------------


def read(op):
    """What is stored in the operation – None: unknown.

    part, place, stock   signatures of the bodies, position of the first one, signature of the stock
    tops, start, depth   top of part and stock, start and final depth it was calculated with
    faces                {face list: {name: description}}, described when the list was set
    names, heights       drilling only: its holes and their [z from, z to] in the job
    kept                 drilling only: none of them was found, they are still those of the old part
    """
    try:
        state = json.loads(getattr(op, PROPERTY, "") or "null")
    except ValueError:
        return None
    return state if isinstance(state, dict) and state.get("part") else None


def _placement(job):
    """The position of the (first) body in the job."""
    return job.Model.Group[0].Shape.Placement


def _in_body(shape, job):
    """The shape in the coordinates of the body. It shares its geometry, nothing is copied."""
    placement = _placement(job)
    if placement.isIdentity():
        return shape
    key = (shape.hashCode(), *placement.toMatrix().A)
    entry = _IN_BODY.get(key)
    if entry is None or not entry[0].isSame(shape):  # once per shape: what is known of it stays
        entry = _IN_BODY[key] = (shape, shape.transformed(placement.inverse().toMatrix()))
        while len(_IN_BODY) > IN_BODY_AT_MOST:
            _IN_BODY.popitem(last=False)
    _IN_BODY.move_to_end(key)
    return entry[1]


def part_signature(job):
    """The signatures of the bodies of the job, wherever they lie in it."""
    return [fs.signature(_in_body(body.Shape, job)) for body in job.Model.Group]


def _place(job):
    """The position of the part in the job: the first three rows of its matrix."""
    return [float(value) for value in _placement(job).toMatrix().A[:12]]


def _same_place(old, new):
    """Is it the same position – up to noise in the last digits?"""
    return old is not None and all(
        abs(a - b) <= (1e-5 if k % 4 == 3 else 1e-8)
        for k, (a, b) in enumerate(zip(old, new, strict=True))
    )


def _same(old, new):
    return len(old) == len(new) and all(fs.same(a, b) for a, b in zip(old, new, strict=True))


def stock_signature(job):
    return fs.signature(getattr(getattr(job, "Stock", None), "Shape", None))


def _tops(job):
    """The top of the part and of the stock – a fixed start depth there moves with it."""
    return [max(b.Shape.BoundBox.ZMax for b in job.Model.Group), job.Stock.Shape.BoundBox.ZMax]


def part_changed(op, job):
    """Was the part changed or moved since the operation was calculated? None: unknown."""
    state = read(op)
    return None if state is None else _part_differs(state, job)


def _part_differs(state, job):
    return not (
        _same_place(state.get("place"), _place(job)) and _same(state["part"], part_signature(job))
    )


def lost(op):
    """The chosen faces that could not be found again."""
    names = list(getattr(op, LOST, ()) or ()) if getattr(op, "Active", True) else []
    if names and is_cycle(op):
        now = _base_names(op)
        if now != (read(op) or {}).get("names") and not _stale(now):
            return []  # chosen again in FreeCAD's own window
    return names


def still_lost(op, job):
    """Are faces missing in the part as it is now? Not if they are back or were chosen again – then
    calculating once more is enough."""
    if not lost(op):
        return False
    if is_cycle(op):
        state = read(op) or {}
        if not state.get("kept"):  # the lost holes are out of the operation: they do not come back
            return True
        if _same(state["part"], part_signature(job)):
            return not _only_moved(state, job)
        known = state["faces"][CYCLE_LIST]
        return not sb.find(_in_body(_shape(job), job), known)[0]
    return bool(current(op, job)[1])


def is_cycle(op):
    """Is it FreeCAD's drilling or tapping?"""
    return type(getattr(op, "Proxy", None)).__name__ in ("ObjectDrilling", "ObjectTapping")


def _stale(names):
    """FreeCAD puts “?” before a name it has lost itself."""
    return any(n.startswith("?") for n in names)


def _base_names(op):
    return [name for _model, names in getattr(op, "Base", ()) or () for name in names]


def calculated(op):
    """The operation that calculates the path – below dressups."""
    for _depth in range(16):
        base = getattr(op, "Base", None)
        if base is None or not hasattr(base, "Path"):
            break
        op = base
    return op


def outdated(job):
    """([operations whose part or stock changed since], [operations of the add-on of which nothing
    is known]). Paused ones and those with lost faces are not among them."""
    from .operation import Operation

    old, unknown = [], []
    stock = stock_signature(job)
    for shown in operationen_von(job):
        op = calculated(shown)
        if not getattr(shown, "Active", True) or not getattr(op, "Active", True):
            continue
        if still_lost(op, job):
            continue
        state = read(op)
        if state is None:
            if isinstance(getattr(op, "Proxy", None), Operation) and op.Path.Size:
                unknown.append(shown)
        elif _part_differs(state, job) or not fs.same(state.get("stock"), stock):
            old.append(shown)
    return old, unknown


def cannot_follow(op, job):
    """Pilot holes at free positions, drilled for the part as it was: nothing says where they
    belong now."""
    return (
        is_cycle(op)
        and not _base_names(op)
        and bool(getattr(op, "Locations", None))
        and part_changed(op, job) is True
    )


def text(op):
    """What the user reads when faces are lost."""
    if is_cycle(op):
        return tr("mds.verloren_bohrung", operation=op.Label, anzahl=len(lost(op)))
    return tr("mds.verloren", operation=op.Label, anzahl=len(lost(op)))


def _shape(job):
    from . import vierachs_schlichten as vs

    return vs._teil(job.Model.Group)


def _lists(op):
    """{face list of the operation: its names}, empty ones left out."""
    if is_cycle(op):
        lists = {CYCLE_LIST: _base_names(op)}
    else:
        lists = {p: list(getattr(op, p, ()) or ()) for p in FACE_LISTS}
    return {p: names for p, names in lists.items() if names}


def current(op, job):
    """({face list: {name in the operation: name in the part as it is now}}, [lost names])."""
    lists = _lists(op)
    state = read(op)
    faces = (state or {}).get("faces") or {}
    if not faces or _same(state["part"], part_signature(job)):
        return {p: {n: n for n in names} for p, names in lists.items()}, []
    known = {
        p: {n: faces[p][n] for n in ns if n in faces[p]} for p, ns in lists.items() if faces.get(p)
    }
    found = _find(_in_body(_shape(job), job), known)
    # A list of which nothing is known is taken as it is.
    now = {p: found[p] if p in found else {n: n for n in names} for p, names in lists.items()}
    return now, list(
        dict.fromkeys(n for p, names in lists.items() for n in names if n not in now[p])
    )


def _find(shape, lists):
    """{face list: {old name: new name}} of {face list: descriptions}; lost faces are missing. A
    face that is in the main list as well is looked up there, together with its neighbours."""
    main = lists.get(MAIN_LIST, {})
    found = {p: {} for p in lists}
    if main:
        found[MAIN_LIST] = sb.find(shape, main)[0]
    for p, known in lists.items():
        if p != MAIN_LIST:
            alone = {n: d for n, d in known.items() if main.get(n) != d}
            found[p] = sb.find(shape, alone)[0] if alone else {}
            found[p].update(
                (n, new) for n in known if n not in alone and (new := found[MAIN_LIST].get(n))
            )
    return found


def faces(op, job):
    """The chosen faces under the names they have in the part now; the lost ones are left out."""
    now = current(op, job)[0].get(MAIN_LIST, {})
    return [now[n] for n in getattr(op, MAIN_LIST, ()) or () if n in now]


# --- Writing ------------------------------------------------------------------------------------


def _property(op, kind, name):
    if name not in op.PropertiesList:
        op.addProperty(kind, name, "Fräsen", tr("mds.eigenschaft"))
        op.setEditorMode(name, 2)


def _set(op, kind, name, value):
    """Sets it only if it changes – a file that was not changed stays that way."""
    if name not in op.PropertiesList and not value:
        return
    _property(op, kind, name)
    old = getattr(op, name)
    if (list(old) if isinstance(value, list) else old) != value:
        setattr(op, name, value)


def follow(op, job):
    """Before calculating: puts the names the chosen faces have now into the operation. False if
    one of them is lost – then it must not be calculated."""
    found, missing = current(op, job)
    _set(op, "App::PropertyStringList", LOST, missing)
    if missing:
        return False
    state = read(op)
    if any(old != new for names in found.values() for old, new in names.items()):
        for name, names in found.items():
            _write(op, name, [names[n] for n in getattr(op, name)])
            known = state["faces"].get(name) or {}
            state["faces"][name] = {names[n]: d for n, d in known.items() if n in names}
        setattr(op, PROPERTY, _text(state))
    if state is None:
        return True
    if _part_differs(state, job):
        refresh_depths(op, job, state)
    elif not fs.same(state.get("stock"), stock_signature(job)):
        _start_along(op, job, state)
    return True


def _write(op, name, names):
    """Sets a face list without it counting as chosen."""
    _following.append(op)
    try:
        setattr(op, name, names)
    finally:
        _following.pop()


def remember(op, job):
    """After calculating: stores the part, the stock and the faces the path belongs to."""
    old = read(op)
    part, place, stock = part_signature(job), _place(job), stock_signature(job)
    lists = _lists(op)
    same_part = old is not None and _same(old["part"], part)
    state = {
        "part": old["part"] if same_part else part,
        "place": old["place"] if old and _same_place(old.get("place"), place) else place,
        "stock": old["stock"] if old and fs.same(old.get("stock"), stock) else stock,
        "tops": _tops(job),
        "start": float(op.StartDepth) if "StartDepth" in op.PropertiesList else None,
        "depth": float(op.FinalDepth) if "FinalDepth" in op.PropertiesList else None,
    }
    known = (old or {}).get("faces") or {}
    if same_part and {p: set(n) for p, n in lists.items()} == {p: set(d) for p, d in known.items()}:
        state["faces"] = known
    else:
        state["faces"] = {p: d for p, n in lists.items() if (d := _describe(job, n))}
    if is_cycle(op):
        shape = _shape(job)
        names = lists.get(CYCLE_LIST, [])
        state["names"] = names  # and no “kept”: the holes belong to this part
        state["heights"] = {n: sb.box(shape, n)[2::3] for n in state["faces"].get(CYCLE_LIST, ())}
    if old is None or any(old.get(k) != v for k, v in state.items() if k != "tops"):
        _set(op, "App::PropertyString", PROPERTY, _text(state))


def _describe(job, names):
    """The descriptions of faces of the part as it is now – none on a part from an STL."""
    shape = _shape(job)
    return sb.describe(_in_body(shape, job), names) if names and sb.supported(shape) else {}


def _text(state):
    return json.dumps(state, separators=(",", ":"))


def choose(op, names):
    """The user chose `names` in the window (None: kept them). They belong to the part as it is
    now – also when they are the numbers the operation had before, which may mean other faces."""
    if names is None:
        return
    names = list(names)
    if names == list(getattr(op, MAIN_LIST)):
        job = job_von(op)
        if not lost(op) and not (job is not None and part_changed(op, job)):
            return
    setattr(op, MAIN_LIST, names)


def chosen(op, name):
    """A face list of the operation was set: by the user (then its names belong to the part as it is
    now and are described anew), or by loading, undo or follow().

    The other lists belong to the part as it was when they were set. They are followed at once: a
    face to leave some material on must not be taken for another one. If one of them is lost, the
    faces that were chosen instead take its place – nobody can choose it by itself."""
    if name not in FACE_LISTS or _following or not getattr(op, PROPERTY, ""):
        return
    document = op.Document
    if document is None or any(getattr(document, f, False) for f in ("Restoring", "Transacting")):
        return
    if "Restore" in op.State:
        return
    state, job = read(op), job_von(op)
    if state is None or job is None:
        return
    known = state.setdefault("faces", {})
    before = known.get(name) or {}
    names = list(getattr(op, name))
    known[name] = _describe(job, names)
    if name == MAIN_LIST and not _same(state["part"], part_signature(job)):
        others = {p: known[p] for p in FACE_LISTS[1:] if known.get(p) and getattr(op, p, ())}
        found = _find(_in_body(_shape(job), job), {MAIN_LIST: before, **others})
        kept = set(found[MAIN_LIST].values())
        for other in others:
            old = list(getattr(op, other))
            new = [found[other][n] for n in old if n in found[other]]
            if len(new) < len(old):
                new += [n for n in names if n not in kept and n not in new]
            _write(op, other, new)
            known[other] = _describe(job, new)
    setattr(op, PROPERTY, _text(state))


# --- Calculating again --------------------------------------------------------------------------


def refresh_depths(op, job, state):
    """The final depth from the faces again (each module knows how: _endtiefe), and a fixed start
    depth along with it."""
    depth_of = getattr(sys.modules.get(type(op.Proxy).__module__), "_endtiefe", None)
    if depth_of is None:
        return
    final = float(op.FinalDepth)
    depth_of(op, job)
    _start_along(op, job, state, float(op.FinalDepth) - final)


def _start_along(op, job, state, deeper=0.0):
    """A start depth that is a number of its own, after the part or the stock changed; the final
    depth changed by `deeper`. It says how high the material stands, so it is only lowered when
    that is certain: with the top of the stock, or when part and stock moved together. A deeper
    floor says nothing about the material above it – a start too high costs a pass through the air,
    one too low sends the cutter into solid material."""
    before = state.get("start")
    if before is None:  # unknown, or an operation around a rotary axis: it has no depths
        return
    start = float(op.StartDepth)
    if any(name == "StartDepth" for name, _expression in op.ExpressionEngine):
        return  # follows by itself
    if abs(start - before) > 1e-6:
        return  # set since then, by hand or by FreeCAD (“Set origin” moves the depths itself)
    part, stock = state["tops"]
    new_part, new_stock = _tops(job)
    if getattr(op, START_FROM_FLOOR, False):
        new = start + deeper
    elif abs(start - stock) < 1e-6:
        new = new_stock
    elif abs(new_part - part - (new_stock - stock)) < 1e-6 and _only_moved(state, job):
        new = start + new_stock - stock
    elif abs(start - part) < 1e-6:
        new = max(start, new_part)
    else:
        new = max(start, min(start + deeper, new_stock))
    if abs(new - start) > 1e-9:
        op.StartDepth = new


def _only_moved(state, job):
    """The same part, moved but not tilted?"""
    old, new = state.get("place"), _place(job)
    return (
        old is not None
        and all(abs(a - b) < 1e-8 for a, b in zip(old[8:11], new[8:11], strict=True))
        and _same(state["part"], part_signature(job))
    )


def start_from_floor(op):
    """The start depth of this operation was derived from its floor: it goes down with it."""
    if START_FROM_FLOOR not in op.PropertiesList:
        op.addProperty("App::PropertyBool", START_FROM_FLOOR, "Fräsen", tr("mds.start_vom_boden"))
        op.setEditorMode(START_FROM_FLOOR, 2)
    setattr(op, START_FROM_FLOOR, True)


def recalculate(job):
    """Prepares all outdated and unknown operations of the job for the part as it is now and touches
    them – the caller holds the transaction and recomputes the document. Returns them."""
    old, unknown = outdated(job)
    done = []
    for shown in operationen_von(job):
        if shown not in old and shown not in unknown:
            continue
        op = calculated(shown)
        if cannot_follow(op, job):
            continue
        if is_cycle(op):
            if _follow_cycle(op, job):
                remember(op, job)
        elif shown in unknown:
            refresh_depths(op, job, {})
        op.touch()
        done.append(shown)
    return done


def carried(job):
    """After the zero of the job was moved: FreeCAD moved the depths and positions of its cycles
    itself. Nothing changed on the part, so they are up to date with it."""
    for shown in operationen_von(job):
        op = calculated(shown)
        state = read(op) if is_cycle(op) else None
        if state is not None and _only_moved(state, job):
            _follow_cycle(op, job)
            remember(op, job)


def choosing(op, job):
    """FreeCAD's window opens for a cycle with lost holes, its transaction is open: whatever the
    user leaves chosen there belongs to the part as it is now. Cancel takes this back."""
    _set(op, "App::PropertyStringList", LOST, [])
    remember(op, job)


def _follow_cycle(op, job):
    """Drilling and tapping after the part changed: the holes under their new names, the depth as
    far from them as before. Holes that are gone, or that would need another depth than the
    others, are taken out and reported (lost). If none is found, all are kept and reported, with
    what is known of them: False."""
    state = read(op)
    known = (state.get("faces") or {}).get(CYCLE_LIST) or {}
    if not known or not _part_differs(state, job):
        _set(op, "App::PropertyStringList", LOST, [])
        return True
    shape = _shape(job)
    names = _base_names(op)
    depth, heights = float(state["depth"]), state["heights"]
    side = _reference(heights.values(), depth)
    if _same(state["part"], part_signature(job)):
        missing = [] if _only_moved(state, job) else names  # tilted: other holes, other depths
        before = {} if missing else {n: heights[n][side] for n in names if n in heights}
    elif names == state["names"] or _stale(names):
        found, missing = sb.find(_in_body(shape, job), known)
        before = {new: heights[old][side] for old, new in found.items()}
        names = [found[n] for n in state["names"] if n in found]
    else:  # FreeCAD followed them itself, or the holes were chosen since
        missing = []
        level = {round(h[side], 4) for h in heights.values()}
        before = dict.fromkeys(names, level.pop()) if len(level) == 1 else {}
    shift = {
        n: round(sb.box(shape, n)[2 + 3 * side] - height, 4)
        for n, height in before.items()
        if n in names
    }
    if shift:
        usual = Counter(shift.values()).most_common(1)[0][0]
        wrong = [n for n in shift if abs(shift[n] - usual) > 1e-3]
        names = [n for n in names if n not in wrong]
        missing = missing + wrong
        if abs(float(op.FinalDepth) - depth) < 1e-6 and abs(usual) > 1e-4:  # else: set by hand
            op.setExpression("FinalDepth", None)
            op.FinalDepth = depth + usual
    _set(op, "App::PropertyStringList", LOST, missing)
    if missing and not before:
        state["kept"] = True
        setattr(op, PROPERTY, _text(state))
        return False
    if names != _base_names(op):
        op.Base = [(job.Model.Group[0], tuple(names))]
    return True


def _reference(heights, depth):
    """What the depth of a cycle is measured from, as an index into [z from, z to] of its holes: a
    centre drill stays near the edge (1: top), everything else at the bottom (0)."""
    middle = max((low + high) / 2 for low, high in heights)
    return 1 if depth > middle else 0
