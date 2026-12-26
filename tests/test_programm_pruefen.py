# SPDX-License-Identifier: LGPL-2.1-or-later
# Das Programm nachlesen wie die Steuerung (programm_pruefen, P-2026-10-04-53): Absichtlich
# kaputte Sätze findet es alle – ohne Werkzeuglänge (nach dem Wechsel bis G43; an Siemens nach
# D0 bis D1), Vorschub bei stehender Spindel, ohne F oder mit F0, ein Kreis, dessen Mitte vom
# Anfang und Ende verschieden weit liegt (auch in G18), derselbe Satz zweimal, kein M30. Was der
# Postprozessor für eine Tasche an jeder Steuerung und für eine Welle an der Drehmaschine
# schreibt, liest sich sauber; an der LinuxCNC-Drehmaschine mit G43 im ersten Fahrsatz, an Fanuc
# und Haas ohne G90 (dort der Längsdrehzyklus) und G49 im Kopf. Eine Kreistasche an der Stirnseite
# der Drehmaschine ohne TRANSMIT: kein Bogen unter G18, die Geraden liegen auf der Bahn des Jobs, und
# kein Vollkreis geht verloren, der bei −X beginnt.
# Ausführen: freecadcmd tests/test_programm_pruefen.py

import dataclasses
import math
import os
import sys

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import Path

from camaddon import postprozessor as pp
from camaddon import programm_pruefen as prp
from camaddon import sprache
from camaddon import stirnseite as st

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


def arten(text, **werte):
    return [(b.art, b.zeile) for b in prp.pruefe(text, **werte).befunde]


sprache.setze_sprache("de")
C = Path.Command

# --- Kaputte Sätze ----------------------------------------------------------------------------
kaputt = "\n".join(
    [
        "%",
        "G17 G21 G90",
        "T1 M6",
        "G0 X0 Y0 Z5",  # 4: ohne Länge
        "G43 H1",
        "G1 Z-1 F100",  # 6: Spindel steht
        "M3 S1000",
        "G2 X10 Y0 I5 J0",
        "G2 X20 Y1 I5 J0",  # 9: Radius 5 / 5,099
        "G1 X30 F0",  # 10: F0
        "G1 X30 F0",  # 11: F0 und doppelt
        "%",
    ]
)
pruefe(
    arten(kaputt)
    == [
        ("laenge", 4),
        ("spindel", 6),
        ("kreis", 9),
        ("vorschub", 10),
        ("vorschub", 11),
        ("doppelt", 11),
        ("ende", 0),
    ],
    f"kaputt: {arten(kaputt)}",
)
# Mit der Länge im Satz (G0 G43 H1 Z5) und M30 ist es sauber; X und Y oben ohne Länge auch.
sauber = "\n".join(
    [
        "%",
        "(Kommentar mit X10 und Z-5)",
        "N10 G17 G21 G49",
        "T1 M6",
        "G0 X10 Y10",
        "G0 G43 H1 Z5",
        "M3 S1000",
        "G1 Z-1 F100",
        "G3 X20 Y10 I5 J0",
        "G53 G0 Z0",
        "M5",
        "M30",
    ]
)
pruefe(arten(sauber) == [], f"sauber: {arten(sauber)}")
# Siemens: der Wechsel bringt D1; SUPA D0 schaltet ab, D1 wieder an; Kommentare mit „;“.
siemens = "\n".join(
    [
        "; X1 Z-9 Kommentar",
        "T1 M6",
        "M3 S1000",
        "G0 X0 Y0 Z5",
        "G1 Z-1 F100",
        "G0 SUPA D0 Z300",
        "G0 X10 Y10",
        "G0 Z5",  # 8: nach D0 ohne Länge
        "G0 D1 Z5",
        "M30",
    ]
)
pruefe(arten(siemens, siemens=True) == [("laenge", 8)], f"Siemens: {arten(siemens, siemens=True)}")
# Ein Kreis in G18 (Z, X; I, K): Mitte bei Z 5, X 0 – vom Anfang 5, vom Ende 5.
g18 = "%\nG18\nM3 S100\nG1 X0 Z0 F50\nG2 X0 Z10 I0 K5\nG2 X1 Z20 I0 K5\nM30"
pruefe(arten(g18) == [("kreis", 6)], f"G18: {arten(g18)}")
# An der Drehmaschine: ein Kreis in X/Y unter G18 – auch der, dessen Radien in Z/X zufällig stimmen
# (J 0; er liefe in Z ins Teil). In G17 zählt X im Durchmesser, I im Radius: 2 x r 10 ohne Befund.
stirn_kreis = "%\nEBENE\nM3 S1\nG0 X20 Y0 Z-2\nG3 X-20 Y0 Z-2 I-10 F50\nG3 X20 Y0 I10 J0\nM30"
wie_dreh = {"drehmaschine": True, "laenge_mit_wechsel": True, "x_durchmesser": True}
for ebene, soll in (("G18", [("ebene", 5), ("ebene", 6)]), ("G17", [])):
    ist = arten(stirn_kreis.replace("EBENE", ebene), **wie_dreh)
    pruefe(ist == soll, f"Kreis an der Stirn in {ebene}: {ist}")
