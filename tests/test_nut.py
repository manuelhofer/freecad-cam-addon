# Prüft „Nut“ (W-006 4.1 Punkt 6): Platte 100 × 60 × 20 mit zwei Langlöchern – A 20 breit, 10
# tief, Halbkreise um (25, 20) und (55, 20); B 14 breit, durchgehend, um (25, 45) und (75, 45).
# Mit dem Standardfräser Ø 12 (ae 1,5, ap 25): A in Bögen (Radius 10 − 6 − 0,3, P-2026-10-02-53:
# nach der Helix Halbkreise von Wand zu Wand, quer zurück im Schnellvorschub; der Schritt nach
# der Last, P-2026-10-02-56: im Mittel ae, kurz bis 1,7 ae), B in voller Breite: je Lage (höchstens
# 6 tief) am Ende die Helix um 0,7 hinab, dann geradeaus (Manuel, 2026-10-16: „fahr doch einfach
# nen kreis“), der Vorschub für den dicken Span gesenkt; mit Ø 13 ist für die Helix kein Platz –
# dann die Zickzack-Rampe (je Fahrt höchstens 3 tiefer). Beide zuletzt rundum an der Wand. Im Quader: die Nuten
# leer bis zum Grund (B 0,5 tiefer), daneben nichts angeschnitten; die Bögen im Gleichlauf (G3).
# Ein Fräser Ø 25 passt nicht, ein Ø 6 ist für A zu klein (ein Kern bliebe). Dann die Operation
# im Job: „Nut T1“, Endtiefe −0,5 (B durch), Art „nut“.
import math
import os
import pathlib
import sys
import tempfile

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import numpy as np
import Part
from Path.Tool.camassets import user_asset_store

from camaddon import bahn as bn
from camaddon import fraeserform as ff
from camaddon import job_schnittwerte as js
from camaddon import materialstand as mst
from camaddon import nut as nu
from camaddon import nut_bahn as nb
from camaddon import pruefstand as ps
from camaddon import restmaterial as rm
from camaddon import sprache
from camaddon import uebergabe_werkzeuge as ue
from camaddon import werkzeuge as wz

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


V = FreeCAD.Vector
sprache.setze_sprache("de")


def langloch(a, b, r, z0, hoehe):
    """Ein Langloch als Körper: Quader zwischen den Mittelpunkten und zwei Zylinder."""
    laenge = b[0] - a[0]
    koerper = Part.makeBox(laenge, 2 * r, hoehe, V(a[0], a[1] - r, z0))
    koerper = koerper.fuse(Part.makeCylinder(r, hoehe, V(a[0], a[1], z0)))
    return koerper.fuse(Part.makeCylinder(r, hoehe, V(b[0], b[1], z0)))


platte = Part.makeBox(100, 60, 20)
teil = platte.cut(langloch((25, 20), (55, 20), 10, 10, 11))
teil = teil.cut(langloch((25, 45), (75, 45), 7, -1, 22)).removeSplitter()

boden_a = next(
    f"Face{i + 1}"
    for i, f in enumerate(teil.Faces)
    if abs(f.BoundBox.ZMax - 10) < 1e-6 and abs(f.BoundBox.ZMin - 10) < 1e-6
)
wand_b = next(
    f"Face{i + 1}"
    for i, f in enumerate(teil.Faces)
    if isinstance(f.Surface, Part.Plane)
    and abs(f.BoundBox.YMin - 52) < 1e-6
    and abs(f.BoundBox.YMax - 52) < 1e-6
)
oberseite = next(
    f"Face{i + 1}" for i, f in enumerate(teil.Faces) if abs(f.BoundBox.ZMin - 20) < 1e-6
)

# --- Erkennung ----------------------------------------------------------------------------------
nuten_a = nb.nuten(teil, [boden_a])
pruefe(len(nuten_a) == 1, f"A: {len(nuten_a)} Nuten")
nut_a = nuten_a[0]
pruefe(
    {nut_a.a, nut_a.b} == {(25.0, 20.0), (55.0, 20.0)} and abs(nut_a.radius - 10) < 1e-9,
    f"A: {nut_a.a} {nut_a.b} r {nut_a.radius}",
)
pruefe((nut_a.z_oben, nut_a.z_unten, nut_a.durch) == (20.0, 10.0, False), f"A: {nut_a}")
nuten_b = nb.nuten(teil, [wand_b])
pruefe(len(nuten_b) == 1 and nuten_b[0].durch, f"B: {nuten_b}")
nut_b = nuten_b[0]
pruefe(abs(nut_b.radius - 7) < 1e-9 and nut_b.z_unten == 0.0, f"B: {nut_b}")
pruefe(not nb.ist_nut(teil, oberseite), "Oberseite als Nut erkannt")
pruefe(nb.ist_grund(teil, boden_a) and not nb.ist_grund(teil, wand_b), "Grund falsch")
beide = nb.nuten(teil, [boden_a, wand_b, boden_a])
pruefe(len(beide) == 2, f"beide: {len(beide)}")
# Eine Wand meint die ganze Nut (Assistent: Nut und Kontur treten so gegeneinander an).
ganz = nb.ganze_nuten(teil, [wand_b, oberseite, boden_a])
pruefe(
    ganz == [*nut_b.waende, oberseite, boden_a] and len(nut_b.waende) >= 4,
    f"ganze Nut: {ganz}",
)

