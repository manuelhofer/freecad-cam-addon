# Prüft flaechen_steckbrief und modellstand: Wird das Teil geändert, tragen die Flächen oft andere
# Nummern. Bis 0.464.11 rechnete eine Bearbeitung dann mit der Nummer weiter – und fräste eine andere
# Fläche. Jetzt findet sie ihre Flächen wieder (gleich, kürzer oder tiefer, verschoben) oder sagt, dass
# sie fehlen, und hat dann keine Bahn. Geraten wird nie: Ist die gewählte Bohrung gelöscht, tritt
# keine gleiche an ihre Stelle. Dazu ein Job: Eine neue Verrundung verschiebt die Nummern, die Tasche
# wird tiefer, die Fläche fällt weg; ein nicht geändertes Teil meldet nichts (speichern, laden).
# Drei gleiche Taschen in einer Reihe, die sich verschiebt: Keine Bearbeitung fräst die Tasche einer
# anderen. Neu gewählte Flächen gelten auch, wenn sie so heißen wie die verlorenen. „RestFlaechen“
# geht mit, wenn das Fenster nur „Flaechen“ neu setzt.
import os
import pathlib
import sys
import tempfile
import time

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import Part
import Path.Main.Job as PathJob
from Path.Tool.camassets import user_asset_store

from camaddon import flaechen_steckbrief as sb
from camaddon import form_signatur as fs
from camaddon import job_schnittwerte as js
from camaddon import modellstand as mds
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


def platte(
    hoehe=20.0,
    boden=10.0,
    rund=0.0,
    loecher=((20, 10), (40, 10), (60, 10), (80, 10)),
    links=True,
    taschen_x=(10, 60),
):
    """Platte 100 × 80, zwei gleiche Taschen 30 × 40 bis z `boden`, Bohrungen Ø 6 durch."""
    k = Part.makeBox(100, 80, hoehe)
    if rund:  # zuerst: verschiebt alle Nummern
        ecke = [e for e in k.Edges if abs(e.Length - hoehe) < 1e-9]
        k = k.makeFillet(rund, ecke[:3])
    for i, x in enumerate(taschen_x):
        if i or links:
            k = k.cut(Part.makeBox(30, 40, 50, V(x, 30, boden)))
    for x, y in loecher:
        k = k.cut(Part.makeCylinder(3, 60, V(x, y, -1)))
    return k.removeSplitter()


def boden(form, x=25, z=10.0):
    """Der Name des Taschenbodens unter (x, 50)."""
    return next(f"Face{i + 1}" for i, f in enumerate(form.Faces)
                if isinstance(f.Surface, Part.Plane) and abs(f.BoundBox.ZMax - z) < 1e-6
                and abs(f.BoundBox.ZMin - z) < 1e-6 and f.BoundBox.XMin < x < f.BoundBox.XMax)  # fmt: skip


def bohrung(form, x, y=10):
    return next((f"Face{i + 1}" for i, f in enumerate(form.Faces)
                 if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - 3) < 1e-6
                 and abs(f.Surface.Center.x - x) < 1e-6 and abs(f.Surface.Center.y - y) < 1e-6), None)  # fmt: skip


alt = platte()
links = boden(alt)
waende = [f"Face{i + 1}" for i, f in enumerate(alt.Faces)
          if abs(f.BoundBox.ZMin - 10) < 1e-6 and abs(f.BoundBox.ZMax - 20) < 1e-6
          and f.BoundBox.XMax < 41]  # fmt: skip
pruefe(len(waende) == 4, f"Wände: {waende}")
loch = [bohrung(alt, x) for x in (20, 40, 60, 80)]


def suche(neu, namen):
    return sb.find(neu, sb.describe(alt, namen))


pruefe(suche(platte(), [links, *waende, *loch]) == ({n: n for n in [links, *waende, *loch]}, []),
       "unverändert: nicht dieselben Namen")  # fmt: skip
