# Prüft „3D-Schlichten“ (W-006 4.2 Punkt 3): Platte 60 × 60 × 10 mit einer Kuppel (Kugel R 25,
# Mitte (30, 30, −5): Fuß Ø 40 auf z 10, oben z 20). Die Kugelfläche ist eine Freiformfläche, die
# Oberseite der Platte und ihre Seiten nicht. Ein Kugelfräser Ø 6, Grathöhe 0,01: Zeilenabstand
# 0,49; die Spitze nie unter der Platte (z ≥ 10). Im Quader – vorher die Kuppel mit 0,3 Aufmaß –
# liegt danach jede Stelle der Kuppel höchstens 0,04 über ihr und nirgends darunter (nichts ins
# Teil); die Platte daneben bleibt, wie sie war. Mit Aufmaß 0,2 bleiben 0,2 senkrecht zur
# Fläche (auf der Kuppel senkrecht gemessen 0,2 / cos θ). Längs x, längs y, als Spirale, entlang
# der Fläche und äquidistant gerechnet, die schnellste zählt – an der Kuppel entlang der Fläche
# (die Breitenkreise, gleich weit auseinander, flach wie steil: ohne Höhenlinien und Wenden, um
# 5 % schneller als die Spirale), die Spirale schneller als Zeilen; äquidistant Ringe vom Fuß
# nach oben, im Raum gleich weit; im Quader alle so gut wie die Zeilen. Steil/Flach an einer Halbkugel R 15 (am Fuß senkrecht): Mit Höhenlinien, wo es steiler
# ist als 45°, bleibt an der Flanke höchstens 0,045 stehen, entlang der Fläche ebenso, mit Zeilen
# allein mehr als 0,045. Eine Welle am Rand eines Blocks ohne Platte: nirgends ins Teil, auch nicht
# an der Außenkante. In einer Mulde (Halbkugel R 12,5) heben die Höhenlinien am Rand nicht mehr ab
# (B-013). Äquidistant in einer Kavität mit runden Ecken nirgends ins Teil (B-014). An einem Turm
# mit steilen Flanken auch auf den Sätzen zwischen den Punkten nicht, bei jedem Muster; ebenso die
# Runde auf dem Teilboden an einem gewellten Turm (STL). Dann die Operation im Job:
# „3D-Schlichten T3“, Art „schlichten3d“.
import math
import os
import pathlib
import sys
import tempfile
import time
from dataclasses import replace

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import Mesh
import numpy as np
import Part
from Path.Tool.camassets import user_asset_store

from camaddon import fraeserform as ff
from camaddon import hoehenfeld as hf
from camaddon import job_schnittwerte as js
from camaddon import kern
from camaddon import restmaterial as rm
from camaddon import schlichten3d as s3op
from camaddon import schlichten3d_bahn as s3
from camaddon import sprache, stl_teil
from camaddon import uebergabe_werkzeuge as ue
from camaddon import vierachs_flaechen as vf
from camaddon import vierachs_huelle as vh
from camaddon import werkzeuge as wz

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


V = FreeCAD.Vector
sprache.setze_sprache("de")

platte = Part.makeBox(60, 60, 10)
kappe = Part.makeSphere(25, V(30, 30, -5)).common(Part.makeBox(60, 60, 15, V(0, 0, 10)))
teil = platte.fuse(kappe).removeSplitter()
kugel = [f"Face{i + 1}" for i, f in enumerate(teil.Faces) if isinstance(f.Surface, Part.Sphere)]
andere = [f"Face{i + 1}" for i, f in enumerate(teil.Faces) if f"Face{i + 1}" not in kugel]
pruefe(len(kugel) >= 1, f"Kugelflächen: {kugel}")
pruefe(all(s3.ist_freiform(teil, n) for n in kugel), "Kuppel keine Freiformfläche")
pruefe(not any(s3.ist_freiform(teil, n) for n in andere), "Platte als Freiformfläche")

form = ff.kugel(3.0)
abstand = s3.zeilenabstand(form, 0.01)
pruefe(abs(abstand - 2 * math.sqrt(2 * 3 * 0.01 - 0.0001)) < 1e-3, f"Abstand {abstand}")


def werte(**weiter):
    grund = {"form": form, "oben": 20.0, "sicher": 25.0, "vorschub": 1000.0, "eintauchen": 300.0}
    grund.update(weiter)
    return s3.Schlichtwerte(**grund)


t0 = time.time()
bahn = s3.planen(teil, kugel, werte())
print(ascii(f"{bahn.zeilen} Zeilen, {bahn.umlaeufe} Umläufe, {bahn.hoehenlinien} Höhen, "
            f"{bahn.zeit:.2f} min"))  # fmt: skip
print(ascii(f"Rechenzeit {time.time() - t0:.1f} s"))
nur_zeilen = s3.planen(teil, kugel, werte(grenzwinkel=0.0))
pruefe(70 <= nur_zeilen.zeilen <= 100, f"Zeilen {nur_zeilen.zeilen}")
pruefe(not nur_zeilen.spirale, "ohne Steil/Flach eine Spirale – sie hinterließe an Flanken mehr")
pruefe(bahn.z_min >= 10.0 - 1e-6, f"unter der Platte: {bahn.z_min}")
pruefe(bahn.unterkante is None, "Kuppel auf der Platte: Rest an der Unterkante gemeldet")
nur_x = s3.planen(teil, kugel, werte(richtung="x"))
nur_y = s3.planen(teil, kugel, werte(richtung="y"))
spirale = s3.planen(teil, kugel, werte(richtung="spirale"))
flaeche = s3.planen(teil, kugel, werte(richtung="flaeche"))
aequi = s3.planen(teil, kugel, werte(richtung="aequidistant"))
# Äquidistant: Ringe vom Fuß nach oben, im Raum auf der Hüllfläche (Radius 28) gemessen –
# 28 · 0,927 / 0,49 = 53, etwas enger durch die Nachbarn im Raster.
pruefe(
    aequi.aequidistant and 44 <= aequi.zeilen <= 60 and aequi.hoehenlinien == 0,
    f"äquidistant: {aequi.aequidistant}, {aequi.zeilen} Ringe",
)
pruefe(nur_zeilen.hoehenlinien == 0 and spirale.hoehenlinien > 0, "Höhenlinien")
pruefe(nur_x.laengs_x and not nur_y.laengs_x, "Richtung nicht wie verlangt")
pruefe(
    spirale.spirale and not nur_x.spirale and spirale.zeilen == 0 and spirale.umlaeufe > 30,
    f"Spirale: {spirale.spirale}, {spirale.zeilen} Zeilen, {spirale.umlaeufe} Umläufe",
)
# Entlang der Kuppel: die Breitenkreise – der Bogen vom Fuß bis oben (25 · 0,927 = 23,2) durch
# den Abstand 0,49, also etwa 48 Kurven, jede geschlossen und mit dem Material rechts.
pruefe(
    flaeche.flaeche and 40 <= flaeche.zeilen <= 52 and flaeche.hoehenlinien == 0,
    f"entlang der Fläche: {flaeche.flaeche}, {flaeche.zeilen} Kurven",
)
pruefe(
    bahn.zeit <= min(nur_x.zeit, nur_y.zeit, spirale.zeit, flaeche.zeit, aequi.zeit) + 1e-9,
    "nicht die schnellste",
)
pruefe(bahn.flaeche and flaeche.zeit < 0.95 * spirale.zeit, f"Fläche {flaeche.zeit:.2f} min, "
       f"Spirale {spirale.zeit:.2f}")  # fmt: skip
pruefe(spirale.zeit < 0.95 * nur_x.zeit, f"Spirale {spirale.zeit:.2f}, Zeilen {nur_x.zeit:.2f}")
print(ascii(f"Fläche {flaeche.zeit:.2f} min ({flaeche.zeilen} Kurven), äquidistant "
            f"{aequi.zeit:.2f} min ({aequi.zeilen} Ringe), Spirale {spirale.zeit:.2f} min "
            f"({spirale.umlaeufe} Umläufe), längs x {nur_x.zeit:.2f}"))  # fmt: skip
# Die Kreise im Gleichlauf: um die Kuppel im Uhrzeigersinn (von oben), das Material rechts.
pv = [p for p in flaeche.punkte if not p.eilgang]
drehung = sum(
    (a.x - 30) * (b.y - 30) - (a.y - 30) * (b.x - 30)
    for a, b in zip(pv, pv[1:], strict=False)
    if math.hypot(a.x - b.x, a.y - b.y) < 2.0
)
pruefe(drehung < 0, f"entlang der Fläche gegen den Uhrzeigersinn ({drehung:.0f})")
# Zeilen im Winkel (Richtung „winkel“, nur auf Wahl): ohne Höhenlinien laufen die Schnitte unter
# 30° zu X; 0° ist längs X, 90° längs Y – dieselbe Bahn.
im_winkel = s3.planen(teil, kugel, werte(richtung="winkel", winkel=30.0))
nur_winkel = s3.planen(teil, kugel, werte(richtung="winkel", winkel=30.0, grenzwinkel=0.0))
laengen = {}
pv = nur_winkel.punkte
for a, b in zip(pv, pv[1:], strict=False):
    lang = math.hypot(b.x - a.x, b.y - a.y)
    if not b.eilgang and lang > 0.5:
        grad = round(math.degrees(math.atan2(b.y - a.y, b.x - a.x)) % 180.0)
        laengen[grad] = laengen.get(grad, 0.0) + lang
