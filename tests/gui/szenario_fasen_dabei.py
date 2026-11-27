# Ausgelassene Fasen stehen in der Übersicht (Zweifler 2026-11-27): Platte 80 × 60 × 15 mit einer
# 2-mm-Fase oben ringsum und einer Tasche, Starterkiste (kein Fasenfräser). „Alles vorschlagen“
# lässt die Fasen aus (Manuel, 2026-10-24: Fasen nur, wenn man sie dazunimmt) – die Übersicht sagt
# es: „4 Fasen sind nicht dabei (orange im Teil) … Fasen dazu“. Vorher sprangen die Schritte gleich
# in die Übersicht, und die Fase fehlte stumm (das Prüfen fand 1,5 mm rot). Ein Klick auf „Fasen
# dazu“: die Fasen sind gewählt, „Fase“ ist angehakt und hat eine Zeit (der Schaftfräser in
# Stufen), der Satz ist weg. Der Block „Fase“ bietet „Fasenfräser 90° Ø … anlegen“ an; ein Klick:
# Fase mit ihm in einer Runde, weniger als ein Drittel der Zeit. Bilder: 1_uebersicht (mit dem
# Satz), 2_fasen_dazu, 3_fasenfraeser.
# ZEITLIMIT: 600
import FreeCAD
import FreeCADGui as Gui
import Part

NEUES_FENSTER = True  # „Bearbeitung“ in Schritten
V = FreeCAD.Vector


def _platte():
    platte = Part.makeBox(80, 60, 15)
    oben = [
        k for k in platte.Edges if abs(k.BoundBox.ZMin - 15) < 1e-6 and k.BoundBox.ZLength < 1e-6
    ]
    platte = platte.makeChamfer(2.0, oben)
    tasche = Part.makeBox(30, 20, 6, V(25, 20, 9))
    return platte.cut(tasche).removeSplitter()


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
    doc = FreeCAD.newDocument("FasenDabei")
    doc.UndoMode = 1
    teil = doc.addObject("Part::Feature", "Platte")
    teil.Shape = _platte()
    doc.recompute()
    oben = next(
        f"Face{i + 1}"
        for i, f in enumerate(teil.Shape.Faces)
        if abs(f.BoundBox.ZMin - 15) < 1e-6 and f.BoundBox.ZLength < 1e-6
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
    panel.seite_zeigen(beta.UEBERSICHT)
    yield 1500
    fasen = panel._ausgelassene_fasen()
    text = panel.uebersicht_text.text()
    print("FD fasen", fasen, flush=True)
    print("FD uebersicht", repr(text[-600:]), flush=True)
    h.pruefe(len(fasen) == 4, f"ausgelassene Fasen: {fasen}")
    h.pruefe("4 Fasen sind nicht dabei" in text, "kein Satz zu den Fasen in der Übersicht")
    h.pruefe(beta.FASEN_DAZU in text, "kein Verweis „Fasen dazu“")
    h.pruefe(not panel.fase.aktiv(), "Fase ohne Klick angehakt")
    h.bild("1_uebersicht", panel.form)

    panel._uebersicht_verweis(beta.FASEN_DAZU)  # wie der Klick auf „Fasen dazu“
    yield 1500
    yield from h.warte_auf(fertig_gerechnet, 300000)
    yield 2000
    panel.seite_zeigen(beta.UEBERSICHT)
    yield 1500
    text = panel.uebersicht_text.text()
    block = panel.fase
    print(
        "FD danach", block.aktiv(), block.fraeser() and wz.zeile(block.fraeser()),
        repr(block.ergebnis.text()), repr(block.hinweis.text()), block.zeit, flush=True,
    )  # fmt: skip
    h.pruefe(all(n in panel.gewaehlte for n in fasen), f"Fasen nicht gewählt: {panel.gewaehlte}")
    h.pruefe(block.aktiv(), "„Fase“ nicht angehakt")
    h.pruefe(block.zeit is not None and block.zeit > 0, "„Fase“ ohne Zeit")
    h.pruefe("Fasen sind nicht dabei" not in text, "Satz zu den Fasen steht noch da")
    h.pruefe("Fase" in text, "„Fase“ fehlt in der Übersicht")
    h.bild("2_fasen_dazu", panel.form)

    # Kein Fasenfräser in der Starterkiste: Der Block „Fase“ bietet ihn an (Stufen 13,6 min).
    angebot = block.angebot.text()
    knoepfe = [k for k in block.angebot.knoepfe() if "anlegen" in k.text()]
    print("FD angebot", repr(angebot), [k.text() for k in knoepfe], flush=True)
    h.pruefe("Fasenfräser 90°" in angebot, f"kein Angebot Fasenfräser: {angebot!r}")
    h.pruefe(len(knoepfe) == 1, "kein Knopf „Fasenfräser … anlegen“")
    zeit_stufen = block.zeit or 0.0
    if knoepfe:
        knoepfe[0].click()
        yield 1500
        yield from h.warte_auf(fertig_gerechnet, 300000)
        yield 2000
        fraeser = block.fraeser()
        print("FD fasenfraeser", fraeser and wz.zeile(fraeser), block.zeit, flush=True)
        h.pruefe(fraeser is not None and fraeser.art == wz.FASENFRAESER, f"Fräser: {fraeser}")
        h.pruefe(not block.hinweis.text(), f"Fase rot: {block.hinweis.text()!r}")
        h.pruefe(
            block.zeit is not None and block.zeit < zeit_stufen / 3,
            f"Fase mit dem Fasenfräser {block.zeit} statt {zeit_stufen} min",
        )
        h.pruefe("Fasenfräser" not in block.angebot.text(), "Angebot steht noch da")
        panel.seite_zeigen(beta.UEBERSICHT)
        yield 1500
        h.bild("3_fasenfraeser", panel.form)
    panel.reject()
    yield 500
    FreeCAD.closeDocument(doc.Name)
    yield 300