# --- Die Bahn mit dem Standardfräser -------------------------------------------------------------
t1 = wz.standardwerkzeug()
form = ff.von_werkzeug(t1)
R = 6.0
pruefe(nb.verfahren(nut_a, R, 0.3) == "boegen", "A nicht in Bögen")
pruefe(nb.verfahren(nut_b, R, 0.3) == "vollnut", "B nicht Vollnut")
pruefe(nb.verfahren(nut_a, 12.5) == "zu_schmal", "Ø 25 passt in A?")
pruefe(nb.verfahren(nut_a, 3.0, 0.3) == "zu_breit", "Ø 6 in A kein Kern?")


def werte(**weiter):
    grund = {
        "fraeser_radius": R,
        "zustellung": 25.0,
        "zeilenabstand": 1.5,
        "oben": 20.0,
        "sicher": 25.0,
        "aufmass": 0.3,
        "schneidenlaenge": 26.0,
        "eintauchwinkel": 3.0,
        "vorschub": 902.0,
        "eintauchen": 300.0,
        "schlichten": True,  # die Wand im selben Durchgang auf Maß (seit P-2026-10-17-41 aus vorbelegt)
    }
    grund.update(weiter)
    return nb.Nutwerte(**grund)


bahn = nb.planen(werte(), [nut_a, nut_b])
pruefe((bahn.nuten, bahn.vollnut) == (2, 1), f"{bahn.nuten} Nuten, {bahn.vollnut} Vollnut")
pruefe(abs(bahn.z_min + 0.5) < 1e-9, f"z_min {bahn.z_min}")
pruefe(bahn.lagen == 2, f"Lagen {bahn.lagen}")
# A: 30 lang, r_l 3,7 – ae ist die Last (Spezifikation Strategien 12.1 (a)): je Bogen im Mittel
# so viel Material je mm Weg wie auf gerader Bahn mit ae 1,5, der Schritt π r_l ae / (2 (r_l + R)
# − ae) = 0,97 (bis P-2026-10-02-55 der schonende 0,65); bis in den Halbkreis um B 31 Bögen.
r_l = 10 - R - 0.3
schritt = nb._bogenschritt(r_l, R, 1.5)
boegen_a = math.ceil(30.0 / schritt - 1e-9)
pruefe(0.95 < schritt < 1.0 and bahn.boegen == boegen_a == 31, f"Bögen {bahn.boegen}, {schritt}")
print(ascii(f"Zeit {bahn.zeit:.2f} min, {bahn.laenge:.0f} mm, {bahn.boegen} Bögen"))
# Quer zurück über die freie Seite im Schnellvorschub: dort trägt der Prüfstand nichts ab, und
# nirgends geht es ins Teil.
nur_a = nb.planen(werte(), [nut_a])
k_a = ps.messen([ps.Bahnlauf(nur_a.punkte, 902.0, 300.0)], teil, (0, 100, 0, 60), 20.0, form,
                1.5, 25.0, ebenen_z=[10.0], aufmass=0.3)  # fmt: skip
schnell = [p for p in nur_a.punkte if p.anteil > 1.0]
pruefe(len(schnell) == boegen_a - 1, f"quer im Schnellvorschub: {len(schnell)} Sätze")
pruefe(k_a.schnell_abtrag <= 1e-9, f"im Schnellvorschub abgetragen: {k_a.schnell_abtrag:.2f} mm³")
pruefe(k_a.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"A ins Teil: {k_a.einschnitt:.3f}")
print(ascii(f"A: {nur_a.zeit:.2f} min | {ps.zeile(k_a)}"))
# Die Last auf den Bögen, im feinen Raster (der Schritt ist kaum größer als eine Zelle von 0,5):
# in der Mitte jedes Bogens höchstens LAST_KURZ · ae, über LAST_DAUERND · ae nie länger als eine
# Fräserbreite am Stück. Die Helix und der Kreis unten formen das Rohteil – sie zählen nicht
# (ihr Keil ist breit und flach).
erster = next(
    i
    for i, p in enumerate(nur_a.punkte)
    if i and p.bogen is None and not p.eilgang and not p.eintauchen and abs(p.z - 10) < 1e-9
)
k_last = ps.messen([ps.Bahnlauf(nur_a.punkte[erster - 1 :], 902.0, 300.0)], teil,
                   (0, 100, 0, 60), 20.0, form, 1.5, 25.0, ebenen_z=[10.0], aufmass=0.3,
                   vorher=[ps.Bahnlauf(nur_a.punkte[:erster], 902.0, 300.0)], raster=0.1)  # fmt: skip
pruefe(
    1.25 < k_last.eingriff_max <= bn.LAST_KURZ and k_last.last_lang <= 2 * R,
    f"A Last: {ps.zeile(k_last)}",
)
print(ascii(f"A Bögen: {ps.zeile(k_last)}"))

