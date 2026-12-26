# Prüft das Einlesen eigener Werkzeugkiste-Dateien (T-007, werkzeugkiste_datei.py): Das Beispiel
# aus beispiele/ liest sich fehlerfrei, Schnittwerte landen als Katalogwerte (vc aus der Reihe,
# fz je Größe, ap/ae als Vielfache von D, fehlende fz als Richtwert, nie schneller als die Datei);
# Dubletten werden exakt erkannt – gleiche Kennung, gleiche Artikelnummer, gleiche Maße ohne
# Nummer – in der Datei selbst, gegen die eingebaute Kiste und zwischen Dateien; zwei
# Artikelnummern mit gleichen Maßen sind zwei Produkte. Eingelesene Dateien liegen im Ordner und
# stehen in werkzeugkiste.reihen(); hinzufuegen() in die eigene Kiste lässt gleiche Maße aus
# (Manuel, 2026-10-10: „3 mal den Schaftfräser 12 von Hoffmann … exakt verglichen“).
import json
import os
import shutil
import sys
import tempfile

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

from camaddon import sprache
from camaddon import werkzeuge as wz
from camaddon import werkzeugkiste as wk
from camaddon import werkzeugkiste_datei as wd

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


def nahe(a, b, toleranz=1e-6):
    return abs(a - b) <= toleranz


def schreibe(pfad, reihen):
    with open(pfad, "w", encoding="utf-8") as datei:
        json.dump({"format": wd.FORMAT, "version": 1, "reihen": reihen}, datei, ensure_ascii=False)
    return pfad


sprache.setze_sprache("de")
tmp = tempfile.mkdtemp()
wd.ordner = lambda: os.path.join(tmp, "werkzeugkiste")
wd.vergessen()
eingebaut = len(wk.eingebaute())

# --- Die mitgelieferte Liste (P-2026-10-16-48): fehlerfrei, nichts doppelt gegen die eingebaute
# Kiste, jedes Werkzeug mit Ø, die nachgelesenen vc darin; in reihen() nach den eingebauten ---------
mitgeliefert = wd.mitgelieferte()
hoffmann = [r for r in mitgeliefert if r.datei == "hoffmann.json"]
pruefe(len(hoffmann) == 77, f"hoffmann.json: {len(hoffmann)} Reihen")
# Die Kataloge der Hersteller (W-042): mehr als 700 Reihen, über 12 000 Größen, alle in reihen().
pruefe(len(mitgeliefert) > 700, f"mitgeliefert: {len(mitgeliefert)} Reihen")
pruefe(sum(r.anzahl for r in mitgeliefert) > 12000, "mitgeliefert: zu wenig Größen")
pruefe(len(wk.reihen()) == eingebaut + len(mitgeliefert), f"reihen(): {len(wk.reihen())}")
# Der Zwischenspeicher (über 40 000 Größen zu prüfen dauerte 5 s): liegt beim Benutzer, liefert
# dieselben Reihen; ein anderer Stand (hier: eine andere Sprache) liest neu.
pruefe(os.path.exists(wd._zwischenspeicher()), "kein Zwischenspeicher")
wd._mitgeliefert = None
wieder = wd.mitgelieferte()
pruefe(
    [(r.kennung, r.anzahl, r.quelle) for r in wieder]
    == [(r.kennung, r.anzahl, r.quelle) for r in mitgeliefert],
    "aus dem Zwischenspeicher anders",
)
pruefe(wd._aus_dem_zwischenspeicher("ein anderer Stand") is None, "fremder Stand angenommen")
# Der Vergleich (_basis) liegt in einer eigenen Datei und kommt erst, wenn ihn jemand braucht
# (2026-12-19: mit den Reihen geladen belegte er 630 MB zu deren 430 MB); freigeben() nimmt beides
# aus dem Speicher; vorbereiten() (der Nebenrechner) lädt nichts, wenn der Zwischenspeicher passt,
# und behält keine Reihe, wenn es ihn schreibt.
pruefe(os.path.exists(wd._zwischenspeicher() + wd.INDEX_ENDUNG), "kein Vergleich daneben")
pruefe(wd._basis is None, "der Vergleich kam mit den Reihen")
vergleich = wd._basis_kopie()
pruefe(
    len(vergleich.kennungen) == eingebaut + len(mitgeliefert),
    f"Vergleich: {len(vergleich.kennungen)} Kennungen",
)
pruefe(sum(len(v) for v in vergleich.masse.values()) > 12000, "Vergleich: zu wenig Maße")
del vergleich
wd.freigeben()
pruefe(not wd.bereit() and wd._basis is None, "freigeben() ließ etwas da")
# Dasselbe in kleinen Schritten (für das Fenster, gui_werkzeuge.kataloge_spaeter_freigeben): Gleich
# beim ersten Schritt ist alles aus dem Modul, die Liste eines Aufrufers bleibt, wie sie ist.
wd.mitgelieferte()
wd._basis_kopie()
schritte = wd.freigeben_schritte()
erster = next(schritte)
pruefe(not wd.bereit() and wd._basis is None, "freigeben_schritte: nach dem ersten Schritt noch da")
arten = [erster, *schritte]
pruefe(
    "index" in arten and arten[-2:] == ["gc", "zurueck"] and len(arten) > 5,
    f"freigeben_schritte: {arten[:3]} … {arten[-3:]} ({len(arten)})",
)
pruefe(list(wd.freigeben_schritte()) == [], "freigeben_schritte ohne Reihen: nichts zu tun")
pruefe(len(wieder) == len(mitgeliefert) > 1000, "freigeben_schritte leerte die Liste des Aufrufers")
pruefe(wd.vorbereiten() == 0 and not wd.bereit(), "vorbereiten() lud trotz passendem Stand")
os.remove(wd._zwischenspeicher() + ".stand")
pruefe(not wd.zwischenspeicher_aktuell(), "ohne Stand-Datei aktuell")
pruefe(wd.vorbereiten() == len(mitgeliefert), "vorbereiten(): andere Zahl der Reihen")
pruefe(not wd.bereit() and wd.zwischenspeicher_aktuell(), "vorbereiten(): behalten oder nicht da")
pruefe(
    [(r.kennung, r.groessen, r.werte_je_groesse) for r in wd.mitgelieferte()]
    == [(r.kennung, r.groessen, r.werte_je_groesse) for r in mitgeliefert],
    "nach vorbereiten() anders",
)
# Jede Datei fehlerfrei und ohne Dubletten gegen das, was vor ihr geladen ist.
davor = list(wk.eingebaute())
for name in sorted(n for n in os.listdir(wd.mitgeliefert_ordner()) if n.endswith(".json")):
    p = wd.lesen(os.path.join(wd.mitgeliefert_ordner(), name), list(davor))
    pruefe(not p.fehler and not p.doppelt, f"{name}: {p.fehler[:2]} {p.doppelt[:2]}")
    davor += p.reihen
