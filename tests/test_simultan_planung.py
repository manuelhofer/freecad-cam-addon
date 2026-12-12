"""Der Simultanvergleich an der kleinsten Geometrie, die ihn zeigt: die Gewinnervariante
nachrechnen, zulassen, übernehmen, zurücknehmen – mit goldener Referenz.

Vorgabe ist die Kugelkappe 20 × 16 (`erstellen.py` des Freiformbeispiels, Form KUPPEL): eine
Variante (Zeilen X, frei), die größte Kugel Ø 12 gewinnt gleich – gut zwei Minuten, die meiste
Zeit davon der Materialstand nach dem Schruppen. Der Vergleich bleibt ohne Dokumentänderung;
Übernahme, Rückgängig und Ablehnung einer nach der Prüfung geänderten Operation werden an echten
CAM-Objekten geprüft; zum Schluss hält auch das feinere Materialraster die Grathöhe.

`SIMULTAN_TEST_FORM=freiform` rechnet stattdessen das Freiformbeispiel (Mulde, Sattel, Erhebung:
Ø 12 und Ø 6 am Flächenrand abgewiesen, Ø 4 gewinnt) – 30 Minuten und mehr, von Hand, keine
Prüfung (Arbeitsregeln, Abschnitt 5; P-2026-10-09-10). Die goldenen Referenzen heißen nach der
Form: `tests/golden/<form>_simultan.json` bzw. `…_gesamt.json` (SIMULTAN_TEST_ANSTELLUNG).
"""

import hashlib
import json
import os
import pathlib
import runpy
import sys
import tempfile
import time
import tracemalloc
from dataclasses import asdict

import numpy as np

ADDON = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ADDON))

import FreeCAD as App
from Path.Tool.camassets import user_asset_store

from camaddon import angestellt as an
from camaddon import reichweite as rw
from camaddon import schwenken as sw
from camaddon import simultan_abtrag as sa
from camaddon import simultan_operation as so
from camaddon import simultan_planung as sp
from camaddon import sprache
from camaddon import vierachs_schlichten as vs


