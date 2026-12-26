# Prüft die Fähigkeiten der Werkzeuge (Format werkzeugkiste_json.md, Abschnitt 3a; Manuel,
# 2026-10-31: „das wir wissen welche werkzeuge es auf dem markt gibt und was sie können“).
# 1. Eine Datei mit einem Wendeplattenbohrer (bohrfraesen, bohrtiefe_d 3), einem Tauchfräser
#    (Einsatz „tauchfraesen“) und einem Schaftfräser (mittenschneidend je Größe verschieden):
#    Art Bohrer bzw. Schaftfräser, die Fähigkeiten der Reihe und der Größe am Werkzeug,
#    Schneidstoff WSP; eine falsche Fähigkeit (Text statt Ja/Nein) gibt einen Hinweis.
# 1b. Gewindeformer: am Titel erkannt oder in der Datei genannt, von Hand änderbar; Dateien von
#    früher (ohne Eintrag) bleiben lesbar.
# 2. Speichern und Laden der Bibliothek behält die Fähigkeiten.
import json
import os
import sys
import tempfile

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

from camaddon import werkzeuge as wz  # noqa: E402
from camaddon import werkzeugkiste as wk  # noqa: E402
from camaddon import werkzeugkiste_datei as wd  # noqa: E402

fehler = []
# Gewindebohrer: ob sie formen, sagt der Titel – oder die Datei.
RECHTS, LINKS = wz.GEWINDEBOHRER_RECHTS, wz.GEWINDEBOHRER_LINKS
GEWINDE = [
    (RECHTS, "HSS-E Maschinen-Gewindeformer, Form C", {}, True),
    (LINKS, "Maschinen-Gewindeformer links", {}, True),
    (RECHTS, "PM Cold Forming Machine Taps", {}, True),
    (RECHTS, "HSS-E Fluteless Machine Tap", {}, True),
    (RECHTS, "Cutting tap with spiral point – Thread form: UNC", {}, False),
    (RECHTS, "TC115 Perform – Maschinen-Gewindebohrer", {}, False),
    (LINKS, "Maschinen-Gewindebohrer links", {}, False),
    (RECHTS, "Innengewinde M8", {"formt": True}, True),
    (RECHTS, "HY-PRO NRT", {"einsatzzweck": "Gewindeformen"}, True),
    (LINKS, "NRT links", {"einsatzzweck": "Gewindeformen; Für langspanende Werkstoffe"}, True),
    (RECHTS, "HY-PRO", {"einsatzzweck": "Form C (2 - 3 Gänge)"}, False),
    (RECHTS, "NRT schneidend", {"einsatzzweck": "Gewindeformen", "formt": False}, False),
    (RECHTS, "Bohrer statt Gewindeformer", {"formt": False}, False),
]
daten = {
    "format": "camaddon-werkzeugkiste",
    "version": 1,
    "reihen": [
        {
            "kennung": "probe-wsp-bohrer",
            "art": "wendeplattenbohrer",
            "hersteller": "Probe",
            "titel": "WSP-Bohrer 3xD",
            "quelle": "Probe, 2026-10-31",
            "gemeinsam": {"schneidstoff": "wsp", "bohrfraesen": True, "bohrtiefe_d": 3},
            "groessen": [{"durchmesser": 20, "gesamtlaenge": 120, "artikel": "B20"}],
            "schnittwerte": {"P1": {"bohren": {"vc": 200, "f": 0.1}}},
        },
        {
            "kennung": "probe-tauch",
            "art": "tauchfraeser",
            "hersteller": "Probe",
            "titel": "Tauchfräser",
            "quelle": "Probe, 2026-10-31",
            "gemeinsam": {"schneidstoff": "wsp", "mittenschneidend": "ja"},
            "groessen": [{"durchmesser": 32, "schneiden": 3, "artikel": "T32"}],
            "schnittwerte": {"P1": {"tauchfraesen": {"vc": 180, "fz": 0.12}}},
        },
        {
            "kennung": "probe-schaft",
            "art": "schaftfraeser",
            "hersteller": "Probe",
            "titel": "Schaftfräser",
            "quelle": "Probe, 2026-10-31",
            "gemeinsam": {"einsatzzweck": "HPC-Schruppen", "werkstoffe": ["P1", "M"]},
            "groessen": [
                {"durchmesser": 10, "mittenschneidend": True, "artikel": "S10"},
                {"durchmesser": 12, "mittenschneidend": False, "artikel": "S12"},
            ],
        },
        *(
            {
                "kennung": f"probe-gewinde-{i}",
                "art": art,
                "hersteller": "Probe",
                "titel": titel,
                "quelle": "Probe, 2026-12-26",
                "gemeinsam": gemeinsam,
                "groessen": [{"durchmesser": 8, "steigung": 1.25, "artikel": f"G{i}"}],
            }
            for i, (art, titel, gemeinsam, _formt) in enumerate(GEWINDE)
        ),
    ],
}
pfad = os.path.join(tempfile.mkdtemp(), "probe.json")
with open(pfad, "w", encoding="utf-8") as datei:
    json.dump(daten, datei)
