# Prüft flaechen_steckbrief und modellstand: Wird das Teil geändert, tragen die Flächen oft andere
# Nummern. Bis 0.464.11 rechnete eine Bearbeitung dann mit der Nummer weiter – und fräste eine andere
# Fläche. Jetzt findet sie ihre Flächen wieder (gleich, kürzer oder tiefer, verschoben) oder sagt, dass
# sie fehlen, und hat dann keine Bahn. Geraten wird nie: Ist die gewählte Bohrung gelöscht, tritt
# keine gleiche an ihre Stelle. Dazu ein Job: Eine neue Verrundung verschiebt die Nummern, die Tasche
# wird tiefer, die Fläche fällt weg; ein nicht geändertes Teil meldet nichts (speichern, laden).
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
