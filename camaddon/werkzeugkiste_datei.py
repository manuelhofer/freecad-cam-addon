# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die Werkzeugkiste um eigene Dateien erweitern (T-007; Manuel, 2026-10-04: „gibt's einen
Importer … wo du über JSON was hinzufügen lassen kannst“; 2026-10-10: „wichtig ist mir hierbei,
zu erkennen, wenn es Doppelimporte gibt … wenn jemand 3 mal den Schaftfräser 12 von Hoffmann
einpflegen will, ist das unnötig – daher muss das schon exakt geschaut und verglichen werden“).

Das Format steht in docs/werkzeugkiste_json.md. lesen() prüft eine Datei und baut aus ihr Reihen
(werkzeugkiste.Reihe) – mit Fehlern (das bleibt draußen), Hinweisen (übernommen, aber …) und
Dubletten (ausgelassen, weil es das schon gibt). einlesen() legt die geprüfte Datei in den Ordner
CamAddon/werkzeugkiste/ beim Benutzer; eingelesene() liest alle Dateien dort,
werkzeugkiste.reihen() hängt sie an die eingebauten Reihen.

Dubletten, genau verglichen – in der Datei selbst und gegen alles, was die Kiste schon hat:
1. gleiche Kennung: die Reihe ersetzt eine früher aus derselben Datei eingelesene; eine Kennung
   der eingebauten Kiste oder einer anderen Datei ist belegt (Fehler, Reihe bleibt draußen);
2. gleicher Hersteller und gleiche Artikelnummer: dieselbe Größe – ausgelassen;
3. gleiche Art, Hersteller, Marke, Beschichtung, Schneidstoff, Schneiden und alle Maße gleich:
   dasselbe Werkzeug unter anderer Nummer – ausgelassen.

