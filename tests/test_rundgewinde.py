# Prüft das Rundgewinde (W-043; Manuel, 2026-11-21: „erst die rundung 3 tief .. dann ... in
# einzelschritten die rundungen an den oberkanten ... auch mit kugelfräsern ... hinten wird dann
# abgestochen ... muss 3 mm (einstellbar) drüber gefertigt werden“) an einer Welle Ø 40 × 30 mit
# dem Profil seines Probeteils (tests/rundgewinde_teil.py, Steigung 5):
#
# - Erkennen aus den Schnitten des Modells: Steigung auf 0,001 mm, rechts- und linksgängig, Profil
#   (Grund R 2, Kanten R 0,5); Ringnuten und die glatte Welle sind kein Gewinde.
# - Schritt 1 mit der Kugel Ø 4 in Tiefenstufen (ap 0,5): die letzte Bahn 3 tief, der Grund fertig;
#   die Kugel Ø 3 braucht mehrere Bahnen im Grund; Ø 5 wird mit Satz abgelehnt (bis Ø 4 passt).
# - Schritt 2 mit dem Radienfräser R 0,5 (Führung Ø 2) je Kante eine Bahn, mit der Kugel Ø 3 in
#   Einzelschritten nach der Kammhöhe; ein Radienfräser R 1 passt nicht (Satz).
# - Rest und Eindringen gegen das Profil (2D) und gegen das Netz des Teils (3D, die Wendel ist
#   geneigt) – nirgends tiefer als 0,005.
# - Die Operationen im Job an der Beispiel-Drehmaschine (C) und das Programm (Siemens): Je
#   Umdrehung fährt Z genau 5,000 mm, jede Bahn liegt genau auf ihrer Wendel (auch über die
#   360°-Grenze und von Bahn zu Bahn), C dreht nie zurück; vorn beginnt jede Bahn in der Luft im
#   Freivorschub, hinten endet sie 3 mm + Radius hinter dem Teil; die Stange zu kurz: ein Satz.
# - Die Stange dicker als das Gewinde: Die Rundung stuft ab der rohen Stange, nach „Rundum
#   schruppen“ ab dem, was es stehen lässt – nur, wenn es hinten bis zum Rand der Kugel reicht.
import math
import os
import pathlib
import re
import sys
import tempfile
import time

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)
sys.path.insert(0, os.path.join(ADDON, "tests"))

import FreeCAD  # noqa: E402
import numpy as np  # noqa: E402
import Part  # noqa: E402
import rundgewinde_teil as rt  # noqa: E402
from Path.Tool.camassets import user_asset_store  # noqa: E402

from camaddon import beispielmaschine as bm  # noqa: E402
from camaddon import fraeserform as ff  # noqa: E402
from camaddon import gui_materialstand as gms  # noqa: E402
from camaddon import job_operationen as jo  # noqa: E402
from camaddon import job_schnittwerte as js  # noqa: E402
from camaddon import postprozessor as pp  # noqa: E402
from camaddon import rundgewinde as rg  # noqa: E402
from camaddon import rundgewinde_operation as ro  # noqa: E402
from camaddon import sprache  # noqa: E402
from camaddon import uebergabe_werkzeuge as ue  # noqa: E402
from camaddon import vierachs_achsen as va  # noqa: E402
from camaddon import vierachs_huelle as vh  # noqa: E402
from camaddon import vierachs_operation as vo  # noqa: E402
from camaddon import vierachs_rohteil as vr  # noqa: E402
from camaddon import voxelstange as vx  # noqa: E402
from camaddon import werkzeuge as wz  # noqa: E402

fehler = []
beginn = time.time()


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)
        print("FEHLER:", text)


sprache.setze_sprache("de")
LAENGS, RADIAL = (0.0, 0.0, 1.0), (1.0, 0.0, 0.0)
doc = FreeCAD.newDocument("Rundgewinde")

# --- Erkennen -------------------------------------------------------------------------------
teil = rt.rundgewinde(doc)
g = rg.erkennen(teil.Shape, LAENGS, RADIAL)
pruefe(g is not None, "Rundgewinde nicht erkannt")
if g is None:
    print(f"{len(fehler)} Fehler")
    sys.exit(1)
