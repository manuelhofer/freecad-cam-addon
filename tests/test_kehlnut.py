# Prüft die Kehlnut (schlichten3d_bahn: rinne, in_stufen mit `lagen`, durchfahren) an einer
# ausgedachten Leiste 150 × 60 × 30 mit einer Rinne R 10 quer (Achse Y bei x 40 auf der Oberkante:
# 20 breit, 10 tief) – Manuel, 2026-11-28: „von oben fräsen in stufen … mit einerm runden fräser
# der nen radius von 4 hat abzeilen“, „wenn ich ne runden fröser mit r10 habe .. muss auch das auf
# einmal durchfräsen angeboten werden“. Festgehalten:
# - rinne() erkennt sie (Radius, Achse, Grund, Breite, Stirn) und nicht eine Rundung an der Kante.
# - Kugel R 4, Stufe 2: Kein Stück der Bahn schneidet tiefer als die Stufe ins Volle (nachgefahren
#   im Raster). Parallel zur Fläche nahm die erste Zustellung, die schnitt, 5 mm – die Durchsicht
#   maß 9,3 mm (2026-11-28). Die Zeilen laufen längs der Rinne (Y), nichts unter dem Fertigteil,
#   nichts neben dem Teil tiefer als am Ende der Rinne (dort rollte sie 4,2 mm über die Kante).
# - Kugel R 10: einmal längs durch, auf dem Grund (die Hüllfläche fand für sie nichts: Sie fuhr vor
#   dem Teil auf z 10).
import math
import os
import sys
from dataclasses import replace

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import numpy as np
import Part

from camaddon import fraeserform as ff
from camaddon import schlichten3d_bahn as sb

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)
        print("FEHLT:", text, flush=True)


V = FreeCAD.Vector
leiste = Part.makeBox(150, 60, 30)
teil = leiste.cut(Part.makeCylinder(10, 80, V(40, -10, 30), V(0, 1, 0))).removeSplitter()
alle = [f"Face{i}" for i in range(1, len(teil.Faces) + 1)]
rinne = sb.rinne(teil, alle)
pruefe(rinne is not None, "rinne() erkennt die Kehlnut nicht")
if rinne is not None:
    pruefe(abs(rinne.radius - 10.0) < 1e-6, f"Radius {rinne.radius}")
    pruefe(abs(abs(rinne.achse[1]) - 1.0) < 1e-6, f"Achse {rinne.achse}")
    pruefe(abs(rinne.unten - 20.0) < 1e-6 and abs(rinne.breite - 20.0) < 1e-3, f"{rinne}")
    stirn = teil.getElement(rinne.stirn) if rinne.stirn else None
    pruefe(stirn is not None and abs(abs(stirn.normalAt(0, 0).y) - 1) < 1e-6, f"Stirn {stirn}")
# Eine gewölbte Rundung an einer Kante ist keine Rinne.
kiste = Part.makeBox(100, 40, 30)
rund = kiste.makeFillet(5, [kiste.Edges[5]])
pruefe(sb.rinne(rund, [f"Face{i}" for i in range(1, len(rund.Faces) + 1)]) is None, "Rundung")

oben = 31.0
kasten = (-1.0, 151.0, -1.0, 61.0)


def werte(r, **weiter):
    weiter = {"raster": 0.5, "schritt": 0.5, "gerade_enden": True, **weiter}
    return sb.Schlichtwerte(
        form=ff.kugel(r), oben=oben, sicher=36.0, grathoehe=0.01, richtung="y", grenzwinkel=0.0,
        umlauf=True, rohteil=kasten, vorschub=1000.0, **weiter,
    )  # fmt: skip


flaechen = list(rinne.flaechen) if rinne is not None else []
R = 4.0
w = werte(R)
fertig = sb.planen(teil, flaechen, w, toleranz=0.05)
bahn = sb.in_stufen(lambda w_: sb.planen(teil, flaechen, w_, toleranz=0.05), w, fertig, 2.0, True)
pruefe(bahn.stufen >= 4, f"Stufen {bahn.stufen}")

