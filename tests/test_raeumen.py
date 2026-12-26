# Prüft „Räumen“ (W-006 S3f): Manuels Standardfräser Ø 12 (ae 1,5, ap 25) räumt vier Teile –
# Block 50 × 50 × 20 mit Zapfen Ø 10 in der Mitte (Manuels Beispiel), Block 60 × 40 × 20 mit
# Absatz (test_planfraesen), Block 100 × 60 × 20 mit Tasche 40 × 30 R 6 (test_kontur) und
# Manuels Platte 200 × 200 mit Zapfen und Tasche. Je Teil: die Ringe und Läufe, Eintauchen nur
# im Freien oder in der Luft (Rampen nur, wo nichts frei ist), die Simulation im Quader –
# nirgends ins Teil, auf der Fläche bleibt nichts stehen außer dem Aufmaß an Wänden –, die
# Varianten und ihre Zeit: auf der Platte schlägt Räumen das Planfräsen, in der Tasche die
# Kontur; Gleichlauf (M3: im Uhrzeigersinn auf der Oberseite) und Gegenlauf; Fehler mit
# einem Satz; dann die CAM-Operation im Job: angelegt, gerechnet, geändert, gespeichert und
# geladen.
import dataclasses
import math
import os
import sys
import tempfile

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import numpy as np
import Part

from camaddon import bahn as bn
from camaddon import bohren as bh
from camaddon import fraeserform as ff
from camaddon import hoehenfeld as hf
from camaddon import job_schnittwerte as js
from camaddon import kontur_bahn as kb
from camaddon import materialstand as mst
from camaddon import planfraesen_bahn as pb
from camaddon import pruefstand as ps
from camaddon import raeumen as ra
from camaddon import raeumen_bahn as rb
from camaddon import restmaterial as rm
from camaddon import sprache
from camaddon import uebergabe_werkzeuge as ue
from camaddon import vierachs_huelle as vh
from camaddon import werkzeuge as wz

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


V = FreeCAD.Vector
sprache.setze_sprache("de")
werkzeug = wz.standardwerkzeug()
R = werkzeug.durchmesser / 2
form = ff.scheibe(R)
schruppen = next(e for e in werkzeug.einsaetze(wz.ALLE) if e.art == wz.SCHRUPPEN)
VF = 902.0  # mm/min bei vc 85, fz 0,1, 4 Schneiden


def rund_rechteck(x0, y0, x1, y1, r, z):
    kanten = [
        Part.makeLine(V(x0 + r, y0, z), V(x1 - r, y0, z)),
        Part.makeCircle(r, V(x1 - r, y0 + r, z), V(0, 0, 1), -90, 0),
        Part.makeLine(V(x1, y0 + r, z), V(x1, y1 - r, z)),
        Part.makeCircle(r, V(x1 - r, y1 - r, z), V(0, 0, 1), 0, 90),
        Part.makeLine(V(x1 - r, y1, z), V(x0 + r, y1, z)),
        Part.makeCircle(r, V(x0 + r, y1 - r, z), V(0, 0, 1), 90, 180),
        Part.makeLine(V(x0, y1 - r, z), V(x0, y0 + r, z)),
        Part.makeCircle(r, V(x0 + r, y0 + r, z), V(0, 0, 1), 180, 270),
    ]
    return Part.Wire(kanten)


def werte_fuer(rohteil, oben, aufmass=0.3, variante=rb.RINGE, gleichlauf=True):
    """Die Werte – ohne Angabe für die Ringe (die schnellste Variante von ihnen): Die Abschnitte
    (a) bis (g) prüfen die Ringe; die Wahl mit dem Adaptiv-Kern prüft (h) mit `variante=None`."""
    return rb.Raeumwerte(
        form,
        schruppen.ap,
        schruppen.ae,
        aufmass,
        oben,
        oben + 5.0,
        rohteil,
        gleichlauf=gleichlauf,
        variante=variante,
        schneidenlaenge=werkzeug.schneidenlaenge,
        eintauchwinkel=werkzeug.eintauchwinkel,
        vorschub=VF,
        eintauchen=VF * 0.3,
    )


def raeumen(teil, flaeche_z, werte):
    ebenen = [e for e in hf.ebenen_oben(teil) if abs(e.z - flaeche_z) < 1e-6]
    netz = hf.netz_ohne(teil, [e.name for e in ebenen])
    return rb.planen(netz, werte, ebenen, ra.konturen_des_teils(teil))


def simuliert(bahn, teil, rohteil, oben, flaeche_z, aufmass):
    """(größter Rest auf der Fläche abseits der Wände, tiefster Einschnitt ins Teil) nach der
    Simulation aller Sätze – auch der Eilgänge – im Quader des Rohteils."""
    x0, x1, y0, y1 = rohteil
    q = rm.Quader(x0, x1, y0, y1, -100.0, oben, 0.5)
    von, nach = [], []
    for a, b in zip(bahn.punkte, bahn.punkte[1:], strict=False):
        if b.bogen is None:
            von.append((a.x, a.y, a.z))
            nach.append((b.x, b.y, b.z))
            continue
        n = max(2, int(math.ceil(bn.weg(a, b) / 0.5)))
        mx, my, uhr = b.bogen
        a0 = math.atan2(a.y - my, a.x - mx)
        winkel = bn.winkel(a, b)
        rad = math.hypot(a.x - mx, a.y - my)
        vorher = (a.x, a.y, a.z)
        for i in range(1, n + 1):
            t = i / n
            w = a0 - t * winkel if uhr else a0 + t * winkel
            jetzt = (mx + rad * math.cos(w), my + rad * math.sin(w), a.z + (b.z - a.z) * t)
            von.append(vorher)
            nach.append(jetzt)
            vorher = jetzt
    q.fahre_stuecke(von, nach, R)
    teilhoehe = rm.teilhoehen(vh.vernetze(teil), q)
    da = np.isfinite(teilhoehe)
    unterschied = np.where(da, q.h - teilhoehe, np.nan)
    hoch = da & (teilhoehe > flaeche_z + 0.01)
    flaeche = da & (np.abs(teilhoehe - flaeche_z) < 0.01)
    nah = np.zeros_like(hoch)
    m = int(math.ceil((aufmass + 0.75) / 0.5))
    for di in range(-m, m + 1):
        for dj in range(-m, m + 1):
            if di * di + dj * dj <= m * m:
                nah |= np.roll(np.roll(hoch, di, 0), dj, 1)
    weit = flaeche & ~nah
    rest = float(np.nanmax(unterschied[weit])) if weit.any() else 0.0
    einschnitt = float(np.nanmin(unterschied)) if da.any() else 0.0
    return rest, einschnitt


def umlauf(punkte):
    summe = 0.0
    for (x0, y0), (x1, y1) in zip(punkte, punkte[1:] + punkte[:1], strict=False):
        summe += x0 * y1 - x1 * y0
    return summe / 2


def erster_ring(bahn, lage):
    """(x, y) des ersten Laufs in der Tiefe – vom ersten Eintauchen bis zum nächsten Eilgang."""
    punkte = []
    drin = False
    for p in bahn.punkte:
        if p.eintauchen and not drin:
            drin = True
            continue
        if drin and p.eilgang:
            break
        if drin and abs(p.z - lage) < 1e-9:
            punkte.append((p.x, p.y))
    return punkte


# --- (a) Manuels Beispiel: 50 × 50 × 20, Zapfen Ø 10 × 10 in der Mitte ----------------------
teil_a = Part.makeBox(50, 50, 20).fuse(Part.makeCylinder(5, 10, V(25, 25, 20))).removeSplitter()
rohteil_a = (-1.0, 51.0, -1.0, 51.0)
bahn_a = raeumen(teil_a, 20.0, werte_fuer(rohteil_a, 30.0))
# Der Morph gewinnt (Manuel: „im Viereck anfangen, aber immer runder werden, so dass er am Ende
# nur um den Zapfen fährt“): eine Spirale ohne Absetzen, schneller als die Ringe um den Rest.
pruefe(bahn_a.variante == "morph", f"Zapfen: Variante {bahn_a.variante} {bahn_a.zeiten}")
pruefe(set(bahn_a.zeiten) == {"rohteil", "morph", "inseln"}, f"Zapfen: Varianten {bahn_a.zeiten}")
pruefe(
    bahn_a.zeiten["rohteil"] < bahn_a.zeiten["inseln"]
    and abs(bahn_a.zeit - min(bahn_a.zeiten.values())) < 1e-9,
    f"Zapfen: Zeiten {bahn_a.zeiten}",
)
# Der Morph (Manuel: „im Viereck anfangen, aber immer runder werden“): eine Spirale ohne
# Absetzen – ein Eingang, keine Rampe, sonst nur Anschlüsse.
bahn_m = raeumen(teil_a, 20.0, werte_fuer(rohteil_a, 30.0, variante="morph"))
pruefe(
    bahn_m.rampen == 0 and bahn_m.einfahrten == 1 and bahn_m.anschluesse == bahn_m.laeufe - 1,
    f"morph: {bahn_m.rampen} Rampen, {bahn_m.einfahrten} Einfahrten, {bahn_m.anschluesse} Anschlüsse, {bahn_m.laeufe} Läufe",
)
pruefe(bahn_m.zeit < bahn_a.zeit * 1.15, f"morph: {bahn_m.zeit} min, rohteil {bahn_a.zeit}")
rest, einschnitt = simuliert(bahn_m, teil_a, rohteil_a, 30.0, 20.0, 0.3)
pruefe(rest <= 0.05 and einschnitt >= -0.05, f"morph: Rest {rest}, Einschnitt {einschnitt}")


# Mit Materialstand (P-2026-10-24-17): Das Rohteil 2 mm höher, eben auf die Oberkante geplant –
# der Morph gilt weiter (bis dahin sperrte ihn jeder Stand); mit einer Nut davor, 5 tief quer über
# die Fläche, nicht (seine Ringe führen durch sie hindurch).
def _stand_geplant(nut=False):
    quader = rm.Quader(*rohteil_a, 0.0, 32.0, mst.SCHRITT)
    quader.h[...] = 30.0
    if nut:
        quader.h[:, (quader.y > 10.0) & (quader.y < 14.0)] = 25.0
    return mst.Materialstand(quader, np.full_like(quader.h, 32.0))


def _raeumen_mit(stand):
    ebenen = [e for e in hf.ebenen_oben(teil_a) if abs(e.z - 20.0) < 1e-6]
    netz = hf.netz_ohne(teil_a, [e.name for e in ebenen])
    werte = werte_fuer(rohteil_a, 32.0)
    return rb.planen(netz, werte, ebenen, ra.konturen_des_teils(teil_a), stand=stand)


bahn_g = _raeumen_mit(_stand_geplant())
pruefe(bahn_g.variante == "morph", f"geplant: Variante {bahn_g.variante} {bahn_g.zeiten}")
pruefe(
    abs(bahn_g.zeit - bahn_a.zeit) < 0.1 * bahn_a.zeit,
    f"geplant: {bahn_g.zeit} statt {bahn_a.zeit}",
)
rest, einschnitt = simuliert(bahn_g, teil_a, rohteil_a, 30.0, 20.0, 0.3)
pruefe(rest <= 0.05 and einschnitt >= -0.05, f"geplant: Rest {rest}, Einschnitt {einschnitt}")
bahn_n = _raeumen_mit(_stand_geplant(nut=True))
pruefe("morph" not in bahn_n.zeiten, f"mit Nut: Varianten {bahn_n.zeiten}")
print(ascii(f"Zapfen geplant: {bahn_g.variante} {bahn_g.zeit:.2f} min; mit Nut {bahn_n.variante}"))
# Vom Rand des Rohteils her bis an den Zapfen: etwa 15 Umläufe – die Spirale in einem Zug, dann
# der Ring um den Zapfen, der ohne Absatz anschließt.
pruefe(
    (bahn_a.flaechen, bahn_a.lagen) == (1, 1) and 12 <= bahn_a.ringe <= 18,
    f"Zapfen: {bahn_a.flaechen} Flächen, {bahn_a.lagen} Lagen, {bahn_a.ringe} Ringe",
)
pruefe(
    (bahn_a.laeufe, bahn_a.einfahrten, bahn_a.anschluesse, bahn_a.rampen) == (2, 1, 1, 0),
    f"Zapfen: {bahn_a.laeufe} Läufe, {bahn_a.einfahrten} Einfahrten, "
    f"{bahn_a.anschluesse} Anschlüsse, {bahn_a.rampen} Rampen – {bahn_a.rampen_bei}",
)
# Der letzte Ring ist der genaue Kreis um den Zapfen (Radius 5 + R + Aufmaß), mit Bögen; vor
# ihm wird die Spirale von Umlauf zu Umlauf runder: Das Verhältnis der Ecke zur Seite (Abstand
# zur Mitte auf der Diagonalen ÷ auf der Achse) fällt von √2 zum Kreis hin auf 1.
kreis = [
    p for p in bahn_a.punkte if not p.eilgang and abs(math.hypot(p.x - 25, p.y - 25) - 11.3) < 0.01
]
pruefe(len(kreis) >= 2, f"Zapfen: {len(kreis)} Punkte auf dem Kreis um den Zapfen")
pruefe(
    any(p.bogen is not None for p in kreis),
    "Zapfen: der Kreis um den Zapfen ohne Bögen",
)
spirale = []
for a, b in zip(bahn_a.punkte, bahn_a.punkte[1:], strict=False):
    if b.eilgang or abs(a.z - 20) > 1e-9 or abs(b.z - 20) > 1e-9:
        continue
    if b.bogen is None:
        spirale.append((b.x - 25, b.y - 25))
        continue
    mx, my, uhr = b.bogen  # Bögen dicht abtasten – der Kreis um den Zapfen hat nur zwei
    a0, rad, bogen = math.atan2(a.y - my, a.x - mx), math.hypot(a.x - mx, a.y - my), bn.winkel(a, b)
    for i in range(1, 65):
        w_ = a0 - bogen * i / 64 if uhr else a0 + bogen * i / 64
        spirale.append((mx + rad * math.cos(w_) - 25, my + rad * math.sin(w_) - 25))