print(f"Steigung {g.steigung:.6f}, Streuung {g.streuung:.6f}, Profil {g.profil_streuung:.4f}")
pruefe(abs(g.steigung - 5.0) < 0.001 and g.gaenge == 1, f"Steigung {g.steigung}, {g.gaenge} Gänge")
pruefe(abs(g.tiefe - 3.0) < 0.01 and abs(g.r_aussen - 20.0) < 0.01, f"Tiefe {g.tiefe}")
pruefe(g.durchgehend and abs(g.teil_vorne - 30) < 1e-3 and abs(g.teil_hinten) < 1e-3, f"{g}")
# Die Nutmitte bei φ = 0: Das Profil (Mitte Z 34,5) liegt in der Skizze bei −X, also bei φ = 180° –
# bei φ = 0 eine halbe Steigung weiter: Z 32 und je 5 mm darunter.
versatz = (g.mitte_bei(17.0) - 32.0 + 2.5) % 5.0 - 2.5
pruefe(abs(versatz) < 0.002, f"Mitte bei {g.mitte_bei(17.0)}")
b = rg.bereiche(g)
pruefe(abs(b.kantenradius - 0.5) < 0.02 and abs(b.grundradius - 2.0) < 0.02, f"Bereiche {b}")
links = rg.erkennen(rt.rundgewinde(doc, links=True, name="Links").Shape, LAENGS, RADIAL)
pruefe(links is not None and abs(links.steigung + 5.0) < 0.001, f"linksgängig: {links}")
pruefe(rg.erkennen(rt.ringnuten(doc).Shape, LAENGS, RADIAL) is None, "Ringnuten als Gewinde")
glatt = Part.makeCylinder(20, 30)
pruefe(rg.erkennen(glatt, LAENGS, RADIAL) is None, "glatte Welle als Gewinde")

# --- Schritt 1: die Rundung -------------------------------------------------------------------
kugel4, kugel3 = ff.kugel(2.0), ff.kugel(1.5)
r4 = rg.rundung(g, kugel4, 0.5, 0.02)
tiefste = min(r for _u, r in r4.lagen)
tiefen = sorted({round(r, 3) for _u, r in r4.lagen[: r4.stufen]}, reverse=True)
pruefe(
    not r4.satz and tiefen == [19.5, 19.0, 18.5, 18.0, 17.5], f"Ø 4: Stufen {tiefen}, {r4.satz!r}"
)
pruefe(abs(tiefste - 17.0) < 0.005, f"Ø 4: die tiefste Bahn bei r {tiefste}")
rest, ein = rg.abweichung(g, [(kugel4, r4.lagen)], rg.stellen(b.grund))
print(f"Rundung Ø 4: {len(r4.lagen)} Bahnen, Grund Rest {rest:.4f}, Eindringen {ein:.4f}")
pruefe(rest <= rg.TOLERANZ and ein <= 0.005, f"Ø 4 Grund: Rest {rest}, Eindringen {ein}")
r3 = rg.rundung(g, kugel3, 0.5, 0.02)
grund3 = len(r3.lagen) - r3.stufen
rest3, ein3 = rg.abweichung(g, [(kugel3, r3.lagen)], rg.stellen(b.grund))
print(
    f"Rundung Ø 3: {len(r3.lagen)} Bahnen ({grund3} im Grund), Rest {rest3:.4f}, Eindr. {ein3:.4f}"
)
pruefe(grund3 >= 3 and rest3 <= 0.021 and ein3 <= 0.005, f"Ø 3: {grund3}, {rest3}, {ein3}")
# Ohne Seitenbahnen (nur ein Versuch, seitenbahnen=False): je Stufe nur die Bahn in der Mitte, der
# Grund gleich fertig. Vorwahl bleibt mit ihnen; die kleinere Kugel fährt immer mit ihnen.
breit = rg.rundung(g, kugel4, 0.5, 0.02, seitlich=0.4)
mittig = rg.rundung(g, kugel4, 0.5, 0.02, seitlich=0.4, seitenbahnen=False)
rest_m, ein_m = rg.abweichung(g, [(kugel4, mittig.lagen)], rg.stellen(b.grund))
pruefe(
    len(breit.lagen) == 17 and len(mittig.lagen) == 6 and mittig.lagen[-1] == breit.lagen[-1],
    f"mit Seitenbahnen {len(breit.lagen)}, ohne {len(mittig.lagen)}",
)
pruefe(abs(rest_m - rest) < 1e-9 and ein_m <= ein, f"ohne Seitenbahnen: {rest_m}, {ein_m}")
r3_ohne = rg.rundung(g, kugel3, 0.5, 0.02, seitenbahnen=False)
pruefe(r3_ohne.lagen == r3.lagen, f"Ø 3 ohne Seitenbahnen: {len(r3_ohne.lagen)} Bahnen")
r5 = rg.rundung(g, ff.kugel(2.5), 0.5, 0.02)
pruefe(not r5.lagen and "Ø 5" in r5.satz and "Ø 4" in r5.satz, f"Ø 5: {r5.satz!r}")

