# Das Teil ändert sich, nachdem die Bearbeitungen angelegt sind: eine Platte 100 × 80 × 20 aus
# Quader, Tasche (bis z 10) und vier Bohrungen Ø 8 (18 tief), dazu Räumen T1 und Bohren T5.
# „Programm schreiben“ zeigt nichts, solange nichts geändert ist. Tasche 4 tiefer: rot „Teil oder
# Rohteil geändert: 2 Bearbeitungen …“ mit „Neu rechnen“ – ein Klick, die Zeile ist weg, das Räumen
# geht bis z 6. Platte 6 dicker, Ecken verrundet (alle Flächennummern anders): Räumen und Bohren
# finden ihre Flächen, die Bohrtiefe geht mit. Tasche weg: nach „Neu rechnen“ hat das Räumen keine
# Bahn, die Zeile bietet „Flächen neu wählen …“, das öffnet den Assistenten mit dieser Bearbeitung.
# Bohrungen mit anderem Durchmesser: Sie bleiben gewählt, der Knopf öffnet FreeCADs Bohrfenster.
# Im CAM-Begleiter steht dieselbe Meldung in der Ampel, sobald das Teil geändert ist. Strg+Z nimmt
# „Neu rechnen“ in einem Schritt zurück.
import math

import FreeCAD
import FreeCADGui as Gui

