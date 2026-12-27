# Prüft die Kollision ohne Oberfläche (W-001, Stufe 4c; kollision.py) an der
# Beispiel-Fräse mit zwei Spanneisen und einem Teil 100 × 60 × 20 mit Tasche
# (x 30…70, y 15…45, Boden bei Z 5). Von Hand nachgerechnet:
# - frei in der Tasche: nichts;
# - Schneide 5 mm lang, Schaft so dick wie die Schneide, an der Taschenwand: der
#   Schaft berührt das Teil; mit Schaft Ø 4 bleibt 0,5 mm – eine Warnung;
# - Eilgang quer durchs Teil: Schneide und Schaft berühren es, „im Eilgang“;
# - Eilgang nach einem Vorschub: der Rückzug vom Taschenboden ist kein Befund, der Eilgang
#   hinunter auf den Boden schon;
# - Eilgang durchs Rohteil, das über der Tasche noch steht (mit rohteil=True wie im Fenster):
#   ein Befund mit der Tiefe; im Vorschub hinab nicht; steht eine Achse am Anschlag, sagt der
#   Befund es dazu;
# - Halter, Schaft oder Hals im Rohteil, das noch steht (Nut 45 tief, Halter Ø 40): 40 mm heraus 5 mm
#   darin, 50 mm und in einer breiten Tasche frei; ein Hals dicker als die Nut; an der Stange; knapp
#   neben einer Wand die richtige Ausspannung; die Nase der Spindel; ein Schaft 0,3 mm dicker als die
#   Schneide; ein Winkelkopf daneben, und ein Rechenfehler dort lässt die anderen Befunde stehen;
# - Halter ER16 (Mutter Ø 28) bei 80 mm Länge ab Spindelnase, 1 mm zu tief neben
#   der Tasche: Der Halter berührt das Teil;
# - kurzes Werkzeug (25 mm) neben dem rechten Spanneisen (die Schraube 60 mm hoch, oben bei
#   Z 59): Die Spindel setzt bei Z 34 auf (Berührung), 4 mm darüber nur mit
#   Warnabstand 5 eine Warnung;
# - Paare, die sich in der Grundstellung berühren (Führungen), prüft es nicht,
#   ohne Hinweis, wenn sie an einem Gelenk hängen; Abbrechen geht;
# - die Schneide nach Art: beim Lollipop eine Kugel, der Hals ab ihrer Mitte; beim
#   Nutenfräser so hoch wie die Schneidenbreite (ein Scheibenfräser nur aus CAM: wie
#   das Blatt); sonst ein Drehkörper aus der Stirn (W-003 V5e) – Kugel-, Torus-, Konik-,
#   Fasen-, Radien- und Planfräser, der Kern überall 0,05 mm innen;
# - ein Kugelfräser Ø 5, über die Kante der Tasche gerollt (die Kugel berührt sie nur),
#   fährt nicht ins Teil – der Zylinder mit D stäke dort 0,5 mm darin; 0,5 mm tiefer schon;
# - ein Futter rund um die Achse bewegt sich beim Drehen nicht, eines mit Backen schon.
import math
import os
import sys
from types import SimpleNamespace

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import numpy as np
import Part

from camaddon import abfahren as ab
from camaddon import beispielmaschine, sprache
from camaddon import fraeserform as ff
from camaddon import halter as hl
from camaddon import kollision as kb
from camaddon import maschine as mschn
from camaddon import reichweite as rw
from camaddon import werkzeuge as wz

sprache.setze_sprache("de")
V = FreeCAD.Vector
fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


asm, ma = beispielmaschine.fraesmaschine()
p = rw.Pruefung(asm, ma)

import Path.Main.Job as PathJob
import Path.Op.Custom as PathCustom

teil = FreeCAD.newDocument("Teil")
koerper = teil.addObject("Part::Feature", "Taschenteil")
koerper.Shape = Part.makeBox(100, 60, 20).cut(Part.makeBox(40, 30, 15, FreeCAD.Vector(30, 15, 5)))
teil.recompute()
job = PathJob.Create("Job", [koerper])
op = PathCustom.Create("Eigene")
teil.recompute()
nullpunkt = rw.vorschlag_nullpunkt(job)
pruefe(tuple(nullpunkt) == (-50, -30, 1), f"Nullpunkt: {nullpunkt}")


def pruefen(bahn, werkzeug, warnabstand=kb.WARNABSTAND, fortschritt=None, vorschlagen=False):
    """Die Bahn mit diesem Werkzeug (T1 in der Werkzeugverwaltung) abfahren und prüfen. Ohne
    `vorschlagen` das Werkzeug allein, wenn es keinen Halter hat (nicht im vorgeschlagenen)."""
    op.Gcode = bahn
    teil.recompute()
    bibliothek = wz.Bibliothek([werkzeug])
    bibliothek.halter_vorschlagen = vorschlagen
    if werkzeug.halter:
        halter = wz.Bibliothek().neuer_halter("er16")
        halter.kennung = werkzeug.halter
        bibliothek.halter.append(halter)
    fahrt = ab.abfahrt(p, job, nullpunkt, bibliothek)
    return kb.kollision(fahrt, job, nullpunkt, bibliothek, warnabstand, fortschritt)


def paare(ergebnis):
    return {(b.a, b.b, b.beruehrung, b.eilgang) for b in ergebnis.befunde}


def t1(**masse):
    """T1 wie das Werkzeug des Jobs (Ø 5): Schneide 5 mm, Gesamtlänge 50 mm – oder anders."""
    werte = {"nummer": 1, "durchmesser": 5.0, "schneidenlaenge": 5.0, "gesamtlaenge": 50.0}
    werte.update(masse)
    return wz.Werkzeug(**werte)


# --- Frei in der Tasche: nichts ------------------------------------------------------------
e = pruefen(["G0 X50 Y30 Z30", "G1 Z10 F10", "G0 Z30"], t1())
pruefe(e.befunde == [], f"frei: {[b.text() for b in e.befunde]}")
pruefe(
    e.hinweise
    == [
        "T1: ohne Halter geprüft – den Halter wählst du beim Werkzeug in der " "Werkzeugverwaltung."
    ],
    f"Hinweise: {e.hinweise}",
)
pruefe(e.stellen < 200, f"zu viele Stellen für drei Sätze: {e.stellen}")
# Ohne gewählten Halter prüft sie mit dem vorgeschlagenen (D-23): Schaft Ø 5 → ER16, das
# Werkzeug steht Auskragung 5 + 5 mm heraus – 10 mm über Z10 ist die Mutter noch frei.
e = pruefen(["G0 X50 Y30 Z30", "G1 Z10 F10", "G0 Z30"], t1(), vorschlagen=True)
pruefe(
    len(e.hinweise) == 1
    and e.hinweise[0].startswith("T1: mit dem vorgeschlagenen Halter")
    and "ER16" in e.hinweise[0],
    f"Hinweise mit Vorschlag: {e.hinweise}",
)
print(ascii(f"mit Vorschlag: {sorted(paare(e))}"))

# --- An der Taschenwand: der Schaft --------------------------------------------------------
e = pruefen(["G0 X50 Y30 Z30", "G1 Z8 F10", "G1 X67.5"], t1())
pruefe(paare(e) == {("der Schaft von T1", "das Teil", True, False)}, f"Wand: {paare(e)}")
if e.befunde:
    b = e.befunde[0]
    pruefe(b.satz == 5 and abs(b.punkt["X"] - 67.5) < 1e-6, f"Stelle: Satz {b.satz}, {b.punkt}")
    pruefe(
        b.text() == "In „Eigene“ berühren sich der Schaft von T1 und das Teil (Satz 5, bei "
        "X 67.5, Y 30, Z 8).",
        f"Satz: {b.text()!r}",
    )
    # Die Stelle in Koordinaten der Assembly: Der Tisch hat die Wand unter die Spindel
    # (x 400) gefahren – sie steht 2,5 mm rechts der Werkzeugachse.
    pruefe(b.stelle is not None and abs(b.stelle.x - 402.5) < 1e-6, f"Kontaktstelle: {b.stelle}")
e = pruefen(["G0 X50 Y30 Z30", "G1 Z8 F10", "G1 X67.5"], t1(schaft=4.0))
pruefe(paare(e) == {("der Schaft von T1", "das Teil", False, False)}, f"Schaft Ø4: {paare(e)}")
if e.befunde:
    pruefe(abs(e.befunde[0].abstand - 0.5) < 1e-6, f"Abstand: {e.befunde[0].abstand}")
    pruefe("kommen sich der Schaft von T1 und das Teil auf 0.50 mm nahe" in e.befunde[0].text(), "")

# --- Eilgang nach dem Vorschub: der Rückzug vom Boden ist keiner, der Weg hinunter schon ----
for bahn in (
    ["G0 X50 Y30 Z30", "G1 Z5 F10", "G0 Z30"],
    ["G0 X50 Y30 Z30", "G1 Z5.3 F10", "G0 Z30"],
):
    e = pruefen(bahn, t1())
    pruefe(e.befunde == [], f"Rückzug nach {bahn[1]}: {[b.text() for b in e.befunde]}")
e = pruefen(["G0 X50 Y30 Z30", "G1 Z10 F10", "G0 Z5"], t1())
pruefe(
    paare(e) == {("die Schneide von T1", "das Teil", True, True)},
    f"im Eilgang auf den Boden: {paare(e)}",
)

# Aus der Berührung heraus quer durchs fertige Teil: Näher als 0 kommt die Schneide nicht – bis
# 2026-12-26 blieb das grün. Der Kern sagt es, der Rückzug vom Boden und an der Wand hoch bleibt
# frei; Schneide 20 lang, damit nicht der Schaft es meldet. Auch wo die Schneide ins Teil darf.
tief = t1(schneidenlaenge=20.0)
for name, art, bahn, soll in (
    ("Boden, quer", "", ["G1 Z5 F10", "G0 X110"], True),
    ("Boden, quer, hoch", "", ["G1 Z5 F10", "G0 X110", "G0 Z30"], True),
    ("Wand, schräg durch", "", ["G1 Z10 F10", "G1 X67.5", "G0 X110 Z12"], True),
    ("tiefer in den Boden", "", ["G1 Z5 F10", "G0 Z4"], True),
    ("knapp über dem Boden, quer", "", ["G1 Z5.3 F10", "G0 X110"], True),
    ("Entgraten, dann quer", "Deburr", ["G1 Z5 F10", "G0 X110"], True),
    ("an der Wand hoch", "", ["G1 Z5 F10", "G1 X67.5", "G0 Z30"], False),
    ("aus der Gravur heraus", "Engrave", ["G0 X85", "G1 Z19 F10", "G1 X90", "G0 Z30"], False),
    ("Tieflochbohren", "Drilling", ["G0 X85", "G1 Z12 F10", "G0 Z30", "G0 Z12.5", "G1 Z6",
                                    "G0 Z30"], False),
):  # fmt: skip
    op.Gcode = ["G0 X50 Y30 Z30", *bahn]
    teil.recompute()
    bibliothek = wz.Bibliothek([tief])
    bibliothek.halter_vorschlagen = False
    fahrt = ab.abfahrt(p, job, nullpunkt, bibliothek)
    if art:
        fahrt.operationen[0].art = art
    e = kb.kollision(fahrt, job, nullpunkt, bibliothek)
    schneide = [b for b in e.befunde if b.a == "die Schneide von T1" and b.beruehrung]
    pruefe(len(schneide) == (1 if soll else 0), f"{name}: {[b.text() for b in e.befunde]}")
    if soll:
        pruefe(schneide and "im Eilgang" in schneide[0].text(), f"{name}: Satz")