# Die Mitte des Fräsers bleibt in der Nut: höchstens r − R neben der Mittellinie.
punkte = bahn.punkte


def neben(p, nut):
    ax, ay = nut.a
    bx, by = nut.b
    t = ((p.x - ax) * (bx - ax) + (p.y - ay) * (by - ay)) / nut.laenge**2
    t = min(max(t, 0.0), 1.0)
    return math.hypot(p.x - ax - t * (bx - ax), p.y - ay - t * (by - ay))


for p in punkte:
    if p.eilgang or p.z > 19.999:
        continue
    nut = nut_a if p.y < 32 else nut_b
    pruefe(neben(p, nut) <= nut.radius - R + 1e-6, f"außerhalb der Nut: {p}")
# Gleichlauf: alle Bögen gegen den Uhrzeigersinn; Gegenlauf alle im Uhrzeigersinn.
boegen = [p.bogen[2] for p in punkte if p.bogen is not None]
pruefe(boegen and not any(boegen), "Bögen im Uhrzeigersinn bei Gleichlauf")
gegen = nb.planen(werte(gleichlauf=False), [nut_a])
pruefe(all(p.bogen[2] for p in gegen.punkte if p.bogen is not None), "Gegenlauf nicht G2")

# Von Bogen zu Bogen: quer über die freie Seite zurück (2 r_l, links nach rechts der Fahrt in
# +x) und an der rechten Wand um den Schritt vor in den nächsten Bogen.
quer = [
    (a, b)
    for a, b in zip(punkte, punkte[1:], strict=False)
    if b.anteil > 1.0 and abs(a.x - b.x) < 1e-6 and abs(a.y - b.y - 2 * r_l) < 1e-6
]
vor = [
    (a, b)
    for a, b in zip(punkte, punkte[1:], strict=False)
    if not b.eilgang
    and b.bogen is None
    and b.anteil == 1.0
    and abs(a.z - 10) < 1e-9
    and abs(a.y - (20 - r_l)) < 1e-9
    and abs(b.y - (20 - r_l)) < 1e-9
    and 0 < b.x - a.x < schritt + 1e-6
]
pruefe(len(quer) == boegen_a - 1, f"quer zurück: {len(quer)}")
pruefe(len(vor) == boegen_a, f"an der Wand vor: {len(vor)}")
# Kein voller Kreis außer unten an der Helix um A: Die Bögen mit r_l überstreichen um jede andere
# Mitte höchstens 180° (das Schlichten fährt mit r − R = 4).
um = {}
for a, b in zip(punkte, punkte[1:], strict=False):
    if (
        b.bogen is not None
        and abs(a.z - b.z) < 1e-9
        and a.y < 32
        and abs(math.hypot(b.x - b.bogen[0], b.y - b.bogen[1]) - r_l) < 1e-6
    ):
        schluessel = (round(b.bogen[0], 6), round(b.bogen[1], 6))
        um[schluessel] = um.get(schluessel, 0.0) + bn.winkel(a, b)
voll = [m for m, w in um.items() if w > math.pi + 1e-6]
pruefe(voll == [(25.0, 20.0)] and len(um) == boegen_a + 1, f"volle Kreise um {voll}, {len(um)}")

# Vollnut B: 4 Lagen (20,5 tief, je höchstens min(ap, D/2) = 6), je Lage die Helix um 0,7 an
# einem Ende, dann eben geradeaus bis vor das andere; Vorschub für den dicken Span. Keine Rampe.
anteil_voll = 2 * math.sqrt(0.125 * 0.875)
pruefe(nb.mit_helix(nut_b, R, 0.3) and not nb.mit_helix(nut_b, 6.5, 0.3), "Platz für die Helix")
gerade = [
    (a, b)
    for a, b in zip(punkte, punkte[1:], strict=False)
    if not b.eilgang
    and b.bogen is None
    and abs(a.y - 45) < 1e-9
    and abs(b.y - 45) < 1e-9
    and abs(b.x - a.x) > 45
]
pruefe(
    len(gerade) == 4 and all(abs(a.z - b.z) < 1e-9 for a, b in gerade),
    f"Lagen geradeaus: {[(round(a.z, 2), round(b.z, 2)) for a, b in gerade]}",
)
tiefen = [20.0] + [b.z for _a, b in gerade]
pruefe(
    all(0 < x - y <= 6 + 1e-9 for x, y in zip(tiefen, tiefen[1:], strict=False)),
    f"Lagen zu tief: {tiefen}",
)
pruefe(abs(tiefen[-1] + 0.5) < 1e-9, f"nicht bis −0,5: {tiefen}")
pruefe(all(abs(b.anteil - anteil_voll) < 1e-9 for _a, b in gerade), "Anteil geradeaus")
helix_b = [
    b
    for a, b in zip(punkte, punkte[1:], strict=False)
    if b.bogen is not None and abs(b.bogen[1] - 45) < 1e-9 and b.z < a.z - 1e-9
]
pruefe(
    helix_b
    and {(round(b.bogen[0], 6), round(b.bogen[1], 6)) for b in helix_b}
    == {(25.0, 45.0), (75.0, 45.0)}
    and all(abs(math.hypot(b.x - b.bogen[0], b.y - b.bogen[1]) - 0.7) < 1e-6 for b in helix_b),
    "Helix der Vollnut nicht um die Enden mit 0,7",
)
rampe_b = [
    (a, b)
    for a, b in zip(punkte, punkte[1:], strict=False)
    if not b.eilgang and b.bogen is None and abs(b.y - 45) < 1e-9 and b.z < a.z - 1e-9
    and abs(b.x - a.x) > 1
]  # fmt: skip
pruefe(not rampe_b, f"Rampe in B: {len(rampe_b)}")

