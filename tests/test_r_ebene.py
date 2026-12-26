# Prüft die Ebene R der Bohr- und Gewindezyklen, wenn das Rohteil höher wird: Sie geht mit (3 mm
# über der Oberkante). Bis 0.464.11 blieb sie als feste Zahl stehen, und die Steuerung fuhr im
# Eilgang ins Material – hier 7 mm tief. Eine feste Ebene R unter dem Material (aus einer älteren
# Datei) wird gemeldet und lässt sich heben; eine Bohrung am Grund einer schon gefrästen Tasche
# darf ein tieferes R haben. Platte 80 × 60 × 20, Tasche 40 × 40 bis z 5, zwei Kernlöcher Ø 5 durch:
# eins neben, eins in der Tasche.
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

from camaddon import bohren as bh
from camaddon import gewinde as gw
from camaddon import job_schnittwerte as js
from camaddon import planfraesen as pf
from camaddon import raeumen as ra
from camaddon import sprache
from camaddon import uebergabe_werkzeuge as ue
from camaddon import werkzeuge as wz

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


V = FreeCAD.Vector
sprache.setze_sprache("de")
platte = Part.makeBox(80, 60, 20).cut(Part.makeBox(40, 40, 20, V(30, 10, 5)))
for x in (12, 50):
    platte = platte.cut(Part.makeCylinder(2.5, 30, V(x, 30, -5)))
platte = platte.removeSplitter()


def loch(x):
    return next(f"Face{i + 1}" for i, f in enumerate(platte.Faces)
                if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Center.x - x) < 1e-6)  # fmt: skip


boden = next(f"Face{i + 1}" for i, f in enumerate(platte.Faces)
             if abs(f.BoundBox.ZMin - 5) < 1e-6 and abs(f.BoundBox.ZMax - 5) < 1e-6)  # fmt: skip
fraeser = wz.standardwerkzeug()
bohrer = wz.Werkzeug(nummer=5, name="Bohrer 5", art=wz.BOHRER, durchmesser=5, schneiden=2,
                     schneidenlaenge=40, spitzenwinkel=118.0)  # fmt: skip
bohrer.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.BOHREN, vc=80.0, fz=0.05)]
gewinde = wz.Werkzeug(nummer=7, name="M6", art=wz.GEWINDEBOHRER_RECHTS, durchmesser=6, schneiden=3,
                      schneidenlaenge=25, steigung=1.0)  # fmt: skip
gewinde.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.GEWINDEBOHREN, vc=10.0, fz=0.33)]
user_asset_store.set_dir(pathlib.Path(tempfile.mkdtemp()))
ue.uebergeben(wz.Bibliothek([fraeser, bohrer, gewinde]))
doc = FreeCAD.newDocument("EbeneR")
objekt = doc.addObject("Part::Feature", "Teil")
objekt.Shape = platte
doc.recompute()
job = PathJob.Create("Job", [objekt])
job.Stock.ExtZpos = 1.0
doc.recompute()
tc1, tc5, tc7 = (js.controller_ohne_transaktion(doc, job, w, w.schnittwerte[wz.ALLE][0])
                 for w in (fraeser, bohrer, gewinde))  # fmt: skip
neben = bh.lege_an(job, tc5, [loch(12)])
gewinden = gw.lege_an(job, tc7, [loch(12)])
doc.recompute()


def r_werte(op):
    return {round(c.Parameters["R"], 3) for c in op.Path.Commands if "R" in c.Parameters}


for op in (neben, gewinden):
    pruefe(r_werte(op) == {24.0}, f"{op.Label}: R {r_werte(op)}, soll 24")
job.Stock.ExtZpos = 11.0  # 10 mm höher: Oberkante 31
for op in (neben, gewinden):
    op.touch()
doc.recompute()
oben = pf.rohteil_von_oben(job)[-1]
print(ascii(f"Rohteil bis {oben}: R {r_werte(neben)}, {r_werte(gewinden)}"))
for op in (neben, gewinden):
    pruefe(
        r_werte(op) == {34.0},
        f"{op.Label}: Rohteil bis {oben}, R {r_werte(op)} – Eilgang ins Material",
    )

from camaddon import r_ebene

pruefe(not r_ebene.problems(job), f"gemeldet, obwohl R stimmt: {r_ebene.problems(job)}")
name = bh.name_r(gewinden)
gewinden.setExpression(name, None)
setattr(gewinden, name, 24.0)
doc.recompute()
gemeldet = r_ebene.problems(job)
pruefe([op.Name for op, _werte in gemeldet] == [gewinden.Name] and gemeldet[0][1] == (24.0, 31.0),
       f"R 24 unter der Oberkante 31: {[(o.Label, w) for o, w in gemeldet]}")  # fmt: skip
pruefe(
    "24" in r_ebene.text(*gemeldet[0]) and "31" in r_ebene.text(*gemeldet[0]), "Text ohne Zahlen"
)
r_ebene.lift(gewinden)
doc.recompute()
pruefe(not r_ebene.problems(job) and r_werte(gewinden) == {34.0}, f"gehoben: {r_werte(gewinden)}")
# In der Tasche, nach dem Räumen: R 8 liegt über dem Grund 5 – Absicht, keine Meldung.
ra.lege_an(job, tc1, 5.0, 5.0, 0.0, flaechen=[boden])
doc.recompute()
unten = gw.lege_an(job, tc7, [loch(50)])
unten.setExpression(bh.name_r(unten), None)
setattr(unten, bh.name_r(unten), 8.0)
doc.recompute()
pruefe(r_werte(unten) == {8.0} and not r_ebene.problems(job),
       f"R 8 in der gefrästen Tasche: {r_ebene.problems(job)}")  # fmt: skip
if fehler:
    raise AssertionError("\n".join(fehler))
print("OK", os.path.basename(__file__))
