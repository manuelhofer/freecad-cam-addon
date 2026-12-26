# SPDX-License-Identifier: LGPL-2.1-or-later
# Beta „CAM-Begleiter“ (gui_cockpit.py; Geminis Fassung, übernommen als Beta – Manuel,
# 2026-12-11: „als Beta implementieren“). Vom Einstieg des Benutzers aus: die 3-Achs-Fräse
# gespeichert, ein Block mit zwei Planfräs-Operationen an dieser Fräse.
# Ohne den Haken „Beta-Funktionen zeigen“ gibt es die Leiste „CAM-Addon Beta“ nicht. Mit ihm
# hängt sie im CAM-Arbeitsbereich mit „CAM-Begleiter“ und „Werkstatt …“; die gewohnte Leiste und
# das Menü bleiben. Der Befehl öffnet das Seitenpanel: Es erkennt den Job, steht bei „Prüfen“
# (Bahnen da, kein Programm), zeigt je Bearbeitung Werkzeug und Zeit – die Summe ist die des
# Einrichtblatts (einrichtblatt.blatt), auf die Sekunde. Ein Klick zeigt nur diese Bahn;
# Reihenfolge ändern und Pausieren sind je EIN Schritt Rückgängig; „Durchsichtig“ stellt beim
# Schließen zurück. Dasselbe Panel auf Englisch. Mit dem Haken aus verschwinden Leiste und Panel.
import os
import tempfile

import FreeCAD
import FreeCADGui as Gui
import Part
from PySide import QtCore, QtGui

