# Sechskant auf der Drehmaschine mit C und Y (W-006 4.3.2, Szenario): Welle Ø 30 × 80 längs X,
# vorne auf 20 mm ein Sechskant SW 24; die Beispiel-Drehmaschine ist offen, T1 der Standardfräser
# Ø 12 („Planen“) im Halter „VDI30 angetrieben radial“. Die Stirnfläche angeklickt, Stange
# Ø 32, „Weiter“; „Rundum schruppen“ und „Rundum schlichten“ aus. Ein Klick auf alle sechs
# Flächen: „Plan indexiert“ geht an, die Vorschau sagt „→ 6 Flächen: …“. „Anlegen“: „Plan
# indexiert T1“, sechs feste Stellungen der Rundachse (60° auseinander). „Auf der Maschine
# prüfen“: „Alle Achsen bleiben in ihren Grenzen.“, „Nichts berührt sich“, am Ende „nirgends ins
# Teil“ – der Sechskant eben bis in die Ecken.
import math

import FreeCAD
import FreeCADGui as Gui
import Part
from PySide import QtCore

V = FreeCAD.Vector


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:  # Sprachwahl beim ersten Start
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 500

    from camaddon import beispielmaschine, gui_reichweite, gui_vierachs
    from camaddon import vierachs_operation as vo
    from camaddon import vierachs_plan as vplan
    from camaddon import vierachs_rohteil as vr
    from camaddon import werkzeuge as wz

    t1 = wz.standardwerkzeug()
    t1.laenge_spindelnase = 125
    bibliothek = wz.Bibliothek([t1])
    t1.halter = bibliothek.neuer_halter("vdi30_radial").kennung
    bibliothek.speichern()

    asm, _maschine = beispielmaschine.lade(beispielmaschine.DREHMASCHINE)
    yield from h.warte_auf(lambda: FreeCAD.ActiveDocument is asm.Document)
    yield 300

    doc = FreeCAD.newDocument("Sechskant")
    doc.UndoMode = 1
    teil = doc.addObject("Part::Feature", "Welle")
    ecke = 12.0 / math.cos(math.radians(30))  # SW 24: die Ecken 13,86 von der Achse
    sechseck = Part.makePolygon(
        [V(60, ecke * math.cos(math.radians(k * 60)), ecke * math.sin(math.radians(k * 60)))
         for k in range(7)]
    )  # fmt: skip
    kant = Part.Face(sechseck).extrude(V(20, 0, 0))
    vorne = Part.makeCylinder(16, 20, V(60, 0, 0), V(1, 0, 0)).cut(kant)
    teil.Shape = Part.makeCylinder(15, 80, V(), V(1, 0, 0)).cut(vorne).removeSplitter()
    doc.recompute()
    stirn = next(
        f"Face{i + 1}"
        for i, f in enumerate(teil.Shape.Faces)
        if vr.ist_eben(f)
        and (vr.aussennormale(f) - V(1, 0, 0)).Length < 1e-9
        and f.CenterOfMass.x > 79
    )
    flaechen = [
        f"Face{i + 1}"
        for i, f in enumerate(teil.Shape.Faces)
        if vr.ist_eben(f) and abs(vr.aussennormale(f).x) < 1e-9
    ]
    h.pruefe(len(flaechen) == 6, f"Flächen: {flaechen}")
    Gui.activateWorkbench("CAMWorkbench")
    Gui.ActiveDocument.ActiveView.viewIsometric()
    Gui.SendMsgToActiveView("ViewFit")
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, teil.Name, stirn)
    yield 500

    Gui.runCommand("CamAddon_Vierachs")
    yield 1500
    panel = gui_vierachs.VierachsPanel.offen
    h.pruefe(panel is not None and panel.job is not None, "kein Fenster oder kein Job")
    if panel is None or panel.job is None:
        return
    panel.feld_stange.setText("32")
    yield from h.warte_auf(lambda: not panel._uhr.isActive(), 3000)
    yield from h.warte_auf(lambda: not (panel.einfahren and panel.einfahren.laeuft()), 3000)
    h.pruefe(panel.buchstabe() == "C", f"Rundachse {panel.buchstabe()}")
    h.pruefe(panel.accept() is False, "„Weiter“ schließt das Fenster")
    # „Weiter“ zeigt Schritt 2 erst, wenn die Nebenrechner vorab fertig sind (seit 2026-11-27).
    yield from h.warte_auf(lambda: panel.seite == 2, 120000)
    yield 300
    h.pruefe(panel.seite == 2, f"Seite {panel.seite}")
    panel.mit_schruppen.setChecked(False)
    panel.mit_schlichten.setChecked(False)
    yield 300

    # --- Die sechs Flächen: „Plan indexiert“ ---------------------------------------------
    job = panel.job
    klon = vr.modell(job)
    for name in flaechen:
        Gui.Selection.addSelection(doc.Name, klon.Name, name)
    yield 500
    h.pruefe(sorted(panel.flaechen()) == sorted(flaechen), f"gewählt: {panel.flaechen()}")
    h.pruefe(panel.mit_plan.isChecked(), "„Plan indexiert“ mit dem Sechskant aus")
    h.pruefe(panel.planfraeser() is not None and panel.planfraeser().nummer == 1, "nicht T1")
    yield from h.warte_auf(lambda: panel.vorschau_plan is not None, 60000)
    text = panel.ergebnis_plan.text()
    h.pruefe(text.startswith("→ 6 Flächen: "), f"Vorschau: {text!r}")
    h.pruefe(not panel.hinweis_bearbeitung.text(), f"rot: {panel.hinweis_bearbeitung.text()!r}")
    # Grenzt dieselbe Stirnseite an mehrere Ebenen, steht es einmal da, nicht je Ebene ein Satz
    # (bis 0.364 sechsmal „In einer Stellung: … mit dem Umfang, FaceN mit der Stirn.“).
    grund = panel.plan_stirnseite_grund.text()
    if panel.plan_stirnseite_grund.isVisible():
        h.pruefe(
            grund.count("In einer Stellung") == 1 and "Ebenen mit der Stirn" in grund,
            f"Stirnseite: {grund!r}",
        )
        h.pruefe(
            panel.plan_stirnseite_grund.toolTip().count("In einer Stellung") >= 2,
            f"Stirnseite, unter der Maus: {panel.plan_stirnseite_grund.toolTip()!r}",
        )
    # Fehlt der Fräser zum Entgraten, führt der Satz dazu gleich in die Werkzeugverwaltung.
    entgrat = panel.entgrat_grund.text()
    if "braucht einen Fasenfräser" in entgrat:
        h.pruefe('href="werkzeug:0"' in entgrat, f"Entgraten ohne Verweis: {entgrat!r}")
    from camaddon.gui_teile import blaettere_zu

    blaettere_zu(panel.mit_plan)
    yield 300
    h.bild("1_sechskant", panel.form)

    # --- Anlegen ------------------------------------------------------------------------------
    panel.accept()
    yield 2500
    h.pruefe(gui_vierachs.VierachsPanel.offen is None, "Fenster noch offen")
    ops = [o for o in job.Operations.Group if vo.ist_rundum(o)]
    plan = next((o for o in ops if vplan.ist_plan(o)), None)
    h.pruefe(plan is not None and plan.Label == "Plan indexiert T1", f"Operationen: {ops}")
    if plan is None:
        return
    schnitte = [b for b in plan.Path.Commands if b.Name == "G1"]
    c_werte = {round(b.Parameters.get("C", 0.0) % 360.0, 3) % 360.0 for b in schnitte}
    h.pruefe(len(c_werte) == 6, f"C: {sorted(c_werte)}")
    Gui.Selection.clearSelection()
    Gui.SendMsgToActiveView("ViewFit")
    yield 500
    h.bild("2_angelegt")

    # --- Auf der Maschine prüfen -----------------------------------------------------------
    FreeCAD.setActiveDocument(doc.Name)
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(job)
    yield 400  # 1.1.3 verarbeitet die Auswahl verzögert
    QtCore.QTimer.singleShot(0, lambda: Gui.runCommand("CamAddon_AufMaschinePruefen"))
    yield from h.warte_auf(lambda: gui_reichweite.PruefPanel.offen is not None, 120000)
    pruef = gui_reichweite.PruefPanel.offen
    h.pruefe(pruef is not None, "„Auf der Maschine prüfen“ öffnet kein Fenster")
    if pruef is None:
        return
    yield 1000
    h.pruefe(
        pruef.urteil.text() == "Alle Achsen bleiben in ihren Grenzen.",
        f"Urteil: {pruef.urteil.text()!r}",
    )
    k = pruef.kollision
    pruef.urteil_kollision.linkActivated.emit("kollision:pruefen")
    yield from h.warte_auf(lambda: not k.laeuft and k.ergebnis is not None, 300000)
    yield 300
    h.pruefe(
        k.urteil.text().startswith("Nichts berührt sich"),
        f"Kollision: {k.urteil.text()!r} {[b.text() for b in k.ergebnis.befunde][:2]}",
    )
    spieler = pruef.abspieler
    spieler.setze_zeit(spieler.abfahrt.dauer)
    yield from h.warte_auf(lambda: spieler.rest.text().startswith("Am Ende"), 300000)
    rest = spieler.rest.text()
    h.pruefe(rest.startswith("Am Ende bleiben") and "nirgends ins Teil" in rest, f"{rest!r}")
    Gui.SendMsgToActiveView("ViewFit")
    spieler.knopf_hinsehen.click()
    yield 800
    h.bild("3_am_ende_farben")
    pruef.reject()
    yield 500
    FreeCAD.closeDocument(doc.Name)
    yield 300