um_30 = sum(v for g, v in laengen.items() if abs(g - 30) <= 2)
pruefe(
    nur_winkel.winkel == 30.0 and um_30 > 0.8 * sum(laengen.values()),
    f"im Winkel 30°: {um_30:.0f} von {sum(laengen.values()):.0f} mm",
)
pruefe(70 <= nur_winkel.zeilen <= 100, f"im Winkel: {nur_winkel.zeilen} Zeilen")
pruefe(im_winkel.hoehenlinien > 0, "im Winkel ohne Höhenlinien (Steil/Flach)")
for grad, gleich in ((0.0, nur_x), (90.0, nur_y), (180.0, nur_x)):
    b_ = s3.planen(teil, kugel, werte(richtung="winkel", winkel=grad))
    pruefe(
        abs(b_.zeit - gleich.zeit) < 1e-9 and b_.laengs_x == gleich.laengs_x,
        f"{grad}°: {b_.zeit:.3f} statt {gleich.zeit:.3f} min",
    )
print(ascii(f"im Winkel 30°: {im_winkel.zeit:.2f} min ({im_winkel.zeilen} Zeilen)"))
# Einseitig: jeder Schnitt längs der Zeile in +x; zurück im Eilgang knapp über dem Teil (nicht
# auf der sicheren Höhe), länger als im Zickzack.
einseitig = s3.planen(teil, kugel, werte(richtung="x", grenzwinkel=0.0, einseitig=True))
pe = einseitig.punkte
rueckwaerts = sum(
    a.x - b.x
    for a, b in zip(pe, pe[1:], strict=False)
    if not b.eilgang and abs(b.y - a.y) < 1e-9 and b.x < a.x - 1e-6
)
zurueck = [b.z for a, b in zip(pe, pe[1:], strict=False) if b.eilgang and b.x < a.x - 1.0]
pruefe(rueckwaerts < 1e-6, f"einseitig: {rueckwaerts:.1f} mm gegen die Richtung geschnitten")
pruefe(
    einseitig.zeilen == nur_zeilen.zeilen and zurueck and max(zurueck) < 25.0 - 1e-6,
    f"einseitig: {einseitig.zeilen} Zeilen, zurück auf {max(zurueck or [0]):.1f}",
)
pruefe(einseitig.zeit > nur_zeilen.zeit, "einseitig nicht länger als im Zickzack")
print(ascii(f"einseitig {einseitig.zeit:.2f} min, Zickzack {nur_zeilen.zeit:.2f} min"))
try:
    s3.planen(teil, andere, werte())
except ValueError as grund:
    pruefe("Keine Freiformfläche" in str(grund), f"ohne Freiform: {grund}")
else:
    pruefe(False, "ohne Freiform: kein Satz")


# --- Im Quader: die Kuppel mit 0,3 Aufmaß, danach fertig ----------------------------------------
netz = vf.vernetze(teil, 0.005).netz


def quader_nach(bahn_, aufmass_vorher=0.3):
    q = rm.Quader(0, 60, 0, 60, 0, 20.5, schritt=0.25)
    soll = hf.hoehen(netz, q.x, q.y)
    q.h[:] = np.minimum(soll + aufmass_vorher, 20.5)
    punkte = bahn_.punkte
    von = [(a.x, a.y, a.z) for a, b in zip(punkte, punkte[1:], strict=False) if not b.eilgang]
    nach = [(b.x, b.y, b.z) for a, b in zip(punkte, punkte[1:], strict=False) if not b.eilgang]
    q.fahre_stuecke(von, nach, form)
    return q, soll


for name, geprueft in (
    ("auto", bahn),
    ("längs x", nur_x),
    ("Spirale", spirale),
    ("äquidistant", aequi),
    ("im Winkel 30°", im_winkel),
    ("einseitig", einseitig),
):
    q, soll = quader_nach(geprueft)
    xs, ys = np.meshgrid(q.x, q.y, indexing="ij")
    r = np.hypot(xs - 30, ys - 30)
    rest = q.h - soll
    kuppel = r < 18.0  # fern vom Fuß
    pruefe(np.max(rest[kuppel]) < 0.04, f"{name}: stehen geblieben {np.max(rest[kuppel]):.3f}")
    pruefe(np.min(rest) > -0.02, f"{name}: ins Teil {np.min(rest):.3f}")
    platte_fern = r > 25.0  # die Platte weit neben der Kuppel: nicht gewählt, nicht gefräst
    pruefe(np.all(np.abs(rest[platte_fern] - 0.3) < 1e-9), f"{name}: Platte angeschnitten")
    print(ascii(f"Kuppel {name}: Rest {np.min(rest[kuppel]):.3f} … {np.max(rest[kuppel]):.3f}"))

# Das Aufmaß gilt senkrecht zur Fläche: auf der Kuppel senkrecht gemessen 0,2 / cos θ, mit
# cos θ = √(25² − r²) / 25 (oben 0,2, bei r 16 schon 0,26).
mit_aufmass = s3.planen(teil, kugel, werte(aufmass=0.2))
q2, _soll = quader_nach(mit_aufmass)
rest2 = q2.h - soll
innen = r < 16.0
erwartet = 0.2 * 25.0 / np.sqrt(625.0 - r[innen] ** 2)
abweichung = rest2[innen] - erwartet
pruefe(
    np.min(abweichung) > -0.02 and np.max(abweichung) < 0.04,
    f"Aufmaß 0,2: {np.min(abweichung):.3f} … {np.max(abweichung):.3f} neben dem Soll",
)

# --- Steil/Flach an der Halbkugel ---------------------------------------------------------------
halb = Part.makeSphere(15, V(30, 30, 10)).common(Part.makeBox(60, 60, 20, V(0, 0, 10)))
teil_h = Part.makeBox(60, 60, 10).fuse(halb).removeSplitter()
kugel_h = [f"Face{i + 1}" for i, f in enumerate(teil_h.Faces) if isinstance(f.Surface, Part.Sphere)]
netz_h = vf.vernetze(teil_h, 0.005).netz
for grenz, richtung in ((0.0, "auto"), (45.0, "x"), (45.0, "flaeche"), (45.0, "aequidistant")):
    bahn_h = s3.planen(
        teil_h, kugel_h, werte(grenzwinkel=grenz, richtung=richtung, oben=25.0, sicher=30.0)
    )
    q_h = rm.Quader(0, 60, 0, 60, 0, 25.5, schritt=0.25)
    soll_h = hf.hoehen(netz_h, q_h.x, q_h.y)
    q_h.h[:] = np.minimum(soll_h + 0.3, 25.5)
    pk = bahn_h.punkte
    q_h.fahre_stuecke(
        [(a.x, a.y, a.z) for a, b in zip(pk, pk[1:], strict=False) if not b.eilgang],
        [(b.x, b.y, b.z) for a, b in zip(pk, pk[1:], strict=False) if not b.eilgang],
        form,
    )
    xs_h, ys_h = np.meshgrid(q_h.x, q_h.y, indexing="ij")
    r_h = np.hypot(xs_h - 30, ys_h - 30)
    rest_h = q_h.h - soll_h
    flanke = rest_h[(r_h > 11) & (r_h < 14)]
    # Bis r 14 (69°): nichts ins Teil – näher am senkrechten Fuß misst das Raster nicht genau.
    name = f"{grenz:g}° {richtung}"
    pruefe(np.min(rest_h[r_h < 14]) > -0.02, f"{name}: ins Teil {np.min(rest_h[r_h < 14]):.3f}")
    pruefe(np.max(rest_h[r_h < 9]) < 0.03, f"{name}: oben {np.max(rest_h[r_h < 9]):.3f}")
    # Bei 69° sind 0,045 senkrecht nach oben 0,016 zur Fläche. Bis 2026-12-26 galten hier 0,035: Die
    # Spitze lag am Hang bis 0,017 zu tief (senkrecht zur Fläche) und nahm den Grat mit weg.
    if richtung in ("flaeche", "aequidistant"):
        pruefe(np.max(flanke) < 0.045, f"{richtung}: Flanke {np.max(flanke):.3f}")
        pruefe(
            (bahn_h.flaeche or bahn_h.aequidistant) and bahn_h.hoehenlinien == 0,
            f"{richtung}: Höhenlinien",
        )
    elif grenz:
        pruefe(np.max(flanke) < 0.045, f"Steil/Flach: Flanke {np.max(flanke):.3f}")
        pruefe(bahn_h.hoehenlinien > 10, f"Höhen {bahn_h.hoehenlinien}")
    else:
        pruefe(np.max(flanke) > 0.045, f"nur Zeilen: Flanke {np.max(flanke):.3f}")
    print(ascii(f"Halbkugel {name}: Flanke {np.max(flanke):.3f}, {bahn_h.zeit:.2f} min"))