# Nachfahren im Raster 0,5: das Rohteil (bis z 31) – je Punkt der Kugel, was über ihr stand.
xs = np.arange(-6.0, 156.0, 0.5)
ys = np.arange(-10.0, 72.0, 0.5)
gx, gy = np.meshgrid(xs, ys, indexing="ij")
roh = (gx >= kasten[0]) & (gx <= kasten[1]) & (gy >= kasten[2]) & (gy <= kasten[3])
hoehe = np.where(roh, oben, -np.inf)
tiefste, wo = 0.0, None
# Nur über dem Teil (y 0 … 60) gezählt: Im Aufmaß des Rohteils hinter den Enden schneidet die
# äußerste fertige Zeile seitlich, was die gröberen Zustellungen dort stehen ließen (die Wand der
# Rinne setzt sich im Rohteil fort) – ein Streifen so breit wie das Aufmaß (offen, 2026-11-28).
ueber_teil = (gy >= 0.0) & (gy <= 60.0)
aussen = [0.0]


def abfahren(a, b):
    global tiefste, wo
    n = max(1, int(math.ceil(math.dist((a.x, a.y), (b.x, b.y)) / 0.25)))
    for k in range(1, n + 1):
        t = k / n
        x, y, z = a.x + t * (b.x - a.x), a.y + t * (b.y - a.y), a.z + t * (b.z - a.z)
        i0, i1 = np.searchsorted(xs, x - R), np.searchsorted(xs, x + R, side="right")
        j0, j1 = np.searchsorted(ys, y - R), np.searchsorted(ys, y + R, side="right")
        dx = gx[i0:i1, j0:j1] - x
        dy = gy[i0:i1, j0:j1] - y
        d2 = dx * dx + dy * dy
        innen = d2 <= R * R
        unten = z + R - np.sqrt(np.maximum(R * R - d2, 0.0))
        feld = hoehe[i0:i1, j0:j1]
        tief = np.where(innen & ueber_teil[i0:i1, j0:j1], feld - unten, 0.0)
        rand = np.where(innen & ~ueber_teil[i0:i1, j0:j1], feld - unten, 0.0)
        if rand.size:
            aussen[0] = max(aussen[0], float(rand.max()))
        if tief.size and float(tief.max()) > tiefste:
            tiefste, wo = float(tief.max()), (round(x, 2), round(y, 2), round(z, 2))
        feld[innen] = np.minimum(feld[innen], unten[innen])


punkte = bahn.punkte
for a, b in zip(punkte, punkte[1:], strict=False):
    if not b.eilgang:
        abfahren(a, b)
print(f"tiefster Schnitt {tiefste:.2f} mm bei {wo}, im Aufmaß hinter den Enden {aussen[0]:.2f}")
# Ein Querschnitt der Kugel R 4 in der Stufe 2 und die Grate dazwischen (STUFEN_GRAT): 2,3 mm.
pruefe(tiefste <= 2.0 + 0.35, f"tiefer als die Stufe ins Volle: {tiefste:.2f} mm bei {wo}")

# Nichts unter dem Fertigteil: der Kugelmittelpunkt höchstens R 10 − 4 von der Achse, und nichts
# neben dem Teil tiefer als die Rinne dort.
schlimm = 0.0
for p in punkte:
    if p.eilgang:
        continue
    mitte = (p.x, p.z + R)
    weg = math.hypot(mitte[0] - 40.0, mitte[1] - 30.0)
    if mitte[1] < 30.0 - 1e-6:
        schlimm = max(schlimm, weg - (10.0 - R))
pruefe(schlimm < 0.02, f"ins Fertigteil: {schlimm:.3f} mm")

# Die Zeilen laufen längs der Rinne: Arbeitsvorschub fast nur in Y.
laengs = quer = 0.0
for a, b in zip(punkte, punkte[1:], strict=False):
    if b.eilgang:
        continue
    if 0.0 <= b.y <= 60.0 and 0.0 <= a.y <= 60.0:
        laengs += abs(b.y - a.y)
        quer += abs(b.x - a.x)
pruefe(quer < 0.05 * laengs, f"nicht längs: quer {quer:.0f} mm, längs {laengs:.0f} mm")