# Nummern verschoben (Verrundung außen).
neu = platte(rund=4.0)
gefunden, weg = suche(neu, [links, *loch])
pruefe(not weg and gefunden[links] == boden(neu) and gefunden[links] != links
       and [gefunden[n] for n in loch] == [bohrung(neu, x) for x in (20, 40, 60, 80)],
       f"Verrundung: {gefunden}, {weg}, soll {boden(neu)} (alt {links})")  # fmt: skip
# Beide Taschen tiefer: Der Boden liegt woanders, die Wände sind länger.
neu = platte(boden=6.0, rund=4.0)
gefunden, weg = suche(neu, [links, *waende])
pruefe(not weg and gefunden[links] == boden(neu, z=6.0), f"tiefer: {gefunden}, {weg}")
# Platte dicker.
neu = platte(hoehe=26.0)
gefunden, weg = suche(neu, [links, *waende, *loch])
pruefe(not weg and gefunden[links] == boden(neu), f"dicker: {gefunden}, {weg}")
# Die gewählte Tasche weg: die gleiche rechts tritt nicht an ihre Stelle.
gefunden, weg = suche(platte(links=False), [links])
pruefe(weg == [links], f"Tasche gelöscht: {gefunden}")
# Bohrungen: eine verschoben (alle gewählt) – gefunden; eine gelöscht – gemeldet; ist nur die
# gelöschte gewählt und eine andere verschoben, darf sie diese nicht nehmen.
neu = platte(loecher=((25, 10), (40, 10), (60, 10), (80, 10)))
gefunden, weg = suche(neu, loch)
pruefe(not weg and gefunden[loch[0]] == bohrung(neu, 25), f"Bohrung verschoben: {gefunden}, {weg}")
neu = platte(loecher=((24, 10), (44, 10), (60, 10), (80, 10)))
gefunden, weg = suche(neu, loch)
pruefe(not weg and {gefunden[loch[0]], gefunden[loch[1]]} == {bohrung(neu, 24), bohrung(neu, 44)},
       f"zwei verschoben: {gefunden}, {weg}")  # fmt: skip
gefunden, weg = suche(platte(loecher=((40, 10), (60, 10), (80, 10))), loch)
pruefe(weg == loch[:1] and len(gefunden) == 3, f"Bohrung gelöscht: {gefunden}, {weg}")
gefunden, weg = suche(platte(loecher=((45, 10), (60, 10), (80, 10))), loch[:1])
pruefe(weg == loch[:1], f"gelöschte Bohrung nahm die verschobene daneben: {gefunden}")


# Eine Reihe gleicher Taschen (20 breit, Teilung 30), je Tasche eine Bearbeitung, um mehr als eine
# Breite verschoben: Der Boden der 1. liegt jetzt am Platz der 2. – er ist es nicht.
def reihe(d=0.0):
    k = Part.makeBox(200, 60, 20)
    for i in range(3):
        k = k.cut(Part.makeBox(20, 30, 40, V(15 + 30 * i + d, 15, 10)))
    return k


drei = reihe()
for d in (5, 8, 20, 25, 29):
    neu = reihe(d)
    for i in range(3):
        name = boden(drei, x=25 + 30 * i)
        gefunden, weg = sb.find(neu, sb.describe(drei, [name]))
        soll = [boden(neu, x=25 + 30 * i + d)]
        pruefe(list(gefunden.values()) == soll if d < 10 else weg == [name],
               f"Reihe um {d} verschoben, Tasche {i + 1}: {gefunden}, soll {soll} oder verloren")  # fmt: skip


# Dasselbe mit zwei Bohrungen verschiedener Tiefe: Die erste liegt jetzt, wo die zweite war.
def zwei_loecher(d=0.0):
    k = Part.makeBox(100, 40, 30)
    for x, z in ((15, -5), (35, 10)):
        k = k.cut(Part.makeCylinder(3, 90, V(x + d, 10, z)))
    return k


for x in (15, 35):
    name = bohrung(zwei_loecher(), x)
    gefunden, weg = sb.find(zwei_loecher(20), sb.describe(zwei_loecher(), [name]))
    pruefe(weg == [name], f"zwei Bohrungen um ihren Abstand verschoben, x {x}: {gefunden}")