# --- Am Rand ohne Platte: nicht über die Kante rollen --------------------------------------------
# Ein Block 60 × 40, oben eine Welle (B-Spline, z 15 ± 4), ohne Platte daneben: Wo die Kugel
# nur noch über die Außenkante rollt, fällt die Hüllfläche fast senkrecht – aus dem Raster
# gerechnet, schnitten Höhenlinien und Spirale dort 0,05 mm in die Seite (an der Kante 0,32
# senkrecht gemessen). Jetzt fahren sie nur, wo der Fräser die Welle innen berührt: in jeder
# Richtung nirgends ins Teil, die Welle fertig.
pole = [
    [V(i * 10.0, j * 10.0, 15.0 + 4.0 * math.sin(i * math.pi / 3) * math.cos(j * math.pi / 4))
     for j in range(5)]
    for i in range(7)
]  # fmt: skip
welle_flaeche = Part.BSplineSurface()
welle_flaeche.interpolate(pole)
block = welle_flaeche.toShape().extrude(V(0, 0, -30)).common(Part.makeBox(60, 40, 40))
block = block.removeSplitter()
welle = [
    f"Face{i + 1}" for i, f in enumerate(block.Faces) if isinstance(f.Surface, Part.BSplineSurface)
]
netz_w = vf.vernetze(block, 0.005).netz
for richtung in ("auto", "spirale", "x", "aequidistant"):
    bahn_w = s3.planen(block, welle, werte(richtung=richtung))
    q_w = rm.Quader(0, 60, 0, 40, 0, 20.5, schritt=0.2)
    soll_w = hf.hoehen(netz_w, q_w.x, q_w.y)
    q_w.h[:] = np.minimum(soll_w + 0.3, 20.5)
    pw = bahn_w.punkte
    q_w.fahre_stuecke(
        [(a.x, a.y, a.z) for a, b in zip(pw, pw[1:], strict=False) if not b.eilgang],
        [(b.x, b.y, b.z) for a, b in zip(pw, pw[1:], strict=False) if not b.eilgang],
        form,
    )
    rest_w = q_w.h - soll_w
    innen_w = rest_w[5:-5, 5:-5]  # 1 mm vom Rand: dort darf die Kugel nicht hin (Radius 3)
    pruefe(np.min(rest_w) > -0.02, f"Welle {richtung}: ins Teil {np.min(rest_w):.3f}")
    pruefe(np.percentile(innen_w, 99) < 0.03, f"Welle {richtung}: Rest {np.max(innen_w):.3f}")
    print(ascii(f"Welle {richtung}: {bahn_w.zeit:.2f} min, ins Teil {np.min(rest_w):.3f}, Rest "
                f"bis {np.percentile(innen_w, 99):.3f} (99 %)"))  # fmt: skip

# --- Eine Mulde: die Höhenlinien am Rand ohne Hübe (B-013) --------------------------------------
# Platte 60 × 60 × 20, darin eine Halbkugel R 12,5 von oben (wie die Mulde im Testteil), die
# Kugel Ø 8: Am oberen Rand berührt die Kugel an den Ecken der Vernetzung die Kante statt der
# Fläche – bis P-2026-10-04-12 zerfiel dort jede Höhenlinie und hob im Vorschub um gut 1 mm ab
# (am Testteil 65 Hübe). Jetzt hebt nur der Übergang zur nächsten Höhe (LUFT).
platte_m = Part.makeBox(60, 60, 20)
mulde = platte_m.cut(Part.makeSphere(12.5, V(30, 30, 20))).removeSplitter()
schale = [
    f"Face{i + 1}"
    for i, f in enumerate(mulde.Faces)
    if isinstance(f.Surface, (Part.Sphere, Part.Toroid)) and f.BoundBox.ZMin < 19.0
]
pruefe(len(schale) >= 1, f"Mulde: {schale}")
w_mulde = s3.Schlichtwerte(
    form=ff.kugel(4.0), oben=20.0, sicher=25.0, vorschub=900.0, eintauchen=270.0
)
b_mulde = s3.planen(mulde, schale, w_mulde)
p = b_mulde.punkte
huebe = sum(
    1
    for a, c in zip(p, p[1:], strict=False)
    if not c.eilgang and c.z - a.z > 0.05 and abs(c.x - a.x) + abs(c.y - a.y) < 1e-9
)
print(
    ascii(f"Mulde: {b_mulde.hoehenlinien} Höhen, {huebe} Hübe im Vorschub, {b_mulde.zeit:.2f} min")
)
pruefe(huebe <= b_mulde.hoehenlinien + 1, f"Mulde: {huebe} Hübe bei {b_mulde.hoehenlinien} Höhen")

# Eine Kavität 50 × 50, 30 tief, senkrechte Ecken R 10, unten eine Rundung R 8 (gewählt), die
# Kugel Ø 6 äquidistant: In den Ecken springt die Hüllfläche an der senkrechten Wand – bilinear
# lag die Kugel dort bis 0,09 mm in der Wand (B-014); jetzt nirgends tiefer als 0,01.
block = Part.makeBox(120, 120, 45)
kav = Part.makeBox(50, 50, 40, V(35, 35, 15))
kav = kav.makeFillet(
    10.0, [e for e in kav.Edges if abs(e.Vertexes[0].Point.z - e.Vertexes[-1].Point.z) > 1]
)
kav = kav.makeFillet(
    8.0, [e for e in kav.Edges if abs(e.BoundBox.ZMax - 15) < 1e-6 and e.BoundBox.ZLength < 1e-6]
)
teil_k = block.cut(kav).removeSplitter()
rund = [f"Face{i + 1}" for i in range(len(teil_k.Faces)) if s3.ist_freiform(teil_k, f"Face{i + 1}")]
b_k = s3.planen(
    teil_k,
    rund,
    s3.Schlichtwerte(form=ff.kugel(3.0), oben=45.0, sicher=50.0, richtung="aequidistant"),
)
tiefste = min(
    teil_k.distToShape(Part.Vertex(V(p.x, p.y, p.z + 3.0)))[0] - 3.0
    for p in b_k.punkte
    if not p.eilgang
)
print(ascii(f"Kavität äquidistant: {len(b_k.punkte)} Punkte, tiefste {tiefste:.4f}"))
pruefe(tiefste > -0.01, f"Kavität: {tiefste:.3f} mm ins Teil (B-014)")
pruefe(len(b_k.punkte) > 3000, f"Kavität: nur {len(b_k.punkte)} Punkte")

# --- Auch zwischen den Bahnpunkten nirgends ins Teil ---------------------------------------------
# A slim tower on a plate, freeform flanks up to 88°: between two correct points at a steep wall, one
# below and one on top, the straight move used to run through the wall (ghost from an STL: 0.23 mm),
# and the contour lines were interpolated into it. Measured along the whole way, not at the points:
# the envelope of the same cutter thinner by `tief` lies above the path only where the real one is
# deeper than that in the part (square to the surface).


def saetze_im_teil(netz, bahn_, duenner, tief, aufmass=0.0):
    """How many moves are deeper than `tief` in the part (plus `aufmass`), probed every 0.1 mm;
    `duenner`: the cutter thinner by `tief`, thicker by `aufmass`."""
    enden = np.array([(p.x, p.y, p.z) for p in bahn_.punkte])
    vorschub = np.array([not p.eilgang for p in bahn_.punkte[1:]])
    von, nach = enden[:-1][vorschub], enden[1:][vorschub]
    n = np.maximum(1, np.ceil(np.linalg.norm(nach - von, axis=1) / 0.1)).astype(int) + 1
    wer = np.repeat(np.arange(len(von)), n)
    t = (np.arange(len(wer)) - np.repeat(np.cumsum(n) - n, n)) / (n - 1)[wer]
    q = von[wer] + t[:, None] * (nach - von)[wer]
    tiefste_spitze = vh.je_stellung(
        netz, (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), duenner, np.zeros(len(q)), q[:, 0], q[:, 1]
    )
    return len(np.unique(wer[tiefste_spitze + aufmass - tief > q[:, 2] + 1e-6]))


umriss = Part.BSplineCurve()
umriss.interpolate(
    [V(x, 0, z) for x, z in ((0, 50), (5, 49), (9, 45), (11, 38), (11.6, 28), (12, 10))]
)
turm = Part.Face(
    Part.Wire([umriss.toShape(), Part.makeLine(V(12, 0, 10), V(0, 0, 10)), Part.makeLine(V(0, 0, 10), V(0, 0, 50))])
).revolve(V(), V(0, 0, 1), 360)  # fmt: skip
turm.translate(V(30, 30, 0))
teil_t = Part.makeBox(60, 60, 10).fuse(turm).removeSplitter()
flanke_t = [
    f"Face{i + 1}" for i in range(len(teil_t.Faces)) if s3.ist_freiform(teil_t, f"Face{i + 1}")
]
netz_t = vf.vernetze(teil_t, s3.TOLERANZ_NETZ).netz
TIEF = 0.01
for was, fraeser, duenner, weiter in (
    ("Kugel, äquidistant", ff.kugel(3.0), ff.kugel(2.99), {"richtung": "aequidistant"}),
    ("Kugel, Zeilen", ff.kugel(3.0), ff.kugel(2.99), {"richtung": "x"}),
    ("Kugel, Spirale", ff.kugel(3.0), ff.kugel(2.99), {"richtung": "spirale"}),
    ("Kugel, Fläche entlang", ff.kugel(3.0), ff.kugel(2.99), {"richtung": "flaeche"}),
    ("Kugel, Aufmaß 0,2", ff.kugel(3.0), ff.kugel(3.19), {"richtung": "aequidistant", "aufmass": 0.2}),
    ("Torus", ff.torus(3.0, 1.0), ff.torus(2.99, 0.99), {"richtung": "aequidistant"}),
    ("Torus, Zeilen", ff.torus(3.0, 1.0), ff.torus(2.99, 0.99), {"richtung": "x"}),
    ("Schaft", ff.scheibe(3.0), ff.scheibe(2.99), {"richtung": "aequidistant", "grathoehe": 0.3}),
):  # fmt: skip
    t0 = time.time()
    b_turm = s3.planen(
        teil_t, flanke_t, werte(form=fraeser, oben=50.0, sicher=55.0, unterkante=False, **weiter)
    )
    dauer = time.time() - t0
    im_teil = saetze_im_teil(netz_t, b_turm, duenner, TIEF, weiter.get("aufmass", 0.0))
    print(ascii(f"Turm {was}: {im_teil} von {len(b_turm.punkte)} Sätzen tiefer als {TIEF} im Teil, "
                f"{b_turm.zeit:.2f} min, gerechnet in {dauer:.1f} s"))  # fmt: skip
    pruefe(im_teil == 0, f"Turm {was}: {im_teil} Sätze tiefer als {TIEF} mm im Teil")