fasen = next((r for r in mitgeliefert if r.kennung == "garant-208080"), None)
fasen_p1 = [e for w in (wk.werkzeuge(fasen) if fasen else []) for e in w.schnittwerte.get("P1", [])]
pruefe(fasen_p1 and all(e.vc == 60 for e in fasen_p1), f"208080 in P1: {fasen_p1[:1]}")
# Für die Prüfungen des Einlesens: ohne die Liste (sonst wäre vieles doppelt).
wd.MITGELIEFERT = os.path.join(tmp, "ohne_liste")
wd._mitgeliefert = None

# --- Das Beispiel – gegen eine leere Kiste gelesen (die eingebaute hat es schon) -------------
p = wd.lesen(wd.BEISPIEL, vorhandene=[])
pruefe(not p.fehler and not p.doppelt, f"Beispiel: {p.fehler} {p.doppelt}")
pruefe(len(p.reihen) >= 2 and p.anzahl >= 3, f"Beispiel: {len(p.reihen)} Reihen, {p.anzahl} Größen")
kugel = next((r for r in p.reihen if r.kennung == "holex-207125"), None)
pruefe(kugel is not None, f"holex-207125 fehlt: {[r.kennung for r in p.reihen]}")
if kugel is not None:
    pruefe(kugel.datei == "werkzeugkiste_beispiel.json" and kugel.marke == "HOLEX", "Datei, Marke")
    pruefe("aus Datei" in kugel.quelle, f"Quelle: {kugel.quelle!r}")
    w6 = next(w for w in wk.werkzeuge(kugel) if w.durchmesser == 6)
    pruefe(
        w6.name == "HOLEX 207125 6" and w6.artikel == "207125 6" and w6.schneiden == 2,
        f"Ø 6: {w6.name!r} {w6.artikel!r} z{w6.schneiden}",
    )
    pruefe(
        w6.hersteller == "Hoffmann Group" and w6.link.endswith("207125-6"), "Ø 6: Hersteller, Link"
    )
    p1 = next(e for e in w6.schnittwerte["P1"] if e.art == wz.SCHLICHTEN)
    pruefe(
        p1.vc == 140 and nahe(p1.fz, 0.037) and nahe(p1.ap, 0.3) and nahe(p1.ae, 0.3),
        f"Ø 6 P1 Schlichten: {p1}",
    )
    m = next(e for e in w6.schnittwerte["M"] if e.art == wz.SCHLICHTEN)
    pruefe(m.vc == 80 and m.fz > 0, f"Ø 6 M Schlichten (fz Richtwert): {m}")
    schruppen = next(e for e in w6.schnittwerte["P1"] if e.art == wz.SCHRUPPEN)
    pruefe(0 < schruppen.vc <= 140, f"Ø 6 P1 Schruppen (Richtwert, nie über 140): {schruppen}")
    pruefe(
        wk.RICHTWERTE not in w6.bezeichnung
        and "TiAlN" in w6.bezeichnung
        and "23.93" in w6.bezeichnung,
        f"Ø 6 Bezeichnung: {w6.bezeichnung!r}",
    )
# Gegen die eingebaute Kiste ist das Beispiel doppelt: dieselben Artikel (HOLEX 207125, 206357).
p = wd.lesen(wd.BEISPIEL)
pruefe(
    not p.reihen and p.doppelt and any("Artikel" in d for d in p.doppelt),
    f"Beispiel gegen die Kiste: {[r.kennung for r in p.reihen]} {p.doppelt[:2]}",
)

