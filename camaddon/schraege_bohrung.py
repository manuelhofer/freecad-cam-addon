# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die CAM-Operation „Schräge Bohrung“ an der 3-Achs-Fräse (schraege_bohrung_bahn) – zwei ihrer
drei Schritte; das Vorbohren ist FreeCADs Bohren an der Stelle (bohren.an_stellen_anlegen):

- SCHRITT_VORARBEITEN: der senkrechte Zylinder, der in die schräge Bohrung passt, mit dem
  Schaftfräser ausgeräumt wie „Bohrung fräsen“ (bohrung_bahn), das Aufmaß bleibt an der Wand.
- SCHRITT_FERTIG: die ganze Wand in Höhenlinien mit dem Werkzeug, dessen Schneide unter den Rand
  reicht (Vollradius-, Scheiben-, Lollipopfräser …).

Wie „Ringnut fräsen“ (ringnut) eine eigene Operation (FreeCADs ObjectOp) mit Werkzeug-Controller,
Kühlmittel, Tiefen und Höhen; beim Neuberechnen rechnet sie ihre Bahn aus dem Modell des Jobs,
mit dem Werkzeug aus der Werkzeugverwaltung (Hals, Schaft und Halter – ringnut.
werkzeug_des_controllers). Das Fertigfräsen liegt unter dem Rand: Von oben, wie Materialstand und
die Höhenfeld-Prüfer das Teil sehen, nimmt es nichts weg (ist_unter_dem_rand) – die eigene Prüfung
(schraege_bohrung_bahn.pruefen) und die Kollision rechnen es räumlich.

