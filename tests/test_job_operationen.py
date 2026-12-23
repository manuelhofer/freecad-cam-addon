# Prüft camaddon/job_operationen.py: Operationen in Untergruppen des Jobs (FreeCAD ab dem Wochen-Build
# 2026-12-23) zählen überall mit. Eine Platte mit Kontur, Entgraten und noch einer Kontur; dann kommen
# die ersten zwei in eine Gruppe in einer Gruppe. Programm, Kollisionsprüfung und Materialstand müssen
# dasselbe sehen wie vorher, und Verschieben im Cockpit darf keine Gruppe auflösen.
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

from camaddon import entgraten as eg
from camaddon import job_operationen as jo
from camaddon import job_schnittwerte as js
from camaddon import kontur as ko
from camaddon import materialstand as mst
from camaddon import postprozessor as pp
from camaddon import reichweite as rw
from camaddon import sprache
from camaddon import uebergabe_werkzeuge as ue
from camaddon import werkzeuge as wz

fehler = []
V = FreeCAD.Vector


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


sprache.setze_sprache("de")
user_asset_store.set_dir(pathlib.Path(tempfile.mkdtemp()))
fraeser = wz.standardwerkzeug()
fase = wz.Werkzeug(
    nummer=3, name="Fase 90", art=wz.FASENFRAESER, durchmesser=10.0, schneiden=2,
    schneidenlaenge=5.0, spitzenwinkel=90.0, spitzen_d=0.0, schneidstoff=wz.VHM,
)  # fmt: skip
fase.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.FASEN, vc=100.0, fz=0.05)]
ue.uebergeben(wz.Bibliothek([fraeser, fase]))

doc = FreeCAD.newDocument("Gruppen")
teil = doc.addObject("Part::Feature", "Platte")
teil.Shape = Part.makeBox(80, 50, 20).cut(Part.makeBox(30, 50, 8, V(0, 0, 12)))
doc.recompute()
job = PathJob.Create("Job", [teil])
doc.recompute()
tc = js.controller_ohne_transaktion(doc, job, fraeser, next(iter(fraeser.schnittwerte.values()))[0])
tc3 = js.controller_ohne_transaktion(doc, job, fase, fase.schnittwerte[wz.ALLE][0])
flaechen = teil.Shape.Faces
wand = next(
    f"Face{i + 1}"
    for i, f in enumerate(flaechen)
    if abs(f.CenterOfMass.x - 30) < 0.1 and f.BoundBox.XLength < 1e-6
)
oben = next(f"Face{i + 1}" for i, f in enumerate(flaechen) if f.CenterOfMass.z > 19.9)
a = ko.lege_an(job, tc, 5.0, 3.0, flaechen=[wand])
b = eg.lege_an(job, tc3, flaechen=[oben])
c = ko.lege_an(job, tc, 4.0, 3.0, flaechen=[wand])
doc.recompute()


def gesehen():
    """Was die einzelnen Teile des Addons vom Job sehen."""
    stand = mst.fuer(job)
    return {
        "operationen_von": [o.Name for o in jo.operationen_von(job)],
        "Kollisionsprüfung": [o.Name for o in rw._operationen(job)],
        "Programm": [[str(x) for x in s.befehle] for s in pp.abschnitte(job)],
        "Materialstand": None if stand is None else round(float(stand.quader.h.sum()), 3),
    }


vorher = gesehen()
pruefe(vorher["operationen_von"] == [a.Name, b.Name, c.Name], f"ohne Gruppen: {vorher}")
pruefe(sum(map(len, vorher["Programm"])) > 20, "das Programm ist leer")
pruefe(all(op.Path.Size > 5 for op in (a, b, c)), "eine Operation hat keine Bahn")
pruefe(jo.operationen_von(None) == [] and jo.job_von(teil) is None, "ohne Job nicht leer")

# --- a und b in eine Gruppe in einer Gruppe ---------------------------------------------------
aussen = doc.addObject("App::DocumentObjectGroup", "Aussen")
innen = doc.addObject("App::DocumentObjectGroup", "Innen")
job.Operations.Group = [aussen, c]
aussen.Group = [innen]
innen.Group = [a, b]
doc.recompute()
nachher = gesehen()
for name, wert in vorher.items():
    pruefe(wert == nachher[name], f"{name}: mit Untergruppen anders als ohne")
for op in (a, b, c):
    pruefe(jo.job_von(op) == job, f"{op.Name}: Job nicht gefunden")

# --- Verschieben wie im Cockpit: innerhalb der Gruppe, dann über ihre Grenze ------------------
jo.verschiebe_neben(job, a, b, dahinter=True)
pruefe([o.Name for o in innen.Group] == [b.Name, a.Name], "Tausch innerhalb der Gruppe")
jo.verschiebe_neben(job, c, a, dahinter=False)
pruefe([o.Name for o in jo.operationen_von(job)] == [b.Name, c.Name, a.Name], "über die Grenze")
pruefe([o.Name for o in job.Operations.Group] == [aussen.Name], "c liegt noch oben")
jo.verschiebe_neben(job, c, b, dahinter=False)
pruefe([o.Name for o in jo.operationen_von(job)] == [c.Name, b.Name, a.Name], "ganz nach vorn")

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