# Entlang der Bahn den Winkel um die Mitte abwickeln und bei jedem Achtel den Radius nehmen:
# Achse (0°, 90° …) und die folgende Diagonale gehören zum selben Umlauf. Je Umlauf zählt das
# größte Verhältnis – im Viertel, in dem die Spirale zum nächsten Ring gleitet, fällt der Radius
# um einen ganzen Schritt.
winkel = [math.atan2(spirale[0][1], spirale[0][0])]
for (x1, y1), (x2, y2) in zip(spirale, spirale[1:], strict=False):
    winkel.append(
        winkel[-1] + (math.atan2(y2, x2) - math.atan2(y1, x1) + math.pi) % (2 * math.pi) - math.pi
    )
radien = [math.hypot(x, y) for x, y in spirale]
kreuzungen = []  # (Vielfaches von 45°, Radius) in der Reihenfolge der Bahn
for i in range(len(winkel) - 1):
    a, b = winkel[i], winkel[i + 1]
    if abs(b - a) < 1e-12:
        continue
    for m in range(math.ceil(min(a, b) / (math.pi / 4)), math.floor(max(a, b) / (math.pi / 4)) + 1):
        if kreuzungen and kreuzungen[-1][0] == m:
            continue
        t = (m * math.pi / 4 - a) / (b - a)
        kreuzungen.append((m, radien[i] + t * (radien[i + 1] - radien[i])))
