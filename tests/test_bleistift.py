# Prüft „Bleistift“ (W-006 4.2 Punkt 6) mit einem Kugelfräser Ø 6: (a) Platte 60 × 60 × 10 mit
# einer Kuppel (Kugel R 25, Mitte (30, 30, −5)): Die Kugel berührt Platte und Kuppel zugleich,
# wenn ihre Mitte 3 über der Platte und 28 von der Kugelmitte liegt – die Spitze auf dem Kreis
# r = √(28² − 18²) = 21,45 um (30, 30) bei z 10. Genau eine Kehle, ein Ring. Im Quader (vorher
# Platte und Kuppel mit 0,3 Aufmaß) nirgends ins Teil; am Ring ist die Platte fertig, an der
# Kuppel dort, wo die Kugel sie berührt (r 19,15), auch. (b) Eine Halbkugel R 15 auf der Platte
# (am Fuß senkrecht): der Ring bei r = √(18² − 3²) = 17,75. (c) Eine Kuppel ohne Platte: keine
# Kehle – ein Satz. (d) Die Operation im Job: „Bleistift T3“, Art „bleistift“. (a2) Drei Bahnen je
# Seite: Ringe auf der Platte im Zeilenabstand, an der Kuppel im Raum gleich weit, die Kehle
# zuletzt.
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

from camaddon import bleistift as bsop
from camaddon import bleistift_bahn as bs
from camaddon import fraeserform as ff
from camaddon import hoehenfeld as hf
from camaddon import job_schnittwerte as js
from camaddon import pruefstand as ps
from camaddon import restmaterial as rm
from camaddon import sprache
from camaddon import uebergabe_werkzeuge as ue
from camaddon import vierachs_flaechen as vf
from camaddon import werkzeuge as wz

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


V = FreeCAD.Vector
sprache.setze_sprache("de")
form = ff.kugel(3.0)


def werte(**weiter):
    grund = {"form": form, "oben": 20.0, "sicher": 25.0, "vorschub": 796.0, "eintauchen": 240.0}
    grund.update(weiter)
    return bs.Bleistiftwerte(**grund)


def kugelflaechen(teil):
    return [f"Face{i + 1}" for i, f in enumerate(teil.Faces) if isinstance(f.Surface, Part.Sphere)]


def auf_der_kehle(bahn):
    return np.array([(p.x, p.y, p.z) for p in bahn.punkte if not p.eilgang])


# --- (a) Die Kuppel auf der Platte -----------------------------------------------------------------
platte = Part.makeBox(60, 60, 10)
kappe = Part.makeSphere(25, V(30, 30, -5)).common(Part.makeBox(60, 60, 15, V(0, 0, 10)))
teil = platte.fuse(kappe).removeSplitter()
kuppel = kugelflaechen(teil)
bahn = bs.planen(teil, kuppel, werte())
pk = auf_der_kehle(bahn)
r = np.hypot(pk[:, 0] - 30, pk[:, 1] - 30)
soll_r = math.sqrt(28**2 - 18**2)
print(ascii(f"Kuppel: {bahn.linien} Kehlen ({bahn.ringe} Ringe), {bahn.laenge:.1f} mm, "
            f"{bahn.zeit:.2f} min, r {r.min():.3f} … {r.max():.3f}, z {pk[:, 2].min():.3f} … "
            f"{pk[:, 2].max():.3f}"))  # fmt: skip
pruefe(bahn.linien == 1 and bahn.ringe == 1, f"Kehlen {bahn.linien}, Ringe {bahn.ringe}")
pruefe(np.all(np.abs(r - soll_r) < 0.05), f"r {r.min():.3f} … {r.max():.3f} statt {soll_r:.3f}")
pruefe(np.all(np.abs(pk[:, 2] - 10.0) < 0.02), f"z {pk[:, 2].min():.3f} … {pk[:, 2].max():.3f}")
pruefe(abs(bahn.laenge - 2 * math.pi * soll_r) < 2.0, f"Länge {bahn.laenge:.1f}")

netz = vf.vernetze(teil, 0.005).netz
q = rm.Quader(0, 60, 0, 60, 0, 20.5, schritt=0.25)
soll = hf.hoehen(netz, q.x, q.y)
q.h[:] = np.minimum(soll + 0.3, 20.5)
for von, nach in zip(bahn.punkte, bahn.punkte[1:], strict=False):
    stuecke = ps._stuecke(von, nach)
    q.fahre_stuecke([s[0] for s in stuecke], [s[1] for s in stuecke], form)
