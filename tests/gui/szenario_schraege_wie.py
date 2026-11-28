# „Wie soll die Schräge werden?“ an der 3-Achs-Fräse (Manuel, 2026-11-28: „ich für meinen teil würde
# es mit dem 12er fräser vorfräsen wollen und dann mit der kugel wegen der oberfläche abzeilen …
# aber wenn das ganze quick and dirty sein darf .. würde ich denke ich einen fasen fräser nehmen“).
# Klotz 100 × 60 × 30 mit einem Absatz auf z 20, davor eine Schräge 45° 10 × 10 von der Oberseite
# hinab auf ihn; Starterkiste und eine Kugel Ø 10. „Alles vorschlagen“: Die Frage steht da, „Schön“
# gewählt – 3D-Schruppen mit dem Schaftfräser, 3D-Schlichten mit der Kugel; „Schnell“ grau mit dem
# Knopf „Fasenfräser 90° Ø 25 anlegen“, „Gekippt spannen“: eigene Aufspannung. Ein Klick auf den
# Knopf: der Fasenfräser ist da, „Schnell“ gewählt, der Block „Fase“ macht die Schräge in einer
# Runde, schneller als „schön“, die 3D-Blöcke nicht. „Gekippt spannen“: Die Schräge kommt in einer
# eigenen Ebene dran. Zurück auf „Schnell“, „Anlegen“: „Fase T…“ mit Bahn. Bilder: 1_schoen,
# 2_schnell, 3_gekippt, 4_angelegt.
# ZEITLIMIT: 1200
import FreeCAD
import FreeCADGui as Gui
import Part

NEUES_FENSTER = True  # „Bearbeitung“ in Schritten
V = FreeCAD.Vector


