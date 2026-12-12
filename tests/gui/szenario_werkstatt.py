# SPDX-License-Identifier: LGPL-2.1-or-later
# Beta „Werkstatt“ (gui_werkstatt.py; Geminis Fassung, übernommen als Beta – Manuel,
# 2026-12-11): Werkzeuge, Halter, Magazine, Spannmittel, Maschinen, Werkstoffe und die Prüfung in
# einem Fenster. Die 3-Achs-Fräse gespeichert, im Magazin der VHM 12 als T1 mit Kühlung „innen“,
# dazu ein Kugelfräser ohne Schnittwerte; ein Block mit Job.
# Mit dem Haken „Beta-Funktionen zeigen“ öffnet „Werkstatt …“ bei den Werkzeugen; jede Seite
# entsteht erst beim Klick und ist das gewohnte Fenster – die Magazine mit der Spalte „Kühlung“
# („innen“), die Spannmittel mit dem Job des Dokuments. Die Prüfung findet den Kugelfräser ohne
# Schnittwerte und springt hin. „Kühlung“ auf „Luft“ gestellt und „Anwenden“: Es steht in der
# Datei. Solange die Werkstatt offen ist, öffnet „Werkzeugverwaltung“ kein zweites Fenster. Esc
# auf einer Seite schließt die Werkstatt, nicht nur die Seite. Dasselbe auf Englisch.
import os
import tempfile

import FreeCAD
import FreeCADGui as Gui
import Part
from PySide import QtCore, QtGui