# --- Im Job -------------------------------------------------------------------------------------
fraeser = wz.standardwerkzeug()
einsatz = next(e for e in fraeser.schnittwerte[wz.ALLE] if e.art == wz.SCHRUPPEN)
user_asset_store.set_dir(pathlib.Path(tempfile.mkdtemp()))
ue.uebergeben(wz.Bibliothek([fraeser]))
doc = FreeCAD.newDocument("Steckbrief")
objekt = doc.addObject("Part::Feature", "Teil")
objekt.Shape = alt
doc.recompute()
job = PathJob.Create("Job", [objekt])
doc.recompute()
tc = js.controller_ohne_transaktion(doc, job, fraeser, einsatz)
op = ra.lege_an(job, tc, 4.0, 5.0, 0.0, flaechen=[links])
doc.recompute()
stand = getattr(op, "Modellstand", "")
pruefe(stand and mds.part_changed(op, job) is False, f"Modellstand: {stand[:80]}")


def mitte(op):
    x = [c.Parameters["X"] for c in op.Path.Commands if c.Name in ("G1", "G2", "G3") and "X" in c.Parameters]  # fmt: skip
    return (min(x) + max(x)) / 2 if x else None


vorher = mitte(op)
pruefe(vorher is not None and abs(vorher - 25) < 3, f"Räumen links: Mitte {vorher}")
# Speichern und laden: nichts geändert.
datei = os.path.join(tempfile.mkdtemp(), "steckbrief.FCStd")
name = op.Name
doc.saveAs(datei)
FreeCAD.closeDocument(doc.Name)
doc = FreeCAD.openDocument(datei)
op = doc.getObject(name)
job = js.jobs(doc)[0]
pruefe(op.Modellstand == stand and mds.part_changed(op, job) is False, "nach dem Laden geändert")
op.touch()
doc.recompute()
pruefe(op.Modellstand == stand, "nach dem Neurechnen anders gemerkt")
objekt = doc.getObject("Teil")


def aendere(form):
    objekt.Shape = form
    doc.recompute()
    op.touch()
    doc.recompute()


neu = platte(rund=4.0)
aendere(neu)
pruefe(list(op.Flaechen) == [boden(neu)] and abs(mitte(op) - 25) < 3,
       f"Verrundung im Job: {list(op.Flaechen)} statt {boden(neu)}, Mitte {mitte(op)}")  # fmt: skip
aendere(platte(links=False))
pruefe(len(mds.lost(op)) == 1 and mitte(op) is None,
       f"Fläche weg: {mds.lost(op)}, Mitte der Bahn {mitte(op)}")  # fmt: skip
op.Flaechen = [boden(platte(links=False), x=75)]  # neu gewählt
op.touch()
doc.recompute()
pruefe(not mds.lost(op) and mitte(op) and abs(mitte(op) - 75) < 3, f"neu gewählt: {mitte(op)}")
FreeCAD.closeDocument(doc.Name)


def neuer_job(form):
    doc = FreeCAD.newDocument("Steckbrief2")
    objekt = doc.addObject("Part::Feature", "Teil")
    objekt.Shape = form
    doc.recompute()
    job = PathJob.Create("Job", [objekt])
    doc.recompute()
    return doc, objekt, job, js.controller_ohne_transaktion(doc, job, fraeser, einsatz)


def tasche_mit_radius(z):
    k = Part.makeBox(100, 80, 30).cut(Part.makeBox(60, 40, 40, V(20, 20, z)))
    kanten = [e for e in k.Edges if abs(e.BoundBox.ZMin - z) + abs(e.BoundBox.ZMax - z) < 1e-6]
    return k.makeFillet(3, kanten)


def tiefste(op):
    return min((c.Parameters["Z"] for c in op.Path.Commands if "Z" in c.Parameters), default=None)