je_umlauf = {}
for (m1, r1), (m2, r2) in zip(kreuzungen, kreuzungen[1:], strict=False):
    if m1 % 2 == 0 and abs(m2 - m1) == 1:
        je_umlauf[m1 // 8] = max(je_umlauf.get(m1 // 8, 0.0), r2 / r1)
verhaeltnisse = [round(je_umlauf[k], 3) for k in sorted(je_umlauf, reverse=winkel[-1] < winkel[0])]
pruefe(
    len(verhaeltnisse) >= 8
    and verhaeltnisse[0] > 1.25
    and verhaeltnisse[-1] < 1.05
    and all(a >= b - 0.03 for a, b in zip(verhaeltnisse, verhaeltnisse[1:], strict=False)),
    f"Zapfen: die Spirale wird nicht runder: {verhaeltnisse}",
)
pruefe(abs(bahn_a.z_min - 20.0) < 1e-9, f"Zapfen: z_min {bahn_a.z_min}")
# Der erste Ring liegt außen in der Luft (Mitte R − ae = 4,5 außerhalb des Rohteils), im
# Gleichlauf im Uhrzeigersinn (Spindel rechtsdrehend, M3: das Material rechts); der Fräser
# taucht im Freien ein und fährt tangential
# hinein (kein Punkt zwischen den Lagen = keine Rampe).
ring = erster_ring(bahn_a, 20.0)
pruefe(len(ring) > 8 and umlauf(ring) < 0, f"Zapfen: erster Ring {len(ring)} Punkte, Umlauf")
pruefe(
    min(p[0] for p in ring) <= -5.5 + 1e-6 and max(p[0] for p in ring) >= 55.5 - 1e-6,
    f"Zapfen: erster Ring x {min(p[0] for p in ring)} … {max(p[0] for p in ring)}",
)
zwischen = [p for p in bahn_a.punkte if not p.eilgang and 20.0 + 1e-6 < p.z < 30.0 - 1e-6]
pruefe(not zwischen, f"Zapfen: {len(zwischen)} Punkte zwischen den Lagen (Rampe)")
rest, einschnitt = simuliert(bahn_a, teil_a, rohteil_a, 30.0, 20.0, 0.3)
pruefe(rest <= 0.05, f"Zapfen: Rest {rest}")
pruefe(einschnitt >= -0.05, f"Zapfen: Einschnitt {einschnitt}")
pruefe(bahn_a.punkte[0].eilgang and bahn_a.punkte[-1].eilgang, "Zapfen: Anfang und Ende")
pruefe(
    abs(bahn_a.punkte[0].z - 35.0) < 1e-9 and abs(bahn_a.punkte[-1].z - 35.0) < 1e-9,
    "Zapfen: Anfang und Ende oben",
)
befehle = bn.befehle(bahn_a.punkte, VF, VF * 0.3)
pruefe({"G0", "G1"} <= {b.Name for b in befehle}, "Zapfen: Befehle")
# Gegenlauf: der erste Ring gegen den Uhrzeigersinn.
bahn_g = raeumen(teil_a, 20.0, werte_fuer(rohteil_a, 30.0, gleichlauf=False))
ring_g = erster_ring(bahn_g, 20.0)
pruefe(len(ring_g) > 8 and umlauf(ring_g) > 0, "Gegenlauf: erster Ring gegen den Uhrzeigersinn")
pruefe(abs(bahn_g.zeit - bahn_a.zeit) < 0.5, f"Gegenlauf: Zeit {bahn_g.zeit} statt {bahn_a.zeit}")
# Die Variante vorgegeben: nur sie wird gerechnet.
bahn_i = raeumen(teil_a, 20.0, werte_fuer(rohteil_a, 30.0, variante="inseln"))
pruefe(
    bahn_i.variante == "inseln" and set(bahn_i.zeiten) == {"inseln"}, f"nur inseln: {bahn_i.zeiten}"
)
rest, einschnitt = simuliert(bahn_i, teil_a, rohteil_a, 30.0, 20.0, 0.3)
pruefe(rest <= 0.05 and einschnitt >= -0.05, f"inseln: Rest {rest}, Einschnitt {einschnitt}")
# Zum Vergleich das Planfräsen mit denselben Werten – die Zeit entscheidet im Assistenten.
ebenen_a = [e for e in hf.ebenen_oben(teil_a) if abs(e.z - 20.0) < 1e-6]
plan_a = pb.planen(
    hf.netz_ohne(teil_a, [e.name for e in ebenen_a]),
    pb.Planwerte(
        form,
        schruppen.ap,
        schruppen.ae,
        0.0,
        30.0,
        35.0,
        rohteil_a,
        vorschub=VF,
        eintauchen=VF * 0.3,
    ),
    ebenen_a,
)
print(
    f"Zapfen 50x50: Raeumen {bahn_a.zeit:.2f} min ({bahn_a.zeiten}), Planfraesen {plan_a.zeit:.2f} min"
)
print("Zapfen ok")

# --- (b) Block mit Absatz: der Absatz ist gesperrt, die Ringe halten davor an ----------------
teil_b = Part.makeBox(60, 40, 20).fuse(Part.makeBox(10, 40, 5, V(0, 0, 20))).removeSplitter()
rohteil_b = (-1.0, 61.0, -1.0, 41.0)
bahn_b = raeumen(teil_b, 20.0, werte_fuer(rohteil_b, 26.0))
pruefe(
    bahn_b.flaechen == 1 and bahn_b.lagen == 1 and bahn_b.ringe >= 15,
    f"Absatz: {bahn_b.ringe} Ringe",
)
pruefe(bahn_b.rampen <= 1, f"Absatz: {bahn_b.rampen} Rampen – {bahn_b.rampen_bei}")
# Die Spitze bleibt R + Aufmaß vom Absatz (x 0 … 10, y 0 … 40) weg – auch um seine Ecken.
drin = [p for p in bahn_b.punkte if not p.eilgang and abs(p.z - 20.0) < 1e-9]
abstand = min(
    math.hypot(max(0.0 - p.x, 0.0, p.x - 10.0), max(0.0 - p.y, 0.0, p.y - 40.0)) for p in drin
)
pruefe(abstand >= R + 0.3 - 0.3, f"Absatz: Abstand {abstand}")
rest, einschnitt = simuliert(bahn_b, teil_b, rohteil_b, 26.0, 20.0, 0.3)
pruefe(rest <= 0.05 and einschnitt >= -0.05, f"Absatz: Rest {rest}, Einschnitt {einschnitt}")
print("Absatz ok")

# --- (c) Die Tasche 40 × 30 R 6, 15 tief: von innen nach außen, eine Rampe rundum ------------
tasche = Part.Face(rund_rechteck(30, 15, 70, 45, 6, 5)).extrude(V(0, 0, 20))
teil_c = Part.makeBox(100, 60, 20).cut(tasche).removeSplitter()
rohteil_c = (-1.0, 101.0, -1.0, 61.0)
namen_c = [f"Face{i + 1}" for i in range(len(teil_c.Faces))]
boden_c = next(e.name for e in hf.ebenen_oben(teil_c) if abs(e.z - 5.0) < 1e-6)
waende_c = [w.name for w in kb.waende(teil_c, namen_c) if abs(w.z_unten - 5.0) < 1e-6]
pruefe(
    rb.taschenboeden(teil_c, waende_c) == [boden_c],
    f"Taschenboden: {rb.taschenboeden(teil_c, waende_c)}",
)
aussen_c = [w.name for w in kb.waende(teil_c, namen_c) if abs(w.z_unten) < 1e-6]
pruefe(rb.taschenboeden(teil_c, aussen_c) == [], "Außenwände sind keine Tasche")
bahn_c = raeumen(teil_c, 5.0, werte_fuer(rohteil_c, 21.0))
# In der Tasche treten seit Frage 2 (B, Manuel 2026-10-25: „in einer helix … dann mit
# morphkreisen von da aus rauskaut“) die Ringe gegen die Morph-Spirale an; hier sind die Ringe
# schneller.
pruefe(
    bahn_c.variante == "inseln" and set(bahn_c.zeiten) == {"inseln", "morph"},
    f"Tasche: {bahn_c.zeiten}",
)
# Die Lagen beginnen an der Oberkante der Wände (20), nicht am Rohteil (21): 15 mm, eine Lage.
pruefe(
    bahn_c.lagen == 1 and abs(bahn_c.z_min - 5.0) < 1e-9,
    f"Tasche: {bahn_c.lagen} Lagen, z_min {bahn_c.z_min}",
)
pruefe(
    5 <= bahn_c.ringe <= 7 and bahn_c.laeufe == bahn_c.ringe,
    f"Tasche: {bahn_c.ringe} Ringe, {bahn_c.laeufe} Läufe",
)
pruefe(
    bahn_c.rampen == 1 and bahn_c.anschluesse == bahn_c.ringe - 1,
    f"Tasche: {bahn_c.rampen} Rampen, {bahn_c.anschluesse} Anschlüsse",
)
# Alle Punkte in der Tasche: höchstens R + Aufmaß vor den Wänden; die Rampe beginnt unter 20.
in_tasche = [p for p in bahn_c.punkte if not p.eilgang]
pruefe(
    all(
        30 + R + 0.3 - 0.3 <= p.x <= 70 - R - 0.3 + 0.3 and 15 + R <= p.y <= 45 - R
        for p in in_tasche
    ),
    f"Tasche: x {min(p.x for p in in_tasche)} … {max(p.x for p in in_tasche)}, "
    f"y {min(p.y for p in in_tasche)} … {max(p.y for p in in_tasche)}",
)
# Allein gewählt, beginnt die Tasche am Rohteil (21): Ob die Oberseite darüber schon geräumt
# ist, weiß die Bahn nicht (P-2026-10-01-26).
pruefe(
    max(p.z for p in in_tasche) <= 21.0 + 1e-9,
    f"Tasche: Vorschub bis {max(p.z for p in in_tasche)}",
)
# Die Rampe rundum: Punkte zwischen 20 und 5, kein Zickzack (die x-y-Folge läuft in einer
# Richtung um die Tasche: der Umlauf der Rampe ist gegen den Uhrzeigersinn wie der Ring).
rampe = [(p.x, p.y) for p in in_tasche if 5.0 + 1e-6 < p.z < 20.0 - 1e-6]
pruefe(len(rampe) > 10 and umlauf(rampe) > 0, f"Tasche: Rampe {len(rampe)} Punkte, Umlauf")
rest, einschnitt = simuliert(bahn_c, teil_c, rohteil_c, 21.0, 5.0, 0.3)
pruefe(rest <= 0.05 and einschnitt >= -0.05, f"Tasche: Rest {rest}, Einschnitt {einschnitt}")
# Gegen die Kontur mit denselben Werten (Versätze in Lagen, je mit Rampe): Räumen ist schneller.
konturen_c = kb.konturen(teil_c, waende_c)
netz_nah, netz_fern = hf.netze_ohne(
    teil_c, [kb.ohne_flaechen(teil_c, kb.waende(teil_c, waende_c)), waende_c]
)
kontur_c = kb.planen(
    netz_nah,
    kb.Konturwerte(
        form,
        schruppen.ap,
        schruppen.ae,
        0.3,
        False,
        21.0,
        26.0,
        rohteil_c,
        schneidenlaenge=26.0,
        eintauchwinkel=3.0,
    ),
    konturen_c,
    netz_fern=netz_fern,
)
zeit_kontur = bn.zeit(kontur_c.punkte, VF, VF * 0.3)
pruefe(bahn_c.zeit < zeit_kontur, f"Tasche: Räumen {bahn_c.zeit} min, Kontur {zeit_kontur} min")
print(f"Tasche: Raeumen {bahn_c.zeit:.2f} min, Kontur (ohne Schlichten) {zeit_kontur:.2f} min")
print("Tasche ok")

# Die Morph-Spirale in der Tasche (morph_tasche, P-2026-10-24-18 – aus, bis Manuel sie will): eine
# Helix je Lage um die Mitte, dann nach außen bis an die Wand; nichts bleibt stehen, nichts ins
# Teil. In einer lang gestreckten Tasche (ein L) gibt es sie nicht – dort die Ringe.
werte_mt = dataclasses.replace(werte_fuer(rohteil_c, 21.0, variante="morph"), morph_tasche=True)
bahn_mt = raeumen(teil_c, 5.0, werte_mt)
pruefe(bahn_mt.variante == "morph", f"Morph-Tasche: {bahn_mt.variante} {bahn_mt.zeiten}")
pruefe(
    bahn_mt.rampen <= bahn_mt.lagen, f"Morph-Tasche: {bahn_mt.rampen} Rampen, {bahn_mt.lagen} Lagen"
)
rest, einschnitt = simuliert(bahn_mt, teil_c, rohteil_c, 21.0, 5.0, 0.3)
pruefe(rest <= 0.05 and einschnitt >= -0.05, f"Morph-Tasche: Rest {rest}, Einschnitt {einschnitt}")
schenkel = (
    Part.Face(rund_rechteck(15, 15, 75, 35, 6, 5))
    .fuse(Part.Face(rund_rechteck(15, 15, 35, 55, 6, 5)))
    .removeSplitter()
)
teil_l = Part.makeBox(90, 70, 20).cut(schenkel.extrude(V(0, 0, 20))).removeSplitter()
bahn_l = raeumen(
    teil_l,
    5.0,
    dataclasses.replace(
        werte_fuer((-1.0, 91.0, -1.0, 71.0), 21.0, variante="morph"), morph_tasche=True
    ),
)
pruefe(bahn_l.variante != "morph", f"L: {bahn_l.variante} – lang gestreckt, kein Morph")
print(
    ascii(f"Morph-Tasche: {bahn_mt.zeit:.2f} min, {bahn_mt.ringe} Ringe; Ringe {bahn_c.zeit:.2f}")
)

# --- (d) Manuels Platte: Räumen und Planfräsen gleichauf, die Tasche schlägt die Kontur -------------------
platte = Part.makeBox(200, 200, 30, V(-100, -100, -30))
zapfen = Part.makeCylinder(10, 20, V(50, 50, 0))
tasche_d = Part.makeCylinder(22.5, 20, V(-50, -50, -20))
teil_d = platte.fuse(zapfen).cut(tasche_d).removeSplitter()
rohteil_d = (-100.0, 100.0, -100.0, 100.0)
bahn_d = raeumen(teil_d, 0.0, werte_fuer(rohteil_d, 20.0))
ebenen_d = [e for e in hf.ebenen_oben(teil_d) if abs(e.z) < 1e-6]
plan_d = pb.planen(
    hf.netz_ohne(teil_d, [e.name for e in ebenen_d]),
    pb.Planwerte(
        form,
        schruppen.ap,
        schruppen.ae,
        0.0,
        20.0,
        25.0,
        rohteil_d,
        vorschub=VF,
        eintauchen=VF * 0.3,
    ),
    ebenen_d,
)
print(
    f"Platte oben: Raeumen {bahn_d.zeit:.1f} min ({bahn_d.zeiten}), Planfraesen {plan_d.zeit:.1f} min"
)
pruefe(bahn_d.variante == "rohteil", f"Platte: Variante {bahn_d.variante} {bahn_d.zeiten}")
# Seit das Planfräsen Zelle für Zelle fährt (P-2026-10-03-29: 35,2 statt 41,9 min), lag das
# Räumen nur noch 4 % davor (33,8 min); seit Überlauf und Halbkreis hinter dem Rohteil nicht mehr
# im Arbeitsvorschub fahren (0.366.3: 33,2 min), liegen beide gleichauf – keines läuft davon.
pruefe(
    bahn_d.zeit < plan_d.zeit * 1.03,
    f"Platte: Räumen {bahn_d.zeit} min, Planfräsen {plan_d.zeit} min",
)
pruefe(bahn_d.zeit < 36.0, f"Platte: {bahn_d.zeit} min (Abschnitt 11: etwa 33)")
pruefe(
    bahn_d.rampen <= 1 and bahn_d.lagen == 1,
    f"Platte: {bahn_d.rampen} Rampen, {bahn_d.lagen} Lagen",
)
rest, einschnitt = simuliert(bahn_d, teil_d, rohteil_d, 20.0, 0.0, 0.3)
pruefe(rest <= 0.05 and einschnitt >= -0.05, f"Platte: Rest {rest}, Einschnitt {einschnitt}")
# Die Tasche allein: vom Rohteil (20) bis −20, zwei Lagen, je eine Rampe rundum.
bahn_e = raeumen(teil_d, -20.0, werte_fuer(rohteil_d, 20.0))
# Ringe und Morph-Spirale fast gleich schnell (2,63 / 2,62 min): die Morph-Spirale, je Lage eine
# Helix statt der Rampe rundum.
pruefe(
    bahn_e.variante == "morph" and bahn_e.lagen == 2 and set(bahn_e.zeiten) == {"inseln", "morph"},
    f"Platte Tasche: {bahn_e.zeiten}, {bahn_e.lagen} Lagen, {bahn_e.rampen} Rampen",
)
pruefe(bahn_e.zeit < 3.0, f"Platte Tasche: {bahn_e.zeit} min")
rest, einschnitt = simuliert(bahn_e, teil_d, rohteil_d, 20.0, -20.0, 0.3)
pruefe(rest <= 0.05 and einschnitt >= -0.05, f"Platte Tasche: Rest {rest}, Einschnitt {einschnitt}")
print(f"Platte Tasche: Raeumen {bahn_e.zeit:.2f} min")
# Oberseite und Tasche in einer Bahn: Die Tasche beginnt an ihrer Oberkante (0), eine Lage.
ebenen_f = [e for e in hf.ebenen_oben(teil_d) if abs(e.z) < 1e-6 or abs(e.z + 20.0) < 1e-6]
bahn_f = rb.planen(
    hf.netze_je_hoehe(teil_d, ebenen_f),
    werte_fuer(rohteil_d, 20.0),
    ebenen_f,
    ra.konturen_des_teils(teil_d),
)
pruefe(
    bahn_f.flaechen == 2 and bahn_f.lagen == 2 and abs(bahn_f.z_min + 20.0) < 1e-9,
    f"Platte beide: {bahn_f.flaechen} Flächen, {bahn_f.lagen} Lagen, z_min {bahn_f.z_min}",
)
pruefe(
    bahn_f.zeit < bahn_d.zeit + 1.6,
    f"Platte beide: {bahn_f.zeit:.2f} min, oben {bahn_d.zeit:.2f} min",
)
rest, einschnitt = simuliert(bahn_f, teil_d, rohteil_d, 20.0, -20.0, 0.3)
pruefe(rest <= 0.05 and einschnitt >= -0.05, f"Platte beide: Rest {rest}, Einschnitt {einschnitt}")
print(f"Platte beide: Raeumen {bahn_f.zeit:.2f} min")
print("Platte ok")

# --- (e) Eine Tasche in einer Insel: daneben liegt das Teil tiefer als ihr Boden ---------------
# Manuels Testteil (2026-10-02): Der Boden der kleinen Tasche oben auf der Insel räumte rund um
# die Insel – überall, wo das Teil tiefer liegt als der Boden. Die Tasche endet an ihren Wänden.
insel_e = Part.makeBox(50, 40, 15, V(25, 10, 20))  # die Insel von z 20 bis 35
tasche_e = Part.Face(rund_rechteck(35, 17, 65, 43, 7, 30)).extrude(V(0, 0, 5))  # Boden bei 30
teil_e = Part.makeBox(100, 60, 20).fuse(insel_e).cut(tasche_e).removeSplitter()
rohteil_e = (-1.0, 101.0, -1.0, 61.0)
bahn_t = raeumen(teil_e, 30.0, werte_fuer(rohteil_e, 36.0))
in_tasche = [p for p in bahn_t.punkte if not p.eilgang]
pruefe(
    all(35 + R <= p.x <= 65 - R and 17 + R <= p.y <= 43 - R for p in in_tasche),
    f"Tasche in der Insel: x {min(p.x for p in in_tasche):.2f} … {max(p.x for p in in_tasche):.2f}, "
    f"y {min(p.y for p in in_tasche):.2f} … {max(p.y for p in in_tasche):.2f}",
)
pruefe(
    bahn_t.variante == "inseln" and bahn_t.rampen == 1 and bahn_t.zeit < 0.6,
    f"Tasche in der Insel: {bahn_t.zeiten}, {bahn_t.rampen} Rampen",
)
rest, einschnitt = simuliert(bahn_t, teil_e, rohteil_e, 36.0, 30.0, 0.3)
pruefe(rest <= 0.05 and einschnitt >= -0.05, f"Tasche in der Insel: Rest {rest}, {einschnitt}")
# Schmaler als der Fräser: Dann geht es nicht – mit einem Satz, statt um die Insel zu fahren.
schmal_e = Part.makeBox(10, 26, 5, V(45, 17, 30))
teil_s = Part.makeBox(100, 60, 20).fuse(insel_e).cut(schmal_e).removeSplitter()
try:
    raeumen(teil_s, 30.0, werte_fuer(rohteil_e, 36.0))
except ValueError as grund:
    pruefe(len(str(grund)) > 10, "schmale Tasche: kein Satz")
else:
    pruefe(False, "schmale Tasche in der Insel: eine Bahn, obwohl der Fräser nicht hineinpasst")
# Mit der Platte zusammen: Die Platte wird geräumt, die schmale Tasche fällt aus – und die Bahn
# nennt sie (B-007: bisher ohne ein Wort).
ebenen_s = [e for e in hf.ebenen_oben(teil_s) if round(e.z) in (20, 30)]
bahn_s = rb.planen(
    hf.netze_je_hoehe(teil_s, ebenen_s),
    werte_fuer(rohteil_e, 36.0),
    ebenen_s,
    ra.konturen_des_teils(teil_s),
)
boden_s = next(e.name for e in ebenen_s if round(e.z) == 30)
pruefe(
    bahn_s.flaechen == 1 and bahn_s.ausgelassen == [boden_s],
    f"schmale Tasche: {bahn_s.flaechen} Flächen, ausgelassen {bahn_s.ausgelassen}",
)
pruefe(bahn_t.ausgelassen == [], f"Tasche in der Insel: ausgelassen {bahn_t.ausgelassen}")
print(f"Tasche in der Insel: Raeumen {bahn_t.zeit:.2f} min")

# --- (f) Mehrere Höhen in einer Bahn: die tiefste zuerst, jede Stelle einmal --------------------
# Dasselbe Teil: die Platte (z 20), die Insel oben (z 35) und der Boden der Tasche (z 30); das
# Rohteil reicht bis 36. Erst die Platte außen um die Insel, 16 tief in einer Lage; dann die
# Insel oben – nur noch über ihr, 1 mm, in Ringen um das, was noch steht; zuletzt die Tasche, von
# der geräumten Oberseite an (Spezifikation Strategien 13.5, T1).
ebenen_h = [e for e in hf.ebenen_oben(teil_e) if e.z > 19.0]
pruefe(sorted(round(e.z) for e in ebenen_h) == [20, 30, 35], f"Höhen: {ebenen_h}")
bahn_h = rb.planen(
    hf.netze_je_hoehe(teil_e, ebenen_h),
    werte_fuer(rohteil_e, 36.0),
    ebenen_h,
    ra.konturen_des_teils(teil_e),
)
folge_h, weg_h = [], {}
for a, b in zip(bahn_h.punkte, bahn_h.punkte[1:], strict=False):
    if b.eilgang or abs(b.z - a.z) > 1e-9:
        continue
    weg_h[b.z] = weg_h.get(b.z, 0.0) + bn.weg(a, b)
    if not folge_h or folge_h[-1] != b.z:
        folge_h.append(b.z)
pruefe(folge_h == [20.0, 35.0, 30.0], f"mehrere Höhen: Reihenfolge {folge_h}")
pruefe(
    bahn_h.flaechen == 3 and bahn_h.lagen == 3,
    f"mehrere Höhen: {bahn_h.flaechen} Flächen, {bahn_h.lagen} Lagen",
)
# Die Insel oben nur über sich: 50 × 40 mm bei ae 1,5 sind gut 1,3 m – nicht die 4 m über das
# ganze Rohteil; und nirgends weiter draußen als der erste Ring neben der Insel samt Einfahren.
oben_h = [p for p in bahn_h.punkte if not p.eilgang and abs(p.z - 35.0) < 1e-9]
pruefe(weg_h[35.0] < 2200.0, f"mehrere Höhen: Insel oben {weg_h[35.0]:.0f} mm im Vorschub")
pruefe(
    all(25 - 3 * R <= p.x <= 75 + 3 * R and 10 - 3 * R <= p.y <= 50 + 3 * R for p in oben_h),
    "mehrere Höhen: die Insel oben fährt über das ganze Rohteil",
)
# Die Tasche beginnt an der geräumten Oberseite der Insel (35), nicht am Rohteil (36).
in_tasche_h = [
    p for p in bahn_h.punkte if not p.eilgang and 35 + R <= p.x <= 65 - R and p.z < 35.0 - 1e-9
]
# Keine Lage über der Insel: waagerecht fährt der Vorschub nirgends höher als 35 (eine Rampe von
# der Oberkante des Rohteils hinab gehört zur Lage – seit 0.128.0 beginnt die dünne Lage über der
# Insel, breit genommen, in der Mitte mit einer).
vorschub_h = [
    b
    for a, b in zip(bahn_h.punkte, bahn_h.punkte[1:], strict=False)
    if not b.eilgang and not b.eintauchen and abs(b.z - a.z) < 1e-9
]
pruefe(max(p.z for p in vorschub_h) <= 35.0 + 1e-9, "mehrere Höhen: Vorschub über der Insel")
pruefe(len(in_tasche_h) > 10, "mehrere Höhen: die Tasche fehlt")
einzeln_h = sum(
    rb.planen(
        hf.netze_je_hoehe(teil_e, [e]),
        werte_fuer(rohteil_e, 36.0),
        [e],
        ra.konturen_des_teils(teil_e),
    ).zeit
    for e in ebenen_h
)
# Zusammen deutlich schneller als jede für sich. Seit 0.128.0 nimmt auch die einzelne Insel ihren
# Millimeter über dem ganzen Rohteil breit (bahn.DUENN) – der Abstand ist kleiner als vorher
# (0,80 statt 0,73).
pruefe(
    bahn_h.zeit < 0.85 * einzeln_h,
    f"mehrere Höhen: zusammen {bahn_h.zeit:.2f} min, jede für sich {einzeln_h:.2f} min",
)
for hoehe_h in (20.0, 35.0, 30.0):
    rest, einschnitt = simuliert(bahn_h, teil_e, rohteil_e, 36.0, hoehe_h, 0.3)
    pruefe(
        rest <= 0.05 and einschnitt >= -0.05,
        f"mehrere Höhen, z {hoehe_h}: Rest {rest}, Einschnitt {einschnitt}",
    )
print(f"mehrere Hoehen: Raeumen {bahn_h.zeit:.2f} min, jede fuer sich {einzeln_h:.2f} min")

# --- (g) Kein Ring ganz in der Luft (T1b) -----------------------------------------------------
# Ein Streifen 100 × 20 ohne Insel, 6 mm über der Oberseite: Die Ringe vom Rand her nehmen je
# 1,5 mm; nach dem siebten oder achten steht nichts mehr (11 mm bis zur Mitte des Rohteils).
# Bis 0.125.2 liefen sie weiter, bis die Mitte des Fräsers die Mitte des Rohteils erreichte –
# elf Ringe, die letzten drei ganz in der Luft: 27 % des Vorschubwegs, 2,78 statt 2,18 min.
teil_g = Part.makeBox(100, 20, 20)
rohteil_g = (-1.0, 101.0, -1.0, 21.0)
bahn_g = raeumen(teil_g, 20.0, werte_fuer(rohteil_g, 26.0, variante="rohteil"))
pruefe(7 <= bahn_g.ringe <= 9, f"Streifen: {bahn_g.ringe} Ringe")
pruefe(bahn_g.zeit < 2.3, f"Streifen: {bahn_g.zeit:.2f} min")
rest, einschnitt = simuliert(bahn_g, teil_g, rohteil_g, 26.0, 20.0, 0.3)
pruefe(rest <= 0.05 and einschnitt >= -0.05, f"Streifen: Rest {rest}, Einschnitt {einschnitt}")
k_g = ps.messen(
    [ps.Bahnlauf(bahn_g.punkte, VF, VF * 0.3)], teil_g, rohteil_g, 26.0, form, schruppen.ae,
    schruppen.ap, ebenen_z=[20.0], aufmass=0.3,
)  # fmt: skip
pruefe(
    k_g.luftanteil < 0.10, f"Streifen: {k_g.luftanteil * 100:.0f} % des Vorschubwegs in der Luft"
)
for satz in ps.urteile(k_g, sicher_nur=True):
    pruefe(False, f"Streifen: {satz}")
print(f"Streifen: {bahn_g.ringe} Ringe, {bahn_g.zeit:.2f} min, Luft {k_g.luftanteil * 100:.0f} %")

# Ein Quadrat 40 × 40 mit ae 4,5 (über dem halben Radius): Der kleinste Ring in der Mitte fällt
# nur weg, wenn die Stirn des Rings davor bis in die Mitte reicht. Bis 0.367.4 fiel er immer weg,
# wenn er kürzer als 2π · ae war – in der Mitte blieb ein Zapfen stehen.
teil_q = Part.makeBox(40, 40, 20)
rohteil_q = (0.0, 40.0, 0.0, 40.0)
werte_q = dataclasses.replace(werte_fuer(rohteil_q, 26.0, variante="rohteil"), zeilenabstand=4.5)
bahn_q = raeumen(teil_q, 20.0, werte_q)
rest, einschnitt = simuliert(bahn_q, teil_q, rohteil_q, 26.0, 20.0, 0.3)
print(f"Quadrat, ae 4,5: {bahn_q.ringe} Ringe, {bahn_q.zeit:.2f} min, Rest {rest:.2f}")
pruefe(
    rest <= 0.05 and einschnitt >= -0.05, f"Quadrat ae 4,5: Rest {rest}, Einschnitt {einschnitt}"
)

# --- (h) Die schnellste Variante, die die Last hält – mit FreeCADs Adaptiv-Kern (T5) -----------
# Manuel, 2026-10-02: „das was schneller ist ... gewinnt .. wenn man volle Tiefe fräst muss der
# ae schon in einem Rahmen bleiben der nicht das Doppelte ist“. Ohne Vorgabe rechnen die Ringe
# und „adaptiv“. Am Zapfen ist adaptiv die schnellste (2,45 gegen 2,70 min mit dem Morph), hebt
# höchstens zweimal ab und hält die Last. In der Tasche wären die Ringe schneller (0,78 gegen
# 1,31 min), greifen in ihren Ecken aber mit dem Vierfachen – sie fallen durch, adaptiv gewinnt
# und sagt es (`ueberlastet`). Mit der Vorgabe „ringe“ bleibt es bei den Ringen.


def abgehoben(bahn):
    """So oft hebt die Bahn ab: Eilgänge nach einem Satz im Vorschub."""
    return sum(
        1 for a, b in zip(bahn.punkte, bahn.punkte[1:], strict=False) if b.eilgang and not a.eilgang
    )


def drehsinn(bahn, anzahl=400):
    """> 0: Die ersten Sätze im Vorschub drehen gegen den Uhrzeigersinn."""
    p = [(q.x, q.y) for q in bahn.punkte if not q.eilgang and not q.eintauchen][:anzahl]
    summe = 0.0
    for a, b, c in zip(p, p[1:], p[2:], strict=False):
        summe += (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
    return summe


werte_h = werte_fuer(rohteil_a, 30.0, variante=None)
bahn_h = raeumen(teil_a, 20.0, werte_h)
# Manuels Räumen („stiche“, Abschnitt (j)) rechnet nur auf Vorgabe mit (Manuel, 2026-10-03:
# „wir lassen adaptiv“).
pruefe(
    bahn_h.variante == "adaptiv"
    and set(bahn_h.zeiten) == {"rohteil", "morph", "inseln", "adaptiv"},
    f"Zapfen, ohne Vorgabe: {bahn_h.variante} {bahn_h.zeiten}",
)
pruefe(bahn_h.zeit < bahn_a.zeit and not bahn_h.ueberlastet, f"Zapfen adaptiv: {bahn_h.zeit} min")
pruefe(abgehoben(bahn_h) <= 3, f"Zapfen adaptiv: {abgehoben(bahn_h)}-mal abgehoben")
rest, einschnitt = simuliert(bahn_h, teil_a, rohteil_a, 30.0, 20.0, 0.3)
pruefe(
    rest <= 0.05 and einschnitt >= -0.05, f"Zapfen adaptiv: Rest {rest}, Einschnitt {einschnitt}"
)
last_h, lang_h = rb.last(bahn_h, werte_h)
pruefe(
    last_h <= bn.LAST_KURZ * rb.LAST_SPIEL and lang_h <= 2 * R,
    f"Zapfen adaptiv: Last bis {last_h:.2f} ae, {lang_h:.1f} mm am Stück über {bn.LAST_DAUERND} ae",
)
k_h = ps.messen(
    [ps.Bahnlauf(bahn_h.punkte, VF, VF * 0.3)], teil_a, rohteil_a, 30.0, form, schruppen.ae,
    schruppen.ap, ebenen_z=[20.0], aufmass=0.3,
)  # fmt: skip
for satz in ps.urteile(k_h):
    pruefe(False, f"Zapfen adaptiv: {satz}")
# Der letzte Ring ist auch hier der genaue Kreis um den Zapfen.
kreis_h = [
    p
    for p in bahn_h.punkte
    if not p.eilgang and p.bogen is not None and abs(math.hypot(p.x - 25, p.y - 25) - 11.3) < 0.01
]
pruefe(len(kreis_h) >= 2, f"Zapfen adaptiv: {len(kreis_h)} Bögen auf dem Kreis um den Zapfen")
# Gegenlauf: gespiegelt gerechnet – der Drehsinn kehrt sich um, das Ergebnis bleibt.
bahn_hg = raeumen(teil_a, 20.0, werte_fuer(rohteil_a, 30.0, variante="adaptiv", gleichlauf=False))
pruefe(drehsinn(bahn_h) * drehsinn(bahn_hg) < 0, "adaptiv im Gegenlauf: derselbe Drehsinn")
rest, einschnitt = simuliert(bahn_hg, teil_a, rohteil_a, 30.0, 20.0, 0.3)
pruefe(rest <= 0.05 and einschnitt >= -0.05, f"adaptiv Gegenlauf: Rest {rest}, {einschnitt}")
# Die Ringe am Zapfen halten die Last – sie fielen nicht durch, sie sind nur langsamer.
last_a, lang_a = rb.last(bahn_a, werte_fuer(rohteil_a, 30.0))
pruefe(last_a <= bn.LAST_KURZ * rb.LAST_SPIEL, f"Zapfen, Morph: Last bis {last_a:.2f} ae")
print(
    f"Zapfen adaptiv: {bahn_h.zeit:.2f} min, Last bis {last_h:.2f} ae, "
    f"{abgehoben(bahn_h)}-mal abgehoben; Morph Last bis {last_a:.2f} ae"
)
# Die Tasche 40 × 30 ohne Vorgabe: Die Ringe wären schneller, halten die Last aber nicht; die
# Morph-Spirale (Helix, dann nach außen) hält sie und ist schneller als Adaptiv (Frage 2, B).
werte_hm = werte_fuer(rohteil_c, 21.0, variante=None)
bahn_hm = raeumen(teil_c, 5.0, werte_hm)
pruefe(
    bahn_hm.variante == "morph"
    and bahn_hm.zeiten["inseln"] < bahn_hm.zeiten["morph"] < bahn_hm.zeiten["adaptiv"],
    f"Tasche, ohne Vorgabe: {bahn_hm.variante} {bahn_hm.zeiten}",
)
pruefe(
    bahn_hm.ueberlastet.get("inseln", 0.0) > 2.0,
    f"Tasche: die Ringe überlasten nicht? {bahn_hm.ueberlastet}",
)
last_hm, _lang_hm = rb.last(bahn_hm, werte_hm)
pruefe(last_hm <= bn.LAST_KURZ * rb.LAST_SPIEL, f"Tasche, Morph: Last bis {last_hm:.2f} ae")
rest, einschnitt = simuliert(bahn_hm, teil_c, rohteil_c, 21.0, 5.0, 0.3)
pruefe(rest <= 0.05 and einschnitt >= -0.05, f"Tasche Morph: Rest {rest}, Einschnitt {einschnitt}")
# Adaptiv in derselben Tasche (vorgegeben): eine Helix hinein, die Last hält.
werte_ht = werte_fuer(rohteil_c, 21.0, variante="adaptiv")
bahn_ht = raeumen(teil_c, 5.0, werte_ht)
pruefe(bahn_ht.variante == "adaptiv", f"Tasche adaptiv: {bahn_ht.variante}")
pruefe(bahn_ht.rampen == 1, f"Tasche adaptiv: {bahn_ht.rampen} Rampen (die Helix)")
rest, einschnitt = simuliert(bahn_ht, teil_c, rohteil_c, 21.0, 5.0, 0.3)
pruefe(
    rest <= 0.05 and einschnitt >= -0.05, f"Tasche adaptiv: Rest {rest}, Einschnitt {einschnitt}"
)
last_ht, lang_ht = rb.last(bahn_ht, werte_ht)
pruefe(
    last_ht <= bn.LAST_KURZ * rb.LAST_SPIEL and lang_ht <= 2 * R,
    f"Tasche adaptiv: Last bis {last_ht:.2f} ae, {lang_ht:.1f} mm am Stück",
)
print(
    f"Tasche adaptiv: {bahn_ht.zeit:.2f} min, Last bis {last_ht:.2f} ae; Morph "
    f"{bahn_hm.zeiten['morph']:.2f} min, Last bis {last_hm:.2f} ae; die Ringe "
    f"{bahn_hm.zeiten['inseln']:.2f} min, Last bis {bahn_hm.ueberlastet.get('inseln', 0):.2f} ae"
)

# --- (j) Manuels Räumen: Stiche und Ringe (Spezifikation Strategien 14, 2026-10-03) ------------
# Am Zapfen: erst die Stiche – die Versätze des Zapfens von außen nach innen, jeder nur, wo in
# seinem Streifen noch Material steht, zurück unten außen um das Rohteil herum im Eilgang –,
# dann die Ringe um den Zapfen Band für Band bis zum genauen Kreis, ohne Rampe und ohne quer in
# den Streifen zu fahren (gleitend auf den nächsten Ring). Im Uhrzeiger um den Zapfen: Material
# rechts, Gleichlauf. Die Last hält (an engen Linksbögen weniger Vorschub); nichts bleibt
# stehen, nichts ins Teil.
werte_s = werte_fuer(rohteil_a, 30.0, variante=rb.STICHE)
bahn_s = raeumen(teil_a, 20.0, werte_s)
pruefe(
    bahn_s.variante == rb.STICHE and set(bahn_s.zeiten) == {rb.STICHE},
    f"Zapfen Stiche: {bahn_s.variante} {bahn_s.zeiten}",
)
pruefe(
    bahn_s.rampen == 0 and bahn_s.haelt,
    f"Zapfen Stiche: {bahn_s.rampen} Rampen, hält {bahn_s.haelt}",
)
pruefe(
    bahn_s.punkte
    and all(
        p.bogen[2]
        for p in bahn_s.punkte
        if p.bogen is not None and abs(math.hypot(p.x - 25, p.y - 25) - 11.3) < 0.01
    ),
    "Zapfen Stiche: der Kreis um den Zapfen nicht im Uhrzeiger (G2)",
)
rest, einschnitt = simuliert(bahn_s, teil_a, rohteil_a, 30.0, 20.0, 0.3)
pruefe(rest <= 0.05 and einschnitt >= -0.05, f"Zapfen Stiche: Rest {rest}, Einschnitt {einschnitt}")
last_s, lang_s = rb.last(bahn_s, werte_s)
pruefe(
    last_s <= bn.LAST_KURZ * rb.LAST_SPIEL and lang_s <= 2 * R,
    f"Zapfen Stiche: Last bis {last_s:.2f} ae, {lang_s:.1f} mm am Stück über {bn.LAST_DAUERND} ae",
)
kreis_s = [
    p
    for p in bahn_s.punkte
    if not p.eilgang and p.bogen is not None and abs(math.hypot(p.x - 25, p.y - 25) - 11.3) < 0.01
]
pruefe(len(kreis_s) >= 2, f"Zapfen Stiche: {len(kreis_s)} Bögen auf dem Kreis um den Zapfen")
# Die Stiche in den Ecken des Rohteils kehren unten außen herum zurück (Eilgang auf der Lage),
# die Ringe um den Zapfen hängen aneinander: hinauf geht es nur am Ende.
hinauf = sum(
    1
    for a, b in zip(bahn_s.punkte, bahn_s.punkte[1:], strict=False)
    if b.eilgang and not a.eilgang and b.z > a.z + 1.0
)
pruefe(hinauf <= 1, f"Zapfen Stiche: {hinauf}-mal hinaufgehoben")
pruefe(abgehoben(bahn_s) >= 10, f"Zapfen Stiche: {abgehoben(bahn_s)} Rückläufe unten")
k_s = ps.messen(
    [ps.Bahnlauf(bahn_s.punkte, VF, VF * 0.3)], teil_a, rohteil_a, 30.0, form, schruppen.ae,
    schruppen.ap, ebenen_z=[20.0], aufmass=0.3,
)  # fmt: skip
for satz in ps.urteile(k_s, sicher_nur=True):
    pruefe(False, f"Zapfen Stiche: {satz}")
print(
    f"Zapfen Stiche: {bahn_s.zeit:.2f} min, Last bis {last_s:.2f} ae, {hinauf}-mal hinauf, "
    f"{abgehoben(bahn_s)} Rücklaeufe, {bahn_s.ringe} Ringe, {bahn_s.laeufe} Läufe, "
    f"Luft {k_s.luftanteil * 100:.0f} %"
)

# --- (i) Eine dünne Lage breit (T2) -----------------------------------------------------------
# Der Block 60 × 40 mit 1 mm Rohteil über der Oberseite: Die Lage ist dünner als 0,1 D – der
# Fräser nimmt sie mit ae = R statt 1,5 und mit 66 % des Vorschubs, bei dem der Span so dick
# bleibt wie mit ae 1,5 (bahn.spanausgleich): 1,0 statt 2,7 min. Die Fläche ist danach eben, und
# die Last – gemessen mit ae = R – hält.
teil_duenn = Part.makeBox(60, 40, 20)
rohteil_duenn = (-1.0, 61.0, -1.0, 41.0)
werte_duenn = werte_fuer(rohteil_duenn, 21.0, variante="rohteil")
bahn_duenn = raeumen(teil_duenn, 20.0, werte_duenn)
pruefe(bahn_duenn.breit == {20.0: R}, f"dünne Lage: {bahn_duenn.breit}")
anteile_duenn = {
    round(p.anteil, 3) for p in bahn_duenn.punkte if not p.eilgang and abs(p.z - 20.0) < 1e-9
}
soll_duenn = round(bn.spanausgleich(schruppen.ae, 2 * R), 3)
pruefe(
    soll_duenn in anteile_duenn and max(anteile_duenn) <= soll_duenn + 1e-9,
    f"dünne Lage, Vorschub: {anteile_duenn}, {soll_duenn}",
)
pruefe(bahn_duenn.zeit < 1.2, f"dünne Lage: {bahn_duenn.zeit:.2f} min (mit ae 1,5: 2,72)")
rest, einschnitt = simuliert(bahn_duenn, teil_duenn, rohteil_duenn, 21.0, 20.0, 0.3)
pruefe(rest <= 0.05 and einschnitt >= -0.05, f"dünne Lage: Rest {rest}, Einschnitt {einschnitt}")
last_duenn, _lang = rb.last(bahn_duenn, werte_duenn)
pruefe(last_duenn <= bn.LAST_KURZ * rb.LAST_SPIEL, f"dünne Lage: Last bis {last_duenn:.2f} ae")
print(f"duenne Lage: {bahn_duenn.zeit:.2f} min, Last bis {last_duenn:.2f}")

# --- Ein dünner runder Stift in der Tasche: kein Absturz ----------------------------------------
# Dreieckige Tasche (40°-Ecke) mit einem Stift Ø 1: Der Versatz seines Vollkreises nach innen ließ
# OpenCascade abstürzen (SIGSEGV in BRepOffsetAPI_MakeOffset, Wochen-Build 27.1 vom 11.11.) – das
# Räumen riss FreeCAD mit. kontur_bahn._versatz_draehte rechnet Vollkreise jetzt selbst.
ecke_a = np.array([10.0, 10.0])
ecke_c = ecke_a + 30.0 * np.array([math.cos(math.radians(40)), math.sin(math.radians(40))])
dreieck = [V(10, 10, 15), V(45, 10, 15), V(ecke_c[0], ecke_c[1], 15), V(10, 10, 15)]
teil_st = Part.makeBox(60, 50, 20).cut(Part.Face(Part.makePolygon(dreieck)).extrude(V(0, 0, 5)))
stift_m = ecke_a + 8.6 * np.array([math.cos(math.radians(20)), math.sin(math.radians(20))])
teil_st = teil_st.fuse(Part.makeCylinder(0.5, 5, V(stift_m[0], stift_m[1], 15))).removeSplitter()
rohteil_st = (0.0, 60.0, 0.0, 50.0)
form_st = ff.scheibe(3.0)  # Ø 6 – der Standardfräser passt nicht in die Tasche
werte_st = rb.Raeumwerte(
    form_st, 5.0, 0.6, 0.3, 20.0, 25.0, rohteil_st, variante=rb.RINGE, schneidenlaenge=13.0,
    eintauchwinkel=3.0, vorschub=540.0, eintauchen=160.0,
)  # fmt: skip
bahn_st = raeumen(teil_st, 15.0, werte_st)
k_st = ps.messen(
    [ps.Bahnlauf(bahn_st.punkte, 540.0, 160.0)], teil_st, rohteil_st, 20.0, form_st, 0.6, 5.0,
    ebenen_z=[15.0], aufmass=0.3,
)  # fmt: skip
print(f"Tasche mit Stift Ø 1: {bahn_st.ringe} Ringe, {bahn_st.zeit:.2f} min, {ps.zeile(k_st)}")
pruefe(bahn_st.ringe > 0, f"Stift Ø 1: {bahn_st.ringe} Ringe")
pruefe(k_st.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"Stift Ø 1: ins Teil {k_st.einschnitt:.3f}")
pruefe(k_st.eilgang_abtrag <= 1e-9, f"Stift Ø 1: im Eilgang {k_st.eilgang_abtrag:.2f} mm³")


# --- Eine Tasche, kaum größer als der Fräser (B-035) --------------------------------------------
# Quadratische Tasche 8 × 8, 6 tief, Ø 6 (braucht mit Aufmaß 6,6): Im Raster bleibt kein erlaubter
# Knoten – bis 0.369.0 hieß das „der Fräser passt nicht hinein“ (erst ab 9,5 mm ging es). Jetzt der
# genaue Ring aus der Kontur, nachgerechnet, mit der Rampe rundum. 6,5 × 6,5 passt wirklich nicht.
def kleine_tasche(seite):
    ecke = 20 - seite / 2
    return Part.makeBox(40, 40, 20).cut(Part.makeBox(seite, seite, 6, V(ecke, ecke, 14)))


rohteil_kt = (0.0, 40.0, 0.0, 40.0)
werte_kt = dataclasses.replace(werte_st, rohteil=rohteil_kt, zustellung=12.0)
teil_kt = kleine_tasche(8.0)
bahn_kt = raeumen(teil_kt, 14.0, werte_kt)
k_kt = ps.messen(
    [ps.Bahnlauf(bahn_kt.punkte, 540.0, 160.0)], teil_kt, rohteil_kt, 20.0, form_st, 0.6, 12.0,
    ebenen_z=[14.0], aufmass=0.3,
)  # fmt: skip
print(f"Tasche 8 × 8 mit Ø 6: {bahn_kt.ringe} Ringe, {bahn_kt.rampen} Rampen, {ps.zeile(k_kt)}")
pruefe(
    bahn_kt.ringe == 1 and bahn_kt.rampen == 1 and k_kt.rest <= 0.05,
    f"Tasche 8 × 8: {bahn_kt.ringe} Ringe, {bahn_kt.rampen} Rampen, Rest {k_kt.rest:.2f}",
)
pruefe(
    k_kt.einschnitt > -ps.EINSCHNITT_ZULAESSIG
    and k_kt.eilgang_abtrag <= 1e-9
    and k_kt.eintauchungen == 0,
    f"Tasche 8 × 8: Einschnitt {k_kt.einschnitt:.3f}, im Eilgang {k_kt.eilgang_abtrag:.2f}, "
    f"{k_kt.eintauchungen}-mal eingetaucht",
)
try:
    raeumen(kleine_tasche(6.5), 14.0, werte_kt)
except ValueError as grund:
    pruefe("passt nicht" in str(grund), f"Tasche 6,5 × 6,5: {grund}")
else:
    pruefe(False, "Tasche 6,5 × 6,5: eine Bahn, obwohl der Fräser nicht passt")

for radius_k, versatz_k, erwartet in ((0.5, -0.2, 0.3), (0.5, -3.3, None), (1.0, 2.0, 3.0)):
    kreis_k = Part.Wire([Part.makeCircle(radius_k, V(3, 4, 0))])
    draehte_k = kb._versatz_draehte(kreis_k, versatz_k, False)
    if erwartet is None:
        pruefe(draehte_k == [], f"Kreis {radius_k} um {versatz_k}: {len(draehte_k)} Drähte")
    else:
        kurve_k = draehte_k[0].Edges[0].Curve
        pruefe(
            len(draehte_k) == 1 and abs(kurve_k.Radius - erwartet) < 1e-9
            and kurve_k.Center.distanceToPoint(V(3, 4, 0)) < 1e-9,
            f"Kreis {radius_k} um {versatz_k}: Radius {kurve_k.Radius}",
        )  # fmt: skip

# --- Fehler mit einem Satz --------------------------------------------------------------------
netz_a = hf.netz_ohne(teil_a, [e.name for e in ebenen_a])
for werte_falsch, ebenen_falsch, text in (
    (rb.Raeumwerte(ff.kugel(R), 25.0, 1.5, 0.3, 30.0, 35.0, rohteil_a), ebenen_a, "Kugel"),
    (rb.Raeumwerte(form, 25.0, 7.0, 0.3, 30.0, 35.0, rohteil_a), ebenen_a, "Abstand"),
    (rb.Raeumwerte(form, 0.0, 1.5, 0.3, 30.0, 35.0, rohteil_a), ebenen_a, "Werte"),
    (rb.Raeumwerte(form, 25.0, 1.5, 0.3, 20.0, 35.0, rohteil_a), ebenen_a, "nichts drüber"),
    (rb.Raeumwerte(form, 25.0, 1.5, 0.3, 30.0, 35.0, rohteil_a), [], "keine Fläche"),
):
    try:
        rb.planen(netz_a, werte_falsch, ebenen_falsch, ra.konturen_des_teils(teil_a))
    except ValueError as grund:
        pruefe(len(str(grund)) > 10, f"{text}: kein Satz")
    else:
        pruefe(False, f"{text}: keine Fehlermeldung")
print("Fehler ok")

# --- Die CAM-Operation im Job ---------------------------------------------------------------
import Path.Main.Job as PathJob

ue.uebergeben(wz.Bibliothek([werkzeug]))
doc = FreeCAD.newDocument("Raeumen")
doc.UndoMode = 1
objekt = doc.addObject("Part::Feature", "Teil")
objekt.Shape = teil_a
doc.recompute()
job = PathJob.Create("Job", [objekt])
job.Stock.ExtZpos = 0.0  # das Rohteil endet oben am Zapfen (30)
doc.recompute()
tc1 = js.controller_ohne_transaktion(doc, job, werkzeug, schruppen)
doc.recompute()
pruefe(
    abs(job.Stock.Shape.BoundBox.ZMax - 30.0) < 1e-6,
    f"Rohteil oben {job.Stock.Shape.BoundBox.ZMax}",
)
klon = job.Model.Group[0]
oben_im_job = next(e.name for e in hf.ebenen_oben(klon.Shape) if abs(e.z - 20.0) < 1e-6)
op = ra.lege_an(
    job, tc1, zustellung=schruppen.ap, zeilenabstand=schruppen.ae, flaechen=[oben_im_job]
)
doc.recompute()
pruefe(op.Label == "Räumen T1" and op in job.Operations.Group, f"{op.Label}")
pruefe(ra.ist_raeumen(op), "Art")
pruefe(js.operationsart(op) == "raeumen", f"Art: {js.operationsart(op)}")
pruefe(js.EINSATZ_NACH_OPERATION["raeumen"][0] == wz.SCHRUPPEN, "Einsatz Schruppen")
pruefe(
    abs(float(op.StartDepth) - 30.0) < 1e-6 and abs(float(op.FinalDepth) - 20.0) < 1e-6,
    f"Tiefen {float(op.StartDepth)} … {float(op.FinalDepth)}",
)
pruefe(
    (op.Ebenen, op.Lagen, op.Ringe, op.Laeufe) == (1, 1, bahn_h.ringe, bahn_h.laeufe),
    f"Operation: {op.Ebenen}, {op.Lagen}, {op.Ringe}, {op.Laeufe}",
)
pruefe(
    op.Gerechnet.startswith("adaptiv ") and "morph" in op.Gerechnet and "inseln" in op.Gerechnet,
    f"Gerechnet: {op.Gerechnet!r}",
)
pruefe(op.Gleichlauf is True and str(op.Variante) == "automatisch", "Vorgaben")
befehle = op.Path.Commands
namen_befehle = [b.Name for b in befehle]
pruefe(
    namen_befehle[1] == "G0" and namen_befehle[-1] == "G0",
    f"Befehle: {namen_befehle[:3]} … {namen_befehle[-1]}",
)
schnitte = [b for b in befehle if b.Name in ("G1", "G2", "G3")]
pruefe(any(b.Name in ("G2", "G3") for b in schnitte), "Bögen (die runden Ecken des ersten Rings)")
z_werte = sorted({round(b.Parameters["Z"], 6) for b in schnitte if "Z" in b.Parameters})
pruefe(min(z_werte) >= 20.0 - 1e-6 and 20.0 in z_werte, f"Z {z_werte[:5]}")
pruefe(op.getEditorMode("Ringe") == ["ReadOnly"], "Ringe änderbar")

# Ändern: Gegenlauf, Aufmaß am Boden 0,5 – die Endtiefe folgt; Variante „inseln“ vorgegeben.
ra.aendere(op, tc1, schruppen.ap, schruppen.ae, 0.3, aufmass_boden=0.5, gleichlauf=False)
doc.recompute()
pruefe(
    abs(float(op.FinalDepth) - 20.5) < 1e-6 and op.Gleichlauf is False,
    f"geändert: {float(op.FinalDepth)}",
)
z_werte = sorted(
    {
        round(b.Parameters["Z"], 6)
        for b in op.Path.Commands
        if b.Name in ("G1", "G2", "G3") and "Z" in b.Parameters
    }
)
pruefe(min(z_werte) >= 20.5 - 1e-6, f"Aufmaß am Boden: Z ab {min(z_werte)}")
op.Variante = "inseln"
doc.recompute()
pruefe(
    op.Gerechnet.startswith("inseln ") and "rohteil" not in op.Gerechnet,
    f"nur inseln: {op.Gerechnet!r}",
)
op.Variante = "ringe"  # die schnellste der Ringe, ohne Blick auf die Last
doc.recompute()
pruefe("adaptiv" not in op.Gerechnet and "morph" in op.Gerechnet, f"nur Ringe: {op.Gerechnet!r}")
ra.aendere(op, tc1, schruppen.ap, schruppen.ae, 0.3)
op.Variante = "automatisch"
doc.recompute()

# Speichern und Laden: dieselbe Bahn.
anzahl = len(op.Path.Commands)
befehle_bisher = [(b.Name, dict(b.Parameters)) for b in op.Path.Commands]
# Eine Datei wie vor der neuen Wahl: kein Freivorschub, nur die bisherigen Enum-Einträge.
op.Variante = list(ra.VARIANTEN[:-1])
op.Variante = "automatisch"
op.removeProperty("Freivorschub")
pfad = os.path.join(tempfile.mkdtemp(), "raeumen.FCStd")
doc.saveAs(pfad)
FreeCAD.closeDocument(doc.Name)
doc = FreeCAD.openDocument(pfad)
op = next(o for o in doc.Objects if ra.ist_raeumen(o))
op.touch()
doc.recompute()
pruefe(len(op.Path.Commands) == anzahl, f"nach dem Laden {len(op.Path.Commands)} statt {anzahl}")
pruefe(op.getEditorMode("Ringe") == ["ReadOnly"], "Ringe nach dem Laden")
pruefe(str(op.Variante) == "automatisch", "alte Datei: Variante geändert")
pruefe(ra.ADAPTIV_FREI in op.getEnumerationsOfProperty("Variante"), "alte Datei: neue Wahl fehlt")
pruefe(
    [(b.Name, dict(b.Parameters)) for b in op.Path.Commands] == befehle_bisher,
    "alte Datei: Bahn oder Vorschübe geändert",
)
print(ascii(f"Operation: {anzahl} Befehle"))

# Neue Wahl: ausschließlich freie Vorschübe ändern; Vorgabe speichern, neu laden und rechnen.
ra.aendere(op, op.ToolController, schruppen.ap, schruppen.ae, 0.3,
           variante=ra.ADAPTIV_FREI, freivorschub=5000.0)  # fmt: skip
doc.recompute()
befehle_frei = [(b.Name, dict(b.Parameters)) for b in op.Path.Commands]
pruefe(len(befehle_frei) == len(befehle_bisher), "Freivorschub: andere Anzahl Befehle")
geaendert = 0
for (alt_name, alt), (neu_name, neu) in zip(befehle_bisher, befehle_frei, strict=False):
    pruefe(alt_name == neu_name and {k: v for k, v in alt.items() if k != "F"}
           == {k: v for k, v in neu.items() if k != "F"},
           "Freivorschub: Geometrie geändert")  # fmt: skip
    if alt.get("F", 0.0) <= VF / 60.0 or alt_name not in ("G1", "G2", "G3"):
        pruefe(neu == alt, "Freivorschub: Schnitt oder Eilgang geändert")
    elif neu.get("F") != alt.get("F"):
        geaendert += 1
    pruefe(neu.get("F", 0.0) <= 5000.0 / 60.0 + 1e-6, "Freivorschub über Vorgabe")
pruefe(geaendert > 0, "Freivorschub: kein freier Satz geändert")
doc.saveAs(pfad)
FreeCAD.closeDocument(doc.Name)
doc = FreeCAD.openDocument(pfad)
op = next(o for o in doc.Objects if ra.ist_raeumen(o))
op.touch()
doc.recompute()
pruefe(str(op.Variante) == ra.ADAPTIV_FREI, "Freivorschub: Wahl nach Laden verloren")
pruefe(abs(float(op.Freivorschub) * 60.0 - 5000.0) < 1e-6, "Freivorschub: Wert verloren")
pruefe([(b.Name, dict(b.Parameters)) for b in op.Path.Commands] == befehle_frei,
       "Freivorschub: andere Bahn nach Laden")  # fmt: skip
ra.aendere(op, op.ToolController, schruppen.ap, schruppen.ae, 0.3, variante="automatisch")
doc.recompute()
pruefe([(b.Name, dict(b.Parameters)) for b in op.Path.Commands] == befehle_bisher,
       "zurück auf bisherig: andere Bahn")  # fmt: skip
try:
    ra.bahn_fuer(op.Proxy.job, op.Proxy.job.Model.Group, form, schruppen.ap, schruppen.ae,
                variante=ra.ADAPTIV_FREI, freivorschub=0)  # fmt: skip
except ValueError:
    pass
else:
    pruefe(False, "Freivorschub 0 akzeptiert")

# --- Nur über der gewählten Fläche (Manuel, 2026-10-16, C-Ring: „ich wollte doch nur die nut
# bearbeitet haben“): Ring Ø 84 × 20, Bohrung Ø 36, oben eine Ringnut zwischen Ø 44 und Ø 76,
# 8 tief, ein Schlitz 20 breit; gewählt nur der Nutgrund. Das Räumen bleibt in der Nut – nicht
# außen um den Ring, nicht in der Bohrung, nicht im Schlitz über die Nutenden hinaus.
ring = Part.makeCylinder(42, 20).cut(Part.makeCylinder(18, 20))
ring = ring.cut(Part.makeCylinder(38, 8, V(0, 0, 12)).cut(Part.makeCylinder(22, 8, V(0, 0, 12))))
ring = ring.cut(Part.makeBox(30, 20, 20, V(15, -10, 0))).removeSplitter()
doc = FreeCAD.newDocument("RaeumenRing")
teil_ring = doc.addObject("Part::Feature", "Ring")
teil_ring.Shape = ring
doc.recompute()
job_ring = PathJob.Create("Job", [teil_ring])
doc.recompute()
klon_ring = job_ring.Model.Group[0].Shape
nutgrund = [e.name for e in hf.ebenen_oben(klon_ring) if abs(e.z - 12.0) < 1e-6]
bahn_ring = ra.vorschau(
    job_ring, job_ring.Model.Group, form, schruppen.ap, schruppen.ae, 0.3, nutgrund
)
daneben = [
    (round(p.x, 1), round(p.y, 1))
    for p in bahn_ring.punkte
    if not p.eilgang
    and p.z < 19.0
    and not (22.0 - R - 0.5 <= math.hypot(p.x, p.y) <= 38.0 + R + 0.5)
]
pruefe(bahn_ring.ringe > 0 and not daneben, f"Ring: neben der Nut {len(daneben)} {daneben[:4]}")
im_schlitz = [
    p for p in bahn_ring.punkte if not p.eilgang and p.z < 19.0 and p.x > 15 and abs(p.y) < 4
]
pruefe(not im_schlitz, f"Ring: mitten im Schlitz {len(im_schlitz)}")
print(ascii(f"Ring, nur der Nutgrund: {bahn_ring.variante}, {bahn_ring.zeit:.2f} min"))

# --- Bis durch (Frage 4; Manuel, 2026-10-17: „Ja, Räumen tritt an“) --------------------------------
# Der Beispiel-C-Ring (Ø 60 × 10, unten z −11): Mantel, Bohrung und die zwei Wände des Schlitzes
# gehen durch das Teil. Zusammen begrenzen sie ein Gebiet (draußen, durch den Schlitz in die
# Bohrung) – der gedachte Boden auf −11. Ohne den Mantel stößt das Gebiet an eine nicht gewählte
# Wand: keins. Die Bahn mit Ø 12 fährt bis −11, nirgends ins Teil, kein Vollschnitt, schneller
# als die Kontur an denselben Wänden.
from camaddon import kontur as ko  # noqa: E402
from camaddon import vierachs_schlichten as vs  # noqa: E402

cring = FreeCAD.openDocument(os.path.join(ADDON, "beispiele", "c_ring_nut_3achs.FCStd"), True)
cjob = next(o for o in cring.Objects if hasattr(o, "Operations"))
cteil = vs._teil(cjob.Model.Group)
kasten = cjob.Stock.Shape.BoundBox
crohteil = (kasten.XMin, kasten.XMax, kasten.YMin, kasten.YMax)
WAENDE = ["Face1", "Face6", "Face3", "Face5"]  # Mantel, Bohrung, Schlitz
pruefe(all(ra.durchgehend(cteil, n) for n in WAENDE), "C-Ring: Wände nicht durchgehend")
pruefe(not ra.durchgehend(cteil, "Face7"), "C-Ring: die Wand der Ringnut gilt als durchgehend")
gebiete = ra.durch_gebiete(cteil, WAENDE, crohteil)
pruefe(
    len(gebiete) == 1
    and sorted(gebiete[0][2]) == sorted(WAENDE)
    and abs(gebiete[0][0].z + 11.0) < 1e-6,
    f"C-Ring, Gebiete: {[(g[0].name, g[0].z, g[2]) for g in gebiete]}",
)
pruefe(
    not ra.durch_gebiete(cteil, WAENDE[1:], crohteil, offen=False), "C-Ring ohne Mantel: ein Gebiet"
)
# Offen (raeumen._offene_taschen): Bohrung und Schlitz schließen mit der Geraden über die Öffnung
# des Schlitzes eine Tasche ein – sie allein, nicht das Gebiet draußen.
offen_c = ra.durch_gebiete(cteil, WAENDE[1:], crohteil, nur_offen=True)
pruefe(
    len(offen_c) == 1 and sorted(offen_c[0][2]) == sorted(WAENDE[1:]),
    f"C-Ring ohne Mantel, offene Tasche: {[(g[0].name, g[2]) for g in offen_c]}",
)
# Die Kehlnut auf der Seite (Manuel, 2026-11-28: „man legt es auf die seite und färt mit nem
# normalen schaftfräser die runde nut da rein“): Leiste 150 × 30 × 60, ein halber Zylinder R 10
# bei x 40 durch, offen nach +y. Die offene Tasche ist der halbe Kreis (157 mm²) auf der Unterkante.
seite = Part.makeBox(150, 30, 60).cut(Part.makeCylinder(10, 60, V(40, 30, 0)))
mantel = [
    f"Face{i + 1}" for i, f in enumerate(seite.Faces) if type(f.Surface).__name__ == "Cylinder"
]
offen_s = ra.durch_gebiete(seite, mantel, (-1.0, 151.0, -1.0, 31.0))
flaeche_s = sum(
    abs(
        sum(
            a[0] * b[1] - b[0] * a[1]
            for a, b in zip(schleife, schleife[1:] + schleife[:1], strict=True)
        )
    )
    / 2.0
    for g in offen_s
    for schleife in g[1]
)
pruefe(
    len(offen_s) == 1 and abs(offen_s[0][0].z) < 1e-6 and abs(flaeche_s - 50.0 * math.pi) < 3.0,
    f"Kehlnut auf der Seite: {[(g[0].name, g[0].z, g[2]) for g in offen_s]}, {flaeche_s:.0f} mm²",
)
ap_c = 22.0
durch = ra.bahn_fuer(
    cjob, cjob.Model.Group, form, ap_c, 1.5, 0.3, WAENDE, schneidenlaenge=26.0, vorschub=902.0,
    eintauchen=270.0,
)  # fmt: skip
k_durch = ps.messen([ps.Bahnlauf(durch.punkte, 902.0, 270.0)], cteil, crohteil, kasten.ZMax, form,
                    1.5, ap_c, raster=0.25)  # fmt: skip
print(ascii(f"C-Ring bis durch: {durch.variante}, {ps.zeile(k_durch)}"))
pruefe(abs(durch.z_min + 11.0) < 1e-6, f"C-Ring bis durch: tiefste Spitze {durch.z_min}")
pruefe(k_durch.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"C-Ring: ins Teil {k_durch.einschnitt:.3f}")
pruefe(k_durch.voll <= ps.BREIT_WEG and k_durch.eilgang_abtrag <= 1e-9, ps.zeile(k_durch))
kontur_c = ko.vorschau(cjob, cjob.Model.Group, form, ap_c, 1.5, 0.3, True, WAENDE)
k_kontur = ps.messen([ps.Bahnlauf(kontur_c.punkte, 902.0, 270.0)], cteil, crohteil, kasten.ZMax,
                     form, 1.5, ap_c, raster=0.25)  # fmt: skip
print(ascii(f"C-Ring Kontur: {ps.zeile(k_kontur)}"))
pruefe(
    k_durch.zeit < k_kontur.zeit, f"bis durch {k_durch.zeit:.2f} gegen Kontur {k_kontur.zeit:.2f}"
)
FreeCAD.closeDocument(cring.Name)

# Ein Flansch: Platte 60 × 60 × 10 mit einer Bohrung Ø 20 durch die Mitte, nur die vier Außenwände
# gewählt. Das Gebiet um das Teil ist keine Tasche der Bohrung (die Mitte seines Kastens läge in
# ihr – raeumen_bahn._tasche_um): Die Bahn räumt außen herum bis auf 0, nicht in der Bohrung.
flansch = Part.makeBox(60, 60, 10).cut(Part.makeCylinder(10, 10, V(30, 30, 0)))
flansch_doc = FreeCAD.newDocument("Flansch")
flansch_teil = flansch_doc.addObject("Part::Feature", "Flansch")
flansch_teil.Shape = flansch
flansch_doc.recompute()
aussen = [
    f"Face{i + 1}"
    for i, f in enumerate(flansch.Faces)
    if type(f.Surface).__name__ == "Plane" and f.BoundBox.ZLength > 1.0
]
fgebiete = ra.durch_gebiete(flansch, aussen, (-5.0, 65.0, -5.0, 65.0))
pruefe(len(fgebiete) == 1, f"Flansch, Gebiete: {[(g[0].name, g[2]) for g in fgebiete]}")
if fgebiete:
    e = fgebiete[0][0]
    mitte_f = ((e.x_von + e.x_bis) / 2, (e.y_von + e.y_bis) / 2)
    pruefe(
        not (0 <= mitte_f[0] <= 60 and 0 <= mitte_f[1] <= 60),
        f"Flansch: Punkt des Gebiets {mitte_f} im Teil",
    )
    ebenen_f = [e]
    netz_f = hf.netze_je_hoehe(flansch, ebenen_f)
    werte_f = rb.Raeumwerte(form, 10.0, 1.5, 0.3, 11.0, 16.0, (-5.0, 65.0, -5.0, 65.0),
                            nur_ueber={e.name: fgebiete[0][1]}, vorschub=902.0)  # fmt: skip
    bahn_f = rb.planen(netz_f, werte_f, ebenen_f, ra.konturen_des_teils(flansch))
    unten = [p for p in bahn_f.punkte if not p.eilgang and p.z < 1.0]
    in_bohrung = [p for p in unten if math.hypot(p.x - 30, p.y - 30) < 10]
    draussen = [p for p in unten if p.x < 0 or p.x > 60 or p.y < 0 or p.y > 60]
    pruefe(
        not in_bohrung and draussen,
        f"Flansch: {len(in_bohrung)} in der Bohrung, {len(draussen)} außen",
    )
    # Oben gleich zum Einfahrpunkt (P-2026-10-24-28): Über allen Schnitten gehen zwei Eilgänge auf
    # einer Höhe nacheinander nie mehr als 1 mm um (bis 0.280.8 erst über den Anfang des Laufs,
    # dann daneben). Unten darf der Rückweg um das Rohteil herumführen (_rueckweg_aussen).
    for name_b, bahn_b in (("Flansch", bahn_f), ("schmale Tasche", bahn_s), ("drei Höhen", bahn_h)):
        oben_b = max(p.z for p in bahn_b.punkte if not p.eilgang) + 0.5
        umwege = [
            (p, q, r)
            for p, q, r in zip(bahn_b.punkte, bahn_b.punkte[1:], bahn_b.punkte[2:], strict=False)
            if q.eilgang
            and r.eilgang
            and p.z > oben_b
            and abs(p.z - q.z) < 1e-9
            and abs(q.z - r.z) < 1e-9
            and math.hypot(q.x - p.x, q.y - p.y) + math.hypot(r.x - q.x, r.y - q.y)
            > math.hypot(r.x - p.x, r.y - p.y) + 1.0
        ]
        pruefe(not umwege, f"{name_b}: {len(umwege)} Eilgang-Umwege oben")
FreeCAD.closeDocument(flansch_doc.Name)

# Eine Tasche, deren Wände überhängen (unten weiter als oben – Manuels tiefe Tasche, 2026-10-25):
# Ihre Öffnung, senkrecht auf den Boden gelegt, ist die Tasche des Räumens von oben. Eine
# Formschräge (oben weiter) bekommt keine: Dort ragt das Teil in die Öffnung.
V = FreeCAD.Vector


def _loft_tasche(unten, oben):
    rechteck = [
        Part.makePolygon([V(40 - a, 40 - a, z), V(40 + a, 40 - a, z), V(40 + a, 40 + a, z),
                          V(40 - a, 40 + a, z), V(40 - a, 40 - a, z)])
        for a, z in ((unten, 20.0), (oben, 51.0))
    ]  # fmt: skip
    return Part.makeBox(80, 80, 50).cut(Part.makeLoft(rechteck, True)).removeSplitter()


for name_u, teil_u, erwartet in (
    ("überhängend", _loft_tasche(26.0, 20.0), 1),
    ("Formschräge", _loft_tasche(20.0, 26.0), 0),
):
    ebenen_u = hf.ebenen_oben(teil_u)
    neue = ra.taschen_unter_oeffnungen(teil_u, ebenen_u, ra.konturen_des_teils(teil_u))
    pruefe(len(neue) == erwartet, f"Tasche unter der Öffnung, {name_u}: {len(neue)}")
    if neue:
        k_u = neue[0]
        bb_u = k_u.draht.BoundBox
        pruefe(
            abs(k_u.z_unten - 20.0) < 1e-6
            and abs(bb_u.XLength - 2 * (26.0 - 6.0 * 30.0 / 31.0)) < 0.05  # die Öffnung auf z 50
            and rb.ist_tasche(k_u, rb.kontur_flaeche(k_u)),
            f"{name_u}: z {k_u.z_unten}, {bb_u.XLength:.2f} breit",
        )

# --- Vorbohren (Manuel, 2026-10-25, Frage 4): wo das Räumen ins Volle eintaucht, ein Loch davor --
# Eine geschlossene Tasche 40 × 30, 15 tief: Ohne Loch taucht das Räumen über eine Helix ein. Mit
# dem Bohrer (Ø des Fräsers + 1) an der Stelle der Helix, bis zur tiefsten Lage: Die Bahn rechnet
# mit dem Loch im Materialstand und taucht dort senkrecht ein – keine Helix mehr ins Volle.
teil_v = Part.makeBox(80, 80, 30).cut(Part.makeBox(40, 30, 15, V(20, 25, 15)))
doc_v = FreeCAD.newDocument("Vorbohren")
objekt_v = doc_v.addObject("Part::Feature", "TeilVorbohren")
objekt_v.Shape = teil_v
doc_v.recompute()
job_v = PathJob.Create("JobVorbohren", [objekt_v])
job_v.Stock.ExtZpos = 0.0
doc_v.recompute()
boden_v = next(e.name for e in hf.ebenen_oben(job_v.Model.Group[0].Shape) if abs(e.z - 15.0) < 1e-6)
stand_v = mst.fuer(job_v)
ohne_v = ra.vorschau_fuer_assistent(
    job_v, form, 5.0, R / 2, 0.3, [boden_v], stand=stand_v, variante="rohteil"
)
stellen_v = ra.vorbohr_stellen(ohne_v)
d_v = 2 * R + 1.0
mit_v = ra.vorschau_fuer_assistent(
    job_v,
    form,
    5.0,
    R / 2,
    0.3,
    [boden_v],
    stand=stand_v,
    variante="rohteil",
    vorbohren={"durchmesser": d_v, "spitzenwinkel": 118.0, "vorschub": 200.0},
)
vb_v = getattr(mit_v, "vorbohren", None)
print(
    ascii(
        f"Vorbohren: {len(stellen_v)} Stellen {stellen_v}, ohne {len(ohne_v.eintauchen)}-mal ins "
        f"Volle, mit {len(mit_v.eintauchen)}-mal, Bohren {vb_v.zeit if vb_v else 0:.2f} min"
    )
)
pruefe(stellen_v and ohne_v.eintauchen, f"Vorbohren: keine Eintauchstelle ({ohne_v.rampen})")
pruefe(
    vb_v is not None and vb_v.stellen == stellen_v and vb_v.zeit > 0 and vb_v.geholfen > 0,
    f"Vorbohren: {vb_v}",
)
pruefe(
    all(abs(z - min(z_ for _x, _y, z_ in stellen_v)) < 1e-6 for _x, _y, z in stellen_v)
    and min(z for _x, _y, z in stellen_v) <= 15.0 + 0.3 + 1e-6,
    f"Vorbohren: Tiefen {stellen_v}",
)
pruefe(not mit_v.eintauchen, f"Vorbohren: noch {len(mit_v.eintauchen)}-mal ins Volle")
# Angelegt: FreeCADs Bohren an den Stellen (Locations), mit der Spitze unter der Tiefe.
bohrer_v = wz.Werkzeug(
    nummer=5, name="HSS", art=wz.BOHRER, durchmesser=d_v, schneiden=2, schneidenlaenge=60.0,
    spitzenwinkel=118.0, schneidstoff=wz.HSS,
)  # fmt: skip
bohrer_v.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.BOHREN, vc=25.0, fz=0.1)]
ue.uebergeben(wz.Bibliothek([werkzeug, bohrer_v]))
tc_v = js.controller_ohne_transaktion(doc_v, job_v, bohrer_v, bohrer_v.schnittwerte[wz.ALLE][0])
ops_v = bh.an_stellen_anlegen(job_v, tc_v, stellen_v, "Vorbohren T5")
doc_v.recompute()
zyklen = [b for o in ops_v for b in o.Path.Commands if b.Name in ("G81", "G83")]
pruefe(
    len(ops_v) == 1
    and len(zyklen) == len(stellen_v)
    and all(abs(b.Parameters["Z"] - (stellen_v[0][2] - bh.spitze(d_v))) < 0.01 for b in zyklen),
    f"Bohren: {len(ops_v)} Operationen, Zyklen {[(b.Name, b.Parameters) for b in zyklen]}",
)

