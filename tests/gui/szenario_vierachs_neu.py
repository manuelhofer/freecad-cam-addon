# The first steps at the lathe right after installing: no cutter, nothing selected. "4-axis
# machining" puts the only part into the bar by itself (its turning axis is clear) and says how to
# turn it around; two parts: "Next" is not grey, it says what to click. Step 2 offers the example
# tools as one button instead of a red sentence per strategy; with them – in radial holders – the
# suggestion is there and "Create" works. Afterwards "New setup" and "Continue machining" work
# without a job being selected, or lead on with a button.
# CAMADDON_WEG_SPRACHE=en: the same in English.
# ZEITLIMIT: 600
import os

import FreeCAD
import FreeCADGui as Gui
import Part
from PySide import QtCore, QtGui

V = FreeCAD.Vector
SPRACHE = os.environ.get("CAMADDON_WEG_SPRACHE", "de")


def schritte(h):
    yield 500
    erster = h.modal()
    if erster is not None:
        erster.liste.setCurrentIndex(erster.liste.findData(SPRACHE))
        zeichen = "," if SPRACHE == "de" else "."
        erster.wahl_dezimalzeichen.setCurrentIndex(erster.wahl_dezimalzeichen.findData(zeichen))
        erster.accept()
    yield 500
    from camaddon import beispielmaschine, gui_bearbeitung, gui_vierachs
    from camaddon import gui_bearbeitung_beta as beta
    from camaddon import job_schnittwerte as js
    from camaddon import vierachs_rohteil as vr
    from camaddon import werkzeuge as wz
    from camaddon.sprache import tr

    def fenster():
        return gui_vierachs.VierachsPanel.offen

    wz.Bibliothek([]).speichern()
    asm, _maschine = beispielmaschine.lade(beispielmaschine.DREHMASCHINE)
    yield from h.warte_auf(lambda: FreeCAD.ActiveDocument is asm.Document)
    yield 300
    Gui.activateWorkbench("CAMWorkbench")
    yield 500

    # --- Two parts, nothing selected: "Next" says what to do ------------------------------------
    doc = FreeCAD.newDocument("Zwei")
    for i in range(2):
        doc.addObject("Part::Feature", f"Teil{i}").Shape = Part.makeBox(30, 20, 10, V(50 * i, 0, 0))
    doc.recompute()
    Gui.Selection.clearSelection()
    Gui.runCommand("CamAddon_Vierachs")
    yield from h.warte_auf(lambda: fenster() is not None)
    yield 1000
    p = fenster()
    h.pruefe(p.job is None, "bei zwei Teilen eines von selbst genommen")
    h.pruefe(p.knopf_weiter.isEnabled(), "„Weiter“ ist grau, weil noch kein Teil gewählt ist")
    p.knopf_weiter.click()
    yield 500
    h.pruefe(fenster() is p, "„Weiter“ ohne Teil schließt das Fenster")
    h.pruefe(
        p.urteil.text() == tr("va.weiter.ohne_teil"), f"„Weiter“ ohne Teil: {p.urteil.text()!r}"
    )
    h.pruefe(not p.knopf_mitte_flaeche.isVisible(), "ein Kreis ohne Text neben „Mitte“")
    h.bild("1_ohne_teil", p.form)
    p.reject()
    yield 800
    FreeCAD.closeDocument(doc.Name)
    yield 500

    # --- One shaft, nothing selected: it lies in the bar right away -----------------------------
    doc = FreeCAD.newDocument("Welle")
    doc.UndoMode = 1
    teil = doc.addObject("Part::Feature", "Welle")
    form = Part.makeCylinder(15, 50, V(), V(1, 0, 0))
    form = form.fuse(Part.makeCylinder(10, 30, V(50, 0, 0), V(1, 0, 0)))
    form = form.cut(Part.makeBox(16, 40, 8, V(10, -20, 11)))
    teil.Shape = form.removeSplitter()
    doc.recompute()
    Gui.Selection.clearSelection()
    yield 300
    Gui.runCommand("CamAddon_Vierachs")
    yield from h.warte_auf(lambda: fenster() is not None and fenster().job is not None, 20000)
    p = fenster()
    h.pruefe(p.job is not None, "das einzige Teil liegt nicht von selbst in der Stange")
    if p.job is None:
        return
    yield 1000
    h.pruefe(
        p.anleitung.text() == tr("va.anleitung.vorschlag") and p.knopf_umdrehen.isVisible(),
        f"Vorschlag ohne Hinweis auf „Umdrehen“: {p.anleitung.text()!r}",
    )
    h.bild("2_vorschlag", p.form)
    h.bild("2_vorschlag_3d")
    p.accept()
    yield from h.warte_auf(lambda: p.seite == 2, 120000)
    yield 1500

    # --- Step 2 without a cutter: one button, no red sentences ------------------------------------
    h.pruefe(p.beispiel_box.isVisible(), "kein Angebot „Beispiel-Werkzeuge anlegen“")
    h.pruefe(not p.hinweis_bearbeitung.text(), f"trotzdem rot: {p.hinweis_bearbeitung.text()!r}")
    satz = tr("va.werkzeugverwaltung")[:-2]
    for name in ("plan_grund", "entgrat_grund"):
        h.pruefe(satz not in getattr(p, name).text(), f"{name}: {getattr(p, name).text()!r}")
    h.bild("3_ohne_werkzeug", p.form)
    p.knopf_beispielwerkzeuge.click()
    yield 500
    yield from h.warte_auf(lambda: not p.rechnet_noch(), 120000)
    yield 500
    h.pruefe(not p.beispiel_box.isVisible(), "das Angebot bleibt nach dem Anlegen stehen")
    bibliothek = wz.Bibliothek.laden()
    halter = [bibliothek.halter_von(w) for w in bibliothek.werkzeuge]
    h.pruefe(
        len(halter) == 3 and all(x is not None and x.gewinkelt for x in halter),
        f"an der Drehmaschine nicht radial gespannt: {[x and x.name for x in halter]}",
    )
    h.pruefe(p.mit_schruppen.isChecked(), "Schruppen nicht vorgeschlagen")
    h.pruefe(
        p.mit_schlichten.isChecked(), "Schlichten nicht vorgeschlagen, obwohl die Kugel da ist"
    )
    h.pruefe(not p.lage_schruppen.text(), f"Fräser nicht radial: {p.lage_schruppen.text()!r}")
    h.pruefe(p.vorschau is not None, "keine Vorschau mit den Beispiel-Werkzeugen")
    h.bild("4_mit_beispielwerkzeugen", p.form)
    # Finishing with the end mill: the sentence about the cusp height wraps.
    kugel = p.wahl_schlichtfraeser.currentIndex()
    schaft = p.wahl_schlichtfraeser.findText("VHM 12", QtCore.Qt.MatchContains)
    p.wahl_schlichtfraeser.setCurrentIndex(schaft)
    yield 800
    breite = p.form.minimumSizeHint().width()
    h.pruefe(
        p.kammhoehe.isVisible() and breite <= 520,
        f"mit dem Schaftfräser ist das Formular {breite} px breit: {p.kammhoehe.text()!r}",
    )
    h.bild("4b_schlichten_mit_schaftfraeser", p.form)
    p.wahl_schlichtfraeser.setCurrentIndex(kugel)
    yield 300
    yield from h.warte_auf(lambda: not p.rechnet_noch(), 120000)
    job = p.job
    h.pruefe(p.accept() is True, "nicht angelegt")
    yield from h.warte_auf(lambda: beta.FertigFenster.offen is not None, 15000)
    if beta.FertigFenster.offen is not None:
        beta.FertigFenster.offen.accept()
    yield 500

    # --- Nothing selected: "Continue machining" leads on, "New setup" takes the only job ----------
    Gui.Selection.clearSelection()
    yield 300
    for name in ("BefehlWeiterBearbeiten", "BefehlNeueAufspannung"):
        h.pruefe(getattr(beta, name)().IsActive(), f"{name} ist grau, weil nichts gewählt ist")
    QtCore.QTimer.singleShot(0, beta.BefehlWeiterBearbeiten().Activated)
    yield from h.warte_auf(lambda: isinstance(h.modal(), QtGui.QMessageBox), 5000)
    meldung = h.modal()
    h.pruefe(
        meldung is not None
        and tr("befehl.vierachs.titel") in [k.text() for k in meldung.buttons()],
        "„Weiter bearbeiten“ an der Stange ohne Knopf zum 4-Achs-Assistenten",
    )
    if meldung is not None:
        h.pruefe(meldung.text() == tr("beta.job.stange"), f"Meldung: {meldung.text()!r}")
        h.bild("5_weiter_bearbeiten", meldung)
        knopf = [k for k in meldung.buttons() if k.text() == tr("befehl.vierachs.titel")][0]
        QtCore.QTimer.singleShot(0, knopf.click)
        yield from h.warte_auf(lambda: gui_vierachs.VierachsPanel.offen is not None, 15000)
        yield 1500
        p = gui_vierachs.VierachsPanel.offen
        h.pruefe(p is not None, "der Knopf öffnet den 4-Achs-Assistenten nicht")
        if p is not None:
            h.pruefe(p.zu_aendern is not None, "der Knopf führt nicht in den vorhandenen Job")
            h.pruefe(p.job is job, f"falscher Job: {p.job and p.job.Label!r}")
            h.pruefe(len(js.jobs(doc)) == 1, "der Knopf legt einen zweiten Job an")
            h.bild("5b_weiter_im_job", p.form)
            p.reject()
            yield 800
    # The part selected although it has a job: nothing is created without a click.
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(teil)
    yield 300
    Gui.runCommand("CamAddon_Vierachs")
    yield from h.warte_auf(lambda: gui_vierachs.VierachsPanel.offen is not None, 15000)
    yield 1500
    p = gui_vierachs.VierachsPanel.offen
    h.pruefe(p is not None and p.job is None, "gewähltes Teil mit Job: zweiter Job ohne Klick")
    h.pruefe(len(js.jobs(doc)) == 1, "gewähltes Teil mit Job: es bleibt nicht bei einem Job")
    if p is not None:
        p.reject()
        yield 800
    Gui.Selection.clearSelection()
    yield 300
    QtCore.QTimer.singleShot(0, beta.BefehlNeueAufspannung().Activated)
    yield from h.warte_auf(lambda: gui_bearbeitung.BearbeitungPanel.offen is not None, 20000)
    b = gui_bearbeitung.BearbeitungPanel.offen
    h.pruefe(b is not None, "„Neue Aufspannung“ nimmt den einzigen Job nicht")
    if b is None:
        return
    yield 1500
    h.pruefe(b.job is not None and b.job is not job, "keine neue Aufspannung")
    h.pruefe(vr.original(vr.modell(b.job)) is teil, "die neue Aufspannung hat ein anderes Teil")
    b.reject()
    yield 800

    # --- A free shaft beside the one with its job: nothing is created without a click --------------
    def oeffne(objekt=None, unter=""):
        """Starts "4-axis machining" with `objekt` selected (None: nothing) -> the window."""
        Gui.Selection.clearSelection()
        if objekt is not None:
            Gui.Selection.addSelection(objekt.Document.Name, objekt.Name, unter)
        yield 300
        Gui.runCommand("CamAddon_Vierachs")
        yield from h.warte_auf(lambda: fenster() is not None, 15000)
        yield 1500
        return fenster()

    def ohne_job(p, wo, dokument):
        anzahl = len(js.jobs(dokument))
        h.pruefe(p is not None and p.job is None, f"{wo}: zweiter Job ohne Klick")
        h.pruefe(anzahl == 1, f"{wo}: {anzahl} Jobs statt einem")
        if p is not None:
            p.reject()

    def naechste(alt=None):
        """The next message or question after `alt`."""
        yield from h.warte_auf(lambda: h.modal() is not None and h.modal() is not alt, 5000)
        yield 300
        return h.modal()

    def weiter(objekt=None):
        """Presses "Continue machining" with `objekt` selected -> what comes up."""
        Gui.Selection.clearSelection()
        if objekt is not None:
            Gui.Selection.addSelection(objekt)
        yield 300
        QtCore.QTimer.singleShot(0, beta.BefehlWeiterBearbeiten().Activated)
        return (yield from naechste())

    def sagt(meldung, text, wo):
        ist = meldung.text() if isinstance(meldung, QtGui.QMessageBox) else type(meldung).__name__
        h.pruefe(ist == text, f"{wo}: {ist!r}")
        return ist == text

    welle2 = doc.addObject("Part::Feature", "Welle2")
    welle2.Shape = form.removeSplitter().translated(V(0, 100, 0))
    doc.recompute()
    ohne_job((yield from oeffne()), "nichts gewählt, freies Teil daneben", doc)
    yield 800
    ohne_job((yield from oeffne(job.Stock)), "die Stange des Jobs gewählt", doc)
    yield 800

    # --- That shaft gets a job with "Indexed facing" only: two jobs on the bar, the question first --
    p = yield from oeffne(welle2)
    yield from h.warte_auf(lambda: p.job is not None, 20000)
    h.pruefe(p.job is not None, "das freie Teil liegt gewählt nicht in der Stange")
    if p.job is None:
        return
    p.accept()
    yield from h.warte_auf(lambda: p.seite == 2, 120000)
    yield 1000
    for name, an in (("schruppen", 0), ("schlichten", 0), ("plan", 1), ("entgraten", 0)):
        haken = getattr(p, f"mit_{name}")
        if haken.isChecked() != bool(an):
            haken.click()
        yield 200
    yield from h.warte_auf(lambda: not p.rechnet_noch(), 120000)
    yield 500
    job2 = p.job
    h.pruefe(p.accept() is True, "nur „Plan indexiert“: nicht angelegt")
    yield from h.warte_auf(lambda: beta.FertigFenster.offen is not None, 15000)
    if beta.FertigFenster.offen is not None:
        beta.FertigFenster.offen.accept()
    yield 500
    plan = js.operationen(job2)
    h.pruefe(len(plan) == 1, f"nicht nur „Plan indexiert“: {[o.Label for o in plan]}")
    ohne_schruppen = tr("beta.job.stange.ohne_schruppen", name=plan[0].Label)
    for nummer, ziel, text in ((0, job, tr("beta.job.stange")), (1, job2, ohne_schruppen)):
        frage = yield from weiter()
        h.pruefe(isinstance(frage, QtGui.QInputDialog), "zwei Jobs an der Stange: keine Frage")
        if not isinstance(frage, QtGui.QInputDialog):
            if frage is not None:
                frage.reject()
            yield 500
            continue
        frage.findChild(QtGui.QComboBox).setCurrentIndex(nummer)
        QtCore.QTimer.singleShot(0, frage.accept)
        meldung = yield from naechste(frage)
        sagt(meldung, text, f"Job {nummer + 1} an der Stange")
        if meldung is None:
            continue
        h.bild(f"7_weiter_job{nummer + 1}", meldung)
        knopf = [k for k in meldung.buttons() if k.text() == tr("befehl.vierachs.titel")][0]
        QtCore.QTimer.singleShot(0, knopf.click)
        yield from h.warte_auf(lambda: fenster() is not None, 15000)
        yield 1500
        p = fenster()
        h.pruefe(p is not None and p.job is ziel, f"Job {nummer + 1}: falscher Job geöffnet")
        if p is not None:
            h.pruefe(
                p.mit_schlichten.isVisible() == (ziel is job),
                f"Job {nummer + 1}: das Fenster bietet anderes an, als die Meldung sagt",
            )
            h.bild(f"7_weiter_job{nummer + 1}_fenster", p.form)
            p.reject()
            yield 800

    # --- A job from "Machining" beside them: the selected job on the bar counts --------------------
    import Path.Main.Job as PathJob

    platte = doc.addObject("Part::Feature", "Platte")
    platte.Shape = Part.makeBox(50, 30, 10, V(0, 300, 0))
    doc.recompute()
    job3 = PathJob.Create("Job", [platte])
    job3.addProperty("App::PropertyStringList", beta.EIGENSCHAFT_FLAECHEN, "CamAddon")
    doc.recompute()
    for objekt, text in (
        (job, tr("beta.job.stange")),
        (js.operationen(job)[0], tr("beta.job.stange")),
        (job2, ohne_schruppen),
    ):
        meldung = yield from weiter(objekt)
        sagt(meldung, text, f"„{objekt.Label}“ gewählt, Job aus „Bearbeitung“ daneben")
        if meldung is not None:
            meldung.reject()
        yield 500
    # … and a selected job of another kind is not answered with the bar beside it.
    job3.removeProperty(beta.EIGENSCHAFT_FLAECHEN)
    meldung = yield from weiter(job3)
    sagt(meldung, tr("beta.weiter.kein_job"), "gewöhnlicher Job gewählt, Stange daneben")
    if meldung is not None:
        meldung.reject()
    yield 500

    # --- The job on the bar has lost its operations: the message says that a new job comes ----------
    for operation in js.operationen(job) + js.operationen(job2):
        doc.removeObject(operation.Name)
    doc.recompute()
    Gui.Selection.clearSelection()
    yield 300
    QtCore.QTimer.singleShot(0, beta.BefehlWeiterBearbeiten().Activated)
    yield from h.warte_auf(lambda: isinstance(h.modal(), QtGui.QMessageBox), 5000)
    meldung = h.modal()
    h.pruefe(meldung is not None, "leerer Job an der Stange: keine Meldung")
    if meldung is not None:
        h.pruefe(meldung.text() == tr("beta.job.stange.leer"), f"Meldung: {meldung.text()!r}")
        h.bild("6_job_ohne_bearbeitung", meldung)
        knopf = [k for k in meldung.buttons() if k.text() == tr("befehl.vierachs.titel")][0]
        QtCore.QTimer.singleShot(0, knopf.click)
        yield from h.warte_auf(lambda: fenster() is not None, 15000)
        yield 1000
        p = fenster()
        h.pruefe(p is not None and p.job is None, "leerer Job: neuer Job ohne Klick")
        if p is not None:
            p.reject()
            yield 800
    FreeCAD.closeDocument(doc.Name)
    yield 500

    # --- The part has a job of another kind (milled in the vise): also no second one by itself ------
    doc = FreeCAD.newDocument("Schraubstock")
    teil = doc.addObject("Part::Feature", "Welle")
    teil.Shape = Part.makeCylinder(15, 50, V(), V(1, 0, 0))
    doc.recompute()
    PathJob.Create("Job", [teil])
    doc.recompute()
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(teil)
    yield 300
    Gui.runCommand("CamAddon_Vierachs")
    yield from h.warte_auf(lambda: fenster() is not None, 15000)
    yield 1500
    p = fenster()
    h.pruefe(p is not None and p.job is None, "Teil mit gewöhnlichem Job: zweiter Job ohne Klick")
    h.pruefe(len(js.jobs(doc)) == 1, "Teil mit gewöhnlichem Job: es bleibt nicht bei einem Job")
    if p is not None:
        p.reject()
        yield 800
    FreeCAD.closeDocument(doc.Name)
    yield 300

    # --- A body in an assembly (App::Part), the job stands on the body ------------------------------
    doc = FreeCAD.newDocument("Baugruppe")
    gruppe = doc.addObject("App::Part", "Gruppe")
    koerper = doc.addObject("PartDesign::Body", "Koerper")
    gruppe.addObject(koerper)
    zylinder = doc.addObject("PartDesign::AdditiveCylinder", "Zylinder")
    koerper.addObject(zylinder)
    zylinder.Radius, zylinder.Height = 15, 60
    doc.recompute()
    PathJob.Create("Job", [koerper])
    doc.recompute()
    for objekt, unter in ((koerper, ""), (gruppe, "Koerper.Zylinder."), (gruppe, "")):
        p = yield from oeffne(objekt, unter)
        ohne_job(p, f"Baugruppe, „{objekt.Name}.{unter}“ gewählt", doc)
        yield 800
    FreeCAD.closeDocument(doc.Name)
    yield 300
