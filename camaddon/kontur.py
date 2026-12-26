# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die CAM-Operation „Kontur“ (W-006 S3, 4.1 Punkt 4) – Schruppen und Schlichten an Wänden
in einem Schritt.

Wie „Planfräsen“ (planfraesen) eine eigene Operation (erbt FreeCADs ObjectOp) mit
Werkzeug-Controller, Kühlmittel und FreeCADs Tiefen und Höhen. Beim Neuberechnen rechnet sie
ihre Bahn aus Modell und Rohteil des Jobs (kontur_bahn.planen): an den gewählten Wänden
entlang – ihre Unterkanten zu Konturen verbunden, versetzt um Radius + Aufmaß in Lagen, dann
bei Radius in einem Zug –, mit tangentialem Ein- und Ausfahren, mit dem Fräser aus dem ToolBit
des Controllers.

Modul- und Klassenname stehen in jeder gespeicherten Datei – sie bleiben. Der Modulname ist
zugleich ihre Art für „Schnittwerte in den Job“ (job_schnittwerte.operationsart): Einsatz
„Schruppen“, sonst „Schlichten“. Kein Qt hier.

Läuft ohne Oberfläche.
"""

import FreeCAD
import Path
import Path.Op.Base as PathOp

from . import aufloesung as au
from . import bahn as bn
from . import einheiten, namen, uhren
from . import freiwege as fw
from . import hoehenfeld as hf
from . import kontur_bahn as kb
from . import materialstand as mst
from . import nut_bahn as nb
from . import planfraesen as pf
from . import spindel as sp
from . import vierachs_bahn as vb
from . import vierachs_operation as vo
from . import vierachs_schlichten as vs
from .operation import Operation, choose_faces
from .sprache import tr

GRUPPE = "Fräsen"  # die Gruppe der Eigenschaften
ZUSTELLUNG = 2.0  # mm – Vorschlag, solange nichts anderes gesagt ist
AUFMASS = 0.3  # mm – bleibt beim Schruppen fürs Schlichten stehen
AUSTRITT = 50  # % des Vorschubs beim Austritt aus dem Rohteil


class Kontur(Operation):
    """Proxy der Operation „Kontur“."""

    def opFeatures(self, obj):
        return (
            PathOp.FeatureTool
            | PathOp.FeatureDepths
            | PathOp.FeatureHeights
            | PathOp.FeatureCoolant
        )

    def initOperation(self, obj):
        self._eigenschaften(obj)
        obj.Zustellung = ZUSTELLUNG
        obj.Zeilenabstand = 4.0
        obj.Aufmass = AUFMASS
        obj.Schlichten = True
        obj.Breite = 0.0  # 0: so viel, wie das Rohteil sagt
        obj.Tiefer = 0.0
        obj.Einfahrradius = 0.0  # 0: der Vorschlag (der Fräserradius)
        obj.Sicherheitsabstand = vb.SICHERHEIT
        obj.Eintauchwinkel = vb.EINTAUCHWINKEL
        obj.VorschubAustritt = AUSTRITT
        obj.RadiusDavor = 0.0  # 0: eine Kontur; sonst Restmaterial nach dem größeren Fräser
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
            ("App::PropertyStringList", "Flaechen", tr("ko.eigenschaft.flaechen")),
            ("App::PropertyLength", "Zustellung", tr("ko.eigenschaft.zustellung")),
            ("App::PropertyLength", "Zeilenabstand", tr("ko.eigenschaft.zeilenabstand")),
            ("App::PropertyLength", "Aufmass", tr("ko.eigenschaft.aufmass")),
            ("App::PropertyBool", "Schlichten", tr("ko.eigenschaft.schlichten")),
            ("App::PropertyBool", "Radiuskorrektur", tr("ko.eigenschaft.radiuskorrektur")),
            ("App::PropertyLength", "Schlichtrest", tr("ko.eigenschaft.schlichtrest")),
            ("App::PropertyLength", "Breite", tr("ko.eigenschaft.breite")),
            ("App::PropertyLength", "Tiefer", tr("ko.eigenschaft.tiefer")),
            ("App::PropertyStringList", "RestWaende", tr("ko.eigenschaft.rest_waende")),
            ("App::PropertyLength", "RestUnten", tr("ko.eigenschaft.rest_unten")),
            ("App::PropertyLength", "Einfahrradius", tr("ko.eigenschaft.einfahrradius")),
            ("App::PropertyLength", "Sicherheitsabstand", tr("pf.eigenschaft.sicherheit")),
            ("App::PropertyAngle", "Eintauchwinkel", tr("vo.eigenschaft.eintauchwinkel")),
            ("App::PropertyPercent", "VorschubAustritt", tr("ko.eigenschaft.austritt")),
            ("App::PropertyLength", "RadiusDavor", tr("ko.eigenschaft.radius_davor")),
            ("App::PropertyLength", "VollnutAp", tr("ko.eigenschaft.vollnut_ap")),
            ("App::PropertyInteger", "Konturen", tr("ko.eigenschaft.konturen")),
            ("App::PropertyInteger", "Lagen", tr("ko.eigenschaft.lagen")),
            ("App::PropertyInteger", "Bahnen", tr("ko.eigenschaft.bahnen")),
            ("App::PropertyString", "Materialstand", tr("ms.eigenschaft.materialstand")),
        ):
            if name not in obj.PropertiesList:
                obj.addProperty(typ, name, GRUPPE, text)
                neu.append(name)
        return neu

    @staticmethod
    def _editormodi(obj):
        for name in ("Konturen", "Lagen", "Bahnen"):
            obj.setEditorMode(name, 1)  # nur lesen: das Ergebnis
        obj.setEditorMode("Materialstand", 2)  # woraus gerechnet (gui_materialstand)

    @uhren.atmend_rechnen
    def opExecute(self, obj):
        try:
            if not self.horizFeed or self.horizFeed <= 0:
                raise ValueError(tr("vo.fehler.vorschub"))
            ergebnis = rechne(obj, self.job, self.model)
        except ValueError as fehler:
            obj.Konturen = obj.Lagen = obj.Bahnen = 0
            FreeCAD.Console.PrintError(f"{obj.Label}: {fehler}\n")
            self.commandlist.append(Path.Command(f"({vo._ascii(str(fehler))})"))
            return
        obj.Konturen, obj.Lagen, obj.Bahnen = ergebnis.konturen, ergebnis.lagen, ergebnis.bahnen
        satz = nicht_ueberall(ergebnis)
        if satz:
            FreeCAD.Console.PrintWarning(f"{obj.Label}: {satz}\n")
        # Im Freien mit dem Freivorschub, kurz vor dem Material langsam (freiwege, Manuel
        # 2026-10-04: „gib Gas bis kurz davor … bei allen Strategien“).
        punkte, _schnell = fw.fuer_operation(self.job, obj, ergebnis.punkte, self.horizFeed * 60.0)
        self.commandlist.extend(
            bn.befehle(
                punkte,
                self.horizFeed * 60.0,  # CAM führt mm/s
                vo.eintauchvorschub(self),
            )
        )


def schneidenlaenge(tc):
    """Die Schneidenlänge des Werkzeugs im Controller (mm) – 0, wenn das ToolBit keine hat."""
    werkzeug = getattr(tc, "Tool", None)
    wert = getattr(werkzeug, "CuttingEdgeHeight", None)
    try:
        return max(0.0, float(getattr(wert, "Value", wert) or 0.0))
    except (TypeError, ValueError):
        return 0.0


def rechne(obj, job, modell):
    """Die Bahn (kontur_bahn.Konturbahn) für die Operation `obj` im Job. ValueError mit einem
    Satz, wenn es nicht geht."""
    form = vs.form_des_controllers(obj.ToolController)
    if form is None:
        raise ValueError(tr("ko.fehler.form"))
    # Was die Operationen davor schon weggenommen haben (W-012) – und woraus das gerechnet ist:
    # Ändert sich davor etwas, rechnet gui_materialstand die Kontur neu. Das Restmaterial fragt ihn
    # nur, wo der große Fräser nicht hineinkam: Seine Ecken sind oft kleiner als das Raster.
    radius_davor = float(getattr(obj, "RadiusDavor", 0.0) or 0.0)
    stand = mst.fuer(job, vor=obj)
    if "Materialstand" in obj.PropertiesList:
        obj.Materialstand = mst.kennung_vor(job, obj)
    einfahrradius = float(obj.Einfahrradius)
    return bahn_fuer(
        job,
        modell,
        form,
        float(obj.Zustellung),
        float(obj.Zeilenabstand),
        float(obj.Aufmass),
        bool(obj.Schlichten),
        vo.flaechen(obj),
        breite=float(obj.Breite),
        tiefer=float(obj.Tiefer),
        einfahrradius=einfahrradius if einfahrradius > 0 else None,
        schneidenlaenge=schneidenlaenge(obj.ToolController),
        oben=min(float(obj.StartDepth), pf.rohteil_von_oben(job)[4]),  # nie über dem Rohteil
        sicher=float(obj.SafeHeight),
        sicherheit=float(obj.Sicherheitsabstand),
        eintauchwinkel=float(obj.Eintauchwinkel),
        austritt=float(obj.VorschubAustritt) / 100.0,
        radius_davor=radius_davor,
        gleichlauf=sp.fuer_m3(True, obj.ToolController),
        stand=stand if radius_davor <= 0 else None,
        stand_davor=stand if radius_davor > 0 else None,
        schritt=au.wert(obj, kb.SCHRITT),
        korrektur=bool(getattr(obj, "Radiuskorrektur", False)),
        rest=float(getattr(obj, "Schlichtrest", 0.0) or 0.0),
        waende_rest=waende_rest_von(obj),
        voll_ap=float(getattr(obj, "VollnutAp", 0.0) or 0.0),
    )


def waende_rest_von(obj):
    """((Wand, mm) …) – die Wände, an denen die Kontur „RestUnten“ über der Unterkante endet
    (kontur_bahn.Konturwerte.waende_rest); leer in alten Dateien und ohne Hobeln."""
    waende = list(getattr(obj, "RestWaende", []) or [])
    rest = float(getattr(obj, "RestUnten", 0.0) or 0.0)
    return tuple((w, rest) for w in waende) if rest > 0 else ()


def _rest_setzen(obj, waende_rest):
    """„RestWaende“ und „RestUnten“ aus ((Wand, mm) …) – ein Rest für alle (hobeln.REST)."""
    if "RestWaende" not in obj.PropertiesList:
        Kontur._eigenschaften(obj)
    paare = [(str(w), float(r)) for w, r in waende_rest or () if float(r) > 0]
    obj.RestWaende = [w for w, _r in paare]
    obj.RestUnten = max((r for _w, r in paare), default=0.0)


def bahn_fuer(
    job,
    modell,
    form,
    zustellung,
    zeilenabstand,
    aufmass=AUFMASS,
    schlichten=True,
    flaechen=(),
    breite=0.0,
    tiefer=0.0,
    einfahrradius=None,
    schneidenlaenge=0.0,
    oben=None,
    sicher=None,
    sicherheit=vb.SICHERHEIT,
    eintauchwinkel=vb.EINTAUCHWINKEL,
    austritt=kb.AUSTRITT_ANTEIL,
    toleranz=hf.TOLERANZ,
    schritt=kb.SCHRITT,
    radius_davor=0.0,
    gleichlauf=True,
    stand=None,
    korrektur=False,
    rest=0.0,
    waende_rest=(),
    voll_ap=0.0,
    stand_davor=None,
):
    """Die Bahn „Kontur“ für Modell und Rohteil des Jobs an den Wänden `flaechen` („Face6“ …).
    `oben`: z, wo die Lagen beginnen (None: die Oberkante des Rohteils); `sicher`: z für den
    Eilgang (None: Oberkante + Sicherheitsabstand + 3 mm). `radius_davor` > 0: Restmaterial –
    nur, wo ein Fräser mit diesem Radius davor nicht hinkam (W-006 4.1 Punkt 5). `stand`: der
    Materialstand davor (materialstand, W-012) – nur, was die Operationen davor übrig ließen.
    `korrektur`: der Schlichtkreis trägt die Kontur für G41/G42 (Konturwerte.korrektur). `rest`:
    so viel bleibt nach dem Schlichtzug stehen (Konturwerte.rest). `waende_rest`: ((Wand, mm) …)
    – dort endet die Kontur so viel über der Unterkante (Konturwerte.waende_rest). `voll_ap`: so
    tief darf der Fräser in voller Breite schneiden (nut_bahn.voll_ap; 0: VOLLNUT_AP · D).
    `stand_davor`: der Materialstand fürs Restmaterial (kontur_bahn._Grosser). ValueError mit
    einem Satz, wenn es nicht geht."""
    form_teil = vs._teil(modell)
    x_von, x_bis, y_von, y_bis, z_oben = pf.rohteil_von_oben(job)
    if oben is None:
        oben = z_oben
    if sicher is None:
        sicher = oben + sicherheit + 3.0
    alle = kb.konturen(form_teil, list(flaechen))
    # Nur die Konturen, an die der Fräser irgendwo herankommt (kb.zugaenglich) – sonst fräste er
    # neben einer Gravur ins Fertigteil.
    konturen = [k for k in alle if kb.zugaenglich(form_teil, k, float(form.radius), toleranz)]
    if not konturen:
        raise ValueError(tr("ko.fehler.nichts"))
    nur_wo = None
    if radius_davor > 0:
        if radius_davor <= float(form.radius) + kb.REST_SPIEL:
            raise ValueError(tr("rm.fehler.nicht_groesser"))
        nur_wo = kb.nur_wo_der_grosse_nicht_hinkam(
            radius_davor, float(form.radius), toleranz, schritt
        )
    wendel_ap = 0.0
    if radius_davor <= 0 and (breite <= 0 or breite > aufmass + kb.GLEICH):
        # In einer Nut, schmaler als zwei Fräserbreiten, schneidet der erste Zug in voller Breite
        # (der Hals der T-Nut 12 × 14 mit Ø 12: eine Rampe 14 mm hinab, 449 mm voll, Bahn-
        # Durchsicht 2026-11-28) – je Lage nie tiefer, als der Fräser als Vollnut darf.
        d = 2.0 * float(form.radius)
        voll_ap = nb.voll_ap(d, voll_ap, schneidenlaenge)
        if nb.schmal(form_teil, list(flaechen), d):
            zustellung = min(float(zustellung), voll_ap)
        else:
            # Eine Tasche mit eckigen oder kleinen Eckradien ist keine Nut: Die Kontur allein
            # taucht dort als Wendel ein – je Umlauf höchstens so tief. Steht daneben laut
            # „Breite“ nicht mehr als ae, schneidet sie nie in voller Breite.
            if breite <= 0 or breite > zeilenabstand + kb.GLEICH:
                wendel_ap = voll_ap
            voll_ap = 0.0
    else:
        voll_ap = 0.0
    werte = kb.Konturwerte(
        form=form,
        zustellung=zustellung,
        zeilenabstand=zeilenabstand,
        aufmass=aufmass,
        schlichten=schlichten,
        oben=oben,
        sicher=sicher,
        rohteil=(x_von, x_bis, y_von, y_bis),
        breite=breite,
        tiefer=tiefer,
        einfahrradius=einfahrradius,
        schneidenlaenge=schneidenlaenge,
        sicherheit=sicherheit,
        eintauchwinkel=eintauchwinkel,
        austritt=austritt,
        nur_wo=nur_wo,
        gleichlauf=gleichlauf,
        korrektur=korrektur,
        rest=rest,
        waende_rest=tuple((str(n), float(r)) for n, r in waende_rest or ()),
        voll_ap=voll_ap,
        wendel_ap=wendel_ap,
        radius_davor=radius_davor,
    )
    waende = kb.waende(form_teil, list(flaechen))
    netz_nah, netz_fern = hf.netze_ohne(
        form_teil, [kb.ohne_flaechen(form_teil, waende), [w.name for w in waende]], toleranz
    )
    unerreicht = [k for k in alle if not any(k is da for da in konturen)]
    bahn = kb.planen(
        netz_nah,
        werte,
        konturen,
        schritt,
        netz_fern,
        stand,
        stand_davor,
        unerreicht,
        kb.schutz(form_teil, waende, unerreicht),
    )
    if nur_wo is not None and bahn.bahnen == 0:
        raise _ohne_lauf(bahn, radius_davor)
    return bahn


def nicht_ueberall(bahn):
    """Fährt die Kontur oder das Restmaterial, lässt aber Stellen stehen: der Satz dazu – sonst ""."""
    if bahn.nicht_da:
        return tr("rm.nicht_da")
    if bahn.ausgelassen:
        return tr("rm.zu_eng")
    return tr("ko.kommt_nicht_hin") if bahn.kommt_nicht_hin else ""


def _ohne_lauf(bahn, radius_davor):
    """Warum das Restmaterial nirgends fährt, als ValueError – „kein Rest“ nur, wenn keiner steht.
    Muss davor geräumt werden, sagt es `daten` ({"raeumen": True}) dem Assistenten für den Knopf."""
    d = einheiten.text(2.0 * radius_davor, einheiten.LAENGE)
    if bahn.nicht_da:
        fehler = ValueError(tr("rm.fehler.nicht_da", d=d))
    elif bahn.ausgelassen:
        return ValueError(tr("rm.fehler.zu_eng"))
    elif bahn.daneben:
        fehler = ValueError(tr("rm.fehler.daneben", d=d))
    else:
        return ValueError(tr("rm.fehler.nichts"))
    fehler.daten = {"raeumen": True}
    return fehler


def vorschau(
    job,
    modell,
    form,
    zustellung,
    zeilenabstand,
    aufmass,
    schlichten,
    flaechen,
    breite=0.0,
    schneidenlaenge=0.0,
    radius_davor=0.0,
    stand=None,
    rest=0.0,
    waende_rest=(),
    voll_ap=0.0,
    eintauchwinkel=vb.EINTAUCHWINKEL,
    stand_davor=None,
):
    """Die Bahn grob – für Lagen, Bahnen, Zeit und ob es geht, im Assistenten: gröber vernetzt,
    weiter abgetastet. ValueError wie bahn_fuer()."""
    return bahn_fuer(
        job,
        modell,
        form,
        zustellung,
        zeilenabstand,
        aufmass,
        schlichten,
        flaechen,
        breite=breite,
        schneidenlaenge=schneidenlaenge,
        toleranz=hf.VORSCHAU_TOLERANZ,
        schritt=kb.VORSCHAU_SCHRITT,
        radius_davor=radius_davor,
        stand=stand,
        rest=rest,
        waende_rest=waende_rest,
        voll_ap=voll_ap,
        eintauchwinkel=eintauchwinkel,
        stand_davor=stand_davor,
    )


def lege_an(
    job,
    tc,
    zustellung,
    zeilenabstand,
    aufmass=AUFMASS,
    schlichten=True,
    breite=0.0,
    name=None,
    flaechen=(),
    radius_davor=0.0,
    korrektur=False,
    rest=0.0,
    waende_rest=(),
    voll_ap=0.0,
    eintauchwinkel=None,
):
    """Legt „Kontur“ im Job an – mit `radius_davor` > 0 als „Restmaterial“ – ohne eigene
    Transaktion, die hält der Aufrufer. Tiefen und Höhen wie FreeCADs Operationen
    (planfraesen._hoehen); die Endtiefe ist die tiefste Unterkante. Gibt die Operation
    zurück."""
    dokument = job.Document
    obj = dokument.addObject("Path::FeaturePython", "Kontur")
    obj.addProperty("App::PropertyBool", "DoNotSetDefaultValues", "Path")
    obj.DoNotSetDefaultValues = True
    proxy = Kontur(obj, "Kontur", job)
    obj.removeProperty("DoNotSetDefaultValues")
    obj.Proxy = proxy
    job.Proxy.addOperation(obj)
    obj.Active = True
    obj.ToolController = tc
    obj.OpToolDiameter = tc.Tool.Diameter
    obj.CoolantMode = job.SetupSheet.CoolantMode
    pf._hoehen(obj, proxy, job)
    obj.Zustellung = zustellung
    obj.Zeilenabstand = zeilenabstand
    obj.Aufmass = aufmass
    obj.Schlichten = bool(schlichten)
    obj.Breite = breite
    obj.RadiusDavor = radius_davor
    obj.Radiuskorrektur = bool(korrektur)
    obj.Schlichtrest = float(rest)
    obj.VollnutAp = float(voll_ap or 0.0)
    if eintauchwinkel:  # der Winkel am Fräser, wie in der Vorschau des Assistenten
        obj.Eintauchwinkel = float(eintauchwinkel)
    _rest_setzen(obj, waende_rest)
    obj.Flaechen = list(flaechen)
    _endtiefe(obj, job)
    obj.Label = namen.eindeutig(obj.Document, name or _name(tc, radius_davor), obj)
    if FreeCAD.GuiUp:
        from . import gui_vierachs_operation

        gui_vierachs_operation.Ansicht(obj.ViewObject)
    return obj


def _endtiefe(obj, job):
    """Die Endtiefe: die tiefste Unterkante der Wände minus „tiefer“ – zum Lesen; die Bahn
    rechnet aus den Wänden."""
    try:
        form_teil = vs._teil(job.Model.Group)
        waende = kb.waende(form_teil, list(obj.Flaechen))
    except ValueError:
        waende = []
    if waende:
        obj.setExpression("FinalDepth", None)
        obj.FinalDepth = min(w.z_unten for w in waende) - float(obj.Tiefer)


def _name(tc, radius_davor=0.0):
    """„Kontur T1“ – oder „Restmaterial T3“."""
    if radius_davor > 0:
        return tr("rm.name", werkzeug=f"T{tc.ToolNumber}")
    return tr("ko.name", werkzeug=f"T{tc.ToolNumber}")


def aendere(
    obj,
    tc,
    zustellung,
    zeilenabstand,
    aufmass,
    schlichten,
    breite=0.0,
    flaechen=None,
    radius_davor=None,
    korrektur=None,
    voll_ap=None,
    eintauchwinkel=None,
):
    """Gibt der Operation einen (anderen) Werkzeug-Controller und neue Werte – ohne eigene
    Transaktion; `flaechen`, `radius_davor`, `korrektur` und `eintauchwinkel` ohne bleiben. Der
    Name folgt dem Werkzeug, solange es der vorgeschlagene ist."""
    if radius_davor is not None:
        obj.RadiusDavor = radius_davor
    if _vorgeschlagener_name(obj.Label):
        obj.Label = namen.eindeutig(obj.Document, _name(tc, float(obj.RadiusDavor)), obj)
    obj.ToolController = tc
    obj.OpToolDiameter = tc.Tool.Diameter
    obj.Zustellung = zustellung
    obj.Zeilenabstand = zeilenabstand
    obj.Aufmass = aufmass
    obj.Schlichten = bool(schlichten)
    obj.Breite = breite
    if korrektur is not None:
        obj.Radiuskorrektur = bool(korrektur)
    if voll_ap is not None:
        if "VollnutAp" not in obj.PropertiesList:
            Kontur._eigenschaften(obj)
        obj.VollnutAp = float(voll_ap)
    if eintauchwinkel:
        obj.Eintauchwinkel = float(eintauchwinkel)
    choose_faces(obj, flaechen)
    job = getattr(obj.Proxy, "job", None)
    if job is not None:
        _endtiefe(obj, job)


def _vorgeschlagener_name(name):
    """Ist `name` einer, wie lege_an ihn vergibt („Kontur T1“, „Restmaterial T3“) – auch mit
    „ (2)“ dahinter?"""
    return namen.nach_vorlage(name, tr("ko.name", werkzeug="\0")) or namen.nach_vorlage(
        name, tr("rm.name", werkzeug="\0")
    )


def ist_kontur(op):
    """Ist `op` eine Operation dieses Moduls – „Kontur“ oder „Restmaterial“?"""
    return isinstance(getattr(op, "Proxy", None), Kontur)


def ist_rest(op):
    """Ist `op` eine Kontur als „Restmaterial“ – mit dem Radius des Fräsers davor?"""
    return ist_kontur(op) and float(getattr(op, "RadiusDavor", 0.0) or 0.0) > 0
