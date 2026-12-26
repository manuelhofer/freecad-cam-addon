# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die CAM-Operation „Rundum schruppen“ (Spezifikation W-003, Abschnitt 10, Stufe V3c).

Eine Operation wie die von FreeCAD: ein Path::FeaturePython, dessen Proxy
Path.Op.Base.ObjectOp erbt – mit Werkzeug-Controller und Kühlmittel, ohne
Höhen und Tiefen in Z (sonst hinge die Basis ein „G0 Z Sicherheitshöhe“ an, und
das hieße bei C: längs zum Futter). Beim Neuberechnen rechnet sie ihre Bahn aus
dem Modell und der Stange des Jobs (vierachs_huelle, vierachs_bahn); ihre Werte
stehen als Eigenschaften in der Gruppe „4-Achs“. Die Spannlänge kommt vom Job
(vierachs_rohteil.spannlaenge), sonst gilt der Vorschlag. Überlauf und Abstand zum
Futter (V3f) kamen mit 0.27 dazu; ältere Operationen bekommen sie beim Laden so, dass
ihre Bahn bleibt, wie sie war. Die gewählten Flächen (V4, „Flaechen“) kamen mit 0.30: leer
heißt rundum – wie bisher.

Modul- und Klassenname stehen in jeder gespeicherten Datei – sie bleiben. Kein
Qt hier; die Anzeige liegt in gui_vierachs_operation.py.

