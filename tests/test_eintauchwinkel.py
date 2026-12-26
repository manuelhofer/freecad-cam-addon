# Checks that the ramp angle of the cutter reaches the 2.5D strategies of the machining assistant
# (gui_bearbeitung): preview, creating and editing use the 3 degrees of the standard cutter, a
# cutter without an angle keeps 5, and an operation edited without an angle keeps its own. Until
# 0.464.0 contour, clearing, rest material, facing and 3D roughing always ramped with 5 degrees.
# At a pocket 40 x 30 x 14: the steepest move of the contour in the preview and in the operation.
import ast
import math
import os
import pathlib
import sys
import tempfile

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import Part
import Path.Main.Job as PathJob
from Path.Tool.camassets import user_asset_store

from camaddon import gui_bearbeitung as gb
from camaddon import job_schnittwerte as js
from camaddon import kontur as ko
from camaddon import sprache
from camaddon import uebergabe_werkzeuge as ue
from camaddon import vierachs_bahn as vb
from camaddon import werkzeuge as wz

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


V = FreeCAD.Vector
sprache.setze_sprache("de")
drei = wz.standardwerkzeug()
ohne = wz.standardwerkzeug(nummer=2)
ohne.eintauchwinkel = 0.0
klein = wz.Werkzeug(
    nummer=3, name="VHM 4", durchmesser=4.0, schneiden=3, schneidenlaenge=16.0, eintauchwinkel=2.0
)
klein.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.SCHLICHTEN, ae=0.2, ap=7.0, vc=120.0, fz=0.02)]

user_asset_store.set_dir(pathlib.Path(tempfile.mkdtemp()))
ue.uebergeben(wz.Bibliothek([drei, ohne, klein]))
doc = FreeCAD.newDocument("Eintauchwinkel")
teil = doc.addObject("Part::Feature", "Teil")
teil.Shape = Part.makeBox(80, 60, 20).cut(Part.makeBox(40, 30, 14, V(20, 15, 6))).removeSplitter()
kugel = doc.addObject("Part::Feature", "Kuppel")
kugel.Shape = Part.makeSphere(10, V(0, 0, 0)).common(Part.makeBox(20, 20, 10, V(-10, -10, 0)))
doc.recompute()
job = PathJob.Create("Job", [teil])
job.Stock.ExtZpos = 0.0
job_kugel = PathJob.Create("JobKuppel", [kugel])
doc.recompute()
flaechen = [
    (f"Face{i + 1}", f.BoundBox) for i, f in enumerate(job.Model.Group[0].Shape.Faces)
]  # fmt: skip
waende = [n for n, b in flaechen if b.ZLength > 1 and b.ZMin > 5.9]
boden = [n for n, b in flaechen if b.ZLength < 1e-6 and abs(b.ZMin - 6) < 1e-6]
oben = [n for n, b in flaechen if b.ZLength < 1e-6 and abs(b.ZMin - 20) < 1e-6]
runde = [
    f"Face{i + 1}"
    for i, f in enumerate(job_kugel.Model.Group[0].Shape.Faces)
    if isinstance(f.Surface, Part.Sphere)
]
pruefe((len(waende), len(boden), len(oben), len(runde)) == (4, 1, 1, 1), "faces of the parts")


def steilste(punkte):
    """The steepest feed move going down that is not a plunge, in degrees."""
    winkel = [0.0]
    for a, b in zip(punkte, punkte[1:], strict=False):
        weit = gb.bn.weg(a, b)
        if not b.eilgang and a.z - b.z > 1e-6 and math.hypot(a.x - b.x, a.y - b.y) > 1e-3:
            winkel.append(math.degrees(math.asin(min(1.0, (a.z - b.z) / weit))))
    return max(winkel)


