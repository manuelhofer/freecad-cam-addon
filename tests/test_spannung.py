# Prüft „von unten gespannt“ (spannung.py; Spezifikation Strategien S3h, Manuel 2026-10-01: „so
# viel steckt im Schraubstock – die Prüfung … meldet jede Bahn darunter“): ein Block 40 × 30 × 20,
# Rohteil 1 mm rundum (unten Z −1), 5 mm gespannt (bis Z 4). Eine Kontur außen um das Rohteil bis
# Z 2 ragt dort neben das Rohteil – gemeldet; eine Tasche innen bis Z 2 nicht; ein Bohrzyklus bis
# Z −3 fährt unter das Rohteil – gemeldet als „unter“; ein Bogen, dessen Enden innen liegen, der
# aber in der Mitte hinausragt, zählt. Ohne Eintrag: nichts. „Auf der Maschine prüfen“ nennt die
# Sätze unter den Hinweisen; die Backen (vorn und hinten, 5 mm hoch) sind ein Körper, und die
# Kollision meldet die Kontur an ihnen.
import os
import sys

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import Part

from camaddon import beispielmaschine, spannung, sprache
from camaddon import reichweite as rw

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


sprache.setze_sprache("de")

import Path.Main.Job as PathJob  # noqa: E402
import Path.Op.Custom as PathCustom  # noqa: E402

doc = FreeCAD.newDocument("Spannung")
teil = doc.addObject("Part::Feature", "Block")
teil.Shape = Part.makeBox(40, 30, 20)
doc.recompute()
job = PathJob.Create("Job", [teil])
doc.recompute()
box = job.Stock.Shape.BoundBox
pruefe(abs(box.ZMin + 1.0) < 1e-6 and abs(box.XMin + 1.0) < 1e-6, f"Rohteil {box}")


def operation(name, gcode):
    op = PathCustom.Create(name)
    op.Gcode = gcode
    return op


r = float(getattr(job.Tools.Group[0].Tool.Diameter, "Value", 5.0)) / 2
kontur = operation(
    "Kontur",
    ["G0 X-5 Y-5 Z25", f"G1 X{-1 - r + 0.5} Y-5 Z2", "G1 X45 Y-5", "G0 Z25"],
)
tasche = operation("Tasche", ["G0 X20 Y15 Z25", "G1 Z2", "G1 X25", "G0 Z25"])
bohren = operation("Bohren", ["G0 X20 Y15 Z25", "G81 X20 Y15 Z-3 R3 F100", "G80", "G0 Z25"])
# Ein Halbkreis um (20, 15) mit Radius 16: Anfang und Ende bei y 15 innen, oben bei y 31 + r draußen.
bogen = operation("Bogen", ["G0 X4 Y15 Z25", "G1 Z3", "G2 X36 Y15 I16 J0", "G0 Z25"])
doc.recompute()

pruefe(spannung.pruefen(job) == [], f"ohne Eintrag: {spannung.pruefen(job)}")
spannung.setze(job, 5.0)
pruefe(abs(spannung.gespannt(job) - 5.0) < 1e-9, f"gespannt: {spannung.gespannt(job)}")
saetze = spannung.pruefen(job)
print("\n".join(ascii(s) for s in saetze))
pruefe(any("„Kontur“" in s and "neben dem Rohteil" in s and "Z 2" in s for s in saetze), "Kontur")
pruefe(not any("„Tasche“" in s for s in saetze), "Tasche innen gemeldet")
pruefe(any("„Bohren“" in s and "unter das Rohteil" in s and "Z −3" in s for s in saetze), "Bohren")
pruefe(any("„Bogen“" in s and "neben dem Rohteil" in s for s in saetze), "Bogen")
pruefe(len(saetze) == 3, f"{len(saetze)} Sätze")

