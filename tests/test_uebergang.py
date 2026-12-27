# SPDX-License-Identifier: LGPL-2.1-or-later
# The way from one operation to the next in the written program (uebergang, postprozessor.programm),
# read back block by block like a machine drives it. Manuel, 2026-12-27: „Übergänge … verketten …
# generell auch Werkzeugwechsel, Wege usw., dass da nichts kaputt geht“. The rule for every case:
# a rapid in X/Y only at the higher of the two heights – where the last operation ended and where
# the next begins – or above, never sideways and down at once, and the first cut stands over its
# own point.
# Run: freecadcmd tests/test_uebergang.py

import os
import re
import sys

sys.path[:0] = [
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    os.path.dirname(os.path.abspath(__file__)),
]

import Path  # noqa: E402
from programm_fahrten import fahrten  # noqa: E402

from camaddon import messstopp as ms  # noqa: E402
from camaddon import postprozessor as pp  # noqa: E402
from camaddon import sprache  # noqa: E402
from camaddon import uebergang as ug  # noqa: E402

sprache.setze_sprache("de")
fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)
        print("FEHLER:", text)


def op(name, t, befehle, nase=100.0, stopp=False, **mehr):
    return pp.Abschnitt(
        name, t, 2000.0, False, "None", [Path.Command(b) for b in befehle], f"W{t}",
        messstopp=stopp, **({"von_oben": True, "nullpunkte": ("G54",), "masse": {"nase": nase}} | mehr),
    )  # fmt: skip


def maschine(punkt=None, wks=False, **mehr):
    return pp.Maschineninfo("M", wechselpunkt=punkt or {}, wechsel_wks=wks, **mehr)


def befund(text, z_a, z_b, start_b):
    """What is wrong on the way – "" if nothing is. A begins at `z_a` and ends there, B at `z_b`
    over `start_b`."""
    davor, geschnitten, angekommen = None, False, False
    for art, x, y, z, _rund, satz in fahrten(text):
        if art == "eil" and davor is not None and (x, y) != davor[:2]:
            noetig = max(z_a, z_b) if geschnitten else z_a
            if z != davor[2]:
                return f"schräg: {satz}"
            if z < noetig - 1e-6:
                return f"quer auf Z{z:g} statt {noetig:g}: {satz}"
        if art != "eil":
            geschnitten = True
            if isinstance(x, str) or isinstance(y, str):
                return f"schneidet, ohne X/Y anzufahren: {satz}"
            angekommen = angekommen or (davor[:2] == start_b or (x, y) == start_b)
        davor = (x, y, z)
    return "" if angekommen else "die zweite Bearbeitung beginnt nicht über ihrem Punkt"


MKS = maschine({"X": -250.0, "Y": 10.0, "Z": 400.0})
OHNE = maschine()
WKS = maschine({"X": -100.0, "Y": -80.0, "Z": 100.0}, True)
WKS_TIEF = maschine({"X": -100.0, "Y": -80.0, "Z": 40.0}, True)  # lower than the part
NUR_XY = maschine({"X": -250.0, "Y": 10.0})
BAHNEN = {  # name → (path, its safe height, its first point); all of them end up there again
    "hoch": (["G0 Z70", "G0 X80 Y20", "G1 Z60 F3", "G1 X90 F9", "G0 Z70"], 70.0, (80.0, 20.0)),
    "tief": (["G0 Z18", "G0 X5 Y5", "G1 Z10 F3", "G1 X15 F9", "G0 Z18"], 18.0, (5.0, 5.0)),
    # FreeCAD’s Waterline and PlanarSurface begin like this
    "wasser": (
        ["G0 Z26", "G0 Z24", "G0 Z26", "G0 X70 Y30", "G1 Z0 F3", "G0 Z26"], 26.0, (70.0, 30.0),
    ),
    # … and Tapping like this
    "gewinde": (
        ["G0 Z26", "G90", "G0 X30 Y20 Z26", "G84 X30 Y20 Z2 R24 F1.5 S300", "G80", "G0 Z26"],
        26.0, (30.0, 20.0),
    ),
    "in_einem": (["G0 X10 Y6 Z28", "G1 Z-2 F5", "G1 X12 F5", "G0 Z28"], 28.0, (10.0, 6.0)),
}  # fmt: skip
STOPP = ms.zeilen(75.0, 2000.0)