# Derselbe Weg bei anderer Rundachse ist nicht der eigene: Unter A90 liegt dort ein anderes Stück.
welt = SimpleNamespace(_vorschubwege=[], _eigener_zuletzt=False)
for rund, eilgang, soll in ((0.0, False, False), (0.0, True, True), (90.0, True, False)):
    a, b = (
        SimpleNamespace(operation=0, rund={"A": rund}, punkt=(0.0, 0.0, z), eilgang=eilgang)
        for z in (5.0, 1.0)
    )
    pruefe(kb._Welt._eigener_weg(welt, a, b, True) == soll, f"eigener Weg bei A{rund:g}")

# --- Bohren in volles Material des fertigen Teils ---------------------------------------------------
# Bohren darf ins fertige Teil (die Spitze, ein Kernloch) – bis 2026-12-26 blieb deshalb auch ein Loch
# grün, das im Modell gar nicht ist. Jetzt sagt es ein gelber Satz: der Bohrer ohne seine Spitze,
# 0,2 mm kleiner. T1 ist hier ein Bohrer Ø 5; Löcher 15 tief: Ø 5 bei X 85, Ø 4,7 bei X 65, Ø 4 bei
# X 45, bei X 25 keins.
gelocht = FreeCAD.newDocument("Gelocht")
platte = gelocht.addObject("Part::Feature", "Platte")
form = Part.makeBox(100, 60, 20)
for x, d in ((85, 5.0), (65, 4.7), (45, 4.0)):
    form = form.cut(Part.makeCylinder(d / 2, 15, FreeCAD.Vector(x, 30, 5)))
platte.Shape = form
gelocht.recompute()
loch_job = PathJob.Create("Job", [platte])
op = PathCustom.Create("Loch")
gelocht.recompute()
loch_null = rw.vorschlag_nullpunkt(loch_job)
for name, art, werkzeugart, x, tief, soll in (
    ("im Loch", "Drilling", wz.BOHRER, 85, 5.0, False),
    ("im Loch, die ganze Spitze unter dem Grund", "Drilling", wz.BOHRER, 85, 3.4, False),
    ("0,3 mm größer (Kernloch)", "Drilling", wz.BOHRER, 65, 5.0, False),
    ("1 mm größer", "Drilling", wz.BOHRER, 45, 5.0, True),
    ("3 mm daneben", "Drilling", wz.BOHRER, 82, 5.0, True),
    ("kein Loch", "Drilling", wz.BOHRER, 25, 5.0, True),
    ("4 mm tiefer", "Drilling", wz.BOHRER, 85, 1.0, True),
    ("anbohren", "Drilling", wz.NC_ANBOHRER, 25, 17.0, False),
    ("Gewinde", "Tapping", wz.BOHRER, 45, 5.0, False),
):
    op.Gcode = [f"G0 X{x} Y30 Z30", f"G1 Z{tief} F10", "G0 Z30"]
    gelocht.recompute()
    bibliothek = wz.Bibliothek([t1(schneidenlaenge=40.0, art=werkzeugart, spitzenwinkel=118.0)])
    bibliothek.halter_vorschlagen = False
    fahrt = ab.abfahrt(p, loch_job, loch_null, bibliothek)
    fahrt.operationen[0].art = art
    e = kb.kollision(fahrt, loch_job, loch_null, bibliothek)
    saetze = [b.text() for b in e.befunde]
    pruefe(
        [getattr(b, "ins_volle", False) for b in e.befunde] == ([True] if soll else [])
        and not e.beruehrungen
        and (not soll or "bohrt der Bohrer T1 in volles Material" in saetze[0]),
        f"Bohren, {name}: {saetze}",
    )
FreeCAD.closeDocument(gelocht.Name)
FreeCAD.setActiveDocument(teil.Name)
op = next(o for o in job.Operations.Group if o.Label == "Eigene")

# --- Eilgang quer durchs Teil ---------------------------------------------------------------
# 80 mm lang: Die Spindel bleibt weit über den Spanneisen (mit 50 mm käme sie ihnen auf
# 1 mm nahe – das meldete die Prüfung zu Recht).
lang = t1(gesamtlaenge=80.0)
e = pruefen(["G0 X-20 Y30 Z10", "G0 X120"], lang)
pruefe(
    paare(e)
    == {
        ("die Schneide von T1", "das Teil", True, True),
        ("der Schaft von T1", "das Teil", True, True),
    },
    f"Eilgang: {paare(e)}",
)
if e.befunde:
    pruefe("berühren sich im Eilgang" in e.befunde[0].text(), f"{e.befunde[0].text()!r}")
    pruefe(abs(e.befunde[0].punkt["X"] + 2.5) < 0.6, f"erste Berührung bei X {e.befunde[0].punkt}")
# Derselbe Weg im Vorschub durchs volle Material des fertigen Teils: Die Schneide fährt ins
# Teil (Manuels Test, 2026-09-27 – bis dahin galt „im Vorschub schneidet sie“), der Schaft
# berührt.
e = pruefen(["G0 X-20 Y30 Z10", "G1 X120 F10"], lang)
pruefe(
    paare(e)
    == {
        ("die Schneide von T1", "das Teil", True, False),
        ("der Schaft von T1", "das Teil", True, False),
    },
    f"Vorschub: {paare(e)}",
)
ins_teil = [b for b in e.befunde if b.ins_teil]
pruefe(
    len(ins_teil) == 1
    and ins_teil[0].text().startswith("In „Eigene“ fährt die Schneide von T1 ins fertige Teil"),
    f"ins fertige Teil: {[b.text() for b in ins_teil]}",
)
# Schneidet die Schneide nur an der Wand entlang (Abstand 0), fährt sie nicht ins Teil.
e = pruefen(["G0 X50 Y30 Z30", "G1 Z8 F10", "G1 X67.5"], t1(schaft=4.0))
pruefe(not any(b.ins_teil for b in e.befunde), f"an der Wand: {[b.text() for b in e.befunde]}")
# Entgraten darf ins Teil – die Fase steht selten im Modell.
op.Gcode = ["G0 X-20 Y30 Z10", "G1 X120 F10"]
teil.recompute()
fahrt = ab.abfahrt(p, job, nullpunkt, wz.Bibliothek([lang]))
fahrt.operationen[0].art = "Deburr"
e = kb.kollision(fahrt, job, nullpunkt, wz.Bibliothek([lang]))
pruefe(not any(b.ins_teil for b in e.befunde), f"Entgraten: {[b.text() for b in e.befunde]}")

# --- Halter ER16: 1 mm zu tief neben der Tasche ---------------------------------------------
halter = "halter-er16"
e = pruefen(["G0 X60 Y30 Z40", "G1 Z12 F10", "G1 Z9"], t1(laenge_spindelnase=80.0, halter=halter))
name = "der Halter von T1 („Spannzangenfutter ER16 · SK40“)"
pruefe(paare(e) == {(name, "das Teil", True, False)}, f"Halter: {paare(e)}")
if e.befunde:
    pruefe(e.befunde[0].satz == 5, f"Halter: Satz {e.befunde[0].satz}")
    z = e.befunde[0].punkt["Z"]
    pruefe(9 <= z <= 10.1, f"Halter berührt bei Z {z}")
    # Wie weit T1 dort herausstehen müsste (kollision.ausspannung, P-2026-10-11-38): gut 1 mm mehr.
    b = e.befunde[0]
    pruefe(
        b.werkzeug == "T1"
        and 0.5 < b.mindestens - b.heraus < 3.0
        and "bräuchte es mindestens" in b.text(),
        f"Ausspannung: {b.heraus} → {b.mindestens}: {b.text()}",
    )
pruefe(not any("ohne Halter" in h for h in e.hinweise), f"Hinweise: {e.hinweise}")

# --- Kurzes Werkzeug neben dem Spanneisen: die Spindel --------------------------------------
# Das Spanneisen liegt flach auf dem Tisch, die Innenseite 100 mm neben der Mitte des
# Spannplatzes (X 150 im Job), die Schraube 45 mm weiter draußen, oben bei 60 mm über dem
# Tisch: Bei X 150 reicht die Spindel (Ø 90) bis über die Schraube und setzt mit der Nase
# darauf; das Werkzeug selbst fährt über dem Eisen (16 mm) vorbei.
kurz = t1(gesamtlaenge=25.0)
e = pruefen(["G0 X150 Y30 Z70", "G1 Z20 F10"], kurz)
pruefe(paare(e) == {("„Spindel“", "„Spanneisen_rechts“", True, False)}, f"Spindel: {paare(e)}")
if e.befunde:
    z = e.befunde[0].punkt["Z"]
    pruefe(33.5 <= z <= 34.0 + 1e-6, f"Spindel setzt bei Z {z} auf (erwartet knapp unter 34)")
    pruefe(e.befunde[0].satz == 4, f"Spindel: Satz {e.befunde[0].satz}")
# 4 mm darüber: mit Warnabstand 1 nichts, mit 5 eine Warnung (4,00 mm).
e = pruefen(["G0 X150 Y30 Z70", "G1 Z38 F10"], kurz)
pruefe(e.befunde == [], f"4 mm, Warnabstand 1: {paare(e)}")
e = pruefen(["G0 X150 Y30 Z70", "G1 Z38 F10"], kurz, warnabstand=5.0)
pruefe(
    paare(e) == {("„Spindel“", "„Spanneisen_rechts“", False, False)}, f"Warnabstand 5: {paare(e)}"
)
if e.befunde:
    pruefe(abs(e.befunde[0].abstand - 4.0) < 1e-6, f"Abstand: {e.befunde[0].abstand}")


# --- Die Schneide nach Art ---------------------------------------------------------------------
def koerper(werkzeug, laenge=60.0):
    """{Art: Form} der Körper von T1 ohne Halter, die Spitze bei Z −laenge."""
    masse = rw.werkzeugmasse(job.Tools.Group[0], wz.Bibliothek([werkzeug]), laenge)
    return dict(kb.werkzeugkoerper(masse, laenge, None))


