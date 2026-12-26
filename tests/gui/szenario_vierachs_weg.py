# The whole way from the part to the program on the lathe with C and driven tools: a shaft
# Ø 30 × 80 with a flat, a slot on its mantle and a cross hole, sample lathe, radial holders.
# Step 2 names the time of every ticked strategy and their total; "Create" opens the window
# "Created" with the next steps, also from "4 axes"; its times match the preview. Changing an
# operation with chosen faces offers and says the same as creating it.
# CAMADDON_WEG_SPRACHE=en: the same in English (the texts are compared through tr()).
# ZEITLIMIT: 600
import os

import FreeCAD
import FreeCADGui as Gui
import Part

V = FreeCAD.Vector
SPRACHE = os.environ.get("CAMADDON_WEG_SPRACHE", "de")


def welle(doc):
    teil = doc.addObject("Part::Feature", "Welle")
    x = V(1, 0, 0)
    form = Part.makeCylinder(15, 80, V(), x)
    form = form.cut(Part.makeBox(20, 40, 8, V(60, -20, 12)))
    ring = Part.makeCylinder(16, 8, V(40, 0, 0), x).cut(Part.makeCylinder(11, 8, V(40, 0, 0), x))
    form = form.cut(ring.common(Part.makeCylinder(16, 8, V(40, 0, 0), x, 120)))
    form = form.cut(Part.makeCylinder(4, 40, V(15, -20, 0), V(0, 1, 0)))
    teil.Shape = form.removeSplitter()
    doc.recompute()
    return teil


