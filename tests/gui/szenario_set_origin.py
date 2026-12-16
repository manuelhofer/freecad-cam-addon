# FreeCAD's "Set origin" in the job window, on a job with an operation of the add-on (weekly build
# 2026-12-16: it moves the job's own zero, no longer the part – camaddon/job_zero.py). The part must
# follow to the document origin; Cancel takes both back, OK keeps both. A job without operations of
# the add-on is left alone until "Write program" opens.
import FreeCAD
import FreeCADGui as Gui
import Part
from PySide import QtCore


def job_window(job):
    return getattr(job.ViewObject.Proxy, "taskPanel", None)


def set_origin(h, job, corner):
    """Opens the job window, picks the corner of the model and presses "Set origin"."""
    from camaddon import vierachs_rohteil as vr

    Gui.ActiveDocument.setEdit(job.Name)
    yield from h.warte_auf(lambda: job_window(job) is not None)
    model = vr.modell(job)
    name = next(
        f"Vertex{i + 1}"
        for i, v in enumerate(model.Shape.Vertexes)
        if v.Point.distanceToPoint(corner) < 1e-6
    )
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(model, name)
    yield 500
    button = job_window(job).form.setOrigin
    h.pruefe(button.isEnabled(), "“Set origin” is grey")
    button.click()
    yield 1500


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:  # language choice on the first start
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.accept()
    yield 500

    import Path.Main.Gui.Job as PathJobGui
    import Path.Main.Job as PathJob
    import Path.Op.Custom as PathCustom

    from camaddon import gui_programm, job_zero
    from camaddon import job_schnittwerte as js
    from camaddon import kontur as ko
    from camaddon import uebergabe_werkzeuge as ue
    from camaddon import vierachs_rohteil as vr
    from camaddon import werkzeuge as wz

    doc = FreeCAD.newDocument("Plate")
    doc.UndoMode = 1
    part = doc.addObject("Part::Feature", "Plate")
    plate = Part.makeBox(80, 50, 20, FreeCAD.Vector(3, 4, 0))
    part.Shape = plate.cut(Part.makeBox(30, 50, 8, FreeCAD.Vector(3, 4, 12)))
    doc.recompute()

    def new_job():
        job = PathJob.Create("Job", [part])
        job.ViewObject.Proxy = PathJobGui.ViewProvider(job.ViewObject)
        job.ViewObject.Proxy.deleteOnReject = False  # not a fresh job: Cancel must keep it
        doc.recompute()
        return job

    job = new_job()
    if not hasattr(job, "Zero"):
        return  # older versions move the part themselves
    wall = next(
        f"Face{i + 1}"
        for i, f in enumerate(part.Shape.Faces)
        if abs(f.CenterOfMass.x - 33) < 0.1 and f.BoundBox.XLength < 1e-6
    )
    cutter = wz.standardwerkzeug()
    ue.uebergeben(wz.Bibliothek([cutter]))
    use = next(iter(cutter.schnittwerte.values()))[0]
    controller = js.controller_ohne_transaktion(doc, job, cutter, use)
    contour = ko.lege_an(job, controller, 5.0, 3.0, flaechen=[wall])
    doc.recompute()
    Gui.ActiveDocument.ActiveView.viewIsometric()
    Gui.SendMsgToActiveView("ViewFit")
    words = len(contour.Path.Commands)
    h.pruefe(words > 5, f"hardly any path: {words}")
    h.bild("1_before")

    corner = FreeCAD.Vector(33, 4, 20)
    for ending in ("reject", "accept"):
        yield from set_origin(h, job, corner)
        h.pruefe(job_zero.moved_zero(job) is None, f"{ending}: the zero is not at the origin")
        box = vr.modell(job).Shape.BoundBox
        h.pruefe(
            max(abs(box.XMin + 30), abs(box.YMin), abs(box.ZMax)) < 1e-6,
            f"{ending}: the part did not follow: {box}",
        )
        h.bild(f"2_window_{ending}")
        getattr(job_window(job), ending)()
        yield 1200
        top = vr.modell(job).Shape.BoundBox.ZMax
        expected = 20.0 if ending == "reject" else 0.0
        h.pruefe(abs(top - expected) < 1e-6, f"{ending}: top of the part at {top}")
        h.pruefe(job_zero.moved_zero(job) is None, f"{ending}: the zero is left moved")
    h.pruefe(len(contour.Path.Commands) == words, "the contour has changed")
    h.bild("3_after")

    # A job of FreeCAD alone: untouched until the add-on is asked for the program.
    other = new_job()
    custom = PathCustom.Create("Custom", parentJob=other)
    custom.Gcode = ["G0 X0 Y0 Z25", "G1 Z-1 F5", "G1 X10 F20", "G0 Z25"]
    doc.recompute()
    yield from set_origin(h, other, FreeCAD.Vector(33, 4, 20))
    h.pruefe(job_zero.moved_zero(other) is not None, "a job of FreeCAD alone was changed")
    job_window(other).accept()
    yield 1000
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(other)
    QtCore.QTimer.singleShot(0, lambda: Gui.runCommand("CamAddon_ProgrammSchreiben"))
    yield from h.warte_auf(lambda: gui_programm.ProgrammDialog.offen is not None)
    yield 1500
    h.pruefe(job_zero.moved_zero(other) is None, "“Write program” left the zero moved")
    top = vr.modell(other).Shape.BoundBox.ZMax
    h.pruefe(abs(top) < 1e-6, f"“Write program”: top of the part at {top}")
    h.bild("4_program")
    gui_programm.ProgrammDialog.offen.close()
    yield 300
    FreeCAD.closeDocument(doc.Name)
    yield 300
