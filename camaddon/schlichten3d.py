# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die CAM-Operation „3D-Schlichten“ (W-006 4.2 Punkt 3) – Freiformflächen in parallelen
Zeilen, die Spitze auf der Hüllfläche des ganzen Teils, der Zeilenabstand aus der Grathöhe
(schlichten3d_bahn). Mit dem Durchmesser des Fräsers davor (`DurchmesserDavor` > 0) ist sie
„Restschlichten“ (W-006 4.2 Punkt 8): nur dort, wo der größere Fräser davor mehr stehen ließ.
Mit `Anstellen` steht ein Kugelfräser angestellt (5 Achsen simultan, angestellt.py): Die Bahn
bleibt die senkrechte (die Kugel fährt sie), dazu je Satz die Werkzeugachse (`Werkzeugachsen`).

Wie „Bohrung fräsen“ eine eigene Operation (erbt FreeCADs ObjectOp) mit Werkzeug-Controller,
Kühlmittel und FreeCADs Tiefen und Höhen. Beim Neuberechnen rechnet sie ihre Bahn aus dem
Modell des Jobs, mit dem Fräser aus dem ToolBit des Controllers und seinen Vorschüben für die
Zeit.

Modul- und Klassenname stehen in jeder gespeicherten Datei – sie bleiben. Der Modulname ist
zugleich ihre Art für „Schnittwerte in den Job“ (job_schnittwerte.operationsart): Einsatz
„Schlichten“. Kein Qt hier.

