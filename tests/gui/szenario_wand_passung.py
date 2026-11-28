# Außenwand als Passung (Manuel, 2026-11-28: „also wenn es eine passung ist nicht in ordnung wenn es
# keine passung ist ist das ok so ... muss auswählbar sein“). Platte 80 × 60 × 15 mit einer Tasche
# 40 × 30 × 6, Starterkiste, das Rohteil mit Aufmaß ringsum. „Alles vorschlagen“, dann „Schlichten
# danach“ angehakt: Ohne Haken „Passung – erst vorfräsen“ nimmt der Schlichtzug an der Außenwand das
# ganze Rohteil in einem (wie bisher). Mit Haken: „… vorher auf das Aufmaß vorgefräst“, die Zeit
# länger, „Anlegen“ legt „Wände vorfräsen T1“ vor „Wände schlichten T1“ an; der Messstopp steht dann
# zwischen ihnen. Bilder: 1_ohne, 2_passung, 3_angelegt.
# ZEITLIMIT: 900
import FreeCAD
import FreeCADGui as Gui
import Part

NEUES_FENSTER = True  # „Bearbeitung“ in Schritten
V = FreeCAD.Vector


def _platte():
    return Part.makeBox(80, 60, 15).cut(Part.makeBox(40, 30, 7, V(20, 15, 9))).removeSplitter()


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
    from camaddon import kontur as ko
    from camaddon import messstopp as ms
    from camaddon import werkzeuge as wz

    wz.Bibliothek(wz.starterkiste()).speichern()
    doc = FreeCAD.newDocument("WandPassung")
    doc.UndoMode = 1
    teil = doc.addObject("Part::Feature", "Platte")
    teil.Shape = _platte()
    doc.recompute()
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

    panel.knopf_alles.click()
    yield 1500
    yield from h.warte_auf(fertig_gerechnet, 300000)
    yield 2000
    block = panel.schlichten_danach
    if not block.aktiv():
        block.haken.setChecked(True)
        yield 1500
        yield from h.warte_auf(fertig_gerechnet, 300000)
        yield 2000
    passung = block.haken_felder.get("passung")
    h.pruefe(passung is not None and not passung.isChecked(), "„Passung“ fehlt oder vorbelegt an")
    ohne, zeit_ohne = block.ergebnis.text(), block.zeit or 0.0
    print("WP ohne", block.aktiv(), repr(ohne), zeit_ohne, flush=True)
    h.pruefe("vorgefräst" not in ohne, f"ohne Haken schon vorgefräst: {ohne!r}")
    panel.seite_zeigen(beta.ERSTER_ABSCHNITT + beta.SCHLICHTEN)
    yield 1500
    h.bild("1_ohne", panel.form)
    if passung is None:
        return

    passung.setChecked(True)
    block.haken_felder["messstopp"].setChecked(True)
    # Zeilenabstand 0: Vorschau und Operation nehmen beide den Fräserradius (bis 0.401 nahm die
    # Operation das Aufmaß – 5 Versätze statt 1, Zweifler).
    block.felder["zeilenabstand"].setText("0")
    yield 1500
    yield from h.warte_auf(fertig_gerechnet, 300000)
    yield 2000
    mit, zeit_mit = block.ergebnis.text(), block.zeit or 0.0
    print("WP mit", repr(mit), zeit_mit, flush=True)
    h.pruefe("vorgefräst" in mit, f"mit Haken nicht vorgefräst: {mit!r}")
    h.pruefe(zeit_mit > zeit_ohne, f"vorfräsen ohne Zeit: {zeit_mit} gegen {zeit_ohne}")
    h.bild("2_passung", panel.form)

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
    namen = [o.Label for o in neu]
    print("WP ops", namen, flush=True)
    vor = [o for o in neu if o.Label.startswith("Wände vorfräsen")]
    stopp = [o for o in neu if ms.ist_messstopp(o)]
    fertig = [o for o in neu if o.Label.startswith("Wände schlichten")]
    h.pruefe(len(vor) == 1 and len(fertig) == 1 and len(stopp) == 1, f"Operationen: {namen}")
    if vor and fertig and stopp:
        h.pruefe(
            neu.index(vor[0]) < neu.index(stopp[0]) < neu.index(fertig[0]),
            f"nicht vorfräsen – messen – schlichten: {namen}",
        )
        h.pruefe(ko.ist_kontur(vor[0]) and len(vor[0].Path.Commands) > 5, "Vorfräsen ohne Bahn")
        abstand = getattr(vor[0].Zeilenabstand, "Value", vor[0].Zeilenabstand)
        radius = float(vor[0].ToolController.Tool.Diameter) / 2
        h.pruefe(abs(float(abstand) - radius) < 1e-6, f"Zeilenabstand {abstand} statt {radius}")
    Gui.Selection.clearSelection()
    Gui.SendMsgToActiveView("ViewFit")
    yield 1000
    h.bild("3_angelegt")
    FreeCAD.closeDocument(doc.Name)
    yield 300
