# Eine breite Nut hobeln, die nicht überall gleich breit ist (Manuel, 2026-12-01, mit Skizze und
# Bild: „Das ist eine breite Nut … wo war das mit dem Aufschaben?“ – „Dann muss man halt die
# Schnittbreite etwas variieren“). Platte 260 × 100 × 10, darin eine Nut 5 tief: innen 200 × 40 mit
# R 8, außen 236 × 76 mit R 2 – an den Seiten 18 breit, in den Ecken bis 27,9. In der
# Werkzeugverwaltung die Testkiste (kein Stoßwerkzeug). Den Grund der Nut angeklickt, „Bearbeitung“:
# Unten steht das Angebot „Stoßwerkzeug … anlegen“ (bis 0.436 stand die Nut unter „Passt nicht“ –
# „nicht überall gleich breit“). Der Knopf legt eins an, „Dichtnut hobeln“ ist angehakt und fährt
# mehrere Spuren. Bilder: 1_angebot, 2_hobeln (der Block),
# 3_vorschau (die Spuren im Teil). Dann angelegt und per Doppelklick geändert: 5_aendern.
# ZEITLIMIT: 900
import FreeCAD
import FreeCADGui as Gui
import Part

V = FreeCAD.Vector
NEUES_FENSTER = True  # „Bearbeitung“ in Schritten