# --- Schritt 2: die Kanten --------------------------------------------------------------------
radien = ff.radien(1.0, 0.5, 1.5)
kr = rg.kanten(g, radien, rg.RADIENFRAESER, 0.02, vorher=[(kugel4, r4.lagen)])
alle_r = [(kugel4, r4.lagen), (radien, kr.lagen)]
kante = np.concatenate([rg.stellen(b.kante_links), rg.stellen(b.kante_rechts)])
rest_k, ein_k = rg.abweichung(g, alle_r, kante)
print(f"Kanten Radienfräser: {kr.lagen}, Rest {rest_k:.4f}, Eindringen {ein_k:.4f}")
pruefe(len(kr.lagen) == 2 and rest_k <= rg.TOLERANZ and ein_k <= 0.005, f"Radien: {kr}")
pruefe(sorted(round(u) for u, _r in kr.lagen) == [-1, 1], f"Radienfräser neben der Mitte: {kr}")
kk = rg.kanten(g, kugel3, rg.KUGEL, 0.02, vorher=[(kugel3, r3.lagen)])
rest_kk, ein_kk = rg.abweichung(g, [(kugel3, r3.lagen), (kugel3, kk.lagen)])
print(f"Kanten Kugel Ø 3: {len(kk.lagen)} Bahnen, Rest {rest_kk:.4f}, Eindringen {ein_kk:.4f}")
pruefe(kk.lagen and rest_kk <= 0.021 and ein_kk <= 0.005, f"Kugel: {kk}")
falsch = rg.kanten(g, ff.radien(1.0, 1.0, 2.0), rg.RADIENFRAESER, 0.02)
pruefe(not falsch.lagen and "R" in falsch.satz, f"Radienfräser R 1: {falsch.satz!r}")


# --- Gegen das Netz (3D): die Wendel ist geneigt -----------------------------------------------
def eindringen_3d(netz, form, lagen, g, a_von, a_bis, schritt_grad=3.0):
    """Wie tief das Werkzeug (radial, um seine Achse gedreht) auf den Wendeln `lagen` höchstens
    in die Punkte des Netzes taucht – zwischen a_von und a_bis."""
    p = netz.punkte
    a_p = p[:, 2]
    phi_p = np.arctan2(p[:, 1], p[:, 0])
    tiefst = 0.0
    for u, r in lagen:
        von, bis = sorted(
            ((a_von - g.a0 - u) * 360.0 / g.steigung, (a_bis - g.a0 - u) * 360.0 / g.steigung)
        )
        for phi in np.arange(von, bis, schritt_grad):
            a = g.a0 + u + g.steigung * phi / 360.0
            w = math.radians(phi)
            achse = np.array([math.cos(w), math.sin(w), 0.0])
            nah = (np.abs(a_p - a) < form.radius + 0.01) & (
                np.abs((phi_p - w + math.pi) % (2 * math.pi) - math.pi) < 0.3
            )
            q = p[nah] - np.array([0.0, 0.0, a])
            hoehe = q @ achse - r  # über der Spitze längs der Werkzeugachse
            rho = np.linalg.norm(q - np.outer(q @ achse, achse), axis=1)
            # Der Fräser ist ein Drehkörper: In der Halbebene durch seine Achse (ρ, Höhe) ist der
            # Abstand zu seiner Fläche der im Raum (rundgewinde._abstand_zum_werkzeug, innen < 0).
            nah2 = (rho <= form.radius + 0.01) & (hoehe > -0.01) & (hoehe < 5.0)
            if nah2.any():
                d = rg._abstand_zum_werkzeug(np.column_stack([rho[nah2], hoehe[nah2]]), form, 0, 0)
                tiefst = max(tiefst, float(-np.min(d)))
    return tiefst


