# „Bearbeitung (Fräsen)“: Bodenrundungen einer Tasche 60 × 40 × 15 mit dem Kugelfräser T3 Ø 6
# schlichten (rundung_bahn). R 3 = Radius der Kugel: Der Haken bleibt an, „→ … in einem Zug
# nachgefahren“ (bis 0.464.0 „nichts zu fräsen“, der Haken ging weg, die Rundung stand voll da).
# R 2: der Zug, dahinter „bleiben bis 0,42 mm stehen – hinein passt höchstens Radius 2“ und
# „Restschlichten mit T4 anhaken“ (Kugel Ø 4); der Verweis hakt es mit T4 an, „Anlegen“ geht.
# Nut 6,5 mm und Sackloch Ø 8, beide R 3: „3 Rundungen“ (bis hierher eine – die zweite in der Nut und das
# Loch ließ es ohne ein Wort stehen), die angelegte Operation fährt so weit wie die Vorschau.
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


def nut_und_loch():
    form = Part.makeBox(100, 80, 30, V(0, 0, 0)).cut(Part.makeBox(102, 6.5, 10, V(-1, 20, 20)))
    form = form.cut(Part.makeCylinder(4, 12, V(50, 55, 18)))
    return form.makeFillet(
        3.0,
        [
            k
            for k in form.Edges
            if (k.BoundBox.XLength > 50 and k.BoundBox.YMin > 19 and k.BoundBox.YMax < 27
                and abs(k.BoundBox.ZMax - 20) < 1e-6)
            or abs(k.BoundBox.ZMax - 18) < 1e-6
        ],
    )  # fmt: skip


def vorschub(op):
    """Der Weg der Operation im Vorschub (mm)."""
    ort, weg = {"X": 0.0, "Y": 0.0, "Z": 0.0}, 0.0
    for befehl in op.Path.Commands:
        neu = {k: befehl.Parameters.get(k, ort[k]) for k in ort}
        if befehl.Name in ("G1", "G01"):
            weg += sum((neu[k] - ort[k]) ** 2 for k in ort) ** 0.5
        ort = neu
    return weg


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
    from camaddon.job_operationen import operationen_von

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

    for radius, form in ((3.0, None), (2.0, None), (3.0, nut_und_loch())):
        was = f"r{radius:.0f}" if form is None else "nut_loch"
        doc = FreeCAD.newDocument(f"Teil_{was}")
        doc.UndoMode = 1
        teil = doc.addObject("Part::Feature", "Platte")
        teil.Shape = tasche(radius) if form is None else form
        doc.recompute()
        namen = [f"Face{i + 1}" for i in range(len(teil.Shape.Faces))]
        Gui.SendMsgToActiveView("ViewFit")
        Gui.Selection.clearSelection()
        runde = [n for n in namen if s3b.ist_freiform(teil.Shape, n)]
        h.pruefe(len(runde) == (4 if form is None else 3), f"Rundungen: {runde}")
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
            if form is not None:
                h.pruefe("3 Rundungen" in text or "3 Kehlen" in text, f"Nut und Loch: {text!r}")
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
        h.bild(f"1_{was}", panel.form)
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
        job, soll_weg = panel.job, block.vorschau.laenge
        h.pruefe(panel.accept() is True, f"R {radius}: „Anlegen“ ging nicht")
        yield 3000
        namen = [o.Label for o in operationen_von(job)]
        soll = ["3D-Schlichten T3", "Bleistift T3"] + (["Restschlichten T4"] if radius < 3 else [])
        h.pruefe(all(n in namen for n in soll), f"R {radius}: Operationen {namen}")
        for op in operationen_von(job):
            h.pruefe(len(op.Path.Commands) > 10, f"{op.Label}: {len(op.Path.Commands)} Befehle")
        if form is not None:
            erste = next(o for o in operationen_von(job) if o.Label == "3D-Schlichten T3")
            weg = vorschub(erste)
            h.pruefe(soll_weg < weg < soll_weg + 60, f"Vorschub {weg:.0f}, Vorschau {soll_weg:.0f}")
        Gui.Selection.clearSelection()
        Gui.SendMsgToActiveView("ViewFit")
        yield 800
        h.bild(f"3_angelegt_{was}")
        FreeCAD.closeDocument(doc.Name)
        yield 500
