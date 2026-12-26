# Prüft die Prüfsumme eines Körpers (form_signatur) und das Rohteil als Körper im Materialstand:
# Zwei Rohteile mit gleichem Volumen und gleichem Kasten, aber der Tasche an anderer Stelle, hatten
# bis 0.464.11 dieselbe Kennung – das Räumen rechnete nach dem Tausch nicht neu und fuhr im Eilgang
# durch Material. Sie übersteht Speichern und Laden, auch bei einem Maß genau auf der Grenze des
# Rundens (1/64 Zoll = 0,396875 mm).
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

from camaddon import gui_materialstand as gms
from camaddon import job_schnittwerte as js
from camaddon import materialstand as mst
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

# --- Im Job: das Rohteil ist ein Körper mit einer Tasche -----------------------------------------
teil = Part.makeBox(100, 60, 10)


def roh(x):
    return Part.makeBox(100, 60, 20).cut(Part.makeBox(30, 40, 10, V(x, 10, 10)))


fraeser = wz.standardwerkzeug()
einsatz = next(e for e in fraeser.schnittwerte[wz.ALLE] if e.art == wz.SCHRUPPEN)
user_asset_store.set_dir(pathlib.Path(tempfile.mkdtemp()))
ue.uebergeben(wz.Bibliothek([fraeser]))
doc = FreeCAD.newDocument("Rohteil")
objekt = doc.addObject("Part::Feature", "Teil")
objekt.Shape = teil
rohteil = doc.addObject("Part::Feature", "Rohteil")
rohteil.Shape = roh(5)
doc.recompute()
job = PathJob.Create("Job", [objekt])
job.Stock = rohteil
doc.recompute()
tc = js.controller_ohne_transaktion(doc, job, fraeser, einsatz)
oben = next(
    f"Face{i + 1}" for i, f in enumerate(job.Model.Group[0].Shape.Faces) if f.BoundBox.ZMin > 9.9
)
op = ra.lege_an(job, tc, 4.0, 5.0, 0.0, flaechen=[oben])
doc.recompute()
gms.nachrechnen(doc)
links = mst._rohteil_kennung(job)
bahn = op.Path.toGCode()
pruefe(op.Path.Size > 10 and op.Materialstand, f"Räumen: {op.Path.Size} Sätze")
pruefe(not gms.nachrechnen(doc), "ohne Änderung nachgerechnet")
rohteil.Shape = roh(65)  # gleiches Volumen, gleicher Kasten
doc.recompute()
rechts = mst._rohteil_kennung(job)
print(links, "->", rechts)
pruefe(links != rechts, "Tasche im Rohteil versetzt: dieselbe Kennung")
gms.nachrechnen(doc)
pruefe(op.Path.toGCode() != bahn, "Tasche im Rohteil versetzt: Räumen fährt noch die alte Bahn")
rohteil.Shape = roh(5)
doc.recompute()
pruefe(mst._rohteil_kennung(job) == links, "dieselbe Form, andere Kennung")
datei = os.path.join(tempfile.mkdtemp(), "rohteil.FCStd")
doc.saveAs(datei)
FreeCAD.closeDocument(doc.Name)
doc = FreeCAD.openDocument(datei)
pruefe(mst._rohteil_kennung(js.jobs(doc)[0]) == links, "nach Speichern und Laden andere Kennung")
FreeCAD.closeDocument(doc.Name)

# --- Die Prüfsumme selbst -------------------------------------------------------------------------
from camaddon import form_signatur as fs

zoll = Part.makeBox(0.396875, 10, 10)
schief = Part.makeBox(0.396875 + 2e-12, 10, 10)
pruefe(fs.same(fs.signature(zoll), fs.signature(schief)) and fs.key(zoll) == fs.key(schief), "1/64")
pruefe(fs.same(fs.signature(teil), fs.signature(teil.copy())), "Kopie anders")
flacher = Part.makeBox(100, 60, 9.99)
pruefe(not fs.same(fs.signature(teil), fs.signature(flacher)), "0,01 flacher: gleich")
pruefe(not fs.same(fs.signature(roh(5)), fs.signature(roh(5.05))), "0,05 versetzt: gleich")
pruefe(fs.key(roh(5)) != fs.key(roh(5.05)), "0,05 versetzt: gleicher Schlüssel")
if fehler:
    raise AssertionError("\n".join(fehler))
print("OK", os.path.basename(__file__))