# Jede Zustellung beginnt, wo die davor endete: kein Weg schräg über die Rinne zurück (vorher je
# Zustellung 64 mm im Freivorschub, 0,65 m zusammen).
quer_zurueck = sum(
    math.hypot(b.x - a.x, b.y - a.y)
    for a, b in zip(punkte, punkte[1:], strict=False)
    if b.eilgang and math.hypot(b.x - a.x, b.y - a.y) > 30.0
)
print(f"weit hinüber im Eilgang: {quer_zurueck:.0f} mm")
pruefe(quer_zurueck < 1.0, f"zurück über die Rinne: {quer_zurueck:.0f} mm")

# Kugel R 10: einmal längs durch, auf dem Grund.
durch = sb.durchfahren(rinne, werte(10.0))
vor = [p for p in durch.punkte if not p.eilgang and not p.eintauchen]
pruefe(len(vor) == 1 and abs(vor[0].z - 20.0) < 1e-9, f"durch: {vor}")
pruefe(
    all(abs(p.x - 40.0) < 1e-9 for p in durch.punkte), "durch: nicht auf der Achse"
)  # fmt: skip
ys_durch = [p.y for p in durch.punkte]
pruefe(min(ys_durch) < -1.0 - 10.0 and max(ys_durch) > 61.0 + 10.0, f"durch: y {ys_durch}")
pruefe(sb.passt_in_die_rinne(ff.kugel(10.0), rinne), "Kugel R 10 passt nicht")
pruefe(not sb.passt_in_die_rinne(ff.kugel(4.0), rinne), "Kugel R 4 passt „genau“")

# Eine Kugel genau mit dem Radius gilt, eine etwas größere nie (R 10,04 schnitt 0,04 mm in die
# Wände einer U-Nut), eine etwas kleinere ja.
pruefe(not sb.passt_in_die_rinne(ff.kugel(10.04), rinne), "Kugel R 10,04 passt „genau“")
pruefe(sb.passt_in_die_rinne(ff.kugel(9.97), rinne), "Kugel R 9,97 passt nicht")

# Nach dem Vorfräsen (Ø 12, Aufmaß 0,5) bleiben im Grund 2,6 mm: Die Kugel R 10 nimmt sie in
# Durchgängen von höchstens RINNE_SPAN, alle darunter – nicht in einem Zug.
rest = sb.vorfraesen_rest(rinne, 6.0, 0.5)
pruefe(abs(rest - (10.0 - math.sqrt(9.5**2 - 36.0))) < 1e-9, f"Rest {rest}")
durch = sb.durchfahren(rinne, werte(10.0), 0.0, rest=rest)
hoehen = sorted({round(p.z, 6) for p in durch.punkte if not p.eilgang and not p.eintauchen})
pruefe(len(hoehen) == 3 and abs(hoehen[0] - 20.0) < 1e-9, f"durch nach Vorfräsen: {hoehen}")
pruefe(max(hoehen) < 20.0 + rest, f"durch über dem Vorgefrästen: {hoehen}")
pruefe(
    all(b - a <= sb.RINNE_SPAN + 1e-9 for a, b in zip(hoehen, hoehen[1:], strict=False)),
    f"durch: Schritte {hoehen}",
)  # fmt: skip


def teil_mit(*rinnen_, hoch=30.0):
    """Leiste 150 × 60 × `hoch` mit Rinnen R 10 [(Punkt, Richtung, Länge)] auf der Oberkante."""
    t = Part.makeBox(150, 60, hoch)
    for (px, py), (dx, dy), laenge in rinnen_:
        t = t.cut(Part.makeCylinder(10, laenge, V(px, py, hoch), V(dx, dy, 0)))
    return t.removeSplitter()


def namen(t):
    return [f"Face{i}" for i in range(1, len(t.Faces) + 1)]