# Vollnut ohne Platz für die Helix (Ø 13 in der Nut 13,6 mit 0,3 Aufmaß): die Rampe längs der
# Mittellinie. Ist die Nut lang genug, dass sie in einer Fahrt eine ganze Zustellung tief kommt
# (B: 50 mm bei 3° sind 2,6 mm; ap 2), je Lage hinab und eben zurück – kein Zickzack; mit ap 6
# (2,6 < 6) wie bisher hin und her, je Fahrt höchstens 3 tiefer.


def rampen_fahrten(punkte_, umkehr):
    """Die Fahrten längs B, die hinabführen: [(z von, z bis)]; `umkehr`: nur die, deren
    Richtung gegen die Rampenfahrt davor läuft (Zickzack – die ebene Fahrt zurück zählt nicht)."""
    fahrten, vorige = [], None  # `vorige`: die Richtung der Rampenfahrt davor
    for a, b in zip(punkte_, punkte_[1:], strict=False):
        if b.eilgang or b.bogen is not None or abs(b.y - 45) > 1e-9 or abs(b.x - a.x) < 1:
            continue
        if b.z >= a.z - 1e-9:
            continue  # eben: keine Rampe
        richtung = 1.0 if b.x > a.x else -1.0
        if not umkehr or (vorige is not None and vorige != richtung):
            fahrten.append((round(a.z, 3), round(b.z, 3)))
        vorige = richtung
    return fahrten


for ap_v, zickzack in ((2.0, False), (6.0, True)):
    bahn_v = nb.planen(werte(fraeser_radius=6.5, zustellung=ap_v), [nut_b])
    hinab = rampen_fahrten(bahn_v.punkte, False)
    kehrt = rampen_fahrten(bahn_v.punkte, True)
    pruefe(hinab, f"Vollnut ap {ap_v}: keine Rampe")
    pruefe(
        all(x - y <= (ap_v if not zickzack else ap_v / 2) + 1e-9 for x, y in hinab),
        f"Vollnut ap {ap_v}: zu steil {hinab[:4]}",
    )
    pruefe(
        bool(kehrt) == zickzack,
        f"Vollnut ap {ap_v}: {len(kehrt)} Fahrten kehren beim Hinabfahren um",
    )
    print(ascii(f"Vollnut ohne Helix, ap {ap_v}: {bahn_v.zeit:.2f} min, {len(hinab)} Rampenfahrten, "
                f"{len(kehrt)} Umkehren"))  # fmt: skip

# Ohne Platz für die Helix (Ø 13: 0,2 zwischen Fräser und Wand): die Zickzack-Rampe, je Fahrt
# höchstens 3,25 tiefer (min(ap, D/2) / 2).
eng = nb.planen(werte(fraeser_radius=6.5), [nut_b]).punkte
rampe = [
    (a, b)
    for a, b in zip(eng, eng[1:], strict=False)
    if not b.eilgang
    and b.bogen is None
    and abs(a.y - 45) < 1e-9
    and abs(b.y - 45) < 1e-9
    and abs(b.x - a.x) > 49
]
pruefe(rampe and all(a.z - b.z <= 3.25 + 1e-9 for a, b in rampe), "Rampe zu steil")
pruefe(any(a.z - b.z > 1e-6 for a, b in rampe), "keine Rampe ohne Platz für die Helix")
pruefe(min(b.z for _a, b in rampe) == -0.5, "Rampe nicht bis −0,5")


# --- Im Quader: die Nuten leer, daneben nichts angeschnitten ------------------------------------
def fein(punkte_):
    """Die Bögen in kurze Geraden – fahre() kennt nur Geraden."""
    ergebnis = [punkte_[0]]
    for a, b in zip(punkte_, punkte_[1:], strict=False):
        if b.bogen is None:
            ergebnis.append(b)
            continue
        mx, my, uhr = b.bogen
        r = math.hypot(a.x - mx, a.y - my)
        w0 = math.atan2(a.y - my, a.x - mx)
        weit = bn.winkel(a, b) * (-1 if uhr else 1)
        n = max(2, int(abs(weit) / math.radians(3)))
        for i in range(1, n + 1):
            w = w0 + weit * i / n
            z = a.z + (b.z - a.z) * i / n
            ergebnis.append(bn.Punkt(False, mx + r * math.cos(w), my + r * math.sin(w), z))
    return ergebnis


