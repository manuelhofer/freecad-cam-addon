# SPDX-License-Identifier: LGPL-2.1-or-later
# Beta: das kompakte Fenster beim Doppelklick auf eine Bearbeitung (gui_operation_panel.py;
# Geminis Fassung, übernommen als Beta – Manuel, 2026-12-11). Ein Block mit „Planfräsen“.
# Ohne den Haken „Beta-Funktionen zeigen“ öffnet der Doppelklick (gui_vierachs_operation.
# bearbeiten) den Assistenten wie immer. Mit ihm das kompakte Fenster: Zustellung, Zeilenabstand,
# Aufmaß … mit Beschriftungen aus den Sprachdateien („Aufmaß“, nicht „Aufmass“), keine Zeile für
# Ergebnisse (Lagen) und für Werte, die einer Formel folgen. Ein geändertes Aufmaß kommt mit OK in
# EINER Transaktion in die Operation, die Bahn ist neu gerechnet; Strg+Z nimmt es zurück; was
# nicht angefasst wurde, bleibt Bit für Bit. Auf Englisch heißen die Felder „Allowance“ … –
# kein deutsches Wort. „Im Assistenten bearbeiten …“ schließt das Fenster und öffnet den Assistenten.
import os
import tempfile

import FreeCAD
import FreeCADGui as Gui
import Part
from PySide import QtGui