def _rechteck(a, b, r):
    return Part.Wire(
        Part.makePlane(a - 2 * r, b - 2 * r, V(-a / 2 + r, -b / 2 + r, 0)).Wires[0]
    ).makeOffset2D(r, 0, False, False, False)


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:  # Sprachwahl beim ersten Start
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 500

    from camaddon import gui_bearbeitung
    from camaddon import gui_bearbeitung_beta as beta
    from camaddon import hobeln_bahn as hb
    from camaddon import werkzeuge as wz

    wz.Bibliothek(list(wz.testkiste())).speichern()  # T1–T4 wie immer, kein Stoßwerkzeug
    doc = FreeCAD.newDocument("BreiteNut")
    nut_flaeche = Part.Face(_rechteck(236, 76, 2)).cut(Part.Face(_rechteck(200, 40, 8)))
    form = (
        Part.makeBox(260, 100, 10, V(-130, -50, 0))
        .cut(nut_flaeche.extrude(V(0, 0, 5)).translated(V(0, 0, 5)))
        .removeSplitter()
    )
    teil = doc.addObject("Part::Feature", "Platte")
    teil.Shape = form
    doc.recompute()
    nuten = hb.alle_hobelnuten(teil.Shape)
    print(ascii(f"BREIT Nuten {[(n.name, n.grund, n.breite, n.breite_max) for n in nuten]}"))
    h.pruefe(len(nuten) == 1 and not nuten[0].grund, f"Nut: {[(n.name, n.grund) for n in nuten]}")
    if not nuten or nuten[0].grund:
        return
    nut = nuten[0]
    Gui.activateWorkbench("CAMWorkbench")
    Gui.Selection.addSelection(doc.Name, teil.Name, nut.name)
    yield 500
    gui_bearbeitung.nullpunkt_vorgeben(None)
    Gui.runCommand("CamAddon_Bearbeitung")
    yield from h.warte_auf(lambda: gui_bearbeitung.BearbeitungPanel.offen is not None, 60000)
    yield 2000
    panel = gui_bearbeitung.BearbeitungPanel.offen
    h.pruefe(isinstance(panel, beta.BetaPanel), f"nicht in Schritten: {type(panel).__name__}")
    if panel is None or panel.job is None:
        return

    def fertig_gerechnet():
        return not panel.vorschau_laeuft() and all(
            b.vorschau is not None or not b.aktiv() or b.gerechnet for b in panel.bloecke
        )

    yield from h.warte_auf(fertig_gerechnet, 300000)
    yield 1500
    block = panel.hobeln
    satz, knopf = panel.unfertig_satz.text(), panel.unfertig_knopf.text()
    print(ascii(f"BREIT Angebot {satz!r} {knopf!r}"), flush=True)
    h.pruefe(not panel.unfertig_angebot.isHidden(), "kein Angebot für ein Stoßwerkzeug")
    h.pruefe("Stoßwerkzeug" in knopf, f"Knopf: {knopf!r}")
    h.pruefe("gleich breit" not in block.erklaerung.text(), "Hobeln: „nicht überall gleich breit“")
    panel.seite_zeigen(beta.UEBERSICHT)
    yield 1000
    h.bild("1_angebot", panel.form)
    if panel.unfertig_angebot.isHidden():
        return
    panel.unfertig_knopf.click()
    yield 1500
    yield from h.warte_auf(fertig_gerechnet, 300000)
    yield 1500
    text = block.ergebnis.text()
    print(ascii(f"BREIT Block {block.moeglich} {block.aktiv()} {text!r}"), flush=True)
    h.pruefe(block.moeglich and block.aktiv(), f"Dichtnut hobeln: {block.erklaerung.text()!r}")
    h.pruefe(not block.hinweis.text(), f"rot: {block.hinweis.text()!r}")
    je_nut = getattr(block.vorschau, "je_nut", None) or []
    spuren = je_nut[0].get("spuren") if je_nut else None
    print(ascii(f"BREIT je_nut {[{k: v for k, v in e.items() if k != 'punkte'} for e in je_nut]}"))
    # Vorgeschlagen ist ein Stoßwerkzeug b 4 (Manuel, 01.12.: „der Standart hobel sollte 4mm haben
    # keine 17!“) – in der 18 bis 27,9 breiten Nut also viele Spuren.
    stoss = block.fraeser()
    print(ascii(f"BREIT Werkzeug {stoss.name if stoss else None}"), flush=True)
    h.pruefe(stoss is not None and abs(stoss.schneidenbreite - 4.0) < 1e-9, f"Klinge: {stoss}")
    h.pruefe(spuren is not None and spuren >= 5, f"Spuren: {spuren}")
    panel.seite_zeigen(beta.abschnitt(block) + beta.ERSTER_ABSCHNITT)
    yield 800
    h.bild("2_hobeln", panel.form)
    panel._block_zeigen(block)
    yield 1500
    Gui.activeDocument().activeView().viewIsometric()
    Gui.SendMsgToActiveView("ViewFit")
    yield 800
    h.bild("3_vorschau")
    Gui.activeDocument().activeView().viewTop()
    Gui.SendMsgToActiveView("ViewFit")
    yield 800
    h.bild("4_von_oben")

    # --- Anlegen, dann per Doppelklick ändern: es geht „Bearbeitung“ auf (bis 0.437 der
    # 4-Achs-Assistent – Manuel: „ich kann in der Operation keine neuen Werkzeuge anlegen“), mit
    # dem Stoßwerkzeug gewählt und „Anderer Fräser …“ als letztem Eintrag.
    from camaddon import hobeln as hop

    job = panel.job
    panel.seite_zeigen(beta.UEBERSICHT)
    yield 1000
    h.pruefe(panel.accept() is True, "„Anlegen“ ging nicht")
    yield 3000
    yield from h.warte_auf(lambda: not doc.isTouched(), 300000)
    ops = [o for o in job.Operations.Group if hop.ist_hobeln(o)]
    h.pruefe(len(ops) == 1, f"Operationen: {[o.Label for o in job.Operations.Group]}")
    if not ops:
        return
    op = ops[0]
    op.ViewObject.Proxy.doubleClicked(op.ViewObject)
    yield 1500
    panel = gui_bearbeitung.BearbeitungPanel.offen
    h.pruefe(panel is not None and panel.zu_aendern is op, "Doppelklick öffnet nicht „Bearbeitung“")
    if panel is None:
        return
    yield from h.warte_auf(fertig_gerechnet, 300000)
    block = panel.hobeln
    h.pruefe(panel.block_zu_aendern is block, "beim Ändern: nicht der Block Dichtnut hobeln")
    eintraege = [block.wahl_fraeser.itemText(i) for i in range(block.wahl_fraeser.count())]
    print(ascii(f"BREIT Aendern {eintraege}"), flush=True)
    h.pruefe(block.fraeser() is not None and block.fraeser().art == wz.STOSSWERKZEUG,
             f"beim Ändern: Werkzeug {block.fraeser()}")  # fmt: skip
    h.pruefe(eintraege and eintraege[-1] == gui_bearbeitung.tr("ba.fraeser.anderer"),
             f"beim Ändern kein „Anderer Fräser“: {eintraege}")  # fmt: skip
    if isinstance(panel, beta.BetaPanel):
        panel.seite_zeigen(beta.abschnitt(block) + beta.ERSTER_ABSCHNITT)
    yield 800
    h.bild("5_aendern", panel.form)
    panel.reject()
    yield 1000
    # FreeCADs eigenes „Bearbeiten“ (setEdit) – an Manuels FreeCAD 26.3 stürzte es ab („setEdit:
    # Access violation“): öffnet jetzt unser Fenster gleich danach.
    Gui.getDocument(doc.Name).setEdit(op.Name)
    yield 2000
    panel = gui_bearbeitung.BearbeitungPanel.offen
    h.pruefe(
        panel is not None and panel.zu_aendern is op, "„Bearbeiten“ öffnet nicht „Bearbeitung“"
    )
    if panel is not None:
        yield from h.warte_auf(fertig_gerechnet, 300000)
        panel.reject()
    yield 500
    Gui.getDocument(doc.Name).Modified = False
    FreeCAD.closeDocument(doc.Name)
    yield 300