# Ohne feste Variante nimmt das Räumen in dieser Tasche den Morph: eine Helix um die Mitte, dann
# die Spirale nach außen. Vorgebohrt wird in der Mitte der Helix (bis 0.365: an ihrem Anfang auf
# dem Kreis, 5,4 mm daneben), und mit dem Loch bleibt es beim Morph – senkrecht hinein, keine
# Helix, keine Rampe, die ersten Ringe so eng, wie der Eingriff im Loch es verlangt (bis 0.365
# fiel der Morph mit dem Loch weg, und die Helix des Adaptiv-Kerns lief neben der Lochmitte).
ohne_m = ra.vorschau_fuer_assistent(job_v, form, 25.0, 1.5, 0.3, [boden_v], stand=stand_v)
stellen_m = ra.vorbohr_stellen(ohne_m)
mit_m = ra.vorschau_fuer_assistent(
    job_v,
    form,
    25.0,
    1.5,
    0.3,
    [boden_v],
    stand=stand_v,
    vorbohren={"durchmesser": d_v, "spitzenwinkel": 118.0, "vorschub": 200.0},
)
print(
    ascii(
        f"Vorbohren, Morph: ohne {ohne_m.variante} {ohne_m.zeit:.2f} min, {ohne_m.rampen} Rampen, "
        f"Stellen {stellen_m}; mit {mit_m.variante} {mit_m.zeit:.2f} min, {mit_m.rampen} Rampen, "
        f"{len(mit_m.eintauchen)}-mal ins Volle, haelt {mit_m.haelt}, ueberlastet {mit_m.ueberlastet}"
    )
)
pruefe(ohne_m.variante == "morph", f"Tasche 40 x 30 ohne Vorgabe: {ohne_m.variante} statt Morph")
pruefe(
    len(stellen_m) == 1 and math.hypot(stellen_m[0][0] - 40.0, stellen_m[0][1] - 40.0) < 0.75,
    f"Vorbohren, Morph: gebohrt wird in der Mitte der Helix (40/40), nicht bei {stellen_m}",
)
pruefe(
    mit_m.variante == "morph" and not mit_m.eintauchen and mit_m.rampen == 0,
    f"Vorbohren, Morph: {mit_m.variante}, {len(mit_m.eintauchen)}-mal ins Volle, {mit_m.rampen} Rampen",
)
# Die Last hält: Die ersten, engen Ringe um das Loch fahren mit gesenktem Vorschub (im Loch
# umschlingt der Fräser das Material fast ganz) – darum ist es mit Loch nicht schneller.
pruefe(
    mit_m.haelt and mit_m.gebremst > 0,
    f"Vorbohren, Morph: hält {mit_m.haelt}, gebremst {mit_m.gebremst} ({mit_m.ueberlastet})",
)
pruefe(
    mit_m.zeit < ohne_m.zeit + 0.25,
    f"Vorbohren, Morph: mit Loch {mit_m.zeit:.2f} min, ohne {ohne_m.zeit:.2f}",
)


