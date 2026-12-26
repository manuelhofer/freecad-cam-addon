# Prüft „Bohrung fräsen“ (W-006 S3g) mit Manuels Standardfräser Ø 12 (ae 1,5, ap 25, Rampe 3°,
# Schneidenlänge 26): Block 100 × 60 × 20 mit einer durchgehenden Bohrung Ø 20 bei (25, 30), einer
# Sackbohrung Ø 34, 10 tief, bei (70, 30) und einer kleinen Bohrung Ø 8 bei (50, 52); dazu ein
# Zapfen, der keine Bohrung ist. Die Bohrungen erkannt (Radius, Grund, durchgehend), die Bahn:
# Helix hinab mit G2/G3 und Z, in der großen Bohrung Ringe nach außen, Schlichten bei Radius;
# Gleichlauf gegen den Uhrzeigersinn (Spindel M3: das Material rechts), Gegenlauf mit ihm; die
# durchgehende 0,5 mm tiefer. Die Simulation im Quader: in den Bohrungen nichts stehen
# geblieben, daneben nichts angeschnitten. Schneller als die Kontur in denselben Bohrungen.
# Fehler mit einem Satz; dann die CAM-Operation im Job: angelegt, gerechnet, geändert,
# gespeichert und geladen.
import math
import os
import sys
import tempfile
from dataclasses import replace

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import numpy as np
import Part

from camaddon import bahn as bn
from camaddon import bohrung as bo
from camaddon import bohrung_bahn as bb
from camaddon import fraeserform as ff
from camaddon import hoehenfeld as hf
from camaddon import job_schnittwerte as js
from camaddon import kontur_bahn as kb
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
werkzeug = wz.standardwerkzeug()
R = werkzeug.durchmesser / 2
form = ff.scheibe(R)
schruppen = next(e for e in werkzeug.einsaetze(wz.ALLE) if e.art == wz.SCHRUPPEN)
VF = 902.0  # mm/min bei vc 85, fz 0,1, 4 Schneiden

teil = Part.makeBox(100, 60, 20)
teil = teil.cut(Part.makeCylinder(10, 20, V(25, 30, 0)))  # durchgehend Ø 20
teil = teil.cut(Part.makeCylinder(17, 10, V(70, 30, 10)))  # Sackbohrung Ø 34, Grund 10
teil = teil.cut(Part.makeCylinder(4, 20, V(50, 52, 0)))  # Ø 8 – kleiner als der Fräser
teil = teil.fuse(Part.makeCylinder(5, 5, V(50, 10, 20))).removeSplitter()  # Zapfen: keine Bohrung

# --- Die Bohrungen ------------------------------------------------------------------------------
alle = bb.bohrungen(teil)
nach_radius = {round(b.radius, 6): b for b in alle}
pruefe(sorted(nach_radius) == [4.0, 10.0, 17.0], f"Bohrungen: {sorted(nach_radius)}")
durch, sack, klein = nach_radius.get(10.0), nach_radius.get(17.0), nach_radius.get(4.0)
if durch is None or sack is None or klein is None:
    raise AssertionError("\n".join(fehler))
pruefe(
    durch.durch and abs(durch.z_unten) < 1e-6 and abs(durch.z_oben - 20.0) < 1e-6,
    f"durchgehend: {durch}",
)
pruefe(
    not sack.durch and abs(sack.z_unten - 10.0) < 1e-6 and abs(sack.z_oben - 20.0) < 1e-6,
    f"Sackbohrung: {sack}",
)
pruefe(
    abs(durch.mitte[0] - 25.0) < 1e-6 and abs(durch.mitte[1] - 30.0) < 1e-6,
    f"Mitte: {durch.mitte}",
)
zapfen = [
    f"Face{i + 1}"
    for i, f in enumerate(teil.Faces)
    if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - 5.0) < 1e-6
]
pruefe(len(zapfen) == 1 and not bb.ist_bohrung(teil, zapfen[0]), f"Zapfen als Bohrung: {zapfen}")
pruefe(bb.ist_bohrung(teil, durch.name), "ist_bohrung")
# Eine Senkung für eine Zylinderkopfschraube (Ø 11 über Ø 6,6) und eine gebohrte Sackbohrung
# mit Spitze haben einen Boden, auch wenn auf ihrer Achse darunter Luft ist – sonst fräste
# „Bohrung fräsen“ 0,5 mm unter den Boden der Senkung.
stufe = Part.makeBox(60, 30, 12).cut(Part.makeCylinder(3.3, 12, V(15, 15, 0)))
stufe = stufe.cut(Part.makeCylinder(5.5, 6.4, V(15, 15, 5.6)))
stufe = stufe.cut(Part.makeCylinder(4.25, 8, V(45, 15, 4)))
stufe = stufe.cut(Part.makeCone(4.25, 0, 2.55, V(45, 15, 4), V(0, 0, -1))).removeSplitter()
boden = {round(2 * b.radius, 2): b.durch for b in bb.bohrungen(stufe)}
pruefe(boden == {11.0: False, 6.6: True, 8.5: False}, f"Senkung, Spitze: durchgehend {boden}")
# Eine Wand aus zwei Halbzylindern mit der Achse nach unten – so kommen Bohrungen oft aus STEP
# (Alltagsteile, 2026-11-27: bis dahin keine Bohrung, das Restmaterial tauchte senkrecht hinein).
geteilt = Part.makeBox(40, 40, 8)
for drehung in (0, 180):
    haelfte = Part.makeCylinder(3.5, 10, V(20, 20, 9), V(0, 0, -1), 180)
    haelfte.rotate(V(20, 20, 0), V(0, 0, 1), drehung)
    geteilt = geteilt.cut(haelfte)
geteilt = Part.Solid(geteilt.Shells[0])
haelften = [
    f"Face{i + 1}" for i, f in enumerate(geteilt.Faces) if isinstance(f.Surface, Part.Cylinder)
]
ganz = bb.bohrungen(geteilt)
zweite = bb.bohrungen(geteilt, haelften[1:])
pruefe(
    len(haelften) == 2
    and len(ganz) == 1
    and ganz[0].durch
    and abs(ganz[0].radius - 3.5) < 1e-6
    and {ganz[0].name, *ganz[0].teile} == set(haelften)
    and len(bb.bohrungen(geteilt, haelften)) == 1
    and len(zweite) == 1
    and zweite[0].teile == (haelften[0],),
    f"Halbzylinder {haelften}: {ganz}, nur die zweite {zweite}",
)
print("Bohrungen ok")


