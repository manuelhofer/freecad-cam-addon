# LANG: C.UTF-8
# Erster Start nach der Installation: Sprachwahl erscheint auf Englisch (so
# läuft FreeCAD hier), mit dem Namen des Addons im Titel und Platz für die
# Texte jeder Sprache; beim Wählen von Deutsch beschriftet sie sich um.
# Darunter das Dezimalzeichen mit Beispielzahlen, vorbelegt aus FreeCAD
# (hier der Punkt); gewählt wird das Komma. Die Wahl steht sofort in
# user.cfg, die Knöpfe des Addons sind gleich deutsch, und die
# Werkzeugleiste hängt im Assembly- und im CAM-Arbeitsbereich – mit den
# zwölf Arbeitsbefehlen; das Menü „CAM-Addon“ hat alle achtzehn: oben „So geht’s“
# (D-54), gleich darunter „Maschinen …“ (seit P-2026-10-02-58), unten „Nach
# Updates suchen“ und „Über“ (D-13). „So geht’s“ öffnet
# die Hilfeseite mit den sechs Schritten. Die Einstellungsseite ändert
# Sprache und Dezimalzeichen.
import os

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui


def schritte(h):
    yield 1000
    dialog = h.modal()
    h.pruefe(dialog is not None, "Sprachwahl erscheint beim ersten Start nicht")
    if dialog is None:
        return
    h.bild("1_sprachwahl_englisch", dialog)
    h.pruefe(
        dialog.windowTitle() == "CAM Addon – Language and numbers",
        f"Sprachwahl startet nicht auf Englisch: {dialog.windowTitle()!r}",
    )
    mass = dialog.wahl_masssystem
    h.pruefe(
        mass.currentData() == "metrisch"
        and mass.itemText(0) == "Millimetres: Ø 12 mm · vc 120 m/min · vf 800 mm/min"
        and mass.itemText(1) == "Inch: Ø 1 in · vc 400 SFM · vf 30 ipm",
        f"Maßsystem: {mass.currentData()!r} {mass.itemText(1)!r}",
    )
    zeichen = dialog.wahl_dezimalzeichen
    h.pruefe(
        zeichen.currentData() == "."
        and zeichen.itemText(0) == "Comma: 12,5 mm · fz 0,05 mm"
        and zeichen.itemText(1) == "Point: 12.5 mm · fz 0.05 mm",
        f"Dezimalzeichen: {zeichen.currentData()!r} {zeichen.itemText(0)!r}",
    )

    dialog.liste.setCurrentIndex(dialog.liste.findData("de"))
    yield 300
    h.bild("2_sprachwahl_deutsch", dialog)
    h.pruefe(
        dialog.windowTitle() == "CAM-Addon – Sprache und Zahlen",
        f"Sprachwahl beschriftet sich nicht um: {dialog.windowTitle()!r}",
    )
    h.pruefe(zeichen.itemText(0).startswith("Komma: 12,5"), f"Beispiel: {zeichen.itemText(0)!r}")
    zeichen.setCurrentIndex(zeichen.findData(","))
    # Das Fenster hatte von Anfang an Platz für den längeren deutschen Text –
    # es wächst beim Umschalten nicht auf jedem System mit.
    noetig = dialog.heightForWidth(dialog.width())
    h.pruefe(dialog.minimumHeight() >= noetig, f"zu niedrig: {dialog.minimumHeight()} < {noetig}")
    dialog.accept()
    yield 500

    from camaddon import einheiten, sprache
    from camaddon.gui_zahlen import zahl_zeigen

    h.pruefe(sprache.gewaehlte_sprache() == "de", "Wahl wurde nicht gespeichert")
    h.pruefe(einheiten.gewaehltes_dezimalzeichen() == ",", "Dezimalzeichen nicht gespeichert")
    h.pruefe(einheiten.gewaehltes_masssystem() == "metrisch", "Maßsystem nicht gespeichert")
    with open(os.path.join(FreeCAD.getUserConfigDir(), "user.cfg"), encoding="utf-8") as datei:
        inhalt = datei.read()
        h.pruefe('Name="Sprache"' in inhalt, "Wahl steht nicht sofort in user.cfg")
        h.pruefe('Name="Dezimalzeichen"' in inhalt, "Dezimalzeichen nicht sofort in user.cfg")

    FreeCADGui.activateWorkbench("AssemblyWorkbench")
    yield 1500
    leisten = [
        t.windowTitle()
        for t in FreeCADGui.getMainWindow().findChildren(QtGui.QToolBar)
        if t.isVisible()
    ]
    h.pruefe("CAM-Addon" in leisten, f"Werkzeugleiste fehlt in Assembly, da sind: {leisten}")
    h.bild("3_assembly_werkzeugleiste")

    FreeCADGui.activateWorkbench("CAMWorkbench")
    yield 2500
    leisten = [
        t.windowTitle()
        for t in FreeCADGui.getMainWindow().findChildren(QtGui.QToolBar)
        if t.isVisible()
    ]
    h.pruefe("CAM-Addon" in leisten, f"Werkzeugleiste fehlt in CAM, da sind: {leisten}")
    h.pruefe(leisten.count("CAM-Addon") == 1, f"Werkzeugleiste doppelt: {leisten}")
    # FreeCAD hat die Texte vor der Wahl gelesen – die Knöpfe sind trotzdem deutsch.
    aktion = FreeCADGui.Command.get("CamAddon_SchnittwerteJob").getAction()[0]
    h.pruefe(aktion.text() == "Schnittwerte in den Job", f"Knopf: {aktion.text()!r}")
    h.pruefe("Setzt Drehzahl und Vorschub" in aktion.toolTip(), f"Tooltip: {aktion.toolTip()!r}")
    # Der Tooltip von „Auf der Maschine prüfen“ nennt alle drei Prüfungen (D-01).
    pruefen = FreeCADGui.Command.get("CamAddon_AufMaschinePruefen").getAction()[0]
    h.pruefe(
        "Reichen die Achsen" in pruefen.toolTip() and "stößt dabei etwas an" in pruefen.toolTip(),
        f"Tooltip Prüfen: {pruefen.toolTip()!r}",
    )
    h.bild("4_cam_werkzeugleiste")

    # Die Werkzeugleiste: die vierzehn Arbeitsbefehle, mit „Bestückung“ (W-002 Stufe G),
    # „Bearbeitung (Fräsen)“ (W-006 S3c), „Ebene schwenken (3+2) …“ (W-014), „5-Achs-Schlichten
    # vergleichen …“ (W-015, 16.5), „Programm schreiben“ (W-005) und – hinter der
    # Werkzeugverwaltung – „Halter und Aufnahmen …“ und „Spannmittel …“ (W-042). Das Menü
    # „CAM-Addon“: alle (D-13).
    leiste = next(
        t
        for t in FreeCADGui.getMainWindow().findChildren(QtGui.QToolBar)
        if t.windowTitle() == "CAM-Addon" and t.isVisible()
    )
    knoepfe = [a.text() for a in leiste.actions() if not a.isSeparator()]
    # Die Leiste folgt dem Arbeitsweg (Manuel, 2026-11-11, Frage 3): erst bearbeiten, dann prüfen
    # und Programm, dann Werkzeuge, zuletzt die Maschine – mit drei Trennstrichen.
    striche = sum(1 for a in leiste.actions() if a.isSeparator())
    h.pruefe(
        len(knoepfe) == 16
        and "Bestückung" in knoepfe
        and "Weiter bearbeiten" in knoepfe  # die Schritte als Standard (0.350.0)
        and "Neue Aufspannung" in knoepfe
        and knoepfe[0].startswith("Bearbeitung")
        and knoepfe[7] == "Programm schreiben …"
        and knoepfe[9:11] == ["Halter und Aufnahmen …", "Spannmittel …"]
        and striche == 3,
        f"Werkzeugleiste: {knoepfe}, {striche} Trennstriche",
    )
    h.pruefe("Nach Updates suchen" not in knoepfe, "„Nach Updates suchen“ in der Leiste")
    menues = {
        a.text().replace("&", ""): a.menu() for a in FreeCADGui.getMainWindow().menuBar().actions()
    }
    menue = menues.get("CAM-Addon")
    h.pruefe(menue is not None, f"Menü „CAM-Addon“ fehlt: {sorted(menues)}")
    if menue is not None:
        eintraege = [a.text() for a in menue.actions() if not a.isSeparator()]
        h.pruefe(
            len(eintraege) == 24
            and eintraege[-3] == "Rechnen prüfen …"  # P-2026-12-11-06
            and "Weiter bearbeiten" in eintraege
            and eintraege[:2] == ["So geht’s", "Maschinen …"]
            and eintraege[-2:] == ["Nach Updates suchen", "Über das CAM-Addon"]
            and "Schnittwerte in den Job" in eintraege
            and "Einrichtblatt …" in eintraege  # W-019
            and "Fertigteil als Rohteil" in eintraege  # W-029
            and "Beispiele laden …" in eintraege
            and "Spannmittel …" in eintraege,  # W-042
            f"Menü: {eintraege}",
        )
        menue.popup(FreeCADGui.getMainWindow().mapToGlobal(QtCore.QPoint(400, 60)))
        yield 400
        h.bild("4b_menue", menue)
        menue.hide()
        yield 200

    # „So geht’s“ oben im Menü: die Hilfeseite mit den sechs Schritten (D-54).
    from camaddon import gui_hilfe

    QtCore.QTimer.singleShot(0, lambda: FreeCADGui.runCommand("CamAddon_SoGehts"))
    yield from h.warte_auf(
        lambda: gui_hilfe.HilfeFenster.offen is not None
        and gui_hilfe.HilfeFenster.offen.isVisible()
    )
    fenster = gui_hilfe.HilfeFenster.offen
    h.pruefe(fenster is not None and fenster.isVisible(), "„So geht’s“ öffnet sich nicht")
    if fenster is not None:
        text = fenster.browser.toPlainText()
        h.pruefe(
            text.startswith("So geht’s") and "6 Programm schreiben" in text,
            f"falsche Seite: {text[:60]!r}",
        )
        yield 300
        h.bild("4c_so_gehts", fenster)
        fenster.close()
        yield 200

    # Einstellungsseite: zeigt die gewählte Sprache und speichert eine neue.
    from camaddon import gui_sprachwahl

    seite = gui_sprachwahl.Einstellungsseite()
    seite.loadSettings()
    h.pruefe(
        seite.liste.currentData() == "de", "Einstellungsseite zeigt nicht die gewählte Sprache"
    )
    seite.form.resize(500, 680)
    seite.form.show()
    yield 300
    h.bild("5_einstellungsseite", seite.form)
    # „Rechnen prüfen …“ neben dem Feld „Nebenrechner“ – ganz zu sehen, in derselben Zeile.
    pruefknopf, feld_nr = seite.rechnen_pruefen, seite.wahl_nebenrechner
    rechts = pruefknopf.mapTo(seite.form, pruefknopf.rect().bottomRight())
    h.pruefe(
        pruefknopf.isVisible()
        and pruefknopf.text() == "Rechnen prüfen …"
        and rechts.x() <= seite.form.width()
        and pruefknopf.width() >= pruefknopf.sizeHint().width()
        and abs(
            pruefknopf.mapTo(seite.form, QtCore.QPoint(0, 0)).y()
            - feld_nr.mapTo(seite.form, QtCore.QPoint(0, 0)).y()
        )
        <= 4,
        f"„Rechnen prüfen …“ auf der Einstellungsseite: {pruefknopf.geometry()}",
    )
    # Der Satz unter „Zahlen“ endet über der Gruppe „Updates“ und hat die Höhe seines Umbruchs
    # (Durchsicht 3, D-50 – vorher lief er in die nächste Gruppe).
    satz = seite.zahlen_hinweis
    unten = satz.mapTo(seite.form, satz.rect().bottomLeft()).y()
    oben = seite.gruppe_updates.mapTo(seite.form, seite.gruppe_updates.rect().topLeft()).y()
    h.pruefe(unten <= oben, f"Satz unter „Zahlen“ reicht bis {unten}, „Updates“ beginnt bei {oben}")
    h.pruefe(
        satz.height() >= satz.heightForWidth(satz.width()),
        f"Satz unter „Zahlen“ ist {satz.height()} hoch, braucht {satz.heightForWidth(satz.width())}",
    )
    # Auch der Satz zu den Nebenrechnern ist ganz zu lesen (war mit dem Haken fürs alte Fenster
    # gestaucht, gesehen am Bild 2026-11-11) – der Haken steht in seiner eigenen Gruppe.
    satz = seite.rechnen_hinweis
    h.pruefe(
        satz.height() >= satz.heightForWidth(satz.width()),
        f"Satz unter „Rechnen“ ist {satz.height()} hoch, braucht {satz.heightForWidth(satz.width())}",
    )
    h.pruefe(
        seite.altes_fenster.parentWidget() is not seite.gruppe_updates,
        "der Haken fürs alte Fenster steht unter „Updates“",
    )
    h.pruefe(seite.wahl_dezimalzeichen.currentData() == ",", "Einstellungsseite: Dezimalzeichen")
    h.pruefe(seite.wahl_masssystem.currentData() == "metrisch", "Einstellungsseite: Maßsystem")
    # „Ein Teil aus einem STL nur einmal speichern“ (klone_speichern): vorbelegt an, abschaltbar.
    from camaddon import klone_speichern

    h.pruefe(seite.klone_einmal.isChecked(), "„nur einmal speichern“ nicht angehakt")
    satz = seite.klone_hinweis
    unten = satz.mapTo(seite.form, satz.rect().bottomLeft()).y()
    h.pruefe(
        unten <= oben, f"Satz unter „Dateien“ reicht bis {unten}, „Updates“ beginnt bei {oben}"
    )
    h.pruefe(
        satz.height() >= satz.heightForWidth(satz.width()),
        f"Satz unter „Dateien“ ist {satz.height()} hoch, braucht {satz.heightForWidth(satz.width())}",
    )
    # „Nebenrechner“: vorgegeben alle Kerne (0 – Manuel: „alle cpus müssen genutzt werden!“);
    # eine Zahl gilt gleich für den laufenden Pool, 0 wieder für alle.
    from camaddon import PARAMETER_PFAD
    from camaddon import nebenrechner as nr_

    # Anfangs alle Kerne als Zahl, mehr geht nicht (Manuel, 2026-10-25: „was ist wenn ich 255
    # eintragen würde ?“); ganz oben heißt gespeichert wieder 0 = alle.
    kerne = nr_.anzahl_kerne()
    # Aus dem alten Feld (0 = alle, ein Klick nach oben: 1) bleibt nichts hängen – beim ersten Mal
    # mit dem neuen einmal alle (Manuel: „warum rechnet der nur mit 1 ??“).
    par = FreeCAD.ParamGet(PARAMETER_PFAD)
    par.SetInt(nr_.EINSTELLUNG_ANZAHL, 1)
    par.RemBool(nr_.EINSTELLUNG_UMGESTELLT)
    # eingestellte_anzahl: wie in den Einstellungen („alle“ = Kerne); der Pool selbst startet
    # höchstens so viele, wie in den Speicher passen (gewuenschte_anzahl, 2026-11-29).
    h.pruefe(
        nr_.eingestellte_anzahl() == kerne and par.GetInt(nr_.EINSTELLUNG_ANZAHL, -1) == 0,
        f"alt 1: {nr_.eingestellte_anzahl()}, {par.GetInt(nr_.EINSTELLUNG_ANZAHL, -1)}",
    )
    seite.loadSettings()
    feld = seite.wahl_nebenrechner
    h.pruefe(
        feld.value() == kerne and feld.text() == f"{kerne} von {kerne} Kernen",
        f"Nebenrechner: {feld.value()} {feld.text()!r}",
    )
    feld.setValue(255)
    h.pruefe(feld.value() == kerne, f"255 eingetragen: {feld.value()}")
    feld.setValue(3)
    seite.saveSettings()
    gemerkt = FreeCAD.ParamGet(PARAMETER_PFAD).GetInt(nr_.EINSTELLUNG_ANZAHL, -1)
    h.pruefe(
        gemerkt == 3 and nr_.pool().anzahl == 3, f"3 Nebenrechner: {gemerkt}, {nr_.pool().anzahl}"
    )
    h.pruefe(nr_.gewuenschte_anzahl() == 3, "die eingestellte 3 bleibt")
    feld.setValue(kerne)
    seite.saveSettings()
    gemerkt = FreeCAD.ParamGet(PARAMETER_PFAD).GetInt(nr_.EINSTELLUNG_ANZAHL, -1)
    h.pruefe(
        gemerkt == 0 and nr_.pool().anzahl == nr_.gewuenschte_anzahl(),
        f"wieder alle Kerne: {gemerkt}, {nr_.pool().anzahl}",
    )
    seite.klone_einmal.setChecked(False)
    seite.saveSettings()
    h.pruefe(not klone_speichern.an(), "Einstellungsseite speichert „nur einmal speichern“ nicht")
    seite.klone_einmal.setChecked(True)
    seite.liste.setCurrentIndex(seite.liste.findData("en"))
    seite.wahl_dezimalzeichen.setCurrentIndex(seite.wahl_dezimalzeichen.findData("."))
    seite.saveSettings()
    h.pruefe(sprache.gewaehlte_sprache() == "en", "Einstellungsseite speichert die Sprache nicht")
    h.pruefe(zahl_zeigen(12.5) == "12.5", f"mit Punkt: {zahl_zeigen(12.5)!r}")
    einheiten.setze_dezimalzeichen(",")
    h.pruefe(zahl_zeigen(12.5) == "12,5", f"mit Komma: {zahl_zeigen(12.5)!r}")
    seite.wahl_masssystem.setCurrentIndex(seite.wahl_masssystem.findData("zoll"))
    seite.wahl_dezimalzeichen.setCurrentIndex(seite.wahl_dezimalzeichen.findData(","))
    seite.saveSettings()
    h.pruefe(einheiten.in_zoll(), "Einstellungsseite speichert das Maßsystem nicht")
    einheiten.setze_masssystem("metrisch")
    h.pruefe(
        aktion.text() == "Cutting data into the job", f"zurück auf Englisch: {aktion.text()!r}"
    )
    seite.form.close()

    # „Über das CAM-Addon“: zeigt Version und Rust-Kern-Status in sauberem Karten-Dialog.
    from camaddon import VERSION, gui_start

    ueber = gui_start.UeberDialog()
    ueber.show()
    yield 200
    ueber_texte = " ".join(lbl.text() for lbl in ueber.findChildren(QtGui.QLabel))
    h.pruefe(VERSION in ueber_texte, f"Über-Dialog ohne Version {VERSION}: {ueber_texte[:120]}")
    h.bild("6_ueber", ueber)
    ueber.close()

    # Ohne Wahl gilt die Sprache, in der FreeCAD läuft – hier nachgestellt.
    FreeCADGui.setLocale("German")
    sprache._freecad.clear()
    h.pruefe(sprache.freecad_sprache() == "de", f"FreeCAD auf Deutsch: {sprache.freecad_sprache()}")
    FreeCADGui.setLocale("Japanese")
    sprache._freecad.clear()
    h.pruefe(sprache.freecad_sprache() is None, "Japanisch gibt es hier nicht – dann Englisch")
    FreeCADGui.setLocale("English")
    sprache._freecad.clear()
