# „Dichtnut hobeln“ an der Drehmaschine (hobeln_drehmaschine; Manuel, 2026-11-15: „bei mir auf der
# maschine muss eine auser mittige eckige nut auch hobeln gehen .. und da sollte man einfach die c4
# (hauptspindel) und die C1 (werkzeug spindel) berechnen“): ein Drehteil Ø 80 × 20, in der Stirn
# eine Nut 3 breit, 2 tief – Mittellinie Rechteck 40 × 25 mit R 6, 8 mm außermittig. Die
# Beispiel-Drehmaschine wie Manuels CLX (Hauptspindel S4/C4, Werkzeugantrieb S1/C1, Y ± 60).
# 4-Achs-Assistent mit der Stirn, Stange Ø 80 (= Fertigmaß), von dort „Bearbeitung“ von vorn; der
# Grund der Nut angeklickt. Wie an der Fräse: kein Stoßwerkzeug – unten der Knopf, der eins anlegt
# und „Dichtnut hobeln“ anhakt; im Block die Zeile „Drehmaschine mit Y: C4 steht auf 0°, X und Y
# fahren die Nut, C1 dreht die Klinge“. „Anlegen“, dann „Programm schreiben“ (Siemens): die Gruppe
# „Dichtnut hobeln“ mit den Befehlen des Werkzeugantriebs, im Programm SPOS[1]=DC(…) und C4 fest;
# mit „Spindel als Rundachse mitführen“ M1=70, C1=DC(…), M1=5.
# Bilder: 1_angebot, 2_hobeln (der Block mit der Zeile zum Weg), 3_vorschau (die Bahn im Teil),
# 4_programm (SPOS[1]), 5_programm_achse (M1=70, C1=DC).
# ZEITLIMIT: 1200
import os
import tempfile

import FreeCAD
import FreeCADGui as Gui
import Part

