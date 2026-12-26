# Rundgewinde im 4-Achs-Assistenten (W-043; Manuel, 2026-11-21: „erst die rundung 3 tief .. dann
# ... in einzelschritten die rundungen an den oberkanten ... auch mit kugelfräsern ... hinten wird
# dann abgestochen ... 3 mm (einstellbar) drüber“). Welle Ø 40 × 30 mit dem Profil seines
# Probeteils (tests/rundgewinde_teil.py, Steigung 5) an der Beispiel-Drehmaschine (C), Stange Ø 40,
# T1 Kugel Ø 4, T2 Radienfräser R 0,5 – beide radial im VDI-30-Halter. Schritt 2: „Rundgewinde
# fräsen“ erscheint von selbst angehakt, darunter „Rundgewinde: Steigung 5 mm, rechtsgängig …“;
# vorgewählt T1 für die Rundung und „Kanten mit Radienfräser“ T2; die Vorschau sagt „→ Rundung …
# Bahnen in … Stufen, Kanten 2 Bahnen, etwa … min“ und zeigt die Bahnen im Teil (blau, orange).
# Rundum schruppen und schlichten sind aus (die Stange ist so rund wie das Gewinde). Mit „Kugel in
# Einzelschritten“ werden es mehr Kanten-Bahnen. „Anlegen“: „Rundgewinde Rundung T1“ und
# „Rundgewinde Kanten T2“, C dreht in beiden nur in eine Richtung.
#
# Das Teil ist fein zu vernetzen (0,87 Mio. Punkte, vierachs_rohteil.gross): Vermessen und die
# Sicht für „Plan indexiert“ rechnen Nebenrechner – beim Öffnen und bei „Weiter“ steht das Fenster
# keine Sekunde (Manuel, 2026-11-27, an seinem Probeteil 48 s und 26 s: „Warum hältst du an … Da
# zwei Fehler sind ?? Und behebst die nicht?“). Was der Nebenrechner liefert, ist dasselbe, wie es
# das Fenster selbst rechnet (Vermessung und Sicht, Zahl für Zahl). Wer während des Vermessens
# dieselbe Fläche noch einmal anklickt, verliert nichts; ändert sich das Teil dabei, vermisst es
# neu. Eine Eingabe und sofort „Weiter“: Der Klick wartet nicht auf die Nebenrechner (an Manuels
# Teil nahm er sonst 9,8 s lang keine Eingabe an, was pausen.txt nicht sieht) – Schritt 2 kommt,
# wenn sie fertig sind.
import os
import sys
import time

