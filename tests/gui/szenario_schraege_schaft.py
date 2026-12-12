# Manuels „testteil schräge“ ohne rundes Werkzeug im Magazin: nur die Testkiste, kein Kugel- und kein
# Torusfräser (so stand Manuel am 2026-12-12 im Assistenten: „so wird das aber nichts mit dem abzeilen“).
# Der Schaftfräser Ø 12 muss erst in Höhenlagen schruppen und dann die Schrägen wirklich abzeilen
# (Manuel: „einfach ein Schruppen und ein schlichten wäre am einfachsten“) – vorher plante das
# 3D-Schlichten 2 Zeilen im Abstand 10,8 mm. Mit Torus: szenario_testteil_schraege.
# Bilder: 1_uebersicht, 2_top/front/right, 2_vorschau, 3_angelegt.
# ZEITLIMIT: 900
import os

import FreeCAD
import FreeCADGui as Gui

NEUES_FENSTER = True


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 500

    import camaddon
    from camaddon import gui_bearbeitung
    from camaddon import gui_bearbeitung_beta as beta
    from camaddon import werkzeuge as wz

    wz.Bibliothek(wz.testkiste()).speichern()
    datei = os.path.join(camaddon.ADDON_ORDNER, "beispiele", "testteil schräge.FCStd")
    doc = FreeCAD.openDocument(datei)
    doc.UndoMode = 1
    yield 1500
    teil = doc.getObject("Body")
    Gui.activateWorkbench("CAMWorkbench")
    Gui.ActiveDocument.ActiveView.viewIsometric()
    Gui.SendMsgToActiveView("ViewFit")
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, teil.Name)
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
    # Rohteil 100 × 15 × 40 – genau der Flachstahl.
    panel.knopf_rohteil_masse.setChecked(True)
    yield 300
    for feld, wert in (("x", "100"), ("y", "15"), ("z", "40"), ("aufmass", "0")):
        if feld in panel.felder_masse:
            panel.felder_masse[feld].setText(wert)
            panel.felder_masse[feld].editingFinished.emit()
    yield 1500
    kasten = job.Stock.Shape.BoundBox
    print("TS rohteil", round(kasten.XLength, 2), round(kasten.YLength, 2), round(kasten.ZLength, 2),
          "z", round(kasten.ZMin, 2), round(kasten.ZMax, 2), flush=True)  # fmt: skip
    panel.knopf_alles.click()
    yield 1500

    def gerechnet():
        return not panel.vorschau_laeuft() and all(
            b.vorschau is not None or not b.aktiv() or b.gerechnet for b in panel.bloecke
        )

    yield from h.warte_auf(gerechnet, 400000)
    yield 2000
    for b in panel.bloecke:
        if b.aktiv():
            f = b.fraeser()
            print("TS block", b.s.kennung, f and wz.zeile(f), repr(b.ergebnis.text()[:200]),
                  repr(b.hinweis.text()[:200]), b.zeit, flush=True)  # fmt: skip
    aktiv = {b.s.kennung: b for b in panel.bloecke if b.aktiv()}
    h.pruefe("schruppen3d" in aktiv, f"kein 3D-Schruppen vor dem Abzeilen: {sorted(aktiv)}")
    h.pruefe("schlichten3d" in aktiv, f"kein 3D-Schlichten: {sorted(aktiv)}")
    kasten = panel.schlichten3d.haken_felder.get("entlang")
    h.pruefe(
        kasten is not None and not kasten.isHidden() and not kasten.isChecked(),
        "„Entlang fahren“ ist beim Schaftfräser nicht als Wahl zu sehen oder angehakt",
    )
    zeilen = getattr(getattr(panel.schlichten3d, "vorschau", None), "zeilen", 0) or 0
    text = panel.schlichten3d.ergebnis.text()
    h.pruefe(
        "269" in text or zeilen > 100, f"der Schaftfräser zeilt die Schrägen nicht ab: {text!r}"
    )
    print("TS nicht fertig", repr(panel.unfertig_satz.text()), repr(panel.unfertig_knopf.text()),
          "verborgen", panel.unfertig.isHidden(), flush=True)  # fmt: skip
    print("TS uebersicht", repr(panel.uebersicht_text.text()[:1500]), flush=True)
    h.bild("1_uebersicht", panel.form)

    for b in panel.bloecke:
        if b.aktiv() and b.vorschau is not None:
            try:
                pk = (
                    [(c.Name, c.Parameters) for c in b.vorschau.Commands]
                    if hasattr(b.vorschau, "Commands")
                    else None
                )
            except Exception:
                pk = None
            print(
                "TS vorschau",
                b.s.kennung,
                type(b.vorschau).__name__,
                len(pk) if pk else None,
                flush=True,
            )
    print(
        "TS weg",
        panel._weg,
        "frage sichtbar",
        not panel.frage_schraege.widget.isHidden(),
        repr(panel.schraege_hinweis.text()),
        flush=True,
    )
    for name in ("Top", "Front", "Right"):
        getattr(Gui.activeDocument().activeView(), "view" + name)()
        Gui.SendMsgToActiveView("ViewFit")
        yield 600
        h.bild("2_" + name.lower())
    Gui.activeDocument().activeView().viewIsometric()
    Gui.SendMsgToActiveView("ViewFit")
    yield 800
    h.bild("2_vorschau")
    ok = panel.accept()
    print("TS anlegen", ok, flush=True)
    yield 3000
    yield from h.warte_auf(lambda: not doc.isTouched(), 300000)
    print("TS ops", [(o.Label, len(o.Path.Commands)) for o in job.Operations.Group], flush=True)
    import json

    ziel = os.environ.get("TS_BAHNEN")
    if ziel:
        daten = {
            o.Label: [(b.Name, {k: round(float(v), 4) for k, v in b.Parameters.items()})
                      for b in o.Path.Commands]
            for o in job.Operations.Group
        }  # fmt: skip
        with open(ziel, "w") as f:
            json.dump(daten, f)
    fenster = beta.FertigFenster.offen
    if fenster is not None:
        yield from h.warte_auf(lambda: fenster.fertig, 120000)
        h.bild("3_fertig_fenster", fenster.form if hasattr(fenster, "form") else None)
        fenster.close()
    Gui.Selection.clearSelection()
    Gui.activeDocument().activeView().viewIsometric()
    Gui.SendMsgToActiveView("ViewFit")
    yield 800
    h.bild("3_angelegt")
