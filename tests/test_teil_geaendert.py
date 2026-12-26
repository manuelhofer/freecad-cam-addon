# Prüft den Modellstand im Job: Wird das Teil oder das Rohteil geändert, sagt „Programm schreiben“,
# welche Bearbeitungen noch vom alten Stand sind, und „Neu rechnen“ bringt sie nach – Flächen,
# Endtiefe, Tiefe der Bohrungen und Gewinde, Ebene R, Höhen der Leerfahrt. Bis 0.464.11 rechnete
# FreeCAD die Fräsoperationen nicht neu, bohrte aber mit der alten Tiefe und der alten Ebene R.
# Platte 100 × 80 × 20, Tasche bis z 10, vier Kernlöcher Ø 5 für M6, 12 tief (Spitze 118°).
# Nicht geändert (speichern, laden, neu rechnen, Rückgängig, zweites Dokument): keine Meldung.
# Nur bewegt (Nullpunkt gesetzt, gedreht, andere Rundachse): Die Flächen behalten ihre Namen. Eine
# feste Starttiefe geht nie mit einem tieferen Boden hinab: Darüber stünde noch Material.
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

from camaddon import bohren as bh
from camaddon import gewinde as gw
from camaddon import job_schnittwerte as js
from camaddon import job_zero, r_ebene, sprache
from camaddon import leerfahrt as lf
from camaddon import modellstand as mds
from camaddon import raeumen as ra
from camaddon import senken as sk
from camaddon import uebergabe_werkzeuge as ue
from camaddon import vierachs_achsen as va
from camaddon import vierachs_plan as vp
from camaddon import vierachs_rohteil as vr
from camaddon import werkzeuge as wz

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


V = FreeCAD.Vector
sprache.setze_sprache("de")
SPITZE = 2.5 / math.tan(math.radians(59))


def platte(hoehe=20.0, boden=10.0, rund=0.0, tief=12.0, anders=None):
    k = Part.makeBox(100, 80, hoehe)
    if rund:
        k = k.makeFillet(rund, [e for e in k.Edges if abs(e.Length - hoehe) < 1e-9][:3])
    k = k.cut(Part.makeBox(50, 40, 60, V(10, 30, boden)))
    for i, x in enumerate((20, 40, 60, 80)):
        t = anders if anders and i == 3 else tief
        loch = Part.makeCylinder(2.5, 60, V(x, 12, hoehe - t))
        kegel = Part.makeCone(0, 2.5, SPITZE, V(x, 12, hoehe - t - SPITZE))
        k = k.cut(loch.fuse(kegel))
    return k.removeSplitter()


def namen(form, radius):
    return [f"Face{i + 1}" for i, f in enumerate(form.Faces)
            if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - radius) < 1e-6]  # fmt: skip


def boden(form, z=10.0):
    return next(f"Face{i + 1}" for i, f in enumerate(form.Faces)
                if abs(f.BoundBox.ZMax - z) < 1e-6 and abs(f.BoundBox.ZMin - z) < 1e-6)  # fmt: skip


fraeser = wz.standardwerkzeug()
einsatz = next(e for e in fraeser.schnittwerte[wz.ALLE] if e.art == wz.SCHRUPPEN)
bohrer = wz.Werkzeug(nummer=5, name="Bohrer 5", art=wz.BOHRER, durchmesser=5, schneiden=2,
                     schneidenlaenge=40, spitzenwinkel=118.0)  # fmt: skip
bohrer.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.BOHREN, vc=80.0, fz=0.05)]
anbohrer = wz.Werkzeug(nummer=6, name="Anbohrer", art=wz.NC_ANBOHRER, durchmesser=8, schneiden=2,
                       schneidenlaenge=20, spitzenwinkel=90.0)  # fmt: skip
anbohrer.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.BOHREN, vc=60.0, fz=0.04)]
gewinde = wz.Werkzeug(nummer=7, name="M6", art=wz.GEWINDEBOHRER_RECHTS, durchmesser=6, schneiden=3,
                      schneidenlaenge=15, steigung=1.0)  # fmt: skip
