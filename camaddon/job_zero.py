# SPDX-License-Identifier: LGPL-2.1-or-later
"""Keeps a job's zero at the document origin, where the whole add-on measures from.

Since the weekly build of 2026-12-16 a CAM job has a zero of its own (`job.Zero`), and "Set
origin" moves that zero instead of the part. FreeCAD's own operations then keep their paths
relative to the zero, while the add-on (paths, remaining material, collision, setup sheet,
program) reads the coordinates of the document: both would be apart by the shift.

`reset_zero` turns the new way into the former one: part, stock and what lies on the part move so
that the zero comes to rest at the origin. Nothing changes on the part itself, and every path keeps
its place on it. This happens

- at once when the zero of a job with operations of the add-on is moved (`observe`), and
- for every job when a window of the add-on opens (`reset_zeros`).

A zero that is turned as well is left alone: the stock would have to be turned with it. Then, and
for an operation on a work plane of FreeCAD, the program leaves the operation out and says why
(`is_shifted`, used by `postprozessor`). Older versions have no job zero; nothing happens there.
"""

import FreeCAD

from . import modellstand
from .job_operationen import operationen_von
from .sprache import tr

TOLERANCE = 1e-7  # mm and the parts of the rotation: below it, a zero counts as not moved

_observer = []
_pending = set()  # (document name, job name): zeros to look at once FreeCAD is done with its step


def is_shifted(placement):
    """Does this placement shift or turn anything?"""
    return placement is not None and not placement.isIdentity(TOLERANCE)


def moved_zero(job):
    """The placement of the job's zero if it is away from the document origin, else None."""
    zero = getattr(job, "Zero", None)
    placement = getattr(zero, "Placement", None)
    return FreeCAD.Placement(placement) if is_shifted(placement) else None


def has_own_operations(job):
    """Does the job hold an operation of the add-on, or is it a plane or setup of another job?"""
    if getattr(job, "Grundjob", None) is not None:
        return True
    group = operationen_von(job)
    package = __name__.split(".")[0] + "."
    return any(
        type(getattr(part, "Proxy", None)).__module__.startswith(package)
        for operation in group
        for part in (operation, getattr(operation, "Base", None))
    )


def _objects_to_move(job):
    """The models, the stock and what FreeCAD keeps on the part unattached (work planes, shapes)."""
    import Path.Main.Job as PathJob

    objects = list(job.Model.Group)
    if getattr(job, "Stock", None) is not None:
        objects.append(job.Stock)
    others = getattr(PathJob, "objectsInModelFrame", None)
    return objects + (others(job) if others is not None else [])


def _move_start_points(job, back):
    """Start and end points are kept in document coordinates: they move along with the part."""
    import Path.Main.Job as PathJob

    for operation in operationen_von(job):
        for name in getattr(PathJob, "WORLD_POINTS", ()):
            point = getattr(operation, name, None)
            if isinstance(point, FreeCAD.Vector):
                setattr(operation, name, back.multVec(point))


def _adjust_planes(job, zero, back):
    """Tilted planes and further setups know their place in the base job (`Ebene`)."""
    if getattr(job, "Grundjob", None) is not None and hasattr(job, "Ebene"):
        job.Ebene = FreeCAD.Placement(job.Ebene).multiply(zero)
    for other in job.Document.Objects:
        if getattr(other, "Grundjob", None) == job and hasattr(other, "Ebene"):
            other.Ebene = back.multiply(FreeCAD.Placement(other.Ebene))


def reset_zero(job):
    """Moves part and stock so that the job's zero lies at the document origin; True if it did.

    One undo step of its own – or part of the step that is open, as while FreeCAD's job window is
    showing: its Cancel then takes back both."""
    zero = moved_zero(job)
    if zero is None or not zero.Rotation.isIdentity(TOLERANCE):
        return False
    document = job.Document
    own_step = not document.HasPendingTransaction
    if own_step:
        document.openTransaction(tr("nullpunkt.schritt"))
    try:
        back = zero.inverse()
        for thing in _objects_to_move(job):
            thing.Placement = back.multiply(thing.Placement)
        _move_start_points(job, back)
        _adjust_planes(job, zero, back)
        job.Zero.Placement = FreeCAD.Placement()
        for operation in operationen_von(job):
            operation.touch()
        document.recompute()
        modellstand.carried(job)
    except Exception:
        if own_step:
            document.abortTransaction()
        raise
    if own_step:
        document.commitTransaction()
    FreeCAD.Console.PrintMessage(tr("nullpunkt.verschoben", job=job.Label) + "\n")
    return True


def reset_zeros(document):
    """`reset_zero` for every job of the document – when a window of the add-on opens."""
    from . import job_schnittwerte as js

    return [job for job in js.jobs(document) if reset_zero(job)]


class _Observer:
    """Notices a moved zero. The work itself waits until FreeCAD has finished its own step."""

    def slotChangedObject(self, obj, prop):
        if prop != "Placement" or obj.TypeId != "Part::LocalCoordinateSystem":
            return
        document = obj.Document
        if document.Restoring or not is_shifted(obj.Placement):  # not while a file is loading
            return
        for job in obj.InList:
            if getattr(job, "Zero", None) == obj and has_own_operations(job):
                _schedule(document.Name, job.Name)

    def slotUndoDocument(self, document):
        """An undo that brings a moved zero back is what the user wants: leave it."""
        _pending.difference_update({entry for entry in _pending if entry[0] == document.Name})

    slotRedoDocument = slotUndoDocument


def _schedule(document_name, job_name):
    from PySide import QtCore

    if (document_name, job_name) not in _pending:
        _pending.add((document_name, job_name))
        # An undo in the meantime takes the entry out again (slotUndoDocument).
        QtCore.QTimer.singleShot(0, lambda: _later(document_name, job_name))


def _later(document_name, job_name):
    if (document_name, job_name) not in _pending:
        return
    _pending.discard((document_name, job_name))
    if document_name in FreeCAD.listDocuments():
        job = FreeCAD.getDocument(document_name).getObject(job_name)
        if job is not None:
            reset_zero(job)


def observe():
    """Registers the observer once (gui_start.starten)."""
    if not _observer:
        _observer.append(_Observer())
        FreeCAD.addDocumentObserver(_observer[0])
