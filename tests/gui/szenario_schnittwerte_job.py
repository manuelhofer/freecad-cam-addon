# „Schnittwerte in den Job“ (W-002 Stufe 2): Werkstoff vom Rohteil (1.4301),
# TC mit Werkzeug aus der Bibliothek „CAM-Addon“ bekommt den Einsatz aus
# seinem Namen, ein fremdes Werkzeug bleibt unberührt; „Übernehmen“ setzt
# Drehzahl und Vorschübe und im Adaptiv Schrittweite und Zustelltiefe, Strg+Z
# nimmt es zurück. Die Einsätze der Werkzeugarten finden ihre Operation: der
# Planfräser „Planen“ in der Fläche (mit Schrittweite und Zustelltiefe), der
# Zentrierbohrer „Zentrieren“ in der Bohrung – mit vollem Eintauchvorschub.
# Dann (D-30): FreeCADs „TC: 5mm Endmill“ und „TC fremd“ benutzt keine
# Operation – der Dialog sagt es, „Entfernen“ nimmt beide samt Werkzeug aus
# dem Job, Strg+Z holt sie zurück. Zum Schluss: Der Dialog schlägt vor, womit
# man zuletzt gesetzt hat – den Einsatz auch gegen den Namen des TC, von zwei
# Werkstoffen mit der Nummer des Rohteils den vom letzten Mal.
import FreeCAD
import FreeCADGui as Gui
from PySide import QtCore, QtGui


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 300
    QtCore.QLocale.setDefault(QtCore.QLocale(QtCore.QLocale.German, QtCore.QLocale.Germany))

    import Materials
    import Part  # noqa: F401 – für „Part::Box“
    from Path.Main import Job
    from Path.Op import Adaptive, Drilling, MillFace
    from Path.Tool import Controller
    from Path.Tool.camassets import cam_assets

    from camaddon import gui_job_schnittwerte as gj
    from camaddon import job_schnittwerte as js
    from camaddon import uebergabe_werkzeuge as ue
    from camaddon import werkstoffe as ws
    from camaddon import werkzeuge as wz

    fraeser = wz.Werkzeug(
        nummer=3, durchmesser=12, schneiden=3, schneidenlaenge=26, eintauchwinkel=3
    )
    fraeser.schnittwerte[wz.ALLE] = [
        wz.Einsatz(art=wz.VOLLNUT, ae=12, ap=3, vc=120, fz=0.05),
        wz.Einsatz(art=wz.DYNAMISCH, ae=1.2, ap=25, vc=120, fz=0.15),
    ]
    fraeser.eigene_anlegen("1.4301")[0].vc = 80
    planfraeser = wz.Werkzeug(nummer=5, art=wz.PLANFRAESER, durchmesser=50, schneiden=5)
    planfraeser.schnittwerte[wz.ALLE] = [
        wz.Einsatz(art=wz.EIGEN, name="Sonder"),
        wz.Einsatz(art=wz.PLANEN, ae=37.5, ap=2, vc=200, fz=0.15),
    ]
    zentrierer = wz.Werkzeug(nummer=7, art=wz.ZENTRIERBOHRER, durchmesser=2.5, schneiden=2)
    zentrierer.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.ZENTRIEREN, vc=20, fz=0.05)]
    bibliothek = wz.Bibliothek([fraeser, planfraeser, zentrierer])
    bibliothek.speichern()
    ue.uebergeben(bibliothek)

    # Ohne Dokument und Job: kein grauer Knopf, sondern ein Satz, was fehlt (D-02).
    QtCore.QTimer.singleShot(0, lambda: Gui.runCommand("CamAddon_SchnittwerteJob"))
    yield 500
    meldung = h.modal()
    h.pruefe(
        isinstance(meldung, QtGui.QMessageBox) and "keinem offenen Dokument" in meldung.text(),
        f"ohne Job: {meldung.text() if meldung else None!r}",
    )
    if meldung is not None:
        meldung.accept()
    yield 300

    dok = FreeCAD.newDocument("Teil")
    dok.UndoMode = 1
    quader = dok.addObject("Part::Box", "Quader")
    dok.recompute()
    job = Job.Create("Job", [quader])
    # Anlegen, solange der Job nur einen TC hat – sonst fragt FreeCAD, welchen.
    adaptiv = Adaptive.Create("Adaptiv", parentJob=job)
    flaeche = MillFace.Create("Fläche", parentJob=job)
    bohrung = Drilling.Create("Bohrung", parentJob=job)
    uuid = ue.freecad_werkstoffe()["1.4301"][0]
    job.Stock.ShapeMaterial = Materials.MaterialManager().getMaterial(uuid)
    bit = cam_assets.get(f"toolbit://camaddon_{fraeser.kennung}").attach_to_doc(doc=dok)
    tc1 = Controller.Create("T3 Schruppen dynamisch", tool=bit, toolNumber=3)
    job.Proxy.addToolController(tc1)
    tc2 = Controller.Create("TC fremd", toolNumber=9)  # FreeCADs Standard-Schaftfräser
    job.Proxy.addToolController(tc2)
    neue_tc = {}
    for werkzeug, name, operation in (
        (planfraeser, "TC Planfräser", flaeche),
        (zentrierer, "TC Zentrierbohrer", bohrung),
    ):
        bit = cam_assets.get(f"toolbit://camaddon_{werkzeug.kennung}").attach_to_doc(doc=dok)
        neue_tc[name] = Controller.Create(name, tool=bit, toolNumber=werkzeug.nummer)
        job.Proxy.addToolController(neue_tc[name])
        operation.ToolController = neue_tc[name]
    adaptiv.ToolController = tc1
    dok.recompute()
    vorher = (tc1.SpindleSpeed, tc2.SpindleSpeed)
    yield 500

    befehl = Gui.Command.get("CamAddon_SchnittwerteJob")
    h.pruefe(
        befehl is not None and befehl.isActive(), "Befehl nicht aktiv, obwohl es einen Job gibt"
    )
    QtCore.QTimer.singleShot(0, lambda: Gui.runCommand("CamAddon_SchnittwerteJob"))
    yield 1000
    d = gj.SchnittwerteJobDialog.offen
    h.pruefe(d is not None and d.isVisible(), "Dialog geht nicht auf")
    if d is None:
        return
    h.pruefe(d.werkstoff == "1.4301", f"Werkstoff: {d.werkstoff!r}")
    zeilen = {d.tabelle.item(z, gj.TC).text(): z for z in range(d.tabelle.rowCount())}
    z1, z2 = zeilen.get("T3 Schruppen dynamisch"), zeilen.get("TC fremd")
    h.pruefe(z1 is not None and z2 is not None, f"Zeilen: {sorted(zeilen)}")
    if z1 is None or z2 is None:
        return
    einsatz = d.tabelle.cellWidget(z1, gj.EINSATZ).currentText()
    h.pruefe(einsatz == "Schruppen dynamisch", f"vorgeschlagen: {einsatz!r}")
    werte = (d.tabelle.item(z1, gj.N).text(), d.tabelle.item(z1, gj.VF).text())
    h.pruefe(werte == ("3183", "1432"), f"n/vf: {werte}")
    zustellung = d.tabelle.item(z1, gj.ZUSTELLUNG).text()
    # Das Adaptiv hat hier keine Basisgeometrie – FreeCAD rechnet dann keine Bahn.
    h.pruefe(
        zustellung
        == "Adaptiv: 10 % · 25 mm · Helix 3° · keine Bahn – der Operation fehlt noch die Fläche oder Kante",
        f"Zustellung: {zustellung!r}",
    )
    h.pruefe(d.tabelle.item(z2, gj.ZUSTELLUNG).text() == "", "fremder TC mit Zustellung")
    # Planen gehört in die Fläche – auch aus der zweiten Zeile; Zentrieren in die Bohrung.
    for name, einsatz_soll, zustellung_soll in (
        (
            "TC Planfräser",
            "Planen",
            "Fläche: 75 % · 2 mm · keine Bahn – der Operation fehlt noch die Fläche oder Kante",
        ),
        ("TC Zentrierbohrer", "Zentrieren", ""),
    ):
        z = zeilen.get(name)
        h.pruefe(z is not None, f"{name} fehlt: {sorted(zeilen)}")
        if z is None:
            continue
        einsatz = d.tabelle.cellWidget(z, gj.EINSATZ).currentText()
        h.pruefe(einsatz == einsatz_soll, f"{name}: vorgeschlagen {einsatz!r}")
        zustellung = d.tabelle.item(z, gj.ZUSTELLUNG).text()
        h.pruefe(zustellung == zustellung_soll, f"{name}: Zustellung {zustellung!r}")
    h.pruefe(not d.tabelle.cellWidget(z2, gj.EINSATZ).isEnabled(), "fremdes Werkzeug wählbar")
    h.pruefe("nicht in der Werkzeugverwaltung" in d.tabelle.item(z2, gj.WERKZEUG).text(), "fremd")
    h.bild("1_dialog", d)

    # A machine that can only do 1000 mm/min: the row says so, the hint has the value of the tool table.
    echte_grenze, js.vorschub_grenze = js.vorschub_grenze, lambda _job: 1000.0
    d.waehle_einsatz(z1, 0)
    d.waehle_einsatz(z1, 1)
    yield 100
    zelle = d.tabelle.item(z1, gj.VF)
    h.pruefe(
        zelle.text().startswith("1000") and "Maschine" in zelle.text(),
        f"begrenzt: {zelle.text()!r}",
    )
    h.pruefe("1432" in zelle.toolTip(), f"begrenzt, Hinweis: {zelle.toolTip()!r}")
    h.bild("1b_vorschub_begrenzt", d)
    js.vorschub_grenze = echte_grenze

    # Vollnut gewählt: für 1.4301 mit vc 80.
    d.waehle_einsatz(z1, 0)
    yield 100
    h.pruefe(
        d.tabelle.item(z1, gj.N).text() == "2122",
        f"Vollnut 1.4301: {d.tabelle.item(z1, gj.N).text()}",
    )
    d.waehle_einsatz(z1, 1)
    d.knoepfe.button(QtGui.QDialogButtonBox.Ok).click()
    yield 800
    meldung = h.modal()
    if isinstance(meldung, QtGui.QMessageBox):
        h.pruefe(
            "Gesetzt: 3 Werkzeug-Controller, dazu Schrittweite und Zustelltiefe in: Adaptiv,"
            " Fläche." in meldung.text(),
            f"Meldung: {meldung.text()!r}",
        )
        h.bild("2_meldung", meldung)
        meldung.accept()
    else:
        h.pruefe(False, f"keine Meldung nach Übernehmen: {meldung}")
    yield 300
    h.pruefe(tc1.SpindleSpeed == 3183, f"TC 1: {tc1.SpindleSpeed} U/min")
    h.pruefe(round(float(tc1.HorizFeed.getValueAs("mm/min"))) == 1432, f"TC 1: {tc1.HorizFeed}")
    h.pruefe(
        round(float(tc1.VertFeed.getValueAs("mm/min"))) == 473, f"TC 1 senkrecht: {tc1.VertFeed}"
    )
    h.pruefe(tc2.SpindleSpeed == vorher[1], "fremder TC verändert")
    h.pruefe(flaeche.StepOver == 75, f"Fläche Schrittweite: {flaeche.StepOver}")
    h.pruefe(float(flaeche.StepDown.getValueAs("mm")) == 2, f"Fläche: {flaeche.StepDown}")
    # Zentrieren: n = 20 000 / (π · 2,5) = 2546, vf = 2546 · 2 · 0,05 – senkrecht voll.
    zentrier_tc = neue_tc["TC Zentrierbohrer"]
    senkrecht = round(float(zentrier_tc.VertFeed.getValueAs("mm/min")))
    h.pruefe(
        zentrier_tc.SpindleSpeed == 2546 and senkrecht == 255,
        f"Zentrierbohrer: {zentrier_tc.SpindleSpeed}, {senkrecht}",
    )
    h.pruefe(float(adaptiv.StepDown.getValueAs("mm")) == 25, f"Adaptiv: {adaptiv.StepDown}")
    helix = getattr(adaptiv, "HelixMaxRampAngle", None) or adaptiv.HelixAngle
    h.pruefe(abs(float(helix.getValueAs("deg")) - 3) < 1e-9, f"Helixwinkel: {helix}")
    dok.undo()
    h.pruefe(tc1.SpindleSpeed == vorher[0], "Strg+Z nimmt es nicht zurück")

    # Werkzeug-Controller hinzufügen: Menü je Werkzeug mit seinen Einsätzen.
    QtCore.QTimer.singleShot(0, lambda: Gui.runCommand("CamAddon_SchnittwerteJob"))
    yield 1000
    d = gj.SchnittwerteJobDialog.offen
    h.pruefe(d is not None and d.isVisible(), "Dialog geht nicht wieder auf")
    if d is None:
        return
    d._menue_tc_neu_fuellen()
    werkzeuge = [a for a in d.menue_tc_neu.actions() if a.text().startswith("T3")]
    h.pruefe(len(d.menue_tc_neu.actions()) == 3, "Menü: je Werkzeug mit Einsätzen eines")
    h.pruefe(len(werkzeuge) == 1 and werkzeuge[0].menu() is not None, "Menü der Werkzeuge")
    if len(werkzeuge) != 1 or werkzeuge[0].menu() is None:
        return
    einsaetze = {a.text(): a for a in werkzeuge[0].menu().actions()}
    h.pruefe(
        sorted(einsaetze) == ["Schruppen dynamisch", "Vollnut"], f"Einsätze: {sorted(einsaetze)}"
    )
    einsaetze["Vollnut"].trigger()
    yield 500
    zeilen = {d.tabelle.item(z, gj.TC).text(): z for z in range(d.tabelle.rowCount())}
    h.pruefe("T3 Vollnut" in zeilen, f"neuer TC fehlt: {sorted(zeilen)}")
    if "T3 Vollnut" in zeilen:
        z = zeilen["T3 Vollnut"]
        h.pruefe(
            d.tabelle.cellWidget(z, gj.EINSATZ).currentText() == "Vollnut",
            f"Einsatz des neuen TC: {d.tabelle.cellWidget(z, gj.EINSATZ).currentText()!r}",
        )
        h.pruefe("2122" in d.tabelle.item(z, gj.JETZT).text(), "neuer TC ohne Drehzahl")
    h.bild("3_tc_neu", d)

    # Anderen Werkstoff wählen und am Rohteil eintragen.
    h.pruefe(d.knopf_am_rohteil.isHidden(), "„Am Rohteil eintragen“ für den Werkstoff, den es hat")
    d.wahl_werkstoff.setCurrentIndex(d.wahl_werkstoff.findData("1.0503"))
    yield 200
    h.pruefe(not d.knopf_am_rohteil.isHidden(), "„Am Rohteil eintragen“ fehlt für C45")
    d.knopf_am_rohteil.click()
    yield 300
    h.pruefe("1.0503" in d.herkunft.text(), f"Herkunft: {d.herkunft.text()!r}")
    h.pruefe(d.knopf_am_rohteil.isHidden(), "Knopf nach dem Eintragen noch da")
    h.bild("4_am_rohteil", d)
    d.reject()
    yield 300

    # Unbenutzte fremde Controller (D-30): ein Klick entfernt sie samt Werkzeug – in einem
    # eigenen Aufruf des Dialogs, denn alles in einem Aufruf ist für FreeCAD ein Schritt
    # Rückgängig (der Befehl hält die Transaktion offen, bis der Dialog zu ist).
    objekte_vorher = sorted(o.Name for o in dok.Objects)
    QtCore.QTimer.singleShot(0, lambda: Gui.runCommand("CamAddon_SchnittwerteJob"))
    yield 1000
    d = gj.SchnittwerteJobDialog.offen
    h.pruefe(d is not None and d.isVisible(), "Dialog geht zum Entfernen nicht auf")
    if d is None:
        return
    h.pruefe(d.zeile_unbenutzt.isVisible(), "kein Hinweis auf unbenutzte Controller")
    text = d.unbenutzt.text()
    h.pruefe("„TC: 5mm Endmill“" in text and "„TC fremd“" in text, f"unbenutzt: {text!r}")
    h.bild("5_unbenutzt", d)
    d.knopf_unbenutzt_weg.click()
    yield 500
    namen = [tc.Label for tc in job.Tools.Group]
    h.pruefe("TC: 5mm Endmill" not in namen and "TC fremd" not in namen, f"nach Entfernen: {namen}")
    h.pruefe(d.tabelle.rowCount() == len(namen), "Tabelle nicht neu aufgebaut")
    h.pruefe(not d.zeile_unbenutzt.isVisible(), "Hinweis nach dem Entfernen noch da")
    uebrig = [n for n in ("Endmill", "Body") if dok.getObject(n) is not None]
    h.pruefe(not uebrig, f"Werkzeug oder Körper bleiben: {uebrig}")
    d.reject()
    yield 300
    dok.undo()
    dok.recompute()
    yield 300
    h.pruefe(
        sorted(o.Name for o in dok.Objects) == objekte_vorher,
        "Strg+Z holt die Controller nicht vollständig zurück",
    )

    # Gemerkt: „T3 Schruppen dynamisch“ mit Vollnut gesetzt, mit dem mitgelieferten C45 –
    # obwohl ein eigener Werkstoff mit derselben Nummer vor ihm steht.
    eigener = ws.Werkstoff("eigen-1", nummer="1.0503", kurzname="C45 eigen", eigen=True)
    bibliothek.eigene_werkstoffe.append(eigener)
    bibliothek.speichern()
    QtCore.QTimer.singleShot(0, lambda: Gui.runCommand("CamAddon_SchnittwerteJob"))
    yield 1000
    d = gj.SchnittwerteJobDialog.offen
    h.pruefe(d is not None and d.isVisible(), "Dialog geht zum Merken nicht auf")
    if d is None:
        return
    h.pruefe(d.werkstoff == "eigen-1", f"eigener Werkstoff nicht vorn: {d.werkstoff!r}")
    d.wahl_werkstoff.setCurrentIndex(d.wahl_werkstoff.findData("1.0503"))
    yield 200
    zeilen = {d.tabelle.item(z, gj.TC).text(): z for z in range(d.tabelle.rowCount())}
    d.waehle_einsatz(zeilen["T3 Schruppen dynamisch"], 0)
    d.knoepfe.button(QtGui.QDialogButtonBox.Ok).click()
    yield 800
    meldung = h.modal()
    if isinstance(meldung, QtGui.QMessageBox):
        meldung.accept()
    yield 300
    QtCore.QTimer.singleShot(0, lambda: Gui.runCommand("CamAddon_SchnittwerteJob"))
    yield 1000
    d = gj.SchnittwerteJobDialog.offen
    h.pruefe(d is not None and d.isVisible(), "Dialog geht nach dem Merken nicht auf")
    if d is None:
        return
    h.pruefe(d.werkstoff == "1.0503", f"Werkstoff vom letzten Mal: {d.werkstoff!r}")
    h.pruefe(
        d.herkunft.text().startswith("Vom Rohteil des Jobs, wie beim letzten Mal: 1.0503"),
        f"Herkunft: {d.herkunft.text()!r}",
    )
    zeilen = {d.tabelle.item(z, gj.TC).text(): z for z in range(d.tabelle.rowCount())}
    einsatz = d.tabelle.cellWidget(zeilen["T3 Schruppen dynamisch"], gj.EINSATZ).currentText()
    h.pruefe(einsatz == "Vollnut", f"gemerkter Einsatz: {einsatz!r}")
    h.bild("6_gemerkt", d)
    d.reject()
    yield 300
