# SPDX-License-Identifier: LGPL-2.1-or-later
"""Reicht der Verfahrweg? Die Bahn eines CAM-Jobs auf der Maschine (W-001, Stufe 4a).

Für jeden Punkt der Bahn die Stellungen der Achsen, bei denen die
Werkzeugspitze gegenüber dem Werkstück auf dem Punkt steht – gehalten gegen
die Grenzen der Gelenke (spezifikation_simulation.md, Abschnitte 3 und 4):

1. Die Drehachsen stehen, wie die Bahn sagt: A, B und C über ihren Namen im
   Programm (C1 → C), ohne Angabe auf 0. Am Revolver steht der Platz des
   Werkzeugs in Arbeitsstellung; Spindeln bleiben, wie sie stehen.
2. Dann hängt der Abstand zwischen Spitze und Punkt linear an den Wegen der
   Linearachsen. Einmal gelöst, gilt für alle Punkte mit derselben Stellung
   der Drehachsen:  Stellungen = s0 + S · Punkt.

Gerechnet wird wie in verfahren.py – die Lage eines Glieds ist das Produkt
der Achsbewegungen vom Bett nach außen –, aber ohne Bauteile zu bewegen. Die
schräge Achse braucht nichts Eigenes: Die Lösung rechnet mit den echten
Richtungen der Schlitten und liefert deshalb gleich ihre Stellungen.

Koordinaten:
- Der Job: Die Bahn ist `op.Path`, so, wie der Postprozessor sie liest (ohne
  die Lage der Operation). Ihr Koordinatensystem ist das LCS der
  Werkstückaufnahme, verschoben um den Nullpunkt des Jobs.
- Das Werkzeug: Die Spitze liegt um die Werkzeuglänge gegen die Z-Achse der
  Werkzeugaufnahme versetzt – deren Z zeigt von der Spitze zur Aufnahme.

Läuft ohne Oberfläche.
"""

import contextlib
import itertools
import json
import math
from dataclasses import dataclass, field

import FreeCAD
import numpy as np

from . import PARAMETER_PFAD, einheiten, maschinenspeicher, uhren
from . import bestueckung as bs
from . import halter as hl
from . import job_schnittwerte as js
from . import maschine as m
from . import messstopp as ms
from . import verfahren as vf
from . import vierachs_rohteil as vr
from . import werkzeuge as wz
from .job_operationen import operationen_von
from .kette import LINEAR
from .sprache import tr
from .werkstoffe import mit_dezimalzeichen

# Weiter als so (mm) darf die Spitze nicht neben dem Punkt stehen – sonst
# kommen die Linearachsen nicht dorthin (Drehmaschine ohne Y).
UNERREICHBAR_AB = 0.001
# So fein (Grad) wird ein Satz geteilt, in dem sich eine Rundachse dreht.
DREH_SCHRITT = 1.0
RUNDACHSEN = ("A", "B", "C")
# So weit (Kosinus) darf die Werkzeugaufnahme von Z des Jobs abweichen, sonst steht sie quer –
# etwa 25°: ein schräg angestellter Kopf zählt noch, ein radialer Platz nicht.
QUER = 0.9
BOHRZYKLEN = {"G73", "G74", "G76", "G81", "G82", "G83", "G84", "G85", "G86", "G87", "G88", "G89"}
GEWINDEZYKLEN = ("G84", "G74")  # Gewindebohren rechts, links
HERAUS_IM_VORSCHUB = ("G84", "G74", "G85", "G89")
# Befehle ohne Bewegung – Ebene, Maßsystem, Korrekturen, Nullpunkte, Modi: Die Prüfung
# übergeht sie ohne Hinweis.
OHNE_BEWEGUNG = {
    f"G{n}"
    for n in (4, 17, 18, 19, 20, 21, 40, 41, 42, 43, 49, 53, 61, 64, 80, 90, 91, 93, 94, 98, 99)
} | {f"G{n}" for n in (54, 55, 56, 57, 58, 59, "59.1", "59.2", "59.3")}
# Kreisebenen: (erste Achse, zweite Achse, Normale) – G2 dreht von der ersten
# zur zweiten Achse im Uhrzeigersinn, von der Normalen aus gesehen.
EBENEN = {"G17": ("X", "Y", "Z"), "G18": ("Z", "X", "Y"), "G19": ("Y", "Z", "X")}
MITTE = {"X": "I", "Y": "J", "Z": "K"}  # Mittelpunkt eines Kreises, ab seinem Start

# Woher die Länge eines Werkzeugs kommt.
LAENGE_SPINDELNASE = "spindelnase"  # eingetragen: ab Spindelnase, mit Halter
LAENGE_AUSSPANN = "ausspann"  # eingetragen: Halterlänge + Ausspannlänge
LAENGE_HALTER = "halter"  # geschätzt: Halterlänge + Gesamtlänge − Spanntiefe
LAENGE_VORSCHLAG = "vorschlag"  # im vorgeschlagenen Halter: Halterlänge + Auskragung + 5
LAENGE_GESAMT = "gesamt"  # Gesamtlänge aus der Werkzeugverwaltung, ohne Halter
LAENGE_GESCHAETZT = "geschaetzt"  # keine Gesamtlänge eingetragen: geschätzt wie für CAM
LAENGE_CAM = "cam"  # Länge des CAM-Werkzeugs, ohne Halter

# Wo der Job den eingetragenen Nullpunkt aufbewahrt (JSON: {"X": …, "Z": …}).
EIGENSCHAFT_NULLPUNKT = "CamAddonNullpunkt"
# Die Datei der Maschine, auf der zuletzt geprüft wurde: am Job und – für alle Jobs – in den
# Einstellungen (Durchsicht W-004, D-20).
EIGENSCHAFT_MASCHINE = "CamAddonMaschine"
ZULETZT_MASCHINE = "ZuletztMaschine"


# --- Ergebnis ------------------------------------------------------------------------


@dataclass
class Ueberschreitung:
    """Eine Achse fährt in einer Operation über eine Grenze – der weiteste Punkt."""

    achse: object  # kette.Achse
    name: str  # wie die Achse im Fenster heißt: „X1“, „C1“
    operation: str  # Beschriftung der Operation
    stellung: float  # so weit müsste die Achse
    grenze: float  # die Grenze, über die sie müsste
    punkt: dict  # der Punkt im Programm: {"X": …, "Y": …, "Z": …}, dazu A/B/C ≠ 0
    stellungen: dict  # Achse -> Stellung: so stünde die Maschine an dieser Stelle
    # Wo die Spitze an der Grenze stünde, im Programm wie `punkt` – bei Linearachsen (4e);
    # dazu das Werkzeug („T1“).
    an_grenze: dict = None
    werkzeug: str = ""
    durchmesser: bool = False  # die Achse zählt im Durchmesser (X einer Drehmaschine)
    x_durchmesser: bool = False  # X im Programm als Durchmesser
    umgekehrt: frozenset = frozenset()  # Rundachsen, die das Programm umgekehrt schreibt

    def text(self):
        """„X1 fährt in „Tasche“ bis 312,00 mm, die Grenze ist 250,00 mm (bei X 450, Y 0, Z −5).
        An der Grenze stünde die Spitze von T1 bei X 388, Y 0, Z −5.“ – so ist klar, dass X1
        der Schlitten ist und wie weit das Werkzeug reicht (Manuel, 2026-09-29)."""
        text = tr(
            "rw.ueberschreitung",
            achse=self.name,
            operation=self.operation,
            stellung=stellung_text(self.achse, self.stellung, self.durchmesser),
            grenze=stellung_text(self.achse, self.grenze, self.durchmesser),
            punkt=punkt_text(self.punkt, self.x_durchmesser, self.umgekehrt),
        )
        if self.an_grenze is not None:
            punkt = punkt_text(self.an_grenze, self.x_durchmesser, self.umgekehrt)
            if self.werkzeug:
                text += " " + tr("rw.ueberschreitung.spitze", werkzeug=self.werkzeug, punkt=punkt)
            else:  # „die Werkzeugspitze“ – nicht „die Spitze von  bei …“
                text += " " + tr("rw.ueberschreitung.spitze_ohne", punkt=punkt)
        return text


@dataclass
class Bereich:
    """Was eine Achse für die Bahn braucht – und was ihre Grenzen erlauben."""

    achse: object
    name: str
    von: float
    bis: float
    durchmesser: bool = False  # die Achse zählt im Durchmesser (X einer Drehmaschine)

    def text(self):
        """„X1 braucht −120,00 mm … 140,00 mm, die Grenzen sind −170,00 mm … 150,00 mm.“"""
        d = self.durchmesser
        von, bis = self.von, self.bis
        minimum, maximum = self.achse.minimum, self.achse.maximum
        if vf.programm_vorzeichen(self.achse) < 0:  # an der Steuerung andersherum gezählt
            von, bis, minimum, maximum = bis, von, maximum, minimum
        return tr(
            "rw.bereich",
            achse=self.name,
            von=stellung_text(self.achse, von, d),
            bis=stellung_text(self.achse, bis, d),
            minimum=_grenze_text(self.achse, minimum, d),
            maximum=_grenze_text(self.achse, maximum, d),
        )


class Hinweis(str):
    """Ein Hinweis-Satz. `werkzeug`: die Nummer des Werkzeugs, um das es geht – das Fenster
    verweist dann auf die Werkzeugverwaltung (Durchsicht W-004, D-11). `mehr`: der Ratschlag
    dahinter („Genauer mit …“) – der Hinweis selbst ist beides zusammen, `kurz` der Satz ohne ihn:
    Im Fenster steht nur der, der Ratschlag unter der Maus am Verweis (Zeigen statt sagen – am
    Prüffenster standen je Werkzeug zwei, drei graue Zeilen)."""

    werkzeug = None
    kurz = ""
    mehr = ""

    def __new__(cls, text, werkzeug=None, mehr=""):
        satz = super().__new__(cls, f"{text} {mehr}" if mehr else text)
        satz.werkzeug = werkzeug
        satz.kurz = text if mehr else ""
        satz.mehr = mehr
        return satz


@dataclass(frozen=True)
class Luecke:
    """Something a check should have covered but did not. `kurz` goes into the verdict itself
    („Nicht geprüft: …“) – green alone would claim it was checked. `gelb`: a real gap, the verdict
    turns yellow; without it the verdict stays green and only names it (no clamping entered in the
    job, no removal for this stock – else the window would be yellow for almost every job). `ziel`
    and `knopf`: the link that fixes it („spannmittel“ – „eintragen“)."""

    kurz: str
    gelb: bool = True
    ziel: str = ""
    knopf: str = ""


def luecke_uebergangen(op, grund, ziel="", knopf=""):
    """[Luecke] for an operation a check skips – none if it has no path to check anyway."""
    befehle = getattr(getattr(op, "Path", None), "Commands", None) or []
    if not any(b in c.Parameters for c in befehle for b in "XYZABC"):
        return []
    return [Luecke(tr("lk.operation", operation=op.Label, grund=grund), True, ziel, knopf)]


def luecke_ohne_werkzeug(op):
    knopf = tr("lk.knopf.werkzeug")
    return luecke_uebergangen(op, tr("lk.ohne_werkzeug"), f"controller:{op.Name}", knopf)


def luecke_ohne_platz(op, nummer):
    knopf = tr("lk.knopf.platz")
    return luecke_uebergangen(op, tr("lk.ohne_platz", nummer=nummer), "bestueckung:", knopf)


def luecke_nicht_fahrbar(op):
    return luecke_uebergangen(op, tr("lk.nicht_fahrbar"))


def luecke_unerreichbar(operation, anzahl, gesamt, station=None):
    """The points of an operation no axis reaches; `station`: the first one in the Abfahrt – the
    link takes the player there."""
    ziel, knopf = ("", "") if station is None else (f"station:{station}", tr("lk.knopf.stelle"))
    kurz = tr("lk.unerreichbar", operation=operation, anzahl=anzahl, gesamt=gesamt)
    return Luecke(kurz, True, ziel, knopf)


@dataclass
class Ergebnis:
    """Was prüfe_job() gefunden hat."""

    ueberschreitungen: list = field(default_factory=list)
    bereiche: list = field(default_factory=list)  # je Achse, in der Reihenfolge der Kette
    hinweise: list = field(default_factory=list)  # fertige Sätze
    luecken: list = field(default_factory=list)  # [Luecke] – what was not checked
    punkte: int = 0  # so viele Punkte wurden geprüft
    laengen: dict = field(default_factory=dict)  # Werkzeugnummer -> womit gerechnet (LAENGE_…)
    gespannt: float = 0.0  # mm von unten im Schraubstock (spannung.py); 0: nicht geprüft
    stange: bool = False  # gespannt ist das Ende einer N-Eck-Stange (n_eck, W-018)
    spannung: list = field(default_factory=list)  # [spannung.Befund] – Bahnen hinein

    def in_grenzen(self):
        return not self.ueberschreitungen

    def geschaetzte_laengen(self):
        """Die Werkzeugnummern, deren Länge nicht gemessen ist – alles außer „Länge ab
        Spindelnase“ –, in der Reihenfolge der Operationen."""
        return [
            nummer
            for nummer, quelle in self.laengen.items()
            if quelle not in (LAENGE_SPINDELNASE, LAENGE_AUSSPANN)
        ]


# --- Texte (ohne Oberfläche) -----------------------------------------------------------


def _zahl(wert, stellen, kuerzen=False):
    """Eine Zahl mit dem gewählten Dezimalzeichen und echtem Minus; `kuerzen` lässt
    Nullen am Ende weg („450“ statt „450,00“)."""
    # + 0.0 macht aus −0,00 eine 0,00.
    text = f"{round(wert, stellen) + 0.0:.{stellen}f}"
    if kuerzen and "." in text:
        text = text.rstrip("0").rstrip(".")
    zeichen = einheiten.gewaehltes_dezimalzeichen() or einheiten.PUNKT
    return mit_dezimalzeichen(text, zeichen).replace("-", "−")


def weg_text(mm):
    """Ein Weg zum Lesen: „−5,77 mm“ bzw. in inch."""
    stellen = einheiten.stellen(einheiten.LAENGE, 2)
    zahl = _zahl(einheiten.anzeige(mm, einheiten.LAENGE), stellen)
    return f"{zahl} {einheiten.einheit(einheiten.LAENGE)}"


def winkel_text(grad):
    """Ein Winkel zum Lesen: „90,0°“."""
    return _zahl(grad, 1) + "°"