xs, ys = np.meshgrid(q.x, q.y, indexing="ij")
rr = np.hypot(xs - 30, ys - 30)
rest = q.h - soll
pruefe(np.min(rest) > -0.02, f"ins Teil: {np.min(rest):.3f}")
am_ring = (rr > soll_r - 0.15) & (rr < soll_r + 0.15)
pruefe(np.max(rest[am_ring]) < 0.05, f"am Ring: {np.max(rest[am_ring]):.3f}")
beruehrt = (rr > 19.05) & (rr < 19.25)  # dort berührt die Kugel die Kuppel
pruefe(np.max(rest[beruehrt]) < 0.1, f"an der Kuppel: {np.max(rest[beruehrt]):.3f}")
fern = rr > soll_r + 3.5
pruefe(np.all(np.abs(rest[fern] - 0.3) < 1e-9), "fern der Kehle angeschnitten")

# --- (a2) Drei Bahnen je Seite: auf der Platte Ringe im Abstand nach außen, an der Kuppel im Raum
# gleich weit hinauf; von außen zur Kehle, die Kehle zuletzt; nirgends ins Teil.
abstand3 = bs.sb.zeilenabstand(form, bs.GRATHOEHE)
bahn3 = bs.planen(teil, kuppel, werte(bahnen=3))
pruefe(
    bahn3.linien == 1 and bahn3.bahnen == 7 and bahn3.ringe == 7,
    f"drei je Seite: {bahn3.linien} Kehlen, {bahn3.bahnen} Bahnen, {bahn3.ringe} Ringe",
)
laeufe, lauf = [], []
for p in bahn3.punkte:
    if p.eilgang:
        if lauf:
            laeufe.append(np.array(lauf))
        lauf = []
    else:
        lauf.append((p.x, p.y, p.z))
radien = [float(np.median(np.hypot(lf[:, 0] - 30, lf[:, 1] - 30))) for lf in laeufe]
hoehen = [float(np.median(lf[:, 2])) for lf in laeufe]
pruefe(len(laeufe) == 7 and abs(radien[-1] - soll_r) < 0.05, f"Kehle zuletzt: r {radien}")
auf_platte = sorted(r_ for r_, z_ in zip(radien, hoehen, strict=True) if r_ > soll_r + 0.1)
pruefe(
    len(auf_platte) == 3
    and all(abs(r_ - (soll_r + k * abstand3)) < 0.05 for k, r_ in enumerate(auf_platte, 1)),
    f"auf der Platte r {auf_platte} statt Schritten von {abstand3:.3f}",
)
an_kuppel = sorted(
    ((r_, z_) for r_, z_ in zip(radien, hoehen, strict=True) if r_ < soll_r - 0.1), reverse=True
)
schritte = [
    math.dist(a_, b_) for a_, b_ in zip([(soll_r, 10.0)] + an_kuppel, an_kuppel, strict=False)
]
pruefe(
    len(an_kuppel) == 3 and all(abs(s_ - abstand3) < 0.2 * abstand3 for s_ in schritte),
    f"an der Kuppel im Raum {[round(s_, 3) for s_ in schritte]} statt {abstand3:.3f}",
)
pruefe(max(radien[0], radien[1]) > soll_r + 2.5 * abstand3 or min(radien[0], radien[1]) < r.min() - 1.0,
       f"nicht von außen begonnen: {radien[:2]}")  # fmt: skip
q3 = rm.Quader(0, 60, 0, 60, 0, 20.5, schritt=0.25)
q3.h[:] = np.minimum(soll + 0.3, 20.5)
for von, nach in zip(bahn3.punkte, bahn3.punkte[1:], strict=False):
    stuecke = ps._stuecke(von, nach)
    q3.fahre_stuecke([s_[0] for s_ in stuecke], [s_[1] for s_ in stuecke], form)
rest3 = q3.h - soll
pruefe(np.min(rest3) > -0.02, f"drei je Seite ins Teil: {np.min(rest3):.3f}")
breiter = (rr > soll_r + 0.2) & (rr < soll_r + 2.5 * abstand3)  # neben der Kehle auf der Platte
pruefe(np.max(rest3[breiter]) < 0.05, f"neben der Kehle: {np.max(rest3[breiter]):.3f}")
print(
    ascii(
        f"drei je Seite: {bahn3.zeit:.2f} min (eine: {bahn.zeit:.2f}), r {[round(x, 2) for x in radien]}"
    )
)

