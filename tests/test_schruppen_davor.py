# Prüft, dass 3D-Schlichten, Bleistift, Entgraten und Dichtnut hobeln neu rechnen, wenn davor eine
# Bearbeitung ausfällt oder flacher wird (materialstand.remember_key, gui_materialstand) – bis
# 0.464.11 blieb ihr Eilgang auf der alten Tiefe im vollen Material. Und dass es gesagt wird, wenn das
# Schruppen davor fehlt (schruppen_fehlt).
# Klotz 100 × 60 × 30: eine Tasche 20 tief, darin eine Kuppel (oben z 20), daneben auf einem Absatz
# (z 20) ein Zapfen 12 × 30 (oben z 24); das Rohteil bis z 30. Davor: 3D-Schruppen der Kuppel,
# Planfräsen des Zapfens. Kugel Ø 6 und Fasenfräser.
# Abgeschaltet, flacher, umgestellt: neu gerechnet, kein schneller Weg im Material, Meldung – wieder
# eingeschaltet wie vorher. Ein angestelltes 3D-Schlichten hängt nicht am Material: nicht neu.
import math
import os
import pathlib
import sys
import tempfile

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import numpy as np
import Part
import Path.Main.Job as PathJob
from Path.Tool.camassets import user_asset_store

from camaddon import bleistift as bsop
from camaddon import entgraten as eg
from camaddon import gui_materialstand as gms
from camaddon import hobeln as hop
from camaddon import hobeln_bahn as hb
from camaddon import job_schnittwerte as js
from camaddon import kontur as ko
from camaddon import materialstand as mst
from camaddon import planfraesen as pf
from camaddon import raeumen as ra
from camaddon import schlichten3d as s3
from camaddon import schruppen3d as r3op
from camaddon import schruppen_fehlt as sf
from camaddon import sprache
from camaddon import uebergabe_werkzeuge as ue
from camaddon import vierachs_schlichten as vs
from camaddon import werkzeuge as wz
from camaddon.job_operationen import verschiebe_neben

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


V = FreeCAD.Vector
sprache.setze_sprache("de")


def schnell_im_material(job, op):
    """So tief (mm) fährt die Werkzeugmitte schneller als im Schnitt in Material – das vor `op`, ohne
    was sie selbst bis dahin weggenommen hat."""
    q = mst._kopie(mst.fuer(job, vor=op)).quader
    form = vs.form_des_controllers(op.ToolController)
    tief, ort, vorschub, von, bis = 0.0, None, 0.0, [], []
    schnitt = 1.2 * float(op.ToolController.HorizFeed)
    for c in op.Path.Commands:
        if c.Name not in ("G0", "G00", "G1", "G01", "G2", "G02", "G3", "G03"):
            continue
        p = c.Parameters
        vorschub = p.get("F", vorschub)
        neu = [p.get(a, ort[k] if ort else None) for k, a in enumerate("XYZ")]
        if ort is None or None in ort or None in neu:
            ort = neu
            continue
        if c.Name not in ("G0", "G00") and vorschub <= schnitt:
            von.append(ort)
            bis.append(neu)
        else:
            if von:
                q.fahre_stuecke(von, bis, form)
                von, bis = [], []
            for t in np.linspace(0, 1, max(2, int(math.dist(ort, neu) / 0.5))):
                x, y, z = (a + (b - a) * t for a, b in zip(ort, neu, strict=True))
                i = round((x - q.x[0]) / (q.x[1] - q.x[0]))
                j = round((y - q.y[0]) / (q.y[1] - q.y[0]))
                if 0 <= i < len(q.x) and 0 <= j < len(q.y) and np.isfinite(q.h[i, j]):
                    tief = max(tief, float(q.h[i, j] - z))
        ort = neu
    return tief


platte = Part.makeBox(100, 60, 30).cut(Part.makeBox(50, 50, 20, V(5, 5, 10)))
platte = platte.fuse(
    Part.makeSphere(25, V(30, 30, -5)).common(Part.makeBox(60, 60, 15, V(0, 0, 10)))
)
platte = platte.cut(Part.makeBox(30, 60, 10, V(70, 0, 20)))
platte = platte.fuse(Part.makeBox(12, 30, 4, V(80, 15, 20))).removeSplitter()
kuppel = [f"Face{i + 1}" for i, f in enumerate(platte.Faces) if isinstance(f.Surface, Part.Sphere)]
oben = [f"Face{i + 1}" for i, f in enumerate(platte.Faces)
        if abs(f.BoundBox.ZMin - 24) < 1e-6 and abs(f.BoundBox.ZMax - 24) < 1e-6]  # fmt: skip