# --- Eine eigene Datei mit Dubletten und Fehlern -------------------------------------------
masse_12 = {"durchmesser": 12, "schneidenlaenge": 26, "gesamtlaenge": 83, "schaft": 12}
reihe_a = {
    "kennung": "probe-a",
    "art": "schaftfraeser",
    "hersteller": "Probe GmbH",
    "marke": "PROBE",
    "titel": "Probe VHM",
    "quelle": "Probe, 2026-10-10",
    "gemeinsam": {"schneiden": 4, "schneidstoff": "HM", "beschichtung": "TiAlN"},
    "schnittwerte": {"P1": {"schruppen": {"vc": 200, "f": 0.4}}},
    "groessen": [
        {"durchmesser": 12, "schneidenlaenge": 26, "gesamtlänge": 83, "schaft": 12, "artikel": "P-12"},
        dict(masse_12, artikel="p -12"),  # dieselbe Artikelnummer, anders geschrieben
        dict(masse_12),  # ohne Nummer, exakt dieselben Maße
        dict(masse_12, artikel="P-12-X"),  # andere Nummer, dieselben Maße: ein anderes Produkt
        {"durchmesser": 10, "schneidenlaenge": 22, "gesamtlaenge": 72, "schaft": 10, "artikel": "P-10", "unsinn": 1},
    ],
}  # fmt: skip
reihe_b = dict(reihe_a, titel="Kennung doppelt")
reihe_c = dict(reihe_a, kennung=wk.eingebaute()[0].kennung, titel="Kennung eingebaut")
reihe_d = dict(reihe_a, kennung="probe-d", art="laserschwert")
reihe_e = dict(reihe_a, kennung="Probe_E")
reihe_k = {
    "kennung": "probe-k",
    "art": "konikfraeser",
    "hersteller": "Probe GmbH",
    "titel": "Probe Tonnenfräser konische Form, TiAlN",
    "quelle": "Probe, 2026-10-10",
    "gemeinsam": {"schneiden": 4, "beschichtung": "TiAlN"},
    "groessen": [{"durchmesser": 16, "gesamtlaenge": 90, "schaft": 16, "artikel": "K-16"}],
}  # fmt: skip
reihe_f = {
    "kennung": "probe-f",
    "art": "bohrer",
    "hersteller": "Probe GmbH",
    "titel": "Probe Bohrer",
    "quelle": "Probe, 2026-10-10",
    "groessen": [
        {"durchmesser": 8.5, "schneiden": 2, "gesamtlaenge": 100, "artikel": "B-85", "schneidstoff": "Unobtainium"}
    ],
    "schnittwerte": {"XX": {"bohren": {"vc": 1}}, "P1": {"schruppen": {"vc": 1}, "bohren": {"vc": 80, "f": 0.2}}},
}  # fmt: skip
datei1 = schreibe(
    os.path.join(tmp, "werkzeugkiste_probe.json"),
    [reihe_a, reihe_b, reihe_c, reihe_d, reihe_e, reihe_f, reihe_k],
)
p = wd.lesen(datei1)
pruefe(
    [r.kennung for r in p.reihen] == ["probe-a", "probe-f", "probe-k"],
    f"Reihen: {[r.kennung for r in p.reihen]}",
)
# Der Konikfräser ohne Kegelwinkel mit „Tonnenfräser“ im Titel: zwei Hinweise, die Beschichtung
# steht nicht doppelt in der Bezeichnung (Manuels Agent, 2026-10-10).
pruefe(
    any("kegelwinkel" in h for h in p.hinweise) and any("tonnenfräser" in h for h in p.hinweise),
    f"Konik-Hinweise: {p.hinweise}",
)
wk_k = wk.werkzeuge(p.reihen[2])[0]
pruefe(wk_k.bezeichnung.lower().count("tialn") == 1, f"Beschichtung doppelt: {wk_k.bezeichnung!r}")
pruefe(len(p.fehler) == 4, f"Fehler ({len(p.fehler)}): {p.fehler}")
pruefe(len(p.doppelt) == 2, f"Dubletten ({len(p.doppelt)}): {p.doppelt}")
pruefe(
    any("Artikel" in d for d in p.doppelt) and any("Maße" in d for d in p.doppelt),
    f"Gründe: {p.doppelt}",
)
a = p.reihen[0] if p.reihen else None
if a is not None:
    pruefe(
        a.anzahl == 3 and [g.get("artikel") for g in a.groessen] == ["P-12", "P-12-X", "P-10"],
        f"probe-a: {[g.get('artikel') for g in a.groessen]}",
    )
    pruefe(
        any("gesamtlänge" in h for h in p.hinweise) and any("unsinn" in h for h in p.hinweise),
        f"Hinweise: {p.hinweise}",
    )
    wa = wk.werkzeuge(a)
    pruefe(
        wa[0].gesamtlaenge == 83 and wa[0].name == "PROBE P-12" and "TiAlN" in wa[0].bezeichnung,
        f"P-12: {wa[0]}",
    )
    pruefe(wa[0].schneidstoff == wz.VHM, f"„HM“ nicht als VHM gelesen: {wa[0].schneidstoff!r}")
    s = next(e for e in wa[0].schnittwerte["P1"] if e.art == wz.SCHRUPPEN)
    pruefe(s.vc == 200 and nahe(s.fz, 0.1), f"P-12 Schruppen (f 0,4 bei z 4): {s}")
    pruefe(
        any("XX" in h for h in p.hinweise) and any("schruppen" in h for h in p.hinweise),
        f"Bohrer-Hinweise: {p.hinweise}",
    )
    pruefe(any("Unobtainium" in h for h in p.hinweise), f"Schneidstoff-Hinweis fehlt: {p.hinweise}")
    wf = wk.werkzeuge(p.reihen[1])[0]
    b = wf.schnittwerte["P1"][0]
    pruefe(b.art == wz.BOHREN and b.vc == 80 and nahe(b.fz, 0.1), f"B-85 Bohren: {b}")