def stellung_text(achse, wert, durchmesser=False):
    """Die Stellung einer Achse zum Lesen – mm (inch) oder Grad. `durchmesser`: Die Achse
    zählt im Durchmesser, wie X an einer Drehmaschine – dann „Ø 550,00 mm“, so wie die
    Steuerung es zeigt (Manuel, 2026-09-30); gerechnet wird immer im Radius."""
    if achse.art != LINEAR:
        # Wie an der Steuerung (DIN 66217, verfahren.programm_vorzeichen) – gerechnet wird wie
        # am Gelenk.
        return winkel_text(wert * vf.programm_vorzeichen(achse))
    if durchmesser:
        return einheiten.DURCHMESSER + weg_text(2.0 * wert)
    return weg_text(wert)


def _grenze_text(achse, grenze, durchmesser=False):
    return tr("rw.keine_grenze") if grenze is None else stellung_text(achse, grenze, durchmesser)


def punkt_text(punkt, x_durchmesser=False, umgekehrt=()):
    """Ein Punkt im Programm: „X 450, Y 0, Z −5“ – Rundachsen nur, wenn sie nicht 0 sind.
    `x_durchmesser`: X steht im Programm als Durchmesser („X Ø 900“). `umgekehrt`: Rundachsen,
    die das Programm mit dem anderen Vorzeichen schreibt (Pruefung.umgekehrt)."""
    stellen = einheiten.stellen(einheiten.LAENGE, 2)

    def laenge(buchstabe):
        wert = punkt[buchstabe]
        if buchstabe == "X" and x_durchmesser:
            return einheiten.DURCHMESSER + _zahl(
                einheiten.anzeige(2.0 * wert, einheiten.LAENGE), stellen, True
            )
        return _zahl(einheiten.anzeige(wert, einheiten.LAENGE), stellen, True)

    teile = [f"{buchstabe} {laenge(buchstabe)}" for buchstabe in ("X", "Y", "Z")]
    teile += [
        f"{buchstabe} {_zahl(-punkt[b] if b in umgekehrt else punkt[b], 3, True)}"
        for buchstabe in RUNDACHSEN
        if punkt.get(b := buchstabe)
    ]
    return ", ".join(teile)


# --- Nullpunkt des Jobs ------------------------------------------------------------------


def grundjob_von(job):
    """Der Job, in dem das Teil auf dem Tisch liegt: bei einer geschwenkten Ebene (3+2,
    schwenken) ihr Grundjob, sonst der Job selbst – sein Nullpunkt, sein Modell und sein
    Rohteil gelten auf der Maschine."""
    from . import schwenken as sw

    return job.Grundjob if sw.ist_ebene(job) else job


def operationen_mit_ebene(job):
    """[(Operation, Job der Ebene oder None)] – die aktiven Operationen des Jobs; ist er eine
    geschwenkte Ebene, mit ihr; hat er Ebenen, folgen deren Operationen (wie im Programm,
    postprozessor.abschnitte)."""
    from . import schwenken as sw

    if sw.ist_ebene(job):
        return [(op, job) for op in _operationen(job)]
    ergebnis = []
    for teil in sw.aufspannung_der_reihe_nach(job):  # der Grundjob zuerst, an der G550 zuletzt
        ergebnis += [(op, None if teil is job else teil) for op in _operationen(teil)]
    return ergebnis


def vorschlag_nullpunkt(job, pruefung=None):
    """Wo der Nullpunkt des Jobs von der Werkstückaufnahme aus liegt, wenn nichts
    eingetragen ist: das Rohteil mittig auf der Aufnahme, die Unterseite auf der
    Spannfläche. Eine runde Stange längs Z sitzt genau auf ihrer Achse und steckt mit
    ihrer Spannlänge im Futter (4-Achs-Bearbeitung an der Drehmaschine, W-003 V2c). Ein
    runder Rohling im Dreibackenfutter auf dem Tisch (W-021) liegt um die Höhe des Futters höher
    (spannung.futter_hoehe). Mit einer Aufspannung (spannmittel, W-042) da, wo das Spannmittel
    das Rohteil hält. Ohne Rohteil der Ursprung. Für eine geschwenkte Ebene der ihres
    Grundjobs.

    Eine Stange quer zu Z (A längs X) liegt mit `pruefung` (der Maschine) auf der Rundachse, um
    die sie dreht (_auf_der_rundachse) – die Bahn dreht um die Achse der Stange, und so richtet
    der Einrichter sie ein („auf der Achse der Stange“, Einrichtblatt). B-037: An der Tisch/Tisch
    lag sie ohne das mit der Unterseite auf dem Rundtisch, 50 mm unter A – die Prüfung drehte sie
    um A, als Kreis mit 50 mm Radius, und meldete „Schneide ins fertige Teil“ (bei A 23,9° 20,7 mm
    neben der Bahn), wo der Rest „nirgends ins Teil“ sagte."""
    from . import spannung

    job = grundjob_von(job)
    rohteil = getattr(job, "Stock", None)
    form = getattr(rohteil, "Shape", None)
    if form is None or form.isNull():
        return FreeCAD.Vector()
    from . import spannmittel as sm

    auf = sm.aufspannung(job)
    if auf is not None:  # auf dem Tisch eingerichtet (W-042)
        return FreeCAD.Vector(*sm.nullpunkt_vorschlag(auf, form.BoundBox))
    stange = _stange_laengs_z(rohteil)
    if stange is not None and vr.im_tischfutter(job):
        # Geschwenkt („C, A auf 90°“): Die Stange steht mit ihrem Ende auf dem Dreibackenfutter
        # mitten auf dem Rundtisch, die Backen fassen die Spannlänge (spannung.tischfutter).
        return FreeCAD.Vector(-stange.x, -stange.y, -stange.z + spannung.tischfutter_hoehe(job))
    if stange is not None:
        hoeher = spannung.futter_hoehe(job)
        return FreeCAD.Vector(-stange.x, -stange.y, -(stange.z + vr.spannlaenge(job)) + hoeher)
    box = form.BoundBox
    mittig = FreeCAD.Vector(-box.Center.x, -box.Center.y, -box.ZMin)
    if pruefung is not None and vr.ist_stange(job, rohteil):
        auf_achse = _auf_der_rundachse(pruefung, rohteil, mittig, vr.spannlaenge(job))
        if auf_achse is not None:
            return auf_achse
    return mittig


def _auf_der_rundachse(pruefung, rohteil, mittig, spannlaenge=0.0):
    """Der Nullpunkt (von der Werkstückaufnahme aus), mit dem die Achse der Stange `rohteil` auf
    der Rundachse der Maschine liegt, die das Werkstück um sie dreht – längs der Achse wie
    `mittig`. None, wenn keine Rundachse im Tisch parallel zur Stange liegt.

    Liegt die Werkstückaufnahme selbst auf der Rundachse – die Stirn eines Futters, wie am
    Teilapparat der 3-Achs-Fräse mit 4. Achse (beispielmaschine.fraese_vierte_achse) –, steckt
    die Stange mit `spannlaenge` darin: das hintere Ende so weit hinter der Aufnahme, wie an der
    Drehmaschine. Mittig säße sie zur Hälfte im Futter."""
    aufnahme = pruefung.werkstueckaufnahme
    if aufnahme is None:
        return None
    laengs = rohteil.Placement.Rotation.multVec(FreeCAD.Vector(0, 0, 1))  # im Job = in der Aufnahme
    in_aufnahme = pruefung._lage(aufnahme).inverse()  # Assembly → LCS der Aufnahme
    for achse in pruefung.verfahren.pfad(pruefung._glied(aufnahme)):
        if achse.art == LINEAR or pruefung.programmbuchstabe(achse) is None:
            continue
        richtung, ursprung = pruefung.verfahren.achslage(achse)
        if abs(abs(in_aufnahme.Rotation.multVec(richtung).dot(laengs)) - 1.0) > 1e-6:
            continue
        punkt = in_aufnahme.multVec(ursprung)
        quer = punkt - laengs * punkt.dot(laengs)
        if quer.Length < 1e-6:  # die Aufnahme liegt auf der Achse: die Stange steckt im Futter
            hinten = rohteil.Placement.Base.dot(laengs)
            return quer - laengs * (hinten + spannlaenge)
        return quer + laengs * mittig.dot(laengs)
    return None


def _laengs_ins_futter(pruefung, job):
    """Zeigt die Stange von der Werkstückaufnahme aus ins Futter statt zum Reitstock? Liegt die
    Aufnahme auf der Rundachse (_auf_der_rundachse), steckt die Stange hinter ihr – längs ist +X
    der Aufnahme (vierachs_achsen). An einer eigenen Maschine mit dem Teilapparat rechts und dem
    LCS wie links gebaut lag sie im Futter, und nichts sagte warum (Zweifler 2026-11-14). Geprüft
    an der Spitze des Reitstocks: Sie muss vor der Aufnahme liegen. Ohne Reitstock: False."""
    from . import reitstock as rs

    rohteil = getattr(job, "Stock", None)
    if pruefung.werkstueckaufnahme is None or not vr.ist_stange(job, rohteil):
        return False
    assembly = pruefung.verfahren.assembly
    try:
        gefunden = rs.finde(assembly, pruefung.kette)
    except Exception:  # eine halb eingerichtete Maschine: nichts zu sagen
        return False
    if gefunden is None:
        return False
    laengs = rohteil.Placement.Rotation.multVec(FreeCAD.Vector(0, 0, 1))
    in_aufnahme = pruefung._lage(pruefung.werkstueckaufnahme).inverse()
    spitze = assembly.Placement.inverse().multVec(m.globale_platzierung(gefunden.lcs).Base)
    return in_aufnahme.multVec(spitze).dot(laengs) < 0.0


def _stange_laengs_z(rohteil):
    """Die Mitte des hinteren Endes, wenn das Rohteil ein Zylinder längs +Z ist – sonst
    None. Die Hüllbox eines Zylinders ist nicht genau: Sie lag in einem Versuch 0,043 mm
    neben der Achse."""
    if not hasattr(rohteil, "Radius") or not hasattr(rohteil, "Height"):
        return None
    platz = rohteil.Placement
    if abs(platz.Rotation.multVec(FreeCAD.Vector(0, 0, 1)).z - 1.0) > 1e-9:
        return None
    return FreeCAD.Vector(platz.Base)


def eingetragener_nullpunkt(job):
    """Die am Job eingetragenen Werte: {"X": …, "Y": …, "Z": …} – fehlende gelten mit dem Vorschlag."""
    job = grundjob_von(job)
    text = getattr(job, EIGENSCHAFT_NULLPUNKT, "") or ""
    try:
        werte = json.loads(text) if text else {}
    except ValueError:
        return {}
    return {k: float(v) for k, v in werte.items() if k in ("X", "Y", "Z")}


def nullpunkt(job, pruefung=None):
    """Der Nullpunkt des Jobs von der Werkstückaufnahme aus: eingetragen, sonst der Vorschlag
    (`pruefung`: die Maschine, vorschlag_nullpunkt)."""
    vorschlag = vorschlag_nullpunkt(job, pruefung)
    werte = eingetragener_nullpunkt(job)
    return FreeCAD.Vector(
        werte.get("X", vorschlag.x), werte.get("Y", vorschlag.y), werte.get("Z", vorschlag.z)
    )


def setze_nullpunkt(job, werte):
    """Trägt den Nullpunkt am Job ein; `werte` wie bei eingetragener_nullpunkt(), {} löscht.
    Für eine geschwenkte Ebene am Grundjob – die Maschine sieht das Teil, wie es gespannt ist."""
    job = grundjob_von(job)
    if EIGENSCHAFT_NULLPUNKT not in job.PropertiesList:
        if not werte:
            return
        job.addProperty(
            "App::PropertyString", EIGENSCHAFT_NULLPUNKT, "CAM-Addon", tr("rw.eigenschaft")
        )
        job.setEditorMode(EIGENSCHAFT_NULLPUNKT, 2)  # ausgeblendet – das Fenster zeigt ihn
    setattr(job, EIGENSCHAFT_NULLPUNKT, json.dumps(werte, sort_keys=True) if werte else "")


def gemerkte_maschine(job=None):
    """Die Maschinendatei, auf der zuletzt geprüft wurde: die des Jobs, sonst überhaupt die
    zuletzt benutzte; "" ohne."""
    pfad = getattr(job, EIGENSCHAFT_MASCHINE, "") if job is not None else ""
    return pfad or FreeCAD.ParamGet(PARAMETER_PFAD).GetString(ZULETZT_MASCHINE, "")


def merke_maschine(job, pfad):
    """Merkt die Maschinendatei am Job und als zuletzt benutzte – und nimmt sie in die Liste
    der Maschinen (maschinenspeicher, W-011). Ein leerer Pfad – die Maschine ist nie
    gespeichert worden – ändert nichts."""
    if not pfad:
        return
    try:
        maschinenspeicher.merken_datei(pfad)
        eintrag = maschinenspeicher.finde(maschinenspeicher.laden(), pfad)
        if eintrag is not None:
            maschinenspeicher.dynamik_merken(job, eintrag)
    except Exception as fehler:  # die Liste ist ein Zusatz – das Prüfen geht vor
        FreeCAD.Console.PrintWarning(f"CAM-Addon: Maschinen-Liste: {fehler}\n")
    FreeCAD.ParamGet(PARAMETER_PFAD).SetString(ZULETZT_MASCHINE, pfad)
    if getattr(job, EIGENSCHAFT_MASCHINE, "") == pfad:
        return
    if EIGENSCHAFT_MASCHINE not in job.PropertiesList:
        job.addProperty(
            "App::PropertyString", EIGENSCHAFT_MASCHINE, "CAM-Addon", tr("rw.eigenschaft.maschine")
        )
        job.setEditorMode(EIGENSCHAFT_MASCHINE, 2)  # ausgeblendet – das Addon nutzt sie
    setattr(job, EIGENSCHAFT_MASCHINE, pfad)


# --- Werkzeuglänge -------------------------------------------------------------------------


def werkzeuglaenge(tc, bibliothek):
    """(Länge in mm, Quelle): von der Werkzeugaufnahme bis zur Spitze.

    Aus der Werkzeugverwaltung, wenn das Werkzeug dort steht (wie „Schnittwerte
    in den Job“: über die Kennung, sonst Nummer und Durchmesser): die Länge ab
    Spindelnase, mit Halter – sonst Halterlänge + Ausspannlänge, sonst mit seinem Halter
    geschätzt (Halterlänge + Gesamtlänge − Spanntiefe), ohne Halter die Gesamtlänge; fehlt auch sie,
    geschätzt wie für CAM. Sonst die Länge des CAM-Werkzeugs.
    """
    werkzeug = js.werkzeug_von(tc, bibliothek) if bibliothek is not None else None
    if werkzeug is not None:
        return laenge_des_werkzeugs(werkzeug, bibliothek)
    laenge = getattr(getattr(tc, "Tool", None), "Length", None)
    try:
        return float(laenge.getValueAs("mm")), LAENGE_CAM
    except AttributeError:
        return float(laenge or 0.0), LAENGE_CAM


