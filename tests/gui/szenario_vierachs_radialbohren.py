# Radial bohren auf der Drehmaschine mit C und Y (P-2026-10-02-08): Welle Ø 30 × 80 längs X,
# oben eine Sackbohrung Ø 8, 12 tief mit der Spitze eines Bohrers (118°) unten, weiter hinten
# eine durchgehende Ø 8 quer; die Beispiel-Drehmaschine ist offen, T1 ein Schaftfräser Ø 6
# („Planen“), T2 ein Bohrer Ø 8 (118°, „Bohren“), beide im Halter „VDI30 angetrieben radial“.
# Die Stirnfläche angeklickt, Stange Ø 32, „Weiter“; „Rundum schruppen“ und „Rundum schlichten“
# aus. Ein Klick auf beide Bohrungen: „Plan indexiert“ geht an, vorgewählt T2, der Bohrer
# („Vorschlag: an – 2 Querbohrungen mit … T2 … radial bohren“),
# Zustellung und Zeilenabstand grau; die Vorschau
# sagt „→ 2 Bohrungen gebohrt (von 3 Seiten), 3 Hübe, etwa …“. „Anlegen“: „Radial bohren T2“,
# die Sätze mit festem C je Seite. „Auf der Maschine prüfen“: „Alle Achsen bleiben in ihren
# Grenzen.“, am Ende „nirgends ins Teil“. Ein Doppelklick auf die Operation öffnet den
# Assistenten wieder mit dem Bohrer, „Übernehmen“ lässt sie „Radial bohren T2“.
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

    t1 = wz.Werkzeug(nummer=1, durchmesser=6, schneiden=3, schneidenlaenge=20,
                     laenge_spindelnase=125)  # fmt: skip
    t1.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.PLANEN, ae=3.6, ap=2, vc=150, fz=0.04)]
    t2 = wz.Werkzeug(nummer=2, art=wz.BOHRER, durchmesser=8, schneiden=2, schneidenlaenge=60,
                     spitzenwinkel=118.0, schneidstoff=wz.HSS,
                     laenge_spindelnase=125)  # fmt: skip
    t2.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.BOHREN, vc=25.0, fz=0.1)]
    bibliothek = wz.Bibliothek([t1, t2])
    for werkzeug in (t1, t2):
        werkzeug.halter = bibliothek.neuer_halter("vdi30_radial").kennung
    bibliothek.speichern()

    asm, _maschine = beispielmaschine.lade(beispielmaschine.DREHMASCHINE)
    yield from h.warte_auf(lambda: FreeCAD.ActiveDocument is asm.Document)
    yield 300

    doc = FreeCAD.newDocument("Radialbohren")
    doc.UndoMode = 1
    teil = doc.addObject("Part::Feature", "Welle")
    lang = 4.0 / math.tan(math.radians(59.0))  # die Spitze des Bohrers Ø 8 mit 118°
    welle = Part.makeCylinder(15, 80, V(), V(1, 0, 0))
    welle = welle.cut(Part.makeCylinder(4, 17, V(30, 0, 3)))  # Sackbohrung oben, 12 tief
    welle = welle.cut(Part.makeCone(4, 0, lang, V(30, 0, 3), V(0, 0, -1)))  # ihre Spitze
    welle = welle.cut(Part.makeCylinder(4, 40, V(55, -20, 0), V(0, 1, 0)))  # durchgehend quer
    teil.Shape = welle.removeSplitter()
    doc.recompute()
    stirn = next(
        f"Face{i + 1}"
        for i, f in enumerate(teil.Shape.Faces)
        if vr.ist_eben(f) and (vr.aussennormale(f) - V(1, 0, 0)).Length < 1e-9
    )
    bohrungen = [
        f"Face{i + 1}"
        for i, f in enumerate(teil.Shape.Faces)
        if isinstance(f.Surface, Part.Cylinder) and f.Surface.Radius < 6.0
    ]
    h.pruefe(len(bohrungen) == 2, f"Bohrungen: {bohrungen}")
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

    # --- Die beiden Bohrungen: der Bohrer vorgewählt ----------------------------------------
    job = panel.job
    klon = vr.modell(job)
    for name in bohrungen:
        Gui.Selection.addSelection(doc.Name, klon.Name, name)
    yield 500
    h.pruefe(sorted(panel.flaechen()) == sorted(bohrungen), f"gewählt: {panel.flaechen()}")
    h.pruefe(panel.mit_plan.isChecked(), "„Plan indexiert“ mit den Bohrungen aus")
    h.pruefe(panel.planfraeser() is not None and panel.planfraeser().nummer == 2, "nicht T2")
    grund = panel.plan_grund.text()
    h.pruefe(
        grund.startswith("Vorschlag: an – 2 Querbohrungen mit ") and "radial bohren" in grund,
        f"Grund: {grund!r}",
    )
    h.pruefe(
        not panel.felder_plan["zustellung_plan"].isEnabled(), "Zustellung beim Bohrer nicht grau"
    )
    yield from h.warte_auf(lambda: panel.vorschau_plan is not None, 60000)
    text = panel.ergebnis_plan.text()
    h.pruefe(
        text.startswith("→ 2 Bohrungen gebohrt (von 3 Seiten), 3 Hübe, etwa "),
        f"Vorschau: {text!r}",
    )
    h.pruefe(not panel.hinweis_bearbeitung.text(), f"rot: {panel.hinweis_bearbeitung.text()!r}")
    from camaddon.gui_teile import blaettere_zu

    blaettere_zu(panel.mit_plan)
    yield 300
    h.bild("1_radial_bohren", panel.form)

    # --- Anlegen ------------------------------------------------------------------------------
    panel.accept()
    yield 2500
    h.pruefe(gui_vierachs.VierachsPanel.offen is None, "Fenster noch offen")
    ops = [o for o in job.Operations.Group if vo.ist_rundum(o)]
    plan = next((o for o in ops if vplan.ist_plan(o)), None)
    h.pruefe(plan is not None and plan.Label == "Radial bohren T2", f"Operationen: {ops}")
    if plan is None:
        return
    h.pruefe(plan.Huebe == 3 and plan.Ebenen == 2, f"Hübe {plan.Huebe}, Ebenen {plan.Ebenen}")
    schnitte = [b for b in plan.Path.Commands if b.Name == "G1"]
    h.pruefe(len(schnitte) >= 3, f"{len(schnitte)} Sätze")
    c_werte = {round(b.Parameters.get("C", 0.0), 3) for b in schnitte}
    h.pruefe(len(c_werte) == 3, f"C je Seite fest: {sorted(c_werte)}")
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

    # --- Ändern: Doppelklick öffnet den Assistenten mit dem Bohrer ------------------------
    FreeCAD.setActiveDocument(doc.Name)
    plan.ViewObject.Proxy.doubleClicked(plan.ViewObject)
    yield 1000
    panel = gui_vierachs.VierachsPanel.offen
    h.pruefe(panel is not None and panel.zu_aendern is plan, "Doppelklick öffnet nichts")
    if panel is None:
        return
    h.pruefe(
        panel.planfraeser() is not None and panel.planfraeser().nummer == 2, "beim Ändern: Bohrer"
    )
    yield from h.warte_auf(lambda: panel.vorschau_plan is not None, 30000)
    text = panel.ergebnis_plan.text()
    h.pruefe(text.startswith("→ 2 Bohrungen gebohrt"), f"beim Ändern: {text!r}")
    h.bild("4_aendern", panel.form)
    h.pruefe(panel.accept() is True, "„Übernehmen“ ging nicht")
    yield 1500
    h.pruefe(
        plan.Label == "Radial bohren T2" and plan.Huebe == 3,
        f"nach dem Ändern: {plan.Label}, {plan.Huebe} Hübe",
    )
    FreeCAD.closeDocument(doc.Name)
    yield 300