Läuft ohne Oberfläche.
"""

import contextlib
import json
import math
from collections import OrderedDict

import FreeCAD
import Path
import Path.Op.Base as PathOp

from . import aufloesung as au
from . import fraeserform as ff
from . import freiwege as fw
from . import namen, shape_caches, uhren
from . import reitstock as rs
from . import spindel as sp
from . import vierachs_achsen as va
from . import vierachs_bahn as vb
from . import vierachs_flaechen as vf
from . import vierachs_huelle as vh
from . import vierachs_rohteil as vr
from .operation import Operation
from .sprache import tr

GRUPPE = "4-Achs"
ZUSTELLUNG = 2.0  # mm – Vorschläge, solange nichts anderes gesagt ist
STEIGUNG_ANTEIL = 0.4  # Vorschub je Umdrehung als Anteil von D
AUFMASS = 0.3  # mm
GERADE = 1e-6
WAND_RAND = 1e-3  # mm – eine Planfläche so nah an einem Ende des Teils ist seine Stirn


def tiefen_der_stange(self, obj, ignoreErrors=False):  # noqa: N803 – wie CAMs updateDepths
    """updateDepths() der Rundum-Operationen: was CAM ohne FeatureDepths setzt – die Höhen des
    Rohteils (OpStockZMin, OpStockZMax) und StartDepth oben auf ihm –, ohne das Modell. CAM maß
    dafür auch das Modell (in 26.3 mit Arbeitsebene als Kopie: `sh.transformed(matrix)`), obwohl
    ohne FeatureDepths nichts davon zählt – am Geist (STL, 68.242 Flächen) im Fenster 1,8 s je
    geänderter Tiefe beim Anlegen und 1 s beim Neuberechnen, in denen das Fenster stand."""
    if not self._setBaseAndStock(obj, ignoreErrors):
        return False
    matrix = getattr(self, "_geom_transform_matrix", None)
    if matrix is not None:
        kasten = self.stock.Shape.copy().transformShape(matrix, False, False).BoundBox
    else:
        kasten = self.stock.Shape.BoundBox
    obj.OpStockZMin = kasten.ZMin
    obj.OpStockZMax = kasten.ZMax
    if obj.StartDepth.Value != kasten.ZMax:
        obj.StartDepth = kasten.ZMax
    self.opUpdateDepths(obj)
    return None


class RundumSchruppen(Operation):
    """Proxy der Operation „Rundum schruppen“."""

    updateDepths = tiefen_der_stange

    def opFeatures(self, obj):
        return PathOp.FeatureTool | PathOp.FeatureCoolant

    def initOperation(self, obj):
        self._eigenschaften(obj)
        obj.Rundachse = "C"
        obj.Stangenachse = FreeCAD.Vector(0, 0, 1)
        obj.Werkzeugrichtung = FreeCAD.Vector(1, 0, 0)
        obj.Drehsinn = 1
        obj.QuerAufNull = True
        obj.Zustellung = ZUSTELLUNG
        obj.VorschubJeUmdrehung = 4.0
        obj.Aufmass = AUFMASS
        obj.Sicherheitsabstand = vb.SICHERHEIT
        obj.Ueberlauf = vb.ueberlauf_vorschlag(0.0)  # lege_an setzt ihn mit dem Fräser
        obj.AbstandFutter = vb.ABSTAND_FUTTER
        obj.Eintauchwinkel = vb.EINTAUCHWINKEL
        self._editormodi(obj)

    def opOnDocumentRestored(self, obj):
        neu = self._eigenschaften(obj)
        if "Ueberlauf" in neu:  # bis 0.26: kein Überlauf – das Futter begrenzte die Bahn
            obj.Ueberlauf = vb.ueberlauf_vorschlag(float(obj.OpToolDiameter) / 2)
        if "AbstandFutter" in neu:  # bis 0.26 fest 2 mm
            obj.AbstandFutter = 2.0
        if "Eintauchwinkel" in neu:  # bis 0.29: rundum, ohne Rampe
            obj.Eintauchwinkel = vb.EINTAUCHWINKEL
        self._editormodi(obj)

    @staticmethod
    def _eigenschaften(obj):
        """Legt die Eigenschaften an, die fehlen; gibt ihre Namen zurück."""
        au.eigenschaft(obj, GRUPPE)  # die Auflösung längs (mm) und rundum (Grad), T-009
        au.eigenschaft_rundum(obj, GRUPPE)
        neu = eigenschaften_anlegen(
            obj,
            achs_eigenschaften()
            + (
                ("App::PropertyLength", "Zustellung", tr("vo.eigenschaft.zustellung")),
                ("App::PropertyLength", "VorschubJeUmdrehung", tr("vo.eigenschaft.steigung")),
                ("App::PropertyLength", "Aufmass", tr("vo.eigenschaft.aufmass")),
            )
            + abstand_eigenschaften()
            + flaechen_eigenschaften()
            + (
                ("App::PropertyAngle", "Eintauchwinkel", tr("vo.eigenschaft.eintauchwinkel")),
                ("App::PropertyBool", "NurGleichlauf", tr("pf.eigenschaft.nur_gleichlauf")),
                ("App::PropertyBool", "Querachse", tr("vo.eigenschaft.querachse")),
                ("App::PropertyBool", "Stetig", tr("vo.eigenschaft.stetig")),
                ("App::PropertyBool", "NurNoetig", tr("vo.eigenschaft.nur_noetig")),
                ("App::PropertyBool", "SektorenY", tr("vo.eigenschaft.sektoren_y")),
                ("App::PropertyBool", "SektorWellen", tr("vo.eigenschaft.sektor_wellen")),
                ("App::PropertyBool", "Wendel", tr("vo.eigenschaft.wendel")),
                ("App::PropertyLength", "YWeg", tr("vo.eigenschaft.y_weg")),
                ("App::PropertyInteger", "Lagen", tr("vo.eigenschaft.lagen")),
                ("App::PropertyString", "Anstoss", tr("vo.eigenschaft.anstoss")),
            ),
        )
        if "Stetig" in neu:
            obj.Stetig = True  # auch in älteren Operationen, wie beim Schlichten (P-2026-10-11-47)
        if "NurNoetig" in neu:
            obj.NurNoetig = True  # ebenso: Folgelagen nur, wo nötig (P-2026-10-11-57)
        if "SektorWellen" in neu:
            obj.SektorWellen = True  # ebenso: Schlitze in Wellen (Manuel: „als Haken vorbelegt“)
        return neu

    @staticmethod
    def _editormodi(obj):
        obj.setEditorMode("Lagen", 1)  # nur lesen: das Ergebnis
        if "Anstoss" in obj.PropertiesList:  # für „Kollision prüfen“ (anstoss_von), verborgen
            obj.setEditorMode("Anstoss", 2)
        if "Workplane" in obj.PropertiesList:  # Wochen-Build: die Bahn dreht selbst
            obj.setEditorMode("Workplane", 2)

    @uhren.atmend_rechnen
    def opExecute(self, obj):
        try:
            if not self.horizFeed or self.horizFeed <= 0:
                raise ValueError(tr("vo.fehler.vorschub"))
            bahn = rechne(obj, self.job, self.model, self.radius)
        except ValueError as fehler:
            obj.Lagen = 0
            FreeCAD.Console.PrintError(f"{obj.Label}: {fehler}\n")
            self.commandlist.append(Path.Command(f"({_ascii(str(fehler))})"))
            return
        obj.Lagen = bahn.lagen
        if "Anstoss" in obj.PropertiesList:
            text = json.dumps([round(float(x), 3) for x in bahn.anstoss]) if bahn.anstoss else ""
            if obj.Anstoss != text:
                obj.Anstoss = text
        if bahn.hinten_frei > 0:
            from .reichweite import weg_text

            hinweis = tr("vb.hinten_frei", laenge=weg_text(bahn.hinten_frei))
            FreeCAD.Console.PrintWarning(f"{obj.Label}: {hinweis}\n")
        self.commandlist.extend(kommentar_vorn(obj))
        self.commandlist.extend(
            vb.befehle(
                bahn,
                obj.Stangenachse,
                obj.Werkzeugrichtung,
                obj.Rundachse,
                obj.Drehsinn,
                self.horizFeed * 60.0,  # CAM führt mm/s
                obj.QuerAufNull,
                eintauchvorschub(self),
                fw.freivorschub_fuer(self.job),  # im Freien schnell (vierachs_bahn._frei)
                fraeser_radius=float(obj.OpToolDiameter) / 2,
                turning_speed=fw.turning_speed_for(self.job, obj.Rundachse),
            )
        )


def anstoss_von(obj):
    """(heraus, mindestens, a von, a bis) aus der letzten Bahn der Operation (Bahn.anstoss): Der
    Halter hielt die Spitze höher als die Schneide allein – leer, wenn nicht oder unbekannt."""
    text = getattr(obj, "Anstoss", "") or ""
    try:
        werte = json.loads(text) if text else []
    except ValueError:
        return ()
    return tuple(float(x) for x in werte) if len(werte) == 4 else ()


def eintauchvorschub(proxy):
    """Der Vorschub senkrecht ins Material (mm/min) vom Werkzeug-Controller – None ohne ihn."""
    senkrecht = getattr(proxy, "vertFeed", 0) or 0
    return senkrecht * 60.0 if senkrecht > 0 else None  # CAM führt mm/s


def flaechen_eigenschaften():
    """Die gewählten Flächen (V4) – „Rundum schruppen“ und „Rundum schlichten“ haben sie
    beide, wie achs_eigenschaften(). Leer: rundum; ältere Operationen bekommen sie leer."""
    return (("App::PropertyStringList", "Flaechen", tr("vo.eigenschaft.flaechen")),)


def flaechen(obj):
    """Die gewählten Flächen der Operation („Face3“ …) – leer: rundum."""
    return tuple(getattr(obj, "Flaechen", ()) or ())


def achs_eigenschaften():
    """Die Eigenschaften der Rundachse – „Rundum schruppen“ und „Rundum schlichten“
    (vierachs_schlichten) haben sie beide: (Typ, Name, Text)."""
    return (
        ("App::PropertyString", "Rundachse", tr("vo.eigenschaft.rundachse")),
        ("App::PropertyVector", "Stangenachse", tr("vo.eigenschaft.stangenachse")),
        ("App::PropertyVector", "Werkzeugrichtung", tr("vo.eigenschaft.werkzeugrichtung")),
        ("App::PropertyInteger", "Drehsinn", tr("vo.eigenschaft.drehsinn")),
        ("App::PropertyBool", "QuerAufNull", tr("vo.eigenschaft.quer_auf_null")),
    )


def abstand_eigenschaften():
    """Überlauf, Abstand zum Futter, Sicherheitsabstand und wie weit der Halter zum Futter
    hin reicht – wie achs_eigenschaften(). Den Halter gibt es seit 0.29: Ältere Operationen
    bekommen 0, ihre Bahn bleibt."""
    return (
        ("App::PropertyLength", "Ueberlauf", tr("vo.eigenschaft.ueberlauf")),
        ("App::PropertyLength", "AbstandFutter", tr("vo.eigenschaft.abstand_futter")),
        ("App::PropertyLength", "Sicherheitsabstand", tr("vo.eigenschaft.sicherheit")),
        ("App::PropertyLength", "HalterZumFutter", tr("vo.eigenschaft.halter_zum_futter")),
    )


def eigenschaften_anlegen(obj, liste):
    """Legt die Eigenschaften aus `liste` ((Typ, Name, Text)) in der Gruppe „4-Achs“ an, die
    fehlen; gibt ihre Namen zurück."""
    neu = []
    for typ, name, text in liste:
        if name not in obj.PropertiesList:
            obj.addProperty(typ, name, GRUPPE, text)
            neu.append(name)
    return neu


def form_des_controllers(tc):
    """Die Form des Fräsers eines Werkzeug-Controllers (fraeserform.Form), oder None."""
    from .werkzeuge_aus_cam import vom_controller

    werkzeug = vom_controller(tc)
    return ff.von_werkzeug(werkzeug) if werkzeug is not None else None


def rechne(obj, job, modell, fraeser_radius):
    """Die Bahn (vierachs_bahn.Bahn) für die Operation `obj` im Job – ValueError mit einem
    Satz, wenn es nicht geht."""
    return bahn_fuer(
        job,
        modell,
        obj.Stangenachse,
        obj.Werkzeugrichtung,
        fraeser_radius,
        float(obj.Zustellung),
        float(obj.VorschubJeUmdrehung),
        float(obj.Aufmass),
        float(obj.Sicherheitsabstand),
        float(obj.Ueberlauf),
        float(obj.AbstandFutter),
        halter_zum_futter(obj),
        flaechen(obj),
        float(obj.Eintauchwinkel),
        gleichlauf=sp.fuer_m3(True, obj.ToolController),
        nur_gleichlauf=bool(getattr(obj, "NurGleichlauf", False)),
        form=form_des_controllers(obj.ToolController),
        querachse=bool(getattr(obj, "Querachse", False)),
        stetig=bool(getattr(obj, "Stetig", True)),
        nur_noetig=bool(getattr(obj, "NurNoetig", True)),
        schritt_a=au.wert(obj, vh.SCHRITT_A),
        schritt_phi=au.wert_rundum(obj, vh.SCHRITT_PHI),
        oben=ueber_der_schneide(obj.ToolController),
        sektoren_y=bool(getattr(obj, "SektorenY", False)),
        y_weg=y_weg_von(obj),
        wendel=bool(getattr(obj, "Wendel", False)),
        sektor_wellen=bool(getattr(obj, "SektorWellen", True)),
        hinauf_frei=hinauf_frei(obj.ToolController),
    )


def y_weg_von(obj):
    """So weit fährt die Querachse von der Mitte aus (Schruppwerte.y_weg): die Eigenschaft YWeg
    der Operation, 0 oder ohne sie: unbegrenzt."""
    wert = float(getattr(obj, "YWeg", 0.0) or 0.0)
    return wert if wert > 0.0 else math.inf


def ueber_der_schneide(tc):
    """((Radius, ab der Spitze), …) über der Schneide des Werkzeugs (Schruppwerte.oben): der
    Schaft ab der Auskragung N (sonst ab der Schneide), der Halter ab dem, was aus ihm
    herausschaut – aus der Werkzeugverwaltung (der gewählte Halter, sonst der vorgeschlagene).
    Leer, wenn das Werkzeug unbekannt ist."""
    from . import job_schnittwerte as js
    from . import werkzeuge as wz
    from .werkzeuge_aus_cam import vom_controller

    werkzeug = None
    bibliothek = None
    with contextlib.suppress(Exception):  # ohne lesbare Werkzeugverwaltung: das ToolBit allein
        bibliothek = wz.Bibliothek.laden()
        werkzeug = js.werkzeug_von(tc, bibliothek)
        from . import magazin as mg

        mg.fuer_controller(tc, bibliothek)  # der Halter aus dem Magazin der Maschine (W-024)
    if werkzeug is None:
        werkzeug = vom_controller(tc) if tc is not None else None
    return stufen_des_werkzeugs(werkzeug, bibliothek)


def hinauf_frei(tc):
    """Ob der Fräser des Controllers längs seiner Achse im Freivorschub hinauf darf
    (vierachs_bahn.Schruppwerte.hinauf_frei): nur, wenn über der Schneide nichts schmaler wird –
    kein Lollipop, kein Schwalbenschwanz, kein Hals oder Schaft dünner als die Schneide. Dann fährt
    er nur dorthin, wo eben noch sein Schaft stand. Unbekannt: nein."""
    from . import job_schnittwerte as js
    from . import werkzeuge as wz
    from .werkzeuge_aus_cam import vom_controller

    werkzeug = None
    with contextlib.suppress(Exception):  # ohne lesbare Werkzeugverwaltung: das ToolBit allein
        werkzeug = js.werkzeug_von(tc, wz.Bibliothek.laden())
    if werkzeug is None and tc is not None:
        with contextlib.suppress(Exception):
            werkzeug = vom_controller(tc)
    return oben_nicht_schmaler(werkzeug)


def oben_nicht_schmaler(werkzeug):
    """hinauf_frei() für ein Werkzeug der Werkzeugverwaltung (None: nein)."""
    from . import werkzeuge as wz

    if werkzeug is None or werkzeug.art in (wz.LOLLIPOPFRAESER, wz.SCHWALBENSCHWANZFRAESER):
        return False
    durchmesser = float(werkzeug.durchmesser or 0.0)
    schmaler = [float(d or 0.0) for d in (werkzeug.hals_d, werkzeug.schaft)]
    return durchmesser > 0.0 and all(d <= 0.0 or d >= durchmesser - GERADE for d in schmaler)


def stufen_des_werkzeugs(werkzeug, bibliothek):
    """ueber_der_schneide() für ein Werkzeug der Werkzeugverwaltung (`bibliothek` für den Halter;
    None: ohne Halter) – auch für die Vorschau des Assistenten."""
    from . import halter as hl
    from . import werkzeuge as wz

    if werkzeug is None:
        return ()
    stufen = []
    reicht = werkzeug.auskragung or werkzeug.schneidenlaenge
    schaft = werkzeug.schaft or werkzeug.durchmesser
    if reicht > 0 and schaft > 0:
        stufen.append((schaft / 2, float(reicht)))
    halter = bibliothek.halter_fuer_pruefung(werkzeug) if bibliothek is not None else None
    if halter is not None:
        heraus = wz.laenge_im_halter(werkzeug, halter) - halter.laenge
        if heraus > 0:
            stufen.append((hl.seitlich(halter), float(heraus)))
    return tuple(stufen)


def bahn_fuer(
    job,
    modell,
    laengs,
    radial,
    fraeser_radius,
    zustellung,
    steigung,
    aufmass,
    sicherheit=None,
    ueberlauf=None,
    abstand_futter=None,
    halter=0.0,
    flaechen_=(),
    eintauchwinkel=vb.EINTAUCHWINKEL,
    gleichlauf=True,
    nur_gleichlauf=False,
    form=None,
    r_tiefste=-math.inf,
    querachse=False,
    schritt_a=vh.SCHRITT_A,
    schritt_phi=vh.SCHRITT_PHI,
    stetig=False,
    nur_noetig=False,
    oben=(),
    sektoren_y=False,
    y_weg=math.inf,
    wendel=False,
    sektor_wellen=True,
    hinauf_frei=False,
):
    """Die Schruppbahn für Modell und Stange des Jobs – auch für die Vorschau im Assistenten,
    bevor es die Operation gibt. Ohne Angabe gelten Sicherheitsabstand, Überlauf und Abstand
    zum Futter wie vorgeschlagen; `halter`: so weit reicht der Halter seitlich über die
    Werkzeugachse (halter.seitlich); `flaechen_`: die gewählten Flächen („Face3“ …), leer:
    rundum; `eintauchwinkel` (Grad) für die Rampe ins Material zwischen ihnen; `gleichlauf`:
    die Spirale im Gleichlauf für M3 (spindel.fuer_m3 mit dem Controller); `querachse`: die
    Spirale mit der Querachse (vierachs_bahn.Schruppwerte.querachse), `stetig`: C dreht dabei nie
    zurück (Schruppwerte.stetig), `nur_noetig`: Folgelagen nur, wo die davor über der Hüllfläche
    blieb (Schruppwerte.nur_noetig); `sektoren_y`: in Sektoren Zeilen mit Y bei stehender
    Rundachse (Schruppwerte.sektoren_y, W-026), `y_weg`: so weit fährt Y von der Mitte aus
    (Schruppwerte.y_weg); `wendel`: die Wendelnut des Teils der Nut nach (Schruppwerte.wendel,
    W-030); `hinauf_frei`: längs der Werkzeugachse hinauf im Freivorschub (hinauf_frei()).
    ValueError mit einem Satz, wenn es nicht geht."""
    laengs = FreeCAD.Vector(laengs)
    if laengs.Length < GERADE:
        raise ValueError(tr("vo.fehler.achse"))
    laengs.normalize()
    radius, a_hinten, a_vorne = stange(job, laengs)
    formen = [o.Shape for o in modell if not o.Shape.isNull()]
    if not formen:
        raise ValueError(tr("vo.fehler.modell"))
    teil = formen[0] if len(formen) == 1 else _verbunden(formen)
    werte = vb.Schruppwerte(
        fraeser_radius=fraeser_radius,
        stange_radius=radius,
        zustellung=zustellung,
        steigung=steigung,
        aufmass=aufmass,
        a_stange_vorne=a_vorne,
        a_futter=a_hinten + vr.spannlaenge_fuer_bahn(job),
        sicherheit=vb.SICHERHEIT if sicherheit is None else sicherheit,
        ueberlauf=ueberlauf,
        abstand_futter=vb.ABSTAND_FUTTER if abstand_futter is None else abstand_futter,
        halter=halter,
        waende=waende(teil, laengs),
        bereich=vf.bereich_fuer(teil, laengs, radial, flaechen_, fraeser_radius),
        eintauchwinkel=eintauchwinkel,
        gleichlauf=gleichlauf,
        nur_gleichlauf=nur_gleichlauf,
        form=form,
        r_tiefste=r_tiefste,
        querachse=querachse,
        stetig=stetig,
        nur_noetig=nur_noetig,
        oben=tuple(oben),
        sektoren_y=sektoren_y,
        y_weg=y_weg,
        sektor_wellen=sektor_wellen,
        hinauf_frei=hinauf_frei,
    )
    uhren.atmen()  # beim Anlegen: die Wände am Geist (STL) 0,1–0,5 s – das Fenster zeichnet neu
    netz = vh.vernetze(teil)
    if wendel:
        from dataclasses import replace

        from . import vierachs_wendel as vw

        erkannt = vw.erkennen(netz, laengs, radial)
        if erkannt is None:
            raise ValueError(tr("vw.fehler.keine"))
        werte = replace(werte, wendel=erkannt)
    # Mit Reitstock: Spitze und Zapfen als Teil dazu – die Bahn hält Abstand wie zum Futter.
    netz = rs.mit_schutz(netz, job, laengs, werte.abstand_futter)
    # Dieselbe Schruppbahn rechnet „Rundum schlichten“ nach (für den Rest darüber) – gemerkt, nach
    # allem, wovon sie abhängt: am 4-Achs-Testteil 3,8 s je Neuberechnen weniger.
    schluessel = (
        vh.kennung(netz),
        tuple(laengs),
        tuple(FreeCAD.Vector(radial)),
        tuple(flaechen_),
        werte.form,
        tuple(
            getattr(werte, feld)
            for feld in (
                "fraeser_radius",
                "stange_radius",
                "zustellung",
                "steigung",
                "aufmass",
                "a_stange_vorne",
                "a_futter",
                "sicherheit",
                "ueberlauf",
                "abstand_futter",
                "halter",
                "eintauchwinkel",
                "gleichlauf",
                "nur_gleichlauf",
                "r_tiefste",
                "querachse",
                "stetig",
                "nur_noetig",
                "oben",
                "sektoren_y",
                "y_weg",
                "wendel",
                "sektor_wellen",
                "hinauf_frei",
            )
        ),
        schritt_a,
        schritt_phi,
    )
    gemerkt = _BAHNEN.get(schluessel)
    if gemerkt is not None:
        _BAHNEN.move_to_end(schluessel)
        return gemerkt
    bahn = vb.schruppen(netz, laengs, radial, werte, schritt_a, schritt_phi)
    # Der Schlüssel reist mit der Bahn: Rechnet sie die Vorschau im Nebenrechner, merkt der
    # Assistent sie hier (merke_bahn) – „Anlegen“ rechnet sie dann nicht noch einmal (am Geist
    # dauerte „Anlegen“ nach der Vorschau 7,4 min).
    bahn.schluessel = schluessel
    merke_bahn(bahn)
    return bahn


def merke_bahn(bahn):
    """Merkt eine Schruppbahn unter ihrem Schlüssel (bahn_fuer) – auch eine aus dem
    Nebenrechner. Ohne Schlüssel nichts."""
    schluessel = getattr(bahn, "schluessel", None)
    if not schluessel:
        return
    _BAHNEN[schluessel] = bahn
    _BAHNEN.move_to_end(schluessel)
    while len(_BAHNEN) > _BAHNEN_HOECHSTENS:
        _BAHNEN.popitem(last=False)


_BAHNEN = OrderedDict()  # die zuletzt gerechneten Schruppbahnen (bahn_fuer)
shape_caches.register(_BAHNEN)
_BAHNEN_HOECHSTENS = 8


def stange(job, laengs):
    """(Radius, a hinten, a vorne) der runden Stange des Jobs, längs `laengs` – die Achse
    muss durch den Nullpunkt des Jobs gehen. ValueError, wenn es keine solche ist."""
    rohteil = getattr(job, "Stock", None)
    if rohteil is None or not hasattr(rohteil, "Radius") or not hasattr(rohteil, "Height"):
        raise ValueError(tr("vo.fehler.stange"))
    richtung = rohteil.Placement.Rotation.multVec(FreeCAD.Vector(0, 0, 1))
    basis = rohteil.Placement.Base
    neben = basis - laengs * basis.dot(laengs)
    if abs(abs(richtung.dot(laengs)) - 1) > GERADE or neben.Length > 1e-3:
        raise ValueError(tr("vo.fehler.stange_achse"))
    enden = (basis.dot(laengs), (basis + richtung * float(rohteil.Height)).dot(laengs))
    return float(rohteil.Radius), min(enden), max(enden)


def waende(form, laengs):
    """[(a, Seite)] der Wände des Teils: ebene Flächen quer zur Stangenachse zwischen seinem
    hinteren und vorderen Ende (ein Absatz, die Flanke einer Nut) – Seite +1, wenn die Wand
    nach vorn schaut, −1, wenn zum Futter hin. Vor jeder hält die Spirale eine Umdrehung an
    (Ringgang, D-42)."""
    laengs = FreeCAD.Vector(laengs)
    from . import stl_teil

    aus_stl = stl_teil.netz_fuer(form)
    if aus_stl is not None:
        return _waende_der_dreiecke(*aus_stl, laengs)
    enden = [v.Point.dot(laengs) for v in form.Vertexes]
    if not enden:
        return ()
    hinten, vorne = min(enden), max(enden)
    gefunden = set()
    for flaeche in form.Faces:
        if not vr.ist_eben(flaeche):
            continue
        quer = vr.aussennormale(flaeche).dot(laengs)
        if abs(abs(quer) - 1) > GERADE:
            continue
        a = flaeche.CenterOfMass.dot(laengs)
        if hinten + WAND_RAND < a < vorne - WAND_RAND:
            gefunden.add((round(a, 6), 1 if quer > 0 else -1))
    return tuple(sorted(gefunden))


def _waende_der_dreiecke(punkte, dreiecke, laengs):
    """waende() für einen Körper aus einem STL (stl_teil.netz_fuer): jedes Dreieck ist eine ebene
    Fläche – mit numpy statt 68.242 Flächen einzeln (P-2026-10-11-100)."""
    import numpy as np

    l_ = np.array(tuple(laengs), dtype=float)
    a_punkte = punkte @ l_
    if not len(a_punkte):
        return ()
    hinten, vorne = float(a_punkte.min()), float(a_punkte.max())
    p0, p1, p2 = punkte[dreiecke[:, 0]], punkte[dreiecke[:, 1]], punkte[dreiecke[:, 2]]
    normalen = np.cross(p1 - p0, p2 - p0)
    laenge = np.linalg.norm(normalen, axis=1)
    gueltig = laenge > 1e-12
    quer = np.zeros(len(dreiecke))
    quer[gueltig] = (normalen[gueltig] @ l_) / laenge[gueltig]
    a = (p0 + p1 + p2) @ l_ / 3.0
    wand = gueltig & (np.abs(np.abs(quer) - 1) <= GERADE)
    wand &= (a > hinten + WAND_RAND) & (a < vorne - WAND_RAND)
    return tuple(
        sorted(
            {
                (round(float(w), 6), 1 if q > 0 else -1)
                for w, q in zip(a[wand], quer[wand], strict=True)
            }
        )
    )


def _verbunden(formen):
    import Part

    return Part.makeCompound(formen)


def lege_an(
    job,
    tc,
    achse,
    zustellung,
    steigung,
    aufmass,
    quer_auf_null=True,
    name=None,
    abstaende=None,
    halter=0.0,
    flaechen_=(),
    eintauchwinkel=None,
    nur_gleichlauf=False,
    querachse=False,
    stetig=True,
    nur_noetig=True,
    sektoren_y=False,
    y_weg=0.0,
    wendel=False,
    sektor_wellen=True,
):
    """Legt „Rundum schruppen“ im Job an – ohne eigene Transaktion, die hält der Aufrufer
    (der Assistent). `achse`: vierachs_achsen.Stangenachse. `abstaende`: (Überlauf, Abstand
    zum Futter, Sicherheitsabstand) – ohne: die Vorschläge. `halter`: so weit reicht der
    Halter des Werkzeugs seitlich über dessen Achse (halter.seitlich). `flaechen_`: die
    gewählten Flächen („Face3“ …), leer: rundum; `eintauchwinkel`: Grad, ohne der Vorschlag.
    Gibt die Operation zurück.

    Angelegt wie FreeCADs eigene Operationen, aber mit DoNotSetDefaultValues:
    Sonst fragte FreeCAD nach Job und Controller, sobald es mehrere gibt – in
    FreeCADCmd ein Fehler.
    """
    dokument = job.Document
    obj = dokument.addObject("Path::FeaturePython", "RundumSchruppen")
    obj.addProperty("App::PropertyBool", "DoNotSetDefaultValues", "Path")
    obj.DoNotSetDefaultValues = True
    proxy = RundumSchruppen(obj, "RundumSchruppen", job)
    obj.removeProperty("DoNotSetDefaultValues")
    obj.Proxy = proxy
    job.Proxy.addOperation(obj)
    obj.Active = True
    obj.ToolController = tc
    obj.OpToolDiameter = tc.Tool.Diameter
    obj.CoolantMode = job.SetupSheet.CoolantMode
    obj.StartDepth = 1.0
    setze_achse(obj, achse, quer_auf_null)
    obj.Zustellung = zustellung
    obj.VorschubJeUmdrehung = steigung
    obj.Aufmass = aufmass
    _setze_abstaende(obj, abstaende or vorgeschlagene_abstaende(float(tc.Tool.Diameter) / 2, job))
    obj.HalterZumFutter = halter
    obj.Flaechen = list(flaechen_)
    if eintauchwinkel:
        obj.Eintauchwinkel = eintauchwinkel
    obj.NurGleichlauf = bool(nur_gleichlauf)
    obj.Querachse = bool(querachse)
    obj.Stetig = bool(stetig)
    obj.NurNoetig = bool(nur_noetig)
    obj.SektorenY = bool(sektoren_y)
    obj.YWeg = float(y_weg) if y_weg and math.isfinite(y_weg) else 0.0
    obj.Wendel = bool(wendel)
    obj.SektorWellen = bool(sektor_wellen)
    obj.Label = namen.eindeutig(
        obj.Document, name or tr("vo.name", werkzeug=f"T{tc.ToolNumber}"), obj
    )
    if FreeCAD.GuiUp:
        from . import gui_vierachs_operation

        gui_vierachs_operation.Ansicht(obj.ViewObject)
    return obj


def vorgeschlagene_abstaende(fraeser_radius, job=None):
    """(Überlauf, Abstand zum Futter, Sicherheitsabstand), wie vorgeschlagen (mm) – der Überlauf
    aus der Abstechbreite des Jobs."""
    abstech = vr.abstechbreite(job) if job is not None else vb.ABSTECHBREITE
    return (
        vb.ueberlauf_vorschlag(fraeser_radius, abstech),
        vb.ABSTAND_FUTTER,
        vb.SICHERHEIT,
    )


def abstaende(obj):
    """(Überlauf, Abstand zum Futter, Sicherheitsabstand) der Operation (mm)."""
    return float(obj.Ueberlauf), float(obj.AbstandFutter), float(obj.Sicherheitsabstand)


def _setze_abstaende(obj, werte):
    obj.Ueberlauf, obj.AbstandFutter, obj.Sicherheitsabstand = werte


def halter_zum_futter(obj):
    """So weit reicht der Halter der Operation seitlich über die Werkzeugachse (mm)."""
    return float(obj.HalterZumFutter)


def aendere(
    obj,
    tc,
    zustellung,
    steigung,
    aufmass,
    abstaende_=None,
    halter_=None,
    flaechen_=None,
    eintauchwinkel=None,
    nur_gleichlauf=None,
    querachse=None,
    stetig=None,
    nur_noetig=None,
    sektoren_y=None,
    y_weg=None,
    wendel=None,
    sektor_wellen=None,
):
    """Gibt der Operation einen (anderen) Werkzeug-Controller und neue Werte – ohne eigene
    Transaktion, die hält der Aufrufer (der Assistent beim Ändern). `abstaende_`, `halter_`,
    `flaechen_` und `eintauchwinkel`: wie bei lege_an; ohne bleiben sie. Der Name folgt dem
    Werkzeug, solange es der vorgeschlagene ist: „Rundum schruppen T1“ wird „… T3“."""
    if _vorgeschlagener_name(obj.Label):
        obj.Label = namen.eindeutig(obj.Document, tr("vo.name", werkzeug=f"T{tc.ToolNumber}"), obj)
    obj.ToolController = tc
    obj.OpToolDiameter = tc.Tool.Diameter
    obj.Zustellung = zustellung
    obj.VorschubJeUmdrehung = steigung
    obj.Aufmass = aufmass
    if abstaende_ is not None:
        _setze_abstaende(obj, abstaende_)
    if halter_ is not None:
        obj.HalterZumFutter = halter_
    if flaechen_ is not None and list(flaechen_) != list(obj.Flaechen):
        obj.Flaechen = list(flaechen_)
    if eintauchwinkel:
        obj.Eintauchwinkel = eintauchwinkel
    if nur_gleichlauf is not None:
        obj.NurGleichlauf = bool(nur_gleichlauf)
    if querachse is not None and bool(querachse) != bool(getattr(obj, "Querachse", False)):
        obj.Querachse = bool(querachse)
    if stetig is not None and bool(stetig) != bool(getattr(obj, "Stetig", True)):
        obj.Stetig = bool(stetig)
    if nur_noetig is not None and bool(nur_noetig) != bool(getattr(obj, "NurNoetig", True)):
        obj.NurNoetig = bool(nur_noetig)
    if sektoren_y is not None and bool(sektoren_y) != bool(getattr(obj, "SektorenY", False)):
        obj.SektorenY = bool(sektoren_y)
    if y_weg is not None:
        wert = float(y_weg) if y_weg and math.isfinite(y_weg) else 0.0
        if abs(wert - float(getattr(obj, "YWeg", 0.0) or 0.0)) > 1e-9:
            obj.YWeg = wert
    if wendel is not None and bool(wendel) != bool(getattr(obj, "Wendel", False)):
        obj.Wendel = bool(wendel)
    if sektor_wellen is not None and bool(sektor_wellen) != bool(
        getattr(obj, "SektorWellen", True)
    ):
        obj.SektorWellen = bool(sektor_wellen)


def setze_achse(obj, achse, quer_auf_null=None):
    """Rundachse, Stangenachse, Werkzeugrichtung, Drehsinn und „quer auf 0“ der Operation aus
    `achse` (vierachs_achsen.Stangenachse) – nur, was sich ändert. `quer_auf_null`: ohne
    Angabe wie `achse.quer`."""
    werte = {
        "Rundachse": achse.buchstabe,
        "Stangenachse": FreeCAD.Vector(achse.laengs),
        "Werkzeugrichtung": va.radial(achse),
        "Drehsinn": achse.drehsinn,
        "QuerAufNull": achse.quer if quer_auf_null is None else quer_auf_null,
    }
    for name, wert in werte.items():
        if getattr(obj, name) != wert:
            setattr(obj, name, wert)
    # In geschwenkter Lage („C, A auf 90°“): die Rundachsen, die fest stehen – nur an Operationen,
    # die so rechnen; an allen anderen gibt es die Eigenschaften nicht (sie bleiben, wie sie waren).
    # Gerechnet wird mit der Stellung wie das Gelenk („A90“, ausgeblendet); im Eigenschaftseditor
    # steht sie, wie die Steuerung sie zeigt („A −90°“) – wie in der Liste des Assistenten, im
    # Programm und im Einrichtblatt (Zweifler 2026-11-14: „A90“ hier, „A −90°“ dort).
    text = va.schwenk_text(achse)
    anzeige = (getattr(achse, "anzeige", "") or text) if text else ""
    for name, wert, modus, hilfe in (
        (SCHWENK_GELENK, text, 2, tr("vo.eigenschaft.schwenk_gelenk")),
        (SCHWENKSTELLUNG, anzeige, 1, tr("vo.eigenschaft.schwenk")),  # nur lesen: mit der Achse
    ):
        if text and name not in obj.PropertiesList:
            obj.addProperty("App::PropertyString", name, GRUPPE, hilfe)
            obj.setEditorMode(name, modus)
        if name in obj.PropertiesList and getattr(obj, name) != wert:
            setattr(obj, name, wert)


SCHWENK_GELENK = (
    "SchwenkGelenk"  # die festen Rundachsen in geschwenkter Lage, wie das Gelenk („A90“)
)
SCHWENKSTELLUNG = "Schwenkstellung"  # … wie die Steuerung sie zeigt („A −90°“)


def schwenk(op):
    """{Buchstabe: Stellung wie das Gelenk} der Rundachsen, die in geschwenkter Lage fest stehen,
    solange die Operation dreht („C, A auf 90°“, vierachs_achsen.geschwenkt) – leer sonst."""
    return dict(va.schwenk_aus_text(getattr(op, SCHWENK_GELENK, "")))


# So beginnt pfad_kommentar – das Programm des Addons lässt ihn aus.
KOMMENTAR_GESCHWENKT = "(CAM-Addon:"


def kommentar_vorn(op):
    """[Path.Command] vorn in die Bahn einer 4-Achs-Operation: in geschwenkter Lage der Kommentar
    pfad_kommentar, sonst nichts. Die Bahn liegt im Job (C dreht um Z, so zeigt FreeCAD sie
    richtig) – ein Maschinenprogramm wird sie erst mit dem Schwenken und dem Nullpunkt danach
    (schwenken.schwenkung_der_operation). FreeCADs eigene Postprozessoren kennen das nicht: Bei A0
    steht das Rohr senkrecht, der Fräser Ø 8 fuhr bei Y32 im Eilgang 75 mm am Mantel hinunter
    (Zweifler 2026-11-14). Der Kommentar steht dort im Programm ganz vorn."""
    return [Path.Command(pfad_kommentar(op))] if schwenk(op) else []


def pfad_kommentar(op):
    """Der Kommentar vorn in der Bahn einer Operation in geschwenkter Lage (Path.Command-Name):
    nur über „Programm schreiben“ des Addons ein Maschinenprogramm."""
    # „A −90°“ in ASCII: „A -90“ – sonst „A ?90?“ (_ascii ersetzt, was es nicht kennt).
    schwenk = schwenk_anzeige(op).replace("−", "-").replace("°", "")
    text = _ascii(tr("vo.pfad.geschwenkt", schwenk=schwenk))
    return f"{KOMMENTAR_GESCHWENKT} {text})"


def schwenk_anzeige(op):
    """Die festen Rundachsen der Operation, wie die Steuerung sie zeigt („A −90°“) – für Hinweise
    und Kommentare; leer in Grundstellung."""
    return str(getattr(op, SCHWENKSTELLUNG, "") or "")


def _vorgeschlagener_name(name):
    """Ist `name` einer, wie lege_an ihn vergibt („Rundum schruppen T3“) – auch mit „ (2)“ dahinter?"""
    return namen.nach_vorlage(name, tr("vo.name", werkzeug="\0"))


def ist_rundum(op):
    """Ist `op` eine 4-Achs-Operation des Addons: „Rundum schruppen“, „Rundum schlichten“
    (vierachs_schlichten), „Plan indexiert“ (vierachs_plan), „Rundum entgraten“
    (vierachs_entgraten) oder „Rundgewinde“ (rundgewinde_operation)?"""
    name = type(getattr(op, "Proxy", None)).__name__
    return ist_schruppen(op) or name in (
        "RundumSchlichten",
        "PlanIndexiert",
        "RundumEntgraten",
        "Rundgewinde",
    )


def ist_schruppen(op):
    """Ist `op` eine Operation dieses Moduls – „Rundum schruppen“?"""
    return isinstance(getattr(op, "Proxy", None), RundumSchruppen)


def _ascii(text):
    """Für Kommentare im NC-Programm: ohne Umlaute – nicht jede Steuerung nimmt sie. „Ø“ und die
    Anführungszeichen wie im Programm (postprozessor.ascii_text), kein „?“ dafür (VR-14)."""
    from .postprozessor import ascii_text

    # Ein „;“ beginnt für Path.Command einen Kommentar – der Satz zur Stirnseite kam zerhackt an.
    text = ascii_text(text).replace(";", ",")
    return text.replace("(", "[").replace(")", "]")
