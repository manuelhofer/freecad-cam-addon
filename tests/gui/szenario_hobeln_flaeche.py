# Fläche hobeln über eine Skizze (Manuel, 2026-12-01: „dass man eine Skizze zeichnet und dann sagt,
# okay, die Skizze auswählt und dann bearbeiten drückt und dann als Hobeln sozusagen schon dasteht.
# Und natürlich sollte sie umlaufend sein … auf der Fläche sind jetzt natürlich da erstmal 2 Zehntel
# Aufmaß“). Platte 180 × 120 × 8, darauf eine Erhöhung 120 × 60 R 10, 2 hoch; eine Skizze mit ihrem
# Umriss liegt auf ihrer Oberseite. In der Werkzeugverwaltung die Testkiste (kein Stoßwerkzeug).
# Die Skizze gewählt, „Bearbeitung“: Der Block heißt „Fläche hobeln“ und ist angehakt, das Angebot
# legt ein Stoßwerkzeug b 4 an, die Vorschau fährt 12 Spuren von außen nach innen. „Anlegen“: die
# Operation hängt an der Skizze; ein Doppelklick öffnet sie wieder als „Fläche hobeln“.
# Bilder: 1_offen, 2_flaeche (der Block), 3_spuren (im Teil, von oben), 4_angelegt, 5_aendern.
# ZEITLIMIT: 900
import FreeCAD
import FreeCADGui as Gui
import Part

V = FreeCAD.Vector
NEUES_FENSTER = True  # „Bearbeitung“ in Schritten


