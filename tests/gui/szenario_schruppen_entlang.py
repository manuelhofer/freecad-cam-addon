# 3D-Schruppen „Entlang“ so, wie der Bediener es wählt (seit 0.460.0 nur die Bahnrechnung geprüft):
# Manuels „testteil schräge“ mit dem Schaftfräser Ø 12 im Assistenten – im Schritt 3 die Auswahl
# „Strategie“ des 3D-Schruppens: „Automatisch“ nimmt „Entlang“ und sagt es darunter; „Räumen“,
# „Kontur“, „Entlang“ auf Wahl; am 5 mm breiteren Rohteil steht die Ablehnung von „Entlang“ rot im
# Schritt, die Automatik rechnet dort still wie bisher (Bilder 0_…). Dann anlegen, das
# kompakte Fenster der Operation „3D-Schruppen“ öffnen (Beta), im echten Auswahlfeld „Strategie“
# „Entlang“ wählen, OK. Geprüft: Bahn ohne Fehlersatz; gerade Zeilen längs X, je Flanke in einer
# Richtung (keine Ringe in Höhenlagen); im Prüfstand kein Abtrag im Eilgang oder Schnellvorschub,
# kein Schnitt ins Teil; die Wahl übersteht Speichern und Wiederöffnen; zurück auf „Automatisch“
# rechnet dieselbe Bahn wie vorher. Dann die Ablehnung: an einer Kuppel (keine durchlaufende
# Richtung) muss der Grund im Fenster stehen, das Fenster offen und die Bahn die alte bleiben.
# Im kompakten Fenster steht bei „Entlang“ nicht, was dort nichts an der Bahn ändert (Zwischenlagen,
# Raster …); eine graue Zeile nennt es, bei „Räumen“ sind die Zeilen wieder da. Zuletzt die anderen
# Ablehnungen im Fenster, deutsch und englisch: die Kehle zwischen zwei Firsten (M-Profil) und die
# V-Nut ohne freien Rohteilrand – der rote Satz ganz zu lesen, das Fenster offen.
# Bilder: 1_feld_vorher, 1_tooltip, 2_auswahl_offen, 2_feld_entlang(_im_fenster), 2_feld_raeumen,
# 3_bahn_entlang(_gross), 3_bahn_oben/_vorn/_seite, 4_nach_oeffnen, 5_ablehnung(_im_fenster),
# 6_kehle_de/_en, 6_rand_de/_en (je auch _im_fenster), 7_groessere_schrift; bahn_entlang.txt.
# ZEITLIMIT: 1500
import os
import tempfile

import FreeCAD
import FreeCADGui as Gui

NEUES_FENSTER = True


def _punkte(befehle, vorschub, eintauchen):
    """Die Path-Befehle der Operation als Bahnpunkte (bahn.Punkt) für den Prüfstand: G0 im
    Eilgang, G1 mit dem Anteil seines F am Vorschub (mehr als 1: Schnellvorschub im Freien)."""
    from camaddon import bahn as bn

    punkte = []
    x = y = z = None
    for b in befehle:
        if b.Name not in ("G0", "G1", "G2", "G3"):
            continue
        p = b.Parameters
        nx, ny, nz = p.get("X", x), p.get("Y", y), p.get("Z", z)
        if nx is None or ny is None or nz is None:
            x, y, z = nx, ny, nz
            continue
        if b.Name == "G0":
            punkte.append(bn.Punkt(True, nx, ny, nz))
        else:
            f = float(p.get("F", 0.0)) * 60.0
            taucht = eintauchen > 0 and abs(f - eintauchen) < 1e-6 < abs(vorschub - eintauchen)
            anteil = 1.0 if taucht or f <= 0 else f / vorschub
            bogen = None
            if b.Name in ("G2", "G3"):
                bogen = (x + p.get("I", 0.0), y + p.get("J", 0.0), b.Name == "G2")
            punkte.append(
                bn.Punkt(False, nx, ny, nz, eintauchen=taucht, bogen=bogen, anteil=anteil)
            )
        x, y, z = nx, ny, nz
    return punkte


def _zeilen(punkte):
    """Was die Bahn im Vorschub fährt: (lange Zeilen längs X als (y, z am Anfang, z am Ende, Richtung), ihr Anteil am
    Schnittweg, Schnittweg quer zu X in mm) – ohne Eilgang und Schnellvorschub."""
    import math

    lang = []
    weg = laengs = quer = 0.0
    for von, nach in zip(punkte, punkte[1:], strict=False):
        if nach.eilgang or nach.anteil > 1.0 + 1e-9:
            continue
        dx, dy, dz = nach.x - von.x, nach.y - von.y, nach.z - von.z
        strecke = math.sqrt(dx * dx + dy * dy + dz * dz)
        weg += strecke
        if abs(dx) >= 30.0 and abs(dy) < 1e-3:
            laengs += strecke
            lang.append((round(nach.y, 3), round(von.z, 3), round(nach.z, 3), 1 if dx > 0 else -1))
        elif abs(dy) > 1e-3 and abs(dx) < 1e-3:
            quer += strecke
    return lang, (laengs / weg if weg > 0 else 0.0), quer


def _gleich(a, b):
    """Dieselbe Bahn? Satz für Satz derselbe Befehl, die Werte auf 0,002 gleich (die Datei
    speichert gerundet)."""
    return len(a) == len(b) and all(
        na == nb and len(wa) == len(wb) and all(
            ka == kb and abs(va - vb) <= 2e-3 for (ka, va), (kb, vb) in zip(wa, wb, strict=True)
        )
        for (na, wa), (nb, wb) in zip(a, b, strict=True)
    )  # fmt: skip


def _kurz(befehle):
    """Die Bahn zum Vergleichen: Name und gerundete Werte je Satz."""
    return [(b.Name, tuple(sorted((k, round(float(v), 3)) for k, v in b.Parameters.items())))
            for b in befehle]  # fmt: skip