# Wie X zählt, sagt auch das Programm: DIAMOF/DIAMON, G8/G7. X-10 im Radius, davor im Durchmesser.
for radius, durchmesser in (("DIAMOF", "DIAMON"), ("G8", "G7")):
    text = f"G17\nM3 S1\n{durchmesser}\nG0 X20 Y0 Z0\n{radius}\nG3 X-10 Y0 I-10 J0 F9\n{durchmesser}\nG3 X20 Y0 I10 J0\nM30"
    ist = arten(text, drehmaschine=True, laenge_mit_wechsel=True)
    pruefe(ist == [], f"{radius}/{durchmesser}: {ist}")
# Der Drehkreis in Z/X bleibt gut: X 20 -> 30 im Durchmesser, Mitte I 5, K 0.
drehkreis = "G18\nM3 S1\nG0 X20 Z0\nG2 X30 Z-5 I5 K0 F9\nM30"
pruefe(arten(drehkreis, **wie_dreh) == [], f"Drehkreis: {arten(drehkreis, **wie_dreh)}")
# In G93 gehört F in jeden Satz im Vorschub.
g93 = "%\nM3 S100\nG93\nG1 X1 F2\nG1 X2\nG94\nG1 X3\nG1 X4 F100\nM30"
pruefe(arten(g93) == [("vorschub", 5), ("vorschub", 7)], f"G93: {arten(g93)}")
# Fanuc, Mazak, Haas: F mit höchstens acht Ziffern, auch hinter dem Punkt gezählt – und nur dort.
lang = "%\nM3 S100\nG93\nG1 X1 F1736.36364\nG1 X2 F1736.3636\nG1 X3 F100000.00\nG94\nG1 X4 F12000.000\nM30"
pruefe(
    arten(lang, f_ziffern=8) == [("ziffern", 4), ("ziffern", 6)], f"F: {arten(lang, f_ziffern=8)}"
)
pruefe(arten(lang) == [], f"F ohne Grenze: {arten(lang)}")
# Ohne G43 an einer Steuerung, die die Länge mit dem Wechsel nimmt: nichts.
pruefe(arten("T1 M6\nM3 S1\nG0 Z5\nM30", laenge_mit_wechsel=True) == [], "mit dem Wechsel")

