# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die CAM-Operation „Rundum entgraten“ (Spezifikation W-003, Stufe V4d; W-006 S2).

Wie „Rundum schruppen“ (vierachs_operation) eine Operation mit Werkzeug-Controller und
Kühlmittel, ohne Höhen und Tiefen in Z. Beim Neuberechnen rechnet sie ihre Bahn aus Modell und
Stange des Jobs (vierachs_entgratbahn.entgraten): An den Außenkanten der gewählten Flächen –
wo sie mit einer anderen Fläche nach außen knicken, auch zum Rest des Teils – fährt der
Fasenfräser aus dem ToolBit des Controllers entlang (oder ein Kugelfräser als Kantenbruch),
die Rundachse dreht mit; er steht neben der Kante auf der freien Seite, seine Flanke bricht sie
(vierachs_entgratlage).

Modul- und Klassenname stehen in jeder gespeicherten Datei – sie bleiben. Der Modulname ist
zugleich ihre Art für „Schnittwerte in den Job“ (job_schnittwerte.operationsart): Einsatz
„Fasen“, sonst „Schlichten“ oder „Schruppen“ – und für die Kollisionsprüfung, die ihr erlaubt,
ins fertige Teil zu schneiden (kollision.INS_TEIL_ERLAUBT); der Abtrag lässt ihr die Fase
durchgehen (restmaterial). Kein Qt hier; die Anzeige ist die von „Rundum schruppen“
(gui_vierachs_operation).

