# Allgemeines Szenario „Durchsicht“: ein Teil öffnen, Werkzeuge
# wählen, „Bearbeitung“, Rohteil (optional mit Maßen), „Alles vorschlagen“, anlegen, den Job
# speichern und jede Operation durchsehen (durchsicht.py: Kennzahlen und Bild je Operation).
#
# Umgebung: TEIL=<Pfad .FCStd/.stl/.step>  KISTE=testkiste|starter (Vorgabe testkiste)
# TORUS=1 (dazu T5 Torus Ø 12 R 3 wie im Szenario „testteil schräge“)  ROHTEIL=x,y,z[,aufmass]
# WERKSTOFF=<Text im Namen>  AN=<kennung,…> (diese Strategien zusätzlich anhaken)
# AUS=<kennung,…> (abhaken)  NUR=<FaceN,…> (nur diese Flächen wählen und mit „Weiter“ durch die
# Schritte)
# Bilder: 0_teil, 2_uebersicht, 3_vorschau, 4_angelegt; der Job: job.FCStd; die Durchsicht:
# durchsicht/ (durchsicht.txt, durchsicht.json, je Operation ein PNG).
# ZEITLIMIT: 1500
import html
import os
import re
import time

import FreeCAD
import FreeCADGui as Gui

NEUES_FENSTER = True


def _klar(text):
    text = re.sub(r"<br\s*/?>|</tr>|</p>|</li>", "\n", text or "")
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"[ \t]+", " ", html.unescape(text)).strip()


def _iso(doc):
    try:
        FreeCAD.setActiveDocument(doc.Name)
        Gui.getDocument(doc.Name).activeView().viewIsometric()
    except Exception:  # noqa: BLE001 – ohne Ansicht (z. B. eine Assembly vorn)
        pass


def _liste(name):
    return [n for n in os.environ.get(name, "").replace(" ", "").split(",") if n]