Läuft ohne Oberfläche.
"""

from dataclasses import replace

import FreeCAD
import Path
import Path.Op.Base as PathOp

from . import angestellt as an
from . import aufloesung as au
from . import bahn as bn
from . import formteile as ft
from . import fraeserform as ff
from . import freiwege as fw
from . import hinterschnitt_bahn as hb
from . import materialstand as mst
from . import namen, uhren
from . import planfraesen as pf
from . import schlichten3d_bahn as sb
from . import schruppen_fehlt as sf
from . import spindel as sp
from . import vierachs_bahn as vb
from . import vierachs_operation as vo
from . import vierachs_schlichten as vs
from . import wegkippen as wk
from .operation import Operation, choose_faces
from .sprache import tr

GRUPPE = "Fräsen"
GRUPPE_5ACHS = "5-Achs"
# „hinterschnitt“: liegen gewählte Flächen unter dem Rand (hinterschnitt_bahn.ueberdeckt), an
# einer 5-Achs-Maschine Höhenlinien mit gekippter Kugel; sonst wie „auto“.
RICHTUNGEN = ("auto", "x", "y", "spirale", "flaeche", "aequidistant", "winkel", hb.HINTERSCHNITT)
# Vorschlichten unter dem Rand (Manuel, 2026-10-30, Frage 1: „vorschlichten“): Wo die Flanke davor
# weiter angestellt war (Schaft frei) und an der Wand Keil und Aufmaß zusammen mehr als
# VORSCHLICHTEN_AB lassen, fährt die Kugel bis dort hinauf zuerst mit VORSCHLICHTEN_AUFMASS mehr
# und gröber hinab (VORSCHLICHTEN_GRATHOEHE: mit Ø 12 die Linien 1,2 statt 0,5 mm auseinander),
# dann fertig – sie nimmt am Stück höchstens das Aufmaß des Vorschlichtens.
VORSCHLICHTEN_AB = 0.4  # mm
VORSCHLICHTEN_AUFMASS = 0.1  # mm
VORSCHLICHTEN_GRATHOEHE = 0.03  # mm


class Schlichten3D(Operation):
    """Proxy der Operation „3D-Schlichten“."""

    def opFeatures(self, obj):
        return (
            PathOp.FeatureTool
            | PathOp.FeatureDepths
            | PathOp.FeatureHeights
            | PathOp.FeatureCoolant
        )

    def initOperation(self, obj):
        self._eigenschaften(obj)
        obj.Grathoehe = sb.GRATHOEHE
        obj.Aufmass = 0.0
        obj.Richtung = list(RICHTUNGEN)
        obj.Richtung = "auto"
        obj.Grenzwinkel = sb.GRENZWINKEL
        obj.Winkel = sb.WINKEL_VORGABE
        obj.Einseitig = False
        obj.Bodenrunde = False  # zum Schluss eine Runde auf dem Teilboden – nur auf Wahl
        obj.Entbehrlich = False  # doppelte Wege auslassen – der Assistent setzt es
        obj.Randgang = False
        obj.Sicherheitsabstand = vb.SICHERHEIT
        obj.DurchmesserDavor = 0.0  # 0: ganz schlichten; sonst Restschlichten
        obj.EckenradiusDavor = 0.0
        obj.UnterRandSpirale = True  # unter dem Rand als Spirale hinab (neu: vorbelegt an)
        self._vorschlichten_vorbelegen(obj)
        self._anstellen_vorbelegen(obj)
        self._editormodi(obj)

    @staticmethod
    def _vorschlichten_vorbelegen(obj):
        obj.Vorschlichten = False  # setzt der Assistent, wo die Flanke einen Keil ließ
        obj.VorschlichtenBis = 0.0
        obj.VorschlichtenAufmass = VORSCHLICHTEN_AUFMASS

    @staticmethod
    def _anstellen_vorbelegen(obj):
        obj.Anstellen = False
        obj.Anstellwinkel = an.WINKEL
        obj.Kippachse = list(an.UM)
        obj.Kippachse = an.UM[0]
        obj.Werkzeugachsen = []
        obj.Wegkippen = False
        obj.WegkippenBis = wk.WINKEL_MAX
        obj.SpielHalter = wk.SPIEL_HALTER
        obj.SpielSchaft = wk.SPIEL_SCHAFT

    def opOnDocumentRestored(self, obj):
        neu = self._eigenschaften(obj)
        if mst.PROPERTY in neu and not _uses_stock(obj):
            mst.remember_independent(obj)  # sonst rechnete es nach der ersten Änderung unnötig neu
        if "Anstellen" in neu:
            self._anstellen_vorbelegen(obj)  # gespeichert vor dem Anstellen: senkrecht
        elif "Wegkippen" in neu:
            obj.Wegkippen = False  # gespeichert vor dem Wegkippen: wie damals
            obj.WegkippenBis = wk.WINKEL_MAX
        if "SpielHalter" in neu and "Anstellen" not in neu:
            obj.SpielHalter = wk.SPIEL_HALTER
            obj.SpielSchaft = wk.SPIEL_SCHAFT
        if "UnterRandSpirale" in neu:
            obj.UnterRandSpirale = False  # gespeichert vor der Spirale: Linie für Linie wie damals
        if "Vorschlichten" in neu:
            self._vorschlichten_vorbelegen(obj)  # gespeichert davor: ohne, wie damals
        if "Grenzwinkel" in neu:
            obj.Grenzwinkel = 0.0  # gespeichert vor Steil/Flach: wie damals nur Zeilen
        if "Bodenrunde" in neu:
            obj.Bodenrunde = False  # gespeichert vor der Runde auf dem Teilboden: ohne, wie damals
        if "Entbehrlich" in neu:
            obj.Entbehrlich = False  # gespeichert davor: jeder Ring ganz, wie damals
        if "Winkel" in neu:
            obj.Winkel = sb.WINKEL_VORGABE  # gilt nur mit der Richtung „winkel“
        if set(RICHTUNGEN) - set(obj.getEnumerationsOfProperty("Richtung")):
            richtung = str(obj.Richtung)
            obj.Richtung = list(RICHTUNGEN)  # gespeichert vor einer neuen Richtung: die Wahl dazu
            obj.Richtung = richtung
        if set(an.UM) - set(obj.getEnumerationsOfProperty("Kippachse")):
            kippachse = str(obj.Kippachse)
            obj.Kippachse = list(an.UM)
            obj.Kippachse = kippachse
        self._editormodi(obj)

    @staticmethod
    def _eigenschaften(obj):
        """Legt die Eigenschaften an, die fehlen; gibt ihre Namen zurück."""
        neu = []
        if au.eigenschaft(obj, GRUPPE):
            neu.append(au.EIGENSCHAFT)
        for typ, name, text in (
            ("App::PropertyStringList", "Flaechen", tr("s3.eigenschaft.flaechen")),
            ("App::PropertyLength", "Grathoehe", tr("s3.eigenschaft.grathoehe")),
            ("App::PropertyLength", "Aufmass", tr("s3.eigenschaft.aufmass")),
            ("App::PropertyEnumeration", "Richtung", tr("s3.eigenschaft.richtung")),
            ("App::PropertyAngle", "Grenzwinkel", tr("s3.eigenschaft.grenzwinkel")),
            ("App::PropertyAngle", "Winkel", tr("s3.eigenschaft.winkel")),
            ("App::PropertyBool", "Einseitig", tr("s3.eigenschaft.einseitig")),
            ("App::PropertyBool", "Bodenrunde", tr("s3.eigenschaft.bodenrunde")),
            ("App::PropertyBool", "Entbehrlich", tr("s3.eigenschaft.entbehrlich")),
            ("App::PropertyLength", "Stufen", tr("s3.eigenschaft.stufen")),
            ("App::PropertyLength", "RinneRest", tr("s3.eigenschaft.rinne_rest")),
            ("App::PropertyBool", "Randgang", tr("s5p.eigenschaft.randgang")),
            ("App::PropertyLength", "BahnGrathoehe", tr("s5p.eigenschaft.bahngrat")),
            ("App::PropertyLength", "Sicherheitsabstand", tr("pf.eigenschaft.sicherheit")),
            ("App::PropertyInteger", "Zeilen", tr("s3.eigenschaft.zeilen")),
            ("App::PropertyInteger", "Hoehenlinien", tr("s3.eigenschaft.hoehenlinien")),
            ("App::PropertyInteger", "Umlaeufe", tr("s3.eigenschaft.umlaeufe")),
            ("App::PropertyLength", "Abstand", tr("s3.eigenschaft.abstand")),
            ("App::PropertyLength", "DurchmesserDavor", tr("s3.eigenschaft.davor")),
            ("App::PropertyLength", "EckenradiusDavor", tr("s3.eigenschaft.eckenradius_davor")),
        ):
            if name not in obj.PropertiesList:
                obj.addProperty(typ, name, GRUPPE, text)
                neu.append(name)
        for typ, name, text in (
            ("App::PropertyBool", "Anstellen", tr("an.eigenschaft.anstellen")),
            ("App::PropertyAngle", "Anstellwinkel", tr("an.eigenschaft.winkel")),
            ("App::PropertyEnumeration", "Kippachse", tr("an.eigenschaft.kippachse")),
            ("App::PropertyVectorList", "Werkzeugachsen", tr("an.eigenschaft.achsen")),
            ("App::PropertyBool", "Wegkippen", tr("wk.eigenschaft.wegkippen")),
            ("App::PropertyString", "MaterialDavor", tr("ms.eigenschaft.materialstand")),
            ("App::PropertyAngle", "WegkippenBis", tr("wk.eigenschaft.bis")),
            ("App::PropertyLength", "SpielHalter", tr("wk.eigenschaft.spiel_halter")),
            ("App::PropertyLength", "SpielSchaft", tr("wk.eigenschaft.spiel_schaft")),
            ("App::PropertyBool", "UnterRandSpirale", tr("s3.eigenschaft.spirale")),
            ("App::PropertyBool", "Vorschlichten", tr("s3.eigenschaft.vorschlichten")),
            ("App::PropertyDistance", "VorschlichtenBis", tr("s3.eigenschaft.vorschlichten_bis")),
            (
                "App::PropertyLength",
                "VorschlichtenAufmass",
                tr("s3.eigenschaft.vorschlichten_aufmass"),
            ),
        ):
            if name not in obj.PropertiesList:
                obj.addProperty(typ, name, GRUPPE_5ACHS, text)
                neu.append(name)
        if mst.add_key_property(obj):  # woraus die schnellen Wege gerechnet sind
            neu.append(mst.PROPERTY)
        return neu

    @staticmethod
    def _editormodi(obj):
        for name in ("Zeilen", "Hoehenlinien", "Umlaeufe", "Abstand"):
            obj.setEditorMode(name, 1)  # nur lesen: das Ergebnis
        obj.setEditorMode("Werkzeugachsen", 2)  # gerechnet, je Satz – nicht zum Ansehen
        obj.setEditorMode("MaterialDavor", 2)  # woraus gerechnet (gui_materialstand)
        # BahnGrathoehe sichtbar und änderbar (Manuel, 2026-10-09: „die Auflösung bei jeder
        # Strategie einstellbar“): die Grathöhe, für die die Bahn gerechnet wird; 0 = Grathöhe.
        obj.setEditorMode("BahnGrathoehe", 0)

    def execute(self, obj):
        """Wie jede Operation – mit `Anstellen` danach je Satz der fertigen Bahn die
        Werkzeugachse (angestellt.achsen): Erst jetzt stehen alle Sätze fest, auch die, die
        FreeCAD vorn und hinten anfügt."""
        ergebnis = super().execute(obj)
        achsen = []
        unter = getattr(self, "_unter_dem_rand", None)  # opExecute: die Achsen der Bahn
        if unter and obj.Active and getattr(obj, "Path", None):
            achsen = _achsen_unter_dem_rand(obj.Path.Commands, unter)
        elif _gekippt(obj) and obj.Active and getattr(obj, "Path", None):
            achsen = self._achsen(obj)
        obj.Werkzeugachsen = [FreeCAD.Vector(*a) for a in achsen]
        return ergebnis

    def _achsen(self, obj):
        """Die Werkzeugachsen je Satz – leer (senkrecht), wenn es kein Kugelfräser ist."""
        radius = an.radius_von(obj)
        if radius is None:
            FreeCAD.Console.PrintWarning(tr("an.nur_kugel", operation=obj.Label) + "\n")
            return []
        try:
            form_teil = vs._teil(self.model)
        except (AttributeError, ValueError):
            return []
        if getattr(obj, "Wegkippen", False):
            return self._wegkippen(obj, form_teil, radius)
        return an.achsen(
            list(obj.Path.Commands),
            form_teil,
            radius,
            aufmass=float(obj.Aufmass),
            um=str(obj.Kippachse),
            winkel=float(obj.Anstellwinkel),
            vorausschau=bool(getattr(obj, "Randgang", False)),
        )

    @staticmethod
    def _wegkippen(obj, form_teil, radius):
        """Die Werkzeugachsen fürs Wegkippen (wegkippen.achsen) – mit Halter und Auskragung, wie
        „Auf der Maschine prüfen“ sie nimmt; reicht auch der größte Winkel nicht, ein Satz."""
        try:
            halter, schaft, auskragung = wk.einspannung(obj.ToolController)
        except ValueError as grund:
            FreeCAD.Console.PrintWarning(f"{obj.Label}: {grund}\n")
            return []
        ergebnis = wk.achsen(
            list(obj.Path.Commands),
            form_teil,
            radius,
            halter,
            schaft,
            auskragung,
            winkel_max=float(obj.WegkippenBis),
            spiel_halter=float(obj.SpielHalter),
            spiel_schaft=float(obj.SpielSchaft),
        )
        if ergebnis.anstoesse:
            FreeCAD.Console.PrintWarning(
                tr(
                    "wk.anstoesse",
                    operation=obj.Label,
                    stellen=ergebnis.anstoesse,
                    auskragung=f"{auskragung:.1f}",
                    winkel=f"{float(obj.WegkippenBis):.0f}",
                )
                + "\n"
            )
        return ergebnis.achsen

    @uhren.atmend_rechnen
    def opExecute(self, obj):
        try:
            if not self.horizFeed or self.horizFeed <= 0:
                raise ValueError(tr("vo.fehler.vorschub"))
            ergebnis = rechne(
                obj, self.job, self.model, self.horizFeed * 60.0, vo.eintauchvorschub(self)
            )
        except ValueError as fehler:
            if _uses_stock(obj):
                mst.remember_key(self.job, obj)  # sonst versuchte es jede Änderung davor neu
            obj.Zeilen = obj.Hoehenlinien = obj.Umlaeufe = 0
            FreeCAD.Console.PrintError(f"{obj.Label}: {fehler}\n")
            self.commandlist.append(Path.Command(f"({vo._ascii(str(fehler))})"))
            return
        obj.Zeilen, obj.Hoehenlinien = ergebnis.zeilen, ergebnis.hoehenlinien
        obj.Umlaeufe = ergebnis.umlaeufe
        obj.Abstand = round(float(ergebnis.abstand), 4)
        punkte = ergebnis.punkte
        self._unter_dem_rand = None
        if not _uses_stock(obj):
            mst.remember_independent(obj)
        if getattr(ergebnis, "hinterschnitt", False):
            # Unter dem Rand: die Achse je Punkt steht schon fest (hinterschnitt_bahn) – nach dem
            # Schreiben ordnet execute sie den Sätzen zu.
            punkte, achsen = _im_material_langsam(obj, self.job, punkte, ergebnis.achsen)
            self._unter_dem_rand = {
                _schluessel(p.x, p.y, p.z): a for p, a in zip(punkte, achsen, strict=True)
            }
            self.commandlist.extend(
                bn.befehle(punkte, self.horizFeed * 60.0, vo.eintauchvorschub(self))
            )
            return
        if _gekippt(obj):
            punkte = an.gerade(punkte)  # eine Achse je Satz: Bögen als Geraden, kurze Sätze
            if _uses_stock(obj):
                mst.remember_key(self.job, obj)
        else:
            # Im Freien mit dem Freivorschub, kurz vor dem Material langsam (freiwege, Manuel
            # 2026-10-04: „gib Gas bis kurz davor … bei allen Strategien“).
            # Restschlichten fährt nur in den Ecken, die der Fräser davor nicht erreichte: Dort
            # steht immer viel – für „das Schruppen fehlt“ kein Zeichen.
            rest = float(getattr(obj, "DurchmesserDavor", 0.0) or 0.0) > 0
            punkte, _schnell = fw.fuer_operation(
                self.job,
                obj,
                punkte,
                self.horizFeed * 60.0,
                finishing=None if rest else sf.SHARE,
            )
        self.commandlist.extend(
            bn.befehle(punkte, self.horizFeed * 60.0, vo.eintauchvorschub(self))
        )


def _im_material_langsam(obj, job, punkte, achsen):
    """Die Bahn unter dem Rand, ihre schnellen Wege gegen das Material vor ihr geprüft
    (flanke_frei.kugelwege_pruefen). Ist es nicht zu lesen, geht kein Weg schnell: Der Fräser
    sieht sonst nur das Teil, nicht den Keil, der davor steht."""
    from . import flanke as fl
    from . import flanke_frei as fr

    setattr(obj, fl.MATERIAL_DAVOR, fl.material_kennung(obj, job))
    form, schneide = fl.form_und_schneide(obj.ToolController)
    gitter = fl.material_vor(obj, job) if form is not None else None
    if gitter is None:
        return [replace(p, anteil=min(p.anteil, 1.0)) for p in punkte], list(achsen)
    return fr.kugelwege_pruefen(punkte, achsen, gitter, float(form.radius), schneide)


def _schluessel(x, y, z):
    return (round(float(x), 4), round(float(y), 4), round(float(z), 4))


def _achsen_unter_dem_rand(befehle, achsen):
    """Je Satz die Werkzeugachse aus der Bahn unter dem Rand (`achsen`: Punkt → Achse); Sätze, die
    FreeCAD davor oder dahinter setzt (der Weg zur Sicherheitshöhe), mit der Achse des nächsten
    bzw. letzten Punkts der Bahn – so schwenkt die Achse nicht erst in der Tasche."""
    ergebnis, ort = [], {"X": 0.0, "Y": 0.0, "Z": 0.0}
    for befehl in befehle:
        for k in "XYZ":
            if k in befehl.Parameters:
                ort[k] = float(befehl.Parameters[k])
        ergebnis.append(achsen.get(_schluessel(ort["X"], ort["Y"], ort["Z"])))
    erste = next((a for a in ergebnis if a is not None), (0.0, 0.0, 1.0))
    letzte = erste
    for i, a in enumerate(ergebnis):
        if a is None:
            ergebnis[i] = letzte
        else:
            letzte = a
    for i, a in enumerate(ergebnis):  # vor dem ersten Punkt der Bahn: schon wie dort
        if a is erste:
            break
        ergebnis[i] = erste
    return ergebnis


def rechne(obj, job, modell, vorschub=0.0, eintauchen=0.0):
    """Die Bahn (schlichten3d_bahn.Schlichtbahn) für die Operation `obj` im Job. ValueError
    mit einem Satz, wenn es nicht geht."""
    form = vs.form_des_controllers(obj.ToolController)
    if form is None:
        raise ValueError(tr("s3.fehler.form"))
    fein = float(getattr(obj, "BahnGrathoehe", 0.0))
    weiter = {"schritt": 0.1, "raster": 0.1, "toleranz": 0.001} if fein > 0 else {}
    # Die Auflösung (T-009): der Schritt längs der Zeilen – er bestimmt die Sätze der Bahn; das
    # Raster der Hüllfläche (Neigung, Höhenlinien, Spirale) bleibt.
    weiter["schritt"] = au.wert(obj, weiter.get("schritt", sb.SCHRITT))
    bahn = bahn_fuer(
        job,
        modell,
        form,
        min(float(obj.Grathoehe), fein) if fein > 0 else float(obj.Grathoehe),
        vo.flaechen(obj),
        aufmass=float(obj.Aufmass),
        richtung=str(obj.Richtung),
        winkel=float(obj.Winkel),
        einseitig=bool(obj.Einseitig),
        bodenrunde=bool(getattr(obj, "Bodenrunde", False)),
        entbehrlich=bool(getattr(obj, "Entbehrlich", False)),
        grenzwinkel=float(obj.Grenzwinkel),
        oben=min(float(obj.StartDepth), pf.rohteil_von_oben(job)[4]),
        sicher=float(obj.SafeHeight),
        sicherheit=float(obj.Sicherheitsabstand),
        vorschub=vorschub,
        eintauchen=eintauchen,
        davor=form_davor(obj),
        gleichlauf=sp.fuer_m3(True, obj.ToolController),
        stufen=float(getattr(obj, "Stufen", 0.0) or 0.0),
        rinne_rest=float(getattr(obj, "RinneRest", 0.0) or 0.0),
        **weiter,
        **(
            dict(
                _koerper_des_controllers(obj.ToolController),
                spirale=bool(getattr(obj, "UnterRandSpirale", False)),
                **_vorschlichten_der_operation(obj),
            )
            if str(obj.Richtung) == hb.HINTERSCHNITT
            else {}
        ),
    )
    if getattr(bahn, "hinterschnitt", False):
        return bahn  # Randgang und Anlauf gehören zur senkrechten Bahn
    if getattr(obj, "Randgang", False):
        from . import schlicht_rand

        if not form.nur_kugel:
            raise ValueError(tr("s5p.fehler.kugel"))
        schlicht_rand.ergaenzen(
            bahn,
            vs._teil(modell),
            vo.flaechen(obj),
            form.radius,
            float(obj.Aufmass),
            float(obj.SafeHeight),
            pf.rohteil_von_oben(job)[4],
            float(obj.Sicherheitsabstand),
            vorschub,
            eintauchen,
            schritt=0.05 if fein > 0 else schlicht_rand.SCHRITT,
        )
    if fein > 0:
        # Ein Teil des Qualitätsbudgets bleibt für Vernetzung, Sehnen und Achsinterpolation.
        # Diese Anhebung ist kein erlaubter Einschnitt; der unabhängige Prüfer muss die
        # gesamte fertige Bahn gegen BRep und Grathöhe bestehen lassen.
        bahn.punkte = [replace(p, z=p.z + 0.004) for p in bahn.punkte]
        from . import schlicht_anlauf

        schlicht_anlauf.ergaenzen(bahn, job, obj, form.radius, vorschub, eintauchen)
    return bahn


def _vorschlichten_der_operation(obj):
    """Die Schlüsselwörter für bahn_fuer, wenn die Operation vorschlichtet – sonst keine."""
    if not getattr(obj, "Vorschlichten", False):
        return {}
    return {
        "vorschlichten_bis": float(obj.VorschlichtenBis),
        "vorschlichten_aufmass": float(obj.VorschlichtenAufmass),
    }


def _koerper_des_controllers(tc):
    """{"koerper": [(von, bis, Radius)], "schneide": mm} – Hals, Schaft und Halter über der
    Schneide des Werkzeugs am Controller (hinterschnitt_bahn.koerper_des_werkzeugs; der Halter aus
    dem Magazin, gewählt oder vorgeschlagen); leer, wenn es nicht geht (dann ein Schaft wie die
    Kugel)."""
    from . import halter as hl
    from . import magazin as mg
    from . import reichweite as rw
    from . import werkzeuge as wz

    try:
        try:
            bibliothek = wz.Bibliothek.laden()
        except (wz.BeschaedigteDatei, OSError):
            bibliothek = None
        if bibliothek is not None:
            mg.fuer_controller(tc, bibliothek)
        laenge = rw.werkzeuglaenge(tc, bibliothek)[0]
        masse = rw.werkzeugmasse(tc, bibliothek, laenge)
        halter = rw.werkzeughalter(tc, bibliothek) or hl.vorschlag(
            masse.schaft or masse.durchmesser, getattr(bibliothek, "aufnahme_vorschlag", "")
        )
        if halter.gewinkelt:
            return {}
        koerper = hb.koerper_des_werkzeugs(masse, laenge, halter)
    except (AttributeError, TypeError, ValueError) as grund:
        FreeCAD.Console.PrintWarning(f"{getattr(tc, 'Label', tc)}: {grund}\n")
        return {}
    return {"koerper": koerper, "schneide": float(masse.schneide)}


def form_davor(obj):
    """Die Form des Fräsers davor (fraeserform.Form) – None, wenn die Operation ganz schlichtet.
    Eckenradius 0: Schaftfräser, Ø/2 und mehr: Kugel, dazwischen Torus."""
    durchmesser = float(getattr(obj, "DurchmesserDavor", 0.0) or 0.0)
    if durchmesser <= 0:
        return None
    radius = durchmesser / 2
    return ff.torus(radius, min(float(getattr(obj, "EckenradiusDavor", 0.0) or 0.0), radius))


def eckenradius(form):
    """Der Eckenradius einer Fräserform: Kugel ihr Radius, Torus der Bogen am Rand, sonst 0."""
    if form.kugel > 0:
        return float(form.radius) if form.nur_kugel else float(form.kugel)
    letztes = form.stuecke[-1]
    return float(getattr(letztes, "radius", 0.0) or 0.0) if not form.eben else 0.0


def bahn_fuer(
    job,
    modell,
    form,
    grathoehe,
    flaechen,
    aufmass=0.0,
    richtung="auto",
    grenzwinkel=sb.GRENZWINKEL,
    oben=None,
    winkel=sb.WINKEL_VORGABE,
    einseitig=False,
    bodenrunde=False,
    entbehrlich=False,
    sicher=None,
    sicherheit=vb.SICHERHEIT,
    vorschub=0.0,
    eintauchen=0.0,
    schritt=sb.SCHRITT,
    toleranz=sb.TOLERANZ_NETZ,
    raster=sb.RASTER,
    davor=None,
    gleichlauf=True,
    koerper=None,
    schneide=0.0,
    spirale=False,
    vorschlichten_bis=None,
    vorschlichten_aufmass=VORSCHLICHTEN_AUFMASS,
    nur_vorschlichten=False,
    stufen=0.0,
    rinne_rest=0.0,
):
    """Die Bahn „3D-Schlichten“ über die Flächen `flaechen` des Modells – mit `davor` (Form des
    Fräsers davor) nur der Rest; `gleichlauf` False: die Höhenlinien mit dem Material links (M4).
    Mit `richtung` „hinterschnitt“ und Flächen unter dem Rand die Höhenlinien mit gekippter Kugel
    (hinterschnitt_bahn.Bahn), Schaft und Halter frei – `koerper` [(von, bis, Radius)] über der
    Schneide (`schneide` lang); None: die des Werkzeugs nicht bekannt, ein Schaft wie die Kugel;
    `spirale`: wo es rundum geht, als Spirale hinab (hinterschnitt_bahn._spirale);
    `vorschlichten_bis` (z): unter dem Rand bis dort hinauf erst mit `vorschlichten_aufmass` mehr
    vorschlichten (VORSCHLICHTEN_AB), dann fertig (hinterschnitt_bahn.hintereinander);
    `nur_vorschlichten`: nur dieses (für einen eigenen Nebenrechner); `bodenrunde`: zum Schluss
    je Insel eine Runde mit der Spitze auf dem Teilboden (schlichten3d_bahn._bodenrunde);
    `entbehrlich`: von den Ringen auslassen, was andere ohnehin fertig machen
    (schlichten3d_bahn._ohne_entbehrliches);
    `rinne_rest` (mm): In einer Kehlnut hat ein Schaftfräser bis so weit über dem Grund
    vorgefräst – die Kugel mit ihrem Radius fährt nur darunter (schlichten3d_bahn.durchfahren).
    ValueError mit einem Satz, wenn es nicht geht."""
    form_teil = vs._teil(modell)
    *_rohteil, z_oben = pf.rohteil_von_oben(job)
    if oben is None:
        oben = z_oben
    if sicher is None:
        sicher = oben + sicherheit + 3.0
    if richtung == hb.HINTERSCHNITT:
        if hb.ueberdeckte(form_teil, flaechen):
            if not form.nur_kugel:
                raise ValueError(tr("hs.fehler.kugel"))
            werte_h = hb.Werte(
                radius=float(form.radius),
                sicher=sicher,
                grathoehe=grathoehe,
                aufmass=aufmass,
                vorschub=vorschub,
                eintauchen=eintauchen,
                schritt=hb.VORSCHAU_SCHRITT if schritt >= sb.VORSCHAU_SCHRITT else hb.SCHRITT,
                gleichlauf=gleichlauf,
                koerper=tuple(tuple(k) for k in (koerper or ())),
                schneide=float(schneide or 0.0),
                oben=float(oben),
                # Restschlichten: nur, wo die Kugel davor nicht hinkam (davor ein Torus: sein
                # Außenradius – lieber zu viel Rest)
                davor_radius=float(davor.radius) if davor is not None else 0.0,
                freivorschub=fw.freivorschub_fuer(job),
                spirale=bool(spirale),
            )
            namen_h = [n for n in flaechen if str(n).startswith("Face")]
            if vorschlichten_bis is not None:
                werte_vor = replace(
                    werte_h,
                    aufmass=aufmass + float(vorschlichten_aufmass),
                    grathoehe=max(grathoehe, VORSCHLICHTEN_GRATHOEHE),
                    bis=float(vorschlichten_bis),
                )
                if nur_vorschlichten:
                    return hb.planen(form_teil, namen_h, werte_vor)
            fertig = hb.planen(form_teil, namen_h, werte_h)
            if vorschlichten_bis is None:
                return fertig
            try:
                vor = hb.planen(form_teil, namen_h, werte_vor)
            except ValueError:  # darunter keine Höhe, oder dort kommt die Kugel nicht hin
                return fertig
            return hb.hintereinander(vor, fertig)
        richtung = "auto"
    umlauf, kasten = False, None
    if richtung == "auto" and davor is None:
        # Alles Gewählte läuft gerade in einer Richtung durch: gerade Zeilen dort entlang, als
        # Umlauf im Gleichlauf – auch wo es steil ist (keine Höhenlinien quer dazu).
        laengs = sb.laengsrichtung(form_teil, list(flaechen))
        if laengs is not None:
            umlauf, grenzwinkel = True, 0.0
            if min(laengs, 180.0 - laengs) < 0.5:
                richtung, kasten = "x", tuple(_rohteil)
            elif abs(laengs - 90.0) < 0.5:
                richtung, kasten = "y", tuple(_rohteil)
            else:
                richtung, winkel = sb.WINKEL, laengs
    werte = sb.Schlichtwerte(
        form=form,
        oben=oben,
        umlauf=umlauf,
        rohteil=kasten,
        sicher=sicher,
        grathoehe=grathoehe,
        aufmass=aufmass,
        richtung=richtung,
        winkel=winkel,
        einseitig=einseitig,
        bodenrunde=bool(bodenrunde),
        entbehrlich=bool(entbehrlich),
        grenzwinkel=grenzwinkel,
        sicherheit=sicherheit,
        schritt=schritt,
        raster=raster,
        vorschub=vorschub,
        eintauchen=eintauchen,
        davor=davor,
        gleichlauf=gleichlauf,
    )
    rinne_ = sb.rinne(form_teil, list(flaechen)) if umlauf and davor is None else None
    if rinne_ is not None:
        # Eine Kugel mit dem Radius der Kehlnut: einmal längs durch (sb.durchfahren).
        if sb.passt_in_die_rinne(form, rinne_):
            return sb.durchfahren(
                rinne_,
                replace(werte, rohteil=tuple(_rohteil)),
                float(stufen or 0.0),
                rest=float(rinne_rest or 0.0),
            )
        if not form.nur_kugel and stufen and stufen > 0:
            # Ein Schaft- oder Torusfräser fräst die Rinne vor (sb.vorfraesen) – für die Kugel
            # mit ihrem Radius, die danach einmal durchfährt.
            return sb.vorfraesen(rinne_, replace(werte, rohteil=tuple(_rohteil)), float(stufen))
        werte = replace(werte, gerade_enden=True)
    # In einer Kehlnut je Stufe eine Lage tiefer (sb._in_lagen): parallel zur Fläche passte der
    # dickere Fräser nicht hinein – auch in Rinnen, die nicht gerade durchlaufen
    # (sb.rinnen_lagen: ein geschlossenes Ende, zwei nebeneinander, schräg im Grundriss). Dann
    # fährt auch der fertige Durchgang von der Seite hinein (Schlichtwerte.seitlich).
    lagen = bool(stufen and stufen > 0) and (
        rinne_ is not None or (umlauf and sb.rinnen_lagen(form_teil, list(flaechen)))
    )
    if lagen:
        werte = replace(werte, seitlich=True)
    fertig = sb.planen(form_teil, list(flaechen), werte, toleranz)
    if stufen and stufen > 0:
        # In Zustellungen parallel zur Fläche (sb.in_stufen) – entlang der Schräge statt Lagen.
        return sb.in_stufen(
            lambda w_: sb.planen(form_teil, list(flaechen), w_, toleranz),
            werte,
            fertig,
            stufen,
            lagen=lagen,
        )
    return fertig


def vorschau(job, modell, form, grathoehe, flaechen, **weiter):
    """Die Bahn für den Assistenten: gröber abgetastet und vernetzt. Empfehlungen (stößt unter dem
    Rand etwas an, fehlt eine Kugel für die Ecken) rechnet der Assistent danach in einem eigenen
    Auftrag (bearbeitung_vorschau.empfehlung: _empfehlung, _ecken_empfehlung) – in der Vorschau
    hielten sie jede andere auf (Manuel, 2026-10-25: „das hört garnicht auf zu rechnen“)."""
    return bahn_fuer(
        job,
        modell,
        form,
        grathoehe,
        flaechen,
        schritt=sb.VORSCHAU_SCHRITT,
        toleranz=sb.VORSCHAU_TOLERANZ,
        raster=sb.VORSCHAU_RASTER,
        **weiter,
    )


def _empfehlung(job, modell, daten, kennung, aufnahme=""):
    """empfehlung.empfehlen für den Fräser `kennung` – None, wenn Ausspannen mit seinem Halter
    reicht (reichweite.ausspannen_auf) oder es nichts zu empfehlen gibt."""
    from . import empfehlung as em
    from . import magazin as mg
    from . import reichweite as rw
    from . import werkzeuge as wz

    try:
        bibliothek = wz.Bibliothek.laden()
    except (wz.BeschaedigteDatei, OSError):
        return None
    werkzeug = next((w for w in bibliothek.werkzeuge if w.kennung == kennung), None)
    if werkzeug is None:
        return None
    magazin = mg.des_jobs(job, bibliothek)
    ausspannen = daten.get("ausspannen")
    if (
        ausspannen
        and ausspannen[1] is not None
        and rw.ausspannen_auf(werkzeug, bibliothek, *ausspannen) is not None
    ):
        return None  # „T… auf … mm ausspannen“ genügt
    aufnahme = aufnahme or getattr(bibliothek, "aufnahme_vorschlag", "") or ""
    try:
        return em.empfehlen(
            vs._teil(modell), daten["pruefung"], werkzeug, bibliothek, aufnahme, magazin
        )
    except Exception as fehler:  # noqa: BLE001 – eine Empfehlung darf die Vorschau nicht stören
        FreeCAD.Console.PrintWarning(f"CAM-Addon: Empfehlung: {fehler}\n")
        return None


def _ecken_empfehlung(job, modell, ecken, kennung, aufnahme=""):
    """empfehlung.neue_kugel für die Ecken – None, wenn die Werkzeugverwaltung schon einen
    Kugelfräser hat, der hineinpasst (dann bietet der Assistent ihn an)."""
    from . import empfehlung as em
    from . import magazin as mg
    from . import werkzeuge as wz

    try:
        bibliothek = wz.Bibliothek.laden()
    except (wz.BeschaedigteDatei, OSError):
        return None
    vorbild = next((w for w in bibliothek.werkzeuge if w.kennung == kennung), None)
    if vorbild is None or vorbild.art != wz.KUGELFRAESER:
        return None
    grenze = 2.0 * float(ecken["radius"]) + 1e-6
    if any(
        w.art == wz.KUGELFRAESER and 0 < float(w.durchmesser) <= grenze
        for w in bibliothek.werkzeuge
    ):
        return None
    magazin = mg.des_jobs(job, bibliothek)
    aufnahme = aufnahme or getattr(bibliothek, "aufnahme_vorschlag", "") or ""
    try:
        return em.neue_kugel(vs._teil(modell), ecken, vorbild, bibliothek, aufnahme, magazin)
    except Exception as fehler:  # noqa: BLE001 – eine Empfehlung darf die Vorschau nicht stören
        FreeCAD.Console.PrintWarning(f"CAM-Addon: Empfehlung für die Ecken: {fehler}\n")
        return None


def _unterkante_empfehlung(job, modell, unterkante, kennung, aufnahme=""):
    """empfehlung.unterkante_vorschlag für den Rest an der Unterkante (schlichten3d_bahn.
    Unterkante) des 3D-Schlichtens mit dem Fräser `kennung` – None ohne."""
    from . import empfehlung as em
    from . import magazin as mg
    from . import werkzeuge as wz

    try:
        bibliothek = wz.Bibliothek.laden()
    except (wz.BeschaedigteDatei, OSError):
        return None
    werkzeug = next((w for w in bibliothek.werkzeuge if w.kennung == kennung), None)
    form = ff.von_werkzeug(werkzeug) if werkzeug is not None else None
    if form is None:
        return None
    mg.des_jobs(job, bibliothek)
    if aufnahme:
        bibliothek.aufnahme_vorschlag = aufnahme
    try:
        return em.unterkante_vorschlag(
            vs._teil(modell), unterkante, werkzeug, eckenradius(form), bibliothek
        )
    except Exception as fehler:  # noqa: BLE001 – eine Empfehlung darf die Vorschau nicht stören
        FreeCAD.Console.PrintWarning(f"CAM-Addon: Empfehlung für die Unterkante: {fehler}\n")
        return None


def lege_an(job, tc, grathoehe, aufmass=0.0, name=None, flaechen=(), davor=(0.0, 0.0)):
    """Legt „3D-Schlichten“ im Job an – mit `davor` (Ø, Eckenradius des Fräsers davor; Ø > 0)
    als „Restschlichten“ – ohne eigene Transaktion, die hält der Aufrufer. Die Endtiefe ist der
    tiefste Punkt der Flächen. Gibt die Operation zurück."""
    dokument = job.Document
    obj = dokument.addObject("Path::FeaturePython", "Schlichten3D")
    obj.addProperty("App::PropertyBool", "DoNotSetDefaultValues", "Path")
    obj.DoNotSetDefaultValues = True
    proxy = Schlichten3D(obj, "Schlichten3D", job)
    obj.removeProperty("DoNotSetDefaultValues")
    obj.Proxy = proxy
    job.Proxy.addOperation(obj)
    obj.Active = True
    obj.ToolController = tc
    obj.OpToolDiameter = tc.Tool.Diameter
    obj.CoolantMode = job.SetupSheet.CoolantMode
    pf._hoehen(obj, proxy, job)
    obj.Grathoehe = grathoehe
    obj.Aufmass = aufmass
    obj.DurchmesserDavor, obj.EckenradiusDavor = (float(davor[0]), float(davor[1]))
    obj.Flaechen = list(flaechen)
    _endtiefe(obj, job)
    obj.Label = namen.eindeutig(obj.Document, name or _name(tc, float(davor[0])), obj)
    if FreeCAD.GuiUp:
        from . import gui_vierachs_operation

        gui_vierachs_operation.Ansicht(obj.ViewObject)
    return obj


def _endtiefe(obj, job):
    """Die Endtiefe: der tiefste Punkt der gewählten Freiformflächen – unter dem Rand aller
    gewählten (auch die Wände der Flanke, die die Spirale fertig macht)."""
    from . import vierachs_flaechen as vf

    try:
        form_teil = vs._teil(job.Model.Group)
        if str(getattr(obj, "Richtung", "")) == hb.HINTERSCHNITT:
            nummern = vf.nummern([n for n in obj.Flaechen if str(n).startswith("Face")])
        else:
            nummern = vf.nummern(sb.freiformflaechen(form_teil, list(obj.Flaechen)))
    except ValueError:
        nummern = []
    if nummern:
        obj.setExpression("FinalDepth", None)
        from . import stl_teil

        daten = stl_teil.daten(form_teil)
        if daten is not None:  # ein Körper aus einem STL: alle Dreiecke auf einmal
            obj.FinalDepth = daten.kasten(nummern)[4]
        else:
            obj.FinalDepth = min(ft.flaeche(form_teil, n).BoundBox.ZMin for n in nummern)


def _name(tc, durchmesser_davor=0.0):
    """„3D-Schlichten T3“ – oder „Restschlichten T4“."""
    if durchmesser_davor > 0:
        return tr("rs.name", werkzeug=f"T{tc.ToolNumber}")
    return tr("s3.name", werkzeug=f"T{tc.ToolNumber}")


def aendere(obj, tc, grathoehe, aufmass=0.0, flaechen=None, davor=None):
    """Gibt der Operation einen (anderen) Werkzeug-Controller und neue Werte – ohne eigene
    Transaktion; `flaechen` und `davor` ohne bleiben. Der Name folgt dem Werkzeug, solange es
    der vorgeschlagene ist."""
    if davor is not None:
        obj.DurchmesserDavor, obj.EckenradiusDavor = (float(davor[0]), float(davor[1]))
    if _vorgeschlagener_name(obj.Label):
        obj.Label = namen.eindeutig(obj.Document, _name(tc, float(obj.DurchmesserDavor)), obj)
    obj.ToolController = tc
    obj.OpToolDiameter = tc.Tool.Diameter
    obj.Grathoehe = grathoehe
    obj.Aufmass = aufmass
    choose_faces(obj, flaechen)
    job = getattr(obj.Proxy, "job", None)
    if job is not None:
        _endtiefe(obj, job)


def _gekippt(obj):
    """Kippt die Achse – angestellt oder weggekippt?"""
    return bool(getattr(obj, "Anstellen", False) or getattr(obj, "Wegkippen", False))


def _uses_stock(obj):
    """Does the path depend on the stock left by the operations before – through its rapid moves
    (vertical tool) or through the lead-in of the fine 5-axis path (schlicht_anlauf)? Below the
    rim it does too, but keeps its own key (MaterialDavor)."""
    if str(getattr(obj, "Richtung", "")) == hb.HINTERSCHNITT:
        return False
    return not _gekippt(obj) or float(getattr(obj, "BahnGrathoehe", 0.0) or 0.0) > 0


def unter_dem_rand(obj, an_, spirale=None):
    """Setzt die Richtung „hinterschnitt“ (an) oder „auto“ (aus, wenn sie es war) – mit
    `spirale` (nicht None) auch, ob es unter dem Rand als Spirale hinabgeht. Ohne eigene
    Transaktion."""
    if spirale is not None and "UnterRandSpirale" in obj.PropertiesList:
        obj.UnterRandSpirale = bool(spirale)
    if an_:
        obj.Richtung = hb.HINTERSCHNITT
    elif str(obj.Richtung) == hb.HINTERSCHNITT:
        obj.Richtung = "auto"


def vorschlichten(obj, bis):
    """Vorschlichten unter dem Rand bis z = `bis` hinauf (VORSCHLICHTEN_AB); None: ohne. Ohne
    eigene Transaktion."""
    if "Vorschlichten" not in obj.PropertiesList:
        return
    obj.Vorschlichten = bis is not None
    if bis is not None:
        obj.VorschlichtenBis = float(bis)


def bodenrunde(obj, an_):
    """Setzt „Zum Schluss eine Runde auf dem Teilboden“ (schlichten3d_bahn._bodenrunde). Ohne
    eigene Transaktion."""
    if "Bodenrunde" in obj.PropertiesList:
        obj.Bodenrunde = bool(an_)


def entbehrlich_moeglich(werkzeug):
    """Can stretches that other rings make up for be left out with this tool
    (schlichten3d_bahn._ohne_entbehrliches)? A ball cutter, and a kernel that knows how."""
    from . import kern
    from . import werkzeuge as wz

    return werkzeug is not None and werkzeug.art == wz.KUGELFRAESER and kern.kennt_entbehrlich()


def entbehrlich(obj, an_):
    """Sets „Doppelte Wege auslassen“ (schlichten3d_bahn._ohne_entbehrliches). Without its own
    transaction."""
    if "Entbehrlich" in obj.PropertiesList:
        obj.Entbehrlich = bool(an_)


def stelle_an(obj, anstellen, kippachse=None):
    """Setzt „Anstellen“ (der Kugelfräser angestellt, 5 Achsen simultan) – angestellt mit der
    Kippachse `kippachse` („X“, „Y“; None: wie sie ist). Ohne eigene Transaktion."""
    obj.Anstellen = bool(anstellen)
    if anstellen and kippachse in an.UM:
        obj.Kippachse = kippachse


def stelle_weg(obj, wegkippen):
    """Setzt „Wegkippen“ (5 Achsen simultan, wegkippen.py). Ohne eigene Transaktion."""
    obj.Wegkippen = bool(wegkippen)


def _vorgeschlagener_name(name):
    """Ist `name` einer, wie lege_an ihn vergibt („3D-Schlichten T3“, „Restschlichten T4“) –
    auch mit „ (2)“?"""
    return namen.nach_vorlage(name, tr("s3.name", werkzeug="\0")) or namen.nach_vorlage(
        name, tr("rs.name", werkzeug="\0")
    )


def ist_schlichten3d(op):
    """Ist `op` eine Operation dieses Moduls – „3D-Schlichten“ oder „Restschlichten“?"""
    return isinstance(getattr(op, "Proxy", None), Schlichten3D)


def ist_restschlichten(op):
    """Ist `op` „3D-Schlichten“ als „Restschlichten“ – mit dem Fräser davor?"""
    return ist_schlichten3d(op) and float(getattr(op, "DurchmesserDavor", 0.0) or 0.0) > 0