def laenge_des_werkzeugs(werkzeug, bibliothek):
    """(Länge in mm, Quelle) eines Werkzeugs der Werkzeugverwaltung, wie werkzeuglaenge() – steht
    im Magazin der Maschine, wie weit es an seinem Platz herausschaut, mit diesem Wert
    (Bibliothek.am_platz)."""
    werkzeug = bibliothek.am_platz(werkzeug)
    if werkzeug.laenge_spindelnase:
        return werkzeug.laenge_spindelnase, LAENGE_SPINDELNASE
    halter = bibliothek.halter_fuer_pruefung(werkzeug)
    if werkzeug.ausspannlaenge and halter is not None:
        return wz.laenge_im_halter(werkzeug, halter), LAENGE_AUSSPANN
    if hl.ist_vorschlag(halter):
        return wz.laenge_mit_vorschlag(werkzeug, halter), LAENGE_VORSCHLAG
    if halter is not None:
        return wz.laenge_mit_halter(werkzeug, halter), LAENGE_HALTER
    if werkzeug.gesamtlaenge:
        return werkzeug.gesamtlaenge, LAENGE_GESAMT
    return wz.geschaetzte_laenge(werkzeug), LAENGE_GESCHAETZT


# „T1 auf … mm ausspannen“ (Halter stößt an): so viel mm über „bräuchte mindestens“ hinaus.
AUSSPANNEN_RESERVE = 1


def ausspannen_auf(werkzeug, bibliothek, heraus, mindestens):
    """(so weit heraus in mm, Länge ab Spindelnase dafür in mm) für ein Werkzeug der
    Werkzeugverwaltung, das `heraus` mm heraussteht und `mindestens` mm bräuchte, damit sein
    Halter nicht ans Teil stößt (vierachs_halter.pruefen, kollision.ausspannung): aufgerundet plus
    AUSSPANNEN_RESERVE, die Länge ab Spindelnase um so viel länger – so misst sie das
    Voreinstellgerät danach. None, wenn es dafür zu kurz ist: Es bliebe weniger als ein
    Schaftdurchmesser im Halter."""
    ziel = math.ceil(mindestens) + AUSSPANNEN_RESERVE
    gesamt = float(werkzeug.gesamtlaenge or 0.0)
    schaft = float(werkzeug.schaft or werkzeug.durchmesser or 0.0)
    if gesamt and gesamt - ziel < schaft:
        return None
    laenge, _quelle = laenge_des_werkzeugs(werkzeug, bibliothek)
    return ziel, laenge + (ziel - heraus)


def ausspannen_setzen(werkzeug, laenge, heraus, bibliothek=None):
    """„T1 auf … mm ausspannen“: Steht das Werkzeug im Magazin der Maschine
    (`bibliothek`.magazin_fuer_pruefung), schaut es an seinem Platz `heraus` mm heraus
    (MagazinEintrag.heraus – dort ist es genauer, Manuel 2026-10-18). Sonst in der
    Werkzeugverwaltung: Ist die Länge ab Spindelnase gemessen eingetragen, wird sie `laenge` (mm) –
    sonst die Ausspannlänge `heraus` (mm), so wie man es beim Einspannen misst (P-2026-10-12-113).
    """
    magazin = getattr(bibliothek, "magazin_fuer_pruefung", None)
    eintrag = magazin.eintrag_von(werkzeug) if magazin is not None else None
    if eintrag is not None:
        eintrag.heraus = round(float(heraus), 3)
        return
    if werkzeug.laenge_spindelnase:
        werkzeug.laenge_spindelnase = round(float(laenge), 3)
    else:
        werkzeug.ausspannlaenge = round(float(heraus), 3)


def ausspannen_ziel(werkzeug, laenge, heraus):
    """Der Verweis „ausspannen:Nummer:Länge:heraus:Platz“ für „T1 auf … mm ausspannen“ – mit dem
    Platz im Magazin (Werkzeug.magazin_nummer), wenn derselbe Fräser mehrmals darin steht."""
    platz = getattr(werkzeug, "magazin_nummer", None)
    return f"ausspannen:{werkzeug.nummer}:{float(laenge):.3f}:{heraus}:{platz or ''}"


def ausspannen_lesen(ziel):
    """(Nummer, Länge, heraus, Platz oder None) aus einem Verweis von ausspannen_ziel – auch aus
    einem ohne Platz („ausspannen:1:111.000:41“)."""
    teile = (ziel.split(":") + ["", "", "", ""])[1:5]
    nummer, laenge, heraus, platz = teile
    return (
        int(nummer),
        float(laenge),
        float(heraus or 0.0),
        int(platz) if platz.strip() else None,
    )


def ausspannen_werkzeug(bibliothek, nummer, platz=None):
    """Das Werkzeug zu einem Verweis von ausspannen_ziel: mit Nummer aus der Werkzeugliste, mit
    `platz` die Kopie für diesen Platz im Magazin (magazin.je_platz) – None, wenn es nicht da
    ist."""
    from . import magazin as mg

    werkzeug = next((w for w in bibliothek.werkzeuge if w.nummer == nummer), None)
    magazin = getattr(bibliothek, "magazin_fuer_pruefung", None)
    if werkzeug is None or platz is None or magazin is None:
        return werkzeug
    kopien = mg.je_platz([werkzeug], magazin, bibliothek)
    return next((k for k in kopien if k.magazin_nummer == platz), werkzeug)


def ausspannen_kennung(werkzeug):
    """„T3“ – wie der Verweis das Werkzeug nennt: am Platz im Magazin seine Nummer dort."""
    return f"T{getattr(werkzeug, 'magazin_nummer', None) or werkzeug.nummer}"


def ausgespannt_text(werkzeug, heraus, laenge):
    """Der graue Satz, nachdem „T1 auf … mm ausspannen“ die Länge gesetzt hat (ausspannen_setzen):
    `heraus` so weit steht es jetzt heraus, `laenge` die Länge ab Spindelnase damit (mm)."""
    drin = ""
    if werkzeug.gesamtlaenge:
        drin = tr(
            "va.halter_ausgespannt_drin",
            drin=einheiten.text(float(werkzeug.gesamtlaenge) - heraus, einheiten.LAENGE, 0),
        )
    return tr(
        "va.halter_ausgespannt",
        werkzeug=f"T{werkzeug.nummer}",
        heraus=einheiten.text(heraus, einheiten.LAENGE, 0),
        laenge=einheiten.text(laenge, einheiten.LAENGE, 1),
        drin=drin,
    )


@dataclass
class Einspannung:
    """Wie das Werkzeug in seiner Aufnahme sitzt (W-002 Stufe E): die Länge vom Bezugspunkt
    bis zur Spitze und die Lage des Bezugspunkts im LCS der Aufnahme (halter.lage) – None
    beim geraden Halter: dann ist es die Spindelnase, und das Werkzeug zeigt längs −Z."""

    laenge: float
    lage: object = None  # FreeCAD.Placement oder None

    def spitze(self):
        """Die Spitze im LCS der Aufnahme."""
        versatz = FreeCAD.Vector(0, 0, -self.laenge)
        return self.lage.multVec(versatz) if self.lage is not None else versatz

    def achse(self):
        """Z des Werkzeugs – von der Spitze weg – im LCS der Aufnahme."""
        z = FreeCAD.Vector(0, 0, 1)
        return self.lage.Rotation.multVec(z) if self.lage is not None else z


def einspannung(tc, bibliothek):
    """Die Einspannung des Werkzeugs eines Controllers: seine Länge (werkzeuglaenge) und die
    Lage aus seinem Halter in der Werkzeugverwaltung."""
    halter = werkzeughalter(tc, bibliothek)
    lage = hl.lage(halter) if halter is not None and halter.gewinkelt else None
    return Einspannung(werkzeuglaenge(tc, bibliothek)[0], lage)


def _einspannung(laenge):
    """Eine Zahl ist die Länge eines gerade eingespannten Werkzeugs."""
    return laenge if isinstance(laenge, Einspannung) else Einspannung(float(laenge))


@dataclass
class Werkzeugmasse:
    """Die Maße eines Werkzeugs für Abfahren und Kollision, in mm."""

    durchmesser: float
    schneide: float  # von der Spitze bis zum Hals (werkzeuge.schneide)
    hals_d: float  # 0: kein Hals
    hals_laenge: float
    schaft: float  # Schaft-Ø
    gesamt: float  # Gesamtlänge
    kugel: bool = False  # Lollipop: die Schneide ist eine Kugel mit D, der Hals sitzt in der Mitte
    # Die Scheibe eines Nutenfräsers in „Ringnut fräsen“ schneidet auch oben – gesetzt nur dort
    # (kollision.vorbereiten), damit andere Operationen mit Nutenfräser prüfen wie bis 0.371.
    scheibe: bool = False
    stirn: object = None  # die Form der Stirn (fraeserform.Form); None: eben
    bohrspitze: float = 0.0  # a drill: how high its point is; 0: no drill (spotting drill, tap …)


def werkzeugmasse(tc, bibliothek, laenge):
    """Die Maße des Werkzeugs eines Controllers: aus der Werkzeugverwaltung (eingetragen,
    sonst geschätzt wie für CAM), sonst vom CAM-Werkzeug; `laenge` gilt, wo nichts steht."""
    w = js.werkzeug_von(tc, bibliothek) if bibliothek is not None else None
    if w is not None and w.durchmesser:
        return masse_des_werkzeugs(w)
    bit = getattr(tc, "Tool", None)
    durchmesser = _mm(getattr(bit, "Diameter", None)) or 5.0
    schneide = (
        _mm(getattr(bit, "CuttingEdgeHeight", None))
        or _mm(getattr(bit, "CuttingEdgeLength", None))  # Gewindebohrer
        or _mm(getattr(bit, "BladeThickness", None))  # Scheibenfräser
    )
    return Werkzeugmasse(
        durchmesser=durchmesser,
        schneide=schneide or 2 * durchmesser,
        hals_d=0.0,
        hals_laenge=0.0,
        schaft=_mm(getattr(bit, "ShankDiameter", None)) or durchmesser,
        gesamt=_mm(getattr(bit, "Length", None)) or laenge,
        stirn=_stirn_vom_bit(tc),
        bohrspitze=(
            _bohrspitze(durchmesser, getattr(bit, "TipAngle", 0.0))
            if str(getattr(bit, "ShapeType", "") or "").lower() == "drill"
            else 0.0
        ),
    )


def _bohrspitze(durchmesser, winkel):
    """How high the point of a drill is, by its point angle (degrees; 0: a usual one)."""
    winkel = float(getattr(winkel, "Value", winkel) or 0.0)
    winkel = winkel if 0.0 < winkel < 180.0 else wz.SPITZENWINKEL_BOHRER
    return durchmesser / 2 / math.tan(math.radians(winkel / 2))


def _stirn_vom_bit(tc):
    """Die Form der Stirn aus dem ToolBit eines Controllers (fraeserform), oder None."""
    from . import fraeserform as ff
    from .werkzeuge_aus_cam import vom_controller

    try:
        werkzeug = vom_controller(tc)
    except AttributeError:  # kein ToolBit, wie CAM es anlegt
        return None
    return ff.von_werkzeug(werkzeug) if werkzeug is not None else None


def masse_des_werkzeugs(w):
    """Die Maße eines Werkzeugs der Werkzeugverwaltung (mit Durchmesser), wie werkzeugmasse()."""
    from . import fraeserform as ff

    return Werkzeugmasse(
        durchmesser=w.durchmesser,
        schneide=wz.schneide(w) or 2 * w.durchmesser,
        hals_d=wz.mass(w, "hals_d") if wz.mass(w, "hals_laenge") else 0.0,
        hals_laenge=wz.mass(w, "hals_laenge") if wz.mass(w, "hals_d") else 0.0,
        schaft=wz.schaft_fuer_cam(w),
        gesamt=wz.laenge_fuer_cam(w),
        kugel=w.art == wz.LOLLIPOPFRAESER,
        stirn=ff.von_werkzeug(w),
        bohrspitze=(
            _bohrspitze(w.durchmesser, wz.wert(w, "spitzenwinkel")) if w.art == wz.BOHRER else 0.0
        ),
    )


def werkzeughalter(tc, bibliothek):
    """Der Halter des Werkzeugs aus der Werkzeugverwaltung (halter.Halter) – ohne gewählten der
    vorgeschlagene (Bibliothek.halter_fuer_pruefung) –, oder None."""
    if bibliothek is None:
        return None
    werkzeug = js.werkzeug_von(tc, bibliothek)
    return bibliothek.halter_fuer_pruefung(werkzeug) if werkzeug is not None else None


def _mm(wert):
    """Eine Länge vom CAM-Werkzeug in mm: Quantity, Zahl oder nichts (0)."""
    try:
        return float(wert.getValueAs("mm"))
    except AttributeError:
        return float(wert or 0.0)


def werkzeug_kurz(werkzeug):
    """„Schaftfräser Ø 12 (T3)“ – ein Werkzeug der Werkzeugverwaltung in Sätzen; ohne Nummer
    ohne Klammer. Mit dem gewählten Dezimalzeichen."""
    zeichen = einheiten.gewaehltes_dezimalzeichen() or einheiten.PUNKT
    text = mit_dezimalzeichen(wz.kurz(werkzeug), zeichen)
    return f"{text} (T{werkzeug.nummer})" if werkzeug.nummer else text


def werkzeug_text(tc, bibliothek=None):
    """„T3 „Schaftfräser D10““ – so heißt das Werkzeug eines Controllers in Sätzen.

    Steht es in der Werkzeugverwaltung `bibliothek`, mit deren Namen: So heißt
    dasselbe Werkzeug zweier Controller gleich, auch wenn FreeCAD das zweite
    „… L001“ genannt hat (Durchsicht W-004, D-09). Sonst mit dem aus CAM.
    """
    werkzeug = js.werkzeug_von(tc, bibliothek) if bibliothek is not None else None
    if werkzeug is not None:
        name = wz.anzeigename(werkzeug)
    else:
        name = getattr(getattr(tc, "Tool", None), "Label", "") or tc.Label
    return tr("rw.werkzeug", nummer=getattr(tc, "ToolNumber", 0), name=name)


# --- Die Prüfung ----------------------------------------------------------------------------