# Im Fenster „Auf der Maschine prüfen“: unter den Hinweisen.
asm, ma = beispielmaschine.fraesmaschine()
ergebnis = rw.Pruefung(asm, ma).pruefe_job(job)
pruefe(all(s in ergebnis.hinweise for s in saetze), f"Hinweise der Prüfung: {ergebnis.hinweise}")

# Die Backen: vorn und hinten (Y) am Rohteil, so lang wie es, 5 mm hoch ab seiner Unterseite.
backen = spannung.schraubstock(job)
pruefe(backen is not None and len(backen.Solids) == 2, f"Backen: {backen}")
if backen is not None:
    b = backen.BoundBox
    soll = (box.XMin, box.YMin - spannung.BACKE, box.ZMin, box.XMax, box.YMax + spannung.BACKE)
    ist = (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax)
    pruefe(
        all(abs(x - y) < 1e-6 for x, y in zip(ist, soll, strict=True))
        and abs(b.ZMax - (box.ZMin + 5.0)) < 1e-6,
        f"Backen bei {b}",
    )

# Die Kollision kennt sie: Die Kontur fährt im Vorschub in die vordere Backe; die Tasche nicht.
from camaddon import abfahren as ab  # noqa: E402
from camaddon import kollision as kb  # noqa: E402

for op in (tasche, bohren, bogen):
    op.Active = False
doc.recompute()
pruefung = rw.Pruefung(asm, ma)
nullpunkt = rw.nullpunkt(job)
fahrt = ab.abfahrt(pruefung, job, nullpunkt)
kollision = kb.kollision(fahrt, job, nullpunkt)
befunde = [(x.a, x.b, x.beruehrung) for x in kollision.befunde]
print(ascii(befunde))
pruefe(
    any(x.b == "der Schraubstock" and x.beruehrung and not x.eilgang for x in kollision.befunde),
    f"Kollision mit dem Schraubstock: {[x.text() for x in kollision.befunde]}",
)
for op in (tasche, bohren, bogen):
    op.Active = True
doc.recompute()

# Wieder 0: nichts mehr – auch kein Schraubstock.
spannung.setze(job, 0.0)
pruefe(spannung.pruefen(job) == [], "nach 0 noch Sätze")
pruefe(spannung.schraubstock(job) is None, "nach 0 noch Backen")

# --- Ein runder Rohling im Dreibackenfutter (W-021): ein Zylinder Ø 60 × 20 um eine Scheibe Ø 50,
# 5 mm gespannt. Die Backen: drei, je 120° versetzt, innen am Umfang (r 30), 5 mm hoch; darunter
# das Futter Ø 125 × 66 (Ø 60 + 2 × 25 Backe passt nicht in Ø 100) – der Nullpunkt-Vorschlag hebt
# den Rohling um 66 mm. Eine Bahn
# in der Ecke des Kastens um den Zylinder bis Z 2 ragt über den Kreis – gemeldet als „im
# Dreibackenfutter“ (nach dem Kasten läge sie drin); eine Bahn innen nicht.
import Path.Main.Stock as PathStock  # noqa: E402

doc2 = FreeCAD.newDocument("SpannungRund")
scheibe = doc2.addObject("Part::Feature", "Scheibe")
scheibe.Shape = Part.makeCylinder(25, 20)
doc2.recompute()
job2 = PathJob.Create("Job", [scheibe])
FreeCAD.setActiveDocument(doc2.Name)
alt_rohteil = job2.Stock
job2.Stock = PathStock.CreateCylinder(
    job2, 30.0, 20.0, FreeCAD.Placement(FreeCAD.Vector(0, 0, 0), FreeCAD.Rotation())
)
doc2.removeObject(alt_rohteil.Name)
doc2.recompute()
spannung.setze(job2, 5.0)
backen2 = spannung.schraubstock(job2)
pruefe(backen2 is not None and len(backen2.Solids) == 4, "nicht Futter und drei Backen")
if backen2 is not None:
    zylinder = Part.makeCylinder(30, 20)
    futter, *drei = sorted(backen2.Solids, key=lambda k: -k.Volume)
    pruefe(
        all(b.common(zylinder).Volume < 1e-3 and b.distToShape(zylinder)[0] < 1e-6 for b in drei),
        "Backen nicht am Umfang",
    )
    pruefe(abs(backen2.BoundBox.ZMax - 5.0) < 1e-6, f"Backen {backen2.BoundBox}")
    fb = futter.BoundBox
    pruefe(
        abs(fb.XLength - 125.0) < 1e-6 and abs(fb.ZMax) < 1e-6 and abs(fb.ZMin + 66.0) < 1e-6,
        f"Futter {fb}",
    )
    pruefe(futter.common(zylinder).Volume < 1e-3, "Futter im Rohling")