pruefung = wd.lesen(pfad, vorhandene=[])
if len(pruefung.reihen) != 3 + len(GEWINDE):
    fehler.append(f"Reihen: {len(pruefung.reihen)}, Fehler: {pruefung.fehler}")
nach = {r.kennung: r for r in pruefung.reihen}
bohrer = wk.werkzeuge(nach["probe-wsp-bohrer"])[0]
if bohrer.art != wz.BOHRER or bohrer.schneidstoff != wz.WSP:
    fehler.append(f"Wendeplattenbohrer: {bohrer.art} {bohrer.schneidstoff}")
erwartet = {"wendeplatten": True, "bohrfraesen": True, "bohrtiefe_d": 3.0}
if bohrer.faehigkeiten != erwartet:
    fehler.append(f"Bohrer kann: {bohrer.faehigkeiten}")
tauch = wk.werkzeuge(nach["probe-tauch"])[0]
if tauch.art != wz.SCHAFTFRAESER or not tauch.faehigkeiten.get("tauchfraesen"):
    fehler.append(f"Tauchfräser: {tauch.art} {tauch.faehigkeiten}")
if "mittenschneidend" in tauch.faehigkeiten:
    fehler.append("„ja“ als Fähigkeit übernommen")
if not any("mittenschneidend" in h for h in pruefung.hinweise):
    fehler.append(f"kein Hinweis zu „ja“: {pruefung.hinweise}")
werte = tauch.schnittwerte.get("P1") or []
if not any(e.art == wz.SCHRUPPEN and abs(e.vc - 180) < 1e-6 for e in werte):
    fehler.append(f"„tauchfraesen“ nicht als Schruppen: {[(e.art, e.vc) for e in werte]}")
s10, s12 = wk.werkzeuge(nach["probe-schaft"])
if (
    s10.faehigkeiten.get("mittenschneidend") is not True
    or s12.faehigkeiten.get("mittenschneidend") is not False
):
    fehler.append(f"je Größe: {s10.faehigkeiten} {s12.faehigkeiten}")
if s10.faehigkeiten.get("werkstoffe") != ["P1", "M"]:
    fehler.append(f"werkstoffe: {s10.faehigkeiten}")

text = wz.faehigkeiten_text(bohrer)
if "3" not in text or text.count(" · ") != 2:
    fehler.append(f"Text: {text!r}")
if wz.faehigkeiten_text(wz.Werkzeug()):
    fehler.append("ohne Fähigkeiten ein Text")

text = wz.faehigkeiten_text(bohrer)
if "3" not in text or text.count(" · ") != 2:
    fehler.append(f"Text: {text!r}")
if wz.faehigkeiten_text(wz.Werkzeug()):
    fehler.append("ohne Fähigkeiten ein Text")

# 1b. Gewindeformer: an der Reihe, am Werkzeug und am Katalogwerkzeug (werkzeugwahl).
from camaddon import sprache  # noqa: E402
from camaddon import werkzeugwahl as ww  # noqa: E402

sprache.setze_sprache("de")

for i, (_art, titel, _gemeinsam, formt) in enumerate(GEWINDE):
    reihe = nach[f"probe-gewinde-{i}"]
    aus_katalog = ww._Katalogwerkzeug.gebaut(ww._katalog_daten([reihe]))[0]
    if (wk.werkzeuge(reihe)[0].formt, aus_katalog.formt) != (formt, formt):
        fehler.append(f"{titel}: formt {wk.werkzeuge(reihe)[0].formt}, {aus_katalog.formt}")
# Nur an der Größe genannt: im Einsatzzweck oder im Namen; die andere Größe schneidet.
je_groesse = dict(
    daten["reihen"][-1],
    kennung="probe-gewinde-je-groesse",
    titel="Maschinengewinde M8",
    gemeinsam={},
    groessen=[
        {"durchmesser": 8, "steigung": 1.25, "artikel": "A", "einsatzzweck": "Gewindeformen"},
        {"durchmesser": 10, "steigung": 1.5, "artikel": "B", "name": "Roll tap M10"},
        {"durchmesser": 12, "steigung": 1.75, "artikel": "C", "einsatzzweck": "Gewindebohren"},
    ],
)
with open(pfad, "w", encoding="utf-8") as datei:
    json.dump(dict(daten, reihen=[je_groesse]), datei)
reihe = wd.lesen(pfad, vorhandene=[]).reihen[0]
for woher, liste in (
    ("Werkzeug", wk.werkzeuge(reihe)),
    ("Katalog", ww._Katalogwerkzeug.gebaut(ww._katalog_daten([reihe]))),
):
    if [w.formt for w in liste] != [True, True, False]:
        fehler.append(f"je Größe, {woher}: {[w.formt for w in liste]}")
