# „Bearbeitung (Fräsen)“ an einer offenen Nut (W-006 4.1 Punkt 6, P-2026-10-01-47): Platte
# 60 × 40 × 20 mit einer Nut 16 breit, 8 tief, längs X ganz durch – an beiden Enden offen; T1 der
# Standardfräser Ø 12 (ae 1,5, ap 25). Eine Wand anklicken: In der Liste „offene Nut 16 × 60,
# Grund 12“; Nut gegen Kontur: Die Bögen (P-2026-10-02-22) rücken nach der Last vor
# (P-2026-10-02-56: im Mittel ae – in der schmalen Nut 0,58 mm); den Haken hat die schnellere,
# beide Zeilen sagen es („→ 1 Nut, 1 Lage, … Bögen, etwa …“). Den Grund dazu: Räumen schnitte in der Nut in voller Breite und tritt
# nicht an – die Nut fräst ihn. „Anlegen“: nur „Nut T1“ mit Endtiefe 12. „Auf der Maschine
# prüfen“: am Ende nirgends ins Teil.
import re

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

    from camaddon import beispielmaschine, gui_bearbeitung, gui_reichweite
    from camaddon import nut as nu
    from camaddon import raeumen as ra
    from camaddon import werkzeuge as wz

    t1 = wz.standardwerkzeug()
    wz.Bibliothek([t1]).speichern()

    doc = FreeCAD.newDocument("NutOffen")
    doc.UndoMode = 1
    teil = doc.addObject("Part::Feature", "Platte")
    teil.Shape = Part.makeBox(60, 40, 20).cut(Part.makeBox(60, 16, 8, V(0, 12, 12)))
    teil.Shape = teil.Shape.removeSplitter()
    doc.recompute()
    grund = next(
        (
            f"Face{i + 1}"
            for i, f in enumerate(teil.Shape.Faces)
            if abs(f.BoundBox.ZMin - 12) < 1e-6 and abs(f.BoundBox.ZMax - 12) < 1e-6
        ),
        None,
    )
    wand = next(
        (
            f"Face{i + 1}"
            for i, f in enumerate(teil.Shape.Faces)
            if isinstance(f.Surface, Part.Plane)
            and abs(f.BoundBox.YMin - 28) < 1e-6
            and abs(f.BoundBox.YMax - 28) < 1e-6
            and f.BoundBox.ZMin > 11.9
        ),
        None,
    )
    h.pruefe(grund is not None and wand is not None, f"Grund {grund}, Wand {wand}")
    if grund is None or wand is None:
        return
    Gui.activateWorkbench("CAMWorkbench")
    Gui.SendMsgToActiveView("ViewFit")
    Gui.Selection.addSelection(doc.Name, teil.Name, wand)
    yield 500

    # Die Koordinaten dieses Szenarios gelten im Modell – nicht an der Mitte oben, die neue
    # Vorgabe (P-2026-10-02-49).
    gui_bearbeitung.nullpunkt_vorgeben(None)
    Gui.runCommand("CamAddon_Bearbeitung")
    yield 2000
    panel = gui_bearbeitung.BearbeitungPanel.offen
    h.pruefe(panel is not None and panel.job is not None, "kein Fenster oder kein Job")
    if panel is None or panel.job is None:
        return
    job = panel.job
    nut_block, raeumen, kontur = panel.nut, panel.raeumen, panel.kontur

    # --- Eine Wand: Nut gegen Kontur -------------------------------------------------------------
    yield from h.warte_auf(
        lambda: nut_block.vorschau is not None and kontur.vorschau is not None, 180000
    )
    yield 1500
    text = nut_block.ergebnis.text()
    print(ascii(f"Nut an der Wand: {text}"))
    print(ascii(f"Kontur an der Wand: {kontur.ergebnis.text()}"))
    h.pruefe(nut_block.aktiv() != kontur.aktiv(), "Wand: nicht genau eine angehakt")
    h.pruefe(re.match(r"→ 1 Nut, 1 Lage, \d+ Bögen, etwa ", text), f"Nut an der Wand: {text!r}")
    sieger, zweite, name = (
        (nut_block, kontur, "Kontur") if nut_block.aktiv() else (kontur, nut_block, "Nut")
    )
    h.pruefe(
        f"die schnellste; {name} wäre" in sieger.ergebnis.text()
        and "% langsamer als " in zweite.ergebnis.text(),
        f"Wand: {sieger.ergebnis.text()!r} / {zweite.ergebnis.text()!r}",
    )
    h.pruefe(not nut_block.hinweis.text(), f"rot: {nut_block.hinweis.text()!r}")
    liste = panel.flaechen_liste.item(0).text() if panel.flaechen_liste.count() else ""
    h.pruefe(liste.endswith("offene Nut 16 × 60\xa0mm, Grund 12\xa0mm"), f"Liste: {liste!r}")
    h.bild("1_wand", panel.form)

    # --- Der Grund statt der Wand: Räumen tritt nicht an ---------------------------------------
    panel.flaeche_umschalten(wand)
    panel.flaeche_umschalten(grund)
    yield 300
    yield from h.warte_auf(
        lambda: nut_block.vorschau is not None and raeumen.vorschau is not None, 180000
    )
    yield 1500
    h.pruefe(nut_block.aktiv() and not raeumen.aktiv(), "Grund: die Nut nicht der Sieger")
    # Seit P-2026-10-02-89 tritt das Räumen am Grund der offenen Nut adaptiv an (kein
    # Vollschnitt mehr) und verliert nach der Zeit gegen die Nut.
    h.pruefe(
        "adaptiv" in raeumen.ergebnis.text() and "so lang wie Nut" in raeumen.ergebnis.text(),
        f"Räumen am Grund: {raeumen.ergebnis.text()!r}",
    )
    h.bild("2_grund", panel.form)

    # --- Anlegen ------------------------------------------------------------------------------
    h.pruefe(panel.accept() is True, "„Anlegen“ ging nicht")
    yield 2500
    ops = list(job.Operations.Group)
    nuten = [o for o in ops if nu.ist_nut(o)]
    # Dazu Messstopp und „Nut schlichten“ (P-2026-10-17-41), kein Räumen.
    h.pruefe(
        len(nuten) == 1
        and [o.Label for o in ops] == ["Nut T1", "Leergang T1", "Messstopp", "Nut schlichten T1"]
        and not any(ra.ist_raeumen(o) for o in ops),
        f"Operationen: {[o.Label for o in ops]}",
    )
    if not nuten:
        return
    op = nuten[0]
    h.pruefe(abs(float(op.FinalDepth) - 12.0) < 1e-6, f"Endtiefe {op.FinalDepth}")
    h.pruefe(op.Boegen > 0, f"Bögen {op.Boegen}")
    befehle = [c.Name for c in op.Path.Commands]
    # Mit „Gleich- und Gegenlauf (Wellen)“, angehakt (P-2026-10-16-07): hin G3, zurück G2.
    h.pruefe(bool(op.Wellen), "Wellen nicht angehakt")
    h.pruefe("G3" in befehle and "G2" in befehle, "nicht in Wellen (G3 und G2)")
    Gui.Selection.clearSelection()
    Gui.SendMsgToActiveView("ViewFit")
    yield 800
    h.bild("3_angelegt")

    # --- Auf der Maschine prüfen ------------------------------------------------------------
    asm, _maschine = beispielmaschine.lade(beispielmaschine.FRAESE_3)
    yield from h.warte_auf(lambda: FreeCAD.ActiveDocument is asm.Document)
    yield 500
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
    spieler = pruef.abspieler
    fahrt = spieler.abfahrt
    spieler.setze_zeit(fahrt.dauer)
    yield from h.warte_auf(lambda: spieler.rest.text().startswith("Am Ende"), 240000)
    rest = spieler.rest.text()
    h.pruefe(rest.startswith("Am Ende bleiben") and "nirgends ins Teil" in rest, f"{rest!r}")
    Gui.SendMsgToActiveView("ViewFit")
    spieler.knopf_hinsehen.click()
    yield 800
    h.bild("4_pruefen_farben")
    pruef.reject()
    yield 500
    FreeCAD.closeDocument(doc.Name)
    yield 300