@dataclass
class _Loesung:
    """Für eine Stellung der Drehachsen: Stellungen der Linearachsen = s0 + S · Punkt.

    `rest0 + R · Punkt` ist, was die Linearachsen nicht erreichen (nur ohne
    volle drei Achsen nicht 0).
    """

    s0: list
    s: list  # je Linearachse eine Zeile (sx, sy, sz)
    rest0: tuple
    r: tuple  # 3 Zeilen (rx, ry, rz)
    voll: bool  # drei unabhängige Linearachsen: jeder Punkt erreichbar

    def erreichbar(self, x, y, z):
        """Kommen die Linearachsen an den Punkt – bis auf UNERREICHBAR_AB?"""
        if self.voll:
            return True
        rest = [
            self.rest0[i] + self.r[i][0] * x + self.r[i][1] * y + self.r[i][2] * z for i in range(3)
        ]
        return math.sqrt(sum(v * v for v in rest)) <= UNERREICHBAR_AB

    def werte(self, x, y, z):
        """Die Stellungen der Linearachsen für den Punkt, in ihrer Reihenfolge."""
        return [
            s0 + zeile[0] * x + zeile[1] * y + zeile[2] * z
            for s0, zeile in zip(self.s0, self.s, strict=True)
        ]


TAKT_SCHRITTE = 4000  # so viele Schritte rechnen Reichweite und Abfahren am Stück (…_schritte)
DREHUNGEN_HOECHSTENS = 4096  # so viele Stellungen der Rundachsen merkt sich loeser() je Operation


def teile(folge, groesse=None):
    """`folge` in Listen von TAKT_SCHRITTE (islice – ohne Zähler je Schritt): Die Schritte-Fassungen
    (pruefe_job_schritte, abfahren.abfahrt_schritte) rechnen ein Stück und halten dann an."""
    groesse = groesse or TAKT_SCHRITTE
    folge = iter(folge)
    while True:
        stueck = list(itertools.islice(folge, groesse))
        if stueck:
            yield stueck
        if len(stueck) < groesse:
            return


def zu_ende(lauf):
    """Rechnet einen Generator wie pruefe_job_schritte bis zum Ende; gibt sein Ergebnis zurück.
    Zwischen den Schritten atmet die Oberfläche (uhren.atmen – nur in uhren.atmend(), etwa beim
    Anlegen im Assistenten)."""
    try:
        while True:
            next(lauf)
            uhren.atmen()
    except StopIteration as ende:
        return ende.value