# Im Quader nachgefahren, mit dem Loch darin: nichts ins Teil, nichts im Eilgang weggenommen, und
# nach dem Loch kein Satz mit dem Fräser in voller Breite im Material.
def loch_m(q_):
    for x_, y_, z_ in stellen_m:
        q_.fahre_stuecke([(x_, y_, 35.0)], [(x_, y_, z_)], d_v / 2.0)


k_m = ps.messen(
    [ps.Bahnlauf(mit_m.punkte, VF, VF * 0.3)],
    teil_v,
    (0.0, 80.0, 0.0, 80.0),
    30.0,
    form,
    1.5,
    25.0,
    ebenen_z=[15.0],
    aufmass=0.3,
    start=loch_m,
)
print(ascii(f"Vorbohren, Morph im Pruefstand: {ps.zeile(k_m)}"))
# (Der Rest zählt hier nicht: Die Tasche hat scharfe Ecken, in die kein Fräser kommt.)
pruefe(
    k_m.einschnitt >= -0.05 and k_m.eilgang_abtrag <= 1.0 and k_m.schnell_abtrag <= 1.0,
    f"Vorbohren, Morph: Einschnitt {k_m.einschnitt:.2f}, im Eilgang {k_m.eilgang_abtrag:.0f} mm³, "
    f"im Schnellvorschub {k_m.schnell_abtrag:.0f} mm³",
)
pruefe(
    k_m.eintauchungen == 0 and k_m.rampen == 0 and k_m.kehren == 0,
    f"Vorbohren, Morph: {k_m.eintauchungen} Eintauchungen, {k_m.rampen} Rampen im Material",
)
pruefe(k_m.voll <= 1.0, f"Vorbohren, Morph: {k_m.voll:.1f} mm in voller Breite")
# Ein fremdes Loch, das kleiner ist als der Fräser (Ø 11,4 unter dem Ø 12): nicht „vorgebohrt“ –
# kein senkrechtes Eintauchen in den Ring von 0,3 mm, es bleibt bei Helix oder Rampe. Bis 0.366.0
# tauchte der Fräser dort 17 mm senkrecht ein, ohne dass es gemeldet wurde (die Schwelle für den
# Saum am Lochrand wuchs mit ae; Gegenprüfung, nachgestellt am 2026-11-13).
stand_klein = ra.loecher_im_stand(stand_v, [(40.0, 40.0, 15.0)], 11.4, 30.0)
klein_m = ra.vorschau_fuer_assistent(job_v, form, 25.0, 2.0, 0.3, [boden_v], stand=stand_klein)
senkrecht = [
    (round(p.x, 1), round(p.y, 1), round(p.z, 1))
    for p in klein_m.punkte
    if p.eintauchen and not p.eilgang and p.z < 29.0 and math.hypot(p.x - 40.0, p.y - 40.0) < 1.0
]
pruefe(
    not senkrecht and (klein_m.rampen >= 1 or klein_m.eintauchen),
    f"Loch Ø 11,4 unter dem Ø 12: {klein_m.variante}, senkrecht {senkrecht}, "
    f"{klein_m.rampen} Rampen, ins Volle {klein_m.eintauchen}",
)

