# „Wie soll die Rinne werden?“ an der 3-Achs-Fräse (Manuel, 2026-11-28: „ich persönlich würde wenn
# ich eine kugel habe es schätzungsweise von oben fräsen in stufen … mit einerm runden fräser der
# nen radius von 4 hat abzeilen“, „wenn ich ne runden fröser mit r10 habe .. muss auch das auf
# einmal durchfräsen angeboten werden“, „oder eben man legt es auf die seite“).
# Leiste 150 × 60 × 30 mit einer Kehlnut R 10 (20 breit, 10 tief), einmal quer (Achse Y bei x 40),
# einmal längs (Achse X bei y 30); Starterkiste, Kugel Ø 8 (R 4) und Kugel Ø 20 (R 10).
# 1. quer, „Alles vorschlagen“: Die Frage steht da, „Von oben abzeilen“ gewählt (Kugel R 4),
#    „durchfahren“ und „auf die Seite“ wählbar. „Durchfahren“: Kugel R 10 im 3D-Schlichten, das
#    3D-Schruppen fräst mit einem Schaftfräser bis Ø 15 vor. „Seite“: die Rinne in einer eigenen
#    Aufspannung. Zurück auf „oben“, Anlegen: 3D-Schlichten mit Stufen; Durchsicht.
# 2. quer, „durchfahren“ angelegt: „Rinne vorfräsen T…“ und 3D-Schlichten T… einmal durch.
# 3. längs, die Kugel R 10 darf die Vollnut: „ohne Vorfräsen“, kein 3D-Schruppen der Rinne.
# 4. quer, „seite“ angelegt: die nächste Aufspannung öffnet, die Rinne gewählt; dort räumt „Räumen“
#    die offene Aussparung in Lagen, „Schlichten danach“ macht die Rundung – keine Kontur (sie
#    schnitt in Ringen von innen her in voller Breite, 36 % Luft, 57 mm doppelt); Durchsicht ohne
#    „AUFFÄLLIG“.
# 5. eine Kehle R 8 am Fuß einer Wand (ein Viertelkreis) ist keine Rinne: keine Frage.
# Bilder je Teil: <n>_frage (Schritt Schruppen), <n>_angelegt; Durchsicht in durchsicht_<n>/.
# ZEITLIMIT: 1500
import os

import FreeCAD
import FreeCADGui as Gui
import Part

NEUES_FENSTER = True  # „Bearbeitung“ in Schritten
V = FreeCAD.Vector


def _leiste(laengs):
    leiste = Part.makeBox(150, 60, 30)
    if laengs:
        rinne = Part.makeCylinder(10, 170, V(-10, 30, 30), V(1, 0, 0))
    else:
        rinne = Part.makeCylinder(10, 80, V(40, -10, 30), V(0, 1, 0))
    return leiste.cut(rinne).removeSplitter()


def _kehle():
    absatz = Part.makeBox(150, 60, 30).cut(Part.makeBox(80, 60, 15, V(0, 0, 15)))
    kanten = [
        e
        for e in absatz.Edges
        if abs(e.BoundBox.XMin - 80) < 1e-6 and abs(e.BoundBox.XMax - 80) < 1e-6
        and abs(e.BoundBox.ZMin - 15) < 1e-6 and abs(e.BoundBox.ZMax - 15) < 1e-6
    ]  # fmt: skip
    return absatz.makeFillet(8, kanten)