def _fehlersatz(op):
    """Der Satz, den die Operation statt einer Bahn schreibt (ein Kommentar allein) – sonst ''."""
    befehle = list(op.Path.Commands)
    fahrten = [b for b in befehle if b.Name in ("G0", "G1", "G2", "G3")]
    if fahrten:
        return ""
    return " ".join(b.Name for b in befehle) or "(leer)"


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 500

    import Part
    import Path.Main.Job as PathJob
    from PySide import QtCore, QtGui

    import camaddon
    from camaddon import gui_bearbeitung, gui_start
    from camaddon import gui_bearbeitung_beta as beta
    from camaddon import gui_operation_panel as gop
    from camaddon import gui_vierachs_operation as gvo
    from camaddon import job_schnittwerte as js
    from camaddon import planfraesen as pf
    from camaddon import pruefstand as ps
    from camaddon import schruppen3d as s3
    from camaddon import vierachs_schlichten as vs
    from camaddon import werkzeuge as wz

    aus = os.environ["CAMADDON_AUSGABE"]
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
    h.pruefe(panel is not None and panel.job is not None, "der Assistent öffnet nicht")
    if panel is None or panel.job is None:
        return
    job = panel.job
    panel.knopf_rohteil_masse.setChecked(True)
    yield 300
    for feld, wert in (("x", "100"), ("y", "15"), ("z", "40"), ("aufmass", "0")):
        if feld in panel.felder_masse:
            panel.felder_masse[feld].setText(wert)
            panel.felder_masse[feld].editingFinished.emit()
    yield 1500
    panel.knopf_alles.click()
    yield 1500

    def gerechnet():
        return not panel.vorschau_laeuft() and all(
            b.vorschau is not None or not b.aktiv() or b.gerechnet for b in panel.bloecke
        )

    yield from h.warte_auf(gerechnet, 400000)
    yield 2000

    # --- Der Assistent, Schritt 3: die Auswahl „Strategie“ beim 3D-Schruppen -------------------
    from camaddon import raeumen_bahn as rb
    from camaddon import schruppen3d_bahn as r3b

    block = panel.schruppen3d
    h.pruefe(block.aktiv(), "im Assistenten steht kein 3D-Schruppen an")
    wahl_a = getattr(block, "wahl_strategie", None)
    h.pruefe(wahl_a is not None, "der Block „3D-Schruppen“ hat keine Auswahl „Strategie“")
    if wahl_a is None:
        return
    h.pruefe(
        not any(hasattr(b, "wahl_strategie") for b in panel.bloecke if b is not block),
        "die Auswahl „Strategie“ steht auch an anderen Blöcken",
    )
    # Der Schritt „Schruppen“ (das Fenster mit den Schritten): die Auswahl steht in der Karte.
    panel.seite_zeigen(beta.ERSTER_ABSCHNITT + beta.SCHRUPPEN)
    yield 600
    wahl_k = getattr(block, "strategie_karte", None)
    satz_k = getattr(block, "strategie_satz_karte", None)
    h.pruefe(wahl_k is not None and satz_k is not None, "keine Auswahl in der Karte des Blocks")
    if wahl_k is None or satz_k is None:
        return
    karte = panel._beta_karten["schruppen3d"][0]

    def sichtbar_machen(teil_):
        eltern = teil_.parentWidget()
        while eltern is not None and not isinstance(eltern, QtGui.QScrollArea):
            eltern = eltern.parentWidget()
        if eltern is not None:
            eltern.ensureWidgetVisible(karte, 0, 0)
            eltern.ensureWidgetVisible(teil_, 0, 60)

    def variante():
        return getattr(block.vorschau, "variante", None)

    def waehlen(wert):
        # Wie der Bediener: in der Liste der Karte anklicken.
        nummer_ = wahl_k.findData(wert)
        wahl_k.setCurrentIndex(nummer_)
        wahl_k.activated.emit(nummer_)
        yield 800
        yield from h.warte_auf(gerechnet, 400000)
        yield 800

    sichtbar_machen(wahl_k)
    yield 300
    namen_a = [wahl_a.itemText(i) for i in range(wahl_a.count())]
    tipps_a = [wahl_a.itemData(i, QtCore.Qt.ToolTipRole) for i in range(wahl_a.count())]
    print("SE assistent auswahl", namen_a, [wahl_a.itemData(i) for i in range(wahl_a.count())],
          "gewaehlt", wahl_a.currentData(), flush=True)  # fmt: skip
    print("SE assistent saetze", tipps_a, flush=True)
    print("SE assistent automatik", variante(), getattr(block.vorschau, "zeiten", None),
          repr(block.strategie_satz.text()), repr(block.ergebnis.text()),
          repr(block.hinweis.text()), flush=True)  # fmt: skip
    h.pruefe(
        [wahl_a.itemData(i) for i in range(wahl_a.count())]
        == ["Automatisch", "Entlang", "Raeumen", "Kontur"],
        f"die Auswahl im Assistenten: {namen_a}",
    )
    h.pruefe(all(tipps_a), f"ein Weg ohne Satz, was er tut: {tipps_a}")
    h.pruefe(wahl_a.currentData() == "Automatisch", f"vorbelegt ist {wahl_a.currentText()!r}")
    h.pruefe(
        wahl_k.isVisible() and satz_k.isVisible() and wahl_k.currentData() == "Automatisch",
        "die Auswahl „Strategie“ oder die Zeile darunter ist im Schritt nicht zu sehen",
    )
    h.pruefe(
        not wahl_a.isVisible() and not block.strategie_satz.isVisible(),
        "die Auswahl steht doppelt da (Karte und Werte)",
    )
    h.pruefe(satz_k.text() == block.strategie_satz.text(), f"Karte: {satz_k.text()!r}")
    h.pruefe(variante() == r3b.ENTLANG, f"die Automatik nimmt im Assistenten {variante()!r}")
    h.pruefe(not block.hinweis.text(), f"Automatik mit rotem Satz: {block.hinweis.text()!r}")
    satz_auto = block.strategie_satz.text()
    h.pruefe(
        satz_auto.startswith("Automatisch: Entlang") and "min" in satz_auto,
        f"unter der Auswahl steht nicht, was die Automatik nahm: {satz_auto!r}",
    )
    h.pruefe("Zeilen" in block.ergebnis.text(), f"Ergebniszeile: {block.ergebnis.text()!r}")
    # Passt der längste Eintrag ins geschlossene Feld?
    option_a = QtGui.QStyleOptionComboBox()
    wahl_k.initStyleOption(option_a)
    platz_a = (
        wahl_k.style()
        .subControlRect(
            QtGui.QStyle.CC_ComboBox, option_a, QtGui.QStyle.SC_ComboBoxEditField, wahl_k
        )
        .width()
    )
    breit_a = max(wahl_k.fontMetrics().horizontalAdvance(t) for t in namen_a)
    print("SE assistent feld", breit_a, "px in", platz_a, "px; Zeile darunter",
          satz_k.width(), "x", satz_k.height(), "Karte", karte.width(), "x", karte.height(),
          flush=True)  # fmt: skip
    h.pruefe(breit_a <= platz_a, f"ein Eintrag ist im Feld abgeschnitten: {breit_a} > {platz_a}")
    h.bild("0_assistent_automatik", panel.form)
    h.bild("0_block_automatik", karte)
    block.knopf_vorschau.click()  # „Vorschau“: die Bahn des Blocks im 3D
    yield 800
    h.bild("0_assistent_automatik_im_fenster")
    wahl_k.showPopup()
    yield 600
    wahl_k.view().window().grab().save(os.path.join(aus, "0_assistent_auswahl_offen.png"))
    h.bild("0_assistent_auswahl_im_fenster")
    wahl_k.hidePopup()
    yield 300
    # „Räumen“: eine Räum-Bahn (Lagen und Ringe), der Satz dazu darunter.
    yield from waehlen("Raeumen")
    print("SE assistent raeumen", variante(), repr(block.strategie_satz.text()),
          repr(block.ergebnis.text()), repr(block.hinweis.text()), flush=True)  # fmt: skip
    h.pruefe(variante() in rb.VARIANTEN, f"Auswahl „Räumen“ rechnet {variante()!r}")
    h.pruefe(
        "Lagen" in block.strategie_satz.text(), f"Satz zu Räumen: {block.strategie_satz.text()!r}"
    )
    sichtbar_machen(wahl_k)
    h.bild("0_block_raeumen", karte)
    if not block.knopf_vorschau.isChecked():
        block.knopf_vorschau.click()
    yield 800
    h.bild("0_assistent_raeumen_im_fenster")
    # „Kontur“ und „Entlang“ auf Wahl.
    yield from waehlen("Kontur")
    print("SE assistent kontur", variante(), repr(block.ergebnis.text()), flush=True)
    h.pruefe(variante() == r3b.KONTUR, f"Auswahl „Kontur“ rechnet {variante()!r}")
    yield from waehlen("Entlang")
    print("SE assistent entlang", variante(), repr(block.strategie_satz.text()), flush=True)
    h.pruefe(variante() == r3b.ENTLANG, f"Auswahl „Entlang“ rechnet {variante()!r}")
    # Die Ablehnung: Rohteil seitlich 5 mm breiter – „Entlang“ auf Wahl geht nicht; der Satz
    # steht rot im Schritt. Die Automatik rechnet dort still wie bisher.
    panel.felder_masse["y"].setText("25")
    panel.felder_masse["y"].editingFinished.emit()
    yield 1500
    yield from h.warte_auf(gerechnet, 400000)
    yield 800
    grund_a = block.hinweis.text()
    print("SE assistent ablehnung", repr(grund_a), "sichtbar", block.hinweis.isVisible(),
          "Bahn", variante(), "Rohteil", pf.rohteil_von_oben(job), flush=True)  # fmt: skip
    h.pruefe(
        "geht hier nicht" in grund_a and block.hinweis.isVisible(),
        f"die Ablehnung von „Entlang“ steht nicht im Schritt: {grund_a!r}",
    )
    h.pruefe(block.vorschau is None, "trotz Ablehnung eine Bahn")
    sichtbar_machen(block.hinweis)
    yield 300
    h.bild("0_assistent_ablehnung", panel.form)
    h.bild("0_block_ablehnung", karte)
    h.bild("0_assistent_ablehnung_im_fenster")
    yield from waehlen("Automatisch")
    print("SE assistent automatik breit", variante(), repr(block.strategie_satz.text()),
          repr(block.hinweis.text()), flush=True)  # fmt: skip
    h.pruefe(
        block.vorschau is not None and variante() != r3b.ENTLANG and not block.hinweis.text(),
        f"Automatik am breiten Rohteil: {variante()!r}, {block.hinweis.text()!r}",
    )
    h.bild("0_block_automatik_breit", karte)
    # Zurück: das Rohteil wie vorher, „Automatisch“ nimmt wieder „Entlang“.
    panel.felder_masse["y"].setText("15")
    panel.felder_masse["y"].editingFinished.emit()
    yield 1500
    yield from h.warte_auf(gerechnet, 400000)
    yield 800
    print("SE assistent zurueck", variante(), repr(block.strategie_satz.text()),
          "Rohteil", pf.rohteil_von_oben(job), flush=True)  # fmt: skip
    h.pruefe(
        variante() == r3b.ENTLANG and block.strategie_satz.text().startswith("Automatisch: Entl"),
        f"zurück auf „Automatisch“: {variante()!r}, {block.strategie_satz.text()!r}",
    )
    if block.knopf_vorschau.isChecked():
        block.knopf_vorschau.click()
    yield 300
    panel.seite_zeigen(beta.UEBERSICHT)  # wieder zur Übersicht: von dort wird angelegt
    yield 1500
    yield from h.warte_auf(gerechnet, 400000)
    yield 1000
    ok = panel.accept()
    print("SE anlegen", ok, flush=True)
    yield 3000
    yield from h.warte_auf(lambda: not doc.isTouched(), 300000)
    fenster = beta.FertigFenster.offen
    if fenster is not None:
        yield from h.warte_auf(lambda: fenster.fertig, 120000)
        fenster.close()
    yield 500
    ops = list(job.Operations.Group)
    print("SE ops", [(o.Label, len(o.Path.Commands)) for o in ops], flush=True)
    schruppen = [o for o in ops if isinstance(getattr(o, "Proxy", None), s3.Schruppen3D)]
    h.pruefe(len(schruppen) == 1, f"3D-Schruppen im Job: {[o.Label for o in schruppen]}")
    if not schruppen:
        return
    op = schruppen[0]
    name = op.Name
    davor = ops[: ops.index(op)]
    print("SE davor", [o.Label for o in davor], "Strategie", op.Strategie,
          "Flaechen", list(op.Flaechen), "ae", float(op.Zeilenabstand),
          "ap", float(op.Zustellung), flush=True)  # fmt: skip
    h.pruefe(str(op.Strategie) == "Automatisch", f"neu angelegt: Strategie {op.Strategie}")
    h.pruefe(not _fehlersatz(op), f"Automatik: keine Bahn, sondern {_fehlersatz(op)!r}")
    automatik = _kurz(op.Path.Commands)

    def messen(o):
        tc = o.ToolController
        vf, vz = float(tc.HorizFeed.Value) * 60.0, float(tc.VertFeed.Value) * 60.0
        x0, x1, y0, y1, oben = pf.rohteil_von_oben(job)
        punkte = _punkte(o.Path.Commands, vf, vz)
        vorher = [
            ps.Bahnlauf(_punkte(d.Path.Commands, vf, vz), vf, vz)
            for d in davor
            if d.ToolController is tc and len(d.Path.Commands) > 2
        ]
        form = vs.form_des_controllers(tc)
        k = ps.messen(
            [ps.Bahnlauf(punkte, vf, vz)],
            vs._teil(job.Model.Group),
            (x0, x1, y0, y1),
            oben,
            form,
            float(o.Zeilenabstand),
            float(o.Zustellung),
            vorher=vorher,
        )
        return punkte, k, (y0 + y1) / 2, oben

    p_auto, k_auto, mitte, oben = messen(op)
    z_auto = _zeilen(p_auto)
    print("SE automatik", len(automatik), "Saetze", ascii(ps.zeile(k_auto)), flush=True)
    print("SE automatik zeilen", len(z_auto[0]), "laengs", round(z_auto[1], 3),
          "quer", round(z_auto[2], 1), "mit Gefaelle",
          sum(1 for _y, a, b, _r in z_auto[0] if abs(a - b) > 1.0), flush=True)  # fmt: skip
    # Die Automatik nimmt „Entlang“: gerade Zeilen längs X mit Gefälle.
    h.pruefe(
        len(z_auto[0]) >= 8 and z_auto[1] >= 0.8,
        f"Automatik angelegt: {len(z_auto[0])} Zeilen längs X, Anteil {z_auto[1]:.2f}",
    )

    # --- Das kompakte Fenster: „Strategie → Entlang“ im echten Auswahlfeld ---------------------
    beta.beta_setzen(True)
    gui_start.beta_umgeschaltet()
    yield 500
    gvo.bearbeiten(op)
    yield 800
    fenster = gop.OperationPanel.offen
    h.pruefe(fenster is not None, "das kompakte Fenster öffnet nicht")
    if fenster is None:
        return
    h.pruefe("Strategie" in fenster.felder, f"keine Zeile „Strategie“: {sorted(fenster.felder)}")
    if "Strategie" not in fenster.felder:
        return
    wahl = fenster.felder["Strategie"][1]
    h.pruefe(isinstance(wahl, QtGui.QComboBox), f"„Strategie“ ist kein Auswahlfeld: {type(wahl)}")
    eintraege = [wahl.itemText(i) for i in range(wahl.count())]
    print("SE auswahl", eintraege, "gezeigt", repr(wahl.currentText()), "breite", wahl.width(),
          flush=True)  # fmt: skip
    print("SE tooltip", repr(wahl.toolTip()), flush=True)
    # Bei „Automatisch“ stehen alle Zeilen da – auch die, die „Entlang“ nicht braucht.
    ohne = ("Zwischenlagen", "ZwischenlagenVonUnten", "NurUeber", "Raster", "EckenradiusDavor")
    fehlen = [n for n in ohne if n not in fenster.felder or not fenster.felder[n][1].isVisible()]
    h.pruefe(not fehlen, f"bei „Automatisch“ fehlen Zeilen: {fehlen}")
    h.pruefe(not fenster.lbl_ohne_wirkung.isVisible(), "„ohne Wirkung“ steht schon bei Automatik")
    h.bild("1_feld_vorher", fenster.form)
    # Der Erklärtext, wie ihn der Mauszeiger zeigt: passt er auf den Bildschirm?
    QtGui.QToolTip.showText(wahl.mapToGlobal(QtCore.QPoint(4, 4)), wahl.toolTip(), wahl)
    yield 500
    tipp = next(
        (
            w
            for w in QtGui.QApplication.topLevelWidgets()
            if w.inherits("QTipLabel") and w.isVisible()
        ),
        None,
    )
    schirm = QtGui.QApplication.primaryScreen().geometry()
    if tipp is not None:
        print("SE tipp", tipp.width(), "x", tipp.height(), "Schirm", schirm.width(), flush=True)
        tipp.grab().save(os.path.join(aus, "1_tooltip.png"))
        h.pruefe(
            tipp.width() <= schirm.width(),
            f"der Erklärtext der Strategie ist {tipp.width()} px breit – breiter als der "
            f"Bildschirm ({schirm.width()} px), der Rest ist abgeschnitten",
        )
    else:
        print("SE tipp nicht zu sehen", flush=True)
    QtGui.QToolTip.hideText()
    nummer = wahl.findData("Entlang")
    h.pruefe(nummer >= 0, f"„Entlang“ fehlt in der Auswahl: {eintraege}")
    h.pruefe("Entlang" in wahl.toolTip(), "der Erklärtext nennt „Entlang“ nicht")
    wahl.showPopup()
    yield 600
    liste = wahl.view()
    schrift = liste.fontMetrics()
    breit = max(schrift.horizontalAdvance(t) for t in eintraege)
    print("SE liste", liste.viewport().width(), "px, laengster Eintrag", breit, "px", flush=True)
    h.pruefe(
        breit <= liste.viewport().width(),
        f"ein Eintrag ist in der offenen Auswahl abgeschnitten: {breit} > "
        f"{liste.viewport().width()} px",
    )
    liste.window().grab().save(os.path.join(aus, "2_auswahl_offen.png"))
    h.bild("2_auswahl_im_fenster")
    wahl.hidePopup()
    yield 300
    wahl.setCurrentIndex(nummer)
    yield 300
    # Passt der gewählte Text ins geschlossene Feld (sonst kürzt es mit „…“)?
    option = QtGui.QStyleOptionComboBox()
    wahl.initStyleOption(option)
    platz = (
        wahl.style()
        .subControlRect(QtGui.QStyle.CC_ComboBox, option, QtGui.QStyle.SC_ComboBoxEditField, wahl)
        .width()
    )
    print("SE feld", repr(wahl.currentText()), wahl.fontMetrics().horizontalAdvance(
        wahl.currentText()), "px in", platz, "px", flush=True)  # fmt: skip
    breit_feld = wahl.fontMetrics().horizontalAdvance(wahl.currentText())
    h.pruefe(
        platz >= 1.2 * breit_feld,
        f"„{wahl.currentText()}“ passt nur knapp ins Feld ({breit_feld} von {platz} px) – mit "
        "größerer Schrift wäre es abgeschnitten",
    )
    h.pruefe(
        fenster.lbl_aenderungen.isVisible() and "1 Änderung" in fenster.lbl_aenderungen.text(),
        f"Änderungshinweis nach der Wahl: {fenster.lbl_aenderungen.text()!r}",
    )
    # Was bei „Entlang“ nichts an der Bahn ändert, steht nicht mehr da; die graue Zeile nennt es.
    satz_ohne = fenster.lbl_ohne_wirkung
    zu_sehen = [n for n in ohne if fenster.felder[n][1].isVisible()]
    print("SE ohne wirkung", zu_sehen, satz_ohne.isVisible(), repr(satz_ohne.text()),
          satz_ohne.width(), "x", satz_ohne.height(), "braucht",
          satz_ohne.heightForWidth(satz_ohne.width()), flush=True)  # fmt: skip
    h.pruefe(not zu_sehen, f"bei „Entlang“ stehen wirkungslose Zeilen da: {zu_sehen}")
    h.pruefe(
        all(fenster.felder[n][1].isVisible() for n in ("Zustellung", "Zeilenabstand", "Aufmass")),
        "bei „Entlang“ fehlt Zustellung, Zeilenabstand oder Aufmaß",
    )
    h.pruefe(
        satz_ohne.isVisible()
        and "ohne Wirkung" in satz_ohne.text()
        and "Zwischenlagen" in satz_ohne.text()
        and "Raster" in satz_ohne.text(),
        f"unter der Auswahl steht nicht, was bei „Entlang“ wegfällt: {satz_ohne.text()!r}",
    )
    h.pruefe(
        satz_ohne.height() >= satz_ohne.heightForWidth(satz_ohne.width()),
        "die graue Zeile „ohne Wirkung“ ist nicht ganz zu lesen",
    )
    h.bild("2_feld_entlang", fenster.form)
    h.bild("2_feld_entlang_im_fenster")
    # Beim Wechsel sofort: „Räumen“ zeigt die Zeilen wieder, „Entlang“ nimmt sie weg.
    wahl.setCurrentIndex(wahl.findData("Raeumen"))
    yield 300
    fehlen = [n for n in ohne if not fenster.felder[n][1].isVisible()]
    h.pruefe(not fehlen and not satz_ohne.isVisible(), f"bei „Räumen“ fehlen Zeilen: {fehlen}")
    h.bild("2_feld_raeumen", fenster.form)
    wahl.setCurrentIndex(nummer)
    yield 300
    h.pruefe(
        not any(fenster.felder[n][1].isVisible() for n in ohne) and satz_ohne.isVisible(),
        "zurück auf „Entlang“: die wirkungslosen Zeilen stehen wieder da",
    )
    fenster.accept()
    yield 1500
    yield from h.warte_auf(lambda: not doc.isTouched(), 300000)
    h.pruefe(gop.OperationPanel.offen is None, "das Fenster bleibt nach OK offen")
    h.pruefe(str(op.Strategie) == "Entlang", f"Strategie nach OK: {op.Strategie}")
    satz = _fehlersatz(op)
    h.pruefe(not satz, f"Entlang: keine Bahn, sondern {satz!r}")
    if satz:
        return
    entlang = _kurz(op.Path.Commands)
    with open(os.path.join(aus, "bahn_entlang.txt"), "w") as ausgabe:
        ausgabe.writelines(f"{n} {dict(w)}\n" for n, w in entlang)
    h.pruefe(_gleich(entlang, automatik), "Entlang auf Wahl ist nicht die Bahn der Automatik")
    p_ent, k_ent, mitte, oben = messen(op)
    lang, anteil, quer = _zeilen(p_ent)
    print("SE entlang", len(entlang), "Saetze", ascii(ps.zeile(k_ent)), flush=True)
    print("SE entlang zeilen", len(lang), "laengs", round(anteil, 3), "quer", round(quer, 1),
          flush=True)  # fmt: skip
    print("SE entlang yzr", lang, flush=True)
    h.pruefe(len(lang) >= 8, f"Entlang: nur {len(lang)} gerade Zeilen längs X")
    h.pruefe(anteil >= 0.8, f"Entlang: nur {anteil * 100:.0f} % des Schnittwegs gerade längs X")
    for seite, auswahl in (("vorn", lambda y: y < mitte), ("hinten", lambda y: y > mitte)):
        richtungen = {r for y, _a, _b, r in lang if auswahl(y)}
        h.pruefe(
            len(richtungen) <= 1,
            f"Entlang, Flanke {seite}: Zeilen in beiden Richtungen (Ring statt Zeilen)",
        )
    # Höhenlagen-Ringe lägen waagrecht (jede Lage auf einer Höhe, quer um die Enden herum); die
    # Zeilen längs der Schräge folgen ihrem Gefälle: X und Z zugleich.
    gefaelle = [abs(a - b) for _y, a, b, _r in lang]
    h.pruefe(
        gefaelle and min(gefaelle) > 1.0,
        f"Entlang: Zeilen ohne Gefälle (waagrecht wie eine Höhenlage): {sorted(gefaelle)[:3]}",
    )
    h.pruefe(
        len({y for y, _a, _b, _r in lang}) == len(lang),
        "Entlang: zwei Zeilen auf demselben Y – Lagen übereinander statt voller Tiefe",
    )
    h.pruefe(k_ent.eilgang_abtrag <= 1e-9, f"Entlang: im Eilgang {k_ent.eilgang_abtrag:.1f} mm³")
    h.pruefe(
        k_ent.schnell_abtrag <= 1e-9, f"Entlang: im Schnellvorschub {k_ent.schnell_abtrag:.1f} mm³"
    )
    h.pruefe(
        k_ent.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"Entlang: ins Teil {k_ent.einschnitt:.3f} mm"
    )
    h.pruefe(k_ent.eintauchungen == 0, f"Entlang: {k_ent.eintauchungen}-mal senkrecht ins Volle")
    # Jeder Eilgang mit Weg in X/Y unter der Rohteiloberkante liegt neben dem Rohteil.
    x0, x1, y0, y1, _o = pf.rohteil_von_oben(job)
    r = float(op.ToolController.Tool.Diameter) / 2
    for von, nach in zip(p_ent, p_ent[1:], strict=False):
        if not nach.eilgang or min(von.z, nach.z) >= oben - 1e-6:
            continue
        if abs(nach.x - von.x) < 1e-6 and abs(nach.y - von.y) < 1e-6:
            continue
        frei = all(
            p.y <= y0 - r + 1e-6 or p.y >= y1 + r - 1e-6 or p.x <= x0 - r + 1e-6
            or p.x >= x1 + r - 1e-6
            for p in (von, nach)
        )  # fmt: skip
        if not frei:
            print("SE eilgang tief", (von.x, von.y, von.z), (nach.x, nach.y, nach.z), flush=True)

    # Die Bahn am Teil.
    for o in doc.Objects:
        ansicht = getattr(o, "ViewObject", None)
        if ansicht is not None and o in ops:
            ansicht.Visibility = o is op
    Gui.Selection.clearSelection()
    sicht = Gui.activeDocument().activeView()
    sicht.viewIsometric()
    Gui.SendMsgToActiveView("ViewFit")
    yield 800
    h.bild("3_bahn_entlang")
    sicht.saveImage(os.path.join(aus, "3_bahn_entlang_gross.png"), 1600, 1100, "White")
    sicht.viewTop()
    Gui.SendMsgToActiveView("ViewFit")
    yield 600
    sicht.saveImage(os.path.join(aus, "3_bahn_oben.png"), 1600, 700, "White")
    sicht.viewFront()
    Gui.SendMsgToActiveView("ViewFit")
    yield 600
    sicht.saveImage(os.path.join(aus, "3_bahn_vorn.png"), 1600, 900, "White")
    sicht.viewRight()
    Gui.SendMsgToActiveView("ViewFit")
    yield 600
    sicht.saveImage(os.path.join(aus, "3_bahn_seite.png"), 1100, 1100, "White")

    # --- Speichern, schließen, wieder öffnen: Die Wahl und die Bahn bleiben --------------------
    ordner = tempfile.mkdtemp()
    pfad = os.path.join(ordner, "entlang.FCStd")
    doc.saveAs(pfad)
    FreeCAD.closeDocument(doc.Name)
    yield 1000
    doc = FreeCAD.openDocument(pfad)
    doc.UndoMode = 1
    yield 3000
    op = doc.getObject(name)
    h.pruefe(op is not None, "die Operation fehlt nach dem Wiederöffnen")
    if op is None:
        return
    h.pruefe(str(op.Strategie) == "Entlang", f"nach dem Wiederöffnen: Strategie {op.Strategie}")
    geladen = _kurz(op.Path.Commands)
    if not _gleich(geladen, entlang):
        anders = [i for i, (a, b) in enumerate(zip(geladen, entlang, strict=False)) if a != b]
        print("SE geladen", len(geladen), "gegen", len(entlang), "Saetze, verschieden",
              len(anders), "erster", anders[:1] and (geladen[anders[0]], entlang[anders[0]]),
              flush=True)  # fmt: skip
    h.pruefe(_gleich(geladen, entlang), "nach dem Wiederöffnen ist die Bahn eine andere")
    doc.recompute()
    yield 500
    gvo.bearbeiten(op)
    yield 800
    fenster = gop.OperationPanel.offen
    h.pruefe(fenster is not None, "nach dem Wiederöffnen öffnet das kompakte Fenster nicht")
    if fenster is None:
        return
    wahl = fenster.felder["Strategie"][1]
    h.pruefe(wahl.currentData() == "Entlang", f"das Feld zeigt {wahl.currentText()!r}")
    h.bild("4_nach_oeffnen", fenster.form)
    # Zurück auf „Automatisch“: dieselbe Bahn wie vor der Wahl.
    wahl.setCurrentIndex(wahl.findData("Automatisch"))
    fenster.accept()
    yield 1500
    yield from h.warte_auf(lambda: not doc.isTouched(), 300000)
    h.pruefe(str(op.Strategie) == "Automatisch", f"zurück: Strategie {op.Strategie}")
    zurueck = _kurz(op.Path.Commands)
    gleich = _gleich(zurueck, automatik)
    if not gleich:
        anders = [i for i, (a, b) in enumerate(zip(zurueck, automatik, strict=False)) if a != b]
        print("SE zurueck", len(zurueck), "gegen", len(automatik), "Saetze, verschieden",
              len(anders), "erster", anders[:1] and (zurueck[anders[0]], automatik[anders[0]]),
              flush=True)  # fmt: skip
    h.pruefe(gleich, "zurück auf „Automatisch“ rechnet nicht dieselbe Bahn wie vorher")
    FreeCAD.closeDocument(doc.Name)
    yield 800

    # --- Die Ablehnung: eine Kuppel hat keine durchlaufende Richtung ---------------------------
    from camaddon import uebergabe_werkzeuge as ue

    vhm12 = wz.standardwerkzeug(1)
    bibliothek = wz.Bibliothek([vhm12])
    bibliothek.speichern()
    ue.uebergeben(bibliothek)
    kuppel = FreeCAD.newDocument("Kuppel")
    koerper = kuppel.addObject("Part::Feature", "Kuppel")
    platte = Part.makeBox(60, 60, 10)
    kappe = Part.makeSphere(25, FreeCAD.Vector(30, 30, -5)).common(
        Part.makeBox(60, 60, 15, FreeCAD.Vector(0, 0, 10))
    )
    koerper.Shape = platte.fuse(kappe).removeSplitter()
    kuppel.recompute()
    kjob = PathJob.Create("Job", [koerper])
    einsatz = next(e for e in vhm12.einsaetze(wz.ALLE) if e.art == wz.SCHRUPPEN)
    tc = js.controller_ohne_transaktion(kuppel, kjob, vhm12, einsatz)
    kuppel.recompute()
    klon = kjob.Model.Group[0]
    kugel = [
        f"Face{i + 1}" for i, f in enumerate(klon.Shape.Faces) if isinstance(f.Surface, Part.Sphere)
    ]
    kop = s3.lege_an(kjob, tc, einsatz.ap, einsatz.ae, flaechen=kugel)
    kuppel.recompute()
    kuppel.saveAs(os.path.join(ordner, "kuppel.FCStd"))
    kuppel.UndoMode = 1
    Gui.activateWorkbench("CAMWorkbench")
    Gui.activeDocument().activeView().viewIsometric()
    Gui.SendMsgToActiveView("ViewFit")
    yield 800
    vorher = _kurz(kop.Path.Commands)
    h.pruefe(not _fehlersatz(kop), f"Kuppel, Automatik: keine Bahn ({_fehlersatz(kop)!r})")
    gvo.bearbeiten(kop)
    yield 800
    fenster = gop.OperationPanel.offen
    h.pruefe(fenster is not None, "Kuppel: das kompakte Fenster öffnet nicht")
    if fenster is None:
        return
    wahl = fenster.felder["Strategie"][1]
    wahl.setCurrentIndex(wahl.findData("Entlang"))
    yield 300
    gesehen = {}

    def modal_schliessen():
        # Eine Meldung als eigenes Fenster hielte das Szenario an: festhalten und schließen.
        kasten = QtGui.QApplication.activeModalWidget()
        if kasten is not None:
            gesehen["modal"] = kasten.text() if hasattr(kasten, "text") else type(kasten).__name__
            kasten.grab().save(os.path.join(aus, "5_ablehnung_meldung.png"))
            kasten.accept() if hasattr(kasten, "accept") else kasten.close()

    QtCore.QTimer.singleShot(4000, modal_schliessen)
    QtCore.QTimer.singleShot(20000, modal_schliessen)
    geschlossen = fenster.accept()
    yield 1500
    offen = gop.OperationPanel.offen is fenster
    sichtbar = [
        e.text()
        for e in (fenster.form.findChildren(QtGui.QLabel) if offen else ())
        if e.isVisible() and "Entlang" in e.text() and "geht hier nicht" in e.text()
    ]
    print("SE ablehnung accept", geschlossen, "offen", offen, "modal", repr(gesehen.get("modal")),
          "im Fenster", sichtbar, "Strategie", kop.Strategie,
          "Bahn", len(kop.Path.Commands), "Fehlersatz", repr(_fehlersatz(kop)), flush=True)  # fmt: skip
    grund = " ".join(sichtbar) or gesehen.get("modal") or ""
    h.pruefe(
        "geht hier nicht" in grund and "Räumen" in grund,
        f"die Ablehnung von „Entlang“ ist im Fenster nicht zu lesen (Fenster offen: {offen}, "
        f"Bahn: {_fehlersatz(kop) or 'da'})",
    )
    h.pruefe(offen, "nach der Ablehnung ist das Fenster zu – die Wahl lässt sich nicht ändern")
    h.pruefe(
        str(kop.Strategie) == "Automatisch" and _gleich(_kurz(kop.Path.Commands), vorher),
        f"nach der Ablehnung ist die Operation nicht mehr, wie sie war: {kop.Strategie}, "
        f"{len(kop.Path.Commands)} Sätze (vorher {len(vorher)})",
    )
    if offen:
        h.bild("5_ablehnung", fenster.form)
        h.bild("5_ablehnung_im_fenster")
        # Der Bediener folgt dem Satz: „Räumen“ wählen, OK – das geht.
        wahl.setCurrentIndex(wahl.findData("Raeumen"))
        yield 300
        fenster.accept()
        yield 1500
        h.pruefe(gop.OperationPanel.offen is None, "nach „Räumen“ bleibt das Fenster offen")
        h.pruefe(
            str(kop.Strategie) == "Raeumen" and not _fehlersatz(kop),
            f"nach „Räumen“: {kop.Strategie}, {_fehlersatz(kop)!r}",
        )
    else:
        h.bild("5_ablehnung_im_fenster")
        return

    # --- Die anderen Ablehnungen im Fenster: Kehle (M-Profil) und kein freier Rand (V-Nut) -----
    # Die Querschnitte aus tests/test_schruppen3d.py (Abschnitt „Kehlen“), 60 lang, Rohteil bündig.
    from camaddon import sprache

    def am_profil(titel, yz, code, erwartet, bild, schrift=False):
        """Ein Prisma mit dem Querschnitt `yz` im Job, 3D-Schruppen über seine Schrägen; im
        kompakten Fenster „Entlang“ wählen, OK: Der rote Satz enthält `erwartet`, ist ganz zu
        lesen, das Fenster bleibt offen, die Operation, wie sie war. In der Sprache `code`."""
        sprache.setze_sprache(code)
        pdoc = FreeCAD.newDocument(titel)
        koerper_ = pdoc.addObject("Part::Feature", titel)
        draht = Part.makePolygon([FreeCAD.Vector(0, y, z) for y, z in [*yz, yz[0]]])
        koerper_.Shape = Part.Face(draht).extrude(FreeCAD.Vector(60, 0, 0))
        pdoc.recompute()
        pjob = PathJob.Create("Job", [koerper_])
        for seite in ("ExtXneg", "ExtXpos", "ExtYneg", "ExtYpos", "ExtZneg", "ExtZpos"):
            setattr(pjob.Stock, seite, 0.0)
        ptc = js.controller_ohne_transaktion(pdoc, pjob, vhm12, einsatz)
        pdoc.recompute()
        schraeg = []
        for i, f in enumerate(pjob.Model.Group[0].Shape.Faces):
            u0, u1, v0, v1 = f.ParameterRange
            if 0.05 < f.normalAt((u0 + u1) / 2, (v0 + v1) / 2).z < 0.999:
                schraeg.append(f"Face{i + 1}")
        pop = s3.lege_an(pjob, ptc, einsatz.ap, einsatz.ae, flaechen=schraeg)
        pdoc.recompute()
        pdoc.UndoMode = 1
        Gui.activateWorkbench("CAMWorkbench")
        Gui.activeDocument().activeView().viewIsometric()
        Gui.SendMsgToActiveView("ViewFit")
        yield 800
        vorher_ = _kurz(pop.Path.Commands)
        h.pruefe(not _fehlersatz(pop), f"{titel}, Automatik: keine Bahn ({_fehlersatz(pop)!r})")
        gvo.bearbeiten(pop)
        yield 800
        fenster_ = gop.OperationPanel.offen
        h.pruefe(fenster_ is not None, f"{titel}: das kompakte Fenster öffnet nicht")
        if fenster_ is None:
            return
        wahl_ = fenster_.felder["Strategie"][1]
        wahl_.setCurrentIndex(wahl_.findData("Entlang"))
        yield 300
        if schrift:  # ein Viertel größere Schrift: Die Auswahl schneidet auch dann nicht ab.
            groesser = QtGui.QFont(wahl_.font())
            groesser.setPointSizeF(groesser.pointSizeF() * 1.25)
            wahl_.setFont(groesser)
            yield 300
        option_ = QtGui.QStyleOptionComboBox()
        wahl_.initStyleOption(option_)
        platz_ = (
            wahl_.style()
            .subControlRect(
                QtGui.QStyle.CC_ComboBox, option_, QtGui.QStyle.SC_ComboBoxEditField, wahl_
            )
            .width()
        )
        breit_ = max(
            wahl_.fontMetrics().horizontalAdvance(wahl_.itemText(i)) for i in range(wahl_.count())
        )
        print("SE profil feld", titel, code, "Schrift", wahl_.font().pointSizeF(),
              repr(wahl_.currentText()), breit_, "px in", platz_, "px", flush=True)  # fmt: skip
        h.pruefe(
            breit_ <= platz_,
            f"{titel} ({code}, Schrift {wahl_.font().pointSizeF():.1f}): die Auswahl schneidet "
            f"ab ({breit_} > {platz_} px)",
        )
        if schrift:
            h.bild("7_groessere_schrift", fenster_.form)
        QtCore.QTimer.singleShot(4000, modal_schliessen)
        geschlossen_ = fenster_.accept()
        yield 1500
        offen_ = gop.OperationPanel.offen is fenster_
        zeile = fenster_.lbl_abgelehnt
        text = zeile.text() if offen_ and zeile.isVisible() else ""
        unten = zeile.mapTo(fenster_.form, zeile.rect().bottomLeft()).y() if offen_ else -1
        print("SE profil", titel, code, "accept", geschlossen_, "offen", offen_, "Satz", repr(text),
              "Zeile", zeile.width(), "x", zeile.height(), "braucht",
              zeile.heightForWidth(zeile.width()), "unten", unten, "Fenster",
              fenster_.form.height(), "Strategie", pop.Strategie, flush=True)  # fmt: skip
        h.pruefe(offen_, f"{titel} ({code}): nach der Ablehnung ist das Fenster zu")
        h.pruefe(erwartet in text, f"{titel} ({code}): der rote Satz ist {text!r}")
        h.pruefe(
            ("Räumen" if code == "de" else "Clearing") in text,
            f"{titel} ({code}): der Satz nennt keinen anderen Weg",
        )
        h.pruefe(
            zeile.height() >= zeile.heightForWidth(zeile.width())
            and unten <= fenster_.form.height(),
            f"{titel} ({code}): der rote Satz ist nicht ganz zu lesen ({zeile.height()} von "
            f"{zeile.heightForWidth(zeile.width())} px hoch, unten {unten} im Fenster "
            f"{fenster_.form.height()})",
        )
        h.pruefe(farben.ROT in zeile.styleSheet(), f"{titel} ({code}): der Satz ist nicht rot")
        h.pruefe(
            str(pop.Strategie) == "Automatisch" and _gleich(_kurz(pop.Path.Commands), vorher_),
            f"{titel} ({code}): nach der Ablehnung ist die Operation nicht mehr, wie sie war",
        )
        if offen_:
            h.bild(bild, fenster_.form)
            h.bild(bild + "_im_fenster")
            fenster_.reject()
        yield 300
        FreeCAD.closeDocument(pdoc.Name)
        yield 300

    from camaddon import farben

    m_profil = [(-20, 0), (20, 0), (20, 15), (10, 25), (0, 18), (-10, 25), (-20, 15)]
    v_nut = [(-20, 0), (20, 0), (20, 30), (0, 10), (-20, 30)]
    yield from am_profil("Kehle", m_profil, "de", "ganzen Durchmesser", "6_kehle_de")
    yield from am_profil("Rand", v_nut, "de", "mitten im Rohteil", "6_rand_de")
    yield from am_profil("Kehle", m_profil, "en", "full diameter", "6_kehle_en", schrift=True)
    yield from am_profil("Rand", v_nut, "en", "inside the stock", "6_rand_en")
    sprache.setze_sprache("de")
    beta.beta_setzen(False)
    gui_start.beta_umgeschaltet()
    yield 300
    FreeCAD.closeDocument(kuppel.Name)
    yield 300