LEISTE_BETA = "CAM-Addon Beta"


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:  # Sprachwahl beim ersten Start
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 500

    import Path.Main.Job as PathJob

    from camaddon import beispielmaschine, gui_cockpit, gui_start, sprache
    from camaddon import einrichtblatt as eb
    from camaddon import gui_bearbeitung_beta as beta
    from camaddon import hoehenfeld as hf
    from camaddon import job_schnittwerte as js
    from camaddon import maschinenspeicher as msp
    from camaddon import nebenrechner as nr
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
    bibliothek.neues_magazin("3-Achs-Fräse", pfad).hinzufuegen(vhm12, 1)
    bibliothek.speichern()
    ue.uebergeben(bibliothek)

    Gui.activateWorkbench("CAMWorkbench")
    yield 800
    bereich = Gui.getWorkbench("CAMWorkbench")

    # Ohne Haken: keine Beta-Leiste, die gewohnte Leiste ohne die neuen Befehle.
    h.pruefe(not beta.beta_an(), "Beta ist ohne Zutun an")
    h.pruefe(LEISTE_BETA not in bereich.listToolbars(), "Beta-Leiste ohne den Haken")
    h.pruefe(
        not {"CamAddon_Cockpit", "CamAddon_Werkstatt"} & set(gui_start.WERKZEUGLEISTE),
        "Beta-Befehle in der gewohnten Leiste",
    )
    h.pruefe(
        not {"CamAddon_Cockpit", "CamAddon_Werkstatt"} & set(gui_start.MENUE),
        "Beta-Befehle im gewohnten Menü",
    )
    gewohnt = list(bereich.getToolbarItems()[gui_start.WERKZEUGLEISTE_NAME])

    beta.beta_setzen(True)
    gui_start.beta_umgeschaltet()
    yield 800
    h.pruefe(LEISTE_BETA in bereich.listToolbars(), "Beta-Leiste fehlt mit dem Haken")
    h.pruefe(
        bereich.getToolbarItems().get(LEISTE_BETA) == ["CamAddon_Cockpit", "CamAddon_Werkstatt"],
        f"Beta-Leiste: {bereich.getToolbarItems().get(LEISTE_BETA)}",
    )
    h.pruefe(
        list(bereich.getToolbarItems()[gui_start.WERKZEUGLEISTE_NAME]) == gewohnt,
        "die gewohnte Leiste hat sich mit der Beta geändert",
    )

    # Noch kein Dokument: Der Begleiter bietet an, ein Beispielteil zu laden.
    Gui.runCommand("CamAddon_Cockpit")
    yield 600
    dock = gui_cockpit.CockpitDock.offen
    h.pruefe(dock is not None and dock.isVisible(), "CAM-Begleiter öffnet nicht")
    if dock is None:
        return
    h.pruefe(dock.aktueller_job() is None, "Job ohne Dokument")
    h.pruefe(dock._leer_uebersicht.isVisible(), "Ablauf-Übersicht fehlt ohne Job")
    h.pruefe(not dock._sicht_bereich.isVisible(), "3D-Schalter sichtbar ohne Job")
    h.bild("1_begleiter_ohne_teil", dock)

    doc = FreeCAD.newDocument("Block")
    teil = doc.addObject("Part::Feature", "Block")
    teil.Shape = Part.makeBox(80, 50, 20)
    doc.recompute()
    yield 600
    h.bild("2_begleiter_teil_da", dock)
    # Schmal: Der Satz der Karte braucht mehr Zeilen und bekommt sie (bis 0.463.12 oben und unten
    # abgeschnitten).
    satz = dock.lbl_schritt_text
    breite = dock.width()
    dock.widget().resize(360, dock.widget().height())
    yield 300
    h.pruefe(
        satz.height() >= satz.heightForWidth(satz.width()),
        f"Satz abgeschnitten: {satz.height()} von {satz.heightForWidth(satz.width())} px",
    )
    h.bild("2b_begleiter_schmal", dock.widget())
    dock.widget().resize(breite, dock.widget().height())
    yield 300

    job = PathJob.Create("Job", [teil])
    rw.merke_maschine(job, pfad)
    planen = next(e for e in vhm12.einsaetze(wz.ALLE) if e.art == wz.PLANEN)
    tc = js.controller_ohne_transaktion(doc, job, vhm12, planen)
    doc.recompute()
    klon = job.Model.Group[0]
    oben = next(e.name for e in hf.ebenen_oben(klon.Shape) if abs(e.z - 20.0) < 1e-6)
    op1 = pf.lege_an(
        job, tc, zustellung=planen.ap, zeilenabstand=planen.ae, aufmass=0.3, flaechen=[oben]
    )
    op2 = pf.lege_an(
        job, tc, zustellung=planen.ap, zeilenabstand=planen.ae, aufmass=0.0, flaechen=[oben]
    )
    doc.recompute()
    doc.saveAs(os.path.join(ordner, "block.FCStd"))
    Gui.SendMsgToActiveView("ViewFit")
    h.pause_marke()
    yield 800
    yield from h.warte_auf(lambda: not dock._zeit_offen and not dock._zeit_ausstehend)
    yield 300
    pause = h.pause_seit_marke()
    with open(os.path.join(os.environ["CAMADDON_AUSGABE"], "pause_fenster.txt"), "w") as datei:
        datei.write(f"Begleiter füllen (2 Operationen, Zeiten): längste Pause {pause:.2f} s\n")
    h.pruefe(pause < 0.5, f"das Füllen des Begleiters hält das Fenster {pause:.2f} s an")

    h.pruefe(dock.aktueller_job() is job, "der Job wird nicht erkannt")
    h.pruefe(not dock._leer_uebersicht.isVisible(), "Ablauf-Übersicht bleibt trotz Job sichtbar")
    h.pruefe(dock._sicht_bereich.isVisible(), "3D-Schalter fehlen trotz Job")
    h.pruefe(dock._phase == "pruefen", f"empfohlener Schritt: {dock._phase}")
    h.pruefe(dock.op_tabelle.rowCount() == 2, f"Zeilen: {dock.op_tabelle.rowCount()}")
    h.pruefe(dock.lbl_ampel.text().startswith("✓"), f"Ampel: {dock.lbl_ampel.text()!r}")
    # Die Zeit ist die des Einrichtblatts – dieselbe Funktion, dieselbe Maschine.
    blatt = eb.blatt(job, "2026-12-11", "0", bibliothek)
    soll = sum(s.minuten for a in blatt.aufspannungen for s in a.schritte)
    h.pruefe(soll > 0, "das Einrichtblatt nennt keine Zeit")
    h.pruefe(
        abs(dock._gesamt_min - soll) < 1e-9,
        f"Zeit im Begleiter {dock._gesamt_min} min, im Einrichtblatt {soll} min",
    )
    h.pruefe("min" in dock.op_tabelle.item(0, 2).text(), "keine Zeit in der Zeile")
    h.pruefe(
        isinstance(dock.op_tabelle.item(0, 2).data(QtCore.Qt.UserRole), float)
        and dock.op_tabelle.item(0, 2).data(QtCore.Qt.UserRole) > 0,
        "Zeitbalken-Anteil fehlt",
    )
    h.pruefe(not dock.op_tabelle.item(0, 0).icon().isNull(), "Statussymbol fehlt")

    # Große Bahnen (ab MINUTEN_IM_NEBENRECHNER_AB Sätzen) rechnet ein Nebenrechner. Hier mit einem
    # nachgestellten Pool (kein zweites FreeCAD im Szenario): Solange er rechnet, steht „…“ in
    # der Zeile und „≥“ vor der Summe; liefert er, ist es dieselbe Zeit wie im Einrichtblatt;
    # liefert er nicht, rechnet der Begleiter selbst – keine Zeile bleibt ohne Zeit.
    class _Auftrag:
        def __init__(self, args):
            self.args = args
            self.bei_fertig = None
            self.fehler = None
            self.abgebrochen = False
            self.ergebnis = None

    class _Pool:
        def __init__(self):
            self.auftraege = []

        def verfuegbar(self):
            return True

        def auftrag(self, modul, funktion, *args):
            self.auftraege.append(_Auftrag((modul, funktion, *args)))
            return self.auftraege[-1]

    pool = _Pool()
    pool_vorher, ab_vorher = nr.pool, beta.MINUTEN_IM_NEBENRECHNER_AB
    nr.pool = lambda: pool
    beta.MINUTEN_IM_NEBENRECHNER_AB = 1
    try:
        dock._zeit_merk.clear()
        dock.aktualisieren()
        yield from h.warte_auf(lambda: len(pool.auftraege) == 2 and not dock._zeit_offen)
        yield 200
        h.pruefe(len(pool.auftraege) == 2, f"Aufträge an den Nebenrechner: {len(pool.auftraege)}")
        h.pruefe(dock.op_tabelle.item(0, 2).text() == "…", "rechnet noch, zeigt aber kein „…“")
        h.pruefe(dock._zeit_fehlt, "Zeiten stehen aus, die Summe gilt aber als vollständig")
        if len(pool.auftraege) == 2:
            erster, zweiter = pool.auftraege
            h.pruefe(erster.args[:2] == ("einrichtblatt", "minuten_gcode"), f"{erster.args[:2]}")
            erster.ergebnis = eb.minuten_gcode(*erster.args[2:])
            erster.bei_fertig(erster)
            h.pruefe(dock._zeit_fehlt, "eine Zeit steht noch aus, die Summe hat kein „≥“")
            h.pruefe(dock._zeit_summe_text().startswith("≥"), dock._zeit_summe_text())
            zweiter.fehler = "nachgestellter Fehler"
            zweiter.bei_fertig(zweiter)
            yield 200
            h.pruefe(not dock._zeit_fehlt, "alle Zeiten da, die Summe hat noch „≥“")
            # Der Nebenrechner liest die Bahn als G-Code (gerundete Zahlen): gemessen 5e-6 min
            # neben dem Einrichtblatt – gezeigt wird auf Zehntel Minuten.
            h.pruefe(
                abs(dock._gesamt_min - soll) < 1e-4,
                f"große Bahnen: Begleiter {dock._gesamt_min} min, Einrichtblatt {soll} min",
            )
            for zeile in (0, 1):
                h.pruefe(
                    "min" in dock.op_tabelle.item(zeile, 2).text(),
                    f"Zeile {zeile} ohne Zeit: {dock.op_tabelle.item(zeile, 2).text()!r}",
                )
    finally:
        nr.pool, beta.MINUTEN_IM_NEBENRECHNER_AB = pool_vorher, ab_vorher

    # Dasselbe über einen echten Nebenrechner-Prozess (nicht nachgestellt): Die Zeit kommt als
    # Antwort des Arbeiters an und stimmt mit dem Einrichtblatt.
    echter = nr.pool()
    if echter.verfuegbar():
        beta.MINUTEN_IM_NEBENRECHNER_AB = 1
        # Mitschreiben, ob ein Auftrag hinausging: Ein schneller Nebenrechner hat ihn schon
        # beantwortet, bevor das Szenario das nächste Mal nachsieht.
        gesendet, senden = [], dock._zeit_im_nebenrechner

        def mitschreiben(*auftrag):
            gesendet.append(senden(*auftrag))
            return gesendet[-1]

        dock._zeit_im_nebenrechner = mitschreiben
        try:
            dock._zeit_merk.clear()
            dock.aktualisieren()
            yield from h.warte_auf(lambda: not dock._zeit_offen)
            h.pruefe(gesendet and all(gesendet), "kein Auftrag an den echten Nebenrechner")
            yield from h.warte_auf(lambda: not dock._zeit_ausstehend, 60000)
            yield 200
            h.pruefe(not dock._zeit_fehlt, "echter Nebenrechner: Zeiten fehlen")
            h.pruefe(
                abs(dock._gesamt_min - soll) < 1e-4,
                f"echter Nebenrechner: Begleiter {dock._gesamt_min} min, Einrichtblatt {soll} min",
            )
            print("NEBENRECHNER_ZEIT echt", dock._gesamt_min, soll, flush=True)
        finally:
            del dock._zeit_im_nebenrechner
            beta.MINUTEN_IM_NEBENRECHNER_AB = ab_vorher
    else:
        print("NEBENRECHNER_ZEIT kein Pool verfügbar – nicht geprüft", flush=True)

    # Lässt sich eine Zeit nicht rechnen, steht „?“ in der Zeile und „≥“ vor der Summe.
    dock._zeit_merken(dock._zeilen[1][3], 0.0)
    dock._zeiten_zeigen()
    h.pruefe(dock.op_tabelle.item(1, 2).text() == "?", dock.op_tabelle.item(1, 2).text())
    h.pruefe(bool(dock.op_tabelle.item(1, 2).toolTip()), "„?“ ohne Erklärung")
    h.pruefe(dock._zeit_summe_text().startswith("≥"), f"Summe: {dock._zeit_summe_text()}")
    h.bild("4b_begleiter_zeit_unbekannt", dock)
    dock._zeit_merk.clear()
    dock.aktualisieren()
    yield from h.warte_auf(lambda: not dock._zeit_offen and not dock._zeit_ausstehend)
    yield 200
    h.pruefe(abs(dock._gesamt_min - soll) < 1e-9, "nach dem Neurechnen stimmt die Summe nicht")

    for nummer, (phase, _text) in enumerate(gui_cockpit.PHASEN, 3):
        dock.phase_waehlen(phase, manuell=True)
        yield 250
        h.bild(f"{nummer}_begleiter_{phase}", dock)
    dock.phase_waehlen("pruefen", manuell=True)

    # Ein Klick: nur diese Bahn, ihre Flächen gewählt; „Nächste ▶“ geht weiter.
    dock.op_tabelle.selectRow(0)
    dock._op_auswaehlen(0)
    yield 300
    h.pruefe(
        op1.ViewObject.Visibility and not op2.ViewObject.Visibility, "Fokus zeigt nicht nur op1"
    )
    dock.schritt_durchgehen(1)
    yield 300
    h.pruefe(dock.op_tabelle.currentRow() == 1, "„Nächste“ wechselt nicht zur zweiten Zeile")
    h.pruefe(op2.ViewObject.Visibility and not op1.ViewObject.Visibility, "Fokus folgt nicht")
    h.bild("7_begleiter_im_fenster")
    dock.alle_bahnen_zeigen()
    yield 200
    h.pruefe(
        op1.ViewObject.Visibility and op2.ViewObject.Visibility, "„Alle Bahnen“ zeigt nicht alle"
    )

    # Reihenfolge und Pausieren: je ein Schritt Rückgängig.
    dock.op_tabelle.selectRow(1)
    dock.operation_verschieben(-1)
    yield 400
    h.pruefe(job.Operations.Group[0] is op2, "Reihenfolge nicht getauscht")
    doc.undo()
    doc.recompute()
    yield 400
    h.pruefe(job.Operations.Group[0] is op1, "Strg+Z stellt die Reihenfolge nicht wieder her")
    dock.operation_aktiv_umschalten(1)
    yield 400
    h.pruefe(not op2.Active, "Pausieren wirkt nicht")
    h.pruefe(
        dock.op_tabelle.item(1, 0).font().italic()
        and not dock.op_tabelle.item(1, 0).icon().isNull(),
        "pausierte Zeile ohne Kursivschrift oder Statussymbol",
    )
    dock.op_tabelle.selectRow(1)
    yield 150
    h.pruefe(
        dock.knopf_op_aktiv.text() == "▶", f"Aktiv-Knopf pausiert: {dock.knopf_op_aktiv.text()!r}"
    )
    h.pruefe(
        dock.knopf_op_hoch.isEnabled() and not dock.knopf_op_runter.isEnabled(),
        "Hoch/Runter-Knöpfe",
    )
    doc.undo()
    doc.recompute()
    yield 400
    h.pruefe(op2.Active, "Strg+Z nimmt das Pausieren nicht zurück")

    # „Durchsichtig“ – und beim Schließen wieder wie vorher.
    vorher = int(klon.ViewObject.Transparency)
    dock.knopf_durchsichtig.click()
    yield 200
    h.pruefe(int(klon.ViewObject.Transparency) == 65, "„Durchsichtig“ wirkt nicht")
    dock.hide()
    yield 200
    h.pruefe(dock._beobachter is None, "der Beobachter bleibt nach dem Schließen angemeldet")
    h.pruefe(int(klon.ViewObject.Transparency) == vorher, "Transparenz nicht zurückgestellt")

    # Auf Englisch: kein deutsches Wort im Panel.
    sprache.setze_sprache("en")
    gui_cockpit.schliessen()
    yield 300
    dock = gui_cockpit.oeffnen()
    yield 600
    yield from h.warte_auf(lambda: not dock._zeit_offen and not dock._zeit_ausstehend)
    dock.op_tabelle.selectRow(0)
    dock._op_auswaehlen(0)
    yield 300
    h.pruefe(dock.windowTitle() == "CAM Guide", f"Titel englisch: {dock.windowTitle()!r}")
    h.bild("8_guide_english", dock)
    dock.phase_waehlen("programm", manuell=True)
    yield 250
    h.bild("9_guide_english_nc", dock)
    texte = " ".join(e.text() for e in dock.findChildren(QtGui.QLabel) if e.isVisible())
    texte += " ".join(e.text() for e in dock.findChildren(QtGui.QAbstractButton) if e.isVisible())
    for wort in ("Bearbeitung", "Prüfen", "Werkstatt", "Rohteil", "Schritt", "Fräsen", "Dauer"):
        h.pruefe(wort not in texte, f"deutsches Wort im englischen Panel: {wort}")
    sprache.setze_sprache("de")

    # Haken aus: Leiste und Panel sind weg, die gewohnte Leiste wie am Anfang.
    beta.beta_setzen(False)
    gui_start.beta_umgeschaltet()
    yield 800
    h.pruefe(LEISTE_BETA not in bereich.listToolbars(), "Beta-Leiste bleibt ohne den Haken")
    h.pruefe(gui_cockpit.CockpitDock.offen is None, "der Begleiter bleibt ohne die Beta offen")
    h.pruefe(
        list(bereich.getToolbarItems()[gui_start.WERKZEUGLEISTE_NAME]) == gewohnt,
        "die gewohnte Leiste hat sich geändert",
    )
    FreeCAD.closeDocument(doc.Name)
    yield 300
