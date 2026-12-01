# Fläche hobeln über eine Skizze (Manuel, 2026-12-01: „dass man eine Skizze zeichnet … die Skizze
# auswählt und dann bearbeiten drückt und dann als Hobeln sozusagen schon dasteht. Und natürlich
# sollte sie umlaufend sein“). Eine Platte 180 × 120 × 8, darauf eine Erhöhung 120 × 60 R 10, 2 hoch:
# die Skizze auf ihrer Oberseite – einmal die ganze Erhöhung, einmal ein Band (innen 90 × 30 R 4
# ausgespart). Geprüft: die Fläche gefunden, falsche Skizzen mit einem Satz abgewiesen, Spuren von
# außen nach innen, alle in der Skizze, und die Klinge überstreicht die ganze Fläche bis auf die
# Ecken, um die sie nicht enger drehen kann.
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import FreeCAD  # noqa: E402
import numpy as np  # noqa: E402
import Part  # noqa: E402

from camaddon import hobeln_bahn as hb  # noqa: E402
from camaddon import hobeln_flaeche as hf  # noqa: E402
from camaddon import sprache  # noqa: E402

sprache.setze_sprache("de")

V = FreeCAD.Vector
fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)
        print("FEHLER", text)


def rr(a, b, r, z=0.0):
    return Part.Wire(Part.makePlane(a - 2 * r, b - 2 * r, V(-a / 2 + r, -b / 2 + r, z)).Wires[0]
                     ).makeOffset2D(r, 0, False, False, False)  # fmt: skip


form = (
    Part.makeBox(180, 120, 8, V(-90, -60, 0))
    .fuse(Part.Face(rr(120, 60, 10, 8)).extrude(V(0, 0, 2)))
    .removeSplitter()
)
w = hb.Hobelwerte(breite=4.0, laenge=2.0, versatz=0.0, zustellung=0.05, rest=0.2, sicher=15.0,
                  vorschub=3000.0)  # fmt: skip

# Falsche Skizzen: offen, neben der Fläche, über sie hinaus.
for name, skizze, erwartet in (
    ("offen", Part.Wire([Part.LineSegment(V(0, 0, 10), V(10, 0, 10)).toShape()]), "geschlossen"),
    ("daneben", rr(120, 60, 10, 9.0), "auf keiner Fläche"),
    ("drüber", rr(150, 60, 10, 10.0), "hinaus"),
):
    try:
        hf.aus_skizze(form, skizze, "S")
        pruefe(False, f"{name}: geht")
    except ValueError as f:
        pruefe(erwartet in str(f), f"{name}: {f}")


def abstand_zu_spuren(punkte, bahn, z_ende):
    """Je Punkt (x, y) der Abstand zur nächsten Strecke, die die Klinge auf Endtiefe fährt."""
    a, b = [], []
    for p, q, s in zip(bahn.punkte, bahn.punkte[1:], bahn.spur[1:], strict=False):
        if s is not None and not q.eilgang and q.z <= z_ende + 1e-6 and p.z <= z_ende + 1e-6:
            a.append((p.x, p.y))
            b.append((q.x, q.y))
    a, b = np.array(a), np.array(b)
    d = b - a
    l2 = np.maximum((d * d).sum(1), 1e-18)
    ergebnis = []
    for x, y in punkte:
        t = np.clip(((x - a[:, 0]) * d[:, 0] + (y - a[:, 1]) * d[:, 1]) / l2, 0, 1)
        ergebnis.append(float(np.hypot(x - a[:, 0] - t * d[:, 0], y - a[:, 1] - t * d[:, 1]).min()))
    return ergebnis


radius = hb._eckradius(w)
for name, skizze, spuren_soll in (
    ("ganz", rr(120, 60, 10, 10.0), 12),
    ("band", Part.Compound([rr(120, 60, 10, 10.0), rr(90, 30, 4, 10.0)]), 6),
):
    fl = hf.aus_skizze(form, skizze, "Skizze")
    pruefe(abs(fl.z - 10.0) < 1e-6, f"{name}: Höhe {fl.z}")
    bahn = hf.planen(fl, w)
    print(ascii(f"{name}: {fl.text()} - {bahn.spuren} Spuren, {len(bahn.punkte)} Saetze, "
                f"{bahn.zeit:.1f} min"))  # fmt: skip
    pruefe(bahn.spuren == spuren_soll, f"{name}: {bahn.spuren} Spuren statt {spuren_soll}")
    # Alle Sätze im Vorschub in der Skizze (die Klingenmitte), der tiefste auf der Fläche.
    flaeche = fl.region
    draussen = [
        (round(p.x, 2), round(p.y, 2)) for p, s in zip(bahn.punkte, bahn.spur, strict=True)
        if s is not None and not flaeche.isInside(V(p.x, p.y, fl.z), 1e-3, True)
    ]  # fmt: skip
    pruefe(not draussen, f"{name}: Sätze außerhalb der Skizze {draussen[:5]}")
    tiefste = min(p.z for p in bahn.punkte)
    pruefe(abs(tiefste - fl.z) < 1e-9, f"{name}: tiefster Satz {tiefste}")
    # Außen zuerst: der mittlere Abstand zur Mitte nimmt Spur für Spur ab.
    mitte_je = {}
    for p, s in zip(bahn.punkte, bahn.spur, strict=True):
        if s is not None:
            mitte_je.setdefault(s, []).append(max(abs(p.x) / 120.0, abs(p.y) / 60.0))
    folge = [max(mitte_je[k]) for k in sorted(mitte_je)]
    pruefe(folge == sorted(folge, reverse=True), f"{name}: nicht außen zuerst {folge}")
    # Überstrichen: jeder Punkt der Fläche (Raster 1 mm) höchstens die halbe Klinge von einer Spur
    # auf Endtiefe – außer in den Ecken, um die die Klinge nicht enger dreht als `radius`.
    raster = [
        (x, y) for x in np.arange(-59.5, 60, 1.0) for y in np.arange(-29.5, 30, 1.0)
        if flaeche.isInside(V(x, y, fl.z), 1e-6, True)
    ]  # fmt: skip
    weit = abstand_zu_spuren(raster, bahn, fl.z)
    offen = [q for q, d in zip(raster, weit, strict=True) if d > w.breite / 2.0 + 1e-3]
    zone = radius + w.breite + 2.0  # in den Ecken: um die Radien der Erhöhung
    ausserhalb = [q for q in offen if abs(q[0]) < 50.0 - zone or abs(q[1]) < 20.0 - zone]
    print(f"{name}: {len(offen)} Rasterpunkte offen, außerhalb der Ecken {len(ausserhalb)}")
    pruefe(not ausserhalb, f"{name}: nicht gehobelt bei {ausserhalb[:5]}")

# Neben der Erhöhung ist nichts höher: die Klinge darf 0,5 über die Kante (hf._rand_frei). Ein Band
# auf der Platte rund um die Erhöhung hat innen eine Wand – dort nicht.
pruefe(hf.aus_skizze(form, rr(120, 60, 10, 10.0), "S").rand == hf.UEBERSTAND, "Erhöhung: kein Rand")
um = hf.aus_skizze(form, Part.Compound([rr(160, 100, 10, 8.0), rr(120, 60, 10, 8.0)]), "S")
pruefe(um.rand == 0.0, f"Band um die Erhöhung: Rand {um.rand} an der Wand")

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
