# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die CAM-Operation „Plan indexiert“ (Spezifikation W-003, Stufe V4c; W-006 S2).

Wie „Rundum schruppen“ (vierachs_operation) eine Operation mit Werkzeug-Controller und
Kühlmittel, ohne Höhen und Tiefen in Z. Beim Neuberechnen rechnet sie ihre Bahn aus Modell und
Stange des Jobs (vierachs_planbahn.planen): Je gewählter ebener Fläche längs der Stange steht
die Rundachse so, dass die Fläche zum Werkzeug schaut, und der Fräser mit ebener Stirn –
gelesen aus dem ToolBit des Controllers – fährt Zeilen längs der Achse, quer versetzt mit der
Achse quer zur Stange (bei C das Y), in Lagen bis auf die Fläche plus Aufmaß. Was die „Rundum
schruppen“ des Jobs stehen ließen, rechnet sie mit: Die Lagen beginnen dort, wo noch Material
steht.

Mit einem Bohrer am Controller (P-2026-10-02-08) bohrt sie die gewählten Querbohrungen radial
(vierachs_planbahn.gebohrt_punkte) und heißt „Radial bohren T2“; ebene Flächen fräst nur ein
Fräser.

Modul- und Klassenname stehen in jeder gespeicherten Datei – sie bleiben. Der Modulname ist
zugleich ihre Art für „Schnittwerte in den Job“ (job_schnittwerte.operationsart): Einsatz
„Planen“, sonst „Schruppen“ oder „Schlichten“. Kein Qt hier; die Anzeige ist die von „Rundum
schruppen“ (gui_vierachs_operation).