Modul- und Klassenname stehen in jeder gespeicherten Datei – sie bleiben. Der Modulname ist
zugleich ihre Art für „Schnittwerte in den Job“ (job_schnittwerte). Kein Qt hier.
"""

import FreeCAD
import Path
import Path.Op.Base as PathOp

from . import bahn as bn
from . import bohrung as boop
from . import bohrung_bahn as bb
from . import materialstand as mst
from . import namen, uhren
from . import planfraesen as pf
from . import ringnut as rnop
from . import schraege_bohrung_bahn as sb
from . import spindel as sp
from . import vierachs_bahn as vb
from . import vierachs_operation as vo
from . import vierachs_schlichten as vs
from .operation import Operation
from .sprache import tr

GRUPPE = "Fräsen"
SCHRITT_VORARBEITEN = "vorarbeiten"
SCHRITT_FERTIG = "fertig"


class SchraegeBohrungOp(Operation):
    """Proxy der Operation „Schräge Bohrung vorarbeiten“ / „… fertig“."""

    def opFeatures(self, obj):
        return (
            PathOp.FeatureTool
            | PathOp.FeatureDepths
            | PathOp.FeatureHeights
            | PathOp.FeatureCoolant
        )

    def initOperation(self, obj):
        self._eigenschaften(obj)
        obj.Schritt = SCHRITT_FERTIG
        obj.Aufmass = sb.AUFMASS_VOR
        obj.Kammhoehe = sb.KAMMHOEHE
        obj.Gleichlauf = True
        obj.Sicherheitsabstand = vb.SICHERHEIT
        # Wie „Bohrung fräsen“ (bohrung.initOperation): neu angelegt mit HELIX_MIN, aus älteren
        # Dateien beim Laden 0 – das Vorarbeiten rechnet dann wie vorher, ohne still eine Bohrung
        # zu verlieren.
        obj.HelixMin = bb.HELIX_MIN
        self._editormodi(obj)

    def opOnDocumentRestored(self, obj):
        self._eigenschaften(obj)
        self._editormodi(obj)

    @staticmethod
    def _eigenschaften(obj):
        for typ, name, text in (
            ("App::PropertyStringList", "Flaechen", tr("sb.eigenschaft.flaechen")),
            ("App::PropertyString", "Schritt", tr("sb.eigenschaft.schritt")),
            ("App::PropertyLength", "Aufmass", tr("sb.eigenschaft.aufmass")),
            ("App::PropertyLength", "Kammhoehe", tr("sb.eigenschaft.kammhoehe")),
            ("App::PropertyLength", "Zustellung", tr("sb.eigenschaft.zustellung")),
            ("App::PropertyLength", "Zeilenabstand", tr("sb.eigenschaft.zeilenabstand")),
            ("App::PropertyBool", "Gleichlauf", tr("ra.eigenschaft.gleichlauf")),
            ("App::PropertyLength", "Sicherheitsabstand", tr("pf.eigenschaft.sicherheit")),
            ("App::PropertyFloat", "HelixMin", tr("bo.eigenschaft.helix_min")),
            ("App::PropertyInteger", "Hoehen", tr("sb.eigenschaft.hoehen")),
            ("App::PropertyLength", "Rest", tr("sb.eigenschaft.rest")),
            ("App::PropertyString", "Materialstand", tr("ms.eigenschaft.materialstand")),
        ):
            if name not in obj.PropertiesList:
                obj.addProperty(typ, name, GRUPPE, text)

    @staticmethod
    def _editormodi(obj):
        for name in ("Schritt", "Hoehen", "Rest"):
            obj.setEditorMode(name, 1)  # nur lesen
        obj.setEditorMode("Materialstand", 2)

    @uhren.atmend_rechnen
    def opExecute(self, obj):
        try:
            if not self.horizFeed or self.horizFeed <= 0:
                raise ValueError(tr("vo.fehler.vorschub"))
            ergebnis = rechne(
                obj, self.job, self.model, self.horizFeed * 60.0, vo.eintauchvorschub(self)
            )
        except ValueError as fehler:
            obj.Hoehen = 0
            FreeCAD.Console.PrintError(f"{obj.Label}: {fehler}\n")
            self.commandlist.append(Path.Command(f"({vo._ascii(str(fehler))})"))
            return
        if obj.Schritt == SCHRITT_FERTIG:
            obj.Hoehen, obj.Rest = ergebnis.hoehen, max(float(ergebnis.rest), 0.0)
            if not ergebnis.reicht:
                FreeCAD.Console.PrintWarning(
                    f"{obj.Label}: {tr('sb.warnung.rest', rest=f'{ergebnis.rest:.2f}')}\n"
                )
            if ergebnis.hals_geschaetzt:
                lang = f"{ergebnis.hals_geschaetzt:g}"
                FreeCAD.Console.PrintWarning(f"{obj.Label}: {tr('sb.warnung.hals', lang=lang)}\n")
        else:
            obj.Hoehen = ergebnis.lagen
            satz = boop.satz_zu_klein(ergebnis, obj.ToolController)
            if satz:  # nicht still (wie bohrung.opExecute)
                FreeCAD.Console.PrintWarning(f"{obj.Label}: {satz}\n")
                self.commandlist.append(Path.Command(f"({vo._ascii(satz)})"))
        self.commandlist.extend(
            bn.befehle(ergebnis.punkte, self.horizFeed * 60.0, vo.eintauchvorschub(self))
        )


def bohrungen_der(obj, modell):
    """[SchraegeBohrung] der Operation – alle ihre Flächen (vorher nur die erste, die anderen
    blieben stehen: Zweifler 2026-11-27); ValueError ohne."""
    form_teil = vs._teil(modell)
    liste = sb.schraege_bohrungen(form_teil, list(vo.flaechen(obj)) or None)
    if not liste:
        raise ValueError(tr("sb.fehler.keine"))
    return liste


def rechne(obj, job, modell, vorschub=0.0, eintauchen=0.0):
    """Die Bahn für die Operation `obj` im Job. ValueError mit einem Satz, wenn es nicht geht."""
    werkzeug, halter, laenge = rnop.werkzeug_des_controllers(obj.ToolController)
    b = bohrungen_der(obj, modell)
    *_rohteil, oben = pf.rohteil_von_oben(job)
    gleichlauf = sp.fuer_m3(obj.Gleichlauf, obj.ToolController)
    if obj.Schritt == SCHRITT_VORARBEITEN:
        stand = mst.fuer(job, vor=obj)
        if "Materialstand" in obj.PropertiesList:
            obj.Materialstand = mst.kennung_vor(job, obj)
        return vorarbeit_bahn(
            b, werkzeug, float(obj.Zustellung), float(obj.Zeilenabstand), oben,
            float(obj.SafeHeight), float(obj.Aufmass), gleichlauf, vorschub, eintauchen, stand,
            helix_min=float(getattr(obj, "HelixMin", 0.0) or 0.0),
        )  # fmt: skip
    return fertig_bahn(
        b, werkzeug, halter, laenge, float(obj.Kammhoehe), gleichlauf,
        float(obj.SafeHeight), float(obj.Sicherheitsabstand), vorschub, eintauchen,
    )  # fmt: skip


class _Einsatz:
    def __init__(self, ap, ae):
        self.ap, self.ae = ap, ae


def vorarbeit_bahn(b, werkzeug, zustellung, zeilenabstand, oben, sicher, aufmass=sb.AUFMASS_VOR,
                   gleichlauf=True, vorschub=0.0, eintauchen=0.0, stand=None,
                 helix_min=bb.HELIX_MIN):  # fmt: skip
    """Die Bahn des Vorarbeitens (bohrung_bahn.Bohrbahn, `lagen`: Lagen)."""
    if werkzeug is None:
        raise ValueError(tr("sb.fehler.kein_werkzeug"))
    return sb.vorarbeit_bahn(
        b, werkzeug, _Einsatz(zustellung, zeilenabstand), oben, sicher, aufmass, gleichlauf,
        vorschub, eintauchen, stand, helix_min,
    )  # fmt: skip


def fertig_bahn(b, werkzeug, halter, laenge, kammhoehe=sb.KAMMHOEHE, gleichlauf=True, sicher=None,
                sicherheit=vb.SICHERHEIT, vorschub=0.0, eintauchen=0.0):  # fmt: skip
    """Die Bahn des Fertigfräsens (schraege_bohrung_bahn.Fertigbahn) an der Bohrung `b` oder an
    allen der Liste `b`. Ohne eingetragene Halslänge geschätzt (schraege_bohrung_bahn.
    umriss_fuer) – die Bahn sagt es (hals_geschaetzt)."""
    liste = sb._liste(b)
    umriss, geschaetzt = sb.umriss_fuer(liste, werkzeug, halter, laenge)
    if umriss is None or umriss.ueberstand <= 0.05:
        raise ValueError(tr("sb.fehler.kein_ueberstand"))
    grund = sb.boden_grund(liste, werkzeug)
    if grund:
        raise ValueError(grund)
    z_frei = max(x.z_frei for x in liste)
    werte = sb.Fertigwerte(
        umriss=umriss,
        kammhoehe=kammhoehe if kammhoehe > 0 else sb.KAMMHOEHE,
        gleichlauf=gleichlauf,
        sicher=sicher if sicher is not None else z_frei + sicherheit + 3.0,
        sicherheit=sicherheit,
        vorschub=vorschub,
        eintauchen=eintauchen,
    )
    bahn = sb.fertig_alle(liste, werte)
    bahn.hals_geschaetzt = geschaetzt
    return bahn


def vorschau_fertig(job, werkzeug, flaechen, kammhoehe, gleichlauf=True, vorschub=0.0,
                    eintauchen=0.0, halter=None, laenge=0.0, vorgebohrt=0.0,
                    vorarbeit_aufmass=None, geraeumt_pruefen=False):  # fmt: skip
    """Die Bahn des Fertigfräsens für den Assistenten an allen gewählten schrägen Bohrungen –
    reine Daten rein und raus (auch im Nebenrechner, bearbeitung_vorschau). Mit
    `geraeumt_pruefen`: was Vorbohren (Ø `vorgebohrt`) und Vorarbeiten (Aufmaß
    `vorarbeit_aufmass`, None: aus) davor frei machen, muss dem Werkzeug reichen
    (schraege_bohrung_bahn.vorarbeit_grund) – sonst rot mit Satz."""
    form_teil = vs._teil(job.Model.Group) if hasattr(job, "Model") else job
    liste = sb.schraege_bohrungen(form_teil, list(flaechen) or None)
    if not liste:
        raise ValueError(tr("sb.fehler.keine"))
    if geraeumt_pruefen:
        umriss, _geschaetzt = sb.umriss_fuer(liste, werkzeug, halter, laenge)
        grund = sb.vorarbeit_grund(liste, umriss, sb.Geraeumt(vorgebohrt, vorarbeit_aufmass))
        if grund:
            raise ValueError(grund)
    bahn = fertig_bahn(liste, werkzeug, halter, laenge, kammhoehe, gleichlauf,
                       None, vb.SICHERHEIT, vorschub, eintauchen)  # fmt: skip
    if not bahn.reicht:
        # Der Hals stößt an, bevor die Schneide unter den Überhang kommt: rot mit Zahl.
        schlimmste = max(liste, key=lambda b: b.hinterschnitt)
        umriss, _geschaetzt = sb.umriss_fuer(liste, werkzeug, halter, laenge)
        raise ValueError(sb.reicht_nicht_text(schlimmste, umriss, bahn.rest))
    # Hinein, hinaus, von Höhe zu Höhe: die eigene Prüfung (den Umlauf legt die Bahn selbst an
    # die Grenze).
    umriss, _geschaetzt = sb.umriss_fuer(liste, werkzeug, halter, laenge)
    schneide, rest = sb.bahn_pruefen(bahn, umriss, nur_verbindungen=True)
    if schneide < -sb.EINDRINGEN_OK or rest < sb.SPIEL_HALS - sb.EINDRINGEN_OK:
        tief = max(-schneide, sb.SPIEL_HALS - rest, 0.0)
        raise ValueError(tr("sb.grund.an_der_wand", tief=f"{tief:.2f}"))
    bahn.zeit_mit = (float(vorschub), float(eintauchen or 0.0))
    return bahn


def lege_an(job, tc, schritt, flaechen, aufmass=sb.AUFMASS_VOR, kammhoehe=sb.KAMMHOEHE,
            zustellung=0.0, zeilenabstand=0.0, gleichlauf=True, name=None):  # fmt: skip
    """Legt „Schräge Bohrung vorarbeiten“ oder „… fertig“ im Job an – ohne eigene Transaktion,
    die hält der Aufrufer. Gibt die Operation zurück."""
    dokument = job.Document
    obj = dokument.addObject("Path::FeaturePython", "SchraegeBohrung")
    obj.addProperty("App::PropertyBool", "DoNotSetDefaultValues", "Path")
    obj.DoNotSetDefaultValues = True
    proxy = SchraegeBohrungOp(obj, "SchraegeBohrung", job)
    obj.removeProperty("DoNotSetDefaultValues")
    obj.Proxy = proxy
    job.Proxy.addOperation(obj)
    obj.Active = True
    obj.ToolController = tc
    obj.OpToolDiameter = tc.Tool.Diameter
    obj.CoolantMode = job.SetupSheet.CoolantMode
    pf._hoehen(obj, proxy, job)
    obj.Schritt = schritt
    obj.Flaechen = list(flaechen)
    _werte(obj, aufmass, kammhoehe, zustellung, zeilenabstand, gleichlauf)
    _endtiefe(obj, job)
    obj.Label = namen.eindeutig(obj.Document, name or _name(schritt, tc), obj)
    if FreeCAD.GuiUp:
        from . import gui_vierachs_operation

        gui_vierachs_operation.Ansicht(obj.ViewObject)
    return obj


def _name(schritt, tc, werkzeug=None):
    """„Schräge Bohrung vorarbeiten T3“ / „Schräge Bohrung fertig T5“."""
    werkzeug = werkzeug or f"T{tc.ToolNumber}"
    if schritt == SCHRITT_VORARBEITEN:
        return tr("sb.name.vorarbeiten", werkzeug=werkzeug)
    return tr("sb.name.fertig", werkzeug=werkzeug)


def _werte(obj, aufmass, kammhoehe, zustellung, zeilenabstand, gleichlauf):
    obj.Aufmass = float(aufmass)
    obj.Kammhoehe = float(kammhoehe) if kammhoehe > 0 else sb.KAMMHOEHE
    obj.Zustellung = float(zustellung)
    obj.Zeilenabstand = float(zeilenabstand)
    obj.Gleichlauf = bool(gleichlauf)


def _endtiefe(obj, job):
    """Die Endtiefe: der Grund der Bohrung."""
    try:
        liste = bohrungen_der(obj, job.Model.Group)
    except ValueError:
        return
    obj.setExpression("FinalDepth", None)
    obj.FinalDepth = min(b.z_unten for b in liste)


def aendere(obj, tc, flaechen=None, aufmass=sb.AUFMASS_VOR, kammhoehe=sb.KAMMHOEHE,
            zustellung=0.0, zeilenabstand=0.0, gleichlauf=True):  # fmt: skip
    """Gibt der Operation einen (anderen) Werkzeug-Controller und neue Werte – ohne eigene
    Transaktion. Der Name folgt dem Werkzeug, solange es der vorgeschlagene ist."""
    if namen.nach_vorlage(obj.Label, _name(obj.Schritt, tc, "\0")):
        obj.Label = namen.eindeutig(obj.Document, _name(obj.Schritt, tc), obj)
    obj.ToolController = tc
    obj.OpToolDiameter = tc.Tool.Diameter
    _werte(obj, aufmass, kammhoehe, zustellung, zeilenabstand, gleichlauf)
    if flaechen is not None and list(flaechen) != list(obj.Flaechen):
        obj.Flaechen = list(flaechen)
    job = getattr(obj.Proxy, "job", None)
    if job is not None:
        _endtiefe(obj, job)


def ist_schraege_bohrung(op, schritt=None):
    """Ist `op` eine Operation dieses Moduls (mit `schritt`: genau dieser Schritt)?"""
    if not isinstance(getattr(op, "Proxy", None), SchraegeBohrungOp):
        return False
    return schritt is None or getattr(op, "Schritt", "") == schritt


def ist_unter_dem_rand(op):
    """Fräst `op` unter dem Rand – das Fertigfräsen der schrägen Bohrung? Von oben gesehen nimmt
    es nichts weg (wie „Ringnut fräsen“): Materialstand und Abtrag im Quader lassen es aus."""
    return ist_schraege_bohrung(op, SCHRITT_FERTIG)