netz = vh.vernetze(teil.Shape, 0.01)
mitte = 15.0
tief_kugel = eindringen_3d(netz, kugel4, [r4.lagen[-1]], g, mitte - 5, mitte + 5)
tief_radien = eindringen_3d(netz, radien, kr.lagen, g, mitte - 5, mitte + 5)
print(f"3D: {len(netz.punkte)} Punkte, Eindringen Kugel {tief_kugel:.4f}, Radien {tief_radien:.4f}")
pruefe(tief_kugel <= 0.005 and tief_radien <= 0.005, f"3D: {tief_kugel}, {tief_radien}")

# --- Im Job an der Drehmaschine: die Bahn und das Programm ------------------------------------
user_asset_store.set_dir(pathlib.Path(tempfile.mkdtemp()))
t_kugel = wz.Werkzeug(nummer=1, art=wz.KUGELFRAESER, durchmesser=4, schneiden=2)
t_kugel.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.SCHLICHTEN, ae=0.4, ap=0.5, vc=100, fz=0.03)]
t_radien = wz.Werkzeug(nummer=2, art=wz.RADIENFRAESER, durchmesser=3, schneiden=2)
t_radien.profilradius, t_radien.spitzen_d = 0.5, 2.0
t_radien.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.VERRUNDEN, ae=0.5, ap=0.5, vc=80, fz=0.03)]
t_schaft = wz.Werkzeug(nummer=3, art=wz.SCHAFTFRAESER, durchmesser=10, schneiden=4)
t_schaft.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.SCHRUPPEN, ae=4, ap=2, vc=100, fz=0.05)]
ue.uebergeben(wz.Bibliothek([t_kugel, t_radien, t_schaft]))
asm, ma = bm.drehmaschine()
achse = va.von_maschine(asm, ma)[0]
lage = vr.berechne(teil.Shape, teil.Shape.getElement(rt.stirn_von(teil)), achse, durchmesser=40)
job = vr.richte_ein(doc, teil, lage, vr.Stange(40.0, frei_hinten=20.0), achse)
modell = job.Model.Group
achse_l, achse_r = tuple(achse.laengs), tuple(va.radial(achse))
form_job = vr.modell(job).Shape
g_job = rg.erkennen(form_job, achse_l, achse_r)
pruefe(g_job is not None and abs(abs(g_job.steigung) - 5.0) < 0.001, f"im Job: {g_job}")
kennung = ro.modellkennung(form_job)
tc1 = js.controller_ohne_transaktion(doc, job, t_kugel, t_kugel.schnittwerte[wz.ALLE][0])
tc2 = js.controller_ohne_transaktion(doc, job, t_radien, t_radien.schnittwerte[wz.ALLE][0])
tc3 = js.controller_ohne_transaktion(doc, job, t_schaft, t_schaft.schnittwerte[wz.ALLE][0])
op1 = ro.lege_an(job, tc1, achse, ro.RUNDUNG, g_job, kennung, zustellung=0.5)
op2 = ro.lege_an(job, tc2, achse, ro.KANTEN, g_job, kennung, weg=rg.RADIENFRAESER)
doc.recompute()
print(f"Operationen: {op1.Label} {op1.Bahnen} Bahnen, {op2.Label} {op2.Bahnen} Bahnen")
pruefe(op1.Bahnen == len(r4.lagen) and op2.Bahnen == 2, f"Bahnen {op1.Bahnen}, {op2.Bahnen}")
info = pp.maschineninfo_dokument(asm.Document)
zeilen = pp.programm(pp.abschnitte(job), pp.steuerung("siemens"), info, "Rundgewinde").zeilen
print("Programm:", len(zeilen), "Zeilen;", [z for z in zeilen if " C" in z or "C=" in z][:4])


def wert(zeile, adresse):
    """Der Wert von Z oder C in einer Zeile (auch „C=ACP(12.5)“), sonst None."""
    m = re.search(rf"(?<![A-Z]){adresse}(?:\d(?==))?=?(?:AC[PN]|DC)?\(?(-?\d+(?:\.\d*)?)", zeile)
    return float(m.group(1)) if m else None