# Der Boden heißt vorher und nachher gleich, die Nachbarn sind alle anders: verloren – und neu
# gewählt gilt er wieder, obwohl die Liste dieselbe ist.
alt, neu = tasche_mit_radius(15), tasche_mit_radius(10)
name = boden(alt, x=50, z=15.0)
pruefe(name == boden(neu, x=50, z=10.0), "das Beispiel taugt nicht: Die Nummern sind verschieden")
doc, objekt, job, tc = neuer_job(alt)
op = ra.lege_an(job, tc, 4.0, 5.0, 0.0, flaechen=[name])
doc.recompute()
aendere(neu)
pruefe(mds.lost(op) == [name] and tiefste(op) is None, f"Boden mit Radius: {mds.lost(op)}")
ra.aendere(op, tc, 4.0, 5.0, 0.0, flaechen=[name])
op.touch()
doc.recompute()
pruefe(not mds.lost(op) and tiefste(op) == 10.0, f"gleiche Nummer neu gewählt: {mds.lost(op)}, bis {tiefste(op)}")  # fmt: skip
FreeCAD.closeDocument(doc.Name)


# „RestFlaechen“: am zweiten Boden bleiben 2 mm stehen – auch nachdem das Fenster „Flaechen“ mit
# neuen Nummern gesetzt hat, und wenn der zweite Boden verloren und neu gewählt ist.
def zwei_taschen(z=8.0, rund=False, x=65):
    k = Part.makeBox(140, 60, 20)
    if rund:
        k = k.makeFillet(5, [e for e in k.Edges if abs(e.Length - 20) < 1e-9])
    return k.cut(Part.makeBox(30, 30, 40, V(15, 15, 10))).cut(Part.makeBox(30, 30, 40, V(x, 15, z)))


alt = zwei_taschen()
doc, objekt, job, tc = neuer_job(alt)
op = ra.lege_an(job, tc, 4.0, 5.0, 0.0, flaechen=[boden(alt, 30), boden(alt, 80, 8.0)])
ra.aendere(op, tc, 4.0, 5.0, 0.0, boden_rest=[(boden(alt, 80, 8.0), 2.0)])
op.touch()
doc.recompute()
neu = zwei_taschen(rund=True)
objekt.Shape = neu
doc.recompute()
gezeigt = mds.faces(op, job)
pruefe(gezeigt == [boden(neu, 30), boden(neu, 80, 8.0)], f"das Fenster zeigt {gezeigt}")
ra.aendere(op, tc, 4.0, 5.0, 0.1, flaechen=gezeigt)
op.touch()
doc.recompute()
pruefe(list(op.RestFlaechen) == [boden(neu, 80, 8.0)] and tiefste(op) == 10.0,
       f"RestFlaechen {list(op.RestFlaechen)}, soll {boden(neu, 80, 8.0)}; bis {tiefste(op)}")  # fmt: skip
neu = zwei_taschen(z=6.0, rund=True, x=100)
aendere(neu)
pruefe(len(mds.lost(op)) == 1, f"zweite Tasche woanders: {mds.lost(op)}")
ra.aendere(op, tc, 4.0, 5.0, 0.1, flaechen=[boden(neu, 30), boden(neu, 115, 6.0)])
op.touch()
doc.recompute()
pruefe(not mds.lost(op) and list(op.RestFlaechen) == [boden(neu, 115, 6.0)] and tiefste(op) == 8.0,
       f"neu gewählt: RestFlaechen {list(op.RestFlaechen)}, bis {tiefste(op)}, {mds.lost(op)}")  # fmt: skip
FreeCAD.closeDocument(doc.Name)

# --- Zeit an einem Teil mit vielen Flächen -------------------------------------------------------
viele = Part.makeBox(400, 400, 10)
viele = viele.cut(Part.makeCompound([Part.makeCylinder(3, 12, V(10 + 13 * i, 10 + 13 * j, -1))
                                     for i in range(30) for j in range(30)]))  # fmt: skip
start = time.perf_counter()
fs.signature(viele)
t1 = time.perf_counter()
bild = sb.describe(viele, ["Face7", "Face8", "Face9"])
t2 = time.perf_counter()
sb.find(viele.copy(), bild)
print(f"{len(viele.Faces)} Flächen: Prüfsumme {t1 - start:.3f} s, Steckbrief {t2 - t1:.3f} s, "
      f"suchen {time.perf_counter() - t2:.3f} s")  # fmt: skip
if fehler:
    raise AssertionError("\n".join(fehler))
print("OK", os.path.basename(__file__))