q = rm.Quader(0, 100, 0, 60, -1, 20, schritt=0.25)
q.h[:] = 20.0
fein_ = fein(punkte)
for a, b in zip(fein_, fein_[1:], strict=False):
    q.fahre((a.x, a.y, a.z), (b.x, b.y, b.z), form)
xs, ys = np.meshgrid(q.x, q.y, indexing="ij")


def abstand_nut(nut):
    ax, ay = nut.a
    bx, by = nut.b
    t = np.clip(((xs - ax) * (bx - ax) + (ys - ay) * (by - ay)) / nut.laenge**2, 0.0, 1.0)
    return np.hypot(xs - ax - t * (bx - ax), ys - ay - t * (by - ay))


for nut, grund in ((nut_a, 10.0), (nut_b, -0.5)):
    d = abstand_nut(nut)
    innen = d < nut.radius - 0.3  # bis aufs Aufmaß: dort muss alles weg sein
    pruefe(np.all(np.abs(q.h[innen] - grund) < 1e-6), f"Nut {nut.radius}: nicht leer")
    wand = (d > nut.radius - 0.2) & (d < nut.radius - 0.05)  # das Schlichten nahm das Aufmaß
    pruefe(np.all(q.h[wand] < grund + 1e-6), f"Nut {nut.radius}: Aufmaß an der Wand")
aussen = (abstand_nut(nut_a) > 10.05) & (abstand_nut(nut_b) > 7.05)
pruefe(np.all(q.h[aussen] >= 20.0 - 1e-9), "neben den Nuten angeschnitten")
# Ohne „Wand gleich mitschlichten“ (P-2026-10-17-41, Manuel: „schruppen, messen, schlichten“) bleibt
# das Aufmaß an der Wand stehen – für „Schlichten danach“ mit Messstopp.
bahn_roh = nb.planen(werte(schlichten=False), [nut_a, nut_b])
q_roh = rm.Quader(0, 100, 0, 60, -1, 20, schritt=0.25)
q_roh.h[:] = 20.0
fein_roh = fein(bahn_roh.punkte)
for a, b in zip(fein_roh, fein_roh[1:], strict=False):
    q_roh.fahre((a.x, a.y, a.z), (b.x, b.y, b.z), form)
for nut, grund in ((nut_a, 10.0), (nut_b, -0.5)):
    d = abstand_nut(nut)
    innen = d < nut.radius - 0.3
    pruefe(np.all(np.abs(q_roh.h[innen] - grund) < 1e-6), f"Nut {nut.radius} roh: nicht leer")
    wand = (d > nut.radius - 0.2) & (d < nut.radius - 0.05)
    pruefe(np.all(q_roh.h[wand] >= 20.0 - 1e-9), f"Nut {nut.radius} roh: Aufmaß weg")

# --- Die Eintauchstelle gewählt (W-012 E1): in der Mitte, in jeder Lage dort --------------------
mitte = nb.stelle(nut_a, 0.5)
bei = nb.planen(werte(zustellung=6.0, eintauchen_bei={nb.schluessel(nut_a): 0.5}), [nut_a])
helix = [
    b for a, b in zip(bei.punkte, bei.punkte[1:], strict=False) if b.bogen is not None and b.z < a.z
]  # die Bögen abwärts: die Helix
pruefe(
    bei.lagen == 2 and helix and all(abs(p.bogen[0] - mitte[0]) < 1e-9 for p in helix),
    f"Mitte: {bei.lagen} Lagen, Helix um {sorted({(p.bogen[0], p.bogen[1]) for p in helix})}",
)
pruefe(
    [st[:3] for st in bei.stellen] == [(nb.schluessel(nut_a), 0.5, False)],
    f"Stellen: {bei.stellen}",
)
q2 = rm.Quader(0, 100, 0, 60, -1, 20, schritt=0.25)
q2.h[:] = 20.0
fein_ = fein(bei.punkte)
for a, b in zip(fein_, fein_[1:], strict=False):
    q2.fahre((a.x, a.y, a.z), (b.x, b.y, b.z), form)
d = abstand_nut(nut_a)
pruefe(np.all(np.abs(q2.h[d < nut_a.radius - 0.3] - 10.0) < 1e-6), "Mitte: Nut nicht leer")
pruefe(np.all(q2.h[d > 10.05] >= 20.0 - 1e-9), "Mitte: neben der Nut angeschnitten")
# Der Vorschlag: Kreuzt eine Bohrung Ø 10 bis zum Grund die Nut bei x 32,5 (ein Viertel von A),
# taucht die Helix dort ein; ohne Bohrung abwechselnd an den Enden (None).
stand = mst.Materialstand(rm.Quader(0, 100, 0, 60, -1, 20), None)
stand.quader.h[:] = 20.0
stand.voll = stand.quader.h.copy()
pruefe(nb.vorschlag_bei(nut_a, werte(), stand, r_l) is None, "Vorschlag ohne Bohrung")
stand.quader.fahre((32.5, 20.0, 25.0), (32.5, 20.0, 10.0), 5.0)
vorschlag = nb.vorschlag_bei(nut_a, werte(), stand, r_l)
pruefe(vorschlag is not None and abs(vorschlag - 0.25) < 0.05, f"Vorschlag {vorschlag}")
mit_bohrung = nb.planen(werte(), [nut_a], stand)
pruefe(
    mit_bohrung.stellen
    and mit_bohrung.stellen[0][2]
    and abs(mit_bohrung.stellen[0][1] - 0.25) < 0.05,
    f"Stellen mit Bohrung: {mit_bohrung.stellen}",
)

