# SPDX-License-Identifier: LGPL-2.1-or-later
"""Which part and stock an operation was calculated from.

FreeCAD does not recalculate the operations of the add-on when the part changes: they know their
faces by number, not by link. So each operation stores, in the hidden property “Modellstand”, the
signatures of the part and the stock it was calculated from (form_signatur) and a description of
its faces (flaechen_steckbrief). outdated() compares them with the job as it is now; “Write
program” shows it (gui_meldungen), recalculate() brings everything up to date.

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
from collections import Counter

from . import flaechen_steckbrief as sb
from . import form_signatur as fs
from .job_operationen import operationen_von
from .sprache import tr

PROPERTY = "Modellstand"
LOST = "FlaechenVerloren"  # the chosen faces that are not in the part any more
FACE_LISTS = ("Flaechen", "RestFlaechen", "RestWaende", "GrosseFasen")

_following = []  # not empty while follow() itself writes the face lists


# --- Reading ------------------------------------------------------------------------------------


def read(op):
    """What is stored in the operation ({"part", "stock", "tops", "faces"}, drilling also "names"
    and "depth") – None: unknown."""
    try:
        state = json.loads(getattr(op, PROPERTY, "") or "null")
    except ValueError:
        return None
    return state if isinstance(state, dict) and state.get("part") else None


def part_signature(job):
    """The signatures of the bodies of the job, as they lie in it."""
    return [fs.signature(body.Shape) for body in job.Model.Group]


def _same(old, new):
    return len(old) == len(new) and all(fs.same(a, b) for a, b in zip(old, new, strict=True))


def stock_signature(job):
    return fs.signature(getattr(getattr(job, "Stock", None), "Shape", None))


def _tops(job):
    """The top of the part and of the stock – a fixed start depth there moves with it."""
    return [max(b.Shape.BoundBox.ZMax for b in job.Model.Group), job.Stock.Shape.BoundBox.ZMax]


def part_changed(op, job):
    """Was the part changed since the operation was calculated? None: unknown."""
    state = read(op)
    return None if state is None else not _same(state["part"], part_signature(job))


def lost(op):
    """The chosen faces that could not be found again."""
    names = list(getattr(op, LOST, ()) or ()) if getattr(op, "Active", True) else []
    if names and is_cycle(op) and _base_names(op) != (read(op) or {}).get("names"):
        return []  # chosen again in FreeCAD's own window
    return names


def still_lost(op, job):
    """Are faces missing in the part as it is now? Not if they are back or were chosen again – then
    calculating once more is enough."""
    return bool(lost(op)) and (is_cycle(op) or bool(current(op, job)[1]))


def is_cycle(op):
    """Is it FreeCAD's drilling or tapping?"""
    return type(getattr(op, "Proxy", None)).__name__ in ("ObjectDrilling", "ObjectTapping")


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
    part, stock = part_signature(job), stock_signature(job)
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
        elif not _same(state["part"], part) or not fs.same(state.get("stock"), stock):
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
    return tr("mds.verloren", operation=op.Label, anzahl=len(lost(op)))


def _shape(job):
    from . import vierachs_schlichten as vs

    return vs._teil(job.Model.Group)


def _names(op):
    """The names in the face lists of `op`, each once."""
    return list(dict.fromkeys(n for p in FACE_LISTS for n in getattr(op, p, ()) or ()))


def current(op, job):
    """({name in the operation: name in the part as it is now}, [lost names])."""
    names = _names(op)
    state = read(op)
    faces = (state or {}).get("faces") or {}
    if not faces or _same(state["part"], part_signature(job)):
        return {n: n for n in names}, []
    found, missing = sb.find(_shape(job), {n: faces[n] for n in names if n in faces})
    missing += [n for n in names if n not in faces]
    return found, missing


def faces(op, job):
    """The chosen faces under the names they have in the part now; the lost ones are left out."""
    now, _missing = current(op, job)
    return [now[n] for n in getattr(op, "Flaechen", ()) or () if n in now]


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
    if any(old != new for old, new in found.items()):
        _following.append(op)
        try:
            for name in FACE_LISTS:
                old = list(getattr(op, name, ()) or ())
                if old:
                    setattr(op, name, [found[n] for n in old])
        finally:
            _following.pop()
        state = read(op)
        state["faces"] = {found[n]: d for n, d in state["faces"].items() if n in found}
        setattr(op, PROPERTY, _text(state))
    if part_changed(op, job):
        refresh_depths(op, job, read(op))
    return True