# --- (k) Die spitze Ecke einer Tasche: der genaue Ring an der Wand ------------------------------
# Wie „Räumen T3“ an Manuels Testteil (dreieckige Tasche, Ø 6, ae 0,6): Der Ring aus dem Raster
# schneidet die spitze Ecke ab und bleibt 0,84 mm vor der Wand; der genaue Ring (inselringe) lag
# in der Ecke 2,7 mm weiter und fiel in _genau durch. Jetzt gilt er, nachgerechnet – und ein
# Hindernis in der Ecke, das nicht zur Kontur gehört (ein Brett darüber, ein Stift), lässt den aus
# dem Raster gelten, ohne Einschnitt.
form_k = ff.scheibe(3.0)
ecken_k = [(10.0, 10.0), (45.0, 10.0)]
ecken_k.append((10.0 + 30.0 * math.cos(math.radians(40)), 10.0 + 30.0 * math.sin(math.radians(40))))
halb_k = (math.cos(math.radians(20)), math.sin(math.radians(20)))  # die Halbierende der Ecke 40°
prisma_k = Part.Face(Part.makePolygon([V(x, y, 15) for x, y in ecken_k + ecken_k[:1]]))
prisma_k = prisma_k.extrude(V(0, 0, 5))
rohteil_k = (-1.0, 61.0, -1.0, 51.0)


