# SPDX-License-Identifier: LGPL-2.1-or-later
"""What does not fit in the job – each a red line with the button that fixes it (Manuel: „eine
Meldung ‚zuerst X‘ bekommt einen Knopf, der X tut“). Shown in “Write program” above the preview.

messages(job) collects them; the texts come from the modules that find the problem.
"""

import html
from dataclasses import dataclass

import FreeCAD
from PySide import QtCore, QtGui

from . import farben, r_ebene
from . import modellstand as mds
from . import schruppen_fehlt as sf
from .gui_teile import knopf
from .job_operationen import operationen_von, verschiebe_neben
from .sprache import tr

# What can do the roughing before a finishing operation (class names of the proxies).
ROUGHING = ("Raeumen", "Schruppen3D", "Nut", "Tauchfraesen", "Kontur", "PlanFraesen")


@dataclass
class Message:
    text: str
    button: str
    tooltip: str
    action: object  # called without arguments; the dialog refreshes afterwards
    closes: bool = False  # the action opens another window: close this one first
    quiet: bool = False  # not red: nothing is known to be wrong


def messages(job):
    """[Message] for the job – empty when everything fits."""
    if job is None:
        return []
    found = part_messages(job)
    for one in _jobs(job):
        found += [*_planes_r(one), *_roughing(one)]
    return found


def part_messages(job):
    """[Message] about operations that no longer fit the part or the stock – quick enough for the
    cockpit, which asks after every recompute."""
    jobs = _jobs(job)
    return [m for one in jobs for m in _lost_faces(one)] + _outdated(jobs)


def _jobs(job):
    """The job and its tilted planes: they are written as one program."""
    from . import schwenken as sw

    return sw.aufspannung_der_reihe_nach(job)


def change(document, name, action):
    """Runs `action()` as one undo step and recalculates, including what follows from it
    (gui_materialstand)."""
    from . import gui_materialstand as gms

    document.openTransaction(name)
    try:
        action()
        document.recompute()
        gms.nachrechnen(document)
    except Exception:
        document.abortTransaction()
        raise
    document.commitTransaction()


def _lost_faces(job):
    """Operations whose chosen faces are not in the changed part any more (modellstand)."""
    return [
        Message(mds.text(op), tr("mds.waehlen"), "", _edit(op, job), closes=True)
        for op in operationen_von(job)
        if mds.still_lost(op, job)
    ]


def _edit(op, job):
    from . import gui_vierachs_operation as gvo

    if mds.is_cycle(op):  # FreeCAD's own window: there the holes are chosen
        import FreeCADGui

        def choose_holes():
            # Else FreeCAD deletes an operation the user cancels the first time it is opened.
            op.ViewObject.Proxy.deleteOnReject = False
            FreeCADGui.getDocument(op.Document.Name).setEdit(op)
            mds.choosing(op, job)
            FreeCADGui.addDocumentObserver(_HolesChosen(op, job))

        return choose_holes
    return lambda: gvo.bearbeiten(op, voll=True)


class _HolesChosen:
    """Waits until FreeCAD's window of a cycle is closed and then stores which holes it has now."""

    def __init__(self, op, job):
        self.op, self.job = op, job

    def slotResetEdit(self, view):
        if getattr(view, "Object", None) is self.op:
            QtCore.QTimer.singleShot(0, self._finish)  # FreeCAD is still closing it

    def _finish(self):
        import FreeCADGui

        FreeCADGui.removeDocumentObserver(self)
        try:
            if not mds.lost(self.op):  # OK; after Cancel they are lost again
                mds.remember(self.op, self.job)
        except ReferenceError:  # the document was closed in between
            pass


def _outdated(jobs):
    """Operations calculated from an older state of the part or the stock."""
    old, unknown, pilots = [], [], []
    for job in jobs:
        its_old, its_unknown = mds.outdated(job)
        pilots += [op for op in its_old if mds.cannot_follow(mds.calculated(op), job)]
        old += [op for op in its_old if op not in pilots]
        unknown += its_unknown
    button = tr("mds.neu_rechnen")
    found = []
    if old:
        names = [op.Label for op in old]
        text = tr(
            "mds.ueberholt", anzahl=len(old), namen=", ".join(names[:3]) + ", …" * (len(names) > 3)
        )
        found.append(Message(text, button, "\n".join(names), _recalculate(jobs, button)))
    elif unknown:
        text = tr("mds.unbekannt", anzahl=len(unknown))
        tooltip = tr("mds.unbekannt.tooltip")
        found.append(Message(text, button, tooltip, _recalculate(jobs, button), quiet=True))
    for op in pilots:
        button = tr("mds.ausschalten")
        found.append(
            Message(tr("mds.vorbohren", operation=op.Label), button, "", _pause(op, button))
        )
    return found