# --- Einlesen in den Ordner: in reihen(), nochmal ersetzt, zweite Datei mit Dublette ------
p = wd.einlesen(datei1)
pruefe(p.ziel and os.path.isfile(p.ziel) and not p.ersetzt, f"einlesen: {p.ziel!r} {p.ersetzt}")
pruefe(
    wk.reihe("probe-a") is not None and wk.reihe("probe-a").datei == "werkzeugkiste_probe.json",
    "nicht in der Kiste",
)
pruefe(len(wk.reihen()) == eingebaut + 3, f"Reihen: {len(wk.reihen())} statt {eingebaut + 3}")
p = wd.einlesen(datei1)
pruefe(
    sorted(p.ersetzt) == ["probe-a", "probe-f", "probe-k"]
    and len(p.doppelt) == 2
    and len(p.reihen) == 3,
    f"nochmal: {p.ersetzt} {p.doppelt}",
)
pruefe(len(wk.reihen()) == eingebaut + 3, "nochmal: Reihen doppelt")
reihe_g = {
    "kennung": "probe-g",
    "art": "schaftfraeser",
    "hersteller": "Probe GmbH",
    "marke": "PROBE",
    "titel": "Probe VHM, noch einmal",
    "quelle": "Probe, 2026-10-10",
    "gemeinsam": {"schneiden": 4},
    "groessen": [
        dict(masse_12, artikel="P-12"),
        {"durchmesser": 16, "schneidenlaenge": 32, "gesamtlaenge": 92, "schaft": 16, "artikel": "P-16"},
    ],
}  # fmt: skip
datei2 = schreibe(os.path.join(tmp, "werkzeugkiste_probe2.json"), [reihe_g, reihe_a])
p = wd.einlesen(datei2)
pruefe(
    len(p.reihen) == 1 and p.reihen[0].anzahl == 1 and len(p.doppelt) == 1 and len(p.fehler) == 1,
    f"zweite Datei: {p.doppelt} {p.fehler}",
)
pruefe(p.fehler and "werkzeugkiste_probe.json" in p.fehler[0], f"belegt durch: {p.fehler}")
pruefe(len(wk.reihen()) == eingebaut + 4, f"Reihen: {len(wk.reihen())}")
wd.vergessen()  # wie nach einem Neustart: der Ordner wird neu gelesen
pruefe(
    [r.kennung for r in wd.eingelesene()] == ["probe-a", "probe-f", "probe-k", "probe-g"],
    f"neu gelesen: {[r.kennung for r in wd.eingelesene()]}",
)
pruefe(wd.entfernen("werkzeugkiste_probe2.json") and len(wk.reihen()) == eingebaut + 3, "entfernen")
pruefe(not wd.entfernen("gibt_es_nicht.json"), "entfernen ohne Datei")
vorlage = wd.vorlage_schreiben(os.path.join(tmp, "vorlage.json"))
with open(vorlage, encoding="utf-8") as datei:
    pruefe(json.load(datei)["format"] == wd.FORMAT, "Vorlage")
p = wd.lesen(os.path.join(tmp, "kaputt.json"))
pruefe(len(p.fehler) == 1 and not p.reihen, f"fehlende Datei: {p.fehler}")

# --- In die eigene Werkzeugkiste: exakt verglichen -----------------------------------------
bibliothek = wz.Bibliothek([])
bericht = wk.hinzufuegen(bibliothek, ["probe-a"])
pruefe(len(bericht.neu) == 3 and not bericht.schon_da, f"hinzufuegen: {len(bericht.neu)}")
nochmal = wk.hinzufuegen(bibliothek, ["probe-a"])
pruefe(not nochmal.neu and len(nochmal.schon_da) == 3, f"nochmal: {nochmal}")
if bibliothek.werkzeuge:
    gleich = wz.Werkzeug.aus_dict(bibliothek.werkzeuge[0].als_dict())
    gleich.name, gleich.artikel, gleich.kennung = "ganz anders", "", "x"
    pruefe(
        wk.gleiche_masse(bibliothek.werkzeuge[0], gleich) and wk._schon_da(bibliothek, gleich),
        "gleiche Maße ohne Nummer nicht erkannt",
    )
    gleich.artikel = "ANDERS"
    pruefe(not wk._schon_da(bibliothek, gleich), "andere Artikelnummer gilt als dasselbe Werkzeug")
    gleich.artikel = ""
    gleich.schneidenlaenge += 0.5
    pruefe(
        not wk.gleiche_masse(bibliothek.werkzeuge[0], gleich),
        "andere Schneidenlänge gilt als gleich",
    )