# --- Werte, die nicht gehen ---------------------------------------------------------------------
for titel, w_, satz in (
    ("Ø 25", werte(fraeser_radius=12.5), "breit, der Fräser Ø 25"),
    ("Ø 6", werte(fraeser_radius=3.0), "bliebe ein Kern"),
):
    try:
        nb.planen(w_, [nut_a])
    except ValueError as grund:
        pruefe(satz in str(grund), f"{titel}: {grund}")
    else:
        pruefe(False, f"{titel}: kein Satz")

# --- Die Operation im Job -----------------------------------------------------------------------
import Path.Main.Job as PathJob

user_asset_store.set_dir(pathlib.Path(tempfile.mkdtemp()))
ue.uebergeben(wz.Bibliothek([t1]))
doc = FreeCAD.newDocument("Nut")
objekt = doc.addObject("Part::Feature", "Teil")
objekt.Shape = teil
doc.recompute()
job = PathJob.Create("Job", [objekt])
job.Stock.ExtZpos = 0.0
doc.recompute()
einsatz = next(e for e in t1.schnittwerte[wz.ALLE] if e.art == wz.SCHRUPPEN)
tc = js.controller_ohne_transaktion(doc, job, t1, einsatz)
doc.recompute()
op = nu.lege_an(job, tc, 25.0, 1.5, flaechen=[boden_a, wand_b])
doc.recompute()
pruefe(op.Label == "Nut T1" and op.Nuten == 2, f"{op.Label}, {op.Nuten} Nuten")
pruefe(abs(float(op.FinalDepth) + 0.5) < 1e-6, f"Endtiefe {float(op.FinalDepth)}")
pruefe(js.operationsart(op) == "nut", f"Art {js.operationsart(op)}")
pruefe(op.Boegen == boegen_a and op.Lagen == 2, f"Bögen {op.Boegen}, Lagen {op.Lagen}")
befehle = [c.Name for c in op.Path.Commands]
pruefe("G3" in befehle and "G2" not in befehle, "Bögen nicht G3")
# Der Eintauchwinkel des Fräsers kommt in die Operation – ihre Bahn ist die der Vorschau
# (P-2026-10-02-65; bis dahin rechnete die Operation mit 5°, die Vorschau mit dem Winkel am Fräser).
nu.aendere(op, tc, 25.0, 1.5, nu.AUFMASS, eintauchwinkel=3.0)
doc.recompute()
gewaehlt = [boden_a, wand_b]
vorschau = nu.vorschau(
    job, job.Model.Group, 6.0, 25.0, 1.5, nu.AUFMASS, gewaehlt, eintauchwinkel=3.0
)
gerechnet = nu.rechne(op, job, job.Model.Group)
pruefe(
    abs(float(op.Eintauchwinkel) - 3.0) < 1e-9 and len(gerechnet.punkte) == len(vorschau.punkte),
    f"Eintauchwinkel {float(op.Eintauchwinkel)}: {len(gerechnet.punkte)} statt "
    f"{len(vorschau.punkte)} Punkte",
)
print(ascii(f"Operation: {len(befehle)} Befehle"))


# --- Vorbohren (Manuel, 2026-10-25: „immer wenn man eintauchen muss ists gut wenn vorgebohrt
# ist“): eine Nut 16 breit und eine Vollnut 12,4 breit, je 40 lang und 10 tief, Fräser Ø 12.
# Ohne Loch taucht die breite mit der Helix ein, die Vollnut mit Helix oder Rampe; mit den
# Bohrern Ø 12 und Ø 15 je Nut der größte, der hineinpasst (15 in die breite, 12 in die
# Vollnut), und die Nuten tauchen senkrecht ins Loch ein – kein Bogen mehr, der dabei hinabgeht.
def langloch(x0, y, breite, laenge, tiefe, oben=20.0):
    r = breite / 2.0
    form = Part.makeBox(laenge, breite, tiefe, V(x0, y - r, oben - tiefe))
    for x in (x0, x0 + laenge):
        form = form.fuse(Part.makeCylinder(r, tiefe, V(x, y, oben - tiefe)))
    return form


