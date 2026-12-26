# „Bearbeitung (Fräsen)“: „Restmaterial“, wo der große Fräser nicht hineinkam (2026-12-26). Block
# 100 × 60 × 20 mit einer Tasche 60 × 40 × 7 und einer Insel darin, links nur 10 mm Kanal; T1 der
# Standardfräser Ø 12, T3 ein Schaftfräser Ø 6. Alle Wände gewählt, Kontur mit T1: Restmaterial
# fährt die Ecken und sagt, dass im Kanal etwas stehen bleibt. Danach eine geschlossene Tasche
# 60 × 10 allein: ein roter Satz. Beide Male steht der nächste Schritt dahinter, „„Räumen“ mit T3 …
# anhaken“; angeklickt räumt T3 die Tasche, und das Restmaterial fährt überall.
import FreeCAD
import FreeCADGui as Gui
import Part

V = FreeCAD.Vector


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

    t1 = wz.standardwerkzeug()
    t3 = wz.Werkzeug(nummer=3, name="VHM 6", durchmesser=6.0, schneiden=3, schneidenlaenge=16.0)
    t3.schnittwerte[wz.ALLE] = [
        wz.Einsatz(art=wz.SCHRUPPEN, ae=3.0, ap=3.0, vc=120.0, fz=0.03),
        wz.Einsatz(art=wz.SCHLICHTEN, ae=0.2, ap=7.0, vc=120.0, fz=0.03),
    ]
    wz.Bibliothek([t1, t3]).speichern()

    insel = Part.makeBox(60, 40, 7, V(20, 10, 13)).cut(Part.makeBox(16, 12, 7, V(30, 24, 13)))
    schmal = Part.makeBox(60, 10, 7, V(20, 25, 13))
    for nummer, (was, tasche) in enumerate((("Insel", insel), ("Schmal", schmal))):
        doc = FreeCAD.newDocument(was)
        doc.UndoMode = 1
        teil = doc.addObject("Part::Feature", "Block")
        teil.Shape = Part.makeBox(100, 60, 20).cut(tasche).removeSplitter()
        doc.recompute()
        waende = [
            f"Face{i + 1}"
            for i, f in enumerate(teil.Shape.Faces)
            if f.BoundBox.ZMax - f.BoundBox.ZMin > 1e-6 and f.BoundBox.ZMin > 12.9
        ]
        h.pruefe(len(waende) == (8, 4)[nummer], f"{was}: Wände {waende}")
        Gui.activateWorkbench("CAMWorkbench")
        Gui.SendMsgToActiveView("ViewFit")
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(doc.Name, teil.Name, waende[0])
        yield 500
        Gui.runCommand("CamAddon_Bearbeitung")
        yield 2000
        panel = gui_bearbeitung.BearbeitungPanel.offen
        h.pruefe(panel is not None and panel.job is not None, "kein Fenster oder kein Job")
        if panel is None or panel.job is None:
            return
        for name in waende[1:]:
            panel.flaeche_umschalten(name)
        panel.felder_rohteil["oben"].setText("0")
        yield from h.warte_auf(lambda p=panel: not p._rohteil_uhr.isActive(), 3000)
        kontur, rest = panel.kontur, panel.rest
        yield from h.warte_auf(lambda k=kontur, p=panel: k.gerechnet or p.raeumen.gerechnet, 120000)
        yield 1500
        # Nur die Kontur mit T1, dann das Restmaterial
        for block in (panel.nut, panel.raeumen, panel.restraeumen):
            if block.aktiv():
                block.haken.setChecked(False)
        kontur.haken.setChecked(True)
        rest.haken.setChecked(True)
        yield from h.warte_auf(lambda p=panel: not p.vorschau_laeuft(), 120000)
        panel.seite_zeigen(2)
        if nummer == 0:
            yield from h.warte_auf(lambda r=rest: r.vorschau is not None, 60000)
            yield 1500
            text = rest.ergebnis.text()
            h.pruefe("Wo noch alles voll steht" in text, f"{was}: {text!r}")
            h.pruefe("anhaken" in text, f"{was}: kein Verweis: {text!r}")
            h.pruefe(not rest.hinweis.text(), f"{was}: rot {rest.hinweis.text()!r}")
        else:
            rest.felder["davor"].setText("12")
            yield from h.warte_auf(lambda r=rest: bool(r.hinweis.text()), 60000)
            yield 1500
            text = rest.hinweis.text()
            h.pruefe("steht noch alles voll" in text and "mit T3" in text, f"{was}: {text!r}")
            # Der große Fräser passt nicht in die Tasche – nicht: „vor keiner Wand steht Rohteil“
            satz = kontur.hinweis.text()
            h.pruefe("Ø 12 passt hier nicht hinein" in satz, f"{was}: Kontur sagt {satz!r}")
        print(ascii(f"{was}: {text}"))
        h.bild(f"{2 * nummer + 1}_{was.lower()}", panel.form)
        if "anhaken" in text:
            # Der nächste Schritt: angeklickt ist der Block an, und danach fährt das Restmaterial
            ziel = text.split('href="', 1)[1].split('"', 1)[0]
            rest._hinweis_verweis(ziel)
            kennung = ziel.split(":", 1)[1] or "raeumen"  # „raeumen_mit:“
            block = next(b for b in panel.bloecke if b.s.kennung == kennung)
            yield from h.warte_auf(lambda b=block: b.gerechnet and b.vorschau is not None, 120000)
            yield from h.warte_auf(lambda p=panel: not p.vorschau_laeuft(), 120000)
            yield 500
            h.pruefe(block.aktiv(), f"{was}: {kennung} nicht angehakt")
            nachher = [
                f"{b.s.kennung}: {b.ergebnis.text()} {b.hinweis.text()}"
                for b in panel.bloecke
                if b.aktiv()
            ]
            print(ascii(f"{was}, danach: {nachher}"))
            alles = rest.ergebnis.text() + rest.hinweis.text()
            h.pruefe("alles voll" not in alles, f"{was}, danach: {alles!r}")
            h.pruefe(rest.vorschau is not None, f"{was}, danach fährt es nicht: {alles!r}")
            h.bild(f"{2 * nummer + 2}_{was.lower()}_danach", panel.form)
        panel.reject()
        yield 500
        FreeCAD.closeDocument(doc.Name)
        yield 300