# --- „ae max“ (P-2026-10-11-40): ae_max_d und ae_max kommen als Grenze in den Einsatz -----------
datei_max = schreibe(
    os.path.join(tmp, "werkzeugkiste_aemax.json"),
    [
        {
            "kennung": "probe-kugel-aemax",
            "art": "kugelfraeser",
            "hersteller": "Probe",
            "titel": "Kugelfräser mit Grenze",
            "quelle": "Prüfung, 2026-10-11",
            "gemeinsam": {"schneiden": 2, "schneidstoff": "vhm"},
            "schnittwerte": {"N1": {"schlichten": {"vc": 300, "fz": 0.05, "ae_max_d": 0.05}}},
            "groessen": [
                {"durchmesser": 8.0, "artikel": "PROBE-8", "gesamtlaenge": 63.0},
                {
                    "durchmesser": 10.0,
                    "artikel": "PROBE-10",
                    "gesamtlaenge": 72.0,
                    "schnittwerte": {"N1": {"schlichten": {"ae_max": 0.7}}},
                },
            ],
        }
    ],
)
p = wd.lesen(datei_max, vorhandene=[])
pruefe(
    not p.fehler and not any("ae_max" in h for h in p.hinweise), f"ae max: {p.fehler} {p.hinweise}"
)
if p.reihen:
    grenzen = {}
    for w in wk.werkzeuge(p.reihen[0]):
        schlicht = next((e for e in w.schnittwerte.get("N1", []) if e.art == wz.SCHLICHTEN), None)
        grenzen[w.durchmesser] = schlicht.ae_max if schlicht is not None else None
    pruefe(
        nahe(grenzen.get(8.0) or 0, 0.4) and nahe(grenzen.get(10.0) or 0, 0.7),
        f"ae max je Größe: {grenzen}",
    )
    # In der Werkzeugverwaltung gespeichert und wieder gelesen: dieselbe Grenze.
    zurueck = wz.Einsatz.aus_dict(wz.Einsatz(art=wz.SCHLICHTEN, ae_max=0.4).als_dict())
    pruefe(nahe(zurueck.ae_max, 0.4), f"ae max gespeichert: {zurueck.ae_max}")
    pruefe("ae_max" not in wz.Einsatz(art=wz.SCHLICHTEN).als_dict(), "ae max 0 wird gespeichert")

# --- Cutting data that cannot be true (katalogpruefung): dropped, the guide value takes its place and
# the tool says so; odd but correct values (counted over all supplied catalogues) stay ---------------


def eine(kennung, art, d, z, werte, **mehr):
    groesse = {"artikel": f"{kennung} {d}", "durchmesser": d, "schneiden": z, "gesamtlaenge": 60.0}
    return {
        "kennung": kennung,
        "hersteller": "Test",
        "titel": kennung,
        "quelle": "Test",
        "art": art,
        "groessen": [{**groesse, "schneidenlaenge": 2.5 * d, "schnittwerte": werte, **mehr}],
    }


schlecht = [
    # YG-1 GM814: the feed rate times 1000 in one class only.
    eine("t-gm", "schaftfraeser", 12.0, 3, {
        "P1": {"schruppen": {"vc": 315, "fz": 0.074}},
        "M": {"schruppen": {"vc": 165, "fz": 221818.2}},
    }),
    # OSG 8206: titanium 12 times steel; YG-1 SEME70: hardened steel 6 times.
    eine("t-klasse", "schaftfraeser", 10.0, 4, {
        "P1": {"schruppen": {"vc": 131, "fz": 0.1}},
        "M": {"schruppen": {"vc": 80, "fz": 0.05}},
        "S": {"schruppen": {"vc": 70, "fz": 1.2}},
        "H": {"schruppen": {"vc": 40, "fz": 0.45}},
    }),
    # Ceratizit 54 078: vc 1, fz is right. Ceratizit 10 721: f 180. Moldino: 0 and 0.0001.
    eine("t-vc", "schaftfraeser", 12.0, 4, {"P1": {"schlichten": {"vc": 1, "fz": 0.079}}}),
    eine("t-f180", "bohrer", 8.2, 2, {
        "P1": {"bohren": {"vc": 85, "f": 0.115}},
        "N2": {"bohren": {"f": 180}},
    }),
    eine("t-f0", "bohrer", 6.0, 2, {"P1": {"bohren": {"vc": 119, "f": 0}}}),
    eine("t-f0001", "bohrer", 10.0, 2, {"P1": {"bohren": {"vc": 119, "f": 0.0001}}}),
    # A series on the list: nothing of it counts, although no single value stands out.
    eine("seco-st5541", "schaftfraeser", 12.0, 4, {"P1": {"schruppen": {"vc": 620, "fz": 0.007}}}),
]  # fmt: skip
p = wd.lesen(schreibe(os.path.join(tmp, "schlecht.json"), schlecht), vorhandene=[])
pruefe(not p.fehler, f"unmögliche Werte: {p.fehler}")
pruefe(
    sum("nicht stimmen können" in h for h in p.hinweise) == len(schlecht),
    f"unmögliche Werte: Hinweise {p.hinweise}",
)
teile = {r.kennung: wk.werkzeuge(r)[0] for r in p.reihen}


def einsatz(kennung, klasse, art):
    werkzeug = teile[kennung]
    return (
        next(e for e in werkzeug.schnittwerte[klasse] if e.art == art),
        wk.richtwert(werkzeug, art, klasse),
    )


