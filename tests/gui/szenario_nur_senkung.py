# Nur die Senkung (Alltagsteile, 2026-11-27; Manuel: „ich will aber auch nur das loch herstellen“):
# Platte 120 × 60 × 15 mit einer Bohrung Ø 9 durch und einer Flachsenkung Ø 15 × 6 darüber. Nur
# die Wand der Senkung angeklickt → „Bearbeitung“ → „Weiter“. Bis 0.397.2 fragte die Seite
# „Flächen“, wie es mit der „Tasche“ weitergeht (ihr Grund fehle), und „Weiter“ blieb stehen, bis
# eine der drei Antworten geklickt war. Jetzt gehört der Grund zur Bohrung: keine Frage, „Weiter“
# geht, und eine angehakte Strategie macht die Senkung (seit 0.398 die Kontur: „Bohrung fräsen“
# nur bis 0,75 × Ø).
import FreeCAD
import FreeCADGui as Gui
import Part

V = FreeCAD.Vector
NEUES_FENSTER = True  # „Bearbeitung“ in Schritten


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
    doc = FreeCAD.newDocument("Senkung")
    doc.UndoMode = 1
    teil = doc.addObject("Part::Feature", "Platte")
    form = Part.makeBox(120, 60, 15).cut(Part.makeCylinder(4.5, 17, V(30, 30, -1)))
    teil.Shape = form.cut(Part.makeCylinder(7.5, 7, V(30, 30, 9))).removeSplitter()
    doc.recompute()
    wand = next(
        f"Face{i + 1}"
        for i, f in enumerate(teil.Shape.Faces)
        if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - 7.5) < 1e-6
    )
    Gui.activateWorkbench("CAMWorkbench")
    Gui.SendMsgToActiveView("ViewFit")
    Gui.Selection.addSelection(doc.Name, teil.Name, wand)
    yield 500
    gui_bearbeitung.nullpunkt_vorgeben(None)
    Gui.runCommand("CamAddon_Bearbeitung")
    yield from h.warte_auf(lambda: gui_bearbeitung.BearbeitungPanel.offen is not None, 60000)
    yield 2000
    panel = gui_bearbeitung.BearbeitungPanel.offen
    h.pruefe(panel is not None and panel.job is not None, "kein Fenster oder kein Job")
    if panel is None or panel.job is None:
        return
    seiten = []
    for _ in range(3):
        if not (panel.knopf_weiter.isVisible() and panel.knopf_weiter.isEnabled()):
            break
        panel.knopf_weiter.click()
        yield 1500
        yield from h.warte_auf(lambda: not panel.vorschau_laeuft(), 120000)
        seiten.append(panel.seite())
        if panel.seite() > 1:
            break
    h.bild("1_nach_weiter", panel.form)
    h.pruefe(
        not panel.tasche_box.isVisible() and seiten and seiten[-1] > 1,
        f"Seiten {seiten}, Frage zur Tasche: {panel.tasche_box.isVisible()}",
    )
    # Seit 0.398 (Manuel, 2026-11-28) fräst „Bohrung fräsen“ nur mit einem Fräser bis 0,75 × Ø –
    # der Standardfräser Ø 12 ist für die Senkung Ø 15 zu groß; die Kontur macht sie.
    form = panel._form_im_job()
    macher = [b.s.kennung for b in panel.aktive_bloecke() if wand in panel._flaechen(b, form)]
    h.pruefe(macher, f"keine angehakte Strategie macht die Senkung: {panel.aktive_bloecke()}")
    h.pruefe(panel.gewaehlte == [wand], f"gewählt: {panel.gewaehlte}")
    panel.reject()
    yield 500
    Gui.getDocument(doc.Name).Modified = False
    FreeCAD.closeDocument(doc.Name)
    yield 300