def z_von_bis(form):
    return round(form.BoundBox.ZMin, 3), round(form.BoundBox.ZMax, 3)


# Lollipop Ø 5: eine Kugel an der Spitze (Z −60 … −55); der Hals (geschätzt Ø 3, 10 mm)
# beginnt in ihrer Mitte, darüber der Schaft bis zur Gesamtlänge 50.
k = koerper(t1(art=wz.LOLLIPOPFRAESER))
pruefe(set(k) == {kb.SCHNEIDE, kb.HALS, kb.SCHAFT}, f"Lollipop: {set(k)}")
if set(k) == {kb.SCHNEIDE, kb.HALS, kb.SCHAFT}:
    kugel = k[kb.SCHNEIDE]
    pruefe(abs(kugel.Volume - 4 / 3 * math.pi * 2.5**3) < 1e-3, f"Kugel: {kugel.Volume}")
    pruefe(abs(kugel.BoundBox.ZMin + 60) < 1e-2, f"Kugel: {z_von_bis(kugel)}")
    pruefe(z_von_bis(k[kb.HALS]) == (-57.5, -47.5), f"Lollipop, Hals: {z_von_bis(k[kb.HALS])}")
    pruefe(
        z_von_bis(k[kb.SCHAFT]) == (-47.5, -10.0), f"Lollipop, Schaft: {z_von_bis(k[kb.SCHAFT])}"
    )
# Nutenfräser Ø 5: die Scheibe so hoch wie die Schneidenbreite (geschätzt 0,5 mm), der Hals
# (geschätzt Ø 1,5, 1,25 mm), dann der Schaft – nicht 2 × D Schneide.
k = koerper(t1(art=wz.NUTENFRAESER))
pruefe(set(k) == {kb.SCHNEIDE, kb.HALS, kb.SCHAFT}, f"Nutenfräser: {set(k)}")
if set(k) == {kb.SCHNEIDE, kb.HALS, kb.SCHAFT}:
    pruefe(z_von_bis(k[kb.SCHNEIDE]) == (-60.0, -59.5), f"Scheibe: {z_von_bis(k[kb.SCHNEIDE])}")
    pruefe(z_von_bis(k[kb.HALS]) == (-59.5, -58.25), f"Nutenfräser, Hals: {z_von_bis(k[kb.HALS])}")
    pruefe(abs(k[kb.HALS].BoundBox.XLength - 1.5) < 1e-6, "Nutenfräser, Hals-Ø")
# Nur in CAM, nicht in der Werkzeugverwaltung: ein Scheibenfräser so hoch wie das Blatt.
saege = SimpleNamespace(
    Tool=SimpleNamespace(Diameter=50.0, BladeThickness=3.0, ShankDiameter=10.0, Length=40.0),
    ToolNumber=7,
)
m = rw.werkzeugmasse(saege, None, 60.0)
pruefe((m.schneide, m.schaft, m.gesamt, m.kugel) == (3.0, 10.0, 40.0, False), f"Säge: {m}")
pruefe(m.stirn is None, f"Säge ohne ToolBit: Stirn {m.stirn}")

# Die Stirn als Drehkörper: Kugelfräser Ø 5 – Halbkugel und Zylinder bis zur Schneidenlänge 5.
k = koerper(t1(art=wz.KUGELFRAESER))
if kb.SCHNEIDE in k:
    soll = 2 / 3 * math.pi * 2.5**3 + math.pi * 2.5**2 * 2.5
    pruefe(abs(k[kb.SCHNEIDE].Volume - soll) < 1e-6, f"Kugelfräser: {k[kb.SCHNEIDE].Volume}")
    pruefe(z_von_bis(k[kb.SCHNEIDE]) == (-60.0, -55.0), f"Kugelfräser: {z_von_bis(k[kb.SCHNEIDE])}")
# Jede Form: die Schneide gültig von der Spitze bis zur Schneidenlänge, der Kern darin und
# 0,05 mm von ihrer Stirn und Seite entfernt (oben schließt er mit ihr ab).
formen = {
    "Kugel": ff.kugel(2.5),
    "Torus": ff.torus(5.0, 1.0),
    "Konik": ff.konik(2.0, 5.0, 12.0, 3.0),
    "Fase": ff.kegel(0.0, 5.0, 5.0),
    "Radien": ff.radien(2.0, 2.0, 4.0),
    "Plan": ff.kegel(20.0, 25.0, 5.0),
}
for name, stirn in formen.items():
    masse = rw.Werkzeugmasse(2 * stirn.radius, 12.0, 0.0, 0.0, 2 * stirn.radius, 50.0, stirn=stirn)
    k = dict(kb.werkzeugkoerper(masse, 60.0, None, mit_kern=True))
    schneide, kern = k[kb.SCHNEIDE], k[kb.KERN]
    pruefe(schneide.isValid() and kern.isValid(), f"{name}: nicht gültig")
    pruefe(z_von_bis(schneide) == (-60.0, -48.0), f"{name}: {z_von_bis(schneide)}")
    pruefe(abs(schneide.common(kern).Volume - kern.Volume) < 1e-6, f"{name}: Kern steht heraus")
    stirnseite = [f for f in schneide.Faces if f.BoundBox.ZMin < -48.0 - 1e-6]  # ohne Deckel
    abstand = min(kern.distToShape(f)[0] for f in stirnseite)
    pruefe(0.048 <= abstand <= 0.0501, f"{name}: Kern {abstand:.4f} mm innen")
    pruefe(not kern.isInside(FreeCAD.Vector(0, 0, -60.02), 1e-7, True), f"{name}: Kern unten")

# Ein gewinkelter Halter (W-002 Stufe E, „VDI30 angetrieben radial“) kippt das Werkzeug:
# Die Spitze liegt 80 mm vom Bezugspunkt (55 mm unter der Aufnahme) längs +X, die Schneide
# Ø 5 × 5 davor, der Schaft bis zur Nase des Halters (55 mm); der Halter hat Kopf und Abgang.
radial = hl.aus_vorlage("vdi30_radial")
masse = rw.Werkzeugmasse(5.0, 5.0, 0.0, 0.0, 5.0, 50.0)
k = dict(kb.werkzeugkoerper(masse, 80.0, radial))
box = k[kb.SCHNEIDE].BoundBox
pruefe(
    abs(box.XMax - 80) < 1e-6 and abs(box.XMin - 75) < 1e-6 and abs(box.ZMin + 57.5) < 1e-6,
    f"Schneide mit gewinkeltem Halter: {box}",
)
pruefe(
    abs(k[kb.HALTER].BoundBox.ZMin + 82.5) < 1e-6 and abs(k[kb.SCHAFT].BoundBox.XMin - 55) < 1e-6,
    f"Halter {k[kb.HALTER].BoundBox}, Schaft {k[kb.SCHAFT].BoundBox}",
)
# Ist die Gesamtlänge (geschätzt 50) kürzer als das, was aus dem Halter ragt (125 − 55), reicht
# der Schaft trotzdem bis zur Nase – der Fräser schwebte sonst vor dem Halter (Manuel,
# 2026-09-30), gerade wie gewinkelt.
k = dict(kb.werkzeugkoerper(masse, 125.0, radial))
pruefe(
    abs(k[kb.SCHAFT].BoundBox.XMin - 55) < 1e-6 and abs(k[kb.SCHAFT].BoundBox.XMax - 120) < 1e-6,
    f"kurzer Fräser, gewinkelt: Schaft {k[kb.SCHAFT].BoundBox}",
)
gerade = hl.aus_vorlage("er32")
k = dict(kb.werkzeugkoerper(masse, 125.0, gerade))
pruefe(
    z_von_bis(k[kb.SCHAFT]) == (-120.0, -gerade.laenge),
    f"kurzer Fräser, gerade: Schaft {z_von_bis(k[kb.SCHAFT])}, Halter {gerade.laenge}",
)

# Kugelfräser über die Kante der Tasche (x 30, oben Z 20) gerollt: die Mitte 1,5 mm über der
# Tasche und 2 mm über der Kante – genau 2,5 mm von ihr –, die Spitze bei Z 19,5.
kugelfraeser = t1(art=wz.KUGELFRAESER, schaft=4.0)
e = pruefen(["G0 X31.5 Y30 Z30", "G1 Z19.5 F10", "G1 Y20"], kugelfraeser)
pruefe(e.befunde == [], f"Kugel an der Kante: {[b.text() for b in e.befunde]}")
e = pruefen(["G0 X31.5 Y30 Z30", "G1 Z19 F10", "G1 Y20"], kugelfraeser)
pruefe(
    [b.a for b in e.befunde if b.ins_teil] == ["die Schneide von T1"],
    f"Kugel 0,5 mm tiefer: {[b.text() for b in e.befunde]}",
)

# --- Rund um die Achse: dreht sich, ohne sich zu bewegen (W-003 V3e) --------------------------
# Ein Futter aus zwei Zylindern um die Achse ist rund; um 5 mm verschoben oder mit drei Backen
# nicht – dann zählt beim Drehen sein Abstand von der Achse.
achse, auf_der_achse = FreeCAD.Vector(1, 0, 0), FreeCAD.Vector(0, 0, 0)


def gebaut(form):
    return kb.Koerper("„Futter“", kb.MASCHINE, form, None, FreeCAD.Placement())


futter = Part.makeCompound(
    [
        Part.makeCylinder(110, 100, FreeCAD.Vector(380, 0, 0), achse),
        Part.makeCylinder(140, 90, FreeCAD.Vector(480, 0, 0), achse),
    ]
)
pruefe(kb._rund_um(gebaut(futter), achse, auf_der_achse), "Futter nicht rund")
daneben = gebaut(Part.makeCylinder(140, 90, FreeCAD.Vector(480, 5, 0), achse))
pruefe(not kb._rund_um(daneben, achse, auf_der_achse), "außermittig rund")
backen = Part.makeCylinder(140, 90, FreeCAD.Vector(480, 0, 0), achse)
for winkel in (0, 120, 240):
    backe = Part.makeBox(40, 30, 60, FreeCAD.Vector(570, -15, 30))
    backe.rotate(FreeCAD.Vector(), achse, winkel)
    backen = backen.fuse(backe)
pruefe(not kb._rund_um(gebaut(backen), achse, auf_der_achse), "Futter mit Backen rund")

# --- Führungen und Abbrechen ------------------------------------------------------------------
pruefe(not any("Grundstellung" in h for h in e.hinweise), f"Hinweis zu Führungen: {e.hinweise}")
e = pruefen(["G0 X50 Y30 Z30", "G1 Z10 F10"], t1(), fortschritt=lambda _anteil: False)
pruefe(e.abgebrochen and e.befunde == [], "Abbrechen")
pruefe(e.hinweise[-1].startswith("Abgebrochen – geprüft bis 0:00.0 von "), f"{e.hinweise}")