# --- Every pair, at every kind of tool change point, with and without labels ----------------------
faelle = 0
for kennung in ("linuxcnc", "fanuc", "siemens", "grbl", "heidenhain"):
    for marken in (True, False):
        s = pp.steuerung(kennung, {"marken": marken})
        for ort, info in (
            ("MKS", MKS), ("keiner", OHNE), ("WKS", WKS), ("WKS tief", WKS_TIEF), ("X/Y", NUR_XY),
        ):  # fmt: skip
            for a, (bahn_a, z_a, _start) in BAHNEN.items():
                for b, (bahn_b, z_b, start_b) in BAHNEN.items():
                    if b == "gewinde" and kennung == "grbl":
                        continue  # GRBL cannot tap: the program leaves it out and says so
                    for wie in ("dasselbe", "neues", "Messstopp"):
                        teile = [op("A", 1, bahn_a), op("B", 2 if wie == "neues" else 1, bahn_b)]
                        if wie == "Messstopp":
                            teile.insert(1, op("Stopp", 1, STOPP, stopp=True))
                        text = pp.programm(teile, s, info, "P").text
                        schlecht = befund(text, z_a, z_b, start_b)
                        faelle += 1
                        pruefe(
                            not schlecht,
                            f"{kennung}, Marken {marken}, Punkt {ort}, {a} → {b}, {wie}: {schlecht}",
                        )
print(faelle, "Übergänge nachgefahren,", len(fehler), "falsch")

# --- A longer tool where the spindle stays: up by the difference before the change ----------------
hoch, tief = BAHNEN["hoch"][0], BAHNEN["tief"][0]
for kennung in ("fanuc", "linuxcnc", "siemens"):
    zeilen = pp.programm(
        [op("A", 1, tief), op("B", 2, hoch, nase=150.0)], pp.steuerung(kennung), OHNE, "P"
    )
    wechsel = max(i for i, z in enumerate(zeilen.zeilen) if re.search(r"\bT2\b.*M0?6", z))
    vor = [z for z in zeilen.zeilen[:wechsel] if re.search(r"\bG0 .*Z", z)][-1]
    pruefe("Z120.000" in vor, f"{kennung}, 50 mm länger: vor dem Wechsel „{vor}“ statt Z 70 + 50")
    pruefe(
        sprache.tr("pp.hinweis.ohne_wechselpunkt", maschine="M") in zeilen.hinweise,
        f"{kennung}: kein Hinweis ohne Wechselpunkt",
    )

# --- A tool change point without Z, and one in WKS before the first tool: said, not driven --------
for kennung in ("fanuc", "siemens", "heidenhain"):
    p = pp.programm([op("A", 1, tief), op("B", 2, hoch)], pp.steuerung(kennung), NUR_XY, "P")
    pruefe(not re.search(r"X[-+]?250", p.text), f"{kennung}: ohne Z trotzdem zum Wechselpunkt")
    pruefe(
        sprache.tr("pp.hinweis.wechselpunkt_ohne_z", maschine="M") in p.hinweise,
        f"{kennung}: kein Hinweis zum Wechselpunkt ohne Z",
    )
    p = pp.programm([op("A", 1, tief), op("B", 2, hoch)], pp.steuerung(kennung), WKS, "P")
    anfang = p.text[: re.search(r"T1|TOOL CALL 1", p.text).start()]
    pruefe(not re.search(r"Z[-+]?100", anfang), f"{kennung}: WKS-Punkt vor dem ersten Werkzeug")
    pruefe(re.search(r"Z[-+]?100", p.text), f"{kennung}: WKS-Punkt danach fehlt")
    pruefe(sprache.tr("pp.hinweis.wechselpunkt_wks_anfang") in p.hinweise, f"{kennung}: WKS stumm")

# --- The measuring stop right after a tool change, change point in WKS: no move without the length --
# (review of 2026-12-27: “T1 M6, G0 Z40, G0 X-60 Y-40” – the spindle nose at Z40, the tool below it)
for kennung in ("fanuc", "linuxcnc", "haas"):
    for name, teile in (
        ("zuerst", [op("Stopp", 1, STOPP, stopp=True), op("B", 1, tief)]),
        ("mit T2", [op("A", 1, hoch), op("Stopp", 2, STOPP, stopp=True), op("B", 2, tief)]),
    ):
        text = pp.programm(teile, pp.steuerung(kennung), WKS, "P").text
        ohne_laenge = True  # nothing holds before the first change, nor after each one
        z_steht = None  # the last Z: the same one again does not move the machine
        for zeile in text.splitlines():
            satz = re.sub(r"\([^)]*\)", "", zeile)
            z = re.search(r"\bZ[-+]?\d+\.?\d*", satz)
            if re.search(r"\bT\d+\b.*M0?6", satz):
                ohne_laenge = True
            elif re.search(r"\bG43\b", satz):
                ohne_laenge = False
            elif ohne_laenge and z and "G53" not in satz:
                pruefe(z.group(0) == z_steht, f"{kennung}, Messstopp {name}: „{zeile}“ ohne Länge")
            z_steht = z.group(0) if z else z_steht

