# SPDX-License-Identifier: LGPL-2.1-or-later
"""The way between two operations against the stock still standing, where the machine does more than
move straight (review of 2026-12-27): a rotary axis turning back (no straight chord through the part),
a turret (the new tool is where its station works, not where the old one put it), the bar of 4-axis
milling, and the helper processes, which must know the same beginning of that way."""

import os
import pathlib
import pickle
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import FreeCAD  # noqa: E402
import numpy as np  # noqa: E402
import Part  # noqa: E402
import Path.Main.Job as PathJob  # noqa: E402
import Path.Op.Custom as PathCustom  # noqa: E402
from Path.Main import Stock  # noqa: E402
from Path.Tool import Controller  # noqa: E402

from camaddon import abfahren as ab  # noqa: E402
from camaddon import beispielmaschine as bm  # noqa: E402
from camaddon import fraeserform as ff  # noqa: E402
from camaddon import kollision as kb  # noqa: E402
from camaddon import maschine as m  # noqa: E402
from camaddon import reichweite as rw  # noqa: E402
from camaddon import restmaterial as rm  # noqa: E402
from camaddon import sprache  # noqa: E402
from camaddon import werkzeuge as wz  # noqa: E402

sprache.setze_sprache("de")
V = FreeCAD.Vector
fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)
        print("FEHLER:", text)


def ohne_punkte(ma):
    for ba in m.betriebsarten(ma):
        for name in ("WechselAn", "HomeAn"):
            if hasattr(ba, name):
                setattr(ba, name, False)


def neuer_job(form, ops):
    """`ops`: [(tool number, G-code)]; the stock is the box of the part."""
    doc = FreeCAD.newDocument("Teil")
    teil = doc.addObject("Part::Feature", "Teil")
    teil.Shape = form
    doc.recompute()
    job = PathJob.Create("Job", [teil])
    job.Stock.ExtZpos = 0.0
    doc.recompute()
    for k, (nummer, zeilen) in enumerate(ops):
        op = PathCustom.Create(f"Op{k + 1}")
        if nummer > 1:
            tc = Controller.Create(f"T{nummer}", tool=op.ToolController.Tool, toolNumber=nummer)
            job.Proxy.addToolController(tc)
            op.ToolController = tc
        op.Gcode = zeilen
    doc.recompute()
    return doc, job


def werkzeuge(*laengen):
    b = wz.Bibliothek(
        [
            wz.Werkzeug(
                nummer=i + 1, durchmesser=5.0, schneidenlaenge=5.0, gesamtlaenge=laenge, schaft=4.0
            )
            for i, laenge in enumerate(laengen)
        ]
    )
    b.halter_vorschlagen = False
    return b


def ins_rohteil(fahrt, job, nullpunkt, bibliothek):
    e = kb.kollision(fahrt, job, nullpunkt, bibliothek, rohteil=True)
    return [b for b in e.befunde if b.ins_rohteil > 0]


# --- A rotary axis turns back to 0 --------------------------------------------------------------
asm, ma = bm.fraese_vierte_achse()
ohne_punkte(ma)
p = rw.Pruefung(asm, ma)
for winkel in (45, 90, -90):
    doc, job = neuer_job(
        Part.makeBox(100, 60, 60),
        [
            (1, [f"G0 X50 Y30 Z80 A{winkel}", "G1 Z75 F10", "G0 Z80"]),
            (2, ["G0 X50 Y30 Z75", "G1 Z59 F10", "G0 Z75"]),
        ],
    )
    nullpunkt = rw.nullpunkt(job)
    # The rotary axis runs through the middle of the part (Y 30, Z 30).
    kin = ab.abfahrt(p, job, nullpunkt, werkzeuge(50, 50)).kinematik(0)
    fest = np.array(kin.am_werkstueck({}))
    drehung = next(a for a in kin.drehachsen if p.programmbuchstabe(a))
    halb = np.array(kin.am_werkstueck({drehung: 180.0}))
    mitte = (fest + halb) / 2  # a point turned by 180° lies opposite the axis
    nullpunkt = nullpunkt + V(0, mitte[1] - 30.0, mitte[2] - 30.0)
    fahrt = ab.abfahrt(p, job, nullpunkt, werkzeuge(50, 50))
    grenze = next(i for i, s in enumerate(fahrt.stationen) if s.operation == 1)
    pruefe(grenze not in fahrt.anfaenge(), f"A{winkel}: gerade Sehne trotz Drehung")
    pruefe(fahrt.stationen[grenze].rund.get("A", 0.0) == 0.0, f"A{winkel}: alter Winkel")
    funde = ins_rohteil(fahrt, job, nullpunkt, werkzeuge(50, 50))
    pruefe(not funde, f"A{winkel}: {[b.text() for b in funde]}")
    FreeCAD.closeDocument(doc.Name)