# --- Eilgang auf dem eigenen Vorschubweg (G83 ausgeschrieben): keine Berührung ----------------
# An der Taschenwand (x 30) mit T1 Ø 5 im Vorschub hinab bis Z 18 – die Schneide liegt an der Wand
# –, im Eilgang hoch und auf demselben Weg wieder bis Z 18,5 hinunter: Dort war die Schneide eben
# im Vorschub, das ist keine Berührung. 0,1 mm daneben (x 32,4) steckt sie in der Wand: schon.
e = pruefen(["G0 X32.5 Y30 Z30", "G1 Z18 F10", "G0 Z25", "G0 Z18.5"], t1())
pruefe(e.befunde == [], f"Eilgang auf dem eigenen Weg: {[b.text() for b in e.befunde]}")
e = pruefen(["G0 X32.5 Y30 Z30", "G1 Z18 F10", "G0 Z25", "G0 X32.4", "G0 Z18.5"], t1())
pruefe(
    ("die Schneide von T1", "das Teil", True, True) in paare(e),
    f"Eilgang neben dem eigenen Weg: {[b.text() for b in e.befunde]}",
)
pruefe(kb._auf_wegen(V(0, 0, 5), V(0, 0, 1), [(V(0, 0, 5), V(0, 0, 2)), (V(0, 0, 2.5), V(0, 0, 0))]),
       "zwei Hübe nicht lückenlos")  # fmt: skip
pruefe(not kb._auf_wegen(V(0, 0, 5), V(0, 0, 1), [(V(0, 0, 5), V(0, 0, 3)), (V(0, 0, 2.5), V(0, 0, 0))]),
       "Lücke zwischen zwei Hüben übersehen")  # fmt: skip

# --- Werkzeugwechsel ohne Wechselpunkt: Die Maschine wechselt, wo sie steht ----------------------
# T1 (50 mm) endet 2 mm über dem Teil, T2 ist 10 mm länger. An der Fräse hebt das Programm vorher
# um den Unterschied (uebergang.travel_height): Nichts stößt an. Wo es das nicht kann (an der
# Drehmaschine, nach einer Ebene, oder es kennt die Längen nicht: 50 mm sind kürzer als der
# vorgeschlagene Halter), steckt die Schneide nach dem Wechsel 8 mm im Teil – der Befund
# sagt, dass es am Wechsel liegt, zwischen welchen Bearbeitungen, und was hilft. Ist T2 kürzer,
# stößt nichts an.
from Path.Tool import Controller  # noqa: E402

FreeCAD.setActiveDocument(teil.Name)
op.Gcode = ["G0 X10 Y30 Z30", "G0 Z22"]
tc2 = Controller.Create("T2", tool=op.ToolController.Tool, toolNumber=2)
job.Proxy.addToolController(tc2)
zweite = PathCustom.Create("Zweite")
zweite.ToolController = tc2
zweite.Gcode = ["G0 Z30", "G0 X50 Y30 Z30"]
teil.recompute()
# Die Beispielmaschine hat seit D-5 einen Wechselpunkt (Z ganz oben) – hier ohne ihn.
mit_wechsel = [ba for ba in mschn.betriebsarten(ma) if getattr(ba, "WechselAn", False)]
for ba in mit_wechsel:
    ba.WechselAn = False
einstieg_echt = ab._einstieg
for lang1, laenge, hebt, soll in (
    (100.0, 110.0, True, None),
    (50.0, 60.0, True, "T2"),
    (50.0, 60.0, False, "T2"),
    (50.0, 45.0, False, None),
):
    ab._einstieg = einstieg_echt if hebt else lambda *_: ab._Einstieg(False)
    bibliothek = wz.Bibliothek([t1(gesamtlaenge=lang1), t1(nummer=2, gesamtlaenge=laenge)])
    bibliothek.halter_vorschlagen = False
    fahrt = ab.abfahrt(p, job, nullpunkt, bibliothek)
    e = kb.kollision(fahrt, job, nullpunkt, bibliothek)
    if soll is None:
        pruefe(e.befunde == [], f"T2 {laenge}, {hebt}: {[b.text() for b in e.befunde]}")
        continue
    pruefe(
        e.befunde
        and all(
            b.wechsel == "T2"
            and b.operation == "Zweite"
            and "kein Wechselpunkt eingetragen" in b.text()
            and "auf dem Weg von „Eigene“ zu „Zweite“" in b.text()
            for b in e.befunde
        ),
        f"am Wechsel: {[b.text() for b in e.befunde]}",
    )
ab._einstieg = einstieg_echt
# Mit dem Wechselpunkt der Beispielmaschine (D-5): Z fährt vor dem Wechsel ganz nach oben – das
# längere T2 kommt von oben, nichts stößt an.
for ba in mit_wechsel:
    ba.WechselAn = True
pruefe(mit_wechsel, "die Beispielmaschine hat keinen Wechselpunkt")
bibliothek = wz.Bibliothek([t1(), t1(nummer=2, gesamtlaenge=60.0)])
bibliothek.halter_vorschlagen = False
e = kb.kollision(ab.abfahrt(p, job, nullpunkt, bibliothek), job, nullpunkt, bibliothek)
pruefe(e.befunde == [], f"mit Wechselpunkt: {[b.text() for b in e.befunde]}")
teil.removeObject(zweite.Name)

# --- Eilgang durchs Rohteil (das Fenster prüft mit rohteil=True) ---------------------------------
# Das Rohteil ist der Kasten um das Teil, über der Tasche nie geräumt: Im Eilgang von Z 30 auf
# Z 10 hinab fährt die Schneide durch Rohteil, das dort noch steht – ein Befund mit der Tiefe
# (bis zur Oberseite des Rohteils). Derselbe Weg im Vorschub hinab und im Eilgang zurück: nichts.
# Ohne `rohteil` wie bisher (die Prüfungen oben fahren erfundene Bahnen im ungeräumten Rohteil).
oben = job.Stock.Shape.BoundBox.ZMax
bibliothek = wz.Bibliothek([t1()])
bibliothek.halter_vorschlagen = False
for bahn, soll in (
    (["G0 X50 Y30 Z30", "G0 Z10", "G0 Z30"], oben - 10.0),
    (["G0 X50 Y30 Z30", "G1 Z10 F10", "G0 Z30"], None),
):
    op.Gcode = bahn
    teil.recompute()
    fahrt = ab.abfahrt(p, job, nullpunkt, bibliothek)
    e = kb.kollision(fahrt, job, nullpunkt, bibliothek, rohteil=True)
    rohteil = [b for b in e.befunde if b.ins_rohteil > 0]
    if soll is None:
        pruefe(not rohteil, f"im Vorschub hinab: {[b.text() for b in rohteil]}")
        continue
    pruefe(
        len(rohteil) == 1
        and abs(rohteil[0].ins_rohteil - soll) < 0.6
        and rohteil[0].beruehrung
        and "im Eilgang durch Rohteil" in rohteil[0].text(),
        f"Eilgang durchs Rohteil (soll {soll:.1f}): {[b.text() for b in e.befunde]}",
    )
    e = kb.kollision(fahrt, job, nullpunkt, bibliothek)
    pruefe(not any(b.ins_rohteil for b in e.befunde), "ohne rohteil=True ein Rohteil-Befund")

# --- Der Weg zwischen zwei Bearbeitungen gegen das stehende Rohteil (Manuel, 2026-12-27) ----------
# Die zweite fährt auf Z 15 los, das Rohteil steht bis Z 21: ohne Wechselpunkt quer hindurch, mit
# Wechselpunkt von oben hinein – beides ein Befund, der die zwei Bearbeitungen nennt. Von Z 30: nichts.
# Mit T2, 10 mm länger, zählt dessen Spitze.
zweite = PathCustom.Create("Zweite")
bibliothek = wz.Bibliothek([t1(gesamtlaenge=100.0), t1(nummer=2, gesamtlaenge=110.0)])
bibliothek.halter_vorschlagen = False
op.Gcode = ["G0 X50 Y30 Z30", "G1 Z10 F10", "G0 Z30"]
for wechselt in (False, True):
    for ba in mit_wechsel:
        ba.WechselAn = wechselt
    for tc in (op.ToolController, tc2):
        zweite.ToolController = tc
        for z in (15, 30):
            # Mit T2 alles in einem Satz: Dann gehört der Weg quer allein zur Grenze der beiden.
            hin = [f"G0 X10 Y30 Z{z}"] if tc is tc2 else [f"G0 Z{z}", "G0 X10 Y30"]
            zweite.Gcode = [*hin, "G1 Z14 F10", "G0 Z30"]
            if z == 15:  # auch die erste hört tief auf, in ihrer Tasche
                op.Gcode = ["G0 X50 Y30 Z30", "G1 Z10 F10", "G0 Z15"]
            else:
                op.Gcode = ["G0 X50 Y30 Z30", "G1 Z10 F10", "G0 Z30"]
            teil.recompute()
            e = kb.kollision(
                ab.abfahrt(p, job, nullpunkt, bibliothek), job, nullpunkt, bibliothek, rohteil=True
            )
            rohteil = [b for b in e.befunde if b.ins_rohteil > 0]
            name = f"Übergang {tc.Label}, Z {z}, Wechselpunkt {wechselt}"
            texte = [b.text() for b in e.befunde]
            if z == 30:
                pruefe(not rohteil, f"{name}: {texte}")
                continue
            pruefe(
                len(rohteil) == 1
                and rohteil[0].zwischen == ("Eigene", "Zweite")
                and rohteil[0].operation == "Zweite"
                and "auf dem Weg von „Eigene“ zu „Zweite“" in rohteil[0].text(),
                f"{name}: {texte}",
            )
            # Unterwegs liegt es nicht am Wechsel selbst.
            pruefe(not any("direkt beim Werkzeugwechsel" in x for x in texte), f"{name}: {texte}")
for ba in mit_wechsel:
    ba.WechselAn = True
teil.removeObject(zweite.Name)
bibliothek = wz.Bibliothek([t1()])
bibliothek.halter_vorschlagen = False

# --- Was nicht geprüft wurde, steht im Urteil (reichweite.Luecke) ---------------------------------
# Bis 2026-12-26 hieß es grün „Nichts berührt sich“, auch ohne Modell im Job.
from camaddon import restmaterial as rm  # noqa: E402

op.Gcode = ["G0 X50 Y30 Z30", "G1 Z10 F10", "G0 Z30"]
teil.recompute()
ohne_spannmittel = ("Spannmittel (im Job keins eingetragen)", False)


def luecken(ergebnis):
    return {(luecke.kurz, luecke.gelb) for luecke in ergebnis.luecken}


