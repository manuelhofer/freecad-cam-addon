# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die Spannmittel (W-042; Manuel, 2026-10-31: „die halter oder aufnahmen einen eigenen knopf …
genau so spannmittel ... eine übersicht von spannmitteln die vorhanden sind … bei den
spannmittteln müsste man sich noch die gedanken machen wie man es macht das man definiert wie er
auf dem tisch aufgespannt ist ... denk dir was aus !“).

**Die Sammlung** (`Sammlung`) sind die Spannmittel, die es in der Werkstatt gibt – eine eigene
Datei neben der Werkzeugverwaltung. Jedes ist eine Beschreibung mit Maßen je Art (`ARTEN`,
`FELDER`): Schraubstock, Zentrischspanner, Dreibackenfutter, Spannpratzen, Nullpunktspannsystem,
Spannplatte. Daraus baut koerper() einen einfachen Körper – fürs Bild und die Kollision; die
Backen liegen am Rohteil an (W-020).

**Die Aufspannung** (`Aufspannung`) sagt, wie das Rohteil eines Jobs auf dem Tisch steht, in vier
Angaben, wie man sie an der Maschine einrichtet:

1. das Spannmittel (eine Kopie steht im Job, so geht die Datei mit auf einen anderen Rechner),
2. darunter, wenn es eins gibt, ein Unterbau – ein Nullpunktspannsystem oder eine Platte: Er hebt
   das Spannmittel um seine Höhe,
3. die Lage auf dem Tisch: X und Y des Bezugspunkts von der Werkstückaufnahme der Maschine aus
   (meist die Tischmitte) und die Drehung um Z in 90°-Schritten. Der Bezugspunkt ist beim
   Schraubstock die Mitte der festen Backe – sie bleibt stehen, wenn ein breiteres Teil kommt –,
   sonst die Mitte des Spannmittels,
4. die Spanntiefe: so viel vom Rohteil steckt in den Backen (bei Pratzen und Platten 0).