# --- (b) Die Halbkugel: am Fuß senkrecht ----------------------------------------------------------
halb = Part.makeSphere(15, V(30, 30, 10)).common(Part.makeBox(60, 60, 20, V(0, 0, 10)))
teil_h = Part.makeBox(60, 60, 10).fuse(halb).removeSplitter()
bahn_h = bs.planen(teil_h, kugelflaechen(teil_h), werte(oben=25.0, sicher=30.0))
pk = auf_der_kehle(bahn_h)
r = np.hypot(pk[:, 0] - 30, pk[:, 1] - 30)
soll_h = math.sqrt(18**2 - 3**2)
print(ascii(f"Halbkugel: {bahn_h.linien} Kehlen, r {r.min():.3f} … {r.max():.3f}"))
pruefe(bahn_h.linien == 1 and bahn_h.ringe == 1, f"Halbkugel: {bahn_h.linien} Kehlen")
pruefe(np.all(np.abs(r - soll_h) < 0.05), f"Halbkugel: r {r.min():.3f} … {r.max():.3f}")

# --- (c) Ohne Nachbarin keine Kehle ---------------------------------------------------------------
allein = Part.makeSphere(25, V(30, 30, -15)).common(Part.makeBox(60, 60, 10, V(0, 0, 0)))
try:
    bs.planen(allein, kugelflaechen(allein), werte())
except ValueError as grund:
    pruefe("keine Kehle" in str(grund), f"ohne Kehle: {grund}")
else:
    pruefe(False, "ohne Kehle: kein Satz")

# --- (f) Die Tasche mit senkrechten Wänden ----------------------------------------------------------
# 60 × 40 × 15, unten ringsum R 4 (gewählt), Kugel Ø 6: An der Wand springt die Hüllfläche vom Boden
# auf die Oberkante. Zwischen zwei genauen Punkten darf die Bahn nirgends unter ihr liegen – bis
# 0.464.0 lag sie dort bis 6,8 mm tiefer und schnitt 0,08 mm seitlich in die Wand, mit drei Bahnen
# je Seite 0,23 mm; an der offenen Stufe 0,10 mm.


def unten_gerundet(form_, radius, *mitten):
    """`form_` mit `radius` an den Kanten auf z −16, deren Mitte (x, y) in `mitten` steht."""
    kanten = [
        k
        for k in form_.Edges
        for x, y in mitten
        if k.BoundBox.Center.distanceToPoint(V(x, y, -16)) < 1e-6
    ]
    return form_.makeFillet(radius, kanten)


def einschnitt(teil_, bahn_, form_, wand_x):
    """(tiefste Stelle unter der Hüllfläche, tiefste seitlich in den Wänden y ±20 und x ±wand_x)
    alle 0,02 mm auf der Bahn, auch im Eilgang."""
    netz_ = vf.vernetze(teil_, 0.002).netz
    tief = seitlich = -math.inf
    for a_, b_ in zip(bahn_.punkte, bahn_.punkte[1:], strict=False):
        strecke = math.dist((a_.x, a_.y, a_.z), (b_.x, b_.y, b_.z))
        senkrecht = math.hypot(b_.x - a_.x, b_.y - a_.y) < 1e-9
        t = np.linspace(0.0, 1.0, 2 if senkrecht else int(math.ceil(strecke / 0.02)) + 1)
        x, y, z = (u + (v - u) * t for u, v in ((a_.x, b_.x), (a_.y, b_.y), (a_.z, b_.z)))
        unter = bs.huelle_an(netz_, form_, x, y)
        tief = max(tief, float(np.max(np.where(np.isfinite(unter), unter - z, -math.inf))))
        # Die Kugel neben der Wand (Oberkante z −1): ihr Halbmesser auf Höhe der Wand.
        ueber = np.clip(z + form_.radius + 1.0, 0.0, form_.radius)
        breit = np.where(ueber < form_.radius, np.sqrt(form_.radius**2 - ueber**2), -math.inf)
        seitlich = max(seitlich, float(np.max(y + breit - 20.0)))
        seitlich = max(seitlich, float(np.max(np.abs(x) + breit - wand_x)))
    return tief, seitlich