# --- Was der Postprozessor schreibt ---------------------------------------------------------
tasche = pp.Abschnitt(
    "Tasche",
    3,
    2000.0,
    False,
    "Flood",
    [
        C("G0", {"X": 10.0, "Y": 5.0}),
        C("G0", {"Z": 5.0}),
        C("G1", {"Z": -2.0, "F": 5.0}),
        C("G2", {"X": 20.0, "Y": 5.0, "I": 5.0, "J": 0.0, "F": 10.0}),
        C("G1", {"X": 20.0, "Y": 15.0}),
    ],
    "Fräser Ø 12",
)
zweite = pp.Abschnitt("Zwei", 4, 3000.0, False, "None", list(tasche.befehle), "Fräser Ø 6")
fraese = pp.Maschineninfo("Fräse", wechselpunkt={"Z": 0.0})
for kennung in pp.STEUERUNGEN:
    for aenderung in ({}, {"marken": False}, {"satznummern": True}):
        s = pp.steuerung(kennung, aenderung)
        programm = pp.programm([tasche, zweite], s, fraese, "P")
        befunde, saetze = pp.nachlesen(programm, s, fraese)
        # woodWOP zählt Konturelemente: Eintauchen, Bogen, Gerade je Kontur (P-2026-10-25-52).
        pruefe(
            not befunde and saetze >= (6 if s.dialekt == "mpr" else 10),
            f"{kennung} {aenderung}: {[(b.art, b.satz) for b in befunde]} ({saetze} Sätze)",
        )
# Die Drehmaschine: LinuxCNC schaltet die Korrektur mit G43 im ersten Fahrsatz ein, die
# anderen mit dem Wechsel (T0101, T1 D1).
dreh = pp.Maschineninfo("Drehmaschine", True, True, {"C": "C4"}, {1: "3"})
welle = pp.Abschnitt(
    "Rundum",
    1,
    3000.0,
    False,
    "None",
    [
        C("G0", {"X": 42.0, "Z": 3.0, "C": 0.0}),
        C("G93"),
        C("G1", {"X": 38.0, "Z": 0.0, "C": 90.0, "F": 0.05}),
        C("G94"),
        C("G0", {"X": 42.0}),
    ],
)
for kennung in pp.STEUERUNGEN:
    s = pp.steuerung(kennung)
    if s.dialekt == "klartext":
        continue  # Heidenhain-Klartext gibt es nur für die Fräse (mit Hinweis, test_postprozessor)
    programm = pp.programm([welle], s, dreh, "W")
    befunde, _saetze = pp.nachlesen(programm, s, dreh)
    pruefe(not befunde, f"Drehmaschine {kennung}: {[(b.art, b.satz) for b in befunde]}")
# Eine Kreistasche an der Stirnseite ohne TRANSMIT (zwei Halbkreise mit J 0, einer sinkt; ein
# Viertelkreis): Unter G18 darf kein Bogen stehen – kurze Geraden auf der Bahn des Jobs. Gelesen
# mit X im Durchmesser und C des Teils, am engen Rahmen (Y bis 4) dreht C mit. Das G17
# aus dem Job steht nicht im Programm: G18 aus dem Kopf gilt bis zum Ende.
kreise = [
    C("G0", {"Z": 5.0}),
    C("G0", {"X": 10.0, "Y": 0.0}),
    C("G1", {"X": 10.0, "Y": 0.0, "Z": -2.0, "F": 5.0}),
    C("G3", {"X": -10.0, "Y": 0.0, "Z": -2.0, "I": -10.0, "J": 0.0, "F": 15.0}),
    C("G3", {"X": 10.0, "Y": 0.0, "Z": -4.0, "I": 10.0, "J": 0.0}),
    C("G2", {"X": 15.0, "Y": 5.0, "Z": -4.0, "I": 5.0, "J": 0.0}),
    C("G0", {"Z": 5.0}),
]


def zur_bahn(x, y, z):
    """Abstand von der Bahn: die Halbkreise R 10 (der zweite sinkt) und der Viertelkreis R 5."""
    a = math.atan2(y, x) % (2 * math.pi)
    a = 0.0 if a > 2 * math.pi - 1e-3 else a
    soll_z = [-2.0] if a <= math.pi + 1e-3 else []
    soll_z += [-2.0 - 2.0 * (a - math.pi) / math.pi] if a >= math.pi - 1e-3 else []
    soll_z += [-4.0] if a < 1e-3 else []
    kreis = min((math.hypot(math.hypot(x, y) - 10.0, z - q) for q in soll_z), default=99.0)
    viertel = (
        math.hypot(math.hypot(x - 15.0, y) - 5.0, z + 4.0) if x <= 15.001 and y >= -1e-3 else 99
    )
    return min(kreis, viertel)