FreeCAD.closeDocument(asm.Document.Name)

# --- The turret ----------------------------------------------------------------------------------
asm, ma = bm.drehmaschine()
ohne_punkte(ma)
ma.Wechselzeit = 5.0
p = rw.Pruefung(asm, ma)
for name, laenge, g1, g2, soll in (
    # T1 ends beside the bar, T3 begins right there: no way at all.
    (
        "daneben",
        50,
        ["G0 X0 Y45 Z5", "G1 Z-10 F10"],
        ["G0 X0 Y45 Z-10", "G1 Z-9 F10", "G0 Z5"],
        None,
    ),
    # T3 is 10 mm longer: after the change it stands 5 mm in the bar.
    (
        "im Teil",
        60,
        ["G0 X0 Y0 Z5", "G1 Z3 F10", "G0 Z5"],
        ["G0 X0 Y0 Z20", "G1 Z19 F10", "G0 Z30"],
        5.0,
    ),
):
    doc, job = neuer_job(Part.makeCylinder(30, 20, V(0, 0, -20)), [(1, g1), (3, g2)])
    job.Stock = Stock.CreateCylinder(
        job, 30, 20, FreeCAD.Placement(V(0, 0, -20), FreeCAD.Rotation())
    )
    doc.recompute()
    nullpunkt, bibliothek = rw.nullpunkt(job), werkzeuge(50, 50, laenge)
    fahrt = ab.abfahrt(p, job, nullpunkt, bibliothek)
    funde = ins_rohteil(fahrt, job, nullpunkt, bibliothek)
    if soll is None:
        pruefe(not funde, f"Revolver {name}: {[b.text() for b in funde]}")
    else:
        pruefe(
            len(funde) == 1 and abs(funde[0].ins_rohteil - soll) < 0.6 and funde[0].zwischen,
            f"Revolver {name}: {[b.text() for b in funde]}",
        )
        # The helper processes get the drive as plain data: the same time and the same point.
        kopie = kb._fahrt_aus(pickle.loads(pickle.dumps(kb.fahrtdaten(fahrt))), p)
        for i in fahrt.anfaenge():
            hier, dort = fahrt.anfang(i), kopie.anfang(i)
            pruefe(hier[0] > fahrt.stationen[i - 1].zeit + 4.9, f"Wechselzeit fehlt: {hier}")
            pruefe(
                np.allclose([hier[0], *hier[1]], [dort[0], *dort[1]]),
                f"Nebenrechner: {hier} != {dort}",
            )
    FreeCAD.closeDocument(doc.Name)
FreeCAD.closeDocument(asm.Document.Name)

# --- The bar of 4-axis milling -------------------------------------------------------------------
# Along X, tools from +Z, bar Ø 50: across it on radius 20 at the boundary, or 5 mm above it.
for r, soll in ((20.0, True), (30.0, False)):
    abtrag = rm.Abtrag(
        rm.Stange(25.0, 0.0, 60.0), V(1, 0, 0), V(0, 0, 1),
        (np.array([-10.0, 50.0]), np.array([40.0, r]), np.zeros(2), np.array([0, 1]),
         np.ones(2, dtype=bool)),
        {0: ff.scheibe(5.0), 1: ff.scheibe(5.0)}, 0.0, [],
    )  # fmt: skip
    abtrag.anfaenge = abtrag.anfaenge_als_bahn({1: (-10.0, 0.0, r)})
    pruefe(np.allclose(abtrag.anfaenge[1], (-10.0, r, 0.0, 0.0)), f"Stange: {abtrag.anfaenge}")
    funde = abtrag.eilgaenge_ins_material([True, True])
    pruefe(bool(funde) == soll, f"Stange, Radius {r}: {funde}")

if fehler:
    raise AssertionError(f"{len(fehler)} Fehler, z. B. {fehler[0]}")
print("OK", os.path.basename(__file__))