# --- The lathe, coming from outside: X and Z in one rapid go in one after the other ----------------
bahn = ug.across_then_in([("G0", {"X": 20.0, "Z": 5.0}), ("G1", {"Z": -10.0})])
pruefe(
    bahn == [("G0", {"Z": 5.0}), ("G0", {"X": 20.0}), ("G1", {"Z": -10.0})],
    f"schräg hinein: {bahn}",
)

# --- The rotary axis: a path without its word is made for 0 ---------------------------------------
rundum = ["G0 Z40", "G0 X10 Y0 A0", "G1 Z20 F5", "G1 X60 A5506 F5", "G0 Z40"]
for kennung in ("fanuc", "linuxcnc", "siemens"):
    for marken in (True, False):
        for ort, info in (("MKS", MKS), ("keiner", OHNE), ("WKS", WKS)):
            s = pp.steuerung(kennung, {"marken": marken})
            for folge in ("rundum danach", "rundum davor"):
                teile = [op("Rund", 1, rundum), op("Flach", 2, tief)]
                if folge == "rundum danach":
                    teile.reverse()
                text = pp.programm(teile, s, info, "P").text
                was = f"{kennung}, Marken {marken}, {ort}, {folge}"
                letztes = {}
                for art, x, y, z, rund, satz in fahrten(text):
                    if art == "vorschub" and (x, y) in ((5.0, 5.0), (15.0, 5.0)):
                        a = rund.get("A")
                        pruefe(
                            a is not None and a % 360.0 == 0.0, f"{was}: fräst bei A {a}: {satz}"
                        )
                    if art == "eil" and rund != letztes:
                        pruefe(z >= 40.0, f"{was}: A dreht auf Z{z:g}: {satz}")
                    letztes = rund
# A path without a word for the axis gets its arcs all the same (bogenfit).
kreis = ["G0 Z18", "G0 X20 Y0", "G1 Z10 F3"]
kreis += [
    f"G1 X{20 * pp.math.cos(k / 80):.5f} Y{20 * pp.math.sin(k / 80):.5f} F9" for k in range(1, 240)
]
teile = [op("Kreis", 1, [*kreis, "G0 Z18"]), op("Rund", 1, rundum)]
text = pp.programm(teile, pp.steuerung("fanuc"), MKS, "P").text
pruefe(re.search(r"\bG0?3 ", text), "mit Rundum-Bearbeitung danach fehlen die Bögen")
# Behind a label nobody knows where the endless axis stands: its first word is always there.
endlos = maschine({"X": -250.0, "Y": 10.0, "Z": 400.0}, modulo={"A"}, rundachsen={"A": "A1"})
stehend = [z.replace("A5506", "A0") for z in rundum]
text = pp.programm(
    [op("Eins", 1, stehend), op("Zwei", 2, stehend)], pp.steuerung("siemens"), endlos, "P"
).text
pruefe(text.count("A1=ACP(0.000)") >= 2, "hinter der zweiten Marke fehlt das Wort der Rundachse")

# --- The lathe: from the tool change point first along Z, then in with X --------------------------
dreh = maschine(
    {"X": 425.0}, drehmaschine=True, x_durchmesser=True, linear=set("XYZ"), angetrieben={1: 5, 2: 5}
)
quer = ["G0 X45", "G0 X45 Y0 Z-20 C0", "G1 X30 F5", "G0 X45"]
hinten = [z.replace("Z-20", "Z-110") for z in quer]
text = pp.programm([op("H", 1, hinten), op("V", 2, quer)], pp.steuerung("siemens"), dreh, "P").text
x = z = None
for satz in text.splitlines():
    neu_x, neu_z = (re.search(rf"^G0\b.* {a}(-?[\d.]+)", satz) for a in "XZ")
    if neu_z:
        pruefe(x is None or x >= 850.0 or z == float(neu_z[1]), f"Z bei X{x} unterwegs: {satz}")
        z = float(neu_z[1])
    x = float(neu_x[1]) if neu_x else x
pruefe(z == -20.0, f"Drehmaschine endet bei Z {z}")

# --- Siemens: the same tool again gets its length back (D1 after „SUPA D0“) ------------------------
text = pp.programm([op("A", 1, tief), op("B", 1, hoch)], pp.steuerung("siemens"), MKS, "P").text
erstes_z = re.search(r"^G0 (?!SUPA).*Z.*", text.split("OP_B:")[1], re.M)
pruefe(erstes_z and " D1 " in erstes_z[0], f"Siemens ohne D1: {erstes_z and erstes_z[0]}")

if fehler:
    raise AssertionError(f"{len(fehler)} Fehler, z. B. {fehler[0]}")
print("OK", os.path.basename(__file__))
