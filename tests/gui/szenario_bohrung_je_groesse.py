# Bohrungen je Größe (Manuel, 2026-11-28: „durchmesser 11 wird gebohrt ... und ja wenns es passungen
# sein müssen ... würde ich wahrscheinlich die 11er und die 18er vorbohren und mit nem 8er oder 10er
# fräser machen und die grosse mit nem 16 fräser“; „bohren, wofür ein Bohrer da ist?“ – „ja auf
# jeden fall“). Platte 120 × 80 × 20: eine Bohrung Ø 40 durch, vier Ø 11 durch mit Flachsenkung
# Ø 18 × 8, zwei Ø 3 durch. Starterkiste (Ø 6, 12, 20) und Bohrer Ø 3, Ø 10, Ø 11, Ø 16. Alles
# vorschlagen: „Bohren“ bohrt die vier Ø 11 (der Bohrer ist da) und mit T13 die Ø 3, „Bohrung
# fräsen“ fräst den Rest je Größe mit seinem Fräser – die Ø 40 mit dem Ø 20, die Senkungen mit
# dem Ø 12; die Zeile nennt beide. „Passung“ angehakt: „Bohren“ gibt die neun ab, die ein Fräser
# kann – die Ø 3 (in sie passt kein Fräser der Kiste) bohrt es weiter (bis 0.401 blieben sie ganz
# ohne Bearbeitung, Zweifler); vorher bohren Ø 16 und Ø 10 vor. „Anlegen“: Vorbohren, dann je
# Fräser eine „Bohrung fräsen T…“, alle mit Bahn, und T13 bohrt die Ø 3. Bilder: 1_je_groesse,
# 2_passung, 3_angelegt.
# ZEITLIMIT: 900
import FreeCAD
import FreeCADGui as Gui
import Part

NEUES_FENSTER = True  # „Bearbeitung“ in Schritten
V = FreeCAD.Vector
LOECHER = ((20, 20), (100, 20), (20, 60), (100, 60))
KLEINE = ((60, 8), (60, 72))  # Ø 3: kein Fräser der Starterkiste passt hinein


def _platte():
    platte = Part.makeBox(120, 80, 20)
    platte = platte.cut(Part.makeCylinder(20, 22, V(60, 40, -1)))
    for x, y in LOECHER:
        platte = platte.cut(Part.makeCylinder(5.5, 22, V(x, y, -1)))
        platte = platte.cut(Part.makeCylinder(9, 9, V(x, y, 12)))
    for x, y in KLEINE:
        platte = platte.cut(Part.makeCylinder(1.5, 22, V(x, y, -1)))
    return platte.removeSplitter()


def _bohrer(wz, nummer, d):
    from camaddon import werkzeugkiste as wk

    w = wz.Werkzeug(
        nummer=nummer, name=f"HSS {d:g}", art=wz.BOHRER, durchmesser=d, schneiden=2,
        schneidenlaenge=max(8 * d, 40.0), spitzenwinkel=118.0, schneidstoff=wz.HSS,
    )  # fmt: skip
    wk.richtwerte_eintragen(w)
    return w


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:  # Sprachwahl beim ersten Start
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 500

    from camaddon import bohren as bh
    from camaddon import bohrung as bo
    from camaddon import gui_bearbeitung
    from camaddon import gui_bearbeitung_beta as beta
    from camaddon import werkzeuge as wz

    kiste = wz.starterkiste() + [_bohrer(wz, 10, 10.0), _bohrer(wz, 11, 11.0)]
    kiste += [_bohrer(wz, 16, 16.0), _bohrer(wz, 13, 3.0)]
    wz.Bibliothek(kiste).speichern()
    doc = FreeCAD.newDocument("BohrungJeGroesse")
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
    bohren, bohrung = panel.bohren, panel.bohrung
    text = bohrung.ergebnis.text()
    print("BJ bohren", bohren.aktiv(), repr(bohren.ergebnis.text()), flush=True)
    print("BJ bohrung", bohrung.aktiv(), wz.zeile(bohrung.fraeser()), repr(text), flush=True)
    h.pruefe(bohren.aktiv() and "6 Bohrungen" in bohren.ergebnis.text(), "Bohren: nicht 4 + 2")
    h.pruefe(bohrung.aktiv(), "„Bohrung fräsen“ nicht angehakt")
    h.pruefe("T4 1×" in text and "T1 4×" in text, f"je Größe ihr Fräser: {text!r}")
    h.pruefe("T13" in bohren.ergebnis.text(), "Bohren: die Ø 3 bohrt nicht T13")
    h.pruefe("Passung" in bohrung.haken_felder["passung"].text(), "kein Haken „Passung“")
    h.pruefe(not bohrung.haken_felder["passung"].isChecked(), "„Passung“ vorbelegt an")
    panel.seite_zeigen(beta.ERSTER_ABSCHNITT + beta.LOECHER)
    yield 1500
    h.bild("1_je_groesse", panel.form)

    bohrung.haken_felder["passung"].setChecked(True)
    yield 1500
    yield from h.warte_auf(fertig_gerechnet, 300000)
    yield 2000
    text = bohrung.ergebnis.text()
    print("BJ passung", bohren.aktiv(), repr(text), flush=True)
    form = panel.job.Model.Group[0].Shape
    h.pruefe(bohren.aktiv(), "Passung: „Bohren“ abgehakt – die Ø 3 bohrt niemand")
    h.pruefe(len(panel._flaechen(bohren, form)) == 2, "Passung: „Bohren“ nicht nur die zwei Ø 3")
    h.pruefe("9 Bohrungen" in text, f"Passung: nicht alle neun gefräst: {text!r}")
    h.pruefe("kleiner als der Fräser" not in text, f"Passung: Ø 3 bei „Bohrung fräsen“: {text!r}")
    h.pruefe(text.count("vorbohren") == 2, f"Passung: nicht mit Ø 16 und Ø 10 vorgebohrt: {text!r}")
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
    print("BJ ops", namen, flush=True)
    gebohrt = [o for o in neu if bh.ist_bohren(o)]
    klein = [o for o in gebohrt if abs(float(o.ToolController.Tool.Diameter) - 3.0) < 1e-6]
    vor = [o for o in gebohrt if o not in klein]
    h.pruefe(len(klein) == 1, f"Passung: keine Bohr-Operation für die Ø 3: {namen}")
    gefraest = [o for o in neu if bo.ist_bohrungsfraesen(o)]
    h.pruefe(len(vor) >= 2, f"Vorbohren fehlt: {namen}")
    h.pruefe(len(gefraest) == 3, f"nicht je Fräser eine „Bohrung fräsen“: {namen}")
    if vor and gefraest:
        h.pruefe(neu.index(vor[-1]) < neu.index(gefraest[0]), f"Vorbohren nicht davor: {namen}")
    for op in gefraest:
        h.pruefe(op.Bohrungen > 0 and len(op.Path.Commands) > 5, f"{op.Label} ohne Bahn")
    h.pruefe(sum(op.Bohrungen for op in gefraest) == 9, "nicht alle neun Bohrungen gefräst")
    Gui.Selection.clearSelection()
    Gui.SendMsgToActiveView("ViewFit")
    yield 1000
    h.bild("3_angelegt")
    FreeCAD.closeDocument(doc.Name)
    yield 300