from camaddon import reichweite as rw  # noqa: E402

pruefe(
    abs(rw.vorschlag_nullpunkt(job2).z - 66.0) < 1e-6, f"Nullpunkt {rw.vorschlag_nullpunkt(job2)}"
)
pruefe(
    spannung.futter_masse(10.0) == (80.0, 50.0) and spannung.futter_masse(200.0)[1] == 120.0, "Maße"
)
r2 = float(getattr(job2.Tools.Group[0].Tool.Diameter, "Value", 5.0)) / 2
FreeCAD.setActiveDocument(doc2.Name)
# In der Ecke des Kastens um den Zylinder (25, 25): draußen am Kreis – gemeldet; mitten drin nicht.
aussen = operation("Aussen", ["G0 X40 Y40 Z25", "G1 X25 Y25 Z2", "G0 Z25"])
innen = operation("Innen", ["G0 X10 Y10 Z25", "G1 X5 Y5 Z2", "G0 Z25"])
doc2.recompute()
saetze2 = spannung.pruefen(job2)
pruefe(
    any("Dreibackenfutter" in t and "Aussen" in t for t in saetze2)
    and not any("Innen" in t for t in saetze2),
    f"rund: {saetze2}",
)

# --- Eine geschwenkte Ebene: der Fräser liegt, seine Schneide reicht unter die Spitze -------------
# Würfel 60 (Z −60 … 0), eine Bahn an der Seite +X, die Spitze 2 mm im Teil, von neben dem Teil
# quer hinüber. Bis dahin zählte nur die Mitte der Spitze: bei 90° mit Ø 16 „bis Z −45“, die
# Schneide reicht bis −53, und die Backe bis −50 fiel nicht auf.
import math  # noqa: E402
import types  # noqa: E402

from camaddon import einrichtblatt as eb  # noqa: E402
from camaddon import fraeserform as ff  # noqa: E402
from camaddon import schwenken as sw  # noqa: E402
from camaddon import vierachs_operation as vo  # noqa: E402

V = FreeCAD.Vector
doc3 = FreeCAD.newDocument("SpannungEbene")
wuerfel = doc3.addObject("Part::Feature", "Wuerfel")
wuerfel.Shape = Part.makeBox(60, 60, 60, V(-30, -30, -60))
doc3.recompute()
job3 = PathJob.Create("Job", [wuerfel])
for name in ("ExtXneg", "ExtXpos", "ExtYneg", "ExtYpos", "ExtZneg", "ExtZpos"):
    setattr(job3.Stock, name, 0.0)
ebene3 = PathJob.Create("Ebene", [wuerfel])
for name, art in (("Grundjob", "App::PropertyLink"), ("Ebene", "App::PropertyPlacement"),
                  ("Rundachsen", "App::PropertyString")):  # fmt: skip
    ebene3.addProperty(art, name, "CAM-Addon")
ebene3.Grundjob = job3
doc3.recompute()
seite3 = PathCustom.Create("Seite", parentJob=ebene3)
tc3 = seite3.ToolController