# Selbst vergebene Namen.
for name, formt in {
    "Gewindeformen M8": True, "M8 formend": True, "M8 form tap": True, "Roll tap M8": True,
    "M8 spanlos": True, "Roll form tap": True, "M8 Form C": False, "Thread form: Metric": False,
    "Performer M8": False, "M8 Form C Tap": False, "Gewindebohrer Formenbau": False,
}.items():  # fmt: skip
    if wz.Werkzeug(art=RECHTS, durchmesser=8.0, steigung=1.25, name=name).formt != formt:
        fehler.append(f"Name „{name}“: formt {not formt}")
# Die mitgelieferten Kataloge: Was der Hersteller „Gewindeformen“ nennt, formt auch (76 Größen
# von OSG, „HY-PRO NRT“, sagen es nur dort).
ordner, formen = wd.mitgeliefert_ordner(), 0
for datei_name in sorted(os.listdir(ordner)):
    with open(os.path.join(ordner, datei_name), encoding="utf-8") as datei:
        roh = json.load(datei).get("reihen", [])
    for r in roh:
        zweck = (r.get("gemeinsam") or {}).get("einsatzzweck") or ""
        if not wz.gewindebohrer(r["art"]) or "Gewindeformen" not in zweck:
            continue
        formen += len(r["groessen"])
        if not (wz.nennt_former(r["titel"]) or wz.nennt_former(zweck)):
            fehler.append(f"{datei_name}, {r['kennung']}: formt nicht erkannt")
if formen < 3000:
    fehler.append(f"Kataloge: nur {formen} Größen mit „Gewindeformen“")
osg = wd.lesen(os.path.join(ordner, "osg_yg1.json"), vorhandene=[])
nrt = [r for r in osg.reihen if r.kennung in ("osg-285", "osg-286", "osg-14001")]
if not nrt or not all(w.formt for r in nrt for w in wk.werkzeuge(r, mit_werten=False)):
    fehler.append(f"OSG NRT formt nicht: {[r.kennung for r in nrt]}")
# Vor dem Feld gespeichert (ohne Eintrag): Name oder Bezeichnung sagen es; von Hand gewählt bleibt.
alt = wz.Werkzeug(art=RECHTS, durchmesser=8.0, steigung=1.25, name="M8 A").als_dict()
alt["bezeichnung"] = "Maschinen-Gewindeformer InnoForm"
former = wz.Werkzeug.aus_dict(alt)
if "faehigkeiten" in alt or not former.formt or "formt spanlos" not in wz.zeile(former):
    fehler.append(f"alte Datei: {alt}, {former.formt}, {wz.zeile(former)}")
alt = wz.Werkzeug(art=RECHTS, durchmesser=8.0, steigung=1.25, name="OSG 1").als_dict()
alt["faehigkeiten"] = {"einsatzzweck": "Gewindeformen"}
if not wz.Werkzeug.aus_dict(alt).formt:
    fehler.append("gespeichert mit Einsatzzweck „Gewindeformen“: formt nicht")
former.formt = False
wieder = wz.Werkzeug.aus_dict(json.loads(json.dumps(former.als_dict())))
if wieder.formt or "formt" in wz.zeile(wieder):
    fehler.append(f"von Hand „schneidet“: {wieder.faehigkeiten}, {wz.zeile(wieder)}")
fraeser = wz.Werkzeug(art=wz.SCHAFTFRAESER, name="Former 12")
if fraeser.formt or wz.hat_feld(fraeser, "formt"):
    fehler.append("Fräser „Former 12“ formt")

# 2. Speichern und Laden
bibliothek = wz.Bibliothek([bohrer, s12])
ziel = os.path.join(tempfile.mkdtemp(), "werkzeugverwaltung.json")
bibliothek.speichern(ziel)
geladen = {w.art: w for w in wz.Bibliothek.laden(ziel).werkzeuge}
if (
    geladen[wz.BOHRER].faehigkeiten != bohrer.faehigkeiten
    or geladen[wz.BOHRER].schneidstoff != wz.WSP
):
    fehler.append(f"Bohrer geladen: {geladen[wz.BOHRER]}")
if geladen[wz.SCHAFTFRAESER].faehigkeiten != s12.faehigkeiten:
    fehler.append(f"Schaftfräser geladen: {geladen[wz.SCHAFTFRAESER].faehigkeiten}")

# 3. Aus dem Katalog: Walter D4120 nennt die Brillenbohrung (Kompendium 2024, S. B57).
datei = wd.lesen(os.path.join(wd.mitgeliefert_ordner(), "sandvik_seco_walter.json"), [])
reihe = next((r for r in datei.reihen if "D4120, 3" in r.titel), None)
w = wk.werkzeuge(reihe, mit_werten=False)[0] if reihe is not None else None
if w is None or "brillenbohrung" not in (w.faehigkeiten.get("bohrverwendung") or []):
    fehler.append(f"Walter D4120: {w.faehigkeiten if w else reihe}")
elif "bohrt auch: Brillenbohrung, schräg anbohren" not in wz.faehigkeiten_text(w):
    fehler.append(f"Text: {wz.faehigkeiten_text(w)}")

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