def _klotz():
    klotz = Part.makeBox(100, 60, 30)
    punkte = [V(-1, 10, 30), V(-1, 20, 20), V(-1, 61, 20), V(-1, 61, 31), V(-1, 9, 31)]
    weg = Part.Face(Part.makePolygon([*punkte, punkte[0]])).extrude(V(102, 0, 0))
    return klotz.cut(weg).removeSplitter()


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:  # Sprachwahl beim ersten Start
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 500

    from camaddon import fase as fa
    from camaddon import gui_bearbeitung
    from camaddon import gui_bearbeitung_beta as beta
    from camaddon import werkzeuge as wz
    from camaddon import werkzeugkiste as wk

    kugel = wz.Werkzeug(
        nummer=5, name="Kugel 10", art=wz.KUGELFRAESER, durchmesser=10.0, schneiden=2,
        schneidenlaenge=20.0,
    )  # fmt: skip
    wk.richtwerte_eintragen(kugel)
    wz.Bibliothek(wz.starterkiste() + [kugel]).speichern()
    doc = FreeCAD.newDocument("SchraegeWie")
    doc.UndoMode = 1
    teil = doc.addObject("Part::Feature", "Klotz")
    teil.Shape = _klotz()
    doc.recompute()
    schraege = next(
        f"Face{i + 1}"
        for i, f in enumerate(teil.Shape.Faces)
        if 0.1 < abs(f.normalAt(0, 0).z) < 0.9
    )
    Gui.activateWorkbench("CAMWorkbench")
    Gui.Selection.addSelection(doc.Name, teil.Name)
    yield 500
    gui_bearbeitung.nullpunkt_vorgeben(None)
    Gui.runCommand("CamAddon_Bearbeitung")
    yield from h.warte_auf(lambda: gui_bearbeitung.BearbeitungPanel.offen is not None, 60000)
    yield 2000
    panel = gui_bearbeitung.BearbeitungPanel.offen
    if panel is None or panel.job is None:
        h.pruefe(False, "kein Fenster")
        return

    def fertig_gerechnet():
        return not panel.vorschau_laeuft() and all(
            b.vorschau is not None or not b.aktiv() or b.gerechnet for b in panel.bloecke
        )

    def zeigen(marke):
        frage = panel.frage_schraege
        zustand = {
            k: (frage.knoepfe[k].isEnabled(), frage.knoepfe[k].isChecked(), frage.zeiten[k].text())
            for k in frage.knoepfe
        }
        print("SW", marke, panel._weg.get("schraege"), zustand, flush=True)
        print("SW   hinweis", repr(panel.schraege_hinweis.text()), flush=True)
        for b in (panel.schruppen3d, panel.schlichten3d, panel.fase):
            werkzeug = b.fraeser()
            print(
                "SW  ", b.s.titel(), b.aktiv(), werkzeug and wz.zeile(werkzeug),
                repr(b.ergebnis.text()), b.zeit, flush=True,
            )  # fmt: skip
        return zustand

    panel.knopf_alles.click()
    yield 1500
    yield from h.warte_auf(fertig_gerechnet, 600000)
    yield 3000
    h.pruefe(schraege in panel.gewaehlte, f"Schräge {schraege} nicht gewählt")
    zustand = zeigen("schoen")
    frage = panel.frage_schraege
    h.pruefe(not frage.widget.isHidden(), "keine Frage „Wie soll die Schräge werden?“")
    h.pruefe(zustand["schoen"][1], "„Schön“ nicht vorgewählt")
    h.pruefe(not zustand["schnell"][0], "„Schnell“ wählbar ohne Fasenfräser")
    h.pruefe(panel.schlichten3d.aktiv(), "3D-Schlichten nicht angehakt")
    kugel_da = panel.schlichten3d.fraeser()
    h.pruefe(kugel_da is not None and kugel_da.art == wz.KUGELFRAESER, "nicht mit der Kugel")
    h.pruefe("Ø 25" in panel.schraege_knopf.text(), f"Knopf: {panel.schraege_knopf.text()!r}")
    h.pruefe(panel.schraege_kugel_knopf.isHidden(), "Knopf „Kugel anlegen“, obwohl sie da ist")
    panel.seite_zeigen(beta.ERSTER_ABSCHNITT + beta.SCHRUPPEN)
    yield 1500
    h.bild("1_schoen", panel.form)
    schoen = sum(b.zeit or 0.0 for b in (panel.schruppen3d, panel.schlichten3d) if b.aktiv())

    panel.schraege_knopf.click()  # „Fasenfräser 90° Ø 25 anlegen“
    yield 1500
    yield from h.warte_auf(fertig_gerechnet, 600000)
    yield 3000
    zustand = zeigen("schnell")
    form = panel._form_im_job()
    print(
        "SW   verteilt", sorted(panel.fase.s.gross), sorted(panel.schlichten3d.s.ohne),
        panel._schraeg_schnell(form)[1:], panel._schraeg_weg(form), panel.fase.moeglich,
        panel.fase.von_hand, panel.schlichten3d.von_hand, flush=True,
    )  # fmt: skip
    print(
        "SW   flaechen", panel.schlichten3d.s.passt(form, schraege),
        panel._wahl(panel.schlichten3d), panel._flaechen(panel.schlichten3d, form),
        panel._flaechen(panel.fase, form), panel.fase.s.passt(form, schraege), flush=True,
    )  # fmt: skip
    h.pruefe(zustand["schnell"][0] and zustand["schnell"][1], "„Schnell“ nach dem Knopf nicht da")
    fase = panel.fase
    werkzeug = fase.fraeser()
    h.pruefe(fase.aktiv() and schraege in panel._flaechen(fase, panel._form_im_job()), "Fase?")
    h.pruefe(werkzeug is not None and werkzeug.art == wz.FASENFRAESER, "nicht mit dem Fasenfräser")
    h.pruefe(not fase.hinweis.text(), f"Fase rot: {fase.hinweis.text()!r}")
    h.pruefe(fase.zeit is not None and fase.zeit < schoen, f"schnell {fase.zeit} ≥ schön {schoen}")
    h.pruefe(
        schraege not in panel._flaechen(panel.schlichten3d, panel._form_im_job()),
        "3D-Schlichten fräst die Schräge auch",
    )
    h.bild("2_schnell", panel.form)

    frage.knoepfe["gekippt"].setChecked(True)
    yield 1500
    yield from h.warte_auf(fertig_gerechnet, 600000)
    yield 3000
    zeigen("gekippt")
    h.pruefe(schraege in panel._geschwenkt(panel._form_im_job()), "gekippt: nicht in der Ebene")
    h.bild("3_gekippt", panel.form)

    frage.knoepfe["schnell"].setChecked(True)
    yield 1500
    yield from h.warte_auf(fertig_gerechnet, 600000)
    yield 3000
    panel.seite_zeigen(beta.UEBERSICHT)  # „Anlegen“ gibt es in der Übersicht
    yield 1500
    yield from h.warte_auf(fertig_gerechnet, 300000)
    yield 2000
    vorher = {o.Name for o in panel.job.Operations.Group}
    h.pruefe(panel.accept(), "Anlegen ging nicht")
    yield 3000
    yield from h.warte_auf(lambda: not doc.isTouched(), 300000)
    yield 2000
    neu = [o for o in panel.job.Operations.Group if o.Name not in vorher]
    print("SW ops", [o.Label for o in neu], flush=True)
    fasen = [o for o in neu if fa.ist_fase_op(o)]
    h.pruefe(len(fasen) == 1, f"keine Fase: {[o.Label for o in neu]}")
    if fasen:
        op = fasen[0]
        h.pruefe(schraege in list(op.GrosseFasen), f"GrosseFasen: {list(op.GrosseFasen)}")
        h.pruefe(op.Fasen == 1 and len(op.Path.Commands) > 5, "Fase ohne Bahn")
    Gui.Selection.clearSelection()
    Gui.SendMsgToActiveView("ViewFit")
    yield 1000
    h.bild("4_angelegt")
    FreeCAD.closeDocument(doc.Name)
    yield 300