V = FreeCAD.Vector


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:  # Sprachwahl beim ersten Start
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 500

    import Path.Main.Gui.Job as PathJobGui
    import Path.Main.Job as PathJob

    from camaddon import bohren as bh
    from camaddon import gui_cockpit, gui_programm
    from camaddon import job_schnittwerte as js
    from camaddon import modellstand as mds
    from camaddon import raeumen as ra
    from camaddon import uebergabe_werkzeuge as ue
    from camaddon import werkzeuge as wz

    fraeser = wz.standardwerkzeug(1)
    bohrer = wz.Werkzeug(nummer=5, name="Bohrer 8", art=wz.BOHRER, durchmesser=8, schneiden=2,
                         schneidenlaenge=60, spitzenwinkel=118.0)  # fmt: skip
    bohrer.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.BOHREN, vc=80.0, fz=0.1)]
    bibliothek = wz.Bibliothek([fraeser, bohrer])
    bibliothek.speichern()
    ue.uebergeben(bibliothek)

    doc = FreeCAD.newDocument("Platte")
    doc.UndoMode = 1
    quader = doc.addObject("Part::Box", "Quader")
    quader.Length, quader.Width, quader.Height = 100, 80, 20
    tasche = doc.addObject("Part::Box", "Tasche")
    tasche.Length, tasche.Width, tasche.Height = 60, 40, 60
    tasche.Placement.Base = V(20, 30, 10)
    werkzeuge = [tasche]
    spitze = 4 / math.tan(math.radians(59))
    for i, x in enumerate((15, 38, 62, 85)):
        loch = doc.addObject("Part::Cylinder", f"Loch{i}")
        loch.Radius, loch.Height, loch.Placement.Base = 4, 60, V(x, 14, 8)
        kegel = doc.addObject("Part::Cone", f"Spitze{i}")
        kegel.Radius1, kegel.Radius2, kegel.Height = 0, 4, spitze
        kegel.Placement.Base = V(x, 14, 8 - spitze)
        werkzeuge += [loch, kegel]
    weg = doc.addObject("Part::MultiFuse", "Weg")
    weg.Shapes = werkzeuge
    weg.Refine = True
    teil = doc.addObject("Part::Cut", "Platte")
    teil.Base, teil.Tool = quader, weg
    doc.recompute()

    def flaeche(z):
        return next(
            f"Face{i + 1}"
            for i, f in enumerate(teil.Shape.Faces)
            if abs(f.BoundBox.ZMin - z) < 1e-6 and abs(f.BoundBox.ZMax - z) < 1e-6
        )

    def loecher(radius=4.0):
        return [f"Face{i + 1}" for i, f in enumerate(teil.Shape.Faces)
                if type(f.Surface).__name__ == "Cylinder" and abs(f.Surface.Radius - radius) < 1e-6]  # fmt: skip

    job = PathJob.Create("Job", [teil])
    job.ViewObject.Proxy = PathJobGui.ViewProvider(job.ViewObject)
    job.Stock.ExtZpos = 1.0
    doc.recompute()
    tc1 = js.controller_ohne_transaktion(doc, job, fraeser, fraeser.einsaetze(wz.ALLE)[0])
    tc5 = js.controller_ohne_transaktion(doc, job, bohrer, bohrer.einsaetze(wz.ALLE)[0])
    raeumen = ra.lege_an(job, tc1, 4.0, 5.0, 0.0, flaechen=[flaeche(10.0)])
    bohren = bh.lege_an(job, tc5, loecher())
    doc.recompute()
    Gui.activeDocument().activeView().viewIsometric()
    Gui.SendMsgToActiveView("ViewFit")
    yield 1000

    def tiefste(op):
        return min(
            (c.Parameters["Z"] for c in op.Path.Commands if "Z" in c.Parameters), default=None
        )

    def fenster():
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(doc.Name, job.Name)
        Gui.runCommand("CamAddon_ProgrammSchreiben")

    def aendere(name, was):
        doc.openTransaction(name)
        was()
        doc.recompute()
        doc.commitTransaction()

    # 1. Nichts geändert
    fenster()
    yield 1500
    d = gui_programm.ProgrammDialog.offen
    h.pruefe(not d.meldungen.isVisible(), f"ohne Änderung: {[m.text for m in d.meldungen.shown]}")
    h.bild("1_nichts_geaendert", d)
    d.close()
    yield 300

    # 2. Tasche tiefer
    def tiefer():
        tasche.Placement.Base = V(20, 30, 6)

    aendere("Tasche tiefer", tiefer)
    yield 500
    fenster()
    yield 1500
    d = gui_programm.ProgrammDialog.offen
    texte = [m.text for m in d.meldungen.shown]
    h.pruefe(len(texte) == 1 and "geändert: 2" in texte[0], f"Tasche tiefer: {texte}")
    h.bild("2_tasche_tiefer", d)
    d.meldungen.buttons[0].click()
    yield 1500
    h.pruefe(
        not d.meldungen.isVisible(), f"nach „Neu rechnen“: {[m.text for m in d.meldungen.shown]}"
    )
    h.pruefe(abs(tiefste(raeumen) - 6.0) < 1e-6, f"Räumen geht bis {tiefste(raeumen)}, soll 6")
    h.pruefe(d.vorschau.toPlainText().strip(), "keine Vorschau nach „Neu rechnen“")
    h.bild("3_neu_gerechnet", d)
    d.close()
    yield 300
    h.bild("4_bahnen")
    doc.undo()
    h.pruefe(
        abs(float(raeumen.FinalDepth) - 10.0) < 1e-6, "Strg+Z nimmt „Neu rechnen“ nicht zurück"
    )
    doc.redo()
    yield 300

    # 3. Platte 6 dicker, Ecken verrundet, Bohrungen gehen mit
    def dicker():
        quader.Height = 26
        rund = doc.addObject("Part::Fillet", "Rund")
        rund.Base = quader
        ecken = [
            i + 1
            for i, e in enumerate(quader.Shape.Edges)
            if abs(e.BoundBox.ZLength - e.Length) < 1e-6
        ]
        rund.Edges = [(k, 8.0, 8.0) for k in ecken]
        teil.Base = rund
        for i in range(4):
            for name in (f"Loch{i}", f"Spitze{i}"):
                o = doc.getObject(name)
                o.Placement.Base = o.Placement.Base + V(0, 0, 6)

    alt = list(raeumen.Flaechen)
    aendere("Platte dicker", dicker)
    yield 500
    fenster()
    yield 1500
    d = gui_programm.ProgrammDialog.offen
    h.pruefe(len(d.meldungen.buttons) == 1, f"dicker: {[m.text for m in d.meldungen.shown]}")
    d.meldungen.buttons[0].click()
    yield 1500
    h.pruefe(not d.meldungen.isVisible(), f"dicker, neu: {[m.text for m in d.meldungen.shown]}")
    d.close()
    yield 300
    h.pruefe(
        list(raeumen.Flaechen) == [flaeche(6.0)] != alt,
        f"Räumen {list(raeumen.Flaechen)} (vorher {alt})",
    )
    h.pruefe(
        sorted(n for _m, ns in bohren.Base for n in ns) == sorted(loecher()),
        f"Bohren {bohren.Base}",
    )
    h.pruefe(abs(float(bohren.FinalDepth) - 14.0) < 1e-3, f"Bohrtiefe {bohren.FinalDepth}, soll 14")
    h.bild("5_dicker_verrundet")

    # 4. Tasche weg
    def ohne():
        tasche.Placement.Base = V(20, 200, 6)

    aendere("Tasche weg", ohne)
    yield 500
    fenster()
    yield 1500
    d = gui_programm.ProgrammDialog.offen
    d.meldungen.buttons[0].click()
    yield 1500
    texte = [(m.text, m.button) for m in d.meldungen.shown]
    h.pruefe(len(texte) == 1 and "neu wählen" in texte[0][1], f"Tasche weg: {texte}")
    h.pruefe(tiefste(raeumen) is None, f"Räumen ohne Fläche hat eine Bahn bis {tiefste(raeumen)}")
    h.bild("6_flaeche_weg", d)
    d.meldungen.buttons[0].click()
    yield 3000
    panel = Gui.Control.activeTaskDialog() if hasattr(Gui.Control, "activeTaskDialog") else True
    h.pruefe(Gui.Control.activeDialog() and panel, "der Assistent öffnet sich nicht")
    h.bild("7_assistent")
    Gui.Control.closeDialog()
    yield 500

    # 5. Bohrungen jetzt Ø 9 statt Ø 8: keine wiederzufinden, sie bleiben gewählt. Der Knopf öffnet
    # FreeCADs Fenster; Abbrechen lässt die Meldung stehen, neu gewählt und OK räumt sie weg.
    def groesser():
        for i in range(4):
            doc.getObject(f"Loch{i}").Radius = 4.5
            doc.getObject(f"Spitze{i}").Radius2 = 4.5

    def zeile_bohren(d):
        return next((k for k, m in enumerate(d.meldungen.shown) if "Bohrung" in m.text), None)

    aendere("Bohrungen größer", groesser)
    yield 500
    fenster()
    yield 1500
    d = gui_programm.ProgrammDialog.offen
    neu = [k for k, m in enumerate(d.meldungen.shown) if m.button == "Neu rechnen"]
    h.pruefe(len(neu) == 1, f"Bohrungen größer: {[m.text for m in d.meldungen.shown]}")
    d.meldungen.buttons[neu[0]].click()
    yield 1500
    k = zeile_bohren(d)
    h.pruefe(k is not None and "4 Bohrung" in d.meldungen.shown[k].text,
             f"Bohrungen weg: {[m.text for m in d.meldungen.shown]}")  # fmt: skip
    h.pruefe(sum(len(n) for _m, n in bohren.Base) == 4, f"Base {bohren.Base}")
    h.bild("8_bohrungen_weg", d)
    d.meldungen.buttons[k].click()
    yield 2000
    offen = Gui.Control.activeDialog()
    h.pruefe(offen, "FreeCADs Fenster der Bohrung öffnet sich nicht")
    h.bild("9_bohren_offen")
    if offen:
        bohren.ViewObject.Proxy.panel.reject()
    yield 1000
    h.pruefe(len(mds.lost(bohren)) == 4, f"abgebrochen: {mds.lost(bohren)}")
    fenster()
    yield 1500
    d = gui_programm.ProgrammDialog.offen
    d.meldungen.buttons[zeile_bohren(d)].click()
    yield 2000
    bohren.Base = [(job.Model.Group[0], tuple(loecher(4.5)))]
    bohren.ViewObject.Proxy.panel.accept()
    yield 1000
    h.pruefe(
        sorted(mds.read(bohren)["names"]) == sorted(loecher(4.5)) and mds.read(bohren)["heights"],
        f"die neu gewählten Bohrungen sind nicht gemerkt: {mds.read(bohren)['names']}",
    )
    fenster()
    yield 1500
    d = gui_programm.ProgrammDialog.offen
    texte = [m.text for m in d.meldungen.shown]
    h.pruefe(not mds.lost(bohren) and not any("Bohr" in t for t in texte), f"neu gewählt: {texte}")
    d.close()
    yield 300

    # 6. Im CAM-Begleiter: die Tasche ist wieder da
    def wieder():
        tasche.Placement.Base = V(20, 30, 8)

    dock = gui_cockpit.CockpitDock()
    Gui.getMainWindow().addDockWidget(gui_cockpit.QtCore.Qt.RightDockWidgetArea, dock)
    dock.show()
    yield 1500
    aendere("Tasche wieder da", wieder)
    yield 1500
    text = dock.lbl_ampel.text()
    h.pruefe("geändert" in text and dock.knopf_ampel_aktion.isVisible(), f"Ampel: {text!r}")
    h.bild("10_begleiter")
    dock.knopf_ampel_aktion.click()
    yield 1500
    h.bild("11_begleiter_danach")
    dock.close()