for kennung, klasse, art, fz_echt, vc_echt in (
    ("t-gm", "P1", wz.SCHRUPPEN, 0.074, 315),
    ("t-gm", "M", wz.SCHRUPPEN, None, 165),
    ("t-klasse", "P1", wz.SCHRUPPEN, 0.1, 131),
    ("t-klasse", "S", wz.SCHRUPPEN, None, 70),
    ("t-klasse", "H", wz.SCHRUPPEN, None, 40),
    ("t-vc", "P1", wz.SCHLICHTEN, 0.079, None),
    ("t-f180", "P1", wz.BOHREN, 0.057, 85),
    ("t-f180", "N2", wz.BOHREN, None, None),
    ("t-f0", "P1", wz.BOHREN, None, 119),
    ("t-f0001", "P1", wz.BOHREN, None, 119),
    ("seco-st5541", "P1", wz.SCHRUPPEN, None, None),
):
    ist, richt = einsatz(kennung, klasse, art)
    soll_fz, soll_vc = fz_echt or richt.fz, vc_echt or richt.vc
    pruefe(nahe(ist.fz, soll_fz, 0.0011), f"{kennung} {klasse}: fz {ist.fz} statt {soll_fz}")
    pruefe(nahe(ist.vc, soll_vc, 0.6), f"{kennung} {klasse}: vc {ist.vc} statt {soll_vc}")
for kennung, klassen in (("t-gm", "für M –"), ("t-klasse", "für S, H –"), ("t-f180", "für N2 –")):
    text = teile[kennung].bezeichnung
    pruefe("Richtwerte" in text and klassen in text, f"{kennung}: kein Vermerk in „{text}“")
pruefe("Richtwerte" in teile["seco-st5541"].bezeichnung, "Reihe auf Richtwerten: kein Vermerk")

richtig = [
    # LMT HFC01: a high-feed cutter with fz of half its diameter.
    eine("t-hfc", "hochvorschubfraeser", 1.0, 4, {"P1": {"schruppen": {"vc": 100, "fz": 0.5}}}, eckradius=0.1),
    # Harvey in nickel alloys: 0.0001 in per tooth on 3/16 in.
    eine("t-har", "kugelfraeser", 4.75, 4, {"S": {"schruppen": {"vc": 45.7, "fz": 0.00254}}}),
    # Guehring HSS drill in titanium: vc 4 and a sixth of the feed in aluminium.
    eine("t-hss", "bohrer", 6.0, 2, {
        "S": {"bohren": {"vc": 4, "f": 0.03}},
        "N1": {"bohren": {"vc": 60, "f": 0.2}},
        "P1": {"bohren": {"vc": 25, "f": 0.12}},
    }),
    # Seco JCG790 (ceramic): fast and small on purpose, not on the list.
    eine("seco-jcg790-r", "torusfraeser", 12.0, 4, {"S": {"schruppen": {"vc": 700, "fz": 0.036}}}, eckradius=1.0),
]  # fmt: skip
p = wd.lesen(schreibe(os.path.join(tmp, "richtig.json"), richtig), vorhandene=[])
pruefe(not p.fehler and not p.hinweise, f"richtige Werte verworfen: {p.fehler} {p.hinweise}")
teile = {r.kennung: wk.werkzeuge(r)[0] for r in p.reihen}
for kennung, klasse, art, fz_echt, vc_echt in (
    ("t-hfc", "P1", wz.SCHRUPPEN, 0.5, 100),
    ("t-hss", "S", wz.BOHREN, 0.015, 4),
    ("seco-jcg790-r", "S", wz.SCHRUPPEN, 0.036, 700),
):
    ist, _richt = einsatz(kennung, klasse, art)
    pruefe(
        nahe(ist.fz, fz_echt) and nahe(ist.vc, vc_echt),
        f"{kennung}: vc {ist.vc}, fz {ist.fz} geändert",
    )
    pruefe("Richtwerte" not in teile[kennung].bezeichnung, f"{kennung}: Vermerk ohne Grund")

# --- Dimensions that cannot be true: put right where it is certain (Harvey: flute length x 25.4, MAPAL
# M9835: columns moved), otherwise unknown -------------------------------------------------------------


def mit_massen(kennung, art, *groessen):
    return {**eine(kennung, art, 1.0, 2, {}), "groessen": list(groessen)}


