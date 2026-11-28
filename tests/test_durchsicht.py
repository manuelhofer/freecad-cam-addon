# SPDX-License-Identifier: LGPL-2.1-or-later
"""Prüfdatei der Durchsicht (durchsicht.py) – ohne Oberfläche, an ausgedachten Bahnen:
Gleich-/Gegenlauf, unnötiges Abheben, Eilgang ins Material, Schräge ohne Fehlalarm, Luft im
Vorschub, Wackeln, Einweg-Rückfahrt, doppelt gefahren, senkrechtes Eintauchen, Kehren."""

import os
import sys

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import numpy as np
import Path

from camaddon import durchsicht as ds
from camaddon import fraeserform as ff

FEHLER = []


def pruefe(bedingung, text):
    if not bedingung:
        FEHLER.append(text)
        print("FEHLT:", text, flush=True)


class _Op:
    def __init__(self, befehle):
        class _P:
            pass

        self.Path = _P()
        self.Path.Commands = [Path.Command(n, p) for n, p in befehle]


def feld(h=10.0, soll=None):
    """Block 0…100 × 0…50, Material bis h, Raster 0,5."""
    x = np.arange(0.0, 100.01, 0.5)
    y = np.arange(0.0, 50.01, 0.5)
    return ds._Feld(x, y, np.full((len(x), len(y)), h), soll)


R6 = ff.scheibe(6.0)
F = 10.0  # mm/s


def g0(x, y, z):
    return ("G0", {"X": x, "Y": y, "Z": z})


def g1(x, y, z, f=F):
    return ("G1", {"X": x, "Y": y, "Z": z, "F": f})


def lauf(befehle, f=None, form=R6, **k):
    f = f or feld()
    z, _ = ds.op_ansehen(f, _Op(befehle), form, F, **k)
    return z


# 1) Seitlich an der Kante y = 0 entlang (der Fräser bei y = −4 nimmt 2 mm): +X → Material links
# → Gegenlauf (M3); −X → Material rechts → Gleichlauf.
z = lauf([g0(-10, -4, 20), g0(-10, -4, 5), g1(110, -4, 5)])
pruefe(z["gegenlauf_mm"] > 90 and z["gleichlauf_mm"] < 5, f"Gegenlauf +X: {z}")
z = lauf([g0(110, -4, 20), g0(110, -4, 5), g1(-10, -4, 5)])
pruefe(z["gleichlauf_mm"] > 90 and z["gegenlauf_mm"] < 5, f"Gleichlauf −X: {z}")
z = lauf([g0(110, -4, 20), g0(110, -4, 5), g1(-10, -4, 5)], m3=False)
pruefe(z["gegenlauf_mm"] > 90, f"M4 dreht es um: {z}")

# 2) Zwei Schnitte in einer schon geräumten Tasche, dazwischen hinauf auf 20 und wieder hinab:
# der gerade Weg auf z 5 ist frei → unnötig.
f = feld()
f.h[(f.x[:, None] > 20) & (f.x[:, None] < 80) & (f.y[None, :] > 10) & (f.y[None, :] < 40)] = 4.0
z = lauf([g0(30, 25, 20), g0(30, 25, 5), g1(30, 25, 4.5), g1(40, 25, 4.5), g0(40, 25, 20),
          g0(60, 25, 20), g0(60, 25, 5), g1(60, 25, 4.5), g1(70, 25, 4.5)], f=f)  # fmt: skip
pruefe(z["abheben"] == 1 and z["abheben_unnoetig"] == 1, f"unnötig abgehoben: {z}")
# Dazwischen eine Wand (Material bis 10 bei x 48…52): nicht unnötig, aber außen herum? Nein –
# die Tasche ist zu (rundum Material), also gar nicht.
f = feld()
f.h[(f.x[:, None] > 20) & (f.x[:, None] < 80) & (f.y[None, :] > 10) & (f.y[None, :] < 40)] = 4.0
f.h[(f.x > 48) & (f.x < 52), :] = 10.0
z = lauf([g0(30, 25, 20), g0(30, 25, 5), g1(30, 25, 4.5), g1(40, 25, 4.5), g0(40, 25, 20),
          g0(60, 25, 20), g0(60, 25, 5), g1(60, 25, 4.5), g1(70, 25, 4.5)], f=f)  # fmt: skip