block = Part.makeBox(100, 80, 40, V(-50, -40, -41))
tasche = block.cut(Part.makeBox(60, 40, 15, V(-30, -20, -16)))
tasche = unten_gerundet(tasche, 4.0, (30, 0), (-30, 0), (0, 20), (0, -20))
stufe = Part.makeBox(60, 80, 40, V(-30, -40, -41)).cut(Part.makeBox(60, 60, 15, V(-30, -40, -16)))
stufe = unten_gerundet(stufe, 4.0, (0, 20))
for wo, teil_w, wand_x in (("Tasche", tasche, 30.0), ("Stufe", stufe, 1e3)):
    alle = [f"Face{i + 1}" for i in range(len(teil_w.Faces))]
    rund = [name for name in alle if bs.sb.ist_freiform(teil_w, name)]
    pruefe(len(rund) == (4 if wo == "Tasche" else 1), f"{wo}: {len(rund)} Rundungen")
    for je_seite in (0, 3):
        b_w = bs.planen(teil_w, rund, werte(oben=0.0, sicher=3.0, bahnen=je_seite))
        tief, seitlich = einschnitt(teil_w, b_w, form, wand_x)
        print(ascii(f"{wo}, {je_seite} je Seite: {tief:.4f} tief, {seitlich:.4f} seitlich, "
                    f"{b_w.laenge:.0f} mm, {b_w.bahnen} Bahnen"))  # fmt: skip
        pruefe(tief < 0.03, f"{wo}, {je_seite} je Seite: {tief:.3f} unter der Hüllfläche")
        pruefe(seitlich < 0.01, f"{wo}, {je_seite} je Seite: {seitlich:.3f} mm in der Wand")
        soll_l = 160.0 if wo == "Tasche" else 58.0  # ringsum bzw. die Länge der Stufe
        pruefe(b_w.laenge > soll_l, f"{wo}: nur {b_w.laenge:.0f} mm")

# --- (g) Die Rundung hat (fast) den Radius der Kugel -----------------------------------------------
# Boden und Wand halten die Kugel, die gewählte Rundung bestimmt nirgends ihre Höhe: Bis 0.464.0 „keine
# Kehle“. Jetzt ein Zug je Kante; in R 2 bleiben (√2 − 1) · 1 = 0,41 mm, das sagt die Bahn.
ecken = ((30, 0), (-30, 0), (0, 20), (0, -20))
for radius, bleibt in ((2.0, 0.414), (2.95, None), (3.0, None), (3.05, None)):
    teil_r = block.cut(Part.makeBox(60, 40, 15, V(-30, -20, -16)))
    teil_r = unten_gerundet(teil_r, radius, *ecken)
    alle = [f"Face{i + 1}" for i in range(len(teil_r.Faces))]
    rund = [name for name in alle if bs.sb.ist_freiform(teil_r, name)]
    b_r = bs.planen(teil_r, rund, werte(oben=0.0, sicher=3.0))
    tief, seitlich = einschnitt(teil_r, b_r, form, 30.0)
    print(ascii(f"R {radius}: {b_r.laenge:.0f} mm, {tief:.4f} tief, {seitlich:.4f} seitlich, "
                f"Rest {b_r.rundung and round(b_r.rundung.rest, 3)}"))  # fmt: skip
    pruefe(tief < 0.03 and seitlich < 0.01, f"R {radius}: {tief:.3f}, seitlich {seitlich:.3f}")
    pruefe(160.0 < b_r.laenge < 190.0, f"R {radius}: {b_r.laenge:.0f} mm")
    # Die Kugelmitte 3 mm vor Boden und Wand, an allen vier Wänden
    unten = np.array([(p.x, p.y) for p in b_r.punkte if not p.eilgang and p.z < -15.9])
    pruefe(
        abs(np.abs(unten[:, 0]).max() - 27.0) < 0.04
        and abs(np.abs(unten[:, 1]).max() - 17.0) < 0.04,
        f"R {radius}: Bahn bis x {np.abs(unten[:, 0]).max():.3f}, y {np.abs(unten[:, 1]).max():.3f}",
    )
    if bleibt is None:
        pruefe(b_r.rundung is None, f"R {radius}: Rest gemeldet {b_r.rundung}")
    else:
        pruefe(
            b_r.rundung is not None
            and abs(b_r.rundung.rest - bleibt) < 0.02
            and abs(b_r.rundung.passend - radius) < 1e-3,
            f"R {radius}: Rest {b_r.rundung and (b_r.rundung.rest, b_r.rundung.passend)}",
        )
# In eine Nut 5 mm breit kommt die Kugel Ø 6 gar nicht: ein eigener Satz mit dem Rest und dem Radius.
nut = Part.makeBox(60, 40, 20, V(-30, -20, -20)).cut(Part.makeBox(60, 5, 8, V(-30, -2.5, -8)))
kanten = [
    k
    for k in nut.Edges
    if k.BoundBox.XLength > 50
    and k.BoundBox.ZMin == k.BoundBox.ZMax
    and abs(k.BoundBox.ZMin + 8) < 1e-6
]
nut = nut.makeFillet(1.0, kanten)
alle = [f"Face{i + 1}" for i in range(len(nut.Faces))]
try:
    bs.planen(nut, [n for n in alle if bs.sb.ist_freiform(nut, n)], werte(oben=0.0, sicher=3.0))
    pruefe(False, "enge Nut: gefahren")