def werte_fuer(gleichlauf=True, schlichten=True, aufmass=0.3):
    return bb.Bohrwerte(
        fraeser_radius=R,
        zustellung=schruppen.ap,
        zeilenabstand=schruppen.ae,
        aufmass=aufmass,
        oben=21.0,
        sicher=26.0,
        schlichten=schlichten,
        gleichlauf=gleichlauf,
        schneidenlaenge=werkzeug.schneidenlaenge,
        eintauchwinkel=werkzeug.eintauchwinkel,
        vorschub=VF,
        eintauchen=VF * 0.3,
    )


def boegen(bahn):
    return [p for p in bahn.punkte if not p.eilgang and p.bogen is not None]


# --- Die Bahn ---------------------------------------------------------------------------------
bahn = bb.planen(werte_fuer(), [durch, sack])
pruefe(bahn.bohrungen == 2 and bahn.lagen == 2, f"{bahn.bohrungen} Bohrungen, {bahn.lagen} Lagen")
pruefe(abs(bahn.z_min - (0.0 - bb.TIEFER)) < 1e-9, f"z_min {bahn.z_min}")
pruefe(bahn.umlaeufe > 5, f"Umläufe {bahn.umlaeufe}")
pruefe(bahn.punkte[0].eilgang and bahn.punkte[-1].eilgang, "Anfang und Ende im Eilgang")
pruefe(
    abs(bahn.punkte[0].z - 26.0) < 1e-9 and abs(bahn.punkte[-1].z - 26.0) < 1e-9,
    "Anfang und Ende oben",
)
# Gleichlauf: alle Bögen gegen den Uhrzeigersinn (G3) – das Material rechts der Fahrtrichtung.
alle_boegen = boegen(bahn)
pruefe(
    len(alle_boegen) > 40 and not any(p.bogen[2] for p in alle_boegen),
    f"Gleichlauf: {sum(1 for p in alle_boegen if p.bogen[2])} von {len(alle_boegen)} im Uhrzeigersinn",
)
# Die Helix: Bögen mit Z – in der durchgehenden Bohrung um die Mitte mit Radius 10 − 6 − 0,3.
helix = [
    (a, b)
    for a, b in zip(bahn.punkte, bahn.punkte[1:], strict=False)
    if b.bogen is not None and not b.eilgang and b.z < a.z - 1e-9
]
pruefe(len(helix) > 20, f"Helix: {len(helix)} Bögen mit Z")
r_helix = {
    round(math.hypot(b.x - b.bogen[0], b.y - b.bogen[1]), 6)
    for a, b in helix
    if abs(b.bogen[0] - 25.0) < 1e-6 and abs(b.bogen[1] - 30.0) < 1e-6
}
pruefe(r_helix == {3.7}, f"Helix in der durchgehenden: Radius {r_helix}")
# Steigung je Umlauf: 2π · 3,7 · tan 3°.
schraeg = [
    (a, b)
    for a, b in helix
    if abs(b.bogen[0] - 25.0) < 1e-6 and abs(math.hypot(b.x - 25.0, b.y - 30.0) - 3.7) < 1e-6
]
steigung = sum(a.z - b.z for a, b in schraeg) / max(
    sum(bn.winkel(a, b) for a, b in schraeg) / (2 * math.pi), 1e-9
)
soll = 2 * math.pi * 3.7 * math.tan(math.radians(werkzeug.eintauchwinkel))
pruefe(abs(steigung - soll) < 0.01, f"Steigung {steigung:.3f} statt {soll:.3f}")
# In der großen Bohrung Ringe nach außen bis Radius 17 − 6 − 0,3 = 10,7, Schlichten bei 11.
radien_sack = {
    round(math.hypot(p.x - 70.0, p.y - 30.0), 3)
    for p in alle_boegen
    if abs(p.bogen[0] - 70.0) < 1e-6 and abs(p.bogen[1] - 30.0) < 1e-6
}
pruefe(
    5.4 in radien_sack and 10.7 in radien_sack and 11.0 in radien_sack and max(radien_sack) <= 11.0,
    f"Sackbohrung: Radien {sorted(radien_sack)}",
)
radien_durch = {
    round(math.hypot(p.x - 25.0, p.y - 30.0), 3)
    for p in alle_boegen
    if abs(p.bogen[0] - 25.0) < 1e-6 and abs(p.bogen[1] - 30.0) < 1e-6
}
pruefe(
    max(radien_durch) <= 4.0 + 1e-9 and 4.0 in radien_durch,
    f"durchgehend: Radien {sorted(radien_durch)}",
)
# Gegenlauf: alle Bögen im Uhrzeigersinn.
gegen = bb.planen(werte_fuer(gleichlauf=False), [durch, sack])
pruefe(all(p.bogen[2] for p in boegen(gegen)), "Gegenlauf: nicht alle Bögen im Uhrzeigersinn")
pruefe(abs(gegen.zeit - bahn.zeit) < 1e-6, f"Gegenlauf: {gegen.zeit} statt {bahn.zeit}")


# --- Simulation im Quader --------------------------------------------------------------------
def simuliert(bahn_):
    q = rm.Quader(-1.0, 101.0, -1.0, 61.0, -5.0, 21.0, 0.5)
    von, nach = [], []
    for a, b in zip(bahn_.punkte, bahn_.punkte[1:], strict=False):
        if b.bogen is None:
            von.append((a.x, a.y, a.z))
            nach.append((b.x, b.y, b.z))
            continue
        n = max(2, int(math.ceil(bn.weg(a, b) / 0.25)))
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
    return q


