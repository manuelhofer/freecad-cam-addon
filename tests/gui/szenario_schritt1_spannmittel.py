# Schritt 1 ohne Job (Manuel, 2026-11-28, an „testteil schräge“): Das Teil ist offen, nichts gewählt,
# der Assistent „Bearbeitung“ startet. Ein Schraubstock aus der Liste gewählt – er steht sofort im Bild
# um das Teil („ich hab jetzt mal den schunk ausgewählt … bekommen wir das hin das der angezeigt
# wird ???“), und „Weiter“ oben ist so wenig grau wie „Weiter“ unten („warum ist das obere weiter
# ausgegraut und unten nicht ??“).
# Bilder: 1_ohne_spannmittel, 2_im_schraubstock.
# ZEITLIMIT: 300
import os

import FreeCAD
import FreeCADGui as Gui

NEUES_FENSTER = True


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.accept()
    yield 500

    import camaddon
    from camaddon import gui_bearbeitung
    from camaddon import gui_bearbeitung_beta as beta
    from camaddon import spannmittel as sm
    from camaddon import werkzeuge as wz

    wz.Bibliothek(wz.testkiste()).speichern()
    # Ein Schraubstock aus dem Katalog in die Sammlung (das Profil ist leer).
    sammlung = sm.Sammlung()
    for reihe in sm.katalog_reihen():
        if reihe.art != sm.SCHRAUBSTOCK:
            continue
        passt = [g for g in reihe.groessen if g["masse"].get("backenbreite", 0) >= 100]
        if passt:
            sammlung.dazu(sm.aus_katalog(reihe, passt[0]))
            break
    sammlung.speichern()
    datei = os.path.join(camaddon.ADDON_ORDNER, "beispiele", "testteil schräge.FCStd")
    FreeCAD.openDocument(datei)
    yield 1500
    Gui.activateWorkbench("CAMWorkbench")
    Gui.ActiveDocument.ActiveView.viewIsometric()
    Gui.SendMsgToActiveView("ViewFit")
    Gui.Selection.clearSelection()
    yield 500
    Gui.runCommand("CamAddon_Bearbeitung")
    yield from h.warte_auf(lambda: gui_bearbeitung.BearbeitungPanel.offen is not None, 60000)
    yield 2000
    panel = gui_bearbeitung.BearbeitungPanel.offen
    h.pruefe(isinstance(panel, beta.BetaPanel), f"nicht in Schritten: {type(panel).__name__}")
    if not isinstance(panel, beta.BetaPanel):
        return
    h.pruefe(panel.job is None, "es gibt schon einen Job")
    oben = panel.knopf_anlegen()
    h.pruefe(panel.knopf_weiter.isEnabled(), "„Weiter“ unten ist grau")
    h.pruefe(oben is not None and oben.isEnabled(), "„Weiter“ oben ist grau")
    h.bild("1_ohne_spannmittel")
    wahl = panel.wahl_spannmittel
    texte = [wahl.itemText(i) for i in range(wahl.count())]
    print(ascii(f"S1 Spannmittel: {texte}"))
    h.pruefe(len(texte) >= 2, f"kein Spannmittel in der Liste: {texte}")
    if len(texte) < 2:
        return
    index = 1
    wahl.setCurrentIndex(index)
    wahl.activated.emit(index)
    yield 1500
    auf = panel._beta_aufspannung
    h.pruefe(auf is not None and auf.spannmittel is not None, "nichts gewählt")
    tisch = panel._tisch
    h.pruefe(tisch is not None and tisch.wurzel is not None, "kein Bild unter dem Teil")
    if auf is not None and tisch is not None:
        h.pruefe(tisch.stand[1] == repr(auf.als_dict()), "der Schraubstock steht nicht im Bild")
        form = sm.koerper_am_kasten(auf, panel._tisch_kasten())
        kasten = panel._tisch_kasten()
        print(ascii(f"S1 Schraubstock z {form.BoundBox.ZMin:.1f} … {form.BoundBox.ZMax:.1f}"))
        # Die Backen reichen über die Unterseite des Teils (es steckt darin), nicht über es hinaus.
        h.pruefe(kasten[2] < form.BoundBox.ZMax < kasten[5], "das Teil steckt nicht in den Backen")
    Gui.ActiveDocument.ActiveView.viewIsometric()
    Gui.SendMsgToActiveView("ViewFit")
    yield 800
    h.bild("2_im_schraubstock")
    panel.reject()
    yield 500
