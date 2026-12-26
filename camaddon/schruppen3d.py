# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die CAM-Operation „3D-Schruppen“ (W-006 4.2 Punkt 1) – das Rohteil über Freiformflächen in
Lagen wegräumen: Hauptlagen bei vollem ap und schmalem ae wie das Räumen, dazwischen
Zwischenlagen nur dort, wo über der Fläche noch eine Treppe steht (schruppen3d_bahn). Mit dem
Durchmesser des Fräsers davor (`DurchmesserDavor` > 0) ist sie „Restschruppen“ (W-006 4.2
Punkt 2): nur, was der größere Fräser davor stehen ließ.

Wie „Räumen“ eine eigene Operation (erbt FreeCADs ObjectOp) mit Werkzeug-Controller,
Kühlmittel und FreeCADs Tiefen und Höhen. Beim Neuberechnen rechnet sie ihre Bahn aus Modell
und Rohteil des Jobs, mit dem Fräser aus dem ToolBit des Controllers und seinen Vorschüben für
die Zeit.

Modul- und Klassenname stehen in jeder gespeicherten Datei – sie bleiben. Der Modulname ist
zugleich ihre Art für „Schnittwerte in den Job“ (job_schnittwerte.operationsart): Einsatz
„Schruppen“. Kein Qt hier.