def _abgeschnitten(tabelle):
    """Die Spaltenköpfe, die nicht ganz zu lesen sind: umbrochen höher als der Kopf oder ein
    Wort breiter als die Spalte."""
    kopf = tabelle.horizontalHeader()
    schrift = kopf.fontMetrics()
    rand = 2 * kopf.style().pixelMetric(QtGui.QStyle.PM_HeaderMargin, None, kopf)
    ergebnis = []
    for spalte in range(tabelle.columnCount()):
        text = tabelle.horizontalHeaderItem(spalte).text()
        breite = kopf.sectionSize(spalte) - rand
        platz = QtCore.QRect(0, 0, breite, 1000)
        hoehe = schrift.boundingRect(
            platz, int(QtCore.Qt.AlignCenter | QtCore.Qt.TextWordWrap), text
        ).height()
        wort = max(schrift.horizontalAdvance(w) for w in text.split())
        if hoehe > kopf.height() or wort > breite:
            ergebnis.append(text)
    return ergebnis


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
        gui_magazine,
        gui_start,
        gui_werkstatt,
        gui_werkzeuge,
        sprache,
    )
    from camaddon import gui_bearbeitung_beta as beta
    from camaddon import maschinenspeicher as msp
    from camaddon import reichweite as rw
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
    kugel = wz.Werkzeug(nummer=2, art=wz.KUGELFRAESER, durchmesser=6, schneiden=2)
    bibliothek = wz.Bibliothek([vhm12, kugel])
    magazin = bibliothek.neues_magazin("3-Achs-Fräse", pfad)
    eintrag = magazin.hinzufuegen(vhm12, 1)
    eintrag.platz = 1
    eintrag.kuehlung = "innen"
    bibliothek.speichern()

    doc = FreeCAD.newDocument("Block")
    teil = doc.addObject("Part::Feature", "Block")
    teil.Shape = Part.makeBox(60, 40, 20)
    doc.recompute()
    job = PathJob.Create("Job", [teil])
    rw.merke_maschine(job, pfad)
    doc.recompute()
    doc.saveAs(os.path.join(ordner, "block.FCStd"))
    Gui.activateWorkbench("CAMWorkbench")
    yield 800

    beta.beta_setzen(True)
    gui_start.beta_umgeschaltet()
    yield 800
    h.bild("0_leiste_beta")

    h.pause_marke()
    Gui.runCommand("CamAddon_Werkstatt")
    yield 1200
    pause = h.pause_seit_marke()
    with open(os.path.join(os.environ["CAMADDON_AUSGABE"], "pause_fenster.txt"), "w") as datei:
        datei.write(f"Werkstatt öffnen (Seite Werkzeuge): längste Pause {pause:.2f} s\n")
    d = gui_werkstatt.WerkstattDialog.offen
    h.pruefe(d is not None and d.isVisible(), "die Werkstatt öffnet nicht")
    if d is None:
        return
    h.pruefe(not d.isModal(), "die Werkstatt sperrt FreeCAD (modal)")
    h.pruefe(list(d._seiten) == ["werkzeuge"], f"zu früh gebaut: {list(d._seiten)}")
    h.bild("1_werkstatt_werkzeuge", d)

    for nummer, schluessel in enumerate(gui_werkstatt.SCHLUESSEL[1:], 2):
        h.pause_marke()
        d.bereich_waehlen(schluessel)
        yield 700
        h.pruefe(d._aktuell == schluessel, f"Wechsel zu {schluessel} scheitert")
        h.pruefe(d.stapel.currentWidget() is d.seite(schluessel), f"{schluessel} nicht gezeigt")
        h.bild(f"{nummer}_werkstatt_{schluessel}", d)
        with open(os.path.join(os.environ["CAMADDON_AUSGABE"], "pause_fenster.txt"), "a") as datei:
            datei.write(f"Seite {schluessel}: längste Pause {h.pause_seit_marke():.2f} s\n")

    # Ein „?“ je Seite genügt: unten neben „Anwenden“ steht keiner mehr, die Prüfung hat ihren
    # oben rechts wie die anderen Seiten.
    unten = [k for k in d.findChildren(QtGui.QPushButton) if k.text() == "?" and k.parent() is d]
    h.pruefe(not unten, "unten in der Werkstatt steht noch ein eigener „?“-Knopf")
    for schluessel in ("halter", "magazine", "spannmittel", "maschinen", "werkstoffe", "diagnose"):
        fragen = [
            k
            for k in d.seite(schluessel).findChildren(QtGui.QAbstractButton)
            if k.text() == "?" and not k.isHidden()
        ]
        h.pruefe(len(fragen) == 1, f"Seite {schluessel}: {len(fragen)} „?“-Knöpfe statt einem")
    # Die Knöpfe unten in der Sprache des Addons, nicht in der von FreeCAD.
    box = QtGui.QDialogButtonBox
    knoepfe = [d.knoepfe.button(k).text() for k in (box.Apply, box.Ok, box.Cancel)]
    h.pruefe(knoepfe == ["Anwenden", "OK", "Abbrechen"], f"Knöpfe der Werkstatt: {knoepfe}")

    # Die Magazine sind das heutige Fenster: mit der Spalte „Kühlung“.
    m = d.seite("magazine")
    # Ihr Satz zum Speichern nennt die Knöpfe der Werkstatt, nicht die Werkzeugverwaltung.
    saetze = [e.text() for e in m.findChildren(QtGui.QLabel) if "espeichert wird" in e.text()]
    h.pruefe(
        len(saetze) == 1 and "Anwenden" in saetze[0] and "Werkzeugverwaltung" not in saetze[0],
        f"Satz zum Speichern auf der Seite Magazine: {saetze}",
    )
    # Kein Spaltenkopf ist abgeschnitten: Jeder passt, auf zwei Zeilen umbrochen, in seine Spalte.
    d.bereich_waehlen("magazine")
    yield 400
    h.pruefe(not _abgeschnitten(m.tabelle), f"abgeschnittene Köpfe: {_abgeschnitten(m.tabelle)}")
    kuehlung = m.tabelle.cellWidget(0, gui_magazine.SPALTE_KUEHLUNG)
    h.pruefe(
        kuehlung is not None and kuehlung.currentData() == "innen",
        f"Spalte Kühlung: {kuehlung.currentText() if kuehlung else None!r}",
    )
    # Zugeklappt ist die Kühlung ganz zu lesen (stand als „innen (du“ da): der volle Text oder,
    # wenn die Spalte dafür zu schmal ist, die Kurzform – der volle Text dann im Tooltip.
    gezeigt = kuehlung.gezeigter_text()
    h.pruefe(
        gezeigt in ("innen", kuehlung.currentText())
        and kuehlung.fontMetrics().horizontalAdvance(gezeigt) <= kuehlung.platz()
        and kuehlung.currentText() in kuehlung.toolTip(),
        f"Kühlung zugeklappt: {gezeigt!r}, Platz {kuehlung.platz()} px, "
        f"Tooltip {kuehlung.toolTip()[:40]!r}",
    )
    # Auch die Vorgabe („wie an der Bearbeitung“) passt als Kurzform ins Feld.
    kurz = wz.kuehlart_kurz("")
    h.pruefe(
        kuehlung.fontMetrics().horizontalAdvance(kurz) <= kuehlung.platz(),
        f"{kurz!r} passt nicht in die Spalte Kühlung ({kuehlung.platz()} px)",
    )
    # Ebenso der Halter (stand als „wie das Werkz“ da): „wie Werkzeug“, voll im Tooltip.
    halter = m.tabelle.cellWidget(0, gui_magazine.SPALTE_HALTER)
    gezeigt = halter.gezeigter_text()
    h.pruefe(
        gezeigt in ("wie Werkzeug", halter.currentText())
        and halter.fontMetrics().horizontalAdvance(gezeigt) <= halter.platz()
        and halter.currentText() in halter.toolTip(),
        f"Halter zugeklappt: {gezeigt!r}, Platz {halter.platz()} px, "
        f"Tooltip {halter.toolTip()[:40]!r}",
    )
    # Die Spannmittel kennen den Job des Dokuments (Seite „Aufspannung im Job“ ist wählbar).
    s = d.seite("spannmittel")
    h.pruefe(s.jobs == [job], f"Jobs der Spannmittel: {[j.Label for j in s.jobs]}")
    h.pruefe(s.seiten.isTabEnabled(1), "„Aufspannung im Job“ ist gesperrt")
    # Zähler links.
    h.pruefe(d.nav.item(0).text().endswith("(2)"), f"Zähler Werkzeuge: {d.nav.item(0).text()!r}")
    h.pruefe(d.nav.item(2).text().endswith("(1)"), f"Zähler Magazine: {d.nav.item(2).text()!r}")
    h.pruefe(d.nav.item(4).text().endswith("(1)"), f"Zähler Maschinen: {d.nav.item(4).text()!r}")

    # Die Prüfung findet den Kugelfräser ohne Schnittwerte und springt zu ihm.
    pruefung = d.seite("diagnose")
    zeile = next(
        (i for i, (_b, _s, ziel) in enumerate(pruefung.befunde) if getattr(ziel, "nummer", 0) == 2),
        None,
    )
    h.pruefe(zeile is not None, f"Kugelfräser ohne Schnittwerte nicht gefunden: {pruefung.befunde}")
    if zeile is not None:
        pruefung.springen(zeile)
        yield 500
        h.pruefe(d._aktuell == "werkzeuge", f"Sprung landet bei {d._aktuell}")
        h.pruefe(
            d.werkzeuge.werkzeug is not None and d.werkzeuge.werkzeug.nummer == 2,
            "der Sprung wählt den Kugelfräser nicht",
        )
        h.bild("8_werkstatt_nach_sprung", d)

    # Kühlung auf „Luft“, „Anwenden“: steht in der Datei.
    h.pruefe(not d.ungespeichert(), "ungespeichert, ohne dass etwas geändert wurde")
    d.bereich_waehlen("magazine")
    yield 500
    kuehlung = d.seite("magazine").tabelle.cellWidget(0, gui_magazine.SPALTE_KUEHLUNG)
    kuehlung.setCurrentIndex(kuehlung.findData("luft"))
    yield 300
    h.pruefe(d.ungespeichert(), "die geänderte Kühlung gilt nicht als ungespeichert")
    h.pruefe(d.speichern(), "„Anwenden“ scheitert")
    h.pruefe(bool(d.status.text()), "keine Rückmeldung nach „Anwenden“")
    gelesen = wz.Bibliothek.laden()
    h.pruefe(
        gelesen.magazine[0].eintraege[0].kuehlung == "luft",
        f"Kühlung in der Datei: {gelesen.magazine[0].eintraege[0].kuehlung!r}",
    )
    h.pruefe(not d.ungespeichert(), "nach „Anwenden“ noch ungespeichert")

    # „Werkzeugverwaltung“ aus der gewohnten Leiste: kein zweites Fenster, die Werkstatt zeigt
    # die Werkzeuge.
    Gui.runCommand("CamAddon_Werkzeugverwaltung")
    yield 600
    zweite = [
        w
        for w in QtGui.QApplication.topLevelWidgets()
        if isinstance(w, gui_werkzeuge.WerkzeugDialog) and w.isVisible()
    ]
    h.pruefe(not zweite, "eine zweite Werkzeugverwaltung neben der Werkstatt")
    h.pruefe(d._aktuell == "werkzeuge", f"die Werkstatt zeigt {d._aktuell} statt der Werkzeuge")

    # Esc auf einer Seite schließt die Werkstatt (nichts ungespeichert: ohne Rückfrage).
    d.seite("werkzeuge").reject()
    yield 500
    h.pruefe(gui_werkstatt.WerkstattDialog.offen is None, "Esc auf der Seite schließt nicht")
    h.pruefe(
        gui_werkzeuge.WerkzeugDialog.offen is None, "die Seite gilt weiter als offenes Fenster"
    )

    # Auf Englisch.
    sprache.setze_sprache("en")
    d = gui_werkstatt.oeffnen("magazine")
    yield 1200
    h.bild("9_workshop_english_magazines", d)
    kopf = _abgeschnitten(d.seite("magazine").tabelle)
    h.pruefe(not kopf, f"englisch: abgeschnittene Köpfe der Magazine: {kopf}")
    knoepfe = [d.knoepfe.button(k).text() for k in (box.Apply, box.Ok, box.Cancel)]
    h.pruefe(knoepfe == ["Apply", "OK", "Cancel"], f"englische Knöpfe der Werkstatt: {knoepfe}")
    d.bereich_waehlen("diagnose")
    yield 600
    h.bild("10_workshop_english_diagnostics", d)
    texte = [d.nav.item(i).text() for i in range(d.nav.count())]
    h.pruefe(
        texte[0].startswith("Tools") and texte[6].startswith("Diagnostics"), f"englisch: {texte}"
    )
    d.reject()
    yield 400
    sprache.setze_sprache("de")
    beta.beta_setzen(False)
    gui_start.beta_umgeschaltet()
    yield 500
    FreeCAD.closeDocument(doc.Name)
    yield 300