def tasche_k(hindernis=None):
    teil = Part.makeBox(60, 50, 20).cut(prisma_k)
    if hindernis == "brett":
        # 7 mm von der Spitze, z 17 … 20: Der genaue Ring reichte mit dem Aufmaß bis 6,35 mm.
        q = (10.0 + 7.0 * halb_k[0], 10.0 + 7.0 * halb_k[1])
        n = (-halb_k[1] * 10.0, halb_k[0] * 10.0)
        brett = [(10.0 - 3.0 * halb_k[0], 10.0 - 3.0 * halb_k[1])]
        brett += [(q[0] + n[0], q[1] + n[1]), (q[0] - n[0], q[1] - n[1])]
        brett = Part.Face(Part.makePolygon([V(x, y, 17) for x, y in brett + brett[:1]]))
        teil = teil.fuse(brett.extrude(V(0, 0, 3)).common(prisma_k))
    elif hindernis == "stift":
        m = (10.0 + 8.6 * halb_k[0], 10.0 + 8.6 * halb_k[1])
        teil = teil.fuse(Part.makeBox(1, 1, 5, V(m[0] - 0.5, m[1] - 0.5, 15)))
    return teil.removeSplitter()


def raeumen_k(teil):
    werte = rb.Raeumwerte(
        form_k, 12.0, 0.6, 0.3, 20.0, 25.0, rohteil_k, variante="inseln", vorschub=VF,
        eintauchen=VF * 0.3,
    )  # fmt: skip
    ebenen = [e for e in hf.ebenen_oben(teil) if abs(e.z - 15.0) < 1e-6]
    netz = hf.netz_ohne(teil, [e.name for e in ebenen])
    return rb.planen(netz, werte, ebenen, ra.konturen_des_teils(teil))


