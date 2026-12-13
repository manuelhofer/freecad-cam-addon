# „Auf der Maschine prüfen“, wenn die Datei der Maschine schon unsichtbar offen ist (Manuel,
# 2026-12-13: „manchmal … lädt er die Maschine nicht“): Der Job hat seine Maschine (Schritt 1
# des Assistenten). Rechnet das Addon vorher etwas mit ihr (maschinenzugang – der Materialstand
# beim Anlegen), öffnet es ihre Datei ohne 3D-Ansicht und lässt sie offen. Das Fenster muss ihr
# dann eine Ansicht geben: Die Maschine steht im Bild, Teil und Werkzeug darin.
import os
import tempfile

import FreeCAD
import FreeCADGui as Gui
from PySide import QtCore

KONTUR = ["G0 X0 Y0 Z25", "G0 Z21", "G1 Z18 F5", "G1 X100 F20", "G1 Y60", "G0 Z25"]


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:  # Sprachwahl beim ersten Start
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 500

    import Path.Main.Job as PathJob
    import Path.Op.Custom as PathCustom

    from camaddon import beispielmaschine, gui_abfahren, gui_reichweite
    from camaddon import reichweite as rw

    asm, _maschine = beispielmaschine.lade(beispielmaschine.FRAESE_3)
    yield from h.warte_auf(lambda: FreeCAD.ActiveDocument is asm.Document)
    datei = os.path.join(tempfile.mkdtemp(), "Fraese.FCStd")
    asm.Document.saveAs(datei)
    FreeCAD.closeDocument(asm.Document.Name)
    yield 300

    teil = FreeCAD.newDocument("Teil")
    quader = teil.addObject("Part::Box", "Quader")
    quader.Length, quader.Width, quader.Height = 100, 60, 20
    teil.recompute()
    job = PathJob.Create("Job", [quader])
    kontur = PathCustom.Create("Kontur")
    kontur.Gcode = KONTUR
    teil.recompute()
    rw.merke_maschine(job, datei)
    yield 300

    # Wie maschinenzugang._maschine: unsichtbar geöffnet und offen gelassen.
    maschine = FreeCAD.openDocument(datei, True)
    FreeCAD.setActiveDocument(teil.Name)
    yield 300
    h.pruefe(
        gui_abfahren.ansicht_von(maschine) is None,
        "Voraussetzung: die unsichtbar geöffnete Maschine hat schon eine Ansicht",
    )

    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(job)
    yield 400
    QtCore.QTimer.singleShot(0, lambda: Gui.runCommand("CamAddon_AufMaschinePruefen"))
    yield from h.warte_auf(lambda: gui_reichweite.PruefPanel.offen is not None)
    panel = gui_reichweite.PruefPanel.offen
    h.pruefe(panel is not None, "„Auf der Maschine prüfen“ öffnet kein Fenster")
    if panel is None:
        return
    yield 1500
    ansicht = gui_abfahren.ansicht_von(maschine)
    h.pruefe(ansicht is not None, "die Maschine hat keine 3D-Ansicht bekommen")
    h.pruefe(FreeCAD.ActiveDocument is maschine, "die Maschine ist nicht vorn")
    h.pruefe(panel.bild is not None, "kein Bild (Teil, Werkzeug, Bahn) in der Ansicht")
    h.bild("1_maschine_sichtbar")

    panel.reject()
    yield 800
    for name in list(FreeCAD.listDocuments()):
        FreeCAD.closeDocument(name)
    yield 300