q = simuliert(bahn)
gx, gy = np.meshgrid(q.x, q.y, indexing="ij")
d_durch = np.hypot(gx - 25.0, gy - 30.0)
d_sack = np.hypot(gx - 70.0, gy - 30.0)
d_klein = np.hypot(gx - 50.0, gy - 52.0)
innen_durch = d_durch < 10.0 - 0.1
innen_sack = d_sack < 17.0 - 0.1
pruefe(
    float(q.h[innen_durch].max()) <= -bb.TIEFER + 1e-6,
    f"durchgehend: bis {float(q.h[innen_durch].max()):.3f} stehen geblieben",
)
pruefe(
    float(np.abs(q.h[innen_sack] - 10.0).max()) <= 0.01,
    f"Sackbohrung: Grund {float(q.h[innen_sack].min()):.3f} … {float(q.h[innen_sack].max()):.3f}",
)
draussen = (d_durch > 10.0 + 0.1) & (d_sack > 17.0 + 0.1) & (d_klein > 4.5)
pruefe(
    float(q.h[draussen].min()) >= 21.0 - 1e-9,
    f"daneben angeschnitten: bis {float(q.h[draussen].min()):.3f}",
)
print("Simulation ok")

# --- Mit Materialstand: die Helix beginnt am Material, nicht am Rohteil ------------------------
# Am Testteil lag die Bohrung 11 mm unter dem Rohteil in einer Insel, die das Räumen davor schon
# freigelegt hatte – die Helix fuhr trotzdem vom Rohteil an hinab, 262 mm im Vorschub durch die
# Luft (gemessen 2026-11-12).
from camaddon import materialstand as mst  # noqa: E402


def stand_mit(senken):
    """Ein Materialstand über dem Block: das Rohteil bis 21, mit `senken(q, gx, gy)` verändert."""
    q_ = rm.Quader(-1.0, 101.0, -1.0, 61.0, -5.0, 21.0, 0.5)
    gx_, gy_ = np.meshgrid(q_.x, q_.y, indexing="ij")
    voll = q_.h.copy()
    senken(q_, gx_, gy_)
    return mst.Materialstand(q_, voll)


def erster_vorschub(bahn_):
    """(z am Ende des letzten Eilgangs hinab, z des ersten Punkts im Vorschub)."""
    k = next(i for i, p in enumerate(bahn_.punkte) if not p.eilgang)
    return bahn_.punkte[k - 1].z, bahn_.punkte[k].z


# Das volle Rohteil: dieselbe Bahn wie ohne Materialstand.
voll = bb.planen(werte_fuer(), [sack], stand_mit(lambda q_, gx_, gy_: None))
ohne = bb.planen(werte_fuer(), [sack])
pruefe(voll.punkte == ohne.punkte, "volles Rohteil: andere Bahn als ohne Materialstand")


# Davor hat jemand über der Sackbohrung bis 12 geräumt (weit um sie herum): Die Helix beginnt bei
# 12, der Eilgang endet knapp darüber, und es wird nicht langsamer als nötig.
def geraeumt(q_, gx_, gy_):
    q_.h[np.hypot(gx_ - 70.0, gy_ - 30.0) < 25.0] = 12.0


tief = bb.planen(werte_fuer(), [sack], stand_mit(geraeumt))
knapp, anfang = erster_vorschub(tief)
pruefe(abs(anfang - 12.0) < 1e-6, f"geräumt bis 12: der Vorschub beginnt bei {anfang}")
pruefe(12.0 < knapp <= 12.0 + werte_fuer().sicherheit + 1e-9, f"Eilgang hinab bis {knapp}")
pruefe(
    max(p.z for p in tief.punkte if not p.eilgang) <= 12.0 + 1e-6,
    "geräumt bis 12: Vorschub über dem Material",
)
pruefe(tief.zeit < ohne.zeit - 0.15, f"geräumt bis 12: {tief.zeit:.2f} statt {ohne.zeit:.2f} min")
pruefe(abs(tief.z_min - 10.0) < 1e-6 and tief.lagen == 1, f"z_min {tief.z_min}, {tief.lagen} Lagen")
q = simuliert(tief)
gx, gy = np.meshgrid(q.x, q.y, indexing="ij")
innen = np.hypot(gx - 70.0, gy - 30.0) < 17.0 - 0.1
pruefe(float(q.h[innen].max()) <= 10.0 + 0.01, f"geräumt: Grund bis {float(q.h[innen].max()):.3f}")


# Nur die Mitte ist schon frei (vorgebohrt, Ø 26 bis auf den Grund), außen steht das Rohteil: Die
# Lagen zählen vom Rohteil, aber unter der Helix ist nichts – gerade hinab auf die Lage, keine
# Helix in der Luft, dann die Ringe.
def vorgebohrt(q_, gx_, gy_):
    q_.h[np.hypot(gx_ - 70.0, gy_ - 30.0) < 13.0] = 10.0


mitte_frei = bb.planen(werte_fuer(), [sack], stand_mit(vorgebohrt))
knapp, anfang = erster_vorschub(mitte_frei)
pruefe(abs(anfang - 10.0) < 1e-6, f"vorgebohrt: der Vorschub beginnt bei {anfang}")
hinab = [
    (a, b)
    for a, b in zip(mitte_frei.punkte, mitte_frei.punkte[1:], strict=False)
    if b.bogen is not None and not b.eilgang and b.z < a.z - 1e-9
]
pruefe(not hinab, f"vorgebohrt: {len(hinab)} Helixbögen in der Luft")
pruefe(mitte_frei.umlaeufe == 0, f"vorgebohrt: {mitte_frei.umlaeufe} Umläufe")
radien = {
    round(math.hypot(p.x - 70.0, p.y - 30.0), 3)
    for p in boegen(mitte_frei)
    if abs(p.bogen[0] - 70.0) < 1e-6 and abs(p.bogen[1] - 30.0) < 1e-6
}
pruefe(10.7 in radien and 11.0 in radien, f"vorgebohrt: Radien {sorted(radien)}")


# Die Kreistasche hat das Räumen davor schon bis auf 0,3 mm an der Wand geräumt (Alltagsteil Klotz
# mit Kreistaschen, 2026-11-27): keine Ringe mehr durch die Luft, nur der Schlichtzug an der Wand.
def bis_aufs_aufmass(q_, gx_, gy_):
    q_.h[np.hypot(gx_ - 70.0, gy_ - 30.0) < 17.0 - 0.3] = 10.0