def geprueft(fahrt=None, der_job=job):
    fahrt = fahrt or ab.abfahrt(p, job, nullpunkt, bibliothek)
    return kb.kollision(fahrt, der_job, nullpunkt, bibliothek, rohteil=True)


e = geprueft()
pruefe(e.befunde == [] and luecken(e) == {ohne_spannmittel}, f"alles da: {luecken(e)}")
pruefe(p.pruefe_job(job, nullpunkt, bibliothek).luecken == [], "Achsen: Lücke ohne Grund")
# Kein Modell im Job; ein Paar, mit dem OpenCascade nicht rechnen kann.
_teil_form = kb._teil_form
kb._teil_form = lambda _job: None
e = geprueft()
pruefe(("das Teil (im Job ist kein Modell)", True) in luecken(e), f"kein Modell: {luecken(e)}")
pruefe(e.unvollstaendig, "kein Modell: gilt als vollständig (die 5-Achs-Planung nähme es an)")
kb._teil_form = _teil_form
stellen_hoechstens, kb.HOECHSTENS = kb.HOECHSTENS, 3
e = geprueft()
pruefe(any(k.startswith("alles ab ") and g for k, g in luecken(e)), f"zu viele: {luecken(e)}")
kb.HOECHSTENS = stellen_hoechstens
welt = SimpleNamespace(_fehler=set(), ergebnis=kb.Ergebnis(1.0))
kaputt = [SimpleNamespace(name=n, stl=None, form=None) for n in ("a", "b")]
pruefe(kb._Welt._abstand(welt, *kaputt)[0] == math.inf, "kaputte Form")
pruefe(luecken(welt.ergebnis) == {("a gegen b (Abstand nicht rechenbar)", True)}, "kaputtes Paar")
# Eine Operation ohne Werkzeug: Abfahrt und Achsen lassen sie aus, beide sagen es.
zweite = PathCustom.Create("Zweite")
zweite.Gcode = ["G0 X50 Y30 Z30", "G0 X60 Y30 Z30"]
teil.recompute()
zweite.ToolController = None
soll = ("„Zweite“ (kein Werkzeug)", True)
e = geprueft()
pruefe(e.befunde == [] and soll in luecken(e), f"ohne Werkzeug: {luecken(e)}")
pruefe(luecken(p.pruefe_job(job, nullpunkt, bibliothek)) == {soll}, "ohne Werkzeug: Achsen")
pruefe(
    [luecke.ziel for luecke in e.luecken if luecke.gelb] == [f"controller:{zweite.Name}"],
    f"Verweis: {e.luecken}",
)
teil.removeObject(zweite.Name)
# Punkte, die keine Achse erreicht: Die Maschine bleibt stehen, geprüft ist dort nichts.
fahrt = ab.abfahrt(p, job, nullpunkt, bibliothek)
bahn = [i for i, s in enumerate(fahrt.stationen) if s.satz > 0]
fahrt.stationen[bahn[1]].stellungen = None
fehlt = [luecke for luecke in kb._fahrt_luecken(fahrt) if luecke.gelb]
pruefe(
    len(fehlt) == 1
    and fehlt[0].kurz.startswith("„Eigene“ an 1 von ")
    and fehlt[0].ziel == f"station:{bahn[1]}",
    f"unerreichbar: {fehlt}",
)
# Eilgänge durch stehendes Rohteil: der Grund, wenn sie nicht gerechnet werden – grün, nicht gelb;
# ein Rechenfehler dagegen ist eine echte Lücke.
fahrt = ab.abfahrt(p, job, nullpunkt, bibliothek)


def rohteil_grund(der_job=job):
    ergebnis = kb.Ergebnis(1.0)
    kb._ins_rohteil(fahrt, der_job, ergebnis)
    return luecken(ergebnis)


pruefe(rohteil_grund() == set(), f"Kasten: {rohteil_grund()}")
koerper_als_rohteil = SimpleNamespace(
    Stock=SimpleNamespace(Shape=job.Stock.Shape.cut(Part.makeBox(30, 30, 30))),
    Model=job.Model,
    Operations=job.Operations,
)
pruefe(
    rohteil_grund(koerper_als_rohteil)
    == {
        ("Eilgänge, Halter und Schaft durch stehendes Rohteil (das Rohteil ist kein Kasten)", False)
    },
    f"Körper als Rohteil: {rohteil_grund(koerper_als_rohteil)}",
)
# Ohne Abtrag für schräge Werkzeuge (schraeg_abtrag) kommt eines von der Seite.
from camaddon import schraeg_abtrag  # noqa: E402

for station in fahrt.stationen:
    station.rund = {"A": 90.0}
schraeg_fuer, schraeg_abtrag.fuer = schraeg_abtrag.fuer, lambda *_a: None
pruefe(
    rohteil_grund()
    == {
        (
            "Eilgänge, Halter und Schaft durch stehendes Rohteil (ein Werkzeug kommt von der Seite)",
            False,
        )
    },
    f"Rundachse: {rohteil_grund()}",
)
schraeg_abtrag.fuer = schraeg_fuer
rm_fuer = rm.fuer
rm.fuer = lambda *_a: 1 / 0
pruefe([g for _k, g in rohteil_grund()] == [True], f"Rechenfehler: {rohteil_grund()}")
rm.fuer = rm_fuer

# --- Am Anschlag: Muss eine Achse über ihre Grenze, sagt der Befund es dazu ------------------------
# (Kopf/Tisch am Schwenkteil: X1 müsste bis 526 statt 320 – die Kollision rechnet mit X1 an der
# Grenze, die Berührung dort folgt aus ihr, nicht aus der Bahn.)
op.Gcode = ["G0 X50 Y30 Z30", "G0 X500 Y30 Z30"]
teil.recompute()
fahrt = ab.abfahrt(p, job, nullpunkt, bibliothek)
letzte = len(fahrt.stationen) - 1
pruefe(kb._am_anschlag(fahrt, p.verfahren, letzte - 1, letzte, 1.0) == ["X1"], "X1 am Anschlag")
pruefe(kb._am_anschlag(fahrt, p.verfahren, 0, 1, 0.0) == [], "am Anfang am Anschlag")
befund = kb.Befund(True, True, "Eigene", "die Schneide von T1", "das Teil", 0.0, 0.0, 1, 2,
                   {"X": 500.0, "Y": 30.0, "Z": 30.0}, anschlag="X1")  # fmt: skip
pruefe("Am Anschlag dort: X1" in befund.text(), befund.text())

# --- Die gedrehten Hüllquader: ihre Lücke ist nie größer als der wahre Abstand -----------------
# (_quader_luecke schätzt nach unten, damit „Kollision prüfen“ seltener genau rechnet – am gekippten
# Rundtisch des Schwenkteils 1400-mal weniger. Zufällige Paare gegen OpenCascade.)
import random  # noqa: E402

zufall = random.Random(5)
groesser, getrennt = [], 0
for _ in range(200):
    quader = []
    for _seite in range(2):
        halb = tuple(zufall.uniform(1.0, 30.0) for _ in range(3))
        lage = FreeCAD.Placement(
            FreeCAD.Vector(*(zufall.uniform(-60.0, 60.0) for _ in range(3))),
            FreeCAD.Rotation(*(zufall.uniform(-180.0, 180.0) for _ in range(3))),
        )
        form = Part.makeBox(
            2 * halb[0], 2 * halb[1], 2 * halb[2], FreeCAD.Vector(*(-h for h in halb))
        )
        form.Placement = lage
        m = lage.toMatrix()
        quader.append(
            (
                form,
                (
                    (m.A14, m.A24, m.A34),
                    ((m.A11, m.A21, m.A31), (m.A12, m.A22, m.A32), (m.A13, m.A23, m.A33)),
                    halb,
                ),
            )
        )
    wahr = quader[0][0].distToShape(quader[1][0])[0]
    luecke = kb._quader_luecke(quader[0][1], quader[1][1])
    getrennt += luecke > 0.0
    if luecke > wahr + 1e-6:
        groesser.append((round(luecke, 3), round(wahr, 3)))
pruefe(not groesser, f"Quaderlücke größer als der Abstand: {groesser[:3]}")
pruefe(getrennt > 20, f"Quaderlücke nur {getrennt}-mal über 0")

# --- Ein hohes Teil gegen die Spindel ---------------------------------------------------------------
# Gebaut steht die Spindelnase 130 mm über dem Tisch, genau über der Mitte: Ein 150 mm hohes Teil
# steckt dort in ihr – bis 2026-12-26 fiel das Paar deshalb für den ganzen Lauf weg. T1 25 mm lang
# ohne Halter, 15 mm neben dem Teil auf Z 60: Die Nase steht auf Z 85, unter der Oberkante, die
# Spindel (Ø 90) steckt 30 mm im Teil. 100 mm hoch als Gegenprobe; hoch darüber ist beides frei.
for hoehe in (150.0, 100.0):
    hoch = FreeCAD.newDocument("Hoch")
    block = hoch.addObject("Part::Feature", "Block")
    block.Shape = Part.makeBox(100, 60, hoehe)
    hoch.recompute()
    hoher_job = PathJob.Create("Job", [block])
    op = PathCustom.Create("Eigene")
    hoch.recompute()
    unten = rw.vorschlag_nullpunkt(hoher_job)
    bibliothek = wz.Bibliothek([kurz])
    bibliothek.halter_vorschlagen = False
    spindel = {("„Spindel“", "das Teil", True)}
    for bahn, soll in (
        (["G0 X-15 Y30 Z220", "G1 Z60 F10"], spindel),
        (["G0 X-15 Y30 Z220", "G1 Z200 F10"], set()),
    ):
        op.Gcode = bahn
        hoch.recompute()
        fahrt = ab.abfahrt(p, hoher_job, unten, bibliothek)
        e = kb.kollision(fahrt, hoher_job, unten, bibliothek)
        gefunden = {(b.a, b.b, b.beruehrung) for b in e.befunde if b.a == "„Spindel“"}
        pruefe(gefunden == soll, f"{hoehe:g} hoch, {bahn[1]}: {[b.text() for b in e.befunde]}")
    # Noch ohne Stellung (der erste Punkt unerreichbar) steht die Maschine wie gebaut, das hohe
    # Teil in der Spindel – kein Befund.
    fahrt._wirksam[:2] = [(None,) * len(fahrt.achsen)] * 2
    e = kb.kollision(fahrt, hoher_job, unten, bibliothek)
    gefunden = [b.text() for b in e.befunde if b.a == "„Spindel“"]
    pruefe(gefunden == [], f"{hoehe:g} hoch, noch ohne Stellung: {gefunden}")
    FreeCAD.closeDocument(hoch.Name)

