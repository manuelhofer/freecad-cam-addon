# SPDX-License-Identifier: LGPL-2.1-or-later
# Kühlart beim Beladen (Spezifikation Werkzeugverwaltung H5, Steuerung 35; GitHub-Issue 12;
# Manuel, 2026-12-09: „Wenn ich das Werkzeug belade auf der Maschine, muss ich ja entscheiden, ob
# ich Innenkühlung, Außenkühlung, Luftkühlung usw. habe … im Postprozessor … für die jeweilige
# Kühlart ein M-Befehl einstellbar … und die Standard-M-Befehle vorbelegt“).
# Vom Einstieg des Benutzers aus: die 3-Achs-Fräse gespeichert, im Magazin der VHM 12 als T1 auf
# P1 mit „innen“; ein Block mit Planfräsen an dieser Fräse. „Magazine …“ zeigt in der Spalte
# „Kühlung“ „innen“. „Programm schreiben“ mit Haas: nach „M3 S…“ steht „M88“, am Ende der
# Bearbeitung „M89“, das Feld „Kühlung innen“ zeigt M88. Mit Fanuc kein Kühlbefehl, oben der Satz,
# unter welchem Feld er einzutragen ist. Dann „Bestückung“ (P-2026-12-09-08; Manuel: „ein Magazin …
# irgendein Werkzeug ist doch so oder so vorhanden“): Der VHM 12 steht unter „Kühlung je
# Werkzeug“ mit „Vorgabe: innen …“ (aus dem Magazin); „Luft“ gewählt gilt im Job gegen das Magazin
# – an der Haas „M83“ statt „M88“.
import os
import tempfile