gewinde.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.GEWINDEBOHREN, vc=10.0, fz=0.33)]
user_asset_store.set_dir(pathlib.Path(tempfile.mkdtemp()))
ue.uebergeben(wz.Bibliothek([fraeser, bohrer, anbohrer, gewinde]))
doc = FreeCAD.newDocument("Geaendert")
objekt = doc.addObject("Part::Feature", "Teil")
alt = platte()
objekt.Shape = alt
doc.recompute()
job = PathJob.Create("Job", [objekt])
job.Stock.ExtZpos = 1.0
doc.recompute()
tc1, tc5, tc6, tc7 = (js.controller_ohne_transaktion(doc, job, w, w.schnittwerte[wz.ALLE][0]
                                                     if w is not fraeser else einsatz)
                      for w in (fraeser, bohrer, anbohrer, gewinde))  # fmt: skip
loch = namen(alt, 2.5)
raeumen = ra.lege_an(job, tc1, 4.0, 5.0, 0.0, flaechen=[boden(alt)])
leer = lf.lege_an(job, raeumen)
zentrieren = sk.zentrieren_anlegen(job, tc6, loch)
bohren = bh.lege_an(job, tc5, loch)
gewinden = gw.lege_an(job, tc7, loch)
vorbohren = bh.an_stellen_anlegen(job, tc5, [(30.0, 50.0, 10.0)], "Vorbohren")[0]
doc.recompute()
NAMEN = {k: v.Name for k, v in {"raeumen": raeumen, "leer": leer, "zentrieren": zentrieren, "bohren": bohren,
                                    "gewinden": gewinden, "vorbohren": vorbohren}.items()}  # fmt: skip


def ops():
    return {k: doc.getObject(n) for k, n in NAMEN.items()}


def tiefen():
    return {k: round(float(o.FinalDepth), 3) for k, o in ops().items()}


def r_werte(op):
    return {round(c.Parameters["R"], 3) for c in op.Path.Commands if "R" in c.Parameters}


def zeilen():
    alt_, unbekannt = mds.outdated(js.jobs(doc)[0])
    return [o.Label for o in alt_], [o.Label for o in unbekannt]


vorher = tiefen()
print(ascii(f"Tiefen: {vorher}, R {r_werte(bohren)} {r_werte(gewinden)}"))
pruefe(
    vorher["raeumen"] == 10.0 and vorher["leer"] == 10.0 and vorher["bohren"] == 8.0, f"{vorher}"
)
pruefe(r_werte(bohren) == {24.0} or not bohren.PeckEnabled, f"R {r_werte(bohren)}")
pruefe(r_werte(gewinden) == {24.0}, f"R Gewinde {r_werte(gewinden)}")

# --- Nichts geändert: keine Meldung -------------------------------------------------------------
pruefe(zeilen() == ([], []), f"gleich nach dem Anlegen: {zeilen()}")
for o in doc.Objects:
    o.touch()
doc.recompute()
pruefe(zeilen() == ([], []), f"alles neu berechnet: {zeilen()}")
zweites = FreeCAD.newDocument("Zweites")
zweites.addObject("Part::Feature", "Teil").Shape = platte(boden=5.0)
zweites.recompute()
pruefe(zeilen() == ([], []), f"zweites Dokument: {zeilen()}")
FreeCAD.closeDocument(zweites.Name)
datei = os.path.join(tempfile.mkdtemp(), "geaendert.FCStd")
doc.saveAs(datei)
FreeCAD.closeDocument(doc.Name)
doc = FreeCAD.openDocument(datei)
pruefe(zeilen() == ([], []), f"nach dem Laden: {zeilen()}")
for o in doc.Objects:
    o.touch()
doc.recompute()
pruefe(zeilen() == ([], []), f"geladen und neu berechnet: {zeilen()}")
objekt = doc.getObject("Teil")
job = js.jobs(doc)[0]
doc.UndoMode = 1


def aendere(form):
    doc.openTransaction("Teil")
    objekt.Shape = form
    doc.recompute()
    doc.commitTransaction()


def neu_rechnen():
    doc.openTransaction("Neu rechnen")
    mds.recalculate(job)
    doc.recompute()
    doc.commitTransaction()


aendere(platte(boden=6.0))
pruefe(len(zeilen()[0]) == 6, f"Tasche tiefer: {zeilen()}")
doc.undo()
doc.recompute()
pruefe(zeilen() == ([], []), f"zurückgenommen: {zeilen()}")
aendere(platte(boden=6.0))
neu_rechnen()
nachher = tiefen()
pruefe(nachher["raeumen"] == 6.0 and nachher["leer"] == 6.0 and nachher["bohren"] == 8.0,
       f"Tasche tiefer: {nachher}")  # fmt: skip
