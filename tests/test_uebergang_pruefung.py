# SPDX-License-Identifier: LGPL-2.1-or-later
# „Auf der Maschine prüfen“ drives the way between two operations exactly like the written program
# (uebergang; Manuel, 2026-12-27: „Übergänge … das muss perfektioniert werden“): the same job, once as
# the stations of abfahren, once as the program read back, point for point.
# Run: freecadcmd tests/test_uebergang_pruefung.py

import json
import os
import sys

sys.path[:0] = [
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    os.path.dirname(os.path.abspath(__file__)),
]

import FreeCAD  # noqa: E402
from programm_fahrten import TOP, fahrten  # noqa: E402

from camaddon import PARAMETER_PFAD, beispielmaschine, sprache  # noqa: E402
from camaddon import abfahren as ab  # noqa: E402
from camaddon import maschine as m  # noqa: E402
from camaddon import messstopp as ms  # noqa: E402
from camaddon import postprozessor as pp  # noqa: E402
from camaddon import reichweite as rw  # noqa: E402

sprache.setze_sprache("de")
fehler = []
OBEN = 150.0  # mm – no safe height in this check comes near it: the change point in MKS


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)
        print("FEHLER:", text)


def neuer_job(ops, name="Teil"):
    """A box 100 × 60 × 20 and a job; `ops`: per operation (G-code, tool number)."""
    import Path.Main.Job as PathJob
    import Path.Op.Custom as PathCustom
    from Path.Tool import Controller

    doc = FreeCAD.newDocument(name)
    quader = doc.addObject("Part::Box", "Teil")
    quader.Length, quader.Width, quader.Height = 100, 60, 20
    doc.recompute()
    job = PathJob.Create("Job", [quader])
    controller = {1: job.Tools.Group[0]}
    for i, (zeilen, nummer) in enumerate(ops):
        op = PathCustom.Create(f"Op{i + 1}")
        op.Gcode = zeilen
        if nummer not in controller:
            controller[nummer] = Controller.Create(f"TC{nummer}", toolNumber=nummer)
            job.Proxy.addToolController(controller[nummer])
        op.ToolController = controller[nummer]
    doc.recompute()
    return doc, job


def wechselpunkt(ma, punkt, bezug):
    ma.WechselBezug = bezug
    for ba in m.betriebsarten(ma):
        if ba.Art == m.ART_LINEAR:
            ba.HomeAn = False
            ba.WechselAn = ba.NcName[:1] in punkt
            if ba.WechselAn:
                ba.Wechsel = punkt[ba.NcName[:1]]


def ohne_doppelte(punkte):
    aus = []
    for punkt in punkte:
        if not aus or any(a != b for a, b in zip(aus[-1], punkt, strict=True)):
            aus.append(punkt)
    return aus


def gleich(a, b):
    """A coordinate in machine coordinates („M200“) is not compared – the check says it in WKS."""
    return isinstance(a, str) or isinstance(b, str) or abs(a - b) < 2e-3


def wege(job, asm, ma, rund=False):
    """(program, check): the points from the first cut on until the last; `rund`: with the A axis
    (without its sign: the program counts it as the machine turns; whole turns do not count)."""
    abschnitte = pp.abschnitte(job)
    s = ab._steuerung(job)
    text = pp.programm(abschnitte, s, pp.maschineninfo_dokument(asm.Document), "P").text
    gelesen = list(fahrten(text))
    schnitte = [i for i, f in enumerate(gelesen) if f[0] != "eil"]
    a_davor = {"A": 0.0}
    programm = ohne_doppelte(
        [
            (*f[1:4], abs((a_davor | f[4])["A"]) % 360.0) if rund else f[1:4]
            for f in gelesen[schnitte[0] : schnitte[-1] + 1]
        ]
    )
    stationen = ab.abfahrt(rw.Pruefung(asm, ma), job, FreeCAD.Vector()).stationen
    schnitte = [i for i, s_ in enumerate(stationen) if not s_.eilgang]
    stationen = stationen[schnitte[0] : schnitte[-1] + 1]
    if rund:  # a block in which the rotary axis turns is many stations: its end counts
        stationen = [
            s_
            for s_, danach in zip(stationen, [*stationen[1:], None], strict=True)
            if danach is None
            or not s_.satz
            or (s_.operation, s_.satz) != (danach.operation, danach.satz)
        ]
    pruefung = [
        (
            *(round(w, 3) for w in s_.punkt[:2]),
            TOP if s_.punkt[2] > OBEN else round(s_.punkt[2], 3),
            *((round(abs(s_.rund.get("A", 0.0)) % 360.0, 3),) if rund else ()),
        )
        for s_ in stationen
    ]
    return programm, ohne_doppelte(pruefung)