geraeumte_tasche = bb.planen(werte_fuer(), [sack], stand_mit(bis_aufs_aufmass))
radien = {
    round(math.hypot(p.x - 70.0, p.y - 30.0), 3)
    for p in boegen(geraeumte_tasche)
    if abs(p.bogen[0] - 70.0) < 1e-6 and abs(p.bogen[1] - 30.0) < 1e-6
}
pruefe(
    radien <= {11.0} and geraeumte_tasche.laenge < 0.5 * mitte_frei.laenge,
    f"geräumte Tasche: Radien {sorted(radien)}, {geraeumte_tasche.laenge:.0f} mm "
    f"(vorgebohrt {mitte_frei.laenge:.0f} mm)",
)


# Die Wand steht gleich neben der Bohrung (eine Tasche, 0,1 mm neben ihr, mit dem Aufmaß vom Räumen
# davor): Im Kreis der Bohrung ist bis 12 geräumt, der Rand des Fräsers reicht aber bis an sie –
# kein Eilgang hinab, die Helix beginnt am Rohteil. Bis 0.366.0 sah `oben` nur den Kreis selbst:
# Eilgang 9 mm tief durch das Wandaufmaß (Gegenprüfung, nachgestellt am 2026-11-13).
eng = replace(sack, radius=8.5)


def an_der_wand(q_, gx_, gy_):
    q_.h[np.hypot(gx_ - 70.0, gy_ - 30.0) < 8.6] = 12.0


wand = bb.planen(werte_fuer(schlichten=False), [eng], stand_mit(an_der_wand))
knapp, anfang = erster_vorschub(wand)
pruefe(knapp >= 21.0 - 1e-6 and abs(anfang - 21.0) < 1e-6, f"Wand daneben: Eilgang bis {knapp}")


# Ein Körper-Rohteil mit Vorloch R 11,3 unter der Bohrung R 15: Der Materialstand zieht den Rand
# des Körpers ein, bis R 12 steht dort „nichts“. Der Fräser (Helix 5,4 + R 6 = 11,4) reicht an die
# Wand des Vorlochs: kein Eilgang hinab. Bis 0.366.0 18,5 mm im Eilgang an ihr entlang.
def vorloch_113(q_, gx_, gy_):
    q_.h[np.hypot(gx_ - 70.0, gy_ - 30.0) < 12.0] = -np.inf


guss = bb.planen(werte_fuer(schlichten=False), [replace(sack, radius=15.0)], stand_mit(vorloch_113))
knapp, anfang = erster_vorschub(guss)
pruefe(knapp >= 21.0 - 1e-6 and abs(anfang - 21.0) < 1e-6, f"Vorloch 11,3: Eilgang bis {knapp}")


# Vorloch R 14,7 mit 0,3 mm Bearbeitungsaufmaß unter der Bohrung R 15: Im Kreis steht nichts, sie
# wird trotzdem gefräst und geschlichtet (bis 0.366.0 fiel sie ohne Meldung weg) – und auch, wenn
# im Umkreis gar nichts mehr steht, bleibt der Schlichtgang an der Wand.
def vorloch(radius):
    def senken(q_, gx_, gy_):
        q_.h[np.hypot(gx_ - 70.0, gy_ - 30.0) < radius] = -np.inf

    return senken


for radius, name in ((15.4, "Vorloch 14,7"), (17.5, "nichts im Umkreis")):
    fast = bb.planen(werte_fuer(), [replace(sack, radius=15.0)], stand_mit(vorloch(radius)))
    wandkreis = [p for p in boegen(fast) if abs(math.hypot(p.x - 70.0, p.y - 30.0) - 9.0) < 1e-6]
    pruefe(fast.bohrungen == 1 and len(wandkreis) >= 4, f"{name}: {fast.bohrungen} Bohrungen")
print("Materialstand ok")

# --- Gegen die Kontur in denselben Bohrungen ---------------------------------------------------
waende = [durch.name, sack.name]
netz, netz_fern = hf.netze_ohne(
    teil, [kb.ohne_flaechen(teil, kb.waende(teil, waende)), list(waende)]
)
kontur = kb.planen(
    netz,
    kb.Konturwerte(
        form=form,
        zustellung=schruppen.ap,
        zeilenabstand=schruppen.ae,
        aufmass=0.3,
        schlichten=True,
        oben=21.0,
        sicher=26.0,
        rohteil=(-1.0, 101.0, -1.0, 61.0),
        schneidenlaenge=werkzeug.schneidenlaenge,
        eintauchwinkel=werkzeug.eintauchwinkel,
    ),
    kb.konturen(teil, waende),
    netz_fern=netz_fern,
)
zeit_kontur = bn.zeit(kontur.punkte, VF, VF * 0.3)
pruefe(bahn.zeit < zeit_kontur, f"Bohrung {bahn.zeit:.2f} min, Kontur {zeit_kontur:.2f} min")
print(f"Bohrung fraesen {bahn.zeit:.2f} min, Kontur {zeit_kontur:.2f} min")

# --- Fehler mit einem Satz --------------------------------------------------------------------
for werte_falsch, liste, text in (
    (werte_fuer(), [klein], "zu klein"),
    (werte_fuer(), [], "keine"),
    (bb.Bohrwerte(0.0, 25.0, 1.5, 0.3, 21.0, 26.0), [durch], "Fräser"),
    (bb.Bohrwerte(R, 0.0, 1.5, 0.3, 21.0, 26.0), [durch], "Werte"),
    (bb.Bohrwerte(R, 25.0, 1.5, 0.3, 0.0, 26.0), [sack], "nichts darüber"),
):
    try:
        bb.planen(werte_falsch, liste)
    except ValueError as grund:
        pruefe(len(str(grund)) > 10, f"{text}: kein Satz")
        if text == "zu klein":
            pruefe("Ø 8 " in str(grund), f"zu klein: {grund}")
    else:
        pruefe(False, f"{text}: keine Fehlermeldung")
print("Fehler ok")

# --- Große und kleine zusammen (Manuels Messspitzenhalter, 2026-10-23): Die große fräst er, die
# zu kleine bleibt dem Bohrer – kein Fehler für alle (bis 0.276.1 scheiterte das Ganze).
gemischt = bb.planen(werte_fuer(), [durch, klein])
pruefe(
    gemischt.bohrungen == 1 and gemischt.zu_klein == (klein.name,),
    f"gemischt: {gemischt.bohrungen} gefräst, zu klein {gemischt.zu_klein}",
)
print("gemischt ok")