# Der Reihe nach: Z und C fortlaufend (C als Moduloachse: in Drehrichtung abgewickelt).
z_jetzt, c_fort, vorher_c = None, None, None
saetze = []  # (Z, C fortlaufend, Operation, Stück zwischen zwei Eilgängen)
c_je_op = {}  # Operation: alle C der Reihe nach, auch im Eilgang
operation = stueck = -1
for zeile in zeilen:
    if "4-Achs rundum" in zeile:
        operation += 1
    if re.match(r"^(N\d+ )?G0?0\b", zeile):
        stueck += 1
    z, c = wert(zeile, "Z"), wert(zeile, "C")
    if z is not None:
        z_jetzt = z
    if c is not None:
        if c_fort is None:
            c_fort = c
        else:
            schritt = c - vorher_c
            if "ACN" in zeile or "ACP" in zeile:
                schritt = schritt % 360.0 if "ACP" in zeile else -((-schritt) % 360.0)
            c_fort += schritt
        vorher_c = c
        c_je_op.setdefault(operation, []).append(c_fort)
    if z_jetzt is not None and c_fort is not None and re.match(r"^(N\d+ )?G0?1\b", zeile):
        saetze.append((z_jetzt, c_fort, operation, stueck))
pruefe(len(saetze) > 100 and len(c_je_op) == 2, f"{len(saetze)} Sätze mit G1, {len(c_je_op)} Ops")
# C dreht in jeder Operation nur in eine Richtung – auch zwischen den Bahnen (Eilgang nach vorn);
# nur zum Anfang einer Operation fährt es zurück auf 0.
for nummer, werte in c_je_op.items():
    d = np.diff(werte[1:])
    d = d[np.abs(d) > 1e-6]
    pruefe(len(d) and (np.all(d > 0) or np.all(d < 0)), f"C dreht in Operation {nummer} zurück")
# Je Umdrehung fährt Z genau die Steigung: je Bahn (Stück zwischen zwei Eilgängen) die Gerade
# durch alle Sätze, Z über C.
steigung_prog = []
for schluessel in sorted({(o, s_) for _z, _c, o, s_ in saetze}):
    zc = np.array([(z, c) for z, c, o, s_ in saetze if (o, s_) == schluessel])
    if len(zc) > 8 and np.ptp(zc[:, 1]) > 720.0:
        steigung_prog.append(float(np.polyfit(zc[:, 1], zc[:, 0], 1)[0]) * 360.0)
abw = max(abs(abs(x) - 5.0) for x in steigung_prog) if steigung_prog else math.inf
print(
    f"Programm: {len(saetze)} Sätze, Z je Umdrehung {np.mean(np.abs(steigung_prog)):.6f}, "
    f"höchstens {abw:.6f} daneben"
)
pruefe(abw < 0.0002, f"Z je Umdrehung bis {abw:.5f} neben 5")
# Gang für Gang kein Versatz: Die Phase Z − p · C / 360 jedes Satzes ist die seiner Lage quer (u) –
# gezählt von der ersten Bahn der Rundung, über beide Operationen.
vz = math.copysign(1.0, np.mean(steigung_prog))
phase = np.array([(z - vz * 5.0 * c / 360.0) for z, c, _o, _s in saetze])
g_op = ro.gewinde_der_operation(op1)
lagen_op = [
    ro.plan_der_operation(op1, g_op, kugel4, job=job).lagen,
    ro.plan_der_operation(op2, g_op, radien, [(kugel4, r4.lagen)], job).lagen,
]
u0 = lagen_op[0][0][0]
neben = 0.0
for (_z, _c, o, _s), ph in zip(saetze, phase, strict=True):
    lagen_u = np.array([u for u, _r in lagen_op[o]])
    soll = phase[0] + (lagen_u - u0)
    neben = max(neben, float(np.min(np.abs((ph - soll + 2.5) % 5.0 - 2.5))))