z = min(c.Parameters["Z"] for c in ops()["raeumen"].Path.Commands if "Z" in c.Parameters)
pruefe(abs(z - 6.0) < 1e-6, f"Räumen geht bis {z}")
pruefe(mds.cannot_follow(ops()["vorbohren"], job) and zeilen()[0] == ["Vorbohren"], f"{zeilen()}")
doc.undo()  # „Neu rechnen“ und dann die Änderung zurück: wieder wie vorher
doc.undo()
doc.recompute()
pruefe(zeilen() == ([], []) and tiefen() == vorher, f"beides zurück: {zeilen()}, {tiefen()}")
doc.removeObject(NAMEN.pop("vorbohren"))

# --- Platte 6 dicker, die Ecken verrundet (alle Nummern anders) ---------------------------------
neu = platte(hoehe=26.0, boden=10.0, rund=5.0)
aendere(neu)
neu_rechnen()
nachher = tiefen()
print(
    ascii(
        f"6 dicker, verrundet: {nachher}, R {r_werte(ops()['bohren'])} {r_werte(ops()['gewinden'])}"
    )
)
pruefe(zeilen() == ([], []), f"danach: {zeilen()}")
pruefe(nachher["raeumen"] == 10.0, f"Räumen {nachher}")
for k in ("zentrieren", "bohren", "gewinden"):
    pruefe(
        abs(nachher[k] - vorher[k] - 6.0) < 1e-3, f"{k}: {vorher[k]} -> {nachher[k]}, soll 6 höher"
    )
    namen_neu = [n for _m, liste in ops()[k].Base for n in liste]
    pruefe(sorted(namen_neu) == sorted(namen(neu, 2.5)), f"{k}: Bohrungen {namen_neu}")
pruefe(r_werte(ops()["gewinden"]) == {30.0}, f"R Gewinde {r_werte(ops()['gewinden'])}, soll 30")
pruefe(not r_ebene.problems(job), f"{r_ebene.problems(job)}")

# --- Eine Bohrung flacher als die anderen: Sie wird nicht zu tief gebohrt, sondern gemeldet --------
aendere(platte(hoehe=26.0, boden=10.0, rund=5.0, anders=8.0))
neu_rechnen()
o = ops()["bohren"]
pruefe(len(mds.lost(o)) == 1 and sum(len(n) for _m, n in o.Base) == 3,
       f"eine flacher: {mds.lost(o)}, {o.Base}")  # fmt: skip
x = {
    round(c.Parameters["X"])
    for c in o.Path.Commands
    if c.Name in ("G81", "G83") and "X" in c.Parameters
}
pruefe(80 not in x, f"bohrt die flachere mit: {x}")
doc.undo()
doc.undo()
doc.recompute()

# --- Nur das Rohteil höher: R geht mit; keine Meldung -------------------------
job.Stock.ExtZpos = 11.0
doc.recompute()
neu_rechnen()
pruefe(r_werte(ops()["gewinden"]) == {40.0}, f"Rohteil höher: R {r_werte(ops()['gewinden'])}")
pruefe(zeilen() == ([], []), f"Rohteil höher, neu gerechnet: {zeilen()}")
pruefe(not r_ebene.problems(job), f"Rohteil höher: {r_ebene.problems(job)}")

# --- Ältere Datei: unbekannt, nicht „geändert“ ----------------------------------------------------
o = ops()["raeumen"]
o.Modellstand = ""
pruefe(zeilen() == ([], [o.Label]), f"ohne Modellstand: {zeilen()}")
neu_rechnen()
pruefe(zeilen() == ([], []), f"ohne Modellstand, neu gerechnet: {zeilen()}")
FreeCAD.closeDocument(doc.Name)