# --- Kaum größer als der Fräser (Alltagsteil Prisma, 2026-11-27: Ø 6,6 × 50 mit dem Ø 6): Die
# Helix hätte Radius 0 – ein Satz G1 senkrecht durchs Volle. Das bleibt dem Bohrer; erst mit
# HELIX_MIN × R Platz fräst er, und dann mit einer echten Helix.
eng = bb.Bohrung("Eng", (50.0, 30.0), R + 0.3 + 0.05, 20.0, 0.0, True)
pruefe(not bb.passt(eng, R, 0.3), "Bohrung kaum größer als der Fräser passt")
try:
    bb.planen(werte_fuer(), [eng])
    grund_eng = ""
except ValueError as grund:
    grund_eng = str(grund)
pruefe("Ø" in grund_eng, f"Bohrung kaum größer als der Fräser: {grund_eng!r}")
weit = bb.Bohrung("Weit", (50.0, 30.0), R + 0.3 + bb.HELIX_MIN * R + 0.01, 20.0, 0.0, True)
bahn_weit = bb.planen(werte_fuer(), [weit, eng])
# Bis zum ersten Bogen der Helix senkrecht im Vorschub unter die Oberkante (20): nichts (danach
# ist die Mitte frei – das Schlichten fährt dort hinab).
vor_helix = bahn_weit.punkte[: next(i for i, p in enumerate(bahn_weit.punkte) if p.bogen)]
senkrecht = max((20.0 - p.z for p in vor_helix if not p.eilgang), default=0.0)
pruefe(
    bahn_weit.zu_klein == ("Eng",) and bahn_weit.umlaeufe > 1 and senkrecht < 1.0,
    f"knapp passend: zu klein {bahn_weit.zu_klein}, {bahn_weit.umlaeufe:.1f} Umläufe, "
    f"senkrecht {senkrecht:.1f} mm im Material",
)
print("eng ok")

# --- Die CAM-Operation im Job ---------------------------------------------------------------
import Path.Main.Job as PathJob

ue.uebergeben(wz.Bibliothek([werkzeug]))
doc = FreeCAD.newDocument("Bohrung")
doc.UndoMode = 1
objekt = doc.addObject("Part::Feature", "Teil")
objekt.Shape = teil
doc.recompute()
job = PathJob.Create("Job", [objekt])
job.Stock.ExtZpos = 1.0
doc.recompute()
tc1 = js.controller_ohne_transaktion(doc, job, werkzeug, schruppen)
doc.recompute()
klon = job.Model.Group[0]
im_job = {round(b.radius, 6): b.name for b in bb.bohrungen(klon.Shape)}
op = bo.lege_an(
    job,
    tc1,
    zustellung=schruppen.ap,
    zeilenabstand=schruppen.ae,
    flaechen=[im_job[10.0], im_job[17.0]],
)
doc.recompute()
pruefe(op.Label == "Bohrung fräsen T1" and op in job.Operations.Group, f"{op.Label}")
pruefe(bo.ist_bohrungsfraesen(op), "Art")
pruefe(js.operationsart(op) == "bohrung", f"Art: {js.operationsart(op)}")
pruefe(js.EINSATZ_NACH_OPERATION["bohrung"][0] == wz.SCHRUPPEN, "Einsatz Schruppen")
pruefe(
    abs(float(op.FinalDepth) + bb.TIEFER) < 1e-6,
    f"Endtiefe {float(op.FinalDepth)}",
)
pruefe(
    (op.Bohrungen, op.Lagen) == (2, 2) and op.Umlaeufe > 5,
    f"Operation: {op.Bohrungen} Bohrungen, {op.Lagen} Lagen, {op.Umlaeufe} Umläufe",
)
befehle = op.Path.Commands
namen = [b.Name for b in befehle]
pruefe(
    "G3" in namen and "G2" not in namen,
    f"Gleichlauf: G3 {namen.count('G3')}, G2 {namen.count('G2')}",
)
helix_befehle = [b for b in befehle if b.Name == "G3" and "Z" in b.Parameters]
pruefe(len(helix_befehle) > 20, f"Helix: {len(helix_befehle)} G3 mit Z")
z_werte = sorted({round(b.Parameters["Z"], 6) for b in befehle if "Z" in b.Parameters})
pruefe(abs(min(z_werte) + bb.TIEFER) < 1e-6, f"Z ab {min(z_werte)}")
pruefe(op.getEditorMode("Umlaeufe") == ["ReadOnly"], "Umläufe änderbar")

# Ändern: Gegenlauf, ohne Schlichten – G2 statt G3.
bo.aendere(op, tc1, schruppen.ap, schruppen.ae, 0.0, schlichten=False, gleichlauf=False)
doc.recompute()
namen = [b.Name for b in op.Path.Commands]
pruefe(
    "G2" in namen and "G3" not in namen,
    f"Gegenlauf: G2 {namen.count('G2')}, G3 {namen.count('G3')}",
)
pruefe(op.Schlichten is False and op.Gleichlauf is False, "geändert")
bo.aendere(op, tc1, schruppen.ap, schruppen.ae, 0.3)
doc.recompute()

# Speichern und Laden: dieselbe Bahn.
anzahl = len(op.Path.Commands)
pfad = os.path.join(tempfile.mkdtemp(), "bohrung.FCStd")
doc.saveAs(pfad)
FreeCAD.closeDocument(doc.Name)
doc = FreeCAD.openDocument(pfad)
op = next(o for o in doc.Objects if bo.ist_bohrungsfraesen(o))
op.touch()
doc.recompute()
pruefe(len(op.Path.Commands) == anzahl, f"nach dem Laden {len(op.Path.Commands)} statt {anzahl}")
pruefe(op.getEditorMode("Umlaeufe") == ["ReadOnly"], "Umläufe nach dem Laden")
print(ascii(f"Operation: {anzahl} Befehle"))