class Pruefung:
    """Eine Maschine, bereit für die Bahnen eines Jobs.

    `assembly` und `maschine`: die Maschine; `werkstueckaufnahme`: die
    Aufnahme, an der der Job liegt – ohne Angabe die erste. Die Maschine
    bleibt, wie sie ist; gerechnet wird ab ihrer Stellung beim Anlegen – auch
    wenn `verfahren` sie danach bewegt (etwa „dorthin fahren“ im Fenster).
    """

    def __init__(self, assembly, maschine, werkstueckaufnahme=None, kette=None):
        self._geteilt = None  # schritte_teilen(): Sätze und Schritte je Operation, einmal gelesen
        self._kennung = None  # kennung(), einmal gerechnet
        self._vierte = None  # vierte_achse(), einmal gerechnet
        self.maschine = maschine
        self.verfahren = vf.Verfahren(assembly, kette)
        self.kette = self.verfahren.kette
        # Die Rundachsen, die die Steuerung andersherum zählt als ihr Gelenk (DIN 66217): Die
        # Texte zeigen Stellungen und Punkte so, wie sie im Programm stehen.
        self.umgekehrt = frozenset(
            b
            for a in self.kette.achsen
            if vf.programm_vorzeichen(a, self.kette) < 0
            for b in [_programmbuchstabe(maschine, a)]
            if b
        )
        self._in_assembly = assembly.Placement.inverse()
        # Je Aufnahme ihr Glied, je Achse ihr Buchstabe – die Maschine ändert sich nicht,
        # solange die Prüfung lebt; gesucht wurde sonst je Station (Abfahren: 12 000 ×).
        self._glieder = {}
        self._buchstaben = {}
        aufnahmen = [a for a in m.aufnahmen(maschine) if self._glied(a) is not None]
        # Die LCS der Aufnahmen beim Anlegen, in Koordinaten der Assembly.
        self._ausgang = {
            a: self._in_assembly.multiply(m.globale_platzierung(a.Lcs)) for a in aufnahmen
        }
        werkstueck = [a for a in aufnahmen if a.Art == m.AUFNAHME_WERKSTUECK]
        if werkstueckaufnahme not in werkstueck:
            werkstueckaufnahme = werkstueck[0] if werkstueck else None
        self.werkstueckaufnahme = werkstueckaufnahme
        self.werkzeugaufnahmen = [a for a in aufnahmen if a.Art == m.AUFNAHME_WERKZEUG]
        # Was im Durchmesser zählt – nur für die Texte; gerechnet wird im Radius.
        self.durchmesser = {a for a in self.kette.achsen if m.ist_durchmesser(maschine, a.gelenk)}
        self.x_durchmesser = m.x_im_durchmesser(maschine)
        self.revolver = [b for b in m.betriebsarten(maschine) if b.Art == m.ART_REVOLVER]
        self._platzstellung = {}  # Werkzeugaufnahme -> (Revolverachse, Stellung)
        for revolver in self.revolver:
            achse = self.kette.achse_von(revolver.Gelenk)
            if achse is None:
                continue
            stellungen = dict(vf.platzstellungen(self.verfahren, maschine, achse))
            for platz in m.plaetze(maschine, self.kette, revolver):
                if m.name_von(platz) in stellungen:
                    self._platzstellung[platz] = (achse, stellungen[m.name_von(platz)])

    def kennung(self):
        """Eine Prüfsumme dessen, was die Kinematik dieser Maschine ausmacht – für Speicher über
        Prüfungen hinweg (simultan_operation.programm): je Achse Gelenk, Art, Richtung, Ursprung und
        Grenzen, die Lage der Bauteile und Aufnahmen beim Anlegen, welche die Werkstückaufnahme ist,
        die Eigenschaften des Maschinenobjekts. Einmal je Prüfung gerechnet (die Maschine ändert sich nicht, solange sie
        lebt)."""
        if self._kennung is None:
            import hashlib

            teile = [
                repr(sorted(self.umgekehrt)),
                repr(self.x_durchmesser),
                repr(getattr(self.werkstueckaufnahme, "Name", None)),  # an ihr hängt der Nullpunkt
            ]
            for a in self.kette.achsen:
                teile.append(
                    repr(
                        (
                            getattr(a.gelenk, "Name", ""),
                            a.art,
                            tuple(a.richtung),
                            tuple(a.ursprung),
                            a.minimum,
                            a.maximum,
                        )
                    )
                )
            lagen = list(self.verfahren.ausgang.items()) + list(self._ausgang.items())
            for objekt, lage in sorted(lagen, key=lambda e: getattr(e[0], "Name", "")):
                lage = FreeCAD.Placement(lage)
                teile.append(
                    repr((getattr(objekt, "Name", ""), tuple(lage.Base), tuple(lage.Rotation.Q)))
                )
            for name in sorted(self.maschine.PropertiesList):
                teile.append(f"{name}={getattr(self.maschine, name, None)!r}")
            text = "\n".join(teile).encode("utf-8")
            self._kennung = hashlib.blake2b(text, digest_size=16).hexdigest()
        return self._kennung

    # --- Was die Maschine hergibt ---------------------------------------------------

    def _glied(self, aufnahme):
        if aufnahme not in self._glieder:
            lcs = aufnahme.Lcs
            self._glieder[aufnahme] = self.kette.glied_von(lcs) if lcs is not None else None
        return self._glieder[aufnahme]

    def programmbuchstabe(self, achse):
        """Der Buchstabe der Rundachse im Programm (_programmbuchstabe), je Achse einmal."""
        if achse not in self._buchstaben:
            self._buchstaben[achse] = _programmbuchstabe(self.maschine, achse)
        return self._buchstaben[achse]

    def _lage(self, aufnahme):
        """Das LCS der Aufnahme beim Anlegen, in Koordinaten der Assembly."""
        return self._ausgang[aufnahme]

    def werkzeugaufnahme(self, nummer):
        """Die Aufnahme für das Werkzeug mit dieser Nummer: am Revolver der Platz mit der
        Nummer, sonst die erste Werkzeugaufnahme, die nicht auf einem Revolver sitzt – oder
        None."""
        for platz in self._platzstellung:
            if platz.Platz == nummer:
                return platz
        frei = [a for a in self.werkzeugaufnahmen if a not in self._platzstellung]
        return frei[0] if frei else None

    def mit_revolver(self):
        """Hat die Maschine Revolverplätze – und damit eine Bestückung je Job?"""
        return bool(self._platzstellung)

    def platznummern(self):
        """Die Nummern der Revolverplätze, aufsteigend – leer ohne Revolver (W-002 Stufe G:
        bestueckung.platz_fuer)."""
        return sorted({platz.Platz for platz in self._platzstellung})

    def _achsen_zwischen(self, werkzeugaufnahme):
        """Die Achsen auf dem Weg Werkzeug – Bett – Werkstück, in der Reihenfolge der Kette."""
        auf_dem_weg = set(self.verfahren.pfad(self._glied(werkzeugaufnahme)))
        auf_dem_weg |= set(self.verfahren.pfad(self._glied(self.werkstueckaufnahme)))
        return [a for a in self.kette.achsen if a in auf_dem_weg]

    def _dreh_wege(self, werkzeugaufnahme, drehachsen, rund):
        """Die Wege der Drehachsen: Revolver in Arbeitsstellung, Rundachsen aus `rund`
        ({"A": Grad, …}), alle anderen bleiben (Weg 0)."""
        wege = {}
        revolver = self._platzstellung.get(werkzeugaufnahme)
        for achse in drehachsen:
            if revolver is not None and achse is revolver[0]:
                wege[achse] = self.verfahren.weg_bei(achse, revolver[1])
                continue
            buchstabe = self.programmbuchstabe(achse)
            if buchstabe is not None:
                wege[achse] = self.verfahren.weg_bei(achse, rund.get(buchstabe, 0.0))
        return wege

    def _glied_lage(self, glied, wege):
        """Die Bewegung eines Glieds seit dem Ausgang, bei diesen Wegen (fehlende: 0) – eine Achse
        auf 0 bewegt nichts und bleibt weg (P-2026-10-11-106: 557.000 Placements im
        Folge-Vergleich, die meisten davon für stehende Achsen)."""
        gesamt = FreeCAD.Placement()
        for achse in self.verfahren.pfad(glied):
            weg = wege.get(achse, 0.0)
            if weg != 0.0:
                gesamt = gesamt.multiply(self.verfahren.bewegung(achse, weg))
        return gesamt

    def _spitze(self, werkzeugaufnahme, laenge, wege):
        """Die Werkzeugspitze in Koordinaten der Assembly; `laenge`: die Länge eines gerade
        eingespannten Werkzeugs oder seine Einspannung."""
        lage = self._glied_lage(self._glied(werkzeugaufnahme), wege).multiply(
            self._lage(werkzeugaufnahme)
        )
        return lage.multVec(_einspannung(laenge).spitze())

    def _job_lage(self, nullpunkt, wege):
        """Placement vom Job in Koordinaten der Assembly."""
        glied = self._glied(self.werkstueckaufnahme)
        verschiebung = FreeCAD.Placement(nullpunkt, FreeCAD.Rotation())
        return (
            self._glied_lage(glied, wege)
            .multiply(self._lage(self.werkstueckaufnahme))
            .multiply(verschiebung)
        )

    def _loese(self, werkzeugaufnahme, laenge, nullpunkt, linear, dreh_wege):
        """Die Linearachsen für eine Stellung der Drehachsen (siehe _Loesung) – oder None, wenn
        sie sich nicht eindeutig auflösen lassen (mehr Achsen als Richtungen)."""
        import numpy

        wege = dict(dreh_wege)
        spitze0 = self._spitze(werkzeugaufnahme, laenge, wege)
        job0 = self._job_lage(nullpunkt, wege)
        spalten = []
        for achse in linear:
            wege[achse] = 1.0
            d = (self._spitze(werkzeugaufnahme, laenge, wege) - spitze0) - (
                self._job_lage(nullpunkt, wege).Base - job0.Base
            )
            wege[achse] = 0.0
            spalten.append((d.x, d.y, d.z))
        j = numpy.array(spalten, dtype=float).T.reshape(3, len(linear))
        if numpy.linalg.matrix_rank(j, tol=1e-9) < len(linear):
            return None
        drehung = job0.Rotation.toMatrix()
        r = numpy.array(
            [
                [drehung.A11, drehung.A12, drehung.A13],
                [drehung.A21, drehung.A22, drehung.A23],
                [drehung.A31, drehung.A32, drehung.A33],
            ]
        )
        b0 = numpy.array(tuple(job0.Base - spitze0))
        j_plus = numpy.linalg.pinv(j)
        vz = numpy.array([self.verfahren._vorzeichen[a] for a in linear])
        start = numpy.array([self.verfahren.start[a] for a in linear])
        # Stellung = Start + Vorzeichen · Weg, Weg = J⁺ · (R · Punkt + b0)
        s = (vz[:, None] * (j_plus @ r)).tolist()
        s0 = (start + vz * (j_plus @ b0)).tolist()
        rest = numpy.eye(3) - j @ j_plus
        return _Loesung(
            s0=s0,
            s=s,
            rest0=tuple((rest @ b0).tolist()),
            r=tuple(map(tuple, (rest @ r).tolist())),
            voll=len(linear) == 3,
        )

    def _z_verkehrt(self, werkzeugaufnahme, dreh_wege):
        """Zeigt die Z-Achse der Werkzeugaufnahme zum Werkstück hin? Dann liegt sie
        wahrscheinlich andersherum als gedacht (Spezifikation, Abschnitt 3)."""
        werkzeug = self._glied_lage(self._glied(werkzeugaufnahme), dreh_wege).multiply(
            self._lage(werkzeugaufnahme)
        )
        werkstueck = self._glied_lage(self._glied(self.werkstueckaufnahme), dreh_wege).multiply(
            self._lage(self.werkstueckaufnahme)
        )
        z = werkzeug.Rotation.multVec(FreeCAD.Vector(0, 0, 1))
        return (werkstueck.Base - werkzeug.Base).dot(z) > 0

    def _werkzeug_aus(self, werkzeugaufnahme, dreh_wege, richtung, einspannung=None):
        """Kommt das Werkzeug dieser Aufnahme aus `richtung` (in den Achsen des Jobs)? Z des
        Werkzeugs zeigt von der Spitze weg – dorther kommt es; beim geraden Halter (und ohne
        `einspannung`) ist es Z der Werkzeugaufnahme."""
        werkzeug = self._glied_lage(self._glied(werkzeugaufnahme), dreh_wege).multiply(
            self._lage(werkzeugaufnahme)
        )
        werkstueck = self._glied_lage(self._glied(self.werkstueckaufnahme), dreh_wege).multiply(
            self._lage(self.werkstueckaufnahme)
        )
        achse = einspannung.achse() if einspannung is not None else FreeCAD.Vector(0, 0, 1)
        z = werkstueck.Rotation.inverted().multVec(werkzeug.Rotation.multVec(achse))
        soll = FreeCAD.Vector(richtung)
        return soll.Length > 0 and z.dot(soll) / soll.Length > 1 - (1 - QUER) / 2

    def kommt_aus(self, nummer, richtung, einspannung=None, rund=None):
        """(Aufnahme, kommt das Werkzeug `nummer` aus `richtung`?) – wie der Hinweis „nicht
        radial“ beim Prüfen, für den 4-Achs-Assistenten, bevor es eine Bahn gibt (W-002
        Stufe E5). `richtung` in den Achsen des Jobs, `einspannung` mit der Lage aus dem
        Halter, `rund`: feste Rundachsen in geschwenkter Lage ({"A": 90.0}). (None, None), wenn
        es für die Nummer keinen Platz gibt."""
        aufnahme = self.werkzeugaufnahme(nummer)
        if aufnahme is None:
            return None, None
        _linear, drehachsen = self.achsen_fuer(aufnahme)
        grundstellung = self._dreh_wege(aufnahme, drehachsen, rund or {})
        return aufnahme, self._werkzeug_aus(aufnahme, grundstellung, richtung, einspannung)

    def _werkzeug_quer(self, werkzeugaufnahme, dreh_wege, einspannung=None):
        """Steht das Werkzeug quer zu Z des Jobs – ein radialer Platz oder Halter am Revolver?
        Die Bahnen der CAM-Operationen sind für ein Werkzeug längs Z gerechnet; ein radiales
        führe sie quer durchs Teil (Manuels Test, 2026-09-27)."""
        werkzeug = self._glied_lage(self._glied(werkzeugaufnahme), dreh_wege).multiply(
            self._lage(werkzeugaufnahme)
        )
        werkstueck = self._glied_lage(self._glied(self.werkstueckaufnahme), dreh_wege).multiply(
            self._lage(self.werkstueckaufnahme)
        )
        achse = einspannung.achse() if einspannung is not None else FreeCAD.Vector(0, 0, 1)
        z = werkzeug.Rotation.multVec(achse)
        return abs(werkstueck.Rotation.inverted().multVec(z).z) < QUER

    def achsen_fuer(self, werkzeugaufnahme):
        """(Linearachsen, Drehachsen) zwischen dieser Werkzeugaufnahme und dem Werkstück."""
        achsen = self._achsen_zwischen(werkzeugaufnahme)
        return [a for a in achsen if a.art == LINEAR], [a for a in achsen if a.art != LINEAR]

    def gefahrene_achsen(self, werkzeugaufnahme):
        """Die Achsen, die für diese Werkzeugaufnahme fahren: die Linearachsen dazwischen, der
        Revolver und die Rundachsen, die positionieren – keine Spindeln."""
        linear, drehachsen = self.achsen_fuer(werkzeugaufnahme)
        return linear + list(self._dreh_wege(werkzeugaufnahme, drehachsen, {}))

    def loeser(self, werkzeugaufnahme, laenge, nullpunkt_des_jobs):
        """Für eine Operation: eine Funktion rund → (_Loesung oder None, {Drehachse: Stellung}).

        `rund` wie {"A": Grad}. Wie eine Steuerung ohne TCPM: X, Y und Z sind die
        Linearachsen, gelöst mit den Rundachsen auf 0 (der Revolver in
        Arbeitsstellung) – die Rundachsen drehen das Werkstück (oder den Kopf) dann
        darunter weg. So zeigt auch FreeCAD eine Bahn mit A, B und C
        (Spezifikation W-003, V3e).
        """
        linear, drehachsen = self.achsen_fuer(werkzeugaufnahme)
        grundstellung = self._dreh_wege(werkzeugaufnahme, drehachsen, {})
        geloest = self._loese(werkzeugaufnahme, laenge, nullpunkt_des_jobs, linear, grundstellung)
        drehungen = {}

        def loesung(rund):
            # RUNDACHSEN ausgeschrieben: je Station gerufen, am 4-Achs-Testteil 330 000-mal.
            g = rund.get
            schluessel = (round(g("A", 0.0), 9), round(g("B", 0.0), 9), round(g("C", 0.0), 9))
            if schluessel not in drehungen:
                if len(drehungen) >= DREHUNGEN_HOECHSTENS:
                    # Dreht eine Rundachse stetig (die Spirale „Rundum“), kommt keine Stellung
                    # wieder: am Nasen-Testteil 323 000 Einträge ohne Treffer, ~130 MB, und die
                    # Speicherbereinigung lief jedes Mal durch sie (P-2026-10-18-69).
                    drehungen.clear()
                dreh_wege = self._dreh_wege(werkzeugaufnahme, drehachsen, rund)
                drehungen[schluessel] = {
                    a: self.verfahren.stellung_bei(a, w) for a, w in dreh_wege.items()
                }
            return geloest, drehungen[schluessel]

        return loesung

    def dreh_felder(self, werkzeugaufnahme, drehachsen, rund):
        """Wie die Stellungen der Drehachsen aus loeser() – für viele Schritte zugleich: `rund`
        {"A": Feld, "B": Feld, "C": Feld}, zurück {Achse: Feld} (der Revolver in
        Arbeitsstellung, die Rundachsen aus `rund`). Dieselben Rechenschritte wie _dreh_wege und
        stellung_bei, Feld für Feld (P-2026-10-18-52)."""
        anzahl = len(next(iter(rund.values())))
        ergebnis = {}
        revolver = self._platzstellung.get(werkzeugaufnahme)
        for achse in drehachsen:
            if revolver is not None and achse is revolver[0]:
                weg = self.verfahren.weg_bei(achse, revolver[1])
                ergebnis[achse] = np.full(anzahl, self.verfahren.stellung_bei(achse, weg))
                continue
            buchstabe = self.programmbuchstabe(achse)
            if buchstabe is not None:
                weg = self.verfahren.weg_bei(achse, rund.get(buchstabe, np.zeros(anzahl)))
                ergebnis[achse] = self.verfahren.stellung_bei(achse, weg)
        return ergebnis

    def stellungen(self, punkt, werkzeugaufnahme, laenge, nullpunkt_des_jobs, rund=None):
        """{Achse: Stellung} für alle Achsen zwischen Werkzeug und Werkstück für den Bahnpunkt
        `punkt` (x, y, z im Job) mit den Rundachsen `rund` (wie {"A": Grad}) – ohne TCPM wie
        in loeser(): Mit den Rundachsen auf 0 stünde die Spitze auf `punkt`. None, wenn die
        Linearachsen nicht dorthin kommen oder sich nicht eindeutig auflösen lassen."""
        achsen = self._achsen_zwischen(werkzeugaufnahme)
        linear = [a for a in achsen if a.art == LINEAR]
        drehachsen = [a for a in achsen if a.art != LINEAR]
        dreh_wege = self._dreh_wege(werkzeugaufnahme, drehachsen, rund or {})
        # Ohne TCPM: die Linearachsen wie mit den Rundachsen auf 0 (loeser()).
        grundstellung = self._dreh_wege(werkzeugaufnahme, drehachsen, {})
        loesung = self._loese(werkzeugaufnahme, laenge, nullpunkt_des_jobs, linear, grundstellung)
        if loesung is None or not loesung.erreichbar(*punkt):
            return None
        ergebnis = {a: self.verfahren.stellung_bei(a, w) for a, w in dreh_wege.items()}
        ergebnis.update(zip(linear, loesung.werte(*punkt), strict=True))
        return ergebnis

    # --- Der Job --------------------------------------------------------------------

    def pruefe_job(self, job, nullpunkt_des_jobs=None, bibliothek=None):
        """Prüft alle aktiven Operationen des Jobs; gibt ein Ergebnis zurück.

        `nullpunkt_des_jobs`: Vector von der Werkstückaufnahme zum Nullpunkt des
        Jobs, ohne Angabe nullpunkt(job). `bibliothek`: die Werkzeugverwaltung
        (werkzeuge.Bibliothek) für die Werkzeuglängen.
        """
        return zu_ende(self.pruefe_job_schritte(job, nullpunkt_des_jobs, bibliothek))

    def pruefe_job_schritte(self, job, nullpunkt_des_jobs=None, bibliothek=None):
        """pruefe_job als Schritte (ein Generator, das Ergebnis kommt mit StopIteration): je
        TAKT_SCHRITTE Schritte der Bahnen hält es an – so rechnet das Prüffenster einen großen
        Job im Takt der Ereignisschleife (P-2026-10-11-41)."""
        ergebnis = Ergebnis()
        if self.werkstueckaufnahme is None:
            ergebnis.hinweise.append(tr("rw.keine_werkstueckaufnahme"))
            return ergebnis
        if not self.werkzeugaufnahmen:
            ergebnis.hinweise.append(tr("rw.keine_werkzeugaufnahme"))
            return ergebnis
        if nullpunkt_des_jobs is None:
            nullpunkt_des_jobs = nullpunkt(job, self)
        if bibliothek is not None:  # der vorgeschlagene Halter an der Aufnahme dieser Maschine
            from . import magazin as mg

            bibliothek.aufnahme_vorschlag = m.werkzeugaufnahme(self.maschine)
            mg.des_jobs(job, bibliothek, self.maschine)  # die Halter aus dem Magazin (W-024)
        sammler = _Sammler(self, ergebnis)
        if _laengs_ins_futter(self, grundjob_von(job)):
            sammler.hinweis(tr("rw.stange_ins_futter", aufnahme=self.werkstueckaufnahme.Lcs.Label))
        self._bestueckung_pruefen(job, bibliothek, sammler)
        for op, ebene in operationen_mit_ebene(job):
            yield from self._pruefe_operation(op, nullpunkt_des_jobs, bibliothek, sammler, ebene)
        sammler.fertig()
        from . import n_eck as ne
        from . import spannung

        # Von unten gespannt (S3h): Bahnen in den Schraubstock – oben ein Urteil, die Sätze bei den
        # Hinweisen.
        ergebnis.gespannt = spannung.gespannt(job)
        if ne.ist_n_eck(job):  # die Stange am Ende im Schraubstock (W-018)
            ergebnis.gespannt, ergebnis.stange = ne.spannlaenge(job), True
        ergebnis.spannung = spannung.pruefen(job)
        ergebnis.hinweise.extend(s for s in ergebnis.spannung if s not in ergebnis.hinweise)
        return ergebnis

    @contextlib.contextmanager
    def schritte_teilen(self):
        """In diesem Block liest jede Operation ihre Sätze und Schritte nur einmal – pruefe_job und
        abfahren.abfahrt teilen sie (das Prüffenster rechnet beide nacheinander; am 4-Achs-
        Testteil je 330 000 Schritte, P-2026-10-11-26)."""
        vorher = self._geteilt
        self._geteilt = {}
        try:
            yield
        finally:
            self._geteilt = vorher

    def befehle(self, op, ebene, aufnahme, eingespannt, nullpunkt_des_jobs):
        """Wie _befehle – in schritte_teilen() je Operation, Ebene, Aufnahme, Einspannung und
        Nullpunkt einmal."""
        if self._geteilt is None:
            return self._befehle(op, ebene, aufnahme, eingespannt, nullpunkt_des_jobs)
        lage = getattr(eingespannt, "lage", None)
        schluessel = (
            "befehle",
            op.Name,
            getattr(ebene, "Name", None),
            getattr(aufnahme, "Name", None),
            float(getattr(eingespannt, "laenge", 0.0)),
            None if lage is None else (tuple(lage.Base), tuple(lage.Rotation.Q)),
            tuple(FreeCAD.Vector(nullpunkt_des_jobs)),
        )
        if schluessel not in self._geteilt:
            self._geteilt[schluessel] = self._befehle(
                op, ebene, aufnahme, eingespannt, nullpunkt_des_jobs
            )
        return self._geteilt[schluessel]

    def schritte(self, befehle, unbekannt, rueckzug):
        """Die Schritte von _bahn(befehle, unbekannt, rueckzug) – in schritte_teilen() einmal je
        Sätze gelesen (mit Rückzug), ohne Rückzug ohne die Rückzugspunkte; `unbekannt` wird in
        derselben Reihenfolge gerufen."""
        if self._geteilt is None:
            yield from _bahn(befehle, unbekannt, rueckzug=rueckzug)
            return
        schluessel = ("schritte", id(befehle))
        if schluessel not in self._geteilt:
            # Gelesen, während der Erste sie schon bekommt (er kann im Takt rechnen, P-2026-10-11-41);
            # gemerkt erst, wenn alle gelesen sind – hört er vorher auf, liest der Nächste neu.
            folge = []

            def merke(name):
                folge.append(("unbekannt", name))
                unbekannt(name)

            for schritt in _bahn(befehle, merke, True):
                folge.append(("schritt", schritt))
                if rueckzug or not schritt.rueckzug:
                    yield schritt
            self._geteilt[schluessel] = (befehle, folge)  # befehle: die id bleibt gültig
            return
        for art, wert in self._geteilt[schluessel][1]:
            if art == "unbekannt":
                unbekannt(wert)
            elif rueckzug or not wert.rueckzug:
                yield wert

    def _befehle(self, op, ebene, aufnahme, eingespannt, nullpunkt_des_jobs):
        """Die Sätze der Operation, wie die Maschine sie fährt: die eigenen – oder, in einer
        geschwenkten Ebene (`ebene`: ihr Job), ohne Schwenkzyklus gerechnet (die Rundachsen der
        Ebene, X, Y, Z im Grundjob ohne TCPM; schwenken.befehle_ohne_zyklus) – mit dieser
        Maschine und diesem Werkzeug; mit einer Achse je Satz (Kugelfräser angestellt, Flanke) die
        Rundachsen je Punkt (simultan_operation.befehle). ValueError mit einem Satz, wenn die Maschine die Ebene oder die
        Achsen nicht erreicht."""
        from . import schwenken as sw
        from . import simultan_operation as so

        befehle = list(op.Path.Commands)
        if ebene is None and so.ist_simultan(op):
            # 5 Achsen simultan (Kugelfräser angestellt, Flanke): die Rundachsen je Punkt.
            return so.befehle(op, sw.Maschine(self, aufnahme, eingespannt, nullpunkt_des_jobs))
        if ebene is None:
            # In geschwenkter Lage („C, A auf 90°“): erst die festen Rundachsen, X, Y, Z wie die
            # Maschine sie mit ihnen fährt (ohne TCPM), C dreht (sw.schwenkung_der_operation).
            schwenkung = sw.schwenkung_der_operation(
                op, sw.Maschine(self, aufnahme, eingespannt, nullpunkt_des_jobs)
            )
            if schwenkung is not None:
                return sw.befehle_ohne_zyklus(befehle, schwenkung)
            # An der Stirnseite der Drehmaschine: Y, so weit es reicht, sonst hilft C (stirnseite).
            from . import stirnseite as st

            if st.ist_stirn(op, befehle):
                rahmen = st.rahmen(self, aufnahme, eingespannt, nullpunkt_des_jobs)
                from . import hobeln_drehmaschine as hd

                if rahmen is not None and hd.ist_hobeln(befehle):
                    # Dichtnut hobeln: dieselben Sätze wie im Programm – Y mit fester Hauptspindel
                    # oder polar (hobeln_drehmaschine), nicht „C dreht mit“ der Stirnseite. Mit
                    # der Geschwindigkeit der C-Achse der Hauptspindel wie im Programm
                    # (postprozessor._info_aus), sonst rechnete G93 hier mit 100 U/min.
                    return hd.befehle(befehle, rahmen, None, self._c_geschwindigkeit())
                if rahmen is not None:
                    job = st.job_von(op)
                    modus = st.modus(job) if job is not None else st.MIT
                    return st.befehle(befehle, rahmen, modus, st.sicher_z(op))
            # An der 4. Achse zählt das Programm Z vom Mantel oben (versatz, _mantel).
            mantel = self._mantel(op)
            if mantel is not None:
                return sw.verschoben(befehle, (0.0, 0.0, -mantel))
            return befehle

        maschine = sw.Maschine(self, aufnahme, eingespannt, nullpunkt_des_jobs)
        lage = sw.ebene_von(ebene)
        rund = sw.passende_rundachsen(maschine, lage, sw.rundachsen_von(ebene))
        if rund is None:
            raise ValueError(tr("sw.fehler.keine_stellung", flaeche=ebene.Flaeche))
        abbildung = maschine.abbildung(rund)
        rohteil = getattr(getattr(ebene.Grundjob, "Stock", None), "Shape", None)
        hoehe = None
        if maschine.rundachsen and rohteil is not None and not rohteil.isNull():
            hoehe = sw.schwenkhoehe(rohteil, maschine.abbildung, rund)
        return sw.befehle_ohne_zyklus(befehle, sw.Schwenkung(lage, rund, abbildung, hoehe=hoehe))

    def versatz(self, op, aufnahme, eingespannt, nullpunkt_des_jobs):
        """In geschwenkter Lage („C, A auf 90°“): wo der Nullpunkt des Programms gegenüber dem
        des Jobs liegt (schwenken.versatz_der_operation, (x, y, z)) – None sonst. Die Sätze der
        Operation (befehle()) zählen von dort: Linearachsen lösen mit Nullpunkt + Versatz, das
        Werkstück liegt am Nullpunkt (kinematik.Kinematik mit `versatz`)."""
        from . import schwenken as sw
        from . import vierachs_operation as vo

        if not (vo.ist_rundum(op) and vo.schwenk(op)):
            mantel = self._mantel(op)
            return None if mantel is None else (0.0, 0.0, float(mantel))
        return sw.versatz_der_operation(
            op, sw.Maschine(self, aufnahme, eingespannt, nullpunkt_des_jobs)
        )

    def vierte_achse(self):
        """Ist die Maschine eine Fräse mit 4. Achse – genau eine Rundachse im Programm, A oder B
        (an der Drehmaschine ist es C, an den 5-Achs-Maschinen sind es zwei)? Wie
        postprozessor.vierte_achse mit der Maschineninfo."""
        if getattr(self, "_vierte", None) is None:
            buchstaben = {
                self.programmbuchstabe(a) for a in self.kette.achsen if a.art != LINEAR
            } - {None}
            self._vierte = buchstaben in ({"A"}, {"B"})
        return self._vierte

    def _c_geschwindigkeit(self):
        """°/min – so schnell dreht die C-Achse der Hauptspindel höchstens (ihre
        „Geschwindigkeit“ in U/min × 360, wie postprozessor._info_aus); None: unbekannt."""
        try:
            haupt_c = m.spindeln(self.maschine).haupt_c
        except Exception:
            return None
        u_min = float(getattr(haupt_c, "Geschwindigkeit", 0.0) or 0.0) if haupt_c else 0.0
        return u_min * 360.0 or None

    def _mantel(self, op):
        """An der 4. Achse (vierte_achse): wie hoch Z 0 des Programms über dem Nullpunkt des Jobs
        auf der Achse der Stange liegt – oben auf dem Mantel (vierachs_rohteil.mantel_oben);
        None sonst, auch in einer geschwenkten Ebene, simultan und in geschwenkter Lage (die
        haben ihren eigenen Weg)."""
        from . import schwenken as sw
        from . import simultan_operation as so
        from . import stirnseite as st
        from . import vierachs_operation as vo

        if not self.vierte_achse() or so.ist_simultan(op):
            return None
        if vo.ist_rundum(op) and vo.schwenk(op):
            return None
        job = st.job_von(op)
        if job is None or sw.ist_ebene(job):
            return None
        return vr.mantel_oben(job)

    def _bestueckung_pruefen(self, job, bibliothek, sammler):
        """Stecken im Job zwei Werkzeuge auf einem Revolverplatz (W-002 Stufe G)? Die Maschine
        nähme nur eines – ein Satz sagt, welche und wo."""
        if not self._platzstellung:
            return  # ohne Revolver keine Plätze
        zeichen = einheiten.gewaehltes_dezimalzeichen() or einheiten.PUNKT
        for nummer, auf in bs.doppelt(job, bibliothek):
            namen = ", ".join(mit_dezimalzeichen(bs.kurz(e), zeichen) for e in auf)
            sammler.hinweis(tr("rw.bestueckung.doppelt", platz=f"P{nummer}", werkzeuge=namen))

    def _pruefe_operation(self, op, nullpunkt_des_jobs, bibliothek, sammler, ebene=None):
        """Prüft eine Operation – ein Generator: je TAKT_SCHRITTE Schritte hält er an."""
        tc = getattr(op, "ToolController", None)
        if tc is None:
            sammler.hinweis(tr("rw.ohne_controller", operation=op.Label))
            sammler.luecken(luecke_ohne_werkzeug(op))
            return
        nummer = getattr(tc, "ToolNumber", 0)
        aufnahme = self.werkzeugaufnahme(nummer)
        if aufnahme is None:
            sammler.hinweis(
                tr(
                    "rw.platz_fehlt",
                    operation=op.Label,
                    nummer=nummer,
                    revolver=m.name_von(self.revolver[0]) if self.revolver else "",
                )
            )
            sammler.luecken(luecke_ohne_platz(op, nummer))
            return
        laenge, quelle = werkzeuglaenge(tc, bibliothek)
        sammler.laenge(tc, laenge, quelle, bibliothek)
        sammler.aufnahme_pruefen(tc, bibliothek, m.werkzeugaufnahme(self.maschine))
        eingespannt = einspannung(tc, bibliothek)

        linear, drehachsen = self.achsen_fuer(aufnahme)
        if len(linear) > 3:
            sammler.zu_viele(linear)
            sammler.luecken(luecke_nicht_fahrbar(op))
            return
        grundstellung = self._dreh_wege(aufnahme, drehachsen, {})
        radial = getattr(op, "Werkzeugrichtung", None) if _ist_rundum(op) else None
        if radial is not None:
            from .vierachs_operation import schwenk

            # In geschwenkter Lage kommt das Werkzeug mit den festen Rundachsen radial.
            grundstellung = self._dreh_wege(aufnahme, drehachsen, schwenk(op))
        if self._z_verkehrt(aufnahme, grundstellung):
            sammler.hinweis(tr("rw.z_verkehrt", aufnahme=m.name_von(aufnahme)))
        elif radial is not None:
            # Eine Bahn von „Rundum schruppen“ ist für ein radiales Werkzeug gerechnet.
            if not self._werkzeug_aus(aufnahme, grundstellung, radial, eingespannt):
                # Steht die Aufnahme selbst radial (Sternrevolver, P-2026-09-30-52), hilft ein
                # gerader Halter – sonst ein gewinkelter.
                werte = {
                    "operation": op.Label,
                    "werkzeug": f"T{nummer}",
                    "aufnahme": m.name_von(aufnahme),
                    "richtung": richtung_text(radial),
                }
                if self._werkzeug_aus(aufnahme, grundstellung, radial):
                    sammler.hinweis(tr("rw.werkzeug_radial_gerade", **werte))
                else:
                    sammler.hinweis(tr("rw.werkzeug_radial", **werte))
        elif (
            ebene is None
            and self._werkzeug_quer(aufnahme, grundstellung, eingespannt)
            and not _simultan(op)
            and not ms.ist_messstopp(op)
        ):
            # A measuring stop only lifts Z and halts (VR-12): no path that could not fit the part.
            # Eine Simultanbahn (Flanke, Entgraten 3D) hat je Satz ihre eigene Werkzeugachse – die
            # Richtung der Aufnahme in Grundstellung sagt nichts über sie (B-015, P-2026-10-10-21).
            # Ebenso eine geschwenkte Ebene: Die Rundachsen stellen das Teil so, dass das Werkzeug
            # auf ihr senkrecht steht – an der GROB G550 mit waagerechter Spindel stand sonst „so
            # gefahren, passt sie nicht zum Teil“ unter einer Ebene, die ohne Berührung lief.
            sammler.hinweis(
                tr(
                    "rw.werkzeug_quer",
                    operation=op.Label,
                    werkzeug=f"T{nummer}",
                    aufnahme=m.name_von(aufnahme),
                )
            )
        # In geschwenkter Lage zählt das Programm vom Nullpunkt nach dem Schwenken (versatz).
        versatz = (
            None
            if ebene is not None
            else self.versatz(op, aufnahme, eingespannt, nullpunkt_des_jobs)
        )
        loesung = self.loeser(aufnahme, eingespannt, _plus(nullpunkt_des_jobs, versatz))
        from .kinematik import Kinematik

        kinematik = Kinematik(self, aufnahme, eingespannt, nullpunkt_des_jobs, versatz)
        sammler.beginne(op.Label, linear, drehachsen, kinematik, f"T{nummer}")
        vorhanden = {self.programmbuchstabe(a) for a in drehachsen} - {None}
        fremd = set()  # Rundachsen, um die das Programm dreht, die Maschine aber nicht hat
        try:
            from . import schwenken as sw
            from . import simultan_operation as so

            if ebene is None and so.ist_simultan(op):
                programm = so.programm(
                    op, sw.Maschine(self, aufnahme, eingespannt, nullpunkt_des_jobs)
                )
                befehle = programm.befehle
                if programm.hinweis:
                    sammler.hinweis(f"{op.Label}: {programm.hinweis}")
            else:
                befehle = self.befehle(op, ebene, aufnahme, eingespannt, nullpunkt_des_jobs)
        except ValueError as grund:
            sammler.hinweis(f"{op.Label}: {grund}")
            sammler.luecken(luecke_nicht_fahrbar(op))
            sammler.ende_operation()
            return
        # Je Schritt nur die Rundachsen, die die Maschine nicht hat (_bahn gibt A, B und C).
        fehlend = [b for b in RUNDACHSEN if b not in vorhanden]
        # Die Lösung der Linearachsen ist je Operation dieselbe (ohne TCPM, loeser): Punkte
        # hintereinander gehen in einem Zug durch den Sammler (_Sammler.punkte, P-2026-10-18-52 –
        # am Nasen-Testteil 330 000 Schritte einzeln).
        geloest_fest = loesung({})[0]

        def punkte_pruefen(lauf):
            if geloest_fest is None:
                sammler.zu_viele(linear)
                return
            rund = {b: np.fromiter((s.rund[b] for s in lauf), float, len(lauf)) for b in RUNDACHSEN}
            sammler.punkte(lauf, geloest_fest, self.dreh_felder(aufnahme, drehachsen, rund))

        for stueck in teile(self.schritte(befehle, sammler.unbekannt, rueckzug=False)):
            lauf = []
            for schritt in stueck:
                for b in fehlend:
                    if abs(schritt.rund[b]) > 1e-9:
                        fremd.add(b)
                if schritt.art == "punkt":
                    lauf.append(schritt)
                    continue
                if lauf:  # in der Reihenfolge der Bahn: erst die Punkte davor
                    punkte_pruefen(lauf)
                    lauf = []
                # Kreis: Punkte an den Umkehrstellen jeder Achse
                geloest, dreh = loesung(schritt.rund)
                if geloest is None:
                    sammler.zu_viele(linear)
                    continue
                for punkt in schritt.ort.punkte(geloest.s):
                    sammler.punkt(punkt, schritt.rund, geloest, dreh)
            if lauf:
                punkte_pruefen(lauf)
            yield
        for buchstabe in sorted(fremd):
            sammler.rundachse_fehlt(buchstabe, sorted(vorhanden))
        if fremd:
            sammler.luecken(luecke_nicht_fahrbar(op))
        sammler.ende_operation()