print(f"Phase: jeder Satz höchstens {neben:.4f} mm neben seiner Wendel")
pruefe(neben < 0.0012, f"Versatz zwischen den Bahnen bis {neben}")
# Die Stange dicker als das Teil (Ø 44 am Ø 40, der Durchmesser nicht vorgedreht): Vorschau und
# Operation stufen gleich ab der Stange – früher die Operation ab dem Teil (6 statt 10 Stufen,
# erste Bahn 2,5 mm tief statt ap 0,5).
job.Stock.Radius = 22.0
enden44 = ro.enden_im_job(op1, job)
enden44.stange_radius = max(enden44.stange_radius, g_op.r_aussen)
v44 = rg.vorschau(g_op, kugel4, None, None, 0.5, 0.0, rg.KAMMHOEHE, enden44, enden44)
lagen44 = ro.plan_der_operation(op1, g_op, kugel4, job=job).lagen
print(f"Stange Ø 44: Vorschau {len(v44.lagen_rundung)} Lagen, Operation {len(lagen44)}")
pruefe(not v44.satz and np.allclose(v44.lagen_rundung, lagen44), "Stange Ø 44: Lagen verschieden")
pruefe(abs(max(r for _u, r in lagen44) - 21.5) < 1e-6, f"Stange Ø 44: oben {lagen44}")
# Läuft davor „Rundum schruppen“ (Schaftfräser Ø 10, Aufmaß 0,3), stuft die Rundung ab dem, was es
# stehen lässt – früher auch dann ab der rohen Stange, den schon abgenommenen Mantel in der Luft.
schrupp = vo.lege_an(
    job, tc3, achse, 2.0, 4.0, 0.3, abstaende=(3.5, 5.0, 2.0), nur_noetig=True, stetig=True
)
jo.verschiebe_neben(job, schrupp, op1, False)
op1.touch()
doc.recompute()


def oben_jetzt():
    """Der Radius, ab dem die Rundung im Job stuft (ihre oberste Stufe plus ap)."""
    return max(r for _u, r in ro.plan_der_operation(op1, g_op, kugel4, job=job).lagen) + 0.5


oben = oben_jetzt()
print(f"Stange Ø 44 nach dem Schruppen: Stufen ab {oben:.3f}, {op1.Bahnen} Bahnen")
pruefe(20.3 <= oben < 20.4, f"nach dem Schruppen Stufen ab {oben}")
pruefe(
    10 < op1.Bahnen < len(lagen44) and abs(op1.StufenAb - oben) < 1e-6,
    f"nach dem Schruppen {op1.Bahnen} von {len(lagen44)} Bahnen, Stufen ab {op1.StufenAb}",
)
# In 3D nachgefahren: Über dem Anfang der Stufen steht nach dem Schruppen nichts mehr, bis zum Rand
# der Kugel hinten; Eilgang und Freivorschub der Rundung nehmen nichts weg.
_r, a_hinten44, a_vorne44 = vo.stange(job, FreeCAD.Vector(achse_l))
stange44 = vx.Voxelstange(22.0, a_hinten44, a_vorne44, h=0.25)
stange44.fahre(vo.rechne(schrupp, job, modell, 5.0).punkte, 5.0, False)
hinten44 = g_op.teil_hinten - 3.0 - 4.0
rand44 = np.hypot(stange44.yc[:, None], stange44.yc[None, :])
steht = stange44.material[stange44.ac > hinten44 + 0.25].any(axis=0)
pruefe(rand44[steht].max() <= oben + 0.01, f"nach dem Schruppen steht {rand44[steht].max():.3f}")
bahn44 = ro.rechne(op1, job, modell)
weg44 = stange44.fahre(bahn44.punkte, 2.0, True)
im_freien = np.array([p.eilgang or p.frei for p in bahn44.punkte])
pruefe(weg44.sum() > 0, "die Rundung nimmt nach dem Schruppen nichts weg")
pruefe(not weg44[im_freien].any(), f"Eilgang/Freivorschub nimmt {weg44[im_freien].sum()} Voxel weg")
hoch = max(p.r for p in bahn44.punkte if p.eilgang)
pruefe(hoch >= 22.0 + 2.0 - 1e-6, f"Eilgang bei r {hoch}, nicht über der rohen Stange")


