# „Bearbeitung (Fräsen)“: Bodenrundungen einer Tasche 60 × 40 × 15 mit dem Kugelfräser T3 Ø 6
# schlichten (rundung_bahn). R 3 = Radius der Kugel: Der Haken bleibt an, „→ … in einem Zug
# nachgefahren“ (bis 0.464.0 „nichts zu fräsen“, der Haken ging weg, die Rundung stand voll da).
# R 2: der Zug, dahinter „bleiben bis 0,42 mm stehen – hinein passt höchstens Radius 2“ und
# „Restschlichten mit T4 anhaken“ (Kugel Ø 4); der Verweis hakt es mit T4 an, „Anlegen“ geht.
import FreeCAD
import FreeCADGui as Gui
import Part

V = FreeCAD.Vector


def tasche(radius):
    form = Part.makeBox(100, 80, 30, V(0, 0, 0)).cut(Part.makeBox(60, 40, 15, V(20, 20, 15)))
    return form.makeFillet(
        radius,
        [
            k
            for k in form.Edges
            if abs(k.BoundBox.ZMin - 15) < 1e-6 and abs(k.BoundBox.ZMax - 15) < 1e-6
        ],
    )


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:  # Sprachwahl beim ersten Start
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 500

    from camaddon import gui_bearbeitung
    from camaddon import schlichten3d_bahn as s3b
    from camaddon import werkzeuge as wz

    kugeln = []
    for nummer, d in ((3, 6.0), (4, 4.0)):
        kugel = wz.Werkzeug(
            nummer=nummer,
            name=f"Kugel {d:.0f}",
            art=wz.KUGELFRAESER,
            durchmesser=d,
            schneiden=2,
            schneidenlaenge=20.0,
            gesamtlaenge=60.0,
            schneidstoff=wz.VHM,
        )
        kugel.schnittwerte[wz.ALLE] = [
            wz.Einsatz(art=wz.SCHLICHTEN, ae=0.3, ap=0.3, vc=150.0, fz=0.05)
        ]
        kugeln.append(kugel)
    wz.Bibliothek([wz.standardwerkzeug(), *kugeln]).speichern()
    Gui.activateWorkbench("CAMWorkbench")

    for radius in (3.0, 2.0):
        doc = FreeCAD.newDocument(f"Tasche{radius:.0f}")
        doc.UndoMode = 1
        teil = doc.addObject("Part::Feature", "Platte")
        teil.Shape = tasche(radius)
        doc.recompute()
        namen = [f"Face{i + 1}" for i in range(len(teil.Shape.Faces))]
        Gui.SendMsgToActiveView("ViewFit")
        Gui.Selection.clearSelection()
        runde = [n for n in namen if s3b.ist_freiform(teil.Shape, n)]
        h.pruefe(len(runde) == 4, f"Rundungen: {runde}")
        Gui.Selection.addSelection(doc.Name, teil.Name, runde[0])
        yield 500
        Gui.runCommand("CamAddon_Bearbeitung")
        yield 2000
        panel = gui_bearbeitung.BearbeitungPanel.offen
        h.pruefe(panel is not None and panel.job is not None, "kein Fenster oder kein Job")
        if panel is None or panel.job is None:
            return
        for name in runde[1:]:
            panel.flaeche_umschalten(name)  # wie ein Klick im Teil
        yield 1000
        block, bleistift = panel.schlichten3d, panel.bleistift
        yield from h.warte_auf(lambda b=block: b.vorschau is not None, 180000)
        bleistift.haken.setChecked(True)
        yield from h.warte_auf(lambda b=bleistift: b.vorschau is not None, 180000)
        yield 800
        h.pruefe(block.aktiv() and block.fraeser().nummer == 3, f"R {radius}: ohne Haken oder T3")
        h.pruefe(not block.hinweis.text(), f"R {radius}: rot {block.hinweis.text()!r}")
        for b in (block, bleistift):
            text = b.ergebnis.text()
            passt = "in einem Zug" in text if b is block else " lang, etwa " in text
            h.pruefe(passt, f"R {radius}, {b.s.kennung}: {text!r}")
            h.pruefe(b.vorschau.laenge > 170, f"R {radius}: nur {b.vorschau.laenge:.0f} mm")
            h.pruefe(
                ("höchstens Radius 2" in text and "bis 0,42" in text) == (radius < 3.0),
                f"R {radius}, {b.s.kennung}: Rest {text!r}",
            )
        if radius < 3.0:
            yield from h.warte_auf(lambda b=block: "unterkante_rest:" in b.ergebnis.text(), 180000)
            text = block.ergebnis.text()
            h.pruefe("Restschlichten mit T4 anhaken" in text, f"Verweis: {text!r}")
        panel.knopf_weiter.click()
        panel.knopf_weiter.click()  # Schritt 3, die Blöcke
        yield 800
        h.bild(f"1_r{radius:.0f}", panel.form)
        if radius < 3.0:
            block._hinweis_verweis(f"unterkante_rest:{kugeln[1].kennung}")  # wie ein Klick
            rest = panel.restschlichten
            yield 500
            yield from h.warte_auf(lambda r=rest: r.vorschau is not None, 180000)
            yield 800
            h.pruefe(
                rest.aktiv()
                and rest.fraeser().nummer == 4
                and "in einem Zug" in rest.ergebnis.text(),
                f"Restschlichten: {rest.ergebnis.text()!r} {rest.hinweis.text()!r}",
            )
            h.pruefe("anhaken" not in block.ergebnis.text(), f"noch: {block.ergebnis.text()!r}")
            h.bild("2_restschlichten", panel.form)
        yield from h.warte_auf(lambda p=panel: not p.vorschau_laeuft(), 180000)
        job = panel.job
        h.pruefe(panel.accept() is True, f"R {radius}: „Anlegen“ ging nicht")
        yield 3000
        namen = [o.Label for o in job.Operations.Group]
        soll = ["3D-Schlichten T3", "Bleistift T3"] + (["Restschlichten T4"] if radius < 3 else [])
        h.pruefe(all(n in namen for n in soll), f"R {radius}: Operationen {namen}")
        for op in job.Operations.Group:
            h.pruefe(len(op.Path.Commands) > 10, f"{op.Label}: {len(op.Path.Commands)} Befehle")
        Gui.Selection.clearSelection()
        Gui.SendMsgToActiveView("ViewFit")
        yield 800
        h.bild(f"3_angelegt_r{radius:.0f}")
        FreeCAD.closeDocument(doc.Name)
        yield 500