BAHNEN = {
    "hoch": ["G0 Z70", "G0 X80 Y20", "G1 Z60 F3", "G1 X90 F9", "G0 Z70"],
    "tief": ["G0 Z28", "G0 X5 Y5", "G1 Z10 F3", "G1 X15 F9", "G0 Z28"],
    "wasser": ["G0 Z36", "G0 Z34", "G0 Z36", "G0 X70 Y30", "G1 Z20 F3", "G0 Z36"],
    "in_einem": ["G0 X10 Y6 Z38", "G1 Z15 F5", "G1 X12 F5", "G0 Z38"],
}
PUNKTE = {
    "MKS": ({"X": 200.0, "Y": 50.0, "Z": 380.0}, m.WECHSEL_MKS),
    "keiner": ({}, m.WECHSEL_MKS),
    "WKS": ({"X": -60.0, "Y": -40.0, "Z": 100.0}, m.WECHSEL_WKS),
    "WKS tief": ({"X": -60.0, "Y": -40.0, "Z": 40.0}, m.WECHSEL_WKS),
    "X/Y": ({"X": 200.0, "Y": 50.0}, m.WECHSEL_MKS),
}
asm, ma = beispielmaschine.fraesmaschine()
parameter = FreeCAD.ParamGet(PARAMETER_PFAD)
faelle = 0
for a, bahn_a in BAHNEN.items():
    for b, bahn_b in BAHNEN.items():
        for wie in ("dasselbe", "neues", "Messstopp"):
            ops = [(bahn_a, 1), (bahn_b, 2 if wie == "neues" else 1)]
            if wie == "Messstopp":
                ops.insert(1, (ms.zeilen(75.0, 900.0), 1))
            teil, job = neuer_job(ops)
            for ort, (punkt, bezug) in PUNKTE.items():
                wechselpunkt(ma, punkt, bezug)
                for marken in (True, False):
                    parameter.SetString("SteuerungZuletzt", "fanuc")
                    parameter.SetString("Steuerung_fanuc", json.dumps({"marken": marken}))
                    programm, pruefung = wege(job, asm, ma)
                    faelle += 1
                    pruefe(
                        len(programm) == len(pruefung)
                        and all(
                            gleich(x, y)
                            for p, q in zip(programm, pruefung, strict=True)
                            for x, y in zip(p, q, strict=True)
                        ),
                        f"{a} → {b}, {wie}, Punkt {ort}, Marken {marken}:\n"
                        f"  Programm {programm}\n  Prüfung  {pruefung}",
                    )
            FreeCAD.closeDocument(teil.Name)


# --- What the first comparison did not see (review of 2026-12-27) -----------------------------------
def vergleiche(name, ops, asm, ma, rund=False, **felder):
    """Both ways for these operations, without a tool change point and with one in MKS."""
    global faelle
    teil, job = neuer_job(ops)
    for ort in ("keiner", "MKS", "WKS"):
        wechselpunkt(ma, *PUNKTE[ort])
        for marken in (True, False):
            parameter.SetString("Steuerung_fanuc", json.dumps({"marken": marken, **felder}))
            programm, pruefung = wege(job, asm, ma, rund)
            faelle += 1
            pruefe(
                len(programm) == len(pruefung)
                and all(
                    gleich(x, y)
                    for p, q in zip(programm, pruefung, strict=True)
                    for x, y in zip(p, q, strict=True)
                ),
                f"{name}, Punkt {ort}, Marken {marken}:\n"
                f"  Programm {programm}\n  Prüfung  {pruefung}",
            )
    FreeCAD.closeDocument(teil.Name)


hoch, tief = BAHNEN["hoch"], BAHNEN["tief"]
for t in (1, 2):
    # The path begins with a feed: in Z only, or in all three at once.
    vergleiche(f"Vorschub Z, T{t}", [(tief, 1), (["G1 Z22 F5", "G1 X70 Y30 F9"], t)], asm, ma)
    vergleiche(f"Vorschub X Y Z, T{t}", [(tief, 1), (["G1 X70 Y30 Z22 F5", "G1 X75"], t)], asm, ma)
    # An operation without any cut between two others: the program leaves it out.
    vergleiche(f"leer, T{t}", [(tief, 1), (["G0 Z50", "G0 X40 Y40"], t), (hoch, 1)], asm, ma)
    # The command for the change point is empty.
    vergleiche(f"Befehl leer, T{t}", [(tief, 1), (hoch, t)], asm, ma, wechselpunkt_mks="")
FreeCAD.closeDocument(asm.Document.Name)

asm, ma = beispielmaschine.fraese_vierte_achse()
for t in (1, 2):
    for a_ende in (90, 120, 360):
        rundum = ["G0 Z60", "G0 X20 Y0 A0", "G1 Z45 F5", f"G1 X40 A{a_ende} F5", "G0 Z48"]
        flach = ["G0 Z45", "G0 X70 Y5", "G1 Z40 F5", "G1 X75 F5", "G0 Z45"]
        vergleiche(f"rundum → flach, A{a_ende}, T{t}", [(rundum, 1), (flach, t)], asm, ma, True)
        vergleiche(f"flach → rundum, A{a_ende}, T{t}", [(flach, 1), (rundum, t)], asm, ma, True)
        zweite = ["G0 Z45", "G0 X70 Y0 A0", "G1 Z40 F5", "G1 X75 A30 F5", "G0 Z45"]
        vergleiche(f"rundum → rundum, A{a_ende}, T{t}", [(rundum, 1), (zweite, t)], asm, ma, True)

print(faelle, "Übergänge verglichen,", len(fehler), "verschieden")

if fehler:
    raise AssertionError(f"{len(fehler)} Fehler, z. B. {fehler[0]}")
print("OK", os.path.basename(__file__))