werte = {
    "zustellung": 14.0, "zeilenabstand": 1.5, "aufmass": 0.3, "aufmass_boden": 0.0, "breite": 0.0,
    "schlichten": True, "gleichlauf": True, "zwischen": 1.0, "davor": 12.0,
}  # fmt: skip
faelle = (
    (gb._Kontur(), job, waende, drei, 3.0),
    (gb._Raeumen(), job, boden, drei, 3.0),
    (gb._RestRaeumen(), job, boden, drei, 3.0),
    (gb._Planfraesen(), job, oben, drei, 3.0),
    (gb._Schruppen3D(), job_kugel, runde, drei, 3.0),
    (gb._Restschruppen(), job_kugel, runde, klein, 2.0),
    (gb._Rest(), job, waende, klein, 2.0),
)
for strategie, sein_job, seine, werkzeug, winkel in faelle:
    wer = strategie.kennung
    if hasattr(strategie, "_argumente"):
        *_a, weiter = strategie._argumente(werkzeug, werte, seine)
        pruefe(weiter.get("eintauchwinkel") == winkel, f"{wer}: preview {weiter}")
        *_a, weiter = strategie._argumente(ohne, werte, seine)
        pruefe(weiter.get("eintauchwinkel") == vb.EINTAUCHWINKEL, f"{wer}: preview without angle")
    einsatz = werkzeug.schnittwerte[wz.ALLE][0]
    tc = js.controller_ohne_transaktion(doc, sein_job, werkzeug, einsatz)
    mit = dict(werte, eintauchwinkel=gb._eintauchwinkel(werkzeug))
    op = strategie.lege_an(sein_job, tc, mit, seine)
    pruefe(abs(float(op.Eintauchwinkel) - winkel) < 1e-9, f"{wer}: created {op.Eintauchwinkel}")
    strategie.aendere(op, tc, dict(werte, eintauchwinkel=gb._eintauchwinkel(ohne)), seine)
    pruefe(abs(float(op.Eintauchwinkel) - 5.0) < 1e-9, f"{wer}: edited {op.Eintauchwinkel}")
    strategie.aendere(op, tc, mit, seine)
    strategie.aendere(op, tc, werte, seine)
    pruefe(abs(float(op.Eintauchwinkel) - winkel) < 1e-9, f"{wer}: angle lost when edited")
    ohne_angabe = strategie.lege_an(sein_job, tc, werte, seine)
    pruefe(abs(float(ohne_angabe.Eintauchwinkel) - 5.0) < 1e-9, f"{wer}: default is not 5")
    if strategie.kennung == "kontur":
        kontur_op = op
    else:
        doc.removeObject(op.Name)
    doc.removeObject(ohne_angabe.Name)

# --- The paths: preview and operation ramp with the same angle ------------------------------------
doc.recompute()  # the start depth of the operation is an expression
vorschau = gb._Kontur().vorschau(job, drei, werte, waende)
genau = ko.rechne(kontur_op, job, job.Model.Group)
for was, bahn in (("preview", vorschau), ("operation", genau)):
    print(ascii(f"contour {was}: {steilste(bahn.punkte):.2f} deg, {bahn.laenge:.0f} mm"))
    pruefe(2.0 < steilste(bahn.punkte) < 3.05, f"contour {was}: {steilste(bahn.punkte):.2f} deg")
steil = gb._Kontur().vorschau(job, ohne, werte, waende)
pruefe(4.0 < steilste(steil.punkte) < 5.05, f"without angle: {steilste(steil.punkte):.2f} deg")

# --- Every call in the assistant hands the angle on ("Schlichten danach", planing the seal groove,
# comparing the ways of a slot): named or inside **weiter.
quelle = pathlib.Path(ADDON, "camaddon", "gui_bearbeitung.py").read_text(encoding="utf-8")
module = {"ko", "ra", "pf", "r3op", "nu"}
gezaehlt = 0
for knoten in ast.walk(ast.parse(quelle)):
    if not (isinstance(knoten, ast.Call) and isinstance(knoten.func, ast.Attribute)):
        continue
    ziel, name = knoten.func.value, knoten.func.attr
    if not (isinstance(ziel, ast.Name) and ziel.id in module):
        continue
    if name not in ("vorschau", "vorschau_fuer_assistent", "lege_an", "aendere"):
        continue
    gezaehlt += 1
    pruefe(
        {"eintauchwinkel", None} & {k.arg for k in knoten.keywords},
        f"gui_bearbeitung.py:{knoten.lineno}: {ziel.id}.{name} without the ramp angle",
    )
pruefe(gezaehlt >= 25, f"only {gezaehlt} calls found")

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
