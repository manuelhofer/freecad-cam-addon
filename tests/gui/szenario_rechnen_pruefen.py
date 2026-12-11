# „Rechnen prüfen …“ (P-2026-12-11-06): Der Menüeintrag öffnet das Fenster, es misst im
# Hintergrund – das Fenster von FreeCAD bleibt dabei bedienbar – und zeigt den Bericht: System,
# FreeCADCmd, Nebenrechner (Start, Durchsatz mit warten() und mit Rückruf), Rechenkern. „Kopieren“
# legt ihn als Text in die Zwischenablage. Rechnet nur ein Kern, weil FreeCADCmd fehlt, steht das
# gelb im Bericht, und neben „rechnet …“ in den Assistenten steht ein Satz mit dem Verweis
# „Rechnen prüfen …“.
import FreeCADGui
from PySide import QtCore, QtGui


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 300

    from camaddon import gui_rechnen_pruefen as grp
    from camaddon import gui_rechnet, rechnen_pruefen
    from camaddon import nebenrechner as nr

    FreeCADGui.activateWorkbench("CAMWorkbench")
    yield 2500
    befehl = FreeCADGui.Command.get("CamAddon_RechnenPruefen")
    h.pruefe(befehl is not None, "der Befehl „Rechnen prüfen“ ist nicht angemeldet")
    aktion = befehl.getAction()[0]
    h.pruefe(aktion.text() == "Rechnen prüfen …", f"Menütext: {aktion.text()!r}")
    h.pruefe("Nebenrechner" in aktion.toolTip(), f"Tooltip: {aktion.toolTip()!r}")
    leiste = next(
        t
        for t in FreeCADGui.getMainWindow().findChildren(QtGui.QToolBar)
        if t.windowTitle() == "CAM-Addon" and t.isVisible()
    )
    h.pruefe(
        "Rechnen prüfen …" not in [a.text() for a in leiste.actions()],
        "„Rechnen prüfen“ steht in der Werkzeugleiste – es gehört nur ins Menü",
    )

    # Während gemessen wird, kommt dieses Szenario nicht dran (es läuft erst weiter, wenn das
    # Fenster wieder ruht) – das Bild mittendrin nimmt deshalb eine Uhr, die auch dann tickt.
    mittendrin = {}

    def mitten_im_messen():
        offen = grp.Fenster.offen
        if offen is None:
            return
        mittendrin.update(
            laeuft=offen.laeuft, nochmal=offen.nochmal.isEnabled(), stand=offen.stand.text()
        )
        h.bild("1_misst", offen)
        mittendrin["zweites"] = grp.oeffnen() is not offen  # kein zweites Fenster

    h.pause_marke()
    QtCore.QTimer.singleShot(1200, mitten_im_messen)
    QtCore.QTimer.singleShot(0, lambda: FreeCADGui.runCommand("CamAddon_RechnenPruefen"))
    yield from h.warte_auf(lambda: grp.Fenster.offen is not None)
    fenster = grp.Fenster.offen
    h.pruefe(fenster is not None and fenster.isVisible(), "das Fenster öffnet sich nicht")
    if fenster is None:
        return
    yield from h.warte_auf(lambda: bool(mittendrin))
    h.pruefe(
        mittendrin.get("laeuft")
        and not mittendrin.get("nochmal")
        and mittendrin.get("stand", "").startswith("misst …")
        and not mittendrin.get("zweites"),
        f"mitten im Messen: {mittendrin}",
    )
    yield from h.warte_auf(lambda: not fenster.laeuft, hoechstens_ms=240000)
    h.pruefe(not fenster.laeuft, "die Messung wird nicht fertig")
    pause = h.pause_seit_marke()
    h.pruefe(pause < 1.0, f"das Fenster stand beim Messen {pause:.2f} s")
    print(f"längste Pause des Fensters beim Messen: {pause:.2f} s")
    yield 200
    h.bild("2_fertig", fenster)
    text = fenster.text.toPlainText()
    print(text)
    anfaenge = [
        "System:", "FreeCADCmd:", "Nebenrechner:", "Start:", "Durchsatz, gewartet:",
        "Durchsatz, mit Rückruf", "Rechenkern:", "Rechenkern antwortet",
        "Rechenkern, kleiner Aufruf", "Rechenkern, große Rechnung",
    ]  # fmt: skip
    h.pruefe(
        [z.text.split(" ")[0] for z in fenster.zeilen] == [a.split(" ")[0] for a in anfaenge]
        and all(z.text.startswith(a) for z, a in zip(fenster.zeilen, anfaenge, strict=False)),
        f"Zeilen des Berichts: {[z.text[:30] for z in fenster.zeilen]}",
    )
    start = fenster.zeilen[3].text if len(fenster.zeilen) > 3 else ""
    h.pruefe(
        "Nebenrechnern laufen; der erste nach" in start and not start.startswith("Start: 0 "),
        f"Start: {start!r}",
    )
    # Auf dem Prüfrechner stimmt alles – bis auf die Zahl der Nebenrechner, die der Speicherdeckel
    # der Prüfung begrenzt (das Urteil dazu darf dastehen).
    urteile = [z for z in fenster.zeilen if z.urteil and not z.text.startswith("Nebenrechner:")]
    h.pruefe(not urteile, f"Urteile: {[(z.text, z.urteil) for z in urteile]}")
    h.pruefe(
        fenster.stand.text().startswith("Fertig") and fenster.nochmal.isEnabled(),
        f"Stand am Ende: {fenster.stand.text()!r}",
    )
    fenster.kopieren.click()
    kopiert = QtGui.QApplication.clipboard().text()
    h.pruefe(
        kopiert == rechnen_pruefen.bericht(fenster.zeilen)
        and kopiert.startswith("=== CAM-Addon: Rechnen prüfen ===")
        and "Rechenkern, große Rechnung" in kopiert,
        f"Zwischenablage: {kopiert[:80]!r}",
    )
    h.pruefe(fenster.kopieren.text() == "Kopiert ✓", f"Knopf: {fenster.kopieren.text()!r}")

    # FreeCADCmd fehlt: „Noch einmal“ sagt es gelb, und danach wird nichts von den Nebenrechnern
    # gemessen; der Rechenkern schon.
    echt = nr.freecadcmd_pfad
    pool = nr.pool()
    echtes_cmd = pool._freecadcmd
    nr.freecadcmd_pfad = lambda: None
    pool._freecadcmd = None
    try:
        QtCore.QTimer.singleShot(0, fenster.nochmal.click)
        yield 300
        yield from h.warte_auf(lambda: not fenster.laeuft, hoechstens_ms=120000)
        yield 200
        h.bild("3_freecadcmd_fehlt", fenster)
        h.pruefe(
            len(fenster.zeilen) > 2
            and fenster.zeilen[1].text == "FreeCADCmd: nicht gefunden"
            and "auf einem Kern" in fenster.zeilen[1].urteil
            and fenster.zeilen[2].text.startswith("Rechenkern:")
            and "gelb markiert" in fenster.stand.text(),
            f"ohne FreeCADCmd: {[z.text[:40] for z in fenster.zeilen]}, {fenster.stand.text()!r}",
        )
        fenster.close()
        yield 200
        h.pruefe(grp.Fenster.offen is None, "nach dem Schließen gilt das Fenster noch als offen")

        # Neben „rechnet …“ (gui_rechnet): der Satz mit dem Verweis – ein Klick öffnet das Fenster.
        kasten = QtGui.QWidget()
        kasten.setWindowTitle("rechnet …")
        etikett = QtGui.QLabel()
        QtGui.QVBoxLayout(kasten).addWidget(etikett)
        kasten.resize(520, 50)
        kasten.show()
        anzeige = gui_rechnet.Anzeige(etikett, lambda: True)
        yield 800
        h.bild("4_rechnet_ein_kern", kasten)
        h.pruefe(
            anzeige.zu_sehen
            and "nur auf einem Kern: FreeCADCmd fehlt." in etikett.text()
            and "<a href='pruefen'>Rechnen prüfen …</a>" in etikett.text(),
            f"„rechnet …“ ohne Nebenrechner: {etikett.text()!r}",
        )
        etikett.linkActivated.emit("pruefen")
        yield 300
        h.pruefe(grp.Fenster.offen is not None, "der Verweis öffnet „Rechnen prüfen“ nicht")
    finally:
        nr.freecadcmd_pfad = echt
        pool._freecadcmd = echtes_cmd
    yield from h.warte_auf(
        lambda: grp.Fenster.offen is None or not grp.Fenster.offen.laeuft, hoechstens_ms=120000
    )
    if grp.Fenster.offen is not None:
        grp.Fenster.offen.close()
    # Mit Nebenrechnern steht hinter „rechnet …“ nichts davon.
    yield 300
    h.pruefe("Kern" not in etikett.text(), f"mit Nebenrechnern: {etikett.text()!r}")
    anzeige.ende()
    kasten.close()