def _recalculate(jobs, name):
    def all_jobs():
        for job in jobs:
            mds.recalculate(job)

    return lambda: change(jobs[0].Document, name, all_jobs)


def _pause(op, name):
    return lambda: change(op.Document, name, lambda: setattr(op, "Active", False))


def _planes_r(job):
    """Drilling cycles that rapid into the stock (r_ebene)."""
    button = tr("re.heben")
    return [
        Message(r_ebene.text(op, value), button, "", _lift(op, button))
        for op, value in r_ebene.problems(job)
    ]


def _lift(op, name):
    return lambda: change(op.Document, name, lambda: r_ebene.lift(op))


def _roughing(job):
    """Finishing operations with solid material in front of them (schruppen_fehlt)."""
    ops = operationen_von(job)
    found = []
    for k, op in enumerate(ops):
        if not sf.missing(op):
            continue
        paused = next((o for o in ops[:k] if _roughs(o) and not o.Active), None)
        behind = next((o for o in ops[k + 1 :] if _roughs(o) and o.Active), None)
        if paused is not None:
            button = tr("sf.einschalten", operation=paused.Label)
            action = _activate(paused, button)
        elif behind is not None:
            button = tr("sf.davor", operation=behind.Label)
            action = _move(job, behind, op, button)
        else:
            found.append(Message(sf.text(op), tr("sf.anlegen"), "", _assistant(op), closes=True))
            continue
        found.append(Message(sf.text(op), button, "", action))
    return found


def _roughs(op):
    return type(getattr(op, "Proxy", None)).__name__ in ROUGHING


def _activate(op, name):
    return lambda: change(op.Document, name, lambda: setattr(op, "Active", True))


def _move(job, op, before, name):
    return lambda: change(op.Document, name, lambda: verschiebe_neben(job, op, before, False))


def _assistant(op):
    """Opens “Machining” with the faces of `op` selected."""

    def open_():
        import FreeCADGui

        from . import vierachs_rohteil as vr
        from .job_operationen import job_von

        model = vr.modell(job_von(op))
        FreeCADGui.Selection.clearSelection()
        faces = list(getattr(op, "Flaechen", ()) or ())
        for name in faces or [""]:
            FreeCADGui.Selection.addSelection(op.Document.Name, model.Name, name)
        FreeCADGui.runCommand("CamAddon_Bearbeitung")

    return open_


class MessageBar(QtGui.QFrame):
    """The messages of a job, one line each: red text, its button on the right. Hidden when there
    are none. `changed` is emitted after a button did its work."""

    changed = QtCore.Signal()

    def __init__(self, window):
        super().__init__(window)
        self.setObjectName("jobMessages")
        red = "255, 123, 114" if farben.dunkel() else "192, 57, 43"
        self.setStyleSheet(
            f"QFrame#jobMessages {{ background-color: rgba({red}, 24);"
            f" border: 1px solid rgba({red}, 110); border-radius: 6px; }}"
        )
        self.rows = QtGui.QGridLayout(self)
        self.rows.setContentsMargins(10, 6, 10, 6)
        self.rows.setColumnStretch(0, 1)
        self.shown = []  # [Message]
        self.buttons = []
        self.hide()

    def show_for(self, job):
        """Reads the messages of `job` and shows them."""
        try:
            self.shown = messages(job)
        except Exception as error:  # noqa: BLE001 – writing the program must not fail because of it
            FreeCAD.Console.PrintWarning(f"CAM-Addon: {error}\n")
            self.shown = []
        while self.rows.count():
            widget = self.rows.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        self.buttons = []
        for row, message in enumerate(self.shown):
            label = QtGui.QLabel(html.escape(message.text))
            label.setWordWrap(True)
            label.setStyleSheet(f"color: {farben.GRAU if message.quiet else farben.ROT};")
            self.rows.addWidget(label, row, 0)
            button = knopf(message.button, message.tooltip, lambda m=message: self._run(m))
            self.rows.addWidget(button, row, 1)
            self.buttons.append(button)
        self.setVisible(bool(self.shown))

    def _run(self, message):
        for button in self.buttons:
            button.setEnabled(False)
        if message.closes:
            window = self.window()
            window.close()
            QtCore.QTimer.singleShot(0, message.action)
            return
        try:
            message.action()
        finally:
            self.changed.emit()