falsch = [
    mit_massen(
        "har-7396xx",
        "kugelfraeser",
        {"artikel": "har a", "durchmesser": 0.5, "schneidenlaenge": 38.1, "gesamtlaenge": 38.0},
        {"artikel": "har b", "durchmesser": 0.5, "schneidenlaenge": 0.75, "gesamtlaenge": 38.0},
    ),
    mit_massen(
        "mapal-m9835",
        "bohrer",
        {"artikel": "map a", "durchmesser": 74.0, "schaft": 4.1, "schneiden": 3},
        {
            "artikel": "map b",
            "durchmesser": 8.5,
            "schneidenlaenge": 61,
            "gesamtlaenge": 103,
            "schaft": 10,
        },
    ),
    mit_massen(
        "t-lang",
        "schaftfraeser",
        {
            "artikel": "lang a",
            "durchmesser": 9.5,
            "schneidenlaenge": 75,
            "gesamtlaenge": 22,
            "schneiden": 2,
        },
        {
            "artikel": "lang b",
            "durchmesser": 9.5,
            "schneidenlaenge": 22,
            "gesamtlaenge": 75,
            "schneiden": 2,
        },
    ),
]
p = wd.lesen(schreibe(os.path.join(tmp, "masse.json"), falsch), vorhandene=[])
pruefe(not p.fehler, f"unmögliche Maße: {p.fehler}")
pruefe(
    [("kann nicht stimmen" in h) for h in p.hinweise] == [True], f"unmögliche Maße: {p.hinweise}"
)
masse_ist = {
    w.artikel: (w.durchmesser, w.schneidenlaenge, w.gesamtlaenge, w.schaft)
    for r in p.reihen
    for w in wk.werkzeuge(r)
}
for name, soll in {
    "har a": (0.5, 1.5, 38.0, 0.0),
    "har b": (0.5, 0.75, 38.0, 0.0),
    "map a": (4.1, 0.0, 74.0, 0.0),
    "map b": (8.5, 61.0, 103.0, 10.0),
    "lang a": (9.5, 0.0, 0.0, 0.0),
    "lang b": (9.5, 22.0, 75.0, 0.0),
}.items():
    pruefe(masse_ist.get(name) == soll, f"Maße {name}: {masse_ist.get(name)} statt {soll}")

# --- Values per size, not per diameter: two sizes of the same diameter keep their own (neck length,
# corner radius); a size without any gets guide values and says so; micro values are not rounded up --


def fz_groesse(artikel, fz, **masse):
    werte = {"schnittwerte": {"P1": {"schruppen": {"vc": 100, "fz": fz, "ap": fz}}}} if fz else {}
    felder = {"durchmesser": 6.0, "schneidenlaenge": 9.0, "gesamtlaenge": 60.0, **masse}
    return {"artikel": artikel, **felder, **werte}


je_groesse = [
    {
        **eine("t-je-groesse", "torusfraeser", 6.0, 4, {}),
        "groessen": [
            fz_groesse("hals 12", 0.06, eckradius=0.5, hals_laenge=12.0),
            fz_groesse("hals 40", 0.03, eckradius=0.5, hals_laenge=40.0),
            fz_groesse("r 1", 0.05, eckradius=1.0, hals_laenge=20.0),
            fz_groesse("r 0.2", 0.02, eckradius=0.2, hals_laenge=20.0),
            fz_groesse("ohne", 0, eckradius=0.3, hals_laenge=20.0),
            fz_groesse("mikro", 0.00025, durchmesser=0.1, schneidenlaenge=0.2, eckradius=0.01),
        ],
    }
]
pfad_je_groesse = schreibe(os.path.join(tmp, "je_groesse.json"), je_groesse)
p = wd.lesen(pfad_je_groesse, vorhandene=[])
pruefe(not p.fehler, f"je Größe: {p.fehler}")
teile = {w.artikel: w for w in wk.werkzeuge(p.reihen[0])}
for artikel, soll in (
    ("hals 12", 0.06),
    ("hals 40", 0.03),
    ("r 1", 0.05),
    ("r 0.2", 0.02),
    ("mikro", 0.00025),
):
    ist = next(e for e in teile[artikel].schnittwerte["P1"] if e.art == wz.SCHRUPPEN)
    pruefe(nahe(ist.fz, soll) and nahe(ist.ap, soll), f"je Größe {artikel}: {ist.fz}, {ist.ap}")
pruefe(wk.RICHTWERTE in teile["ohne"].bezeichnung, "ohne Werte: kein Vermerk")
pruefe(wk.RICHTWERTE not in teile["r 1"].bezeichnung, "Richtwerte trotz Katalogwert")

# A size without values is not driven harder than its sister sizes: vc at most what the series names for
# the class, vc, fz, ap and ae at most what the sizes of the same diameter name; otherwise guide values.


def grenz_groesse(artikel, d, werte=None, **masse):
    felder = {"durchmesser": d, "schneidenlaenge": 12.0, "gesamtlaenge": 60.0, **masse}
    return {"artikel": artikel, **felder, **({"schnittwerte": werte} if werte else {})}


grenzfall = [
    {
        **eine("t-grenze", "schaftfraeser", 6.0, 4, {}),
        "groessen": [
            grenz_groesse("kurz", 6.0, {
                "P2": {
                    "vollnut": {"vc": 30, "fz": 0.01, "ap": 0.3},
                    "schruppen": {"vc": 25, "fz": 0.012, "ap_d": 0.05, "ae_d": 0.1},
                },
                "M": {"schruppen": {"vc": 20, "fz": 0.01}},
            }, hals_laenge=10.0),
            grenz_groesse("lang", 6.0, {"P2": {"vollnut": {"vc": 20, "fz": 0.008, "ap": 0.1}}}, hals_laenge=30.0),
            grenz_groesse("ohne", 6.0, hals_laenge=40.0),
            grenz_groesse("ohne 8", 8.0),
            grenz_groesse("nur fz", 10.0, {"K": {"schruppen": {"fz": 0.02}}}),
        ],
    }
]  # fmt: skip
p = wd.lesen(schreibe(os.path.join(tmp, "grenze.json"), grenzfall), vorhandene=[])
pruefe(not p.fehler, f"Grenze: {p.fehler}")
teile = {w.artikel: w for w in wk.werkzeuge(p.reihen[0])}