def schritte(h):
    aus = os.environ["CAMADDON_AUSGABE"]
    prot = open(os.path.join(aus, "protokoll.txt"), "w", encoding="utf-8")  # noqa: SIM115
    t0 = time.time()

    def log(*teile):
        zeile = f"[{time.time() - t0:6.1f}] " + " ".join(str(t) for t in teile)
        prot.write(zeile + "\n")
        prot.flush()
        print("DSZ", zeile, flush=True)

    yield 500
    erster = h.modal()
    if erster is not None:
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 500

    from camaddon import gui_bearbeitung
    from camaddon import gui_bearbeitung_beta as beta
    from camaddon import werkzeuge as wz
    from camaddon import werkzeugkiste as wk

    kiste = wz.starterkiste() if os.environ.get("KISTE") == "starter" else wz.testkiste()
    if os.environ.get("TORUS") == "1":
        torus = wz.Werkzeug(
            nummer=5, name="Torus 12 R3", art=wz.TORUSFRAESER, durchmesser=12.0, eckradius=3.0,
            schneiden=4, schneidenlaenge=26.0, schneidstoff=wz.VHM,
        )  # fmt: skip
        wk.richtwerte_eintragen(torus)
        kiste = [w for w in kiste if w.nummer != 5] + [torus]
    wz.Bibliothek(kiste).speichern()
    log("werkzeuge", [wz.zeile(w) for w in kiste])
    pfad = os.environ["TEIL"]
    endung = os.path.splitext(pfad)[1].lower()
    if endung == ".fcstd":
        doc = FreeCAD.openDocument(pfad)
    else:
        doc = FreeCAD.newDocument("Teil")
        if endung == ".stl":
            import Mesh

            Mesh.insert(pfad, doc.Name)
        else:
            import ImportGui

            ImportGui.insert(pfad, doc.Name)
    doc.UndoMode = 1
    yield 1500
    im_job = set()
    for o in doc.Objects:
        if hasattr(o, "Operations") and hasattr(o, "Model"):
            im_job |= {x.Name for x in o.Model.Group} | {o.Stock.Name} if o.Stock else set()
            im_job |= {x.Name for x in o.Model.Group}

    def passt(o):
        if o.Name in im_job or o.Name.startswith("Stock") or o.TypeId.startswith("Path::"):
            return False
        if o.TypeId.startswith("Mesh::"):
            return True
        if not (hasattr(o, "Shape") and o.Shape.Solids):
            return False
        return o.TypeId == "PartDesign::Body" or (
            o.TypeId.startswith("Part::")
            and not any(x.TypeId == "PartDesign::Body" for x in o.InList)
        )

    koerper = sorted((o for o in doc.Objects if passt(o)),
                     key=lambda o: (not getattr(o, "Visibility", True),
                                    o.TypeId != "PartDesign::Body"))  # fmt: skip
    wahl = os.environ.get("KOERPER")
    if wahl:
        koerper = [doc.getObject(wahl)] + koerper
    teil = koerper[0]
    log("teil", teil.Name, teil.Label, teil.TypeId)
    Gui.activateWorkbench("CAMWorkbench")
    _iso(doc)
    Gui.SendMsgToActiveView("ViewFit")
    yield 500
    h.bild("0_teil")
    Gui.Selection.clearSelection()
    nur = _liste("NUR")
    if nur:
        for n in nur:
            Gui.Selection.addSelection(doc.Name, teil.Name, n)
    else:
        Gui.Selection.addSelection(doc.Name, teil.Name)
    yield 500
    gui_bearbeitung.nullpunkt_vorgeben(None)
    Gui.runCommand("CamAddon_Bearbeitung")
    yield from h.warte_auf(lambda: gui_bearbeitung.BearbeitungPanel.offen is not None, 60000)
    yield 2000
    panel = gui_bearbeitung.BearbeitungPanel.offen
    if panel is None or panel.job is None:
        log("KEIN PANEL/JOB")
        h.pruefe(False, "kein Fenster")
        return
    job = panel.job
    werkstoff = os.environ.get("WERKSTOFF", "").strip()
    if werkstoff:
        box = panel.wahl_werkstoff
        for i in range(box.count()):
            if werkstoff.lower() in box.itemText(i).lower():
                box.setCurrentIndex(i)
                break
        yield 1000
    roh = [w for w in os.environ.get("ROHTEIL", "").split(",") if w]
    if roh:
        panel.knopf_rohteil_masse.setChecked(True)
        yield 300
        for feld, wert in zip(
            ("x", "y", "z", "aufmass"), roh + ["0"] * (4 - len(roh)), strict=True
        ):
            if feld in panel.felder_masse:
                panel.felder_masse[feld].setText(wert)
                panel.felder_masse[feld].editingFinished.emit()
        yield 1500
    kasten = job.Stock.Shape.BoundBox
    log("rohteil", round(kasten.XLength, 2), round(kasten.YLength, 2), round(kasten.ZLength, 2))

    def gerechnet(p):
        return not p.vorschau_laeuft() and all(
            b.vorschau is not None or not b.aktiv() or b.gerechnet for b in p.bloecke
        )

    if nur:
        for _schritt in range(10):
            if panel.seite() == beta.UEBERSICHT:
                break
            if not (panel.knopf_weiter.isVisible() and panel.knopf_weiter.isEnabled()):
                break
            panel.knopf_weiter.click()
            yield 1500
            yield from h.warte_auf(lambda: gerechnet(panel), 600000)
    else:
        panel.knopf_alles.click()
        yield 1500
    yield from h.warte_auf(lambda: gerechnet(panel), 600000)
    yield 2000
    an, ab = _liste("AN"), _liste("AUS")
    if an or ab:
        for b in panel.bloecke:
            if b.s.kennung in an and b.moeglich and not b.haken.isChecked():
                b.haken.setChecked(True)
                log("angehakt", b.s.kennung)
            if b.s.kennung in ab and b.haken.isChecked():
                b.haken.setChecked(False)
                log("abgehakt", b.s.kennung)
        yield 2000
        yield from h.warte_auf(lambda: gerechnet(panel), 600000)
        yield 2000
    for b in panel.bloecke:
        if b.aktiv() or (b.moeglich and _klar(b.hinweis.text())):
            f = b.fraeser()
            log("[x]" if b.aktiv() else "[ ]", b.s.kennung, "|", f and wz.zeile(f), "|",
                _klar(b.ergebnis.text())[:200], "|", _klar(b.hinweis.text())[:200], "|",
                b.zeit)  # fmt: skip
    log("übersicht:", _klar(panel.uebersicht_text.text())[:1500])
    h.bild("2_uebersicht", panel.form)
    _iso(doc)
    Gui.SendMsgToActiveView("ViewFit")
    yield 800
    h.bild("3_vorschau")
    # Erst fertig rechnen lassen: Solange die Zeiten noch kommen, ist „Anlegen“ grau (an der Gabel
    # z_gabel stand es nach 18 s noch auf „Rechnet noch“).
    yield from h.warte_auf(
        lambda: gerechnet(panel) and "Rechnet noch" not in panel.uebersicht_text.text(), 120000
    )
    if not panel.knopf_fertig.isEnabled():
        log("ANLEGEN GRAU:", _klar(panel.anlegen_text.text()))
        h.pruefe(False, "Anlegen grau")
        return
    yield from h.warte_auf(
        lambda: gerechnet(panel) and "Rechnet noch" not in panel.uebersicht_text.text(), 120000
    )
    ok = panel.accept()
    log("anlegen", ok)
    yield 3000
    yield from h.warte_auf(lambda: not doc.isTouched(), 600000)
    fenster = getattr(beta.FertigFenster, "offen", None)
    if fenster is not None:
        yield from h.warte_auf(lambda: fenster.fertig, 300000)  # noqa: B023
        fenster.close()
        yield 500
    # Weitere Aufspannungen/Ebenen, die „Anlegen“ selbst öffnet (z. B. „Aufspannung 1 von 3: das
    # Teil 6° gekippt …“): dort wieder „Alles vorschlagen“ und „Anlegen“ – höchstens WEITERE mal.
    vorher_panel = panel
    for k in range(int(os.environ.get("WEITERE", "4"))):
        yield from h.warte_auf(
            lambda: gui_bearbeitung.BearbeitungPanel.offen is not None
            and gui_bearbeitung.BearbeitungPanel.offen is not vorher_panel,  # noqa: B023
            20000,
        )
        neu = gui_bearbeitung.BearbeitungPanel.offen
        if neu is None or neu is vorher_panel:
            break
        yield 2000
        log(f"weitere Aufspannung {k + 1}:", _klar(neu.anleitung.text())[:400])
        h.bild(f"5_weitere_{k + 1}_start", neu.form)
        neu.knopf_alles.click()
        yield 1500
        yield from h.warte_auf(lambda: gerechnet(neu), 600000)  # noqa: B023
        yield 2000
        for b in neu.bloecke:
            if b.aktiv() or (b.moeglich and _klar(b.hinweis.text())):
                f = b.fraeser()
                log("  ", "[x]" if b.aktiv() else "[ ]", b.s.kennung, "|", f and wz.zeile(f), "|",
                    _klar(b.ergebnis.text())[:200], "|", _klar(b.hinweis.text())[:200])  # fmt: skip
        h.bild(f"5_weitere_{k + 1}_uebersicht", neu.form)
        if not neu.knopf_fertig.isEnabled():
            log("  ANLEGEN GRAU:", _klar(neu.anlegen_text.text()))
            neu.reject()
            yield 1000
            break
        yield from h.warte_auf(
            lambda: gerechnet(neu)  # noqa: B023
            and "Rechnet noch" not in neu.uebersicht_text.text(),  # noqa: B023
            120000,
        )
        log("  anlegen", neu.accept())
        yield 3000
        yield from h.warte_auf(lambda: not doc.isTouched(), 600000)
        fenster = getattr(beta.FertigFenster, "offen", None)
        if fenster is not None:
            yield from h.warte_auf(lambda: fenster.fertig, 300000)  # noqa: B023
            fenster.close()
            yield 500
        vorher_panel = neu
    for o in job.Operations.Group:
        tc = getattr(o, "ToolController", None)
        log("OP", o.Label, "|", tc and tc.Label, "| Sätze", len(o.Path.Commands), "| Zeit",
            getattr(o, "CycleTime", ""))  # fmt: skip
    Gui.Selection.clearSelection()
    _iso(doc)
    Gui.SendMsgToActiveView("ViewFit")
    yield 1000
    h.bild("4_angelegt")
    try:
        doc.saveAs(os.path.join(aus, "job.FCStd"))
    except Exception as e:  # noqa: BLE001
        log("speichern ging nicht", e)
    from camaddon import durchsicht as ds

    t = time.time()
    alle = ds.dokument_ansehen(doc, os.path.join(aus, "durchsicht"))
    log("durchsicht", f"{time.time() - t:.1f} s")
    for j in alle:
        for o in j["ops"]:
            log("DS", o["zeile"])
    h.pruefe(True, "")
    prot.close()
