# Goldene Bahnen (W-006 S1): Für zwei Teile liegt in tests/golden/ fest, welche Bahn die
# Rechnung liefert – Anzahl der Punkte, ein Hash über alle Punkte (auf 1 µm gerundet) und eine
# Stichprobe. Ändert eine Beschleunigung die Bahn, fällt es hier auf; ändert eine Verbesserung
# sie mit Absicht, schreibt GOLDENE_BAHNEN_SCHREIBEN=1 die Dateien neu – und der Verlauf sagt,
# warum. Die Stichprobe nennt den ersten Punkt, der abweicht. Je OpenCascade-Version eine eigene
# Referenz (P-2026-10-11-92; Manuel: „warum passt du das dann nicht an die neue Version an?“): In
# FreeCAD 26.3 (OCC 8.0) vernetzt OpenCascade die Form etwas anders, die Linien liegen anders und
# ein Punkt kippt beim Runden um 1 µm – eine Bahn kann nur für eine Version bitgleich feststehen.
# Ohne Zusatz gilt die Datei für OCC 7.9 (FreeCAD 1.1), sonst `<name>@occ-<Version>.json`.
# Auch die letzte Stelle zählt: FreeCAD 26.3 (RC2) hat OCC 8.0.1, die Wochen-Builds seit dem
# 26.11. haben 8.0.2 – beim Schlichten höchstens 0,009 µm anders (725 von 60433 Punkten kippen
# beim Runden), in Linien andere Stützpunkte auf denselben Geraden (12028 statt 12033 Punkte,
# höchstens 1,3 µm neben der anderen Bahn); beide Schruppbahnen gleich. Deshalb gilt zuerst die
# Datei für die volle Version (`@occ-8.0.1`), und nur wenn es die nicht gibt, die für Haupt.Neben
# (`@occ-8.0`, geschrieben mit 8.0.2). GOLDENE_BAHNEN_SCHREIBEN=1 schreibt die Datei, die gilt;
# GOLDENE_BAHNEN_SCHREIBEN=genau legt die für die volle Version an.
import hashlib
import json
import os
import sys

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import numpy as np
import Part

from camaddon import fraeserform as ff
from camaddon import vierachs_bahn as vb
from camaddon import vierachs_huelle as vh
from camaddon import vierachs_schlichten as vs

V = FreeCAD.Vector
LAENGS, RADIAL = (0, 0, 1), (1, 0, 0)
ORDNER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "golden")
OCC_GRUNDDATEI = "7.9"  # für diese OCC-Version (Haupt.Neben) gilt `<name>.json` ohne Zusatz
GENAU = os.environ.get("GOLDENE_BAHNEN_SCHREIBEN") == "genau"  # Datei für die volle OCC-Version
SCHREIBEN = GENAU or os.environ.get("GOLDENE_BAHNEN_SCHREIBEN") == "1"
STICHPROBE = 97  # jeder so vielte Punkt steht in der Datei
fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


def welle():
    return Part.makeCylinder(30, 100, V(0, 0, -100)), 40.0, -117.5


def welle_absatz():
    form = Part.makeCylinder(30, 60, V(0, 0, -60)).fuse(Part.makeCylinder(20, 40, V(0, 0, -100)))
    flach = Part.makeBox(40, 40, 50, V(22, -20, -55))
    return form.cut(flach).removeSplitter(), 40.0, -117.5


def schruppen(bauen):
    form, stange, a_futter = bauen()
    werte = vb.Schruppwerte(
        fraeser_radius=6.0,
        stange_radius=stange,
        zustellung=2.0,
        steigung=4.8,
        aufmass=0.3,
        a_stange_vorne=1.0,
        a_futter=a_futter,
    )
    return vb.schruppen(vh.vernetze(form), LAENGS, RADIAL, werte)


def schlichten(bauen):
    form, stange, a_futter = bauen()
    grob = schruppen(bauen)
    werte = vb.Schlichtwerte(
        form=ff.kugel(3.0),
        stange_radius=stange,
        schrittweite=0.5,
        aufmass=0.0,
        a_stange_vorne=1.0,
        a_futter=a_futter,
        rest=vs.rest_nach([(grob, 6.0, 0.3)], stange, a_futter, 1.0),
    )
    return vb.schlichten(vh.vernetze(form, vb.TOLERANZ_SCHLICHTEN), LAENGS, RADIAL, werte)


def schlichten_linien(bauen):
    """Rundum schlichten in Linien längs (V4c) – ohne den Rest, wie die Vorschau."""
    form, stange, a_futter = bauen()
    werte = vb.Schlichtwerte(
        form=ff.kugel(3.0),
        stange_radius=stange,
        schrittweite=0.5,
        aufmass=0.0,
        a_stange_vorne=1.0,
        a_futter=a_futter,
        muster=vb.LINIEN,
    )
    return vb.schlichten(vh.vernetze(form, vb.TOLERANZ_SCHLICHTEN), LAENGS, RADIAL, werte)


