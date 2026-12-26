# Rundgewinde an einer dickeren Stange (2026-12-25): Das Teil aus tests/rundgewinde_teil.py (Gewinde
# Ø 40) in der Stange Ø 45 an der Beispiel-Drehmaschine. „Rundum schruppen“ (T3 Schaftfräser Ø 10,
# Aufmaß 0,3) ist an und läuft vor dem Rundgewinde: Die Rundung stuft ab dem, was es stehen lässt,
# statt den Mantel in der Luft noch einmal abzufahren. Haken weg: „→ Rundung …“ zählt von selbst mehr
# Bahnen (ab der rohen Stange), wieder an: wie zuvor; ein kürzerer Überlauf des Schruppens ebenso.
# „Anlegen“: Die Operation hat genau die Bahnen der Vorschau. Schaltet man danach im Job das
# Schruppen ab, rechnet die Rundung von selbst neu, ab der rohen Stange.
import os
import sys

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
    from camaddon import fraeserform as ff
    from camaddon import rundgewinde_operation as ro
    from camaddon import vierachs_operation as vo
    from camaddon import werkzeuge as wz

    bibliothek = wz.Bibliothek()
    halter = bibliothek.neuer_halter("vdi30_radial")
    for nummer, art, d, z, einsatz in (
        (1, wz.KUGELFRAESER, 4.0, 2, wz.Einsatz(art=wz.SCHLICHTEN, ae=0.4, ap=0.5, vc=100, fz=0.03)),
        (2, wz.RADIENFRAESER, 3.0, 2, wz.Einsatz(art=wz.VERRUNDEN, ae=0.5, ap=0.5, vc=80, fz=0.03)),
        (3, wz.SCHAFTFRAESER, 10.0, 4, wz.Einsatz(art=wz.SCHRUPPEN, ae=4.0, ap=2.0, vc=100, fz=0.05)),
    ):  # fmt: skip
        t = bibliothek.neues_werkzeug()
        t.nummer, t.art, t.durchmesser, t.schneiden = nummer, art, d, z
        if art == wz.RADIENFRAESER:
            t.profilradius, t.spitzen_d = 0.5, 2.0
        t.laenge_spindelnase, t.halter = 100.0, halter.kennung
        t.schnittwerte[wz.ALLE] = [einsatz]
    bibliothek.speichern()

    asm, _maschine = beispielmaschine.lade(beispielmaschine.DREHMASCHINE)
    yield from h.warte_auf(lambda: FreeCAD.ActiveDocument is asm.Document)
    yield 300
    doc = FreeCAD.newDocument("Rundgewinde")
    doc.UndoMode = 1
    teil = rt.rundgewinde(doc)
    Gui.activateWorkbench("CAMWorkbench")
    Gui.ActiveDocument.ActiveView.viewIsometric()
    Gui.SendMsgToActiveView("ViewFit")
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, teil.Name, rt.stirn_von(teil))
    yield 500
    QtCore.QTimer.singleShot(0, lambda: Gui.runCommand("CamAddon_Vierachs"))
    yield from h.warte_auf(lambda: gui_vierachs.VierachsPanel.offen is not None, 30000, 20)
    panel = gui_vierachs.VierachsPanel.offen
    h.pruefe(panel is not None, "kein Fenster")
    if panel is None:
        return
    yield from h.warte_auf(lambda: panel.job is not None, 120000, 50)
    panel.feld_stange.setText("45")
    yield from h.warte_auf(lambda: not panel._uhr.isActive(), 3000)
    yield from h.warte_auf(lambda: not (panel.einfahren and panel.einfahren.laeuft()), 3000)
    yield from h.warte_auf(lambda: panel.knopf_weiter.isEnabled(), 120000, 50)
    panel.knopf_weiter.click()
    yield from h.warte_auf(lambda: panel.seite == 2, 60000, 20)
    block = panel.rundgewinde
    yield from h.warte_auf(lambda: block.gewinde is not None, 240000)
    for kasten in (panel.mit_plan, panel.mit_entgraten, panel.mit_schlichten):
        if kasten.isChecked():
            kasten.setChecked(False)

    def ruhe():
        yield 400
        yield from h.warte_auf(
            lambda: not panel.rechnet_noch() and block.ergebnis is not None, 240000, 50
        )

    def oben():
        """Wo die oberste Stufe der Vorschau beginnt."""
        return max(r for _u, r in block.ergebnis.lagen_rundung) + 0.5

    yield from ruhe()
    h.pruefe(block.an() and panel.mit_schruppen.isChecked(), "Rundgewinde oder Schruppen nicht an")
    mit = block.ergebnis.rundung.wendel_bahnen
    print("Mit Schruppen:", block.ergebnis_text.text())
    h.pruefe(20.3 <= oben() < 20.4, f"mit Schruppen: Stufen ab {oben()}")
    h.bild("1_mit_schruppen", panel.form)
    panel.mit_schruppen.setChecked(False)
    yield from ruhe()
    ohne = block.ergebnis.rundung.wendel_bahnen
    print("Ohne Schruppen:", block.ergebnis_text.text())
    h.pruefe(abs(oben() - 22.5) < 1e-6 and ohne > mit, f"ohne Schruppen: ab {oben()}, {ohne}")
    h.bild("2_ohne_schruppen", panel.form)
    panel.mit_schruppen.setChecked(True)
    yield from ruhe()
    h.pruefe(block.ergebnis.rundung.wendel_bahnen == mit, "Haken wieder an: andere Bahnen")
    panel.felder_schruppen["ueberlauf"].setText("1")
    yield from ruhe()
    h.pruefe(abs(oben() - 22.5) < 1e-6, f"Schruppen endet zu kurz: Stufen ab {oben()}")
    panel.felder_schruppen["ueberlauf"].setText("")
    yield from ruhe()
    lagen = list(block.ergebnis.lagen_rundung)
    kanten = list(block.ergebnis.lagen_kanten)

    job = panel.job
    yield from h.warte_auf(lambda: panel.knopf_fertig.isEnabled(), 60000)
    panel.knopf_fertig.click()  # Anlegen
    yield from h.warte_auf(lambda: gui_vierachs.VierachsPanel.offen is None, 120000)
    yield 2000
    ops = [o for o in job.Operations.Group if vo.ist_rundum(o)]
    h.pruefe(
        [vo.ist_schruppen(o) for o in ops] == [True, False, False], f"Job: {[o.Label for o in ops]}"
    )
    schrupp, rundung, kante = ops
    g = ro.gewinde_der_operation(rundung)
    plan = ro.plan_der_operation(rundung, g, ff.kugel(2.0), job=job).lagen
    h.pruefe(
        len(plan) == len(lagen) == rundung.Bahnen and np.allclose(plan, lagen),
        f"Vorschau {len(lagen)}, Operation {len(plan)} / {rundung.Bahnen} Bahnen",
    )
    h.pruefe(kante.Bahnen == len(kanten), f"Kanten: Vorschau {len(kanten)}, {kante.Bahnen}")
    h.pruefe(not ro.veraltete(job), "nach „Anlegen“ veraltet")
    h.bild("3_angelegt")
    # Das Schruppen im Job abgeschaltet: Die Rundung rechnet von selbst neu.
    schrupp.Active = False
    doc.recompute()
    yield from h.warte_auf(lambda: rundung.Bahnen != mit, 60000)
    h.pruefe(rundung.Bahnen == ohne, f"abgeschaltet: {rundung.Bahnen} statt {ohne} Bahnen")
    h.bild("4_schruppen_aus")