Läuft ohne Oberfläche.
"""

import FreeCAD
import Path
import Path.Op.Base as PathOp

from . import aufloesung as au
from . import namen, uhren
from . import reitstock as rs
from . import spindel as sp
from . import vierachs_bahn as vb
from . import vierachs_operation as vo
from . import vierachs_planbahn as vp
from . import vierachs_schlichten as vs
from .operation import Operation
from .sprache import tr

AUFMASS = 0.0  # mm – Plan indexiert macht die Fläche fertig
ZEILENABSTAND_ANTEIL = 0.6  # ohne ae im Einsatz: so viel vom ebenen Teil der Stirn (Durchmesser)
# Die Werte der Eigenschaft „Weg“ (Aufzählung, bleibt in jeder Datei) und der Weg der Bahn dazu
# (vierachs_planbahn.WEG_…, P-2026-10-12-146). Ältere Dateien ohne sie: die Zeilen.
WEG_WERTE = {
    "Zeilen": vp.WEG_ZEILEN,
    "Stiche im Gleichlauf": vp.WEG_STICHE_GLEICHLAUF,
    "Stiche im Gegenlauf": vp.WEG_STICHE_GEGENLAUF,
}


class PlanIndexiert(Operation):
    """Proxy der Operation „Plan indexiert“."""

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
        obj.Zustellung = vo.ZUSTELLUNG
        obj.Zeilenabstand = 4.0
        obj.Aufmass = AUFMASS
        obj.Sicherheitsabstand = vb.SICHERHEIT
        obj.Ueberlauf = vb.ueberlauf_vorschlag(0.0)  # lege_an setzt ihn mit dem Fräser
        obj.AbstandFutter = vb.ABSTAND_FUTTER
        obj.Eintauchwinkel = vb.EINTAUCHWINKEL
        self._editormodi(obj)

    def opOnDocumentRestored(self, obj):
        self._eigenschaften(obj)
        self._editormodi(obj)

    @staticmethod
    def _eigenschaften(obj):
        """Legt die Eigenschaften an, die fehlen; gibt ihre Namen zurück. Der Weg (seit
        P-2026-10-12-146) kommt in älteren Operationen mit den Zeilen dazu."""
        au.eigenschaft(obj, vo.GRUPPE)  # die Auflösung: so fein wird das Teil vernetzt (mm), T-009
        neu = vo.eigenschaften_anlegen(
            obj,
            vo.achs_eigenschaften()
            + (
                ("App::PropertyLength", "Zustellung", tr("vp.eigenschaft.zustellung")),
                ("App::PropertyLength", "Zeilenabstand", tr("vp.eigenschaft.zeilenabstand")),
                ("App::PropertyLength", "Aufmass", tr("vp.eigenschaft.aufmass")),
                ("App::PropertyInteger", "Leerfahrten", tr("vp.eigenschaft.leerfahrten")),
            )
            + vo.abstand_eigenschaften()
            + vo.flaechen_eigenschaften()
            + (
                ("App::PropertyAngle", "Eintauchwinkel", tr("vo.eigenschaft.eintauchwinkel")),
                ("App::PropertyBool", "NurGleichlauf", tr("pf.eigenschaft.nur_gleichlauf")),
                ("App::PropertyEnumeration", "Weg", tr("vp.eigenschaft.weg")),
                ("App::PropertyBool", "Schaft", tr("vp.eigenschaft.schaft")),
                ("App::PropertyBool", "Stirnseite", tr("vp.eigenschaft.stirnseite")),
                ("App::PropertyInteger", "Ebenen", tr("vp.eigenschaft.ebenen")),
                ("App::PropertyInteger", "Lagen", tr("vp.eigenschaft.lagen")),
                ("App::PropertyInteger", "Zeilen", tr("vp.eigenschaft.zeilen")),
                ("App::PropertyInteger", "Huebe", tr("vp.eigenschaft.huebe")),
            ),
        )
        if "Weg" in neu:
            obj.Weg = list(WEG_WERTE)  # die Werte der Aufzählung; gewählt ist der erste
        return neu

    @staticmethod
    def _editormodi(obj):
        for name in ("Ebenen", "Lagen", "Zeilen", "Huebe"):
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
            obj.Ebenen = obj.Lagen = obj.Zeilen = obj.Huebe = 0
            FreeCAD.Console.PrintError(f"{obj.Label}: {fehler}\n")
            self.commandlist.append(Path.Command(f"({vo._ascii(str(fehler))})"))
            return
        obj.Ebenen, obj.Lagen, obj.Zeilen = bahn.flaechen, bahn.lagen, bahn.zeilen
        obj.Huebe = bahn.huebe
        if bahn.hinten_frei > 0:
            from .reichweite import weg_text

            hinweis = tr("vb.hinten_frei", laenge=weg_text(bahn.hinten_frei))
            FreeCAD.Console.PrintWarning(f"{obj.Label}: {hinweis}\n")
        zeilen = weg_der_operation(obj) == vp.WEG_ZEILEN
        ecken = ecken_text(bahn, zeilen and bool(getattr(obj, "NurGleichlauf", False)))
        if ecken:
            FreeCAD.Console.PrintWarning(f"{obj.Label}: {ecken}\n")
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


def ecken_text(bahn, nur_gleichlauf=False):
    """What is left standing, as sentences: the faces the cutter does not fit on, by name
    (vierachs_planbahn._steht_noch), and in the corners of a face at a wall with the number
    (_an_der_wand, VR-08) – "" when nothing is."""
    from .reichweite import weg_text

    saetze = []
    stehen = getattr(bahn, "stehen", ())
    if stehen:
        saetze.append(tr("vp.stehen", flaechen=", ".join(stehen)))
    rest = getattr(bahn, "ecken_rest", 0.0)
    if rest > 0:
        hoch = weg_text(rest)
        saetze.append(
            tr("vp.ecken_gleichlauf", rest=hoch) if nur_gleichlauf else tr("vp.ecken", rest=hoch)
        )
    return " ".join(saetze)


def rechne(obj, job, modell):
    """Die Bahn (vierachs_planbahn.Planbahn) für die Operation `obj` im Job – nach den „Rundum
    schruppen“ des Jobs. ValueError mit einem Satz, wenn es nicht geht."""
    bohrer = bohrer_des_controllers(obj.ToolController)
    form = form_des_bohrers(bohrer) if bohrer else vs.form_des_controllers(obj.ToolController)
    if form is None:
        raise ValueError(tr("vp.fehler.form"))
    return bahn_fuer(
        job,
        modell,
        obj.Stangenachse,
        obj.Werkzeugrichtung,
        form,
        float(obj.Zustellung),
        float(obj.Zeilenabstand),
        float(obj.Aufmass),
        vo.abstaende(obj),
        vs.schruppbahnen(job, modell),
        vo.halter_zum_futter(obj),
        vo.flaechen(obj),
        float(obj.Eintauchwinkel),
        toleranz=au.wert(obj, vp.TOLERANZ),
        bohrer=bohrer,
        gleichlauf=sp.fuer_m3(True, obj.ToolController),
        nur_gleichlauf=bool(getattr(obj, "NurGleichlauf", False)),
        schaft=bool(getattr(obj, "Schaft", False)),
        schneide=reicht_hinab(obj.ToolController, float(obj.Zustellung)),
        weg=weg_der_operation(obj),
        stirnseite=bool(getattr(obj, "Stirnseite", False)),
        leerfahrten=int(getattr(obj, "Leerfahrten", 0) or 0),
    )


def weg_wert(weg):
    """Der Wert der Eigenschaft „Weg“ zu einem Weg der Bahn (vierachs_planbahn.WEG_…)."""
    for wert, bahn_weg in WEG_WERTE.items():
        if bahn_weg == weg:
            return wert
    return next(iter(WEG_WERTE))


def weg_der_operation(obj):
    """Der Weg der Bahn (vierachs_planbahn.WEG_…) aus der Eigenschaft „Weg“ – ohne: Zeilen."""
    return WEG_WERTE.get(getattr(obj, "Weg", None), vp.WEG_ZEILEN)


def schneidenlaenge(tc):
    """Die Schneidenlänge des Werkzeugs im Controller (mm) – 0, wenn das ToolBit keine hat."""
    return _mass(tc, "CuttingEdgeHeight")


def reicht(schneide, hals, zustellung):
    """So tief darf die Spitze für die Seiten mit dem Schaft (vierachs_planbahn.mit_dem_schaft)
    unter die Stange (mm): Schneide und Hals – die Auskragung N der Werkzeugverwaltung –, denn die
    Lagen darüber hat die Schneide schon fertig, bevor die Spitze tiefer geht, am Hals ist Platz,
    nur der Schaft darüber darf nicht an die Fläche. Geht die Zustellung über die Schneide hinaus,
    bliebe zwischen zwei Lagen ein Band stehen: dann nur die Schneide. 0 ohne Schneidenlänge."""
    if schneide <= 0:
        return 0.0
    if zustellung > schneide + 1e-9:
        return float(schneide)
    return float(schneide) + max(float(hals), 0.0)


def reicht_hinab(tc, zustellung):
    """reicht() für das Werkzeug im Controller (ToolBit: CuttingEdgeHeight, NeckHeight)."""
    return reicht(_mass(tc, "CuttingEdgeHeight"), _mass(tc, "NeckHeight"), zustellung)


def reicht_werkzeug(werkzeug, zustellung):
    """reicht() für ein Werkzeug der Werkzeugverwaltung (werkzeuge.Werkzeug)."""
    return reicht(
        float(getattr(werkzeug, "schneidenlaenge", 0.0) or 0.0),
        float(getattr(werkzeug, "hals_laenge", 0.0) or 0.0),
        zustellung,
    )


def _mass(tc, name):
    wert = getattr(getattr(tc, "Tool", None), name, None)
    try:
        return max(0.0, float(getattr(wert, "Value", wert) or 0.0))
    except (TypeError, ValueError):
        return 0.0


def bohrer_von(werkzeug):
    """(Durchmesser, Spitzenwinkel) eines Bohrers aus der Werkzeugverwaltung – None bei jedem
    anderen Werkzeug: Mit ihm bohrt „Plan indexiert“ die Querbohrungen radial."""
    from . import bohren as bh
    from . import werkzeuge as wz

    if werkzeug is None or werkzeug.art != wz.BOHRER or werkzeug.durchmesser <= 0:
        return None
    winkel = wz.wert(werkzeug, "spitzenwinkel") or bh.SPITZENWINKEL
    return float(werkzeug.durchmesser), float(winkel)


def bohrer_des_controllers(tc):
    """bohrer_von() für das Werkzeug eines Werkzeug-Controllers (aus seinem ToolBit)."""
    from .werkzeuge_aus_cam import vom_controller

    try:
        return bohrer_von(vom_controller(tc))
    except AttributeError:  # kein ToolBit, wie CAM es anlegt
        return None


def form_des_bohrers(bohrer):
    """Die Form des Bohrers (fraeserform): ein Kegel mit seinem Spitzenwinkel bis zum Ø."""
    from . import bohren as bh
    from . import fraeserform as ff

    durchmesser, winkel = bohrer
    return ff.kegel(0.0, durchmesser / 2, bh.spitze(durchmesser, winkel))


def bahn_fuer(
    job,
    modell,
    laengs,
    radial,
    form,
    zustellung,
    zeilenabstand,
    aufmass,
    abstaende,
    schruppen=(),
    halter=0.0,
    flaechen=(),
    eintauchwinkel=vb.EINTAUCHWINKEL,
    toleranz=vp.TOLERANZ,
    bohrer=None,
    gleichlauf=True,
    nur_gleichlauf=False,
    zur_achse=True,
    schaft=False,
    schneide=0.0,
    weg=vp.WEG_ZEILEN,
    stirnseite=False,
    leerfahrten=0,
):
    """Die Bahn „Plan indexiert“ für Modell und Stange des Jobs. `abstaende`: (Überlauf,
    Abstand zum Futter, Sicherheitsabstand); `schruppen`: [(Bahn, Fräserradius, Aufmaß)] der
    Schruppbahnen davor (vierachs_schlichten.schruppbahnen()) – die Lagen beginnen auf dem Rest;
    `halter`: so weit reicht der Halter seitlich über die Werkzeugachse (halter.seitlich);
    `flaechen`: die gewählten Flächen („Face3“ …) – gefräst werden die ebenen längs der Stange
    darunter; `toleranz`: so fein wird das Teil vernetzt; `bohrer`: (Durchmesser,
    Spitzenwinkel) – die Querbohrungen radial bohren (bohrer_von()), ebene Flächen nicht;
    `gleichlauf`: im Gleichlauf für M3 (spindel.fuer_m3 mit dem Controller); `nur_gleichlauf`:
    die Zeilen jede im Gleichlauf, dazwischen abheben (sonst hin und her); `zur_achse`: auch
    ebene Flächen, die zur Achse schauen, wenn der Weg dorthin frei ist (vierachs_planbahn.ebenen);
    `schaft`: die Seiten mit dem Schaft, soweit der Fräser hinunterreicht (`schneide`, mm:
    Schneide und Hals, reicht_hinab)
    (vierachs_planbahn.mit_dem_schaft), die anderen mit der Stirn; `weg`: über den ebenen Flächen
    Zeilen oder Stiche von der offenen Seite (vierachs_planbahn.WEG_…); `stirnseite`: die
    Stirnseite hinten an einer Ebene mit dem Umfang, die Ebene mit der Stirn, in einer Stellung
    (vierachs_stirnkombi). ValueError mit einem Satz, wenn es nicht geht."""
    laengs, radius, a_vorne, a_futter = vs._stange(job, laengs)
    form_teil = vs._teil(modell)
    ebenen = [] if bohrer else vp.ebenen(form_teil, laengs, radial, flaechen, zur_achse=zur_achse)
    bohrungen = vp.bohrungen(form_teil, laengs, radial, flaechen)
    mantelnuten = [] if bohrer else vp.mantelnuten(form_teil, laengs, radial, flaechen)
    if bohrer and not bohrungen:
        raise ValueError(tr("vp.fehler.keine_bohrung"))
    if not ebenen and not bohrungen and not mantelnuten:
        raise ValueError(tr("vp.fehler.keine_ebene"))
    ueberlauf, abstand_futter, sicherheit = abstaende
    werte = vp.Planwerte(
        form=form,
        stange_radius=radius,
        zustellung=zustellung,
        zeilenabstand=zeilenabstand,
        aufmass=aufmass,
        a_stange_vorne=a_vorne,
        a_futter=a_futter,
        sicherheit=sicherheit,
        ueberlauf=ueberlauf,
        abstand_futter=abstand_futter,
        halter=halter,
        eintauchwinkel=eintauchwinkel,
        rest=vs.rest_nach(schruppen, radius, a_futter, a_vorne) if schruppen else None,
        bohrer=bohrer,
        gleichlauf=gleichlauf,
        nur_gleichlauf=nur_gleichlauf,
        weg=weg,
        stirnseite=bool(stirnseite) and not bohrer,
        leerfahrten=max(int(leerfahrten or 0), 0),
    )
    netz = vp.netz_ohne(form_teil, [e.name for e in ebenen], toleranz)
    # Mit Reitstock: Zapfen und Spitze dazu – das Teil vorn gemessen am ganzen Netz (dem hier
    # fehlen die zu fräsenden Flächen; eine vorn offene Fläche sähe aus wie ein Loch).
    ganz = vp.netz_ohne(form_teil, [], toleranz) if rs.hat_schutz(job) else None
    netz = rs.mit_schutz(netz, job, laengs, abstand_futter, ganz=ganz)
    nuten = vp.nuten(form_teil, laengs, radial, ebenen)
    if schaft:
        mit_schaft = [
            vp.mit_dem_schaft(
                form_teil, e, laengs, radial, radius, form.radius, aufmass, schneide, netz.toleranz
            )
            for e in ebenen
        ]
        ebenen = [s or e for s, e in zip(mit_schaft, ebenen, strict=True)]
        nuten = {n: v for n, v in nuten.items() if n not in {s.name for s in mit_schaft if s}}
    return vp.planen(
        netz,
        laengs,
        radial,
        werte,
        ebenen,
        nuten_=nuten,
        bohrungen_=bohrungen,
        mantelnuten_=mantelnuten,
        form_teil=form_teil,
    )


def vorschau(
    job,
    modell,
    laengs,
    radial,
    form,
    zustellung,
    zeilenabstand,
    aufmass,
    abstaende,
    halter=0.0,
    flaechen=(),
    eintauchwinkel=vb.EINTAUCHWINKEL,
    bohrer=None,
    nur_gleichlauf=False,
    schaft=False,
    schneide=0.0,
    schruppen=(),
    weg=vp.WEG_ZEILEN,
    stirnseite=False,
    leerfahrten=0,
):
    """Die Bahn grob – für Lagen, Zeilen, Zeit und ob es geht, im Assistenten, bevor es die
    Operationen gibt: gröber vernetzt, vom Rest nach den Schruppbahnen `schruppen` aus ([(Bahn,
    Fräser, Aufmaß)] wie schlichten.schruppbahnen; leer: von der Stange). ValueError wie
    bahn_fuer()."""
    return bahn_fuer(
        job,
        modell,
        laengs,
        radial,
        form,
        zustellung,
        zeilenabstand,
        aufmass,
        abstaende,
        schruppen,
        halter,
        flaechen,
        eintauchwinkel,
        vp.VORSCHAU_TOLERANZ,
        bohrer,
        nur_gleichlauf=nur_gleichlauf,
        schaft=schaft,
        schneide=schneide,
        weg=weg,
        stirnseite=stirnseite,
        leerfahrten=leerfahrten,
    )


def zeilenabstand_vorschlag(werkzeug, einsatz, form=None):
    """Der Zeilenabstand, wenn nichts anderes gesagt ist: ae des Einsatzes aus der
    Werkzeugtabelle, sonst ZEILENABSTAND_ANTEIL vom ebenen Teil der Stirn (`form`,
    fraeserform.Form) bzw. vom Durchmesser – nie mehr als die ebene Stirn breit ist."""
    breit = 2 * vp.ebener_radius(form) if form is not None else werkzeug.durchmesser
    if breit <= 0:
        breit = werkzeug.durchmesser
    if einsatz is not None and 0 < einsatz.ae <= breit:
        return einsatz.ae
    return ZEILENABSTAND_ANTEIL * breit


def lege_an(
    job,
    tc,
    achse,
    zustellung,
    zeilenabstand,
    aufmass=AUFMASS,
    quer_auf_null=True,
    name=None,
    abstaende=None,
    halter=0.0,
    flaechen=(),
    eintauchwinkel=None,
    nur_gleichlauf=False,
    raster=0.0,
    schaft=False,
    weg=vp.WEG_ZEILEN,
    stirnseite=False,
    leerfahrten=0,
):
    """Legt „Plan indexiert“ im Job an – ohne eigene Transaktion, die hält der Aufrufer (der
    Assistent). `achse`: vierachs_achsen.Stangenachse; `abstaende`: (Überlauf, Abstand zum
    Futter, Sicherheitsabstand) – ohne: die Vorschläge; `halter`: so weit reicht der Halter
    seitlich über die Werkzeugachse (halter.seitlich); `flaechen`: die gewählten Flächen
    („Face3“ …); `eintauchwinkel`: Grad, ohne der Vorschlag; `raster`: die Auflösung
    (aufloesung.py, 0: der Vorschlag). Gibt die Operation zurück.
    Angelegt wie „Rundum schruppen“ (vierachs_operation.lege_an), mit DoNotSetDefaultValues."""
    dokument = job.Document
    obj = dokument.addObject("Path::FeaturePython", "PlanIndexiert")
    obj.addProperty("App::PropertyBool", "DoNotSetDefaultValues", "Path")
    obj.DoNotSetDefaultValues = True
    proxy = PlanIndexiert(obj, "PlanIndexiert", job)
    obj.removeProperty("DoNotSetDefaultValues")
    obj.Proxy = proxy
    job.Proxy.addOperation(obj)
    obj.Active = True
    obj.ToolController = tc
    obj.OpToolDiameter = tc.Tool.Diameter
    obj.CoolantMode = job.SetupSheet.CoolantMode
    obj.StartDepth = 1.0
    vo.setze_achse(obj, achse, quer_auf_null)
    obj.Zustellung = zustellung
    obj.Zeilenabstand = zeilenabstand
    obj.Aufmass = aufmass
    au.setze(obj, raster)
    radius = float(tc.Tool.Diameter) / 2
    obj.Ueberlauf, obj.AbstandFutter, obj.Sicherheitsabstand = (
        abstaende or vo.vorgeschlagene_abstaende(radius, job)
    )
    obj.HalterZumFutter = halter
    obj.Flaechen = list(flaechen)
    if eintauchwinkel:
        obj.Eintauchwinkel = eintauchwinkel
    obj.NurGleichlauf = bool(nur_gleichlauf)
    obj.Weg = weg_wert(weg)
    obj.Schaft = bool(schaft)
    obj.Stirnseite = bool(stirnseite)
    obj.Leerfahrten = max(int(leerfahrten or 0), 0)
    obj.Label = namen.eindeutig(obj.Document, name or _name(tc), obj)
    if FreeCAD.GuiUp:
        from . import gui_vierachs_operation

        gui_vierachs_operation.Ansicht(obj.ViewObject)
    return obj


def aendere(
    obj,
    tc,
    zustellung,
    zeilenabstand,
    aufmass,
    abstaende=None,
    halter=None,
    flaechen=None,
    eintauchwinkel=None,
    nur_gleichlauf=None,
    raster=None,
    schaft=None,
    weg=None,
    stirnseite=None,
    leerfahrten=None,
):
    """Gibt der Operation einen (anderen) Werkzeug-Controller und neue Werte – ohne eigene
    Transaktion; `abstaende`, `halter`, `flaechen`, `eintauchwinkel`, `nur_gleichlauf` und
    `raster` wie bei lege_an, ohne bleiben sie. Der Name folgt dem Werkzeug, solange es der vorgeschlagene ist.
    """
    if _vorgeschlagener_name(obj.Label):
        obj.Label = namen.eindeutig(obj.Document, _name(tc), obj)
    obj.ToolController = tc
    obj.OpToolDiameter = tc.Tool.Diameter
    obj.Zustellung = zustellung
    obj.Zeilenabstand = zeilenabstand
    obj.Aufmass = aufmass
    if abstaende is not None:
        obj.Ueberlauf, obj.AbstandFutter, obj.Sicherheitsabstand = abstaende
    if halter is not None:
        obj.HalterZumFutter = halter
    if flaechen is not None and list(flaechen) != list(obj.Flaechen):
        obj.Flaechen = list(flaechen)
    if eintauchwinkel:
        obj.Eintauchwinkel = eintauchwinkel
    if nur_gleichlauf is not None:
        obj.NurGleichlauf = bool(nur_gleichlauf)
    if raster is not None:
        au.setze(obj, raster)
    if schaft is not None and bool(schaft) != bool(getattr(obj, "Schaft", False)):
        obj.Schaft = bool(schaft)
    if weg is not None and weg != weg_der_operation(obj):
        obj.Weg = weg_wert(weg)
    if leerfahrten is not None and int(leerfahrten) != int(getattr(obj, "Leerfahrten", 0) or 0):
        obj.Leerfahrten = max(int(leerfahrten), 0)
    if stirnseite is not None and bool(stirnseite) != bool(getattr(obj, "Stirnseite", False)):
        obj.Stirnseite = bool(stirnseite)


def _name(tc):
    """Der vorgeschlagene Name: „Plan indexiert T1“ – mit einem Bohrer „Radial bohren T2“."""
    if bohrer_des_controllers(tc):
        return tr("vp.name_bohren", werkzeug=f"T{tc.ToolNumber}")
    return tr("vp.name", werkzeug=f"T{tc.ToolNumber}")


def _vorgeschlagener_name(name):
    """Ist `name` einer, wie lege_an ihn vergibt („Plan indexiert T1“, „Radial bohren T2“) –
    auch mit „ (2)“ dahinter?"""
    return namen.nach_vorlage(name, tr("vp.name", werkzeug="\0")) or namen.nach_vorlage(
        name, tr("vp.name_bohren", werkzeug="\0")
    )


def ist_plan(op):
    """Ist `op` eine Operation dieses Moduls – „Plan indexiert“?"""
    return isinstance(getattr(op, "Proxy", None), PlanIndexiert)