def gerundet(bahn):
    """(n, 4): a, r, φ auf 1 µm bzw. 1 µrad gerundet, Eilgang als 0/1."""
    werte = np.array([(p.a, p.r, p.phi, 1.0 if p.eilgang else 0.0) for p in bahn.punkte])
    return np.round(werte, 6)


def kennzahlen(bahn):
    werte = gerundet(bahn)
    return {
        "anzahl": int(len(werte)),
        "sha256": hashlib.sha256(werte.tobytes()).hexdigest(),
        "stichprobe": werte[::STICHPROBE].tolist(),
    }


def referenzdatei(name):
    """Die Referenz für die OpenCascade-Version, mit der hier gerechnet wird: die für die volle
    Version (8.0.1), wenn es sie gibt, sonst die für Haupt.Neben (8.0)."""
    genau = os.path.join(ORDNER, f"{name}@occ-{Part.OCC_VERSION}.json")
    if GENAU or os.path.exists(genau):
        return genau
    occ = ".".join(Part.OCC_VERSION.split(".")[:2])
    if occ == OCC_GRUNDDATEI:
        return os.path.join(ORDNER, name + ".json")
    return os.path.join(ORDNER, f"{name}@occ-{occ}.json")


def vergleiche(name, bahn):
    pfad = referenzdatei(name)
    ist = kennzahlen(bahn)
    if SCHREIBEN or not os.path.exists(pfad):
        os.makedirs(ORDNER, exist_ok=True)
        with open(pfad, "w", encoding="utf-8") as datei:
            json.dump(ist, datei, indent=0)
        print(f"geschrieben: {pfad} ({ist['anzahl']} Punkte)")
        return
    with open(pfad, encoding="utf-8") as datei:
        soll = json.load(datei)
    if ist["sha256"] == soll["sha256"]:
        return
    grund = f"{name}: {soll['anzahl']} → {ist['anzahl']} Punkte"
    for i, (a, b) in enumerate(zip(soll["stichprobe"], ist["stichprobe"], strict=False)):
        if a != b:
            grund += f"; Stichprobe {i} (Punkt {i * STICHPROBE}): {a} → {b}"
            break
    pruefe(False, grund)


# Die Referenzen gelten für den Python-Weg: Der Rechenkern (camaddon/kern.py) rechnet die
# Hüllfläche je Stellung auf wenige Nanometer gleich (gemessen: höchstens 0,007 µm höher, nie
# tiefer), aber schon das lässt beim Schlichten einen Punkt beim Runden auf 1 µm kippen – eine
# Bahn kann nur für einen Rechenweg bitgleich feststehen. Unten folgt dafür der Vergleich
# „mit Kern ≈ ohne Kern“.
KERN_VORHER = os.environ.get("CAMADDON_KERN")
os.environ["CAMADDON_KERN"] = "aus"
vergleiche("welle_schruppen", schruppen(welle))
vergleiche("welle_absatz_schruppen", schruppen(welle_absatz))
vergleiche("welle_absatz_schlichten", schlichten(welle_absatz))
vergleiche("welle_absatz_schlichten_linien", schlichten_linien(welle_absatz))


def _zusammenfassung(bahn):
    """(Anzahl, Weg in (a, r), kleinster und größter Radius) der Vorschubpunkte."""
    werte = np.array([(p.a, p.r) for p in bahn.punkte if not p.eilgang])
    weg = float(np.hypot(*np.diff(werte, axis=0).T).sum())
    return len(werte), weg, float(werte[:, 1].min()), float(werte[:, 1].max())


ohne = _zusammenfassung(schlichten(welle_absatz))
os.environ.pop("CAMADDON_KERN")
if KERN_VORHER is not None:
    os.environ["CAMADDON_KERN"] = KERN_VORHER
from camaddon import kern

if kern.pfad() is not None and kern.an():
    mit = _zusammenfassung(schlichten(welle_absatz))
    pruefe(abs(mit[0] - ohne[0]) <= 0.002 * ohne[0], f"mit Kern {mit[0]} statt {ohne[0]} Punkte")
    pruefe(
        abs(mit[1] - ohne[1]) <= 0.001 * ohne[1],
        f"mit Kern {mit[1]:.2f} statt {ohne[1]:.2f} mm Weg",
    )
    pruefe(
        abs(mit[2] - ohne[2]) <= 2e-3 and abs(mit[3] - ohne[3]) <= 2e-3,
        f"mit Kern Radien {mit[2]:.4f} … {mit[3]:.4f} statt {ohne[2]:.4f} … {ohne[3]:.4f}",
    )
    print(
        ascii(
            f"mit Kern: {mit[0]} Punkte, {mit[1]:.1f} mm; ohne: {ohne[0]} Punkte, {ohne[1]:.1f} mm"
        )
    )

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
