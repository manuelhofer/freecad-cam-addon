# 3D-Schruppen „Entlang“ so, wie der Bediener es wählt (seit 0.460.0 nur die Bahnrechnung geprüft):
# Manuels „testteil schräge“ mit dem Schaftfräser Ø 12 über den Assistenten anlegen, dann das
# kompakte Fenster der Operation „3D-Schruppen“ öffnen (Beta), im echten Auswahlfeld „Strategie“
# „Entlang“ wählen, OK. Geprüft: Bahn ohne Fehlersatz; gerade Zeilen längs X, je Flanke in einer
# Richtung (keine Ringe in Höhenlagen); im Prüfstand kein Abtrag im Eilgang oder Schnellvorschub,
# kein Schnitt ins Teil; die Wahl übersteht Speichern und Wiederöffnen; zurück auf „Automatisch“
# rechnet dieselbe Bahn wie vorher. Dann die Ablehnung: an einer Kuppel (keine durchlaufende
# Richtung) muss der Grund im Fenster stehen, das Fenster offen und die Bahn die alte bleiben.
# Bilder: 1_feld_vorher, 1_tooltip, 2_auswahl_offen, 2_feld_entlang(_im_fenster), 3_bahn_entlang
# (_gross), 3_bahn_oben/_vorn/_seite, 4_nach_oeffnen, 5_ablehnung(_im_fenster); bahn_entlang.txt.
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
    h.pruefe(
        fenster.lbl_aenderungen.isVisible() and "1 Änderung" in fenster.lbl_aenderungen.text(),
        f"Änderungshinweis nach der Wahl: {fenster.lbl_aenderungen.text()!r}",
    )
    h.bild("2_feld_entlang", fenster.form)
    h.bild("2_feld_entlang_im_fenster")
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
    h.pruefe(entlang != automatik, "Entlang rechnet dieselbe Bahn wie die Automatik")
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
    beta.beta_setzen(False)
    gui_start.beta_umgeschaltet()
    yield 300
    FreeCAD.closeDocument(kuppel.Name)
    yield 300