def _bibliothek(vollnut):
    from camaddon import werkzeuge as wz
    from camaddon import werkzeugkiste as wk

    kugeln = []
    for nummer, d in ((6, 8.0), (7, 20.0)):
        kugel = wz.Werkzeug(
            nummer=nummer, name=f"Kugel {d:g}", art=wz.KUGELFRAESER, durchmesser=d, schneiden=2,
            schneidenlaenge=2 * d, schaft=d, schneidstoff=wz.VHM,
        )  # fmt: skip
        wk.richtwerte_eintragen(kugel)
        if vollnut and d == 20.0:
            # Wie „+ Einsatz → Vollnut“ in der Werkzeugverwaltung (werkzeuge.EINSAETZE_VON_HAND).
            h_arten = wz.einsatzarten(wz.KUGELFRAESER)
            assert wz.VOLLNUT in h_arten, h_arten
            for liste in kugel.schnittwerte.values():
                vorlage = next((e for e in liste if e.vc > 0 and e.fz > 0), None)
                if vorlage is not None:
                    liste.append(
                        wz.Einsatz(art=wz.VOLLNUT, ae=d, ap=15.0, vc=vorlage.vc, fz=vorlage.fz)
                    )
        kugeln.append(kugel)
    wz.Bibliothek(wz.starterkiste() + kugeln).speichern()


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:  # Sprachwahl beim ersten Start
        erster.liste.setCurrentIndex(erster.liste.findData("de"))
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(","))
        erster.accept()
    yield 500

    from camaddon import durchsicht as ds
    from camaddon import gui_bearbeitung
    from camaddon import gui_bearbeitung_beta as beta
    from camaddon import schlichten3d as s3op
    from camaddon import werkzeuge as wz

    aus = os.environ["CAMADDON_AUSGABE"]
    Gui.activateWorkbench("CAMWorkbench")

    def oeffnen(name, laengs, form=None):
        doc = FreeCAD.newDocument(name)
        doc.UndoMode = 1
        teil = doc.addObject("Part::Feature", "Leiste")
        teil.Shape = form if form is not None else _leiste(laengs)
        doc.recompute()
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(doc.Name, teil.Name)
        return doc, teil

    def gerechnet(panel):
        return not panel.vorschau_laeuft() and all(
            b.vorschau is not None or not b.aktiv() or b.gerechnet for b in panel.bloecke
        )

    def zeigen(panel, marke):
        frage = panel.frage_rinne
        zustand = {
            k: (frage.knoepfe[k].isEnabled(), frage.knoepfe[k].isChecked(), frage.zeiten[k].text())
            for k in frage.knoepfe
        }
        print("KN", marke, panel._weg.get("rinne"), zustand, flush=True)
        print("KN   saetze", {k: frage.saetze[k].text() for k in frage.saetze}, flush=True)
        print("KN   hinweis", repr(panel.rinne_hinweis.text()), flush=True)
        for b in panel.bloecke:
            if b.aktiv():
                werkzeug = b.fraeser()
                print("KN  ", b.s.titel(), werkzeug and wz.zeile(werkzeug),
                      repr(b.ergebnis.text()), b.zeit, flush=True)  # fmt: skip
        return zustand

    def starten(doc):
        gui_bearbeitung.nullpunkt_vorgeben(None)
        Gui.runCommand("CamAddon_Bearbeitung")
        yield from h.warte_auf(lambda: gui_bearbeitung.BearbeitungPanel.offen is not None, 60000)
        yield 2000
        panel = gui_bearbeitung.BearbeitungPanel.offen
        h.pruefe(panel is not None and panel.job is not None, f"{doc.Name}: kein Fenster")
        if panel is None or panel.job is None:
            return None
        panel.knopf_alles.click()
        yield 1500
        yield from h.warte_auf(lambda: gerechnet(panel), 600000)
        yield 3000
        return panel

    def waehlen(panel, weg):
        panel.frage_rinne.knoepfe[weg].setChecked(True)
        yield 1500
        yield from h.warte_auf(lambda: gerechnet(panel), 600000)
        yield 3000

    def anlegen(panel, doc, nummer):
        panel.seite_zeigen(beta.UEBERSICHT)
        yield 1500
        yield from h.warte_auf(lambda: gerechnet(panel), 300000)
        yield 2000
        vorher = {o.Name for o in panel.job.Operations.Group}
        job = panel.job
        h.pruefe(panel.accept(), f"{nummer}: Anlegen ging nicht")
        yield 3000
        yield from h.warte_auf(lambda: not doc.isTouched(), 300000)
        yield 2000
        fenster = getattr(beta.FertigFenster, "offen", None)
        if fenster is not None:
            yield from h.warte_auf(lambda: fenster.fertig, 300000)
            fenster.close()
            yield 500
        neu = [o for o in job.Operations.Group if o.Name not in vorher]
        for o in neu:
            print("KN op", nummer, o.Label, len(o.Path.Commands), getattr(o, "Stufen", None),
                  flush=True)  # fmt: skip
        return neu

    def ansehen(doc, nummer):
        Gui.Selection.clearSelection()
        Gui.SendMsgToActiveView("ViewFit")
        yield 1000
        h.bild(f"{nummer}_angelegt")
        alle = ds.dokument_ansehen(doc, os.path.join(aus, f"durchsicht_{nummer}"))
        for j in alle:
            for o in j["ops"]:
                print("KN DS", nummer, o["zeile"], flush=True)
        return alle

    # --- 1: quer – die drei Wege, angelegt „von oben“ --------------------------------------------
    _bibliothek(vollnut=False)
    doc, teil = oeffnen("RinneQuer", laengs=False)
    yield 500
    panel = yield from starten(doc)
    if panel is None:
        return
    form = panel._form_im_job()
    rinne = panel._rinne(form)
    h.pruefe(rinne is not None and abs(rinne.radius - 10.0) < 1e-6, f"Rinne: {rinne}")
    frage = panel.frage_rinne
    zustand = zeigen(panel, "1 oben")
    h.pruefe(not frage.widget.isHidden(), "keine Frage „Wie soll die Rinne werden?“")
    h.pruefe(zustand["oben"][1], "„Von oben abzeilen“ nicht vorgewählt")
    h.pruefe(zustand["durch"][0], "„Durchfahren“ nicht wählbar, obwohl die Kugel R 10 da ist")
    h.pruefe(zustand["seite"][0], "„Auf die Seite legen“ nicht wählbar")
    kugel = panel.schlichten3d.fraeser()
    h.pruefe(kugel is not None and kugel.durchmesser == 8.0, f"3D-Schlichten mit {kugel}")
    h.pruefe(panel.schlichten3d.aktiv(), "3D-Schlichten nicht angehakt")
    h.pruefe(
        not set(rinne.flaechen) & set(panel._flaechen(panel.schruppen3d, form)),
        "3D-Schruppen fräst die Rinne (in Höhenlagen) – sie gehört dem Entlangfahren",
    )
    panel.seite_zeigen(beta.ERSTER_ABSCHNITT + beta.SCHRUPPEN)
    yield 1500
    h.bild("1_frage", panel.form)

    yield from waehlen(panel, "durch")
    zeigen(panel, "1 durch")
    kugel = panel.schlichten3d.fraeser()
    h.pruefe(kugel is not None and kugel.durchmesser == 20.0, f"durch: 3D-Schlichten mit {kugel}")
    schaft = panel.schruppen3d.fraeser()
    h.pruefe(
        panel.schruppen3d.aktiv() and schaft is not None and schaft.durchmesser <= 15.0,
        f"durch: kein Vorfräsen mit schmalem Schaftfräser ({schaft and schaft.durchmesser})",
    )
    h.bild("1_durch", panel.form)

    yield from waehlen(panel, "seite")
    zeigen(panel, "1 seite")
    h.pruefe(
        set(rinne.flaechen) <= set(panel._geschwenkt(panel._form_im_job())),
        "seite: die Rinne nicht in der eigenen Aufspannung",
    )
    h.bild("1_seite", panel.form)

    yield from waehlen(panel, "oben")
    neu = yield from anlegen(panel, doc, 1)
    s3 = [o for o in neu if s3op.ist_schlichten3d(o)]
    h.pruefe(len(s3) == 1 and float(s3[0].Stufen) > 0, "1: kein 3D-Schlichten mit Stufen")
    yield from ansehen(doc, 1)
    FreeCAD.closeDocument(doc.Name)
    yield 500

    # --- 2: quer – „durchfahren“ mit Vorfräsen ---------------------------------------------------
    doc, teil = oeffnen("RinneDurch", laengs=False)
    yield 500
    panel = yield from starten(doc)
    if panel is None:
        return
    yield from waehlen(panel, "durch")
    zeigen(panel, "2 durch")
    neu = yield from anlegen(panel, doc, 2)
    vor = [o for o in neu if "Rinne" in o.Label]
    h.pruefe(len(vor) == 1, f"2: kein „Rinne vorfräsen“: {[o.Label for o in neu]}")
    s3 = [o for o in neu if s3op.ist_schlichten3d(o) and o not in vor]
    h.pruefe(len(s3) == 1 and float(s3[0].Stufen) == 0, "2: Kugel R 10 nicht einmal durch")
    # Unter dem Vorgefrästen (Ø ≤ 15, Aufmaß des 3D-Schruppens) bleibt ein Rest im Grund: Die Kugel
    # nimmt ihn in Schritten (RinneRest), nicht in einem Zug.
    h.pruefe(
        len(s3) == 1 and float(getattr(s3[0], "RinneRest", 0.0)) > 0.5,
        f"2: Rest im Grund nicht gemerkt ({s3 and getattr(s3[0], 'RinneRest', None)})",
    )
    if len(s3) == 1:
        hoehen = sorted(
            {
                round(c.Parameters["Z"], 3)
                for c in s3[0].Path.Commands
                if c.Name in ("G1", "G01") and "Z" in c.Parameters
            }
        )
        print("KN   durch Höhen", hoehen, "Rest", float(s3[0].RinneRest), flush=True)
    yield from ansehen(doc, 2)
    FreeCAD.closeDocument(doc.Name)
    yield 500

    # --- 3: längs – die Kugel R 10 darf die Vollnut ----------------------------------------------
    _bibliothek(vollnut=True)
    doc, teil = oeffnen("RinneLaengs", laengs=True)
    yield 500
    panel = yield from starten(doc)
    if panel is None:
        return
    rinne = panel._rinne(panel._form_im_job())
    h.pruefe(rinne is not None and abs(rinne.achse[0]) > 0.99, f"längs: Rinne {rinne}")
    yield from waehlen(panel, "durch")
    zeigen(panel, "3 vollnut")
    h.pruefe("Vollnut" in panel.frage_rinne.saetze["durch"].text(), "3: Satz ohne „Vollnut“")
    h.pruefe(
        not (rinne and set(rinne.flaechen) & set(panel._flaechen(panel.schruppen3d,
                                                                 panel._form_im_job()))),
        "3: mit Vollnut trotzdem vorgefräst",
    )  # fmt: skip
    panel.seite_zeigen(beta.ERSTER_ABSCHNITT + beta.SCHRUPPEN)
    yield 1500
    h.bild("3_frage", panel.form)
    neu = yield from anlegen(panel, doc, 3)
    h.pruefe(not [o for o in neu if "Rinne" in o.Label], "3: vorgefräst trotz Vollnut")
    yield from ansehen(doc, 3)
    FreeCAD.closeDocument(doc.Name)
    yield 500

    # --- 4: quer – auf die Seite gelegt ----------------------------------------------------------
    _bibliothek(vollnut=False)
    doc, teil = oeffnen("RinneSeite", laengs=False)
    yield 500
    panel = yield from starten(doc)
    if panel is None:
        return
    yield from waehlen(panel, "seite")
    zeigen(panel, "4 seite")
    print("KN   schwenken", repr(panel.schwenken_text.text()), flush=True)
    erster = panel
    yield from anlegen(panel, doc, 4)
    yield from h.warte_auf(
        lambda: gui_bearbeitung.BearbeitungPanel.offen is not None
        and gui_bearbeitung.BearbeitungPanel.offen is not erster,
        30000,
    )
    yield 2000
    neu = gui_bearbeitung.BearbeitungPanel.offen
    h.pruefe(neu is not None and neu is not erster, "4: keine eigene Aufspannung geöffnet")
    if neu is not None and neu is not erster:
        folge = getattr(neu, "folge_text", None)
        print("KN   folge", folge and repr(folge.text()), sorted(neu.gewaehlte), flush=True)
        yield from h.warte_auf(lambda: gerechnet(neu), 600000)
        yield 3000
        zeigen(neu, "4 aufspannung")
        h.bild("4_aufspannung", neu.form)
        h.pruefe(
            neu.raeumen.aktiv() and not neu.kontur.aktiv(),
            "4: in der Aufspannung auf der Seite nicht „Räumen“ statt der Kontur",
        )
        h.pruefe(neu.schlichten_danach.aktiv(), "4: die Rundung ohne „Schlichten danach“")
        h.pruefe(neu.knopf_fertig.isEnabled(), "4: „Anlegen“ geht in der zweiten Aufspannung nicht")
        seite = []
        if neu.knopf_fertig.isEnabled():
            seite = yield from anlegen(neu, doc, 5)
        else:
            neu.reject()
            yield 1000
        h.pruefe(
            any("Räumen" in o.Label for o in seite) and not any("Kontur" in o.Label for o in seite),
            f"4: auf der Seite angelegt: {[o.Label for o in seite]}",
        )
    alle = yield from ansehen(doc, 4)
    for j in alle or []:
        for o in j["ops"]:
            h.pruefe(not o["auffaellig"], f"4: Durchsicht {j['job']}: {o['zeile']}")
    FreeCAD.closeDocument(doc.Name)
    yield 500

    # --- 5: eine Kehle am Fuß einer Wand – keine Rinne, keine Frage ------------------------------
    doc, teil = oeffnen("Kehle", False, form=_kehle())
    yield 500
    panel = yield from starten(doc)
    if panel is None:
        return
    h.pruefe(panel._rinne(panel._form_im_job()) is None, "5: die Kehle gilt als Rinne")
    h.pruefe(
        panel.frage_rinne.widget.isHidden(), "5: Frage „Wie soll die Rinne werden?“ an der Kehle"
    )
    panel.seite_zeigen(beta.ERSTER_ABSCHNITT + beta.SCHRUPPEN)
    yield 1500
    h.bild("5_kehle", panel.form)
    panel.reject()
    yield 1000
    FreeCAD.closeDocument(doc.Name)
    yield 300