teil_v = Part.makeBox(100, 60, 20).cut(
    langloch(20, 18, 16.0, 40, 10).fuse(langloch(20, 42, 12.4, 40, 10))
)
teil_v = teil_v.removeSplitter()
doc_v = FreeCAD.newDocument("NutVorbohren")
objekt_v = doc_v.addObject("Part::Feature", "Teil")
objekt_v.Shape = teil_v
doc_v.recompute()
job_v = PathJob.Create("JobVorbohren", [objekt_v])
job_v.Stock.ExtZpos = 0.0
doc_v.recompute()
gruende_v = [
    f"Face{i + 1}"
    for i, f in enumerate(job_v.Model.Group[0].Shape.Faces)
    if abs(f.BoundBox.ZMax - 10.0) < 1e-6 and f.BoundBox.ZLength < 1e-6
]
stand_v = mst.fuer(job_v)
ohne_v = nu.vorschau(job_v, job_v.Model.Group, 6.0, 5.0, 1.5, nu.AUFMASS, gruende_v, stand=stand_v)
bohrer_v = [
    {"kennung": "b12", "durchmesser": 12.0, "spitzenwinkel": 118.0, "vorschub": 150.0},
    {"kennung": "b15", "durchmesser": 15.0, "spitzenwinkel": 118.0, "vorschub": 120.0},
]
mit_v = nu.vorschau(
    job_v,
    job_v.Model.Group,
    6.0,
    5.0,
    1.5,
    nu.AUFMASS,
    gruende_v,
    stand=stand_v,
    vorbohren=bohrer_v,
)


def boegen_hinab(bahn):
    """So viele Bögen, auf denen es hinabgeht (Helix)."""
    return sum(
        1
        for p, q in zip(bahn.punkte, bahn.punkte[1:], strict=False)
        if q.bogen is not None and q.z < p.z - 1e-6
    )


vb_v = getattr(mit_v, "vorbohren", None)
print(
    ascii(
        f"Nut vorbohren: {len(gruende_v)} Gruende, ohne {ohne_v.eintauchen}, Helix-Boegen ohne "
        f"{boegen_hinab(ohne_v)}, mit {boegen_hinab(mit_v)}; Loecher {vb_v.je_loch() if vb_v else None}"
    )
)
pruefe(len(ohne_v.eintauchen or []) == 2, f"Nut: Eintauchstellen {ohne_v.eintauchen}")
pruefe(
    vb_v is not None
    and sorted(lo[3] for lo in vb_v.je_loch()) == [12.0, 15.0]
    and vb_v.geholfen == 2,
    f"Nut: Löcher {vb_v.je_loch() if vb_v else None}, geholfen {vb_v.geholfen if vb_v else 0}",
)
pruefe(boegen_hinab(ohne_v) > 0 and boegen_hinab(mit_v) == 0, "Nut: noch Helix mit Loch")
pruefe(
    mit_v.lagen == ohne_v.lagen and mit_v.nuten == ohne_v.nuten,
    f"Nut: Lagen {mit_v.lagen}/{ohne_v.lagen}, Nuten {mit_v.nuten}/{ohne_v.nuten}",
)
# Im Teil bleibt die Bahn wie ohne Loch: die Spitze nie tiefer als der Grund.
pruefe(
    min(p.z for p in mit_v.punkte) >= 10.0 - 1e-6,
    f"Nut: tiefer als der Grund ({min(p.z for p in mit_v.punkte):.3f})",
)

# --- Nut ohne eigenen Grund (_hals): der Hals einer T-Nut, ein U-Schlitz durchs Teil ------------
# Leiste 150 × 50 × 40: Hals 12 breit z 26 … 40 längs X, darunter der Kopf 21 breit z 18 … 26
# (Bahn-Durchsicht 2026-11-28: „Alles vorschlagen“ gab den Hals der Kontur, 14 mm in einer Rampe
# in voller Breite mit Ø 12). Bohrungen, Außenwände und der Kopf (mit Grund) bleiben, was sie
# waren.
leiste = Part.makeBox(150, 50, 40)
leiste = leiste.cut(Part.makeBox(152, 12, 15, V(-1, 19, 26)))
leiste = leiste.cut(Part.makeBox(152, 21, 8, V(-1, 14.5, 18)))
leiste = leiste.cut(Part.makeCylinder(3.3, 42, V(20, 6, -1))).removeSplitter()


def flaeche(form, bedingung):
    return [f"Face{i + 1}" for i, f in enumerate(form.Faces) if bedingung(f.BoundBox, f)]