# Sonst wie ohne Schruppen, ab der rohen Stange: Es endet zu kurz (die Kugel führe hinten seitlich
# in die rohe Stange) – mit kleinem Überlauf oder weil das Futter es begrenzt –, es nimmt nur
# gewählte Flächen, ist abgeschaltet, läuft danach oder hält Abstand zur Spitze des Reitstocks.
def pruefe_roh(fall):
    ab = oben_jetzt()
    pruefe(abs(ab - 22.0) < 1e-6, f"Schruppen {fall}: Stufen ab {ab} statt 22")


for name, wert_, fall in (
    ("Ueberlauf", 1.9, "endet zu kurz"),
    ("AbstandFutter", 60.0, "am Futter begrenzt"),
    ("Flaechen", ["Face1"], "nur an gewählten Flächen"),
    ("Active", False, "abgeschaltet"),
):
    vorher_ = getattr(schrupp, name)
    setattr(schrupp, name, wert_)
    pruefe_roh(fall)
    setattr(schrupp, name, vorher_)
schrupp.Ueberlauf = 2.0  # genau bis zum Rand der Kugel: 2 + 5 = 3 + 4
pruefe(abs(oben_jetzt() - oben) < 1e-6, f"Schruppen genau bis zum Rand: {oben_jetzt()}")
schrupp.Ueberlauf = 3.5
jo.verschiebe_neben(job, schrupp, op1, True)
pruefe_roh("nach der Rundung")
jo.verschiebe_neben(job, schrupp, op1, False)
vr._merke_reitstock(job, True)
pruefe_roh("mit Reitstock")
vr._merke_reitstock(job, False)
pruefe(abs(oben_jetzt() - oben) < 1e-6, f"Schruppen wieder wie zuvor: {oben_jetzt()}")
# Schaltet man das Schruppen danach ab, rechnet das Addon Rundung und Kanten von selbst neu
# (gui_materialstand) – sonst führe die erste Stufe 2 mm tief in die rohe Stange.
doc.recompute()
gms.nachrechnen(doc)
pruefe(not ro.veraltete(job), "nach dem Neuberechnen veraltet")
bahnen_mit = op1.Bahnen
schrupp.Active = False
doc.recompute()
pruefe(ro.veraltete(job) == [op1, op2], f"abgeschaltet: veraltet {ro.veraltete(job)}")
neu44 = gms.nachrechnen(doc)
pruefe(neu44 == [op1, op2] and op1.Bahnen == len(lagen44) > bahnen_mit, f"abgeschaltet: {neu44}")
pruefe(not gms.nachrechnen(doc), "abgeschaltet: zweimal nachgerechnet")
doc.removeObject(schrupp.Name)
job.Stock.Radius = 20.0
# Die Kennung hängt nicht am Vernetzen für die Anzeige (der Hüllquader wird dabei eng): sonst
# passt die Kennung aus dem Nebenrechner nie, und „Anlegen“ erkennt im Hauptfaden noch einmal.
frisch = vr.modell(job).Shape.copy()
vor = ro.modellkennung(frisch)
frisch.tessellate(0.05)
pruefe(ro.modellkennung(frisch) == vor == kennung, f"Kennung: {vor} / {ro.modellkennung(frisch)}")


# It counts the faces without building the list of them (700 ms and 230 MB at an STL body with
# 68,080 faces, in the window), and the number stays the one stored in the jobs – also where a face
# is used several times, upside down or in another place.
class _NoFaceList:
    def __init__(self, shape):
        self.shape = shape

    def __getattr__(self, name):
        if name == "Faces":
            raise AssertionError("modellkennung() builds the list of all faces")
        return getattr(self.shape, name)


try:
    pruefe(ro.modellkennung(_NoFaceList(frisch)) == kennung, "Kennung ohne Flächenliste anders")
except AssertionError as liste:
    pruefe(False, str(liste))
quader = Part.makeBox(10, 10, 10)
gedreht = Part.Shape(quader)
gedreht.Placement = FreeCAD.Placement(
    FreeCAD.Vector(30, 0, 0), FreeCAD.Rotation(FreeCAD.Vector(1, 1, 0), 30)
)
seite = quader.Faces[0]
umgedreht = Part.Shape(seite)
umgedreht.reverse()
for name, form in (
    ("the same solid twice", Part.makeCompound([quader, quader])),
    ("a solid and itself elsewhere", Part.makeCompound([quader, gedreht])),
    ("one face three times, once reversed", Part.makeCompound([seite, seite, umgedreht])),
    ("nested", Part.makeCompound([Part.makeCompound([quader, gedreht]), quader, seite])),
):
    zahl = int(ro.modellkennung(form).split("/")[0])
    pruefe(zahl == len(form.Faces), f"Kennung, {name}: {zahl} statt {len(form.Faces)} Flächen")