Läuft ohne Oberfläche.
"""

import FreeCAD
import Path
import Path.Op.Base as PathOp

from . import aufloesung as au
from . import bahn as bn
from . import fraeserform as ff
from . import freiwege as fw
from . import hoehenfeld as hf
from . import kontur as ko
from . import materialstand as mst
from . import namen, uhren
from . import planfraesen as pf
from . import raeumen as ra
from . import raeumen_bahn as rb
from . import schruppen3d_bahn as sr
from . import spindel as sp
from . import vierachs_bahn as vb
from . import vierachs_operation as vo
from . import vierachs_schlichten as vs
from .operation import Operation, choose_faces
from .sprache import tr

GRUPPE = "Fräsen"
AUFMASS = ra.AUFMASS
STRATEGIEN = ("Automatisch", "Kontur", "Raeumen", "Entlang")
_STRATEGIE_VARIANTE = {
    "Automatisch": "",
    "Kontur": sr.KONTUR,
    "Raeumen": sr.RAEUMEN,
    "Entlang": sr.ENTLANG,
}
# Eigenschaften, die bei einer Strategie nichts an der Bahn ändern – das kompakte Fenster zeigt
# sie dann nicht (gui_operation_panel, `ohne_wirkung` am Proxy). Gemessen am Dach und am „testteil
# schräge“ (2026-12-19, je Feld ein zweiter Wert, Bahn verglichen): „Entlang“ fährt die volle
# Tiefe in Zeilen (keine Zwischenlagen, kein Raster – sr._entlang rechnet aus der Hüllfläche) und
# immer über das ganze Rohteil; im Restschruppen gibt es „Entlang“ nicht. Bei „Kontur“ steht
# nichts hier: Fällt sie auf das Räumen zurück (innere Tasche, „nur über den Flächen“), wirken
# dessen Felder.
OHNE_WIRKUNG = {
    "Entlang": (
        "Zwischenlagen",
        "ZwischenlagenVonUnten",
        "NurUeber",
        au.EIGENSCHAFT,
        "EckenradiusDavor",
    ),
}


class Schruppen3D(Operation):
    """Proxy der Operation „3D-Schruppen“."""

    def opFeatures(self, obj):
        return (
            PathOp.FeatureTool
            | PathOp.FeatureDepths
            | PathOp.FeatureHeights
            | PathOp.FeatureCoolant
        )

    def initOperation(self, obj):
        self._eigenschaften(obj)
        obj.Zustellung = ra.ZUSTELLUNG
        obj.Zeilenabstand = 1.5
        obj.Aufmass = AUFMASS
        obj.Zwischenlagen = sr.ZWISCHEN
        obj.Gleichlauf = True
        obj.Sicherheitsabstand = vb.SICHERHEIT
        obj.Eintauchwinkel = vb.EINTAUCHWINKEL
        obj.DurchmesserDavor = 0.0  # 0: das ganze Rohteil; sonst Restschruppen
        obj.EckenradiusDavor = 0.0
        # Neu angelegt: die Zwischenlagen von unten (sr.VON_UNTEN); eine gespeicherte Operation
        # ohne die Eigenschaft bekommt sie beim Laden abgehakt – ihre Bahn bleibt, wie sie war.
        obj.ZwischenlagenVonUnten = sr.VON_UNTEN
        obj.Strategie = STRATEGIEN[0]
        self._editormodi(obj)

    def opOnDocumentRestored(self, obj):
        self._eigenschaften(obj)
        self._editormodi(obj)

    @staticmethod
    def _eigenschaften(obj):
        """Legt die Eigenschaften an, die fehlen; gibt ihre Namen zurück."""
        au.eigenschaft(obj, GRUPPE)
        neu = []
        for typ, name, text in (
            ("App::PropertyStringList", "Flaechen", tr("r3.eigenschaft.flaechen")),
            ("App::PropertyLength", "Zustellung", tr("ra.eigenschaft.zustellung")),
            ("App::PropertyLength", "Zeilenabstand", tr("ra.eigenschaft.zeilenabstand")),
            ("App::PropertyLength", "Aufmass", tr("r3.eigenschaft.aufmass")),
            ("App::PropertyLength", "Zwischenlagen", tr("r3.eigenschaft.zwischenlagen")),
            ("App::PropertyBool", "Gleichlauf", tr("ra.eigenschaft.gleichlauf")),
            ("App::PropertyLength", "Sicherheitsabstand", tr("pf.eigenschaft.sicherheit")),
            ("App::PropertyAngle", "Eintauchwinkel", tr("vo.eigenschaft.eintauchwinkel")),
            ("App::PropertyInteger", "Lagen", tr("r3.eigenschaft.lagen")),
            ("App::PropertyInteger", "Zwischen", tr("r3.eigenschaft.zwischen")),
            ("App::PropertyInteger", "Ringe", tr("ra.eigenschaft.ringe")),
            ("App::PropertyLength", "DurchmesserDavor", tr("r3.eigenschaft.davor")),
            ("App::PropertyLength", "EckenradiusDavor", tr("r3.eigenschaft.eckenradius_davor")),
            ("App::PropertyString", "Materialstand", tr("ms.eigenschaft.materialstand")),
            ("App::PropertyBool", "Rampenanlauf", tr("s5p.eigenschaft.rampen")),
            ("App::PropertyBool", "NurUeber", tr("r3.eigenschaft.nur_ueber")),
            ("App::PropertyBool", "ZwischenlagenVonUnten", tr("r3.eigenschaft.von_unten")),
            ("App::PropertyEnumeration", "Strategie", tr("r3.eigenschaft.strategie")),
        ):
            if name not in obj.PropertiesList:
                obj.addProperty(typ, name, GRUPPE, text)
                if name == "Strategie":
                    obj.Strategie = list(STRATEGIEN)
                    obj.Strategie = STRATEGIEN[0]
                neu.append(name)
        # Eine gespeicherte Operation kennt „Entlang“ noch nicht: die Auswahl ergänzen, die Wahl
        # bleibt.
        if list(obj.getEnumerationsOfProperty("Strategie")) != list(STRATEGIEN):
            gewaehlt = str(obj.Strategie)
            obj.Strategie = list(STRATEGIEN)
            obj.Strategie = gewaehlt if gewaehlt in STRATEGIEN else STRATEGIEN[0]
        return neu

    @staticmethod
    def ohne_wirkung(werte):
        """Die Namen der Eigenschaften, die mit den Werten `werte` ({Name: Wert}, hier nur die
        „Strategie“) nichts an der Bahn ändern (OHNE_WIRKUNG)."""
        return OHNE_WIRKUNG.get(str(werte.get("Strategie", "")), ())

    @staticmethod
    def _editormodi(obj):
        for name in ("Lagen", "Zwischen", "Ringe"):
            obj.setEditorMode(name, 1)  # nur lesen: das Ergebnis
        obj.setEditorMode("Materialstand", 2)  # woraus gerechnet (gui_materialstand)

    @uhren.atmend_rechnen
    def opExecute(self, obj):
        # Der Satz, mit dem das letzte Rechnen abgelehnt hat (None: es gab eine Bahn) – das
        # kompakte Fenster zeigt ihn, statt mit einer leeren Bahn zu schließen
        # (gui_operation_panel.uebernehmen).
        self.abgelehnt = None
        try:
            if not self.horizFeed or self.horizFeed <= 0:
                raise ValueError(tr("vo.fehler.vorschub"))
            ergebnis = rechne(
                obj, self.job, self.model, self.horizFeed * 60.0, vo.eintauchvorschub(self)
            )
        except ValueError as fehler:
            self.abgelehnt = str(fehler)
            obj.Lagen = obj.Zwischen = obj.Ringe = 0
            FreeCAD.Console.PrintError(f"{obj.Label}: {fehler}\n")
            self.commandlist.append(Path.Command(f"({vo._ascii(str(fehler))})"))
            return
        obj.Lagen, obj.Zwischen, obj.Ringe = (
            ergebnis.lagen,
            ergebnis.zwischenlagen,
            ergebnis.ringe,
        )
        satz = satz_zu_dick(ergebnis)
        if satz:  # „Entlang“ auf Wahl, aber zu viel fürs Schlichten: nicht verboten, nicht still
            FreeCAD.Console.PrintWarning(f"{obj.Label}: {satz}\n")
            self.commandlist.append(Path.Command(f"({vo._ascii(satz)})"))
        # Im Freien mit dem Freivorschub, kurz vor dem Material langsam (freiwege, Manuel
        # 2026-10-04: „gib Gas bis kurz davor … bei allen Strategien“).
        if obj.Rampenanlauf:
            punkte = ergebnis.punkte
        else:
            punkte, _schnell = fw.fuer_operation(
                self.job, obj, ergebnis.punkte, self.horizFeed * 60.0
            )
        self.commandlist.extend(
            bn.befehle(punkte, self.horizFeed * 60.0, vo.eintauchvorschub(self))
        )


def rechne(obj, job, modell, vorschub=0.0, eintauchen=0.0):
    """Die Bahn (schruppen3d_bahn.Schruppbahn) für die Operation `obj` im Job. ValueError mit
    einem Satz, wenn es nicht geht."""
    form = vs.form_des_controllers(obj.ToolController)
    if form is None:
        raise ValueError(tr("ra.fehler.form"))
    # Was die Operationen davor schon weggenommen haben (W-012) – und woraus das gerechnet ist:
    # Ändert sich davor etwas, rechnet gui_materialstand das 3D-Schruppen neu.
    stand = mst.fuer(job, vor=obj)
    if "Materialstand" in obj.PropertiesList:
        obj.Materialstand = mst.kennung_vor(job, obj)
    nachbereiten = None
    if getattr(obj, "Rampenanlauf", False):
        from . import schlicht_anlauf

        def nachbereiten(bahn):
            schlicht_anlauf.ergaenzen(bahn, job, obj, form.radius, vorschub, eintauchen)

    bahn = bahn_fuer(
        job,
        modell,
        form,
        float(obj.Zustellung),
        float(obj.Zeilenabstand),
        float(obj.Aufmass),
        vo.flaechen(obj),
        zwischen=float(obj.Zwischenlagen),
        gleichlauf=sp.fuer_m3(obj.Gleichlauf, obj.ToolController),
        schneidenlaenge=ko.schneidenlaenge(obj.ToolController),
        oben=min(float(obj.StartDepth), pf.rohteil_von_oben(job)[4]),
        sicher=float(obj.SafeHeight),
        sicherheit=float(obj.Sicherheitsabstand),
        eintauchwinkel=float(obj.Eintauchwinkel),
        vorschub=vorschub,
        eintauchen=eintauchen,
        davor=form_davor(obj),
        stand=stand,
        nachbereiten=nachbereiten,
        schritt=au.wert(obj, sr.SCHRITT),
        nur_ueber=bool(getattr(obj, "NurUeber", False)),
        von_unten=bool(getattr(obj, "ZwischenlagenVonUnten", False)),
        strategie=str(getattr(obj, "Strategie", STRATEGIEN[0]) or STRATEGIEN[0]),
    )
    return bahn


def satz_zu_dick(bahn):
    """Der Hinweis, wenn die Bahn „Entlang“ ist und zwischen ihren Zeilen mehr stehen lässt als
    schruppen3d_bahn.ENTLANG_REST_HOECHSTENS (die Automatik nähme es dann nicht) – sonst None."""
    from . import einheiten

    dicke = float(getattr(bahn, "stufe_dicke", 0.0) or 0.0)
    if bahn.variante != sr.ENTLANG or dicke <= sr.ENTLANG_REST_HOECHSTENS + 1e-9:
        return None
    return tr(
        "r3.hinweis.entlang_dick",
        dicke=einheiten.text(dicke, einheiten.LAENGE, 1),
        grenze=einheiten.text(sr.ENTLANG_REST_HOECHSTENS, einheiten.LAENGE, 1),
        einheit=einheiten.einheit(einheiten.LAENGE),
    )


def form_davor(obj):
    """Die Form des Fräsers davor (fraeserform.Form) – None, wenn die Operation das ganze
    Rohteil schruppt. Eckenradius 0: Schaftfräser, sonst Torus (bis Ø/2)."""
    durchmesser = float(getattr(obj, "DurchmesserDavor", 0.0) or 0.0)
    if durchmesser <= 0:
        return None
    radius = durchmesser / 2
    return ff.torus(radius, min(float(getattr(obj, "EckenradiusDavor", 0.0) or 0.0), radius))


def bahn_fuer(
    job,
    modell,
    form,
    zustellung,
    zeilenabstand,
    aufmass=AUFMASS,
    flaechen=(),
    zwischen=sr.ZWISCHEN,
    gleichlauf=True,
    schneidenlaenge=0.0,
    oben=None,
    sicher=None,
    sicherheit=vb.SICHERHEIT,
    eintauchwinkel=vb.EINTAUCHWINKEL,
    toleranz=hf.TOLERANZ,
    schritt=sr.SCHRITT,
    vorschub=0.0,
    eintauchen=0.0,
    davor=None,
    stand=None,
    nachbereiten=None,
    nur_ueber=False,
    von_unten=False,
    strategie="Automatisch",
):
    """Die Bahn „3D-Schruppen“ über den Freiformflächen `flaechen` für Modell und Rohteil des
    Jobs – mit `davor` (Form des größeren Fräsers davor) nur der Rest; mit `stand` (der
    Materialstand davor) nur, was die Operationen davor übrig ließen; mit `nur_ueber` nur über den
    Flächen; mit `von_unten` die Zwischenlagen von unten nach oben (schruppen3d_bahn.VON_UNTEN).
    ValueError mit einem Satz, wenn es nicht geht."""
    form_teil = vs._teil(modell)
    x_von, x_bis, y_von, y_bis, z_oben = pf.rohteil_von_oben(job)
    if oben is None:
        oben = z_oben
    if sicher is None:
        sicher = oben + sicherheit + 3.0
    werte = rb.Raeumwerte(
        form=form,
        zustellung=zustellung,
        zeilenabstand=zeilenabstand,
        aufmass=aufmass,
        oben=oben,
        sicher=sicher,
        rohteil=(x_von, x_bis, y_von, y_bis),
        gleichlauf=gleichlauf,
        schneidenlaenge=schneidenlaenge,
        sicherheit=sicherheit,
        eintauchwinkel=eintauchwinkel,
        vorschub=vorschub,
        eintauchen=eintauchen,
        variante=_STRATEGIE_VARIANTE.get(strategie, ""),
    )
    from . import n_eck as ne

    if ne.ist_n_eck(job) and davor is None:
        # Die N-Eck-Stange (W-018): Zeilen von der Stirn zum Schraubstock statt Ringe.
        return _in_der_stange(job, form_teil, werte, toleranz, schritt, stand)
    return sr.planen(
        form_teil,
        list(flaechen),
        werte,
        zwischen,
        toleranz,
        schritt,
        davor,
        stand,
        nachbereiten,
        nur_ueber=nur_ueber,
        von_unten=von_unten,
    )


def _in_der_stange(job, form_teil, werte, toleranz, schritt, stand):
    """3D-Schruppen in der N-Eck-Stange (n_eck_schruppen) – mit denselben Prüfungen der Werte."""
    from . import n_eck as ne
    from . import n_eck_schruppen as ns
    from . import vierachs_flaechen as vf
    from . import vierachs_planbahn as vp

    r = float(werte.form.radius)
    if r <= 0 or vp.ebener_radius(werte.form) <= 0:
        raise ValueError(tr("ra.fehler.form"))
    if werte.zustellung <= 0 or werte.zeilenabstand <= 0:
        raise ValueError(tr("ra.fehler.werte"))
    if werte.zeilenabstand > r + sr.GLEICH:
        raise ValueError(tr("ra.fehler.zeilenabstand"))
    netz = vf.vernetze(form_teil, toleranz).netz
    return ns.planen(netz, werte, stand, ne.fraeser_bis(job, r), schritt)


def vorschau(job, modell, form, zustellung, zeilenabstand, aufmass, flaechen, **weiter):
    """Die Bahn grob – für den Assistenten: gröber vernetzt, gröberes Raster."""
    return bahn_fuer(
        job,
        modell,
        form,
        zustellung,
        zeilenabstand,
        aufmass,
        flaechen,
        toleranz=hf.VORSCHAU_TOLERANZ,
        schritt=sr.VORSCHAU_SCHRITT,
        **weiter,
    )


def lege_an(
    job,
    tc,
    zustellung,
    zeilenabstand,
    aufmass=AUFMASS,
    zwischen=sr.ZWISCHEN,
    gleichlauf=True,
    name=None,
    flaechen=(),
    davor=(0.0, 0.0),
    nur_ueber=False,
    von_unten=sr.VON_UNTEN,
    strategie=None,
    eintauchwinkel=None,
):
    """Legt „3D-Schruppen“ im Job an – mit `davor` (Ø, Eckenradius des Fräsers davor; Ø > 0)
    als „Restschruppen“, mit `nur_ueber` nur über den Flächen, mit `von_unten` die Zwischenlagen
    von unten nach oben, mit `strategie` (STRATEGIEN) statt „Automatisch“ – ohne eigene
    Transaktion, die hält der Aufrufer. Die Endtiefe ist der tiefste Punkt der Flächen plus
    Aufmaß. Gibt die Operation zurück."""
    dokument = job.Document
    obj = dokument.addObject("Path::FeaturePython", "Schruppen3D")
    obj.addProperty("App::PropertyBool", "DoNotSetDefaultValues", "Path")
    obj.DoNotSetDefaultValues = True
    proxy = Schruppen3D(obj, "Schruppen3D", job)
    obj.removeProperty("DoNotSetDefaultValues")
    obj.Proxy = proxy
    job.Proxy.addOperation(obj)
    obj.Active = True
    obj.ToolController = tc
    obj.OpToolDiameter = tc.Tool.Diameter
    obj.CoolantMode = job.SetupSheet.CoolantMode
    pf._hoehen(obj, proxy, job)
    _werte(obj, zustellung, zeilenabstand, aufmass, zwischen, gleichlauf)
    obj.DurchmesserDavor, obj.EckenradiusDavor = (float(davor[0]), float(davor[1]))
    if eintauchwinkel:  # der Winkel am Fräser, wie in der Vorschau des Assistenten
        obj.Eintauchwinkel = float(eintauchwinkel)
    obj.Flaechen = list(flaechen)
    obj.NurUeber = bool(nur_ueber)
    obj.ZwischenlagenVonUnten = bool(von_unten)
    if strategie in STRATEGIEN:
        obj.Strategie = strategie
    _endtiefe(obj, job)
    obj.Label = namen.eindeutig(obj.Document, name or _name(tc, float(davor[0])), obj)
    if FreeCAD.GuiUp:
        from . import gui_vierachs_operation

        gui_vierachs_operation.Ansicht(obj.ViewObject)
    return obj


def _werte(obj, zustellung, zeilenabstand, aufmass, zwischen, gleichlauf):
    obj.Zustellung = zustellung
    obj.Zeilenabstand = zeilenabstand
    obj.Aufmass = aufmass
    obj.Zwischenlagen = max(float(zwischen), 0.0)
    obj.Gleichlauf = bool(gleichlauf)


def _endtiefe(obj, job):
    """Die Endtiefe: der tiefste Punkt der gewählten Freiformflächen plus Aufmaß – zum Lesen;
    die Bahn rechnet aus den Flächen."""
    try:
        _flaechen, z_unten = sr.bereich(vs._teil(job.Model.Group), list(obj.Flaechen))
    except ValueError:
        return
    obj.setExpression("FinalDepth", None)
    obj.FinalDepth = z_unten + float(obj.Aufmass)


def aendere(
    obj,
    tc,
    zustellung,
    zeilenabstand,
    aufmass,
    zwischen=sr.ZWISCHEN,
    gleichlauf=True,
    flaechen=None,
    davor=None,
    nur_ueber=None,
    von_unten=None,
    strategie=None,
    eintauchwinkel=None,
):
    """Gibt der Operation einen (anderen) Werkzeug-Controller und neue Werte – ohne eigene
    Transaktion; `flaechen`, `davor`, `nur_ueber`, `von_unten` und `strategie` ohne bleiben. Der
    Name folgt dem Werkzeug, solange es der vorgeschlagene ist."""
    if davor is not None:
        obj.DurchmesserDavor, obj.EckenradiusDavor = (float(davor[0]), float(davor[1]))
    if _vorgeschlagener_name(obj.Label):
        obj.Label = namen.eindeutig(obj.Document, _name(tc, float(obj.DurchmesserDavor)), obj)
    obj.ToolController = tc
    obj.OpToolDiameter = tc.Tool.Diameter
    _werte(obj, zustellung, zeilenabstand, aufmass, zwischen, gleichlauf)
    if eintauchwinkel:
        obj.Eintauchwinkel = float(eintauchwinkel)
    choose_faces(obj, flaechen)
    if nur_ueber is not None and "NurUeber" in obj.PropertiesList:
        obj.NurUeber = bool(nur_ueber)
    if von_unten is not None and "ZwischenlagenVonUnten" in obj.PropertiesList:
        obj.ZwischenlagenVonUnten = bool(von_unten)
    if (
        strategie in STRATEGIEN
        and "Strategie" in obj.PropertiesList
        and str(obj.Strategie) != strategie
    ):
        obj.Strategie = strategie
    job = getattr(obj.Proxy, "job", None)
    if job is not None:
        _endtiefe(obj, job)


def _name(tc, durchmesser_davor=0.0):
    """„3D-Schruppen T1“ – oder „Restschruppen T5“."""
    if durchmesser_davor > 0:
        return tr("rr.name", werkzeug=f"T{tc.ToolNumber}")
    return tr("r3.name", werkzeug=f"T{tc.ToolNumber}")


def _vorgeschlagener_name(name):
    """Ist `name` einer, wie lege_an ihn vergibt („3D-Schruppen T1“, „Restschruppen T5“) – auch
    mit „ (2)“?"""
    return namen.nach_vorlage(name, tr("r3.name", werkzeug="\0")) or namen.nach_vorlage(
        name, tr("rr.name", werkzeug="\0")
    )


def ist_schruppen3d(op):
    """Ist `op` eine Operation dieses Moduls – „3D-Schruppen“ oder „Restschruppen“?"""
    return isinstance(getattr(op, "Proxy", None), Schruppen3D)


def ist_restschruppen(op):
    """Ist `op` „3D-Schruppen“ als „Restschruppen“ – mit dem Fräser davor?"""
    return ist_schruppen3d(op) and float(getattr(op, "DurchmesserDavor", 0.0) or 0.0) > 0
