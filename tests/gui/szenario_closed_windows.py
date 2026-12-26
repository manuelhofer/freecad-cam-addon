# A closed window leaves memory: open each window of the add-on a few times, let it work, close it,
# collect – nothing may live on. A closed "4 axes" assistant used to stay for good with its preview
# (10–15 MB each, about 160 MB with a large STL), held by its own timers.
# At the end, with no document open any more, no cache of the add-on holds a shape either – nor when
# only a machine is left that the add-on itself has opened out of sight.
# ZEITLIMIT: 400
import gc
import os
import weakref

import FreeCAD
import FreeCADGui as Gui
import Mesh
import Part
from PySide import QtCore, QtWidgets

V = FreeCAD.Vector
ROUNDS = 3


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.accept()
    yield 500

    import camaddon
    from camaddon import formteile as ft
    from camaddon import (
        gui_bearbeitung,
        gui_maschine,
        gui_start,
        gui_stl,
        gui_vierachs,
        gui_werkzeuge,
        shape_caches,
    )
    from camaddon import maschinenzugang as mz
    from camaddon import nebenrechner as nr
    from camaddon import reichweite as rw
    from camaddon import vierachs_rohteil as vr
    from camaddon import werkzeuge as wz

    wz.Bibliothek(wz.testkiste()).speichern()

    def check(name, windows):
        for _ in range(3):
            gc.collect()
            yield 200
        alive = sum(window() is not None for window in windows)
        print(f"{name}: {alive} of {len(windows)} closed windows still in memory")
        h.pruefe(not alive, f"{name}: {alive} von {len(windows)} geschlossenen Fenstern leben noch")

    # "4 axes": opened at a face, with its preview.
    doc = FreeCAD.newDocument("Welle")
    teil = doc.addObject("Part::Feature", "Welle")
    teil.Shape = (
        Part.makeCylinder(30, 60, V(40, 0, 0), V(1, 0, 0))
        .fuse(Part.makeCylinder(20, 40, V(), V(1, 0, 0)))
        .removeSplitter()
    )
    doc.recompute()
    Gui.activateWorkbench("CAMWorkbench")
    stirn = next(
        f"Face{i + 1}"
        for i, f in enumerate(teil.Shape.Faces)
        if vr.ist_eben(f) and (vr.aussennormale(f) - V(1, 0, 0)).Length < 1e-9 and f.Area > 2000
    )
    windows = []
    for _ in range(ROUNDS):
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(doc.Name, teil.Name, stirn)
        Gui.runCommand("CamAddon_Vierachs")
        yield 1200
        panel = gui_vierachs.VierachsPanel.offen
        panel.feld_stange.setText("80")
        yield 800
        panel.accept()  # the job and its stock; the second page calculates the preview
        yield 500
        yield from h.warte_auf(lambda: panel.vorschau is not None, 60000)  # noqa: B023
        h.pruefe(panel.vorschau is not None, "„4 Achsen“: keine Vorschau")
        yield 500
        windows.append(weakref.ref(panel))
        panel.reject()
        # A window that keeps FreeCAD's button box crashes FreeCAD later (gui_hilfe.dialog_schliessen).
        h.pruefe(panel._knoepfe is None, "das geschlossene Fenster hält die Knopfleiste fest")
        panel = None
        yield 1000
    yield from check("4 axes", windows)

    # "About" and the question after an STL import: modal, with the main window as parent.
    netz = doc.addObject("Mesh::Feature", "Netz")
    netz.Mesh = Mesh.createSphere(20.0, 30)
    doc.recompute()
    windows = []

    def seen_and_closed(klasse, windows):
        dialog = h.modal()
        h.pruefe(isinstance(dialog, klasse), f"{klasse.__name__} geht nicht auf")
        if dialog is not None:
            windows.append(weakref.ref(dialog))
            dialog.reject()

    about, stl = [], []
    for _ in range(ROUNDS):
        QtCore.QTimer.singleShot(300, lambda: seen_and_closed(gui_start.UeberDialog, about))
        Gui.runCommand("CamAddon_Ueber")
        yield 300
        QtCore.QTimer.singleShot(300, lambda: seen_and_closed(gui_stl.StlDialog, stl))
        h.pruefe(
            gui_stl.teil_aus_netz(doc, netz) is None, "STL-Frage abgebrochen, trotzdem ein Körper"
        )
        yield 300
    yield from check("About", about)
    yield from check("STL question", stl)

    windows = []
    for _ in range(ROUNDS):
        Gui.runCommand("CamAddon_Werkzeugverwaltung")
        yield 1200
        dialog = gui_werkzeuge.WerkzeugDialog.offen
        windows.append(weakref.ref(dialog))
        dialog.reject()
        dialog = None
        yield 700
    yield from check("Tool library", windows)
    teil = netz = None
    FreeCAD.closeDocument(doc.Name)
    doc = None

    # "Bearbeitung" at the 3-axis part, up to its preview.
    beispiele = os.path.join(camaddon.ADDON_ORDNER, "beispiele")
    doc = FreeCAD.openDocument(os.path.join(beispiele, "testteil_3achs_fraese.FCStd"))
    yield 1500
    windows = []
    for _ in range(ROUNDS):
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(doc.getObject("Body"))
        Gui.runCommand("CamAddon_Bearbeitung")
        yield 2000
        panel = gui_bearbeitung.BearbeitungPanel.offen
        for _step in range(2):
            if panel.knopf_weiter.isVisible() and panel.knopf_weiter.isEnabled():
                panel.knopf_weiter.click()
                yield 1200
                yield from h.warte_auf(lambda: not panel.vorschau_laeuft(), 60000)  # noqa: B023
        windows.append(weakref.ref(panel))
        panel.reject()
        # A window that keeps FreeCAD's button box crashes FreeCAD later (gui_hilfe.dialog_schliessen).
        h.pruefe(panel._knoepfe is None, "das geschlossene Fenster hält die Knopfleiste fest")
        panel = None
        yield 1000
    yield from check("Bearbeitung", windows)
    FreeCAD.closeDocument(doc.Name)
    doc = None

    # "Edit machine": its timer shows the row under the mouse.
    doc = FreeCAD.openDocument(os.path.join(beispiele, "grob_g550.FCStd"))
    yield 1500
    assembly = next(o for o in doc.Objects if o.isDerivedFrom("Assembly::AssemblyObject"))
    windows = []
    for _ in range(ROUNDS):
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(assembly)
        Gui.runCommand("CamAddon_MaschineBearbeiten")
        yield 1200
        panel = gui_maschine.MaschinenPanel.offen
        h.pruefe(
            panel is not None and not panel.geschlossen, "„Maschine bearbeiten“ geht nicht auf"
        )
        windows.append(weakref.ref(panel))
        panel.reject()
        panel = None
        yield 700
    yield from check("Edit machine", windows)
    h.pruefe(not QtWidgets.QApplication.activeModalWidget(), "ein Fenster steht noch offen")

    # The assistants have filled the caches; with the last document closed they are empty.
    h.pruefe(shape_caches.still_held(), "kein Zwischenspeicher gefüllt – nichts zu prüfen")
    assembly = None
    FreeCAD.closeDocument(doc.Name)
    doc = None
    h.pause_marke()
    yield 500
    yield from h.warte_auf(lambda: not shape_caches.still_held(), 20000)
    print(f"caches emptied, longest pause of the window {h.pause_seit_marke():.2f} s")
    h.pruefe(not shape_caches.still_held(), f"halten noch Formen: {shape_caches.still_held()}")
    h.pruefe(not nr.pool()._gemeinsam, "gemeinsame Daten der Nebenrechner sind noch da")
    h.pruefe(
        not any(a.dokumente for a in nr.pool()._arbeiter), "ein Nebenrechner hat noch Kopien offen"
    )

    # A job with a machine: the add-on opens the machine out of sight to calculate with it and leaves
    # it open. The part closed, the window shows no document any more: the caches are emptied.
    doc = FreeCAD.newDocument("Teil")
    teil = doc.addObject("Part::Box", "Kasten")
    job = doc.addObject("App::FeaturePython", "Job")
    job.addProperty("App::PropertyString", rw.EIGENSCHAFT_MASCHINE)
    setattr(job, rw.EIGENSCHAFT_MASCHINE, os.path.join(beispiele, "grob_g550.FCStd"))
    doc.recompute()
    mz._maschine(job, None)
    ft.vernetzt(teil.Shape, 0.1)
    # Another document still in sight: nothing is emptied.
    other = FreeCAD.newDocument("Anderes")
    FreeCAD.closeDocument(other.Name)
    yield 2500
    h.pruefe(shape_caches.still_held(), "geleert, obwohl das Teil noch offen ist")
    teil = job = None
    FreeCAD.closeDocument(doc.Name)
    doc = other = None
    h.pruefe(len(FreeCAD.listDocuments()) == 1, "die Maschine ist nicht verborgen offen geblieben")
    yield from h.warte_auf(lambda: not shape_caches.still_held(), 10000)
    h.pruefe(
        not shape_caches.still_held(),
        f"verborgene Maschine offen, noch gehalten: {shape_caches.still_held()}",
    )
