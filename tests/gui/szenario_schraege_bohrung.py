# „Schräge Bohrung“ an der 3-Achs-Fräse (schraege_bohrung, schraege_bohrung_bahn) an Manuels Testteil
# beispiele/testteil_schräge_bohrung_mit_rundnutfraeser.FCStd: Scheibe Ø 100 × 30 mit einer Bohrung
# Ø 50, 3° gegen Z geneigt. In der Werkzeugverwaltung die Testkiste (T1–T4) und ein Bohrer Ø 20 (T5),
# kein Werkzeug, das unter den Rand reicht. „Alles vorschlagen“: Die Wand der Bohrung ist gewählt (nicht
# mehr „von oben nicht“), „Nicht fertig“ nennt den Überhang mit dem Knopf „simmill PX R1 anlegen“. Ein
# Klick: „Schräge Bohrung vorbohren“ (T5, der größte Bohrer, der passt), „… vorarbeiten“ (Schaftfräser)
# und „… fertig“ (die Simtek-Platte) sind angehakt, mit Zeit. „Anlegen“: die drei Operationen in dieser
# Folge; das Fertigfräsen nur G3 (Gleichlauf). Bilder: 1_vorschlag (mit dem Knopf), 2_loecher (die drei
# Blöcke), 3_vorschau (die Bahnen im Teil), 4_uebersicht, 5_angelegt.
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
    from camaddon import bohren as bh
    from camaddon import gui_bearbeitung
    from camaddon import gui_bearbeitung_beta as beta
    from camaddon import schraege_bohrung as sbop
    from camaddon import schraege_bohrung_bahn as sbb
    from camaddon import werkzeuge as wz
    from camaddon.sprache import tr

    bohrer = wz.Werkzeug(
        nummer=5, name="Bohrer 20", art=wz.BOHRER, durchmesser=20.0, schneiden=2,
        schneidenlaenge=60.0, schneidstoff=wz.HSS,
    )  # fmt: skip
    bohrer.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.BOHREN, vc=25.0, fz=0.15)]
    wz.Bibliothek(wz.testkiste() + [bohrer]).speichern()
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
    Gui.Selection.addSelection(doc.Name, teil.Name, "Face3")  # die Oberseite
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
    panel.knopf_alles.click()
    yield 1500
    h.pruefe(wand in panel.gewaehlte, f"Wand nicht gewählt: {panel.gewaehlte}")

    def fertig_gerechnet():
        return not panel.vorschau_laeuft() and all(
            b.vorschau is not None or not b.aktiv() or b.gerechnet for b in panel.bloecke
        )

    yield from h.warte_auf(fertig_gerechnet, 300000)
    yield 2000
    satz = panel.unfertig_satz.text()
    knopf = panel.unfertig_knopf.text()
    print("SB vorschlag", repr(satz), repr(knopf), flush=True)
    h.pruefe("hängt" in satz and "über" in satz, f"Satz: {satz!r}")
    h.pruefe("simmill PX" in knopf and knopf.endswith("anlegen"), f"Knopf: {knopf!r}")
    h.pruefe(not panel.schraeg_fertig.aktiv(), "Fertig ohne Werkzeug angehakt")
    h.bild("1_vorschlag", panel.form)

    panel.unfertig_knopf.click()
    yield 1500
    yield from h.warte_auf(fertig_gerechnet, 300000)
    yield 2000
    for block in (panel.schraeg_vorbohren, panel.schraeg_vorarbeiten, panel.schraeg_fertig):
        fraeser = block.fraeser()
        print(
            "SB block", block.s.kennung, block.aktiv(), fraeser and wz.zeile(fraeser),
            repr(block.ergebnis.text()), repr(block.hinweis.text()), block.zeit, flush=True,
        )  # fmt: skip
        h.pruefe(block.aktiv(), f"{block.s.kennung} nicht angehakt")
        h.pruefe(not block.hinweis.text(), f"{block.s.kennung} rot: {block.hinweis.text()!r}")
        h.pruefe(block.zeit is not None and block.zeit > 0, f"{block.s.kennung}: keine Zeit")
    vorschau = panel.schraeg_fertig.vorschau
    if vorschau is not None and bohrungen:
        import math

        m = bohrungen[0].mitte(15.0)
        weit = max(math.hypot(p.x - m[0], p.y - m[1]) for p in vorschau.punkte)
        print("SB vorschau", len(vorschau.punkte), f"am weitesten {weit:.2f}", flush=True)
        h.pruefe(weit > 18.0, f"Vorschau ohne Umläufe an der Wand: {weit:.2f}")
    vorbohrer = panel.schraeg_vorbohren.fraeser()
    h.pruefe(vorbohrer is not None and vorbohrer.nummer == 5, f"Vorbohrer: {vorbohrer}")
    scheibe = panel.schraeg_fertig.fraeser()
    h.pruefe(scheibe is not None and scheibe.art == wz.NUTENFRAESER, f"Scheibe: {scheibe}")
    h.pruefe(panel.unfertig.isHidden(), f"noch „Nicht fertig“: {panel.unfertig.text()!r}")
    panel.seite_zeigen(beta.abschnitt(panel.schraeg_fertig) + beta.ERSTER_ABSCHNITT)
    yield 800
    h.bild("2_loecher", panel.form)
    # Vorarbeiten abgehakt: Nach dem Bohren Ø 20 stehen bis 15,8 mm vor der Wand – das Fertigfräsen
    # sagt rot, warum nicht, und „Nicht fertig“ bietet den Knopf, der es wieder anhakt (Zweifler
    # 2026-11-27: vorher fuhr die Scheibe dann vom Mittelpunkt aus ins Volle).
    panel.schraeg_vorarbeiten.haken.setChecked(False)
    yield 1500
    yield from h.warte_auf(fertig_gerechnet, 300000)
    yield 2000
    rot = panel.schraeg_fertig.hinweis.text()
    print("SB ohne vorarbeiten", repr(rot), repr(panel.unfertig_knopf.text()), flush=True)
    h.pruefe("vor der Wand" in rot, f"ohne Vorarbeiten nicht rot: {rot!r}")
    h.pruefe(panel.unfertig_knopf.text() == tr("ba.sb.vorarbeit_anhaken"),
             f"Knopf: {panel.unfertig_knopf.text()!r}")  # fmt: skip
    h.bild("2b_ohne_vorarbeiten", panel.form)
    panel.unfertig_knopf.click()
    yield 1500
    yield from h.warte_auf(fertig_gerechnet, 300000)
    yield 2000
    h.pruefe(panel.schraeg_vorarbeiten.aktiv(), "Vorarbeiten nicht wieder angehakt")
    h.pruefe(not panel.schraeg_fertig.hinweis.text(), "Fertig nach dem Knopf noch rot")
    panel._block_zeigen(panel.schraeg_fertig)
    yield 1500
    Gui.activeDocument().activeView().viewTop()  # von oben: die Höhenlinien in der Bohrung
    Gui.SendMsgToActiveView("ViewFit")
    yield 800
    h.bild("3_vorschau")

    panel.seite_zeigen(beta.UEBERSICHT)
    yield 1500
    h.pruefe("Schräge Bohrung" in panel.uebersicht_text.text(), "fehlt in der Übersicht")
    h.bild("4_uebersicht", panel.form)
    h.pruefe(panel.accept() is True, "„Anlegen“ ging nicht")
    yield 3000
    yield from h.warte_auf(lambda: not doc.isTouched(), 300000)
    ops = list(job.Operations.Group)
    namen = [o.Label for o in ops]
    print("SB ops", namen, flush=True)
    bohren = [i for i, o in enumerate(ops) if bh.ist_bohren(o) and "Schräge" in o.Label]
    vor = [i for i, o in enumerate(ops) if sbop.ist_schraege_bohrung(o, sbop.SCHRITT_VORARBEITEN)]
    fertig = [i for i, o in enumerate(ops) if sbop.ist_schraege_bohrung(o, sbop.SCHRITT_FERTIG)]
    h.pruefe(len(bohren) == 1 and len(vor) == 1 and len(fertig) == 1, f"Operationen: {namen}")
    if bohren and vor and fertig:
        h.pruefe(bohren[0] < vor[0] < fertig[0], f"Folge: {namen}")
        op = ops[fertig[0]]
        befehle = {b.Name for b in op.Path.Commands}
        h.pruefe("G1" in befehle and "G2" not in befehle, f"Gleichlauf: {sorted(befehle)}")
        print("SB fertig", op.Hoehen, float(op.Rest), len(op.Path.Commands), flush=True)
    fenster = beta.FertigFenster.offen
    if fenster is not None:
        yield from h.warte_auf(lambda: fenster.fertig, 120000)
        fenster.close()
    Gui.Selection.clearSelection()
    Gui.activeDocument().activeView().viewTop()
    Gui.SendMsgToActiveView("ViewFit")
    yield 800
    h.bild("5_angelegt")
    FreeCAD.closeDocument(doc.Name)
    yield 300