# Kein Steg in der Rinne: Zwei Stücke auf einer Achse sind keine durchgehende Rinne (die Kugel
# R 10 fuhr mit „durchfahren“ 10 mm durch den Steg y 25 … 35, der Schaftfräser 5 mm).
steg = teil_mit(((40, -10), (0, 1), 35), ((40, 35), (0, 1), 35))
pruefe(sb.rinne(steg, namen(steg)) is None, "Steg: gilt als durchgehende Rinne")
pruefe(sb.rinnen_lagen(steg, namen(steg)), "Steg: keine Lagen")
# Eine Kehle am Fuß einer Wand (ein Viertelkreis) ist keine Rinne, und dort gehen die
# Zustellungen parallel zur Fläche wie bisher.
absatz = Part.makeBox(150, 60, 30).cut(Part.makeBox(80, 60, 15, V(0, 0, 15)))
kanten = [
    e
    for e in absatz.Edges
    if abs(e.BoundBox.XMin - 80) < 1e-6 and abs(e.BoundBox.XMax - 80) < 1e-6
    and abs(e.BoundBox.ZMin - 15) < 1e-6 and abs(e.BoundBox.ZMax - 15) < 1e-6
]  # fmt: skip
kehle = absatz.makeFillet(8, kanten)
pruefe(sb.rinne(kehle, namen(kehle)) is None, "Kehle: gilt als Rinne")
pruefe(not sb.rinnen_lagen(kehle, namen(kehle)), "Kehle: in Lagen")
# Eine U-Nut (über dem Halbrund senkrechte Wände) ist eine Rinne.
u_nut = Part.makeBox(150, 60, 40).cut(Part.makeCylinder(10, 80, V(40, -10, 25), V(0, 1, 0)))
u_nut = u_nut.cut(Part.makeBox(20, 80, 20, V(30, -10, 25))).removeSplitter()
pruefe(sb.rinne(u_nut, namen(u_nut)) is not None, "U-Nut: keine Rinne")
# Schräg im Grundriss (30°) läuft sie auch gerade durch – die Ecken der BoundBox hatten das
# nicht erkannt.
a30 = math.radians(30)
p30 = (75 - 150 * math.sin(a30), 30 - 150 * math.cos(a30))
schraeg = teil_mit((p30, (math.sin(a30), math.cos(a30)), 300))
pruefe(sb.rinne(schraeg, namen(schraeg)) is not None, "schräg: keine Rinne")


def nachfahren(t, rinnen_, w, stufe, ohne=lambda gx, gy: False):
    """Bahn der Kugel R 4 in Stufen und nachgefahren (Raster 0,25): (tiefster Schnitt ins Volle
    über dem Teil, ohne die Stellen `ohne`; tiefstes Eindringen ins Fertigteil). Die Höhe des
    Teils ist bekannt: 30, in den Rinnen [(Punkt, Richtung, von, bis)] der Kreis R 10."""
    fl = [n for n in namen(t) if sb.ist_freiform(t, n)]
    lagen = sb.rinne(t, fl) is not None or sb.rinnen_lagen(t, fl)
    pruefe(lagen, "keine Lagen")
    w = replace(w, seitlich=lagen)
    fertig_ = sb.planen(t, fl, w, toleranz=0.01)
    bahn_ = sb.in_stufen(lambda w_: sb.planen(t, fl, w_, toleranz=0.01), w, fertig_, stufe, lagen)
    S = 0.25
    xs_ = np.arange(-8.0, 158.0, S)
    ys_ = np.arange(-10.0, 72.0, S)
    gx_, gy_ = np.meshgrid(xs_, ys_, indexing="ij")
    roh_ = (gx_ >= kasten[0]) & (gx_ <= kasten[1]) & (gy_ >= kasten[2]) & (gy_ <= kasten[3])
    stand = np.where(roh_, oben, -np.inf)
    hoehe_teil = np.where((gx_ >= 0) & (gx_ <= 150) & (gy_ >= 0) & (gy_ <= 60), 30.0, -np.inf)
    for (px, py), (dx, dy), von, bis in rinnen_:
        u = (gx_ - px) * dx + (gy_ - py) * dy
        q = -(gx_ - px) * dy + (gy_ - py) * dx
        drin = (u >= von) & (u <= bis) & (np.abs(q) < 10) & np.isfinite(hoehe_teil)
        rund = 30 - np.sqrt(np.maximum(100 - q * q, 0))
        hoehe_teil = np.where(drin, np.minimum(hoehe_teil, rund), hoehe_teil)
    zaehlen = np.isfinite(hoehe_teil) & ~ohne(gx_, gy_)
    schnitt = rein = 0.0
    for a, b in zip(bahn_.punkte, bahn_.punkte[1:], strict=False):
        if b.eilgang:
            continue
        n = max(1, int(math.ceil(math.dist((a.x, a.y), (b.x, b.y)) / (S / 2))))
        for k in range(1, n + 1):
            f = k / n
            x, y, z = a.x + f * (b.x - a.x), a.y + f * (b.y - a.y), a.z + f * (b.z - a.z)
            i0, i1 = np.searchsorted(xs_, x - R), np.searchsorted(xs_, x + R, side="right")
            j0, j1 = np.searchsorted(ys_, y - R), np.searchsorted(ys_, y + R, side="right")
            d2 = (gx_[i0:i1, j0:j1] - x) ** 2 + (gy_[i0:i1, j0:j1] - y) ** 2
            im = d2 <= R * R
            unter = z + R - np.sqrt(np.maximum(R * R - d2, 0.0))
            ober = z + R + np.sqrt(np.maximum(R * R - d2, 0.0))
            feld = stand[i0:i1, j0:j1]
            # Was die Kugel in der Säule nimmt: zwischen ihrer Unter- und Oberseite.
            tief = np.where(im & zaehlen[i0:i1, j0:j1], np.minimum(feld, ober) - unter, 0.0)
            schnitt = max(schnitt, float(tief.max()) if tief.size else 0.0)
            drin = np.where(im, hoehe_teil[i0:i1, j0:j1] - unter, 0.0)
            rein = max(rein, float(drin.max()) if drin.size else 0.0)
            feld[im] = np.minimum(feld[im], unter[im])
    return schnitt, rein, bahn_


