# „Programm schreiben“ (W-005, P-2026-10-03-10): eine Welle Ø 60 mit „Rundum schruppen T1“ auf
# der Beispiel-Drehmaschine (gespeichert, der Job merkt sie sich). Das Fenster nennt die
# Maschine – Drehmaschine, X im Durchmesser, „Hauptspindel S1, C-Achse C1“, „T1…T12 → S3 (C3)“.
# Siemens 840D: in der Vorschau „T1 D1“, „SPOS[1]=0“, „M3=3 S3=…“, die Rundachse „C1=…“. Fanuc:
# gelb der Hinweis, dass der Maschinenhersteller das angetriebene Werkzeug festlegt. Links die
# Einstellungen in Gruppen (P-2026-10-03-27): Haken mit Erklärung, bei Fanuc die Befehle zum
# Glätten aus (Optionen); „C-Achse ein“ geändert steht in der Vorschau, „Zurücksetzen“ holt die
# Vorbelegung. Siemens: G64, G642, CTOL, SOFT an, COMPCAD aus; „Satznummern“ angehakt → N10 …;
# COMPCAD angehakt → gelb, dass es eine Option sein kann. „Speichern“ schreibt die Datei, der Job merkt sich die Steuerung. Dann wie
# Manuels Drehmaschine (P-2026-10-03-25): eine zweite, nicht gespeichert, Hauptspindel S4/C4,
# angetriebene Werkzeuge S1/C1 – in der Liste „… – nicht gespeichert“; gewählt: „SPOS[4]=0“,
# „M1=3 S1=…“, „C4=…“, unter der Maschine der Satz, dass der Job sie sich erst merkt, wenn sie
# gespeichert ist. Zuletzt T1 ohne Werkzeugantrieb (Spindel an Platz 1 weggenommen): Das Programm lässt
# die Bearbeitung aus, gelb steht warum, darunter der Knopf „Platz 1 an der Maschine öffnen …“ – er
# öffnet „Maschine bearbeiten“ mit gewähltem Platz; die Spindel wieder eingetragen und OK: Die Bahn
# steht wieder da. Dasselbe mit einer Spindel ohne Nummer im NC-Namen: Der Knopf wählt die Spindel.
# Dabei heißen beide Maschinen gleich – nach OK ist trotzdem die bearbeitete gewählt, nicht die erste.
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

    from camaddon import beispielmaschine, gui_maschine, gui_programm
    from camaddon import job_schnittwerte as js
    from camaddon import maschine as mm
    from camaddon import reichweite as rw
    from camaddon import uebergabe_werkzeuge as ue
    from camaddon import vierachs_achsen as va
    from camaddon import vierachs_operation as vo
    from camaddon import vierachs_rohteil as vr
    from camaddon import werkzeuge as wz

    ordner = tempfile.mkdtemp()
    asm, _maschine = beispielmaschine.lade(beispielmaschine.DREHMASCHINE)
    pfad_maschine = os.path.join(ordner, "drehmaschine.FCStd")
    asm.Document.saveAs(pfad_maschine)
    yield 300
    meine, _ma = beispielmaschine.drehmaschine(
        beispielmaschine.DrehmaschinenMasse(
            name="Meine Drehmaschine", hauptspindel=4, werkzeugantrieb=1
        )
    )
    yield 300

    t1 = wz.Werkzeug(nummer=1, durchmesser=12, schneiden=3, schneidenlaenge=26)
    t1.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.SCHRUPPEN, ae=4.8, ap=2, vc=120, fz=0.05)]
    bibliothek = wz.Bibliothek([t1])
    bibliothek.speichern()
    ue.uebergeben(bibliothek)
    doc = FreeCAD.newDocument("Welle")
    welle = doc.addObject("Part::Feature", "Welle")
    welle.Shape = Part.makeCylinder(25, 40, FreeCAD.Vector(), FreeCAD.Vector(1, 0, 0))
    doc.recompute()
    stirn = next(
        f
        for f in welle.Shape.Faces
        if vr.ist_eben(f) and (vr.aussennormale(f) - FreeCAD.Vector(1, 0, 0)).Length < 1e-9
    )
    achse = va.zugewiesen("C")
    lage = vr.berechne(welle.Shape, stirn, achse, durchmesser=60)
    job = vr.richte_ein(
        doc, welle, lage, vr.Stange(60.0, frei_hinten=50.0), achse, beschriftung="W"
    )
    tc = js.controller_ohne_transaktion(doc, job, t1, t1.einsaetze(wz.ALLE)[0])
    vo.lege_an(job, tc, achse, zustellung=2.0, steigung=4.8, aufmass=0.3)
    doc.recompute()
    rw.merke_maschine(job, pfad_maschine)
    doc.saveAs(os.path.join(ordner, "welle.FCStd"))
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, job.Name)
    yield 300

    Gui.runCommand("CamAddon_ProgrammSchreiben")
    yield 1500
    d = gui_programm.ProgrammDialog.offen
    h.pruefe(d is not None, "„Programm schreiben“ öffnet kein Fenster")
    if d is None:
        return
    maschine = d.maschine_text.text()
    h.pruefe(
        "Drehmaschine" in maschine
        and "X im Durchmesser" in maschine
        and "Hauptspindel S1, C-Achse C1" in maschine
        and "T1…T12 → S3 (C3)" in maschine
        and "C1 nach DIN 66217" in maschine,  # wie die Rundachse zählt (2026-10-05)
        f"Maschine: {maschine!r}",
    )
    eintraege = [d.wahl_maschine.itemText(k) for k in range(d.wahl_maschine.count())]
    h.pruefe(
        "Meine Drehmaschine – nicht gespeichert" in eintraege, f"Maschinen zur Wahl: {eintraege}"
    )
    d.wahl_steuerung.setCurrentIndex(d.wahl_steuerung.findData("siemens"))
    yield 800
    text = d.vorschau.toPlainText()
    for soll in ("T1 D1", "SPOS[1]=0", "M3=3 S3=", "G93", "C1="):
        h.pruefe(soll in text, f"Siemens-Vorschau ohne {soll!r}: {text[:400]!r}")
    h.bild("1_siemens", d)
    d.wahl_steuerung.setCurrentIndex(d.wahl_steuerung.findData("fanuc"))
    yield 800
    h.pruefe(
        d.hinweise.isVisible() and "Maschinenhersteller" in d.hinweise.text(),
        f"Fanuc-Hinweis: {d.hinweise.text()!r}",
    )
    # Der Hinweis führt mit einem Klick zu dem Feld, das er meint.
    h.pruefe(
        "Befehle …" not in d.hinweise.text()
        and 'href="feld:c_ein">Zum Feld</a>' in d.hinweise.text(),
        f"Verweis zum Feld: {d.hinweise.text()!r}",
    )
    if hasattr(d, "feld_zeigen"):
        d.hinweise.linkActivated.emit("feld:c_ein")
        yield 300
        eingabe = d.felder["c_ein"][1]
        h.pruefe(
            eingabe.hasFocus() and not eingabe.visibleRegion().isEmpty(),
            "„Zum Feld“ zeigt es nicht",
        )
        h.bild("1b_fanuc_zum_feld", d)
    h.pruefe("T0101" in d.vorschau.toPlainText(), "Fanuc: T0101 fehlt")
    haken = {"kommentare", "satznummern", "wechselpunkt", "kuehlung", "c_achse", "g93"}
    h.pruefe(haken <= set(d.haken), f"Haken: {sorted(d.haken)}")
    h.pruefe(
        set(d.glaetten_haken) == {"g08", "g051"}
        and not any(x.isChecked() for x in d.glaetten_haken.values()),
        f"Fanuc glätten: {sorted(d.glaetten_haken)}",
    )
    d.befehl_setzen("c_ein", "M18 (C EIN)")
    yield 500
    h.pruefe("M18 (C EIN)" in d.vorschau.toPlainText(), "geänderter Befehl nicht in der Vorschau")
    h.bild("2_fanuc_befehle", d)
    # Je Kühlart ein Befehl an und aus (Spezifikation Werkzeugverwaltung H5): Fanuc kennt für innen
    # und Luft keinen allgemeinen – die Felder leer, zum Eintragen.
    kuehl = ("kuehlung_innen", "kuehlung_innen_aus", "kuehlung_luft", "kuehlung_luft_aus")
    h.pruefe(set(kuehl) <= set(d.felder), f"Kühlfelder: {sorted(d.felder)}")
    h.pruefe(
        all(not d.felder[f][1].text() for f in kuehl),
        f"Fanuc innen/Luft: {[d.felder[f][1].text() for f in kuehl]}",
    )
    feld_k = d.felder["kuehlung_innen"][1]
    eltern = feld_k.parent()
    while eltern is not None and not hasattr(eltern, "ensureWidgetVisible"):
        eltern = eltern.parent()
    if eltern is not None:
        eltern.ensureWidgetVisible(feld_k)
    yield 300
    h.bild("2a_fanuc_kuehlung", d)
    # Die Programmnummer je Job: bei Fanuc ein Feld neben der Datei, „O1234“ im Kopf, am Job gemerkt.
    h.pruefe(d.feld_nummer.isVisible(), "Fanuc: kein Feld Programmnummer")
    d.feld_nummer.setValue(1234)
    yield 300
    zeilen_o = d.vorschau.toPlainText().splitlines()
    h.pruefe(
        len(zeilen_o) > 1
        and zeilen_o[1].startswith("O1234 ")
        and gui_programm.programmnummer_des_jobs(job) == 1234,
        f"Programmnummer: {zeilen_o[:3]}",
    )
    d.zuruecksetzen()
    yield 300
    h.pruefe("M18" not in d.vorschau.toPlainText(), "Zurücksetzen wirkt nicht")
    d.wahl_steuerung.setCurrentIndex(d.wahl_steuerung.findData("siemens"))
    yield 500
    an = sorted(k for k, x in d.glaetten_haken.items() if x.isChecked())
    h.pruefe(an == ["ctol", "g64", "g642", "soft"], f"Siemens glätten an: {an}")
    h.pruefe("CTOL=0.010" in d.vorschau.toPlainText(), "CTOL fehlt in der Vorschau")
    d.haken["satznummern"].setChecked(True)
    d.glaetten_haken["compcad"].setChecked(True)
    yield 500
    text = d.vorschau.toPlainText()
    h.pruefe("N10 G17 G71 G90 G40 G94" in text and "COMPCAD" in text, f"Haken: {text[:300]!r}")
    h.pruefe("COMPCAD" in d.hinweise.text(), f"Hinweis COMPCAD: {d.hinweise.text()!r}")
    h.bild("2b_siemens_einstellungen", d)
    leiste = d.einstellungen.verticalScrollBar()
    leiste.setValue(leiste.maximum())
    yield 300
    h.bild("2c_siemens_glaetten", d)
    # Der Nullpunkt aus dem Job (vorbelegt an – Manuel, 2026-10-26): „G54“ vor dem Wechselpunkt;
    # ohne den Haken keiner.
    haken_n = d.haken["nullpunkt_setzen"]
    vorschau_n = d.vorschau.toPlainText().splitlines()
    h.pruefe(
        haken_n.isChecked() and "G54" in " ".join(vorschau_n), f"G54 vorbelegt: {vorschau_n[:30]}"
    )
    d.einstellungen.ensureWidgetVisible(haken_n, 0, 150)
    yield 300
    h.bild("2d_siemens_nullpunkt", d)
    haken_n.setChecked(False)
    yield 500
    h.pruefe("G54" not in d.vorschau.toPlainText(), "G54 ohne Haken")
    d.zuruecksetzen()
    yield 300
    h.pruefe(
        "N10" not in d.vorschau.toPlainText() and not d.haken["satznummern"].isChecked(),
        "Zurücksetzen nimmt die Satznummern nicht weg",
    )
    # Die alte 840D (vor SINUMERIK Operate): gleich daneben in der Wahl, ohne CTOL und WORKPIECE,
    # CYCLE832 nur als Angebot.
    platz = d.wahl_steuerung.findData("siemens")
    d.wahl_steuerung.setCurrentIndex(platz + 1)
    yield 800
    h.pruefe(d.wahl_steuerung.currentText() == "Siemens 840D (alt)", d.wahl_steuerung.currentText())
    an = {k: x.isChecked() for k, x in d.glaetten_haken.items()}
    soll_an = {"g64": True, "g642": True, "soft": True, "compcad": False, "cycle832": False}
    h.pruefe(an == soll_an, f"alte 840D glätten: {an}")
    text = d.vorschau.toPlainText()
    h.pruefe("G642" in text, f"alte 840D: {text[:300]!r}")
    h.pruefe("CTOL" not in text and "WORKPIECE" not in text, f"alte 840D: {text[:300]!r}")
    d.einstellungen.ensureWidgetVisible(d.glaetten_haken["cycle832"], 0, 120)
    yield 300
    h.bild("2e_siemens_alt", d)
    d.wahl_steuerung.setCurrentIndex(platz)
    yield 500
    ziel = os.path.join(ordner, "welle.mpf")
    d.feld_datei.setText(ziel)
    gespeichert = d.speichern()
    yield 300
    h.pruefe(gespeichert == ziel and os.path.isfile(ziel), f"nicht gespeichert: {gespeichert}")
    h.pruefe(d.ergebnis.text().startswith("Gespeichert:"), f"Ergebnis: {d.ergebnis.text()!r}")
    h.pruefe(getattr(job, gui_programm.EIGENSCHAFT_STEUERUNG, "") == "siemens", "Steuerung am Job")
    with open(ziel, encoding="utf-8") as datei:
        zeilen = datei.read().splitlines()
    h.pruefe(
        zeilen[-1] == "M30" and len(zeilen) > 100, f"Datei: {len(zeilen)} Zeilen, {zeilen[-1:]}"
    )
    h.bild("3_gespeichert", d)

    # Wie Manuels Maschine: S4/C4 die Hauptspindel, S1/C1 die angetriebenen Werkzeuge.
    h.pruefe(d.maschine_waehlen("Meine Drehmaschine"), "„Meine Drehmaschine“ nicht zur Wahl")
    yield 800
    maschine = d.maschine_text.text()
    h.pruefe(
        "Hauptspindel S4, C-Achse C4" in maschine
        and "T1…T12 → S1 (C1)" in maschine
        and "speichere sie" in maschine,
        f"Meine Drehmaschine: {maschine!r}",
    )
    text = d.vorschau.toPlainText()
    for soll in ("SPOS[4]=0", "M1=3 S1=", "C4="):
        h.pruefe(soll in text, f"S4/C4-Vorschau ohne {soll!r}: {text[:400]!r}")
    h.pruefe("C1=" not in text and "C3=" not in text, "die C-Achse des Antriebs in der Bahn")
    h.pruefe(
        getattr(job, rw.EIGENSCHAFT_MASCHINE, "") == pfad_maschine,
        "ungespeicherte Maschine am Job gemerkt",
    )
    h.bild("4_meine_drehmaschine", d)
    # TRANSMIT an der Stirnseite (Manuel, 2026-10-26: die CLX550 hat die Option): vorbelegt aus,
    # die Befehle darunter grau, bis der Haken sitzt.
    haken_t = d.haken.get("transmit")
    h.pruefe(haken_t is not None and not haken_t.isChecked(), "TRANSMIT-Haken an der Drehmaschine")
    if haken_t is not None:
        titel_t, eingabe_t = d.felder["transmit_ein"]
        h.pruefe(
            not eingabe_t.isEnabled() and eingabe_t.text() == "TRANSMIT",
            f"TRANSMIT ohne Haken: {eingabe_t.isEnabled()} {eingabe_t.text()!r}",
        )
        haken_t.setChecked(True)
        yield 300
        h.pruefe(eingabe_t.isEnabled(), "TRANSMIT mit Haken grau")
        d.einstellungen.ensureWidgetVisible(haken_t, 0, 200)
        yield 300
        h.bild("5_drehmaschine_transmit", d)
        haken_t.setChecked(False)
        yield 300
    # T1 ohne Werkzeugantrieb: M3 drehte die Hauptspindel mit dem Teil.
    platz_1 = next(
        a for a in mm.aufnahmen(_ma) if a.Art == mm.AUFNAHME_WERKZEUG and int(a.Platz) == 1
    )
    antrieb = platz_1.Spindel
    nc_name = antrieb.NcName
    h.pruefe(d.knopf_platz.isHidden(), "Knopf zum Platz, obwohl T1 angetrieben ist")

    # Die gespeicherte Maschine heißt jetzt genauso und steht in der Liste davor: Der Name reicht
    # nicht, um nach OK dieselbe wieder zu wählen.
    _maschine.Label = "Meine Drehmaschine"

    def maschine_neu_lesen():
        d._maschinen_fuellen()
        k = next(k for k, (_n, _p, dok) in enumerate(d._maschinen) if dok is meine.Document)
        d.wahl_maschine.setCurrentIndex(k + 1)

    for ohne_nummer in (False, True):
        if ohne_nummer:
            antrieb.NcName = "Antrieb"
        else:
            platz_1.Spindel = None
        meine.Document.recompute()
        maschine_neu_lesen()
        yield 1200
        text = d.vorschau.toPlainText()
        soll = "keine Nummer im NC-Namen" if ohne_nummer else "an keinem Werkzeugantrieb"
        h.pruefe(
            soll in d.hinweise.text() and soll in text and "C4=" not in text and "M3 S" not in text,
            f"T1 ohne Antrieb: {d.hinweise.text()!r} {text[:600]!r}",
        )
        knopf_text = "Spindel an der" if ohne_nummer else "Platz 1 an der"
        h.pruefe(
            d.knopf_platz.isVisible() and d.knopf_platz.text().startswith(knopf_text),
            f"Knopf zum Platz: {d.knopf_platz.isVisible()} {d.knopf_platz.text()!r}",
        )
        h.bild("6b_spindel_ohne_nummer" if ohne_nummer else "6_ohne_antrieb", d)
        d.knopf_platz.click()
        yield 1500
        panel = gui_maschine.MaschinenPanel.offen
        h.pruefe(panel is not None, "der Knopf öffnet „Maschine bearbeiten“ nicht")
        if panel is None:
            return
        baum = panel.achsen if ohne_nummer else panel.aufnahmen
        gewaehlt = baum.currentItem()
        bezug = gui_maschine._zeilendaten(gewaehlt)[1] if gewaehlt is not None else None
        h.pruefe(bezug == (antrieb if ohne_nummer else platz_1), f"gewählt: {bezug}")
        h.pruefe(
            baum.visibleRegion().boundingRect().contains(baum.visualItemRect(gewaehlt).center()),
            "die gewählte Zeile liegt außerhalb des Sichtbaren",
        )
        h.bild("7b_maschine_spindel" if ohne_nummer else "7_maschine_platz")
        if ohne_nummer:
            antrieb.NcName = nc_name
        else:
            platz_1.Spindel = antrieb
        panel.accept()
        yield 1800
        text = d.vorschau.toPlainText()
        h.pruefe(
            "M1=3 S1=" in text
            and "C4=" in text
            and d.knopf_platz.isHidden()
            and d.wahl_maschine.currentText() == "Meine Drehmaschine – nicht gespeichert"
            and d._maschinen[0][0] == "Meine Drehmaschine"
            and d._maschinen[0][2] is asm.Document,
            f"nach OK: {d.wahl_maschine.currentText()!r} {d.hinweise.text()!r} {text[:500]!r}",
        )
    # Fanuc schreibt die Stirnseite ohne Transformation: kein Haken, den man setzen könnte.
    d.wahl_steuerung.setCurrentIndex(d.wahl_steuerung.findData("fanuc"))
    yield 800
    h.pruefe("transmit" not in d.haken, "TRANSMIT-Haken bei Fanuc")
    d.reject()
    yield 300