# --- Halter, Schaft und Hals im Rohteil, das noch steht (Manuel, 2026-12-26) ------------------------
# „ja kollisions prüfung ist schon sehr wichtig !! also muss dabei sein ja“. Das Teil ist eine Platte
# 120 × 80 × 10, das Rohteil steht bis Z 60. Nut 45 mm tief in 5-mm-Lagen, Fräser Ø 10 (Schneide
# 22 mm), Halter Ø 40: 40 mm heraus steckt er in der letzten Lage (Z 15) 5 mm im stehenden Rohteil –
# bis 0.476.8 ohne Meldung. 50 mm heraus ist er frei; ebenso 40 mm heraus in der Mitte einer breiten
# Tasche. Ohne `rohteil` wie bisher nichts.
block = FreeCAD.newDocument("Block")
platte = block.addObject("Part::Feature", "Platte")
platte.Shape = Part.makeBox(120, 80, 10)
block.recompute()
block_job = PathJob.Create("Job", [platte])
for seite in ("ExtXneg", "ExtXpos", "ExtYneg", "ExtYpos", "ExtZneg"):
    setattr(block_job.Stock, seite, 0.0)
block_job.Stock.ExtZpos = 50.0
op = PathCustom.Create("Nut")
op.ToolController.Tool.Diameter = 10.0
block.recompute()
block_null = rw.vorschlag_nullpunkt(block_job)
LAGEN = range(55, 14, -5)
IM_ROHTEIL = "Rohteil, das dort noch steht"


def linie(punkte, wort="G1", ende=" F500"):
    return [f"{wort} X{x:.4f} Y{y:.4f} Z{z:.4f}{ende}" for x, y, z in punkte]


def nut(lagen=LAGEN, y=40.0):
    bahn = []
    for z in lagen:
        bahn += [f"G0 X30 Y{y} Z80", f"G1 Z{z} F500", "G1 X90 F500", "G0 Z80"]
    return bahn


def zeilen(lagen, x, y0, y1):
    """Räumen in Zeilen, x[0] … x[1], von y0 bis y1."""
    bahn = []
    for z in lagen:
        bahn += [f"G0 X{x[0]} Y{y0} Z80", f"G1 Z{z} F500"]
        for i in range(int((y1 - y0) / 8) + 1):
            bahn += linie([(x[i % 2], y0 + 8 * i, z), (x[(i + 1) % 2], y0 + 8 * i, z)])
        bahn += ["G0 Z80"]
    return bahn


def im_rohteil(bahn, heraus, halter_d=40.0, form=None, rohteil=True, **masse):
    """(Befunde an Halter, Schaft und Hals im Rohteil, das Ergebnis) – T1 Ø 10 im geraden Halter."""
    op.Gcode = bahn
    block.recompute()
    halter = form or hl.Halter(
        kennung="gerade", abschnitte=[hl.Abschnitt(50.0, halter_d, halter_d)]
    )
    werte = {"durchmesser": 10.0, "schneidenlaenge": 22.0, "gesamtlaenge": 100.0, "schaft": 10.0}
    werte |= {"laenge_spindelnase": halter.laenge + heraus, "halter": halter.kennung} | masse
    bibliothek = wz.Bibliothek([t1(**werte)])
    bibliothek.halter.append(halter)
    fahrt = ab.abfahrt(p, block_job, block_null, bibliothek)
    pruefe(all(s.stellungen is not None for s in fahrt.stationen), "Rohteil: nicht erreichbar")
    e = kb.kollision(fahrt, block_job, block_null, bibliothek, rohteil=rohteil)
    return [b for b in e.befunde if IM_ROHTEIL in b.text() and b.a != "die Schneide von T1"], e


befunde, e = im_rohteil(nut(), 40.0)
saetze = [b.text() for b in e.befunde]
pruefe(len(befunde) == 1, f"Nut, 40 mm heraus: {saetze}")
if befunde:
    b = befunde[0]
    pruefe(
        b.beruehrung
        and not b.eilgang
        and abs(b.im_rohteil - 5.0) < 0.01
        and b.a.startswith("der Halter von T1")
        and abs(b.punkt["Z"] - 15.0) < 0.3
        and b.satz > 0
        and b.stelle is not None,
        f"Nut, 40 mm heraus: {b}",
    )
    pruefe("– 5.00 mm tief (Satz" in b.text(), f"Tiefe: {b.text()}")
    # Der Satz endet mit der Ausspannung: genau 45, nicht aufgerundet auf 46.
    ende = kb.tr("kb.ausspannung", werkzeug="T1", heraus="40.00 mm", mindestens="45.00 mm")
    pruefe(b.text().endswith(ende), f"Ausspannung: {b.text()}")
    pruefe(b.halter_am_teil == 0, "kein Verweis „ausspannen“")
for name, bahn, heraus, halter_d in (
    ("Nut, 50 mm heraus", nut(), 50.0, 40.0),
    ("Nut, genau 45 mm heraus", nut(), 45.0, 40.0),
    # Bis Z 25 über die ganze Breite (bis an den Rand geräumt), darunter 24 mm in der Mitte.
    ("breite Tasche, 40 mm heraus",
     zeilen((55, 50, 45, 40, 35, 30, 25), (0, 120), 0, 80) + zeilen((20, 15), (40, 80), 28, 52),
     40.0, 40.0),
    # Der Schaft so dick wie die Schneide, und der Halter kaum dicker: in der eigenen Nut.
    ("Schaft wie Schneide", nut(), 50.0, 10.4),
    ("Halter dünner als der Fräser", nut(), 25.0, 9.0),
    # Neben dem Rohteil steht nichts, auch wenn der Halter tief unter der Oberkante ist.
    ("neben dem Rohteil", ["G0 X-22 Y-10 Z80", "G0 Z20", "G1 Y90 F500", "G0 Z80"], 25.0, 40.0),
    # Wendel und Rampe: Der Schaft folgt der Schneide.
    ("Wendel",
     ["G0 X65 Y40 Z65"]
     + linie((60 + 5 * math.cos(w / 6), 40 + 5 * math.sin(w / 6), 60 - w / 12) for w in range(541)),
     50.0, 40.0),
    ("Rampe",
     ["G0 X40 Y40 Z61"] + linie((40 if i % 2 else 80, 40, 60 - i) for i in range(1, 46)),
     50.0, 40.0),
    ("Bohren", ["G0 X60 Y40 Z65", "G1 Z15 F100", "G0 Z65"], 50.0, 40.0),
):  # fmt: skip
    befunde, e = im_rohteil(bahn, heraus, halter_d)
    pruefe(befunde == [], f"{name}: {[b.text() for b in e.befunde]}")
befunde, e = im_rohteil(nut(), 40.0, rohteil=False)
pruefe(befunde == [], "ohne rohteil=True ein Befund am Halter")

# Ein Hals oder Schaft dicker als die Nut ist ein echter Befund – weiter ausspannen hilft nicht, und
# der Satz sagt dann nichts von der Ausspannung.
for name, masse, art, tief in (
    ("Schaft Ø 12", {"schneidenlaenge": 20.0, "schaft": 12.0}, "der Schaft von T1", 25.0),
    ("Hals Ø 11", {"schneidenlaenge": 20.0, "hals_d": 11.0, "hals_laenge": 20.0},
     "der Hals von T1", 25.0),
):  # fmt: skip
    befunde, e = im_rohteil(nut(), 50.0, **masse)
    pruefe(
        len(befunde) == 1
        and befunde[0].a == art
        and abs(befunde[0].im_rohteil - tief) < 0.01
        and "bräuchte es mindestens" not in befunde[0].text(),
        f"{name}: {[b.text() for b in e.befunde]}",
    )
# Halter und Schaft im Rohteil: ein Befund, er nennt beide.
befunde, e = im_rohteil(nut(), 40.0, schneidenlaenge=20.0, schaft=12.0)
pruefe(
    len(befunde) == 1 and "steckt auch der Halter von T1" in befunde[0].text(),
    f"Halter und Schaft: {[b.text() for b in e.befunde]}",
)
# Schneide 30, der Schaft dicker: Der Halter steckt darin, weiter ausgespannt der Schaft.
befunde, e = im_rohteil(nut(), 40.0, schneidenlaenge=40.0, schaft=12.0)
pruefe(
    len(befunde) == 1
    and befunde[0].a.startswith("der Halter")
    and "Weiter ausspannen allein hilft hier nicht" in befunde[0].text()
    and befunde[0].halter_am_teil == -1,
    f"weiter hilft nicht: {[b.text() for b in e.befunde]}",
)
# Im Eilgang ebenso, und der Satz sagt es: Die Nut steht schon, der Halter fährt im Eilgang hinein.
befunde, e = im_rohteil(
    nut(LAGEN[:-2]) + ["G0 X30 Y40 Z20.5", "G0 X60", "G0 Z80"], 30.0, schneidenlaenge=30.0
)
pruefe(
    len(befunde) == 1 and befunde[0].eilgang and "fährt im Eilgang der Halter" in befunde[0].text(),
    f"im Eilgang: {[b.text() for b in e.befunde]}",
)
# Die Zahl gilt für die ganze Operation: vorn 2 mm, hinten in der tiefsten Lage 5 mm.
befunde, e = im_rohteil(nut(range(55, 17, -5)) + ["G0 X30 Y20 Z80"] + nut((18,)) + nut(), 40.0)
pruefe(
    len(befunde) == 1 and math.ceil(befunde[0].mindestens) == 45,
    f"tiefste Stelle: {[b.text() for b in e.befunde]}",
)
# Ein Kegel, unten schmal: Die Zahl, die der Satz nennt, reicht dann auch wirklich.
kegel = hl.Halter(kennung="kegel", abschnitte=[hl.Abschnitt(60.0, 40.0, 16.0)])
befunde, e = im_rohteil(nut(), 30.0, form=kegel)
pruefe(len(befunde) == 1, f"Kegel: {[b.text() for b in e.befunde]}")
if befunde:
    genug = math.ceil(befunde[0].mindestens)
    befunde, e = im_rohteil(nut(), genug, form=kegel)
    pruefe(genug == 45 and befunde == [], f"Kegel {genug} mm: {[b.text() for b in e.befunde]}")
# Ein Schaft, kaum dicker als die Schneide (9,7 mit Schaft 10, Schneide 22): In der eigenen Nut, 45 tief,
# steckt er 23 mm in der Wand. Das Raster (0,5 mm) sieht das nicht. Frei ist er, wo die Wand
# weiter weg steht, wo die Schneide bis oben reicht und bei gleichem Durchmesser bis auf 0,05 mm.
umlauf = []
for z in LAGEN:
    umlauf += ["G0 X30 Y40 Z80", f"G1 Z{z} F500"]
    for versatz in (0.0, 0.3):  # die Nut rundum 0,3 mm breiter, je Lage
        ecken = [(30, 40 - versatz), (90, 40 - versatz), (90, 40 + versatz), (30, 40 + versatz)]
        umlauf += linie(
            [(x + (versatz if x > 60 else -versatz), y, z) for x, y in ecken + ecken[:1]]
        )
    umlauf += ["G0 Z80"]