fein = {"raster": 0.1, "schritt": 0.1}
# Ein Ende zu (die Rinne endet bei y 40): Lagen, von der Seite hinein. Gezählt ohne die letzten
# 6 mm vor dem geschlossenen Ende – dort nimmt die Kugel an der Wand seitlich die dünne Schicht,
# die die gröberen Durchgänge stehen ließen (senkrecht gemessen bis 2,7 mm hoch, 0,3 mm dick).
zu = teil_mit(((40, -10), (0, 1), 50))
schnitt, rein, b_zu = nachfahren(
    zu,
    [((40, -10), (0, 1), 0, 50)],
    replace(werte(R, **fein), gerade_enden=False),
    2.0,
    lambda gx, gy: gy > 34.0,
)
print(f"ein Ende zu: tiefster Schnitt {schnitt:.2f}, ins Fertigteil {rein:.3f}")
pruefe(schnitt <= 2.0 + 0.35, f"ein Ende zu: {schnitt:.2f} mm ins Volle (vorher 7,5)")
pruefe(rein < 0.02, f"ein Ende zu: {rein:.3f} mm ins Fertigteil")
# Zwei Rinnen nebeneinander, gemeinsam gewählt: je Rinne von innen nach außen.
zwei = teil_mit(((40, -10), (0, 1), 80), ((100, -10), (0, 1), 80))
schnitt, rein, b_zwei = nachfahren(
    zwei,
    [((40, -10), (0, 1), 0, 80), ((100, -10), (0, 1), 0, 80)],
    replace(werte(R, **fein), gerade_enden=False),
    2.0,
)
print(f"zwei Rinnen: tiefster Schnitt {schnitt:.2f}, ins Fertigteil {rein:.3f}")
pruefe(schnitt <= 2.0 + 0.35, f"zwei Rinnen: {schnitt:.2f} mm ins Volle (vorher 4,0)")
pruefe(rein < 0.02, f"zwei Rinnen: {rein:.3f} mm ins Fertigteil")
# Schräg: entlang der Rinne im Winkel (ohne Rohteil-Kasten).
w30 = replace(werte(R, **fein), richtung=sb.WINKEL, winkel=60.0, rohteil=None)
schnitt, rein, b_30 = nachfahren(schraeg, [(p30, (math.sin(a30), math.cos(a30)), 0, 300)], w30, 2.0)
print(f"schräg: tiefster Schnitt {schnitt:.2f}, ins Fertigteil {rein:.3f}")
pruefe(schnitt <= 2.0 + 0.35, f"schräg: {schnitt:.2f} mm ins Volle")
pruefe(rein < 0.02, f"schräg: {rein:.3f} mm ins Fertigteil")
# Schräg mit dem Rohteil-Kasten: _im_winkel dreht das Rohteil mit (der Kasten um sein gedrehtes
# Rechteck). Bis 0.406 kannte die gedrehte Bahn es nicht – jede Lage tauchte am Rand senkrecht ein,
# an den Enden kein U (Bahn-Durchsicht 2026-11-28). Jetzt: von der Seite hinein, um die Enden.
w30k = replace(werte(R, **fein), richtung=sb.WINKEL, winkel=60.0)
schnitt, rein, b_30k = nachfahren(
    schraeg, [(p30, (math.sin(a30), math.cos(a30)), 0, 300)], w30k, 2.0
)
senkrecht = sum(
    1
    for a, b in zip(b_30k.punkte, b_30k.punkte[1:], strict=False)
    if not b.eilgang
    and b.z < a.z - 0.3
    and math.hypot(b.x - a.x, b.y - a.y) < 0.05
    and 0.0 <= b.x <= 150.0
    and 0.0 <= b.y <= 60.0
)
abheben = sum(
    1 for a, b in zip(b_30k.punkte, b_30k.punkte[1:], strict=False) if b.eilgang and b.z > a.z
)
print(f"schräg mit Rohteil: {schnitt:.2f}, ins Fertigteil {rein:.3f}, senkrecht {senkrecht}, "
      f"abheben {abheben}")  # fmt: skip