def soll_k(abstand):
    """Das Dreieck um `abstand` nach innen versetzt, alle 0,1 mm."""
    p = [np.array(e) for e in ecken_k]
    s = [np.linalg.norm(p[(i + 1) % 3] - p[(i + 2) % 3]) for i in range(3)]
    mitte = sum(si * pi for si, pi in zip(s, p, strict=True)) / sum(s)
    h = sum(s) / 2.0
    rho = math.sqrt(h * (h - s[0]) * (h - s[1]) * (h - s[2])) / h
    innen = [mitte + (pi - mitte) * (rho - abstand) / rho for pi in p]
    aus = []
    for i in range(3):
        a, b = innen[i], innen[(i + 1) % 3]
        n = int(math.ceil(np.linalg.norm(b - a) / 0.1))
        aus += [a + (b - a) * k / n for k in range(n)]
    return np.array(aus)


def auf_dem_boden_k(bahn):
    """(x, y) der Vorschubsätze auf dem Boden (z 15), alle 0,1 mm."""
    aus = []
    for a, b in zip(bahn.punkte, bahn.punkte[1:], strict=False):
        if b.eilgang or abs(a.z - 15.0) > 1e-6 or abs(b.z - 15.0) > 1e-6:
            continue
        for von, nach in ps._stuecke(a, b):
            n = max(1, int(math.ceil(math.dist(von[:2], nach[:2]) / 0.1)))
            aus += [(von[0] + (nach[0] - von[0]) * k / n, von[1] + (nach[1] - von[1]) * k / n)
                    for k in range(1, n + 1)]  # fmt: skip
    return np.array(aus)


def wand_k(xy):
    """Je Stelle der Abstand der Mitte zur nächsten Wand der Tasche."""
    p = [np.array(e) for e in ecken_k]
    d = np.full(len(xy), np.inf)
    for i in range(3):
        a, b = p[i], p[(i + 1) % 3]
        t = np.clip((xy - a) @ (b - a) / ((b - a) @ (b - a)), 0.0, 1.0)
        d = np.minimum(d, np.linalg.norm(xy - (a + t[:, None] * (b - a)), axis=1))
    return d


def luecke_k(bahn):
    """So weit liegt der Sollring (R + Aufmaß vor den Wänden) höchstens neben der Bahn."""
    xy = auf_dem_boden_k(bahn)
    return max(float(np.hypot(*(xy - q).T).min()) for q in soll_k(3.3)), xy


teil_k = tasche_k()
bahn_k = raeumen_k(teil_k)
luecke, xy_k = luecke_k(bahn_k)
naechste_k = float(wand_k(xy_k).min()) - 3.0
pruefe(
    luecke <= 0.05 and 0.3 - 0.005 <= naechste_k <= 0.3 + 0.005,
    f"spitze Ecke: Sollring bis {luecke:.3f} mm neben der Bahn, Fräser bis {naechste_k:.3f} mm "
    "an der Wand (Aufmaß 0,3)",
)
k_k = ps.messen(
    [ps.Bahnlauf(bahn_k.punkte, VF, VF * 0.3)], teil_k, rohteil_k, 20.0, form_k, 0.6, 12.0,
    ebenen_z=[15.0], aufmass=0.3,
)  # fmt: skip
pruefe(
    k_k.einschnitt >= -0.01
    and k_k.eilgang_abtrag <= 0.5
    and bahn_k.rampen <= 1
    and k_k.voll <= ps.BREIT_WEG,
    f"spitze Ecke: Einschnitt {k_k.einschnitt:.3f}, im Eilgang {k_k.eilgang_abtrag:.1f} mm³, "
    f"{bahn_k.rampen} Rampen, voll {k_k.voll:.1f} mm",
)
rb.GENAU_ECKE = False
try:
    luecke_aus, _xy = luecke_k(raeumen_k(teil_k))
finally:
    rb.GENAU_ECKE = True
pruefe(luecke_aus > 1.0, f"spitze Ecke ohne GENAU_ECKE: Sollring bis {luecke_aus:.2f} mm daneben")
for hindernis in ("brett", "stift"):
    teil_h = tasche_k(hindernis)
    bahn_h = raeumen_k(teil_h)
    luecke_h, _xy = luecke_k(bahn_h)
    k_h = ps.messen(
        [ps.Bahnlauf(bahn_h.punkte, VF, VF * 0.3)], teil_h, rohteil_k, 20.0, form_k, 0.6, 12.0,
        ebenen_z=[15.0], aufmass=0.3,
    )  # fmt: skip
    pruefe(
        luecke_h > 1.0 and k_h.einschnitt >= -0.01,
        f"spitze Ecke mit {hindernis}: Sollring bis {luecke_h:.2f} mm daneben (der Ring aus dem "
        f"Raster gilt), Einschnitt {k_h.einschnitt:.3f}",
    )


# Eine Nut, kaum breiter als der Fräser mit Aufmaß (2 R + 2 · Aufmaß + 0,1): Das Raster lässt sie
# stehen; der erste Umbau fuhr den genauen Ring hinein und schnitt dort 8,8 mm in voller Breite,
# Eingriff 10 ae (Gegenfall des Zweiflers, 13.11.). Hier gilt der Ring aus dem Raster wie in
# 0.368.0 – kein Vollschnitt, der Eingriff wie ohne GENAU_ECKE (5,8 ae).
def nut_k(breite, laenge=12.0):
    ende = 38 + laenge
    umriss = [(8, 8), (38, 8), (38, 18 - breite / 2), (ende, 18 - breite / 2),
              (ende, 18 + breite / 2), (38, 18 + breite / 2), (38, 28), (8, 28)]  # fmt: skip
    rand = Part.Face(Part.makePolygon([V(x, y, 15) for x, y in umriss + umriss[:1]]))
    return Part.makeBox(60, 50, 20).cut(rand.extrude(V(0, 0, 6))).removeSplitter()


def messen_k(teil):
    bahn = raeumen_k(teil)
    k = ps.messen(
        [ps.Bahnlauf(bahn.punkte, VF, VF * 0.3)], teil, rohteil_k, 20.0, form_k, 0.6, 12.0,
        ebenen_z=[15.0], aufmass=0.3,
    )  # fmt: skip
    return k


teil_n = nut_k(2 * 3.0 + 2 * 0.3 + 0.1)
k_n = messen_k(teil_n)
rb.GENAU_ECKE = False
try:
    k_n_aus = messen_k(teil_n)
finally:
    rb.GENAU_ECKE = True
pruefe(
    k_n.voll <= ps.BREIT_WEG
    and k_n.eingriff_max <= k_n_aus.eingriff_max + 0.05
    and k_n.einschnitt >= -0.01,
    f"Nut 6,7: voll {k_n.voll:.1f} mm, Eingriff {k_n.eingriff_max:.2f} ae (ohne GENAU_ECKE "
    f"{k_n_aus.eingriff_max:.2f}), Einschnitt {k_n.einschnitt:.3f}",
)
# Eine kurze Nut (6,9 breit, 3,5 lang): Ihr Ende sind zwei Knicke dicht beieinander – keine Ecke
# der Tasche. Bis zur zweiten Nacharbeit gab sie den genauen Ring frei (2,6 mm in voller Breite,
# Eingriff 10,3 statt 5,8 ae; drei solche Nuten 7,75 mm – Zweifler, zweite Runde).
teil_kn = nut_k(6.9, 3.5)
k_kn = messen_k(teil_kn)
rb.GENAU_ECKE = False
try:
    k_kn_aus = messen_k(teil_kn)
finally:
    rb.GENAU_ECKE = True
pruefe(
    k_kn.voll <= k_kn_aus.voll + 0.05 and k_kn.eingriff_max <= k_kn_aus.eingriff_max + 0.05,
    f"kurze Nut 6,9 × 3,5: voll {k_kn.voll:.2f} mm (ohne {k_kn_aus.voll:.2f}), Eingriff "
    f"{k_kn.eingriff_max:.2f} ae (ohne {k_kn_aus.eingriff_max:.2f})",
)
print(ascii(f"kurze Nut: voll {k_kn.voll:.2f}, Eingriff {k_kn.eingriff_max:.2f} "
            f"(ohne {k_kn_aus.eingriff_max:.2f})"))  # fmt: skip
print(ascii(f"spitze Ecke: Luecke {luecke:.3f} (ohne {luecke_aus:.2f}), Wand {naechste_k:.3f}, "
            f"voll {k_k.voll:.1f}; Nut 6,7: voll {k_n.voll:.1f}, Eingriff {k_n.eingriff_max:.2f} "
            f"(ohne {k_n_aus.eingriff_max:.2f})"))  # fmt: skip

# Die Stücke der Lastmessung (_sehnen_geteilt, seit P-2026-12-12-03 für alle Sehnen auf einmal in
# numpy): Bit für Bit dieselben Zahlen wie die Schleife je Stück davor – an Zufallssehnen mit
# krummen Zahlen, an Sehnen der Länge 0, mit großen Koordinaten und ganzen Zahlen.
zufall_s = np.random.default_rng(1203)
a_s = [tuple(float(v) for v in zufall_s.uniform(-300.0, 300.0, 3)) for _ in range(3000)]
b_s = [
    tuple(a[i] + float(d) for i, d in enumerate(zufall_s.uniform(-9.0, 9.0, 3) * (k % 7 != 0)))
    for k, a in enumerate(a_s)
]
a_s += [(0, 0, 5), (1e6 + 0.1, -1e6 - 0.3, 2.0), (-0.0, 0.1, 0.2), (3.0, 4.0, 5.0)]
b_s += [(10, 0, 5), (1e6 + 7.3, -1e6 + 4.1, -1.0), (0.3, 0.1 + 0.2, 0.2), (3.0, 4.0, 5.0)]
n_s = [
    max(1, int(math.ceil(math.dist(a[:2], b[:2]) / rb.LAST_SEHNE)))
    for a, b in zip(a_s, b_s, strict=True)
]
von_alt, nach_alt = [], []
for a, b, n in zip(a_s, b_s, n_s, strict=True):
    for k in range(n):
        von_alt.append(tuple(a[i] + (b[i] - a[i]) * k / n for i in range(3)))
        nach_alt.append(tuple(a[i] + (b[i] - a[i]) * (k + 1) / n for i in range(3)))
von_neu, nach_neu = rb._sehnen_geteilt(a_s, b_s, n_s)
pruefe(
    len(von_neu) == len(von_alt) > 10000 and max(n_s) >= 5 and min(n_s) == 1,
    f"Stuecke der Last: {len(von_neu)} statt {len(von_alt)} Stuecke",
)
gleich_s = all(
    np.array(neu).tobytes() == np.array(alt, dtype=float).tobytes()
    for neu, alt in ((von_neu, von_alt), (nach_neu, nach_alt))
)
pruefe(gleich_s, "Stuecke der Last: numpy rechnet nicht Bit fuer Bit wie die Schleife")
pruefe(
    isinstance(von_neu, list) and isinstance(von_neu[0], tuple) and type(von_neu[0][0]) is float,
    "Stuecke der Last: nicht mehr Listen von (x, y, z)",
)
pruefe(rb._sehnen_geteilt([], [], []) == ([], []), "Stuecke der Last: leer gibt etwas")

# Nahe den Stellen, an denen die Last zu gross war (_Naehe): dieselbe Antwort wie jeder Punkt gegen
# jede Stelle - auf dem Raster (viele Abstaende genau gleich der Grenze) und daneben, auch leer.
z_n = np.random.default_rng(7)
for fall_n in range(120):
    grenze_n = (0.5, 3.0, 15.0)[fall_n % 3]
    stellen_n = z_n.uniform(-60, 60, (int(z_n.integers(1, 900)), 2))
    weg_n = np.cumsum(z_n.normal(size=(int(z_n.integers(0, 400)), 2)), axis=0) * 2.0
    if fall_n % 2:
        stellen_n, weg_n = np.round(stellen_n * 2) / 2, np.round(weg_n * 2) / 2
    alle_n = np.hypot(
        weg_n[:, 0, None] - stellen_n[None, :, 0], weg_n[:, 1, None] - stellen_n[None, :, 1]
    )
    pruefe(
        np.array_equal(
            rb._Naehe(stellen_n, grenze_n)(weg_n[:, 0], weg_n[:, 1]),
            (alle_n <= grenze_n).any(axis=1),
        ),
        f"_Naehe, Fall {fall_n}: andere Antwort als jeder gegen jeden",
    )

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