NEUES_FENSTER = True  # der Assistent, wie er heute öffnet (die Schritte)


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:  # Sprachwahl beim ersten Start
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 500

    import Path.Main.Job as PathJob

    from camaddon import gui_bearbeitung, gui_start, sprache
    from camaddon import gui_bearbeitung_beta as beta
    from camaddon import gui_operation_panel as gop
    from camaddon import gui_vierachs_operation as gvo
    from camaddon import hoehenfeld as hf
    from camaddon import job_schnittwerte as js
    from camaddon import kuehlung as kl
    from camaddon import planfraesen as pf
    from camaddon import uebergabe_werkzeuge as ue
    from camaddon import werkzeuge as wz

    vhm12 = wz.standardwerkzeug(1)
    bibliothek = wz.Bibliothek([vhm12])
    bibliothek.speichern()
    ue.uebergeben(bibliothek)
    doc = FreeCAD.newDocument("Block")
    teil = doc.addObject("Part::Feature", "Block")
    teil.Shape = Part.makeBox(60, 40, 20)
    doc.recompute()
    job = PathJob.Create("Job", [teil])
    planen = next(e for e in vhm12.einsaetze(wz.ALLE) if e.art == wz.PLANEN)
    tc = js.controller_ohne_transaktion(doc, job, vhm12, planen)
    doc.recompute()
    klon = job.Model.Group[0]
    oben = next(e.name for e in hf.ebenen_oben(klon.Shape) if abs(e.z - 20.0) < 1e-6)
    op = pf.lege_an(
        job, tc, zustellung=planen.ap, zeilenabstand=planen.ae, aufmass=0.5, flaechen=[oben]
    )
    doc.recompute()
    doc.saveAs(os.path.join(tempfile.mkdtemp(), "block.FCStd"))
    Gui.activateWorkbench("CAMWorkbench")
    yield 800

    # Ohne Haken: der Assistent, wie immer.
    h.pruefe(not beta.beta_an(), "Beta ist ohne Zutun an")
    gvo.bearbeiten(op)
    yield from h.warte_auf(lambda: gui_bearbeitung.BearbeitungPanel.offen is not None, 60000)
    yield 1000
    assistent = gui_bearbeitung.BearbeitungPanel.offen
    h.pruefe(assistent is not None, "ohne Beta öffnet der Doppelklick den Assistenten nicht")
    h.pruefe(gop.OperationPanel.offen is None, "ohne Beta öffnet das kompakte Fenster")
    if assistent is not None:
        h.bild("1_ohne_beta_assistent", assistent.form)
        assistent.reject()
        yield from h.warte_auf(lambda: gui_bearbeitung.BearbeitungPanel.offen is None, 30000)
        yield 800

    # Mit Haken: das kompakte Fenster.
    beta.beta_setzen(True)
    gui_start.beta_umgeschaltet()
    yield 500
    h.pause_marke()
    gvo.bearbeiten(op)
    yield 600
    pause = h.pause_seit_marke()
    with open(os.path.join(os.environ["CAMADDON_AUSGABE"], "pause_fenster.txt"), "w") as datei:
        datei.write(f"kompaktes Fenster öffnen: längste Pause {pause:.2f} s\n")
    panel = gop.OperationPanel.offen
    h.pruefe(panel is not None, "mit Beta öffnet das kompakte Fenster nicht")
    if panel is None:
        return
    h.pruefe(gui_bearbeitung.BearbeitungPanel.offen is None, "der Assistent öffnet zusätzlich")
    # „OK“ und „Abbrechen“ in der Sprache des Addons; das Bild zeigt das ganze Aufgabenfenster.
    leisten = [
        b
        for b in Gui.getMainWindow().findChildren(QtGui.QDialogButtonBox)
        if b.isVisible() and b.button(QtGui.QDialogButtonBox.Cancel) is not None
    ]
    h.pruefe(len(leisten) == 1, f"Knopfleisten des Aufgabenfensters: {len(leisten)}")
    if leisten:
        h.pruefe(
            leisten[0].button(QtGui.QDialogButtonBox.Cancel).text() == "Abbrechen",
            f"Knopf: {leisten[0].button(QtGui.QDialogButtonBox.Cancel).text()!r}",
        )
        h.bild("2b_kompakt_mit_knoepfen", leisten[0].parentWidget())
    h.bild("2_kompakt_deutsch", panel.form)
    h.bild("2c_kompakt_im_fenster")
    # Kein doppeltes „Job Job“, kompakter „…“-Knopf, „automatisch“-Platzhalter bei Überlauf.
    h.pruefe(
        not any("Job Job" in e.text() for e in panel.form.findChildren(QtGui.QLabel)),
        "doppeltes „Job Job“ im Kopf",
    )
    h.pruefe(
        panel.knopf_tc_werkstatt.width() <= 34,
        f"„…“-Knopf zu breit: {panel.knopf_tc_werkstatt.width()} px",
    )
    h.pruefe(
        panel.felder["Ueberlauf"][1].placeholderText() == "automatisch",
        f"Platzhalter Überlauf: {panel.felder['Ueberlauf'][1].placeholderText()!r}",
    )
    h.pruefe(not panel.lbl_aenderungen.isVisible(), "Änderungshinweis sichtbar ohne Änderung")
    # Die Auswahl „Kühlung“ wie im Assistenten: zuerst die Vorgabe.
    h.pruefe(
        panel.wahl_kuehlung is not None
        and panel.wahl_kuehlung.itemText(0).startswith("Vorgabe")
        and panel.wahl_kuehlung.currentIndex() == 0,
        "die Auswahl „Kühlung“ fehlt oder steht nicht auf der Vorgabe",
    )
    for name in ("Zustellung", "Zeilenabstand", "Aufmass", "NurGleichlauf"):
        h.pruefe(name in panel.felder, f"{name} fehlt im kompakten Fenster")
    for name in (
        "Lagen",
        "Zeilen",
        "Ebenen",
        "OpStartDepth",
        "DoNotSetDefaultValues",
        "FinalDepth",
    ):
        h.pruefe(name not in panel.felder, f"{name} gehört nicht ins kompakte Fenster")
    mit_formel = {pfad for pfad, _f in op.ExpressionEngine}
    h.pruefe(
        not mit_formel & set(panel.felder), f"Zeile trotz Formel: {mit_formel & set(panel.felder)}"
    )
    texte = [e.text() for e in panel.form.findChildren(QtGui.QLabel)]
    h.pruefe("Aufmaß" in texte and "Aufmass" not in texte, f"Beschriftung Aufmaß: {texte}")
    h.pruefe(
        panel.wahl_tc is not None and panel.wahl_tc.currentData() is tc, "Werkzeug nicht gewählt"
    )
    h.pruefe("U/min" in panel.lbl_tc_werte.text(), f"Schnittwerte: {panel.lbl_tc_werte.text()!r}")

    # Aufmaß 0,5 → 0,2: eine Transaktion, die Bahn neu, der Rest unberührt.
    zeilenabstand = float(op.Zeilenabstand)

    def tiefste():
        return min(c.Parameters["Z"] for c in op.Path.Commands if "Z" in c.Parameters)

    tiefe = tiefste()
    h.pruefe(abs(tiefe - 20.5) < 1e-6, f"Bahn vor der Änderung auf Z {tiefe}")
    panel.felder["Aufmass"][1].setText("0,2")
    h.pruefe(
        panel.lbl_aenderungen.isVisible() and "1 Änderung" in panel.lbl_aenderungen.text(),
        f"Änderungshinweis nach Eingabe: {panel.lbl_aenderungen.text()!r}",
    )
    panel.accept()
    yield 800
    h.pruefe(gop.OperationPanel.offen is None, "das Fenster bleibt nach OK offen")
    h.pruefe(abs(float(op.Aufmass) - 0.2) < 1e-9, f"Aufmaß nicht übernommen: {op.Aufmass}")
    h.pruefe(float(op.Zeilenabstand) == zeilenabstand, "ein unberührtes Feld wurde geschrieben")
    h.pruefe(abs(tiefste() - 20.2) < 1e-6, f"Bahn nicht neu gerechnet: tiefstes Z {tiefste()}")
    doc.undo()
    doc.recompute()
    yield 500
    h.pruefe(abs(float(op.Aufmass) - 0.5) < 1e-9, f"Strg+Z: Aufmaß {op.Aufmass}")
    h.pruefe(abs(tiefste() - 20.5) < 1e-6, f"Strg+Z: tiefstes Z {tiefste()}")

    # Ohne Änderung: OK schreibt nichts (kein Schritt Rückgängig dazu).
    schritte_vorher = doc.UndoCount
    gvo.bearbeiten(op)
    yield 500
    gop.OperationPanel.offen.accept()
    yield 300
    h.pruefe(doc.UndoCount == schritte_vorher, "OK ohne Änderung legt einen Schritt Rückgängig an")

    # Kühlung „Luft“ wählen: mit OK am Werkzeug im Job, ein Schritt Rückgängig.
    gvo.bearbeiten(op)
    yield 500
    panel = gop.OperationPanel.offen
    panel.wahl_kuehlung.setCurrentIndex(panel.wahl_kuehlung.findData("luft"))
    panel.accept()
    yield 500
    h.pruefe(kl.gewaehlt(tc) == "luft", f"Kühlung nicht übernommen: {kl.gewaehlt(tc)!r}")
    h.pruefe(kl.kuehlart(op) == "luft", f"Kühlart der Bearbeitung: {kl.kuehlart(op)!r}")
    h.pruefe(doc.UndoCount == schritte_vorher + 1, "Kühlung: nicht genau ein Schritt Rückgängig")
    gvo.bearbeiten(op)
    yield 500
    panel = gop.OperationPanel.offen
    h.pruefe(panel.wahl_kuehlung.currentData() == "luft", "die gewählte Kühlung wird nicht gezeigt")
    panel.reject()
    yield 300
    doc.undo()
    doc.recompute()
    yield 300
    h.pruefe(not kl.gewaehlt(tc), f"Strg+Z: Kühlung {kl.gewaehlt(tc)!r}")

    # Auf Englisch.
    sprache.setze_sprache("en")
    gvo.bearbeiten(op)
    yield 600
    panel = gop.OperationPanel.offen
    h.pruefe(panel is not None, "englisch: das Fenster öffnet nicht")
    if panel is None:
        return
    h.bild("3_kompakt_english", panel.form)
    texte = [e.text() for e in panel.form.findChildren(QtGui.QLabel)]
    h.pruefe(
        "Allowance" in texte and "Depth of cut" in texte and "Grid spacing" in texte,
        f"englische Beschriftungen: {texte}",
    )
    alle = " ".join(texte) + " ".join(
        e.text() for e in panel.form.findChildren(QtGui.QAbstractButton)
    )
    for wort in (
        "Kühl",
        "Vorgabe",
        "Aufma",
        "Zustellung",
        "Zeilenabstand",
        "Gleichlauf",
        "U/min",
        "Bearbeit",
        "Sätze",
        "Raster",
    ):
        h.pruefe(wort not in alle, f"deutsches Wort im englischen Fenster: {wort}")
    sprache.setze_sprache("de")

    # „Im Assistenten bearbeiten …“: dieses Fenster zu, der Assistent auf.
    panel.im_assistenten_oeffnen()
    yield from h.warte_auf(lambda: gui_bearbeitung.BearbeitungPanel.offen is not None, 60000)
    yield 800
    h.pruefe(gop.OperationPanel.offen is None, "das kompakte Fenster bleibt offen")
    assistent = gui_bearbeitung.BearbeitungPanel.offen
    h.pruefe(assistent is not None, "„Im Assistenten bearbeiten“ öffnet ihn nicht")
    if assistent is not None:
        assistent.reject()
        yield from h.warte_auf(lambda: gui_bearbeitung.BearbeitungPanel.offen is None, 30000)
    beta.beta_setzen(False)
    gui_start.beta_umgeschaltet()
    yield 500
    FreeCAD.closeDocument(doc.Name)
    yield 300