def _plus(nullpunkt, versatz):
    """Der Nullpunkt, von dem die Sätze zählen: der des Jobs, in geschwenkter Lage plus den
    Versatz (Pruefung.versatz; None: keiner)."""
    if versatz is None:
        return nullpunkt
    return FreeCAD.Vector(nullpunkt) + FreeCAD.Vector(*versatz)


def _simultan(op):
    """Fährt die Operation mit eigener Werkzeugachse je Satz (simultan_operation)?"""
    from . import simultan_operation as so

    return so.ist_simultan(op)


def _ist_rundum(op):
    """Ist `op` eine Operation „Rundum schruppen“ (vierachs_operation)?"""
    from .vierachs_operation import ist_rundum

    return ist_rundum(op)


def richtung_text(richtung):
    """„+X“, „−Z“ … – eine Richtung längs einer Achse des Jobs, sonst die drei Zahlen."""
    v = FreeCAD.Vector(richtung)
    if v.Length > 0:
        v.normalize()
    for buchstabe, wert in zip("XYZ", (v.x, v.y, v.z), strict=True):
        if abs(abs(wert) - 1) < 1e-6:
            return ("+" if wert > 0 else "−") + buchstabe
    return f"({_zahl(v.x, 2)}; {_zahl(v.y, 2)}; {_zahl(v.z, 2)})"


