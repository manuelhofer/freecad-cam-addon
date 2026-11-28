# „Schön“ ohne Kugel: der nächste Schritt als Knopf (Zweifler zu P-2026-11-28-03). Derselbe Klotz
# wie in szenario_schraege_wie (Schräge 45° 10 × 10 von der Oberseite auf einen Absatz), nur die
# Starterkiste – keine Kugel, kein Torusfräser. „Alles vorschlagen“: Unter der Frage steht, dass
# die Kugel fehlt, mit dem Knopf „Kugel Ø 12 anlegen“ (so groß wie der Schaftfräser, der
# vorfräst, höchstens Ø 12). Ein Klick: Die Kugel steht in der Werkzeugverwaltung, das
# 3D-Schlichten zeilt mit ihr ab, „Schön“ bleibt gewählt, Satz und Knopf sind weg. Bilder:
# 1_ohne_kugel, 2_kugel_angelegt.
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

    from camaddon import gui_bearbeitung
    from camaddon import gui_bearbeitung_beta as beta
    from camaddon import werkzeuge as wz

    wz.Bibliothek(wz.starterkiste()).speichern()
    doc = FreeCAD.newDocument("SchraegeKugel")
    doc.UndoMode = 1
    teil = doc.addObject("Part::Feature", "Klotz")
    teil.Shape = _klotz()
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
    yield from h.warte_auf(fertig_gerechnet, 600000)
    yield 3000
    frage = panel.frage_schraege
    knopf = panel.schraege_kugel_knopf
    hinweis = panel.schraege_hinweis.text()
    print("SK ohne", repr(hinweis), repr(knopf.text()), not knopf.isHidden(), flush=True)
    h.pruefe(not frage.widget.isHidden(), "keine Frage „Wie soll die Schräge werden?“")
    h.pruefe("Kugel" in hinweis, f"kein Satz, dass die Kugel fehlt: {hinweis!r}")
    h.pruefe(not knopf.isHidden() and "Ø 12" in knopf.text(), f"Knopf: {knopf.text()!r}")
    panel.seite_zeigen(beta.ERSTER_ABSCHNITT + beta.SCHRUPPEN)
    yield 1500
    h.bild("1_ohne_kugel", panel.form)

    knopf.click()  # „Kugel Ø 12 anlegen“
    yield 1500
    yield from h.warte_auf(fertig_gerechnet, 600000)
    yield 3000
    werkzeug = panel.schlichten3d.fraeser()
    print("SK mit", werkzeug and wz.zeile(werkzeug), panel._weg.get("schraege"),
          repr(panel.schraege_hinweis.text()), repr(panel.schlichten3d.ergebnis.text()),
          flush=True)  # fmt: skip
    gespeichert = [w for w in wz.Bibliothek.laden().werkzeuge if w.art == wz.KUGELFRAESER]
    h.pruefe(len(gespeichert) == 1, f"Kugel nicht gespeichert: {len(gespeichert)}")
    h.pruefe(werkzeug is not None and werkzeug.art == wz.KUGELFRAESER, "3D-Schlichten ohne Kugel")
    h.pruefe(panel.schlichten3d.aktiv(), "3D-Schlichten nicht angehakt")
    h.pruefe(panel._weg.get("schraege") == "schoen", "nicht mehr „schön“")
    h.pruefe(knopf.isHidden(), "Knopf noch da")
    h.pruefe("Kugel" not in panel.schraege_hinweis.text(), "Satz noch da")
    h.bild("2_kugel_angelegt", panel.form)
    FreeCAD.closeDocument(doc.Name)
    yield 300
