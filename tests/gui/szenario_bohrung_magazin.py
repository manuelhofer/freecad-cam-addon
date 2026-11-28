# Gebohrt wird mit Bohrern aus dem Magazin (Auftrag A1, P-2026-11-28-02: „Gibt es im Magazin einen
# Bohrer mit ihrem Ø …, wird sie GEBOHRT“). Die 3-Achs-Fräse gespeichert, im Magazin der
# Schaftfräser Ø 6 der Starterkiste und der Bohrer Ø 3 (T13); der Bohrer Ø 11 (T11) steht nur in
# der Werkzeugverwaltung. Platte 100 × 60 × 15 mit 2 × Ø 11 und 2 × Ø 3 durch. Alles
# vorschlagen: „Bohren“ bohrt mit T13 nur die zwei Ø 3, die zwei Ø 11 fräst „Bohrung fräsen“
# mit dem Ø 6 aus dem Magazin. Bis 0.401 nahm „Bohren“ den T11 von außerhalb des Magazins dazu
# (_nebenbohrer, Zweifler). Bild: 1_magazin.
# ZEITLIMIT: 900
import os
import tempfile

import FreeCAD
import FreeCADGui as Gui
import Part

NEUES_FENSTER = True
V = FreeCAD.Vector


def _platte():
    platte = Part.makeBox(100, 60, 15)
    for x, y, r in ((20, 20, 5.5), (80, 20, 5.5), (20, 45, 1.5), (80, 45, 1.5)):
        platte = platte.cut(Part.makeCylinder(r, 17, V(x, y, -1)))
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

    from camaddon import beispielmaschine, gui_bearbeitung
    from camaddon import gui_bearbeitung_beta as beta
    from camaddon import maschinenspeicher as msp
    from camaddon import werkzeuge as wz

    msp.speichern([])
    ordner = tempfile.mkdtemp()
    asm, _maschine = beispielmaschine.lade(beispielmaschine.FRAESE_3)
    yield from h.warte_auf(lambda: FreeCAD.ActiveDocument is asm.Document)
    pfad_fraese = os.path.join(ordner, "Fraese.FCStd")
    asm.Document.saveAs(pfad_fraese)
    msp.merken_datei(pfad_fraese)
    yield 300
    FreeCAD.closeDocument(asm.Document.Name)
    yield 300

    kiste = wz.starterkiste()
    sechser = next(
        w for w in kiste if w.art == wz.SCHAFTFRAESER and abs(w.durchmesser - 6.0) < 1e-6
    )
    b3, b11 = _bohrer(wz, 13, 3.0), _bohrer(wz, 11, 11.0)
    bibliothek = wz.Bibliothek(kiste + [b11, b3])
    magazin = bibliothek.neues_magazin("3-Achs-Fräse", pfad_fraese)
    magazin.hinzufuegen(sechser, 1)
    magazin.hinzufuegen(b3, 13)
    bibliothek.speichern()

    doc = FreeCAD.newDocument("BohrungMagazin")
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
    panel.wahl_maschine.setCurrentIndex(panel.wahl_maschine.findData(pfad_fraese))
    yield 1000
    h.pruefe(panel.magazin() is not None, "kein Magazin zur Fräse")

    def fertig_gerechnet():
        return not panel.vorschau_laeuft() and all(
            b.vorschau is not None or not b.aktiv() or b.gerechnet for b in panel.bloecke
        )

    panel.knopf_alles.click()
    yield 1500
    yield from h.warte_auf(fertig_gerechnet, 300000)
    yield 2000
    form = panel.job.Model.Group[0].Shape
    bohren, bohrung = panel.bohren, panel.bohrung
    gebohrt = panel._flaechen(bohren, form)
    gefraest = panel._flaechen(bohrung, form)
    neben = {k: v.durchmesser for k, v in panel._nebenbohrer(form).items()}
    print("BM bohren", bohren.aktiv(), wz.zeile(bohren.fraeser()) if bohren.fraeser() else None,
          repr(bohren.ergebnis.text()), gebohrt, neben, flush=True)  # fmt: skip
    print("BM bohrung", bohrung.aktiv(), repr(bohrung.ergebnis.text()), gefraest, flush=True)
    h.pruefe(bohren.aktiv(), "„Bohren“ nicht angehakt")
    h.pruefe(
        bohren.fraeser() is not None and abs(bohren.fraeser().durchmesser - 3.0) < 1e-6,
        "„Bohren“ nicht mit dem Bohrer Ø 3 aus dem Magazin",
    )
    h.pruefe(not any(abs(d - 11.0) < 1e-6 for d in neben.values()), f"T11 bohrt mit: {neben}")
    h.pruefe(len(gebohrt) == 2, f"„Bohren“ nicht nur die zwei Ø 3: {gebohrt}")
    h.pruefe(bohrung.aktiv() and "2 Bohrungen" in bohrung.ergebnis.text(), "Ø 11 nicht gefräst")
    panel.seite_zeigen(beta.ERSTER_ABSCHNITT + beta.LOECHER)
    yield 1500
    h.bild("1_magazin", panel.form)
    FreeCAD.closeDocument(doc.Name)
    yield 300
