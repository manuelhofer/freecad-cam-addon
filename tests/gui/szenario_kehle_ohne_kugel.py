# Eine Kehle ohne Kugelfräser (Alltagsteile, 2026-11-27): Leiste 150 × 40 × 30 mit einer Kehle R 5
# quer über die Oberseite; Werkzeuge: die Starterkiste (kein Kugelfräser). „Alles vorschlagen“:
# Die Kehle wird nicht fertig (orange). Bis 0.397.2 bot der Knopf „„Restschlichten“ anhaken“ an –
# geklickt: kein Werkzeug, „Noch kein Fräser in der Werkzeugverwaltung“ mit „Beispiel-Werkzeuge
# anlegen“ (legte die Starterkiste ein zweites Mal an), „Anlegen“ grau. Jetzt: kein Knopf, der auf
# eine Strategie ohne Werkzeug führt, kein „Noch kein Fräser“, „Anlegen“ geht.
import FreeCAD
import FreeCADGui as Gui
import Part

V = FreeCAD.Vector
NEUES_FENSTER = True  # die Schritte mit „Alles vorschlagen“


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
    doc = FreeCAD.newDocument("Kehle")
    doc.UndoMode = 1
    teil = doc.addObject("Part::Feature", "Leiste")
    teil.Shape = Part.makeBox(150, 40, 30).cut(Part.makeCylinder(5, 42, V(120, -1, 30), V(0, 1, 0)))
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
    h.bild("1_uebersicht", panel.form)
    if not panel.unfertig_angebot.isHidden() and "anhaken" in panel.unfertig_knopf.text():
        panel.unfertig_knopf.click()
        yield 2000
        yield from h.warte_auf(fertig, 600000)
        yield 2000
        h.bild("2_angehakt", panel.form)
        ohne = [b.s.titel() for b in panel.aktive_bloecke() if b.fraeser() is None]
        h.pruefe(not ohne, f"angehakt ohne Werkzeug: {ohne}")
    h.pruefe(panel.beispiel_box.isHidden(), "„Noch kein Fräser“, obwohl die Starterkiste da ist")
    h.pruefe(panel.knopf_fertig.isEnabled(), "„Anlegen“ grau")
    panel.reject()
    yield 500
    Gui.getDocument(doc.Name).Modified = False
    FreeCAD.closeDocument(doc.Name)
    yield 300