# --- Alle Bohrungen weg: Sie bleiben gewählt und werden gemeldet ----------------------------------
def neuer_job(form):
    global doc, objekt, job
    doc = FreeCAD.newDocument("Geaendert2")
    doc.UndoMode = 1
    objekt = doc.addObject("Part::Feature", "Teil")
    objekt.Shape = form
    doc.recompute()
    job = PathJob.Create("Job", [objekt])
    job.Stock.ExtZpos = 1.0
    doc.recompute()
    return js.controller_ohne_transaktion(doc, job, fraeser, einsatz), js.controller_ohne_transaktion(
        doc, job, bohrer, bohrer.schnittwerte[wz.ALLE][0])  # fmt: skip


tc1, tc5 = neuer_job(alt)
bohren = bh.lege_an(job, tc5, loch)
doc.recompute()
aendere(Part.makeBox(100, 80, 20).cut(Part.makeBox(50, 40, 60, V(10, 30, 10))).cut(
    Part.makeCylinder(4, 60, V(90, 70, 5))))  # fmt: skip
neu_rechnen()
# FreeCAD setzt „?“ vor Namen, die es selbst nicht mehr findet.
gewaehlt = [n.lstrip("?") for _m, ns in bohren.Base for n in ns]
pruefe(gewaehlt == loch, f"alle weg: Base {bohren.Base}")
pruefe(len(mds.lost(bohren)) == 4 and mds.still_lost(bohren, job), f"alle weg: {mds.lost(bohren)}")
aendere(platte(tief=14.0))  # wieder da, 2 tiefer
pruefe(not mds.still_lost(bohren, job) and zeilen()[0] == [bohren.Label], f"wieder da: {zeilen()}")
neu_rechnen()
pruefe(not mds.lost(bohren) and abs(float(bohren.FinalDepth) - 6.0) < 1e-3 and zeilen() == ([], []),
       f"wieder da: bis {bohren.FinalDepth}, soll 6; {mds.lost(bohren)}, {zeilen()}")  # fmt: skip


# --- Nur bewegt: Teil und Rohteil 20 tiefer und zur Seite, dann gekippt ---------------------------
def z_werte(op):
    return [c.Parameters["Z"] for c in op.Path.Commands if "Z" in c.Parameters]


def bewege(lage):
    for o in (job.Model.Group[0], job.Stock):
        o.Placement = lage.multiply(o.Placement)
    doc.recompute()


FreeCAD.closeDocument(doc.Name)
for weg in ("Nullpunkt", "Lage"):
    tc1, tc5 = neuer_job(alt)
    raeumen = ra.lege_an(job, tc1, 4.0, 5.0, 0.0, flaechen=[boden(alt)])
    bohren = bh.lege_an(job, tc5, loch)
    doc.recompute()
    vorher = z_werte(raeumen), z_werte(bohren)
    if weg == "Nullpunkt":  # wie FreeCADs „Nullpunkt setzen“; ältere FreeCAD kennen ihn nicht
        if not hasattr(job, "Zero"):
            FreeCAD.closeDocument(doc.Name)
            continue
        job.Zero.Placement.Base = V(50, 40, 20)
        PathJob.carryOperationsToZero(job, FreeCAD.Placement(V(-50, -40, -20), FreeCAD.Rotation()))
        job_zero.reset_zero(job)
        pruefe(zeilen() == ([], []), f"Nullpunkt gesetzt: {zeilen()}")
    else:
        bewege(FreeCAD.Placement(V(-50, -40, -20), FreeCAD.Rotation()))
        pruefe(len(zeilen()[0]) == 2, f"Teil bewegt: {zeilen()}")
        neu_rechnen()
        pruefe(zeilen() == ([], []), f"Teil bewegt, neu gerechnet: {zeilen()}")
    pruefe(list(raeumen.Flaechen) == [boden(alt)] and not mds.lost(raeumen) and not mds.lost(bohren),
           f"{weg}: {list(raeumen.Flaechen)}, {mds.lost(raeumen)}, {mds.lost(bohren)}")  # fmt: skip
    for name, op, davor in zip(("Räumen", "Bohren"), (raeumen, bohren), vorher, strict=True):
        jetzt = z_werte(op)
        pruefe(len(jetzt) == len(davor) and abs(min(jetzt) - min(davor) + 20) < 1e-6
               and abs(max(jetzt) - max(davor) + 20) < 1e-6,
               f"{weg}, {name}: {len(davor)} Sätze {min(davor)} … {max(davor)}"
               f" -> {len(jetzt)} Sätze {min(jetzt)} … {max(jetzt)}")  # fmt: skip
    if weg == "Lage":  # gekippt: die Bohrungen liegen quer – gewählt bleiben sie
        bewege(FreeCAD.Placement(V(), FreeCAD.Rotation(V(1, 0, 0), 90)))
        neu_rechnen()
        pruefe([n for _m, ns in bohren.Base for n in ns] == loch and mds.still_lost(bohren, job),
               f"gekippt: {bohren.Base}, {mds.lost(bohren)}")  # fmt: skip
    FreeCAD.closeDocument(doc.Name)


