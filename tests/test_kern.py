# Prüft den Rechenkern cam-kernel (kernel/, Brücke camaddon/kern.py) gegen die Hüllfläche in
# Python (hoehenfeld.zeilen_stueck): gleiches Ergebnis an einem Körper mit Ebenen, Schrägen und
# Rundungen für Schaft-, Kugel-, Torus- und Fasenfräser; der Rückfall, wenn der Kern fehlt; und
# dass hoehenfeld ihn bei großen Aufgaben wirklich nimmt.
import os
import sys

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import numpy as np
import Part

from camaddon import fraeserform as ff
from camaddon import hoehenfeld as hf
from camaddon import kern

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


V = FreeCAD.Vector
# Platte mit Kugelkuppe, schrägem Keil und Bohrung: Ebenen, Schrägen, Rundungen, senkrechte Wände.
koerper = Part.makeBox(60, 40, 10)
koerper = koerper.fuse(
    Part.makeSphere(12, V(18, 20, 6)).common(Part.makeBox(60, 40, 40, V(0, 0, 10)))
)
keil = Part.makeBox(20, 30, 12, V(36, 5, 10)).cut(
    Part.makeBox(40, 40, 30, V(36, 0, 10)).rotate(V(36, 0, 22), V(0, 1, 0), -25)
)
koerper = koerper.fuse(keil).cut(Part.makeCylinder(4, 30, V(48, 32, -5)))
netz = hf.netz_ohne(koerper, [], 0.02)
pruefe(len(netz.dreiecke) > 500, f"Probekörper: nur {len(netz.dreiecke)} Dreiecke")

# Das Raster liegt bewusst schief zu den Kanten des Körpers: Steht die Achse genau einen Radius
# neben einer Wand (der Fräser berührt sie nur), ist „getroffen“ Ansichtssache – dort sind sich
# auch die Python-Wege untereinander nicht einig (Kugel Ø 6, 3 mm neben dem Keil).
SCHRITT = 0.4
u0, anzahl = -8.053, int(76 / SCHRITT) + 1
v = np.arange(-8.137, 48.0 + 1e-9, 0.4)
FORMEN = {
    "Schaft Ø 12": (ff.scheibe(6.0), 1e-6),
    "Kugel Ø 6": (ff.kugel(3.0), 5e-3),
    "Torus Ø 10 R 1": (ff.torus(5.0, 1.0), 5e-3),
    "Fase 90° Ø 8": (ff.kegel(0.5, 4.0, 3.5), 5e-3),
}

if kern.pfad() is None:
    # Auf einem System ohne mitgelieferten Kern: nur der Rückfall.
    pruefe(
        sys.platform != "linux" or os.uname().machine != "x86_64", "Linux x86_64: der Kern fehlt"
    )
    pruefe(
        kern.huellflaeche(netz, ff.scheibe(6.0), v, u0, SCHRITT, anzahl) is None,
        "ohne Kern: nicht None",
    )
else:
    for name, (form, toleranz) in FORMEN.items():
        for laengs_x in (True, False):
            k = kern.huellflaeche(netz, form, v, u0, SCHRITT, anzahl, laengs_x)
            p = hf.zeilen_stueck(netz, form, v, u0, SCHRITT, anzahl, laengs_x)
            if k is None:
                pruefe(False, f"{name}: der Kern gibt nichts zurück")
                continue
            pruefe(k.shape == p.shape, f"{name}: Feld {k.shape} statt {p.shape}")
            gleich_leer = np.array_equal(np.isfinite(k), np.isfinite(p))
            pruefe(gleich_leer, f"{name} (längs x: {laengs_x}): andere Stellen ohne Treffer")
            if gleich_leer:
                ab = float(np.abs(k[np.isfinite(k)] - p[np.isfinite(p)]).max())
                pruefe(
                    ab <= toleranz, f"{name} (längs x: {laengs_x}): weicht {ab * 1000:.2f} µm ab"
                )
    # hoehenfeld nimmt den Kern bei großen Aufgaben – und rechnet ohne ihn dasselbe.
    gerufen = []
    echt = kern.huellflaeche
    kern.huellflaeche = lambda *a, **k: gerufen.append(1) or echt(*a, **k)
    try:
        mit = hf._je_zeile(netz, ff.kugel(3.0), v, u0, SCHRITT, anzahl, True)
    finally:
        kern.huellflaeche = echt
    pruefe(bool(gerufen), "hoehenfeld._je_zeile nimmt den Kern nicht")
    os.environ["CAMADDON_KERN"] = "aus"
    try:
        pruefe(kern.pfad() is None, "CAMADDON_KERN=aus schaltet den Kern nicht ab")
        ohne = hf.zeilen_stueck(netz, ff.kugel(3.0), v, u0, SCHRITT, anzahl, True)
    finally:
        del os.environ["CAMADDON_KERN"]
    beide = np.isfinite(mit) & np.isfinite(ohne)
    pruefe(float(np.abs(mit[beide] - ohne[beide]).max()) <= 5e-3, "mit und ohne Kern verschieden")
    # Ein kaputter Auftrag: None, kein Absturz.
    kaputt = hf.vh.Netz(netz.punkte, np.array([[0, 1, 10**6]]), 0.02)
    pruefe(
        kern.huellflaeche(kaputt, ff.scheibe(6.0), v, u0, SCHRITT, anzahl) is None,
        "kaputtes Netz: nicht None",
    )

if fehler:
    raise AssertionError("\n".join(fehler))
print("OK test_kern")