schraege_nut = []  # quer zum Raster
for z in LAGEN:
    schraege_nut += ["G0 X30.13 Y20.21 Z80", f"G1 Z{z} F500", "G1 X91.4 Y57.8 F500", "G0 Z80"]
for name, d, schneide, bahn, tief in (
    ("9,7 / 10", 9.7, 22.0, nut(), 23.0),
    ("9,7 / 10, schräg", 9.7, 22.0, schraege_nut, 23.0),
    ("9,8 / 10", 9.8, 22.0, nut(), 23.0),
    ("9,5 / 10", 9.5, 22.0, nut(), 23.0),
    ("9 / 10", 9.0, 22.0, nut(), 23.0),
    ("9,7 / 10, Bohrung", 9.7, 22.0, ["G0 X60 Y40 Z65", "G1 Z15 F100", "G0 Z65"], 23.0),
    ("9,7 / 10, Schneide lang genug", 9.7, 46.0, nut(), None),
    ("9,7 / 10, Nut breiter", 9.7, 22.0, umlauf, None),
    ("9,95 / 10", 9.95, 22.0, nut(), None),
):
    op.ToolController.Tool.Diameter = d
    befunde, e = im_rohteil(bahn, 50.0, durchmesser=d, schneidenlaenge=schneide)
    ist = [(b.a, round(b.im_rohteil, 2)) for b in befunde]
    pruefe(ist == ([("der Schaft von T1", tief)] if tief else []), f"Schaft {name}: {ist}")
op.ToolController.Tool.Diameter = 10.0

# Zwei Operationen: T1 räumt weit ausgespannt, T2 fährt danach hinein.
from Path.Tool import Controller  # noqa: E402

tc2 = Controller.Create("T2", tool=op.ToolController.Tool, toolNumber=2)
block_job.Proxy.addToolController(tc2)
zweite = PathCustom.Create("Zweite")
zweite.ToolController = tc2
gerader = hl.Halter(kennung="gerade", abschnitte=[hl.Abschnitt(50.0, 40.0, 40.0)])


def zu_zweit(erste_bahn, heraus_1, zweite_bahn, halter, laenge):
    """({Operation: Befund an Halter oder Spindel im Rohteil}, das Ergebnis) – T1 im geraden Halter
    `heraus_1` heraus, T2 in `halter`, `laenge` ab der Spindelnase."""
    op.Gcode, zweite.Gcode = erste_bahn, zweite_bahn
    block.recompute()
    masse = {"durchmesser": 10.0, "schneidenlaenge": 22.0, "gesamtlaenge": 140.0, "schaft": 10.0}
    bibliothek = wz.Bibliothek(
        [
            t1(laenge_spindelnase=50.0 + heraus_1, halter="gerade", **masse),
            t1(nummer=2, laenge_spindelnase=laenge, halter=halter.kennung, **masse),
        ]
    )
    bibliothek.halter += [gerader, halter]
    fahrt = ab.abfahrt(p, block_job, block_null, bibliothek)
    pruefe(all(s.stellungen is not None for s in fahrt.stationen), "zu zweit: nicht erreichbar")
    e = kb.kollision(fahrt, block_job, block_null, bibliothek, rohteil=True)
    return {b.operation: b for b in e.befunde if b.im_rohteil}, e


# Neben einer stehenden Wand: T1 räumt 40,6 mm breit bis Z 31. T2 fährt darin eine Nut bis Z 15, sein
# Halter Ø 40 läuft mit 0,3 mm Luft an den Wänden. 15 mm heraus steckt er 1 mm im Boden: 16 mm reichen,
# nicht die Höhe der Wand (bis dahin „mindestens 46“).
breit = []
for z in (55, 49, 43, 37, 31):
    for i, y in enumerate((24.7, 32.0, 40.0, 48.0, 55.3)):
        x0, x1 = (-10, 130) if i % 2 else (130, -10)
        breit += [f"G0 X{x0} Y{y} Z80", f"G1 Z{z} F500", f"G1 X{x1} F500", "G0 Z80"]
rund40 = hl.Halter(kennung="rund40", abschnitte=[hl.Abschnitt(50.0, 40.0, 40.0)])
for heraus, soll in ((15.0, {"Zweite": (1.0, 16)}), (16.0, {})):
    ist, e = zu_zweit(breit, 60.0, nut((25, 20, 15)), rund40, 50.0 + heraus)
    ist = {k: (round(b.im_rohteil, 2), math.ceil(b.mindestens)) for k, b in ist.items()}
    pruefe(ist == soll, f"knapp an der Wand, {heraus:g} heraus: {ist}")

# Die Nase der Spindel (Ø 90 an der Beispiel-Fräse): T1 räumt eine Tasche 76 × 64 bis Z 12. In ihrer Mitte
# passt der Halter Ø 30 × 30 von T2 hinein, die Nase nicht: 20 mm heraus steht sie auf Z 62, über dem
# Rohteil; 5 mm heraus auf Z 47, 13 mm darin.
tasche = []
for z in (54, 48, 42, 36, 30, 24, 18, 12):
    tasche += ["G0 X27 Y13 Z80", f"G1 Z{z} F500"]
    for i in range(8):
        y = 13 + i * 54 / 7
        tasche += linie([((27, 93)[i % 2], y, z), ((93, 27)[i % 2], y, z)])
    tasche += ["G0 Z80"]
kurz = hl.Halter(kennung="kurz", abschnitte=[hl.Abschnitt(30.0, 30.0, 30.0)])
for heraus, soll in ((20.0, {}), (5.0, {"Zweite": ("„Spindel“", 13.0, 18)})):
    bahn = ["G0 X60 Y40 Z100", "G1 Z12 F500", "G0 Z100"]
    ist, e = zu_zweit(tasche, 60.0, bahn, kurz, 30.0 + heraus)
    ist = {k: (b.a, round(b.im_rohteil, 2), math.ceil(b.mindestens)) for k, b in ist.items()}
    pruefe(ist == soll, f"Spindelnase, {heraus:g} heraus: {ist}")
nase = kb.spindelnase(p, p.werkzeugaufnahme(1))
pruefe(nase == (("„Spindel“", 0.0, 140.0, 45.0),), f"Nase der Beispiel-Fräse: {nase}")

# Ein Winkelkopf unter 45° in der zweiten Operation: Die Unterkante seines Halters Ø 40 reicht
# 20 · sin 45° unter ihre Mitte, 8,3 mm ins Rohteil, längs der Werkzeugachse. Die Nut davor behält ihren
# Befund – auch wenn die Rechnung für den Winkelkopf scheitert: Dann steht nur er unter „Nicht geprüft“.
grad45 = hl.Halter(kennung="grad45", richtung=hl.GEWINKELT, winkel=45.0, versatz=70.0, kopf_d=60.0,
                   abschnitte=[hl.Abschnitt(40.0, 40.0, 40.0)])  # fmt: skip
schraeg_bahn = ["G0 X40 Y20 Z90", "G1 Z40 F500", "G1 X80 F500", "G0 Z90"]
ist, e = zu_zweit(nut(), 40.0, schraeg_bahn, grad45, 80.0)
pruefe(set(ist) == {"Nut", "Zweite"}, f"Winkelkopf: {[b.text() for b in e.befunde]}")
pruefe(not any("Rechenfehler" in k for k, _g in luecken(e)), f"Winkelkopf: {luecken(e)}")
if len(ist) == 2:
    pruefe(abs(ist["Nut"].im_rohteil - 5.0) < 0.01, f"Nut vor dem Winkelkopf: {ist['Nut']}")
    pruefe(7.5 < ist["Zweite"].im_rohteil <= 8.3, f"Winkelkopf: {ist['Zweite']}")
    genug = math.ceil(ist["Zweite"].mindestens)
    pruefe(genug == 49, f"Winkelkopf, mindestens {genug}")
    wieder = zu_zweit(nut(), 40.0, schraeg_bahn, grad45, 40.0 + genug)[0]
    pruefe(set(wieder) == {"Nut"}, f"Winkelkopf, {genug} heraus: {wieder}")


def scheitert(*_a):
    raise ValueError("nur zur Probe")


echt, kb._aufnahme_im_teil = kb._aufnahme_im_teil, scheitert
ist, e = zu_zweit(nut(), 40.0, schraeg_bahn, grad45, 80.0)
kb._aufnahme_im_teil = echt
satz = "Halter und Schaft gegen stehendes Rohteil in „Zweite“ (Rechenfehler, siehe Report-Fenster)"
pruefe(
    set(ist) == {"Nut"} and (satz, True) in luecken(e),
    f"Rechenfehler am Winkelkopf: {[b.text() for b in e.befunde]} {luecken(e)}",
)
block.removeObject(zweite.Name)
op.Gcode = nut()
block.recompute()

# Ein gewinkelter Halter, das Werkzeug wieder senkrecht: Die Operation kennt die Lage aus der
# Maschine. Der Kopf (Ø 60) liegt quer über dem Werkzeug.
from camaddon import halter_rohteil as hr  # noqa: E402

aufnahme = np.array(
    ((0.0, 0.0, -1.0), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0))
)  # Z der Aufnahme liegt in −X
winkel = hl.Halter(kennung="winkel", richtung=hl.GEWINKELT, winkel=90.0, versatz=70.0, kopf_d=60.0,
                   abschnitte=[hl.Abschnitt(40.0, 40.0, 40.0)])  # fmt: skip
lage = hl.lage(winkel).toMatrix()
achse = np.array([lage.A13, lage.A23, lage.A33])  # die Werkzeugachse in der Aufnahme
quer = np.array((0.0, 1.0, 0.0))
drehung = np.column_stack([np.cross(quer, achse), quer, achse]).T  # sie wird Z im Job
bahn = [(x, 40.0, z) for z in (80.0, *LAGEN) for x in (30.0, 60.0, 90.0)]
masse = rw.masse_des_werkzeugs(t1(durchmesser=10.0, schneidenlaenge=22.0, schaft=10.0))
for heraus, tief in ((40.0, 5.0), (46.0, 0.0), (20.0, 25.0)):
    abtrag = rm.QuaderAbtrag(
        rm.Quader(0, 120, 0, 80, 0, 60), bahn, np.zeros(len(bahn), dtype=int),
        np.ones(len(bahn), dtype=bool), {0: 5.0}, 0.0, [],
    )  # fmt: skip
    funde, nicht = hr.pruefen(
        abtrag, {0: (masse, heraus + 40.0, winkel)},
        lambda _n: lambda k: np.repeat(drehung[None], len(k), axis=0),
    )  # fmt: skip
    ist = funde[0].tiefe if funde else 0.0
    pruefe(abs(ist - tief) < 0.02 and not nicht, f"gewinkelt, {heraus:g} heraus: {funde} {nicht}")
    funde, nicht = hr.pruefen(abtrag, {0: (masse, heraus + 40.0, winkel)}, lambda _n: None)
    pruefe(funde == {} and nicht == {0: hr.GEWINKELT}, f"gewinkelt, zu viele Lagen: {nicht}")

