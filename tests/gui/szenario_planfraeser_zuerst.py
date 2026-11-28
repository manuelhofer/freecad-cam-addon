# Planfräsen nimmt den Planfräser, wenn einer da ist (Manuel, 2026-11-28: „es muss beides auswöhlbar
# sein .. aber ja planfräser ist erstmal sinnvoller“): ein Klotz 140 × 100 × 40 mit 1 mm Aufmaß, die
# Starterkiste (VHM Ø 6/12/20 und ein Messerkopf Ø 50). Vorher plante der VHM Ø 12 (110 Zeilen am Gehäuse).
# Der Schaftfräser bleibt in der Liste wählbar.
# Bilder: 1_planfraesen.
# ZEITLIMIT: 300
import FreeCAD
import FreeCADGui as Gui

NEUES_FENSTER = True


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.accept()
    yield 500

    import Part

    from camaddon import gui_bearbeitung
    from camaddon import gui_bearbeitung_beta as beta
    from camaddon import werkzeuge as wz

    wz.Bibliothek(wz.starterkiste()).speichern()
    doc = FreeCAD.newDocument("klotz")
    teil = doc.addObject("Part::Feature", "Klotz")
    teil.Shape = Part.makeBox(140, 100, 40)
    doc.recompute()
    yield 800
    Gui.activateWorkbench("CAMWorkbench")
    Gui.ActiveDocument.ActiveView.viewIsometric()
    Gui.SendMsgToActiveView("ViewFit")
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, teil.Name)
    yield 500
    Gui.runCommand("CamAddon_Bearbeitung")
    yield from h.warte_auf(lambda: gui_bearbeitung.BearbeitungPanel.offen is not None, 60000)
    yield 2000
    panel = gui_bearbeitung.BearbeitungPanel.offen
    h.pruefe(isinstance(panel, beta.BetaPanel), f"nicht in Schritten: {type(panel).__name__}")
    if not isinstance(panel, beta.BetaPanel):
        return
    panel.knopf_alles.click()
    yield from h.warte_auf(lambda: panel.seite() == beta.UEBERSICHT, 120000)
    yield from h.warte_auf(lambda: not panel._rechnet.an, 120000)
    yield 1000
    plan = panel.plan
    werkzeug = plan.fraeser()
    liste = [plan.wahl_fraeser.itemText(i) for i in range(plan.wahl_fraeser.count())]
    print(ascii(f"PF aktiv {plan.aktiv()} Fraeser {getattr(werkzeug, 'name', None)} Liste {liste}"))
    h.pruefe(plan.aktiv(), "Planfräsen nicht angehakt")
    h.pruefe(
        werkzeug is not None and werkzeug.art == wz.PLANFRAESER,
        f"Planfräsen mit {getattr(werkzeug, 'name', None)} statt dem Planfräser",
    )
    h.pruefe(
        any(w.art == wz.SCHAFTFRAESER for w in plan._fraeser), "kein Schaftfräser mehr wählbar"
    )
    h.bild("1_planfraesen")
    panel.reject()
    yield 500