Läuft ohne Oberfläche.
"""

import math

import FreeCAD
import Path
import Path.Op.Base as PathOp

from . import aufloesung as au
from . import namen, uhren
from . import reitstock as rs
from . import spindel as sp
from . import vierachs_bahn as vb
from . import vierachs_entgratbahn as ve
from . import vierachs_huelle as vh
from . import vierachs_operation as vo
from . import vierachs_schlichten as vs
from . import werkzeuge as wz
from .operation import Operation
from .sprache import tr

BREITE = ve.BREITE  # mm – die Fasenbreite, wenn nichts anderes gesagt ist
# Die Arten aus der Werkzeugverwaltung, mit denen der Assistent entgratet: der Fasenfräser,
# oder eine Kugel, die die Kante rund bricht.
# Der Radienfräser nur an den Rändern von Querbohrungen (vierachs_entgratbahn.rand_laeufe).
ARTEN = (
    wz.FASENFRAESER,
    wz.KUGELFRAESER,
    wz.LOLLIPOPFRAESER,
    wz.RADIENFRAESER,
    wz.SCHWALBENSCHWANZFRAESER,  # rückwärts: der innere Rand einer Querbohrung
    wz.ENTGRATER,  # Vor- und Rückwärtsentgrater: außen wie ein Fasenfräser, innen rückwärts
)


class RundumEntgraten(Operation):
    """Proxy der Operation „Rundum entgraten“."""

    updateDepths = vo.tiefen_der_stange  # ohne das Modell (am Geist 1,8 s je Tiefe)

    def opFeatures(self, obj):
        return PathOp.FeatureTool | PathOp.FeatureCoolant

    def initOperation(self, obj):
        self._eigenschaften(obj)
        obj.Rundachse = "C"
        obj.Stangenachse = FreeCAD.Vector(0, 0, 1)
        obj.Werkzeugrichtung = FreeCAD.Vector(1, 0, 0)
        obj.Drehsinn = 1
        obj.QuerAufNull = True
        obj.Breite = BREITE
        obj.Sicherheitsabstand = vb.SICHERHEIT
        obj.Ueberlauf = vb.ueberlauf_vorschlag(0.0)  # lege_an setzt ihn mit dem Fräser
        obj.AbstandFutter = vb.ABSTAND_FUTTER
        self._editormodi(obj)

    def opOnDocumentRestored(self, obj):
        self._eigenschaften(obj)
        self._editormodi(obj)

    @staticmethod
    def _eigenschaften(obj):
        """Legt die Eigenschaften an, die fehlen; gibt ihre Namen zurück."""
        au.eigenschaft(obj, vo.GRUPPE)  # die Auflösung: der Schritt auf der Kante (mm), T-009
        return vo.eigenschaften_anlegen(
            obj,
            vo.achs_eigenschaften()
            + (("App::PropertyLength", "Breite", tr("ve.eigenschaft.breite")),)
            + vo.abstand_eigenschaften()
            + vo.flaechen_eigenschaften()
            + (
                ("App::PropertyBool", "Querachse", tr("ve.eigenschaft.querachse")),
                ("App::PropertyLength", "Kantenradius", tr("ve.eigenschaft.kantenradius")),
                ("App::PropertyInteger", "Kanten", tr("ve.eigenschaft.kanten")),
                ("App::PropertyInteger", "Ausgelassen", tr("ve.eigenschaft.ausgelassen")),
            ),
        )

    @staticmethod
    def _editormodi(obj):
        for name in ("Kanten", "Ausgelassen"):
            obj.setEditorMode(name, 1)  # nur lesen: das Ergebnis
        if "Workplane" in obj.PropertiesList:  # Wochen-Build: die Bahn dreht selbst
            obj.setEditorMode("Workplane", 2)

    @uhren.atmend_rechnen
    def opExecute(self, obj):
        try:
            if not self.horizFeed or self.horizFeed <= 0:
                raise ValueError(tr("vo.fehler.vorschub"))
            bahn = rechne(obj, self.job, self.model)
        except ValueError as fehler:
            obj.Kanten = obj.Ausgelassen = 0
            FreeCAD.Console.PrintError(f"{obj.Label}: {fehler}\n")
            self.commandlist.append(Path.Command(f"({vo._ascii(str(fehler))})"))
            return
        obj.Kanten, obj.Ausgelassen = bahn.kanten, bahn.ausgelassen
        if bahn.ausgelassen:
            hinweis = tr("ve.ausgelassen", anzahl=bahn.ausgelassen)
            for grund in dict.fromkeys(satz for _kanten, satz in bahn.rand_aus):
                hinweis += " " + grund
            FreeCAD.Console.PrintWarning(f"{obj.Label}: {hinweis}\n")
        if bahn.fehlt > ve.FEHLT_AB:
            from .reichweite import weg_text

            hinweis = tr("ve.fehlt", laenge=weg_text(bahn.fehlt))
            FreeCAD.Console.PrintWarning(f"{obj.Label}: {hinweis}\n")
        if bahn.hinten_frei > 0:
            from .reichweite import weg_text

            hinweis = tr("vb.hinten_frei", laenge=weg_text(bahn.hinten_frei))
            FreeCAD.Console.PrintWarning(f"{obj.Label}: {hinweis}\n")
        self.commandlist.extend(vo.kommentar_vorn(obj))  # in geschwenkter Lage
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
                fraeser_radius=float(obj.OpToolDiameter) / 2,
            )
        )


def rechne(obj, job, modell):
    """Die Bahn (vierachs_entgratbahn.Entgratbahn) für die Operation `obj` im Job. ValueError
    mit einem Satz, wenn es nicht geht."""
    form = vs.form_des_controllers(obj.ToolController)
    if form is None:
        raise ValueError(tr("ve.fehler.form"))
    return bahn_fuer(
        job,
        modell,
        obj.Stangenachse,
        obj.Werkzeugrichtung,
        form,
        float(obj.Breite),
        vo.abstaende(obj),
        vo.halter_zum_futter(obj),
        vo.flaechen(obj),
        schritt=au.wert(obj, ve.SCHRITT),
        gleichlauf=sp.fuer_m3(True, obj.ToolController),
        querachse=bool(getattr(obj, "Querachse", False)),
        kantenradius=float(getattr(obj, "Kantenradius", 0.0) or 0.0),
        **hals_des_controllers(obj.ToolController),
    )


def hals_des_controllers(controller):
    """{"hals": Radius, "hals_laenge": mm, "rueck": …} des Werkzeugs im Controller – für die Ränder
    von Querbohrungen (vierachs_entgratbahn.rand_laeufe). Aus der Werkzeugverwaltung, wenn es dort
    steht (nur sie kennt Hals und den Kegel nach oben), sonst aus dem ToolBit."""
    try:
        from . import job_schnittwerte as js
        from . import werkzeuge as wz
        from .werkzeuge_aus_cam import vom_controller

        werkzeug = None
        try:
            werkzeug = js.werkzeug_von(controller, wz.Bibliothek.laden())
        except Exception:  # noqa: BLE001 – ohne Werkzeugverwaltung aus dem ToolBit
            werkzeug = None
        return hals_des_werkzeugs(werkzeug if werkzeug is not None else vom_controller(controller))
    except Exception:  # noqa: BLE001 – kein lesbares Werkzeug: ein Schaft wie die Kugel
        return {}


def hals_des_werkzeugs(werkzeug):
    """Wie hals_des_controllers, aus einem Werkzeug der Werkzeugverwaltung."""
    from . import werkzeuge as wz

    if werkzeug is None:
        return {}
    d = float(werkzeug.durchmesser or 0.0)
    hals = float(werkzeug.hals_d or 0.0) if wz.hat_feld(werkzeug, "hals_d") else 0.0
    lang = float(werkzeug.hals_laenge or 0.0) if wz.hat_feld(werkzeug, "hals_laenge") else 0.0
    if hals <= 0:
        hals = min(float(werkzeug.schaft or d), d) if d > 0 else 0.0
        lang = 0.0
    ergebnis = {"hals": hals / 2 if hals > 0 else None, "hals_laenge": lang}
    if werkzeug.art == wz.SCHWALBENSCHWANZFRAESER and d > 0:
        # Unten am breitesten, die Flanke unter `flankenwinkel` zur Stirn: je mm Höhe um
        # 1 ÷ tan(Flankenwinkel) schmaler – mit 45° ein Rückwärts-Fasenfräser.
        flanke = min(max(float(wz.wert(werkzeug, "flankenwinkel")), 1.0), 89.0)
        ergebnis["rueck"] = (
            d / 2,
            1.0 / math.tan(math.radians(flanke)),
            float(wz.mass(werkzeug, "schneidenlaenge")),
            0.0,
        )
    elif werkzeug.art == wz.ENTGRATER and d > 0:
        # Der Doppelkegel: der Kegel nach oben beginnt über dem unteren (so hoch ist der).
        from . import werkzeugform as wf

        _spitze, unten, oben, _hals, schraege = wf.entgrater(werkzeug)
        ergebnis["rueck"] = (d / 2, schraege, oben, unten)
    return ergebnis


def bahn_fuer(
    job,
    modell,
    laengs,
    radial,
    form,
    breite,
    abstaende,
    halter=0.0,
    flaechen=(),
    toleranz=ve.TOLERANZ,
    schritt=ve.SCHRITT,
    gleichlauf=True,
    querachse=False,
    hals=None,
    hals_laenge=0.0,
    kantenradius=0.0,
    rueck=None,
):
    """Die Bahn „Rundum entgraten“ für Modell und Stange des Jobs. Mit `querachse` (die Maschine
    hat ein Y) und einem Kugelfräser fährt sie die Ränder von Querbohrungen bei stehender
    Rundachse rundum – außen und, mit `hals` (Radius) und `hals_laenge` eines Lollipops, innen
    durch die Bohrung (vierachs_entgratbahn.bohrungsraender). `abstaende`: (Überlauf,
    Abstand zum Futter, Sicherheitsabstand); `halter`: so weit reicht der Halter seitlich über
    die Werkzeugachse (halter.seitlich); `flaechen`: die gewählten Flächen („Face3“ …; leer:
    alle) – entgratet werden ihre Außenkanten; `toleranz`: so fein wird das Teil vernetzt;
    `schritt`: so dicht liegen die Punkte auf einer Kante; `gleichlauf`: im Gleichlauf für M3
    (spindel.fuer_m3 mit dem Controller). ValueError mit einem Satz, wenn es nicht geht."""
    laengs, radius, a_vorne, a_futter = vs._stange(job, laengs)
    form_teil = vs._teil(modell)
    kanten = ve.kanten(form_teil, laengs, radial, flaechen, schritt)
    if not kanten:
        raise ValueError(tr("ve.fehler.keine_kanten"))
    raender = []
    if querachse and (rueck or ve.rand_art(form) is not None):
        raender, kanten = ve.bohrungsraender(form_teil, laengs, radial, kanten)
        if ve.rand_art(form) == "radien" or (rueck and ve.rand_art(form) != "fase"):
            kanten = []  # der Radienfräser fährt nur die Ränder der Bohrungen
    ueberlauf, abstand_futter, sicherheit = abstaende
    werte = ve.Entgratwerte(
        raender=tuple(raender),
        querachse=querachse,
        hals=hals,
        hals_laenge=hals_laenge,
        radius=kantenradius,
        rueck=rueck,
        form=form,
        stange_radius=radius,
        breite=breite,
        a_stange_vorne=a_vorne,
        a_futter=a_futter,
        sicherheit=sicherheit,
        ueberlauf=ueberlauf,
        abstand_futter=abstand_futter,
        halter=halter,
        gleichlauf=gleichlauf,
    )
    netz = rs.mit_schutz(vh.vernetze(form_teil, toleranz), job, laengs, abstand_futter)
    return ve.entgraten(netz, laengs, radial, werte, kanten)


def vorschau(job, modell, laengs, radial, form, breite, abstaende, halter=0.0, flaechen=(), **rand):
    """Die Bahn grob – für Kanten, Zeit und ob es geht, im Assistenten, bevor es die Operation
    gibt: gröber vernetzt, weniger Punkte je Kante. ValueError wie bahn_fuer()."""
    return bahn_fuer(
        job,
        modell,
        laengs,
        radial,
        form,
        breite,
        abstaende,
        halter,
        flaechen,
        ve.VORSCHAU_TOLERANZ,
        ve.VORSCHAU_SCHRITT,
        **rand,  # querachse, hals, hals_laenge: die Ränder von Querbohrungen
    )


def kann_entgraten(werkzeug):
    """Taugt der Fräser aus der Werkzeugverwaltung zum Entgraten – ein Fasenfräser, oder ein
    Kugelfräser als Kantenbruch?"""
    return werkzeug.art in ARTEN and werkzeug.durchmesser > 0


def lege_an(
    job,
    tc,
    achse,
    breite=BREITE,
    quer_auf_null=True,
    name=None,
    abstaende=None,
    halter=0.0,
    flaechen=(),
    raster=0.0,
    querachse=False,
    kantenradius=0.0,
):
    """Legt „Rundum entgraten“ im Job an – ohne eigene Transaktion, die hält der Aufrufer (der
    Assistent). `achse`: vierachs_achsen.Stangenachse; `abstaende`: (Überlauf, Abstand zum
    Futter, Sicherheitsabstand) – ohne: die Vorschläge; `halter`: so weit reicht der Halter
    seitlich über die Werkzeugachse (halter.seitlich); `flaechen`: die gewählten Flächen
    („Face3“ …); `raster`: die Auflösung (aufloesung.py, 0: der Vorschlag). Gibt die Operation
    zurück. Angelegt wie „Rundum schruppen“ (vierachs_operation.lege_an), mit
    DoNotSetDefaultValues."""
    dokument = job.Document
    obj = dokument.addObject("Path::FeaturePython", "RundumEntgraten")
    obj.addProperty("App::PropertyBool", "DoNotSetDefaultValues", "Path")
    obj.DoNotSetDefaultValues = True
    proxy = RundumEntgraten(obj, "RundumEntgraten", job)
    obj.removeProperty("DoNotSetDefaultValues")
    obj.Proxy = proxy
    job.Proxy.addOperation(obj)
    obj.Active = True
    obj.ToolController = tc
    obj.OpToolDiameter = tc.Tool.Diameter
    obj.CoolantMode = job.SetupSheet.CoolantMode
    obj.StartDepth = 1.0
    vo.setze_achse(obj, achse, quer_auf_null)
    obj.Breite = breite
    radius = float(tc.Tool.Diameter) / 2
    obj.Ueberlauf, obj.AbstandFutter, obj.Sicherheitsabstand = (
        abstaende or vo.vorgeschlagene_abstaende(radius, job)
    )
    obj.HalterZumFutter = halter
    obj.Flaechen = list(flaechen)
    obj.Querachse = bool(querachse)  # mit Y: die Ränder von Querbohrungen rundum
    obj.Kantenradius = float(kantenradius or 0.0)
    au.setze(obj, raster)
    obj.Label = namen.eindeutig(
        obj.Document, name or tr("ve.name", werkzeug=f"T{tc.ToolNumber}"), obj
    )
    if FreeCAD.GuiUp:
        from . import gui_vierachs_operation

        gui_vierachs_operation.Ansicht(obj.ViewObject)
    return obj


def aendere(
    obj,
    tc,
    breite,
    abstaende=None,
    halter=None,
    flaechen=None,
    raster=None,
    querachse=None,
    kantenradius=None,
):
    """Gibt der Operation einen (anderen) Werkzeug-Controller und eine neue Fasenbreite – ohne
    eigene Transaktion; `abstaende`, `halter`, `flaechen` und `raster` wie bei lege_an, ohne
    bleiben sie. Der Name folgt dem Werkzeug, solange es der vorgeschlagene ist."""
    if _vorgeschlagener_name(obj.Label):
        obj.Label = namen.eindeutig(obj.Document, tr("ve.name", werkzeug=f"T{tc.ToolNumber}"), obj)
    obj.ToolController = tc
    obj.OpToolDiameter = tc.Tool.Diameter
    obj.Breite = breite
    if abstaende is not None:
        obj.Ueberlauf, obj.AbstandFutter, obj.Sicherheitsabstand = abstaende
    if halter is not None:
        obj.HalterZumFutter = halter
    if flaechen is not None and list(flaechen) != list(obj.Flaechen):
        obj.Flaechen = list(flaechen)
    if raster is not None:
        au.setze(obj, raster)
    if querachse is not None and "Querachse" in obj.PropertiesList:
        obj.Querachse = bool(querachse)
    if kantenradius is not None and "Kantenradius" in obj.PropertiesList:
        obj.Kantenradius = float(kantenradius)


def _vorgeschlagener_name(name):
    """Ist `name` einer, wie lege_an ihn vergibt („Rundum entgraten T3“) – auch mit „ (2)“ dahinter?"""
    return namen.nach_vorlage(name, tr("ve.name", werkzeug="\0"))


def ist_entgraten(op):
    """Ist `op` eine Operation dieses Moduls – „Rundum entgraten“?"""
    return isinstance(getattr(op, "Proxy", None), RundumEntgraten)