pruefe(z["abheben"] == 1 and z["abheben_unnoetig"] == 0 and z["abheben_aussen_herum"] == 0,
       f"Wand dazwischen: {z}")  # fmt: skip

# 3) Eilgang durchs Material: gemeldet.
z = lauf([g0(-10, 25, 20), g0(-10, 25, 5), g0(110, 25, 5)])
pruefe(z["eilgang_im_material_mm"] > 90, f"Eilgang im Material: {z}")

# 4) Eine Rampe hinab und senkrecht hinauf: kein Eilgang „im Material“ (bis 0.0 der Durchsicht
# sah die Zelle hinter dem Anfang einer Schräge nur die Höhe des Anfangs – 89 mm Fehlalarm).
z = lauf([g0(-10, 25, 20), g0(-10, 25, 12), g1(5, 25, 12), g1(20, 25, 5), g0(20, 25, 20)])
pruefe(z["eilgang_im_material_mm"] < 0.01, f"Rampe ohne Fehlalarm: {z}")

# 5) Luft im Vorschub: über einer leeren Fläche.
f = feld(h=0.0)
z = lauf([g0(-10, 25, 20), g0(-10, 25, 5), g1(110, 25, 5)], f=f)
pruefe(z["luft_mm"] > 110 and z["schnitt_mm"] < 1, f"Luft im Vorschub: {z}")
# … aber nicht an einer fertigen Wand (das Fertigteil daneben).
f = feld(h=0.0)
soll = np.full(f.h.shape, -np.inf)
soll[:, f.y > 31.5] = 10.0
f.h[:, f.y > 31.5] = 10.0
f.soll = soll
z = lauf([g0(-10, 25, 20), g0(-10, 25, 5), g1(110, 25, 5)], f=f)
pruefe(z["luft_mm"] < 5 and z["am_teil_mm"] > 100, f"an der Wand keine Luft: {z}")
# Eine Lücke bis LUECKE zwischen zwei Schnitten ist Schnitt (das Raster sieht einen Span schmaler
# als eine Zelle nicht überall – am Flansch 2,5 m „Luft“ auf Ringen mit ae 0,6): Der Fräser
# streift am Rand einzelne Knoten, alle 2,5 mm einen – Luft nur hinter dem letzten (bis 6 mm);
# alle 12 mm einen – Luft dazwischen.
for abstand, luft in ((2.5, False), (12.0, True)):
    f = feld(h=0.0)
    for x_ in np.arange(12.0, 90.0, abstand):
        f.h[int(round(x_ / 0.5)), int(round(30.5 / 0.5))] = 10.0
    schritte = [g1(10 + 0.5 * k, 25, 5) for k in range(1, 161)]  # in Sätzen von 0,5 mm
    z = lauf([g0(10, 25, 20), g0(10, 25, 5)] + schritte, f=f)
    pruefe(
        (z["luft_mm"] > 40.0 if luft else z["luft_mm"] < 6.0),
        f"Abstand {abstand} mm: Luft {z['luft_mm']:.1f}",
    )

# 6) Wackeln: kurze Sätze, die abwechselnd links und rechts knicken; eine Gerade wackelt nicht.
zick = [g0(0, 25, 20), g0(0, 25, 5)] + [g1(1.0 * k, 25 + (0.3 if k % 2 else 0.0), 5)
                                        for k in range(1, 80)]  # fmt: skip
z = lauf(zick)
pruefe(z["wackeln_xy"] > 50, f"Wackeln: {z}")
z = lauf([g0(0, 25, 20), g0(0, 25, 5)] + [g1(1.0 * k, 25, 5) for k in range(1, 80)])
pruefe(z["wackeln_xy"] == 0 and z["wackeln_mm"] == 0, f"Gerade wackelt nicht: {z}")

# 7) Einweg: drei Zeilen +X, je zurück im Eilgang an den Anfang.
bef = []
for y in (10, 20, 30):
    bef += [g0(-10, y, 20), g0(-10, y, 5), g1(110, y, 5), g0(110, y, 20)]