def _rr(a, b, r, z=0.0):
    return Part.Wire(
        Part.makePlane(a - 2 * r, b - 2 * r, V(-a / 2 + r, -b / 2 + r, z)).Wires[0]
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
    from camaddon import hobeln as hop
    from camaddon import werkzeuge as wz

    wz.Bibliothek(list(wz.testkiste())).speichern()  # T1–T4 wie immer, kein Stoßwerkzeug
    doc = FreeCAD.newDocument("Dichtflaeche")
    form = (
        Part.makeBox(180, 120, 8, V(-90, -60, 0))
        .fuse(Part.Face(_rr(120, 60, 10, 8)).extrude(V(0, 0, 2)))
        .removeSplitter()
    )
    teil = doc.addObject("Part::Feature", "Platte")
    teil.Shape = form
    skizze = doc.addObject("Sketcher::SketchObject", "Dichtflaeche")
    skizze.Placement = FreeCAD.Placement(V(0, 0, 10), FreeCAD.Rotation())
    for kante in _rr(120, 60, 10).Edges:
        if isinstance(kante.Curve, Part.Circle):
            skizze.addGeometry(
                Part.ArcOfCircle(kante.Curve, kante.FirstParameter, kante.LastParameter)
            )
        else:
            skizze.addGeometry(Part.LineSegment(kante.Vertexes[0].Point, kante.Vertexes[1].Point))
    doc.recompute()
    Gui.activateWorkbench("CAMWorkbench")
    Gui.SendMsgToActiveView("ViewFit")
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, skizze.Name)
    yield 500
    gui_bearbeitung.nullpunkt_vorgeben(None)
    Gui.runCommand("CamAddon_Bearbeitung")
    yield from h.warte_auf(lambda: gui_bearbeitung.BearbeitungPanel.offen is not None, 60000)
    yield 2000
    panel = gui_bearbeitung.BearbeitungPanel.offen
    h.pruefe(isinstance(panel, beta.BetaPanel), f"nicht in Schritten: {type(panel).__name__}")
    if panel is None or panel.job is None:
        return
    print(ascii(f"FLAECHE Skizze {panel.skizze} gewaehlt {panel.gewaehlte}"), flush=True)
    h.pruefe(panel.skizze is not None and panel.skizze[0] == skizze.Name, f"Skizze: {panel.skizze}")

    def fertig_gerechnet():
        return not panel.vorschau_laeuft() and all(
            b.vorschau is not None or not b.aktiv() or b.gerechnet for b in panel.bloecke
        )

    yield from h.warte_auf(fertig_gerechnet, 300000)
    yield 1500
    block = panel.hobeln
    h.pruefe(
        block.titel.text() == block.haken.text() == "Fläche hobeln",
        f"Titel: {block.titel.text()!r}, Haken: {block.haken.text()!r}",
    )
    panel.seite_zeigen(beta.UEBERSICHT)
    yield 1000
    h.bild("1_offen", panel.form)
    if not panel.unfertig_angebot.isHidden():
        knopf = panel.unfertig_knopf.text()
        print(ascii(f"FLAECHE Angebot {knopf!r}"), flush=True)
        h.pruefe("Stoßwerkzeug b 4" in knopf, f"Knopf: {knopf!r}")
        panel.unfertig_knopf.click()
        yield 1500
        yield from h.warte_auf(fertig_gerechnet, 300000)
        yield 1500
    h.pruefe(block.aktiv(), f"Fläche hobeln nicht angehakt: {block.erklaerung.text()!r}")
    stoss = block.fraeser()
    h.pruefe(stoss is not None and stoss.art == wz.STOSSWERKZEUG, f"Werkzeug: {stoss}")
    print(ascii(f"FLAECHE Block {block.aktiv()} {block.ergebnis.text()!r}"), flush=True)
    h.pruefe(not block.hinweis.text(), f"rot: {block.hinweis.text()!r}")
    je = getattr(block.vorschau, "je_nut", None) or []
    spuren = je[0].get("spuren") if je else None
    h.pruefe(spuren == 12, f"Spuren: {spuren}")
    panel.seite_zeigen(beta.abschnitt(block) + beta.ERSTER_ABSCHNITT)
    yield 800
    h.bild("2_flaeche", panel.form)
    panel._block_zeigen(block)
    yield 1500
    Gui.activeDocument().activeView().viewTop()
    Gui.SendMsgToActiveView("ViewFit")
    yield 800
    h.bild("3_spuren")

    # --- Anlegen: die Operation hängt an der Skizze; die anderen Blöcke lassen 0,2 stehen -----
    from camaddon import raeumen as ra

    job = panel.job
    panel.seite_zeigen(beta.UEBERSICHT)
    yield 1000
    h.pruefe(panel.accept() is True, "„Anlegen“ ging nicht")
    yield 3000
    yield from h.warte_auf(lambda: not doc.isTouched(), 300000)
    ops = list(job.Operations.Group)
    print(ascii(f"FLAECHE Operationen {[o.Label for o in ops]}"), flush=True)
    hobel = [o for o in ops if hop.ist_hobeln(o)]
    h.pruefe(
        len(hobel) == 1 and hobel[0].Skizze == skizze, f"Operationen: {[o.Label for o in ops]}"
    )
    from camaddon import planfraesen as pf

    for o in ops:
        if ra.ist_raeumen(o):
            print(ascii(f"FLAECHE Raeumen {o.Label} Rest {ra.boden_rest_von(o)}"), flush=True)
        if pf.ist_planfraesen(o):
            # Die Oberseite der Erhöhung ist die Fläche: das Planfräsen lässt 0,2 stehen.
            tiefste = min(
                (float(c.Parameters["Z"]) for c in o.Path.Commands
                 if c.Name in ("G1", "G01") and "Z" in c.Parameters),
                default=None,
            )  # fmt: skip
            print(ascii(f"FLAECHE Plan {o.Label} tiefster Satz {tiefste}"), flush=True)
            h.pruefe(tiefste is not None and tiefste >= 10.2 - 1e-6, f"Planfräsen bis {tiefste}")
    if hobel:
        befehle = len(hobel[0].Path.Commands)
        print(ascii(f"FLAECHE Bahn {befehle} Befehle, Endtiefe {float(hobel[0].FinalDepth)}"))
        h.pruefe(befehle > 100, f"keine Bahn: {befehle} Befehle")
    h.bild("4_angelegt")
    if not hobel:
        return

    # --- Ändern per Doppelklick: wieder „Fläche hobeln“ ---------------------------------------
    hobel[0].ViewObject.Proxy.doubleClicked(hobel[0].ViewObject)
    yield 1500
    panel = gui_bearbeitung.BearbeitungPanel.offen
    h.pruefe(panel is not None and panel.zu_aendern is hobel[0], "Doppelklick öffnet nichts")
    if panel is None:
        return
    yield from h.warte_auf(fertig_gerechnet, 300000)
    h.pruefe(panel.skizze is not None, "beim Ändern: keine Skizze")
    h.pruefe(
        panel.hobeln.titel.text() == "Fläche hobeln", f"beim Ändern: {panel.hobeln.titel.text()}"
    )
    if isinstance(panel, beta.BetaPanel):
        panel.seite_zeigen(beta.abschnitt(panel.hobeln) + beta.ERSTER_ABSCHNITT)
    yield 800
    h.bild("5_aendern", panel.form)
    panel.reject()
    yield 500
    Gui.getDocument(doc.Name).Modified = False
    FreeCAD.closeDocument(doc.Name)
    yield 300