def remember(op, job):
    """After calculating: stores the part, the stock and the faces the path belongs to."""
    old = read(op)
    part, stock = part_signature(job), stock_signature(job)
    cycle = is_cycle(op)
    names = _base_names(op) if cycle else _names(op)
    same_part = old is not None and _same(old["part"], part)
    state = {
        "part": old["part"] if same_part else part,
        "stock": old["stock"] if old and fs.same(old.get("stock"), stock) else stock,
        "tops": _tops(job),
    }
    if same_part and set(names) == set(old.get("faces") or ()):
        state["faces"] = old["faces"]
    else:
        shape = _shape(job)
        state["faces"] = sb.describe(shape, names) if names and sb.supported(shape) else {}
    if cycle:
        state["names"], state["depth"] = names, float(op.FinalDepth)
    if old is None or any(old.get(k) != v for k, v in state.items() if k != "tops"):
        _set(op, "App::PropertyString", PROPERTY, _text(state))


def _text(state):
    return json.dumps(state, separators=(",", ":"))


def chosen(op, name):
    """A face list of the operation was set: by the user (then its names belong to the part as it is
    now, and the old descriptions are void), or by loading, undo or follow()."""
    if name not in FACE_LISTS or _following or not getattr(op, PROPERTY, ""):
        return
    document = op.Document
    if document is None or any(getattr(document, f, False) for f in ("Restoring", "Transacting")):
        return
    if "Restore" in op.State:
        return
    state = read(op)
    if state is not None and state.get("faces"):
        state["faces"] = {}
        setattr(op, PROPERTY, _text(state))


# --- Calculating again --------------------------------------------------------------------------


def refresh_depths(op, job, state):
    """The final depth from the faces again (each module knows how: _endtiefe), and a fixed start
    depth along with it."""
    depth_of = getattr(sys.modules.get(type(op.Proxy).__module__), "_endtiefe", None)
    if depth_of is None:
        return
    start, final = float(op.StartDepth), float(op.FinalDepth)
    if not any(name == "StartDepth" for name, _expression in op.ExpressionEngine):
        for old, new in zip(state.get("tops") or (), _tops(job), strict=False):
            if abs(start - old) < 1e-6:
                op.StartDepth = new
                break
    depth_of(op, job)
    if float(op.StartDepth) == start and float(op.FinalDepth) != final and _fixed_start(op, state):
        op.StartDepth = start + float(op.FinalDepth) - final


def _fixed_start(op, state):
    """Is the start depth a number of its own – neither tied to the stock nor at one of the tops?"""
    if any(name == "StartDepth" for name, _expression in op.ExpressionEngine):
        return False
    return all(abs(float(op.StartDepth) - top) >= 1e-6 for top in state.get("tops") or ())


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
            _follow_cycle(op, job)
            remember(op, job)
        elif shown in unknown:
            refresh_depths(op, job, {})
        op.touch()
        done.append(shown)
    return done


def _follow_cycle(op, job):
    """Drilling and tapping after the part changed: the holes under their new names, the depth as
    far from them as before. Holes that are gone, or that would need another depth than the
    others, are taken out and reported (lost)."""
    state = read(op)
    faces = state.get("faces") or {}
    if part_changed(op, job) is not True or not faces:
        _set(op, "App::PropertyStringList", LOST, [])
        return
    shape = _shape(job)
    names = _base_names(op)
    depth = float(state["depth"])
    side = _reference(faces.values(), depth)
    if names == state["names"] or any(n.startswith("?") for n in names):
        # FreeCAD puts “?” before a name it has lost itself.
        found, missing = sb.find(shape, faces)
        before = {new: faces[old]["box"][side] for old, new in found.items()}
        names = [found[n] for n in state["names"] if n in found]
    else:  # FreeCAD followed them itself, or the holes were chosen since
        missing = []
        heights = {round(d["box"][side], 4) for d in faces.values()}
        before = dict.fromkeys(names, heights.pop()) if len(heights) == 1 else {}
    shift = {
        n: round(sb.box(shape, n)[side] - height, 4) for n, height in before.items() if n in names
    }
    if shift:
        usual = Counter(shift.values()).most_common(1)[0][0]
        wrong = [n for n in shift if abs(shift[n] - usual) > 1e-3]
        names = [n for n in names if n not in wrong]
        missing += wrong
        if abs(float(op.FinalDepth) - depth) < 1e-6 and abs(usual) > 1e-4:  # else: set by hand
            op.setExpression("FinalDepth", None)
            op.FinalDepth = depth + usual
    if names != _base_names(op):
        op.Base = [(job.Model.Group[0], tuple(names))] if names else []
    _set(op, "App::PropertyStringList", LOST, missing)


def _reference(faces, depth):
    """What the depth of a cycle is measured from, as an index into the box of its holes: a centre
    drill stays near the edge (5: top), everything else at the bottom (2)."""
    middle = max((f["box"][2] + f["box"][5]) / 2 for f in faces)
    return 5 if depth > middle else 2