except ValueError as grund:
    pruefe(
        "höchstens Radius 1" in str(grund) and grund.daten["rundung"].rest > 5.0, f"Nut: {grund}"
    )

# Zwei Rundungen dicht nebeneinander (Nut 6,5 bis 8 mm, R 3) und der kleine Ring am Grund eines
# Sacklochs Ø 8: je Rundung ein Zug, in der Vorschau dieselben (bis hierher in der Nut nur einer, am
# Sackloch „keine Kehle“). Mit Bahnen je Seite ebenso, nirgends ins Teil.
for wo, laenge, weiter in (
    *((breite, 200.0, {}) for breite in (6.5, 7.0, 8.0)),
    (7.0, 600.0, {"bahnen": 2}),
    ("Loch", 2 * math.pi, {}),
):
    if wo == "Loch":
        teil_r = block.cut(Part.makeCylinder(4, 13, V(0.1, 0.07, -12)))
        kanten = [k for k in teil_r.Edges if abs(k.BoundBox.ZMax + 12) < 1e-6]
    else:
        teil_r = block.cut(Part.makeBox(102, wo, 11, V(-51, -wo / 2, -10)))
        kanten = [
            k
            for k in teil_r.Edges
            if k.BoundBox.XLength > 50
            and max(abs(k.BoundBox.ZMax + 10), abs(k.BoundBox.YLength)) < 1e-6
        ]
    teil_r = teil_r.makeFillet(3.0, kanten)
    alle = [f"Face{i + 1}" for i in range(len(teil_r.Faces))]
    rund = [name for name in alle if bs.sb.ist_freiform(teil_r, name)]
    for raster, toleranz in ((bs.RASTER, bs.TOLERANZ_NETZ), (bs.VORSCHAU_RASTER, 0.05)):
        b_r = bs.planen(
            teil_r, rund, werte(oben=0.0, sicher=3.0, raster=raster, **weiter), toleranz
        )
        tief, _seitlich = einschnitt(teil_r, b_r, form, 1e3)
        pruefe(
            b_r.linien == (1 if wo == "Loch" else 2)
            and b_r.rundung is None
            and tief < 0.03
            and 0.97 * laenge < b_r.laenge < 1.1 * laenge,
            f"{wo}, Raster {raster}, {weiter}: {b_r.linien} Kehlen, {b_r.laenge:.1f} mm, "
            f"{tief:.3f} tief, {b_r.rundung}",
        )

# --- (d) Die Operation im Job ---------------------------------------------------------------------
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
op = bsop.lege_an(job, tc, flaechen=kuppel)
doc.recompute()
pruefe(op.Label == "Bleistift T3", f"Name {op.Label}")
pruefe(op.Linien == 1, f"Linien {op.Linien}")
pruefe(js.operationsart(op) == "bleistift", f"Art {js.operationsart(op)}")
print(ascii(f"Operation: {len(op.Path.Commands)} Befehle"))

# --- (e) Rust-Kern liefert dieselbe Bleistift-Bahn wie Python-Rückfall ----------------------------
from camaddon import kern

if kern.an():
    vorher_kern = os.environ.get("CAMADDON_KERN")
    bahn_kern = bs.planen(teil, kuppel, werte(bahnen=2))
    os.environ["CAMADDON_KERN"] = "aus"
    try:
        bahn_py = bs.planen(teil, kuppel, werte(bahnen=2))
    finally:
        if vorher_kern is None:
            os.environ.pop("CAMADDON_KERN", None)
        else:
            os.environ["CAMADDON_KERN"] = vorher_kern
    pruefe(
        len(bahn_kern.punkte) == len(bahn_py.punkte),
        f"Kern vs Python Punkte: {len(bahn_kern.punkte)} != {len(bahn_py.punkte)}",
    )
    if len(bahn_kern.punkte) == len(bahn_py.punkte):
        abw = max(
            max(abs(a.x - b.x), abs(a.y - b.y), abs(a.z - b.z))
            for a, b in zip(bahn_kern.punkte, bahn_py.punkte)
        )
        pruefe(abw < 1e-3, f"Kern vs Python Abweichung: {abw:.6f} mm")

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