waende = [f"Face{i + 1}" for i, f in enumerate(platte.Faces)
          if abs(f.BoundBox.ZMax - 24) < 1e-6 and f.BoundBox.ZMin < 23]  # fmt: skip
fraeser = wz.standardwerkzeug()
einsatz = next(e for e in fraeser.schnittwerte[wz.ALLE] if e.art == wz.SCHRUPPEN)
kugel = wz.Werkzeug(nummer=3, name="Kugel", art=wz.KUGELFRAESER, durchmesser=6, schneiden=2,
                    schneidenlaenge=15)  # fmt: skip
kugel.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.SCHLICHTEN, ae=0.3, ap=0.3, vc=150.0, fz=0.05)]
fase = wz.Werkzeug(nummer=5, name="Fase", art=wz.FASENFRAESER, durchmesser=8, schneiden=4,
                   schneidenlaenge=4, spitzenwinkel=90.0)  # fmt: skip
fase.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.FASEN, ae=0.5, ap=0.5, vc=100.0, fz=0.04)]
user_asset_store.set_dir(pathlib.Path(tempfile.mkdtemp()))
ue.uebergeben(wz.Bibliothek([fraeser, kugel, fase]))
doc = FreeCAD.newDocument("Davor")
objekt = doc.addObject("Part::Feature", "Teil")
objekt.Shape = platte
doc.recompute()
job = PathJob.Create("Job", [objekt])
job.Stock.ExtZpos = 0.0
doc.recompute()
tc1, tc3, tc5 = (
    js.controller_ohne_transaktion(doc, job, w, w.schnittwerte[wz.ALLE][0] if w is not fraeser
                                   else einsatz)
    for w in (fraeser, kugel, fase)
)  # fmt: skip
schruppen = r3op.lege_an(job, tc1, 4.0, 3.0, 0.3, flaechen=kuppel)
planen = pf.lege_an(job, tc1, 5.0, 6.0, 0.0, flaechen=oben)
doc.recompute()
bleistift = bsop.lege_an(job, tc3, flaechen=kuppel)
schlichten = s3.lege_an(job, tc3, 0.02, flaechen=kuppel)
entgraten = eg.lege_an(job, tc5, 0.5, 0.5, flaechen=waende)
gekippt = s3.lege_an(job, tc3, 0.05, flaechen=kuppel, name="Gekippt")
s3.stelle_an(gekippt, True)
doc.recompute()
fertig = {"3D-Schlichten": schlichten, "Bleistift": bleistift, "Entgraten": entgraten}
gms.nachrechnen(doc)
pruefe(not gms.nachrechnen(doc), "ohne Änderung nachgerechnet")
pruefe(gekippt.Materialstand == mst.INDEPENDENT, f"gekippt: {gekippt.Materialstand[:40]}")
bahn_vorher = {n: op.Path.toGCode() for n, op in fertig.items()}
for name, op in fertig.items():
    pruefe(op.Path.Size > 6, f"{name}: keine Bahn")
    pruefe(op.Materialstand == mst.kennung_vor(job, op), f"{name}: Kennung nicht gemerkt")
    pruefe(schnell_im_material(job, op) < 0.3, f"{name}: schnell {schnell_im_material(job, op)}")
    pruefe(sf.missing(op) == 0.0, f"{name}: meldet fehlendes Schruppen ({sf.missing(op)})")


zuletzt = dict(bahn_vorher)


def nach(was, welche, meldet=None):
    """Nach der Änderung `was`: `welche` haben eine andere Bahn, nirgends schnell im Material."""
    alt = {n: round(schnell_im_material(job, fertig[n]), 1) for n in fertig}
    neu = gms.nachrechnen(doc)
    print(ascii(f"{was}: angefasst {[n for n, o in fertig.items() if 'Touched' in o.State]}, neu "
                f"{[o.Label for o in neu]}, Sätze { {n: o.Path.Size for n, o in fertig.items()} }"))  # fmt: skip
    gleich = [n for n in welche if fertig[n].Path.toGCode() == zuletzt[n]]
    pruefe(not gleich, f"{was}: noch die alte Bahn: {gleich}")
    zuletzt.update({n: o.Path.toGCode() for n, o in fertig.items()})
    pruefe(all(o.Materialstand == mst.kennung_vor(job, o) for o in fertig.values()),
           f"{was}: Kennung alt")  # fmt: skip
    pruefe(gekippt not in neu, f"{was}: das angestellte Schlichten unnötig neu gerechnet")
    jetzt = {n: round(schnell_im_material(job, fertig[n]), 1) for n in fertig}
    print(ascii(f"{was}: schnell im Material {alt} -> {jetzt}, fehlt "
                f"{ {n: sf.missing(o) for n, o in fertig.items()} }"))  # fmt: skip
    pruefe(max(jetzt.values()) < 0.3, f"{was}: noch schnell im Material {jetzt}")
    if meldet is not None:
        gemeldet = {n for n, o in fertig.items() if sf.missing(o)}
        pruefe(gemeldet == set(meldet), f"{was}: Schruppen fehlt vor {gemeldet}, nicht {meldet}")
    return alt


