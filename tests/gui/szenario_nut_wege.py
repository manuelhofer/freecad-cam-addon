# „Wie soll die Nut werden?“ (Manuel, 2026-11-28, zum Hals einer T-Nut 12 × 14 mit Ø 12: „14 tief
# auf einmal wird er nicht packen... Aber gibt dem User doch die Entscheidung an die Hand denken
# mehrere Durchgänge sind sinnvoll aber ich denke auch mit kleinem Fräser und hin und herfahren ist
# sinnvoll vor allem wenn's passen muss kann man das mit Aufmaß erstmal fahren dann messen dann
# aufnfetig mass fahren... Wichtig bei sowas ist finde ich immer das man einen auf maximal
# schneiden tiefe eine Leergang fahren kann bei dem Mass was man messen will“).
# Leiste 150 × 50 × 40: T-Nut längs (Hals 12 breit, 14 tief, z 26 … 40; Kopf 21 breit darunter)
# und eine Passfedernut 12 × 50, 6 tief daneben. Starterkiste und ein VHM Ø 8.
# 1. „Alles vorschlagen“: Der Hals ist eine Nut (keine Kontur), die Frage steht da, ohne Passung
#    „Passend“ vorgewählt (Ø 12). „Mit einem kleineren Fräser, mit Aufmaß“ gewählt: Ø 8,
#    „Schlichten danach“ mit Messstopp und Leergang. Wieder „Passend“: Nut mit dem Ø 12 ohne
#    Aufmaß, kein Messstopp.
# 2. „Passend“ angelegt: In der Durchsicht schneidet die Nut nirgends tiefer als 6 mm in voller
#    Breite (VOLLNUT_AP · D), nichts ins Fertigteil.
# 3. Mit „Passung – erst vorfräsen“ ist „klein“ vorgewählt; angelegt: Nut T… (Ø 8) → Leergang →
#    Messstopp → Wände auf Maß; der Leergang liegt am
#    Hals genau beim Aufmaß (Mitte 4,3 neben der Wand), nicht tiefer als die Wand; der Messstopp
#    nennt die Breite 11,4.
# 4. Ohne kleineren Fräser (nur Ø 12 und Planfräser): „klein“ grau, darunter der Satz und
#    „Fräser Ø 8 anlegen“ – angeklickt gilt „klein“ mit dem neuen Fräser.
# 5. Außenwand mit Passung: Platte 80 × 60 × 30 mit Tasche, „Schlichten danach“ mit „Passung – erst
#    vorfräsen“ und Messstopp: Wände vorfräsen → Leergang → Messstopp; der Leergang an der
#    Außenwand x 0 genau beim Aufmaß (Mitte bei −6,3), nicht tiefer als die Wand.
# Bilder: 1_frage, 1_passend, 2_angelegt, 3_angelegt, 4_fehlt, 4_angelegt_fraeser; Durchsicht in
# durchsicht_<n>/.
# ZEITLIMIT: 1500
import os

import FreeCAD
import FreeCADGui as Gui
import Part

NEUES_FENSTER = True  # „Bearbeitung“ in Schritten
V = FreeCAD.Vector


def _leiste():
    k = Part.makeBox(150, 50, 40)
    k = k.cut(Part.makeBox(152, 12, 15, V(-1, 19, 26)))  # der Hals
    k = k.cut(Part.makeBox(152, 21, 8, V(-1, 14.5, 18)))  # der Kopf
    feder = Part.makeBox(38, 12, 7, V(36, 3, 34))
    feder = feder.fuse(Part.makeCylinder(6, 7, V(36, 9, 34)))
    feder = feder.fuse(Part.makeCylinder(6, 7, V(74, 9, 34)))
    return k.cut(feder).removeSplitter()