# Eine angelegte Operation verliert keine Bohrung still (Zweifler 2026-11-27: Ø 6 in Ø 7,5 fiel
# mit HELIX_MIN beim Neuberechnen ohne Satz aus dem Programm). Neu angelegt: HelixMin 0,2, die
# zu enge sagt es im Bericht und als Kommentar im Programm. Aus einer älteren Datei (ohne die
# Eigenschaft) 0 – sie fräst beide wie vorher.
eng_r = R + 0.3 + 0.1 * R  # passt mit 0, nicht mit HELIX_MIN
platte = Part.makeBox(60, 30, 10)
platte = platte.cut(Part.makeCylinder(eng_r, 12, V(15, 15, -1)))
platte = platte.cut(Part.makeCylinder(10, 12, V(42, 15, -1)))
doc_eng = FreeCAD.newDocument("BohrungEng")
teil_eng = doc_eng.addObject("Part::Feature", "Platte")
teil_eng.Shape = platte
doc_eng.recompute()
job_eng = PathJob.Create("Job", [teil_eng])
job_eng.Stock.ExtZpos = 1.0
doc_eng.recompute()
tc_eng = js.controller_ohne_transaktion(doc_eng, job_eng, werkzeug, schruppen)
op_eng = bo.lege_an(job_eng, tc_eng, zustellung=schruppen.ap, zeilenabstand=schruppen.ae)
doc_eng.recompute()
kommentare = [b.Name for b in op_eng.Path.Commands if b.Name.startswith("(")]
pruefe(
    abs(op_eng.HelixMin - bb.HELIX_MIN) < 1e-9
    and op_eng.Bohrungen == 1
    and any("zu eng" in k for k in kommentare),
    f"neu angelegt: HelixMin {op_eng.HelixMin}, {op_eng.Bohrungen} gefräst, {kommentare}",
)
op_eng.removeProperty("HelixMin")  # so sieht eine Operation aus einer älteren Datei aus
pfad_eng = os.path.join(tempfile.mkdtemp(), "bohrung_eng.FCStd")
doc_eng.saveAs(pfad_eng)
FreeCAD.closeDocument(doc_eng.Name)
doc_eng = FreeCAD.openDocument(pfad_eng)
op_eng = next(o for o in doc_eng.Objects if bo.ist_bohrungsfraesen(o))
op_eng.touch()
doc_eng.recompute()
kommentare = [b.Name for b in op_eng.Path.Commands if b.Name.startswith("(")]
pruefe(
    op_eng.HelixMin == 0.0 and op_eng.Bohrungen == 2 and not any("zu eng" in k for k in kommentare),
    f"ältere Datei: HelixMin {op_eng.HelixMin}, {op_eng.Bohrungen} gefräst, {kommentare}",
)
FreeCAD.closeDocument(doc_eng.Name)
print("ältere Datei ok")

# Der Boden eines Lochs meint das Loch (bohrung_ueber_boden) – auch der Boden einer Senkung über
# einer kleineren Bohrung; steht ein Zapfen im Boden, ist es eine Tasche (die Helix nähme ihn weg).
V = FreeCAD.Vector


def boden_von(form, z):
    return next(
        f"Face{k + 1}"
        for k, f in enumerate(form.Faces)
        if isinstance(f.Surface, Part.Plane)
        and abs(f.BoundBox.ZMax - z) < 1e-6
        and abs(f.BoundBox.ZMin - z) < 1e-6
        and f.BoundBox.XLength < 25
    )


klotz = Part.makeBox(60, 60, 20)
loch = klotz.cut(Part.makeCylinder(10, 10, V(30, 30, 10)))
boden = boden_von(loch, 10)
wand = bb.bohrung_ueber_boden(loch, boden)
pruefe(wand is not None and bb.ist_bohrung(loch, wand), f"Boden des Lochs: {wand}")
mit_zapfen = loch.fuse(Part.makeCylinder(3, 5, V(30, 30, 10))).removeSplitter()
boden = boden_von(mit_zapfen, 10)
pruefe(bb.bohrung_ueber_boden(mit_zapfen, boden) is None, "Boden mit Zapfen: kein Loch")
senkung = loch.cut(Part.makeCylinder(4, 30, V(30, 30, -5)))
boden = boden_von(senkung, 10)
wand = bb.bohrung_ueber_boden(senkung, boden)
pruefe(
    wand is not None and abs(bb.bohrungen(senkung, [wand])[0].radius - 10) < 1e-6,
    f"Boden der Senkung: {wand}",
)

# Eine stirnseitige Ringnut (O-Ring-Nut Da 40 / Di 32, 2,5 tief) ist keine Bohrung: In ihrer
# Außenwand steht bis zum Grund die Insel – die Helix hätte sie 2,5 mm abgefräst (2026-11-28).
deckel = Part.makeBox(100, 80, 15).cut(
    Part.makeCylinder(20, 3.5, V(50, 40, 12.5)).cut(Part.makeCylinder(16, 3.5, V(50, 40, 12.5)))
)
pruefe(not bb.bohrungen(deckel), f"Ringnut als Bohrung: {bb.bohrungen(deckel)}")
pruefe(not bb.bohrungen(mit_zapfen) and bb.bohrungen(senkung), "Tasche mit Zapfen / Senkung")
# Je Bohrungsgröße ihr Fräser (Manuel, 2026-11-28: „die 11er und die 18er … mit nem 8er oder
# 10er fräser … und die grosse mit nem 16 fräser“): der größte bis 0,75 × Ø, mit dem die Wendel
# geht. Am Flansch mit der Starterkiste (Ø 6, 12, 20): Ø 50 → Ø 20, Ø 18 → Ø 12, Ø 11 → Ø 6.
kiste = [6.0, 12.0, 20.0]
for d_loch, erwartet in ((50.0, 20.0), (18.0, 12.0), (11.0, 6.0), (6.6, None)):
    b = bb.Bohrung("Face1", (0.0, 0.0), d_loch / 2, 20.0, 0.0, True)
    wahl = bb.fraeser_fuer(b, kiste, 0.3)
    pruefe(wahl == erwartet, f"Fräser für Ø {d_loch}: {wahl}, erwartet {erwartet}")