import FreeCAD
import FreeCADGui as Gui
import numpy as np
from PySide import QtCore

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:  # Sprachwahl beim ersten Start
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 500

    import rundgewinde_teil as rt

    from camaddon import beispielmaschine, gui_vierachs
    from camaddon import rundgewinde as rg
    from camaddon import rundgewinde_operation as ro
    from camaddon import werkzeuge as wz

    bibliothek = wz.Bibliothek()
    halter = bibliothek.neuer_halter("vdi30_radial")
    t1 = bibliothek.neues_werkzeug()
    t1.nummer, t1.art, t1.durchmesser, t1.schneiden = 1, wz.KUGELFRAESER, 4.0, 2
    t1.laenge_spindelnase, t1.halter = 100.0, halter.kennung
    t1.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.SCHLICHTEN, ae=0.4, ap=0.5, vc=100, fz=0.03)]
    t2 = bibliothek.neues_werkzeug()
    t2.nummer, t2.art, t2.durchmesser, t2.schneiden = 2, wz.RADIENFRAESER, 3.0, 2
    t2.profilradius, t2.spitzen_d = 0.5, 2.0
    t2.laenge_spindelnase, t2.halter = 100.0, halter.kennung
    t2.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.VERRUNDEN, ae=0.5, ap=0.5, vc=80, fz=0.03)]
    bibliothek.speichern()

    asm, _maschine = beispielmaschine.lade(beispielmaschine.DREHMASCHINE)
    yield from h.warte_auf(lambda: FreeCAD.ActiveDocument is asm.Document)
    yield 300

    doc = FreeCAD.newDocument("Rundgewinde")
    doc.UndoMode = 1
    teil = rt.rundgewinde(doc)
    h.pruefe(teil.Shape.isValid(), "Teil ungültig")
    Gui.activateWorkbench("CAMWorkbench")
    Gui.ActiveDocument.ActiveView.viewIsometric()
    Gui.SendMsgToActiveView("ViewFit")
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, teil.Name, rt.stirn_von(teil))
    yield 500

    from camaddon import nebenrechner as nr

    # Der erste Vermess-Auftrag scheitert im Nebenrechner (ein Teil, das es dort nicht gibt – wie
    # ein Arbeiter, dem der Speicher ausgeht): Das Fenster rechnet NICHT selbst (es stünde so lange),
    # sondern sagt es, mit „Noch einmal“ und „Hier rechnen“ (Manuel, 2026-11-27).
    pool = nr.pool()
    echt = pool.auftrag
    kaputt = []

    def auftrag(modul, funktion, *argumente, **weiter):
        if funktion == "vermesse_im_dokument" and not kaputt:
            kaputt.append(True)
            argumente = (argumente[0], "GibtEsNicht", *argumente[2:])
        return echt(modul, funktion, *argumente, **weiter)

    pool.auftrag = auftrag
    beginn = time.perf_counter()
    h.pause_marke()
    QtCore.QTimer.singleShot(0, lambda: Gui.runCommand("CamAddon_Vierachs"))
    yield from h.warte_auf(lambda: gui_vierachs.VierachsPanel.offen is not None, 30000, 20)
    panel = gui_vierachs.VierachsPanel.offen
    h.pruefe(panel is not None, "kein Fenster")
    if panel is None:
        pool.auftrag = echt
        return
    yield from h.warte_auf(lambda: getattr(panel, "_vermessen_offen", None) is not None, 60000, 20)
    pool.auftrag = echt
    h.pruefe(bool(kaputt), "der Vermess-Auftrag ging nicht über den Pool")
    h.pruefe(
        getattr(panel, "_vermessen_offen", None) is not None
        and panel.job is None
        and "vermessen:nochmal" in panel.urteil.text()
        and "vermessen:hier" in panel.urteil.text(),
        f"gescheitertes Vermessen: {panel.urteil.text()!r}, Job {panel.job}",
    )
    h.pruefe(h.pause_seit_marke() < 1.5, "gescheitert: das Fenster rechnete selbst")
    h.bild("0_gescheitert", panel.form)
    h.pause_marke()
    panel._vermessen_verweis("vermessen:nochmal")
    yield 200

    erster = panel._vermessen_auftrag
    h.pruefe(erster is not None, "das große Teil vermisst kein Nebenrechner")
    # Dieselbe Fläche noch einmal anklicken: Das Vermessen läuft weiter, statt von vorn.
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, teil.Name, rt.stirn_von(teil))
    yield 300
    h.pruefe(
        panel._vermessen_auftrag is erster,
        f"noch einmal angeklickt: {erster} -> {panel._vermessen_auftrag}",
    )
    oeffnen = h.pause_seit_marke()
    # Das Teil ändert sich, während es vermessen wird: Es vermisst die neue Form.
    form_vorher = teil.Shape
    teil.Tip.touch()
    doc.recompute()
    h.pruefe(not form_vorher.isSame(teil.Shape), "Neuberechnen gab dieselbe Form")
    h.pause_marke()  # das Neuberechnen selbst ist das Szenario
    yield from h.warte_auf(lambda: erster is None or erster.erledigt, 120000, 20)
    zweiter = panel._vermessen_auftrag
    h.pruefe(
        panel.job is None and zweiter is not None and zweiter is not erster,
        f"Teil geändert: Job {panel.job}, Auftrag {erster} -> {zweiter}",
    )
    yield from h.warte_auf(lambda: panel.job is not None, 120000, 50)
    h.pruefe(panel.job is not None, "kein Job")
    if panel.job is None:
        return
    vermessen_s = time.perf_counter() - beginn
    h.pruefe(panel.buchstabe() == "C", f"Rundachse {panel.buchstabe()}")
    panel.feld_stange.setText("40")
    yield from h.warte_auf(lambda: not panel._uhr.isActive(), 3000)
    yield from h.warte_auf(lambda: not (panel.einfahren and panel.einfahren.laeuft()), 3000)
    yield from h.warte_auf(lambda: panel.knopf_weiter.isEnabled(), 120000, 50)
    bereit_s = time.perf_counter() - beginn
    oeffnen = max(oeffnen, h.pause_seit_marke())

    # Drehlage tippen und sofort „Weiter“ (noch in der Zeit, in der die Eingabe nachgezogen
    # wird): Der Klick übernimmt sie und wartet auf keinen Nebenrechner.
    pool = nr.pool()
    gewartet = []
    warten_vorher = pool.warten

    def warten(*args, **kwargs):
        gewartet.append(args)
        return warten_vorher(*args, **kwargs)

    drehlage = panel.feld_drehlage.text()
    h.pause_marke()
    panel.feld_drehlage.setText("30")
    pool.warten = warten
    try:
        t = time.perf_counter()
        panel.knopf_weiter.click()
        klick_eingabe = time.perf_counter() - t
    finally:
        del pool.warten
    yield from h.warte_auf(lambda: panel.seite == 2, 60000, 20)
    yield 500
    weiter_eingabe = h.pause_seit_marke()
    h.pruefe(panel.seite == 2, f"Eingabe und Weiter: Seite {panel.seite}")
    h.pruefe(not gewartet, "der Klick auf „Weiter“ wartete auf einen Nebenrechner")
    panel.knopf_zurueck.click()
    panel.feld_drehlage.setText(drehlage)
    yield from h.warte_auf(lambda: not panel._uhr.isActive(), 3000)
    yield from h.warte_auf(lambda: not (panel.einfahren and panel.einfahren.laeuft()), 3000)
    yield from h.warte_auf(lambda: panel.knopf_weiter.isEnabled(), 120000, 50)

    h.pause_marke()
    t = time.perf_counter()
    panel.knopf_weiter.click()  # Weiter
    klick = time.perf_counter() - t
    yield from h.warte_auf(lambda: panel.seite == 2, 30000, 20)
    yield 500
    weiter = h.pause_seit_marke()
    with open(os.path.join(os.environ["CAMADDON_AUSGABE"], "takt.txt"), "w") as datei:
        datei.write(
            f"längste Pause: öffnen {oeffnen:.2f} s, Weiter {weiter:.2f} s (Klick {klick:.2f} s), "
            f"Eingabe und sofort Weiter {weiter_eingabe:.2f} s (Klick {klick_eingabe:.2f} s); "
            f"Job nach {vermessen_s:.1f} s, „Weiter“ frei nach {bereit_s:.1f} s\n"
        )
    h.pruefe(panel.seite == 2, f"Seite {panel.seite}")
    # Bis 0.391.0 stand es 4,3 s beim Öffnen und 2,7 s bei „Weiter“; Schritt 2 selbst füllt sich
    # in 0,4–0,8 s (Werkzeuge, Entgraten) – die Grenze lässt dem Spiel eines vollen Rechners.
    # pausen.txt sieht ein Warten nicht, das zeichnet, aber keine Eingabe annimmt: auch die
    # Dauer des Klicks selbst.
    h.pruefe(
        max(oeffnen, weiter, weiter_eingabe, klick, klick_eingabe) < 1.5,
        f"stand {oeffnen:.2f} / {weiter:.2f} / {weiter_eingabe:.2f} s, "
        f"Klick {klick:.2f} / {klick_eingabe:.2f} s",
    )
    # Was die Nebenrechner lieferten, ist, was das Fenster selbst rechnet.
    from camaddon import vierachs_achsen as va
    from camaddon import vierachs_flaechen as vf
    from camaddon import vierachs_rohteil as vr

    achse = panel.achse()
    h.pruefe(
        {name for name, _s in panel._vorab_da} == {"sicht", "kanten"},
        f"vom Nebenrechner kam nur {sorted(name for name, _s in panel._vorab_da)}",
    )
    from camaddon import vierachs_entgratbahn as ve

    kanten_hier = ve.kanten_rechnen(
        vr.modell(panel.job).Shape, achse.laengs, va.radial(achse), [], ve.VORSCHAU_SCHRITT
    )
    kanten_dort = panel._entgrat_kanten()
    h.pruefe(
        len(kanten_hier) == len(kanten_dort)
        and all(
            (k.name, k.flaechen, k.laenge, k.knick, k.fahrt, k.material, k.punkte.tobytes())
            == (d.name, d.flaechen, d.laenge, d.knick, d.fahrt, d.material, d.punkte.tobytes())
            for k, d in zip(kanten_hier, kanten_dort, strict=False)
        ),
        "Außenkanten anders als im Fenster gerechnet",
    )
    selbst = vf.sicht(
        vf._vernetze(vr.modell(panel.job).Shape, vf.vh.TOLERANZ),
        achse.laengs,
        va.radial(achse),
        panel._sicht().a,
        panel._sicht().phi,
    )
    for feld in ("a", "phi", "flaeche", "r", "zuerst", "eintritt", "austritt"):
        h.pruefe(
            np.asarray(getattr(selbst, feld)).tobytes()
            == np.asarray(getattr(panel._sicht(), feld)).tobytes(),
            f"Sicht {feld} anders als im Fenster gerechnet",
        )
    vr._VERMESSEN.clear()
    vr._FELD.clear()
    form = panel.teil.Shape
    hier = vr.vermesse(form, form.getElement(panel.flaeche), panel._nahe, panel.umgedreht)
    h.pruefe(
        vr.vermessung_als_daten(hier) == vr.vermessung_als_daten(panel.vermessung),
        "Vermessung anders als im Fenster gerechnet",
    )
    job = panel.job
    for kasten in (panel.mit_plan, panel.mit_entgraten):
        if kasten.isChecked():
            kasten.setChecked(False)
    block = panel.rundgewinde
    # Das Gewinde kennt der Block schon vom ersten Mal in Schritt 2 (Drehlage 30): warten, bis
    # auch die Vorschau rundum da ist, die Schruppen und Schlichten abwählt.
    yield from h.warte_auf(lambda: not panel.rechnet_noch(), 240000, 50)
    yield from h.warte_auf(lambda: block.gewinde is not None, 240000)
    g = block.gewinde
    h.pruefe(g is not None and abs(g.steigung - 5.0) < 0.001, f"Gewinde: {g}")
    h.pruefe(block.haken.isVisible() and block.an(), "„Rundgewinde fräsen“ nicht angehakt")
    grund = block.grund.text()
    h.pruefe(grund.startswith("Rundgewinde: Steigung 5 mm, rechtsgängig, 3 mm tief"), f"{grund!r}")
    h.pruefe(not panel.mit_schruppen.isChecked(), "Rundum schruppen an (Stange = Gewinde)")
    h.pruefe(not panel.mit_schlichten.isChecked(), "Rundum schlichten an (Stange = Gewinde)")
    h.pruefe(block.kugel() is not None and block.kugel().nummer == 1, "Rundung nicht mit T1")
    h.pruefe(block.weg() == rg.RADIENFRAESER, f"Weg {block.weg()}")
    h.pruefe(
        block.radienfraeser() is not None and block.radienfraeser().nummer == 2,
        "Kanten nicht mit T2",
    )
    yield from h.warte_auf(lambda: block.ergebnis is not None, 120000)
    text = block.ergebnis_text.text()
    print("Radienfräser:", text)
    e = block.ergebnis
    h.pruefe(e is not None and not e.satz and e.kanten is not None, f"Vorschau: {e and e.satz}")
    h.pruefe(
        text.startswith("→ Rundung ") and "Kanten 2 Bahnen, etwa" in text, f"Ergebnis: {text!r}"
    )
    h.pruefe(block.gelb.isHidden(), f"gelb: {block.gelb.text()!r}")
    # Hinten: der Überlauf zum Abstechen, der Halter und der Abstand zum Futter.
    ausspannen = panel.ausspannen.toolTip()
    h.pruefe(
        "Überlauf 5,0 + Halter über die Werkzeugachse" in ausspannen,
        f"Ausspannen: {ausspannen!r}",
    )
    h.pruefe(not panel.hinweis_bearbeitung.text(), f"rot: {panel.hinweis_bearbeitung.text()!r}")
    if e is not None and not e.satz:
        print(
            f"Rest Grund {e.rest_grund:.4f}, Kanten {e.rest_kanten:.4f}, "
            f"Eindringen {e.eindringen:.4f}"
        )
        h.pruefe(e.eindringen < 0.005, f"Eindringen {e.eindringen}")
    h.bild("1_radienfraeser", panel.form)
    h.bild("2_im_teil")

    # Die Kanten mit der Kugel in Einzelschritten.
    block.wahl_weg.setCurrentIndex(block.wahl_weg.findData(rg.KUGEL))
    yield 300
    h.pruefe(block.wahl_radien.isHidden(), "Radienfräser-Wahl bei der Kugel zu sehen")
    yield from h.warte_auf(lambda: block.ergebnis is not None, 120000)
    text_k = block.ergebnis_text.text()
    print("Kugel:", text_k)
    e = block.ergebnis
    h.pruefe(e is not None and e.kanten is not None and e.kanten.wendel_bahnen >= 2, f"{text_k!r}")
    h.bild("3_kugel", panel.form)

    block.wahl_weg.setCurrentIndex(block.wahl_weg.findData(rg.RADIENFRAESER))
    yield 300
    yield from h.warte_auf(lambda: block.ergebnis is not None, 120000)
    yield from h.warte_auf(lambda: panel.knopf_fertig.isEnabled(), 30000)
    panel.knopf_fertig.click()  # Anlegen
    yield 3000
    h.pruefe(gui_vierachs.VierachsPanel.offen is None, "Fenster nach „Anlegen“ offen")
    # Nach dem Schließen rechnet nichts mehr für das Fenster (das Erkennen der Wendel lief weiter
    # und bestellte Hüllflächen).
    reste = [
        str(a)
        for a in list(pool._laufend.values()) + list(pool._warteschlange)
        if a.modul.startswith(("vierachs", "rundgewinde"))  # nicht: Werkzeugkiste vorbereiten
    ]
    h.pruefe(not reste, f"nach dem Schließen rechnet noch: {reste}")
    ops = [o for o in job.Operations.Group if ro.ist_rundgewinde(o)]
    namen = [o.Label for o in ops]
    h.pruefe(namen == ["Rundgewinde Rundung T1", "Rundgewinde Kanten T2"], f"Operationen: {namen}")
    for op in ops:
        # Die Bahn zum Vergleichen zwischen zwei Ständen (Ergebnisse unverändert).
        with open(
            os.path.join(os.environ["CAMADDON_AUSGABE"], op.Label.replace(" ", "_") + ".gcode"),
            "w",
        ) as datei:
            datei.write(op.Path.toGCode())
        befehle = op.Path.Commands
        rund = [b.Parameters["C"] for b in befehle if "C" in b.Parameters]
        schritte_c = [b - a for a, b in zip(rund, rund[1:], strict=False) if abs(b - a) > 1e-6]
        h.pruefe(
            len(befehle) > 50
            and schritte_c
            and (all(s > 0 for s in schritte_c) or all(s < 0 for s in schritte_c)),
            f"{op.Label}: {len(befehle)} Befehle, C dreht zurück",
        )
    h.bild("4_angelegt")