for y_weg in (51.0, 4.0):
    for halb in (True, False):
        rahmen = st.Rahmen(-40.0, 200.0, -y_weg, y_weg, (0.0, 0.0), 1, "C")
        stirn_info = pp.Maschineninfo(
            "Drehmaschine", True, halb, {"C": "C"}, {1: "3"}, stirn=rahmen, linear={"X", "Y", "Z"}
        )
        abschnitt = pp.Abschnitt(
            "Kreis", 1, 3000.0, False, "None", kreise, "Fräser", stirn=(st.MIT, 5.0)
        )
        mit_g17 = dataclasses.replace(abschnitt, befehle=[C("G17"), *kreise])
        for kennung in pp.STEUERUNGEN:
            s = pp.steuerung(kennung)
            if s.dialekt != "gcode":
                continue
            p_k = pp.programm([abschnitt, mit_g17], s, stirn_info, "K")
            befunde, _saetze = pp.nachlesen(p_k, s, stirn_info)
            pruefe(not befunde, f"Stirn {kennung}: {[(b.art, b.satz) for b in befunde[:3]]}")
            ab_kopf = p_k.zeilen[next(k for k, z in enumerate(p_k.zeilen) if z == "G18") + 1 :]
            falsch = [z for z in ab_kopf if z.split()[0] in ("G17", "G18", "G19", "G2", "G3")]
            pruefe(not falsch, f"Stirn {kennung}: {falsch[:3]}")
            ort, davor, weit, punkte = {"C": 0.0}, None, 0.0, 0
            for z in ab_kopf:
                if z.split()[0] not in ("G0", "G1") or "G53" in z or "SUPA" in z:
                    continue
                for wort in z.split()[1:]:
                    if wort[0] in "XYZC" and wort[1:2] in "-0123456789":
                        ort[wort[0]] = float(wort[1:]) / (2.0 if wort[0] == "X" and halb else 1.0)
                if not {"X", "Y", "Z"} <= set(ort):
                    continue
                w = -math.radians(ort["C"])  # the frame turns the part by +C (Rahmen.drehsinn 1)
                am_teil = (
                    ort["X"] * math.cos(w) - ort["Y"] * math.sin(w),
                    ort["X"] * math.sin(w) + ort["Y"] * math.cos(w),
                    ort["Z"],
                )
                if z.startswith("G1") and ort["Z"] <= -2.0 and davor and davor[2] <= -2.0:
                    halbwegs = [(a + b) / 2.0 for a, b in zip(davor, am_teil, strict=True)]
                    weit = max(weit, zur_bahn(*am_teil), zur_bahn(*halbwegs))
                    punkte += 1
                davor = am_teil
            pruefe(
                punkte > 200 and weit < 0.004,
                f"Stirn {kennung}, Y {y_weg}: {punkte} Geraden, {weit:.4f} mm neben der Bahn",
            )
