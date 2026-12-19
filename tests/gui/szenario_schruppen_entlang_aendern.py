# THEMA: FreeCAD Dark
# 3D-Schruppen, die Auswahl „Strategie“ dort, wo szenario_schruppen_entlang.py nicht hinsieht:
# auf Englisch im dunklen Theme, beim Ändern einer angelegten Operation und im alten Fenster ohne
# Schritte. Manuels „testteil schräge“ im Assistenten (Englisch, FreeCAD Dark): Schritt
# „Schruppen“, die Karte mit der Auswahl – jeder Eintrag passt ins Feld, der graue Satz darunter
# und die rote Ablehnung (Rohteil 5 mm breiter, „Entlang“ gewählt) heben sich vom dunklen Grund
# ab. Dann mit „Räumen“ anlegen, die Operation per Doppelklick wieder öffnen: In der Auswahl
# steht „Räumen“; auf „Entlang“ stellen, übernehmen – die Operation hat „Entlang“ und gerade
# Zeilen längs X. Zuletzt das alte Fenster (eine Seite) am frisch geöffneten Teil: Die Auswahl
# steht bei den Werten des Blocks, vorbelegt „Automatisch“, darunter, was die Automatik nahm.
# Bilder: 1_schritt_en_dunkel, 1_karte_en_dunkel, 2_ablehnung_en_dunkel, 2_karte_ablehnung,
# 3_aendern_raeumen, 3_aendern_im_fenster, 4_aendern_entlang, 5_altes_fenster,
# 5_altes_im_fenster – die Teilfenster auf dem Grund des Themes (bild_auf_grund).
# ZEITLIMIT: 1500
import os

import FreeCAD
import FreeCADGui as Gui

NEUES_FENSTER = True


def _kontrast(a, b):
    """Kontrastverhältnis zweier QColor nach WCAG (1 … 21)."""

    def leucht(farbe):
        def kanal(c):
            c = c / 255.0
            return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

        return (
            0.2126 * kanal(farbe.red())
            + 0.7152 * kanal(farbe.green())
            + 0.0722 * kanal(farbe.blue())
        )

    hell, dunkel = sorted((leucht(a), leucht(b)), reverse=True)
    return (hell + 0.05) / (dunkel + 0.05)