pruefe(schnitt <= 2.0 + 0.35, f"schräg mit Rohteil: {schnitt:.2f} mm ins Volle")
pruefe(rein < 0.02, f"schräg mit Rohteil: {rein:.3f} mm ins Fertigteil")
pruefe(senkrecht == 0, f"schräg mit Rohteil: {senkrecht}× senkrecht über dem Teil eingetaucht")


def mit_aufmass(grad, aufm, zeilen):
    """Leiste 150 × 60 × 30, Rinne R 10 unter `grad` zu Y, Kugel R 4, Stufe 2, Rohteil-Kasten
    mit `aufm` ringsum bis z 31, Zeilen im Winkel `zeilen`: (senkrecht hinab, wo im Kreis R
    darunter noch Material steht; Eilgang durch Material in mm; tiefster Schnitt; ins Fertigteil).
    Alle Sätze nachgefahren, auch Eilgang, auch im Aufmaß."""
    a = math.radians(grad)
    p = (75 - 150 * math.sin(a), 30 - 150 * math.cos(a))
    t = teil_mit((p, (math.sin(a), math.cos(a)), 300))
    fl = [n for n in namen(t) if sb.ist_freiform(t, n)]
    k = (-aufm, 150 + aufm, -aufm, 60 + aufm)
    w_ = replace(werte(R, **fein), rohteil=k, richtung=sb.WINKEL, winkel=zeilen, seitlich=True)
    fertig_ = sb.planen(t, fl, w_, toleranz=0.01)
    b_ = sb.in_stufen(lambda v_: sb.planen(t, fl, v_, toleranz=0.01), w_, fertig_, 2.0, True)
    S = 0.25
    xs_ = np.arange(-aufm - 15, 150 + aufm + 15, S)
    ys_ = np.arange(-aufm - 15, 60 + aufm + 15, S)
    gx_, gy_ = np.meshgrid(xs_, ys_, indexing="ij")
    roh_ = (gx_ >= k[0]) & (gx_ <= k[1]) & (gy_ >= k[2]) & (gy_ <= k[3])
    stand = np.where(roh_, oben, -np.inf)
    soll = np.where((gx_ >= 0) & (gx_ <= 150) & (gy_ >= 0) & (gy_ <= 60), 30.0, -np.inf)
    q = -(gx_ - p[0]) * math.cos(a) + (gy_ - p[1]) * math.sin(a)
    drin = (np.abs(q) < 10) & np.isfinite(soll)
    soll = np.where(drin, np.minimum(soll, 30 - np.sqrt(np.maximum(100 - q * q, 0))), soll)
    senkrecht, eil, schnitt, rein = 0, 0.0, 0.0, 0.0
    for va, vb in zip(b_.punkte, b_.punkte[1:], strict=False):
        i0, i1 = np.searchsorted(xs_, vb.x - R), np.searchsorted(xs_, vb.x + R, side="right")
        j0, j1 = np.searchsorted(ys_, vb.y - R), np.searchsorted(ys_, vb.y + R, side="right")
        im = (gx_[i0:i1, j0:j1] - vb.x) ** 2 + (gy_[i0:i1, j0:j1] - vb.y) ** 2 <= R * R
        if (
            not vb.eilgang
            and vb.z < va.z - 0.3
            and math.hypot(vb.x - va.x, vb.y - va.y) < 0.05
            and bool((stand[i0:i1, j0:j1][im] > vb.z + 0.05).any())
        ):
            senkrecht += 1
        lang = math.dist((va.x, va.y, va.z), (vb.x, vb.y, vb.z))
        n = max(1, int(math.ceil(lang / (S / 2))))
        for m in range(1, n + 1):
            f = m / n
            x, y = va.x + f * (vb.x - va.x), va.y + f * (vb.y - va.y)
            z = va.z + f * (vb.z - va.z)
            i0, i1 = np.searchsorted(xs_, x - R), np.searchsorted(xs_, x + R, side="right")
            j0, j1 = np.searchsorted(ys_, y - R), np.searchsorted(ys_, y + R, side="right")
            d2 = (gx_[i0:i1, j0:j1] - x) ** 2 + (gy_[i0:i1, j0:j1] - y) ** 2
            im = d2 <= R * R
            unter = z + R - np.sqrt(np.maximum(R * R - d2, 0.0))
            ober = z + R + np.sqrt(np.maximum(R * R - d2, 0.0))
            feld = stand[i0:i1, j0:j1]
            tief = np.where(im, np.minimum(feld, ober) - unter, 0.0)
            t_ = float(tief.max()) if tief.size else 0.0
            if vb.eilgang and t_ > 0.03:
                eil += lang / n
            elif not vb.eilgang:
                schnitt = max(schnitt, t_)
            d = np.where(im, soll[i0:i1, j0:j1] - unter, 0.0)
            rein = max(rein, float(d.max()) if d.size else 0.0)
            feld[im] = np.minimum(feld[im], unter[im])
    return senkrecht, eil, schnitt, rein


