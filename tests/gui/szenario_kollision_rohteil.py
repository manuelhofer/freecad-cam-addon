# „Kollision prüfen“ meldet den Halter im Rohteil, das noch steht (Manuel, 2026-12-26: „ja kollisions
# prüfung ist schon sehr wichtig !! also muss dabei sein ja“). Beispiel-Fräse, Platte 120 × 80 × 10,
# darüber 50 mm Rohteil; eine Nut 45 mm tief mit T1 Ø 10 im Halter Ø 40, 40 mm heraus. In der
# letzten Lage steckt der Halter 5 mm im Rohteil: rot „Es stößt etwas an“, der Satz mit „hier bräuchte
# es mindestens 45 mm“. Ein Klick darauf stellt den Abspieler dorthin (Rohteil gefräst, die rote Kugel
# am Halter). „T1 auf … ausspannen“, noch einmal prüfen: „Nichts berührt sich“.
import re

import FreeCAD
import FreeCADGui as Gui
from PySide import QtCore


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:  # Sprachwahl beim ersten Start
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 500

    import Part
    import Path.Main.Job as PathJob
    import Path.Op.Custom as PathCustom

    from camaddon import beispielmaschine, gui_reichweite
    from camaddon import halter as hl
    from camaddon import werkzeuge as wz

    halter = hl.Halter(name="Halter Ø 40", abschnitte=[hl.Abschnitt(50.0, 40.0, 40.0)])
    t1 = wz.Werkzeug(
        nummer=1, durchmesser=10.0, schneidenlaenge=22.0, schaft=10.0, gesamtlaenge=100.0,
        laenge_spindelnase=90.0, halter=halter.kennung,
    )  # fmt: skip
    bibliothek = wz.Bibliothek([t1])
    bibliothek.halter.append(halter)
    bibliothek.speichern()

    asm, _maschine = beispielmaschine.lade(beispielmaschine.FRAESE_3)
    yield from h.warte_auf(lambda: FreeCAD.ActiveDocument is asm.Document)
    yield 500
    doc = FreeCAD.newDocument("Nut")
    teil = doc.addObject("Part::Feature", "Platte")
    teil.Shape = Part.makeBox(120, 80, 10)
    doc.recompute()
    job = PathJob.Create("Job", [teil])
    for seite in ("ExtXneg", "ExtXpos", "ExtYneg", "ExtYpos", "ExtZneg"):
        setattr(job.Stock, seite, 0.0)
    job.Stock.ExtZpos = 50.0
    op = PathCustom.Create("Nut")
    op.ToolController.Tool.Diameter = 10.0
    op.ToolController.HorizFeed = "800 mm/min"
    op.ToolController.VertFeed = "200 mm/min"
    bahn = ["G0 X30 Y40 Z80"]
    for z in range(55, 14, -5):
        bahn += ["G0 X30 Y40 Z70", f"G1 Z{z} F200", "G1 X90 F800", "G0 Z70"]
    op.Gcode = bahn
    doc.recompute()
    yield 500
    FreeCAD.setActiveDocument(doc.Name)
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(job)
    yield 400
    QtCore.QTimer.singleShot(0, lambda: Gui.runCommand("CamAddon_AufMaschinePruefen"))
    yield from h.warte_auf(lambda: gui_reichweite.PruefPanel.offen is not None)
    panel = gui_reichweite.PruefPanel.offen
    h.pruefe(panel is not None, "„Auf der Maschine prüfen“ öffnet kein Fenster")
    if panel is None:
        return
    yield from h.warte_auf(lambda: not panel.rechnet(), 120000)
    k = panel.kollision
    panel.urteil_kollision.linkActivated.emit("kollision:pruefen")
    yield from h.warte_auf(lambda: not k.laeuft and k.ergebnis is not None, 120000)
    yield 300
    saetze = [k.liste.item(i).text() for i in range(k.liste.count())]
    rot = [i for i, s in enumerate(saetze) if "in Rohteil, das dort noch steht" in s]
    h.pruefe(k.urteil.text() == "Es stößt etwas an:", f"Urteil: {k.urteil.text()!r}")
    h.pruefe(
        len(rot) == 1
        and saetze[rot[0]].startswith("In „Nut“ fährt der Halter von T1 (")
        and "5,00 mm tief (Satz " in saetze[rot[0]]
        and "T1 steht 40,00 mm heraus, hier bräuchte es mindestens 45,00 mm." in saetze[rot[0]],
        f"Sätze: {saetze}",
    )
    if not rot:
        return
    panel.urteil_kollision.linkActivated.emit("kollision:wo")
    k.liste.setCurrentRow(rot[0])
    k.liste.itemClicked.emit(k.liste.item(rot[0]))
    yield 1500
    befund = k.ergebnis.befunde[rot[0]]
    h.pruefe(abs(panel.abspieler.zeit - befund.zeit) < 1e-9, "Abspieler nicht an der Stelle")
    h.pruefe(panel.bild is not None and panel.bild._marke is not None, "keine rote Kugel")
    h.bild("1_halter_im_rohteil", panel.form)
    # Die Kugel sitzt am Halter, an der Oberseite des Rohteils: 5 mm über der Unterkante des Halters
    # (50 mm unter der Aufnahme), wie er dort in der Ansicht steht. (Als Bild geht das hier nicht: Unter
    # Xvfb fehlen Werkzeug und Rohteil darin.)
    x, y, z = panel.bild.werkzeug_lage.translation.getValue().getValue()
    stelle = befund.stelle
    h.pruefe(
        abs(stelle.z - (z - 50.0) - 5.0) < 0.01
        and (stelle.x - x) ** 2 + (stelle.y - y) ** 2 < 20.0**2,
        f"Kugel bei {tuple(stelle)}, Aufnahme bei {(x, y, z)}",
    )

    verweis = re.search(r'href="(ausspannen:[^"]+)"', k.ausspannen_zeile.text())
    h.pruefe(verweis is not None, f"Ausspannen: {k.ausspannen_zeile.text()!r}")
    if verweis is None:
        return
    k.ausspannen_zeile.linkActivated.emit(verweis.group(1))
    yield from h.warte_auf(lambda: not panel.rechnet(), 120000)
    yield 300
    panel.urteil_kollision.linkActivated.emit("kollision:pruefen")
    yield from h.warte_auf(lambda: not k.laeuft and k.ergebnis is not None, 120000)
    yield 300
    h.pruefe(
        k.ergebnis.befunde == [] and k.urteil.text().startswith("Nichts berührt sich"),
        f"ausgespannt: {k.urteil.text()!r} {[b.text() for b in k.ergebnis.befunde]}",
    )
    h.bild("2_weiter_ausgespannt", panel.form)
    panel.reject()
    yield 800
    for name in list(FreeCAD.listDocuments()):
        FreeCAD.closeDocument(name)
    yield 300
