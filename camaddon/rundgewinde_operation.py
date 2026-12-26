# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die CAM-Operation „Rundgewinde“ (W-043): Schritt 1 die Rundung, Schritt 2 die Kanten.

Eine Operation mit Werkzeug-Controller und Kühlmittel wie „Rundum schlichten“
(vierachs_schlichten), ohne Höhen und Tiefen in Z. Sie rechnet ihre Wendelbahnen aus dem Gewinde
des Modells (rundgewinde.erkennen) – das Gewinde steht in der Operation (Steigung, Anfang, Gänge,
Profil), damit das Neuberechnen nicht jedes Mal das Modell schneidet (an Manuels Teil 3 s); nur
wenn sich das Modell ändert (Modellkennung), erkennt sie es neu, verteilt auf die Nebenrechner.

„Schritt“ ist „Rundung“ (rundgewinde.rundung: die Kugel in Tiefenstufen, dann der Grund) oder
„Kanten“ (rundgewinde.kanten: der Radienfräser je Kante eine Bahn oder die Kugel in
Einzelschritten – „Weg“). Die Kanten rechnen mit, was die Rundung im Job schon fertig hat.

Modul- und Klassenname stehen in jeder gespeicherten Datei – sie bleiben. Der Modulname ist
zugleich ihre Art für „Schnittwerte in den Job“ (job_schnittwerte.operationsart). Kein Qt hier;
die Anzeige ist die von „Rundum schruppen“ (gui_vierachs_operation).

