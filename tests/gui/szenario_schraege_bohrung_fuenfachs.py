# Manuels Testteil mit der schrägen Bohrung an der 5-Achs-Maschine (Manuel, 2026-11-27: „auf der 5 achs
# ... da geht das mit dem schrägen loch ja eh mit schrägstellen des tisches“): Als Maschine nur die
# 5-Achs-Beispielmaschine Tisch/Tisch, die Wand der Bohrung gewählt. Der Assistent bietet NICHT die drei
# 3-Achs-Schritte an, sondern sagt „… schräg: „Anlegen“ legt dafür eine Ebene an“; „Anlegen“ legt die
# Ebene an, der Assistent darin fräst die Bohrung senkrecht zur Ebene („Bohrung fräsen“).
# Bilder: 1_grundjob, 2_in_der_ebene, 3_angelegt.
# ZEITLIMIT: 900
import os
import tempfile

import FreeCAD
import FreeCADGui as Gui


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:  # Sprachwahl beim ersten Start
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 500

    import camaddon
    from camaddon import beispielmaschine, gui_bearbeitung
    from camaddon import maschinenspeicher as ms
    from camaddon import schraege_bohrung_bahn as sbb
    from camaddon import schwenken as sw
    from camaddon import werkzeuge as wz

    wz.Bibliothek(wz.testkiste()).speichern()
    ms.speichern([])
    ordner = tempfile.mkdtemp()
    asm, _maschine = beispielmaschine.lade(beispielmaschine.TISCH_TISCH)
    yield from h.warte_auf(lambda: FreeCAD.ActiveDocument is asm.Document)
    asm.Document.saveAs(os.path.join(ordner, "fuenfachs.FCStd"))
    yield 300
    for dokument in list(FreeCAD.listDocuments().values()):
        FreeCAD.closeDocument(dokument.Name)
    yield 500

    datei = os.path.join(
        camaddon.ADDON_ORDNER, "beispiele", "testteil_schräge_bohrung_mit_rundnutfraeser.FCStd"
    )
    doc = FreeCAD.openDocument(datei)
    doc.UndoMode = 1
    yield 1500
    teil = doc.getObject("Body")
    wand = sbb.schraege_bohrungen(teil.Shape)[0].name
    Gui.activateWorkbench("CAMWorkbench")
    Gui.ActiveDocument.ActiveView.viewIsometric()
    Gui.SendMsgToActiveView("ViewFit")
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, teil.Name, wand)
    yield 500
    gui_bearbeitung.nullpunkt_vorgeben(None)
    Gui.runCommand("CamAddon_Bearbeitung")
    yield from h.warte_auf(lambda: gui_bearbeitung.BearbeitungPanel.offen is not None, 60000)
    yield 2000
    a = gui_bearbeitung.BearbeitungPanel.offen
    h.pruefe(a is not None and a.job is not None, "kein Assistent oder kein Job")
    if a is None or a.job is None:
        return
    job = a.job
    if wand not in a.gewaehlte:
        a.flaeche_umschalten(wand)
    a.seite_zeigen(1)
    yield 3000
    aktiv = sorted(b.s.kennung for b in a.aktive_bloecke())
    print("F5 grundjob", repr(a.schwenken_text.text()), "verborgen", a.schwenken_zeile.isHidden(),
          "aktiv", aktiv, flush=True)  # fmt: skip
    h.pruefe(
        not any(k.startswith("schraeg_") for k in aktiv), f"3-Achs-Schritte an der 5-Achs: {aktiv}"
    )
    h.pruefe(
        not a.schwenken_zeile.isHidden() and "schräg" in a.schwenken_text.text(),
        f"keine Zeile zum Schwenken: {a.schwenken_text.text()!r}",
    )
    h.bild("1_grundjob")
    h.pruefe(a.accept() is True, "„Anlegen“ im Grundjob ging nicht")
    yield from h.warte_auf(
        lambda: gui_bearbeitung.BearbeitungPanel.offen not in (None, a)
        and gui_bearbeitung.BearbeitungPanel.offen.job is not None,
        60000,
    )
    ebenen = sw.ebenen_von(job)
    h.pruefe(len(ebenen) == 1, f"Ebenen: {[e.Label for e in ebenen]}")
    b = gui_bearbeitung.BearbeitungPanel.offen
    if not ebenen or b is None:
        return
    yield from h.warte_auf(
        lambda: b.aktive_bloecke() and all(k.vorschau is not None for k in b.aktive_bloecke()),
        180000,
    )
    in_ebene = [(k.s.kennung, k.ergebnis.text(), k.hinweis.text()) for k in b.aktive_bloecke()]
    print("F5 ebene", ebenen[0].Label, in_ebene, flush=True)
    h.pruefe(bool(in_ebene), "in der Ebene ist nichts angehakt")
    h.pruefe(
        not any(k.startswith("schraeg_") for k, _e, _h in in_ebene), f"in der Ebene: {in_ebene}"
    )
    Gui.SendMsgToActiveView("ViewFit")
    yield 500
    h.bild("2_in_der_ebene")
    h.pruefe(b.accept() is True, "„Anlegen“ in der Ebene ging nicht")
    yield 3000
    yield from h.warte_auf(lambda: not doc.isTouched(), 300000)
    ops = [o.Label for o in ebenen[0].Operations.Group]
    print("F5 ops", ops, flush=True)
    h.pruefe(bool(ops), "keine Operation in der Ebene")
    Gui.Selection.clearSelection()
    Gui.SendMsgToActiveView("ViewFit")
    yield 800
    h.bild("3_angelegt")
