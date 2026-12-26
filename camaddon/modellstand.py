# SPDX-License-Identifier: LGPL-2.1-or-later
"""Which part an operation was calculated from.

FreeCAD does not recalculate the operations of the add-on when the part changes: they know their
faces by number, not by link. So each operation stores, in the hidden property “Modellstand”, the
signature of the part it was calculated from (form_signatur) and a description of its faces
(flaechen_steckbrief). When it is calculated again and the part has changed, the faces are looked
up first: renumbered ones are followed, and if one cannot be found the operation gets no path –
it must not mill another face.

Operations from files that do not have the property yet are “unknown”: they are calculated as before
and store it then. Runs without the user interface.
"""

import json

from . import flaechen_steckbrief as sb
from . import form_signatur as fs
from .sprache import tr

PROPERTY = "Modellstand"
LOST = "FlaechenVerloren"  # the chosen faces that are not in the part any more
FACE_LISTS = ("Flaechen", "RestFlaechen", "RestWaende", "GrosseFasen")

_following = []  # not empty while follow() itself writes the face lists


# --- Reading ------------------------------------------------------------------------------------


def read(op):
    """What is stored in the operation ({"part", "faces"}) – None: unknown."""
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


def part_changed(op, job):
    """Was the part changed since the operation was calculated? None: unknown."""
    state = read(op)
    return None if state is None else not _same(state["part"], part_signature(job))


def lost(op):
    """The chosen faces that could not be found again."""
    return list(getattr(op, LOST, ()) or ()) if getattr(op, "Active", True) else []


def still_lost(op, job):
    """Are faces missing in the part as it is now? Not if they are back or were chosen again – then
    calculating once more is enough."""
    return bool(lost(op)) and bool(current(op, job)[1])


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
    return True


def remember(op, job):
    """After calculating: stores the part and the faces the path belongs to."""
    old = read(op)
    part = part_signature(job)
    names = _names(op)
    unchanged = old is not None and _same(old["part"], part)
    if unchanged and set(names) == set(old.get("faces") or ()):
        return
    shape = _shape(job)
    faces = sb.describe(shape, names) if names and sb.supported(shape) else {}
    state = {"part": old["part"] if unchanged else part, "faces": faces}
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