def _programmbuchstabe(maschine, achse):
    """Der Buchstabe der Rundachse im Programm (C1 → „C“), wenn sie positionieren kann."""
    for ba in m.betriebsarten(maschine):
        if ba.Gelenk == achse.gelenk and ba.Art == m.ART_POSITIONIEREN:
            buchstabe = m.programmname(ba).upper()
            return buchstabe if buchstabe in RUNDACHSEN else None
    return None


def _operationen(job):
    """Die aktiven Operationen des Jobs, wie der Postprozessor sie nimmt (eine Nachbearbeitung
    trägt die Bahn ihrer Operation)."""
    alle = (op for op in operationen_von(job) if hasattr(op, "Path"))
    return [op for op in alle if getattr(op, "Active", True) and op.Path is not None]


# --- Sammeln ------------------------------------------------------------------------------


class _Sammler:
    """Nimmt die Punkte einer Prüfung auf: Bereiche, Überschreitungen, Hinweise."""

    def __init__(self, pruefung, ergebnis):
        self.pruefung = pruefung
        self.ergebnis = ergebnis
        self._bereich = {}  # Achse -> [von, bis]
        self._weitester = {}  # (Nummer der Operation, Achse, Seite) -> Ueberschreitung
        self._hinweise = []
        self._nummer = -1  # der wievielten Operation die Punkte gehören
        self.operation = ""
        self._linear = []
        self._rund = []  # Drehachsen, die gegen ihre Grenzen gehalten werden
        self._unerreichbar = 0
        self._punkte_hier = 0
        self._erster_unerreichbarer = None
        self._unbekannt = set()
        self._werkzeuge = {}  # Nummer der Operation -> (Kinematik, „T1“)

    def hinweis(self, satz):
        if satz not in self._hinweise:
            self._hinweise.append(satz)

    def luecken(self, luecken):
        """What the check leaves out (Luecke) – each once."""
        self.ergebnis.luecken += [x for x in luecken if x not in self.ergebnis.luecken]

    def laenge(self, tc, laenge, quelle, bibliothek=None):
        """Sagt, womit gerechnet wurde, wenn es nicht die Länge ab Spindelnase ist."""
        nummer = getattr(tc, "ToolNumber", 0)
        self.ergebnis.laengen.setdefault(nummer, quelle)
        werte = {"werkzeug": werkzeug_text(tc, bibliothek), "laenge": weg_text(laenge)}
        if quelle == LAENGE_HALTER:
            halter = werkzeughalter(tc, bibliothek)
            if halter is not None and halter.gewinkelt:  # das Feld heißt dann so (D-40)
                self.hinweis(
                    Hinweis(
                        tr("rw.laenge_halter_gewinkelt", **werte),
                        nummer,
                        tr("rw.laenge_halter_gewinkelt.mehr"),
                    )
                )
            else:
                self.hinweis(
                    Hinweis(tr("rw.laenge_halter", **werte), nummer, tr("rw.laenge_halter.mehr"))
                )
        elif quelle == LAENGE_VORSCHLAG:
            halter = werkzeughalter(tc, bibliothek)
            werte["halter"] = hl.text(halter) if halter is not None else ""
            self.hinweis(
                Hinweis(tr("rw.laenge_vorschlag", **werte), nummer, tr("rw.laenge_vorschlag.mehr"))
            )
        elif quelle == LAENGE_GESAMT:
            self.hinweis(
                Hinweis(tr("rw.laenge_gesamt", **werte), nummer, tr("rw.laenge_gesamt.mehr"))
            )
        elif quelle == LAENGE_GESCHAETZT:
            self.hinweis(
                Hinweis(
                    tr("rw.laenge_geschaetzt", **werte), nummer, tr("rw.laenge_geschaetzt.mehr")
                )
            )
        elif quelle == LAENGE_CAM:
            self.hinweis(Hinweis(tr("rw.laenge_cam", **werte), nummer, tr("rw.laenge_cam.mehr")))

    def aufnahme_pruefen(self, tc, bibliothek, an_der_maschine):
        """Passt der gewählte Halter nicht zur Werkzeugaufnahme der Maschine (W-022) – ein Halter
        für SK40 an einer Spindel mit HSK-A63 –, ein Satz dazu. Gerechnet wird trotzdem mit seinen
        Maßen. Ohne Aufnahme an der Maschine oder am Halter (ältere Halter, VDI): nichts."""
        if not an_der_maschine:
            return
        halter = werkzeughalter(tc, bibliothek)
        if halter is None or hl.ist_vorschlag(halter) or not halter.aufnahme:
            return
        if halter.aufnahme == an_der_maschine:
            return
        nummer = getattr(tc, "ToolNumber", 0)
        werte = {
            "werkzeug": werkzeug_text(tc, bibliothek),
            "halter": hl.text(halter),
            "fuer": halter.aufnahme,
            "maschine": an_der_maschine,
        }
        self.hinweis(Hinweis(tr("rw.aufnahme_passt_nicht", **werte), nummer))

    def rundachse_fehlt(self, buchstabe, vorhanden):
        """Das Programm dreht um `buchstabe`, die Maschine hat diese Rundachse nicht – die
        Prüfung rechnet ohne die Drehung. Etwa ein Job des 4-Achs-Assistenten mit A auf
        einer Drehmaschine mit C (Manuels Test, W-003 V2c)."""
        if vorhanden:
            text = tr(
                "rw.rundachse_fehlt_andere",
                operation=self.operation,
                buchstabe=buchstabe,
                achsen=", ".join(vorhanden),
            )
        else:
            text = tr("rw.rundachse_fehlt", operation=self.operation, buchstabe=buchstabe)
        self.hinweis(text)

    def zu_viele(self, linear):
        namen = ", ".join(vf.namen(self.pruefung.maschine, a) for a in linear)
        self.hinweis(tr("rw.zu_viele_achsen", achsen=namen))

    def unbekannt(self, befehl):
        if befehl not in self._unbekannt:
            self._unbekannt.add(befehl)
            self.hinweis(tr("rw.befehl", operation=self.operation, befehl=befehl))

    def beginne(self, operation, linear, drehachsen, kinematik=None, werkzeug=""):
        """Die Punkte einer neuen Operation kommen; `kinematik` (kinematik.Kinematik) sagt
        später, wo die Spitze an einer Grenze stünde."""
        self._nummer += 1
        self._werkzeuge[self._nummer] = (kinematik, werkzeug)
        self.operation = operation
        self._linear = linear
        self._rund = [a for a in drehachsen if _begrenzt_pruefen(self.pruefung.maschine, a)]
        self._unerreichbar = 0
        self._punkte_hier = 0
        self._erster_unerreichbarer = None
        self._unbekannt = set()

    def punkt(self, punkt, rund, loesung, dreh):
        """Ein Punkt der Bahn (x, y, z) mit den Rundachsen `rund`; `loesung` und `dreh` für
        deren Stellung (Pruefung._loese und die Stellungen der Drehachsen)."""
        if loesung is None:
            self.zu_viele(self._linear)
            return
        self._punkte_hier += 1
        if not loesung.erreichbar(*punkt):
            self._unerreichbar += 1
            if self._erster_unerreichbarer is None:
                self._erster_unerreichbarer = _programmpunkt(punkt, rund)
            return
        werte = list(zip(self._linear, loesung.werte(*punkt), strict=True))
        werte += [(achse, dreh[achse]) for achse in self._rund]
        self.ergebnis.punkte += 1
        for achse, stellung in werte:
            bereich = self._bereich.get(achse)
            if bereich is None:
                self._bereich[achse] = [stellung, stellung]
            elif stellung < bereich[0]:
                bereich[0] = stellung
            elif stellung > bereich[1]:
                bereich[1] = stellung
            if achse.minimum is not None and stellung < achse.minimum - 1e-6:
                self._merke(achse, "min", achse.minimum, stellung, punkt, rund, werte, dreh)
            elif achse.maximum is not None and stellung > achse.maximum + 1e-6:
                self._merke(achse, "max", achse.maximum, stellung, punkt, rund, werte, dreh)

    def punkte(self, schritte, loesung, dreh):
        """Wie punkt() für Punkt-Schritte hintereinander (_Schritt mit `ort` und `rund`), alle mit
        derselben Lösung der Linearachsen `loesung`; `dreh` {Drehachse: Feld} je Schritt
        (Pruefung.dreh_felder). Rechnet mit numpy, dieselben Rechenschritte je Punkt wie punkt():
        Bereiche, unerreichbare Punkte (der erste zählt), je Achse und Seite die weiteste
        Überschreitung (_merke behält ohnehin nur die)."""
        if loesung is None:
            self.zu_viele(self._linear)
            return
        anzahl = len(schritte)
        x = np.fromiter((s.ort[0] for s in schritte), float, anzahl)
        y = np.fromiter((s.ort[1] for s in schritte), float, anzahl)
        z = np.fromiter((s.ort[2] for s in schritte), float, anzahl)
        self._punkte_hier += anzahl
        welche = None
        if not loesung.voll:
            rest = [loesung.rest0[i] + loesung.r[i][0] * x + loesung.r[i][1] * y + loesung.r[i][2] * z for i in range(3)]  # fmt: skip
            gut = np.sqrt(rest[0] * rest[0] + rest[1] * rest[1] + rest[2] * rest[2])
            gut = gut <= UNERREICHBAR_AB
            if not gut.all():
                schlecht = np.flatnonzero(~gut)
                self._unerreichbar += len(schlecht)
                if self._erster_unerreichbarer is None:
                    erster = schritte[int(schlecht[0])]
                    self._erster_unerreichbarer = _programmpunkt(erster.ort, erster.rund)
                welche = np.flatnonzero(gut)
                if not len(welche):
                    return
                x, y, z = x[welche], y[welche], z[welche]
                dreh = {a: w[welche] for a, w in dreh.items()}
        spalten = [
            (achse, s0 + zeile[0] * x + zeile[1] * y + zeile[2] * z)
            for achse, s0, zeile in zip(self._linear, loesung.s0, loesung.s, strict=True)
        ]
        spalten += [(achse, dreh[achse]) for achse in self._rund]
        self.ergebnis.punkte += len(x)

        def merke(achse, seite, grenze, i):
            j = i if welche is None else int(welche[i])
            schritt = schritte[j]
            werte = [(a, float(w[i])) for a, w in spalten]
            stellungen = {a: float(w[i]) for a, w in dreh.items()}
            self._merke(
                achse, seite, grenze, float(dict(spalten)[achse][i]), schritt.ort, schritt.rund,
                werte, stellungen,
            )  # fmt: skip

        for achse, werte in spalten:
            unten, oben = float(werte.min()), float(werte.max())
            bereich = self._bereich.get(achse)
            if bereich is None:
                self._bereich[achse] = [unten, oben]
            else:
                bereich[0] = min(bereich[0], unten)
                bereich[1] = max(bereich[1], oben)
            if achse.minimum is not None and unten < achse.minimum - 1e-6:
                merke(achse, "min", achse.minimum, int(np.argmin(werte)))
            if achse.maximum is not None and oben > achse.maximum + 1e-6:
                merke(achse, "max", achse.maximum, int(np.argmax(werte)))

    def _merke(self, achse, seite, grenze, stellung, punkt, rund, werte, dreh):
        """Eine Überschreitung – gemerkt, wenn sie in dieser Operation die weiteste ist."""
        schluessel = (self._nummer, achse, seite)
        bisher = self._weitester.get(schluessel)
        if bisher is not None and abs(stellung - grenze) <= abs(bisher.stellung - grenze):
            return
        stellungen = dict(dreh)
        stellungen.update(werte)
        self._weitester[schluessel] = Ueberschreitung(
            achse=achse,
            name=vf.namen(self.pruefung.maschine, achse),
            operation=self.operation,
            stellung=stellung,
            grenze=grenze,
            punkt=_programmpunkt(punkt, rund),
            stellungen=stellungen,
            durchmesser=achse in self.pruefung.durchmesser,
            x_durchmesser=self.pruefung.x_durchmesser,
            umgekehrt=self.pruefung.umgekehrt,
        )

    def ende_operation(self):
        if self._unerreichbar:
            self.luecken(
                [luecke_unerreichbar(self.operation, self._unerreichbar, self._punkte_hier)]
            )
            self.hinweis(
                tr(
                    "rw.unerreichbar",
                    operation=self.operation,
                    punkt=punkt_text(
                        self._erster_unerreichbarer,
                        self.pruefung.x_durchmesser,
                        self.pruefung.umgekehrt,
                    ),
                    anzahl=self._unerreichbar,
                    gesamt=self._punkte_hier,
                )
            )

    def fertig(self):
        maschine = self.pruefung.maschine

        def reihenfolge(achse):
            """Erst die Linearachsen, dann die Drehachsen, je nach Namen: X1, Y1, Z1, C1."""
            return achse.art != LINEAR, vf.namen(maschine, achse)

        # Nach Operation (wie im Job), dann Achse, erst die untere Grenze.
        schluessel = sorted(self._weitester, key=lambda k: (k[0], reihenfolge(k[1]), k[2] != "min"))
        for nummer, achse, _seite in schluessel:
            kinematik, werkzeug = self._werkzeuge.get(nummer, (None, ""))
            if kinematik is not None and achse.art == LINEAR:
                _an_grenze_rechnen(self._weitester[(nummer, achse, _seite)], kinematik, werkzeug)
        self.ergebnis.ueberschreitungen = [self._weitester[k] for k in schluessel]
        self.ergebnis.bereiche = [
            Bereich(a, vf.namen(maschine, a), von, bis, a in self.pruefung.durchmesser)
            for a, (von, bis) in sorted(self._bereich.items(), key=lambda e: reihenfolge(e[0]))
        ]
        self.ergebnis.hinweise = list(self._hinweise)


def _an_grenze_rechnen(ueberschreitung, kinematik, werkzeug):
    """Trägt ein, wo die Spitze an der Grenze stünde – die Achse auf der Grenze, alle
    anderen wie an der Stelle der Überschreitung."""
    stellungen = dict(ueberschreitung.stellungen)
    stellungen[ueberschreitung.achse] = ueberschreitung.grenze
    try:
        x, y, z = kinematik.programm(stellungen)
    except Exception as fehler:  # eine halb eingerichtete Maschine soll nicht stören
        FreeCAD.Console.PrintLog(f"CAM-Addon: Spitze an der Grenze: {fehler}\n")
        return
    punkt = {b: w for b, w in ueberschreitung.punkt.items() if b in RUNDACHSEN}
    punkt.update({"X": x, "Y": y, "Z": z})
    ueberschreitung.an_grenze = punkt
    ueberschreitung.werkzeug = werkzeug