im_teil = saetze_im_teil(
    vf.vernetze(teil_k, s3.TOLERANZ_NETZ).netz, b_k, ff.kugel(3.0 - TIEF), TIEF
)
print(ascii(f"Kavität: {im_teil} Sätze tiefer als {TIEF} im Teil"))
pruefe(im_teil == 0, f"Kavität: {im_teil} Sätze tiefer als {TIEF} mm im Teil")

# --- Leaving out what other rings finish anyway (Schlichtwerte.entbehrlich) ------------------------
# At the steep flanks of the tower the rings lie hundredths of a millimetre side by side. Checked
# with samples of its own on the exact surfaces (not those of the kernel): what stays along the
# normal, against stations every 0.05 mm on both paths. Without a kernel that knows operation 39,
# with a torus cutter or for rows: the path as it is.


def rest_auf_der_flanke(proben, normalen, bahn_, radius):
    """What the ball leaves on each sample along its normal (0.3: it never came near)."""
    enden = np.array([(p.x, p.y, p.z + radius) for p in bahn_.punkte])
    vorschub = np.array([not p.eilgang for p in bahn_.punkte[1:]])
    von, nach = enden[:-1][vorschub], enden[1:][vorschub]
    n = np.maximum(1, np.ceil(np.linalg.norm(nach - von, axis=1) / 0.05)).astype(int) + 1
    wer = np.repeat(np.arange(len(von)), n)
    t = (np.arange(len(wer)) - np.repeat(np.cumsum(n) - n, n)) / (n - 1)[wer]
    mitten = von[wer] + t[:, None] * (nach - von)[wer]
    mitten = mitten[np.argsort(mitten[:, 2])]
    rest = np.full(len(proben), 0.3)
    for i, (p, normale) in enumerate(zip(proben, normalen, strict=True)):
        a, b = np.searchsorted(mitten[:, 2], (p[2] - 0.1, p[2] + radius + 0.3))
        d = mitten[a:b] - p
        d = d[(np.abs(d[:, 0]) < radius + 0.3) & (np.abs(d[:, 1]) < radius + 0.3)]
        laengs = d @ normale
        quer = np.einsum("ij,ij->i", d, d) - laengs**2
        gut = (quer < radius**2) & (laengs > 0)
        if gut.any():
            rest[i] = min(0.3, float(np.min(laengs[gut] - np.sqrt(radius**2 - quer[gut]))))
    return rest


w_ohne = werte(form=ff.kugel(3.0), oben=50.0, sicher=55.0, richtung="aequidistant")
ringe = s3.planen(teil_t, flanke_t, w_ohne)
pruefe(ringe.entbehrlich == 0.0, "ohne Haken etwas ausgelassen")
t0 = time.time()
kurz = s3.planen(teil_t, flanke_t, replace(w_ohne, entbehrlich=True))
dauer = time.time() - t0
if kern.kennt_entbehrlich():
    zufall = np.random.default_rng(1226)
    proben, normalen = [], []
    for name in flanke_t:
        f = teil_t.getElement(name)
        u0, u1, v0, v1 = f.ParameterRange
        for u, v in zufall.uniform((u0, v0), (u1, v1), (3000, 2)):
            n = f.normalAt(u, v)
            if n.z > 0.0:
                proben.append(tuple(f.valueAt(u, v)))
                normalen.append(tuple(n))
    proben, normalen = np.array(proben), np.array(normalen)
    vorher = rest_auf_der_flanke(proben, normalen, ringe, 3.0)
    nachher = rest_auf_der_flanke(proben, normalen, kurz, 3.0)
    mehr = nachher - vorher
    im_teil = saetze_im_teil(netz_t, kurz, ff.kugel(3.0 - TIEF), TIEF)
    print(ascii(f"Doppelte Wege: {ringe.zeit:.2f} → {kurz.zeit:.2f} min, gerechnet in {dauer:.1f} s, "
                f"{len(proben)} Proben, höchstens {mehr.max():.4f} mm mehr, {im_teil} im Teil"))  # fmt: skip
    pruefe(
        len(proben) > 2000 and np.median(vorher) < 0.02, "Doppelte Wege: die Proben taugen nichts"
    )
    pruefe(kurz.zeit < 0.9 * ringe.zeit, f"Doppelte Wege: {ringe.zeit:.2f} → {kurz.zeit:.2f} min")
    pruefe(
        abs(kurz.entbehrlich - (ringe.zeit - kurz.zeit)) < 1e-9, "Doppelte Wege: falsche Minuten"
    )
    pruefe(mehr.max() < 0.01, f"Doppelte Wege: {mehr.max():.4f} mm mehr Rest")
    pruefe(im_teil == 0, f"Doppelte Wege: {im_teil} Sätze im Teil")
else:
    print("Doppelte Wege: der Kern kennt Rechnung 39 nicht – nur der Rückfall geprüft")
    pruefe(kurz.punkte == ringe.punkte, "Doppelte Wege ohne Kern: eine andere Bahn")
for was, weiter in (
    ("Zeilen", {"richtung": "x"}),
    ("Torus", {"form": ff.torus(3.0, 1.0), "grathoehe": 0.05}),
):
    w_wie = replace(w_ohne, **weiter)
    pruefe(
        s3.planen(teil_t, flanke_t, replace(w_wie, entbehrlich=True)).punkte
        == s3.planen(teil_t, flanke_t, w_wie).punkte,
        f"Doppelte Wege, {was}: nicht dieselbe Bahn",
    )

# Eine Tasche 60 × 40 × 15 mit senkrechten Wänden, unten eine Rundung R 3 (gewählt), der scharfe
# Schaftfräser Ø 12: Fällt die Stelle hinter dem Zeilenende genau auf die Wand, war ihre Höhe die
# Oberkante der Tasche – jede Zeile fuhr 13 mm an der fertigen Wand hoch und wieder hinab
# (2026-12-25). Eine gewählte Fläche, die schon vorher so steil steigt, behält ihr letztes Stück.
tasche = Part.makeBox(100, 80, 40, V(-50, -40, -41)).cut(Part.makeBox(60, 40, 15, V(-30, -20, -16)))
tasche = tasche.makeFillet(
    3.0,
    [
        e
        for e in tasche.Edges
        if abs(e.BoundBox.ZMax + 16) < 1e-6 and abs(e.BoundBox.ZMin + 16) < 1e-6
    ],
)
unten_rund = [
    f"Face{i + 1}" for i in range(len(tasche.Faces)) if s3.ist_freiform(tasche, f"Face{i + 1}")
]
b_t = s3.planen(
    tasche,
    unten_rund,
    s3.Schlichtwerte(form=ff.scheibe(6.0), oben=0.0, sicher=3.0, richtung="x", vorschub=1000.0),
)
pt = b_t.punkte
hinauf = sum(
    1
    for a, b in zip(pt, pt[1:], strict=False)
    if not b.eilgang and b.z - a.z > 5.0 and 1e-6 < math.hypot(b.x - a.x, b.y - a.y) < 0.5
)
print(ascii(f"Tasche mit Bodenrundung: {hinauf} Zeilen die Wand hinauf, {b_t.zeit:.2f} min"))
pruefe(hinauf == 0, f"Bodenrundung: {hinauf} Zeilen klettern die Taschenwand hinauf")
an_der_wand = np.array([True, True, True, False, False])
for hoehen, bis in (
    ([0.0, 0.05, 0.2, 13.0, 13.0], 2),  # eine Wand hinter dem Ende der Rundung
    ([0.0, 1.42, 2.84, 4.26, 4.26], 3),  # die gewählte Fläche steht 82° steil
    ([0.0, -0.1, -0.2, -0.3, -0.4], 3),
):
    lauf = s3._laeufe(an_der_wand, np.array(hoehen), 0.2)
    pruefe(lauf == [(0, bis)], f"Zeilenende bei {hoehen}: {lauf}")

# --- Die Operation im Job -----------------------------------------------------------------------
import Path.Main.Job as PathJob

t3 = wz.Werkzeug(
    nummer=3,
    name="Kugel 6",
    art=wz.KUGELFRAESER,
    durchmesser=6.0,
    schneiden=2,
    schneidenlaenge=12.0,
    schneidstoff=wz.VHM,
)
t3.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.SCHLICHTEN, ae=0.3, ap=0.3, vc=150.0, fz=0.05)]
user_asset_store.set_dir(pathlib.Path(tempfile.mkdtemp()))
ue.uebergeben(wz.Bibliothek([wz.standardwerkzeug(), t3]))
doc = FreeCAD.newDocument("Kuppel")
objekt = doc.addObject("Part::Feature", "Teil")
objekt.Shape = teil
doc.recompute()
job = PathJob.Create("Job", [objekt])
job.Stock.ExtZpos = 0.0
doc.recompute()
tc = js.controller_ohne_transaktion(doc, job, t3, t3.schnittwerte[wz.ALLE][0])
doc.recompute()
op = s3op.lege_an(job, tc, 0.01, flaechen=kugel)
doc.recompute()
pruefe(op.Label == "3D-Schlichten T3", f"Name {op.Label}")
pruefe(
    op.Zeilen == bahn.zeilen and op.Umlaeufe == bahn.umlaeufe,
    f"Zeilen {op.Zeilen}, Umläufe {op.Umlaeufe} statt {bahn.zeilen}, {bahn.umlaeufe}",
)
pruefe(abs(float(op.FinalDepth) - 10.0) < 1e-6, f"Endtiefe {float(op.FinalDepth)}")
pruefe(js.operationsart(op) == "schlichten3d", f"Art {js.operationsart(op)}")
print(ascii(f"Operation: {len(op.Path.Commands)} Befehle"))