def _lange_zeilen(op):
    """Wie viele G1-Sätze der Operation fahren mindestens 30 mm längs X (ohne Y)?"""
    x = y = None
    zahl = 0
    for b in op.Path.Commands:
        if b.Name not in ("G0", "G1"):
            continue
        p = b.Parameters
        nx, ny = p.get("X", x), p.get("Y", y)
        gerade = b.Name == "G1" and None not in (x, y, nx, ny)
        if gerade and abs(nx - x) >= 30.0 and abs(ny - y) < 1e-3:
            zahl += 1
        x, y = nx, ny
    return zahl


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:  # Sprachwahl beim ersten Start: Englisch
        erster.liste.setCurrentIndex(erster.liste.findData("en"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData("."))
        erster.accept()
    yield 500

    from PySide import QtCore, QtGui

    import camaddon
    from camaddon import farben, gui_bearbeitung, sprache
    from camaddon import gui_bearbeitung_beta as beta
    from camaddon import schruppen3d as s3
    from camaddon import schruppen3d_bahn as r3b
    from camaddon import werkzeuge as wz

    h.pruefe(sprache.gewaehlte_sprache() == "en", f"Sprache {sprache.gewaehlte_sprache()!r}")
    h.pruefe(farben.dunkel(), "dunkles Theme nicht erkannt")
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

    def gerechnet(p=None):
        p = p or panel
        return not p.vorschau_laeuft() and all(
            b.vorschau is not None or not b.aktiv() or b.gerechnet for b in p.bloecke
        )

    yield from h.warte_auf(gerechnet, 400000)
    yield 2000

    mw = Gui.getMainWindow()

    def farbe_pruefen(satz, farbe, art):
        """Hebt sich der Satz (QLabel mit der Farbe im Stil) vom Grund ab, auf dem er steht?"""
        bild = mw.grab().toImage()
        ecke = satz.mapTo(mw, satz.rect().topLeft())
        grund = QtGui.QColor(bild.pixel(ecke.x() + 1, max(ecke.y() - 1, 0)))
        k = _kontrast(QtGui.QColor(farbe), grund)
        print("EA kontrast", art, farbe, "auf", grund.name(), round(k, 1),
              "im Stil", farbe in satz.styleSheet(), repr(satz.text()[:60]), flush=True)  # fmt: skip
        h.pruefe(farbe in satz.styleSheet(), f"{art}: die Farbe {farbe} fehlt im Stil des Satzes")
        # Je Farbe ein eigener Mindestwert (farben._MINDESTENS): Rot dunkel 4,5, Grau 5,5.
        mindestens = farben.mindestkontrast("ROT" if farbe == farben.ROT else "GRAU")
        h.pruefe(
            k >= mindestens,
            f"{art} auf {grund.name()}: Kontrast {k:.1f} < {mindestens} – {satz.text()[:40]!r}",
        )

    def bild_auf_grund(name, teil_):
        """Das Teilfenster allein, auf dem Grund, den das Theme dahinter malt (grab() allein
        zeigte es auf Weiß: die Palette bleibt hell, die helle Schrift wäre nicht zu lesen)."""
        ganz = mw.grab().toImage()
        # Am sichtbaren Teil gemessen: Ist das Teilfenster nach oben weggerollt, läge seine Ecke
        # über dem Aufgabenbereich – der Grund kam dann von woanders (#b1b1b1 statt #5a5a5a), und
        # das Bild zeigte die Schrift blasser, als sie im Fenster ist.
        sichtbar = teil_.visibleRegion().boundingRect()
        ecke = teil_.mapTo(mw, sichtbar.topLeft())
        grund = QtGui.QColor(ganz.pixel(max(ecke.x(), 0) + 2, max(ecke.y(), 0) + 2))
        if grund.lightness() >= 128 and farben.dunkel():  # ein Rahmen, kein Grund
            grund = QtGui.QColor(*farben.GRUND)
        flaeche = QtGui.QPixmap(teil_.size())
        flaeche.fill(grund)
        teil_.render(flaeche, QtCore.QPoint(), QtGui.QRegion(), QtGui.QWidget.DrawChildren)
        flaeche.save(os.path.join(aus, name + ".png"))

    def feld_passt(wahl, wo):
        """Passt der längste Eintrag ins geschlossene Feld?"""
        namen = [wahl.itemText(i) for i in range(wahl.count())]
        option = QtGui.QStyleOptionComboBox()
        wahl.initStyleOption(option)
        platz = (
            wahl.style()
            .subControlRect(
                QtGui.QStyle.CC_ComboBox, option, QtGui.QStyle.SC_ComboBoxEditField, wahl
            )
            .width()
        )
        breit = max(wahl.fontMetrics().horizontalAdvance(t) for t in namen)
        print("EA feld", wo, namen, breit, "px in", platz, "px", flush=True)
        h.pruefe(breit <= platz, f"{wo}: ein Eintrag ist abgeschnitten ({breit} > {platz} px)")
        return namen

    # --- Schritt „Schruppen“ auf Englisch im dunklen Theme ---------------------------------------
    block = panel.schruppen3d
    h.pruefe(block.aktiv(), "im Assistenten steht kein 3D-Schruppen an")
    panel.seite_zeigen(beta.ERSTER_ABSCHNITT + beta.SCHRUPPEN)
    yield 600
    wahl_k = getattr(block, "strategie_karte", None)
    satz_k = getattr(block, "strategie_satz_karte", None)
    h.pruefe(wahl_k is not None and satz_k is not None, "keine Auswahl in der Karte des Blocks")
    if wahl_k is None or satz_k is None:
        return
    karte = panel._beta_karten["schruppen3d"][0]

    def sichtbar_machen(p, teil_, karte_=None):
        eltern = teil_.parentWidget()
        while eltern is not None and not isinstance(eltern, QtGui.QScrollArea):
            eltern = eltern.parentWidget()
        if eltern is not None:
            if karte_ is not None:
                eltern.ensureWidgetVisible(karte_, 0, 0)
            eltern.ensureWidgetVisible(teil_, 0, 60)
            eltern.horizontalScrollBar().setValue(0)  # die Beschriftungen links bleiben im Bild

    def waehlen(p, wahl, wert):
        nummer = wahl.findData(wert)
        wahl.setCurrentIndex(nummer)
        wahl.activated.emit(nummer)
        yield 800
        yield from h.warte_auf(lambda: gerechnet(p), 400000)
        yield 800

    sichtbar_machen(panel, wahl_k, karte)
    yield 300
    namen = feld_passt(wahl_k, "Karte, Englisch")
    print("EA englisch", namen, repr(satz_k.text()), repr(block.ergebnis.text()), flush=True)
    h.pruefe(
        namen[0].startswith("Automatic") and any(n.startswith("Along") for n in namen),
        f"die Auswahl ist nicht englisch: {namen}",
    )
    h.pruefe(
        satz_k.text().startswith("Automatic: Along") and "min" in satz_k.text(),
        f"unter der Auswahl steht nicht, was die Automatik nahm: {satz_k.text()!r}",
    )
    h.pruefe(
        getattr(block.vorschau, "variante", None) == r3b.ENTLANG,
        f"die Automatik nimmt {getattr(block.vorschau, 'variante', None)!r}",
    )
    farbe_pruefen(satz_k, farben.GRAU, "grauer Satz")
    bild_auf_grund("1_schritt_en_dunkel", panel.form)
    bild_auf_grund("1_karte_en_dunkel", karte)
    wahl_k.showPopup()
    yield 600
    wahl_k.view().window().grab().save(os.path.join(aus, "1_auswahl_offen_en_dunkel.png"))
    wahl_k.hidePopup()
    yield 300
    # Die Ablehnung rot auf dunklem Grund: Rohteil 5 mm breiter, „Entlang“ gewählt.
    panel.felder_masse["y"].setText("25")
    panel.felder_masse["y"].editingFinished.emit()
    yield 1500
    yield from waehlen(panel, wahl_k, "Entlang")
    grund = block.hinweis.text()
    print("EA ablehnung", repr(grund), block.hinweis.isVisible(), flush=True)
    h.pruefe(
        "does not work here" in grund and block.hinweis.isVisible(),
        f"die Ablehnung von „Entlang“ steht nicht (englisch) im Schritt: {grund!r}",
    )
    sichtbar_machen(panel, block.hinweis, karte)
    yield 300
    if block.hinweis.isVisible():
        farbe_pruefen(block.hinweis, farben.ROT, "rote Ablehnung")
    bild_auf_grund("2_ablehnung_en_dunkel", panel.form)
    bild_auf_grund("2_karte_ablehnung", karte)
    h.bild("2_ablehnung_im_fenster")
    panel.felder_masse["y"].setText("15")
    panel.felder_masse["y"].editingFinished.emit()
    yield 1500
    # Mit „Räumen“ anlegen.
    yield from waehlen(panel, wahl_k, "Raeumen")
    h.pruefe(
        getattr(block.vorschau, "variante", None) not in (r3b.ENTLANG, r3b.KONTUR, None),
        f"„Räumen“ rechnet {getattr(block.vorschau, 'variante', None)!r}",
    )
    panel.seite_zeigen(beta.UEBERSICHT)
    yield 1500
    yield from h.warte_auf(gerechnet, 400000)
    yield 1000
    ok = panel.accept()
    print("EA anlegen", ok, flush=True)
    yield 3000
    yield from h.warte_auf(lambda: not doc.isTouched(), 300000)
    fertig = beta.FertigFenster.offen
    if fertig is not None:
        yield from h.warte_auf(lambda: fertig.fertig, 120000)
        fertig.close()
    yield 500
    schruppen = [
        o for o in job.Operations.Group if isinstance(getattr(o, "Proxy", None), s3.Schruppen3D)
    ]
    h.pruefe(len(schruppen) == 1, f"3D-Schruppen im Job: {[o.Label for o in schruppen]}")
    if not schruppen:
        return
    op = schruppen[0]
    print("EA angelegt", op.Label, str(op.Strategie), len(op.Path.Commands), "Saetze,",
          _lange_zeilen(op), "lange Zeilen", flush=True)  # fmt: skip
    h.pruefe(str(op.Strategie) == "Raeumen", f"angelegt mit Strategie {op.Strategie}")
    raeumen_saetze = len(op.Path.Commands)

    # --- Ändern: Doppelklick öffnet den Assistenten mit den Werten der Operation ----------------
    def aendern_oeffnen():
        op.ViewObject.Proxy.doubleClicked(op.ViewObject)
        yield 1500
        yield from h.warte_auf(lambda: gui_bearbeitung.BearbeitungPanel.offen is not None, 60000)
        yield 1000

    def auswahl_von(p):
        """(Block, die sichtbare Auswahl „Strategie“, der sichtbare Satz darunter)."""
        b = p.schruppen3d
        for wahl, satz in (
            (getattr(b, "strategie_karte", None), getattr(b, "strategie_satz_karte", None)),
            (b.wahl_strategie, b.strategie_satz),
        ):
            if wahl is not None and wahl.isVisible():
                return b, wahl, satz
        return b, None, None

    yield from aendern_oeffnen()
    p2 = gui_bearbeitung.BearbeitungPanel.offen
    h.pruefe(p2 is not None and p2.zu_aendern is op, "Doppelklick öffnet den Assistenten nicht")
    if p2 is None or p2.zu_aendern is not op:
        return
    yield from h.warte_auf(lambda: gerechnet(p2), 400000)
    yield 1000
    b2, wahl2, satz2 = auswahl_von(p2)
    print("EA aendern", type(p2).__name__, "Block", p2.block_zu_aendern is b2,
          "Wert", b2.wahl_strategie.currentData(), "sichtbar: Karte",
          getattr(b2, "strategie_karte", None) is not None and b2.strategie_karte.isVisible(),
          "Werte", b2.wahl_strategie.isVisible(), flush=True)  # fmt: skip
    h.pruefe(p2.block_zu_aendern is b2, "beim Ändern: nicht der Block 3D-Schruppen")
    h.pruefe(
        b2.wahl_strategie.currentData() == "Raeumen",
        f"beim Ändern steht {b2.wahl_strategie.currentData()!r} statt „Räumen“ in der Auswahl",
    )
    h.pruefe(wahl2 is not None, "beim Ändern ist die Auswahl „Strategie“ nirgends zu sehen")
    bild_auf_grund("3_aendern_raeumen", p2.form)
    h.bild("3_aendern_im_fenster")
    if wahl2 is None:
        p2.reject()
        return
    h.pruefe(wahl2.currentData() == "Raeumen", f"die sichtbare Auswahl zeigt {wahl2.currentText()}")
    feld_passt(wahl2, "Ändern")
    yield from waehlen(p2, wahl2, "Entlang")
    print("EA aendern entlang", getattr(b2.vorschau, "variante", None), repr(b2.hinweis.text()),
          repr(satz2.text() if satz2 is not None else None), flush=True)  # fmt: skip
    h.pruefe(
        getattr(b2.vorschau, "variante", None) == r3b.ENTLANG and not b2.hinweis.text(),
        f"beim Ändern „Entlang“: {getattr(b2.vorschau, 'variante', None)!r}, {b2.hinweis.text()!r}",
    )
    bild_auf_grund("4_aendern_entlang", p2.form)
    h.pruefe(p2.accept() is True, "„Übernehmen“ ging nicht")
    yield 3000
    yield from h.warte_auf(lambda: not doc.isTouched(), 300000)
    yield 500
    zeilen = _lange_zeilen(op)
    print("EA uebernommen", str(op.Strategie), len(op.Path.Commands), "Saetze (Raeumen",
          raeumen_saetze, "),", zeilen, "lange Zeilen", flush=True)  # fmt: skip
    h.pruefe(str(op.Strategie) == "Entlang", f"nach dem Ändern: Strategie {op.Strategie}")
    h.pruefe(zeilen >= 8, f"nach dem Ändern: nur {zeilen} gerade Zeilen längs X")
    h.pruefe(
        len([o for o in job.Operations.Group if isinstance(o.Proxy, s3.Schruppen3D)]) == 1,
        "nach dem Ändern steht das 3D-Schruppen doppelt im Job",
    )

    # --- Das alte Fenster ohne Schritte (eine Seite), neu am frisch geöffneten Teil --------------
    # Beim Ändern (oben) öffnet ohnehin die eine Seite mit dem Block. Hier das Anlegen im alten
    # Fenster: Die Auswahl steht bei den Werten des Blocks „3D-Schruppen“, der Satz darunter.
    flaechen_op = [n for n in op.Flaechen if n.startswith("Face")]
    FreeCAD.closeDocument(doc.Name)
    yield 1000
    beta.altes_fenster_setzen(True)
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
    p3 = gui_bearbeitung.BearbeitungPanel.offen
    h.pruefe(p3 is not None and p3.job is not None, "das alte Fenster öffnet nicht")
    if p3 is None or p3.job is None:
        return
    h.pruefe(not isinstance(p3, beta.BetaPanel), f"altes Fenster: es öffnet {type(p3).__name__}")
    p3.knopf_rohteil_masse.setChecked(True)
    yield 300
    for feld, wert in (("x", "100"), ("y", "15"), ("z", "40"), ("aufmass", "0")):
        if feld in p3.felder_masse:
            p3.felder_masse[feld].setText(wert)
            p3.felder_masse[feld].editingFinished.emit()
    yield 1500
    for name in flaechen_op:  # die Flächen der Operation von oben, wie angeklickt
        if name not in p3.gewaehlte:
            p3.flaeche_umschalten(name)
    yield 1500
    if not p3.schruppen3d.haken.isChecked():
        p3.schruppen3d.haken.setChecked(True)
    yield 1500
    yield from h.warte_auf(lambda: gerechnet(p3), 400000)
    yield 2000
    p3.seite_zeigen(2)  # Schritt 3 von 3, „Einstellungen“: die Werte je Block
    yield 800
    b3, wahl3, satz3 = auswahl_von(p3)
    print("EA altes fenster", type(p3).__name__, "aktiv", b3.aktiv(), "Wert",
          b3.wahl_strategie.currentData(), "sichtbar", wahl3 is not None, "Satz",
          repr(satz3.text() if satz3 is not None else None), "Bahn",
          getattr(b3.vorschau, "variante", None), flush=True)  # fmt: skip
    h.pruefe(b3.aktiv(), "altes Fenster: kein 3D-Schruppen")
    h.pruefe(
        wahl3 is b3.wahl_strategie, "altes Fenster: die Auswahl „Strategie“ ist nicht zu sehen"
    )
    h.pruefe(
        b3.wahl_strategie.currentData() == "Automatisch",
        f"altes Fenster: vorbelegt ist {b3.wahl_strategie.currentData()!r}",
    )
    if wahl3 is not None:
        sichtbar_machen(p3, wahl3)
        yield 300
        feld_passt(wahl3, "altes Fenster")
        h.pruefe(
            satz3 is not None and satz3.text().startswith("Automatic: Along"),
            f"altes Fenster: unter der Auswahl steht {satz3.text() if satz3 is not None else None!r}",
        )
        if satz3 is not None and satz3.isVisible() and satz3.text():
            farbe_pruefen(satz3, farben.GRAU, "grauer Satz im alten Fenster")
    # Die Haken der Seite: keiner rechts abgeschnitten (sie brechen um), keiner mit einem
    # angehängten „– works“ ohne Grund.
    for b in p3.bloecke:
        for feld, kasten in getattr(b, "haken_felder", {}).items():
            if not kasten.isVisible():
                continue
            gezeigt = QtGui.QCheckBox.text(kasten)
            breit = QtGui.QCheckBox.sizeHint(kasten).width()
            hoch = QtGui.QCheckBox.sizeHint(kasten).height()
            print("EA haken", b.s.kennung, feld, kasten.isEnabled(), kasten.width(), breit,
                  kasten.height(), hoch, repr(gezeigt), flush=True)  # fmt: skip
            h.pruefe(
                hoch <= kasten.height(),
                f"altes Fenster: Haken {feld!r} zeigt nicht alle Zeilen ({hoch} > {kasten.height()} px)",
            )
            h.pruefe(
                breit <= kasten.width(),
                f"altes Fenster: Haken {feld!r} ist abgeschnitten ({breit} > {kasten.width()} px)",
            )
            h.pruefe(
                not kasten.text().rstrip().endswith("works"),
                f"altes Fenster: Haken {feld!r} endet ohne Grund: {kasten.text()!r}",
            )
    h.bild("5_altes_im_fenster")
    yield 800  # erst dann steht die Seite in ihrer Größe (sonst lagen die Zeilen im Bild aufeinander)
    QtGui.QApplication.processEvents()
    bild_auf_grund("5_altes_fenster", p3.form)
    p3.reject()
    yield 500
    beta.altes_fenster_setzen(False)