schruppen.Active = False
doc.recompute()
alt = nach("Schruppen aus", ["3D-Schlichten", "Bleistift"], ["3D-Schlichten", "Bleistift"])
pruefe(alt["Bleistift"] > 1.0, f"die alte Bahn war gar nicht gefährlich: {alt}")
schruppen.Active = True
doc.recompute()
nach("Schruppen an", ["3D-Schlichten", "Bleistift"], [])
pruefe(all(fertig[n].Path.toGCode() == bahn_vorher[n] for n in fertig), "danach nicht wie vorher")
schruppen.Aufmass = 7.0
doc.recompute()
nach("Schruppen flacher", ["3D-Schlichten", "Bleistift"], ["3D-Schlichten", "Bleistift"])
schruppen.Aufmass = 0.3
doc.recompute()
nach("Schruppen wieder tief", ["3D-Schlichten", "Bleistift"], [])
verschiebe_neben(job, planen, entgraten, dahinter=True)
doc.recompute()
nach("Planfräsen umgestellt", [], [])
doc.removeObject(schruppen.Name)
doc.recompute()
nach("Schruppen gelöscht", ["3D-Schlichten", "Bleistift"], ["3D-Schlichten", "Bleistift"])
FreeCAD.closeDocument(doc.Name)

# --- Dichtnut hobeln: ohne das Fräsen davor keine Bahn ------------------------------------------
aussen = Part.Face(Part.Wire([Part.makeCircle(29.5)]))
nutring = aussen.cut(Part.Face(Part.Wire([Part.makeCircle(26.5)]))).extrude(V(0, 0, 2))
nutring.translate(V(0, 0, 8))
deckel = Part.makeBox(100, 80, 10, V(-50, -40, 0)).cut(nutring).removeSplitter()
klein = wz.Werkzeug(nummer=2, name="Fräser Ø 1,5", art=wz.SCHAFTFRAESER, durchmesser=1.5,
                    schneiden=2, schneidenlaenge=8)  # fmt: skip
klein.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.SCHRUPPEN, ae=0.3, ap=2.0, vc=80.0, fz=0.02)]
nut = hb.hobelnuten(deckel)[0]
stoss = hop.werkzeug_vorschlag([nut])
stoss.nummer = 7
wz.Bibliothek([klein, stoss]).speichern()  # die Klinge liest sie aus der Werkzeugverwaltung
ue.uebergeben(wz.Bibliothek([klein, stoss]))
doc = FreeCAD.newDocument("Hobeln")
objekt = doc.addObject("Part::Feature", "Deckel")
objekt.Shape = deckel
doc.recompute()
job = PathJob.Create("Job", [objekt])
job.Stock.ExtZpos = 0.0
doc.recompute()
tc2 = js.controller_ohne_transaktion(doc, job, klein, klein.schnittwerte[wz.ALLE][0])
ra.lege_an(job, tc2, 2.0, 0.3, 0.0, flaechen=[nut.name], boden_rest=((nut.name, 0.2),))
rand = [w for w in nut.flaechen if w != nut.name]
wand = ko.lege_an(job, tc2, 2.0, 0.1, 0.0, True, 0.1, flaechen=rand,
                  waende_rest=tuple((w, 0.2) for w in rand))  # fmt: skip
doc.recompute()
hobeln = hop.lege_an(job, hop.controller(doc, job, stoss), [nut.name], vorgefraest=True)
doc.recompute()
gms.nachrechnen(doc)
pruefe(hobeln.Nuten == 1, f"Hobeln: {hobeln.Nuten} Nuten")
pruefe(hobeln.Materialstand == mst.kennung_vor(job, hobeln), "Hobeln: Kennung nicht gemerkt")
for op in js.operationen(job)[:-1]:
    op.Active = False
doc.recompute()
neu = gms.nachrechnen(doc)
pruefe(hobeln in neu and hobeln.Nuten == 0, f"Hobeln in die volle Nut: {hobeln.Nuten} Nuten")
pruefe(not any(c.Name == "G1" for c in hobeln.Path.Commands), "Hobeln: noch eine Bahn")

if fehler:
    raise AssertionError("\n".join(fehler))
print("OK", os.path.basename(__file__))