def zeile(artikel, klasse, art):
    e = next(e for e in teile[artikel].schnittwerte[klasse] if e.art == art)
    return e.vc, e.fz, e.ap, e.ae


def richt_zeile(artikel, klasse, art):
    e = wk.richtwert(teile[artikel], art, klasse)
    return e.vc, e.fz, e.ap, e.ae


for artikel, klasse, art, soll in (
    ("ohne", "P2", wz.VOLLNUT, (30, 0.01, 0.3, 6.0)),
    ("ohne", "P2", wz.SCHRUPPEN, (25, 0.012, 0.3, 0.6)),
    # Finishing is not named: vc and fz of roughing, as the sister size has them.
    ("ohne", "P2", wz.SCHLICHTEN, (25, 0.012, *richt_zeile("ohne", "P2", wz.SCHLICHTEN)[2:])),
    ("ohne", "M", wz.VOLLNUT, (20, *richt_zeile("ohne", "M", wz.VOLLNUT)[1:])),
    # Another diameter: only the vc of the series counts.
    ("ohne 8", "P2", wz.VOLLNUT, (30, *richt_zeile("ohne 8", "P2", wz.VOLLNUT)[1:])),
    # A class nobody names, and one without vc: guide values.
    ("ohne", "N1", wz.SCHRUPPEN, richt_zeile("ohne", "N1", wz.SCHRUPPEN)),
    ("ohne", "K", wz.SCHRUPPEN, richt_zeile("ohne", "K", wz.SCHRUPPEN)),
    # One class of its own, the other from the sister sizes; own values stay.
    ("lang", "P2", wz.VOLLNUT, (20, 0.008, 0.1, 6.0)),
    ("lang", "M", wz.SCHRUPPEN, (20, 0.01, 3.0, 3.0)),
):
    ist = zeile(artikel, klasse, art)
    pruefe(
        all(nahe(a, b) for a, b in zip(ist, soll, strict=True)),
        f"Grenze {artikel} {klasse} {art}: {ist} statt {soll}",
    )
pruefe(wk.RICHTWERTE in teile["ohne"].bezeichnung, "Grenze: kein Vermerk")

# Adding again: the tool in the own table stays, the report names those with other values.
sammlung = wz.Bibliothek([])
wd.einlesen(pfad_je_groesse)
bericht = wk.hinzufuegen(sammlung, ["t-je-groesse"])
pruefe(len(bericht.neu) == 6 and not bericht.andere_werte, f"hinzugefügt: {len(bericht.neu)}")
for w in sammlung.werkzeuge:  # as they were rounded until 2026-12-26
    for e in w.schnittwerte["P1"]:
        e.fz = max(round(e.fz * 1.01, 3), 0.001)
bericht = wk.hinzufuegen(sammlung, ["t-je-groesse"])
# 0.00025 had become 0.001: four times as much is worth a word.
gemeldet = [w.artikel for w in bericht.andere_werte]
pruefe(gemeldet == ["mikro"], f"nur gerundet, trotzdem gemeldet: {gemeldet}")
sammlung = wz.Bibliothek([])
wk.hinzufuegen(sammlung, ["t-je-groesse"])
eigenes = next(w for w in sammlung.werkzeuge if w.artikel == "hals 40")
eigenes.schnittwerte["P1"][1].fz = 0.06
bericht = wk.hinzufuegen(sammlung, ["t-je-groesse"])
pruefe(
    not bericht.neu and [w.artikel for w in bericht.andere_werte] == ["hals 40"],
    f"andere Werte: {[w.artikel for w in bericht.andere_werte]}",
)
pruefe(eigenes.schnittwerte["P1"][1].fz == 0.06, "die eigenen Werte wurden geändert")
# Rounding is not another value (until 2026-12-26 fz had three decimals, ap and ae two), nor is a use
# or a class that only one side has.
for feld, eigener, katalog, anders in (
    ("fz", 0.009, 0.0091, False),
    ("fz", 0.001, 0.0014, False),
    ("fz", 0.02, 0.03, True),
    ("fz", 0.001, 0.00025, True),
    ("vc", 100.0, 108.0, False),
    ("vc", 100.0, 120.0, True),
    ("ap", 0.02, 0.016, False),
    ("ap", 3.0, 0.3, True),
    ("ae", 0.5, 1.0, True),
    ("ae_max", 0.0, 0.3, True),
):
    alle = {"vc": 100.0, "fz": 0.05, "ap": 1.0, "ae": 1.0}
    dort = wz.Einsatz(art=wz.SCHRUPPEN, **{**alle, feld: katalog})
    hier = wz.Einsatz(art=wz.SCHRUPPEN, **{**alle, feld: eigener})
    ist = wk._weicht_ab({"P1": [hier]}, {"P1": [dort]})
    pruefe(ist == anders, f"{feld} {eigener} gegen {katalog}: {ist}")
hier, dort = (wz.Einsatz(art=art, vc=100.0) for art in (wz.SCHRUPPEN, wz.SCHLICHTEN))
pruefe(
    not wk._weicht_ab({"P1": [hier], "M": []}, {"P1": [hier, dort], "M": [hier]}),
    "gelöschte Zeile gemeldet",
)

shutil.rmtree(tmp, ignore_errors=True)
wd.vergessen()
if fehler:
    raise AssertionError("\n".join(fehler))
print("OK", os.path.basename(__file__))