z = lauf(bef)
pruefe(z["einweg_rueck"] == 2, f"Einweg-Rückfahrt: {z}")

# 8) Doppelt: dieselbe Zeile zweimal im Vorschub.
z = lauf([g0(-10, 25, 20), g0(-10, 25, 5), g1(110, 25, 5), g1(-10, 25, 5)])
pruefe(z["doppelt_mm"] > 100, f"doppelt: {z}")
# … aber nicht zwei Bögen, die sich nur berühren: ein Ring R 10, dann der Halbkreis zum nächsten
# Ring (R 10,3 um die um 0,3 versetzte Mitte) – wie „Bohrung fräsen“ (Flansch: 330 mm „doppelt“).
z = lauf([g0(60, 25, 20), g0(60, 25, 5),
          ("G3", {"X": 40, "Y": 25, "Z": 5, "I": -10, "J": 0, "F": F}),
          ("G3", {"X": 60, "Y": 25, "Z": 5, "I": 10, "J": 0, "F": F}),
          ("G3", {"X": 39.4, "Y": 25, "Z": 5, "I": -10.3, "J": 0, "F": F})])  # fmt: skip
pruefe(z["doppelt_mm"] < 0.01, f"berührende Bögen doppelt: {z['doppelt_mm']:.1f} mm")

# 9) Senkrecht ins Volle mit dem Schaftfräser: gezählt; mit der Kugel nicht.
z = lauf([g0(50, 25, 20), g0(50, 25, 11), g1(50, 25, 5)])
pruefe(z["eintauchen_voll"] == 1 and z["eintauchen_tiefe_mm"] > 4.9, f"eintauchen: {z}")
z = lauf([g0(50, 25, 20), g0(50, 25, 11), g1(50, 25, 5)], form=ff.kugel(6.0))
pruefe(z["eintauchen_voll"] == 0, f"Kugel taucht ein: {z}")

# 10) Kehren: Zickzack (Zeilen ±X, kurzer Querschritt) kehrt je Zeile – abwechselnd links und
# rechts herum; ein Umlauf ums Langloch (wendelnd hinab, Halbkreise an den Enden) kehrt immer
# gleich herum und ist kein Hin und Her (platte_langloecher: 16× „Zickzack“, Durchsicht
# 2026-11-28); auf der Stelle zurück (180° in einem Knick) schon.
bef = [g0(10, 5, 20), g0(10, 5, 5)]
for k in range(10):
    x0, x1 = (10, 90) if k % 2 == 0 else (90, 10)
    bef += [g1(x0, 5 + 1.5 * k, 5), g1(x1, 5 + 1.5 * k, 5)]
z = lauf(bef)
pruefe(z["kehren"] >= 9, f"Zickzack kehrt: {z['kehren']}")
bef = [g0(30, 20, 20), g0(30, 20, 10)]
for k in range(6):
    zk = 10 - 1.5 * k
    bef += [g1(70, 20, zk - 0.3)]
    bef += [g1(70 + 5 * np.sin(w), 25 - 5 * np.cos(w), zk - 0.4) for w in np.linspace(0.3, 3.1, 8)]
    bef += [g1(30, 30, zk - 1.1)]
    bef += [g1(30 - 5 * np.sin(w), 25 + 5 * np.cos(w), zk - 1.5) for w in np.linspace(0.3, 3.1, 8)]
    bef += [g1(30, 20, zk - 1.5)]
z = lauf(bef)
pruefe(z["kehren"] <= 1, f"Umlauf ums Langloch kehrt: {z['kehren']}")
bef = [g0(10, 25, 20), g0(10, 25, 5)]
for k in range(10):
    bef += [g1(90 if k % 2 == 0 else 10, 25, 5)]
z = lauf(bef)
pruefe(z["kehren"] >= 9, f"auf der Stelle hin und her: {z['kehren']}")

# 11) Schwellen: unnötiges Abheben ab 3 auffällig.
z0 = dict(z, abheben_unnoetig=3, abheben=3)
pruefe(any("unnötig" in t for t in ds.urteil(z0)), "Schwelle abheben")

if FEHLER:
    raise SystemExit("FEHLER test_durchsicht: " + " | ".join(FEHLER)[:2000])
print("OK test_durchsicht")
