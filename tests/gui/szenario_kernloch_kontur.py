# Kernlöcher neben einer Tasche (Alltagsteile, 2026-11-27: ein Gehäuse mit tiefer Tasche und vier
# M5-Kernlöchern im Rand): Klotz 120 × 80 × 40 aus Alu, Tasche 100 × 60 × 30 mit Eckradius 6,
# in den Ecken vier Ø 4,2 × 10 mit Bohrspitze; Werkzeuge: die Starterkiste (kein Bohrer Ø 4,2).
# „Alles vorschlagen“: Die Kontur ist angehakt (das Aufmaß an den Taschenwänden) – um die
# Kernlöcher fährt sie mit dem Ø 12 nicht. Bis 0.397.2 zählten sie trotzdem als fertig: nichts
# orange, kein Knopf, die Löcher fehlten im Programm. Jetzt: „… werden so nicht fertig“ mit dem
# Knopf „Bohrer Ø 4,2 anlegen“; geklickt: „Bohren“ angehakt, nichts mehr unfertig, und „Nicht
# dabei – Bohrung fräsen …“ steht nicht mehr da.
import FreeCAD
import FreeCADGui as Gui
import Part

V = FreeCAD.Vector
NEUES_FENSTER = True  # die Schritte mit „Alles vorschlagen“


def _teil():
    import math

    klotz = Part.makeBox(120, 80, 40)
    r = 6.0
    tasche = Part.makeBox(100 - 2 * r, 60, 31, V(10 + r, 10, 10))
    tasche = tasche.fuse(Part.makeBox(100, 60 - 2 * r, 31, V(10, 10 + r, 10)))
    for x in (10 + r, 110 - r):
        for y in (10 + r, 70 - r):
            tasche = tasche.fuse(Part.makeCylinder(r, 31, V(x, y, 10)))
    klotz = klotz.cut(tasche)
    hoehe = 2.1 / math.tan(math.radians(59))
    for x, y in ((5, 5), (115, 5), (5, 75), (115, 75)):
        loch = Part.makeCylinder(2.1, 11, V(x, y, 41), V(0, 0, -1))
        loch = loch.fuse(Part.makeCone(2.1, 0, hoehe, V(x, y, 30), V(0, 0, -1)))
        klotz = klotz.cut(loch)
    return klotz.removeSplitter()


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:  # Sprachwahl beim ersten Start
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 500

    from camaddon import gui_bearbeitung
    from camaddon import werkzeuge as wz

    wz.Bibliothek(wz.starterkiste()).speichern()
    doc = FreeCAD.newDocument("Kernloch")
    doc.UndoMode = 1
    teil = doc.addObject("Part::Feature", "Gehaeuse")
    teil.Shape = _teil()
    doc.recompute()
    Gui.activateWorkbench("CAMWorkbench")
    Gui.activeDocument().activeView().viewIsometric()
    Gui.SendMsgToActiveView("ViewFit")
    Gui.Selection.addSelection(doc.Name, teil.Name)
    yield 500
    gui_bearbeitung.nullpunkt_vorgeben(None)
    Gui.runCommand("CamAddon_Bearbeitung")
    yield from h.warte_auf(lambda: gui_bearbeitung.BearbeitungPanel.offen is not None, 60000)
    yield 2000
    panel = gui_bearbeitung.BearbeitungPanel.offen
    h.pruefe(panel is not None and panel.job is not None, "kein Fenster oder kein Job")
    if panel is None or panel.job is None:
        return

    def fertig():
        return not panel.vorschau_laeuft() and all(
            b.vorschau is not None or not b.aktiv() or b.gerechnet for b in panel.bloecke
        )

    panel.knopf_alles.click()
    yield 1500
    yield from h.warte_auf(fertig, 600000)
    yield 2000
    h.pruefe(panel.kontur.aktiv(), "Kontur nicht angehakt – der Fall ist nicht nachgestellt")
    knopf = panel.unfertig_knopf.text() if not panel.unfertig_angebot.isHidden() else ""
    h.pruefe(
        not panel.unfertig.isHidden() and knopf == "Bohrer Ø 4,2 anlegen",
        f"nicht fertig: {panel.unfertig.text()!r}, Knopf {knopf!r}",
    )
    h.bild("1_uebersicht", panel.form)
    if knopf:
        panel.unfertig_knopf.click()
        yield 2000
        yield from h.warte_auf(fertig, 600000)
        yield 2000
        h.pruefe(panel.bohren.aktiv(), "Bohren nach dem Klick nicht angehakt")
        h.pruefe(panel.unfertig.isHidden(), f"noch unfertig: {panel.unfertig.text()!r}")
        # „Bohrung fräsen“ kam nicht in die Ø 4,2 – jetzt bohrt sie „Bohren“: Unter „Nicht dabei“
        # steht es nicht mehr, als fehle noch etwas.
        uebersicht = panel.uebersicht_text.text()
        h.pruefe("Nicht dabei" not in uebersicht, f"Nicht dabei bleibt: {uebersicht!r}")
        h.bild("2_bohrer_angelegt", panel.form)
    panel.reject()
    yield 500
    Gui.getDocument(doc.Name).Modified = False
    FreeCAD.closeDocument(doc.Name)
    yield 300