# Seine Zahlen mit seiner Kiste (Ø 8, 10, 16): Ø 11 → Ø 8 (0,73), Ø 18 → Ø 10, Ø 50 → Ø 16.
for d_loch, erwartet in ((11.0, 8.0), (18.0, 10.0), (50.0, 16.0)):
    b = bb.Bohrung("Face1", (0.0, 0.0), d_loch / 2, 20.0, 0.0, True)
    wahl = bb.fraeser_fuer(b, [8.0, 10.0, 16.0], 0.3)
    pruefe(wahl == erwartet, f"Manuels Kiste, Ø {d_loch}: {wahl}, erwartet {erwartet}")
# Vorbohren (Passung): durchgehend bis zum Grund; mit Boden bleibt die Spitze über ihm.
durch_ = bb.Bohrung("Face1", (0.0, 0.0), 9.0, 20.0, 0.0, True)
pruefe(bb.vorbohr_tiefe(durch_, 16.0, 4.8) == 0.0, "Vorbohren durch: bis zum Grund")
sack = bb.Bohrung("Face1", (0.0, 0.0), 9.0, 20.0, 9.0, False)
z = bb.vorbohr_tiefe(sack, 16.0, 4.8, 0.0)
pruefe(z is not None and z - 4.8 >= 9.0 + 0.2 - 1e-9, f"Vorbohren Sack: Spitze bei {z}")
flach = bb.Bohrung("Face1", (0.0, 0.0), 9.0, 20.0, 17.0, False)
pruefe(bb.vorbohr_tiefe(flach, 16.0, 4.8) is None, "Vorbohren flacher Sack: lohnt nicht")


# Was die Operation selbst schon gefräst hat (Bahn-Durchsicht 2026-11-28, Flansch und Lagersitz):
# Senkung Ø 30 (21 bis 11) über der Bohrung Ø 22 (11 bis 0, durch) – die Senkung zuerst, auch wenn
# die Bohrung vorn in der Liste steht, und die Helix der Bohrung beginnt am Grund der Senkung statt
# am Rohteil (mit und ohne Materialstand). Bis 0.404.0: Helix ab 21 durch die eben gefräste
# Senkung.
def helix_anfaenge(bahn_):
    """[(x, y, z)] – wo nach einem Eilgang hinab die Bahn im Vorschub weitergeht."""
    return [
        (round(p.x, 3), round(p.y, 3), round(p.z, 3))
        for vor, p in zip(bahn_.punkte, bahn_.punkte[1:], strict=False)
        if vor.eilgang and not p.eilgang
    ]


unten_ = bb.Bohrung("Face2", (50.0, 30.0), 11.0, 11.0, 0.0, True)
oben_ = bb.Bohrung("Face1", (50.0, 30.0), 15.0, 21.0, 11.0, False)
for stand_ in (None, stand_mit(lambda q_, gx_, gy_: None)):
    paar = bb.planen(werte_fuer(), [unten_, oben_], stand_)
    anfaenge = helix_anfaenge(paar)
    zs = [z_ for _x, _y, z_ in anfaenge]
    pruefe(
        len(zs) == 2 and abs(zs[0] - 21.0) < 1e-6 and abs(zs[1] - 11.0) < 1e-6,
        f"Senkung über Bohrung ({'mit' if stand_ else 'ohne'} Stand): Helix ab {anfaenge}",
    )
    # Die Bahn bleibt in der Senkung und der Bohrung: nichts außerhalb von R 15 unter 21.
    aussen = [
        p
        for p in paar.punkte
        if p.z < 21.0 - 1e-6 and math.hypot(p.x - 50, p.y - 30) > 15.0 - R + 1e-6
    ]
    pruefe(not aussen, f"Senkung über Bohrung: außerhalb {aussen[:2]}")

# Gleich weite Bohrung darüber (Lagersitz: Ø 20 bis 21,5, eine Nut, dann wieder Ø 20): Im
# Materialstand steht gleich neben der Helix die Wand – die untere beginnt trotzdem am Grund der
# oberen, die die Operation eben gefräst hat (genau gerechnet, nicht aus dem Raster).
obere = bb.Bohrung("Face1", (50.0, 30.0), 10.0, 21.0, 12.0, True)
untere = bb.Bohrung("Face2", (50.0, 30.0), 10.0, 9.0, 0.0, True)
gleich_weit = bb.planen(werte_fuer(), [obere, untere], stand_mit(lambda q_, gx_, gy_: None))
zs = [z_ for _x, _y, z_ in helix_anfaenge(gleich_weit)]
pruefe(
    len(zs) == 2 and abs(zs[1] - (12.0 - bb.TIEFER)) < 1e-6,
    f"gleich weite Bohrung darüber: Helix ab {zs}",
)


# Schon geräumt bis auf das Wandaufmaß (Testteil: Ø 25, 0,5 tief, in der Insel): die Helix nicht
# durch die Luft, nur gerade hinab bis zum Grund – der Eilgang endet trotzdem über dem Aufmaß.
def bis_auf_wand(q_, gx_, gy_):
    q_.h[np.hypot(gx_ - 70.0, gy_ - 30.0) < 12.3 - 0.3] = 10.0


# Ø 24,6: Helix 5,4 + R 6 = 11,4, das Aufmaß ab 12 – im Rand von zwei Zellen, nicht in einer halben.
flach_ = bb.Bohrung("Face1", (70.0, 30.0), 12.3, 21.0, 10.0, False)
ohne_helix = bb.planen(werte_fuer(), [flach_], stand_mit(bis_auf_wand))
knapp, anfang = erster_vorschub(ohne_helix)
pruefe(
    knapp >= 21.0 - 1e-6 and abs(anfang - 10.0) < 1e-6,
    f"bis auf die Wand geräumt: Eilgang bis {knapp}, Vorschub ab {anfang}",
)