# --- Aus der Sicherheitsprüfung vom 2026-11-13 ----------------------------------------------------
# (Die Fälle am Teil – niedrige Wand, Rippe, Torus auf der Kuppel – misst der Zweifler exakt mit
# distToShape: ~/freecad_cam/wip/pruefung_1113b/schlichten3dz/. Hier die beiden Regeln für sich.)
# 1. Eine Lücke in der Zeile wird nur durchfahren, wenn die Hüllfläche darin nicht nach unten
# knickt: Über einer Kante rollt die Kugel mit 1/R, die Sehne läge darunter (0,05 mm in der Rippe).
stellen = np.arange(40) * 0.2
maske_l = np.ones(40, dtype=bool)
maske_l[15:25] = False  # eine Lücke von 2 mm
glatt_z = np.full(40, 5.0)
pruefe(
    s3._laeufe(maske_l, glatt_z, 0.2) == [(0, 39)],
    f"glatte Lücke: {s3._laeufe(maske_l, glatt_z, 0.2)}",
)
# Eine Kante in der Lücke: die Hüllfläche steigt an und fällt wieder, mit einem Knick nach unten.
kante_z = 5.0 + np.maximum(0.0, 1.5 - np.abs(stellen - 4.0))
laeufe_k = s3._laeufe(maske_l, kante_z, 0.2)
pruefe(len(laeufe_k) == 2, f"Lücke über einer Kante durchfahren: {laeufe_k}")
fuss_z = 5.0 + 0.05 * (stellen - 4.0) ** 2  # nach oben gewölbt (der Fuß einer Kuppel): harmlos
pruefe(s3._laeufe(maske_l, fuss_z, 0.2) == [(0, 39)], "Lücke am Kuppelfuß nicht mehr durchfahren")
# 2. Der Zeilenabstand des Torusfräsers kommt aus seiner Eckrundung, nicht aus der ebenen Stirn
# (R 3 / r 1, Grathöhe 0,01: 0,28 statt 4,28 mm – auf einer Kuppel blieben sonst bis 1,6 mm stehen).
torus = ff.torus(3.0, 1.0)
pruefe(
    abs(s3.zeilenabstand(s3._gewoelbt(torus), 0.01) - s3.zeilenabstand(ff.kugel(1.0), 0.01)) < 1e-9
    and s3.zeilenabstand(s3._gewoelbt(torus), 0.01) < 0.3,
    f"Torus: Zeilenabstand {s3.zeilenabstand(s3._gewoelbt(torus), 0.01):.3f}",
)
pruefe(s3._gewoelbt(ff.kugel(3.0)).radius == 3.0, "Kugel: Form verändert")

