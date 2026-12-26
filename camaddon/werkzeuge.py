# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die Werkzeugbibliothek des Benutzers (W-002): Werkzeuge und eigene Werkstoffe.

Gespeichert wird als JSON unter FreeCAD.getUserAppDataDir()/CamAddon/ – für
das Parameter-System von FreeCAD ist eine Bibliothek zu groß (Arbeitsregeln,
Abschnitt 7), und dort überlebt sie jedes Update des Addons. Der Dialog
(gui_werkzeuge.py) bearbeitet eine Kopie und speichert erst bei OK oder
Übernehmen.

Läuft ohne Oberfläche.
"""

import copy
import dataclasses
import json
import os
import re
import time
import uuid
from dataclasses import dataclass, field

import FreeCAD

from . import einheiten
from . import halter as hl
from . import werkstoffe as ws
from .sprache import tr

FORMAT = 1  # steigt, wenn sich der Aufbau der Datei so ändert, dass alte umgestellt werden müssen
DATEINAME = "werkzeugverwaltung.json"

# Arten von Werkzeugen – gespeichert als diese festen Wörter; die ganze
# Liste mit Maßen und Beispielen steht in ARTDATEN (Spezifikation
# Werkzeugarten, Abschnitt 2).
SCHAFTFRAESER = "schaftfraeser"
KUGELFRAESER = "kugelfraeser"
TORUSFRAESER = "torusfraeser"
KONIKFRAESER = "konikfraeser"
SCHWALBENSCHWANZFRAESER = "schwalbenschwanzfraeser"
LOLLIPOPFRAESER = "lollipopfraeser"
FASENFRAESER = "fasenfraeser"
ENTGRATER = "entgrater"  # Vor- und Rückwärtsentgrater: Kegel nach unten und nach oben
# Was mit einem Kegel nach unten fast – überall, wo ein Fasenfräser gefragt ist.
FASEND = (FASENFRAESER, ENTGRATER)
RADIENFRAESER = "radienfraeser"
PLANFRAESER = "planfraeser"
NUTENFRAESER = "nutenfraeser"
FORMFRAESER = "formfraeser"
GEWINDEFRAESER = "gewindefraeser"
BOHRER = "bohrer"
ZENTRIERBOHRER = "zentrierbohrer"
NC_ANBOHRER = "nc_anbohrer"
GEWINDEBOHRER_RECHTS = "gewindebohrer_rechts"
GEWINDEBOHRER_LINKS = "gewindebohrer_links"
KEGELSENKER = "kegelsenker"
FLACHSENKER = "flachsenker"
REIBAHLE = "reibahle"
BOHRSTANGE = "bohrstange"
AUSSPINDELWERKZEUG = "ausspindelwerkzeug"
DREHWERKZEUG = "drehwerkzeug"
EINSTECHWERKZEUG = "einstechwerkzeug"
# Ein Werkzeug, das in der Frässpindel steht und gezogen wird: Hobeln/Stoßen einer Dichtnut
# (hobeln_bahn; Manuel, 2026-11-14: „ein "stech" oder "scharb" werkzeug“). Die Spindel dreht nicht,
# sie stellt die Schneide in Fahrtrichtung.
STOSSWERKZEUG = "stosswerkzeug"
GEWINDEDREHWERKZEUG = "gewindedrehwerkzeug"
TASTER = "taster"
# Gespeicherte Wörter, die es nicht mehr gibt -> heutige Art. Bis
# P-2026-09-26-54 hieß der Kugelfräser „Radiusfräser“; ein Radienfräser ist
# aber eine andere Art (Spezifikation Werkzeugarten, Abschnitt 1).
ALTE_ARTEN = {"radiusfraeser": KUGELFRAESER}

# Gruppen in der Auswahl – nicht gespeichert.
GRUPPE_FRAESEN = "fraesen"
GRUPPE_BOHREN = "bohren"
GRUPPE_DREHEN = "drehen"
GRUPPE_ANTASTEN = "antasten"
GRUPPEN = (GRUPPE_FRAESEN, GRUPPE_BOHREN, GRUPPE_DREHEN, GRUPPE_ANTASTEN)

# Die Maße, die eine Art haben kann: Längen in mm, Winkel in Grad, die
# Steigung in mm (gezeigt in inch als Gänge je Zoll).
LAENGEN_FELDER = (
    "durchmesser",
    "schneidenlaenge",
    "gesamtlaenge",
    "schaft",
    "eckradius",
    "spitzen_d",
    "hals_d",
    "hals_laenge",
    "auskragung",  # N: Schneidenlänge + Hals – ein Feld der Oberfläche (Werkzeug.auskragung)
    "profilradius",
    "schneidenbreite",
    "stechtiefe",
    "klingenlaenge",
    "klingenradius",
)
WINKEL_FELDER = (
    "eintauchwinkel",
    "spitzenwinkel",
    "kegelwinkel",
    "flankenwinkel",
    "einstellwinkel",
    "plattenwinkel",
    "spindelwinkel",
    "freiwinkel",
)
STEIGUNG = "steigung"
ZAHLEN_FELDER = LAENGEN_FELDER + WINKEL_FELDER + (STEIGUNG,)
# Wie ein Drehwerkzeug die Platte trägt – gespeichert als diese Wörter; leer = unbekannt.
RECHTS, LINKS, NEUTRAL = "rechts", "links", "neutral"
AUSFUEHRUNGEN = (RECHTS, LINKS, NEUTRAL)
# Wie die Spindel dreht, damit das Werkzeug schneidet (Manuel, 2026-10-02): RECHTS (M3, die
# Regel) oder LINKS (M4); leer = wie bei der Art üblich (dreht_links).
DREHRICHTUNG = "drehrichtung"
DREHRICHTUNGEN = (RECHTS, LINKS)
# Ein Gewindebohrer schneidet das Gewinde oder formt es spanlos (Gewindeformer) – davon hängt sein
# Kernloch ab (gewinde.kernbereich). Kein eigenes Feld: es steht in den Fähigkeiten (Werkzeug.formt).
FORMT = "formt"

VHM, HSS = "vhm", "hss"
WSP = "wsp"  # Wendeplatten (Hartmetall) auf einem Grundkörper – rechnet wie VHM
# Spitzenwinkel eines Bohrers, wenn keiner eingetragen ist: üblich für Spiralbohrer.
SPITZENWINKEL_BOHRER = 118.0  # Grad
SCHNEIDSTOFFE = (VHM, HSS, WSP)
# Was ein Werkzeug laut Hersteller kann (Werkzeugkiste, Format Abschnitt 3a; Manuel, 2026-10-31:
# „das wir wissen welche werkzeuge es auf dem markt gibt und was sie können“) – Name → Typ. Daran
# wählt das Addon später den Weg (vorbohren, Helix, Bohrfräsen, Tauchfräsen) und schlägt Werkzeuge
# vor. Fehlt ein Eintrag, ist es unbekannt.
# Nach der Recherche 2026-10-31 (Manuel: „man muss klären wie die bohrfräsen definieren“):
# „bohrfraesen“ ist ein Fräser, der helikal ins Volle darf (Tungaloy „Drilling (Helical feed)“,
# Ingersoll „Bohrzirkularfräsen“), im Ø-Fenster helix_d_min … helix_d_max; „zirkularfraesen“ nur
# auf der Kreisbahn (Hoffmann FZI, aufweiten); Wendeplattenbohrer sagen statt dessen, wofür sie
# taugen („bohrverwendung“: brillenbohrung, schraeg_anbohren, querbohren …).
FAEHIGKEITEN = {
    "mittenschneidend": bool,
    "bohrfraesen": bool,
    "helix_d_min": float,
    "helix_d_max": float,
    "zirkularfraesen": bool,
    "rampenwinkel_max": float,
    "bohrverwendung": list,
    "tauchfraesen": bool,
    "hochvorschub": bool,
    "wendeplatten": bool,
    "kuehlung_innen": bool,
    "max_eintauchtiefe": float,
    "seitlich_versetzt": float,
    "bohrtiefe_d": float,
    "platte": str,
    "einsatzzweck": str,
    "werkstoffe": list,
    FORMT: bool,  # Gewindeformer (nennt_former, Werkzeug.formt)
}


def faehigkeit_lesen(name, wert):
    """Ein Wert für FAEHIGKEITEN[name] – oder None, wenn er nicht passt."""
    typ = FAEHIGKEITEN.get(name)
    if typ is bool:
        return wert if isinstance(wert, bool) else None
    if typ is float:
        ok = isinstance(wert, (int, float)) and not isinstance(wert, bool) and wert >= 0
        return float(wert) if ok else None
    if typ is str:
        return str(wert).strip() or None if isinstance(wert, (str, int, float)) else None
    if typ is list:
        if isinstance(wert, str):
            wert = [w.strip() for w in wert.split(",")]
        return [str(w) for w in wert if str(w).strip()] or None if isinstance(wert, list) else None
    return None


# Steht in der Werkstoff-Auswahl für „Alle Werkstoffe“: Werte, die für jeden
# Werkstoff gelten, der keine eigenen hat.
ALLE = "*"

# Einsätze – wie ein Werkzeug arbeitet; gespeichert als diese festen Wörter.
VOLLNUT = "vollnut"
SCHRUPPEN = "schruppen"
DYNAMISCH = "dynamisch"  # kleines ae, großes ap: trochoidal, HPC, adaptiv
SCHLICHTEN = "schlichten"
BOHREN = "bohren"
EIGEN = "eigen"
# Seit P-2026-09-26-58, je nach Werkzeugart (Spezifikation Werkzeugarten, 5).
PLANEN = "planen"
FASEN = "fasen"
VERRUNDEN = "verrunden"
GEWINDEFRAESEN = "gewindefraesen"
ZENTRIEREN = "zentrieren"
SENKEN = "senken"
REIBEN = "reiben"
GEWINDEBOHREN = "gewindebohren"
AUSDREHEN = "ausdrehen"
# Seit 2026-11-14 (Dichtnut hobeln): das Stoßwerkzeug – vc ist die Hubgeschwindigkeit, ap die
# Zustellung je Umlauf; die Spindel steht (schnittdaten.rechne: n = 0, vf = vc · 1000).
HOBELN = "hobeln"
EINSATZARTEN = (
    VOLLNUT,
    SCHRUPPEN,
    DYNAMISCH,
    SCHLICHTEN,
    BOHREN,
    PLANEN,
    FASEN,
    VERRUNDEN,
    GEWINDEFRAESEN,
    ZENTRIEREN,
    SENKEN,
    REIBEN,
    GEWINDEBOHREN,
    AUSDREHEN,
    HOBELN,
    EIGEN,
)


def datei_pfad():
    """Die Datei der Bibliothek beim Benutzer."""
    return os.path.join(FreeCAD.getUserAppDataDir(), "CamAddon", DATEINAME)


_ART_TEXT = {
    SCHAFTFRAESER: lambda: tr("wv.art.schaftfraeser"),
    KUGELFRAESER: lambda: tr("wv.art.kugelfraeser"),
    TORUSFRAESER: lambda: tr("wv.art.torusfraeser"),
    KONIKFRAESER: lambda: tr("wv.art.konikfraeser"),
    SCHWALBENSCHWANZFRAESER: lambda: tr("wv.art.schwalbenschwanzfraeser"),
    LOLLIPOPFRAESER: lambda: tr("wv.art.lollipopfraeser"),
    FASENFRAESER: lambda: tr("wv.art.fasenfraeser"),
    ENTGRATER: lambda: tr("wv.art.entgrater"),
    RADIENFRAESER: lambda: tr("wv.art.radienfraeser"),
    PLANFRAESER: lambda: tr("wv.art.planfraeser"),
    NUTENFRAESER: lambda: tr("wv.art.nutenfraeser"),
    FORMFRAESER: lambda: tr("wv.art.formfraeser"),
    GEWINDEFRAESER: lambda: tr("wv.art.gewindefraeser"),
    BOHRER: lambda: tr("wv.art.bohrer"),
    ZENTRIERBOHRER: lambda: tr("wv.art.zentrierbohrer"),
    NC_ANBOHRER: lambda: tr("wv.art.nc_anbohrer"),
    GEWINDEBOHRER_RECHTS: lambda: tr("wv.art.gewindebohrer_rechts"),
    GEWINDEBOHRER_LINKS: lambda: tr("wv.art.gewindebohrer_links"),
    KEGELSENKER: lambda: tr("wv.art.kegelsenker"),
    FLACHSENKER: lambda: tr("wv.art.flachsenker"),
    REIBAHLE: lambda: tr("wv.art.reibahle"),
    BOHRSTANGE: lambda: tr("wv.art.bohrstange"),
    AUSSPINDELWERKZEUG: lambda: tr("wv.art.ausspindelwerkzeug"),
    DREHWERKZEUG: lambda: tr("wv.art.drehwerkzeug"),
    EINSTECHWERKZEUG: lambda: tr("wv.art.einstechwerkzeug"),
    STOSSWERKZEUG: lambda: tr("wv.art.stosswerkzeug"),
    GEWINDEDREHWERKZEUG: lambda: tr("wv.art.gewindedrehwerkzeug"),
    TASTER: lambda: tr("wv.art.taster"),
}


def art_text(art):
    """Anzeigename einer Werkzeugart."""
    return _ART_TEXT[art]()


_GRUPPEN_TEXT = {
    GRUPPE_FRAESEN: lambda: tr("wv.gruppe.fraesen"),
    GRUPPE_BOHREN: lambda: tr("wv.gruppe.bohren"),
    GRUPPE_DREHEN: lambda: tr("wv.gruppe.drehen"),
    GRUPPE_ANTASTEN: lambda: tr("wv.gruppe.antasten"),
}


def gruppen_text(gruppe):
    """Überschrift einer Gruppe in der Auswahl: „Fräsen“, „Bohren“ …"""
    return _GRUPPEN_TEXT[gruppe]()


def feld_text(feld, art):
    """Beschriftung eines Feldes – bei manchen Arten heißt es anders (Zapfen-Ø …)."""
    eigen = {
        (ZENTRIERBOHRER, "durchmesser"): tr("wv.durchmesser.zapfen"),
        (ZENTRIERBOHRER, "schaft"): tr("wv.schaft.koerper"),
        (ZENTRIERBOHRER, "schneidenlaenge"): tr("wv.schneidenlaenge.zapfen"),
        (KONIKFRAESER, "durchmesser"): tr("wv.durchmesser.spitze"),
        (LOLLIPOPFRAESER, "durchmesser"): tr("wv.durchmesser.kugel"),
        (TASTER, "durchmesser"): tr("wv.durchmesser.kugel"),
        (TASTER, "schaft"): tr("wv.schaft.taststift"),
        (BOHRSTANGE, "durchmesser"): tr("wv.durchmesser.bohrung"),
        (AUSSPINDELWERKZEUG, "durchmesser"): tr("wv.durchmesser.bohrung"),
        (BOHRSTANGE, "schneidenlaenge"): tr("wv.schneidenlaenge.ausladung"),
        (AUSSPINDELWERKZEUG, "schneidenlaenge"): tr("wv.schneidenlaenge.ausladung"),
        (PLANFRAESER, "schneidenlaenge"): tr("wv.schneidenlaenge.ap"),
        (GEWINDEBOHRER_RECHTS, "schneidenlaenge"): tr("wv.schneidenlaenge.gewinde"),
        (GEWINDEBOHRER_LINKS, "schneidenlaenge"): tr("wv.schneidenlaenge.gewinde"),
        (KEGELSENKER, "spitzenwinkel"): tr("wv.spitzenwinkel.senk"),
        (RADIENFRAESER, "spitzen_d"): tr("wv.spitzen_d.fuehrung"),
        (FLACHSENKER, "spitzen_d"): tr("wv.spitzen_d.fuehrung"),
        (DREHWERKZEUG, "eckradius"): tr("wv.eckradius.drehen"),
        (EINSTECHWERKZEUG, "eckradius"): tr("wv.eckradius.drehen"),
        (EINSTECHWERKZEUG, "schneidenbreite"): tr("wv.schneidenbreite.stechen"),
        (NUTENFRAESER, "eckradius"): tr("wv.eckradius.scheibe"),
        (FASENFRAESER, "eckradius"): tr("wv.eckradius.fase"),
        (FASENFRAESER, "spitzen_d"): tr("wv.spitzen_d.plateau"),
        (FASENFRAESER, "spitzenwinkel"): tr("wv.spitzenwinkel.fase"),
        (ENTGRATER, "spitzenwinkel"): tr("wv.spitzenwinkel.fase"),
        (ENTGRATER, "spitzen_d"): tr("wv.spitzen_d.plateau"),
        (ENTGRATER, "flankenwinkel"): tr("wv.flankenwinkel.rueck"),
    }
    if (art, feld) in eigen:
        return eigen[(art, feld)]
    return {
        "durchmesser": tr("wv.durchmesser"),
        "schneiden": tr("wv.schneiden"),
        "schneidenlaenge": tr("wv.schneidenlaenge"),
        "gesamtlaenge": tr("wv.gesamtlaenge"),
        "schaft": tr("wv.schaft"),
        "schneidstoff": tr("wv.schneidstoff"),
        "eckradius": tr("wv.eckradius"),
        "eintauchwinkel": tr("wv.eintauchwinkel"),
        "spitzenwinkel": tr("wv.spitzenwinkel"),
        "spitzen_d": tr("wv.spitzen_d"),
        "kegelwinkel": tr("wv.kegelwinkel"),
        "flankenwinkel": tr("wv.flankenwinkel"),
        "hals_d": tr("wv.hals_d"),
        "hals_laenge": tr("wv.hals_laenge"),
        "auskragung": tr("wv.auskragung"),
        "profilradius": tr("wv.profilradius"),
        STEIGUNG: tr("wv.steigung"),
        "schneidenbreite": tr("wv.schneidenbreite"),
        "einstellwinkel": tr("wv.einstellwinkel"),
        "plattenwinkel": tr("wv.plattenwinkel"),
        "stechtiefe": tr("wv.stechtiefe"),
        "klingenlaenge": tr("wv.klingenlaenge"),
        "klingenradius": tr("wv.klingenradius"),
        "spindelwinkel": tr("wv.spindelwinkel"),
        "freiwinkel": tr("wv.freiwinkel"),
        "ausfuehrung": tr("wv.ausfuehrung"),
        DREHRICHTUNG: tr("wv.drehrichtung"),
        FORMT: tr("wv.formt"),
    }[feld]


def drehrichtung_text(drehrichtung):
    """„rechts (M3)“ oder „links (M4)“."""
    if drehrichtung == LINKS:
        return tr("wv.drehrichtung.links")
    return tr("wv.drehrichtung.rechts")


def formt_text(formt):
    """„schneidet“ oder „formt spanlos“ – wie ein Gewindebohrer sein Gewinde macht."""
    return tr("wv.formt.ja") if formt else tr("wv.formt.nein")


# „Gewindeformer“, „Gewindeformen“, „formend“, „Thread Forming Tap“, „Form Tap“, „Roll Tap“,
# „Gewindefurcher“, „Fluteless Tap“, „spanlos“ – nicht „Form C“, „Thread form: Metric“, „Performer“.
_FORMER = re.compile(
    r"(?<!per)form(?:er|ing)|formend|gewinde[ -]?formen\b|\b(?:thread|cold|roll)?form[ -]?taps?\b"
    r"|\broll(?:ing)?[ -]?taps?\b|furch|fluteless|chipless|spanlos",
    re.IGNORECASE,
)


def nennt_former(*texte):
    """Sagt einer der `texte` eines Gewindebohrers (Titel, Name, Einsatzzweck), dass er formt?"""
    return any(_FORMER.search(text) for text in texte if text)


def dreht_links(werkzeug):
    """Dreht die Spindel für dieses Werkzeug links (M4)? Eingetragen, sonst wie üblich: nur der
    Linksgewindebohrer."""
    if werkzeug.drehrichtung in DREHRICHTUNGEN:
        return werkzeug.drehrichtung == LINKS
    return werkzeug.art == GEWINDEBOHRER_LINKS


def ausfuehrung_text(ausfuehrung):
    """„rechts“, „links“, „neutral“ – oder ein Strich, wenn unbekannt."""
    return {
        RECHTS: tr("wv.ausfuehrung.rechts"),
        LINKS: tr("wv.ausfuehrung.links"),
        NEUTRAL: tr("wv.ausfuehrung.neutral"),
    }.get(ausfuehrung, tr("wv.ausfuehrung.unbekannt"))


def faehigkeiten_text(werkzeug):
    """„mittenschneidend · Bohrfräsen · bis 3 × D · Wendeplatten (SEKT 1204) · HPC-Schruppen“ – was
    das Werkzeug laut Hersteller kann (FAEHIGKEITEN); leer, wenn nichts bekannt ist."""
    f = werkzeug.faehigkeiten
    teile = []
    if f.get("mittenschneidend") is True:
        teile.append(tr("wv.kann.mittenschneidend"))
    elif f.get("mittenschneidend") is False:
        teile.append(tr("wv.kann.nicht_mittenschneidend"))
    if f.get("bohrfraesen") and f.get("helix_d_min") and f.get("helix_d_max"):
        teile.append(
            tr(
                "wv.kann.bohrfraesen_fenster",
                von=f"{f['helix_d_min']:g}",
                bis=f"{f['helix_d_max']:g}",
            )
        )
    elif f.get("bohrfraesen"):
        teile.append(tr("wv.kann.bohrfraesen"))
    if f.get("rampenwinkel_max"):
        teile.append(tr("wv.kann.rampe", grad=f"{f['rampenwinkel_max']:g}"))
    if f.get("bohrverwendung"):
        namen = {
            "brillenbohrung": tr("wv.bohrverwendung.brillenbohrung"),
            "schraeg_anbohren": tr("wv.bohrverwendung.schraeg_anbohren"),
            "schraeger_austritt": tr("wv.bohrverwendung.schraeger_austritt"),
            "ballig": tr("wv.bohrverwendung.ballig"),
            "konkav": tr("wv.bohrverwendung.konkav"),
            "querbohren": tr("wv.bohrverwendung.querbohren"),
            "paketbohren": tr("wv.bohrverwendung.paketbohren"),
            "unterbrochener_schnitt": tr("wv.bohrverwendung.unterbrochener_schnitt"),
            "auskesselung": tr("wv.bohrverwendung.auskesselung"),
        }
        liste = ", ".join(namen.get(v, v) for v in f["bohrverwendung"])
        teile.append(tr("wv.kann.bohrverwendung", liste=liste))
    for name, text in (
        ("zirkularfraesen", tr("wv.kann.zirkularfraesen")),
        ("tauchfraesen", tr("wv.kann.tauchfraesen")),
        ("hochvorschub", tr("wv.kann.hochvorschub")),
        ("kuehlung_innen", tr("wv.kann.kuehlung_innen")),
    ):
        if f.get(name):
            teile.append(text)
    if f.get("bohrtiefe_d"):
        teile.append(tr("wv.kann.bohrtiefe", d=f"{f['bohrtiefe_d']:g}"))
    if f.get("max_eintauchtiefe"):
        teile.append(tr("wv.kann.eintauchtiefe", mm=f"{f['max_eintauchtiefe']:g}"))
    if f.get("wendeplatten"):
        platte = f.get("platte")
        teile.append(tr("wv.kann.wendeplatten", platte=f" ({platte})" if platte else ""))
    if f.get("einsatzzweck"):
        teile.append(f["einsatzzweck"])
    if f.get("werkstoffe"):
        teile.append(tr("wv.kann.werkstoffe", klassen=", ".join(f["werkstoffe"])))
    return " · ".join(teile)


def schneidstoff_text(schneidstoff):
    """Kurzname des Schneidstoffs, wie er in der Liste steht: „VHM“, „HSS“."""
    return {
        VHM: tr("wv.schneidstoff.vhm.kurz"),
        HSS: tr("wv.schneidstoff.hss.kurz"),
        WSP: tr("wv.schneidstoff.wsp.kurz"),
    }[schneidstoff]


_EINSATZART_TEXT = {
    VOLLNUT: lambda: tr("wv.einsatz.vollnut"),
    SCHRUPPEN: lambda: tr("wv.einsatz.schruppen"),
    DYNAMISCH: lambda: tr("wv.einsatz.dynamisch"),
    SCHLICHTEN: lambda: tr("wv.einsatz.schlichten"),
    BOHREN: lambda: tr("wv.einsatz.bohren"),
    PLANEN: lambda: tr("wv.einsatz.planen"),
    FASEN: lambda: tr("wv.einsatz.fasen"),
    VERRUNDEN: lambda: tr("wv.einsatz.verrunden"),
    GEWINDEFRAESEN: lambda: tr("wv.einsatz.gewindefraesen"),
    ZENTRIEREN: lambda: tr("wv.einsatz.zentrieren"),
    SENKEN: lambda: tr("wv.einsatz.senken"),
    REIBEN: lambda: tr("wv.einsatz.reiben"),
    GEWINDEBOHREN: lambda: tr("wv.einsatz.gewindebohren"),
    AUSDREHEN: lambda: tr("wv.einsatz.ausdrehen"),
    HOBELN: lambda: tr("wv.einsatz.hobeln"),
    EIGEN: lambda: tr("wv.einsatz.eigen"),
}


def einsatzart_text(art):
    """Anzeigename einer Einsatzart."""
    return _EINSATZART_TEXT[art]()


@dataclass
class Einsatz:
    """Eine Zeile der Schnittwert-Tabelle: wie das Werkzeug arbeitet, mit welchen Werten.

    0 heißt „unbekannt“. Beim Bohrer ist fz der Vorschub je Schneide; die
    Tabelle zeigt ihn als f je Umdrehung (fz · z).
    """

    art: str = EIGEN
    name: str = ""  # eigener Name; leer = Name der Art
    ae: float = 0.0  # seitliche Zustellung, mm
    ap: float = 0.0  # Tiefe, mm
    vc: float = 0.0  # Schnittgeschwindigkeit, m/min
    fz: float = 0.0  # Vorschub je Zahn, mm
    # Die größte Eingriffsbreite laut Hersteller („max. ae = 0,05 × D“), mm; 0: keine Grenze. Die
    # Assistenten schlagen nie mehr vor (Manuel, 2026-10-11, Frage 6: Wahl c).
    ae_max: float = 0.0

    def als_dict(self):
        daten = {
            "art": self.art,
            "name": self.name,
            "ae": self.ae,
            "ap": self.ap,
            "vc": self.vc,
            "fz": self.fz,
        }
        if self.ae_max > 0:
            daten["ae_max"] = self.ae_max
        return daten

    @classmethod
    def aus_dict(cls, daten):
        e = cls()
        e.art = daten.get("art") if daten.get("art") in EINSATZARTEN else EIGEN
        e.name = str(daten.get("name") or "")
        for wert in ("ae", "ap", "vc", "fz", "ae_max"):
            setattr(e, wert, max(_zahl(daten.get(wert), float, 0.0), 0.0))
        return e


def einsatz_name(einsatz):
    """Was in der ersten Spalte steht: der eigene Name, sonst der der Art."""
    return einsatz.name or einsatzart_text(einsatz.art)


def name_fuer_neuen(einsatz, einsaetze):
    """Der eigene Name für einen Einsatz, der zu `einsaetze` dazukommt.

    Gibt es seinen Namen dort noch nicht, bleibt er, wie er ist (leer = der
    Name der Art, der mit der Sprache wechselt). Sonst bekommt er eine
    Nummer: „Schruppen dynamisch 2“, „… 3“ – und die Kopie von „… 2“ wird
    „… 3“. So bleiben die Zeilen im Vergleich und im Job unterscheidbar.
    """
    vergeben = {einsatz_name(e).lower() for e in einsaetze}
    name = einsatz_name(einsatz)
    if name.lower() not in vergeben:
        return einsatz.name
    stamm, zahl = name, 2
    teile = name.rsplit(" ", 1)
    if len(teile) == 2 and teile[1].isdecimal():
        stamm, zahl = teile[0], int(teile[1]) + 1
    while f"{stamm} {zahl}".lower() in vergeben:
        zahl += 1
    return f"{stamm} {zahl}"


PLANEN_SCHAFT_AE = 0.7  # × D – ae des Einsatzes „Planen“ am Schaftfräser
PLANEN_SCHAFT_AP = 0.1  # × D – sein ap


def vorlage(werkzeug, art):
    """Ein neuer Einsatz mit ae und ap als übliche Anteile von D vorbelegt.

    vc und fz bleiben leer – die stehen im Katalog des Herstellers.
    Schneidenlänge unbekannt: für ap zählt dann höchstens 1 × D.
    """
    d = werkzeug.durchmesser
    lang = min(werkzeug.schneidenlaenge, 2 * d) if werkzeug.schneidenlaenge else d
    ae, ap = {
        VOLLNUT: (d, d / 2),
        SCHRUPPEN: (d / 2, d / 2),
        DYNAMISCH: (d / 10, lang),
        SCHLICHTEN: (d / 50, lang),
        # Planfräser: drei Viertel der Breite, ein Drittel der Schneide.
        PLANEN: (d * 0.75, lang / 3),
    }.get(art, (0.0, 0.0))
    if art == VOLLNUT and werkzeug.art == KUGELFRAESER:
        # Die Kugel in der Vollnut: so breit wie sie, ein Viertel des Ø tief – in der Mitte
        # schneidet sie kaum (vc dort 0).
        ap = d / 4
    if art == PLANEN and werkzeug.art != PLANFRAESER:
        # Der Schaftfräser plant mit großem ae bei kleinem ap (Manuel, 2026-10-02: „der Ø 12
        # darf bei kleinem ap ein größeres ae fahren“): 70 % des Ø, ein Zehntel des Ø tief.
        ae, ap = PLANEN_SCHAFT_AE * d, PLANEN_SCHAFT_AP * d
    # Gerundet, wie es gezeigt wird: 0,01 mm, in inch 0,0001 in – unter Ø 1 feiner: 0,001 mm.
    stellen = 2 if d >= 1.0 else 3
    return Einsatz(
        art=art,
        ae=einheiten.runden(ae, einheiten.LAENGE, stellen),
        ap=einheiten.runden(ap, einheiten.LAENGE, stellen),
    )


@dataclass
class Werkzeug:
    """Ein Fräser oder Bohrer mit seiner Geometrie und seinen Schnittwerten. 0 heißt „unbekannt“."""

    # Steht das Werkzeug mehrmals im Magazin einer Maschine (derselbe Fräser im radialen und im
    # axialen Halter), ist eine Kopie je Platz unterwegs (magazin.je_platz): ihre T-Nummer dort –
    # Magazin.eintrag_von findet dann genau diesen Eintrag. Kein Feld: gespeichert wird es nicht.
    magazin_nummer = None
    magazin_platz = None  # … und ihr Platz dort
    halter_text = ""  # … und der Name ihres Halters, für die Listen
    magazin_mehrfach = False  # … und ob das Werkzeug noch auf einem anderen Platz steht

    # Bleibt, auch wenn sich die T-Nummer ändert.
    kennung: str = field(default_factory=lambda: uuid.uuid4().hex)
    nummer: int = 1  # T-Nummer; 0: keine – nicht geladen (W-002 F2)
    # Wie das Werkzeug in der Steuerung heißt (T="Fräser VHM 12"); leer = beispielname().
    name: str = ""
    art: str = SCHAFTFRAESER
    durchmesser: float = 0.0  # mm
    schneiden: int = 3  # Schneidenzahl z
    schneidenlaenge: float = 0.0  # nutzbare Schneidenlänge in mm – das größte ap
    eckradius: float = 0.0  # mm – Torusfräser; beim Fasenfräser die Ecke der Platte unten
    # Nur für CAM (Simulation, Kollision); 0 = geschätzt, siehe laenge_fuer_cam().
    gesamtlaenge: float = 0.0  # mm
    # Von der Spindelnase (bzw. der Aufnahme im Revolver) bis zur Spitze, mit Halter –
    # für „Auf der Maschine prüfen“ (reichweite.py). 0 = nicht gemessen: mit Halter
    # geschätzt (laenge_mit_halter), ohne die Gesamtlänge.
    laenge_spindelnase: float = 0.0  # mm
    # So weit schaut das Werkzeug aus dem Halter heraus (Ausspannlänge) – je Werkzeug, denn in
    # einer Spannzange steckt jedes anders tief (Herbert im Forum, Manuel 2026-10-12). Ohne
    # gemessene Länge ab Spindelnase gilt dann Halterlänge + Ausspannlänge (laenge_im_halter);
    # 0 = nicht eingetragen.
    ausspannlaenge: float = 0.0  # mm
    # Kennung des Halters (halter.Halter in Bibliothek.halter); leer = keiner bekannt.
    halter: str = ""
    schaft: float = 0.0  # Schaftdurchmesser, mm
    # Wie steil der Fräser höchstens eintauchen darf (Rampe, Helix), Grad; 0 = unbekannt.
    eintauchwinkel: float = 0.0
    # Winkel an der Spitze, über beide Schneiden (Bohrer, Anbohrer, Fasenfräser,
    # Senker), Grad; 0 = der übliche der Art (ueblich()).
    spitzenwinkel: float = 0.0
    # Seit P-2026-09-26-55, je nach Art (ARTDATEN); 0 bzw. leer = unbekannt.
    spitzen_d: float = 0.0  # mm: Spitze des Fasenfräsers, Führung des Radienfräsers …
    kegelwinkel: float = 0.0  # Grad je Seite (Konikfräser)
    flankenwinkel: float = 0.0  # Grad (Gewinde, Schwalbenschwanz); 0 = üblich
    hals_d: float = 0.0  # mm
    hals_laenge: float = 0.0  # mm
    profilradius: float = 0.0  # mm (Radienfräser)
    steigung: float = 0.0  # mm je Umdrehung (Gewinde)
    schneidenbreite: float = 0.0  # mm (Nutenfräser, Einstechwerkzeug)
    einstellwinkel: float = 0.0  # Grad (Planfräser, Drehwerkzeug); 0 = üblich
    plattenwinkel: float = 0.0  # Grad (Drehwerkzeug); 0 = üblich
    stechtiefe: float = 0.0  # mm (Einstechwerkzeug, Stoßwerkzeug)
    # Stoßwerkzeug: so lang ist die Klinge hinter der Schneide (mm) – davon hängt der kleinste
    # Radius ab, den sie in einer Nut fährt (hobeln_bahn.kleinster_radius_fuer); und bei diesem
    # Spindelwinkel (Grad) zeigt die Schneide nach +X – beim Einrichten gemessen.
    klingenlaenge: float = 0.0
    spindelwinkel: float = 0.0
    # Stoßwerkzeug: seitlicher Freiwinkel (Grad, je Seite) – hinter der Schneide wird die Klinge um
    # Länge · tan(Winkel) je Seite schmaler; in der Kurve schwenkt ihre hintere Ecke dann weniger
    # weit aus (Manuel, 2026-11-14, Frage 2: „C und D“). 0: ein Rechteck.
    freiwinkel: float = 0.0
    # Stoßwerkzeug: Eine Seite der Klinge ist rund geschliffen, mit diesem Radius (mm; Katalog:
    # halber kleinster Nutdurchmesser, DMIN ÷ 2) – welche, sagt `ausfuehrung` (links/rechts in
    # Schnittrichtung, sonst rechts). 0: gerade (Manuel, 2026-11-21, Horn Supermini 105).
    klingenradius: float = 0.0
    ausfuehrung: str = ""  # RECHTS, LINKS, NEUTRAL (Drehwerkzeuge)
    drehrichtung: str = ""  # RECHTS (M3) oder LINKS (M4); leer = wie üblich (dreht_links)
    # Warngrenze des Planers: breiter als so viel % von D wird rot, bleibt aber
    # wählbar; 0 = keine. Vorgabe 10 %, egal wie viele Schneiden (Manuel).
    ae_warngrenze: float = 10.0
    schneidstoff: str = VHM
    bezeichnung: str = ""  # frei: Hersteller, Bestellnummer, Beschichtung …
    # Seit P-2026-10-02-46 (Werkzeugkiste der Hersteller): wer es macht, seine Nummer, wo man
    # es bestellt und wo sein Katalog steht – die beiden Adressen öffnet der Dialog im Browser.
    hersteller: str = ""
    artikel: str = ""
    link: str = ""
    katalog: str = ""
    # Werkstoff-Kennung oder ALLE -> die Einsätze mit ihren Werten.
    schnittwerte: dict = field(default_factory=dict)
    # Was es laut Hersteller kann (FAEHIGKEITEN): {"mittenschneidend": True, …}; leer = unbekannt.
    faehigkeiten: dict = field(default_factory=dict)
    # Felder, die noch Beispielwerte halten (grau gezeigt, aber gültig); nicht gespeichert.
    beispiel: set = field(default_factory=set, compare=False, repr=False)

    @property
    def auskragung(self):
        """N im Katalog (Manuel, 2026-10-03: „das N fehlt uns … die Auskragung“): von der Spitze
        bis zum Schaft – Schneidenlänge plus Hals; 0, solange beides fehlt. Gespeichert wird der
        Hals (hals_laenge), wie bei Lollipop und Schwalbenschwanz."""
        if not self.schneidenlaenge and not self.hals_laenge:
            return 0.0
        return self.schneidenlaenge + self.hals_laenge

    @auskragung.setter
    def auskragung(self, wert):
        self.hals_laenge = max(float(wert) - self.schneidenlaenge, 0.0) if wert else 0.0

    @property
    def formt(self):
        """Formt der Gewindebohrer das Gewinde spanlos (Gewindeformer)? Wie eingetragen, sonst was
        Name, Bezeichnung oder Einsatzzweck sagen – so gilt es auch für Werkzeuge, die vor dem Feld
        gespeichert wurden."""
        if not gewindebohrer(self.art):
            return False
        eingetragen = self.faehigkeiten.get(FORMT)
        if eingetragen is None:
            zweck = self.faehigkeiten.get("einsatzzweck")
            return nennt_former(self.name, self.bezeichnung, zweck)
        return eingetragen

    @formt.setter
    def formt(self, wert):
        self.faehigkeiten[FORMT] = bool(wert)

    def einsaetze(self, werkstoff):
        """Die Tabelle, die für den Werkstoff gilt: seine eigene, sonst die seiner
        Werkstoffklasse (verwandter()), sonst die für alle Werkstoffe – und ohne gewählten
        Werkstoff (ALLE) ohne solche die für Stahl (P1): Damit rechnet jedes Werkzeug der
        Werkzeugkiste, solange kein Werkstoff gewählt ist."""
        eigene = self.schnittwerte.get(werkstoff)
        if eigene:
            return eigene
        verwandt = self.verwandter(werkstoff)
        if verwandt is not None:
            return self.schnittwerte[verwandt]
        alle = self.schnittwerte.get(ALLE)
        if alle:
            return alle
        return self.schnittwerte.get(ws.KLASSEN[0], [])

    def verwandter(self, werkstoff):
        """Die Kennung, deren Werte für `werkstoff` gelten, wenn er keine eigenen hat: seine
        Werkstoffklasse (werkstoffe.klasse – „M“ für 1.4301 wie für 1.4404; Manuel, 2026-10-03:
        „wir nehmen die Obergruppen“), sonst ein Werkstoff derselben Klasse mit Werten (so
        standen die Klassen bis P-2026-10-02-94: unter einem Vertreter wie 1.4301). None: keine."""
        if werkstoff == ALLE or self.schnittwerte.get(werkstoff):
            return None
        klasse = ws.klasse_von(werkstoff)
        if not klasse:
            return None
        if klasse != werkstoff and self.schnittwerte.get(klasse):
            return klasse
        return next(
            (
                k
                for k, liste in self.schnittwerte.items()
                if k != ALLE and k != klasse and liste and ws.klasse_von(k) == klasse
            ),
            None,
        )

    def hat_eigene(self, werkstoff):
        """Hat das Werkzeug für diesen Werkstoff eigene Werte?"""
        return werkstoff != ALLE and werkstoff in self.schnittwerte

    def eigene_anlegen(self, werkstoff):
        """Eigene Werte für den Werkstoff – als Kopie der Werte, die bisher für ihn gelten: die
        eines Werkstoffs seiner Klasse (verwandter()) oder die für alle Werkstoffe (Manuel,
        2026-10-02: „dennoch die Möglichkeit, für die einzelnen Werkstoffe auch unterschiedliche
        Werte zu setzen“). Hat er schon eigene, bleiben sie."""
        if self.schnittwerte.get(werkstoff):
            return self.schnittwerte[werkstoff]
        vorlage_liste = self.einsaetze(werkstoff)
        self.schnittwerte[werkstoff] = [Einsatz.aus_dict(e.als_dict()) for e in vorlage_liste]
        return self.schnittwerte[werkstoff]

    def eigene_loeschen(self, werkstoff):
        """Eigene Werte weg – danach gelten wieder die für alle Werkstoffe."""
        if werkstoff != ALLE:
            self.schnittwerte.pop(werkstoff, None)

    def hat_zustellungen(self):
        """Hat irgendein Einsatz (irgendeines Werkstoffs) ae oder ap?"""
        return any(e.ae or e.ap for liste in self.schnittwerte.values() for e in liste)

    def zustellungen_umrechnen(self, faktor):
        """ae und ap aller Einsätze aller Werkstoffe mal `faktor` – für einen neuen Durchmesser.

        vc und fz bleiben, wie sie sind: Die stehen im Katalog des Herstellers
        und hängen nicht einfach am Durchmesser.
        """
        for liste in self.schnittwerte.values():
            for einsatz in liste:
                einsatz.ae = round(einsatz.ae * faktor, 3)
                einsatz.ap = round(einsatz.ap * faktor, 3)

    def zum_bearbeiten(self, werkstoff):
        """Die Liste, die für diesen Werkstoff bearbeitet wird, oder None.

        None heißt: Der Werkstoff hat keine eigenen Werte, gezeigt werden die
        für alle Werkstoffe – ändern kann man sie dort oder nach „Eigene Werte
        anlegen“.
        """
        if werkstoff == ALLE:
            return self.schnittwerte.setdefault(ALLE, [])
        return self.schnittwerte.get(werkstoff)

    def als_dict(self):
        return {
            "kennung": self.kennung,
            "nummer": self.nummer,
            "art": self.art,
            "durchmesser": self.durchmesser,
            "schneiden": self.schneiden,
            "schneidenlaenge": self.schneidenlaenge,
            "eckradius": self.eckradius,
            "gesamtlaenge": self.gesamtlaenge,
            "laenge_spindelnase": self.laenge_spindelnase,
            "ausspannlaenge": self.ausspannlaenge,
            "halter": self.halter,
            "schaft": self.schaft,
            "eintauchwinkel": self.eintauchwinkel,
            "spitzenwinkel": self.spitzenwinkel,
            **{feld: getattr(self, feld) for feld in NEUE_FELDER},
            "ausfuehrung": self.ausfuehrung,
            "drehrichtung": self.drehrichtung,
            "ae_warngrenze": self.ae_warngrenze,
            "schneidstoff": self.schneidstoff,
            "bezeichnung": self.bezeichnung,
            "hersteller": self.hersteller,
            "artikel": self.artikel,
            "link": self.link,
            "katalog": self.katalog,
            "name": self.name,
            # Eine leere Tabelle „für alle Werkstoffe“ ist dasselbe wie keine:
            # zum_bearbeiten() legt sie schon beim Ansehen an – das darf nicht
            # als Änderung zählen (sonst fragt der Dialog grundlos „Speichern?“).
            "schnittwerte": {
                werkstoff: [e.als_dict() for e in liste]
                for werkstoff, liste in self.schnittwerte.items()
                if liste or werkstoff != ALLE
            },
            **({"faehigkeiten": dict(self.faehigkeiten)} if self.faehigkeiten else {}),
        }

    @classmethod
    def aus_dict(cls, daten):
        """Liest einen Eintrag; Unlesbares wird durch den Standardwert ersetzt."""
        w = cls()
        w.kennung = str(daten.get("kennung") or w.kennung)
        w.nummer = _zahl(daten.get("nummer"), int, w.nummer)
        art = ALTE_ARTEN.get(daten.get("art"), daten.get("art"))
        w.art = art if art in ARTEN else SCHAFTFRAESER
        w.durchmesser = _zahl(daten.get("durchmesser"), float, 0.0)
        w.schneiden = _zahl(daten.get("schneiden"), int, w.schneiden)
        w.schneidenlaenge = _zahl(daten.get("schneidenlaenge"), float, 0.0)
        w.eckradius = _zahl(daten.get("eckradius"), float, 0.0)
        # Erst seit P-2026-09-25-62 – in älteren Dateien fehlen sie: 0, geschätzt.
        w.gesamtlaenge = max(_zahl(daten.get("gesamtlaenge"), float, 0.0), 0.0)
        w.schaft = max(_zahl(daten.get("schaft"), float, 0.0), 0.0)
        # Erst seit P-2026-09-26-86 – fehlt sie, gilt die Gesamtlänge.
        w.laenge_spindelnase = max(_zahl(daten.get("laenge_spindelnase"), float, 0.0), 0.0)
        # Erst seit P-2026-10-12-113 – fehlt sie, gilt, was die Länge ab Spindelnase sagt.
        w.ausspannlaenge = max(_zahl(daten.get("ausspannlaenge"), float, 0.0), 0.0)
        # Erst seit P-2026-09-26-94 – fehlt er, hat das Werkzeug keinen Halter.
        w.halter = str(daten.get("halter") or "")
        w.eintauchwinkel = min(max(_zahl(daten.get("eintauchwinkel"), float, 0.0), 0.0), 90.0)
        # Erst seit P-2026-09-26-43 – fehlt er, gilt der übliche.
        w.spitzenwinkel = min(max(_zahl(daten.get("spitzenwinkel"), float, 0.0), 0.0), 180.0)
        # Erst seit P-2026-09-26-55; Winkel höchstens 180°, alles nicht negativ.
        for feld in NEUE_FELDER:
            grenze = 180.0 if feld in WINKEL_FELDER else float("inf")
            setattr(w, feld, min(max(_zahl(daten.get(feld), float, 0.0), 0.0), grenze))
        ausfuehrung = daten.get("ausfuehrung")
        w.ausfuehrung = ausfuehrung if ausfuehrung in AUSFUEHRUNGEN else ""
        # Erst seit P-2026-10-02-40 – fehlt sie, gilt die übliche der Art.
        drehrichtung = daten.get("drehrichtung")
        w.drehrichtung = drehrichtung if drehrichtung in DREHRICHTUNGEN else ""
        # Erst seit P-2026-09-26-40 – fehlt sie, gilt die Vorgabe.
        w.ae_warngrenze = min(
            max(_zahl(daten.get("ae_warngrenze"), float, w.ae_warngrenze), 0.0), 100.0
        )
        w.schneidstoff = (
            daten.get("schneidstoff") if daten.get("schneidstoff") in SCHNEIDSTOFFE else VHM
        )
        w.bezeichnung = str(daten.get("bezeichnung") or "")
        # Erst seit P-2026-10-02-46 – fehlen sie, sind sie leer.
        for text in ("hersteller", "artikel", "link", "katalog"):
            setattr(w, text, str(daten.get(text) or ""))
        w.name = str(daten.get("name") or "")
        schnittwerte = daten.get("schnittwerte")
        if isinstance(schnittwerte, dict):
            w.schnittwerte = {
                str(werkstoff): [Einsatz.aus_dict(e) for e in liste if isinstance(e, dict)]
                for werkstoff, liste in schnittwerte.items()
                if isinstance(liste, list)
            }
            _vertreter_zu_klassen(w.schnittwerte)
        # Erst seit 0.321 – fehlen sie, sind sie unbekannt.
        faehigkeiten = daten.get("faehigkeiten")
        if isinstance(faehigkeiten, dict):
            for name, wert in faehigkeiten.items():
                gelesen = faehigkeit_lesen(name, wert)
                if gelesen is not None:
                    w.faehigkeiten[name] = gelesen
        return w


# Bis P-2026-10-02-94 standen die Werte einer Werkstoffklasse unter einem Werkstoff, der für
# sie stand (Werkzeugkiste und „Richtwerte eintragen“) – Manuel, 2026-10-03: „unglücklich, dass
# bei Werkstoff jetzt doch spezifische Werkstoffe drinstehen“. Seither stehen sie unter der
# Klasse; _vertreter_zu_klassen zieht alte Dateien nach.
_VERTRETER_ALT = {
    "1.7225": "P2",
    "1.4301": "M",
    "0.6025": "K",
    "3.2315": "N1",
    "2.0401": "N2",
    "POM-C": "N3",
    "3.7165": "S",
    "1.2379+H": "H",
}


def _vertreter_zu_klassen(schnittwerte):
    """Hat ein Werkzeug Zeilen für alle acht Vertreter (so legten Kiste und Richtwerte sie an)
    und noch keine für ihre Klassen, wandern sie zu den Klassen. Zeilen für einzelne Werkstoffe
    daneben bleiben."""
    if not all(schnittwerte.get(v) for v in _VERTRETER_ALT):
        return
    if any(k in schnittwerte for k in _VERTRETER_ALT.values()):
        return
    for vertreter, klasse in _VERTRETER_ALT.items():
        schnittwerte[klasse] = schnittwerte.pop(vertreter)


# --- Maße, eingetragen oder geschätzt ---------------------------------------
#
# Was nicht eingetragen ist, schätzen Bild und CAM gleich (werkzeugform.py,
# uebergabe_werkzeuge.py): als Anteil von D je Art; sonst Schneidenlänge
# 2 × D, Schaft = D. Den Hals des Schwalbenschwanzfräsers gibt es nur
# geschätzt – er hat kein Feld; der Nutenfräser hat seit „Ringnut fräsen“ eins.
ANTEIL_VON_D = {
    (TORUSFRAESER, "eckradius"): 0.1,
    (SCHWALBENSCHWANZFRAESER, "schneidenlaenge"): 0.25,
    (SCHWALBENSCHWANZFRAESER, "hals_d"): 0.4,
    (SCHWALBENSCHWANZFRAESER, "hals_laenge"): 0.3,
    (ENTGRATER, "hals_d"): 0.5,
    (ENTGRATER, "hals_laenge"): 2.5,
    (LOLLIPOPFRAESER, "hals_d"): 0.6,
    (LOLLIPOPFRAESER, "hals_laenge"): 2.0,
    (RADIENFRAESER, "profilradius"): 0.2,
    (PLANFRAESER, "schneidenlaenge"): 0.12,
    (NUTENFRAESER, "schneidenbreite"): 0.1,
    (NUTENFRAESER, "hals_d"): 0.3,
    (NUTENFRAESER, "hals_laenge"): 0.25,
    (GEWINDEFRAESER, "hals_d"): 0.7,
    (GEWINDEFRAESER, "hals_laenge"): 1.0,
    (ZENTRIERBOHRER, "schneidenlaenge"): 1.2,
    (ZENTRIERBOHRER, "schaft"): 2.5,
    (FLACHSENKER, "spitzen_d"): 0.6,
    (TASTER, "schaft"): 0.6,
}
_ANTEIL_SONST = {"schneidenlaenge": 2.0, "schaft": 1.0}


def mass(werkzeug, feld):
    """Ein Maß in mm: eingetragen, sonst geschätzt (ANTEIL_VON_D).

    Ein Feld, das die Art nicht hat, zählt nicht – dort steht vielleicht noch
    der Wert einer anderen Art (ein Wechsel der Art löscht nichts).
    """
    w = werkzeug
    wert = getattr(w, feld) if hat_feld(w, feld) else 0.0
    if wert:
        return wert
    return ANTEIL_VON_D.get((w.art, feld), _ANTEIL_SONST.get(feld, 0.0)) * w.durchmesser


def schneide(werkzeug):
    """Wie weit die Schneide von der Spitze nach oben reicht, bis der Hals beginnt – beim
    Lollipopfräser bis zur Mitte der Kugel, beim Nutenfräser die Schneidenbreite –, in mm."""
    w = werkzeug
    if w.art == LOLLIPOPFRAESER:
        return w.durchmesser / 2  # der Hals sitzt mitten auf der Kugel
    if w.art == NUTENFRAESER:
        return mass(w, "schneidenbreite")
    return mass(w, "schneidenlaenge")


def reichweite(werkzeug):
    """Wie weit das Werkzeug unter dem Schaft reicht – Schneide und Hals –, in mm."""
    return schneide(werkzeug) + mass(werkzeug, "hals_laenge")


def geschaetzte_laenge(werkzeug):
    """Gesamtlänge, wenn sie niemand eingetragen hat: Reichweite + 2 × D, mindestens 3 × D.

    Die Reichweite ist meist die Schneidenlänge (leer 2 × D), mit Hals bis zu
    seinem Ende. 0, wenn D unbekannt ist.
    """
    d = werkzeug.durchmesser
    return max(reichweite(werkzeug) + 2 * d, 3 * d)


def laenge_fuer_cam(werkzeug):
    """Die Gesamtlänge fürs ToolBit: eingetragen, sonst geschätzt."""
    return werkzeug.gesamtlaenge or geschaetzte_laenge(werkzeug)


def schaft_fuer_cam(werkzeug):
    """Der Schaftdurchmesser fürs ToolBit: eingetragen, sonst geschätzt (meist wie D)."""
    return mass(werkzeug, "schaft")


def laenge_mit_halter(werkzeug, halter):
    """Die Länge ab Spindelnase, solange niemand sie gemessen hat: Halterlänge + Gesamtlänge
    − Spanntiefe, mindestens Halterlänge + Reichweite (Schneide und Hals) – in mm."""
    stueck = laenge_fuer_cam(werkzeug) - halter.spanntiefe
    return halter.laenge + max(stueck, reichweite(werkzeug))


def laenge_im_halter(werkzeug, halter):
    """Die Länge ab Spindelnase (beim gewinkelten Halter ab Bezugspunkt) im Halter `halter`, in
    mm: gemessen, sonst Halterlänge + Ausspannlänge, sonst geschätzt (laenge_mit_halter)."""
    if werkzeug.laenge_spindelnase:
        return werkzeug.laenge_spindelnase
    if werkzeug.ausspannlaenge:
        return halter.laenge + werkzeug.ausspannlaenge
    return laenge_mit_halter(werkzeug, halter)


def laenge_mit_vorschlag(werkzeug, halter):
    """Die Länge ab Spindelnase im vorgeschlagenen Halter (halter.vorschlag): Halterlänge +
    Auskragung + 5 mm – höchstens so weit, wie das Werkzeug mit seiner Gesamtlänge reicht."""
    ueberstand = reichweite(werkzeug) + hl.VORSCHLAG_ZUGABE
    if werkzeug.gesamtlaenge:
        ueberstand = min(
            ueberstand, max(werkzeug.gesamtlaenge - halter.spanntiefe, reichweite(werkzeug))
        )
    return halter.laenge + ueberstand


def _zahl(wert, typ, ersatz):
    try:
        return typ(wert)
    except (TypeError, ValueError):
        return ersatz


# --- Die Arten ---------------------------------------------------------------


@dataclass(frozen=True)
class Artdaten:
    """Was eine Werkzeugart ausmacht (Spezifikation Werkzeugarten, Abschnitte 2–4).

    `felder`: was der Dialog zeigt, in dieser Reihenfolge (außer Nummer, Name,
    Art, Bezeichnung). `beispiel`: Werte für ein neues Werkzeug – grau
    gezeigt, aber gültig (Manuel: wer Ø 12 stehen lässt, will Ø 12);
    `beispiel_zoll` dasselbe in runden Zollmaßen, in mm gespeichert.
    `ueblich`: Winkel, die gelten, solange keiner eingetragen ist – grau im
    Feld. `pflicht`: was man zum Rechnen braucht (fett).
    """

    gruppe: str
    felder: tuple
    beispiel: dict
    beispiel_zoll: dict
    ueblich: dict = field(default_factory=dict)
    pflicht: tuple = ("durchmesser", "schneiden")


# Was fast jeder Fräser und Bohrer hat.
_GRUNDFELDER = ("durchmesser", "schneiden", "schneidenlaenge", "gesamtlaenge", "schaft")
_SCHNEIDSTOFF = ("schneidstoff",)
# Fräser mit Hals (Jongen 494W: d1 11,2 unter Ø 12, N 36 bei Schneidenlänge 26): Hals-Ø d1 und
# die Auskragung N (Manuel, 2026-10-03: „das N fehlt uns in unserer Liste … und der d1“).
_HALS = ("hals_d", "auskragung")
_ZOLL = 25.4  # mm


def _zoll(**werte):
    """Beispiele in inch: Längen in Zoll, die Steigung in Gängen je Zoll – gespeichert in mm."""
    ergebnis = {}
    for feld, x in werte.items():
        # Auf 6 Stellen: 0,03" sind 0,762 mm, nicht 0,7619999999999999.
        if feld in LAENGEN_FELDER:
            x = round(x * _ZOLL, 6)
        elif feld == STEIGUNG:
            x = round(_ZOLL / x, 6)
        ergebnis[feld] = x
    return ergebnis


ARTDATEN = {
    SCHAFTFRAESER: Artdaten(
        GRUPPE_FRAESEN,
        _GRUNDFELDER + _HALS + _SCHNEIDSTOFF + ("eintauchwinkel",),
        {"durchmesser": 12.0, "schneiden": 3, "schneidenlaenge": 26.0},
        _zoll(durchmesser=1 / 2, schneiden=3, schneidenlaenge=1),
    ),
    KUGELFRAESER: Artdaten(
        GRUPPE_FRAESEN,
        _GRUNDFELDER + _HALS + _SCHNEIDSTOFF + ("eintauchwinkel",),
        {"durchmesser": 12.0, "schneiden": 2, "schneidenlaenge": 24.0},
        _zoll(durchmesser=1 / 2, schneiden=2, schneidenlaenge=1),
    ),
    TORUSFRAESER: Artdaten(
        GRUPPE_FRAESEN,
        _GRUNDFELDER + _HALS + _SCHNEIDSTOFF + ("eintauchwinkel", "eckradius"),
        {"durchmesser": 12.0, "schneiden": 4, "schneidenlaenge": 26.0, "eckradius": 1.0},
        _zoll(durchmesser=1 / 2, schneiden=4, schneidenlaenge=1, eckradius=0.03),
    ),
    KONIKFRAESER: Artdaten(
        GRUPPE_FRAESEN,
        _GRUNDFELDER + _SCHNEIDSTOFF + ("kegelwinkel", "eintauchwinkel"),
        {
            "durchmesser": 4.0,
            "schneiden": 2,
            "schneidenlaenge": 20.0,
            "schaft": 8.0,
            "kegelwinkel": 3.0,
        },
        _zoll(
            durchmesser=1 / 8, schneiden=2, schneidenlaenge=3 / 4, schaft=5 / 16, kegelwinkel=3.0
        ),
    ),
    SCHWALBENSCHWANZFRAESER: Artdaten(
        GRUPPE_FRAESEN,
        _GRUNDFELDER + _SCHNEIDSTOFF + ("flankenwinkel", "hals_d"),
        {
            "durchmesser": 20.0,
            "schneiden": 6,
            "schneidenlaenge": 6.0,
            "hals_d": 8.0,
            "schaft": 12.0,
        },
        _zoll(durchmesser=3 / 4, schneiden=6, schneidenlaenge=1 / 4, hals_d=5 / 16, schaft=1 / 2),
        ueblich={"flankenwinkel": 60.0},
    ),
    LOLLIPOPFRAESER: Artdaten(
        GRUPPE_FRAESEN,
        ("durchmesser", "schneiden", "hals_d", "hals_laenge", "gesamtlaenge", "schaft")
        + _SCHNEIDSTOFF,
        {"durchmesser": 8.0, "schneiden": 4, "hals_d": 5.0, "hals_laenge": 20.0, "schaft": 8.0},
        _zoll(durchmesser=5 / 16, schneiden=4, hals_d=3 / 16, hals_laenge=3 / 4, schaft=5 / 16),
    ),
    FASENFRAESER: Artdaten(
        GRUPPE_FRAESEN,
        # Winkel frei (verstellbare Fasenfräser mit Wendeplatte, 0 … 90° je Seite), unten ein
        # Plateau (spitzen_d) und der Eckenradius der Platte (Manuel, 2026-11-28, am HOLEX
        # 216635: „einen fasenfräser … der winkel technisch frei ist .. und auch unten einen
        # radius hat … und halt auch ein platou unten haben kann“).
        _GRUNDFELDER + _SCHNEIDSTOFF + ("spitzenwinkel", "spitzen_d", "eckradius"),
        {"durchmesser": 12.0, "schneiden": 2, "schneidenlaenge": 6.0},
        _zoll(durchmesser=1 / 2, schneiden=2, schneidenlaenge=1 / 4),
        ueblich={"spitzenwinkel": 90.0},
    ),
    # Vor- und Rückwärtsentgrater (Manuel, 2026-11-28: „Bau ihn“): ein Doppelkegel – unten ein
    # Kegel wie beim Fasenfräser (Spitzenwinkel, Plateau), darüber wird er wieder schmaler bis
    # zum Hals (Flankenwinkel zur Waagerechten; 45° fast rückwärts 45°). Außen fast er von oben,
    # durch eine Bohrung gesteckt den inneren Rand von unten (vierachs_entgratbahn).
    ENTGRATER: Artdaten(
        GRUPPE_FRAESEN,
        ("durchmesser", "schneiden", "spitzenwinkel", "spitzen_d", "flankenwinkel")
        + ("hals_d", "hals_laenge", "gesamtlaenge", "schaft")
        + _SCHNEIDSTOFF,
        {"durchmesser": 6.0, "schneiden": 3, "hals_d": 3.0, "hals_laenge": 15.0, "schaft": 6.0},
        _zoll(durchmesser=1 / 4, schneiden=3, hals_d=1 / 8, hals_laenge=5 / 8, schaft=1 / 4),
        ueblich={"spitzenwinkel": 90.0, "flankenwinkel": 45.0},
    ),
    RADIENFRAESER: Artdaten(
        GRUPPE_FRAESEN,
        ("durchmesser", "schneiden", "profilradius", "spitzen_d")
        + ("schneidenlaenge", "gesamtlaenge", "schaft")
        + _SCHNEIDSTOFF,
        {
            "durchmesser": 14.0,
            "schneiden": 3,
            "profilradius": 3.0,
            "spitzen_d": 8.0,
            "schneidenlaenge": 4.0,
            "schaft": 12.0,
        },
        _zoll(
            durchmesser=1 / 2,
            schneiden=3,
            profilradius=1 / 8,
            spitzen_d=5 / 16,
            schneidenlaenge=3 / 16,
            schaft=1 / 2,
        ),
    ),
    PLANFRAESER: Artdaten(
        GRUPPE_FRAESEN,
        _GRUNDFELDER + _SCHNEIDSTOFF + ("einstellwinkel",),
        {
            "durchmesser": 50.0,
            "schneiden": 5,
            "schneidenlaenge": 6.0,
            "gesamtlaenge": 50.0,
            "schaft": 22.0,
        },
        _zoll(durchmesser=2, schneiden=5, schneidenlaenge=1 / 4, gesamtlaenge=2, schaft=3 / 4),
        ueblich={"einstellwinkel": 45.0},
    ),
    NUTENFRAESER: Artdaten(
        GRUPPE_FRAESEN,
        # Die Halslänge seit „Ringnut fräsen“: Wie tief die Scheibe unter einen Rand reicht,
        # entscheidet, ob eine Sicherungsringnut geht (ringnut_bahn) – leer bleibt sie geschätzt.
        # Der Eckradius seit „Schräge Bohrung“ (Manuel, 2026-11-27: die Vollradius-Platte Simtek
        # simmill PX, R 1 bei 2 breit): an beiden Ecken der Scheibe; halb so groß wie die Breite
        # ist der Umfang ein Vollradius. 0: scharfe Ecken wie bisher.
        ("durchmesser", "schneiden", "schneidenbreite", "eckradius", "hals_d", "hals_laenge")
        + ("gesamtlaenge", "schaft")
        + _SCHNEIDSTOFF,
        {
            "durchmesser": 50.0,
            "schneiden": 12,
            "schneidenbreite": 5.0,
            "hals_d": 16.0,
            "gesamtlaenge": 80.0,
            "schaft": 20.0,
        },
        _zoll(
            durchmesser=2,
            schneiden=12,
            schneidenbreite=3 / 16,
            hals_d=5 / 8,
            gesamtlaenge=3,
            schaft=3 / 4,
        ),
    ),
    FORMFRAESER: Artdaten(
        GRUPPE_FRAESEN,
        _GRUNDFELDER + _SCHNEIDSTOFF + ("eintauchwinkel",),
        {"durchmesser": 10.0, "schneiden": 2, "schneidenlaenge": 15.0},
        _zoll(durchmesser=3 / 8, schneiden=2, schneidenlaenge=5 / 8),
    ),
    GEWINDEFRAESER: Artdaten(
        GRUPPE_FRAESEN,
        ("durchmesser", "schneiden", STEIGUNG, "flankenwinkel", "schneidenlaenge")
        + ("hals_d", "hals_laenge", "gesamtlaenge", "schaft")
        + _SCHNEIDSTOFF,
        {
            "durchmesser": 10.0,
            "schneiden": 3,
            STEIGUNG: 1.5,
            "schneidenlaenge": 15.0,
            "hals_d": 7.0,
            "hals_laenge": 20.0,
            "schaft": 10.0,
        },
        _zoll(
            durchmesser=3 / 8,
            schneiden=3,
            steigung=16,
            schneidenlaenge=5 / 8,
            hals_d=1 / 4,
            hals_laenge=3 / 4,
            schaft=3 / 8,
        ),
        ueblich={"flankenwinkel": 60.0},
    ),
    BOHRER: Artdaten(
        GRUPPE_BOHREN,
        _GRUNDFELDER + _SCHNEIDSTOFF + ("spitzenwinkel",),
        {"durchmesser": 12.0, "schneiden": 2, "schneidenlaenge": 60.0},
        _zoll(durchmesser=1 / 2, schneiden=2, schneidenlaenge=2.5),
        ueblich={"spitzenwinkel": SPITZENWINKEL_BOHRER},
    ),
    ZENTRIERBOHRER: Artdaten(
        GRUPPE_BOHREN,
        _GRUNDFELDER + _SCHNEIDSTOFF + ("spitzenwinkel",),
        {
            "durchmesser": 2.5,
            "schneiden": 2,
            "schneidenlaenge": 3.1,
            "gesamtlaenge": 45.0,
            "schaft": 6.3,
        },
        _zoll(
            durchmesser=1 / 8,
            schneiden=2,
            schneidenlaenge=1 / 8,
            gesamtlaenge=2.125,
            schaft=5 / 16,
        ),
        ueblich={"spitzenwinkel": 60.0},
    ),
    NC_ANBOHRER: Artdaten(
        GRUPPE_BOHREN,
        _GRUNDFELDER + _SCHNEIDSTOFF + ("spitzenwinkel",),
        {"durchmesser": 10.0, "schneiden": 2, "schneidenlaenge": 20.0},
        _zoll(durchmesser=3 / 8, schneiden=2, schneidenlaenge=3 / 4),
        ueblich={"spitzenwinkel": 90.0},
    ),
    # Gewindebohrer ohne Schneidenzahl (Manuel): Der Vorschub ist n · P.
    GEWINDEBOHRER_RECHTS: Artdaten(
        GRUPPE_BOHREN,
        ("durchmesser", STEIGUNG, "schneidenlaenge", "gesamtlaenge", "schaft")
        + _SCHNEIDSTOFF
        + (FORMT,),
        {"durchmesser": 10.0, STEIGUNG: 1.5, "schneidenlaenge": 20.0},
        _zoll(durchmesser=1 / 2, steigung=13, schneidenlaenge=1),
        pflicht=("durchmesser", STEIGUNG),
    ),
    GEWINDEBOHRER_LINKS: Artdaten(
        GRUPPE_BOHREN,
        ("durchmesser", STEIGUNG, "schneidenlaenge", "gesamtlaenge", "schaft")
        + _SCHNEIDSTOFF
        + (FORMT,),
        {"durchmesser": 10.0, STEIGUNG: 1.5, "schneidenlaenge": 20.0},
        _zoll(durchmesser=1 / 2, steigung=13, schneidenlaenge=1),
        pflicht=("durchmesser", STEIGUNG),
    ),
    KEGELSENKER: Artdaten(
        GRUPPE_BOHREN,
        ("durchmesser", "schneiden", "spitzenwinkel", "spitzen_d", "gesamtlaenge", "schaft")
        + _SCHNEIDSTOFF,
        {"durchmesser": 20.0, "schneiden": 3, "spitzen_d": 4.0, "schaft": 10.0},
        _zoll(durchmesser=3 / 4, schneiden=3, spitzen_d=5 / 32, schaft=3 / 8),
        ueblich={"spitzenwinkel": 90.0},
    ),
    FLACHSENKER: Artdaten(
        GRUPPE_BOHREN,
        ("durchmesser", "schneiden", "spitzen_d", "schneidenlaenge", "gesamtlaenge", "schaft")
        + _SCHNEIDSTOFF,
        {
            "durchmesser": 18.0,
            "schneiden": 3,
            "spitzen_d": 11.0,
            "schneidenlaenge": 12.0,
            "schaft": 12.5,
        },
        _zoll(durchmesser=5 / 8, schneiden=3, spitzen_d=3 / 8, schneidenlaenge=1 / 2, schaft=1 / 2),
    ),
    REIBAHLE: Artdaten(
        GRUPPE_BOHREN,
        _GRUNDFELDER + _SCHNEIDSTOFF,
        {"durchmesser": 10.0, "schneiden": 6, "schneidenlaenge": 30.0},
        _zoll(durchmesser=3 / 8, schneiden=6, schneidenlaenge=1.25),
    ),
    BOHRSTANGE: Artdaten(
        GRUPPE_BOHREN,
        _GRUNDFELDER + _SCHNEIDSTOFF,
        {"durchmesser": 20.0, "schneiden": 1, "schneidenlaenge": 60.0},
        _zoll(durchmesser=3 / 4, schneiden=1, schneidenlaenge=2.5),
    ),
    AUSSPINDELWERKZEUG: Artdaten(
        GRUPPE_BOHREN,
        _GRUNDFELDER + _SCHNEIDSTOFF,
        {"durchmesser": 30.0, "schneiden": 1, "schneidenlaenge": 60.0},
        _zoll(durchmesser=1.25, schneiden=1, schneidenlaenge=2.5),
    ),
    DREHWERKZEUG: Artdaten(
        GRUPPE_DREHEN,
        ("eckradius", "einstellwinkel", "plattenwinkel", "ausfuehrung") + _SCHNEIDSTOFF,
        {"eckradius": 0.8, "ausfuehrung": RECHTS},
        _zoll(eckradius=1 / 32, ausfuehrung=RECHTS),
        ueblich={"einstellwinkel": 95.0, "plattenwinkel": 80.0},
        pflicht=(),
    ),
    STOSSWERKZEUG: Artdaten(
        GRUPPE_FRAESEN,
        (
            "schneidenbreite",
            "klingenlaenge",
            "stechtiefe",
            "spindelwinkel",
            "freiwinkel",
            "klingenradius",
            "ausfuehrung",
            "gesamtlaenge",
            "schaft",
        )
        + _SCHNEIDSTOFF,
        {
            "schneidenbreite": 3.0,
            "klingenlaenge": 2.0,
            "stechtiefe": 5.0,
            "gesamtlaenge": 60.0,
            "schaft": 10.0,
        },
        _zoll(schneidenbreite=1 / 8, klingenlaenge=1 / 16, stechtiefe=0.2, gesamtlaenge=2.5),
        pflicht=("schneidenbreite", "klingenlaenge"),
    ),
    EINSTECHWERKZEUG: Artdaten(
        GRUPPE_DREHEN,
        ("schneidenbreite", "eckradius", "stechtiefe", "ausfuehrung") + _SCHNEIDSTOFF,
        {"schneidenbreite": 3.0, "eckradius": 0.2, "stechtiefe": 10.0, "ausfuehrung": RECHTS},
        _zoll(schneidenbreite=1 / 8, eckradius=0.008, stechtiefe=0.4, ausfuehrung=RECHTS),
        pflicht=(),
    ),
    GEWINDEDREHWERKZEUG: Artdaten(
        GRUPPE_DREHEN,
        (STEIGUNG, "flankenwinkel", "ausfuehrung") + _SCHNEIDSTOFF,
        {STEIGUNG: 1.5, "ausfuehrung": RECHTS},
        _zoll(steigung=16, ausfuehrung=RECHTS),
        ueblich={"flankenwinkel": 60.0},
        pflicht=(),
    ),
    TASTER: Artdaten(
        GRUPPE_ANTASTEN,
        ("durchmesser", "gesamtlaenge", "schaft"),
        {"durchmesser": 4.0, "gesamtlaenge": 50.0, "schaft": 3.0},
        _zoll(durchmesser=5 / 32, gesamtlaenge=2, schaft=1 / 8),
        pflicht=(),
    ),
}
ARTEN = tuple(ARTDATEN)  # in der Reihenfolge der Auswahl
# Die Drehrichtung hat jeder Fräser und jeder Bohrer (Manuel, 2026-10-02: „Natürlich muss man
# die Drehrichtung des Werkzeuges im Werkzeug angeben“) – im Dialog nach den Maßen.
for _art, _daten in tuple(ARTDATEN.items()):
    if _daten.gruppe in (GRUPPE_FRAESEN, GRUPPE_BOHREN):
        ARTDATEN[_art] = dataclasses.replace(_daten, felder=_daten.felder + (DREHRICHTUNG,))

# Welche Einsätze „+ Einsatz“ je Art anbietet; „eigen“ geht immer dazu. None:
# keine Schnittwerte – Drehwerkzeuge (FreeCAD dreht nicht) und Taster.
EINSAETZE_JE_ART = {
    SCHAFTFRAESER: (VOLLNUT, SCHRUPPEN, DYNAMISCH, SCHLICHTEN, PLANEN),
    KUGELFRAESER: (SCHRUPPEN, SCHLICHTEN),
    TORUSFRAESER: (VOLLNUT, SCHRUPPEN, DYNAMISCH, SCHLICHTEN),
    KONIKFRAESER: (SCHLICHTEN,),
    SCHWALBENSCHWANZFRAESER: (VOLLNUT,),
    LOLLIPOPFRAESER: (SCHLICHTEN,),
    FASENFRAESER: (FASEN,),
    ENTGRATER: (FASEN,),
    RADIENFRAESER: (VERRUNDEN,),
    PLANFRAESER: (PLANEN,),
    # Schlichten: die Wand einer schrägen Bohrung mit dem Rand der Scheibe (schraege_bohrung) – ein
    # dünner Span, nicht die volle Nut (Manuels Testteil rechnete sonst mit Vollnut-Werten).
    NUTENFRAESER: (VOLLNUT, SCHLICHTEN),
    FORMFRAESER: (SCHLICHTEN,),
    GEWINDEFRAESER: (GEWINDEFRAESEN,),
    BOHRER: (BOHREN,),
    ZENTRIERBOHRER: (ZENTRIEREN,),
    NC_ANBOHRER: (ZENTRIEREN,),
    GEWINDEBOHRER_RECHTS: (GEWINDEBOHREN,),
    GEWINDEBOHRER_LINKS: (GEWINDEBOHREN,),
    KEGELSENKER: (SENKEN,),
    FLACHSENKER: (SENKEN,),
    REIBAHLE: (REIBEN,),
    BOHRSTANGE: (AUSDREHEN,),
    AUSSPINDELWERKZEUG: (AUSDREHEN,),
    DREHWERKZEUG: None,
    EINSTECHWERKZEUG: None,
    STOSSWERKZEUG: (HOBELN,),  # vc = Hub, ap = Zustellung je Umlauf (schnittdaten.rechne)
    GEWINDEDREHWERKZEUG: None,
    TASTER: None,
}
# Einsätze, die „+ Einsatz“ zusätzlich anbietet, für die es aber keine Richtwerte gibt (die
# Werkzeugkiste schätzt sie nicht, werkzeugkiste.einsaetze): Die Vollnut einer Kugel – dann fährt
# sie unter „Mit dem Radius der Rinne durchfahren“ ohne Vorfräsen (Manuel, 2026-11-28: „auser die
# werte des fräsers erlauben eine vollnut“). Ohne Eintrag ließ sich das nie einstellen (der
# Zweifler); geschätzt bekäme jede Kugel ihn und führe stets ohne Vorfräsen.
EINSAETZE_VON_HAND = {KUGELFRAESER: (VOLLNUT,)}
# Seit P-2026-09-26-55: Maße neben denen, die es vorher schon gab.
NEUE_FELDER = (
    "spitzen_d",
    "kegelwinkel",
    "flankenwinkel",
    "hals_d",
    "hals_laenge",
    "profilradius",
    STEIGUNG,
    "schneidenbreite",
    "einstellwinkel",
    "plattenwinkel",
    "stechtiefe",
    "klingenlaenge",
    "spindelwinkel",
    "freiwinkel",
    "klingenradius",
)
# Die Beispiele je Art, wie bis P-2026-09-26-55 als eigene Tabellen.
BEISPIELE = {art: daten.beispiel for art, daten in ARTDATEN.items()}
BEISPIELE_ZOLL = {art: daten.beispiel_zoll for art, daten in ARTDATEN.items()}


def artdaten(art):
    """Gruppe, Felder, Beispiele der Art (Artdaten)."""
    return ARTDATEN[art]


def arten_der_gruppe(gruppe):
    """Die Arten einer Gruppe, in der Reihenfolge der Auswahl."""
    return tuple(art for art, daten in ARTDATEN.items() if daten.gruppe == gruppe)


def einsatzarten(art):
    """Die Einsätze, die zur Art passen, und „eigen“ – oder None: keine Schnittwerte."""
    passend = EINSAETZE_JE_ART[art]
    return None if passend is None else passend + EINSAETZE_VON_HAND.get(art, ()) + (EIGEN,)


def bohrend(art):
    """Bohrt die Art – Vorschub je Umdrehung statt je Zahn, kein ae und ap?"""
    return ARTDATEN[art].gruppe == GRUPPE_BOHREN


def gewindebohrer(art):
    """Ein Gewindebohrer: Der Vorschub je Umdrehung ist die Steigung."""
    return art in (GEWINDEBOHRER_RECHTS, GEWINDEBOHRER_LINKS)


def hat_feld(werkzeug, feld):
    """Hat die Art des Werkzeugs dieses Feld? Den Hals (hals_laenge) hat auch, wer die
    Auskragung N zeigt – sie ist Schneidenlänge plus Hals."""
    felder = ARTDATEN[werkzeug.art].felder
    return feld in felder or (feld == "hals_laenge" and "auskragung" in felder)


def ueblich(art, feld):
    """Der übliche Wert eines Winkels bei dieser Art – oder 0, wenn es keinen gibt."""
    return ARTDATEN[art].ueblich.get(feld, 0.0)


def wert(werkzeug, feld):
    """Ein Maß des Werkzeugs: eingetragen, sonst das übliche der Art (Winkel)."""
    return getattr(werkzeug, feld) or ueblich(werkzeug.art, feld)


def beispiele(art):
    """Die Beispielwerte der Art im gewählten Maßsystem."""
    return (BEISPIELE_ZOLL if einheiten.in_zoll() else BEISPIELE)[art]


def beispielwerte_setzen(werkzeug, neu=False):
    """Trägt die Beispielwerte der Art ein und merkt sie in `werkzeug.beispiel`.

    `neu`: in alle Beispielfelder (ein neues Werkzeug); sonst – nach einem
    Wechsel der Art – in die, die noch Beispiel oder leer sind: Der
    Torusfräser bekommt so einen Eckradius und sieht im Bild wie einer aus.
    Beispielfelder, die die neue Art nicht hat (Eckradius), werden leer (0
    bzw. "" bei der Ausführung) – beim Zurückwechseln bekommen sie wieder
    das Beispiel.
    """
    werte = beispiele(werkzeug.art)
    if neu:
        felder = set(werte)
    else:
        felder = set(werkzeug.beispiel) | {feld for feld in werte if not getattr(werkzeug, feld)}
    for feld in felder:
        leer = "" if isinstance(getattr(werkzeug, feld), str) else 0
        setattr(werkzeug, feld, werte.get(feld, leer))
    werkzeug.beispiel = {feld for feld in felder if feld in werte}


def standardwerkzeug(nummer=1):
    """Manuels Standardfräser (2026-10-01): VHM Ø 12, 4 Schneiden (angenommen), Schneidenlänge 26,
    Rampe bis 3°; die Werte ae 1,5 mm, ap 25, fz 0,1, vc 85 m/min (→ n 2255, vf 902 mm/min) als
    Einsatz Schruppen, Schlichten mit ae 0,3 (das Aufmaß der Kontur) und sonst denselben Werten.
    Planen mit großem ae bei kleinem ap (P-2026-10-02-54; Manuel: „der Ø 12 darf bei kleinem ap
    ein größeres ae fahren … Werte im Netz“): ae 8,4 (0,7 D), ap 1,2 (0,1 D), fz 0,07 – bei ae
    über D/2 ist der Span so dick wie fz, das ist der Span des Schruppens mit ae 1,5 und fz 0,1
    (0,066 mm); fz 0,07 wie Garant/Hoffmann für Planfräsen mit VHM in Stahl bis 900 N/mm²
    (Ø 14: 0,08) –, vc 85 wie beim Schruppen (n 2255, vf 631). Die eine Definition, mit der
    jede Strategie und jedes Szenario mit Werkzeugwegen gerechnet und geprüft wird (Manuel:
    „generell sollte dann jede Strategie und Szenario mit diesem Fräser und den Werten gerechnet
    und geprüft werden“) – siehe docs/spezifikation_strategien.md, Abschnitt 11, und
    docs/arbeitsregeln.md, Abschnitt 5."""
    werkzeug = Werkzeug(
        nummer=nummer,
        name="VHM 12",
        durchmesser=12.0,
        schneiden=4,
        schneidenlaenge=26.0,
        eintauchwinkel=3.0,
    )
    werkzeug.schnittwerte[ALLE] = [
        Einsatz(art=PLANEN, ae=8.4, ap=1.2, vc=85.0, fz=0.07),
        Einsatz(art=SCHRUPPEN, ae=1.5, ap=25.0, vc=85.0, fz=0.1),
        Einsatz(art=SCHLICHTEN, ae=0.3, ap=25.0, vc=85.0, fz=0.1),
    ]
    return werkzeug


ER_BIS = {"ER16": 10.0, "ER20": 13.0, "ER25": 16.0, "ER32": 20.0}  # collet → largest shank Ø


def testkiste():
    """Die Werkzeugkiste für Szenarien, in denen der Fräser selbst zur Wahl steht (Manuel,
    2026-10-02: „macht der 12er Fräser überhaupt Sinn für so einen Test oder sollten wir doch
    noch andere Fräser definieren …“): der Standardfräser Ø 12 (T1), dazu ein Planfräser Ø 50
    für große flache Flächen (T2: 5 Schneiden, ae 35 = 0,7 D, ap 2, vc 200, fz 0,15 →
    vf 955), ein VHM Ø 6 für enge Stellen (T3: ae 0,6, ap 12, vc 85, fz 0,05 → vf 902) und ein
    VHM Ø 20 für tiefe, weite (T4: ae 2, ap 30, vc 85, fz 0,12 → vf 649). Angenommene Werte
    wie beim Standardfräser – zum Vergleichen, nicht für die Maschine."""
    plan = Werkzeug(
        nummer=2, name="Plan 50", art=PLANFRAESER, durchmesser=50.0, schneiden=5,
        schneidenlaenge=6.0,
    )  # fmt: skip
    plan.schnittwerte[ALLE] = [Einsatz(art=PLANEN, ae=35.0, ap=2.0, vc=200.0, fz=0.15)]
    klein = Werkzeug(
        nummer=3, name="VHM 6", durchmesser=6.0, schneiden=4, schneidenlaenge=13.0,
        eintauchwinkel=3.0,
    )  # fmt: skip
    klein.schnittwerte[ALLE] = [
        Einsatz(art=SCHRUPPEN, ae=0.6, ap=12.0, vc=85.0, fz=0.05),
        Einsatz(art=SCHLICHTEN, ae=0.2, ap=12.0, vc=85.0, fz=0.05),
    ]
    gross = Werkzeug(
        nummer=4, name="VHM 20", durchmesser=20.0, schneiden=4, schneidenlaenge=38.0,
        eintauchwinkel=3.0,
    )  # fmt: skip
    gross.schnittwerte[ALLE] = [
        Einsatz(art=SCHRUPPEN, ae=2.0, ap=30.0, vc=85.0, fz=0.12),
        Einsatz(art=SCHLICHTEN, ae=0.3, ap=30.0, vc=85.0, fz=0.12),
    ]
    return [standardwerkzeug(1), plan, klein, gross]


def starterkiste():
    """Die Beispiel-Werkzeuge für neue Nutzer („Beispiel-Werkzeuge anlegen“ im Assistenten): heute
    dieselben vier wie testkiste() – aber eine eigene Liste. Die Testkiste ist die feste
    Vergleichsbasis der Prüfungen und Bahnvergleiche (Manuel, 2026-11-11: „definierte werkzeuge …
    damit wir keine äpfel mit birnen vergleichen ... darum wurden die damals so festgelgt“) und
    ändert sich nicht, wenn hier einmal andere Werkzeuge oder Werte stehen.

    Die Werte der Testkiste gelten für alle Werkstoffe; hier kommen je Werkstoffklasse die
    Richtwerte dazu (werkzeugkiste.richtwerte_eintragen, wie bei jedem neu angelegten Werkzeug) –
    Stahl bis 750 N/mm² behält die Werte für alle. Bis 0.398.0 fräste T1 Alu, S235, 1.4301 und
    Bronze mit S 2255 / F 902, nur die per Knopf angelegten Bohrer passten sich an (Alltagsteile
    Runde 2, 2026-11-28)."""
    from . import werkzeugkiste as wk

    kiste = testkiste()
    for werkzeug in kiste:
        wk.richtwerte_eintragen(werkzeug)
    return kiste


def vierachs_kiste():
    """The example tools for the 4-axis assistant: end mills Ø 12 and Ø 6 for roughing and for flat
    faces, a ball nose cutter Ø 8 for finishing all round – with the same assumed values as
    starterkiste(). A list of its own, like that one."""
    from . import werkzeugkiste as wk

    kugel = Werkzeug(
        nummer=3, name="Kugel 8", art=KUGELFRAESER, durchmesser=8.0, schneiden=2,
        schneidenlaenge=16.0,
    )  # fmt: skip
    kugel.schnittwerte[ALLE] = [Einsatz(art=SCHLICHTEN, ae=0.5, ap=0.3, vc=120.0, fz=0.05)]
    klein = next(w for w in testkiste() if w.durchmesser == 6.0)
    klein.nummer = 2
    kiste = [standardwerkzeug(1), klein, kugel]
    for werkzeug in kiste:
        wk.richtwerte_eintragen(werkzeug)
    return kiste


def zeile(werkzeug):
    """Eine Zeile für die Liste: „T3  Schaftfräser Ø 12 · z 3 · VHM“, mit eigenem
    Namen „T3  Fräser VHM 12 · Schaftfräser Ø 12 · z 3 · VHM“; je Art, was sie
    hat: „T4  Gewindebohrer rechts Ø 10 · P 1.5 · HSS“.

    Zahlen mit Punkt; die Oberfläche setzt ihr Dezimalzeichen ein. Maße im
    gewählten Maßsystem (in inch „Ø 0.5“).
    """
    w = werkzeug
    teile = merkmale(w) + ([w.hersteller] if w.hersteller else [])
    werte = {"nummer": nummer_text(w), "art": art_text(w.art), "werte": " · ".join(teile)}
    if w.name:
        return tr("wv.zeile.name", name=w.name, **werte)
    return tr("wv.zeile", **werte)


def nummer_text(werkzeug):
    """„T3“ – oder „–“ für ein Werkzeug ohne Nummer (nicht geladen, W-002 F2); an seinem Platz im
    Magazin der Maschine (magazin.je_platz) die Nummer dort (Manuels CLX550: der 494W D12 heißt
    dort T3, in der Werkzeugliste T1)."""
    nummer = getattr(werkzeug, "magazin_nummer", None) or werkzeug.nummer
    return f"T{nummer}" if nummer > 0 else "–"


def genannt(werkzeug):
    """Wie ein Satz das Werkzeug nennt: „T3“ – ohne Nummer „Schaftfräser Ø 12“."""
    return f"T{werkzeug.nummer}" if werkzeug.nummer > 0 else kurz(werkzeug)


_DURCHMESSER_IM_NAMEN = re.compile(r"(?<![A-Za-z0-9])[DdØø]\s?(\d+(?:[.,]\d+)?)(?![\d.,])")


def durchmesser_im_namen(name):
    """Der Durchmesser, den der Name nennt („494W D6“ → 6.0, „Ø 12“ → 12.0) – None, wenn er keinen
    nennt. Für den Hinweis, wenn ein kopiertes Werkzeug den Namen seines Vorbilds behielt (Manuel,
    2026-10-12: T4 Ø 4 hieß „494W D6“ wie T3)."""
    treffer = _DURCHMESSER_IM_NAMEN.findall(name or "")
    if len(treffer) != 1:
        return None
    return float(treffer[0].replace(",", "."))


def nach_nummer(werkzeug):
    """Sortierschlüssel: nach Nummer, die ohne Nummer zuletzt, dann nach Durchmesser."""
    return (werkzeug.nummer <= 0, werkzeug.nummer, werkzeug.durchmesser)


def zeile_ohne_nummer(werkzeug):
    """Die Listenzeile ohne T-Nummer: „HSS D10 · Bohrer Ø 10 · z 2 · HSS · Ceratizit“ – für
    Werkzeuge, die noch keine Nummer haben (die Werkzeugkiste der Hersteller)."""
    w = werkzeug
    teile = merkmale(w) + ([w.hersteller] if w.hersteller else [])
    text = f"{art_text(w.art)} {' · '.join(teile)}"
    return f"{w.name} · {text}" if w.name else text


def merkmale(werkzeug):
    """Was ein Werkzeug in der Liste kennzeichnet – je Art, was sie hat:
    [„Ø 12“, „z 3“, „VHM“], beim Gewinde die Steigung, beim Drehwerkzeug der Eckenradius."""
    w = werkzeug
    teile = []
    if hat_feld(w, "durchmesser"):
        teile.append("Ø " + (_laenge_text(w.durchmesser) if w.durchmesser else "?"))
    if hat_feld(w, STEIGUNG) and w.steigung:
        teile.append(steigung_mit_einheit(w.steigung))
    if hat_feld(w, "schneidenbreite") and w.schneidenbreite:
        teile.append(f"b {_laenge_text(w.schneidenbreite)}")
    if ARTDATEN[w.art].gruppe == GRUPPE_DREHEN and w.eckradius:
        teile.append(f"r {_laenge_text(w.eckradius)}")
    if w.art == NUTENFRAESER and w.eckradius:  # die Vollradius-Scheibe: „R 1“
        teile.append(f"R {_laenge_text(w.eckradius)}")
    if hat_feld(w, "schneiden"):
        teile.append(f"z {w.schneiden}")
    if hat_feld(w, "schneidstoff"):
        teile.append(schneidstoff_text(w.schneidstoff))
    if hat_feld(w, FORMT) and w.formt:
        teile.append(formt_text(True))
    return teile


def steigung_anzeige(mm):
    """Die Steigung als Zahl im gewählten Maßsystem: mm, in inch Gänge je Zoll (2 Stellen)."""
    if einheiten.in_zoll():
        return round(_ZOLL / mm, 2) if mm > 0 else 0.0
    return round(mm, 4)


def steigung_text(mm):
    """Eine Steigung, wie sie gezeigt wird: in mm („1.5“), in inch als Gänge je Zoll („13“)."""
    return f"{steigung_anzeige(mm):g}"


def steigung_lesen(wert):
    """Eine eingetippte Steigung in mm: in inch sind es Gänge je Zoll."""
    if einheiten.in_zoll():
        return _ZOLL / wert if wert > 0 else 0.0
    return wert


def steigung_mit_einheit(mm):
    """„P 1.5“, in inch „13 TPI“ – für Liste und Sätze."""
    if einheiten.in_zoll():
        return tr("wv.steigung.zoll", wert=steigung_text(mm))
    return f"P {steigung_text(mm)}"


def spitzenwinkel_fuer_cam(werkzeug):
    """Der Spitzenwinkel in Grad: eingetragen, sonst der übliche der Art (Bohrer 118°)."""
    return wert(werkzeug, "spitzenwinkel") or SPITZENWINKEL_BOHRER


def beispielname(werkzeug):
    """Ein Name aus den Angaben, solange keiner eingetragen ist: „Schaftfräser T1 VHM D12 L30“.

    Art, T-Nummer, Schneidstoff, Durchmesser, Schneidenlänge – Zahlen immer
    mit Punkt, denn der Name ist für die Steuerung; die Maße im gewählten
    Maßsystem („D0.5 L1“ in inch).
    """
    w = werkzeug
    teile = [art_text(w.art)] + ([f"T{w.nummer}"] if w.nummer > 0 else [])
    if hat_feld(w, "schneidstoff"):
        teile.append(schneidstoff_text(w.schneidstoff))
    if hat_feld(w, "durchmesser") and w.durchmesser:
        teile.append(f"D{_laenge_text(w.durchmesser)}")
    if hat_feld(w, STEIGUNG) and w.steigung:
        teile.append(f"P{steigung_text(w.steigung)}")
    if hat_feld(w, "schneidenbreite") and w.schneidenbreite:
        teile.append(f"B{_laenge_text(w.schneidenbreite)}")
    if ARTDATEN[w.art].gruppe == GRUPPE_DREHEN and w.eckradius:
        teile.append(f"R{_laenge_text(w.eckradius)}")
    if hat_feld(w, "schneidenlaenge") and w.schneidenlaenge:
        teile.append(f"L{_laenge_text(w.schneidenlaenge)}")
    return " ".join(teile)


def _laenge_text(mm):
    """Eine Länge im gewählten Maßsystem, mit Punkt: „12“, in inch „0.5“."""
    return f"{einheiten.gerundet(mm, einheiten.LAENGE):g}"


def mit_hersteller(hersteller, name):
    """„Gühring 5510 32,000“: der Hersteller vor dem Namen – außer der Name beginnt schon mit einem
    Wort des Herstellers („EMUGE-FRANKEN“ + „FRANKEN 3848“, „FRAISA SA“ + „FRAISA 15232450“)."""
    worte = [w for w in re.split(r"[^\w]+", (hersteller or "").lower()) if w]
    anfang = re.split(r"[^\w]+", (name or "").strip().lower(), maxsplit=1)[0]
    if anfang and anfang in worte:
        return name
    return " ".join(t for t in (hersteller, name) if t)


def anzeigename(werkzeug):
    """Der eingetragene Name, sonst der Beispielname – so heißt das Werkzeug in CAM."""
    return werkzeug.name or beispielname(werkzeug)


def passt(werkzeug, suche):
    """Findet die Suche das Werkzeug? Jedes Wort muss in Zeile oder Bezeichnung vorkommen.

    Ohne Groß/klein; Komma und Punkt gelten gleich („10,5“ findet Ø 10.5),
    das Ø darf fehlen oder dabei sein („ø12“ findet Ø 12).
    """

    def einheitlich(text):
        return text.lower().replace(",", ".").replace("ø", "")

    w = werkzeug
    text = einheitlich(f"{zeile(w)} {anzeigename(w)} {w.bezeichnung} {w.hersteller} {w.artikel}")
    return all(wort in text for wort in einheitlich(suche).split())


def kurz(werkzeug):
    """Art und Durchmesser ohne Nummer: „Schaftfräser Ø 12“ – für Sätze über ein Werkzeug.
    Arten ohne Durchmesser (Drehwerkzeuge) nur mit ihrem Namen."""
    if not hat_feld(werkzeug, "durchmesser"):
        return art_text(werkzeug.art)
    durchmesser = _laenge_text(werkzeug.durchmesser) if werkzeug.durchmesser else "?"
    return f"{art_text(werkzeug.art)} Ø {durchmesser}"


def _liste(wert):
    """Eine Liste aus der Datei – alles andere gilt als leer."""
    return wert if isinstance(wert, list) else []


class BeschaedigteDatei(Exception):
    """Die Datei der Bibliothek ließ sich nicht lesen; `beiseite` ist die gesicherte Kopie."""

    def __init__(self, fehler, beiseite):
        super().__init__(str(fehler))
        self.beiseite = beiseite


# --- Magazine (W-002 Stufe H) ----------------------------------------------------
# Manuel, 2026-10-05: „bei der einen [Maschine] ist T1 ein 12er Fräser und bei der anderen ist T1
# ein NC-Anbohrer“; „die Beladung ist das, was im Werkzeugwechsler oder auf dem Revolver ist, und
# das Magazin ist das, was in der Steuerung als mögliche Werkzeuge hinterlegt ist, und die
# Werkzeugverwaltung ist eben alle Werkzeuge, die es gibt“. Ein Magazin gehört zu einer Maschine
# (ihre Datei aus dem Maschinenspeicher); es gibt beliebig viele, je Maschine gilt eins.


# Wie ein Werkzeug an seinem Platz gekühlt wird (Manuel, 2026-12-09, nach GitHub-Issue 12: „Wenn
# ich das Werkzeug belade auf der Maschine, muss ich ja entscheiden, ob ich Innenkühlung,
# Außenkühlung, Luftkühlung usw. habe“): keine, außen (Kühlschmierstoff aus Düsen, CAM „Flood“),
# innen (durch Spindel und Werkzeug), Luft (Druckluft), Nebel (Minimalmenge, CAM „Mist“). Leer:
# wie an der Bearbeitung (FreeCADs CoolantMode) – so lesen sich ältere Magazine.
KUEHLARTEN = ("keine", "aussen", "innen", "luft", "nebel")


_KUEHLART_TEXT = {
    "keine": lambda: tr("kuehlart.keine"),
    "aussen": lambda: tr("kuehlart.aussen"),
    "innen": lambda: tr("kuehlart.innen"),
    "luft": lambda: tr("kuehlart.luft"),
    "nebel": lambda: tr("kuehlart.nebel"),
}


def kuehlart_text(art):
    """Die Kühlart in Worten – „wie an der Bearbeitung“ ohne."""
    text = _KUEHLART_TEXT.get(art)
    return text() if text else tr("kuehlart.wie_bearbeitung")


_KUEHLART_KURZ = {
    "keine": lambda: tr("kuehlart.kurz.keine"),
    "aussen": lambda: tr("kuehlart.kurz.aussen"),
    "innen": lambda: tr("kuehlart.kurz.innen"),
    "luft": lambda: tr("kuehlart.kurz.luft"),
    "nebel": lambda: tr("kuehlart.kurz.nebel"),
}


def kuehlart_kurz(art):
    """Die Kühlart in einem Wort, für schmale Felder (Spalte „Kühlung“ der Magazine)."""
    text = _KUEHLART_KURZ.get(art)
    return text() if text else tr("kuehlart.kurz.wie_bearbeitung")


def kuehlart_vorschlag(werkzeug):
    """Die Kühlart, mit der ein Werkzeug ins Magazin kommt: innen, wenn es laut Werkzeugliste
    Innenkühlung hat, sonst außen."""
    faehig = getattr(werkzeug, "faehigkeiten", None) or {}
    return "innen" if faehig.get("kuehlung_innen") else "aussen"


@dataclass
class MagazinEintrag:
    """Ein Werkzeug, das in der Steuerung einer Maschine angelegt ist."""

    nummer: int  # die T-Nummer, mit der das Programm es aufruft
    werkzeug: str  # Kennung des Werkzeugs in der Werkzeugverwaltung
    name: str = ""  # der Name an der Steuerung (Siemens T="…"); leer: keiner
    platz: int = 0  # beladen auf diesem Platz im Wechsler/Revolver; 0: nicht beladen
    # Der Halter, in dem das Werkzeug an dieser Maschine steckt (Kennung in Bibliothek.halter);
    # leer: der Halter des Werkzeugs aus der Werkzeugliste. Manuel, 2026-10-17 (W-024): „ich will
    # den kugelfräser in der 3-achs-fräse haben, da hat die nen anderen halter als in der clx“.
    halter: str = ""
    # So weit schaut das Werkzeug an diesem Platz aus seinem Halter (mm); 0: wie in der
    # Werkzeugliste (Manuel, 2026-10-18: „der standartwert kommt aus werkzeugliste aber im magazin
    # extra dafür ein wert“) – zwei Exemplare desselben Fräsers schauen meist verschieden weit
    # heraus.
    heraus: float = 0.0
    # Die Kühlung an diesem Platz (KUEHLARTEN); leer: wie an der Bearbeitung.
    kuehlung: str = ""

    def als_dict(self):
        return dataclasses.asdict(self)

    @classmethod
    def aus_dict(cls, daten):
        kuehlung = str(daten.get("kuehlung") or "")
        return cls(
            _zahl(daten.get("nummer"), int, 0),
            str(daten.get("werkzeug") or ""),
            str(daten.get("name") or ""),
            _zahl(daten.get("platz"), int, 0),
            str(daten.get("halter") or ""),
            max(_zahl(daten.get("heraus"), float, 0.0), 0.0),
            kuehlung if kuehlung in KUEHLARTEN else "",
        )


@dataclass
class Magazin:
    """Die Werkzeuge, die in der Steuerung einer Maschine angelegt sind, und welche davon
    beladen sind (Wechsler, Revolver)."""

    name: str = ""
    maschine: str = ""  # die Datei der Maschine (Maschinenspeicher); leer: keine
    plaetze: int = 0  # Plätze im Wechsler bzw. Revolver; 0: wie die Maschine sagt
    gilt: bool = True  # das Magazin, das für die Maschine gilt (je Maschine eins)
    eintraege: list = field(default_factory=list)  # [MagazinEintrag]
    kennung: str = field(default_factory=lambda: uuid.uuid4().hex)

    def eintrag_von(self, werkzeug):
        """Der Eintrag eines Werkzeugs (oder seiner Kennung), oder None – steht es mehrmals im
        Magazin, der seiner Kopie (Werkzeug.magazin_nummer), sonst der erste."""
        kennung = getattr(werkzeug, "kennung", werkzeug)
        passende = [e for e in self.eintraege if e.werkzeug == kennung]
        nummer = getattr(werkzeug, "magazin_nummer", None)
        if nummer is not None:
            genau = next((e for e in passende if e.nummer == nummer), None)
            if genau is not None:
                return genau
        return passende[0] if passende else None

    def eintraege_von(self, werkzeug):
        """Alle Einträge eines Werkzeugs (oder seiner Kennung) – mehrere, wenn derselbe Fräser in
        verschiedenen Haltern steckt."""
        kennung = getattr(werkzeug, "kennung", werkzeug)
        return [e for e in self.eintraege if e.werkzeug == kennung]

    def mit_nummer(self, nummer):
        return next((e for e in self.eintraege if e.nummer == nummer), None)

    def auf_platz(self, platz):
        return next((e for e in self.eintraege if platz and e.platz == platz), None)

    def naechste_nummer(self, auch=()):
        """Die kleinste T-Nummer, die im Magazin (und in `auch`) noch frei ist."""
        belegt = {e.nummer for e in self.eintraege} | set(auch)
        nummer = 1
        while nummer in belegt:
            nummer += 1
        return nummer

    def sortierte_eintraege(self):
        return sorted(self.eintraege, key=lambda e: (e.nummer <= 0, e.nummer))

    def hinzufuegen(self, werkzeug, nummer=None):
        """Nimmt das Werkzeug auf – mit `nummer` oder der nächsten freien; ist es schon da, der
        Eintrag, wie er ist."""
        eintrag = self.eintrag_von(werkzeug)
        if eintrag is None:
            eintrag = MagazinEintrag(
                nummer or self.naechste_nummer(),
                werkzeug.kennung,
                kuehlung=kuehlart_vorschlag(werkzeug),
            )
            self.eintraege.append(eintrag)
        return eintrag

    def als_dict(self):
        return {
            "kennung": self.kennung,
            "name": self.name,
            "maschine": self.maschine,
            "plaetze": self.plaetze,
            "gilt": self.gilt,
            "eintraege": [e.als_dict() for e in self.sortierte_eintraege()],
        }

    @classmethod
    def aus_dict(cls, daten):
        return cls(
            str(daten.get("name") or ""),
            str(daten.get("maschine") or ""),
            _zahl(daten.get("plaetze"), int, 0),
            bool(daten.get("gilt", True)),
            [
                MagazinEintrag.aus_dict(e)
                for e in _liste(daten.get("eintraege"))
                if isinstance(e, dict)
            ],
            str(daten.get("kennung") or uuid.uuid4().hex),
        )


class Bibliothek:
    """Werkzeuge, Halter und eigene Werkstoffe des Benutzers."""

    def __init__(self, werkzeuge=None, eigene_werkstoffe=None, halter=None, magazine=None):
        self.werkzeuge = list(werkzeuge or [])
        self.eigene_werkstoffe = list(eigene_werkstoffe or [])
        self.halter = list(halter or [])
        self.magazine = list(magazine or [])  # [Magazin] – je Maschine, was ihre Steuerung kennt
        # Ohne gewählten Halter prüfen Reichweite und Kollision mit dem vorgeschlagenen
        # (halter.vorschlag, D-23); aus nur in Prüfungen, die das Werkzeug allein meinen.
        self.halter_vorschlagen = True
        # Die Werkzeugaufnahme der Maschine, an der gerade geprüft wird (W-022): der
        # vorgeschlagene Halter bekommt ihren Flansch; "" – SK40.
        self.aufnahme_vorschlag = ""
        # Das Magazin der Maschine, an der gerade geprüft oder angelegt wird (magazin.des_jobs):
        # Steht dort je Werkzeug ein Halter, gilt der (W-024) – vor dem aus der Werkzeugliste.
        self.magazin_fuer_pruefung = None

    # --- Werkzeuge --------------------------------------------------------------

    def naechste_nummer(self):
        """Die kleinste T-Nummer, die noch frei ist."""
        belegt = {w.nummer for w in self.werkzeuge}
        nummer = 1
        while nummer in belegt:
            nummer += 1
        return nummer

    def neues_werkzeug(self):
        """Legt einen Schaftfräser mit der nächsten freien Nummer und Beispielwerten an."""
        werkzeug = Werkzeug(nummer=self.naechste_nummer())
        beispielwerte_setzen(werkzeug, neu=True)
        self.werkzeuge.append(werkzeug)
        return werkzeug

    def kopiere(self, werkzeug):
        """Legt eine Kopie mit neuer Kennung und der nächsten freien Nummer an."""
        kopie = Werkzeug.aus_dict(werkzeug.als_dict())
        kopie.kennung = uuid.uuid4().hex
        kopie.nummer = self.naechste_nummer()
        self.werkzeuge.append(kopie)
        return kopie

    def entferne(self, werkzeug):
        """Nimmt das Werkzeug heraus – auch aus den Magazinen."""
        self.werkzeuge.remove(werkzeug)
        for magazin in self.magazine:
            magazin.eintraege = [e for e in magazin.eintraege if e.werkzeug != werkzeug.kennung]

    def mit_nummer(self, nummer, ausser=None):
        """Ein anderes Werkzeug mit dieser T-Nummer, oder None – ohne Nummer (0) keins: „Jede
        Nummer nur einmal“ gilt nur unter Werkzeugen mit Nummer (W-002 F2)."""
        if nummer <= 0:
            return None
        return next((w for w in self.werkzeuge if w.nummer == nummer and w is not ausser), None)

    def mit_name(self, name, ausser=None):
        """Ein anderes Werkzeug mit diesem eingetragenen Namen (groß/klein gleich), oder None."""
        name = name.strip().lower()
        if not name:
            return None
        return next(
            (w for w in self.werkzeuge if w.name.strip().lower() == name and w is not ausser), None
        )

    def sortierte_werkzeuge(self):
        return sorted(self.werkzeuge, key=nach_nummer)

    # --- Halter -----------------------------------------------------------------

    def halter_von(self, werkzeug):
        """Der Halter des Werkzeugs, oder None."""
        if not werkzeug.halter:
            return None
        return next((h for h in self.halter if h.kennung == werkzeug.halter), None)

    def halter_mit(self, kennung):
        """Der Halter mit dieser Kennung, oder None."""
        return next((h for h in self.halter if h.kennung == kennung), None) if kennung else None

    def halter_im_magazin(self, werkzeug):
        """Der Halter, den das Magazin der Maschine (magazin_fuer_pruefung) dem Werkzeug gibt
        (MagazinEintrag.halter, W-024) – None, wenn dort keiner steht."""
        magazin = self.magazin_fuer_pruefung
        eintrag = magazin.eintrag_von(werkzeug) if magazin is not None else None
        return self.halter_mit(eintrag.halter) if eintrag is not None else None

    def heraus_im_magazin(self, werkzeug):
        """So weit schaut das Werkzeug an seinem Platz im Magazin der Maschine
        (magazin_fuer_pruefung, MagazinEintrag.heraus) aus dem Halter – 0, wenn dort nichts
        eingetragen ist (dann gilt die Werkzeugliste)."""
        magazin = self.magazin_fuer_pruefung
        eintrag = magazin.eintrag_von(werkzeug) if magazin is not None else None
        return float(eintrag.heraus) if eintrag is not None and eintrag.heraus > 0 else 0.0

    def am_platz(self, werkzeug):
        """Das Werkzeug, wie es an seinem Platz im Magazin steckt: Steht dort, wie weit es
        herausschaut (heraus_im_magazin), eine Kopie mit dieser Ausspannlänge und ohne die
        gemessene Länge ab Spindelnase (die gilt für den Wert der Werkzeugliste) – sonst
        `werkzeug`."""
        heraus = self.heraus_im_magazin(werkzeug)
        if heraus <= 0:
            return werkzeug
        kopie = copy.copy(werkzeug)
        kopie.ausspannlaenge, kopie.laenge_spindelnase = heraus, 0.0
        return kopie

    def halter_fuer_pruefung(self, werkzeug):
        """Der Halter aus dem Magazin der Maschine (halter_im_magazin), sonst der gewählte –
        sonst der vorgeschlagene nach Schaft-Ø (halter.vorschlag, D-23) –, oder None (ohne
        Durchmesser, oder halter_vorschlagen aus)."""
        halter = self.halter_im_magazin(werkzeug) or self.halter_von(werkzeug)
        if halter is not None or not self.halter_vorschlagen or werkzeug.durchmesser <= 0:
            return halter
        return hl.vorschlag(schaft_fuer_cam(werkzeug), self.aufnahme_vorschlag)

    def laenge_ab_spindelnase(self, werkzeug):
        """Die Länge ab Spindelnase in mm: gemessen, sonst Halterlänge + Ausspannlänge, sonst mit
        Halter geschätzt (laenge_im_halter) – ohne Halter 0 (dann rechnet, wer sie braucht, mit
        der Gesamtlänge). Steckt das Werkzeug an der Maschine in einem anderen Halter
        (halter_im_magazin), gilt die Länge in dem – das Maß ab Spindelnase wurde im eigenen
        gemessen. Steht im Magazin, wie weit es an seinem Platz herausschaut, gilt das
        (am_platz)."""
        werkzeug = self.am_platz(werkzeug)
        im_magazin = self.halter_im_magazin(werkzeug)
        if im_magazin is not None and im_magazin.kennung != werkzeug.halter:
            # Nicht das gemessene Maß (das gilt im eigenen Halter): Halterlänge + Ausspannlänge,
            # sonst geschätzt (Gegenleser zu P-42).
            if werkzeug.ausspannlaenge:
                return im_magazin.laenge + werkzeug.ausspannlaenge
            return laenge_mit_halter(werkzeug, im_magazin)
        if werkzeug.laenge_spindelnase:
            return werkzeug.laenge_spindelnase
        halter = self.halter_von(werkzeug)
        return laenge_im_halter(werkzeug, halter) if halter is not None else 0.0

    def neuer_halter(self, vorlage=None, vdi=None, aufnahme=None):
        """Legt einen Halter an – leer oder aus einer Vorlage (halter.VORLAGEN); `vdi`: die
        VDI-Größe der Maschine für die VDI-Vorlagen, `aufnahme` die Aufnahme ihrer Spindel für die
        anderen (halter.aus_vorlage)."""
        halter = hl.aus_vorlage(vorlage, vdi, aufnahme) if vorlage else hl.Halter()
        if halter.name:
            halter.name = self._freier_name(halter.name)
        self.halter.append(halter)
        return halter

    def hat_fraeser(self):
        """Is there any cutter that clears, faces or finishes – not just a countersink or a tap?"""
        fraeser = (SCHAFTFRAESER, KUGELFRAESER, TORUSFRAESER, PLANFRAESER)
        return any(w.art in fraeser for w in self.werkzeuge)

    def beispiele_dazu(self, kiste):
        """Adds the example tools `kiste` (starterkiste, vierachs_kiste) on free numbers – what is
        there already stays. Returns them."""
        belegt = {w.nummer for w in self.werkzeuge}
        for werkzeug in kiste:
            if werkzeug.nummer in belegt:
                werkzeug.nummer = self.naechste_nummer()
            self.werkzeuge.append(werkzeug)
            belegt.add(werkzeug.nummer)
        return kiste

    def halter_radial(self, durchmesser, vdi=0):
        """A driven radial VDI holder whose collet takes a shank of `durchmesser` mm – the one that
        is there already, else a new one (halter.VORLAGEN); `vdi`: the size at the machine."""
        er = next((er for er, bis in ER_BIS.items() if durchmesser <= bis), "ER32")
        vorlage = hl.GRUPPEN["vdi_radial"][er]
        name = hl.vorlage_text(vorlage, vdi)
        da = next((h for h in self.halter if h.name == name and h.gewinkelt), None)
        return da or self.neuer_halter(vorlage, vdi)

    def halter_dazu(self, halter):
        """Nimmt einen fertigen Halter auf (aus einer Datei gelesen); der Name bekommt eine
        Nummer, wenn es ihn schon gibt."""
        halter.name = self._freier_name(halter.name or hl.text(halter))
        self.halter.append(halter)
        return halter

    def kopiere_halter(self, halter):
        """Legt eine Kopie mit neuer Kennung an; der Name bekommt eine Nummer."""
        kopie = hl.Halter.aus_dict(halter.als_dict())
        kopie.kennung = uuid.uuid4().hex
        kopie.name = self._freier_name(halter.name or hl.text(halter))
        self.halter.append(kopie)
        return kopie

    def benutzt_von(self, halter):
        """Die Werkzeuge mit diesem Halter, nach Nummer."""
        return [w for w in self.sortierte_werkzeuge() if w.halter == halter.kennung]

    def entferne_halter(self, halter):
        """Entfernt den Halter; die Werkzeuge, die ihn hatten, sind danach ohne."""
        for werkzeug in self.benutzt_von(halter):
            werkzeug.halter = ""
        self.halter.remove(halter)

    def sortierte_halter(self):
        return sorted(self.halter, key=lambda h: hl.text(h).lower())

    def _freier_name(self, name):
        """`name`, oder mit „(2)“, „(3)“ … dahinter, wenn es ihn schon gibt."""
        belegt = {h.name.strip().lower() for h in self.halter}
        if name.strip().lower() not in belegt:
            return name
        nummer = 2
        while f"{name} ({nummer})".lower() in belegt:
            nummer += 1
        return f"{name} ({nummer})"

    # --- Magazine ----------------------------------------------------------------

    def magazin_fuer(self, maschine):
        """Das Magazin, das für die Maschine (ihre Datei) gilt, oder None."""
        if not maschine:
            return None
        from .maschinenspeicher import gleiche_datei

        passende = [m for m in self.magazine if gleiche_datei(m.maschine, maschine)]
        return next((m for m in passende if m.gilt), passende[0] if passende else None)

    def magazine_der_maschine(self, maschine):
        """[Magazin] der Maschine (ihre Datei) – das geltende zuerst; leer ohne."""
        if not maschine:
            return []
        from .maschinenspeicher import gleiche_datei

        passende = [m for m in self.magazine if gleiche_datei(m.maschine, maschine)]
        return sorted(passende, key=lambda m: not m.gilt)

    def magazin_mit_kennung(self, kennung):
        """Das Magazin mit dieser Kennung, oder None."""
        return next((m for m in self.magazine if kennung and m.kennung == kennung), None)

    def magazin_gilt(self, magazin):
        """Lässt `magazin` für seine Maschine gelten – die anderen derselben Maschine nicht."""
        from .maschinenspeicher import gleiche_datei

        for anderes in self.magazine:
            if anderes is not magazin and gleiche_datei(anderes.maschine, magazin.maschine):
                anderes.gilt = False
        magazin.gilt = True

    def neues_magazin(self, name, maschine=""):
        """Legt ein Magazin an – es gilt für seine Maschine, wenn dort noch keins gilt."""
        magazin = Magazin(name=name, maschine=maschine, gilt=self.magazin_fuer(maschine) is None)
        self.magazine.append(magazin)
        return magazin

    def kopiere_magazin(self, magazin, name):
        """Eine Kopie mit neuer Kennung – sie gilt (noch) nicht."""
        kopie = Magazin.aus_dict(magazin.als_dict())
        kopie.kennung, kopie.name, kopie.gilt = uuid.uuid4().hex, name, False
        self.magazine.append(kopie)
        return kopie

    def werkzeug_mit_kennung(self, kennung):
        return next((w for w in self.werkzeuge if w.kennung == kennung), None)

    # --- Werkstoffe -------------------------------------------------------------

    def alle_werkstoffe(self):
        """Eigene und mitgelieferte Werkstoffe."""
        return self.eigene_werkstoffe + ws.mitgelieferte()

    # --- Speichern und Laden ----------------------------------------------------

    def als_dict(self):
        return {
            "format": FORMAT,
            "werkstoffe": [w.als_dict() for w in self.eigene_werkstoffe],
            "werkzeuge": [w.als_dict() for w in self.sortierte_werkzeuge()],
            "halter": [h.als_dict() for h in self.sortierte_halter()],
            "magazine": [m.als_dict() for m in self.magazine],
        }

    @classmethod
    def aus_dict(cls, daten):
        return cls(
            [Werkzeug.aus_dict(w) for w in daten.get("werkzeuge", []) if isinstance(w, dict)],
            [
                ws.Werkstoff.aus_dict(w, eigen=True)
                for w in daten.get("werkstoffe", [])
                if isinstance(w, dict) and w.get("kennung")
            ],
            # Erst seit P-2026-09-26-94 – in älteren Dateien gibt es keine Halter.
            [hl.Halter.aus_dict(h) for h in _liste(daten.get("halter")) if isinstance(h, dict)],
            # Erst seit P-2026-10-05-04.
            [Magazin.aus_dict(m) for m in _liste(daten.get("magazine")) if isinstance(m, dict)],
        )

    def kopie(self):
        """Eine unabhängige Kopie – daran arbeitet der Dialog bis OK."""
        return copy.deepcopy(self)

    def gleich(self, andere):
        """Gleicher Inhalt? Dafür, ob der Dialog nach Änderungen fragen muss."""
        return self.als_dict() == andere.als_dict()

    def speichern(self, pfad=None):
        """Schreibt erst in eine Zwischendatei und ersetzt dann; die vorige Fassung bleibt als .bak.

        So bleibt bei einem Absturz mitten im Schreiben immer eine lesbare Datei.
        """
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
        """Liest die Bibliothek; ohne Datei ist sie leer.

        Ist die Datei unlesbar, wird sie beiseitegelegt (nichts geht verloren)
        und BeschaedigteDatei geworfen – der Dialog sagt das und beginnt leer.
        """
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