# Torusfräser Ø 16 r 6 (ebene Stirn bis R 2 – für „Bohrung fräsen“ zugelassen) fräst die Senkung
# Ø 32 (21 bis 11) und die Bohrung Ø 22 darunter: Die Helix der Senkung läuft auf R 7,2, in der
# Achse bleibt ein Zapfen von form.hoehe(7,2) = 3 mm stehen. Bis zur Gegenprüfung 2026-11-28 fuhr
# die Bohrung im Eilgang bis 2 mm über den Senkungsgrund – 0,9 mm tief in den Zapfen (r 7,9:
# 1,9 mm). Jeder Eilgang gegen das Material vor ihm, abgefahren mit der Form.
torus_ = ff.torus(8.0, 6.0)
zapfen_ = 11.0 + float(torus_.hoehe(0.9 * 8.0))
senkung_t = bb.Bohrung("Face1", (50.0, 30.0), 16.0, 21.0, 11.0, False)
bohrung_t = bb.Bohrung("Face2", (50.0, 30.0), 11.0, 11.0, 0.0, True)
werte_t = replace(
    werte_fuer(schlichten=False, aufmass=0.0),
    fraeser_radius=8.0,
    zustellung=4.0,
    zeilenabstand=6.4,
    form=torus_,
)
for stand_ in (None, stand_mit(lambda q_, gx_, gy_: None)):
    bahn_t = bb.planen(werte_t, [bohrung_t, senkung_t], stand_)
    q_t = rm.Quader(28.0, 72.0, 8.0, 52.0, -2.0, 21.0, 0.2)
    im_material = []
    for vor, p in zip(bahn_t.punkte, bahn_t.punkte[1:], strict=False):
        stuecke = mst.sehnen(vor, p)
        von_ = [s_[0] for s_ in stuecke]
        nach_ = [s_[1] for s_ in stuecke]
        if p.eilgang:
            probe = q_t.h.copy()
            q_t.fahre_stuecke(von_, nach_, torus_)
            tiefe = float((probe - q_t.h).max())
            q_t.h[:] = probe
            if tiefe > 0.05:
                im_material.append(((vor.x, vor.y, vor.z), (p.x, p.y, p.z), round(tiefe, 2)))
        else:
            q_t.fahre_stuecke(von_, nach_, torus_)
    tiefste = min(
        (p.z for p in bahn_t.punkte if p.eilgang and math.hypot(p.x - 50, p.y - 30) < 11.0),
        default=math.inf,
    )
    # Seit 2026-11-28 fährt die Bahn ohne Schlichtzug vom letzten Ring im Vorschub zur Mitte (dann
    # hinauf, nicht an der fertigen Wand entlang) – der Torus nimmt dabei den Zapfen: Mit dem
    # Materialstand weiß die Bohrung darunter das und fährt im Eilgang tiefer; im Material ist
    # trotzdem kein Eilgang (im_material, abgefahren mit der Form).
    zapfen_weg = stand_ is not None and any(
        not p.eilgang and math.hypot(p.x - 50, p.y - 30) < 1e-3 and abs(p.z - 11.0) < 1e-6
        for p in bahn_t.punkte
    )
    pruefe(
        not im_material and (tiefste >= zapfen_ - 1e-6 or zapfen_weg),
        f"Torus in Senkung über Bohrung ({'mit' if stand_ else 'ohne'} Stand): Eilgang im "
        f"Material {im_material[:2]}, tiefster Eilgang {tiefste} unter dem Zapfen {zapfen_:.2f}",
    )


# Ohne Schlichtzug (Aufmaß 0): Der letzte Ring liegt an der fertigen Wand – die Bahn fährt im
# Vorschub zur Mitte, erst dort im Eilgang hinauf (Bahn-Durchsicht 2026-11-28; bis 0.406.0 strich
# der Eilgang hinauf an der Wand entlang).
bahn_o = bb.planen(werte_fuer(schlichten=False, aufmass=0.0), [bohrung_t])
for vor, p in zip(bahn_o.punkte, bahn_o.punkte[1:], strict=False):
    if p.eilgang and p.z > vor.z + 1e-6 and not vor.eilgang:
        pruefe(
            math.hypot(vor.x - 50.0, vor.y - 30.0) < 1e-6,
            f"ohne Schlichtzug: hinauf bei ({vor.x:.2f}, {vor.y:.2f}), nicht in der Mitte",
        )

# Schlichtzüge nach dem Schruppen (Schneidenlänge 6: vier Züge in der durchgehenden Bohrung): Der
# Eilgang hinauf zum ersten Zug geht aus der Mitte, nicht vom letzten Ring, an dem die Flanke ohne
# Abstand an der eben geschruppten Wand stand (Platte mit Radien, Gegenprüfung 2026-11-28).
zuege_ = bb.planen(replace(werte_fuer(), schneidenlaenge=6.0), [durch])
an_der_wand = [
    (round(vor.x, 2), round(vor.y, 2), round(vor.z, 2), round(p.z, 2))
    for vor, p in zip(zuege_.punkte, zuege_.punkte[1:], strict=False)
    if p.eilgang
    and p.z > vor.z + 1e-6
    and vor.z < durch.z_oben - 1e-6
    and math.hypot(vor.x - durch.mitte[0], vor.y - durch.mitte[1]) > 1e-6
]
pruefe(not an_der_wand, f"Eilgang hinauf an der Wand: {an_der_wand[:3]}")

# The finishing ring and its half circles run slower: the feed is that of the cutting edge, not of the
# centre line, at least half of it. The helix and the roughing rings keep the full feed.
for d_bohrung, d_fraeser, anteil_ring, anteil_halb in ((11, 8, 0.5, 0.5), (50, 16, 0.68, 17 / 33)):
    rund = replace(sack, radius=d_bohrung / 2)
    bahn_a = bb.planen(replace(werte_fuer(), fraeser_radius=d_fraeser / 2), [rund])
    ring = (d_bohrung - d_fraeser) / 2
    anteile = {"Ring": set(), "Halbkreis": set(), "sonst": set()}
    for p in bahn_a.punkte:
        if p.bogen is None:
            continue
        mitte = math.hypot(p.bogen[0] - rund.mitte[0], p.bogen[1] - rund.mitte[1])
        radius = math.hypot(p.x - p.bogen[0], p.y - p.bogen[1])
        if mitte < 1e-6:
            anteile["Ring" if abs(radius - ring) < 1e-6 else "sonst"].add(round(p.anteil, 4))
        elif abs(mitte - ring / 2) < 1e-6:
            anteile["Halbkreis"].add(round(p.anteil, 4))
        else:
            anteile["sonst"].add(round(p.anteil, 4))
    soll = {"Ring": {anteil_ring}, "Halbkreis": {round(anteil_halb, 4)}, "sonst": {1.0}}
    pruefe(anteile == soll, f"Vorschubanteile Ø {d_fraeser} in Ø {d_bohrung}: {anteile}")

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