# --- Nie unter den Teilboden (B-033) -------------------------------------------------------------
# Eine Kuppel R 40, die am Teilboden endet: Die Kugel rollte über die Unterkante, die Spitze neben
# dem Teil bis 1,4 mm unter dem Boden (Ø 12: 3,0 mm), auf über 700 mm Weg – dort stehen Backen und
# Unterlagen. Manuel, 2026-11-14: „der teilboden darf nicht überfahren werden es müssen dann reste
# bleiben“. In jeder Richtung: kein Punkt darunter, die Kugel nirgends im Teil, und bis an den
# Boden heran wird gefräst.
kappe = Part.makeSphere(40, V(0, 0, -20)).common(Part.makeBox(100, 100, 25, V(-50, -50, 0)))
kappe_f = [f"Face{i + 1}" for i, f in enumerate(kappe.Faces) if isinstance(f.Surface, Part.Sphere)]
for richtung, radius in (("auto", 3.0), ("auto", 6.0), ("x", 3.0), ("aequidistant", 3.0), ("flaeche", 3.0)):  # fmt: skip
    w_k = s3.Schlichtwerte(
        form=ff.kugel(radius), oben=21.0, sicher=26.0, richtung=richtung, vorschub=900.0
    )
    b_boden = s3.planen(kappe, kappe_f, w_k)
    tiefste_z = min(p.z for p in b_boden.punkte)
    schnitt = [p for p in b_boden.punkte if not p.eilgang]
    im_teil = min(
        kappe.distToShape(Part.Vertex(V(p.x, p.y, p.z + radius)))[0] - radius
        for p in schnitt[:: max(1, len(schnitt) // 300)]
    )
    print(ascii(f"Teilboden, {richtung}, R {radius:g}: tiefste Spitze {tiefste_z:+.3f}, "
                f"Kugel-Teil {im_teil:+.4f}, {b_boden.zeit:.2f} min"))  # fmt: skip
    pruefe(tiefste_z >= -1e-6, f"Teilboden, {richtung}, R {radius:g}: Spitze bei {tiefste_z:.3f}")
    pruefe(b_boden.z_min >= -1e-6, f"Teilboden, {richtung}: z_min {b_boden.z_min:.3f}")
    pruefe(tiefste_z <= 0.6, f"Teilboden, {richtung}: nur bis {tiefste_z:.3f} gefräst")
    pruefe(im_teil > -0.02, f"Teilboden, {richtung}: Kugel {im_teil:.4f} im Teil")
    # Der Rest an der Unterkante, den der Assistent zeigt: Die Kugel r berührt die Kuppel (n_z am
    # Fuß 0,5) zuletzt bei z = r/2 ÷ (1 + r/40) – Ø 6: 1,40 mm, Ø 12: 2,61; im Raster 0,25 bis
    # 0,2 mm mehr. Die Linien um ihn liegen am Fuß (r 34,64; bis ein Rasterschritt daneben) zwischen
    # Boden und dieser Höhe.
    uk = b_boden.unterkante
    gerechnet = radius / 2 / (1 + radius / 40)
    pruefe(
        uk is not None and gerechnet - 0.05 < uk.hoehe < gerechnet + 0.25 and uk.dicke > 0.1,
        f"Unterkante, {richtung}, R {radius:g}: {uk and (uk.hoehe, uk.dicke)}, {gerechnet:.2f}",
    )
    if uk is not None:
        ecken = [e for linie in uk.linien for e in linie]
        r_l = [math.hypot(e[0], e[1]) for e in ecken]
        pruefe(
            uk.linien and min(r_l) > 30.0 and max(r_l) < 34.64 + 0.55
            and all(-1e-9 <= e[2] <= uk.hoehe + 1e-9 for e in ecken),
            f"Unterkante, {richtung}: Linien r {min(r_l, default=0):.2f}…{max(r_l, default=0):.2f}",
        )  # fmt: skip
# Ohne die Grenze (boden weit unten) ginge sie darunter – die Prüfung prüft etwas.
b_ohne = s3.planen(
    kappe, kappe_f,
    s3.Schlichtwerte(form=ff.kugel(3.0), oben=21.0, sicher=26.0, richtung="x", boden=-1e9),
)  # fmt: skip
pruefe(min(p.z for p in b_ohne.punkte) < -1.0, "Teilboden: ohne die Grenze nicht darunter")

# --- Zum Schluss eine Runde auf dem Teilboden (Haken, vorbelegt aus) ----------------------------
# Die Zeilen enden am letzten Rasterpunkt über dem Boden, unterschiedlich weit darüber; die Runde
# fährt die Kugel einmal mit der Spitze genau auf dem Boden um den Fuß (die Kugel r 3 berührt die
# Kuppel dort zuletzt: Mitte bei ρ = √(43² − 23²) = 36,33). Ohne Haken bleibt die Bahn Satz für
# Satz; mit ihm kommt die Runde dazu: nie unter den Boden, nie ins Teil (auch nicht beim Eintauchen
# daneben), im Quader am Fuß weniger Rest (gemessen 0,82 → 0,53 mm), die Anzeige ebenso.
w_r = s3.Schlichtwerte(form=form, oben=21.0, sicher=26.0, vorschub=900.0, eintauchen=300.0)
ohne_r = s3.planen(kappe, kappe_f, w_r)
mit_r = s3.planen(kappe, kappe_f, s3.Schlichtwerte(**{**w_r.__dict__, "bodenrunde": True}))
neu_r = mit_r.punkte[len(ohne_r.punkte) :]
pruefe(
    mit_r.punkte[: len(ohne_r.punkte)] == ohne_r.punkte and ohne_r.bodenrunden == 0,
    "Runde: die Bahn davor nicht Satz für Satz wie ohne",
)
pruefe(mit_r.bodenrunden == 1, f"Runde: {mit_r.bodenrunden} Runden statt einer")
schnitt_r = [p for p in neu_r if not p.eilgang]
radien = [math.hypot(p.x, p.y) for p in schnitt_r]
pruefe(
    all(-1e-9 <= p.z <= 0.01 for p in schnitt_r) and min(radien) > 36.2 and max(radien) < 37.4,
    f"Runde: z {min(p.z for p in schnitt_r):.4f}…{max(p.z for p in schnitt_r):.4f}, "
    f"r {min(radien):.2f}…{max(radien):.2f}",
)
im_teil_r = min(kappe.distToShape(Part.Vertex(V(p.x, p.y, p.z + 3.0)))[0] - 3.0 for p in schnitt_r)
pruefe(im_teil_r > -0.01, f"Runde: Kugel {im_teil_r:.4f} im Teil")
tauchen = [p for p in neu_r if p.eintauchen]
pruefe(
    len(tauchen) == 1
    and kappe.distToShape(Part.Vertex(V(tauchen[0].x, tauchen[0].y, 3.0)))[0] > 3.5,
    "Runde: nicht neben der Kuppel eingetaucht",
)
pruefe(
    mit_r.unterkante.dicke < ohne_r.unterkante.dicke - 0.05,
    f"Runde: Anzeige {ohne_r.unterkante.dicke:.3f} → {mit_r.unterkante.dicke:.3f}",
)
netz_r = vf.vernetze(kappe, 0.005).netz
fuss = {}
for name, b_r in (("ohne", ohne_r), ("mit", mit_r)):
    q_r = rm.Quader(25, 40, -8, 8, 0, 21, schritt=0.1)
    p_r = b_r.punkte
    q_r.fahre_stuecke(
        [(a.x, a.y, a.z) for a, b in zip(p_r, p_r[1:], strict=False) if not b.eilgang],
        [(b.x, b.y, b.z) for a, b in zip(p_r, p_r[1:], strict=False) if not b.eilgang],
        form,
    )
    soll_r = hf.hoehen(netz_r, q_r.x, q_r.y)
    am_fuss = (soll_r > hf.KEIN_TREFFER / 2) & (soll_r <= 6.0)
    fuss[name] = float(np.max(q_r.h[am_fuss] - soll_r[am_fuss]))
    pruefe(np.min(q_r.h[am_fuss] - soll_r[am_fuss]) > -0.02, f"Runde {name}: ins Teil")
print(ascii(f"Runde: {ohne_r.zeit:.2f} → {mit_r.zeit:.2f} min, am Fuß höchstens {fuss['ohne']:.3f} "
            f"→ {fuss['mit']:.3f} mm"))  # fmt: skip
pruefe(fuss["mit"] < fuss["ohne"] - 0.15, f"Runde: am Fuß {fuss}")
pruefe(mit_r.zeit < ohne_r.zeit + 0.6, f"Runde: {ohne_r.zeit:.2f} → {mit_r.zeit:.2f} min")
# Ohne Rest an der Unterkante (die Kuppel auf der Platte) fährt sie nirgends: dieselbe Bahn.
auf_platte = s3.planen(teil, kugel, werte(bodenrunde=True))
pruefe(
    auf_platte.bodenrunden == 0 and auf_platte.punkte == bahn.punkte,
    "Runde: auf der Platte nicht dieselbe Bahn",
)
pruefe(op.Bodenrunde is False, "Operation: Runde auf dem Teilboden nicht vorbelegt aus")
pruefe(op.Entbehrlich is False, "Operation: doppelte Wege nicht vorbelegt behalten")
# The round along its whole way, not only at its points: a wavy, twisted tower without a plate (STL,
# rounded head, 3° wall down to the floor of the part). The corners of the round were interpolated
# between two raster nodes – the straight moves cut up to 0.15 mm into the wall, and where the wall
# hangs over, the ball climbed it by many millimetres and came down again (2026-12-26).


def gewellter_turm():
    """The shape (Part.Shape) of the tower from an STL, all its faces, its document."""
    hoch, rund, t = 12.0, 180, np.linspace(0.0, 1.0, 9)[:-1]
    z = np.linspace(hoch, 0.0, 24)
    ringe_t = []
    for a in np.linspace(0.0, 2.0 * math.pi, rund + 1):
        r = 10.0 + 2.0 * np.cos(5.0 * a + 0.08 * z) + (hoch - z) * math.tan(math.radians(3.0))
        rr = np.concatenate([r[0] * t, r, [0.0]])
        zz = np.concatenate([hoch + 3.0 * np.sqrt(1.0 - t**2), z, [0.0]])
        ringe_t.append(np.column_stack([rr * math.cos(a), rr * math.sin(a), zz]))
    g = np.array(ringe_t)
    g[-1] = g[0]
    a, b, c, d = g[:-1, :-1], g[1:, :-1], g[1:, 1:], g[:-1, 1:]
    ecken = np.concatenate([np.stack(e, 2).reshape(-1, 3, 3) for e in ((a, c, b), (a, d, c))])
    quer_t = np.cross(ecken[:, 1] - ecken[:, 0], ecken[:, 2] - ecken[:, 0])
    ecken = ecken[np.linalg.norm(quer_t, axis=1) > 1e-9]
    dok_t = FreeCAD.newDocument("Turm")
    netzobjekt = dok_t.addObject("Mesh::Feature", "Turm")
    netzobjekt.Mesh = Mesh.Mesh(ecken.tolist())
    koerper_t, bericht = stl_teil.koerper_aus_netz(dok_t, netzobjekt)
    pruefe(bericht.geschlossen, "Turm aus dem STL nicht geschlossen")
    form_t = koerper_t.Shape
    return form_t, [f"Face{i + 1}" for i in range(form_t.countElement("Face"))], dok_t


turm_s, flaechen_s, dok_t = gewellter_turm()
netz_s = vf.vernetze(turm_s, s3.TOLERANZ_NETZ).netz
for radius, aufmass in ((3.0, 0.0), (3.0, 0.3), (1.5, 0.0), (1.5, 0.3)):
    w_s = s3.Schlichtwerte(form=ff.kugel(radius), oben=15.0, sicher=20.0, vorschub=900.0, aufmass=aufmass,
                           eintauchen=300.0, richtung="x", grathoehe=0.05)  # fmt: skip
    ohne_s = s3.planen(turm_s, flaechen_s, w_s)
    mit_s = s3.planen(turm_s, flaechen_s, replace(w_s, bodenrunde=True))
    anzahl = len(ohne_s.punkte)
    nur_runde = replace(mit_s, punkte=mit_s.punkte[anzahl - 1 :])
    im_teil = saetze_im_teil(netz_s, nur_runde, ff.kugel(radius + aufmass - TIEF), TIEF, aufmass)
    hoch_s = max(p.z for p in nur_runde.punkte[1:] if not p.eilgang)
    was = f"Runde am gewellten Turm, Ø {2 * radius:g}, Aufmaß {aufmass:g}"
    print(ascii(f"{was}: {mit_s.bodenrunden} Runden, {im_teil} von {len(nur_runde.punkte)} Sätzen "
                f"tiefer als {TIEF} im Teil, bis z {hoch_s:.2f}"))  # fmt: skip
    pruefe(mit_s.bodenrunden > 0 and mit_s.punkte[:anzahl] == ohne_s.punkte, f"{was}: Bahn davor")
    pruefe(im_teil == 0, f"{was}: {im_teil} Sätze tiefer als {TIEF} mm im Teil")
    pruefe(hoch_s < 0.2, f"{was}: steigt bis z {hoch_s:.2f} die Wand hinauf")
    pruefe(
        abs(mit_s.bodenrunde_minuten - (mit_s.zeit - ohne_s.zeit)) < 1e-9,
        f"{was}: {mit_s.bodenrunde_minuten:.3f} min statt {mit_s.zeit - ohne_s.zeit:.3f}",
    )
FreeCAD.closeDocument(dok_t.Name)

# Eintauchen und Ausfahren neben der Runde nicht in eine nicht gewählte Wand hinter dem Raster
# (Gegenprüfung 2026-11-21): eine Rippe 40 × 10 × 12 mit 80° Entformschräge (gewählt) zwischen zwei
# senkrechten, nicht gewählten Rippen, am Fuß Spalt d, über Querstege verbunden. Das Raster reicht
# bis zum Kasten der Schrägen ± R; die Stelle 1 mm neben der Runde lag dahinter, die Kugel tauchte
# bis 0,28 mm in die Wand ein (d 6,2) und fuhr dort im Eilgang hinauf. Jetzt jeder neue Satz, auch
# Eintauchen und Eilgang, alle 0,1 mm: Kugel mit Schaft nie im Teil. Im groben Raster der Vorschau
# sieht die Unterkante dort keinen Rest – die Flächen erreichen den Boden trotzdem (für den Haken).


def kamm(d):
    e = 12.0 / math.tan(math.radians(80.0))
    unten = Part.makePolygon(
        [V(-20, -5, 0), V(20, -5, 0), V(20, 5, 0), V(-20, 5, 0), V(-20, -5, 0)]
    )
    oben = Part.makePolygon(
        [V(-20 + e, -5 + e, 12), V(20 - e, -5 + e, 12), V(20 - e, 5 - e, 12),
         V(-20 + e, 5 - e, 12), V(-20 + e, -5 + e, 12)]
    )  # fmt: skip
    rippe = Part.makeLoft([unten, oben], True)
    weitere = [
        Part.makeBox(52, 4, 12, V(-26, -5 - d - 4, 0)),
        Part.makeBox(52, 4, 12, V(-26, 5 + d, 0)),
        Part.makeBox(4, 2 * (5 + d + 4), 12, V(-30, -5 - d - 4, 0)),
        Part.makeBox(4, 2 * (5 + d + 4), 12, V(26, -5 - d - 4, 0)),
        Part.makeBox(4, 10 + 2 * d + 2, 2, V(-2, -5 - d - 1, 10)),
    ]
    k = rippe.fuse(weitere).removeSplitter()
    schraegen = [
        f"Face{i + 1}"
        for i, f in enumerate(k.Faces)
        if f.BoundBox.XMin >= -20.01 and f.BoundBox.XMax <= 20.01 and f.BoundBox.YMin >= -5.01
        and f.BoundBox.YMax <= 5.01 and f.BoundBox.ZMax - f.BoundBox.ZMin > 1.0
    ]  # fmt: skip
    return k, schraegen


def mit_schaft_frei(k, p, r=3.0):
    achse = Part.Edge(Part.LineSegment(V(p[0], p[1], p[2] + r), V(p[0], p[1], p[2] + r + 60)))
    return k.distToShape(achse)[0] - r


for d in (6.2, 6.3, 6.4):
    k, schraegen = kamm(d)
    w_k = s3.Schlichtwerte(form=ff.kugel(3.0), oben=13.0, sicher=18.0, vorschub=900.0,
                           eintauchen=300.0)  # fmt: skip
    ohne_k = s3.planen(k, schraegen, w_k)
    mit_k = s3.planen(k, schraegen, s3.Schlichtwerte(**{**w_k.__dict__, "bodenrunde": True}))
    neu_k = mit_k.punkte[len(ohne_k.punkte) - 1 :]
    proben = []
    for a, b in zip(neu_k, neu_k[1:], strict=False):
        n = max(1, int(math.ceil(math.dist((a.x, a.y, a.z), (b.x, b.y, b.z)) / 0.1)))
        proben += [
            (a.x + (b.x - a.x) * t / n, a.y + (b.y - a.y) * t / n, a.z + (b.z - a.z) * t / n)
            for t in range(n + 1)
        ]
    frei_k = min(mit_schaft_frei(k, p) for p in proben)
    pruefe(
        mit_k.bodenrunden > 0 and frei_k > -0.01 and min(p[2] for p in proben) > -1e-9,
        f"Runde am Kamm d {d}: {mit_k.bodenrunden} Runden, Kugel mit Schaft {frei_k:.4f} im Teil",
    )
grob_k = s3.planen(
    k, schraegen, s3.Schlichtwerte(**{**w_k.__dict__, "schritt": 0.5, "raster": 0.5})
)
pruefe(
    grob_k.boden_erreicht and ohne_k.boden_erreicht and not auf_platte.boden_erreicht,
    f"Boden erreicht: Vorschau {grob_k.boden_erreicht}, Kuppel auf der Platte "
    f"{auf_platte.boden_erreicht}",
)

# Fräser mit scharfer Ecke (Schaftfräser) auf geneigter Fläche: Zeile an Zeile bleibt eine Treppe,
# ihre Stufen ragen um Abstand × sin(Neigung) über die Fläche – der Abstand folgt daraus. An Manuels
# „testteil schräge“ plante das 3D-Schlichten sonst 2 Zeilen über die ganze Leiste (2026-12-12).
_ecken = np.array([(0.0, 0.0, 0.0), (10.0, 0.0, 0.0), (10.0, 10.0, 10.0), (0.0, 10.0, 10.0)])
_schraeg45 = (_ecken, np.array([(0, 1, 2), (0, 2, 3)]), np.zeros(2, dtype=np.int64))
_eben = (_ecken * (1.0, 1.0, 0.0), _schraeg45[1], _schraeg45[2])
_weit = s3.zeilenabstand(ff.scheibe(6.0), 0.1)
_a = s3._abstand_scharfe_ecke(ff.scheibe(6.0), 0.1, _schraeg45, _weit)
pruefe(abs(_a - 0.1 / math.sin(math.radians(45))) < 1e-9, f"Schaftfräser auf 45°: Abstand {_a}")
pruefe(
    s3._abstand_scharfe_ecke(ff.scheibe(6.0), 0.1, _eben, _weit) == _weit,
    "Schaftfräser auf ebener Fläche: Abstand geändert",
)
for _form in (ff.kugel(6.0), ff.torus(6.0, 3.0)):
    pruefe(
        s3._abstand_scharfe_ecke(_form, 0.1, _schraeg45, 1.23) == 1.23,
        "Kugel/Torus: Abstand von der scharfen Ecke geändert",
    )

# Tasche 60 × 40 × 15 mit Bodenrundung im Radius der Kugel: Zeilen gibt es dort keine, bis 0.464.0
# hieß es „nichts zu fräsen“ (SchonWeg – der Assistent nahm den Haken weg), die Rundung stand voll da.
# Jetzt zum Schluss ein Zug je Rundung; in R 2 bleiben 0,41 mm, das steht an der Bahn. Neben einer
# Kuppel, die die Zeilen schlichten, bleiben deren Sätze, wie sie waren.
from camaddon import bahn as bn
from camaddon import bleistift_bahn as bs
from camaddon import empfehlung as em
from camaddon import materialstand as mst


def tasche_mit(radius, mit_kuppel=False):
    koerper = Part.makeBox(60, 40, 15, V(-30, -20, -16))
    t = Part.makeBox(100, 80, 40, V(-50, -40, -41)).cut(koerper)
    t = t.makeFillet(
        radius,
        [
            k
            for k in t.Edges
            if abs(k.BoundBox.ZMin + 16) < 1e-6 and abs(k.BoundBox.ZMax + 16) < 1e-6
        ],
    )
    if mit_kuppel:
        t = t.fuse(Part.makeSphere(8, V(0, 0, -19)).common(koerper)).removeSplitter()
    alle = [f"Face{i + 1}" for i in range(len(t.Faces))]
    frei = [n for n in alle if s3.ist_freiform(t, n)]
    kugeln = [n for n in frei if isinstance(t.Faces[int(n[4:]) - 1].Surface, Part.Sphere)]
    return t, frei, kugeln


def w_tasche(**weiter):
    grund_ = {"form": ff.kugel(3.0), "oben": 0.0, "sicher": 3.0}
    return s3.Schlichtwerte(**{**grund_, **weiter})


for radius, weiter in (
    (3.0, {}),
    (3.0, {"schritt": s3.VORSCHAU_SCHRITT, "raster": s3.VORSCHAU_RASTER}),
    (3.0, {"richtung": "x", "grenzwinkel": 0.0}),
    (3.35, {"schritt": s3.VORSCHAU_SCHRITT, "raster": s3.VORSCHAU_RASTER}),
    (2.0, {}),
    (2.0, {"richtung": s3.WINKEL, "winkel": 30.0}),
):
    t, frei, _ = tasche_mit(radius)
    b = s3.planen(t, frei, w_tasche(**weiter))
    tief = [p for p in b.punkte if not p.eilgang and p.z < -15.8]
    x_, y_ = max(abs(p.x) for p in tief), max(abs(p.y) for p in tief)
    pruefe(b.kehlen >= 1 and b.laenge > 160, f"R {radius} {weiter}: {b.kehlen}, {b.laenge:.0f} mm")
    pruefe(abs(x_ - 27) < 0.25 and abs(y_ - 17) < 0.25, f"R {radius} {weiter}: bis {x_}, {y_}")
    netz_t = vf.vernetze(t, 0.002).netz
    luft = min(
        p.z - float(z)
        for p, z in zip(
            b.punkte,
            bs.huelle_an(netz_t, ff.kugel(3.0), [p.x for p in b.punkte], [p.y for p in b.punkte]),
            strict=True,
        )
        if math.isfinite(z)
    )
    pruefe(luft > -0.03, f"R {radius} {weiter}: {luft:.3f} unter der Hüllfläche")
    if radius < 3.0:
        pruefe(b.rundung is not None and abs(b.rundung.rest - 0.414) < 0.02, f"Rest {b.rundung}")
        # Die größte Kugel, die hineinpasst – Ø 4, nicht Ø 5; der Schaft Ø 6 kommt nicht hinein.
        kugeln = [
            wz.Werkzeug(nummer=n, name=f"Kugel {d}", art=wz.KUGELFRAESER, durchmesser=d,
                        schneidenlaenge=20.0, gesamtlaenge=60.0)
            for n, d in ((3, 6.0), (4, 3.0), (5, 5.0), (6, 4.0))
        ]  # fmt: skip
        vorschlag = em.unterkante_vorschlag(t, b.rundung, kugeln[0], 3.0, wz.Bibliothek(kugeln))
        pruefe(
            vorschlag is not None and vorschlag.werkzeug == kugeln[3].kennung,
            f"Empfehlung in R 2: {vorschlag}",
        )
    else:
        pruefe(b.rundung is None, f"R {radius}: Rest gemeldet {b.rundung}")

t, frei, kugeln = tasche_mit(3.0, mit_kuppel=True)
nur, beide = s3.planen(t, kugeln, w_tasche()), s3.planen(t, frei, w_tasche(richtung="x"))
ohne = s3.planen(t, frei, w_tasche(richtung="x", unterkante=False))  # ohne die Züge am Schluss
pruefe(nur.kehlen == 0, f"nur die Kuppel: {nur.kehlen} Rundungen")
pruefe(
    beide.kehlen >= 1 and ohne.kehlen == 0 and beide.punkte[: len(ohne.punkte)] == ohne.punkte,
    f"Kuppel und Rundung: {beide.kehlen}, {beide.zeilen} Zeilen statt {ohne.zeilen}",
)

# Restschlichten Kugel Ø 4 in R 2 nach Ø 6; nach sich selbst kein Rest.
t, frei, _ = tasche_mit(2.0)
b = s3.planen(t, frei, w_tasche(form=ff.kugel(2.0), davor=ff.kugel(3.0)))
pruefe(b.kehlen >= 1 and b.rundung is None, f"Restschlichten: {b.kehlen}, {b.rundung}")
try:
    s3.planen(t, frei, w_tasche(davor=ff.kugel(3.0)))
    pruefe(False, "Restschlichten nach demselben Fräser: gefahren")
except ValueError as grund:
    pruefe("Kein Rest" in str(grund), f"nach demselben Fräser: {grund}")

# Von oben verdeckt bleibt es „schon weg“: dieselbe Tasche unter einem Deckel.
t, _, _ = tasche_mit(3.0)
t = t.fuse(Part.makeBox(100, 80, 5, V(-50, -40, -1))).removeSplitter()
verdeckt = [
    f"Face{i + 1}"
    for i, f in enumerate(t.Faces)
    if isinstance(f.Surface, Part.Cylinder) and s3.ist_freiform(t, f"Face{i + 1}")
]
pruefe(len(verdeckt) == 4, f"verdeckte Rundungen: {verdeckt}")
try:
    s3.planen(t, verdeckt, w_tasche(oben=5.0, sicher=8.0))
    pruefe(False, "verdeckte Rundungen: gefahren")
except ValueError as grund:
    pruefe(isinstance(grund, mst.SchonWeg), f"verdeckt: nicht „schon weg“: {grund!r}")


# Zwei Rundungen dicht nebeneinander und kleine Ringe (Kugel Ø 6): keine wird still ausgelassen, die
# Vorschau findet dieselben wie die Operation. Bis hierher: Nut 6,5 und 7 mm nur eine von beiden, Nut
# 7,25 bis 8 mm in der Vorschau eine, in der Operation zwei, Sackloch Ø 6,4 bis 8,5 „nichts zu fräsen“.
def am_grund_gerundet(koerper, radius, grund, waehlen=lambda b: True):
    return koerper.makeFillet(
        radius,
        [
            k
            for k in koerper.Edges
            if max(abs(k.BoundBox.ZMin - grund), abs(k.BoundBox.ZMax - grund)) < 1e-6
            and waehlen(k.BoundBox)
        ],
    )


def nut_mit(breite, radius, winkel=0.0):
    t = Part.makeBox(100, 80, 41, V(-50, -40, -41))
    t = t.cut(Part.makeBox(102, breite, 11, V(-51, -breite / 2, -10)))
    t = am_grund_gerundet(t, radius, -10, lambda b: b.XLength > 50)
    t.rotate(V(), V(0, 0, 1), winkel)
    return t


def loch_mit(durchmesser, radius):
    t = Part.makeBox(40, 40, 41, V(-20, -20, -41))
    return am_grund_gerundet(
        t.cut(Part.makeCylinder(durchmesser / 2, 13, V(0.1, 0.07, -12))), radius, -12
    )


def bleibt(t, frei, punkte, r=3.0):
    """Der größte Abstand der Flächen `frei` zur Kugel irgendwo auf der Bahn (mm)."""
    weg = [
        np.linspace((a.x, a.y, a.z + r), (b.x, b.y, b.z + r), max(2, int(bn.weg(a, b) / 0.1) + 2))
        for a, b in zip(punkte, punkte[1:], strict=False)
        if not b.eilgang
    ]
    weg, groesster = np.vstack(weg), 0.0
    for name in frei:
        f = t.Faces[int(name[4:]) - 1]
        u0, u1, v0, v1 = f.ParameterRange
        for u in np.linspace(u0, u1, 9)[1:-1]:
            for v in np.linspace(v0, v1, 9)[1:-1]:
                q = np.array(tuple(f.valueAt(float(u), float(v))))
                groesster = max(groesster, float(np.min(np.linalg.norm(weg - q, axis=1))) - r)
    return groesster


grob = {"schritt": s3.VORSCHAU_SCHRITT, "raster": s3.VORSCHAU_RASTER}
kleine_tasche = Part.makeBox(20, 7.8, 11, V(-10, -3.9, -10))
kleine_tasche = kleine_tasche.makeFillet(
    3.3, [k for k in kleine_tasche.Edges if k.BoundBox.ZLength > 10]
)
kleine_tasche = am_grund_gerundet(
    Part.makeBox(40, 40, 41, V(-20, -20, -41)).cut(kleine_tasche), 3.0, -10
)
for was, t, rest_soll in (
    *((f"Nut {b}, R 3", nut_mit(b, 3.0), 0.0) for b in (6.3, 6.5, 7.0, 7.25, 8.0)),
    ("Nut 6,5 um 17° gedreht", nut_mit(6.5, 3.0, 17.0), 0.0),
    ("Nut 6,5 um 30° gedreht", nut_mit(6.5, 3.0, 30.0), 0.0),
    ("Nut 7,5, R 2", nut_mit(7.5, 2.0), 0.414),
    *((f"Sackloch Ø {d}, R 3", loch_mit(d, 3.0), 0.0) for d in (6.4, 8.0, 9.0)),
    ("Sackloch Ø 8, R 2", loch_mit(8.0, 2.0), 0.414),
    ("Tasche 20 × 7,8", kleine_tasche, 0.0),
):
    frei = [n for n in (f"Face{i + 1}" for i in range(len(t.Faces))) if s3.ist_freiform(t, n)]
    gefunden = []
    for weiter, toleranz in (({}, s3.TOLERANZ_NETZ), (grob, s3.VORSCHAU_TOLERANZ)):
        try:
            b = s3.planen(t, frei, w_tasche(**weiter), toleranz)
        except ValueError as grund:
            pruefe(False, f"{was}, {weiter}: {grund!r}")
            continue
        steht = bleibt(t, frei, b.punkte)
        pruefe(steht < rest_soll + 0.03, f"{was}, {weiter}: {steht:.3f} mm bleiben stehen")
        gemeldet = 0.0 if b.rundung is None else b.rundung.rest
        pruefe(abs(gemeldet - rest_soll) < 0.02, f"{was}, {weiter}: gemeldet {gemeldet:.3f}")
        gefunden.append(b.kehlen)
    pruefe(len(set(gefunden)) == 1, f"{was}: Operation und Vorschau fahren {gefunden} Züge")

# Tasche mit runden Ecken R 8 und R 2 am Grund, Kugel Ø 4: ein Ring, auch im groben Netz der Vorschau
# (bis hierher dort acht Züge mit acht Hüben).
t = Part.makeBox(60, 40, 17, V(-30, -20, -16))
t = t.makeFillet(8.0, [k for k in t.Edges if k.BoundBox.ZLength > 10])
t = am_grund_gerundet(Part.makeBox(100, 80, 41, V(-50, -40, -41)).cut(t), 2.0, -16)
frei = [n for n in (f"Face{i + 1}" for i in range(len(t.Faces))) if s3.ist_freiform(t, n)]
for weiter, toleranz in (({}, s3.TOLERANZ_NETZ), (grob, s3.VORSCHAU_TOLERANZ)):
    b = s3.planen(t, frei, w_tasche(form=ff.kugel(2.0), **weiter), toleranz)
    pruefe(b.kehlen == 1 and b.rundung is None, f"Ecken R 8, {weiter}: {b.kehlen} Züge")

# Kommt der Fräser nicht hinein, heißt das nicht „schon erledigt“ – auch nicht im Radius der Kugel.
for t, wort in ((loch_mit(6.0, 2.9), "Radius 2.9"), (loch_mit(6.0, 2.0), "Radius 2")):
    frei = [n for n in (f"Face{i + 1}" for i in range(len(t.Faces))) if s3.ist_freiform(t, n)]
    try:
        s3.planen(t, frei, w_tasche())
        pruefe(False, f"Sackloch Ø 6 ({wort}): gefahren")
    except ValueError as grund:
        pruefe(
            not isinstance(grund, mst.SchonWeg) and wort in str(grund).replace(",", "."),
            f"Sackloch Ø 6: {grund!r}",
        )

# Zwei Drittel der Rundung unter einem Überstand: Der freie Teil wird gefahren (bis hierher „schon
# erledigt“) – bis an den Überstand, mehr geht nicht, und das ist keine Meldung wert.
stufe = Part.makeBox(60, 80, 41, V(-30, -40, -41)).cut(Part.makeBox(62, 61, 17, V(-31, -41, -16)))
stufe_r3 = am_grund_gerundet(stufe, 3.0, -16, lambda b: b.XLength > 50 and b.YMin > 15)
halb = stufe_r3.fuse(Part.makeBox(40, 50, 5, V(-10, -10, -5))).removeSplitter()
frei = [n for n in (f"Face{i + 1}" for i in range(len(halb.Faces))) if s3.ist_freiform(halb, n)]
b = s3.planen(halb, frei, w_tasche())
unten = [p.x for p in b.punkte if not p.eilgang and p.z < -15.9]
pruefe(
    min(unten) < -29.9 and abs(max(unten) + 13.0) < 0.1 and b.rundung is None,
    f"halb verdeckt: x {min(unten):.2f} … {max(unten):.2f}, {b.rundung}",
)

# Eine Rundung, die von R 2 auf R 5 wächst: Am engen Ende bleibt etwas stehen, das steht darunter.
kante = [
    k
    for k in stufe.Edges
    if k.BoundBox.XLength > 50 and k.BoundBox.YMin > 15 and abs(k.BoundBox.ZMax + 16) < 1e-6
]
t = stufe.makeFillet(2.0, 5.0, kante)
frei = [n for n in (f"Face{i + 1}" for i in range(len(t.Faces))) if s3.ist_freiform(t, n)]
b = s3.planen(t, frei, w_tasche())
pruefe(
    b.kehlen >= 1 and b.rundung is not None and 0.3 < b.rundung.rest < 0.43,
    f"R 2 bis 5: {b.kehlen} Züge, {b.rundung and (b.rundung.rest, b.rundung.passend)}",
)

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