# Vollkreise, die bei −X beginnen (dort springt der Winkel von +180° auf −180°): Keiner geht verloren,
# auch wenn Y am Ende um einen Rundungsrest neben dem Anfang liegt. Ohne Y-Achse dreht C mit, und den
# Rest macht die Umrechnung selbst: drei Kreise untereinander um einen Zapfen bleiben auf ihrem Radius,
# bei verlorenem Kreis führe das Werkzeug mit stehendem C quer durch die Drehmitte.
for name in ("G2", "G3"):
    for y_ende in (0.0, 1.2e-15, -1.2e-15):
        punkte = st.bogen_punkte(
            (-20.0, 0.0, -2.0), (-20.0, y_ende, -2.0), (0.0, 0.0), name == "G2"
        )
        weg = sum(math.dist(a, b) for a, b in zip(punkte, punkte[1:], strict=False))
        unten = punkte[len(punkte) // 4][1] * (1.0 if name == "G2" else -1.0)
        pruefe(
            weg > 120.0 and unten > 19.9, f"Vollkreis {name}, Y am Ende {y_ende}: {weg:.1f} mm Weg"
        )
    for radius in (5.0, 12.5, 20.0, 39.5):
        zapfen = [
            C("G0", {"Z": 5.0}),
            C("G0", {"X": -radius, "Y": 0.0}),
            C("G1", {"X": -radius, "Y": 0.0, "Z": -1.0, "F": 5.0}),
            *(
                C(name, {"X": -radius, "Y": 0.0, "Z": z, "I": radius, "J": 0.0, "F": 10.0})
                for z in (-2.0, -3.0, -4.0)
            ),
            C("G0", {"Z": 5.0}),
        ]
        ohne_y = dataclasses.replace(
            stirn_info,
            x_durchmesser=True,
            linear={"X", "Z"},
            stirn=st.Rahmen(-60.0, 200.0, 0.0, 0.0, (0.0, 0.0), 1, "C"),
        )
        abschnitt_z = pp.Abschnitt(
            "Zapfen", 1, 3000.0, False, "None", zapfen, "Fräser", stirn=(st.MIT, 5.0)
        )
        zeilen_z = pp.programm([abschnitt_z], pp.steuerung("siemens"), ohne_y, "Z").zeilen
        ort, naechste, gedreht = {}, 99.0, 0.0
        for z in zeilen_z:
            if z.split()[0] not in ("G0", "G1") or "SUPA" in z:
                continue
            vorher = dict(ort)
            for wort in z.split()[1:]:
                if wort[0] in "XZC" and wort[1:2] in "-0123456789":
                    ort[wort[0]] = float(wort[1:])
            if z.startswith("G1") and vorher.get("Z", 5.0) <= -1.0:
                a, b = vorher["X"] / 2.0, ort["X"] / 2.0
                naechste = min(naechste, 0.0 if a * b <= 0.0 else min(abs(a), abs(b)))
                gedreht += abs(ort["C"] - vorher["C"])
        pruefe(
            radius - 0.01 < naechste < 99.0 and abs(gedreht - 3 * 360.0) < 0.1,
            f"Zapfen {name} r {radius}: {naechste:.3f} mm an der Drehmitte, C dreht {gedreht:.1f}°",
        )
# Steht der Kopf der Drehmaschine auf G17 (selbst eingetragen), bleiben die Bögen und lesen sich gut.
s = pp.steuerung("siemens", {"kopf_drehen": "G17"})
p_17 = pp.programm(
    [abschnitt], s, dataclasses.replace(stirn_info, stirn=st.Rahmen(-40.0, 200.0, -51.0, 51.0)), "K"
)
pruefe(
    sum(z.startswith(("G2 ", "G3 ")) for z in p_17.zeilen) == 3
    and not pp.nachlesen(p_17, s, stirn_info)[0],
    f"G17 im Kopf: {[z for z in p_17.zeilen if z.startswith(('G2 ', 'G3 '))]}",
)
# An Fanuc- und Haas-Drehmaschinen ist G90 der Längsdrehzyklus, G49 gibt es nicht: ein eigener
# Anfang ohne beide (P-2026-10-04-53).
for kennung in ("fanuc", "haas"):
    woerter_k = " ".join(pp.programm([welle], pp.steuerung(kennung), dreh, "W").zeilen).split()
    pruefe(
        "G90" not in woerter_k and "G49" not in woerter_k and "G18" in woerter_k,
        f"{kennung}-Drehmaschine: {woerter_k[:12]}",
    )
# G90 aus der Bahn (FreeCADs Bohren) entfällt dort; G91 bleibt, mit Hinweis.
mit_g90 = pp.Abschnitt("B", 1, 100.0, False, "None", [C("G90"), C("G0", {"X": 40.0, "Z": 2.0})])
p_g90 = pp.programm([mit_g90], pp.steuerung("fanuc"), dreh, "W")
pruefe(not any("G90" in x.split() for x in p_g90.zeilen), f"Fanuc G90: {p_g90.zeilen}")
mit_g91 = pp.Abschnitt("B", 1, 100.0, False, "None", [C("G91"), C("G0", {"Z": -2.0})])
p_g91 = pp.programm([mit_g91], pp.steuerung("haas"), dreh, "W")
pruefe("G91" in p_g91.zeilen and any("G91" in h for h in p_g91.hinweise), f"G91: {p_g91.hinweise}")
# Wie X zu lesen ist, steht im Kopf – passend zur Maschine (P-2026-10-04-57).
for kennung, durchmesser, radius in (("linuxcnc", "G7", "G8"), ("siemens", "DIAMON", "DIAMOF")):
    z_d = pp.programm([welle], pp.steuerung(kennung), dreh, "W").zeilen
    dreh_r = pp.Maschineninfo("Drehmaschine", True, False, {"C": "C4"}, {1: "3"})
    z_r = pp.programm([welle], pp.steuerung(kennung), dreh_r, "W").zeilen
    pruefe(
        durchmesser in z_d and radius not in z_d and radius in z_r and durchmesser not in z_r,
        f"{kennung}: Durchmesser/Radius {z_d[:8]} / {z_r[:8]}",
    )
lcnc_dreh = pp.programm([welle], pp.steuerung("linuxcnc"), dreh, "W").zeilen
pruefe("G0 G43 H1 X84.000 Z3.000 C0.000" in lcnc_dreh, f"LinuxCNC Drehmaschine: {lcnc_dreh}")
# Über der Höchstdrehzahl der Maschine: S auf sie, die Vorschübe im selben Maß – fz bleibt
# (sonst begrenzte die Steuerung nur S, und der Span je Zahn wüchse).
schnell = pp.Abschnitt("Klein", 3, 30000.0, False, "None", list(tasche.befehle), "Ø 2")
begrenzt_info = pp.Maschineninfo("Fräse", drehzahl_max=12000.0)
p_s = pp.programm([schnell], pp.steuerung("linuxcnc"), begrenzt_info, "P")
pruefe(
    "M3 S12000" in p_s.zeilen
    and any("F120.000" in x for x in p_s.zeilen)  # G1 F300 × 0,4
    and any("F240.000" in x for x in p_s.zeilen)  # G2 F600 × 0,4
    and any("30000" in h and "12000" in h for h in p_s.hinweise),
    f"Drehzahl begrenzt: {[x for x in p_s.zeilen if 'S' in x or 'F' in x]}, {p_s.hinweise}",
)
p_frei = pp.programm([tasche], pp.steuerung("linuxcnc"), begrenzt_info, "P")
pruefe("M3 S2000" in p_frei.zeilen and not p_frei.hinweise, f"unter der Grenze: {p_frei.hinweise}")
# Groß (über 2 MB): an Siemens und Fanuc der Hinweis, es von extern bzw. per DNC zu fahren.
gross = pp.Programm(["G1 X1.000 Y2.000 Z3.000 F100.000"] * 80000, [], 80000)
pruefe(
    "MB" in pp.groesse_text(gross, pp.steuerung("siemens"))
    and "EXTCALL" in pp.groesse_text(gross, pp.steuerung("siemens"))
    and "DNC" in pp.groesse_text(gross, pp.steuerung("fanuc"))
    and pp.groesse_text(gross, pp.steuerung("linuxcnc")) == ""
    and pp.groesse_text(pp.Programm(["M30"], [], 0), pp.steuerung("siemens")) == "",
    f"groß: {pp.groesse_text(gross, pp.steuerung('siemens'))!r}",
)
# Kommentare nur in ASCII (P-2026-10-04-60): Fanuc, Haas, Mach, LinuxCNC – „Fräser Ø 12“ wird
# „Fraeser D 12“; Siemens behält die Umlaute. Der Prüfer meldet sonst jedes Zeichen.
for kennung in pp.STEUERUNGEN:
    s = pp.steuerung(kennung)
    p_a = pp.programm([tasche], s, fraese, "Größe – Ø")
    nicht_ascii = [x for x in p_a.zeilen if not x.isascii()]
    if kennung == "siemens":
        pruefe(nicht_ascii, "Siemens: Umlaute ersetzt")
    else:
        pruefe(
            not nicht_ascii and any("fraeser d 12" in x.lower() for x in p_a.zeilen),
            f"{kennung}: {nicht_ascii}",
        )
    befunde, _saetze = pp.nachlesen(p_a, s, fraese)
    pruefe(not befunde, f"{kennung} ASCII: {[(b.art, b.satz) for b in befunde]}")
mit_umlaut = pp.programm([tasche], pp.steuerung("fanuc", {"nur_ascii": False}), fraese, "Ö")
befunde, _saetze = pp.nachlesen(mit_umlaut, pp.steuerung("fanuc", {"nur_ascii": True}), fraese)
pruefe(any(b.art == prp.ZEICHEN for b in befunde), "Prüfer: Umlaut nicht gemeldet")
# {werkzeug} im Wechsel: Siemens mit Werkzeugverwaltung ruft über Namen (P-2026-10-04-62).
namen = pp.programm(
    [tasche], pp.steuerung("siemens", {"wechsel_fraesen": 'T="{werkzeug}" M6'}), fraese, "P"
).zeilen
pruefe('T="Fraeser D 12" M6' in namen, f"Name im Wechsel: {[x for x in namen if 'M6' in x]}")
# Haas: angetriebenes Werkzeug vorwärts M133, rückwärts M134 (P die Drehzahl).
links = pp.Abschnitt("Links", 1, 1200.0, True, "None", list(welle.befehle))
z_haas = pp.programm([welle, links], pp.steuerung("haas"), dreh, "W").zeilen
pruefe(
    "M133 P3000" in z_haas and "M134 P1200" in z_haas, f"Haas: {[x for x in z_haas if 'M13' in x]}"
)
# Dichtnut hobeln: Die Spindel steht orientiert (M19), die Klinge schneidet im Vorschub – gewollt
# (Manuel, 01.12.: 2,7 Mio. „Vorschub bei stehender Spindel“ an der TNC); „L M19“ ist kein Weg.
from camaddon import klartext as kt  # noqa: E402

hobel_tnc = "\n".join(f"{i} {z}" for i, z in enumerate([
    "BEGIN PGM H MM", "TOOL CALL 5 Z", "CYCL DEF 13.0 ORIENTIERUNG", "CYCL DEF 13.1 WINKEL 270.0",
    "L M19", "L X+0.000 Y+0.000 Z+3.000 R0 FMAX", "L Z+0.300 R0 F1980", "L X+10.000 Z+0.200 R0",
    "M30", "END PGM H MM",
]))  # fmt: skip
befunde_tnc = [(b.art, b.satz) for b in kt.pruefe(hobel_tnc).befunde]
pruefe(not befunde_tnc, f"Hobeln TNC: {befunde_tnc}")
hobel_g = "T5 M6\nG43 H5\nM19 R270\nG0 X0 Y0 Z3\nG1 Z0.3 F1980\nG1 X10 Z0.2\nM30"
pruefe(arten(hobel_g) == [], f"Hobeln G-Code: {arten(hobel_g)}")

# Der Satz fürs Fenster.
text = pp.nachgelesen_text([prp.Befund(prp.LAENGE, 12, "G0 Z5.000")], 40)
pruefe(text.startswith("Nachgelesen") and "Zeile 12" in text and "G0 Z5.000" in text, text)
pruefe("nichts gefunden" in pp.nachgelesen_text([], 40), "gut")

if fehler:
    raise AssertionError("\n".join(fehler))
print()  # FreeCADCmd 1.1.3 schreibt Fortschritt ohne Zeilenende davor
print("OK", os.path.basename(__file__))
