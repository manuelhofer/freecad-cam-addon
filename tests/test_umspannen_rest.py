# SPDX-License-Identifier: LGPL-2.1-or-later
"""Umspannen: Welche Wände der ersten Aufspannung gehören noch in die zweite?
(materialstand.rest_neben_waenden, gui_bearbeitung_beta._in_aufspannungen_davor)

Platte 120 × 80 × 25, unten ringsum Fase 1, 4 × Ø 9 durch, Rohteil 1 mm größer ringsum. Die
Kontur der ersten Aufspannung endet an der Oberkante der Fase (Z 1): Neben den Außenwänden steht
danach noch Rohteil von Z −1 bis Z 1, das nach dem Umspannen das Planfräsen nicht nimmt (es geht
nur bis an den alten Teilboden). Bis zum Fund des Zweiflers (Alltagsteile Runde 2, 2026-11-28)
strich die zweite Aufspannung die Außenwände trotzdem – ringsum blieb ein Bund 1 × 1 mm stehen.
Die Bohrungen (nicht gebohrt: darin steht noch alles) sind eingeschlossen: Das nehmen die
Flächen der zweiten Aufspannung selbst. Ohne Fase (Kontur bis unter den Teilboden) ist keine Wand
mehr offen.

Ohne Oberfläche: freecadcmd tests/test_umspannen_rest.py
"""

import os
import pathlib
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import FreeCAD
import Part
import Path.Main.Job as PathJob
from Path.Tool.camassets import user_asset_store

from camaddon import job_schnittwerte as js
from camaddon import kontur as ko
from camaddon import materialstand as mst
from camaddon import sprache
from camaddon import uebergabe_werkzeuge as ue
from camaddon import werkzeuge as wz

fehler = []
V = FreeCAD.Vector
sprache.setze_sprache("de")
user_asset_store.set_dir(pathlib.Path(tempfile.mkdtemp()))
fraeser = wz.standardwerkzeug()
ue.uebergeben(wz.Bibliothek([fraeser]))
einsatz = next(e for e in fraeser.schnittwerte[wz.ALLE] if e.art == wz.SCHRUPPEN)


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


def platte(fase):
    form = Part.makeBox(120, 80, 25)
    if fase:
        unten = [k for k in form.Edges if abs(k.BoundBox.ZMax) < 1e-6]
        form = form.makeChamfer(1.0, unten)
    for x, y in ((12, 12), (108, 12), (12, 68), (108, 68)):
        form = form.cut(Part.makeCylinder(4.5, 25, V(x, y, 0)))
    return form.removeSplitter()


def waende_und_bohrungen(form):
    waende, bohrungen = [], []
    for i, f in enumerate(form.Faces):
        if isinstance(f.Surface, Part.Plane) and abs(f.normalAt(0, 0).z) < 1e-6:
            waende.append(f"Face{i + 1}")
        elif isinstance(f.Surface, Part.Cylinder):
            bohrungen.append(f"Face{i + 1}")
    return waende, bohrungen


def job_mit_kontur(name, form):
    doc = FreeCAD.newDocument(name)
    objekt = doc.addObject("Part::Feature", name)
    objekt.Shape = form
    doc.recompute()
    job = PathJob.Create("Job", [objekt])
    for ext in ("ExtXneg", "ExtXpos", "ExtYneg", "ExtYpos", "ExtZneg", "ExtZpos"):
        setattr(job.Stock, ext, 1.0)
    doc.recompute()
    tc = js.controller_ohne_transaktion(doc, job, fraeser, einsatz)
    doc.recompute()
    waende, bohrungen = waende_und_bohrungen(job.Model.Group[0].Shape)
    op = ko.lege_an(job, tc, einsatz.ap, einsatz.ae, flaechen=waende)
    doc.recompute()
    return job, op, waende, bohrungen


# Mit Fase: Die Kontur endet an der Fase, die vier Außenwände bleiben offen.
job, op, waende, bohrungen = job_mit_kontur("MitFase", platte(True))
tiefste = min(float(c.Parameters["Z"]) for c in op.Path.Commands if "Z" in c.Parameters)
pruefe(len(waende) == 4 and len(bohrungen) == 4, f"Flächen: {waende} {bohrungen}")
pruefe(tiefste > 0.5, f"Kontur mit Fase bis Z {tiefste:.2f} – die Prüfung braucht den Rand")
offen = mst.rest_neben_waenden(job, waende + bohrungen)
pruefe(offen == set(waende), f"mit Fase offen: {sorted(offen)}, Wände {waende}")

# Ohne Fase: Die Kontur geht bis an den Teilboden – nichts mehr offen.
job, op, waende, bohrungen = job_mit_kontur("OhneFase", platte(False))
tiefste = min(float(c.Parameters["Z"]) for c in op.Path.Commands if "Z" in c.Parameters)
offen = mst.rest_neben_waenden(job, waende + bohrungen)
pruefe(not offen, f"ohne Fase (Kontur bis Z {tiefste:.2f}) offen: {sorted(offen)}")

if fehler:
    raise AssertionError("\n".join(fehler))
print("OK test_umspannen_rest")