# Hinten: 3 mm Überlauf plus der Radius hinter dem Teilende (in die Stange zum Abstechen).
bahn1 = ro.rechne(op1, job, modell)
a_min = min(p.a for p in bahn1.punkte if not p.eilgang)
pruefe(abs(a_min - (g_job.teil_hinten - 3.0 - 2.0)) < 1e-6, f"hinten bis a {a_min}")
frei_vorn = [p for p in bahn1.punkte if not p.eilgang and p.frei]
# Vorn in der Luft im Freivorschub – bis freiwege.VORLAUF Weg vor der Stange: Die Kugel trifft
# sie bei a = Stange vorn + ihre halbe Breite auf Höhe der Stange (oberste Stufe, Spitze 0,5 unter
# der Stange: √(2² − 1,5²) = 1,32 statt des Radius 2 – sonst 18 mm Wendelweg Luft im Vorschub).
r_stange, _hinten, a_stange = vo.stange(job, FreeCAD.Vector(achse_l))
for r_lage in sorted({round(p.r, 6) for p in frei_vorn}):
    breite = math.sqrt(max(0.0, 4.0 - max(0.0, 2.0 - (r_stange - r_lage)) ** 2))
    pruefe(abs(rg.breite_bis(kugel4, r_stange - r_lage) - breite) < 0.002, f"Breite bei {r_lage}")
    a_frei = min(p.a for p in frei_vorn if abs(p.r - r_lage) < 1e-6)
    luft = a_stange + breite
    pruefe(a_frei > luft, f"Freivorschub bis ins Material bei r {r_lage}: {a_frei} ≤ {luft}")
    pruefe(a_frei < luft + 0.2, f"Luft im Schnittvorschub bei r {r_lage}: {a_frei} − {luft}")
pruefe(frei_vorn, "kein Freivorschub vorn")
# Die Stange zu kurz für den Überlauf: ein Satz.
op1.Ueberlauf = 30.0
try:
    ro.rechne(op1, job, modell)
    pruefe(False, "zu kurze Stange ohne Satz")
except ValueError as satz:
    print("Satz:", satz)
    pruefe("weiter heraus" in str(satz), f"Satz: {satz}")

# --- Die Vorschau im Assistenten (gui_rundgewinde, auf einem Nebenrechner) ----------------------
enden = rg.Enden(20.0, g.teil_vorne + 1.0, g.teil_hinten - 40.0, 3.0)
v = rg.vorschau(g, kugel4, radien, rg.RADIENFRAESER, 0.5, 0.4, 0.02, enden, enden)
print(
    f"Vorschau: Rundung {v.rundung.wendel_bahnen} Bahnen in {v.stufen} Tiefen, Kanten "
    f"{v.kanten.wendel_bahnen if v.kanten else 0}, Rest {v.rest_grund:.4f}/{v.rest_kanten:.4f}"
)
pruefe(
    not v.satz and v.stufen == 6 and v.kanten is not None and v.kanten.wendel_bahnen == 2,
    f"Vorschau: {v.satz!r}, {v.stufen} Tiefen",
)
pruefe(
    v.rest_grund <= rg.TOLERANZ and v.rest_kanten <= rg.TOLERANZ and v.eindringen <= 0.005,
    f"Vorschau: Rest {v.rest_grund}, {v.rest_kanten}, Eindringen {v.eindringen}",
)
v5 = rg.vorschau(g, ff.kugel(2.5), radien, rg.RADIENFRAESER, 0.5, 0.4, 0.02, enden, enden)
pruefe(v5.rundung is None and "Ø 4" in v5.satz, f"Vorschau Ø 5: {v5.satz!r}")

print(f"Dauer {time.time() - beginn:.1f} s")
if fehler:
    print(f"{len(fehler)} Fehler")
    sys.exit(1)
print("OK test_rundgewinde")
