# „Nullpunkt eintragen …“ in „Programm schreiben“, wenn „Auf der Maschine prüfen“ schon offen ist:
# 1. Das Fenster ist offen, man steht wieder im Teil (dort ist es nicht zu sehen): Der Knopf holt es
#    nach vorn.
# 2. Zwei Teile offen, das Fenster gehört zu Teil Eins, das Programm zu Teil Zwei: Der Nullpunkt
#    landet in Zwei, in Eins bleibt stehen, was dort eingetragen war.
# 3. Das Einrichtblatt rechnet mit der Maschine des Jobs, auch wenn sie zu ist – danach ist sie wieder
#    zu und dasselbe Dokument aktiv: „Programm schreiben“ fragt nicht, welches Dokument gemeint ist.
import os
import shutil
import tempfile

import FreeCAD
import FreeCADGui as Gui
from PySide import QtCore


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:  # Sprachwahl beim ersten Start
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 500

    import Path.Main.Job as PathJob

    from camaddon import beispielmaschine, gui_programm, gui_reichweite
    from camaddon import einrichtblatt as eb
    from camaddon import hoehenfeld as hf
    from camaddon import job_schnittwerte as js
    from camaddon import raeumen as ra
    from camaddon import reichweite as rw
    from camaddon import schwenken as sw
    from camaddon import uebergabe_werkzeuge as ue
    from camaddon import vierachs_rohteil as vr
    from camaddon import werkzeuge as wz
    from camaddon.gui_schwenken import maschine_fuer

    ordner = tempfile.mkdtemp()
    asm, _maschine = beispielmaschine.lade(beispielmaschine.TISCH_TISCH)
    pfad_maschine = os.path.join(ordner, "fuenfachs.FCStd")
    asm.Document.saveAs(pfad_maschine)
    fraeser = wz.standardwerkzeug()
    bibliothek = wz.Bibliothek([fraeser])
    bibliothek.speichern()
    ue.uebergeben(bibliothek)
    schruppen = next(e for e in fraeser.einsaetze(wz.ALLE) if e.art == wz.SCHRUPPEN)

    # --- Zwei Teile mit je einer geschwenkten Ebene, für eine Steuerung ohne Schwenkzyklus --------
    addon = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    eins = FreeCAD.openDocument(os.path.join(addon, "beispiele", "schwenkteil_5achs.FCStd"))
    pfad_eins, pfad_zwei = (os.path.join(ordner, f"{n}.FCStd") for n in ("Eins", "Zwei"))
    eins.saveAs(pfad_eins)
    FreeCAD.setActiveDocument(eins.Name)
    job = PathJob.Create("Job", [eins.getObject("Schwenkteil")])
    job.Stock.ExtZpos = 1.0
    eins.recompute()
    rw.merke_maschine(job, pfad_maschine)
    gui_programm.steuerung_merken(job, "linuxcnc")
    klon = vr.modell(job).Shape
    schraege = max(
        (
            f"Face{i + 1}"
            for i, f in enumerate(klon.Faces)
            if (n := sw.aussennormale(f)) is not None and n.y < -0.4 and n.z > 0.8
        ),
        key=lambda n: klon.getElement(n).Area,
    )
    ebene = sw.lege_an(job, schraege, maschine_fuer(job)[0])
    tc = js.controller_ohne_transaktion(eins, ebene, fraeser, schruppen)
    eins.recompute()
    flaechen = [e.name for e in hf.ebenen_oben(vr.modell(ebene).Shape)]
    ra.lege_an(ebene, tc, schruppen.ap, schruppen.ae, flaechen=flaechen)
    eins.recompute()
    eins.save()
    shutil.copy(pfad_eins, pfad_zwei)
    zwei = FreeCAD.openDocument(pfad_zwei)
    job_zwei = zwei.getObject(job.Name)
    yield 500

    def programm(gemeint, auswahl=True):
        """„Programm schreiben“ für den Job – im Dokument seines Teils, wie von Hand."""
        gui_reichweite.zeige_dokument(gemeint.Document)
        yield 400
        Gui.Selection.clearSelection()
        if auswahl:
            Gui.Selection.addSelection(gemeint)
        yield 200
        bisher = gui_programm.ProgrammDialog.offen  # tritt beiseite, solange geprüft wird
        QtCore.QTimer.singleShot(0, lambda: Gui.runCommand("CamAddon_ProgrammSchreiben"))
        yield from h.warte_auf(
            lambda: gui_programm.ProgrammDialog.offen is not bisher or h.modal() is not None
        )
        frage = h.modal()
        h.pruefe(frage is None, "„Programm schreiben“ fragt, welches Dokument gemeint ist")
        if frage is not None:
            frage.reject()
            yield 300
            return
        d = gui_programm.ProgrammDialog.offen
        h.pruefe(d.job.Document is gemeint.Document, f"Programm für {d.job.Document.Label}")
        yield from h.warte_auf(lambda: d.knopf_nullpunkt.isVisible(), 15000)

    def druecken(d):
        """Der Knopf; danach „Auf der Maschine prüfen“, wenn es zu sehen ist – sonst None."""
        h.pruefe(d.knopf_nullpunkt.isVisible(), f"kein Knopf: {d.hinweise.text()!r}")
        QtCore.QTimer.singleShot(0, d.knopf_nullpunkt.click)
        yield from h.warte_auf(
            lambda: not d.isVisible()
            and (p := gui_reichweite.PruefPanel.offen) is not None
            and p.form.isVisible(),
            15000,
        )
        yield 500

    # --- 1. Schon offen, aber man steht wieder im Teil --------------------------------------------
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(job)
    QtCore.QTimer.singleShot(0, lambda: Gui.runCommand("CamAddon_AufMaschinePruefen"))
    yield from h.warte_auf(lambda: gui_reichweite.PruefPanel.offen is not None, 30000)
    yield 1000
    erstes = gui_reichweite.PruefPanel.offen
    h.pruefe(erstes is not None and erstes.job() is job, "„Auf der Maschine prüfen“ nicht offen")
    yield from programm(job)
    h.pruefe(not erstes.form.isVisible(), "das Fenster ist auch im Teil zu sehen")
    d = gui_programm.ProgrammDialog.offen
    yield from druecken(d)
    h.bild("1_wieder_vorn")
    h.pruefe(gui_reichweite.PruefPanel.offen is erstes, "ein zweites Fenster")
    h.pruefe(
        erstes.form.isVisible() and not d.isVisible() and erstes.job() is job,
        f"1.: Prüfen sichtbar {erstes.form.isVisible()}, Programm sichtbar {d.isVisible()}",
    )
    werte_eins = {"X": -77.0, "Y": -30.0, "Z": 61.0}
    for achse, wert in werte_eins.items():
        erstes.felder_nullpunkt[achse].setText(f"{wert:g}")

    # --- 2. Das offene Fenster gehört zu Teil Eins, das Programm zu Teil Zwei ------------------------
    yield from programm(job_zwei)
    d_zwei = gui_programm.ProgrammDialog.offen
    yield from druecken(d_zwei)
    h.bild("2_teil_zwei")
    zweites = gui_reichweite.PruefPanel.offen
    h.pruefe(
        zweites is not None and zweites.job().Document is zwei and zweites.form.isVisible(),
        "2.: das Fenster gehört nicht zu Teil Zwei oder ist nicht zu sehen",
    )
    werte_zwei = {"X": 5.0, "Y": 6.0, "Z": 40.0}
    if zweites is not None:
        for achse, wert in werte_zwei.items():
            zweites.felder_nullpunkt[achse].setText(f"{wert:g}")
        zweites.reject()
        yield from h.warte_auf(
            lambda: d_zwei.isVisible() and not d_zwei.knopf_nullpunkt.isVisible()
        )
        yield 500
    h.bild("2a_programm_zwei", d_zwei)
    eingetragen = [rw.eingetragener_nullpunkt(j) for j in (job, job_zwei)]
    h.pruefe(eingetragen == [werte_eins, werte_zwei], f"2.: Nullpunkte {eingetragen}")
    h.pruefe(
        d_zwei.isVisible() and not d_zwei.knopf_nullpunkt.isVisible(),
        f"2.: Programmfenster danach: {d_zwei.hinweise.text()!r}",
    )
    h.pruefe(FreeCAD.ActiveDocument is zwei, f"2.: aktiv {FreeCAD.ActiveDocument.Label}")
    d_zwei.reject()
    yield 300

    # --- 3. Das Einrichtblatt lässt das aktive Dokument und die geschlossene Maschine in Ruhe ---------
    FreeCAD.closeDocument(asm.Document.Name)
    rw.setze_nullpunkt(job_zwei, {})
    gui_reichweite.zeige_dokument(zwei)
    yield 500
    vorher = (
        FreeCAD.ActiveDocument.Name,
        Gui.ActiveDocument.Document.Name,
        sorted(FreeCAD.listDocuments()),
    )
    text = eb.blatt(job_zwei, "2026-12-26", "0", bibliothek).aufspannungen[0].drehachsen
    danach = (
        FreeCAD.ActiveDocument.Name,
        Gui.ActiveDocument.Document.Name,
        sorted(FreeCAD.listDocuments()),
    )
    h.pruefe("Von Achse A aus" in text, f"Einrichtblatt: {text!r}")
    h.pruefe(vorher == danach, f"3.: Dokumente vor dem Einrichtblatt {vorher}, danach {danach}")
    yield from programm(job_zwei, auswahl=False)
    d = gui_programm.ProgrammDialog.offen
    if d is not None:
        d.reject()
    yield 300