# --- Tasche in der Tasche: Die innere startet fest am Boden der äußeren ----------------------------
def stufen(innen, aussen=20.0):
    k = Part.makeBox(120, 100, 30).cut(Part.makeBox(110, 90, 40, V(5, 5, aussen)))
    return k.cut(Part.makeBox(70, 60, 40, V(25, 20, innen)))


tc1, _tc5 = neuer_job(stufen(14))
ra.lege_an(job, tc1, 3.0, 5.0, 0.0, flaechen=[boden(stufen(14), 20.0)])
innen, mit_boden, oben = (
    ra.lege_an(job, tc1, 3.0, 5.0, 0.0, flaechen=[boden(stufen(14), 14.0)]) for _i in range(3)
)
for op, start in ((innen, 20.0), (mit_boden, 15.0), (oben, 31.0)):
    op.setExpression("StartDepth", None)
    op.StartDepth = start
mds.start_from_floor(mit_boden)  # wie die Wand unten nach dem Hobeln
doc.recompute()
aendere(stufen(6))
neu_rechnen()
starts = [float(o.StartDepth) for o in (innen, mit_boden, oben)]
pruefe(starts == [20.0, 7.0, 31.0], f"innen 8 tiefer: Start {starts}, soll 20, 7, 31")


def erste_lage(op):
    """Die höchste Tiefe, in der waagrecht gefräst wird."""
    z, hoehen = None, set()
    for c in op.Path.Commands:
        davor, z = z, c.Parameters.get("Z", z)
        if c.Name == "G1" and z == davor and {"X", "Y"} & set(c.Parameters):
            hoehen.add(z)
    return max(hoehen)


z = erste_lage(innen)
pruefe(17.0 - 1e-6 <= z < 20.0, f"innen: erste Lage auf {z}, Material steht bis 20, Zustellung 3")
job.Stock.ExtZpos = 5.0
doc.recompute()
neu_rechnen()
pruefe(float(oben.StartDepth) == 35.0 and float(innen.StartDepth) == 20.0,
       f"Rohteil 4 höher: Start {oben.StartDepth}, soll 35; {innen.StartDepth}")  # fmt: skip
FreeCAD.closeDocument(doc.Name)

# --- Andere Rundachse: Das Teil dreht sich, „Plan indexiert“ behält seine Fläche --------------------
welle = Part.makeCylinder(30, 100, V(), V(1, 0, 0)).cut(Part.makeBox(40, 60, 20, V(30, -30, 22)))
doc = FreeCAD.newDocument("Welle")
objekt = doc.addObject("Part::Feature", "Welle")
objekt.Shape = welle
doc.recompute()
stirn = next(f for f in welle.Faces if vr.ist_eben(f) and vr.aussennormale(f).x > 0.999)
achse = va.zugewiesen("A")
lage = vr.berechne(objekt.Shape, stirn, achse, durchmesser=60)
job = vr.richte_ein(doc, objekt, lage, vr.Stange(60.0, frei_hinten=17.5), achse)
tc1 = js.controller_ohne_transaktion(doc, job, fraeser, einsatz)
plan = vp.lege_an(job, tc1, achse, 3.0, 3.0, 0.0, flaechen=[boden(welle, 22.0)])
doc.recompute()
vorher = plan.Path.Size
vr.auf_achse_umstellen(job, va.zugewiesen("C"))
pruefe(vorher > 100 and abs(plan.Path.Size - vorher) < 5 and not mds.lost(plan),
       f"Rundachse umgestellt: {vorher} -> {plan.Path.Size} Sätze, verloren {mds.lost(plan)}")  # fmt: skip
if fehler:
    raise AssertionError("\n".join(fehler))
print("OK", os.path.basename(__file__))
