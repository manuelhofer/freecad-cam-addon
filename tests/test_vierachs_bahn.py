# Prüft die Schruppbahn rundum (W-003 Stufe V3b): Welle Ø 60 in der Stange Ø 80 –
# fünf Lagen bis Ø 60,6, die Spirale von vorne bis 6,5 mm hinter das Teil (Überlauf,
# V3f), dort auf der Tiefe der letzten Kontur, nie näher ans Teil als das Aufmaß; ist
# das Futter näher, bleibt der Rand des Fräsers den Abstand zum Futter davor. Beim
# Exzenter auch zwischen den Punkten gegen die Formel. Dazu die Path-Befehle für C und A
# mit G93 und die Fälle, die nicht gehen. Nur über gewählten Flächen (V4): Abflachung einer
# Welle – gefräst wird nur, wo der Fräser sie berührt, in Zeilen hin und her; hinein über
# eine Rampe. Gleichlauf über die Rundachse (P-2026-10-02-23): mit M3 steigt φ, während die
# Spirale zum Futter rückt; andersherum (M4) fällt es – dieselbe Bahn gespiegelt. Mit
# Flächen nur im Gleichlauf (P-2026-10-02-26): jede Zeile für sich in einer Richtung.
import math
import os
import sys
from dataclasses import replace

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import numpy as np
import Part

from camaddon import restmaterial as rm
from camaddon import spindel as sp
from camaddon import vierachs_bahn as vb
from camaddon import vierachs_flaechen as vf
from camaddon import vierachs_huelle as vh
from camaddon import vierachs_rohteil as vr
from camaddon.sprache import tr

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


V = FreeCAD.Vector
R = 6.0
C_LAENGS, C_RADIAL = (0, 0, 1), (1, 0, 0)
# Teil von a = −100 bis 0, Planaufmaß 1; die Stange ragt so weit heraus, wie die Bahn
# braucht: Überlauf 6,5 + Fräser 6 + Abstand zum Futter 5 – Futter bei −117,5.
WERTE = vb.Schruppwerte(
    fraeser_radius=R,
    stange_radius=40.0,
    zustellung=2.0,
    steigung=4.8,
    aufmass=0.3,
    a_stange_vorne=1.0,
    a_futter=-117.5,
)


def schnitte(bahn):
    return [p for p in bahn.punkte if not p.eilgang]


# --- Welle Ø 60 ------------------------------------------------------------------------------
welle = vh.vernetze(Part.makeCylinder(30, 100, V(0, 0, -100)))
bahn = vb.schruppen(welle, C_LAENGS, C_RADIAL, WERTE)

# --- Gleichlauf über die Rundachse (P-2026-10-02-23) ------------------------------------------
# spindel.ist_gleichlauf für jede Lage des Fräsers: M3, das Material rechts der Fahrt, von der
# Spindel aus gesehen. Senkrecht über dem Tisch wie G41; radial am Mantel macht die Rundachse die
# Fahrt: Rückt die Spirale zum Futter vor (−längs), muss φ steigen; nach vorn fallen.
pruefe(sp.ist_gleichlauf((0, 0, -1), (1, 0, 0), (0, -1, 0)), "senkrecht: Material rechts")
pruefe(not sp.ist_gleichlauf((0, 0, -1), (1, 0, 0), (0, 1, 0)), "senkrecht: Material links")
pruefe(sp.ist_gleichlauf((-1, 0, 0), (0, 1, 0), (0, 0, -1)), "radial, zum Futter, φ steigt")
pruefe(not sp.ist_gleichlauf((-1, 0, 0), (0, 1, 0), (0, 0, 1)), "radial, nach vorn, φ steigt")
pruefe(sp.ist_gleichlauf((0, 0, -1), (0, 1, 0), (1, 0, 0)), "längs an der Stirn, außen")


def erste_lage(b):
    lage = []
    for p in b.punkte[1:]:
        if p.eilgang and lage:
            break
        if not p.eilgang:
            lage.append(p)
    return lage


gleich = erste_lage(bahn)
gegen_bahn = vb.schruppen(welle, C_LAENGS, C_RADIAL, replace(WERTE, gleichlauf=False))
gegen = erste_lage(gegen_bahn)
pruefe(
    all(q.phi > p.phi for p, q in zip(gleich, gleich[1:], strict=False))
    and all(q.a <= p.a for p, q in zip(gleich, gleich[1:], strict=False)),
    "M3: φ steigt nicht, während die Spirale zum Futter rückt",
)
pruefe(
    all(q.phi < p.phi for p, q in zip(gegen, gegen[1:], strict=False)),
    "andersherum (M4): φ fällt nicht",
)
pruefe(
    gegen_bahn.lagen == bahn.lagen and [(p.a, p.r) for p in gegen] == [(p.a, p.r) for p in gleich],
    "andersherum nicht dieselbe Bahn gespiegelt",
)
befehle_gegen = vb.befehle(gegen_bahn, C_LAENGS, C_RADIAL, "C", 1, 500.0)
c_werte = [b.Parameters["C"] for b in befehle_gegen if b.Name == "G1" and "C" in b.Parameters]
pruefe(c_werte[5] > c_werte[0], "andersherum: C mit Drehsinn +1 steigt nicht (C = −φ)")
pruefe(bahn.lagen == 5, f"Lagen: {bahn.lagen}")
pruefe(30.3 <= bahn.r_min <= 30.33, f"tiefster Radius: {bahn.r_min}")
start = bahn.punkte[0]
pruefe(
    start.eilgang and (start.a, start.r, start.phi) == (1.0 + R + 2.0, 42.0, 0.0),
    f"Start: {start}",
)
# Die Lagen gleich tief bis zum tiefsten Punkt (P-2026-10-12-135; Manuel: „2 × 10 statt 15 + 5“):
# 40 − k · (40 − r_min)/5, also gut 1,93 statt 2 mm je Lage – die fünfte folgt dem Teil.
radien = sorted({round(p.r, 6) for p in schnitte(bahn)}, reverse=True)
tief = (40.0 - bahn.r_min) / 5
pruefe(
    all(abs(r - (40.0 - k * tief)) < 1e-5 for k, r in enumerate(radien[:4], start=1)),
    f"Radien der Lagen: {radien[:6]} (je {tief:.4f} tiefer)",
)
# Wo die Stirn das um das Aufmaß dickere Teil trifft (a ≤ 6,3), bleibt sie darüber.
ueber = [p.r for p in schnitte(bahn) if -100 - R - 0.3 <= p.a <= R + 0.3]
pruefe(min(ueber) >= 30.3, f"zu tief über dem Teil: {min(ueber)}")
# Längs: von vorne bis 3,5 mm hinter das Teil (Mitte des Fräsers; Abstechbreite + 0,5) – dort
# fährt die Spitze das Profil des Teilendes gerade weiter, fürs Stechschwert (P-2026-10-03-08).
pruefe(min(p.a for p in bahn.punkte) == -100.0 - 3.5, "hinteres Ende")
letzte = [p for p in schnitte(bahn) if p.r < 32]
im_ueberlauf = [p.r for p in letzte if p.a < -100 - 0.3]
pruefe(im_ueberlauf and max(im_ueberlauf) < 30.4, f"im Überlauf: {im_ueberlauf[:3]}")
pruefe(bahn.hinten_frei == 0, f"hinten frei: {bahn.hinten_frei}")
pruefe(max(p.a for p in bahn.punkte) == start.a, "vorderes Ende")
# Jede Lage: zuerst radial hinein vor der Stange – im Eilgang, dort ist alles Luft (Grundsatz 5,
# _vor_der_stange_hinab) –, dann von vorne nach hinten, nie zurück.
lage = []
for v, p in zip(bahn.punkte, bahn.punkte[1:], strict=False):
    if p.eilgang:
        if lage:
            pruefe(lage[0][0].a == start.a, f"Lage beginnt bei {lage[0][0].a}")
            pruefe(lage[0][0].eilgang and lage[0][0].r < 40.0, f"vor der Lage: {lage[0][0]}")
            lage = [p for _v, p in lage]
            pruefe(
                all(b.a <= a.a and b.phi >= a.phi for a, b in zip(lage, lage[1:], strict=False)),
                "Spirale läuft nicht stetig nach hinten",
            )
        lage = []
    else:
        lage.append((v, p))