def _begrenzt_pruefen(maschine, achse):
    """Wird eine Drehachse gegen ihre Grenzen gehalten? Ja, wenn sie positioniert und nicht
    endlos ist – Revolver und Spindeln nicht."""
    for ba in m.betriebsarten(maschine):
        if ba.Gelenk == achse.gelenk and ba.Art == m.ART_POSITIONIEREN:
            return not ba.Endlos
    return False


def _programmpunkt(punkt, rund):
    werte = {"X": punkt[0], "Y": punkt[1], "Z": punkt[2]}
    werte.update({b: rund.get(b, 0.0) for b in RUNDACHSEN})
    return werte


# --- Die Bahn lesen -------------------------------------------------------------------------


@dataclass
class _Bogen:
    """Ein Kreisbogen der Bahn in seiner Ebene (G17/G18/G19), auch als Schraube."""

    mitte: tuple  # Mittelpunkt (x, y, z)
    radius: float
    achsen: tuple  # Indizes (erste, zweite, Normale) in (x, y, z)
    winkel0: float  # Startwinkel (Bogenmaß) in der Ebene
    winkel: float  # überstrichener Winkel, positiv gegen den Uhrzeigersinn
    hoehe0: float  # Start entlang der Normalen
    steigung: float  # Weg entlang der Normalen über den ganzen Bogen

    def bei(self, t):
        """Der Punkt beim Anteil `t` (0 … 1) des Bogens."""
        phi = self.winkel0 + t * self.winkel
        erste, zweite, normale = self.achsen
        punkt = [0.0, 0.0, 0.0]
        punkt[erste] = self.mitte[erste] + self.radius * math.cos(phi)
        punkt[zweite] = self.mitte[zweite] + self.radius * math.sin(phi)
        punkt[normale] = self.hoehe0 + t * self.steigung
        return tuple(punkt)

    def punkte(self, zeilen):
        """Die Stellen im Bogen, an denen eine der Achsen (Zeilen von S) umkehrt – Start
        und Ende prüft die Bahn ohnehin."""
        return [self.bei(t) for t in self.anteile(zeilen)]

    def anteile(self, zeilen):
        """Wo im Bogen (Anteil 0 … 1, aufsteigend) eine der Achsen umkehrt.

        Entlang des Kreises ist eine Achse a + b·cos φ + c·sin φ (+ Schraube);
        ihr Größtes liegt bei φ = atan2(c, b), ihr Kleinstes gegenüber.
        """
        erste, zweite, _normale = self.achsen
        anteile = set()
        for zeile in zeilen:
            b, c = zeile[erste], zeile[zweite]
            if abs(b) < 1e-12 and abs(c) < 1e-12:
                continue
            for phi in (math.atan2(c, b), math.atan2(c, b) + math.pi):
                t = _anteil(phi, self.winkel0, self.winkel)
                if t is not None:
                    anteile.add(t)
        return sorted(anteile)


@dataclass
class _Schritt:
    """Was die Bahn liefert: ein Punkt (x, y, z) oder ein Kreisbogen (_Bogen)."""

    art: str  # "punkt" oder "bogen"
    ort: object  # (x, y, z) oder _Bogen
    rund: dict  # Rundachsen dort: {"A": …, "B": …, "C": …}
    eilgang: bool  # die Bewegung hierher: Eilgang – sonst Vorschub
    vorschub: float  # zuletzt gesetztes F (FreeCAD: mm/s), 0 = keins
    satz: int  # der wievielte Befehl der Bahn (ab 1)
    invers: bool = False  # G93: F ist 1 ÷ Zeit des ganzen Satzes (FreeCAD: ÷ 60)
    anteil: float = 1.0  # so viel vom Satz macht dieser Schritt aus (für G93)
    rueckzug: bool = False  # der Punkt nach einem Bohrzyklus, den nur `rueckzug=True` liefert


def _anteil(phi, start, ueberstrichen):
    """Bei welchem Anteil (0 … 1) des Bogens der Winkel `phi` liegt – oder None."""
    if abs(ueberstrichen) < 1e-12:
        return None
    # Wie weit vom Start aus, in der Drehrichtung des Bogens.
    weg = ((phi - start) if ueberstrichen > 0 else (start - phi)) % (2 * math.pi)
    t = weg / abs(ueberstrichen)
    return t if 0.0 < t < 1.0 else None


def _bahn(befehle, unbekannt, rueckzug=False, start=None):
    """Liest die Befehle einer Bahn; liefert je Punkt und je Kreisbogen einen _Schritt.

    Punkte, deren X, Y oder Z noch niemand gesetzt hat (am Anfang einer
    Operation), werden übersprungen. Unbekannte Befehle mit Bewegung meldet
    `unbekannt(name)`. `rueckzug`: nach einem Bohrzyklus auch der Punkt, auf den
    er zurückzieht – fürs Abfahren; die Reichweite kennt die Höhe schon.
    `start`: (Punkt, Rundachsen), wo das Werkzeug vor dem ersten Satz steht – dann
    zählen auch die Sätze ohne X und Y davor (in einer geschwenkten Ebene: hoch auf
    die Schwenkhöhe und das Schwenken).
    """
    lage = {"X": None, "Y": None, "Z": None}
    rund = dict.fromkeys(RUNDACHSEN, 0.0)
    if start is not None:
        lage = dict(zip("XYZ", (float(w) for w in start[0]), strict=True))
        rund.update(start[1])
    absolut = True
    ebene = "G17"
    rueckzug_auf_r = False  # G99: nach dem Zyklus auf R, sonst (G98) auf die Ausgangshöhe
    zyklus = {}  # Z und R des letzten Bohrzyklus
    vorschub = 0.0
    invers = False  # G93 statt G94

    def bekannt():
        # lage hat immer genau X, Y und Z – ausgeschrieben: je Schritt gefragt (P-2026-10-11-11).
        return lage["X"] is not None and lage["Y"] is not None and lage["Z"] is not None

    def ziel(werte):
        neu = dict(lage)
        for buchstabe in ("X", "Y", "Z"):
            if buchstabe in werte:
                wert = float(werte[buchstabe])
                if absolut:
                    neu[buchstabe] = wert
                elif neu[buchstabe] is not None:
                    neu[buchstabe] += wert
        neu_rund = dict(rund)
        for buchstabe in RUNDACHSEN:
            if buchstabe in werte:
                wert = float(werte[buchstabe])
                neu_rund[buchstabe] = wert if absolut else neu_rund[buchstabe] + wert
        return neu, neu_rund

    for satz, befehl in enumerate(befehle, start=1):
        name = befehl.Name.upper()
        werte = befehl.Parameters
        if "F" in werte:
            vorschub = float(werte["F"])
            if name in GEWINDEZYKLEN and float(werte.get("S", 0.0) or 0.0) > 0:
                # FreeCADs Gewindebohren schreibt in F die Steigung (mm), in S die Drehzahl –
                # hinein und heraus mit Steigung · Drehzahl (bis P-2026-10-25-64 die Steigung als
                # mm/s: die Zeit fast viermal so lang).
                vorschub *= float(werte["S"]) / 60.0
        if not name or name.startswith("(") or name[0] in "MTSFON":
            continue
        name = _ohne_null(name)
        if name == "G90":
            absolut = True
        elif name == "G91":
            absolut = False
        elif name in EBENEN:
            ebene = name
        elif name == "G98":
            rueckzug_auf_r = False
        elif name == "G99":
            rueckzug_auf_r = True
        elif name in ("G93", "G94"):
            invers = name == "G93"
        if name in OHNE_BEWEGUNG:
            continue

        if name in ("G0", "G1"):
            eilgang = name == "G0"
            neu, neu_rund = ziel(werte)
            # Wie weit dreht welche Rundachse (A, B, C ausgeschrieben – je Satz gefragt).
            ra, rb, rc = rund["A"], rund["B"], rund["C"]
            da, db, dc = neu_rund["A"] - ra, neu_rund["B"] - rb, neu_rund["C"] - rc
            dreht = max(abs(da), abs(db), abs(dc))
            if dreht > 1e-9 and bekannt():
                # Eine Rundachse dreht sich im Satz: Punkte in kleinen Schritten.
                schritte = max(1, math.ceil(dreht / DREH_SCHRITT))
                vx, vy, vz = lage["X"], lage["Y"], lage["Z"]
                nx, ny, nz = neu["X"], neu["Y"], neu["Z"]
                for k in range(1, schritte + 1):
                    t = k / schritte
                    punkt = (vx + t * (nx - vx), vy + t * (ny - vy), vz + t * (nz - vz))
                    zwischen = {"A": ra + t * da, "B": rb + t * db, "C": rc + t * dc}
                    yield _Schritt(
                        "punkt", punkt, zwischen, eilgang, vorschub, satz, invers, 1 / schritte
                    )
                lage, rund = neu, neu_rund
                continue
            lage, rund = neu, neu_rund
            if bekannt():
                punkt = (lage["X"], lage["Y"], lage["Z"])
                yield _Schritt("punkt", punkt, dict(rund), eilgang, vorschub, satz, invers)
        elif name in ("G2", "G3"):
            if not bekannt():
                lage, rund = ziel(werte)
                continue
            bogen = _bogen(lage, werte, ebene, name == "G3", absolut)
            lage, rund = ziel(werte)
            if bogen is not None:
                # Mit G93 zählt die Zeit des ganzen Bogens erst an seinem Ende.
                yield _Schritt("bogen", bogen, dict(rund), False, vorschub, satz, invers, 0.0)
            if bekannt():
                punkt = (lage["X"], lage["Y"], lage["Z"])
                yield _Schritt("punkt", punkt, dict(rund), False, vorschub, satz, invers)
        elif name in BOHRZYKLEN:
            if "Z" in werte:
                zyklus["Z"] = float(werte["Z"])
            if "R" in werte:
                zyklus["R"] = float(werte["R"])
            ausgang = lage["Z"]
            for buchstabe in ("X", "Y"):
                if buchstabe in werte:
                    lage[buchstabe] = float(werte[buchstabe])
            if lage["X"] is None or lage["Y"] is None or "Z" not in zyklus:
                continue
            # Über dem Loch und auf R im Eilgang, auf den Grund im Vorschub.
            hoehen = [
                (hoehe, eilgang)
                for hoehe, eilgang in (
                    (ausgang, True),
                    (zyklus.get("R"), True),
                    (zyklus["Z"], False),
                )
                if hoehe is not None
            ]
            for hoehe, eilgang in hoehen:
                punkt = (lage["X"], lage["Y"], hoehe)
                yield _Schritt("punkt", punkt, dict(rund), eilgang, vorschub, satz)
            lage["Z"] = zyklus.get("R") if rueckzug_auf_r or ausgang is None else ausgang
            if rueckzug and name in HERAUS_IM_VORSCHUB and zyklus.get("R") is not None:
                # Gewindebohren und Reiben fahren im Vorschub heraus, bis R.
                punkt = (lage["X"], lage["Y"], zyklus["R"])
                yield _Schritt("punkt", punkt, dict(rund), False, vorschub, satz)
            if rueckzug:
                punkt = (lage["X"], lage["Y"], lage["Z"])
                yield _Schritt("punkt", punkt, dict(rund), True, vorschub, satz, rueckzug=True)
        elif any(b in werte for b in ("X", "Y", "Z", *RUNDACHSEN)):
            unbekannt(name)


def _ohne_null(name):
    """„G01“ → „G1“, „G00“ → „G0“ – FreeCAD schreibt beides."""
    if len(name) > 2 and name[0] == "G" and name[1] == "0" and name[2].isdigit():
        return "G" + name[2:]
    return name


def _bogen(lage, werte, ebene, gegen_uhrzeiger, absolut):
    """Der Kreisbogen vom jetzigen Punkt zum Ziel (I/J/K ab dem Start oder R) – oder None."""
    erste, zweite, normale = EBENEN[ebene]
    index = {"X": 0, "Y": 1, "Z": 2}
    start = (lage["X"], lage["Y"], lage["Z"])
    ende = list(start)
    for buchstabe in ("X", "Y", "Z"):
        if buchstabe in werte:
            wert = float(werte[buchstabe])
            ende[index[buchstabe]] = wert if absolut else start[index[buchstabe]] + wert
    e, z, n = index[erste], index[zweite], index[normale]
    if MITTE[erste] in werte or MITTE[zweite] in werte:
        mitte_e = start[e] + float(werte.get(MITTE[erste], 0.0))
        mitte_z = start[z] + float(werte.get(MITTE[zweite], 0.0))
    elif "R" in werte:
        mitte = _mitte_aus_radius(
            (start[e], start[z]), (ende[e], ende[z]), float(werte["R"]), gegen_uhrzeiger
        )
        if mitte is None:
            return None
        mitte_e, mitte_z = mitte
    else:
        return None
    radius = math.hypot(start[e] - mitte_e, start[z] - mitte_z)
    if radius < 1e-9:
        return None
    winkel0 = math.atan2(start[z] - mitte_z, start[e] - mitte_e)
    winkel1 = math.atan2(ende[z] - mitte_z, ende[e] - mitte_e)
    if gegen_uhrzeiger:
        ueberstrichen = (winkel1 - winkel0) % (2 * math.pi)
    else:
        ueberstrichen = -((winkel0 - winkel1) % (2 * math.pi))
    if abs(ueberstrichen) < 1e-9:  # Start = Ende: ein Vollkreis
        ueberstrichen = 2 * math.pi if gegen_uhrzeiger else -2 * math.pi
    mitte = [0.0, 0.0, 0.0]
    mitte[e], mitte[z] = mitte_e, mitte_z
    return _Bogen(
        mitte=tuple(mitte),
        radius=radius,
        achsen=(e, z, n),
        winkel0=winkel0,
        winkel=ueberstrichen,
        hoehe0=start[n],
        steigung=ende[n] - start[n],
    )


def _mitte_aus_radius(start, ende, radius, gegen_uhrzeiger):
    """Mittelpunkt eines Kreises mit R: Negatives R heißt der Bogen über 180°."""
    dx, dy = ende[0] - start[0], ende[1] - start[1]
    sehne = math.hypot(dx, dy)
    if sehne < 1e-12 or sehne > 2 * abs(radius) + 1e-9:
        return None
    abstand = math.sqrt(max(radius * radius - sehne * sehne / 4, 0.0))
    # Links der Sehne (von Start nach Ende gesehen) liegt die Mitte eines
    # Bogens gegen den Uhrzeigersinn unter 180°.
    links = (-dy / sehne, dx / sehne)
    seite = 1.0 if gegen_uhrzeiger else -1.0
    if radius < 0:
        seite = -seite
    mitte_sehne = ((start[0] + ende[0]) / 2, (start[1] + ende[1]) / 2)
    return (
        mitte_sehne[0] + seite * abstand * links[0],
        mitte_sehne[1] + seite * abstand * links[1],
    )