hals = flaeche(
    leiste,
    lambda b, f: isinstance(f.Surface, Part.Plane) and b.YLength < 1e-6 and abs(b.ZMin - 26) < 1e-6
    and abs(b.ZMax - 40) < 1e-6,
)  # fmt: skip
pruefe(len(hals) == 2, f"Hals: Wände {hals}")
hals_nuten = nb.nuten(leiste, hals[:1])
pruefe(
    len(hals_nuten) == 1
    and hals_nuten[0].durch
    and hals_nuten[0].offen_a
    and hals_nuten[0].offen_b
    and abs(hals_nuten[0].radius - 6.0) < 1e-9
    and set(hals_nuten[0].waende) == set(hals),
    f"Hals keine Nut: {hals_nuten}",
)
pruefe(nb.schmal(leiste, hals, 12.0) and not nb.schmal(leiste, hals, 5.0), "schmal falsch")
# voll_ap rechnet wie _vollnut_ap: das ap des Einsatzes, höchstens VOLLNUT_AP · D und die Schneide
# (Zweifler 2026-11-28: ein Katalog-ap 13,2 galt in der Kontur ungekürzt).
pruefe(
    abs(nb.voll_ap(12.0) - 6.0) < 1e-9
    and abs(nb.voll_ap(12.0, 13.2, 10.0) - 6.0) < 1e-9
    and abs(nb.voll_ap(12.0, 4.0, 10.0) - 4.0) < 1e-9
    and abs(nb.voll_ap(12.0, 0.0, 5.0) - 5.0) < 1e-9,
    f"voll_ap {nb.voll_ap(12.0, 13.2, 10.0)}",
)
bohrung_l = flaeche(leiste, lambda b, f: isinstance(f.Surface, Part.Cylinder))
aussen = flaeche(leiste, lambda b, f: abs(b.ZMin) < 1e-6 and abs(b.ZMax - 40) < 1e-6)
pruefe(not nb.nuten(leiste, bohrung_l), "Bohrung als Nut erkannt")
pruefe(not any(nb.nuten(leiste, [n]) for n in aussen), "Außenwand als Nut erkannt")
# Ein Schlitz durch das Teil (Gabel): Seine Wände gehen unten in die Außenwände über – eine
# geschlossene Kontur, die weder _offene_nut noch _hals fand (Zweifler 2026-11-28: am Block
# 80 × 40 × 20 mit Schlitz 12 breit, rundem Grund R 6 wurde gar nichts gefräst). Mit rundem Ende
# eine offene Nut (durch), von jeder ihrer Wände aus; ein eckiges Ende, eine Ausklinkung kürzer als
# breit und die Außenwände bleiben keine Nut.
gabel = Part.makeBox(80, 40, 20).cut(Part.makeBox(40, 12, 22, V(46, 14, -1)))
gabel = gabel.cut(Part.makeCylinder(6, 22, V(46, 20, -1))).removeSplitter()
schlitz = flaeche(gabel, lambda b, f: b.YMin >= 14 - 1e-6 and b.YMax <= 26 + 1e-6 and b.ZLength > 1)
pruefe(len(schlitz) == 3, f"Gabel: Wände {schlitz}")
for name in schlitz:
    gefunden = nb.nuten(gabel, [name])
    pruefe(
        len(gefunden) == 1
        and gefunden[0].durch
        and gefunden[0].offen_b
        and not gefunden[0].offen_a
        and abs(gefunden[0].radius - 6.0) < 1e-6
        and abs(gefunden[0].a[0] - 46.0) < 1e-6
        and abs(gefunden[0].b[0] - 80.0) < 1e-6
        and set(gefunden[0].waende) == set(schlitz),
        f"Gabel {name}: {gefunden}",
    )
aussen_g = flaeche(gabel, lambda b, f: b.YMax < 14 or b.YMin > 26 or b.XMax < 40)
pruefe(aussen_g and not any(nb.nuten(gabel, [n]) for n in aussen_g), "Gabel: Außenwand als Nut")
eckig = Part.makeBox(80, 40, 20).cut(Part.makeBox(41, 12, 22, V(40, 14, -1))).removeSplitter()
pruefe(
    not any(nb.nuten(eckig, [f"Face{i + 1}"]) for i in range(len(eckig.Faces))),
    "Gabel mit eckigem Ende als Nut erkannt",
)
kerbe = Part.makeBox(80, 60, 20).cut(Part.makeBox(20, 30, 22, V(70, 15, -1)))
kerbe = kerbe.cut(Part.makeCylinder(15, 22, V(70, 30, -1))).removeSplitter()
pruefe(
    not any(nb.nuten(kerbe, [f"Face{i + 1}"]) for i in range(len(kerbe.Faces))),
    "Ausklinkung (kürzer als breit) als Nut erkannt",
)
# Mit dem Ø 12 in voller Breite: je Lage höchstens VOLLNUT_AP · D = 6 tief, unten 0,5 in den Kopf.
w_hals = werte(oben=41.0, sicher=46.0, aufmass=0.0, schlichten=False)
bahn_hals = nb.planen(w_hals, hals_nuten)
lagen_z = sorted({round(p.z, 3) for p in bahn_hals.punkte if not p.eilgang and p.z < 40.9})
stufen_hals = [b - a for a, b in zip(lagen_z, lagen_z[1:] + [41.0], strict=False)]
print(ascii(f"Hals: Vollnut {bahn_hals.vollnut}, Lagen z {lagen_z}"))
pruefe(bahn_hals.vollnut == 1 and abs(bahn_hals.z_min - 25.5) < 1e-6, f"Hals: {bahn_hals}")
pruefe(
    len(lagen_z) == 3 and max(stufen_hals) <= 6.0 + 1e-6,
    f"Hals: tiefer als 6 je Lage: {lagen_z}",
)

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
