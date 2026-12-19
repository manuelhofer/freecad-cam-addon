# „Bearbeitung (Fräsen)“ – der Assistent für ein Teil im Quader (W-006 S3c, S3h). Block 60 × 40 × 20
# mit einer 5 mm höheren Insel 10 × 20 links (seit P-2026-10-17-18: ein Absatz am Rand wäre kein
# Planfräsen mehr, Manuel), T1 Manuels Standardfräser Ø 12. Über der
# Fläche stehen 6 mm: Das Planfräsen wählt nach der Zeit „Schruppen“ (ae 1,5, ap 25: eine Lage)
# statt „Planen“ (ae 8,4, ap 1,2: fünf; P-2026-10-02-54). Die Fläche bei z = 20 anklicken, den
# Knopf drücken: Der Job mit dem
# Rohteil (1 mm Aufmaß) entsteht sofort, die Fläche steht grün in der Liste, die Vorschau sagt
# „→ 1 Lage, 50 Zeilen“ (die erste und letzte greifen an den offenen Seiten nur so breit ins
# Rohteil, dass Breite · Tiefe nicht über ae · ap liegt – P-2026-10-01-49); mit Zustellung 2 drei
# Lagen (168 Zeilen), mit 3 mm Aufmaß oben vier; der Nullpunkt
# auf die Ecke links vorne oben rückt Teil und Rohteil dorthin. „Anlegen“: „Planfräsen T1“ mit
# 1 Lage und 50 Zeilen, Sätze mit Bögen. Doppelklick darauf öffnet das Fenster mit ihren
# Werten; „Übernehmen“ mit 1,5 mm Zustellung rechnet sie neu – vier Lagen. Dann „Auf der Maschine prüfen“ mit der Beispiel-Fräse (W-006 S3d): Der
# Quader wird beim Abspielen abgetragen, am Ende steht die gewählte Fläche grün da, nirgends
# ins Teil, die Insel ohne Farbe. „Von unten gespannt“ 22 mm (S3h): am Job eingetragen, in Schritt 2
# grau „22 mm gespannt“, die Prüfung meldet das Planfräsen neben dem Rohteil darunter.
import FreeCAD
import FreeCADGui as Gui
import Part
from PySide import QtCore


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:  # Sprachwahl beim ersten Start
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 500

    from camaddon import beispielmaschine, gui_bearbeitung, gui_reichweite
    from camaddon import hoehenfeld as hf
    from camaddon import planfraesen as pf
    from camaddon import werkzeuge as wz

    t1 = wz.standardwerkzeug()
    wz.Bibliothek([t1]).speichern()

    doc = FreeCAD.newDocument("Block")
    doc.UndoMode = 1
    teil = doc.addObject("Part::Feature", "Block")
    teil.Shape = (
        Part.makeBox(60, 40, 20).fuse(Part.makeBox(10, 20, 5, FreeCAD.Vector(5, 10, 20)))
    ).removeSplitter()
    doc.recompute()
    flaeche = next(e.name for e in hf.ebenen_oben(teil.Shape) if abs(e.z - 20.0) < 1e-6)
    Gui.activateWorkbench("CAMWorkbench")
    Gui.SendMsgToActiveView("ViewFit")
    Gui.Selection.addSelection(doc.Name, teil.Name, flaeche)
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
    # Das Rohteil ist im Bild, schon beim Quader mit Aufmaß (Issue #10: erst nach dem Zylinder).
    h.pruefe(
        job.Stock is not None and job.Stock.ViewObject.Visibility,
        "Rohteil-Quader nicht sichtbar",
    )
    h.pruefe(
        abs(job.Stock.Shape.BoundBox.ZMax - 26.0) < 1e-6, f"Rohteil {job.Stock.Shape.BoundBox}"
    )
    h.pruefe(panel.flaechen() == [flaeche], f"Flächen: {panel.flaechen()}")
    plan = panel.plan
    h.pruefe(plan.fraeser() is not None and plan.fraeser().nummer == 1, "Fräser T1")
    einsatz = plan.einsatz()
    h.pruefe(
        einsatz is not None and einsatz.art == wz.SCHRUPPEN,
        f"Einsatz nach der Zeit: {einsatz.art if einsatz else None}",
    )
    h.pruefe(plan.aktiv() and not panel.kontur.aktiv(), "Haken: Planfräsen an, Kontur aus")
    h.pruefe(not panel.kontur.haken.isEnabled(), "Kontur ohne Wand wählbar")
    yield from h.warte_auf(lambda: plan.vorschau is not None, 30000)
    h.pruefe(not plan.hinweis.text(), f"rot: {plan.hinweis.text()!r}")
    text = plan.ergebnis.text()
    h.pruefe(text.startswith("→ 1 Lage, 50 Zeilen, etwa"), f"Vorschau: {text!r}")
    h.pruefe(
        "Zeilen längs X; längs Y wäre es" in text or "; längs Y bräuchte es" in text,
        f"Richtung: {text!r}",
    )
    zeile = panel.flaechen_liste.item(0).text() if panel.flaechen_liste.count() else ""
    h.pruefe(zeile.startswith(flaeche) and "eben nach oben" in zeile, f"Liste: {zeile!r}")
    # Die drei Schritte (P-2026-10-02-42): Aufspannung, was soll weg, Einstellungen.
    h.bild("1a_aufspannung", panel.form)
    panel.knopf_weiter.click()
    yield 300
    h.bild("1_bearbeitung", panel.form)
    # Die gewählte Fläche im 3D farbig – auch in 26.3, wo der Klon kein DiffuseColor mehr hat
    # (Manuel, 2026-10-12: „es wäre gut wenn die schon selektierten flächen farbig signalisiert
    # wären“).
    from camaddon import gui_zeigen

    klon = job.Model.Group[0]
    gezeigt = gui_zeigen.flaechen_farben(klon.ViewObject, len(klon.Shape.Faces))
    nummer = int(flaeche[4:]) - 1
    h.pruefe(
        len(gezeigt) > 1 and gezeigt[nummer] != gezeigt[0 if nummer else 1],
        f"gewählte Fläche nicht farbig: {gezeigt[nummer] if len(gezeigt) > nummer else gezeigt}",
    )
    panel.knopf_weiter.click()
    yield 300
    h.bild("1c_einstellungen", panel.form)

    # Zustellung 2 statt der 25 des Einsatzes: drei Lagen; mehr Aufmaß oben: eine Lage mehr.
    plan.felder["zustellung"].setText("2")
    yield from h.warte_auf(lambda: plan.ergebnis.text().startswith("→ 3 Lagen"), 30000)
    text = plan.ergebnis.text()
    h.pruefe(text.startswith("→ 3 Lagen, 168 Zeilen"), f"Vorschau mit Zustellung 2: {text!r}")
    panel.felder_rohteil["oben"].setText("3")
    yield from h.warte_auf(lambda: not panel._rohteil_uhr.isActive(), 3000)
    yield from h.warte_auf(lambda: plan.ergebnis.text().startswith("→ 4 Lagen"), 30000)
    h.pruefe(abs(job.Stock.Shape.BoundBox.ZMax - 28.0) < 1e-6, "Rohteil folgt dem Feld nicht")
    text = plan.ergebnis.text()
    h.pruefe(text.startswith("→ 4 Lagen"), f"Vorschau mit 3 mm: {text!r}")
    panel.felder_rohteil["oben"].setText("")
    plan.felder["zustellung"].setText("")
    yield from h.warte_auf(lambda: not panel._rohteil_uhr.isActive(), 3000)
    yield from h.warte_auf(lambda: plan.ergebnis.text().startswith("→ 1 Lage,"), 30000)

    # Von unten gespannt (S3h): 22 mm – am Job eingetragen, in Schritt 2 grau dabei; die Spannung
    # reicht bis Z 21, über die Planfläche (Z 20) hinaus – die Prüfung meldet es unten.
    panel.felder_spannung["gespannt"].setText("22")
    yield 200
    from camaddon import spannung

    h.pruefe(abs(spannung.gespannt(job) - 22.0) < 1e-9, f"gespannt: {spannung.gespannt(job)}")
    h.pruefe("22 mm gespannt" in panel.rohteil_kurz.text(), f"{panel.rohteil_kurz.text()!r}")
    vorher = panel._seite
    panel.seite_zeigen(0)
    yield 300
    h.bild("1d_gespannt", panel.form)
    panel.seite_zeigen(vorher)
    yield 300

    # --- Nullpunkt: Ecke links vorne oben, um 10 in X verschoben, dann wie im Modell ------
    h.pruefe(panel.wahl_nullpunkt.count() == 23, f"{panel.wahl_nullpunkt.count()} Nullpunkte")
    h.pruefe(
        panel.wahl_nullpunkt.itemText(1) == "Ecke links vorne oben",
        panel.wahl_nullpunkt.itemText(1),
    )
    panel.wahl_nullpunkt.setCurrentIndex(1)
    yield from h.warte_auf(lambda: not panel._nullpunkt_uhr.isActive(), 3000)
    yield 300
    kasten = job.Stock.Shape.BoundBox
    h.pruefe(
        abs(kasten.XMin) < 1e-6 and abs(kasten.YMin) < 1e-6 and abs(kasten.ZMax) < 1e-6,
        f"Nullpunkt Ecke: {kasten}",
    )
    panel.felder_nullpunkt["x"].setText("10")
    yield from h.warte_auf(lambda: not panel._nullpunkt_uhr.isActive(), 3000)
    yield 300
    kasten = job.Stock.Shape.BoundBox
    h.pruefe(abs(kasten.XMin + 10.0) < 1e-6 and abs(kasten.ZMax) < 1e-6, f"verschoben: {kasten}")
    # Auch negativ (Issue #9: das Minus ließ sich nicht tippen) – der Prüfer des Felds nimmt „-“
    # und „-5,5“ an, und der Versatz kommt an.
    from PySide import QtGui as _QtGui

    pruefer = panel.felder_nullpunkt["x"].validator()
    h.pruefe(
        pruefer.validate("-", 1)[0] != _QtGui.QValidator.Invalid
        and pruefer.validate("-5,5", 4)[0] == _QtGui.QValidator.Acceptable,
        "Nullpunkt: kein Minus möglich",
    )
    panel.felder_nullpunkt["x"].setText("-5,5")
    yield from h.warte_auf(lambda: not panel._nullpunkt_uhr.isActive(), 3000)
    yield 300
    kasten = job.Stock.Shape.BoundBox
    h.pruefe(abs(kasten.XMin - 5.5) < 1e-6, f"negativ verschoben: {kasten}")
    panel.felder_nullpunkt["x"].setText("10")
    yield from h.warte_auf(lambda: not panel._nullpunkt_uhr.isActive(), 3000)
    yield 300
    yield from h.warte_auf(lambda: plan.vorschau is not None, 30000)
    Gui.SendMsgToActiveView("ViewFit")
    yield 300
    h.bild("1b_nullpunkt")
    panel.felder_nullpunkt["x"].setText("")
    panel.wahl_nullpunkt.setCurrentIndex(0)
    yield from h.warte_auf(lambda: not panel._nullpunkt_uhr.isActive(), 3000)
    yield from h.warte_auf(lambda: plan.vorschau is not None, 30000)
    kasten = job.Stock.Shape.BoundBox
    h.pruefe(
        abs(kasten.ZMax - 26.0) < 1e-6 and abs(kasten.XMin + 1.0) < 1e-6, f"wie im Modell: {kasten}"
    )

    # --- Anlegen: „Planfräsen T1“ ------------------------------------------------------------
    h.pruefe(panel.accept() is True, "„Anlegen“ ging nicht")
    yield 2000
    h.pruefe(gui_bearbeitung.BearbeitungPanel.offen is None, "Fenster nach „Anlegen“ offen")
    ops = [o for o in job.Operations.Group if pf.ist_planfraesen(o)]
    h.pruefe(len(ops) == 1, f"Operationen: {[o.Label for o in job.Operations.Group]}")
    if not ops:
        return
    op = ops[0]
    h.pruefe(op.Label == "Planfräsen T1", f"Name: {op.Label}")
    h.pruefe(
        (op.Ebenen, op.Lagen, op.Zeilen) == (1, 1, 50), f"{op.Ebenen}, {op.Lagen}, {op.Zeilen}"
    )
    h.pruefe(list(op.Flaechen) == [flaeche], f"Flächen: {list(op.Flaechen)}")
    namen = {b.Name for b in op.Path.Commands}
    h.pruefe("G2" in namen or "G3" in namen, f"keine Bögen: {namen}")
    h.pruefe(teil.ViewObject.Visibility is False, "das Original ist noch sichtbar")
    Gui.Selection.clearSelection()
    Gui.SendMsgToActiveView("ViewFit")
    yield 500
    h.bild("2_angelegt")

    # --- Ändern: Doppelklick öffnet das Fenster mit den Werten --------------------------------
    op.ViewObject.Proxy.doubleClicked(op.ViewObject)
    yield 1000
    panel = gui_bearbeitung.BearbeitungPanel.offen
    h.pruefe(panel is not None and panel.zu_aendern is op, "Doppelklick öffnet nichts")
    if panel is None:
        return
    plan = panel.plan
    h.pruefe(plan.fraeser() is not None and plan.fraeser().nummer == 1, "beim Ändern: Fräser")
    h.pruefe(not panel.rohteilfelder.isEnabled(), "Rohteil beim Ändern änderbar")
    h.pruefe(not panel.kontur.widget.isVisible(), "beim Ändern: der Block Kontur ist sichtbar")
    yield from h.warte_auf(lambda: plan.vorschau is not None, 30000)
    h.bild("3_aendern", panel.form)
    plan.felder["zustellung"].setText("1,5")
    yield from h.warte_auf(lambda: plan.vorschau is not None, 30000)
    h.pruefe(panel.accept() is True, "„Übernehmen“ ging nicht")
    yield 1500
    h.pruefe(op.Lagen == 4, f"nach dem Ändern: {op.Lagen} Lagen")

    # --- Auf der Maschine prüfen: der Quader wird abgetragen, am Ende Farben -----------------
    asm, _maschine = beispielmaschine.lade(beispielmaschine.FRAESE_3)
    yield from h.warte_auf(lambda: FreeCAD.ActiveDocument is asm.Document)
    yield 500
    FreeCAD.setActiveDocument(doc.Name)
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(job)
    yield 400  # siehe szenario_reichweite.py: 1.1.3 verarbeitet die Auswahl verzögert
    QtCore.QTimer.singleShot(0, lambda: Gui.runCommand("CamAddon_AufMaschinePruefen"))
    yield from h.warte_auf(lambda: gui_reichweite.PruefPanel.offen is not None)
    pruef = gui_reichweite.PruefPanel.offen
    h.pruefe(pruef is not None, "„Auf der Maschine prüfen“ öffnet kein Fenster")
    if pruef is None:
        return
    yield 800
    abtrag = getattr(getattr(pruef, "bild", None), "abtrag", None)
    h.pruefe(abtrag is not None and hasattr(abtrag, "quader"), f"Abtrag: {type(abtrag).__name__}")
    spieler = pruef.abspieler
    fahrt = spieler.abfahrt
    stationen = [s for s in fahrt.stationen if not s.eilgang]
    h.pruefe(len(stationen) > 50, f"{len(stationen)} Stationen im Vorschub")
    if stationen:
        spieler.setze_zeit(stationen[len(stationen) // 2].zeit)
        spieler.knopf_hinsehen.click()
        yield from h.warte_auf(lambda: "rechnet" not in spieler.rest.text(), 300000)
        yield 500
        satz = spieler.rest.text()
        h.pruefe(satz.startswith("Das Rohteil wird beim Abspielen abgetragen"), f"{satz!r}")
        h.bild("4_pruefen_mittendrin")
    spieler.setze_zeit(fahrt.dauer)
    yield 500
    rest = spieler.rest.text()
    h.pruefe(
        rest.startswith("Am Ende bleiben")
        and "nirgends ins Teil" in rest
        and "gewählten Flächen" in rest,
        f"{rest!r}",
    )
    Gui.SendMsgToActiveView("ViewFit")
    spieler.knopf_hinsehen.click()
    yield 500
    h.bild("5_pruefen_farben")
    h.bild("5b_pruefen_fenster", pruef.form)
    # Die Spannung (22 mm, bis Z 21): Das Planfräsen ragt an den offenen Seiten neben das Rohteil –
    # oben rot „In den Schraubstock: „Planfräsen T1“ – warum?“, unten der Satz dazu.
    urteil = pruef.urteil_spannung.text()
    h.pruefe(
        pruef.urteil_spannung.isVisible() and "In den Schraubstock: „Planfräsen T1“" in urteil,
        f"Urteil Spannung: {urteil!r}",
    )
    hinweise = pruef.hinweise.text()
    h.pruefe(
        pruef.hinweise.isVisible() and "neben dem Rohteil" in hinweise and "Planfräsen" in hinweise,
        f"Hinweis Spannung: {hinweise!r}",
    )
    pruef.reject()
    yield 500
    FreeCAD.closeDocument(doc.Name)
    yield 300
