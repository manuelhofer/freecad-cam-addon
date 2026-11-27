# Bohrungen aus zwei Halbzylindern (wie oft nach STEP-Export) und das Restmaterial (Alltagsteile,
# 2026-11-27): Platte 110 × 110 × 8, vier Ø 7 durch, jede Wand aus zwei Halbzylindern, Achse nach
# unten. Starterkiste. „Alles vorschlagen“: „Restmaterial“ ist nicht angehakt (vorher galt die
# zweite Hälfte als Rundung kleiner als der Ø 12), „Nicht fertig“ bietet „Bohrer Ø 7 anlegen“. Ein
# Klick: „Bohren“ bohrt die vier, kein Restmaterial danach (vorher lief es zu 100 % durch die Luft,
# 52 mm), nichts „nicht fertig“. Bilder: 1_vorschlag, 2_gebohrt.
# ZEITLIMIT: 600
import FreeCAD
import FreeCADGui as Gui
import Part

NEUES_FENSTER = True  # „Bearbeitung“ in Schritten
V = FreeCAD.Vector


def _platte():
    platte = Part.makeBox(110, 110, 8)
    for x, y in ((17, 17), (93, 17), (17, 93), (93, 93)):
        for drehung in (0, 180):
            haelfte = Part.makeCylinder(3.5, 10, V(x, y, 9), V(0, 0, -1), 180)
            haelfte.rotate(V(x, y, 0), V(0, 0, 1), drehung)
            platte = platte.cut(haelfte)
    return Part.Solid(platte.Shells[0])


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
    from camaddon import werkzeuge as wz

    wz.Bibliothek(wz.starterkiste()).speichern()
    doc = FreeCAD.newDocument("GeteilteBohrung")
    doc.UndoMode = 1
    teil = doc.addObject("Part::Feature", "Platte")
    teil.Shape = _platte()
    doc.recompute()
    halbe = [f for f in teil.Shape.Faces if isinstance(f.Surface, Part.Cylinder)]
    h.pruefe(len(halbe) == 8, f"{len(halbe)} Zylinderflächen statt 8 Hälften")
    oben = next(
        f"Face{i + 1}"
        for i, f in enumerate(teil.Shape.Faces)
        if abs(f.BoundBox.ZMin - 8) < 1e-6 and f.BoundBox.ZLength < 1e-6
    )
    Gui.activateWorkbench("CAMWorkbench")
    Gui.Selection.addSelection(doc.Name, teil.Name, oben)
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

    panel.knopf_alles.click()
    yield 1500
    yield from h.warte_auf(fertig_gerechnet, 300000)
    yield 2000
    knopf = panel.unfertig_knopf.text() if not panel.unfertig_angebot.isHidden() else ""
    print("GB vorschlag", [b.s.kennung for b in panel.aktive_bloecke()], repr(knopf), flush=True)
    h.pruefe(not panel.rest.aktiv(), "Restmaterial angehakt (die zweite Hälfte als Rundung)")
    h.pruefe(knopf.startswith("Bohrer Ø 7"), f"Knopf: {knopf!r}")
    h.bild("1_vorschlag", panel.form)
    if knopf:
        panel.unfertig_knopf.click()
        yield 1500
        yield from h.warte_auf(fertig_gerechnet, 300000)
        yield 2000
    aktiv = [b.s.kennung for b in panel.aktive_bloecke()]
    print("GB danach", aktiv, flush=True)
    h.pruefe(panel.bohren.aktiv() and panel.bohren.zeit, "„Bohren“ nicht angehakt oder ohne Zeit")
    h.pruefe(not panel.rest.aktiv(), f"Restmaterial nach dem Bohren angehakt: {aktiv}")
    h.pruefe(panel.unfertig.isHidden(), f"noch „Nicht fertig“: {panel.unfertig.text()!r}")
    panel.seite_zeigen(beta.UEBERSICHT)
    yield 1500
    h.bild("2_gebohrt", panel.form)
    panel.reject()
    yield 500
    FreeCAD.closeDocument(doc.Name)
    yield 300