# Die Vorauswahl für schräge Zylinder (enger_schraeg) darf nichts wegwerfen: Nie weniger tief als
# die genaue Rechnung, an zufälligen Stellen über einem Rohteil mit einer Tasche.

zufall = np.random.default_rng(7)
klotz = rm.Quader(0, 60, 0, 50, 0, 30)
klotz.h[(np.abs(klotz.x - 25) < 12)[:, None] & (np.abs(klotz.y - 20) < 9)[None, :]] = 8.0
neigung, dreh = np.radians(zufall.uniform(2, 75, 300)), zufall.uniform(0, 2 * math.pi, 300)
achsen = np.stack(
    [np.sin(neigung) * np.cos(dreh), np.sin(neigung) * np.sin(dreh), np.cos(neigung)], axis=1
)
spitzen = zufall.uniform((-10, -10, 0), (70, 60, 30), (300, 3))
klotz.anfang = klotz.h.copy()
schraeg = SimpleNamespace(quader=klotz, operation=np.zeros(300, dtype=int), punkte=spitzen,
                          achsen=achsen, koerper={})  # fmt: skip
stand = hr._Kasten(schraeg)
walze = hr.Zylinder(hr.HALTER, hr.HALTER, 12.0, True, 9.0, 80.0)
anfang, ende = spitzen + walze.von * achsen, spitzen + walze.bis * achsen
i0, i1, j0, j1, tiefster = stand.kasten(anfang, ende, walze.radius, achsen)
hoechstens = np.minimum(
    *(stand.enger_schraeg(anfang, achsen, walze.radius, grob) for grob in (hr.GROB, 1))
)
genau = np.zeros(300)
for k in range(300):
    strahlen = stand.strahlen(int(i0[k]), int(i1[k]), int(j0[k]), int(j1[k]), float(tiefster[k]))
    treffer = hr._tiefe(walze, strahlen, spitzen[k], achsen[k], anfang[k], ende[k], 0.0)
    genau[k] = treffer[0] if treffer else 0.0
pruefe(int((genau > 0).sum()) > 50, f"schräge Vorauswahl: nur {int((genau > 0).sum())} Treffer")
pruefe(bool((genau <= np.maximum(hoechstens, 0.0) + 1e-6).all()), "schräge Vorauswahl verwirft")

# Am Abtrag selbst: Werkzeuge, deren Maße nicht zum weggenommenen Kreis passen, und zwei Operationen.
senkrecht = [(60.0, 40.0, 80.0), (60.0, 40.0, 20.0), (60.0, 40.0, 80.0)]


def funde_von(bahnen, werkzeuge, fraeser, auslassen=(), koerper=None):
    punkte = [q for bahn in bahnen for q in bahn]
    nummern = np.repeat(np.arange(len(bahnen)), [len(bahn) for bahn in bahnen])
    abtrag = rm.QuaderAbtrag(
        koerper or rm.Quader(0, 120, 0, 80, 0, 60), punkte, nummern,
        np.ones(len(punkte), dtype=bool), fraeser, 0.0, [],
    )  # fmt: skip
    funde, nicht = hr.pruefen(abtrag, werkzeuge, None, auslassen)
    pruefe(nicht == {}, f"nicht geprüft: {nicht}")
    pruefe(float(abtrag.quader.h.min()) == abtrag.quader.z_bis, "der Abspieler ist nicht frisch")
    return {k: (f.art, round(f.tiefe, 2)) for k, f in funde.items()}


def masse_von(d, schneide, schaft, hals_d=0.0, hals=0.0):
    return rw.Werkzeugmasse(d, schneide, hals_d, hals, schaft, 120.0)


gerade = hl.Halter(abschnitte=[hl.Abschnitt(50.0, 40.0, 40.0)])
for name, werkzeug, form, soll in (
    # Ein Gewindebohrer M10 trägt nur sein Kernloch (Ø 8,5) ab, sein Schaft hat Ø 10.
    ("Gewindebohrer M10", masse_von(10, 20, 10), 4.25, {}),
    ("Reibahle, dünner Schaft", masse_von(12, 25, 10), 6.0, {}),
    ("Kegelsenker", masse_von(25, 12, 10), ff.scheibe(12.5), {}),
    ("Scheibenfräser", masse_von(40, 4, 16, 12, 30), 20.0, {}),
    ("Fräser mit dickerem Schaft", masse_von(6, 13, 10), 3.0, {0: ("schaft", 27.0)}),
):
    ist = funde_von([senkrecht], {0: (werkzeug, 95.0, gerade)}, {0: form})
    pruefe(ist == soll, f"{name}: {ist}")
# Was die Operation davor weggenommen hat, ist weg; ohne sie steckt der Halter 10 mm darin. Eine
# Operation, die nur abtragen darf (Ringnut unter dem Rand), meldet selbst nichts.
kreise = [
    (60 + r * math.cos(w), 40 + r * math.sin(w), 45.0)
    for r in (0.0, 8.0, 16.0)
    for w in np.linspace(0, 2 * math.pi, 73)
]
kurz_t1 = (masse_von(10, 22, 10), 80.0, gerade)
gross_t2 = (masse_von(10, 22, 10), 120.0, gerade)
ist = funde_von([kreise, senkrecht], {0: gross_t2, 1: kurz_t1}, {0: 5.0, 1: 5.0})
pruefe(ist == {}, f"zweite Operation in der Tasche der ersten: {ist}")
ist = funde_von([senkrecht], {0: kurz_t1}, {0: 5.0})
pruefe(ist == {0: ("halter", 10.0)}, f"ohne die Tasche: {ist}")
ist = funde_von([senkrecht], {0: kurz_t1}, {0: 5.0}, auslassen={0})
pruefe(ist == {}, f"nur abtragen: {ist}")
# Wo nichts mehr steht (bis auf den Boden weg), ist auch der Boden nichts: Der Halter darf darunter.
leer = rm.Quader(0, 120, 0, 80, 0, 60)
leer.anfang = np.full(leer.h.shape, 0.0)
leer.zuruecksetzen()
abtrag = rm.QuaderAbtrag(
    leer,
    [(60.0, 40.0, 80.0), (60.0, 40.0, -60.0)],
    np.zeros(2, dtype=int),
    np.ones(2, dtype=bool),
    {0: 5.0},
    0.0,
    [],
)
pruefe(hr.pruefen(abtrag, {0: kurz_t1}) == ({}, {}), "Halter unter dem leeren Boden")
# Zu viel zu rechnen: Dann ist die Operation nicht geprüft statt halb.
hoechstens, hr.KNOTEN_HOECHSTENS = hr.KNOTEN_HOECHSTENS, 0
befunde, e = im_rohteil(nut(), 40.0)
hr.KNOTEN_HOECHSTENS = hoechstens
pruefe(
    befunde == []
    and (
        "Halter und Schaft gegen stehendes Rohteil in „Nut“ (die Rechnung wäre zu groß)", False
    ) in luecken(e),
    f"zu viel: {luecken(e)}",
)  # fmt: skip

# Dieselbe Berührung nicht zweimal: Das Teil füllt das Rohteil jetzt aus (120 × 80 × 60 mit der Nut),
# der Halter steckt im Teil – ein Befund. Steht über dem Teil noch 3 mm Rohteil, das keiner räumt,
# braucht der Halter dafür mehr Ausspannung: Dann steht beides da.
genutet = Part.makeBox(120, 80, 60).cut(Part.makeBox(60, 10, 45, FreeCAD.Vector(30, 35, 15)))
for x in (30, 90):
    genutet = genutet.cut(Part.makeCylinder(5, 45, FreeCAD.Vector(x, 40, 15)))
platte.Shape = genutet
for ueber, anzahl in ((0.0, 0), (3.0, 1)):
    block_job.Stock.ExtZpos = ueber
    block.recompute()
    befunde, e = im_rohteil(nut(), 40.0)
    am_teil = [b for b in e.befunde if b.halter_am_teil == 0 and not b.im_rohteil]
    pruefe(
        len(am_teil) == 1
        and len(befunde) == anzahl
        and all(math.ceil(b.mindestens) == 48 for b in befunde),
        f"im Teil und im Rohteil, {ueber:g} mm darüber: {[b.text() for b in e.befunde]}",
    )
# Ebenso der Schaft, der keine solche Zahl hat.
block_job.Stock.ExtZpos = 0.0
block.recompute()
befunde, e = im_rohteil(nut(), 50.0, schneidenlaenge=20.0, schaft=12.0)
pruefe(
    befunde == [] and any(b.a == "der Schaft von T1" and b.beruehrung for b in e.befunde),
    f"Schaft im Teil und im Rohteil: {[b.text() for b in e.befunde]}",
)
FreeCAD.closeDocument(block.Name)

# An der Stange (4. Achse), radial und mit Versatz quer (Y): Ø 80, ein Loch 30 tief (die Spitze 10 mm
# über der Drehmitte), Halter Ø 40, 25 mm heraus – seine Unterkante 35 mm über der Mitte steckt 5 mm
# in der Stange. 30 mm heraus ist er frei; der Schaft wie die Schneide steckt nie darin.
for q in (0.0, 8.0):
    for phi in (0.0, 137.0):
        for heraus, soll in ((25.0, {0: ("halter", 5.0)}), (30.0, {})):
            n = 3
            stange = rm.Stange(40.0, -100.0, 0.0)
            abtrag = rm.Abtrag(
                stange, FreeCAD.Vector(0, 0, 1), FreeCAD.Vector(1, 0, 0),
                (np.full(n, -50.0), np.array([60.0, 10.0, 60.0]), np.full(n, phi), np.full(n, q),
                 np.zeros(n, dtype=int), np.ones(n, dtype=bool)),
                {0: 5.0}, 0.0, [],
            )  # fmt: skip
            funde, nicht = hr.pruefen(abtrag, {0: (masse_von(10, 22, 10), 50.0 + heraus, gerade)})
            ist = {k: (f.art, round(f.tiefe, 1)) for k, f in funde.items()}
            pruefe(
                ist == soll and not nicht, f"Stange, Y {q:g}, A {phi:g}, {heraus:g} heraus: {ist}"
            )

FreeCAD.closeDocument(teil.Name)
FreeCAD.closeDocument(asm.Document.Name)
assert not fehler, "\n".join(fehler)
print("OK", os.path.basename(__file__))