NEUES_FENSTER = True  # „Bearbeitung“ in Schritten


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:  # Sprachwahl beim ersten Start
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 500
    from camaddon import beispielmaschine, gui_bearbeitung, gui_vierachs
    from camaddon import gui_bearbeitung_beta as beta
    from camaddon import hobeln as hop
    from camaddon import hobeln_bahn as hb
    from camaddon import vierachs_rohteil as vr
    from camaddon import werkzeuge as wz

    # Wie szenario_stirn_bund: ein radialer und ein axialer Fräser im VDI30 – der axiale bringt
    # den Verweis zu „Bearbeitung“ von vorn; kein Stoßwerkzeug.
    bibliothek = wz.Bibliothek()
    radial = bibliothek.neuer_halter("vdi30_radial")
    axial = bibliothek.neuer_halter("vdi30_axial")
    for nummer, halter in ((1, radial), (3, axial)):
        w = bibliothek.neues_werkzeug()
        w.nummer, w.name, w.durchmesser, w.schneiden = nummer, "494W D12", 12.0, 4
        w.schneidenlaenge, w.laenge_spindelnase, w.halter = 26.0, 110.0, halter.kennung
        w.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.SCHRUPPEN, ae=5.4, ap=22, vc=150, fz=0.07)]
    bibliothek.speichern()
    masse = beispielmaschine.DrehmaschinenMasse(hauptspindel=4, werkzeugantrieb=1)
    asm, _maschine = beispielmaschine.lade(beispielmaschine.DREHMASCHINE, masse)
    yield from h.warte_auf(lambda: FreeCAD.ActiveDocument is asm.Document)
    yield 300
    asm.Document.saveAs(os.path.join(tempfile.mkdtemp(), "clx.FCStd"))
    yield 300

    V = FreeCAD.Vector
    doc = FreeCAD.newDocument("Drehteil")
    doc.UndoMode = 1
    mittellinie = Part.Wire(Part.makePlane(28.0, 13.0, V(-6.0, -6.5, 0)).Wires[0]).makeOffset2D(
        6.0, 0, False, False, False
    )
    aussen = Part.Face(mittellinie.makeOffset2D(1.5, 0, False, False, False))
    innen = Part.Face(mittellinie.makeOffset2D(-1.5, 0, False, False, False))
    nut = aussen.cut(innen).extrude(V(0, 0, 2.0))
    nut.translate(V(0, 0, -2.0))
    teil = doc.addObject("Part::Feature", "Drehteil")
    teil.Shape = Part.makeCylinder(40.0, 20.0, V(0, 0, -20)).cut(nut).removeSplitter()
    doc.recompute()
    nuten = hb.hobelnuten(teil.Shape)
    h.pruefe(len(nuten) == 1, f"Dichtnuten: {[n.name for n in nuten]}")
    if not nuten:
        return
    grund = nuten[0].name
    vorn = next(
        f"Face{i + 1}"
        for i, f in enumerate(teil.Shape.Faces)
        if vr.ist_eben(f)
        and (vr.aussennormale(f) - V(0, 0, 1)).Length < 1e-9
        and abs(f.BoundBox.ZMin) < 1e-6
    )
    Gui.activateWorkbench("CAMWorkbench")
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, teil.Name, vorn)
    yield 500
    Gui.runCommand("CamAddon_Vierachs")
    yield 1500
    panel = gui_vierachs.VierachsPanel.offen
    h.pruefe(panel is not None and panel.job is not None, "kein 4-Achs-Fenster oder kein Job")
    if panel is None or panel.job is None:
        return
    panel.feld_stange.setText("80")
    panel.feld_stange.editingFinished.emit()
    panel.felder_laenge["planaufmass"].setText("0")
    panel.felder_laenge["planaufmass"].editingFinished.emit()
    yield from h.warte_auf(lambda: not panel._uhr.isActive(), 3000)
    yield from h.warte_auf(lambda: not (panel.einfahren and panel.einfahren.laeuft()), 3000)
    yield 500
    panel.knopf_weiter.click()
    yield 500
    yield from h.warte_auf(lambda: not panel.rechnet_noch(), 180000)
    yield 800
    yield from h.warte_auf(lambda: not panel.rechnet_noch(), 180000)
    yield 300
    text = panel.axial_hinweis.text()
    h.pruefe('href="' in text, f"kein Verweis zu „Bearbeitung“ von vorn: {text!r}")
    if 'href="' not in text:
        return
    panel.axial_hinweis.linkActivated.emit(text.split('href="', 1)[1].split('"', 1)[0])
    yield from h.warte_auf(
        lambda: getattr(gui_bearbeitung.BearbeitungPanel.offen, "job", None) is not None, 20000
    )
    yield 1500
    dialog = gui_bearbeitung.BearbeitungPanel.offen
    h.pruefe(dialog is not None, "„Bearbeitung“ nicht offen")
    if dialog is None:
        return
    job = dialog.job
    if dialog.knopf_weiter.isEnabled() and dialog.knopf_weiter.isVisible():
        dialog.knopf_weiter.click()
        yield 500
    dialog.flaeche_umschalten(grund)
    yield 500
    if vorn in dialog.gewaehlte:
        dialog.flaeche_umschalten(vorn)
        yield 500
    print(ascii(f"gewählt: {dialog.gewaehlte}"), flush=True)

    def fertig_gerechnet():
        return not dialog.vorschau_laeuft() and all(
            b.vorschau is not None or not b.aktiv() or b.gerechnet for b in dialog.bloecke
        )

    yield from h.warte_auf(fertig_gerechnet, 300000)
    yield 1500
    block = dialog.hobeln
    satz, knopf = dialog.unfertig_satz.text(), dialog.unfertig_knopf.text()
    print(ascii(f"Angebot: {satz!r} {knopf!r}"), flush=True)
    h.pruefe(not block.aktiv(), "Dichtnut hobeln von sich aus angehakt")
    h.pruefe("Stoßwerkzeug" in knopf, f"kein Knopf fürs Stoßwerkzeug: {satz!r} {knopf!r}")
    h.bild("1_angebot", dialog.form)
    dialog.unfertig_knopf.click()
    yield 1500
    yield from h.warte_auf(fertig_gerechnet, 300000)
    yield 1500
    h.pruefe(block.aktiv(), f"Hobeln nicht angehakt: {block.erklaerung.text()!r}")
    ergebnis = block.ergebnis.text()
    print(ascii(f"Block: {ergebnis!r} | rot {block.hinweis.text()!r}"), flush=True)
    h.pruefe(grund in ergebnis and "Umläufe" in ergebnis, f"Ergebnis: {ergebnis!r}")
    h.pruefe(
        "Drehmaschine mit Y" in ergebnis and "C4 steht auf 0" in ergebnis and "C1" in ergebnis,
        f"keine Zeile zum Weg: {ergebnis!r}",
    )
    dialog.seite_zeigen(beta.abschnitt(block) + beta.ERSTER_ABSCHNITT)
    yield 800
    h.bild("2_hobeln", dialog.form)
    dialog._block_zeigen(block)
    yield 1500
    Gui.activeDocument().activeView().viewIsometric()
    Gui.SendMsgToActiveView("ViewFit")
    yield 800
    h.bild("3_vorschau")
    dialog.seite_zeigen(beta.UEBERSICHT)
    yield 800
    h.pruefe(dialog.accept() is True, "„Anlegen“ ging nicht")
    yield 3000
    yield from h.warte_auf(lambda: not doc.isTouched(), 300000)
    ops = [o for o in job.Operations.Group if hop.ist_hobeln(o)]
    h.pruefe(len(ops) == 1 and ops[0].Nuten == 1, f"Operationen: {[o.Label for o in ops]}")
    fertig = beta.FertigFenster.offen
    if fertig is not None:
        yield from h.warte_auf(lambda: fertig.fertig, 120000)
        fertig.close()
    yield from _programm_fenster(h, doc, job)
    FreeCAD.closeDocument(doc.Name)
    yield 300