Im Bezug des Spannmittels liegt der Ursprung auf dem Tisch unter dem Bezugspunkt, x längs der
Backen, y quer dazu (die Spannrichtung), z nach oben. Beim Schraubstock liegt das Rohteil mit
seiner Seite an der festen Backe bei y 0, beim Zentrischspanner mittig. Daraus folgen der
Vorschlag für den Nullpunkt (nullpunkt_vorschlag) und der Körper im Job (koerper_im_job). Läuft
ohne Oberfläche.
"""

import copy
import json
import math
import os
import re
import textwrap
import time
import uuid
from dataclasses import dataclass, field

from .sprache import tr, verfuegbare_sprachen

DATEINAME = "spannmittel.json"
FORMAT = "camaddon-spannmittel"
VERSION = 1
EIGENSCHAFT = "CamAddonAufspannung"  # am Grundjob: die Aufspannung als JSON
GENAU = 1e-6

SCHRAUBSTOCK, ZENTRISCH, FUTTER, PRATZEN, NULLPUNKT, PLATTE = (
    "schraubstock",
    "zentrisch",
    "futter",
    "pratzen",
    "nullpunkt",
    "platte",
)
ARTEN = (SCHRAUBSTOCK, ZENTRISCH, FUTTER, PRATZEN, NULLPUNKT, PLATTE)  # Reihenfolge der Anzeige
UNTERBAU_ARTEN = (NULLPUNKT, PLATTE)  # was unter einem anderen Spannmittel stehen kann
MIT_BACKEN = (SCHRAUBSTOCK, ZENTRISCH, FUTTER)  # das Rohteil steckt in Backen (Spanntiefe)

# Die Maße je Art, in der Reihenfolge der Felder, mit Beispielwerten für ein neues (mm). Die
# Beispiele sind übliche Größen: ein Schraubstock mit 125er Backen, ein Zentrischspanner wie ein
# 5-Achs-Spanner mit 77er Backen, ein Futter Ø 160 …
FELDER = {
    SCHRAUBSTOCK: (
        ("backenbreite", 125.0),
        ("backenhoehe", 40.0),
        ("spannweite_min", 0.0),
        ("spannweite_max", 160.0),
        ("laenge", 420.0),
        ("breite", 125.0),
        ("hoehe", 115.0),
        ("spanntiefe", 10.0),
    ),
    ZENTRISCH: (
        ("backenbreite", 77.0),
        ("backenhoehe", 20.0),
        ("spannweite_min", 0.0),
        ("spannweite_max", 130.0),
        ("laenge", 210.0),
        ("breite", 77.0),
        ("hoehe", 100.0),
        ("spanntiefe", 3.0),
    ),
    FUTTER: (
        ("durchmesser", 160.0),
        ("hoehe", 80.0),
        ("backenhoehe", 30.0),
        ("backenbreite", 20.0),
        ("spannweite_min", 5.0),
        ("spannweite_max", 160.0),
        ("spanntiefe", 10.0),
    ),
    PRATZEN: (
        ("anzahl", 2.0),
        ("laenge", 100.0),
        ("breite", 30.0),
        ("dicke", 20.0),
        ("hoehe_max", 60.0),
        ("auflage", 10.0),
    ),
    NULLPUNKT: (
        ("durchmesser", 138.0),
        ("laenge", 0.0),
        ("breite", 0.0),
        ("hoehe", 40.0),
    ),
    PLATTE: (
        ("laenge", 400.0),
        ("breite", 300.0),
        ("hoehe", 60.0),
    ),
}
# So dick ist eine Backe (in y), als Anteil der Backenbreite, zwischen den Grenzen (mm) – die
# Kataloge nennen das nicht; für Bild und Kollision reicht es.
BACKE_ANTEIL = 0.2
BACKE_MIN, BACKE_MAX = 15.0, 40.0
FUTTERBACKE_LANG = 0.18  # Anteil am Futter-Ø: so lang ist eine Backe radial
SCHRAUBE_D = 14.0  # mm – die Schraube einer Pratze (M12 mit Mutter)
DREHUNGEN = (0, 90, 180, 270)  # Grad um Z
# Wie man die Lage an der Maschine sagt (Frage 7; Manuel, 2026-10-31: „man muss irgendwie
# entscheiden können wie der schraubstock auf der maschine steht ... mach nen vorschlag“): beim
# Schraubstock, wo die feste Backe liegt – im Bezug liegt sie bei −y, gedreht um θ zeigt sie nach
# (sin θ, −cos θ) –, sonst, in welcher Richtung die Backen spannen. Vorgabe: die feste Backe hinten
# (zur Maschine, der Griff zum Bediener), wie meist an einer senkrechten Fräse.
LAGEN_SCHRAUBSTOCK = (180, 0, 270, 90)  # hinten, vorn, links, rechts
LAGEN_SONST = (0, 90)  # spannt in Y, in X


_ART_TEXT = {
    SCHRAUBSTOCK: lambda: tr("sm.art.schraubstock"),
    ZENTRISCH: lambda: tr("sm.art.zentrisch"),
    FUTTER: lambda: tr("sm.art.futter"),
    PRATZEN: lambda: tr("sm.art.pratzen"),
    NULLPUNKT: lambda: tr("sm.art.nullpunkt"),
    PLATTE: lambda: tr("sm.art.platte"),
}


def art_text(art):
    """Der Name einer Art zum Lesen."""
    text = _ART_TEXT.get(art)
    return text() if text else art


def lagen(art):
    """Die Drehungen, die es für die Art zur Wahl gibt, die erste ist die Vorgabe."""
    return LAGEN_SCHRAUBSTOCK if art == SCHRAUBSTOCK else LAGEN_SONST


def lage_text(art, drehung):
    """„hinten (+Y, zur Maschine)“ – beim Schraubstock, wo die feste Backe liegt; sonst „in Y“."""
    if art == SCHRAUBSTOCK:
        return {
            180: tr("sm.lage.hinten"),
            0: tr("sm.lage.vorn"),
            270: tr("sm.lage.links"),
            90: tr("sm.lage.rechts"),
        }[drehung]
    return tr("sm.lage.x") if drehung in (90, 270) else tr("sm.lage.y")


# Je Maß die Beschriftung und der Tooltip – als Funktion, damit nur der eine gefragte Text gesucht
# wird: Das Fenster der Bearbeitung fragt beim Öffnen für jeden Katalogeintrag die fehlenden Maße
# (spannmittel.aus_katalog), das waren 70 000 Aufrufe von tr() statt 5 400.
_FELD_TEXT = {
    "backenbreite": lambda: tr("sm.feld.backenbreite"),
    "backenhoehe": lambda: tr("sm.feld.backenhoehe"),
    "spannweite_min": lambda: tr("sm.feld.spannweite_min"),
    "spannweite_max": lambda: tr("sm.feld.spannweite_max"),
    "laenge": lambda: tr("sm.feld.laenge"),
    "breite": lambda: tr("sm.feld.breite"),
    "hoehe": lambda: tr("sm.feld.hoehe"),
    "spanntiefe": lambda: tr("sm.feld.spanntiefe"),
    "durchmesser": lambda: tr("sm.feld.durchmesser"),
    "anzahl": lambda: tr("sm.feld.anzahl"),
    "dicke": lambda: tr("sm.feld.dicke"),
    "hoehe_max": lambda: tr("sm.feld.hoehe_max"),
    "auflage": lambda: tr("sm.feld.auflage"),
}

_FELD_HILFE = {
    "backenbreite": lambda: tr("sm.feld.backenbreite.tooltip"),
    "backenhoehe": lambda: tr("sm.feld.backenhoehe.tooltip"),
    "spannweite_min": lambda: tr("sm.feld.spannweite_min.tooltip"),
    "spannweite_max": lambda: tr("sm.feld.spannweite_max.tooltip"),
    "laenge": lambda: tr("sm.feld.laenge.tooltip"),
    "breite": lambda: tr("sm.feld.breite.tooltip"),
    "hoehe": lambda: tr("sm.feld.hoehe.tooltip"),
    "spanntiefe": lambda: tr("sm.feld.spanntiefe.tooltip"),
    "durchmesser": lambda: tr("sm.feld.durchmesser.tooltip"),
    "dicke": lambda: tr("sm.feld.dicke.tooltip"),
    "hoehe_max": lambda: tr("sm.feld.hoehe_max.tooltip"),
    "auflage": lambda: tr("sm.feld.auflage.tooltip"),
}


def feld_text(feld):
    """Die Beschriftung eines Maßes (FELDER)."""
    text = _FELD_TEXT.get(feld)
    return text() if text else feld


def feld_hilfe(feld):
    """Der Tooltip eines Maßes (FELDER)."""
    text = _FELD_HILFE.get(feld)
    return text() if text else ""


def _zahl(wert, standard=0.0):
    try:
        zahl = float(wert)
    except (TypeError, ValueError):
        return standard
    return zahl if math.isfinite(zahl) and zahl >= 0 else standard


@dataclass
class Spannmittel:
    """Ein Spannmittel – eine Beschreibung, kein einzelnes Stück."""

    kennung: str = field(default_factory=lambda: uuid.uuid4().hex)
    art: str = SCHRAUBSTOCK
    name: str = ""
    hersteller: str = ""
    bezeichnung: str = ""  # frei: Reihe, Bestellnummer …
    artikel: str = ""
    link: str = ""
    quelle: str = ""  # woher die Maße kommen (Katalog)
    masse: dict = field(default_factory=dict)

    def mass(self, feld):
        """Ein Maß in mm – eingetragen, sonst der Beispielwert der Art."""
        if feld in self.masse:
            return _zahl(self.masse[feld])
        return dict(FELDER.get(self.art, ())).get(feld, 0.0)

    @property
    def text(self):
        """Der Name zum Lesen: eingetragen, sonst Hersteller und Art."""
        if self.name:
            return self.name
        return " ".join(t for t in (self.hersteller, art_text(self.art)) if t)

    def als_dict(self):
        return {
            "kennung": self.kennung,
            "art": self.art,
            "name": self.name,
            "hersteller": self.hersteller,
            "bezeichnung": self.bezeichnung,
            "artikel": self.artikel,
            "link": self.link,
            "quelle": self.quelle,
            "masse": {k: float(v) for k, v in self.masse.items()},
        }

    @classmethod
    def aus_dict(cls, daten):
        art = daten.get("art")
        masse = daten.get("masse") or {}
        felder = dict(FELDER.get(art, ()))
        return cls(
            kennung=str(daten.get("kennung") or uuid.uuid4().hex),
            art=art if art in ARTEN else SCHRAUBSTOCK,
            name=str(daten.get("name") or ""),
            hersteller=str(daten.get("hersteller") or ""),
            bezeichnung=str(daten.get("bezeichnung") or ""),
            artikel=str(daten.get("artikel") or ""),
            link=str(daten.get("link") or ""),
            quelle=str(daten.get("quelle") or ""),
            masse={k: _zahl(v) for k, v in masse.items() if k in felder},
        )


def neu(art):
    """Ein neues Spannmittel der Art mit den Beispielmaßen."""
    return Spannmittel(art=art, masse=dict(FELDER[art]))


class BeschaedigteDatei(Exception):
    """Die Datei der Sammlung war unlesbar; sie liegt jetzt unter `beiseite`."""

    def __init__(self, fehler, beiseite):
        super().__init__(str(fehler))
        self.beiseite = beiseite


def datei_pfad():
    """Die Datei der Sammlung beim Benutzer – neben der Werkzeugverwaltung."""
    import FreeCAD

    return os.path.join(FreeCAD.getUserAppDataDir(), "CamAddon", DATEINAME)


class Sammlung:
    """Die Spannmittel der Werkstatt."""

    def __init__(self, spannmittel=None):
        self.spannmittel = list(spannmittel or [])

    def sortiert(self):
        """Nach Art (ARTEN), darin nach Namen."""
        return sorted(
            self.spannmittel,
            key=lambda s: (ARTEN.index(s.art) if s.art in ARTEN else 99, s.text.lower()),
        )

    def mit(self, kennung):
        return next((s for s in self.spannmittel if s.kennung == kennung), None)

    def dazu(self, spannmittel):
        """Nimmt ein Spannmittel auf; der Name bekommt eine Nummer, wenn es ihn schon gibt."""
        spannmittel.name = self._freier_name(spannmittel.text)
        self.spannmittel.append(spannmittel)
        return spannmittel

    def kopiere(self, spannmittel):
        kopie = Spannmittel.aus_dict(spannmittel.als_dict())
        kopie.kennung = uuid.uuid4().hex
        return self.dazu(kopie)

    def entferne(self, spannmittel):
        self.spannmittel.remove(spannmittel)

    def gleiches(self, spannmittel):
        """Ein Spannmittel mit demselben Hersteller und Namen – oder None (für den Katalog: was
        schon da ist, bleibt, wie es ist)."""
        return next(
            (
                s
                for s in self.spannmittel
                if s.hersteller == spannmittel.hersteller and s.name == spannmittel.name
            ),
            None,
        )

    def _freier_name(self, name):
        namen = {s.name for s in self.spannmittel}
        if name not in namen:
            return name
        nummer = 2
        while f"{name} ({nummer})" in namen:
            nummer += 1
        return f"{name} ({nummer})"

    def kopie(self):
        return copy.deepcopy(self)

    def als_dict(self):
        return {
            "format": FORMAT,
            "version": VERSION,
            "spannmittel": [s.als_dict() for s in self.spannmittel],
        }

    def gleich(self, andere):
        return self.als_dict() == andere.als_dict()

    @classmethod
    def aus_dict(cls, daten):
        return cls([Spannmittel.aus_dict(d) for d in daten.get("spannmittel") or []])

    def speichern(self, pfad=None):
        """Erst in eine Zwischendatei, dann ersetzen; die vorige Fassung bleibt als .bak."""
        pfad = pfad or datei_pfad()
        os.makedirs(os.path.dirname(pfad), exist_ok=True)
        zwischen = pfad + ".neu"
        with open(zwischen, "w", encoding="utf-8") as datei:
            json.dump(self.als_dict(), datei, ensure_ascii=False, indent=1)
        if os.path.exists(pfad):
            os.replace(pfad, pfad + ".bak")
        os.replace(zwischen, pfad)

    @classmethod
    def laden(cls, pfad=None):
        """Liest die Sammlung; ohne Datei ist sie leer. Eine unlesbare Datei wird beiseitegelegt
        (BeschaedigteDatei)."""
        pfad = pfad or datei_pfad()
        if not os.path.exists(pfad):
            return cls()
        try:
            with open(pfad, encoding="utf-8") as datei:
                daten = json.load(datei)
            if not isinstance(daten, dict):
                raise ValueError("kein JSON-Objekt")
            return cls.aus_dict(daten)
        except (OSError, ValueError) as fehler:
            beiseite = f"{pfad}.defekt-{time.strftime('%Y%m%d-%H%M%S')}"
            os.replace(pfad, beiseite)
            raise BeschaedigteDatei(fehler, beiseite) from None


# --- Aufspannung -------------------------------------------------------------------------------


@dataclass
class Aufspannung:
    """Wie das Rohteil eines Jobs auf dem Tisch steht (siehe oben)."""

    spannmittel: Spannmittel = None
    unterbau: Spannmittel = None
    x: float = 0.0  # mm, der Bezugspunkt von der Werkstückaufnahme aus
    y: float = 0.0
    drehung: int = 0  # Grad um Z (DREHUNGEN)
    spanntiefe: float = -1.0  # mm im Spannmittel; < 0: die des Spannmittels

    @property
    def tiefe(self):
        """So viel steckt vom Rohteil in den Backen (mm); 0 ohne Backen."""
        if self.spannmittel is None or self.spannmittel.art not in MIT_BACKEN:
            return 0.0
        tiefe = self.spanntiefe if self.spanntiefe >= 0 else self.spannmittel.mass("spanntiefe")
        return min(tiefe, self.spannmittel.mass("backenhoehe"))

    @property
    def unterbau_hoehe(self):
        return self.unterbau.mass("hoehe") if self.unterbau is not None else 0.0

    def als_dict(self):
        return {
            "spannmittel": self.spannmittel.als_dict() if self.spannmittel else None,
            "unterbau": self.unterbau.als_dict() if self.unterbau else None,
            "x": self.x,
            "y": self.y,
            "drehung": self.drehung,
            "spanntiefe": self.spanntiefe,
        }

    @classmethod
    def aus_dict(cls, daten):
        spannmittel = daten.get("spannmittel")
        unterbau = daten.get("unterbau")
        drehung = int(_zahl(daten.get("drehung"), 0.0)) % 360
        return cls(
            Spannmittel.aus_dict(spannmittel) if isinstance(spannmittel, dict) else None,
            Spannmittel.aus_dict(unterbau) if isinstance(unterbau, dict) else None,
            _vorzeichen(daten.get("x")),
            _vorzeichen(daten.get("y")),
            drehung if drehung in DREHUNGEN else 0,
            float(daten.get("spanntiefe", -1.0) if _ist_zahl(daten.get("spanntiefe")) else -1.0),
        )


def _ist_zahl(wert):
    try:
        return math.isfinite(float(wert))
    except (TypeError, ValueError):
        return False


def _vorzeichen(wert):
    return float(wert) if _ist_zahl(wert) else 0.0


def aufspannung(job):
    """Die Aufspannung des Jobs – bei einer geschwenkten Ebene die ihres Grundjobs –, oder None."""
    from . import reichweite as rw

    grund = rw.grundjob_von(job)
    text = getattr(grund, EIGENSCHAFT, "") or ""
    if not text:
        return None
    try:
        daten = json.loads(text)
    except ValueError:
        return None
    auf = Aufspannung.aus_dict(daten) if isinstance(daten, dict) else None
    return auf if auf is not None and auf.spannmittel is not None else None


def setze(job, auf):
    """Trägt die Aufspannung am Job ein (None: entfernt sie). Die Spanntiefe gilt auch für die
    Prüfung „von unten gespannt“ (spannung.gespannt)."""
    from . import spannung

    if auf is None:
        if EIGENSCHAFT in job.PropertiesList:
            job.removeProperty(EIGENSCHAFT)
        return
    if EIGENSCHAFT not in job.PropertiesList:
        job.addProperty("App::PropertyString", EIGENSCHAFT, "CAM-Addon", tr("sm.eigenschaft"))
        job.setEditorMode(EIGENSCHAFT, 2)
    text = json.dumps(auf.als_dict(), ensure_ascii=False)
    if getattr(job, EIGENSCHAFT) != text:
        setattr(job, EIGENSCHAFT, text)
    if auf.spannmittel.art in MIT_BACKEN:
        spannung.setze(job, auf.tiefe)
    elif spannung.EIGENSCHAFT in job.PropertiesList:
        spannung.setze(job, 0.0)


# --- Maße am Rohteil ---------------------------------------------------------------------------


def _quer(box, drehung):
    """(längs der Backen, quer – die Spannweite) des Rohteils im Bezug des Spannmittels."""
    if drehung in (90, 270):
        return box.YLength, box.XLength
    return box.XLength, box.YLength


def backe_dicke(sm):
    return max(BACKE_MIN, min(BACKE_MAX, BACKE_ANTEIL * sm.mass("backenbreite")))


def auflage(auf, box):
    """Wo die Unterseite des Rohteils liegt (mm über dem Tisch, mit Unterbau)."""
    sm = auf.spannmittel
    unten = auf.unterbau_hoehe
    if sm.art in (SCHRAUBSTOCK, ZENTRISCH):
        return unten + sm.mass("hoehe") - auf.tiefe
    if sm.art == FUTTER:
        return unten + sm.mass("hoehe") + sm.mass("backenhoehe") - auf.tiefe
    if sm.art in (NULLPUNKT, PLATTE):
        return unten + sm.mass("hoehe")
    return unten  # Pratzen: auf dem Tisch oder dem Unterbau


def rohteil_mitte(auf, box):
    """Die Mitte der Unterseite des Rohteils im Bezug des Spannmittels (x, y, z)."""
    _laengs, quer = _quer(box, auf.drehung)
    y = quer / 2.0 if auf.spannmittel.art == SCHRAUBSTOCK else 0.0
    return (0.0, y, auflage(auf, box))


def _drehen(x, y, grad):
    w = math.radians(grad)
    return x * math.cos(w) - y * math.sin(w), x * math.sin(w) + y * math.cos(w)


def nullpunkt_vorschlag(auf, box):
    """Der Nullpunkt des Jobs von der Werkstückaufnahme aus (x, y, z), wenn das Rohteil mit der
    Hüllbox `box` (im Job) so aufgespannt ist: Seine Unterseite liegt auf der Auflage, seine Mitte
    da, wo das Spannmittel sie hält."""
    mx, my, mz = rohteil_mitte(auf, box)
    dx, dy = _drehen(mx, my, auf.drehung)
    return (
        auf.x + dx - box.Center.x,
        auf.y + dy - box.Center.y,
        mz - box.ZMin,
    )


def hinweise(auf, box):
    """Sätze, wenn das Rohteil nicht in das Spannmittel passt – sonst eine leere Liste."""
    sm = auf.spannmittel
    saetze = []
    laengs, quer = _quer(box, auf.drehung)
    if sm.art in MIT_BACKEN:
        weite = max(laengs, quer) if sm.art == FUTTER else quer
        if weite > sm.mass("spannweite_max") + GENAU:
            saetze.append(
                tr("sm.hinweis.zu_breit", breite=_mm(weite), weite=_mm(sm.mass("spannweite_max")))
            )
        elif weite < sm.mass("spannweite_min") - GENAU:
            saetze.append(
                tr("sm.hinweis.zu_schmal", breite=_mm(weite), weite=_mm(sm.mass("spannweite_min")))
            )
        if auf.tiefe >= box.ZLength - GENAU:
            saetze.append(tr("sm.hinweis.ganz_drin", tiefe=_mm(auf.tiefe)))
        if auf.spanntiefe > sm.mass("backenhoehe") + GENAU:
            saetze.append(tr("sm.hinweis.tiefer_als_backen", backen=_mm(sm.mass("backenhoehe"))))
    if sm.art == PRATZEN and box.ZLength > sm.mass("hoehe_max") + GENAU:
        saetze.append(
            tr("sm.hinweis.pratzen_hoch", hoehe=_mm(box.ZLength), hoch=_mm(sm.mass("hoehe_max")))
        )
    return saetze


def passt(spannmittel, box):
    """(Drehung, in der es das Rohteil mit der Hüllbox `box` nimmt – oder None; die Sätze, warum
    nicht, aus der ersten Lage). Plan C6: Manuel, 2026-10-31: „vorschläge … wo das bauteil
    reinpassen würde vom spannmitel her ... aber halt eine auswahl geben“."""
    erste = []
    for grad in lagen(spannmittel.art):
        saetze = hinweise(Aufspannung(spannmittel, drehung=grad), box)
        if not saetze:
            return grad, []
        erste = erste or saetze
    return None, erste


def aus_dem_katalog(box, anzahl=3, arten=(SCHRAUBSTOCK, ZENTRISCH)):
    """Bis zu `anzahl` Spannmittel aus dem Katalog der Hersteller, die das Rohteil nehmen – die
    kleinsten (Spannweite) zuerst, je Hersteller eins (für „in der Sammlung passt keins“)."""
    kandidaten = []
    for reihe in katalog_reihen():
        if reihe.art not in arten:
            continue
        for groesse in reihe.groessen:
            s = aus_katalog(reihe, groesse)
            if passt(s, box)[0] is not None:
                kandidaten.append((s.mass("spannweite_max"), s))
    kandidaten.sort(key=lambda k: k[0])
    ergebnis, hersteller = [], set()
    for _weite, s in kandidaten:
        if s.hersteller not in hersteller:
            hersteller.add(s.hersteller)
            ergebnis.append(s)
        if len(ergebnis) >= anzahl:
            break
    return ergebnis


def _mm(wert):
    from . import einheiten

    return f"{einheiten.text(wert, einheiten.LAENGE)} {einheiten.einheit(einheiten.LAENGE)}"


# --- Körper ------------------------------------------------------------------------------------


def koerper(auf, box):
    """Das Spannmittel (mit Unterbau) im Bezug des Spannmittels als ein Körper (Part.Shape), die
    Backen am Rohteil mit der Hüllbox `box` – fürs Bild und die Kollision."""
    import FreeCAD
    import Part

    teile = []
    if auf.unterbau is not None:
        # Mittig unter dem Grundkörper – beim Schraubstock liegt der Bezug an der festen Backe.
        mitte = _teile(auf.spannmittel, auf, box, 0.0)[0].BoundBox.Center
        for teil in _teile(auf.unterbau, Aufspannung(auf.unterbau), box, 0.0):
            teil.translate(FreeCAD.Vector(mitte.x, mitte.y, 0.0))
            teile.append(teil)
    teile += _teile(auf.spannmittel, auf, box, auf.unterbau_hoehe)
    return Part.makeCompound(teile)


def _box(x0, x1, y0, y1, z0, z1):
    import FreeCAD
    import Part

    return Part.makeBox(
        max(x1 - x0, 0.01), max(y1 - y0, 0.01), max(z1 - z0, 0.01), FreeCAD.Vector(x0, y0, z0)
    )


def _zylinder(radius, z0, z1, x=0.0, y=0.0):
    import FreeCAD
    import Part

    return Part.makeCylinder(max(radius, 0.01), max(z1 - z0, 0.01), FreeCAD.Vector(x, y, z0))


def _teile(sm, auf, box, z):
    """Die Teile eines Spannmittels, unten bei `z`."""
    import FreeCAD

    laengs, quer = _quer(box, auf.drehung)
    if sm.art in (SCHRAUBSTOCK, ZENTRISCH):
        b = sm.mass("backenbreite")
        breite = max(sm.mass("breite"), b)
        hoehe = sm.mass("hoehe")
        hb = min(sm.mass("backenhoehe"), hoehe)
        dicke = backe_dicke(sm)
        laenge = max(sm.mass("laenge"), quer + 2 * dicke)
        if sm.art == SCHRAUBSTOCK:
            y0, y1 = -dicke, -dicke + laenge
            backen = ((-dicke, 0.0), (quer, quer + dicke))
        else:
            y0, y1 = -laenge / 2.0, laenge / 2.0
            backen = ((-quer / 2.0 - dicke, -quer / 2.0), (quer / 2.0, quer / 2.0 + dicke))
        teile = [_box(-breite / 2, breite / 2, y0, y1, z, z + hoehe - hb)]
        teile += [_box(-b / 2, b / 2, a, e, z + hoehe - hb, z + hoehe) for a, e in backen]
        return teile
    if sm.art == FUTTER:
        d = sm.mass("durchmesser")
        hoehe = sm.mass("hoehe")
        hb = sm.mass("backenhoehe")
        bb = sm.mass("backenbreite")
        radius = max(laengs, quer) / 2.0
        lang = FUTTERBACKE_LANG * d
        teile = [_zylinder(d / 2, z, z + hoehe)]
        for winkel in (90.0, 210.0, 330.0):
            backe = _box(radius, radius + lang, -bb / 2, bb / 2, z + hoehe, z + hoehe + hb)
            backe.rotate(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(0, 0, 1), winkel)
            teile.append(backe)
        return teile
    if sm.art == PRATZEN:
        oben = z + box.ZLength
        lang, breit, dick = sm.mass("laenge"), sm.mass("breite"), sm.mass("dicke")
        ueber = sm.mass("auflage")
        anzahl = 4 if sm.mass("anzahl") >= 4 else 2
        teile = []
        for seite in (-1.0, 1.0):
            rand = seite * laengs / 2.0
            innen, aussen = rand - seite * ueber, rand - seite * ueber + seite * lang
            x0, x1 = min(innen, aussen), max(innen, aussen)
            ys = (0.0,) if anzahl == 2 else (-quer / 4.0, quer / 4.0)
            for y in ys:
                teile.append(_box(x0, x1, y - breit / 2, y + breit / 2, oben, oben + dick))
                mitte = (innen + aussen) / 2.0
                teile.append(_zylinder(SCHRAUBE_D / 2, z, oben + dick + 15.0, mitte, y))
        return teile
    if sm.art == NULLPUNKT and sm.mass("durchmesser") > 0 and not sm.mass("laenge"):
        return [_zylinder(sm.mass("durchmesser") / 2, z, z + sm.mass("hoehe"))]
    laenge = sm.mass("laenge") or sm.mass("durchmesser")
    breite = sm.mass("breite") or laenge
    return [_box(-laenge / 2, laenge / 2, -breite / 2, breite / 2, z, z + sm.mass("hoehe"))]


def koerper_im_job(job):
    """Das Spannmittel des Jobs in Koordinaten des Grundjobs, die Backen am Rohteil – None ohne
    Aufspannung oder Rohteil."""

    from . import reichweite as rw

    auf = aufspannung(job)
    stock = getattr(rw.grundjob_von(job), "Stock", None)
    rohteil = getattr(stock, "Shape", None)
    if auf is None or rohteil is None or rohteil.isNull():
        return None
    return _um_den_kasten(auf, rohteil.BoundBox)


def koerper_am_kasten(auf, kasten):
    """Das Spannmittel der Aufspannung `auf` um den Kasten (xmin, ymin, zmin, xmax, ymax, zmax),
    die Backen an ihm – wie koerper_im_job, bevor es einen Job gibt (Schritt 1 des Assistenten
    zeigt so, worin das Teil gleich steckt)."""
    import FreeCAD

    return _um_den_kasten(auf, FreeCAD.BoundBox(*[float(wert) for wert in kasten]))


def _um_den_kasten(auf, box):
    import FreeCAD

    form = koerper(auf, box)
    mx, my, mz = rohteil_mitte(auf, box)
    platz = FreeCAD.Placement()
    platz.Rotation = FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1), auf.drehung)
    gedreht = platz.Rotation.multVec(FreeCAD.Vector(mx, my, mz))
    platz.Base = FreeCAD.Vector(box.Center.x, box.Center.y, box.ZMin) - gedreht
    form.Placement = platz.multiply(form.Placement)
    return form


def beschreibung(auf, tr=tr):
    """Ein Satz fürs Einrichtblatt: „Gressel C2 125, auf Nullpunkt …, bei X 0 mm, Y −50 mm, feste
    Backe hinten, 8 mm gespannt“; `tr` in der Sprache des Blatts."""
    teile = [auf.spannmittel.text]
    if auf.unterbau is not None:
        teile.append(tr("sm.beschreibung.auf", unterbau=auf.unterbau.text))
    teile.append(tr("sm.beschreibung.lage", x=_mm(auf.x), y=_mm(auf.y)))
    if auf.spannmittel.art == SCHRAUBSTOCK:
        lage = {180: "hinten", 0: "vorn", 270: "links", 90: "rechts"}[auf.drehung]
        teile.append(
            {
                "hinten": tr("sm.beschreibung.backe_hinten"),
                "vorn": tr("sm.beschreibung.backe_vorn"),
                "links": tr("sm.beschreibung.backe_links"),
                "rechts": tr("sm.beschreibung.backe_rechts"),
            }[lage]
        )
    elif auf.drehung in (90, 270):
        teile.append(tr("sm.beschreibung.in_x"))
    if auf.tiefe > 0:
        teile.append(tr("sm.beschreibung.gespannt", tiefe=_mm(auf.tiefe)))
    return ", ".join(teile)


# --- Katalog der Hersteller --------------------------------------------------------------------

KATALOG = "spannmittel_daten"  # der Ordner der Reihen (katalog)
# So heißen die Maße in manchen Katalogdateien.
_ANDERE_NAMEN = {"spann_min": "spannweite_min", "spann_max": "spannweite_max"}


def katalog_reihen():
    """Die Reihen der Hersteller (katalog.Reihe), nur die mit einer bekannten Art."""
    from . import katalog

    return [r for r in katalog.reihen(KATALOG) if r.art in ARTEN]


def aus_katalog(reihe, groesse):
    """Ein Spannmittel aus einer Größe einer Reihe. Was der Katalog nicht nennt, bekommt den
    Beispielwert der Art, und die Quelle sagt welche."""
    masse = {_ANDERE_NAMEN.get(k, k): v for k, v in groesse["masse"].items()}
    if "hoehe" not in masse and "koerperhoehe" in masse and reihe.art in (SCHRAUBSTOCK, ZENTRISCH):
        # ohne Backenhöhe mit der Beispiel-Backenhöhe – die Quelle nennt sie dann als geschätzt
        backen = masse.get("backenhoehe", dict(FELDER[reihe.art])["backenhoehe"])
        masse["hoehe"] = masse["koerperhoehe"] + backen
    felder = dict(FELDER[reihe.art])
    if reihe.art == NULLPUNKT and "laenge" in masse and "durchmesser" not in masse:
        masse["durchmesser"] = 0.0  # eckig
    fehlt = [f for f in felder if f not in masse]
    quelle = reihe.quelle
    if fehlt:
        quelle = tr(
            "sm.katalog.geschaetzt",
            quelle=quelle,
            felder=", ".join(feld_text(f) for f in fehlt),
        ).strip()
    return Spannmittel(
        art=reihe.art,
        name=_name(reihe.hersteller, groesse["name"]),
        hersteller=reihe.hersteller,
        bezeichnung=reihe.titel,
        artikel=groesse["artikel"],
        link=groesse["link"] or reihe.link,
        quelle=quelle,
        masse={f: masse.get(f, wert) for f, wert in felder.items()},
    )


def quelle_kurz(quelle):
    """Where the sizes come from, in a few words: the catalogue page. Which of its columns became
    which size is for the tooltip – but that a size is only an example value always stays."""
    geschaetzt = ""
    for sprache in verfuegbare_sprachen():  # saved in the language of that day
        marke = tr("sm.katalog.geschaetzt", sprache=sprache, quelle="", felder="")
        if marke in quelle:
            quelle, rest = quelle.split(marke, 1)
            geschaetzt = marke + rest
            break
    kurz = re.split(r":\s|;\s|\.\s(?=[A-ZÄÖÜ])", quelle, maxsplit=1)[0]
    kurz = textwrap.shorten(kurz, 140, placeholder=" …")
    return kurz + geschaetzt


def _name(hersteller, name):
    """„Gressel C2 125“ – ohne den Hersteller doppelt, wenn die Größe ihn schon nennt."""
    if not hersteller or name.lower().startswith(hersteller.lower().split()[0]):
        return name
    return f"{hersteller} {name}"


def katalog_hinzufuegen(sammlung, auswahl):
    """Nimmt die gewählten Größen in die Sammlung (katalog.auswahl_aufloesen); was es schon gibt
    (gleicher Hersteller und Name), bleibt, wie es ist. Gespeichert wird hier nichts."""
    from . import katalog

    bericht = katalog.Bericht()
    for reihe, groesse in katalog.auswahl_aufloesen(katalog_reihen(), auswahl):
        neu_ = aus_katalog(reihe, groesse)
        if sammlung.gleiches(neu_) is not None:
            bericht.schon_da.append(neu_.name)
            continue
        bericht.neu.append(sammlung.dazu(neu_))
    return bericht