def _bibliothek(mit_klein=True, nur_gross=False):
    from camaddon import werkzeuge as wz
    from camaddon import werkzeugkiste as wk

    kiste = wz.starterkiste()
    if nur_gross:
        kiste = [w for w in kiste if w.durchmesser >= 12.0]
    if mit_klein:
        acht = wz.Werkzeug(
            nummer=5, name="VHM 8", art=wz.SCHAFTFRAESER, durchmesser=8.0, schneiden=4,
            schneidenlaenge=20.0, schaft=8.0, schneidstoff=wz.VHM,
        )  # fmt: skip
        wk.richtwerte_eintragen(acht)
        kiste.append(acht)
    wz.Bibliothek(kiste).speichern()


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
    from camaddon import kontur as ko
    from camaddon import messstopp as ms
    from camaddon import nut as nu
    from camaddon import nut_bahn as nb
    from camaddon import werkzeuge as wz

    aus = os.environ["CAMADDON_AUSGABE"]
    Gui.activateWorkbench("CAMWorkbench")

    def oeffnen(name, form=None):
        doc = FreeCAD.newDocument(name)
        doc.UndoMode = 1
        teil = doc.addObject("Part::Feature", "Leiste")
        teil.Shape = form if form is not None else _leiste()
        doc.recompute()
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(doc.Name, teil.Name)
        return doc, teil

    def gerechnet(panel):
        return not panel.vorschau_laeuft() and all(
            b.vorschau is not None or not b.aktiv() or b.gerechnet for b in panel.bloecke
        )

    def zeigen(panel, marke):
        frage = panel.frage_nut
        zustand = {
            k: (frage.knoepfe[k].isEnabled(), frage.knoepfe[k].isChecked(), frage.zeiten[k].text())
            for k in frage.knoepfe
        }
        print("NW", marke, panel._weg.get("nut"), zustand, flush=True)
        print("NW   saetze", {k: frage.saetze[k].text() for k in frage.saetze}, flush=True)
        print("NW   hinweis", not panel.nut_hinweis.isHidden(), repr(panel.nut_hinweis.text()),
              repr(panel.nut_knopf.text()), flush=True)  # fmt: skip
        for b in panel.bloecke:
            if b.aktiv():
                werkzeug = b.fraeser()
                print("NW  ", b.s.titel(), werkzeug and wz.zeile(werkzeug),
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
        panel.frage_nut.knoepfe[weg].setChecked(True)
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
            print("NW op", nummer, o.Label, len(getattr(o, "Path", None).Commands), flush=True)
        return neu

    def ansehen(doc, nummer):
        Gui.Selection.clearSelection()
        Gui.SendMsgToActiveView("ViewFit")
        yield 1000
        h.bild(f"{nummer}_angelegt")
        alle = ds.dokument_ansehen(doc, os.path.join(aus, f"durchsicht_{nummer}"))
        for j in alle:
            for o in j["ops"]:
                print("NW DS", nummer, o["zeile"], flush=True)
        return alle

    def hals_waende(panel):
        form = panel._form_im_job()
        return [
            f"Face{i + 1}"
            for i, f in enumerate(form.Faces)
            if f.Surface.__class__.__name__ == "Plane"
            and abs(f.BoundBox.ZMin - 26.0) < 1e-6
            and abs(f.BoundBox.ZMax - 40.0) < 1e-6
            and f.BoundBox.YLength < 1e-6
        ]

    # --- 1: die Frage, vorbelegt „klein“; „passend“ gewählt ------------------------------------
    _bibliothek()
    doc, teil = oeffnen("NutWege")
    yield 500
    panel = yield from starten(doc)
    if panel is None:
        return
    form = panel._form_im_job()
    hals = hals_waende(panel)
    nuten = nb.nuten(form, hals)
    h.pruefe(
        len(hals) == 2 and len(nuten) == 1 and abs(nuten[0].radius - 6.0) < 1e-6,
        f"Hals der T-Nut keine Nut: {hals} {nuten}",
    )
    h.pruefe(panel.nut.aktiv(), "Nut nicht angehakt")
    h.pruefe(
        not set(hals) & set(panel._flaechen(panel.kontur, form)),
        "die Kontur fährt den Hals der T-Nut (in voller Breite)",
    )
    frage = panel.frage_nut
    # Ohne „Passung“ vorbelegt wie bis 0.407: der passende Ø 12 in Zustellungen (Zweifler
    # 2026-11-28 – „klein“ machte aus knapp 3 min an der Leiste still etwa 11).
    zustand = zeigen(panel, "1 vorbelegt")
    h.pruefe(not frage.widget.isHidden(), "keine Frage „Wie soll die Nut werden?“")
    h.pruefe(zustand["passend"][1], "ohne Passung „Passend“ nicht vorgewählt")
    h.pruefe(zustand["klein"][0], "„Mit einem kleineren Fräser“ nicht wählbar")
    fraeser = panel.nut.fraeser()
    h.pruefe(fraeser is not None and fraeser.durchmesser == 12.0, f"vorbelegt: Nut mit {fraeser}")
    yield from waehlen(panel, "klein")
    zustand = zeigen(panel, "1 klein")
    h.pruefe(zustand["klein"][1], "„Mit einem kleineren Fräser“ nicht gewählt")
    fraeser = panel.nut.fraeser()
    h.pruefe(fraeser is not None and fraeser.durchmesser == 8.0, f"Nut mit {fraeser}")
    danach = panel.schlichten_danach
    h.pruefe(danach.aktiv(), "„Schlichten danach“ nicht angehakt")
    for haken in ("messstopp", "leergang"):
        kasten = danach.haken_felder.get(haken)
        h.pruefe(kasten is not None and kasten.isChecked(), f"„{haken}“ nicht angehakt")
    h.pruefe(
        getattr(danach.vorschau, "leergang", None) is not None,
        f"keine Vorschau des Leergangs: {danach.ergebnis.text()}",
    )
    panel.seite_zeigen(beta.ERSTER_ABSCHNITT + beta.SCHRUPPEN)
    yield 1500
    h.bild("1_frage", panel.form)

    yield from waehlen(panel, "passend")
    zeigen(panel, "1 passend")
    fraeser = panel.nut.fraeser()
    h.pruefe(fraeser is not None and fraeser.durchmesser == 12.0, f"passend: Nut mit {fraeser}")
    h.pruefe(abs(float(panel.nut.werte()["aufmass"])) < 1e-9, "passend: Nut mit Aufmaß")
    # „Schlichten danach“ bleibt für die Außenwände, die das Räumen bis durch räumt – aber ohne
    # die Wände des Halses und ohne den Halt, den die Nut wollte.
    zusatz = panel._schlichten_danach_zusatz(panel._form_im_job())
    h.pruefe(
        not set(hals) & set(zusatz.get("wand_flaechen", ())),
        f"passend: „Schlichten danach“ schlichtet den Hals: {zusatz.get('wand_flaechen')}",
    )
    stopp = danach.haken_felder["messstopp"]
    h.pruefe(not stopp.isChecked(), "passend: Messstopp der Nut noch angehakt")
    h.bild("1_passend", panel.form)

    # --- 2: „passend“ angelegt ------------------------------------------------------------------
    neu = yield from anlegen(panel, doc, 2)
    h.pruefe(any(nu.ist_nut(o) for o in neu), f"2: keine Nut: {[o.Label for o in neu]}")
    h.pruefe(
        not any(ko.ist_kontur(o) and set(hals) & set(o.Flaechen) for o in neu),
        "2: eine Kontur fährt den Hals",
    )
    alle = yield from ansehen(doc, 2)
    for j in alle or []:
        for o in j["ops"]:
            z = o.get("zahlen") or {}
            if "Nut" in o["zeile"].split(":")[0]:
                h.pruefe(
                    z.get("ap_voll_mm", 0.0) <= 6.0 + 0.5,
                    f"2: Nut voll tiefer als 6 mm: {o['zeile']}",
                )
    FreeCAD.closeDocument(doc.Name)
    yield 500

    # --- 3: „klein“ angelegt – Nut, Leergang, Messstopp, auf Maß --------------------------------
    doc, teil = oeffnen("NutKlein")
    yield 500
    panel = yield from starten(doc)
    if panel is None:
        return
    hals = hals_waende(panel)
    # Mit „Passung – erst vorfräsen“ ist „klein“ vorbelegt (_nut_vorbelegt).
    panel.schlichten_danach.haken_felder["passung"].setChecked(True)
    yield 1500
    yield from h.warte_auf(lambda: gerechnet(panel), 600000)
    yield 3000
    zustand = zeigen(panel, "3 klein")
    h.pruefe(zustand["klein"][1], "3: mit Passung „klein“ nicht vorgewählt")
    neu = yield from anlegen(panel, doc, 3)
    namen = [o.Label for o in neu]
    i_nut = next((i for i, o in enumerate(neu) if nu.ist_nut(o)), None)
    i_leer = next((i for i, o in enumerate(neu) if o.Label.startswith("Leergang")), None)
    i_stopp = next((i for i, o in enumerate(neu) if ms.ist_messstopp(o)), None)
    h.pruefe(
        None not in (i_nut, i_leer, i_stopp) and i_nut < i_leer < i_stopp < len(neu) - 1,
        f"3: Reihenfolge Nut → Leergang → Messstopp → auf Maß: {namen}",
    )
    if i_leer is not None:
        leer = neu[i_leer]
        r = float(leer.ToolController.Tool.Diameter) / 2
        h.pruefe(abs(r - 4.0) < 1e-6, f"3: Leergang nicht mit dem Ø 8 der Nut: Ø {2 * r}")
        ys, z_min = [], 99.0
        stelle = {"X": 0.0, "Y": 0.0, "Z": 99.0}
        for c in leer.Path.Commands:
            vorher = dict(stelle)
            stelle.update({k: v for k, v in c.Parameters.items() if k in stelle})
            x, y, z = stelle["X"], stelle["Y"], stelle["Z"]
            # Im Hals (zwischen den Wänden, längs X über die Mitte): die Mitte des Fräsers längs
            # der Wand.
            laengs = abs(vorher["Y"] - y) < 1e-6 and min(vorher["X"], x) < 75 < max(vorher["X"], x)
            if c.Name in ("G1", "G01") and laengs and 19 < y < 31 and z < 40:
                ys.append(round(y, 3))
                z_min = min(z_min, z)
        soll = {round(19 + r + nu.AUFMASS, 3), round(31 - r - nu.AUFMASS, 3)}
        abweichung = max((min(abs(y - s) for s in soll) for y in ys), default=99.0)
        print("NW   Leergang y", sorted(set(ys)), "soll", soll, "z_min", z_min, flush=True)
        h.pruefe(ys and abweichung <= 0.011, f"3: Leergang nicht beim Aufmaß: {sorted(set(ys))}")
        h.pruefe(z_min >= 26.0 - 0.01, f"3: Leergang tiefer als die Wand: {z_min}")
    if i_stopp is not None:
        text = "\n".join(c.Name for c in neu[i_stopp].Path.Commands)
        print("NW   Messstopp", repr(text[:300]), flush=True)
    alle = yield from ansehen(doc, 3)
    for j in alle or []:
        for o in j["ops"]:
            if o["op"].split(" ")[0] not in ("Nut", "Leergang", "Wände"):
                continue  # das Räumen fährt die Enden des Rohteils am Kopf der T-Nut
            h.pruefe(
                (o.get("zahlen") or {}).get("ap_voll_mm", 0.0) <= 6.0 + 0.5,
                f"3: voll tiefer als 6 mm: {o['zeile']}",
            )
    FreeCAD.closeDocument(doc.Name)
    yield 500

    # --- 4: ohne kleineren Fräser – der Knopf legt ihn an ---------------------------------------
    _bibliothek(mit_klein=False, nur_gross=True)
    doc, teil = oeffnen("NutOhne")
    yield 500
    panel = yield from starten(doc)
    if panel is None:
        return
    zustand = zeigen(panel, "4 ohne")
    h.pruefe(not zustand["klein"][0], "4: „klein“ wählbar ohne kleineren Fräser")
    h.pruefe(zustand["passend"][1], "4: „passend“ nicht vorgewählt")
    h.pruefe(not panel.nut_knopf.isHidden(), "4: kein Knopf „Fräser Ø … anlegen“")
    h.pruefe("8" in panel.nut_knopf.text(), f"4: Knopf {panel.nut_knopf.text()}")
    panel.seite_zeigen(beta.ERSTER_ABSCHNITT + beta.SCHRUPPEN)
    yield 1500
    h.bild("4_fehlt", panel.form)
    panel.nut_knopf.click()
    yield 2000
    yield from h.warte_auf(lambda: gerechnet(panel), 600000)
    yield 3000
    zustand = zeigen(panel, "4 angelegt")
    fraeser = panel.nut.fraeser()
    h.pruefe(zustand["klein"][1], "4: nach dem Anlegen nicht „klein“")
    h.pruefe(fraeser is not None and fraeser.durchmesser == 8.0, f"4: Nut mit {fraeser}")
    panel.seite_zeigen(beta.ERSTER_ABSCHNITT + beta.SCHRUPPEN)
    yield 1500
    h.bild("4_angelegt_fraeser", panel.form)
    panel.reject()
    yield 1000
    FreeCAD.closeDocument(doc.Name)
    yield 300

    # --- 5: Außenwand mit Passung – vorfräsen, Leergang, messen ---------------------------------
    _bibliothek()
    platte = Part.makeBox(80, 60, 30).cut(Part.makeBox(40, 30, 10, V(20, 15, 20)))
    doc, teil = oeffnen("Passung", platte)
    yield 500
    panel = yield from starten(doc)
    if panel is None:
        return
    danach = panel.schlichten_danach
    if not danach.aktiv():
        danach.haken.setChecked(True)
    for haken in ("passung", "messstopp", "leergang"):
        danach.haken_felder[haken].setChecked(True)
    yield 1500
    yield from h.warte_auf(lambda: gerechnet(panel), 600000)
    yield 3000
    print("NW 5", repr(danach.ergebnis.text()), flush=True)
    neu = yield from anlegen(panel, doc, 5)
    namen = [o.Label for o in neu]
    i_vor = next((i for i, o in enumerate(neu) if o.Label.startswith("Wände vorfräsen")), None)
    i_leer = next((i for i, o in enumerate(neu) if o.Label.startswith("Leergang")), None)
    i_stopp = next((i for i, o in enumerate(neu) if ms.ist_messstopp(o)), None)
    h.pruefe(
        None not in (i_vor, i_leer, i_stopp) and i_vor < i_leer < i_stopp,
        f"5: Reihenfolge vorfräsen → Leergang → Messstopp: {namen}",
    )
    if i_leer is not None:
        leer = neu[i_leer]
        r = float(leer.ToolController.Tool.Diameter) / 2
        xs, z_min = [], 99.0
        stelle = {"X": 0.0, "Y": 0.0, "Z": 99.0}
        for c in leer.Path.Commands:
            vorher = dict(stelle)
            stelle.update({k: v for k, v in c.Parameters.items() if k in stelle})
            x, y, z = stelle["X"], stelle["Y"], stelle["Z"]
            quer = abs(vorher["X"] - x) < 1e-6 and min(vorher["Y"], y) < 30 < max(vorher["Y"], y)
            if c.Name in ("G1", "G01") and quer and x < 10:
                xs.append(round(x, 3))
                z_min = min(z_min, z)
        soll = round(-(r + nu.AUFMASS), 3)  # das Aufmaß des Räumens (0,3)
        print("NW   Leergang Außenwand x", sorted(set(xs)), "soll", soll, "z_min", z_min,
              flush=True)  # fmt: skip
        h.pruefe(xs and max(abs(x - soll) for x in xs) <= 0.011, f"5: Leergang x {sorted(set(xs))}")
        h.pruefe(z_min >= -0.01, f"5: Leergang tiefer als die Wand: {z_min}")
    yield from ansehen(doc, 5)
    FreeCAD.closeDocument(doc.Name)
    yield 300