def _programm_fenster(h, doc, job):
    """„Programm schreiben“ an der Drehmaschine: die Befehle des Werkzeugantriebs statt der Spindel,
    SPOS[1]=DC(…) je Satz, C4 fest; mit dem Haken „Spindel als Rundachse“ M1=70, C1=DC(…), M1=5."""
    from PySide import QtGui

    from camaddon import gui_programm

    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, job.Name)
    yield 300
    Gui.runCommand("CamAddon_ProgrammSchreiben")
    yield 1500
    d = gui_programm.ProgrammDialog.offen
    h.pruefe(d is not None, "„Programm schreiben“ öffnet kein Fenster")
    if d is None:
        return
    d.wahl_steuerung.setCurrentIndex(d.wahl_steuerung.findData("siemens"))
    yield 2500
    print(ascii(f"Felder: {sorted(f for f in d.felder if 'winkel' in f or 'achse' in f)}"))
    h.pruefe(
        {"werkzeug_winkel_satz", "werkzeug_achse_ein"} <= set(d.felder)
        and "spindel_winkel_satz" not in d.felder,
        f"Felder an der Drehmaschine: {sorted(d.felder)}",
    )
    text = d._programm().text
    zeilen = text.splitlines()
    spos = [i for i, z in enumerate(zeilen) if "SPOS[1]=DC(" in z]
    c4 = [w for z in zeilen for w in z.split() if w.startswith("C4=")]
    print(ascii(f"Programm: {len(zeilen)} Zeilen, {len(spos)} SPOS[1], C4 {c4[:3]}"), flush=True)
    h.pruefe(len(spos) > 100 and len(c4) == 1, f"Programm: {len(spos)} SPOS[1], C4 {c4[:3]}")

    def zeigen(zeile):
        d.vorschau.moveCursor(QtGui.QTextCursor.End)
        cursor = d.vorschau.textCursor()
        cursor.setPosition(d.vorschau.document().findBlockByLineNumber(max(0, zeile)).position())
        d.vorschau.setTextCursor(cursor)
        d.vorschau.ensureCursorVisible()

    if spos:
        zeigen(spos[0] - 6)
    d.einstellungen.ensureWidgetVisible(d.felder["werkzeug_winkel_satz"][1])
    yield 800
    h.bild("4_programm", d)
    haken = d.haken.get("spindel_achse")
    h.pruefe(haken is not None and haken.isEnabled(), "kein Haken „Spindel als Rundachse“")
    if haken is not None:
        haken.setChecked(True)
        yield 2500
        mit = d._programm().text.splitlines()
        c1 = [i for i, z in enumerate(mit) if "C1=DC(" in z]
        # Nicht gleich viele Zeilen: C1 steht als Achswort in jedem Satz, SPOS seit 0.438.0 nur,
        # wo sich der Winkel ändert (postprozessor.WINKEL_GLEICH – auf der Geraden keine neue
        # Orientierung). Verglichen wird deshalb wie in test_hobeln_drehmaschine: die C1-Winkel,
        # nach derselben Schwelle ausgedünnt, sind die SPOS-Winkel.
        from camaddon import postprozessor as pp

        def winkel(zeile, wort):
            return zeile.split(wort)[1].split(")")[0]

        c1_wechsel, steht = [], None
        for i in c1:
            neu = float(winkel(mit[i], "C1=DC("))
            if steht is None or abs((neu - steht + 180.0) % 360.0 - 180.0) >= pp.WINKEL_GLEICH:
                c1_wechsel.append(winkel(mit[i], "C1=DC("))
                steht = neu
        spos_winkel = [winkel(zeilen[i], "SPOS[1]=DC(") for i in spos]
        print(ascii(f"als Achse: {len(c1)} C1=DC, davon {len(c1_wechsel)} Wechsel"), flush=True)
        h.pruefe(
            mit.count("M1=70") == 1
            and mit.count("M1=5") == 1
            and mit.index("M1=70") < mit.index("M1=5")
            and c1_wechsel == spos_winkel
            and not any("SPOS[1]" in z for z in mit),
            f"als Achse: {mit.count('M1=70')}x M1=70, {mit.count('M1=5')}x M1=5, {len(c1_wechsel)}"
            f" von {len(c1)} C1=DC gegen {len(spos)} SPOS, noch SPOS:"
            f" {any('SPOS[1]' in z for z in mit)}",
        )
        if c1:
            zeigen(c1[0] - 6)
        d.einstellungen.ensureWidgetVisible(d.felder["werkzeug_achse_aus"][1])
        yield 800
        h.bild("5_programm_achse", d)
        haken.setChecked(False)
        yield 800
    d.close()
    yield 500