import FreeCAD
import FreeCADGui as Gui
import Part


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:  # Sprachwahl beim ersten Start
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 500

    import Path.Main.Job as PathJob

    from camaddon import (
        beispielmaschine,
        gui_bestueckung,
        gui_magazine,
        gui_programm,
        gui_werkzeuge,
    )
    from camaddon import hoehenfeld as hf
    from camaddon import job_schnittwerte as js
    from camaddon import kuehlung as kl
    from camaddon import maschinenspeicher as msp
    from camaddon import planfraesen as pf
    from camaddon import reichweite as rw
    from camaddon import uebergabe_werkzeuge as ue
    from camaddon import werkzeuge as wz

    msp.speichern([])
    ordner = tempfile.mkdtemp()
    asm, _maschine = beispielmaschine.lade(beispielmaschine.FRAESE_3)
    yield from h.warte_auf(lambda: FreeCAD.ActiveDocument is asm.Document)
    pfad = os.path.join(ordner, "Fraese.FCStd")
    asm.Document.saveAs(pfad)
    msp.merken_datei(pfad)
    yield 300
    FreeCAD.closeDocument(asm.Document.Name)
    yield 300
    vhm12 = wz.standardwerkzeug(1)
    bibliothek = wz.Bibliothek([vhm12])
    magazin = bibliothek.neues_magazin("3-Achs-Fräse", pfad)
    eintrag = magazin.hinzufuegen(vhm12, 1)
    eintrag.platz = 1
    eintrag.kuehlung = "innen"
    bibliothek.speichern()
    ue.uebergeben(bibliothek)

    doc = FreeCAD.newDocument("Block")
    teil = doc.addObject("Part::Feature", "Block")
    teil.Shape = Part.makeBox(60, 40, 20)
    doc.recompute()
    job = PathJob.Create("Job", [teil])
    rw.merke_maschine(job, pfad)
    planen = next(e for e in vhm12.einsaetze(wz.ALLE) if e.art == wz.PLANEN)
    tc = js.controller_ohne_transaktion(doc, job, vhm12, planen)
    doc.recompute()
    klon = job.Model.Group[0]
    oben = next(e.name for e in hf.ebenen_oben(klon.Shape) if abs(e.z - 20.0) < 1e-6)
    pf.lege_an(job, tc, zustellung=planen.ap, zeilenabstand=planen.ae, flaechen=[oben])
    doc.recompute()
    doc.saveAs(os.path.join(ordner, "block.FCStd"))
    h.pruefe(int(tc.ToolNumber) == 1, f"Nummer aus dem Magazin: T{tc.ToolNumber}")
    Gui.activateWorkbench("CAMWorkbench")
    yield 500

    # Die Kühlart steht am Magazinplatz.
    Gui.runCommand("CamAddon_Werkzeugverwaltung")
    yield 1000
    d = gui_werkzeuge.WerkzeugDialog.offen
    h.pruefe(d is not None, "Werkzeugverwaltung öffnet nicht")
    if d is None:
        return
    m = d.magazine_zeigen()
    yield 800
    h.pruefe(m is not None and m.magazin is not None, "„Magazine …“ ohne Magazin")
    if m is None or m.magazin is None:
        return
    kuehlung = m.tabelle.cellWidget(0, gui_magazine.SPALTE_KUEHLUNG)
    h.pruefe(
        kuehlung is not None and kuehlung.currentData() == "innen",
        f"Spalte Kühlung: {kuehlung.currentText() if kuehlung else None!r}",
    )
    h.bild("1_magazin_kuehlung", m)
    m.close()
    d.reject()
    yield 500

    # Das Programm schaltet die Kühlart des Werkzeugs: Haas innen M88, am Ende M89.
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, job.Name)
    Gui.runCommand("CamAddon_ProgrammSchreiben")
    yield 1500
    p = gui_programm.ProgrammDialog.offen
    h.pruefe(p is not None, "„Programm schreiben“ öffnet kein Fenster")
    if p is None:
        return
    p.wahl_steuerung.setCurrentIndex(p.wahl_steuerung.findData("haas"))
    yield 1000
    zeilen = p.vorschau.toPlainText().splitlines()
    m3 = next((i for i, z in enumerate(zeilen) if z.startswith("M3 S")), -1)
    h.pruefe(m3 >= 0 and zeilen[m3 + 1 : m3 + 2] == ["M88"], f"Haas nach M3: {zeilen[m3:m3 + 3]}")
    h.pruefe("M8" not in zeilen, "Haas: M8 statt M88")
    feld = p.felder["kuehlung_innen"][1]
    h.pruefe(feld.text() == "M88", f"Feld Kühlung innen: {feld.text()!r}")
    eltern = feld.parent()
    while eltern is not None and not hasattr(eltern, "ensureWidgetVisible"):
        eltern = eltern.parent()
    if eltern is not None:
        eltern.ensureWidgetVisible(feld)
    yield 300
    h.bild("2_haas_innen_M88", p)

    # Fanuc kennt dafür keinen allgemeinen Befehl: keiner im Programm, oben der Satz.
    p.wahl_steuerung.setCurrentIndex(p.wahl_steuerung.findData("fanuc"))
    yield 1000
    zeilen = p.vorschau.toPlainText().splitlines()
    h.pruefe(not any(z in ("M8", "M88") for z in zeilen), "Fanuc: Kühlbefehl ohne Eintrag")
    h.pruefe(
        "Kühlung innen" in p.hinweise.text() and "Befehle" in p.hinweise.text(),
        f"Fanuc-Hinweis: {p.hinweise.text()!r}",
    )
    h.bild("3_fanuc_ohne_befehl", p)
    p.reject()
    yield 300

    # Die Kühlart am Werkzeug im Job, im Fenster „Bestückung“ – auch ohne Revolver.
    FreeCAD.setActiveDocument(doc.Name)
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, job.Name)
    Gui.runCommand("CamAddon_Bestueckung")
    yield 1500
    b = gui_bestueckung.BestueckungsPanel.offen
    h.pruefe(b is not None and len(b.kuehlwahlen) == 1, "„Bestückung“ ohne Kühlung je Werkzeug")
    if b is None or not b.kuehlwahlen:
        return
    wahl = b.kuehlwahlen[0]
    h.pruefe(
        wahl.currentText().startswith("Vorgabe: innen"),
        f"Vorgabe aus dem Magazin: {wahl.currentText()!r}",
    )
    luft = wahl.findData("luft")
    wahl.setCurrentIndex(luft)
    wahl.activated.emit(luft)
    yield 500
    h.pruefe(kl.gewaehlt(tc) == "luft", f"am Werkzeug im Job: {kl.gewaehlt(tc)!r}")
    h.bild("4_bestueckung_kuehlung", b.form)
    Gui.Control.closeDialog()
    yield 800
    FreeCAD.setActiveDocument(doc.Name)
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, job.Name)
    Gui.runCommand("CamAddon_ProgrammSchreiben")
    yield 1500
    p = gui_programm.ProgrammDialog.offen
    if p is None:
        h.pruefe(False, "„Programm schreiben“ öffnet kein zweites Mal")
        return
    p.wahl_steuerung.setCurrentIndex(p.wahl_steuerung.findData("haas"))
    yield 1000
    zeilen = p.vorschau.toPlainText().splitlines()
    m3 = next((i for i, z in enumerate(zeilen) if z.startswith("M3 S")), -1)
    h.pruefe(m3 >= 0 and zeilen[m3 + 1 : m3 + 2] == ["M83"], f"Haas Luft: {zeilen[m3:m3 + 3]}")
    p.reject()
    yield 300