Läuft ohne Oberfläche.
"""

import zlib

import FreeCAD
import numpy as np
import Path
import Path.Op.Base as PathOp

from . import freiwege as fw
from . import namen, uhren
from . import rundgewinde as rg
from . import vierachs_bahn as vb
from . import vierachs_operation as vo
from . import vierachs_rohteil as vr
from .job_operationen import operationen_von
from .operation import Operation
from .sprache import tr

RUNDUNG, KANTEN = "Rundung", "Kanten"  # Werte der Eigenschaft „Schritt“ (bleiben in jeder Datei)
WEG_WERTE = {"Radienfraeser": rg.RADIENFRAESER, "Kugel": rg.KUGEL}


class Rundgewinde(Operation):
    """Proxy der Operation „Rundgewinde“."""

    updateDepths = vo.tiefen_der_stange  # ohne das Modell

    def opFeatures(self, obj):
        return PathOp.FeatureTool | PathOp.FeatureCoolant

    def initOperation(self, obj):
        self._eigenschaften(obj)
        obj.Rundachse = "C"
        obj.Stangenachse = FreeCAD.Vector(0, 0, 1)
        obj.Werkzeugrichtung = FreeCAD.Vector(1, 0, 0)
        obj.Drehsinn = 1
        obj.QuerAufNull = True
        obj.Schritt = [RUNDUNG, KANTEN]
        obj.Weg = list(WEG_WERTE)
        obj.Zustellung = 0.3
        obj.Kammhoehe = rg.KAMMHOEHE
        obj.Ueberlauf = rg.UEBERLAUF
        obj.Sicherheitsabstand = vb.SICHERHEIT
        obj.AbstandFutter = vb.ABSTAND_FUTTER
        self._editormodi(obj)

    def opOnDocumentRestored(self, obj):
        self._eigenschaften(obj)
        self._editormodi(obj)

    @staticmethod
    def _eigenschaften(obj):
        return vo.eigenschaften_anlegen(
            obj,
            vo.achs_eigenschaften()
            + vo.abstand_eigenschaften()
            + (
                ("App::PropertyEnumeration", "Schritt", tr("rg.eigenschaft.schritt")),
                ("App::PropertyEnumeration", "Weg", tr("rg.eigenschaft.weg")),
                ("App::PropertyLength", "Zustellung", tr("rg.eigenschaft.zustellung")),
                ("App::PropertyLength", "Seitlich", tr("rg.eigenschaft.seitlich")),
                ("App::PropertyLength", "Kammhoehe", tr("rg.eigenschaft.kammhoehe")),
                ("App::PropertyFloat", "Steigung", tr("rg.eigenschaft.steigung")),
                ("App::PropertyFloat", "Anfang", tr("rg.eigenschaft.anfang")),
                ("App::PropertyInteger", "Gaenge", tr("rg.eigenschaft.gaenge")),
                ("App::PropertyFloat", "AussenRadius", tr("rg.eigenschaft.aussen")),
                ("App::PropertyFloat", "TeilVorne", tr("rg.eigenschaft.teil_vorne")),
                ("App::PropertyFloat", "TeilHinten", tr("rg.eigenschaft.teil_hinten")),
                ("App::PropertyVectorList", "Profil", tr("rg.eigenschaft.profil")),
                ("App::PropertyString", "Modellkennung", tr("rg.eigenschaft.kennung")),
                ("App::PropertyInteger", "Bahnen", tr("rg.eigenschaft.bahnen")),
                ("App::PropertyFloat", "Umdrehungen", tr("vs.eigenschaft.umdrehungen")),
                ("App::PropertyFloat", "StufenAb", tr("rg.eigenschaft.stufen_ab")),
            ),
        )

    @staticmethod
    def _editormodi(obj):
        for name in ("Steigung", "Anfang", "Gaenge", "AussenRadius", "Bahnen", "Umdrehungen"):
            obj.setEditorMode(name, 1)  # nur lesen
        for name in ("TeilVorne", "TeilHinten", "Profil", "Modellkennung", "StufenAb"):
            obj.setEditorMode(name, 2)  # versteckt: das gemerkte Gewinde, womit gerechnet wurde
        if "Workplane" in obj.PropertiesList:
            obj.setEditorMode("Workplane", 2)

    @uhren.atmend_rechnen
    def opExecute(self, obj):
        try:
            if not self.horizFeed or self.horizFeed <= 0:
                raise ValueError(tr("vo.fehler.vorschub"))
            bahn = rechne(obj, self.job, self.model)
        except ValueError as fehler:
            obj.Bahnen = 0
            obj.Umdrehungen = 0.0
            FreeCAD.Console.PrintError(f"{obj.Label}: {fehler}\n")
            self.commandlist.append(Path.Command(f"({vo._ascii(str(fehler))})"))
            return
        obj.Bahnen = int(bahn.wendel_bahnen)
        obj.Umdrehungen = round(bahn.umdrehungen, 1)
        self.commandlist.extend(
            vb.befehle(
                bahn,
                obj.Stangenachse,
                obj.Werkzeugrichtung,
                obj.Rundachse,
                obj.Drehsinn,
                self.horizFeed * 60.0,  # CAM führt mm/s
                obj.QuerAufNull,
                vo.eintauchvorschub(self),
                fw.freivorschub_fuer(self.job),
                fraeser_radius=float(obj.OpToolDiameter) / 2,
                turning_speed=fw.turning_speed_for(self.job, obj.Rundachse),
            )
        )


def modellkennung(form):
    """Ein Text, der sich ändert, wenn sich das Modell ändert – auch über Speichern und Laden
    (der hashCode von OpenCascade tut das nicht): Flächen, Kanten und die Ecken (gerundet, mit
    einer Prüfsumme). Nicht der Hüllquader: Der ist vor dem Vernetzen für die Anzeige lose und
    danach eng (Manuels Kopie: Y ±65,4984 frisch geladen, ±55 angezeigt) – die Kennung aus dem
    Nebenrechner passte darum nie zur angezeigten Form, und „Anlegen“ erkannte das Gewinde je
    Operation im Hauptfaden noch einmal (1,3 … 1,9 s). Die Ecken: 0,002 s an Manuels Teil
    (optimalBoundingBox 0,31 s)."""
    ecken = np.array([(v.X, v.Y, v.Z) for v in form.Vertexes], dtype=float).reshape(-1, 3)
    ecken = np.round(ecken, 4) + 0.0  # + 0.0: −0.0 wird 0.0
    ecken = ecken[np.lexsort(ecken.T[::-1])]
    summe = zlib.crc32(np.ascontiguousarray(ecken).tobytes())
    werte = (*ecken.min(axis=0), *ecken.max(axis=0)) if len(ecken) else (0.0,) * 6
    return (
        f"{form.countElement('Face')}/{form.countElement('Edge')}/{len(ecken)}/"
        + "/".join(f"{w:.4f}" for w in werte)
        + f"/{summe:08x}"
    )


def gewinde_merken(obj, g, kennung):
    """Schreibt das Gewinde `g` (rundgewinde.Gewinde) in die Operation."""
    obj.Steigung = float(g.steigung)
    obj.Anfang = float(g.a0)
    obj.Gaenge = int(g.gaenge)
    obj.AussenRadius = float(g.r_aussen)
    obj.TeilVorne = float(g.teil_vorne)
    obj.TeilHinten = float(g.teil_hinten)
    obj.Profil = [FreeCAD.Vector(float(u), float(r), 0.0) for u, r in g.profil]
    obj.Modellkennung = kennung


def gewinde_der_operation(obj):
    """Das gemerkte Gewinde (rundgewinde.Gewinde) oder None."""
    profil = np.array([(v.x, v.y) for v in getattr(obj, "Profil", ())], dtype=float)
    if len(profil) < 4 or not getattr(obj, "Gaenge", 0) or not getattr(obj, "Steigung", 0.0):
        return None
    r_aussen = float(obj.AussenRadius)
    oben = profil[profil[:, 1] < r_aussen - 0.05, 0]
    return rg.Gewinde(
        steigung=float(obj.Steigung),
        a0=float(obj.Anfang),
        gaenge=int(obj.Gaenge),
        r_aussen=r_aussen,
        tiefe=float(r_aussen - profil[:, 1].min()),
        breite=float(oben.max() - oben.min()) if len(oben) else 0.0,
        profil=profil,
        teil_hinten=float(obj.TeilHinten),
        teil_vorne=float(obj.TeilVorne),
    )


def gewinde_fuer(obj, modell):
    """Das Gewinde der Operation: gemerkt, solange das Modell dasselbe ist, sonst neu erkannt
    (verteilt, rundgewinde.erkennen_verteilt) und gemerkt. ValueError ohne Gewinde."""
    form = _teil(modell)
    kennung = modellkennung(form)
    g = gewinde_der_operation(obj) if obj.Modellkennung == kennung else None
    if g is None:
        g = rg.erkennen_verteilt(form, tuple(obj.Stangenachse), tuple(obj.Werkzeugrichtung))
        if g is None:
            raise ValueError(tr("rg.fehler.kein_gewinde"))
        gewinde_merken(obj, g, kennung)
    return g


def _teil(modell):
    formen = [o.Shape for o in modell if not o.Shape.isNull()]
    if not formen:
        raise ValueError(tr("vo.fehler.modell"))
    return formen[0] if len(formen) == 1 else vo._verbunden(formen)


def enden_im_job(obj, job):
    """rundgewinde.Enden aus Stange und Abständen der Operation."""
    laengs = FreeCAD.Vector(obj.Stangenachse)
    laengs.normalize()
    radius, a_hinten, a_vorne = vo.stange(job, laengs)
    _ueberlauf, abstand_futter, sicherheit = vo.abstaende(obj)
    return rg.Enden(
        stange_radius=radius,
        a_stange_vorne=a_vorne,
        a_futter=a_hinten + vr.spannlaenge_fuer_bahn(job),
        ueberlauf=float(obj.Ueberlauf),
        sicherheit=sicherheit,
        abstand_futter=abstand_futter,
        halter=float(getattr(obj, "HalterZumFutter", 0.0) or 0.0),
    )


def geschruppt_davor(obj, job):
    """[rundgewinde.Geschruppt] der „Rundum schruppen“, die im Job vor `obj` laufen (ohne `obj`:
    aller): aktiv, ohne gewählte Flächen. Leer, wenn `obj` nicht selbst im Job steht – dann ist
    offen, was davor kommt."""
    ergebnis = []
    for op in operationen_von(job):
        if op is obj:
            return ergebnis
        if not vo.ist_schruppen(op) or not getattr(op, "Active", True) or vo.flaechen(op):
            continue
        if not op.Lagen and "Touched" not in op.State:
            continue  # gerechnet, und es nimmt nichts weg (oder ging nicht)
        form = vo.form_des_controllers(op.ToolController)
        if form is None:
            continue
        ueberlauf, abstand_futter, _sicherheit = vo.abstaende(op)
        ergebnis.append(
            rg.Geschruppt(
                form,
                float(op.VorschubJeUmdrehung),
                float(op.Aufmass),
                ueberlauf,
                abstand_futter,
                vo.halter_zum_futter(op),
            )
        )
    return ergebnis if obj is None else []


def stufen_ab(job, g, form, enden, geschruppt):
    """rundgewinde.stufen_ab im Job – für die Vorschau des Assistenten und die Operation. Mit
    Reitstock ab der rohen Stange: Vor seiner Spitze lässt das Schruppen mehr stehen."""
    return rg.stufen_ab(g, form, enden, () if vr.mit_reitstock(job) else geschruppt)


def _stufen_ab_im_job(obj, job, g, form):
    return stufen_ab(job, g, form, enden_im_job(obj, job), geschruppt_davor(obj, job))


def veraltete(job):
    """Die „Rundgewinde“ im Job, deren Rundung mit einem anderen Anfang gerechnet ist, als er jetzt
    wäre (das Schruppen davor abgeschaltet, gelöscht, verschoben, geändert) – dazu die Kanten
    danach, die mit ihr rechnen. Sonst führe die Kugel in ihrer ersten Stufe so tief in die rohe
    Stange, wie das Schruppen sie hätte abnehmen sollen. Eine Operation von früher (ohne
    „StufenAb“) stuft ab der rohen Stange: Sie bleibt, bis sie jemand neu rechnet."""
    ergebnis = []
    for op in operationen_von(job):
        if not ist_rundgewinde(op) or not getattr(op, "Active", True):
            continue
        if op.Schritt == KANTEN:
            if ergebnis:
                ergebnis.append(op)
            continue
        g, form = gewinde_der_operation(op), vo.form_des_controllers(op.ToolController)
        if g is None or form is None or not op.StufenAb:
            continue
        try:
            jetzt = _stufen_ab_im_job(op, job, g, form)
        except ValueError:
            continue
        if abs(jetzt - op.StufenAb) > 1e-6:
            ergebnis.append(op)
    return ergebnis


def plan_der_operation(obj, g, form, vorher=(), job=None):
    """rundgewinde.Plan der Operation – ValueError mit dem Satz, wenn es nicht geht. Die
    Tiefenstufen der Rundung beginnen an der Stange des `job` (ohne: am Außenradius), nach einem
    „Rundum schruppen“ davor an dem, was es stehen lässt (stufen_ab) – wie die
    Vorschau im Assistenten. Früher hier immer am Außenradius: Stange Ø 44 am Teil Ø 40 zeigte die
    Vorschau 10 Stufen, angelegt wurden 6, die erste Bahn 2,5 mm tief statt ap 0,5."""
    kamm = float(obj.Kammhoehe) or rg.KAMMHOEHE
    if obj.Schritt == RUNDUNG:
        r_oben = _stufen_ab_im_job(obj, job, g, form) if job is not None else None
        plan = rg.rundung(
            g, form, float(obj.Zustellung), kamm, r_oben=r_oben, seitlich=float(obj.Seitlich)
        )
    else:
        plan = rg.kanten(g, form, WEG_WERTE.get(obj.Weg, rg.KUGEL), kamm, vorher=vorher)
    if plan.satz:
        raise ValueError(plan.satz)
    return plan


def rundungen_davor(obj, job, g):
    """[(Form, Lagen)] der aktiven „Rundgewinde“ mit dem Schritt Rundung vor `obj` im Job."""
    ergebnis = []
    for op in operationen_von(job):
        if op is obj:
            break
        if not ist_rundgewinde(op) or not getattr(op, "Active", True) or op.Schritt != RUNDUNG:
            continue
        form = vo.form_des_controllers(op.ToolController)
        if form is None:
            continue
        try:
            ergebnis.append((form, plan_der_operation(op, g, form, job=job).lagen))
        except ValueError:
            continue
    return ergebnis


def rechne(obj, job, modell):
    """Die Bahn (vierachs_bahn.Schlichtbahn) der Operation – ValueError mit einem Satz."""
    form = vo.form_des_controllers(obj.ToolController)
    if form is None:
        raise ValueError(tr("vs.fehler.form"))
    g = gewinde_fuer(obj, modell)
    vorher = rundungen_davor(obj, job, g) if obj.Schritt == KANTEN else ()
    if obj.Schritt == RUNDUNG:
        obj.StufenAb = _stufen_ab_im_job(obj, job, g, form)  # für veraltete()
    plan = plan_der_operation(obj, g, form, vorher, job)
    enden = enden_im_job(obj, job)
    enden.stange_radius = max(enden.stange_radius, g.r_aussen)
    return rg.bahn(g, form, plan.lagen, enden, kammhoehe=float(obj.Kammhoehe))


def lege_an(
    job,
    tc,
    achse,
    schritt,
    gewinde,
    kennung,
    zustellung=0.3,
    seitlich=0.0,
    kammhoehe=rg.KAMMHOEHE,
    weg=rg.RADIENFRAESER,
    abstaende=None,
    halter=0.0,
    name=None,
):
    """Legt „Rundgewinde“ im Job an – ohne eigene Transaktion, die hält der Aufrufer (der
    Assistent). `schritt`: RUNDUNG oder KANTEN; `gewinde`: rundgewinde.Gewinde (aus dem
    Nebenrechner des Assistenten) mit der `kennung` des Modells (modellkennung); `abstaende`:
    (Überlauf, Abstand zum Futter, Sicherheitsabstand) – ohne: Überlauf rundgewinde.UEBERLAUF.
    Gibt die Operation zurück."""
    dokument = job.Document
    obj = dokument.addObject("Path::FeaturePython", "Rundgewinde")
    obj.addProperty("App::PropertyBool", "DoNotSetDefaultValues", "Path")
    obj.DoNotSetDefaultValues = True
    proxy = Rundgewinde(obj, "Rundgewinde", job)
    obj.removeProperty("DoNotSetDefaultValues")
    obj.Proxy = proxy
    job.Proxy.addOperation(obj)
    obj.Active = True
    obj.ToolController = tc
    obj.OpToolDiameter = tc.Tool.Diameter
    obj.CoolantMode = job.SetupSheet.CoolantMode
    obj.StartDepth = 1.0
    vo.setze_achse(obj, achse, True)
    obj.Schritt = schritt
    obj.Weg = next(k for k, v in WEG_WERTE.items() if v == weg)
    obj.Zustellung = float(zustellung)
    obj.Seitlich = float(seitlich or 0.0)
    obj.Kammhoehe = float(kammhoehe)
    ueberlauf, abstand, sicherheit = abstaende or (rg.UEBERLAUF, vb.ABSTAND_FUTTER, vb.SICHERHEIT)
    obj.Ueberlauf, obj.AbstandFutter, obj.Sicherheitsabstand = ueberlauf, abstand, sicherheit
    obj.HalterZumFutter = halter
    gewinde_merken(obj, gewinde, kennung)
    werkzeug = f"T{tc.ToolNumber}"
    vorschlag = (
        tr("rg.name_rundung", werkzeug=werkzeug)
        if schritt == RUNDUNG
        else tr("rg.name_kanten", werkzeug=werkzeug)
    )
    obj.Label = namen.eindeutig(obj.Document, name or vorschlag, obj)
    if FreeCAD.GuiUp:
        from . import gui_vierachs_operation

        gui_vierachs_operation.Ansicht(obj.ViewObject)
    return obj


def ist_rundgewinde(op):
    """Ist `op` eine Operation dieses Moduls – „Rundgewinde“?"""
    return isinstance(getattr(op, "Proxy", None), Rundgewinde)