def zustand(p):
    """What depends on the chosen faces: free ticks, their reason, the two suggestions."""
    return (
        ("Querachse", p.schruppen_querachse.isEnabled(), p.querachse_grund_schruppen.text()),
        ("Folgelagen", p.schruppen_noetig.isEnabled()),
        ("Sektoren", p.schruppen_sektoren_y.isEnabled()),
        ("Kanten", p.entgrat_grund.text()),
        ("Plan", p.plan_grund.text()),
    )


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:
        erster.liste.setCurrentIndex(erster.liste.findData(SPRACHE))
        zeichen = "," if SPRACHE == "de" else "."
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(zeichen))
        erster.accept()
    yield 500
    from camaddon import beispielmaschine, gui_vierachs
    from camaddon import einrichtblatt as eb
    from camaddon import gui_bearbeitung_beta as beta
    from camaddon import vierachs_operation as vo
    from camaddon import vierachs_rohteil as vr
    from camaddon import werkzeuge as wz
    from camaddon.sprache import tr

    def fenster():
        return gui_vierachs.VierachsPanel.offen

    def fertig(p):
        return h.warte_auf(lambda: not p.rechnet_noch(), 90000)

    t1 = wz.Werkzeug(
        nummer=1, durchmesser=8, schneiden=3, schneidenlaenge=20, laenge_spindelnase=125
    )
    t1.schnittwerte[wz.ALLE] = [
        wz.Einsatz(art=wz.SCHRUPPEN, ae=3.2, ap=2, vc=150, fz=0.04),
        wz.Einsatz(art=wz.PLANEN, ae=3.2, ap=2, vc=150, fz=0.04),
    ]
    t2 = wz.Werkzeug(
        nummer=2, art=wz.BOHRER, durchmesser=8, schneiden=2, schneidenlaenge=60,
        spitzenwinkel=118.0, schneidstoff=wz.HSS, laenge_spindelnase=125,
    )  # fmt: skip
    t2.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.BOHREN, vc=25.0, fz=0.1)]
    t3 = wz.Werkzeug(
        nummer=3, art=wz.KUGELFRAESER, durchmesser=6, schneiden=2, laenge_spindelnase=125
    )
    t3.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.SCHLICHTEN, ae=0.5, ap=4, vc=150, fz=0.03)]
    bibliothek = wz.Bibliothek([t1, t2, t3])
    for w in (t1, t2, t3):
        w.halter = bibliothek.neuer_halter("vdi30_radial").kennung
    bibliothek.speichern()

    asm, _maschine = beispielmaschine.lade(beispielmaschine.DREHMASCHINE)
    yield from h.warte_auf(lambda: FreeCAD.ActiveDocument is asm.Document)
    yield 300
    doc = FreeCAD.newDocument("Drehteil")
    doc.UndoMode = 1
    teil = welle(doc)
    flaechen = teil.Shape.Faces
    stirn = next(
        f"Face{i + 1}"
        for i, f in enumerate(flaechen)
        if vr.ist_eben(f)
        and (vr.aussennormale(f) - V(1, 0, 0)).Length < 1e-9
        and f.CenterOfMass.x > 79
    )
    flach = next(
        f"Face{i + 1}"
        for i, f in enumerate(flaechen)
        if vr.ist_eben(f)
        and (vr.aussennormale(f) - V(0, 0, 1)).Length < 1e-9
        and f.CenterOfMass.z > 11.9
    )
    Gui.activateWorkbench("CAMWorkbench")
    yield 500
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, teil.Name, stirn)
    yield 300
    Gui.runCommand("CamAddon_Vierachs")
    yield from h.warte_auf(lambda: fenster() is not None and fenster().job is not None)
    p = fenster()
    p.feld_stange.setText("32")
    yield from h.warte_auf(lambda: not p._uhr.isActive(), 3000)
    yield from h.warte_auf(lambda: not (p.einfahren and p.einfahren.laeuft()), 5000)
    p.accept()
    yield from h.warte_auf(lambda: p.seite == 2, 120000)
    yield from fertig(p)

    # --- Step 2: every ticked strategy says how long it takes, and all of them together --------
    p.mit_schruppen.setChecked(True)
    p.mit_schlichten.setChecked(True)
    yield from fertig(p)
    yield 500
    minuten = getattr(p, "_minuten", {})
    zeit = gui_vierachs._zeit_text(minuten.get(gui_vierachs.SCHRUPPEN, 0.0))
    h.pruefe(p.ergebnis.text().find(zeit) > 0, f"Schruppen ohne Zeit: {p.ergebnis.text()!r}")
    summe = tr("va.summe", zeit=gui_vierachs._zeit_text(sum(minuten.values())))
    label = getattr(p, "summe", None)
    h.pruefe(
        label is not None and label.isVisible() and label.text() == summe and len(minuten) > 1,
        f"Summe über den Knöpfen: {label and label.text()!r} statt {summe!r}",
    )
    h.bild("1_rundum", p.form)

    # --- Only the flat: "Create" opens the window "Created" --------------------------------------
    klon = vr.modell(p.job)
    Gui.Selection.addSelection(doc.Name, klon.Name, flach)
    yield 500
    p.mit_schlichten.setChecked(False)
    p.mit_schruppen.setChecked(True)
    yield from fertig(p)
    yield 300
    geschaetzt = getattr(p, "_minuten", {}).get(gui_vierachs.SCHRUPPEN, 0.0)
    h.pruefe(
        not p.schruppen_querachse.isEnabled(), "Querachse frei, obwohl eine Fläche gewählt ist"
    )
    beim_anlegen = zustand(p)
    job = p.job
    h.pruefe(p.accept() is True, "nicht angelegt")
    yield from h.warte_auf(lambda: beta.FertigFenster.offen is not None, 15000)
    f = beta.FertigFenster.offen
    h.pruefe(f is not None, "kein Fenster „Angelegt“ nach „Anlegen“ bei 4 Achsen")
    schruppen = next(o for o in job.Operations.Group if vo.ist_schruppen(o))
    if f is not None:
        yield from h.warte_auf(lambda: f.fertig, 30000)
        yield 300
        h.bild("2_angelegt", f)
        h.pruefe(f.knopf_programm.isEnabled(), "„Programm schreiben …“ gesperrt")
        f.accept()
    gerechnet = eb.minuten(schruppen, schruppen.ToolController)
    h.pruefe(
        abs(gerechnet - geschaetzt) < 0.1 * gerechnet,
        f"Zeit: Vorschau {geschaetzt:.2f}, Operation {gerechnet:.2f} min",
    )
    yield 300

    # --- Changing it adds nothing: no window ----------------------------------------------------
    schruppen.ViewObject.Proxy.doubleClicked(schruppen.ViewObject)
    yield from h.warte_auf(lambda: fenster() is not None)
    p = fenster()
    yield from h.warte_auf(lambda: p.seite == 2, 60000)
    yield from fertig(p)
    yield 500
    h.bild("3_aendern", p.form)
    # The same faces: the same ticks are free, and the sentences speak of the same edges and faces.
    h.pruefe(p.gewaehlte == [flach], f"Flächen beim Ändern: {p.gewaehlte}")
    for vorher, jetzt in zip(beim_anlegen, zustand(p), strict=True):
        h.pruefe(vorher == jetzt, f"beim Ändern anders als beim Anlegen: {jetzt} statt {vorher}")
    p.flaechen_leeren()
    h.pruefe(
        p.schruppen_querachse.isEnabled() and p.schruppen_noetig.isEnabled(),
        "nach „Auswahl leeren“ sind Querachse und „Folgelagen nur, wo nötig“ nicht frei",
    )
    p.flaeche_umschalten(flach)
    yield from fertig(p)
    h.pruefe(p.accept() is True, "nicht übernommen")
    yield 3500
    h.pruefe(beta.FertigFenster.offen is None, "„Angelegt“, obwohl nichts dazukam")
