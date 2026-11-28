# Prüft gui_bearbeitung.wand_ohne_rohteil (W-034): Vor welcher Wand steht kein Rohteil? Am C-Ring
# aus Rundmaterial Ø 60 ist der Mantel schon fertig, im Quader nicht; die Bohrung und der Schlitz
# haben immer Rohteil davor. Seit 2026-11-28 ohne isInside am Teil (an der Gravurplatte stand das
# Fenster dafür bis 28,7 s): Das Ergebnis muss dasselbe bleiben, auch für eine Wand, deren
# Normale ins Teil zeigt (die Bohrung).
import os
import sys

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import Part

from camaddon import gui_bearbeitung as ba

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


V = FreeCAD.Vector
ring = Part.makeCylinder(30, 20).cut(Part.makeCylinder(15, 20))
ring = ring.cut(Part.makeBox(5, 40, 20, V(-2.5, 0, 0)))
rund = Part.makeCylinder(30, 21)
quader = Part.makeBox(62, 62, 21, V(-31, -31, 0))


def frei(rohteil):
    return {
        f"Face{i + 1}"
        for i, f in enumerate(ring.Faces)
        if ba.wand_ohne_rohteil(ring, f"Face{i + 1}", rohteil)
    }


def mantel():
    return {
        f"Face{i + 1}"
        for i, f in enumerate(ring.Faces)
        if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - 30) < 1e-6
    }


im_rund, im_quader = frei(rund), frei(quader)
pruefe(mantel() <= im_rund, f"Rundmaterial: Mantel nicht frei ({sorted(im_rund)})")
pruefe(not (mantel() & im_quader), f"Quader: Mantel frei ({sorted(im_quader)})")
innen = {
    f"Face{i + 1}"
    for i, f in enumerate(ring.Faces)
    if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - 15) < 1e-6
}
pruefe(not (innen & (im_rund | im_quader)), "Bohrung ohne Rohteil davor")

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