Läuft ohne Oberfläche.
"""

import contextlib
import hashlib
import json
import os
import re
import shutil
import threading
from dataclasses import dataclass, field, fields, replace

import FreeCAD

from . import einheiten
from . import katalogpruefung as kp
from . import werkstoffe as ws
from . import werkzeuge as wz
from . import werkzeugkiste as wk
from .sprache import tr

FORMAT = "camaddon-werkzeugkiste"
VERSION = 1
ORDNERNAME = "werkzeugkiste"  # neben werkzeugverwaltung.json
BEISPIEL = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "beispiele",
    "werkzeugkiste_beispiel.json",
)
PFLICHT = ("kennung", "art", "hersteller", "titel", "quelle", "groessen")
_KENNUNG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_WERKZEUGFELDER = {f.name for f in fields(wz.Werkzeug)} | {"auskragung"}
# Felder des Werkzeugs, die eine Datei nicht setzt (sie kommen aus der Reihe oder gehören dem Benutzer).
_NICHT_AUS_DATEI = {
    "kennung", "nummer", "art", "schnittwerte", "beispiel", "name", "bezeichnung", "hersteller",
    "artikel", "link", "katalog", "halter", "laenge_spindelnase", "ausspannlaenge",
    "ae_warngrenze", "faehigkeiten",
}  # fmt: skip
# Arten aus Abschnitt 3a, die das Addon als eine vorhandene Art mit Fähigkeit führt – so bleiben Bild,
# Bahnen und Werkzeugverwaltung, wie sie sind, und die Vorschläge wählen nach der Fähigkeit.
_ARTEN_MIT_FAEHIGKEIT = {
    "wendeplattenbohrer": (wz.BOHRER, {"wendeplatten": True}),
    "tauchfraeser": (wz.SCHAFTFRAESER, {"tauchfraesen": True}),
    "hochvorschubfraeser": (wz.TORUSFRAESER, {"hochvorschub": True}),
}
# Einsätze aus Abschnitt 3a, die das Addon unter einem vorhandenen führt.
_ANDERE_EINSAETZE = {"tauchfraesen": wz.SCHRUPPEN, "hochvorschub": wz.SCHRUPPEN}
_TEXTE = ("artikel", "name", "link", "beschichtung", "schneidstoff", "ausfuehrung", "drehrichtung")
_ANDERE_NAMEN = {"auskraglaenge": "auskragung", "nutzlaenge": "auskragung", "zaehne": "schneiden"}
# Schneidstoffe, wie Kataloge sie schreiben – HSS-E, HSS-Co, PM sind HSS; HM, Hartmetall, VHM.
_SCHNEIDSTOFFE = {
    "vhm": wz.VHM, "hm": wz.VHM, "hartmetall": wz.VHM, "vollhartmetall": wz.VHM, "carbide": wz.VHM,
    "solid carbide": wz.VHM, "hss": wz.HSS, "hss-e": wz.HSS, "hsse": wz.HSS, "hss-e-pm": wz.HSS,
    "hss-pm": wz.HSS, "hss-co": wz.HSS, "hssco": wz.HSS, "hss co 5": wz.HSS, "hss co 8": wz.HSS,
    "hss co 10": wz.HSS, "hss-co5": wz.HSS, "hss-co8": wz.HSS, "hss-co10": wz.HSS,
    "wsp": wz.WSP, "wendeplatte": wz.WSP, "wendeplatten": wz.WSP, "indexable": wz.WSP,
    "hm-wendeplatten": wz.WSP,
}  # fmt: skip
_UMLAUTE = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})
_WERTE = ("vc", "fz", "f", "ap", "ap_d", "ae", "ae_d", "ae_max", "ae_max_d")
# Maße, ohne die eine Art nicht rechnen kann (Abschnitt 4 des Formats) – fehlen sie, sagt es ein
# Hinweis: Manuels Agent legte Tonnenfräser als Konikfräser ohne Kegelwinkel ab (2026-10-10).
_KENNZEICHNEND = {
    wz.KONIKFRAESER: ("kegelwinkel",),
    wz.TORUSFRAESER: ("eckradius",),
    wz.RADIENFRAESER: ("profilradius",),
    wz.NUTENFRAESER: ("schneidenbreite",),
    wz.GEWINDEFRAESER: ("steigung",),
    wz.GEWINDEBOHRER_RECHTS: ("steigung",),
    wz.GEWINDEBOHRER_LINKS: ("steigung",),
    wz.EINSTECHWERKZEUG: ("schneidenbreite",),
    wz.STOSSWERKZEUG: ("schneidenbreite", "klingenlaenge"),
}
# Formen, die das Addon nicht hat – nennt der Titel sie, passt die Art vermutlich nicht.
_FREMDE_FORMEN = (
    "tonnenfräser",
    "tonnenfraeser",
    "barrel",
    "linsenfräser",
    "linsenfraeser",
    "lens",
)


# Was mit dem Addon kommt (Manuel, 2026-10-16: „übernehm das in die liste direkt wenn man es
# gebrauchen kann“): Dateien in diesem Format, nach den eingebauten Reihen – etwa die Liste seines
# lokalen Assistenten von hoffmann-group.com, mit den vc aus den Anwendertabellen ergänzt.
MITGELIEFERT = None  # ein fester Ordner statt kataloge.ordner (die Prüfungen)


def mitgeliefert_ordner():
    """Wo die Kataloge der Werkzeuge liegen: im Addon (Git-Klon) oder aus dem
    Download im Profil (kataloge.ordner)."""
    if MITGELIEFERT is not None:
        return MITGELIEFERT
    from . import kataloge

    return kataloge.ordner("werkzeugkiste_daten")


def ordner():
    """Der Ordner der eingelesenen Dateien beim Benutzer."""
    return os.path.join(os.path.dirname(wz.datei_pfad()), ORDNERNAME)


def dateien():
    """Die eingelesenen Dateien, in der Reihenfolge ihrer Namen."""
    pfad = ordner()
    if not os.path.isdir(pfad):
        return []
    return sorted(
        os.path.join(pfad, name) for name in os.listdir(pfad) if name.lower().endswith(".json")
    )


@dataclass
class Pruefung:
    """Was lesen() aus einer Datei macht: die brauchbaren Reihen und je ein Satz zu allem, was
    nicht glatt ging."""

    datei: str  # der Name der Datei (ohne Ordner)
    reihen: list = field(default_factory=list)  # [werkzeugkiste.Reihe]
    fehler: list = field(default_factory=list)  # das bleibt draußen
    hinweise: list = field(default_factory=list)  # übernommen, aber …
    doppelt: list = field(default_factory=list)  # Größen, ausgelassen, weil es sie schon gibt
    ersetzt: list = field(default_factory=list)  # Kennungen, die eine frühere Fassung ersetzen
    ziel: str = ""  # wohin einlesen() die Datei gelegt hat

    @property
    def anzahl(self):
        return sum(r.anzahl for r in self.reihen)


# --- Lesen und Prüfen -----------------------------------------------------------------------


def lesen(pfad, vorhandene=None, index=None):
    """Prüft die Datei und baut ihre Reihen; `vorhandene`: die Reihen, gegen die Dubletten
    gesucht werden (ohne: alle der Kiste außer denen aus einer Datei gleichen Namens – die
    ersetzt diese). `index` (_Index) statt `vorhandene`: ein Vergleich, der mitwächst – was die
    Datei behält, kommt hinein (mitgelieferte: einmal gebaut statt je Datei aus allen davor, das
    waren 34 von 76 s). Gibt eine Pruefung zurück; eine unlesbare Datei hat nur Fehler."""
    name = os.path.basename(pfad)
    pruefung = Pruefung(datei=name)
    try:
        with open(pfad, encoding="utf-8") as datei:
            daten = json.load(datei)
    except (OSError, ValueError) as fehler:
        pruefung.fehler.append(tr("wd.fehler.json", fehler=fehler))
        return pruefung
    if not isinstance(daten, dict) or daten.get("format") != FORMAT:
        pruefung.fehler.append(tr("wd.fehler.format", format=FORMAT))
        return pruefung
    version = daten.get("version")
    if not isinstance(version, int) or isinstance(version, bool) or version > VERSION:
        pruefung.fehler.append(tr("wd.fehler.version", version=version, bekannt=VERSION))
        return pruefung
    reihen = daten.get("reihen")
    if not isinstance(reihen, list) or not reihen:
        pruefung.fehler.append(tr("wd.fehler.reihen"))
        return pruefung
    fruehere = set()
    if index is None and vorhandene is None:
        # Eine Datei gleichen Namens im Ordner ersetzt diese; verglichen wird mit einer Kopie des
        # Vergleichs über Eingebaute und Mitgelieferte (_basis_kopie) und den anderen Dateien.
        eigene = eingelesene()
        fruehere = {r.kennung for r in eigene if r.datei == name}
        if any(r.datei == name for r in mitgelieferte()):
            alle = wk.reihen()
            index = _Index([r for r in alle if r.datei != name])
        else:
            index = _basis_kopie()
            index.hinzu([r for r in eigene if r.datei != name])
    if index is None:
        index = _Index(vorhandene)
    gesehen = set()
    for nummer, daten_reihe in enumerate(reihen, 1):
        reihe = _reihe(daten_reihe, nummer, name, pruefung, gesehen, index)
        if reihe is None:
            continue
        if reihe.kennung in fruehere:
            pruefung.ersetzt.append(reihe.kennung)
        pruefung.reihen.append(reihe)
    return pruefung


def _reihe(daten, nummer, name, pruefung, gesehen, index):
    """Eine Reihe aus ihren Daten – None, wenn sie draußen bleibt (Fehler in `pruefung`)."""
    stelle = tr("wd.stelle.reihe", nummer=nummer, kennung=str(daten.get("kennung") or "?"))
    if not isinstance(daten, dict):
        pruefung.fehler.append(tr("wd.fehler.keine_reihe", stelle=stelle))
        return None
    fehlt = [f for f in PFLICHT if not daten.get(f)]
    if fehlt:
        pruefung.fehler.append(tr("wd.fehler.pflicht", stelle=stelle, felder=", ".join(fehlt)))
        return None
    kennung = str(daten["kennung"])
    if not _KENNUNG.fullmatch(kennung):
        pruefung.fehler.append(tr("wd.fehler.kennung", stelle=stelle))
        return None
    if kennung in gesehen:
        pruefung.fehler.append(tr("wd.fehler.kennung_doppelt", stelle=stelle))
        return None
    gesehen.add(kennung)
    belegt = index.kennungen.get(kennung)
    if belegt is not None:
        wo = belegt or tr("wd.eingebaut")
        pruefung.fehler.append(tr("wd.fehler.kennung_belegt", stelle=stelle, wo=wo))
        return None
    art = wz.ALTE_ARTEN.get(daten["art"], daten["art"])
    art, faehig = _ARTEN_MIT_FAEHIGKEIT.get(art, (art, {}))
    if art not in wz.ARTEN:
        pruefung.fehler.append(tr("wd.fehler.art", stelle=stelle, art=daten["art"]))
        return None
    groessen = daten["groessen"]
    if not isinstance(groessen, list) or not all(isinstance(g, dict) for g in groessen):
        pruefung.fehler.append(tr("wd.fehler.groessen", stelle=stelle))
        return None
    hersteller = str(daten["hersteller"]).strip()
    marke = str(daten.get("marke") or "").strip()
    titel = str(daten["titel"]).strip()
    fremd = next((w for w in _FREMDE_FORMEN if w in titel.lower()), None)
    if fremd:
        pruefung.hinweise.append(
            tr("wd.hinweis.fremde_form", stelle=stelle, wort=fremd, art=wz.art_text(art))
        )
    gemeinsam = _felder(daten.get("gemeinsam") or {}, stelle, pruefung)
    zweck = gemeinsam.get("faehigkeiten", {}).get("einsatzzweck")
    if wz.gewindebohrer(art) and wz.nennt_former(titel, zweck):
        faehig = {**faehig, wz.FORMT: True}
    if faehig:
        gemeinsam["faehigkeiten"] = {**faehig, **gemeinsam.get("faehigkeiten", {})}
    werte_reihe = _schnittwerte(daten.get("schnittwerte"), art, stelle, pruefung)
    fertige = []
    for i, daten_groesse in enumerate(groessen, 1):
        stelle_g = _Spaeter(lambda i=i: tr("wd.stelle.groesse", stelle=stelle, nummer=i))
        groesse = _felder(daten_groesse, stelle_g, pruefung)
        for feld in _TEXTE:
            if daten_groesse.get(feld) is not None and feld not in groesse:
                groesse[feld] = str(daten_groesse[feld]).strip()
        if wz.gewindebohrer(art) and wz.FORMT not in gemeinsam.get("faehigkeiten", {}):
            # Nur an der Größe genannt.
            eigene = groesse.get("faehigkeiten", {})
            if wz.nennt_former(groesse.get("name"), eigene.get("einsatzzweck")):
                groesse["faehigkeiten"] = {wz.FORMT: True, **eigene}

        falsch = kp.masse(kennung, {**gemeinsam, **groesse})
        if "schneidenlaenge" in falsch and not falsch["schneidenlaenge"]:
            laengen = {**gemeinsam, **groesse}
            pruefung.hinweise.append(
                tr(
                    "wd.hinweis.schneide",
                    stelle=stelle_g,
                    schneide=einheiten.text(laengen["schneidenlaenge"], einheiten.LAENGE),
                    gesamt=einheiten.text(laengen["gesamtlaenge"], einheiten.LAENGE),
                )
            )
        groesse.update(falsch)
        werte_groesse = _schnittwerte(daten_groesse.get("schnittwerte"), art, stelle_g, pruefung)
        preis = daten_groesse.get("preis_netto")
        groesse["_werte"] = _glaubhaft(
            kennung,
            art,
            groesse,
            gemeinsam,
            _vereint(werte_reihe, werte_groesse),
            stelle_g,
            pruefung,
        )
        groesse["_preis"] = float(preis) if isinstance(preis, (int, float)) else 0.0
        fehlt = [f for f in _KENNZEICHNEND.get(art, ()) if not (groesse.get(f) or gemeinsam.get(f))]
        if fehlt:
            pruefung.hinweise.append(
                tr(
                    "wd.hinweis.mass_fehlt",
                    stelle=stelle_g,
                    felder=", ".join(fehlt),
                    art=wz.art_text(art),
                )
            )
        fertige.append(groesse)
    if not fertige:
        pruefung.fehler.append(tr("wd.fehler.groessen", stelle=stelle))
        return None
    quelle = tr("wd.quelle", quelle=str(daten["quelle"]).strip(), datei=name)
    reihe = wk.Reihe(
        kennung=kennung,
        art=art,
        hersteller=hersteller,
        titel=titel,
        quelle=quelle,
        groessen=tuple(_groesse(g, gemeinsam, titel, marke, hersteller, art) for g in fertige),
        gemeinsam=_gemeinsam(gemeinsam),
        bezeichnung=titel,
        link=str(daten.get("link") or "").strip(),
        katalog=str(daten.get("katalog") or "").strip(),
        schnittwerte=wz.einsatzarten(art) is not None,
        marke=marke,
        datei=name,
    )
    # Die Werkzeuge der Reihe – erst ohne Katalogwerte: Sie geben die Maße für den Vergleich und
    # die Richtwerte, mit denen fehlende vc oder fz einer Datei aufgefüllt werden.
    werkzeuge = wk.werkzeuge(reihe, mit_werten=False)
    grenzen = _grenzen(werkzeuge, fertige) if reihe.schnittwerte else {}
    je_groesse = []  # the values of each size kept
    behalten = []
    for i, (groesse, werkzeug, daten_g) in enumerate(
        zip(reihe.groessen, werkzeuge, fertige, strict=True), 1
    ):
        stelle_g = _Spaeter(lambda i=i: tr("wd.stelle.groesse", stelle=stelle, nummer=i))
        masse = _masse_schluessel(reihe, groesse, werkzeug)  # einmal für dublette und merke
        grund = index.dublette(reihe, groesse, werkzeug, masse)
        if grund is not None:
            pruefung.doppelt.append(
                tr("wd.doppelt", stelle=stelle_g, name=_name(werkzeug), grund=grund)
            )
            continue
        index.merke(reihe, groesse, werkzeug, masse)
        behalten.append(groesse)
        werte = {}
        if reihe.schnittwerte:
            werte = _katalog(werkzeug, daten_g["_werte"])
            for klasse, grenze in grenzen.get(werkzeug.durchmesser, grenzen.get(None, {})).items():
                werte.setdefault(klasse, {wk.GRENZE: grenze})
        je_groesse.append(werte or None)
    if not behalten:
        pruefung.hinweise.append(tr("wd.doppelt.reihe", stelle=stelle))  # keine Größe: ein Hinweis
        return None
    index.kennungen[reihe.kennung] = reihe.datei  # die nächste Datei sieht die Kennung belegt
    return replace(reihe, groessen=tuple(behalten), werte_je_groesse=wk.packe_werte(je_groesse))


class _Spaeter:
    """Ein Text, erst gebaut, wenn er gebraucht wird (str, format): die Stelle einer Größe und wo
    ein Werkzeug schon steht – für jede der 82 000 Größen vorab übersetzt kostete das 250 000
    tr()-Aufrufe (mit den Parametern von FreeCAD je Aufruf; in einem Faden ließ das das Fenster
    7 s stehen). Aufgerufen mit einer Funktion ohne Argumente, die den Text baut."""

    __slots__ = ("_funktion", "_argumente", "_werte", "_text")

    def __init__(self, funktion, *argumente, **werte):
        self._funktion, self._argumente, self._werte = funktion, argumente, werte
        self._text = None

    def __str__(self):
        if self._text is None:
            self._text = str(self._funktion(*self._argumente, **self._werte))
        return self._text

    def __format__(self, spec):
        return format(str(self), spec)

    def __eq__(self, anderes):
        return str(self) == str(anderes)

    def __hash__(self):
        return hash(str(self))


_FELDNAMEN = {}  # Feldname der Datei → Werkzeugfeld (_felder): immer dieselben paar Dutzend


def _felder(daten, stelle, pruefung):
    """Die Felder einer Größe oder von `gemeinsam` als Werkzeugfelder: Zahlen geprüft, andere
    Schreibweisen (Umlaute, „auskraglaenge“) umgesetzt, Unbekanntes ausgelassen – je mit Hinweis."""
    ergebnis = {}
    if not isinstance(daten, dict):
        pruefung.hinweise.append(tr("wd.hinweis.kein_dict", stelle=stelle))
        return ergebnis
    for feld, wert in daten.items():
        name = _FELDNAMEN.get(feld) if isinstance(feld, str) else None
        if name is None:
            name = str(feld).strip().lower().translate(_UMLAUTE)
            name = _ANDERE_NAMEN.get(name, name)
            if isinstance(feld, str) and len(_FELDNAMEN) < 10_000:
                _FELDNAMEN[feld] = name
        if name in ("schnittwerte", "preis_netto", "beschichtung"):
            if name == "beschichtung":
                ergebnis[name] = str(wert).strip()
            continue
        if name in ("artikel", "name", "link"):
            if wert is not None:  # null in der Datei: nichts – nicht der Text „None“
                ergebnis[name] = str(wert).strip()
            continue
        if name in wz.FAEHIGKEITEN:  # Abschnitt 3a
            gelesen = wz.faehigkeit_lesen(name, wert)
            if gelesen is None:
                pruefung.hinweise.append(tr("wd.hinweis.wert", stelle=stelle, feld=feld, wert=wert))
            else:
                ergebnis.setdefault("faehigkeiten", {})[name] = gelesen
            continue
        if name not in _WERKZEUGFELDER or name in _NICHT_AUS_DATEI:
            pruefung.hinweise.append(tr("wd.hinweis.unbekannt", stelle=stelle, feld=feld))
            continue
        if name != feld:
            pruefung.hinweise.append(
                tr("wd.hinweis.umbenannt", stelle=stelle, feld=feld, name=name)
            )
        if name == "schneidstoff":
            schneidstoff = _SCHNEIDSTOFFE.get(re.sub(r"\s+", " ", str(wert).strip().lower()))
            if schneidstoff is None:
                pruefung.hinweise.append(tr("wd.hinweis.schneidstoff", stelle=stelle, wert=wert))
                continue
            ergebnis[name] = schneidstoff
        elif name in ("ausfuehrung", "drehrichtung"):
            ergebnis[name] = str(wert).strip().lower()
        elif name == "schneiden":
            if isinstance(wert, bool) or not isinstance(wert, (int, float)) or wert < 0:
                pruefung.hinweise.append(tr("wd.hinweis.wert", stelle=stelle, feld=feld, wert=wert))
                continue
            ergebnis[name] = int(wert)
        else:
            if isinstance(wert, bool) or not isinstance(wert, (int, float)) or wert < 0:
                pruefung.hinweise.append(tr("wd.hinweis.wert", stelle=stelle, feld=feld, wert=wert))
                continue
            ergebnis[name] = float(wert)
    return ergebnis


def _schnittwerte(daten, art, stelle, pruefung):
    """{Klasse: {Einsatz: {Wert: Zahl}}} aus dem Abschnitt `schnittwerte` – nur bekannte Klassen,
    Einsätze der Art und Werte; alles andere mit Hinweis ausgelassen."""
    if not daten:
        return {}
    if not isinstance(daten, dict):
        pruefung.hinweise.append(tr("wd.hinweis.schnittwerte", stelle=stelle))
        return {}
    arten = wz.einsatzarten(art)
    if arten is None:
        pruefung.hinweise.append(
            tr("wd.hinweis.ohne_einsaetze", stelle=stelle, art=wz.art_text(art))
        )
        return {}
    ergebnis = {}
    for klasse, einsaetze in daten.items():
        if klasse not in ws.KLASSEN:
            pruefung.hinweise.append(tr("wd.hinweis.klasse", stelle=stelle, klasse=klasse))
            continue
        if not isinstance(einsaetze, dict):
            pruefung.hinweise.append(tr("wd.hinweis.schnittwerte", stelle=stelle))
            continue
        for einsatz, werte in einsaetze.items():
            einsatz = _ANDERE_EINSAETZE.get(einsatz, einsatz)
            if einsatz not in arten:
                pruefung.hinweise.append(
                    tr("wd.hinweis.einsatz", stelle=stelle, einsatz=einsatz, art=wz.art_text(art))
                )
                continue
            if not isinstance(werte, dict):
                pruefung.hinweise.append(tr("wd.hinweis.schnittwerte", stelle=stelle))
                continue
            gut = {}
            for wert, zahl in werte.items():
                if (
                    wert not in _WERTE
                    or isinstance(zahl, bool)
                    or not isinstance(zahl, (int, float))
                ):
                    pruefung.hinweise.append(
                        tr(
                            "wd.hinweis.wert",
                            stelle=stelle,
                            feld=f"{klasse}/{einsatz}/{wert}",
                            wert=zahl,
                        )
                    )
                    continue
                gut[wert] = float(zahl)
            if gut:
                ergebnis.setdefault(klasse, {})[einsatz] = gut
    return ergebnis


def _vereint(reihe, groesse):
    """Die Schnittwerte der Größe über denen der Reihe, Wert für Wert."""
    ergebnis = {k: {e: dict(w) for e, w in v.items()} for k, v in reihe.items()}
    for klasse, einsaetze in groesse.items():
        for einsatz, werte in einsaetze.items():
            ergebnis.setdefault(klasse, {}).setdefault(einsatz, {}).update(werte)
    return ergebnis


def _glaubhaft(kennung, art, groesse, gemeinsam, werte, stelle, pruefung):
    """`werte` of one size without the cutting data that cannot be true (katalogpruefung) – the guide
    value takes its place. The classes concerned go into groesse["_verworfen"] for the note at the
    tool (_groesse), a file being read gets a hint."""
    if not werte:
        return werte
    faehig = {**gemeinsam.get("faehigkeiten", {}), **groesse.get("faehigkeiten", {})}
    d, z = (
        float(groesse.get(feld, gemeinsam.get(feld, 0)) or 0)
        for feld in ("durchmesser", "schneiden")
    )
    werte, weg = kp.schnittwerte(kennung, art, d, z, bool(faehig.get("hochvorschub")), werte)
    if weg:
        klassen = {klasse for klasse, *_rest in weg}
        groesse["_verworfen"] = tuple(k for k in ws.KLASSEN if k in klassen)
        if kennung in kp.NUR_RICHTWERTE:
            felder = tr("wd.alle_werte")
        else:
            felder = ", ".join(f"{k}/{e}/{f} = {w:g}" for k, e, f, w in weg)
        pruefung.hinweise.append(tr("wd.hinweis.unmoeglich", stelle=stelle, felder=felder))
    return werte


def _gemeinsam(felder):
    """Die gemeinsamen Felder für werkzeugkiste.Reihe: Maße und Schneidstoff; die Beschichtung
    nur zum Vergleichen (werkzeuge() setzt Felder mit „_“ nicht ans Werkzeug)."""
    ergebnis = {k: v for k, v in felder.items() if k not in _TEXTE or k == "schneidstoff"}
    if felder.get("beschichtung"):
        ergebnis["_beschichtung"] = felder["beschichtung"]
    return ergebnis


def _groesse(daten, gemeinsam, titel, marke, hersteller, art):
    """Die Felder einer Größe, wie werkzeugkiste.werkzeuge() sie nimmt: Maße, Name, Artikel,
    Link, Bezeichnung (Titel, Beschichtung, Preis; ohne Schnittwerte in der Datei: Richtwerte);
    die Beschichtung dazu als „_beschichtung“ – nur zum Vergleichen."""
    werte = {k: v for k, v in daten.items() if not k.startswith("_") and k != "beschichtung"}
    beschichtung = daten.get("beschichtung") or gemeinsam.get("beschichtung") or ""
    if beschichtung:
        werte["_beschichtung"] = beschichtung
    wer = marke or hersteller
    artikel = werte.get("artikel", "")
    if not werte.get("name"):
        d = werte.get("durchmesser")
        werte["name"] = f"{wer} {artikel}".strip() if artikel else f"{wer} D{d:g}".strip()
    teile = [titel]
    if beschichtung and beschichtung.lower() not in titel.lower():
        teile.append(beschichtung)
    if daten.get("_preis"):
        zeichen = einheiten.gewaehltes_dezimalzeichen() or einheiten.PUNKT
        preis = ws.mit_dezimalzeichen(f"{daten['_preis']:.2f}", zeichen)
        teile.append(tr("wd.preis", preis=preis))
    if daten.get("_verworfen"):  # what the catalogue says cannot be true: visible at the tool
        klassen = ", ".join(daten["_verworfen"])
        teile.append(
            tr("wd.richtwerte.klassen", klassen=klassen)
            if daten["_werte"]
            else tr("wd.richtwerte.alle")
        )
    elif not daten["_werte"] and wz.einsatzarten(art) is not None:
        teile.append(wk.RICHTWERTE)
    # Die Größen einer Reihe haben meist dieselbe Bezeichnung: ein Text für alle statt einer je
    # Größe (320 000 Größen; der Zwischenspeicher behält das bei).
    bezeichnung = " · ".join(teile)
    if bezeichnung == _BEZEICHNUNG[0]:
        bezeichnung = _BEZEICHNUNG[0]
    else:
        _BEZEICHNUNG[0] = bezeichnung
    werte["bezeichnung"] = bezeichnung
    return werte


_BEZEICHNUNG = [""]  # die zuletzt gebaute Bezeichnung (_groesse)


def _katalog(werkzeug, werte):
    """{Klasse: {Einsatz: (vc, fz, ap, ae, ae max)}} für werkzeugkiste (katalogwerte): f wird fz
    je Schneide, ap_d, ae_d und ae_max_d Vielfache des Durchmessers; was fehlt, sind die
    Richtwerte – vc nie über der höchsten, die die Datei für die Klasse nennt; ae max fehlt: keine
    Grenze."""
    d = float(werkzeug.durchmesser)
    ergebnis = {}
    for klasse, einsaetze in werte.items():
        hoechste = max((w["vc"] for w in einsaetze.values() if "vc" in w), default=0.0)
        for einsatz, w in einsaetze.items():
            vc = w.get("vc")
            fz = w.get("fz")
            if fz is None and "f" in w:
                fz = w["f"] / max(werkzeug.schneiden, 1)
            # Der Richtwert nur, wenn die Datei vc oder fz nicht nennt (meist nennt sie beide:
            # 800 000 Richtwerte kosteten beim Einlesen 5 s).
            richtwert = (
                wk.richtwert(werkzeug, einsatz, klasse) if vc is None or fz is None else None
            )
            if vc is None:
                vc = richtwert.vc if richtwert is not None else 0.0
                if hoechste:
                    vc = min(vc, hoechste)
            if fz is None:
                fz = richtwert.fz if richtwert is not None else 0.0
            ap, ae = _ap_ae(w, d)
            ae_max = w.get("ae_max") if "ae_max" in w else w.get("ae_max_d", 0.0) * d
            ergebnis.setdefault(klasse, {})[einsatz] = (vc, fz, ap, ae, ae_max or None)
    return ergebnis


def _grenzen(werkzeuge, fertige):
    """{diameter: {class: (vc, {use: (vc, fz, ap, ae)})}} for werkzeugkiste.GRENZE: the highest values
    the sizes of a series name – vc of the whole series, the values per use of the sizes with this
    diameter. Under None the classes for diameters that name nothing."""
    klassen = {klasse for daten in fertige for klasse in daten["_werte"]}
    if all(len(daten["_werte"]) == len(klassen) for daten in fertige):
        return {}  # the usual case: every size names every class
    vc_reihe, je_d = {}, {}
    for werkzeug, daten in zip(werkzeuge, fertige, strict=True):
        d = float(werkzeug.durchmesser)
        for klasse, einsaetze in daten["_werte"].items():
            vc_reihe.setdefault(klasse, None)
            je_art = je_d.setdefault(d, {}).setdefault(klasse, {})
            for einsatz, w in einsaetze.items():
                vc = w.get("vc") or 0.0
                fz = w.get("fz") or w.get("f", 0.0) / max(werkzeug.schneiden, 1)
                werte = (vc, fz, *_ap_ae(w, d))
                if vc:
                    vc_reihe[klasse] = max(vc, vc_reihe[klasse] or 0.0)
                bisher = je_art.get(einsatz, (0.0,) * 4)
                je_art[einsatz] = tuple(
                    max(a, b or 0.0) for a, b in zip(bisher, werte, strict=True)
                )
    return {
        d: {klasse: (vc, je_d.get(d, {}).get(klasse, {})) for klasse, vc in vc_reihe.items()}
        for d in (*je_d, None)
    }


def _ap_ae(w, d):
    """ap and ae of one use as the file has them, mm or multiples of `d` – None: not named."""
    ap = w.get("ap") if "ap" in w else (w["ap_d"] * d if "ap_d" in w else None)
    ae = w.get("ae") if "ae" in w else (w["ae_d"] * d if "ae_d" in w else None)
    return ap, ae


def _name(werkzeug):
    return werkzeug.name or wz.beispielname(werkzeug)


# --- Dubletten ------------------------------------------------------------------------------


def _artikel_schluessel(hersteller, artikel):
    return (hersteller.strip().lower(), re.sub(r"\s+", "", artikel).lower()) if artikel else None


_MASS_FELDER = tuple(f for f in wz.ZAHLEN_FELDER if f != "auskragung")


def _masse_schluessel(reihe, groesse, werkzeug):
    """Art, Hersteller, Marke, Beschichtung, Schneidstoff, Schneiden und alle Maße – gleich heißt:
    dasselbe Werkzeug. Die Maße in der Reihenfolge von _MASS_FELDER, nur die Zahlen, und jede 0
    dieselbe: Als Paare (Feld, Zahl) belegte der Vergleich über 320 000 Größen 630 MB – mehr als
    die Reihen selbst (gemessen 2026-12-19)."""
    beschichtung = str(groesse.get("_beschichtung") or reihe.gemeinsam.get("_beschichtung") or "")
    masse = tuple(
        round(float(getattr(werkzeug, feld, 0.0) or 0.0), 4) or 0.0 for feld in _MASS_FELDER
    )
    return (
        werkzeug.art,
        werkzeug.hersteller.strip().lower(),
        reihe.marke.strip().lower(),
        beschichtung.strip().lower(),
        werkzeug.schneidstoff,
        int(werkzeug.schneiden),
        masse,
    )


class _Index:
    """Was die Kiste schon hat – zum Vergleichen: Kennungen (mit der Datei, aus der sie kommen;
    "" eingebaut), Artikelnummern je Hersteller und die vollständigen Maße."""

    def __init__(self, reihen=()):
        self.kennungen = {}
        self.artikel = {}
        self.masse = {}
        self.hinzu(reihen)

    def hinzu(self, reihen):
        for reihe in reihen:
            self.kennungen[reihe.kennung] = reihe.datei
            for groesse, werkzeug in zip(
                reihe.groessen, wk.werkzeuge(reihe, mit_werten=False), strict=True
            ):
                self.merke(reihe, groesse, werkzeug)

    def kopie(self):
        """Eine Kopie, die weiterwachsen darf, ohne dass sich diese ändert."""
        neu = _Index()
        neu.kennungen = dict(self.kennungen)
        neu.artikel = dict(self.artikel)
        neu.masse = {k: dict(v) for k, v in self.masse.items()}
        return neu

    def merke(self, reihe, groesse, werkzeug, masse=None):
        """`masse`: _masse_schluessel, wenn schon gerechnet (beim Einlesen für dublette)."""
        schluessel = _artikel_schluessel(werkzeug.hersteller, werkzeug.artikel)
        # Wo es schon steht: (Name, Kennung) – übersetzt erst in der Meldung (_wo_text); so lässt
        # sich der Index mit den Reihen zwischenspeichern.
        wo = (werkzeug.name or _name(werkzeug), reihe.kennung)
        if schluessel is not None:
            self.artikel.setdefault(schluessel, wo)
        # Je Maßsatz die Artikelnummern, unter denen er schon da ist ("" ohne Nummer).
        if masse is None:
            masse = _masse_schluessel(reihe, groesse, werkzeug)
        self.masse.setdefault(masse, {}).setdefault(schluessel[1] if schluessel else "", wo)

    def dublette(self, reihe, groesse, werkzeug, masse=None):
        """Der Grund, warum diese Größe schon da ist – oder None. Gleiche Maße zählen nur, wenn
        nicht beide eine Artikelnummer haben und die verschieden sind: Zwei Artikel mit gleichen
        Maßen sind zwei Produkte (Beschichtung, Geometrie, Preis); eine Größe ohne Nummer mit
        denselben Maßen ist dasselbe Werkzeug."""
        schluessel = _artikel_schluessel(werkzeug.hersteller, werkzeug.artikel)
        if schluessel is not None and schluessel in self.artikel:
            return tr(
                "wd.grund.artikel", artikel=werkzeug.artikel, wo=_wo_text(self.artikel[schluessel])
            )
        if masse is None:
            masse = _masse_schluessel(reihe, groesse, werkzeug)
        gleiche = self.masse.get(masse) or {}
        if not gleiche:
            return None
        if schluessel is None:
            return tr("wd.grund.masse", wo=_wo_text(next(iter(gleiche.values()))))
        if "" in gleiche:
            return tr("wd.grund.masse", wo=_wo_text(gleiche[""]))
        return None


def _wo_text(wo):
    return tr("wd.wo", name=wo[0], kennung=wo[1])


def _basis_kopie():
    """Eine Kopie des Vergleichs über die eingebauten und die mitgelieferten Reihen – gebaut beim
    Prüfen der Kataloge und mit ihnen zwischengespeichert (sonst einmal gebaut: 82 000 Größen,
    3 s). Für jede eingelesene Datei aus allen neu gebaut, stand das Fenster bei „Aus Datei
    einlesen“ 4 s."""
    global _basis
    with _SPERRE:
        mitgelieferte()
        if _basis is None:
            _basis = _index_aus_dem_zwischenspeicher(_stand())
        if _basis is None:
            _basis = _Index([*wk.eingebaute(), *_mitgeliefert])
        return _basis.kopie()


# --- Der Ordner beim Benutzer ---------------------------------------------------------------

_gelesen = {}  # Pfad → (Größe, Änderungszeit, [Reihe])
_mitgeliefert = None  # die Reihen der mitgelieferten Dateien, einmal gelesen
_basis = None  # _Index der eingebauten und mitgelieferten Reihen (_basis_kopie)
_SPERRE = threading.RLock()
ZWISCHENSPEICHER = "werkzeugkiste_mitgeliefert.pickle"
INDEX_ENDUNG = ".index"  # daneben: der Vergleich (_basis), nur zum Einlesen von Dateien geladen


def _zwischenspeicher():
    """Die Datei, in der die geprüften mitgelieferten Reihen liegen, neben der Werkzeugverwaltung."""
    return os.path.join(os.path.dirname(wz.datei_pfad()), ZWISCHENSPEICHER)


def _stand():
    """Woraus die mitgelieferten Reihen gerechnet sind: die Dateien (Name, Größe, Zeit), der Code,
    der sie liest, und die Sprache (die Quelle steht übersetzt darin)."""
    from . import sprache

    ordner = mitgeliefert_ordner()
    teile = [sprache.aktuelle_sprache(), ordner]
    namen = sorted(os.listdir(ordner)) if os.path.isdir(ordner) else []
    for name in namen:
        info = os.stat(os.path.join(ordner, name))
        teile.append((name, info.st_size, info.st_mtime_ns))
    # Der Code nach seinem Inhalt, nicht nach der Zeit: Ein Update über den Addon-Manager schreibt
    # alle Dateien neu – nach der Zeit prüfte es dann die Kataloge jedes Mal neu (18 s im
    # Nebenrechner), auch wenn sich an diesen Dateien nichts geändert hatte.
    for pfad in (wk.__file__, wz.__file__, ws.__file__, kp.__file__, __file__):
        with open(pfad, "rb") as datei:
            inhalt = hashlib.blake2b(datei.read(), digest_size=12).hexdigest()
        teile.append((os.path.basename(pfad), inhalt))
    return repr(teile)


def _aus_dem_zwischenspeicher(stand):
    """Die Reihen aus dem Zwischenspeicher – None, wenn er nicht zum Stand passt. Der Vergleich
    über sie (_basis) liegt in einer eigenen Datei und kommt erst, wenn jemand eine Datei einliest
    (_basis_kopie): Mit den Reihen geladen, belegte er 630 MB zu deren 430 MB."""
    import pickle

    global _basis
    reihen = []
    try:
        # Erst der Stand daneben (ein paar Zeilen): Ein Zwischenspeicher der Fassung vor
        # 2026-12-19 ist ein einziges Stück – ihn zu öffnen, hieße alles laden (über 1 GB), nur um
        # zu sehen, dass er nicht passt.
        with (
            contextlib.suppress(OSError),
            open(_zwischenspeicher() + ".stand", encoding="utf-8") as datei,
        ):
            if datei.read() != stand:
                return None
        with open(_zwischenspeicher(), "rb") as datei:
            kopf = pickle.load(datei)
            if not isinstance(kopf, dict) or kopf.get("stand") != stand:
                return None
            if kopf.get("teile") is None:
                return None  # die Fassung vor 2026-12-19 (alles in einem Stück): neu lesen
            for _teil in range(kopf["teile"]):
                reihen += pickle.load(datei)
    except Exception:  # fehlt, alt, kaputt: neu lesen
        return None
    _basis = None
    return reihen


def _index_aus_dem_zwischenspeicher(stand):
    """Der Vergleich über die eingebauten und mitgelieferten Reihen aus seiner Datei – None, wenn
    sie fehlt oder nicht zum Stand passt (dann baut ihn _basis_kopie aus den Reihen)."""
    import pickle

    try:
        with open(_zwischenspeicher() + INDEX_ENDUNG, "rb") as datei:
            daten = pickle.load(datei)
    except Exception:
        return None
    if not isinstance(daten, dict) or daten.get("stand") != stand:
        return None
    if not isinstance(daten.get("index"), tuple) or len(daten["index"]) != 3:
        return None
    index = _Index()
    index.kennungen, index.artikel, index.masse = daten["index"]
    return index


class _Schreiber:
    """Schreibt den Zwischenspeicher Stück für Stück: erst der Kopf (Stand, Zahl der Stücke), dann
    je Katalogdatei ihre Reihen, zuletzt der Vergleich in seine eigene Datei und der Stand
    daneben. So muss, wer nur vorbereitet (ein Nebenrechner), nie alle Reihen zugleich halten.
    Scheitert das Schreiben, bleibt der alte Zwischenspeicher – es ist nur eine Abkürzung."""

    def __init__(self, stand, teile):
        import pickle

        self._pickle = pickle
        self.stand = stand
        self.pfad = _zwischenspeicher()
        self.datei = None
        try:
            os.makedirs(os.path.dirname(self.pfad), exist_ok=True)
            self.datei = open(self.pfad + ".neu", "wb")  # noqa: SIM115 – offen bis fertig()
            pickle.dump({"stand": stand, "teile": teile}, self.datei, pickle.HIGHEST_PROTOCOL)
        except (OSError, MemoryError) as fehler:
            self._aufgeben(fehler)

    def teil(self, reihen):
        if self.datei is None:
            return
        try:
            self._pickle.dump(reihen, self.datei, self._pickle.HIGHEST_PROTOCOL)
        except (OSError, MemoryError) as fehler:
            self._aufgeben(fehler)

    def fertig(self, index):
        if self.datei is None:
            return
        try:
            self.datei.close()
            with open(self.pfad + INDEX_ENDUNG + ".neu", "wb") as datei:
                daten = {
                    "stand": self.stand,
                    "index": (index.kennungen, index.artikel, index.masse),
                }
                self._pickle.dump(daten, datei, self._pickle.HIGHEST_PROTOCOL)
            os.replace(self.pfad + INDEX_ENDUNG + ".neu", self.pfad + INDEX_ENDUNG)
            os.replace(self.pfad + ".neu", self.pfad)
            # Der Stand daneben: ob der Zwischenspeicher passt, ohne ihn zu laden (beim Start).
            with open(self.pfad + ".stand", "w", encoding="utf-8") as datei:
                datei.write(self.stand)
            self.datei = None
        except (OSError, MemoryError) as fehler:
            self._aufgeben(fehler)

    def _aufgeben(self, fehler):
        # MemoryError: in einem Nebenrechner mit begrenztem Adressraum (Prüfläufe,
        # CAMADDON_ARBEITER_GB) scheiterte pickle.dump am Geist – der Auftrag „vorbereiten“ mit
        # (2026-11-29). Der Zwischenspeicher ist nur eine Abkürzung; die Reihen sind da.
        if self.datei is not None:
            with contextlib.suppress(OSError):
                self.datei.close()
        self.datei = None
        for pfad in (self.pfad + ".neu", self.pfad + INDEX_ENDUNG + ".neu"):
            with contextlib.suppress(OSError):
                os.remove(pfad)
        FreeCAD.Console.PrintLog(f"CAM-Addon: Werkzeugkiste nicht zwischengespeichert: {fehler}\n")


def mitgelieferte():
    """Die Reihen der Kataloge (mitgeliefert_ordner: im Addon oder geladen) – gegen die eingebauten
    und die Dateien davor geprüft, einmal gelesen. Die geprüften Reihen bleiben zwischengespeichert
    (ZWISCHENSPEICHER): mit den Katalogen der Hersteller (über 40 000 Größen) dauerte das Prüfen
    5 s – solange sich Dateien, Code und Sprache nicht ändern, liest es sie von dort."""
    with _SPERRE:  # der Faden beim Start (gui_start) und das Fenster nicht zugleich
        return _mitgelieferte()


def _mitgelieferte():
    global _mitgeliefert
    if _mitgeliefert is None:
        stand = _stand()
        _mitgeliefert = _aus_dem_zwischenspeicher(stand)
    if _mitgeliefert is None:
        reihen = []
        index = _pruefen_und_speichern(stand, reihen)
        global _basis
        _mitgeliefert = reihen
        _basis = index  # eingebaut und mitgeliefert – der Vergleich fürs Einlesen
    return _mitgeliefert


def _pruefen_und_speichern(stand, reihen=None):
    """Liest und prüft die Katalogdateien, eine nach der anderen, und schreibt sie in den
    Zwischenspeicher. `reihen`: eine Liste, die die Reihen aufnimmt – ohne sie behält es keine
    (vorbereiten im Nebenrechner: nur die der Datei, die gerade gelesen wird, statt aller
    320 000 Größen). Gibt den Vergleich über alle zurück (_Index); seine Kennungen zählen die
    Reihen."""
    index = _Index(list(wk.eingebaute()))  # wächst mit jeder Datei (lesen)
    ordner = mitgeliefert_ordner()
    namen = sorted(os.listdir(ordner)) if os.path.isdir(ordner) else []
    namen = [name for name in namen if name.lower().endswith(".json")]
    schreiber = _Schreiber(stand, len(namen))
    for name in namen:
        with einheiten.festgehalten():
            pruefung = lesen(os.path.join(ordner, name), index=index)
        for satz in pruefung.fehler + pruefung.doppelt:
            FreeCAD.Console.PrintWarning(f"CAM-Addon: {name}: {satz}\n")
        schreiber.teil(pruefung.reihen)
        if reihen is not None:
            reihen += pruefung.reihen
    schreiber.fertig(index)
    return index


def freigeben(immer=False):
    """Die Reihen und den Vergleich aus dem Speicher nehmen (das Fenster „Werkzeuge der
    Hersteller“ ist zu): 320 000 Größen belegen rund 0,5 GB, der Vergleich noch einmal so viel.
    Beim nächsten Mal kommen sie wieder aus dem Zwischenspeicher. Was frei wird, geht ans System
    zurück (nebenrechner.speicher_zurueckgeben) – mit `immer` auch, wenn hier schon nichts mehr
    lag: Der Aufrufer hat die Reihen selbst noch gehalten und eben erst losgelassen.

    In einem Zug (0,1 bis 0,6 s) – für Prüfungen und Nebenrechner. Das Fenster nimmt
    `freigeben_schritte`."""
    for _schritt in freigeben_schritte(immer):
        pass


FREIGEBEN_BUDGET = 0.006  # s: so lange arbeitet ein Schritt von freigeben_schritte höchstens


def freigeben_schritte(immer=False, budget=FREIGEBEN_BUDGET):
    """Wie `freigeben`, aber in kleinen Schritten: ein Generator, der nach höchstens `budget`
    Sekunden Arbeit abgibt (und sagt, woran er war: "reihen", "index", "gc", "zurueck") – das
    Fenster ruft ihn im Leerlauf weiter (gui_werkzeuge.kataloge_spaeter_freigeben) und bleibt
    dabei frei. Gemessen 2026-12-19: Die Reihen loszulassen kostet 70 ms am Stück (je 200 Reihen
    bis 5 ms), dazu der Vergleich; in einem Zug stand das Fenster 0,1 bis 0,6 s.

    Gleich am Anfang gehören Reihen und Vergleich nur noch diesem Generator: Wer inzwischen
    wieder welche braucht (die Werkzeugkiste steht wieder offen), lädt neue aus dem
    Zwischenspeicher, und hier geht nur das Alte weg. Die Liste selbst bleibt, wie sie ist –
    hält sie noch jemand, behält er sie ganz."""
    import gc
    import time

    global _mitgeliefert, _basis
    with _SPERRE:
        if _mitgeliefert is None and _basis is None and not immer:
            return
        stapel = list(_mitgeliefert or ())
        index = _basis
        _mitgeliefert = None
        _basis = None
    ende = time.perf_counter() + budget
    while stapel:
        del stapel[-20:]
        if time.perf_counter() >= ende:
            yield "reihen"
            ende = time.perf_counter() + budget
    if index is not None:
        # Drei Wörterbücher mit zusammen über 500 000 Einträgen: am Stück losgelassen ein Halt,
        # den niemand unterbrechen kann – darum Eintrag für Eintrag.
        for woerterbuch in (index.masse, index.artikel, index.kennungen):
            while woerterbuch:
                for _nummer in range(min(200, len(woerterbuch))):
                    woerterbuch.popitem()
                if time.perf_counter() >= ende:
                    yield "index"
                    ende = time.perf_counter() + budget
        index = None
    yield "reihen"
    # Was beim Laden im Kreis hängen blieb, hält sonst ganze Speicherblöcke fest (gemessen: ohne
    # 677 MB, mit 470 MB). Erst jetzt, wo die Reihen weg sind: Die Dauer wächst mit der Zahl der
    # lebenden Objekte (mit den Reihen 600 000 mehr).
    gc.collect()
    yield "gc"
    try:
        from . import nebenrechner

        nebenrechner.speicher_zurueckgeben(immer=True)
    except Exception as fehler:  # noqa: BLE001 – dann bleibt es beim Prozess, bis er es braucht
        FreeCAD.Console.PrintLog(f"CAM-Addon: Speicher nicht zurückgegeben: {fehler}\n")
    yield "zurueck"


def bereit():
    """Liegen die mitgelieferten Reihen schon im Speicher (dann kostet mitgelieferte() nichts)?"""
    return _mitgeliefert is not None


def aus_dem_zwischenspeicher_laden():
    """Die Reihen aus dem Zwischenspeicher holen, wenn er zu Dateien, Code und Sprache passt (0,1 s
    bei 82 000 Größen) – True, wenn sie dann da sind; sonst bleibt alles, wie es ist."""
    global _mitgeliefert
    with _SPERRE:
        if _mitgeliefert is None:
            _mitgeliefert = _aus_dem_zwischenspeicher(_stand())
        return _mitgeliefert is not None


def vorbereiten(sprache_code=""):
    """Im Nebenrechner: die Reihen prüfen und zwischenspeichern – in der Sprache des Fensters (der
    Arbeiter hat seine eigene Kopie der Einstellungen). Gibt die Zahl der Reihen zurück (0, wenn
    der Zwischenspeicher schon passte)."""
    from . import sprache

    if sprache_code and sprache_code != sprache.aktuelle_sprache():
        sprache.setze_sprache(sprache_code)
    with _SPERRE:
        if _mitgeliefert is not None:
            return len(_mitgeliefert)
        if zwischenspeicher_aktuell():
            return 0  # liegt schon passend auf der Platte: nichts laden
        # Nur prüfen und schreiben, keine Reihe behalten: Mit allen im Speicher wuchs der Arbeiter
        # auf 1,5 GB – am 3-Achs-Testteil die Spitze des ganzen Laufs (gemessen 2026-12-19).
        index = _pruefen_und_speichern(_stand())
        return len(index.kennungen) - len(wk.eingebaute())


def zwischenspeicher_aktuell():
    """Passt der Zwischenspeicher zu Dateien, Code und Sprache – ohne ihn zu laden (der Stand
    steht daneben)?"""
    try:
        with open(_zwischenspeicher() + ".stand", encoding="utf-8") as datei:
            return datei.read() == _stand() and os.path.isfile(_zwischenspeicher())
    except OSError:
        return False


def im_hintergrund_vorbereiten(laden=True):
    """Die Reihen bereitstellen, ohne das Fenster aufzuhalten. Ohne `laden` (beim Start, nach dem
    Laden der Kataloge) nur dafür sorgen, dass der Zwischenspeicher passt – das Fenster nimmt sie
    erst, wenn jemand sie braucht (Werkzeugkiste, Vorschläge aus dem Katalog): Geladen belegen
    140 000 Größen über 400 MB. Mit `laden`: aus dem Zwischenspeicher – sonst
    prüft ein Nebenrechner (ein eigener Prozess) und schreibt ihn, danach kommen sie von dort. Im
    Faden des Fensters hielt das Prüfen (4–6 s reines Python) FreeCAD bis 7 s an, nach jedem
    Update einmal (der Code gehört zum Stand des Zwischenspeichers). Ohne Nebenrechner, oder hat
    er keinen passenden geschrieben: ein Faden wie bisher. Läuft es schon: nichts."""
    global _vorbereitung
    if _vorbereitung is not None or bereit():
        return
    if not laden and zwischenspeicher_aktuell():
        return
    if laden and aus_dem_zwischenspeicher_laden():
        return
    from . import nebenrechner as nr
    from . import sprache

    def im_faden():
        global _vorbereitung
        _vorbereitung = "faden"

        def lesen():
            global _vorbereitung
            try:
                mitgelieferte()
            except Exception as fehler:  # noqa: BLE001 – dann eben beim Öffnen
                FreeCAD.Console.PrintLog(f"CAM-Addon: Werkzeugkiste nicht vorbereitet: {fehler}\n")
            finally:
                _vorbereitung = None

        threading.Thread(target=lesen, name="Werkzeugkiste", daemon=True).start()

    if _NEBENRECHNER_VERSUCHT:
        im_faden()
        return
    try:
        auftrag = nr.pool().auftrag(
            "werkzeugkiste_datei", "vorbereiten", sprache.aktuelle_sprache()
        )
    except Exception:  # noqa: BLE001 – kein Nebenrechner (NichtVerfuegbar)
        im_faden()
        return

    def fertig(_auftrag):
        global _vorbereitung, _NEBENRECHNER_VERSUCHT
        _vorbereitung = None
        passt = aus_dem_zwischenspeicher_laden() if laden else zwischenspeicher_aktuell()
        if not passt:
            _NEBENRECHNER_VERSUCHT = True  # passt nicht (anderer Stand): einmal, dann der Faden

    auftrag.bei_fertig = fertig
    _vorbereitung = auftrag


def wird_vorbereitet():
    """Bereitet ein Nebenrechner (oder ein Faden) die Reihen gerade vor?"""
    return _vorbereitung is not None


_vorbereitung = None  # der Auftrag (oder „faden“), der die Reihen gerade vorbereitet
_NEBENRECHNER_VERSUCHT = False


def eingelesene():
    """Die Reihen aller Dateien im Ordner – jede gegen die eingebauten, die mitgelieferten und
    die Dateien davor geprüft; was dabei herausfällt, sagt die Konsole (was es schon gibt, in
    einer Zeile je Datei – eine früher eingelesene Liste, die jetzt mitkommt, wäre sonst eine Zeile
    je Reihe). Gelesen wird nur, was sich geändert hat."""
    ergebnis = []
    index = None  # der Vergleich, erst gebaut, wenn eine Datei neu zu lesen ist
    for pfad in dateien():
        try:
            stat = os.stat(pfad)
            stempel = (stat.st_size, stat.st_mtime_ns)
        except OSError:
            continue
        gemerkt = _gelesen.get(pfad)
        if gemerkt is None or gemerkt[0] != stempel:
            if index is None:
                index = _basis_kopie()
                index.hinzu(ergebnis)  # die Dateien davor
            pruefung = lesen(pfad, index=index)  # was die Datei behält, kommt hinein
            for satz in pruefung.fehler:
                FreeCAD.Console.PrintWarning(f"CAM-Addon: {pruefung.datei}: {satz}\n")
            if pruefung.doppelt:
                FreeCAD.Console.PrintWarning(
                    "CAM-Addon: "
                    + tr(
                        "wd.doppelt_zusammen",
                        datei=pruefung.datei,
                        anzahl=len(pruefung.doppelt),
                        ordner=ordner(),
                    )
                    + "\n"
                )
            _gelesen[pfad] = (stempel, pruefung.reihen)
        elif index is not None:
            index.hinzu(_gelesen[pfad][1])
        reihen = _gelesen[pfad][1]
        ergebnis.extend(reihen)
    return ergebnis


def vergessen():
    """Liest beim nächsten Mal alles neu (nach einlesen(), in Prüfungen)."""
    _gelesen.clear()


def einlesen(pfad):
    """Prüft die Datei und legt sie in den Ordner, wenn sie brauchbare Reihen hat – eine Datei
    gleichen Namens dort ersetzt sie. Gibt die Pruefung zurück (`ziel` gesetzt, wenn sie liegt)."""
    pruefung = lesen(pfad)
    if not pruefung.reihen:
        return pruefung
    ziel = os.path.join(ordner(), pruefung.datei)
    os.makedirs(ordner(), exist_ok=True)
    if not (os.path.exists(ziel) and os.path.samefile(pfad, ziel)):
        shutil.copyfile(pfad, ziel)
    vergessen()
    pruefung.ziel = ziel
    return pruefung


def entfernen(name):
    """Nimmt die eingelesene Datei `name` aus dem Ordner; True, wenn sie da war."""
    ziel = os.path.join(ordner(), os.path.basename(name))
    if not os.path.isfile(ziel):
        return False
    os.remove(ziel)
    vergessen()
    return True


def vorlage_schreiben(pfad):
    """Schreibt das vollständige Beispiel (beispiele/werkzeugkiste_beispiel.json) als Vorlage."""
    shutil.copyfile(BEISPIEL, pfad)
    return pfad
