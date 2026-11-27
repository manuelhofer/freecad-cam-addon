# „Schräge Bohrung“ – nur das Loch, ohne Bohrer (Manuel, 2026-11-27: „ich will aber auch nur das loch
# herstellen ... wenn ich es auswähle“ und „ich will ja auch ohne vorbohren heist ein fräser muss da
# vorfräsen und dann eben das fertigmachen mit dem werkzeug ... also halt auf der drei achs“). An seinem
# Testteil: NUR die Wand der schrägen Bohrung ist gewählt, im Magazin die Testkiste (kein Bohrer).
# „Alles vorschlagen“, „simmill PX R1 anlegen“: angehakt sind nur „Schräge Bohrung vorarbeiten“ und
# „… fertig“ – nichts außen herum, kein Vorbohren. „Anlegen“: genau diese zwei Operationen; das
# Vorarbeiten taucht mit einer Wendel aus dem Vollen ein (kein senkrechter Satz ins Material).
# Bilder: 1_nur_loch (die Blöcke), 2_vorschau, 3_angelegt.
# ZEITLIMIT: 900
import os

import FreeCAD
import FreeCADGui as Gui

NEUES_FENSTER = True  # „Bearbeitung“ in Schritten


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:  # Sprachwahl beim ersten Start
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 500

    import camaddon
    from camaddon import gui_bearbeitung
    from camaddon import gui_bearbeitung_beta as beta
    from camaddon import schraege_bohrung as sbop
    from camaddon import schraege_bohrung_bahn as sbb
    from camaddon import werkzeuge as wz

    wz.Bibliothek(wz.testkiste()).speichern()
    datei = os.path.join(
        camaddon.ADDON_ORDNER, "beispiele", "testteil_schräge_bohrung_mit_rundnutfraeser.FCStd"
    )
    doc = FreeCAD.openDocument(datei)
    doc.UndoMode = 1
    yield 1500
    teil = doc.getObject("Body")
    bohrungen = sbb.schraege_bohrungen(teil.Shape)
    h.pruefe(len(bohrungen) == 1, f"schräge Bohrungen: {bohrungen}")
    wand = bohrungen[0].name if bohrungen else "Face4"
    Gui.activateWorkbench("CAMWorkbench")
    Gui.Selection.addSelection(doc.Name, teil.Name, wand)  # NUR die Wand der Bohrung
    yield 500
    gui_bearbeitung.nullpunkt_vorgeben(None)
    Gui.runCommand("CamAddon_Bearbeitung")
    yield from h.warte_auf(lambda: gui_bearbeitung.BearbeitungPanel.offen is not None, 60000)
    yield 2000
    panel = gui_bearbeitung.BearbeitungPanel.offen
    h.pruefe(isinstance(panel, beta.BetaPanel), f"nicht in Schritten: {type(panel).__name__}")
    if panel is None or panel.job is None:
        return
    job = panel.job
    # NICHT „Alles vorschlagen“ (das nimmt alles, was in der Aufspannung von oben geht): die Schritte
    # mit der gewählten Fläche.
    panel.wie_modelliert()
    yield 500
    panel.seite_zeigen(beta.abschnitt(panel.schraeg_fertig) + beta.ERSTER_ABSCHNITT)
    yield 1500
    h.pruefe(wand in panel.gewaehlte, f"Wand nicht gewählt: {panel.gewaehlte}")

    def fertig_gerechnet():
        return not panel.vorschau_laeuft() and all(
            b.vorschau is not None or not b.aktiv() or b.gerechnet for b in panel.bloecke
        )

    yield from h.warte_auf(fertig_gerechnet, 300000)
    yield 2000
    if not panel.unfertig_knopf.isHidden() and "simmill" in panel.unfertig_knopf.text():
        panel.unfertig_knopf.click()
        yield 1500
        yield from h.warte_auf(fertig_gerechnet, 300000)
        yield 2000
    aktiv = sorted(b.s.kennung for b in panel.bloecke if b.aktiv())
    print("NL aktiv", aktiv, repr(panel.unfertig_satz.text()), repr(panel.unfertig_knopf.text()),
          flush=True)  # fmt: skip
    for block in (panel.schraeg_vorbohren, panel.schraeg_vorarbeiten, panel.schraeg_fertig):
        print("NL block", block.s.kennung, block.aktiv(), repr(block.ergebnis.text()),
              repr(block.hinweis.text()), block.zeit, flush=True)  # fmt: skip
    h.pruefe(
        aktiv == ["schraeg_fertig", "schraeg_vorarbeiten"],
        f"nur das Loch gewählt, ohne Bohrer – angehakt: {aktiv}",
    )
    h.pruefe(
        not panel.schraeg_fertig.hinweis.text(),
        f"Fertig rot: {panel.schraeg_fertig.hinweis.text()!r}",
    )
    panel.seite_zeigen(beta.abschnitt(panel.schraeg_fertig) + beta.ERSTER_ABSCHNITT)
    yield 800
    h.bild("1_nur_loch", panel.form)
    panel._block_zeigen(panel.schraeg_vorarbeiten)
    yield 1500
    Gui.activeDocument().activeView().viewIsometric()
    Gui.SendMsgToActiveView("ViewFit")
    yield 800
    h.bild("2_vorschau")
    panel.seite_zeigen(beta.UEBERSICHT)
    yield 1500
    h.pruefe(panel.accept() is True, "„Anlegen“ ging nicht")
    yield 3000
    yield from h.warte_auf(lambda: not doc.isTouched(), 300000)
    ops = list(job.Operations.Group)
    namen = [o.Label for o in ops]
    print("NL ops", namen, flush=True)
    vor = [o for o in ops if sbop.ist_schraege_bohrung(o, sbop.SCHRITT_VORARBEITEN)]
    fertig = [o for o in ops if sbop.ist_schraege_bohrung(o, sbop.SCHRITT_FERTIG)]
    h.pruefe(len(ops) == 2 and len(vor) == 1 and len(fertig) == 1, f"Operationen: {namen}")
    if vor:
        # Aus dem Vollen: kein Vorschubsatz, der im Material (unter der Oberseite Z 30) nur in Z fährt.
        x = y = z = None
        senkrecht, tiefste, abwaerts = [], 99.0, 0
        for b in vor[0].Path.Commands:
            p = b.Parameters
            nx, ny, nz = p.get("X", x), p.get("Y", y), p.get("Z", z)
            if b.Name in ("G1", "G2", "G3") and None not in (x, y, z, nx, ny, nz) and nz < z - 1e-6:
                abwaerts += 1
                if abs(nx - x) < 1e-6 and abs(ny - y) < 1e-6 and nz < 30.0 - 1e-6:
                    senkrecht.append((round(x, 2), round(y, 2), round(z, 2), round(nz, 2)))
            if b.Name in ("G1", "G2", "G3") and nz is not None:
                tiefste = min(tiefste, nz)
            x, y, z = nx, ny, nz
        print("NL vorarbeiten", len(vor[0].Path.Commands), "abwaerts", abwaerts, "senkrecht im Material",
              senkrecht[:3], "tiefste", tiefste, flush=True)  # fmt: skip
        h.pruefe(abwaerts > 10 and not senkrecht, f"senkrecht ins Material: {senkrecht[:3]}")
        h.pruefe(tiefste <= 0.0 + 1e-6, f"nicht durch: tiefste {tiefste}")
    fenster = beta.FertigFenster.offen
    if fenster is not None:
        yield from h.warte_auf(lambda: fenster.fertig, 120000)
        fenster.close()
    Gui.Selection.clearSelection()
    Gui.activeDocument().activeView().viewTop()
    Gui.SendMsgToActiveView("ViewFit")
    yield 800
    h.bild("3_angelegt")
    FreeCAD.closeDocument(doc.Name)
    yield 300