def in_der_ebene(neigung, durchmesser, z_mitte, spanntiefe, quer=40.0, tief=2.0):
    """(Z neben dem Rohteil, Sätze der Prüfung) – die Spitze an der Seite bei (30, ±quer, z_mitte),
    `tief` unter der Ebene, die um `neigung` gegen die Waagerechte liegt."""
    winkel = math.radians(neigung)
    lage = sw.ebene(V(math.sin(winkel), 0, math.cos(winkel)), V(30, 0, z_mitte))
    ebene3.Ebene = lage
    a, b = (lage.inverse().multVec(V(30, y, z_mitte)) for y in (-quer, quer))
    tc3.Tool.Diameter = durchmesser
    seite3.Gcode = [
        f"G0 X{a.x} Y{a.y} Z6",
        f"G1 X{a.x} Y{a.y} Z{-tief}",
        f"G1 X{b.x} Y{b.y} Z{-tief}",
        f"G0 X{b.x} Y{b.y} Z6",
    ]
    doc3.recompute()
    spannung.setze(job3, spanntiefe)
    neben = spannung.neben_dem_rohteil(job3)
    return (neben[0][1] if neben else None), spannung.pruefen(job3)


pruefe(sw.ist_ebene(ebene3), "Ebene nicht erkannt")
for neigung, durchmesser, z_mitte, spanntiefe, soll, meldet in (
    (90, 16, -45, 10, -53.0, True), (90, 20, -45, 14, -55.0, True), (90, 50, -32, 10, -57.0, True),
    (45, 16, -45, 8, -45 - 1.41421 - 5.65685, True),  # 0,07 mm unter der Backe (−52)
    (30, 16, -45, 8, -45 - 1.73205 - 4.0, False),
    (0, 16, -45, 8, -47.0, False),  # senkrecht: wie bisher die Spitze
):  # fmt: skip
    ist, gemeldet = in_der_ebene(neigung, durchmesser, z_mitte, spanntiefe)
    print(neigung, durchmesser, ist, len(gemeldet))
    pruefe(ist is not None and abs(ist - soll) < 1e-3, f"{neigung}°, Ø {durchmesser}: {ist}")
    pruefe(bool(gemeldet) == meldet, f"{neigung}°, Ø {durchmesser}: {gemeldet}")
# Die Mitte über, die Schneide unter der Unterkante (−60): bis an die Unterkante, nicht „keine Zeile“.
ist, gemeldet = in_der_ebene(90, 16, -55, 3)
pruefe(ist is not None and abs(ist + 60.0) < 1e-6, f"unter der Unterkante: {ist}")
pruefe(any("unter das Rohteil" in s and "Z −63" in s for s in gemeldet), f"{gemeldet}")
satz3, _hinweis = eb.neben_text(ebene3.Grundjob, {}, sprache.tr)
pruefe("bis an die Unterkante" in satz3, f"Einrichtblatt: {satz3!r}")
# Ein Loch in der Seite, die Spitze 20 mm im Teil: Neben dem Teil liegt nur noch der Schaft.
ist, gemeldet = in_der_ebene(90, 16, -30, 25, quer=0.0, tief=20.0)
pruefe(ist is not None and abs(ist + 38.0) < 1e-3 and gemeldet, f"Schaft: {ist}, {gemeldet}")
# Kugel: R · (1 − cos) statt R · sin; Eckradius dazwischen; ohne bekannte Form wie ein Schaftfräser.
echt = vo.form_des_controllers
halb = math.sqrt(0.5)
for form, soll in (
    (ff.kugel(8.0), 8.0 * (1 - halb)), (ff.scheibe(8.0), 8.0 * halb), (None, 8.0 * halb),
    (ff.torus(8.0, 2.0), 6.0 * halb + 2.0 * (1 - halb)),
):  # fmt: skip
    vo.form_des_controllers = lambda _tc, form=form: form
    ist = spannung._unter_der_spitze(types.SimpleNamespace(ToolController=None), 8.0, halb, halb)
    pruefe(abs(ist - soll) < 0.02, f"45°, {form}: {ist:.3f} statt {soll:.3f}")
vo.form_des_controllers = echt
FreeCAD.closeDocument(doc3.Name)

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