def pruefung():
    profil = pathlib.Path(os.environ["FREECAD_USER_HOME"]).resolve()
    assert profil.is_dir() and pathlib.Path(App.getUserAppDataDir()).resolve() == profil
    sprache.setze_sprache("de")
    ordner = pathlib.Path(tempfile.mkdtemp())
    form = os.environ.get("SIMULTAN_TEST_FORM", "kuppel")
    assert form in ("kuppel", "freiform"), form
    bauen = runpy.run_path(str(ADDON / "beispiele/grob_g550_freiform/erstellen.py"))["erstellen"]
    doc, bib = bauen(ordner, form)
    user_asset_store.set_dir(ordner / "assets")
    md = App.openDocument(str(ADDON / "beispiele/grob_g550_simultan/g550_winkelaufnahme.FCStd"))
    p = rw.Pruefung(md.Assembly, md.Maschine)
    op = doc.Schlichten3D
    vorher = sp._zustand(op)
    plan = None
    schreiben = os.environ.get("GOLDENE_BAHNEN_SCHREIBEN") == "1"
    speicher_messen = os.environ.get("SIMULTAN_SPEICHER_MESSEN") == "1"
    anstellung = os.environ.get("SIMULTAN_TEST_ANSTELLUNG", "frei")
    assert anstellung in ("frei", "frei_gesamt")
    if speicher_messen:
        tracemalloc.start()
    beginn = time.monotonic()
    letztes = beginn

    def fortschritt(anteil):
        nonlocal letztes
        jetzt = time.monotonic()
        if jetzt - letztes > 30:
            print(
                "FORTSCHRITT",
                (
                    sys._getframe(2)
                    if sys._getframe(1).f_code.co_name == "_meldung"
                    else sys._getframe(1)
                ).f_code.co_name,
                f"{anteil*100:.0f} %",
                flush=True,
            )
            letztes = jetzt
        return True

    # An der Kuppel reicht Zeilen X; an der Freiform „entlang der Fläche“ (sie schneidet an der
    # Kuppel 0,036 mm ins Teil, P-2026-10-09-04).
    richtungen = ("flaeche",) if form == "freiform" else ("x",)
    for aktueller_plan, variante in sp.vergleichen(
        op, p, bib, richtungen=richtungen, anstellungen=(anstellung,), fortschritt=fortschritt
    ):
        plan = aktueller_plan
        print("VARIANTE", variante.werkzeug.ToolNumber, variante.grund, flush=True)
    assert plan is not None and plan.beste is not None, "Keine geprüfte Bahn"
    gerechnet = [(v.werkzeug.ToolNumber, bool(v.grund)) for v in plan.varianten]
    if form == "freiform":
        assert plan.beste.werkzeug.ToolNumber == 4, "Zu großer Fräser nicht ausgeschlossen"
        # Runden (P-2026-10-09-04): die größte Kugel zuerst. Ø 12 und Ø 6 scheitern am
        # Flächenrand, erst die Ø 4 wird gerechnet und zugelassen – drei Einträge, nicht jede
        # Kombination.
        # Stufen (P-2026-10-09-15): Ø 4 bei 75 % (Rest 0,026 mm) und 50 % (Zellen ungedeckt) vom
        # Material abgelehnt, bei 25 % zugelassen – wie die bisherige Referenz.
        assert gerechnet == [(2, True), (3, True), (4, True), (4, True), (4, False)], gerechnet
        assert all(
            "Flächenrand" in v.grund
            for v in plan.varianten
            if v.grund and v.werkzeug.ToolNumber != 4
        )
        assert all(
            v.material_abgelehnt for v in plan.varianten if v.grund and v.werkzeug.ToolNumber == 4
        )
        assert abs(plan.beste.bahngrathoehe - 0.25 * float(op.Grathoehe)) < 1e-9
    else:
        # Die Kappe ist überall erreichbar: Die größte Kugel kommt zuerst dran und gewinnt – der
        # Vergleich hört nach der ersten zugelassenen Variante auf, eine Zeile.
        assert plan.beste.werkzeug.ToolNumber == 2, plan.beste.werkzeug.ToolNumber
        assert gerechnet == [(2, False)], gerechnet
        assert abs(plan.beste.bahngrathoehe - 0.75 * float(op.Grathoehe)) < 1e-9  # erste Stufe
    assert plan.beste.kollision_geprueft and not plan.beste.befunde
    assert plan.beste.rest <= float(op.Grathoehe)
    assert plan.beste.material_geprueft and not plan.beste.material.gruende
    assert plan.beste.material.ungedeckt == 0
    rechenzeit = time.monotonic() - beginn
    spitze_mb = tracemalloc.get_traced_memory()[1] / 1024**2 if speicher_messen else None
    if speicher_messen:
        tracemalloc.stop()
    print(
        "MESSUNG",
        json.dumps(
            {
                "material": asdict(plan.beste.material),
                "rechenzeit_s": rechenzeit,
                "spitzenspeicher_python_mb": spitze_mb,
            }
        ),
        flush=True,
    )
    assert plan.beste.schnittwinkel >= float(op.Anstellwinkel) - 1e-6
    assert sp._zustand(op) == vorher, "Vergleich hat Eingaben des Jobs geändert"
    try:
        sp.uebernehmen(op, sp.Planung())
    except ValueError:
        pass
    else:
        raise AssertionError("Ungeprüfte Variante übernommen")
    # Geänderte Halterdaten müssen die Übernahme ebenfalls sperren.
    original = bib.halter[0].name
    bib.halter[0].name += " geändert"
    bib.speichern()
    try:
        sp.uebernehmen(op, plan)
    except ValueError:
        pass
    else:
        raise AssertionError("Geänderte Halterbibliothek übernommen")
    bib.halter[0].name = original
    bib.speichern()
    sp.uebernehmen(op, plan)
    gewinner = plan.beste.werkzeug.ToolNumber
    assert op.ToolController.ToolNumber == gewinner and str(op.Kippachse) == anstellung
    assert op.Randgang and op.Anstellen and len(op.Werkzeugachsen) == len(op.Path.Commands)
    # Die übernommene und neu gerechnete Operation führt dieselbe Kugelmitte wie die geprüfte.
    radius = an.radius_von(op)
    assert radius == plan.beste.werkzeug.Tool.Diameter / 2, radius
    aktuell = an.punkte(list(op.Path.Commands), [tuple(a) for a in op.Werkzeugachsen], radius)
    erwartet = an.punkte(
        list(plan.beste.operation.Path.Commands),
        [tuple(a) for a in plan.beste.operation.Werkzeugachsen],
        radius,
    )
    assert len(aktuell) == len(erwartet), "Andere Bahn nach Übernahme"
    for a, b in zip(aktuell, erwartet, strict=True):
        assert max(abs(x - y) for x, y in zip(a.spitze, b.spitze, strict=True)) < 1e-6
        assert max(abs(x - y) for x, y in zip(a.achse, b.achse, strict=True)) < 1e-6
    maschine = sw.Maschine(
        p,
        p.werkzeugaufnahme(gewinner),
        rw.einspannung(op.ToolController, bib),
        rw.nullpunkt(doc.Job),
    )
    befehle = so.befehle(op, maschine)

    def saetze(commands):
        return [
            (c.Name, sorted((k, round(float(v), 6)) for k, v in c.Parameters.items()))
            for c in commands
        ]

    assert saetze(befehle) == saetze(
        plan.beste.operation._pruefprogramm[1]
    ), "Anderes Maschinenprogramm nach Übernahme"
    werte = np.round(np.array([(*p.spitze, *p.achse, int(p.eilgang)) for p in aktuell]), 6)
    golden = (
        ADDON
        / "tests/golden"
        / (
            f"{form}_simultan_gesamt.json"
            if anstellung == "frei_gesamt"
            else f"{form}_simultan.json"
        )
    )
    ist = {
        "punkte": len(werte),
        "sha256": hashlib.sha256(werte.astype("<f8").tobytes()).hexdigest(),
        "zeit_s": plan.beste.sekunden,
        "rest_mm": plan.beste.rest,
        "befehle": len(befehle),
        "befehle_sha256": hashlib.sha256(json.dumps(saetze(befehle)).encode()).hexdigest(),
        "stichprobe": werte[::97].tolist(),
        "rechenzeit_s": rechenzeit,
        "spitzenspeicher_python_mb": spitze_mb,
    }
    if os.environ.get("SIMULTAN_TEST_DOKUMENT"):
        doc.saveAs(os.environ["SIMULTAN_TEST_DOKUMENT"])
    if not schreiben:
        soll = json.loads(golden.read_text())
        from camaddon import kern

        if not kern.bereit():
            assert ist["sha256"] == soll["sha256"], "Gespeicherte Referenzbahn verändert"
            assert (
                ist["befehle_sha256"] == soll["befehle_sha256"]
            ), "Gespeicherte Referenzbefehle verändert"
        else:
            # Die Referenz gilt für den Python-Weg (CAMADDON_KERN=aus). Mit dem Rechenkern
            # weicht die Hüllfläche um Bruchteile ab (test_goldene_bahnen) – am Kuppelteil
            # 2026-11-29: Spitzen bis 0,021 mm längs der Bahn, 0,0002 mm in der Höhe, Achsen
            # bis 0,0035; gleich viele Punkte, gleicher Rest.
            # An der Freiform (2026-12-12, schon vor den Umbauten jener Nacht): mit Kern 41307
            # statt 41305 Punkte – die Bruchteile kippen zwei Entscheidungen beim Weglassen von
            # Punkten. Dort darf die Zahl um ein Promille abweichen; die Stichprobe (jeder 97.
            # Punkt, nach Nummer) lässt sich dann nicht mehr vergleichen, Rest und Zeit schon.
            spiel = soll["punkte"] // 1000 if form == "freiform" else 0
            assert (
                abs(ist["punkte"] - soll["punkte"]) <= spiel
            ), f"Mit Kern: andere Zahl der Punkte ({ist['punkte']} statt {soll['punkte']})"
            if ist["punkte"] == soll["punkte"]:
                abw = np.abs(np.array(ist["stichprobe"]) - np.array(soll["stichprobe"])).max(axis=0)
                assert abw[:3].max() < 0.05 and abw[3:6].max() < 0.01 and abw[6] == 0, abw
            assert abs(ist["rest_mm"] - soll["rest_mm"]) < 1e-3, (ist["rest_mm"], soll["rest_mm"])
        assert ist["zeit_s"] <= soll["zeit_s"] * 1.005, "Zeitbestmarke überschritten"
        # Die Rechenzeit ist Information (MESSUNG unten), keine Prüfung: Sie hängt am Rechner
        # und an der Last (hier 4 Kerne unter Volllast: 2 × die Referenz reicht nicht).
        if speicher_messen:
            assert (
                spitze_mb <= soll["spitzenspeicher_python_mb"] * 2
            ), "Speicherbudget überschritten"
    else:
        grenze = 2400 if form == "freiform" else 600
        assert rechenzeit < grenze, f"Erster Qualitätslauf überschreitet {grenze} s"
    # Feinere Materialauflösung muss die Qualitätsgrenze ebenfalls halten.
    q = sa.Pruefstand(doc.Job, op, bib, raster=0.05)
    assert not any(m.gruende for _name, m in q.vorher), q.vorher
    m = q.messen(
        sa._pfad(op),
        vs.form_des_controllers(op.ToolController),
        sa.einsatz_von(op.ToolController, bib),
        float(op.Grathoehe),
    )
    assert not m.gruende, m.gruende
    assert abs(m.rest + m.unsicherheit - plan.beste.rest) < 0.002, "Materialraster nicht konvergent"
    doc.undo()
    doc.recompute()
    assert op.ToolController.ToolNumber == 2 and not op.Anstellen and not op.Randgang
    op.Grathoehe = 0.03
    try:
        sp.uebernehmen(op, plan)
    except ValueError as grund:
        assert "geändert" in str(grund)
    else:
        raise AssertionError("Veraltete Prüfung übernommen")
    App.closeDocument(doc.Name)
    App.closeDocument(md.Name)
    if schreiben:
        golden.write_text(json.dumps(ist, indent=2) + "\n")


pruefung()
print("OK", os.path.basename(__file__))