# Ein Satz dreht höchstens 90° (FreeCAD 1.1.3 zeigt mehr als eine Gerade).
grad = max(abs(b.phi - a.phi) for a, b in zip(bahn.punkte, bahn.punkte[1:], strict=False))
pruefe(grad <= vb.HOECHSTENS_GRAD + 1e-9, f"ein Satz dreht {grad}°")
# Die vier oberen Lagen liegen über dem ganzen Teil: je Lage höchstens alle 90° ein Punkt.
pruefe(len(bahn.punkte) < 400 * 4 + 9000, f"zu viele Punkte: {len(bahn.punkte)}")
# Auch die letzte Lage: Sie folgt der Hüllfläche des Netzes, deren Facetten um Tausendstel
# wackeln – mit dem Spiel (schrupp_spiel: ein Zehntel des Aufmaßes) bleibt davon rundum ein Satz
# je 90° (P-2026-10-09-02; Manuel: „ein Grad … eine sehr große Zahl“), kein Punkt tiefer als das
# Aufmaß (oben: min(ueber) ≥ 30,3), die Bahn selbst höchstens das Spiel darüber.
letzte_lage = [p for p in schnitte(bahn) if p.r < 32 and -100 + R <= p.a <= -R]
schritte = sorted(abs(b.phi - a.phi) for a, b in zip(letzte_lage, letzte_lage[1:], strict=False))
pruefe(
    schritte and schritte[len(schritte) // 2] >= 89.0,
    f"letzte Lage: {len(letzte_lage)} Punkte, mittlerer Schritt {schritte[len(schritte) // 2]}°",
)
pruefe(max(p.r for p in letzte_lage) <= 30.3 + 0.03 + welle.toleranz + vb.RAND + 1e-6, "zu hoch")
pruefe(
    vb.schrupp_spiel(0.3) == 0.03
    and vb.schrupp_spiel(0.0) == 0.0
    and vb.schrupp_spiel(1.0) == 0.05,
    "schrupp_spiel",
)
print(ascii(f"Welle: {bahn.lagen} Lagen, {len(bahn.punkte)} Punkte"))

# --- Exzenter Ø 20, 15 mm außermittig: nie näher als das Aufmaß, auch zwischen den Punkten
exzenter = vh.vernetze(Part.makeCylinder(10, 100, V(15, 0, -100)))
bahn = vb.schruppen(exzenter, C_LAENGS, C_RADIAL, WERTE)


def soll_exzenter(phi_grad):
    """Die höchste Stelle des um das Aufmaß dickeren Exzenters unter der Stirn (mm)."""
    phi = math.radians(phi_grad)
    x, y = 15 * math.cos(phi), -15 * math.sin(phi)
    radius = 10 + WERTE.aufmass
    seitlich = abs(y) - R
    if seitlich <= 0:
        return x + radius
    if seitlich > radius:
        return -math.inf
    return x + math.sqrt(radius * radius - seitlich * seitlich)


schlimmste = math.inf
for a, b in zip(bahn.punkte, bahn.punkte[1:], strict=False):
    if b.eilgang:
        continue
    for t in (i / 10 for i in range(11)):
        stelle = a.a + t * (b.a - a.a)
        if not -100 + R <= stelle <= -R:  # dort zählt nur der Querschnitt
            continue
        luft = a.r + t * (b.r - a.r) - soll_exzenter(a.phi + t * (b.phi - a.phi))
        schlimmste = min(schlimmste, luft)
pruefe(schlimmste >= -1e-6, f"Exzenter: {schlimmste:.4f} mm ins Aufmaß")
pruefe(schlimmste < 0.2, f"Exzenter: überall mindestens {schlimmste:.4f} mm Luft")
print(ascii(f"Exzenter: {bahn.lagen} Lagen, knappste Stelle {schlimmste:.4f} mm"))
# Wo der Exzenter hinter der Achse liegt, kreuzt die Spitze sie: bis an seine nahe Seite
# (15 − 10 = 5 mm hinter der Achse, plus Aufmaß), nicht weiter – bis P-2026-10-03-07 blieb sie
# einen Fräserradius vor der Achse stehen (Manuels Teil neben der Achse: ein Kern blieb).
tiefste = min(p.r for p in schnitte(bahn) if -100 + R <= p.a <= -R)
pruefe(-5.0 - WERTE.aufmass - 0.1 <= tiefste < 0.0, f"über die Achse: tiefste Spitze {tiefste:.2f}")

# --- Path-Befehle ------------------------------------------------------------------------------
kurz = vb.Bahn(
    [
        vb.Punkt(True, 9.0, 42.0, 0.0),
        vb.Punkt(False, 9.0, 38.0, 0.0),
        vb.Punkt(False, 4.2, 38.0, 360.0),
        vb.Punkt(True, 4.2, 42.0, 360.0),
    ],
    1,
    38.0,
)
befehle = vb.befehle(kurz, C_LAENGS, C_RADIAL, "C", 1, 1500.0)
namen = [b.Name for b in befehle]
pruefe(
    namen[0].startswith("(") and namen[1:] == ["G0", "G0", "G93", "G1", "G1", "G0", "G94"],
    f"Befehle: {namen}",
)
pruefe(befehle[1].Parameters == {"X": 42.0}, f"zuerst radial: {befehle[1].Parameters}")
pruefe(
    befehle[2].Parameters == {"X": 42.0, "Y": 0.0, "Z": 9.0, "C": 0.0},
    f"Anfang: {befehle[2].Parameters}",
)
hinein, spirale = befehle[4].Parameters, befehle[5].Parameters
# F auf 6 Stellen, wie FreeCAD es speichert – im Programm (× 60) höchstens 3e-5 daneben.
F_GENAU = 60 * 0.5e-6 + 1e-12
pruefe(abs(hinein["F"] * 60 - 1500 / 4) < F_GENAU, f"F hinein: {hinein}")
weg = math.hypot(4.8, 38.0 * 2 * math.pi)
pruefe(
    abs(spirale["F"] * 60 - 1500 / weg) < F_GENAU
    and spirale["C"] == -360.0
    and abs(spirale["Z"] - 4.2) < 1e-12,
    f"Spirale: {spirale}",
)
pruefe("Y" not in spirale, f"Y in jedem Satz: {spirale}")
# Dreht die Maschine andersherum, zählt die Rundachse mit.
andersrum = vb.befehle(kurz, C_LAENGS, C_RADIAL, "C", -1, 1500.0)
pruefe(andersrum[5].Parameters["C"] == 360.0, f"drehsinn −1: {andersrum[5].Parameters}")
# Rundachse A: Stange längs X, Werkzeug von oben – der Radius steht in Z.
mit_a = vb.befehle(kurz, (1, 0, 0), (0, 0, 1), "A", 1, 1500.0)
pruefe(mit_a[1].Parameters == {"Z": 42.0}, f"A radial: {mit_a[1].Parameters}")
pruefe(
    mit_a[2].Parameters == {"X": 9.0, "Y": 0.0, "Z": 42.0, "A": 0.0},
    f"A Anfang: {mit_a[2].Parameters}",
)
pruefe("Radius in Z" in mit_a[0].Name, f"Kommentar: {mit_a[0].Name}")
ohne_quer = vb.befehle(kurz, C_LAENGS, C_RADIAL, "C", 1, 1500.0, quer_auf_null=False)
pruefe("Y" not in ohne_quer[2].Parameters, f"ohne Y: {ohne_quer[2].Parameters}")
pruefe(abs(vb.dauer(kurz, 1500.0) - (4 + weg) / 1500.0) < 1e-12, f"Dauer: {vb.dauer(kurz, 1500)}")
# Ins Material senkrecht mit dem Eintauchvorschub (V4).
senkrecht = vb.Bahn(
    [kurz.punkte[0], replace(kurz.punkte[1], eintauchen=True), *kurz.punkte[2:]], 1, 38.0
)
eingetaucht = vb.befehle(senkrecht, C_LAENGS, C_RADIAL, "C", 1, 1500.0, eintauchen=300.0)
pruefe(
    abs(eingetaucht[4].Parameters["F"] * 60 - 300 / 4) < F_GENAU, f"F eintauchen: {eingetaucht[4]}"
)
pruefe(abs(eingetaucht[5].Parameters["F"] * 60 - 1500 / weg) < F_GENAU, "F danach")
# Gleich lange Sätze (nach dem ersten, radial hinein) hätten dasselbe F – manche
# Postprozessoren (Fanuc, UCCNC) ließen es dann weg, in G93 ein Alarm. Das zweite bekommt eine
# Einheit der 6. Stelle mehr, das dritte ist wieder das erste (P-2026-09-30-39).
gleich = vb.Bahn(
    [vb.Punkt(False, 9.0, 42.0, 0.0)]
    + [vb.Punkt(False, 9.0 - 1.2 * i, 38.0, 90.0 * i) for i in range(1, 5)],
    1,
    38.0,
)
f_werte = [b.Parameters["F"] for b in vb.befehle(gleich, C_LAENGS, C_RADIAL, "C", 1, 1500.0)[4:8]]
pruefe(
    f_werte[2] == round(f_werte[1] + 1e-6, 6)
    and f_werte[3] == f_werte[1] != f_werte[0]
    and all(round(f, 6) == f for f in f_werte),
    f"gleiche F: {f_werte}",
)
pruefe(
    abs(vb.dauer(senkrecht, 1500.0, 300.0) - (4 / 300.0 + weg / 1500.0)) < 1e-12,
    "Dauer mit Eintauchen",
)
# A free move turns the rotary axis no faster than the machine can: half a turn close to the axis
# at 10 m/min would ask for 318 rev/min. In the cut and without a known speed all stays as it was.
nah = [vb.Punkt(True, 9.0, 5.0, 0.0), vb.Punkt(False, 9.0, 5.0, 180.0, frei=True)]
nah.append(vb.Punkt(False, 9.0, 5.0, 360.0))
nah = vb.Bahn(nah, 1, 5.0)
for speed, soll in (
    (0.0, 10000.0 / (5.0 * math.pi)),
    (50.0, 100.0),
    (400.0, 10000.0 / (5.0 * math.pi)),
):
    f_frei, f_schnitt = (
        b.Parameters["F"] * 60
        for b in vb.befehle(
            nah, C_LAENGS, C_RADIAL, "C", 1, 1500.0, freivorschub=10000.0, turning_speed=speed
        )[4:6]
    )
    pruefe(abs(f_frei - soll) < F_GENAU, f"free, {speed} rev/min: F {f_frei} instead of {soll}")
    pruefe(
        abs(f_schnitt - 1500.0 / (5.0 * math.pi)) < F_GENAU, f"cut, {speed} rev/min: {f_schnitt}"
    )
    zeit = vb.dauer(nah, 1500.0, freivorschub=10000.0, turning_speed=speed)
    pruefe(abs(zeit - 1 / soll - 5.0 * math.pi / 1500.0) < 1e-12, f"time, {speed} rev/min: {zeit}")

# --- Was nicht geht ------------------------------------------------------------------------------
for name, werte in (
    ("Vorschub je Umdrehung größer als der Fräser", {"steigung": 13.0}),
    ("kein Platz vor dem Futter", {"a_futter": -1.0}),
    ("Zustellung 0", {"zustellung": 0.0}),
):
    try:
        vb.schruppen(welle, C_LAENGS, C_RADIAL, WERTE.__class__(**{**WERTE.__dict__, **werte}))
        fehler.append(f"{name}: kein Fehler")
    except ValueError:
        pass
# Futter 0,5 mm hinter dem Teil: Der Rand des Fräsers bleibt 5 mm davor – die letzten
# 4,5 mm fehlen. Mit Abstand 2 und ohne Überlauf endet die Mitte am Teil.
knapp = vb.schruppen(
    welle, C_LAENGS, C_RADIAL, WERTE.__class__(**{**WERTE.__dict__, "a_futter": -100.5})
)
pruefe(abs(knapp.hinten_frei - 4.5) < 1e-9, f"hinten frei: {knapp.hinten_frei}")
eigen = vb.schruppen(
    welle,
    C_LAENGS,
    C_RADIAL,
    WERTE.__class__(**{**WERTE.__dict__, "ueberlauf": 0.0, "abstand_futter": 2.0}),
)
pruefe(min(p.a for p in eigen.punkte) == -100.0, f"ohne Überlauf: {min(p.a for p in eigen.punkte)}")
# Ein Halter, der 27,5 mm über die Werkzeugachse reicht (Kopf des „VDI30 angetrieben
# radial“): Er bleibt 5 mm vor dem Futter, die Mitte also 32,5 – die letzten 26 fehlen.
mit_halter = vb.schruppen(
    welle,
    C_LAENGS,
    C_RADIAL,
    WERTE.__class__(**{**WERTE.__dict__, "a_futter": -100.5, "halter": 27.5}),
)
pruefe(abs(mit_halter.hinten_frei - 26.0) < 1e-9, f"mit Halter frei: {mit_halter.hinten_frei}")
pruefe(
    abs(min(p.a for p in mit_halter.punkte) - (-68.0)) < 1e-9,
    f"mit Halter bis {min(p.a for p in mit_halter.punkte)}",
)
schmal = vb.schruppen(
    welle, C_LAENGS, C_RADIAL, WERTE.__class__(**{**WERTE.__dict__, "halter": 3.0})
)
pruefe(
    schmal.punkte == vb.schruppen(welle, C_LAENGS, C_RADIAL, WERTE).punkte,
    "ein schmaler Halter ändert nichts",
)
# Das Futter 20 mm hinter der Stirn: Der Fräser hätte Platz, der Halter nicht.
try:
    vb.schruppen(
        welle,
        C_LAENGS,
        C_RADIAL,
        WERTE.__class__(**{**WERTE.__dict__, "a_futter": -20.0, "halter": 27.5}),
    )
    fehler.append("Halter ohne Platz: kein Fehler")
except ValueError as grund:
    pruefe(str(grund) == tr("vb.fehler.platz_halter"), f"kein Platz für den Halter: {grund}")
pruefe(vb.ueberlauf_vorschlag(6.0) == 3.5, "Vorschlag Überlauf: Abstechbreite + 0,5")
# Kugel- und Torusfräser rechnen wie ein Schaftfräser: Zwischen den Bahnen bleiben Rillen –
# Kugel Ø 12 mit 4,8 mm je Umdrehung gut 0,5 mm, Torus mit Eckradius 1 erst ab 10 mm.
pruefe(abs(vb.rillenhoehe(6.0, 6.0, 4.8) - (6 - math.sqrt(36 - 2.4**2))) < 1e-12, "Kugel")
pruefe(vb.rillenhoehe(6.0, 1.0, 4.8) == 0.0, "Torus mit flacher Stirn")
pruefe(abs(vb.rillenhoehe(6.0, 1.0, 11.0) - (1 - math.sqrt(0.75))) < 1e-12, "Torus weit")
pruefe(vb.rillenhoehe(6.0, 0.0, 12.0) == 0.0, "Schaftfräser")
pruefe(bahn.hinten_frei == 0, f"Exzenter hinten frei: {bahn.hinten_frei}")

# --- Ringgang vor einer Wand (D-42) ----------------------------------------------------------
# Welle Ø 50 von −25 bis 0, Ø 36 von −40 bis −25: Die Wand bei −25 schaut zum Futter. Ohne
# Ring kommt die Spirale (4,8 mm je Umdrehung) nur auf einem Teil des Umfangs so weit an die
# Wand, dass der Fräser Ø 12 hinter ihr bis aufs Aufmaß hinunter darf – dort bleibt bis zum
# großen Ø stehen. Mit Ring hält sie bei −25 − 6 − 0,3 = −31,3 eine Umdrehung an.
absatz = Part.makeCylinder(25, 25, V(0, 0, -25)).fuse(Part.makeCylinder(18, 15, V(0, 0, -40)))
absatz_netz = vh.vernetze(absatz.removeSplitter())
werte_absatz = WERTE.__class__(**{**WERTE.__dict__, "stange_radius": 30.0, "a_futter": -60.0})


def rest_hinter_der_wand(bahn):
    """Wie viel die Bahn hinter der Wand (a −30,5 … −26) über Ø 36 stehen lässt, höchstens –
    dicht an der Wand bleibt ohnehin das Aufmaß, dort schlichtet der Ring des Schlichtens."""
    stange = rm.Stange(30.0, -60.0, 1.0)
    von, nach = [], []
    for vorher, punkt in zip(bahn.punkte, bahn.punkte[1:], strict=False):
        if not punkt.eilgang and not vorher.eilgang:
            von.append((vorher.a, vorher.r, vorher.phi))
            nach.append((punkt.a, punkt.r, punkt.phi))
        elif not punkt.eilgang:
            stange.schnitt(punkt.a, punkt.r, punkt.phi, R)
    stange.fahre_stuecke(von, nach, R)
    hinter = (stange.a > -30.6) & (stange.a < -25.9)
    return float(stange.r[hinter].max() - 18.0)


ohne_ring = vb.schruppen(absatz_netz, C_LAENGS, C_RADIAL, werte_absatz)
mit_ring = vb.schruppen(
    absatz_netz,
    C_LAENGS,
    C_RADIAL,
    WERTE.__class__(**{**werte_absatz.__dict__, "waende": ((-25.0, -1),)}),
)
# Der Ring steht Fräser, Aufmaß, Vernetzung und RING_LUFT vor der Wand – so weit, dass der
# um Aufmaß und Vernetzung größere Fräser sie nicht streift; je Lage ein ganzer Umlauf.
stelle = -25.0 - (R + 0.3 + absatz_netz.toleranz + vb.RING_LUFT)
winkel = sorted(p.phi for p in schnitte(mit_ring) if abs(p.a - stelle) < 1e-9)
umlaeufe, anfang = [], None
for vorher, jetzt in zip([None, *winkel], winkel, strict=False):
    if vorher is None or jetzt - vorher > 180.0:  # eine neue Lage
        anfang = jetzt
        umlaeufe.append(0.0)
    umlaeufe[-1] = jetzt - anfang
pruefe(
    len(umlaeufe) == mit_ring.lagen and min(umlaeufe) >= 359.0 - 1e-6,
    f"Ringe bei {stelle:.3f}: {umlaeufe} ({mit_ring.lagen} Lagen)",
)
rest_ohne, rest_mit = rest_hinter_der_wand(ohne_ring), rest_hinter_der_wand(mit_ring)
pruefe(rest_ohne > 3.0, f"ohne Ring hinter der Wand nur {rest_ohne:.3f} stehen")
pruefe(rest_mit < 0.3 + 0.1, f"mit Ring hinter der Wand {rest_mit:.3f} stehen")
print(ascii(f"Wand: hinten ohne Ring {rest_ohne:.2f} mm, mit Ring {rest_mit:.2f} mm stehen"))

# --- Die Rampe (V4) ------------------------------------------------------------------------------
# Eine Bahn auf dem Radius 10, 1° je Punkt: Von 12 hinab mit 5° gegen die Bahn – 2 mm brauchen
# etwa 22 mm. Auf einem langen Stück einmal hin, auf der Bahn zurück zum Anfang; auf einem
# kurzen (10°, 1,7 mm) hin und her, immer tiefer.
steil = math.tan(math.radians(5.0))
for bis, name in ((399, "lang"), (10, "kurz")):
    lauf_a, lauf_r, lauf_phi = np.zeros(400), np.full(400, 10.0), np.arange(400) * 1.0
    rampe = vb._rampe(lauf_a, lauf_r, lauf_phi, 0, bis, 12.0, WERTE)
    stellen = [(0.0, 12.0, 0.0), *rampe]
    unten = next(i for i, s_ in enumerate(stellen) if s_[1] <= 10.0 + 1e-12)
    neigung = max(
        (v[1] - n[1]) / (max(v[1], n[1]) * math.radians(abs(n[2] - v[2])))
        for v, n in zip(stellen[:unten], stellen[1 : unten + 1], strict=True)
    )
    pruefe(neigung <= steil + 1e-9, f"Rampe {name}: {math.degrees(math.atan(neigung)):.3f}°")
    pruefe(all(0.0 <= s_[2] <= bis for s_ in stellen), f"Rampe {name}: aus dem Stück")
    pruefe(stellen[-1] == (0.0, 10.0, 0.0), f"Rampe {name}: endet bei {stellen[-1]}")
    pruefe(all(s_[1] == 10.0 for s_ in stellen[unten:]), f"Rampe {name}: zurück nicht auf der Bahn")
    wenden = sum(
        1
        for v, m, n in zip(stellen, stellen[1:], stellen[2:], strict=False)
        if (m[2] - v[2]) * (n[2] - m[2]) < 0
    )
    pruefe((wenden == 1) if name == "lang" else wenden > 3, f"Rampe {name}: {wenden} Wenden")
pruefe(vb._stuecke(np.array([False, True, True, False, True])) == [(1, 2), (4, 4)], "Stücke")

# --- Nur die Abflachung (V4) ----------------------------------------------------------------------
# Welle Ø 20 von −40 bis 0, Abflachung auf x = 8 von −30 bis −10, Stange Ø 24, Fräser R 3:
# gefräst wird nur, wo er die Abflachung berührt, in Zeilen bei festem a hin und her (Manuel:
# „man kann ja auch einfach zurück drehen für so eine Fläche“), vor ihren Wänden eine Zeile als
# Ring. Je Lage eine Fahrt: über eine Rampe hinein, am Ende jeder Zeile in der Tiefe zur
# nächsten, am Ende heraus – die Rundachse dreht nie ganz herum. Über der Abflachung bleibt das
# Aufmaß, gegenüber die Stange.
flach_welle = (
    Part.makeCylinder(10, 40, V(0, 0, -40))
    .cut(Part.makeBox(10, 30, 20, V(8, -15, -30)))
    .removeSplitter()
)
abflachung = next(
    i
    for i, f in enumerate(flach_welle.Faces)
    if vr.ist_eben(f) and (vr.aussennormale(f) - V(1, 0, 0)).Length < 1e-6
)
sicht_flach = vf.sicht(
    vf.vernetze(flach_welle), C_LAENGS, C_RADIAL, vf.raster_a(-45.0, 5.0), vh.raster_phi()
)
bereich_flach = vf.bereich(sicht_flach, [abflachung], 3.0)
werte_flach = vb.Schruppwerte(
    fraeser_radius=3.0,
    stange_radius=12.0,
    zustellung=2.0,
    steigung=2.4,
    aufmass=0.3,
    a_stange_vorne=1.0,
    a_futter=-60.0,
    waende=((-30.0, 1), (-10.0, -1)),
    bereich=bereich_flach,
)
flach_bahn = vb.schruppen(vh.vernetze(flach_welle), C_LAENGS, C_RADIAL, werte_flach)
vorschub = schnitte(flach_bahn)
drin = bereich_flach.bei([p.a for p in vorschub], np.radians([p.phi for p in vorschub]))
pruefe(drin.all(), f"{int((~drin).sum())} Punkte im Vorschub außerhalb des Bereichs")
pruefe(flach_bahn.lagen == 2, f"Abflachung: {flach_bahn.lagen} Lagen")
rampen = senkrechte = 0
for n, punkt in enumerate(flach_bahn.punkte):
    if not punkt.eintauchen:
        continue
    folge = []
    for q in flach_bahn.punkte[n + 1 :]:
        if q.eilgang:
            break
        folge.append(q)
    # Die Rampe fährt gleich weiter und kommt auf der Bahn zum Anfang zurück; senkrecht
    # beginnt die Bahn dort, wo es hinab ging – dann nur durch Luft: Wo nichts zu fräsen ist,
    # liegt der Punkt nicht tiefer als die Lage davor.
    gleich = [abs(q.a - punkt.a) < 1e-9 and abs(q.phi - punkt.phi) < 1e-9 for q in folge]
    if bool(folge) and not gleich[0] and any(gleich[1:]):
        rampen += 1
    else:
        senkrechte += 1
        luft = flach_bahn.punkte[n - 1].r - punkt.r
        pruefe(luft <= werte_flach.sicherheit + 1e-6, f"senkrecht {luft:.3f} mm ins Material")
pruefe(
    rampen >= 1 and rampen + senkrechte == flach_bahn.lagen,
    f"{rampen} Rampen, {senkrechte} senkrecht",
)
heraus = sum(
    1
    for v, n in zip(flach_bahn.punkte, flach_bahn.punkte[1:], strict=False)
    if n.eilgang and not v.eilgang
)
pruefe(heraus == flach_bahn.lagen, f"{heraus}-mal heraus bei {flach_bahn.lagen} Lagen")
winkel_bahn = [p.phi for p in flach_bahn.punkte[1:]]
pruefe(
    max(winkel_bahn) - min(winkel_bahn) < 120.0,
    f"die Rundachse dreht von {min(winkel_bahn):.0f}° bis {max(winkel_bahn):.0f}°",
)
wenden, zuletzt = 0, 0.0  # wie oft die Rundachse im Vorschub die Richtung wechselt
for v, n in zip(vorschub, vorschub[1:], strict=False):
    dreht = n.phi - v.phi
    if abs(dreht) > 1e-9:
        wenden += zuletzt * dreht < 0
        zuletzt = dreht
pruefe(wenden >= 10, f"nur {wenden}-mal zurückgedreht")
# Vor der Wand bei −30 (sie schaut nach vorn) liegt eine Zeile als Ring: Fräser, Aufmaß,
# Vernetzung und RING_LUFT davor.
ring = -30.0 + 3.0 + 0.3 + vh.TOLERANZ + vb.RING_LUFT
pruefe(any(abs(p.a - ring) < 1e-6 for p in vorschub), f"keine Zeile als Ring bei {ring:.3f}")
stange = rm.Stange(12.0, -60.0, 1.0)
von, nach = [], []
for vorher, punkt in zip(flach_bahn.punkte, flach_bahn.punkte[1:], strict=False):
    if not punkt.eilgang:
        von.append((vorher.a, vorher.r, vorher.phi))
        nach.append((punkt.a, punkt.r, punkt.phi))
stange.fahre_stuecke(von, nach, 3.0)
winkel = np.degrees(stange.phi)
winkel = np.where(winkel > 180, winkel - 360, winkel)
nah = np.abs(winkel) <= 20
ebene = 8.0 / np.cos(np.radians(winkel[nah]))[None, :]  # die Ebene x = 8 auf dem Strahl
ueber = stange.r[np.ix_((stange.a > -28.5) & (stange.a < -11.5), nah)]
rest_flach = float((ueber - ebene).max())
# 0.45 mm with every point of the path; which points stay after merging moves it to 0.49–0.51.
pruefe(rest_flach < 0.3 + 0.25, f"über der Abflachung bleiben {rest_flach:.3f} mm")
# Dicht an den Wänden kommt nur der Rand des Fräsers hin, und seine Stirn steht schräg zur
# Ebene, wo er nicht senkrecht über ihr steht: Dort bleibt mehr – ohne Ring bis 2,3 mm, mit
# Ring gut 1 mm. Eben fräst sie erst „Plan indexiert“ (V4c).
ecke = stange.r[np.ix_((stange.a > -29.6) & (stange.a < -10.4), nah)]
rest_ecke = float((ecke - ebene).max())
pruefe(rest_ecke < 1.3, f"in den Ecken der Abflachung bleiben {rest_ecke:.3f} mm")
gegenueber = stange.r[:, np.abs(winkel) >= 120]
pruefe(float(gegenueber.min()) == 12.0, f"gegenüber abgetragen: bis {float(gegenueber.min())}")


def helix_im_gleichlauf(bahn):
    """Je Helix der Einfahrt (hinab, dann einmal rundum auf einem Kreis): fräst sie mit M3 im
    Gleichlauf? Gerechnet in 3D am Teil (C_LAENGS, C_RADIAL) – unabhängig von der Bahn."""
    l_, u_ = np.array(C_LAENGS, dtype=float), np.array(C_RADIAL, dtype=float)
    v_ = np.cross(l_, u_)

    def ort(p):
        f = math.radians(p.phi)
        return l_ * p.a + (u_ * math.cos(f) + v_ * math.sin(f)) * p.r

    ergebnis = []
    for i, p in enumerate(bahn.punkte):
        if p.eilgang or not p.eintauchen:
            continue
        folge = []
        for q in bahn.punkte[i + 1 :]:
            if q.eilgang:
                break
            folge.append(q)
        unten = next((k for k in range(1, len(folge)) if folge[k].r >= folge[k - 1].r - 1e-9), None)
        if unten is None or len(folge) < unten - 1 + vb.HELIX_PUNKTE:
            continue
        orte = [ort(q) for q in folge[unten - 1 : unten - 1 + vb.HELIX_PUNKTE]]
        mitte = sum(orte) / len(orte)
        abstaende = [np.linalg.norm(o - mitte) for o in orte]
        if np.std(abstaende) > 0.05 * np.mean(abstaende):
            continue  # kein Kreis: eine Rampe
        stimmen = 0
        for o0, o1 in zip(orte, orte[1:], strict=False):
            radial = o0 - l_ * np.dot(o0, l_)
            stimmen += 1 if sp.ist_gleichlauf(-radial, o1 - o0, o0 - mitte) else -1
        ergebnis.append(stimmen > 0)
    return ergebnis


# Hinein über eine Helix neben dem Anfang statt über die Rampe hin und her (Manuel, 2026-10-16:
# „das auch wirklich alle zickzack fahrten weg sind“) – mit M3 im Gleichlauf.
pruefe(vb.kehren(flach_bahn.punkte)[0] == 0, f"Kehren: {vb.kehren(flach_bahn.punkte)}")
helices = helix_im_gleichlauf(flach_bahn)
pruefe(helices and all(helices), f"Helix im Gleichlauf: {helices}")
# Nur im Gleichlauf (P-2026-10-02-26): jede Zeile für sich, mit M3 φ steigend (die Zeilen rücken
# zum Futter, dort ist das Material), dazwischen abheben; M4 andersherum. Über der Abflachung
# bleibt nicht mehr stehen als hin und her.
for gleichlauf, name in ((True, "M3"), (False, "M4")):
    einzeln = vb.schruppen(
        vh.vernetze(flach_welle),
        C_LAENGS,
        C_RADIAL,
        replace(werte_flach, nur_gleichlauf=True, gleichlauf=gleichlauf),
    )
    # Je Fahrt (zwischen zwei Eilgängen) vom Anfang zum Ende: der Winkel in einer Richtung (die
    # Helix der ersten Zeile einer Lage endet dort, wo die Zeile beginnt).
    fahrten_e, jetzt = [], []
    for p in einzeln.punkte:
        if p.eilgang:
            if len(jetzt) > 1:
                fahrten_e.append(jetzt)
            jetzt = []
        else:
            jetzt.append(p)
    pruefe(
        len(fahrten_e) >= 2 * einzeln.lagen
        and all((f[-1].phi > f[0].phi) == gleichlauf for f in fahrten_e),
        f"{name}: Zeilen nicht alle in einer Richtung "
        f"{[round(f[-1].phi - f[0].phi, 1) for f in fahrten_e]}",
    )
    pruefe(einzeln.lagen == flach_bahn.lagen, f"{name}: {einzeln.lagen} Lagen")
    pruefe(vb.kehren(einzeln.punkte)[0] == 0, f"{name}: Kehren {vb.kehren(einzeln.punkte)}")
    helices = helix_im_gleichlauf(einzeln)
    pruefe(
        helices and all(h == gleichlauf for h in helices), f"{name}: Helix im Gleichlauf {helices}"
    )
print(
    ascii(
        f"Abflachung: {flach_bahn.lagen} Lagen, {rampen} Rampen, {senkrechte} senkrecht, "
        f"darüber {rest_flach:.2f} mm, in den Ecken {rest_ecke:.2f} mm"
    )
)

# --- Zwei Abflachungen gegenüber (V4): eine nach der anderen ---------------------------------
# Dieselbe Welle mit einer zweiten Abflachung auf x = −8, beide gewählt: Je Lage fräst der
# Fräser erst die eine ganz, dann die andere – heraus nur zweimal je Lage, nicht in jeder
# Zeile. Die Rampe läuft längs der ganzen Fahrt, wenn die erste Zeile kurz ist.
zwei = flach_welle.cut(Part.makeBox(10, 30, 20, V(-18, -15, -30))).removeSplitter()
beide = [
    f"Face{i + 1}"
    for i, f in enumerate(zwei.Faces)
    if vr.ist_eben(f) and abs(abs(vr.aussennormale(f).x) - 1) < 1e-6
]
pruefe(len(beide) == 2, f"zwei Abflachungen: {beide}")
zwei_bahn = vb.schruppen(
    vh.vernetze(zwei),
    C_LAENGS,
    C_RADIAL,
    replace(werte_flach, bereich=vf.bereich_fuer(zwei, C_LAENGS, C_RADIAL, beide, 3.0)),
)
heraus = sum(
    1
    for v, n in zip(zwei_bahn.punkte, zwei_bahn.punkte[1:], strict=False)
    if n.eilgang and not v.eilgang
)
pruefe(heraus == 2 * zwei_bahn.lagen, f"{heraus}-mal heraus bei {zwei_bahn.lagen} Lagen")
print(ascii(f"Zwei Abflachungen: {zwei_bahn.lagen} Lagen, {heraus}-mal heraus"))

# --- Abflachung vorn (V4): von vorn aus der Luft hinein (P-2026-10-12-164) ---------------------
# Manuel (2026-10-12): Zickzack ins Material nur in der geschlossenen Nut. Reicht die Abflachung
# bis ans vordere Ende der Welle, fährt die erste Zeile einer Lage in ihrer Tiefe von vor der
# Stange längs hinein: keine Rampe, hinab nur vor der Stange in der Luft (oder wo die Lage davor
# schon so tief kam, durch die Luft dort). Nirgends bleibt
# weniger als das Aufmaß über der Welle – auch nicht auf dem Weg von vorn.
vorn_welle = (
    Part.makeCylinder(10, 40, V(0, 0, -40))
    .cut(Part.makeBox(10, 30, 30, V(8, -15, -20)))
    .removeSplitter()
)
vorn_flaeche = [
    f"Face{i + 1}"
    for i, f in enumerate(vorn_welle.Faces)
    if vr.ist_eben(f) and (vr.aussennormale(f) - V(1, 0, 0)).Length < 1e-6
]
vorn_bahn = vb.schruppen(
    vh.vernetze(vorn_welle),
    C_LAENGS,
    C_RADIAL,
    replace(
        werte_flach,
        waende=((-20.0, 1),),
        bereich=vf.bereich_fuer(vorn_welle, C_LAENGS, C_RADIAL, vorn_flaeche, 3.0),
    ),
)
vor_der_stange = werte_flach.a_stange_vorne + werte_flach.fraeser_radius
hinab = [
    (v, p) for v, p in zip(vorn_bahn.punkte, vorn_bahn.punkte[1:], strict=False) if p.eintauchen
]
# Vor der Stange senkrecht hinab im Eilgang (_vor_der_stange_hinab), dort ist alles Luft.
von_vorn = sum(
    1
    for v, p in zip(vorn_bahn.punkte, vorn_bahn.punkte[1:], strict=False)
    if p.a > vor_der_stange
    and abs(p.a - v.a) < 1e-9
    and p.r < min(v.r, werte_flach.stange_radius) - 1e-6
)
im_material = [
    (round(p.a, 2), round(v.r - p.r, 2))
    for v, p in hinab
    if p.a <= vor_der_stange and v.r - p.r > werte_flach.sicherheit + 1e-6
]
pruefe(vorn_bahn.lagen == 2, f"Abflachung vorn: {vorn_bahn.lagen} Lagen")
pruefe(von_vorn >= 1, f"von vorn {von_vorn}-mal bei {vorn_bahn.lagen} Lagen")
pruefe(not im_material, f"hinab ins Material (a, mm): {im_material}")
stange_vorn = rm.Stange(12.0, -60.0, 1.0)
von, nach = [], []
for vorher, punkt in zip(vorn_bahn.punkte, vorn_bahn.punkte[1:], strict=False):
    if not punkt.eilgang:
        von.append((vorher.a, vorher.r, vorher.phi))
        nach.append((punkt.a, punkt.r, punkt.phi))
stange_vorn.fahre_stuecke(von, nach, 3.0)
winkel = np.degrees(stange_vorn.phi)
winkel = np.where(winkel > 180, winkel - 360, winkel)
eben = np.where(np.abs(winkel) < 89, 8.0 / np.cos(np.radians(np.clip(winkel, -89, 89))), 10.0)
welle_r = np.where(
    ((stange_vorn.a >= -20.0) & (stange_vorn.a <= 0.0))[:, None], np.minimum(eben, 10.0), 10.0
)
welle_r = np.where((stange_vorn.a <= 0.0)[:, None], welle_r, 0.0)
ueber_vorn = float((stange_vorn.r - welle_r).min())
pruefe(ueber_vorn >= 0.3 - vh.TOLERANZ - 0.02, f"über der Welle nur {ueber_vorn:.3f} mm")
weg_vorn = stange_vorn.r[np.ix_(stange_vorn.a > 0.0, np.abs(winkel) <= 20)]
print(
    ascii(
        f"Abflachung vorn: {vorn_bahn.lagen} Lagen, {von_vorn}-mal von vorn, "
        f"über der Welle mindestens {ueber_vorn:.2f} mm, vor ihr bis {float(weg_vorn.min()):.2f}"
    )
)

# --- Schaft und Halter nicht ins Teil (Schruppwerte.oben, P-2026-10-12-170) ----------------------
# Manuels Ring (2026-10-12): durch die Schlitze 52 mm tief mit 19 mm Auskragung – der Halter stand
# im Teil. Welle Ø 20 mit einem Schlitz 3 mm breit bis r = 2, Stange Ø 24, Fräser Ø 2: ohne Schaft
# geht die Spitze tief in den Schlitz (unter r 5); mit Schaft Ø 6 ab 4 mm über der Spitze nur so
# tief, dass der Schaft draußen bleibt (über der Welle mit Aufmaß, 4 mm darunter).
schlitz_welle = Part.makeCylinder(10, 40, V(0, 0, -40)).cut(
    Part.makeBox(12, 30, 3, V(2, -15, -21.5))
)
schlitz_netz = vh.vernetze(schlitz_welle)
schlitz_werte = vb.Schruppwerte(
    fraeser_radius=1.0, stange_radius=12.0, zustellung=2.0, steigung=1.5, aufmass=0.3,
    a_stange_vorne=1.0, a_futter=-60.0,
)  # fmt: skip
for oben, soll in (((), (None, 5.0)), (((3.0, 4.0),), (10.0 - 4.0, None))):
    b = vb.schruppen(schlitz_netz, C_LAENGS, C_RADIAL, replace(schlitz_werte, oben=oben))
    im_schlitz = [p.r for p in schnitte(b) if -21.0 <= p.a <= -19.0]
    tiefste = min(im_schlitz) if im_schlitz else math.inf
    if soll[0] is not None:
        pruefe(tiefste >= soll[0], f"mit Schaft im Schlitz bis r {tiefste:.2f}")
    else:
        pruefe(tiefste <= soll[1], f"ohne Schaft im Schlitz nur bis r {tiefste:.2f}")
    print(ascii(f"Schlitz, oben {oben}: im Schlitz bis r {tiefste:.2f}, {b.lagen} Lagen"))
    # Der Anstoß (P-2026-10-16-33): Ohne Schaft keiner; mit ihm hält er die Spitze im Schlitz
    # höher – heraus 4; die Schneide käme bis r 2,3 (Schlitz bis r 2, Aufmaß 0,3), der Schaft hält
    # sie bei 10,3 − 4 = 6,3: mindestens 8, dort längs (a −20).
    if not oben:
        pruefe(b.anstoss == (), f"Anstoß ohne Schaft: {b.anstoss}")
    else:
        pruefe(
            len(b.anstoss) == 4
            and abs(b.anstoss[0] - 4.0) < 1e-9
            and 7.5 < b.anstoss[1] < 8.5
            and b.anstoss[2] <= -20.0 <= b.anstoss[3]
            and b.anstoss[3] - b.anstoss[2] < 3.0,
            f"Anstoß mit Schaft: {b.anstoss}",
        )

# --- Sektoren als Zeilen mit Y, C steht (W-026, P-2026-10-17-48) --------------------------------
# Die Welle Ø 20 mit einem Schlitz 4 mm breit, 6 mm lang, bis 2 mm vor die Achse, in einer Stange
# Ø 28, mit Querachse und „nur nötig“: Ab der zweiten Lage steht nur noch im Schlitz etwas (ein
# Sektor unter 120°) – die Lage fährt Zeilen mit Y bei stehender Rundachse (die Werkzeugachse
# parallel zum Strahl auf die Schlitzmitte), im Vorschub ändert sich der Winkel dort nicht, der
# Versatz quer schon. Nie unter die Hüllfläche des Fräsers in dieser Stellung. Reicht Y nur
# 1,2 mm, teilt sich der Schlitz: mehr Stellungen der Rundachse.
from camaddon import fraeserform as ff  # noqa: E402

y_welle = Part.makeCylinder(10, 40, V(0, 0, -40)).cut(Part.makeBox(12, 4, 6, V(2, -2, -23)))
y_netz = vh.vernetze(y_welle)
y_werte = replace(
    schlitz_werte,
    stange_radius=14.0,
    form=ff.scheibe(1.0),
    querachse=True,
    nur_noetig=True,
    sektoren_y=True,
)
y_bahn = vb.schruppen(y_netz, C_LAENGS, C_RADIAL, y_werte)


def stehende_laeufe(bahn):
    """Die Läufe im Vorschub mit stehender Rundachse und Versatz quer (die Zeilen mit Y)."""
    laeufe, lauf = [], []
    for p in bahn.punkte + [vb.Punkt(True, 0.0, 0.0, 0.0)]:
        if p.eilgang:
            if len(lauf) > 1:
                laeufe.append(lauf)
            lauf = []
        else:
            lauf.append(p)
    return [
        lf
        for lf in laeufe
        if max(abs(p.phi - lf[0].phi) for p in lf) < 1e-9 and max(abs(p.q) for p in lf) > 0.1
    ]


y_sektor = stehende_laeufe(y_bahn)
pruefe(len(y_sektor) >= 2, f"Sektorzeilen mit Y: {len(y_sektor)} Läufe mit stehendem C")
y_zeilen = sum(len({round(p.q, 3) for p in lf}) for lf in y_sektor)
pruefe(y_zeilen >= 4, f"Sektorzeilen mit Y: {y_zeilen} Zeilen")
y_punkte = [p for lf in y_sektor for p in lf if -22.5 <= p.a <= -17.5]
if y_punkte:
    y_huelle = vh.je_stellung(
        y_netz,
        C_LAENGS,
        C_RADIAL,
        ff.scheibe(1.0),
        np.radians([p.phi % 360.0 for p in y_punkte]),
        np.array([p.q for p in y_punkte]),
        np.array([p.a for p in y_punkte]),
    )
    y_tief = float(np.max(y_huelle + 0.3 - np.array([p.r for p in y_punkte])))
    pruefe(y_tief < 0.02, f"Sektorzeilen mit Y: bis {y_tief:.3f} mm ins Aufmaß")
    pruefe(
        min(p.r for p in y_punkte) < 5.0,
        f"Sektorzeilen mit Y: im Schlitz nur bis r {min(p.r for p in y_punkte):.2f}",
    )
y_eng = vb.schruppen(y_netz, C_LAENGS, C_RADIAL, replace(y_werte, y_weg=1.2))
stellungen = {round(lf[0].phi % 360.0, 3) for lf in stehende_laeufe(y_eng)}
stellungen_weit = {round(lf[0].phi % 360.0, 3) for lf in y_sektor}
pruefe(
    len(stellungen) > len(stellungen_weit),
    f"Y bis 1,2 mm: {len(stellungen)} Stellungen, unbegrenzt {len(stellungen_weit)}",
)
print(
    ascii(
        f"Sektorzeilen mit Y: {len(y_sektor)} Läufe, {y_zeilen} Zeilen, {y_bahn.lagen} Lagen; "
        f"Y bis 1,2 mm: {len(stellungen)} statt {len(stellungen_weit)} Stellungen"
    )
)


# Gegenleser zu P-48 (P-2026-10-18-59): zwischen den Punkten der Y-Zeilen nachgemessen, alle
# 0,1 mm – der Schritt quer zwischen zwei verschieden hoch endenden Zeilen schnitt an einem schrägen
# Schlitzende bis 0,62 mm ins Teil; und an einer Gabel mit durchgehendem Schlitz zählte der Schaft
# nicht, wo die Schneide durch den Schlitz fiel (0,07 mm ins Teil).
def y_zwischen(bahn, netz, form, ab=0.0, mindestens=0.0):
    """Wie weit die Spitze (mit `ab`: die Stufe so weit darüber) zwischen den Punkten der Läufe mit
    stehendem C unter der Hüllfläche von `form` plus `mindestens` liegt (positiv: zu tief)."""
    tiefste = -math.inf
    for p0, p1 in zip(bahn.punkte, bahn.punkte[1:], strict=False):
        if p0.eilgang or p1.eilgang or abs(p1.phi - p0.phi) > 1e-9:
            continue
        n = max(2, int(math.ceil(max(abs(p1.q - p0.q), abs(p1.a - p0.a)) / 0.1)) + 1)
        t = np.linspace(0.0, 1.0, n)
        a_t, q_t = p0.a + t * (p1.a - p0.a), p0.q + t * (p1.q - p0.q)
        x_t = p0.r + t * (p1.r - p0.r)
        h = vh.je_stellung(
            netz, C_LAENGS, C_RADIAL, form, np.full(n, math.radians(p0.phi % 360.0)), q_t, a_t
        )
        drin = np.isfinite(h)
        if drin.any():
            tiefste = max(tiefste, float(np.max(h[drin] + mindestens - (x_t[drin] + ab))))
    return tiefste


schraeg_teil = Part.makeCylinder(10, 40, V(0, 0, -40))
schnitt = Part.Face(
    Part.makePolygon([V(5, -11, 1), V(11, -11, 1), V(11, -11, -12), V(5, -11, -20), V(5, -11, 1)])
).extrude(V(0, 22, 0))
keil = Part.makeCylinder(12, 50, V(0, 0, -45), V(0, 0, 1), 80)
keil.rotate(V(0, 0, 0), V(0, 0, 1), -40)
schraeg_netz = vh.vernetze(schraeg_teil.cut(schnitt.common(keil)).removeSplitter())
schraeg_werte = vb.Schruppwerte(
    fraeser_radius=1.5, stange_radius=12.0, zustellung=2.0, steigung=2.5, aufmass=0.3,
    a_stange_vorne=1.0, a_futter=-60.0, form=ff.scheibe(1.5), querachse=True, nur_noetig=True,
    sektoren_y=True,
)  # fmt: skip
schraeg_bahn = vb.schruppen(schraeg_netz, C_LAENGS, C_RADIAL, schraeg_werte)
tief_schraeg = y_zwischen(schraeg_bahn, schraeg_netz, ff.scheibe(1.5), mindestens=0.3)
pruefe(
    tief_schraeg < 0.02, f"schräges Schlitzende: zwischen den Punkten {tief_schraeg:.3f} zu tief"
)
gabel = Part.makeCylinder(10, 40, V(0, 0, -40)).cut(Part.makeBox(22, 6, 21, V(-11, -3, -20)))
gabel_netz = vh.vernetze(gabel.removeSplitter())
gabel_werte = replace(
    schraeg_werte, fraeser_radius=1.0, steigung=1.5, form=ff.scheibe(1.0), oben=((4.0, 3.0),)
)
gabel_bahn = vb.schruppen(gabel_netz, C_LAENGS, C_RADIAL, gabel_werte)
tief_schaft = y_zwischen(gabel_bahn, gabel_netz, ff.scheibe(4.0), ab=3.0)
pruefe(tief_schaft < 0.02, f"Gabel: der Schaft {tief_schaft:.3f} mm ins Teil")
print(
    ascii(
        f"Y-Zeilen zwischen den Punkten: schraeg {tief_schraeg:.3f}, Schaft Gabel {tief_schaft:.3f}"
    )
)

# --- Schruppen mit der Querachse (V5e, P-2026-10-03-23) -----------------------------------
# D-Profil: Welle Ø 40 mit einer Abflachung bei x = 6, Stange Ø 50, Schaftfräser Ø 12, ap 5,
# 4 mm je Umdrehung, Aufmaß 0,3. Je Lage folgt die Spirale der Fläche: Die Werkzeugachse steht
# auf der Normalen, auf der Abflachung hält die Rundachse (ψ = 0) und die Querachse fährt. Nie
# ins Aufmaß – geprüft mit der genauen Hüllfläche des Fräsers in jeder Stellung, auch zwischen
# den Punkten; je Lage höchstens die Zustellung unter die Stange (lagen_grenze); in der letzten
# Lage liegt die Stirn auf der Abflachung bei 6 + Aufmaß.
from camaddon import vierachs_quer as vq  # noqa: E402

d_teil = Part.makeCylinder(20, 60, V(0, 0, -60)).cut(Part.makeBox(40, 60, 80, V(6, -30, -70)))
d_netz = vh.vernetze(d_teil.removeSplitter())
d_werte = vb.Schruppwerte(
    6.0, 25.0, 5.0, 4.0, 0.3, 1.0, -80.0, form=ff.scheibe(6.0), querachse=True
)
d_bahn = vb.schruppen(d_netz, C_LAENGS, C_RADIAL, d_werte)
d_rund = vb.schruppen(d_netz, C_LAENGS, C_RADIAL, replace(d_werte, querachse=False))
stellen = []
for p0, p1 in zip(d_bahn.punkte, d_bahn.punkte[1:], strict=False):
    if p0.eilgang or p1.eilgang:
        continue
    n = max(1, int(math.ceil(max(abs(p1.phi - p0.phi) / 0.2, abs(p1.q - p0.q) / 0.2))))
    tt = np.linspace(0.0, 1.0, n + 1)[1:]
    stellen.append(
        np.column_stack(
            [
                p0.a + tt * (p1.a - p0.a),
                p0.r + tt * (p1.r - p0.r),
                p0.phi + tt * (p1.phi - p0.phi),
                p0.q + tt * (p1.q - p0.q),
            ]
        )
    )
stellen = np.vstack(stellen)
stellen = stellen[(stellen[:, 0] > -59.0) & (stellen[:, 0] < -1.0)]
huelle_d = vh.je_stellung(
    d_netz,
    C_LAENGS,
    C_RADIAL,
    ff.scheibe(6.0),
    np.radians(np.round(np.mod(stellen[:, 2], 360.0), 3)),
    stellen[:, 3],
    stellen[:, 0],
)
ueber = stellen[:, 1] - huelle_d
pruefe(
    float(np.nanmin(ueber)) >= 0.3 - 0.01,
    f"Querachse: ins Aufmaß – Spitze nur {float(np.nanmin(ueber)):.3f} über der Fläche",
)
pruefe(d_bahn.lagen >= d_rund.lagen, f"Querachse: {d_bahn.lagen} Lagen, rundum {d_rund.lagen}")
eben = [
    p
    for p in d_bahn.punkte
    if not p.eilgang and -59.0 < p.a < -1.0 and min(p.phi % 360.0, 360.0 - p.phi % 360.0) < 1e-6
]
tief_eben = [p for p in eben if abs(p.r - 6.3) < 0.03]
pruefe(
    len(tief_eben) > 20
    and max(p.q for p in tief_eben) > 8.0
    and min(p.q for p in tief_eben) < -8.0,
    f"Querachse: auf der Abflachung {len(eben)} Punkte, davon auf 6,3: {len(tief_eben)}",
)
grenze_1 = vq.lagen_grenze(25.0, np.array([0.0, 10.0, 40.0]), 6.0, 5.0)
pruefe(
    abs(grenze_1[0] - 20.0) < 1e-9
    and abs(grenze_1[1] - (math.sqrt(625.0 - 16.0) - 5.0)) < 1e-9
    and grenze_1[2] == -math.inf,
    f"lagen_grenze: {grenze_1}",
)
print(ascii(f"Schruppen mit Querachse: {d_bahn.lagen} Lagen, {len(d_bahn.punkte)} Punkte"))
# Auf der glatten Welle fasst auch die Spirale mit der Querachse die letzte Lage zu Sätzen je 90°
# zusammen (das Spiel wie rundum), ohne unter das Aufmaß zu kommen (P-2026-10-09-02).
quer_welle = vb.schruppen(welle, C_LAENGS, C_RADIAL, replace(WERTE, querachse=True))
quer_letzte = [p for p in schnitte(quer_welle) if p.r < 32 and -100 + R <= p.a <= -R]
quer_schritte = sorted(
    abs(b.phi - a.phi) for a, b in zip(quer_letzte, quer_letzte[1:], strict=False)
)
pruefe(
    quer_schritte and quer_schritte[len(quer_schritte) // 2] >= 89.0,
    f"Querachse, letzte Lage: mittlerer Schritt {quer_schritte[len(quer_schritte) // 2]}°",
)
pruefe(
    min(p.r for p in quer_letzte) >= 30.3 - 1e-6,
    f"Querachse: zu tief {min(p.r for p in quer_letzte)}",
)

# Sektoren (Auftrag 1, 2026-10-17; Manuel am Ring: „warum fährt der da in der luft ???“): Manuels
# Ring (beispiele/ring_4achs_planbearbeitung – drei Segmente mit Schlitzen bis zur Bohrung), in der
# Stange Ø 70 (z −78,5 … 9, das Teil z 0 … 8), T4 Ø 4, ap 3, ae 1, „Folgelagen nur, wo nötig“. Ab
# Lage 2 steht nur noch in den drei Schlitzen etwas: Zeilen dort statt der Spirale rundum – ein
# Siebtel des Wegs (100 → 15 km), im Voxel nachgefahren nirgends ins Teil, und nicht mehr als
# 0,5 cm³ weniger weggenommen (Späne an den Schlitzwänden, so breit wie ein Winkelschritt).
from camaddon import vierachs_operation as vo  # noqa: E402
from camaddon import voxelstange as vx  # noqa: E402

ring_doc = FreeCAD.openDocument(
    os.path.join(ADDON, "beispiele", "ring_4achs_planbearbeitung.FCStd"), hidden=True
)
ring = ring_doc.getObject("Body").Shape
ring_laengs, ring_radial = V(0, 0, 1), V(1, 0, 0)
ring_werte = vb.Schruppwerte(
    fraeser_radius=2.0, stange_radius=35.0, zustellung=3.0, steigung=1.0, aufmass=0.3,
    a_stange_vorne=9.0, a_futter=-48.5, waende=vo.waende(ring, ring_laengs),
    form=ff.scheibe(2.0), stetig=True, nur_noetig=True,
)  # fmt: skip
ring_netz = vh.vernetze(ring)
ring_bahnen = {}
for name, ab in (("spirale", 0.0), ("sektoren", vb.SEKTOREN_AB)):
    sektoren_ab = vb.SEKTOREN_AB
    vb.SEKTOREN_AB = ab
    try:
        ring_bahnen[name] = vb.schruppen(ring_netz, ring_laengs, ring_radial, ring_werte)
    finally:
        vb.SEKTOREN_AB = sektoren_ab
ring_weg = {
    name: sum(
        math.hypot(math.hypot(n.a - p.a, n.r - p.r), (p.r + n.r) / 2 * math.radians(n.phi - p.phi))
        for p, n in zip(b.punkte, b.punkte[1:], strict=False)
        if not n.eilgang
    )
    for name, b in ring_bahnen.items()
}
print(ascii(f"Ring: Spirale {ring_weg['spirale']:.0f} mm, Sektoren {ring_weg['sektoren']:.0f} mm"))
pruefe(
    ring_weg["sektoren"] < 0.25 * ring_weg["spirale"],
    f"Ring: Sektoren {ring_weg['sektoren']:.0f} mm gegen Spirale {ring_weg['spirale']:.0f} mm",
)
ring_stangen = {}
for name, b in ring_bahnen.items():
    st = vx.Voxelstange(35.0, -8.5, 9.0, h=0.5)
    st.fahre(b.punkte, 2.0, False, verteilt=False)
    ring_stangen[name] = st
ring_fertig = ring_stangen["spirale"].teil(ring, ring_laengs, ring_radial)
for name, st in ring_stangen.items():
    pruefe(bool(st.material[ring_fertig].all()), f"Ring, {name}: ins Teil")
ring_mehr = (~ring_stangen["spirale"].material) & ring_stangen["sektoren"].material
ring_mehr_mm3 = float(ring_mehr.sum()) * 0.5**3
print(ascii(f"Ring: die Spirale nahm {ring_mehr_mm3:.0f} mm³ mehr"))
pruefe(ring_mehr_mm3 < 600.0, f"Ring: Sektoren lassen {ring_mehr_mm3:.0f} mm³ mehr stehen")
# Der volle Ring vor dem Teil verband die drei Schlitze zu einem Stück: Der Fräser hob in jeder Zeile
# ab und drehte zum nächsten Schlitz (452-mal). Jetzt Schlitz für Schlitz.
ring_heraus = {
    name: sum(n.eilgang and not v.eilgang for v, n in zip(b.punkte, b.punkte[1:], strict=False))
    for name, b in ring_bahnen.items()
}
print(ascii(f"Ring: {ring_heraus} mal heraus"))
pruefe(ring_heraus["sektoren"] < 200, f"Ring: {ring_heraus['sektoren']}-mal heraus")
FreeCAD.closeDocument(ring_doc.Name)

# --- Zeilen, die sich verzweigen (_fahrten_verzweigt) -------------------------------------------
# Gestellte Bereiche, 20 Zeilen, 1°: je Sektor eine Fahrt, auch wenn eine Zeile sie verbindet – ganz
# herum oder fast (250°). Jede Zelle wird gefräst, und nie steht davor noch eine Zeile, in die der
# Fräser schneiden könnte.
zeilen_v = -4.0 * np.arange(20)
nah_v = vb._nah(zeilen_v, 5.0, np.array([20.0]), 1.0)


def zu_frueh(drin, fahrten, nah):
    """Wie viele Zellen gefräst werden, während in Reichweite davor noch eine steht."""
    n = drin.shape[1]
    steht, anzahl = drin.copy(), 0
    for fahrt in fahrten:
        for art, m, js in fahrt:
            for j in np.atleast_1d(js) % n if art == "zeile" else ():
                pruefe(bool(drin[m, j]), f"Zeile {m}, {j}°: außerhalb des Bereichs")
                if steht[m, j]:
                    neben = (j + np.arange(-nah[1], nah[1] + 1)) % n
                    anzahl += bool(steht[min(nah[0][m], max(m - 1, 0)) : m, neben].any())
                    steht[m, j] = False
    pruefe(not steht.any(), f"{int(steht.sum())} Zellen nicht gefräst")
    return anzahl


for name, sektoren, volle, grad, soll in (
    ("ohne Ring", 3, (), 360, 3),
    ("Ring vorn", 3, (0,), 360, 3),
    ("fast ein Ring vorn", 3, (0,), 250, 3),
    ("Ring hinten", 3, (19,), 360, 3),
    ("Ring in der Mitte", 3, (10,), 360, 5),
    ("eine Nut, Ring vorn", 1, (0,), 360, 1),
):
    drin_v = np.zeros((20, 360), dtype=bool)
    for k in range(sektoren):
        drin_v[:, 120 * k : 120 * k + 40] = True
    for m in volle:
        drin_v[m] = np.arange(360) < grad
    zeilenweise = vb._fahrten(drin_v, 1)
    fahrten_v = vb._fahrten(drin_v, 1, nah_v)
    print(ascii(f"{name}: {len(zeilenweise)} -> {len(fahrten_v)} Fahrten"))
    pruefe(len(fahrten_v) == soll, f"{name}: {len(fahrten_v)} Fahrten statt {soll}")
    pruefe(zu_frueh(drin_v, fahrten_v, nah_v) == 0, f"{name}: eine Zeile vor ihrer Vorgängerin")
# Liegen die Sektoren so nah beieinander, dass der Fräser vom einen in den anderen reicht, bleibt
# es bei der Reihe der Zeilen – und nie kommen mehr Fahrten heraus.
zufall = np.random.default_rng(1)
for _ in range(60):
    drin_v = np.zeros((14, 120), dtype=bool)
    for _stueck in range(zufall.integers(2, 9)):
        m, laenge, j = zufall.integers(0, 14), zufall.integers(1, 12), zufall.integers(0, 120)
        breit = zufall.integers(1, 121 if zufall.random() < 0.2 else 40)
        drin_v[np.ix_(range(m, min(14, m + laenge)), (j + np.arange(breit)) % 120)] = True
    nah_z = (nah_v[0][:14], int(zufall.integers(0, 15)))
    zeilenweise, fahrten_v = vb._fahrten(drin_v, 1), vb._fahrten(drin_v, 1, nah_z)
    pruefe(len(fahrten_v) <= len(zeilenweise), "verzweigt: mehr Fahrten als Zeile für Zeile")
    pruefe(
        zu_frueh(drin_v, fahrten_v, nah_z) <= zu_frueh(drin_v, zeilenweise, nah_z),
        "verzweigt: mehr Material vor dem Fräser als Zeile für Zeile",
    )

# --- Kein seitlicher Schritt in einen Span über mehrere Lagen (_vor_hohem_abheben) ----------------
# Zwei ungleiche Nuten hinter einem Zapfen: Die letzte Zeile hinten reicht etwas weiter als die Spirale
# der Lagen davor – an der Nutwand stand dort noch ein schmaler Span, 12,8 mm über der Spitze bei 3 mm
# Zustellung, und der Fräser fuhr auf voller Tiefe seitlich hinein. Jetzt hebt er davor ab.
nut_teil = Part.makeCylinder(30, 8, V(0, 0, -46))
nut_teil = nut_teil.fuse(Part.makeCylinder(12.64, 34, V(0, 0, -38)))
nut_teil = nut_teil.fuse(Part.makeCylinder(12.16, 4, V(0, 0, -4)))
for von, bis in ((81.04, 93.96), (122.3, 268.15)):
    steg = Part.makeCylinder(30, 34, V(0, 0, -38), V(0, 0, 1), bis - von)
    nut_teil = nut_teil.fuse(steg.rotated(V(0, 0, 0), V(0, 0, 1), von))
nut_werte = vb.Schruppwerte(
    fraeser_radius=3.0, stange_radius=32.0, zustellung=3.0, steigung=1.2, aufmass=0.3,
    a_stange_vorne=1.0, a_futter=-80.0, form=ff.scheibe(3.0), stetig=True, nur_noetig=True,
)  # fmt: skip
nut_bahn = vb.schruppen(vh.vernetze(nut_teil), ring_laengs, ring_radial, nut_werte)


def hoechster_span(bahn, w, a_von, a_bis, h=0.5):
    """So hoch über der Spitze (mm) steht das Material höchstens, das der Fräser auf einem Schritt
    längs im Vorschub trifft – und wie viele Voxel er im Eilgang trifft."""
    stange = vx.Voxelstange(w.stange_radius, a_von, a_bis, h=h)
    hoch, im_eilgang = 0.0, 0
    for p, q in zip(bahn.punkte, bahn.punkte[1:], strict=False):
        dphi = math.radians(q.phi - p.phi)
        laengs = not q.eilgang and not q.eintauchen and dphi == 0 and abs(q.r - p.r) < 0.6
        vorher = stange.material.copy() if laengs else None
        weg = math.hypot(q.a - p.a, q.r - p.r) + abs(dphi) * max(abs(p.r), abs(q.r))
        n = max(1, math.ceil(weg))
        treffer = 0
        for t in np.arange(1, n + 1) / n:
            stelle = p.a + t * (q.a - p.a), p.r + t * (q.r - p.r), math.radians(p.phi) + t * dphi
            treffer += stange._stellung(*stelle, 0.0, w.fraeser_radius, False)
        if q.eilgang:
            im_eilgang += treffer
        elif laengs and treffer:
            _i, j, k = np.nonzero(vorher & ~stange.material)
            psi = math.radians(q.phi)
            ueber = stange.yc[j] * math.cos(psi) + stange.yc[k] * math.sin(psi) - min(p.r, q.r)
            hoch = max(hoch, float(ueber.max()))
    return hoch, im_eilgang


span, nut_eilgang = hoechster_span(nut_bahn, nut_werte, -50.0, 1.0)
nut_heraus = sum(
    n.eilgang and not v.eilgang for v, n in zip(nut_bahn.punkte, nut_bahn.punkte[1:], strict=False)
)
print(ascii(f"Zwei Nuten: Span bis {span:.1f} mm ueber der Spitze, {nut_heraus}-mal heraus"))
pruefe(span <= nut_werte.zustellung + 1.0, f"Zwei Nuten: seitlich in einen Span von {span:.1f} mm")
pruefe(nut_eilgang == 0, f"Zwei Nuten: {nut_eilgang} Voxel im Eilgang")
pruefe(nut_heraus < 40, f"Zwei Nuten: {nut_heraus}-mal heraus")

if fehler:
    raise AssertionError("\n".join(fehler))
print()

# _stetig (P-2026-10-11-37): ψ läuft nie zurück, liegt zwischen Normale und radial (φ + Neigung),
# folgt der Normalen, wo sie vorwärts läuft; geht es nicht, bleibt ψ stehen.
_phi = np.arange(0.0, 50.0, 1.0)
_psi = _phi + 8.0 * np.sin(_phi / 3.0)  # die Normale pendelt um den Strahl, läuft auch zurück
for _richtung in (1.0, -1.0):
    _st = vb._stetig(_richtung * _psi, _richtung * _phi, 0.0)
    _d = np.diff(_st) * _richtung
    assert _d.min() > -1e-9, f"_stetig läuft zurück ({_richtung})"
    _lo = np.minimum(_richtung * _psi, _richtung * _phi) - 1e-9
    _hi = np.maximum(_richtung * _psi, _richtung * _phi) + 1e-9
    _gehalten = np.concatenate([[False], np.abs(np.diff(_st)) < 1e-12])
    assert (((_st >= _lo) & (_st <= _hi)) | _gehalten).all(), f"_stetig außerhalb ({_richtung})"
_vorwaerts = np.arange(10.0) * 2.0
assert np.allclose(
    vb._stetig(_vorwaerts + 1.0, _vorwaerts, 0.0), _vorwaerts + 1.0
), "_stetig ändert"

print("OK", os.path.basename(__file__))