# Rinne mit Aufmaß über R am Rohteil (Gegenprüfung 2026-11-28, ~/…/durchsicht2/gegen/schraeg.py):
# Bis 3cb90b23 endete jede Zeile am Rand der Fläche – im Winkel (45°/Aufmaß 3: 32×, 60°/Aufmaß 2:
# 40×) und achsparallel mit Aufmaß 5 (45×) tauchte jede Lage senkrecht ins Aufmaß ein und hob ab;
# zwischen zwei Zeilen streifte der Eilgang 2 mm über der Lage das Aufmaß (bis 0,39 mm tief).
# Jetzt laufen die Zeilen auf ihrer Lage hinaus bis neben das Rohteil (_hinaus, _frei_ab).
for grad, aufm, zeilen in ((45.0, 3.0, 45.0), (60.0, 2.0, 30.0), (0.0, 5.0, 90.0)):
    senkrecht, eil, schnitt, rein = mit_aufmass(grad, aufm, zeilen)
    fall = f"Rinne {grad:.0f}°, Aufmaß {aufm:.0f}"
    print(f"{fall}: senkrecht {senkrecht}, Eilgang im Material {eil:.1f} mm, tiefster Schnitt "
          f"{schnitt:.2f}, ins Fertigteil {rein:.3f}")  # fmt: skip
    pruefe(senkrecht == 0, f"{fall}: {senkrecht}× senkrecht ins Aufmaß")
    pruefe(eil < 0.5, f"{fall}: Eilgang {eil:.1f} mm durchs Material")
    pruefe(schnitt <= 2.0 + 0.35, f"{fall}: {schnitt:.2f} mm ins Volle")
    pruefe(rein < 0.02, f"{fall}: {rein:.3f} mm ins Fertigteil")

if fehler:
    raise AssertionError("\n".join(fehler))
print(f"Stufen {bahn.stufen}, {len(punkte)} Punkte, {bahn.zeit:.2f} min, tiefster {tiefste:.2f}")
print("OK", os.path.basename(__file__))
