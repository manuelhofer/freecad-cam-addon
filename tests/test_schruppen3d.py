# Prüft „3D-Schruppen“ (W-006 4.2 Punkt 1) mit dem Standardfräser (Ø 12, ae 1,5, ap 25, vf 902)
# und Aufmaß 0,3. (a) Platte 60 × 60 × 10 mit einer Kuppel (Kugel R 25, Mitte (30, 30, −5): Fuß
# Ø 40 auf z 10, oben z 20), das Rohteil bis z 20: eine Lage mit vollem ap auf 10,3 und
# Zwischenlagen darüber. Im Quader nirgends ins Teil, im Eilgang nichts abgetragen; auf der Platte
# genau das Aufmaß, auf der Kuppel – senkrecht zur Kugel gemessen – mindestens das Aufmaß (bis
# auf die Spitze, wo das Rohteil endet) und höchstens Treppe plus Aufmaß (1,7). Ohne
# Zwischenlagen stünde dort viel mehr. (b) Eine Schale (Kugel R 25 in einen Block 60 × 60 × 20
# gesenkt, Grund z 10): nur Zwischenlagen, je über die Rampe, nirgends ins Teil; in der Höhlung
# bleibt unter der ebenen Stirn mehr stehen (der Bogen unter dem Fräser, 0,7 mm) – bis 2,5.
# (c) Ohne Freiformfläche ein Satz. (d) Die Operation im Job: „3D-Schruppen T1“, Art
# „schruppen3d“ mit dem Einsatz „Schruppen“. (e) Die Zwischenlagen von unten (VON_UNTEN): Kuppel,
# nur darüber, Schale, Schale + 5 – kürzer, die Treppe in derselben Grenze, nichts ins Teil, nichts
# im Eilgang, kein Eintauchen; die Vorschau höchstens 15 % neben der fertigen Zeit; die flache
# Kuppel im gröberen Raster ohne genaue Grenze sicher; zwei Kuppeln mit Spalt nicht schlechter; mit
# Materialstand (die Platte ringsum schon geräumt) kürzer als von oben und nicht unsicherer.
import dataclasses
import math
import os
import pathlib
import sys
import tempfile
import time

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import numpy as np
import Part
from Path.Tool.camassets import user_asset_store

from camaddon import fraeserform as ff
from camaddon import hoehenfeld as hf
from camaddon import job_schnittwerte as js
from camaddon import materialstand as mst
from camaddon import pruefstand as ps
from camaddon import raeumen_bahn as rb
from camaddon import restmaterial as rm
from camaddon import schlichten3d_bahn as sb
from camaddon import schruppen3d as r3op
from camaddon import schruppen3d_bahn as r3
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
werkzeug = wz.standardwerkzeug()
form = ff.scheibe(werkzeug.durchmesser / 2)
VF, EINTAUCHEN = 902.0, 270.0


def werte(oben, **weiter):
    grund = {
        "form": form,
        "zustellung": 25.0,
        "zeilenabstand": 1.5,
        "aufmass": 0.3,
        "oben": oben,
        "sicher": oben + 5.0,
        "rohteil": (0.0, 60.0, 0.0, 60.0),
        "schneidenlaenge": werkzeug.schneidenlaenge,
        "eintauchwinkel": werkzeug.eintauchwinkel,
        "vorschub": VF,
        "eintauchen": EINTAUCHEN,
    }
    grund.update(weiter)
    return rb.Raeumwerte(**grund)


def im_quader(teil, bahn, oben, start=None):
    """(Quader nach der Bahn, Sollhöhe je Zelle, x, y) – das Rohteil bis `oben`, mit `start(q)`
    vorher geformt."""
    q = rm.Quader(0, 60, 0, 60, teil.BoundBox.ZMin - 1.0, oben, 0.25)
    if start is not None:
        start(q)
    for von, nach in zip(bahn.punkte, bahn.punkte[1:], strict=False):
        stuecke = ps._stuecke(von, nach)
        q.fahre_stuecke([s[0] for s in stuecke], [s[1] for s in stuecke], form)
    soll = hf.hoehen(vf.vernetze(teil, 0.005).netz, q.x, q.y)
    xs, ys = np.meshgrid(q.x, q.y, indexing="ij")
    return q, soll, xs, ys


def gemessen(teil, bahn, oben, start=None, rohteil=(0, 60, 0, 60)):
    k = ps.messen([ps.Bahnlauf(bahn.punkte, VF, EINTAUCHEN)], teil, rohteil, oben, form,
                  1.5, 25.0, start=start)  # fmt: skip
    return k


# --- (a) Die Kuppel ---------------------------------------------------------------------------------
platte = Part.makeBox(60, 60, 10)
kappe = Part.makeSphere(25, V(30, 30, -5)).common(Part.makeBox(60, 60, 15, V(0, 0, 10)))
teil = platte.fuse(kappe).removeSplitter()
kugel = [f"Face{i + 1}" for i, f in enumerate(teil.Faces) if isinstance(f.Surface, Part.Sphere)]
t0 = time.time()
bahn = r3.planen(teil, kugel, werte(20.0))
print(ascii(f"Kuppel: {bahn.variante} {bahn.zeit:.2f} min, {bahn.lagen} + {bahn.zwischenlagen} "
            f"Lagen, {bahn.ringe} Ringe, Rechenzeit {time.time() - t0:.1f} s, {bahn.zeiten}"))  # fmt: skip
pruefe(bahn.lagen == 1 and bahn.zwischenlagen >= 7, f"Lagen {bahn.lagen} + {bahn.zwischenlagen}")
pruefe(abs(bahn.z_min - 10.3) < 1e-6, f"tiefste Lage {bahn.z_min}")
# 6,1 min: bis P-2026-10-01-48 5,4 – die Ringe der Hauptlage bissen in die Kuppel (Eingriff bis
# 4,8 ae, siebenmal senkrecht ins Material); die Ringe um sie herum (P-2026-10-01-49) nehmen
# höchstens 1,6 ae.
pruefe(bahn.zeit < 6.5, f"Zeit {bahn.zeit:.2f} min")
k = gemessen(teil, bahn, 20.0)
print(ascii(ps.zeile(k)))
pruefe(k.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"Kuppel: ins Teil {k.einschnitt:.3f}")
pruefe(k.eingriff_max < 2.0 and k.voll <= ps.BREIT_WEG, f"Kuppel: Eingriff {ps.zeile(k)}")
pruefe(k.eilgang_abtrag <= 1e-9, f"Kuppel: im Eilgang {k.eilgang_abtrag:.1f} mm³")


def umwege_oben(b):
    """Zwei Eilgänge auf einer Höhe über allen Schnitten nacheinander, die mehr als 1 mm umgehen
    – vor dem Einfahren „von außen“ fuhr das Räumen bis 0.280.8 oben erst über den Anfang des
    Laufs, dann daneben (P-2026-10-24-28; an dieser Kuppel fünfmal)."""
    oben = max(p.z for p in b.punkte if not p.eilgang) + 0.5
    return [
        (p, q, r)
        for p, q, r in zip(b.punkte, b.punkte[1:], b.punkte[2:], strict=False)
        if q.eilgang
        and r.eilgang
        and p.z > oben
        and abs(p.z - q.z) < 1e-9
        and abs(q.z - r.z) < 1e-9
        and math.hypot(q.x - p.x, q.y - p.y) + math.hypot(r.x - q.x, r.y - q.y)
        > math.hypot(r.x - p.x, r.y - p.y) + 1.0
    ]


pruefe(not umwege_oben(bahn), f"Kuppel: {len(umwege_oben(bahn))} Eilgang-Umwege oben")
q, soll, xs, ys = im_quader(teil, bahn, 20.0)
r = np.hypot(xs - 30, ys - 30)
rest = q.h - soll
platte_frei = r > 21.0
pruefe(
    np.all(np.abs(rest[platte_frei] - 0.3) < 0.02),
    f"Platte: {rest[platte_frei].min():.3f} … {rest[platte_frei].max():.3f} statt 0,3",
)
senkrecht = np.sqrt((xs - 30) ** 2 + (ys - 30) ** 2 + (q.h + 5) ** 2) - 25.0
kuppel = r < 19.5
flanke = kuppel & (r > 4.5)  # die Spitze bis r 3,9 liegt keine 0,3 unter dem Rohteil
print(ascii(f"Kuppel senkrecht: {senkrecht[flanke].min():.3f} … {senkrecht[kuppel].max():.3f}"))
pruefe(senkrecht[flanke].min() > 0.25, f"Kuppel: nur {senkrecht[flanke].min():.3f} stehen")
pruefe(senkrecht[kuppel].max() < 1.7, f"Kuppel: Treppe {senkrecht[kuppel].max():.3f}")
# Nur über der Kuppel (Frage 6; Manuel, 2026-10-17: „oder ist rohteil schon fertig so das nurnoch
# die tasche zu fräsen ist“): Ganz gerechnet zählt die Bahn, was rings um die Kuppel steht (über Fuß
# r 20, Fräserradius und Zeilenabstand hinaus: r 27,5). Mit dem Haken gilt es als gefräst – im
# Quader ist es das (bis aufs Aufmaß): nirgends ins Teil, nichts im Eilgang, keine Helix am Rand
# (hinab daneben im Freien); die Kuppel wie oben, und kürzer (3,9 statt 6,1 min).
pruefe(
    bahn.drumherum > r3.DRUMHERUM_AB and not bahn.nur_ueber,
    f"ganz: drumherum {bahn.drumherum:.0f} mm³",
)
nur = r3.planen(teil, kugel, werte(20.0), nur_ueber=True)
print(ascii(f"Kuppel, nur darüber: {nur.zeit:.2f} min (ganz {bahn.zeit:.2f}), {nur.ringe} Ringe, "
            f"drumherum {nur.drumherum:.0f} mm³"))  # fmt: skip
pruefe(nur.nur_ueber and abs(nur.drumherum - bahn.drumherum) < 1.0, f"nur: {nur.drumherum}")
pruefe(nur.zeit < bahn.zeit, f"nur darüber nicht kürzer: {nur.zeit:.2f} min")
netz_teil = vf.vernetze(teil, 0.005).netz


def ringsum_gefraest(q):
    soll_q = hf.hoehen(netz_teil, q.x, q.y)
    gx, gy = np.meshgrid(q.x, q.y, indexing="ij")
    aussen = (np.hypot(gx - 30, gy - 30) > 26.5) & np.isfinite(soll_q)
    q.h[aussen] = np.minimum(q.h[aussen], soll_q[aussen] + 0.3)


k_nur = gemessen(teil, nur, 20.0, ringsum_gefraest)
print(ascii(ps.zeile(k_nur)))
pruefe(k_nur.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"nur darüber: ins Teil {k_nur.einschnitt:.3f}")
pruefe(k_nur.eilgang_abtrag <= 1e-9, f"nur darüber: im Eilgang {k_nur.eilgang_abtrag:.1f} mm³")
# Die Ringe vom Rand des Klotzes her (wie das Räumen mit Materialstand): am letzten Ringschritt
# 2,6 ae auf 2 mm – der Biss beim Schritt zum nächsten Ring (ein Kreisabschnitt 1,7 mm hoch, 85
# mm³ bei 9,7 Tiefe), den jeder Ringschritt hat (70 mm³ bei 1,5); das 3-mm-Fenster des Prüfstands
# sieht ihn nur hier, weil davor ein kurzer Satz steht statt eines langen, der ihn mittelt.
pruefe(
    k_nur.eingriff_max < 3.0 and k_nur.last_lang <= 20.0 and k_nur.voll <= ps.BREIT_WEG,
    f"nur darüber: {ps.zeile(k_nur)}",
)
pruefe(k_nur.rampen == 0 and k_nur.kehren == 0, f"nur darüber: {ps.zeile(k_nur)}")
q_nur, soll_nur, xs_nur, ys_nur = im_quader(teil, nur, 20.0, ringsum_gefraest)
r_nur = np.hypot(xs_nur - 30, ys_nur - 30)
rest_nur = q_nur.h - soll_nur
ring = (r_nur > 21.0) & (r_nur < 26.0)
pruefe(
    np.all(np.abs(rest_nur[ring] - 0.3) < 0.02),
    f"nur darüber, um die Kuppel: {rest_nur[ring].min():.3f} … {rest_nur[ring].max():.3f}",
)
kuppel_nur = r_nur < 19.5
senk_nur = np.sqrt((xs_nur - 30) ** 2 + (ys_nur - 30) ** 2 + (q_nur.h + 5) ** 2) - 25.0
pruefe(senk_nur[kuppel_nur].max() < 1.7, f"nur darüber: Treppe {senk_nur[kuppel_nur].max():.3f}")
ohne = r3.planen(teil, kugel, werte(20.0), zwischen=0.0)
pruefe(ohne.zwischenlagen == 0, f"ohne Zwischenlagen: {ohne.zwischenlagen}")
q0, _soll, _xs, _ys = im_quader(teil, ohne, 20.0)
senkrecht0 = np.sqrt((xs - 30) ** 2 + (ys - 30) ** 2 + (q0.h + 5) ** 2) - 25.0
pruefe(senkrecht0[kuppel].max() > 5.0, f"ohne Zwischenlagen nur {senkrecht0[kuppel].max():.2f}")
gegen = r3.planen(teil, kugel, werte(20.0, gleichlauf=False))
pruefe(abs(gegen.zeit - bahn.zeit) < 0.5, f"Gegenlauf {gegen.zeit:.2f}, Gleichlauf {bahn.zeit:.2f}")

# --- (b) Die Schale ---------------------------------------------------------------------------------
block = Part.makeBox(60, 60, 20)
schale = block.cut(Part.makeSphere(25, V(30, 30, 35))).removeSplitter()
innen = [f"Face{i + 1}" for i, f in enumerate(schale.Faces) if isinstance(f.Surface, Part.Sphere)]
bahn_s = r3.planen(schale, innen, werte(20.0))
print(ascii(f"Schale: {bahn_s.zeit:.2f} min, {bahn_s.lagen} + {bahn_s.zwischenlagen} Lagen, "
            f"{bahn_s.ringe} Ringe, {bahn_s.rampen} Rampen"))  # fmt: skip
pruefe(
    bahn_s.zwischenlagen >= 5 and bahn_s.rampen == bahn_s.zwischenlagen,
    f"Schale: {bahn_s.zwischenlagen} Zwischenlagen, {bahn_s.rampen} Rampen",
)
k = gemessen(schale, bahn_s, 20.0)
print(ascii(ps.zeile(k)))
pruefe(k.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"Schale: ins Teil {k.einschnitt:.3f}")
pruefe(k.eilgang_abtrag <= 1e-9, f"Schale: im Eilgang {k.eilgang_abtrag:.1f} mm³")
q, soll, xs, ys = im_quader(schale, bahn_s, 20.0)
r = np.hypot(xs - 30, ys - 30)
abstand = 25.0 - np.sqrt((xs - 30) ** 2 + (ys - 30) ** 2 + (q.h - 35) ** 2)  # über der Schale
mitte = r < 16.0
print(ascii(f"Schale senkrecht: {abstand[mitte].min():.3f} … {abstand[mitte].max():.3f}"))
pruefe(abstand[mitte].min() > 0.25, f"Schale: nur {abstand[mitte].min():.3f} stehen")
pruefe(abstand[mitte].max() < 2.5, f"Schale: Treppe {abstand[mitte].max():.3f}")
# Das Rohteil steht 5 mm über dem Teil: Die Lagen über dem ganzen Teil (nichts gesperrt) fahren mit –
# als eine Lage, Ringe vom Rand her. Bis 0.366.5 fielen sie aus: Der Eilgang zur ersten Lage darunter
# endete 1,9 mm im Material (217 mm³), dann ging es senkrecht mit voller Stirn hinein, und über einer
# Kuppel blieb die Säule Rohteil stehen (Sicherheitsprüfung, nachgestellt am 2026-11-13).
bahn_s5 = r3.planen(schale, innen, werte(25.0))
k5 = gemessen(schale, bahn_s5, 25.0)
print(ascii(f"Schale, Rohteil 5 darüber: {bahn_s5.zeit:.2f} min – {ps.zeile(k5)}"))
pruefe(k5.eilgang_abtrag <= 1e-9, f"Schale + 5: im Eilgang {k5.eilgang_abtrag:.1f} mm³")
# Zwei Einfahrten streifen beim Hinabfahren die Kante der Stufe darüber (je 0,1 mm³ – so auch
# schon mit 1 mm Rohteil darüber); mit voller Stirn ins Volle (225 mm³) taucht keine mehr.
pruefe(k5.eintauchungen <= 2, f"Schale + 5: {k5.eintauchungen}-mal senkrecht ins Material")
pruefe(k5.voll <= ps.BREIT_WEG, f"Schale + 5: {k5.voll:.0f} mm in voller Breite")
pruefe(k5.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"Schale + 5: ins Teil {k5.einschnitt:.3f}")
q5, _soll5, xs5, ys5 = im_quader(schale, bahn_s5, 25.0)
rand5 = (np.hypot(xs5 - 30, ys5 - 30) > 27.0) & (xs5 > 1) & (xs5 < 59) & (ys5 > 1) & (ys5 < 59)
pruefe(
    float(q5.h[rand5].max()) < 21.2,
    f"Schale + 5: über dem Rand steht noch bis {float(q5.h[rand5].max()):.2f} (Teil 20)",
)
pruefe(bahn_s5.zeit < 6.0, f"Schale + 5: {bahn_s5.zeit:.2f} min (eine Lage für die 5 mm: etwa 5)")
bahn5 = r3.planen(teil, kugel, werte(25.0))
qk, _sollk, xk, yk = im_quader(teil, bahn5, 25.0)
spitze = np.hypot(xk - 30, yk - 30) < 4.0
pruefe(
    float(qk.h[spitze].max()) < 21.5,
    f"Kuppel + 5: über der Spitze steht bis {float(qk.h[spitze].max()):.2f} (Spitze 20)",
)

# Ein kleiner Block mit flacher Kuppel, das Rohteil 3 mm darüber: Die Lage über dem ganzen Teil hat
# breite Zeilen (0,8 R), das Einfahren endet nah am Rohteil. Es geht daneben hinab, dann seitlich
# hinein (Regel 1) – bis 0.463.10 tauchte der Fräser dort 1,4 mm überdeckt 2,4 mm tief ein (B-036).
klein = (
    Part.makeBox(20, 16, 6)
    .fuse(Part.makeSphere(40, V(10, 8, -25)).common(Part.makeBox(20, 16, 20, V(0, 0, 6))))
    .removeSplitter()
)
kappe_k = [f"Face{i + 1}" for i, f in enumerate(klein.Faces) if isinstance(f.Surface, Part.Sphere)]
for zwischen_k in (2.0, 3.0):
    bahn_k = r3.planen(
        klein, kappe_k, werte(18.0, rohteil=(0.0, 20.0, 0.0, 16.0)), zwischen_k, von_unten=True
    )
    erster = next(p for p in bahn_k.punkte if not p.eilgang)  # hinab auf die oberste Lage
    neben = math.hypot(
        max(0.0 - erster.x, erster.x - 20.0, 0.0), max(0.0 - erster.y, erster.y - 16.0, 0.0)
    )
    pruefe(
        neben >= form.radius,
        f"Block mit Kuppel, Lagen {zwischen_k:g}: hinab bei ({erster.x:.2f}; {erster.y:.2f}), "
        f"nur {neben:.2f} mm neben dem Rohteil",
    )
    k_k = gemessen(klein, bahn_k, 18.0, rohteil=(0, 20, 0, 16))
    print(ascii(f"Block mit Kuppel, Lagen {zwischen_k:g}: {bahn_k.zeit:.2f} min, hinab "
                f"{neben:.2f} mm neben dem Rohteil – {ps.zeile(k_k)}"))  # fmt: skip
    pruefe(
        k_k.eilgang_abtrag <= 1e-9 and k_k.einschnitt > -ps.EINSCHNITT_ZULAESSIG,
        f"Block mit Kuppel, Lagen {zwischen_k:g}: {ps.zeile(k_k)}",
    )

# --- (e) Zwischenlagen von unten (Frage 4, VON_UNTEN) ---------------------------------------------
# Je Zwischenlage ein Streifen an der Wand mit voller Tiefe, eine Lage erst, wo die Stufe sonst
# breiter als STUFE würde: kürzer als von oben, die Treppe auf der Kuppel in derselben Grenze,
# nichts ins Teil, nichts im Eilgang, nie senkrecht ins Material, keine Rampe (hinein von der
# freien Seite).
bahn_u = r3.planen(teil, kugel, werte(20.0), von_unten=True)
k_u = gemessen(teil, bahn_u, 20.0)
print(ascii(f"Kuppel von unten: {bahn_u.zeit:.2f} min (von oben {bahn.zeit:.2f}), {bahn_u.lagen} + "
            f"{bahn_u.zwischenlagen} Lagen – {ps.zeile(k_u)}"))  # fmt: skip
pruefe(bahn_u.zeit < bahn.zeit - 0.3, f"von unten: {bahn_u.zeit:.2f} statt {bahn.zeit:.2f} min")
pruefe(k_u.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"von unten: ins Teil {k_u.einschnitt:.3f}")
pruefe(k_u.eilgang_abtrag <= 1e-9, f"von unten: im Eilgang {k_u.eilgang_abtrag:.1f} mm³")
pruefe(k_u.eintauchungen == 0 and k_u.rampen == 0, f"von unten: {ps.zeile(k_u)}")
pruefe(k_u.eingriff_max < 2.0 and k_u.voll <= ps.BREIT_WEG, f"von unten: {ps.zeile(k_u)}")
q_u, _soll_u, xs_u, ys_u = im_quader(teil, bahn_u, 20.0)
senk_u = np.sqrt((xs_u - 30) ** 2 + (ys_u - 30) ** 2 + (q_u.h + 5) ** 2) - 25.0
print(ascii(f"Kuppel von unten senkrecht: {senk_u[flanke].min():.3f} … {senk_u[kuppel].max():.3f}"))
pruefe(senk_u[flanke].min() > 0.25, f"von unten: nur {senk_u[flanke].min():.3f} stehen")
pruefe(senk_u[kuppel].max() < 1.7, f"von unten: Treppe {senk_u[kuppel].max():.3f}")
pruefe(
    np.all(np.abs((q_u.h - _soll_u)[platte_frei] - 0.3) < 0.02),
    "von unten: auf der Platte nicht 0,3",
)
# Die Vorschau des Assistenten (gröberes Raster, ohne genaue Grenze: _RUECKFALL) zeigt eine
# ähnliche Zeit (höchstens 15 % daneben) und fährt nirgends im Eilgang ins Material.
grob_u = r3.planen(teil, kugel, werte(20.0), toleranz=hf.VORSCHAU_TOLERANZ,
                   schritt=r3.VORSCHAU_SCHRITT, von_unten=True)  # fmt: skip
k_grob_u = gemessen(teil, grob_u, 20.0)
print(ascii(f"Kuppel von unten, Vorschau: {grob_u.zeit:.2f} min (fertig {bahn_u.zeit:.2f}) – "
            f"{ps.zeile(k_grob_u)}"))  # fmt: skip
pruefe(abs(grob_u.zeit - bahn_u.zeit) <= 0.15 * bahn_u.zeit, f"Vorschau {grob_u.zeit:.2f} min")
pruefe(k_grob_u.eilgang_abtrag <= 1e-9, f"Vorschau: im Eilgang {k_grob_u.eilgang_abtrag:.1f} mm³")
pruefe(k_grob_u.eintauchungen == 0, f"Vorschau: {k_grob_u.eintauchungen}-mal senkrecht")
# Die flache Kuppel (Kugel R 60 über einer Platte 80 × 80): im gröberen Raster der Operation (0,75
# und 1,0, ohne genaue Grenze) nichts im Eilgang und nicht öfter senkrecht ins Material als von
# oben – vor _RUECKFALL im Raster 1,0 2,4 mm³ im Eilgang und fünfmal senkrecht (Gegenprüfer,
# 2026-11-13); die Vorschau höchstens 15 % neben der fertigen Bahn (vorher +16 %).
roh_f = (0.0, 80.0, 0.0, 80.0)
flach = (
    Part.makeBox(80, 80, 5)
    .fuse(Part.makeSphere(60, V(40, 40, -45)).common(Part.makeBox(80, 80, 10, V(0, 0, 5))))
    .removeSplitter()
)
kugel_f = [f"Face{i + 1}" for i, f in enumerate(flach.Faces) if isinstance(f.Surface, Part.Sphere)]
for schritt in (0.75, 1.0):
    alt_f = r3.planen(flach, kugel_f, werte(15.0, rohteil=roh_f), schritt=schritt)
    neu_f = r3.planen(flach, kugel_f, werte(15.0, rohteil=roh_f), schritt=schritt, von_unten=True)
    k_alt_f = gemessen(flach, alt_f, 15.0, rohteil=roh_f)
    k_neu_f = gemessen(flach, neu_f, 15.0, rohteil=roh_f)
    print(ascii(f"Flache Kuppel, Raster {schritt}: von unten {neu_f.zeit:.2f} min (von oben "
                f"{alt_f.zeit:.2f}, {k_alt_f.eintauchungen}-mal senkrecht) – "
                f"{ps.zeile(k_neu_f)}"))  # fmt: skip
    pruefe(k_neu_f.eilgang_abtrag <= 1e-9, f"flach {schritt}: Eilgang {k_neu_f.eilgang_abtrag:.1f}")
    pruefe(
        k_neu_f.eintauchungen <= k_alt_f.eintauchungen,
        f"flach {schritt}: {k_neu_f.eintauchungen}-mal senkrecht (oben {k_alt_f.eintauchungen})",
    )
    pruefe(k_neu_f.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"flach {schritt}: {k_neu_f.einschnitt}")
    pruefe(neu_f.zeit < alt_f.zeit, f"flach {schritt}: {neu_f.zeit:.2f} statt {alt_f.zeit:.2f} min")
fertig_f = r3.planen(flach, kugel_f, werte(15.0, rohteil=roh_f), von_unten=True)
grob_f = r3.planen(flach, kugel_f, werte(15.0, rohteil=roh_f), toleranz=hf.VORSCHAU_TOLERANZ,
                   schritt=r3.VORSCHAU_SCHRITT, von_unten=True)  # fmt: skip
k_grob_f = gemessen(flach, grob_f, 15.0, rohteil=roh_f)
print(ascii(f"Flache Kuppel, Vorschau: {grob_f.zeit:.2f} min (fertig {fertig_f.zeit:.2f}) – "
            f"{ps.zeile(k_grob_f)}"))  # fmt: skip
pruefe(abs(grob_f.zeit - fertig_f.zeit) <= 0.15 * fertig_f.zeit, f"Vorschau {grob_f.zeit:.2f}")
pruefe(k_grob_f.eilgang_abtrag <= 1e-9, f"Vorschau flach: Eilgang {k_grob_f.eilgang_abtrag:.1f}")
# Zwei Kuppeln mit einem Spalt, der sich erst über der Hauptlage öffnet (_spalt): Von unten käme
# der erste Ring mitten in den vollen Spalt (6,1 statt 3,3 ae, 3,87 statt 3,48 min) – der Abschnitt
# bleibt von oben: Eingriff und Zeit nicht über dem Weg von oben.
roh_s = (0.0, 66.0, 0.0, 40.0)
zwei = Part.makeBox(66, 40, 10)
for mx in (18.0, 48.0):
    zwei = zwei.fuse(
        Part.makeSphere(18, V(mx, 20, -3)).common(Part.makeBox(66, 40, 10, V(0, 0, 10)))
    )
zwei = zwei.removeSplitter()
kugeln = [f"Face{i + 1}" for i, f in enumerate(zwei.Faces) if isinstance(f.Surface, Part.Sphere)]
alt_s = r3.planen(zwei, kugeln, werte(15.0, rohteil=roh_s))
neu_s = r3.planen(zwei, kugeln, werte(15.0, rohteil=roh_s), von_unten=True)
k_alt_s = gemessen(zwei, alt_s, 15.0, rohteil=roh_s)
k_neu_s = gemessen(zwei, neu_s, 15.0, rohteil=roh_s)
print(ascii(f"Spalt von unten: {neu_s.zeit:.2f} min (von oben {alt_s.zeit:.2f}, Eingriff bis "
            f"{k_alt_s.eingriff_max:.2f} ae) – {ps.zeile(k_neu_s)}"))  # fmt: skip
pruefe(
    k_neu_s.eingriff_max <= k_alt_s.eingriff_max + 0.05,
    f"Spalt: Eingriff {k_neu_s.eingriff_max:.2f} statt {k_alt_s.eingriff_max:.2f} ae",
)
pruefe(neu_s.zeit <= alt_s.zeit + 1e-6, f"Spalt: {neu_s.zeit:.2f} statt {alt_s.zeit:.2f} min")
# Nur über der Kuppel: wie oben, von unten.
nur_u = r3.planen(teil, kugel, werte(20.0), nur_ueber=True, von_unten=True)
k_nur_u = gemessen(teil, nur_u, 20.0, ringsum_gefraest)
print(ascii(f"Kuppel, nur darüber, von unten: {nur_u.zeit:.2f} min – {ps.zeile(k_nur_u)}"))
pruefe(nur_u.zeit < nur.zeit, f"nur darüber von unten: {nur_u.zeit:.2f} statt {nur.zeit:.2f} min")
pruefe(k_nur_u.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"nur, von unten: {k_nur_u.einschnitt:.3f}")
pruefe(k_nur_u.eilgang_abtrag <= 1e-9, f"nur, von unten: Eilgang {k_nur_u.eilgang_abtrag:.1f}")
# Mit Materialstand (MIT_STAND): Ein Räumen davor hat die Platte ringsum schon bis aufs Aufmaß
# genommen. Bis 0.370.0 liefen die Zwischenlagen dann von oben (3,42 min) – jetzt von unten: kürzer
# (2,95 min), nichts ins Teil, nichts im Eilgang, nicht öfter senkrecht und nicht breiter im
# Eingriff als von oben, der Prüfstand nicht strenger.
q_stand = rm.Quader(0, 60, 0, 60, -1.0, 20.0, mst.SCHRITT)
voll_stand = q_stand.h.copy()
ringsum_gefraest(q_stand)
stand = mst.Materialstand(q_stand, voll_stand, ["Räumen T1"], [q_stand.h < voll_stand - 1e-9])
stand_o = r3.planen(teil, kugel, werte(20.0), stand=stand)
stand_u = r3.planen(teil, kugel, werte(20.0), stand=stand, von_unten=True)
k_stand_o = gemessen(teil, stand_o, 20.0, ringsum_gefraest)
k_stand_u = gemessen(teil, stand_u, 20.0, ringsum_gefraest)
print(ascii(f"Kuppel mit Materialstand: von unten {stand_u.zeit:.2f} min (von oben "
            f"{stand_o.zeit:.2f}), {stand_u.lagen} + {stand_u.zwischenlagen} Lagen – "
            f"{ps.zeile(k_stand_u)}"))  # fmt: skip
pruefe(
    stand_u.zeit < stand_o.zeit - 0.3,
    f"Materialstand: von unten {stand_u.zeit:.2f} statt {stand_o.zeit:.2f} min",
)
pruefe(k_stand_u.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"Stand: ins Teil {k_stand_u.einschnitt}")
pruefe(k_stand_u.eilgang_abtrag <= 1e-9, f"Stand: im Eilgang {k_stand_u.eilgang_abtrag:.1f} mm³")
pruefe(
    k_stand_u.eintauchungen <= k_stand_o.eintauchungen
    and k_stand_u.eingriff_max <= k_stand_o.eingriff_max + 0.05,
    f"Stand: {ps.zeile(k_stand_u)} (von oben {ps.zeile(k_stand_o)})",
)
pruefe(
    set(ps.urteile(k_stand_u)) <= set(ps.urteile(k_stand_o)),
    f"Stand: {ps.urteile(k_stand_u)} (von oben {ps.urteile(k_stand_o)})",
)


# Materialstand, in dem noch fast alles steht (eine Tasche 12 × 12 in der Ecke geräumt): Die Lage
# mit voller Tiefe fährt vom Rand des stehenden Materials her statt wie eine Zwischenlage mit
# Ringen um das Teil – die schnellere der beiden gilt. Bis 0.371.1: 5,80 min, Eingriff bis 5,8 ae
# (191 mm über 1,25 ae), fünf Rampen.
def tasche_geraeumt(quader):
    gx, gy = np.meshgrid(quader.x, quader.y, indexing="ij")
    drin = (gx <= 12.0) & (gy <= 12.0)
    quader.h[drin] = np.minimum(quader.h[drin], 10.3)


q_tasche = rm.Quader(0, 60, 0, 60, -1.0, 20.0, mst.SCHRITT)
voll_tasche = q_tasche.h.copy()
tasche_geraeumt(q_tasche)
stand_tasche = mst.Materialstand(
    q_tasche, voll_tasche, ["Räumen T3"], [q_tasche.h < voll_tasche - 1e-9]
)
tasche_u = r3.planen(teil, kugel, werte(20.0), stand=stand_tasche, von_unten=True)
k_tasche_u = gemessen(teil, tasche_u, 20.0, tasche_geraeumt)
print(ascii(f"Kuppel, Tasche daneben geräumt: {tasche_u.zeit:.2f} min, Hauptlage vom Rand des "
            f"Materials {tasche_u.haupt_vom_stand} – {ps.zeile(k_tasche_u)}"))  # fmt: skip
pruefe(
    tasche_u.haupt_vom_stand and tasche_u.zeit < 5.2,
    f"Tasche daneben: {tasche_u.zeit:.2f} min, vom Rand {tasche_u.haupt_vom_stand}",
)
pruefe(
    k_tasche_u.einschnitt > -ps.EINSCHNITT_ZULAESSIG and k_tasche_u.eilgang_abtrag <= 1e-9,
    f"Tasche daneben: Einschnitt {k_tasche_u.einschnitt:.3f}, Eilgang {k_tasche_u.eilgang_abtrag}",
)
pruefe(k_tasche_u.eingriff_max < 2.5, f"Tasche daneben: {ps.zeile(k_tasche_u)}")
pruefe(not stand_u.haupt_vom_stand, "ringsum geräumt: die Hauptlage vom Rand war nicht schneller")
# Ein ebener Materialstand (das Rohteil von 25 auf 20 plangefräst) ist ein niedrigeres Rohteil:
# dieselbe Bahn wie mit Rohteil 20 ohne Stand – bis 0.371.0 rechnete dann jede Lage wie eine
# Zwischenlage (5,82 statt 4,93 min, Eingriff bis 5,8 statt 1,9 ae, vier Rampen).
q_plan = rm.Quader(0, 60, 0, 60, -1.0, 25.0, mst.SCHRITT)
voll_plan = q_plan.h.copy()
q_plan.h[:] = np.minimum(q_plan.h, 20.0)
stand_plan = mst.Materialstand(q_plan, voll_plan, ["Planfräsen T2"], [q_plan.h < voll_plan - 1e-9])
plan_u = r3.planen(teil, kugel, werte(25.0), stand=stand_plan, von_unten=True)


def plan_gefraest(quader):
    quader.h[:] = np.minimum(quader.h, 20.0)


k_plan_u = gemessen(teil, plan_u, 25.0, plan_gefraest)
print(ascii(f"Kuppel, auf 20 plangefräst: {plan_u.zeit:.2f} min (Rohteil 20 ohne Stand "
            f"{bahn_u.zeit:.2f}), {plan_u.lagen} + {plan_u.zwischenlagen} Lagen – "
            f"{ps.zeile(k_plan_u)}"))  # fmt: skip
pruefe(
    abs(plan_u.zeit - bahn_u.zeit) <= 0.05 * bahn_u.zeit and plan_u.lagen == bahn_u.lagen,
    f"plangefräst: {plan_u.zeit:.2f} min, {plan_u.lagen} Lagen (Rohteil 20: {bahn_u.zeit:.2f}, "
    f"{bahn_u.lagen})",
)
pruefe(k_plan_u.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"plangefräst: {k_plan_u.einschnitt:.3f}")
pruefe(k_plan_u.eilgang_abtrag <= 1e-9, f"plangefräst: Eilgang {k_plan_u.eilgang_abtrag:.1f}")
pruefe(
    k_plan_u.eintauchungen == 0 and k_plan_u.eingriff_max < 2.5,
    f"plangefräst: {ps.zeile(k_plan_u)}",
)
# Die Schale (eine Höhlung: die erste Lage über die Rampe, dann je hinein vom Freien in der Mitte)
# und die Schale mit 5 mm Rohteil darüber (die unterste Lage über dem ganzen Teil nimmt alles
# darüber mit).
schale_u = r3.planen(schale, innen, werte(20.0), von_unten=True)
k_su = gemessen(schale, schale_u, 20.0)
print(ascii(f"Schale von unten: {schale_u.zeit:.2f} min (von oben {bahn_s.zeit:.2f}), "
            f"{schale_u.rampen} Rampen – {ps.zeile(k_su)}"))  # fmt: skip
pruefe(k_su.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"Schale von unten: ins Teil {k_su.einschnitt}")
pruefe(k_su.eilgang_abtrag <= 1e-9, f"Schale von unten: im Eilgang {k_su.eilgang_abtrag:.1f} mm³")
# Eine Höhlung (über der Hauptlage öffnet sich Erlaubtes ohne Verbindung zu ihrem Freien): Von
# unten ginge die erste Lage darin mit voller Tiefe über die Rampe, der erste Ring in voller Breite
# (4,4 ae) – sie bleibt bei der Reihenfolge von oben.
pruefe(
    schale_u.rampen == bahn_s.rampen and abs(schale_u.zeit - bahn_s.zeit) < 1e-6,
    f"Schale von unten: {schale_u.rampen} Rampen, {schale_u.zeit:.2f} min",
)
q_su, _s, xs_su, ys_su = im_quader(schale, schale_u, 20.0)
abst_u = 25.0 - np.sqrt((xs_su - 30) ** 2 + (ys_su - 30) ** 2 + (q_su.h - 35) ** 2)
mitte_u = np.hypot(xs_su - 30, ys_su - 30) < 16.0
print(
    ascii(f"Schale von unten senkrecht: {abst_u[mitte_u].min():.3f} … {abst_u[mitte_u].max():.3f}")
)
pruefe(abst_u[mitte_u].min() > 0.25, f"Schale von unten: nur {abst_u[mitte_u].min():.3f}")
pruefe(abst_u[mitte_u].max() < 2.5, f"Schale von unten: Treppe {abst_u[mitte_u].max():.3f}")
schale5_u = r3.planen(schale, innen, werte(25.0), von_unten=True)
k5u = gemessen(schale, schale5_u, 25.0)
print(ascii(f"Schale + 5 von unten: {schale5_u.zeit:.2f} min – {ps.zeile(k5u)}"))
pruefe(k5u.eilgang_abtrag <= 1e-9, f"Schale + 5 von unten: im Eilgang {k5u.eilgang_abtrag:.1f}")
pruefe(k5u.eintauchungen <= 2, f"Schale + 5 von unten: {k5u.eintauchungen}-mal senkrecht")
pruefe(k5u.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"Schale + 5 von unten: {k5u.einschnitt:.3f}")
q5u, _s5, xs5u, ys5u = im_quader(schale, schale5_u, 25.0)
rand5u = (
    (np.hypot(xs5u - 30, ys5u - 30) > 27.0) & (xs5u > 1) & (xs5u < 59) & (ys5u > 1) & (ys5u < 59)
)
pruefe(float(q5u.h[rand5u].max()) < 21.2, f"Schale + 5 von unten: {float(q5u.h[rand5u].max()):.2f}")
pruefe(schale5_u.zeit < 6.0, f"Schale + 5 von unten: {schale5_u.zeit:.2f} min")
# Dünne Wände ohne genaue Grenze: ein Ring mit 1,5 mm Wand und eine Spitze. Der vorsichtige Weg von
# unten brauchte im Raster 1,0 11,3 statt 5,4 min (74 Rampen, 52 % des Vorschubwegs in der Luft –
# Gegenprüfer, zweite Runde). Ohne genaue Grenze gilt deshalb die schnellere der beiden
# Reihenfolgen: nie langsamer als von oben, und der Prüfstand hat nichts auszusetzen.
ring_r = Part.makeCone(20, 19, 15, V(30, 30, 5)).cut(Part.makeCone(18.5, 18, 15.01, V(30, 30, 5)))
rippe = (
    Part.makeBox(60, 60, 5)
    .fuse(ring_r)
    .fuse(Part.makeCone(2.5, 0.5, 15, V(30, 30, 5)))
    .removeSplitter()
)
kegel_r = [f"Face{i + 1}" for i, f in enumerate(rippe.Faces) if isinstance(f.Surface, Part.Cone)]
for schritt_r in (1.0,):
    oben_r = r3.planen(rippe, kegel_r, werte(20.0), schritt=schritt_r)
    unten_r = r3.planen(rippe, kegel_r, werte(20.0), schritt=schritt_r, von_unten=True)
    k_r = gemessen(rippe, unten_r, 20.0)
    print(ascii(f"Rippe, Raster {schritt_r}: von unten {unten_r.zeit:.2f} min (von oben "
                f"{oben_r.zeit:.2f}) – {ps.zeile(k_r)}"))  # fmt: skip
    pruefe(
        unten_r.zeit <= oben_r.zeit + 1e-6,
        f"Rippe, Raster {schritt_r}: von unten {unten_r.zeit:.2f} statt {oben_r.zeit:.2f} min",
    )
    pruefe(k_r.eilgang_abtrag <= 1e-9, f"Rippe: im Eilgang {k_r.eilgang_abtrag:.1f} mm³")
    pruefe(k_r.luftanteil <= ps.LUFT_ZULAESSIG, f"Rippe: {k_r.luftanteil * 100:.0f} % Luft")

# --- (c) Ohne Freiformfläche ----------------------------------------------------------------------
andere = [f"Face{i + 1}" for i in range(len(teil.Faces)) if f"Face{i + 1}" not in kugel]
try:
    r3.planen(teil, andere, werte(20.0))
except ValueError as grund:
    pruefe("Keine Freiformfläche" in str(grund), f"ohne Freiform: {grund}")
else:
    pruefe(False, "ohne Freiform: kein Satz")

# --- (d) Die Operation im Job ---------------------------------------------------------------------
import Path.Main.Job as PathJob

user_asset_store.set_dir(pathlib.Path(tempfile.mkdtemp()))
ue.uebergeben(wz.Bibliothek([werkzeug]))
doc = FreeCAD.newDocument("Kuppel")
objekt = doc.addObject("Part::Feature", "Teil")
objekt.Shape = teil
doc.recompute()
job = PathJob.Create("Job", [objekt])
job.Stock.ExtZpos = 0.0
doc.recompute()
einsatz = next(e for e in werkzeug.einsaetze(wz.ALLE) if e.art == wz.SCHRUPPEN)
tc = js.controller_ohne_transaktion(doc, job, werkzeug, einsatz)
doc.recompute()
op = r3op.lege_an(job, tc, 25.0, 1.5, 0.3, flaechen=kugel)
doc.recompute()
pruefe(op.Label == "3D-Schruppen T1", f"Name {op.Label}")
pruefe(op.ZwischenlagenVonUnten, "neu angelegt: Zwischenlagen nicht von unten")
pruefe(op.Lagen == 1 and op.Zwischen >= 7, f"Operation: {op.Lagen} + {op.Zwischen} Lagen")
pruefe(abs(float(op.FinalDepth) - 10.3) < 1e-6, f"Endtiefe {float(op.FinalDepth)}")
pruefe(js.operationsart(op) == "schruppen3d", f"Art {js.operationsart(op)}")
pruefe(
    getattr(op, "Strategie", None) == "Automatisch", f"Strategie {getattr(op, 'Strategie', None)}"
)
pruefe(
    "Entlang" in op.getEnumerationsOfProperty("Strategie"),
    f"Strategie ohne Entlang: {op.getEnumerationsOfProperty('Strategie')}",
)
print(ascii(f"Operation: {len(op.Path.Commands)} Befehle"))

# --- (e) Kontur-Schruppen in Z-Stufen ohne unnötiges Abheben (testteil schräge) -------------------
datei_schraege = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "beispiele",
    "testteil schräge.FCStd",
)
if os.path.isfile(datei_schraege):
    doc_s = FreeCAD.openDocument(datei_schraege)
    teil_s = next(o for o in doc_s.Objects if o.TypeId == "PartDesign::Body").Shape.copy()
    FreeCAD.closeDocument(doc_s.Name)
    bb_s = teil_s.BoundBox
    fl_s = [f"Face{i + 1}" for i in range(len(teil_s.Faces))]
    ERWARTET_S = {"Flachstahl 0mm": r3.ENTLANG, "Aufmass 1mm": r3.ENTLANG}
    for titel_s, pad_s in (("Flachstahl 0mm", 0.0), ("Aufmass 1mm", 1.0)):
        rt_s = (bb_s.XMin - pad_s, bb_s.XMax + pad_s, bb_s.YMin - pad_s, bb_s.YMax + pad_s)
        ob_s = bb_s.ZMax + pad_s
        w_auto = rb.Raeumwerte(
            form=form,
            zustellung=25.0,
            zeilenabstand=1.5,
            aufmass=0.3,
            oben=ob_s,
            sicher=ob_s + 5.0,
            rohteil=rt_s,
            schneidenlaenge=werkzeug.schneidenlaenge,
            eintauchwinkel=werkzeug.eintauchwinkel,
            vorschub=902.0,
            eintauchen=270.0,
            variante=r3.KONTUR,
        )
        b_auto = r3.planen(teil_s, fl_s, w_auto, von_unten=True)
        # Ohne Vorgabe (Automatik) nimmt das 3D-Schruppen „Entlang“, wo es geht (Manuel,
        # 2026-12-19: „schau das C der standart ist aber man andere sachen irgendwie auch
        # auswählen kann“) – die anderen rechnen mit, ihre Zeiten bleiben zum Vergleich.
        b_ohne = r3.planen(teil_s, fl_s, dataclasses.replace(w_auto, variante=""), von_unten=True)
        print(
            ascii(
                f"testteil schraege ({titel_s}): Automatik {b_ohne.variante}, Zeiten "
                f"{ {k: round(v, 2) for k, v in b_ohne.zeiten.items()} }, drumherum "
                f"{b_ohne.drumherum:.0f} mm3"
            )
        )
        pruefe(
            b_ohne.variante == ERWARTET_S[titel_s],
            f"testteil schraege ({titel_s}): Automatik nahm {b_ohne.variante}",
        )
        pruefe(
            r3.KONTUR in b_ohne.zeiten and len(b_ohne.zeiten) >= 3,
            f"testteil schraege ({titel_s}): Vergleichszeiten fehlen: {b_ohne.zeiten}",
        )
        w_raum = rb.Raeumwerte(
            form=form,
            zustellung=25.0,
            zeilenabstand=1.5,
            aufmass=0.3,
            oben=ob_s,
            sicher=ob_s + 5.0,
            rohteil=rt_s,
            schneidenlaenge=werkzeug.schneidenlaenge,
            eintauchwinkel=werkzeug.eintauchwinkel,
            vorschub=902.0,
            eintauchen=270.0,
            variante=r3.RAEUMEN,
        )
        b_raum = r3.planen(teil_s, fl_s, w_raum, von_unten=True)
        pruefe(
            b_auto.variante == r3.KONTUR,
            f"testteil schraege ({titel_s}): erwartet kontur, bekam {b_auto.variante}",
        )
        pruefe(
            b_auto.laeufe <= 2 and b_auto.laeufe * 5 < b_raum.laeufe,
            f"testteil schraege ({titel_s}): erwartet <= 2 Laeufe (vs {b_raum.laeufe}), bekam {b_auto.laeufe}",
        )
        pruefe(
            b_auto.zeit < b_raum.zeit * 0.7,
            f"testteil schraege ({titel_s}): kontur {b_auto.zeit:.2f} nicht deutlich schneller als raeumen {b_raum.zeit:.2f}",
        )
        k_s = ps.messen(
            [ps.Bahnlauf(b_auto.punkte, 902.0, 270.0)], teil_s, rt_s, ob_s, form, 1.5, 25.0
        )
        pruefe(
            k_s.einschnitt > -ps.EINSCHNITT_ZULAESSIG,
            f"testteil schraege ({titel_s}): Einschnitt {k_s.einschnitt:.3f}",
        )
        pruefe(
            k_s.eilgang_abtrag <= 1e-9,
            f"testteil schraege ({titel_s}): Eilgang {k_s.eilgang_abtrag:.1f}",
        )
        pruefe(
            k_s.eintauchungen == 0,
            f"testteil schraege ({titel_s}): {k_s.eintauchungen} Eintauchungen",
        )
        pruefe(k_s.voll <= 1e-6, f"testteil schraege ({titel_s}): Vollnut {k_s.voll:.1f} mm")
        print(
            ascii(
                f"testteil schraege ({titel_s}): kontur {b_auto.zeit:.2f} min ({b_auto.lagen}L, 1 Lauf) vs raeumen {b_raum.zeit:.2f} min – {ps.zeile(k_s)}"
            )
        )
    # Vorschauraster (1.0 mm) wählt ebenfalls kontur:
    rt_v = (bb_s.XMin, bb_s.XMax, bb_s.YMin, bb_s.YMax)
    w_v = rb.Raeumwerte(
        form=form,
        zustellung=25.0,
        zeilenabstand=1.5,
        aufmass=0.3,
        oben=bb_s.ZMax,
        sicher=bb_s.ZMax + 5.0,
        rohteil=rt_v,
        schneidenlaenge=werkzeug.schneidenlaenge,
        eintauchwinkel=werkzeug.eintauchwinkel,
        vorschub=902.0,
        eintauchen=270.0,
        variante=r3.KONTUR,
    )
    b_v = r3.planen(teil_s, fl_s, w_v, schritt=r3.VORSCHAU_SCHRITT, von_unten=True)
    pruefe(
        b_v.variante == r3.KONTUR,
        f"testteil schraege Vorschau: erwartet kontur, bekam {b_v.variante}",
    )
    # Torusfräser (R2): Eckradius darf die Neigungsprüfung nicht als flache Kuppel fehlleiten
    form_torus = ff.torus(5.0, 2.0)
    rt_t = (bb_s.XMin - 1.0, bb_s.XMax + 1.0, bb_s.YMin - 1.0, bb_s.YMax + 1.0)
    w_t = rb.Raeumwerte(
        form=form_torus,
        zustellung=5.0,
        zeilenabstand=2.0,
        aufmass=0.3,
        oben=bb_s.ZMax,
        sicher=bb_s.ZMax + 5.0,
        rohteil=rt_t,
        schneidenlaenge=26.0,
        eintauchwinkel=3.0,
        vorschub=902.0,
        eintauchen=270.0,
        variante=r3.KONTUR,
    )
    b_t = r3.planen(teil_s, fl_s, w_t, von_unten=True)
    pruefe(
        b_t.variante == r3.KONTUR, f"testteil schraege Torus: erwartet kontur, bekam {b_t.variante}"
    )
    pruefe(b_t.laeufe <= 3, f"testteil schraege Torus: erwartet <= 3 Laeufe, bekam {b_t.laeufe}")
    k_t = ps.messen(
        [ps.Bahnlauf(b_t.punkte, 902.0, 270.0)], teil_s, rt_t, bb_s.ZMax, form_torus, 2.0, 5.0
    )
    pruefe(
        k_t.einschnitt > -ps.EINSCHNITT_ZULAESSIG,
        f"testteil schraege Torus: Einschnitt {k_t.einschnitt:.3f}",
    )
    pruefe(k_t.eilgang_abtrag <= 1e-9, f"testteil schraege Torus: Eilgang {k_t.eilgang_abtrag:.1f}")
    pruefe(k_t.eintauchungen == 0, f"testteil schraege Torus: {k_t.eintauchungen} Eintauchungen")

# --- (f) „Entlang“: gerade Zeilen längs der Schräge – wählbar, und die Automatik, wo es geht -------
# Ohne gemeinsame Richtung (die Kuppel) ein Satz statt einer Bahn.
try:
    r3.planen(teil, kugel, werte(20.0, variante=r3.ENTLANG))
except ValueError as grund:
    pruefe("Entlang" in str(grund) and "Richtung" in str(grund), f"Entlang an der Kuppel: {grund}")
else:
    pruefe(False, "Entlang an der Kuppel: kein Satz")


def stand_start(stand):
    """`start(q)` für ps.messen und abtrag_seiten: der Quader beginnt mit dem Materialstand."""

    def start(q):
        if q.h.shape == stand.quader.h.shape:
            q.h[:] = np.minimum(q.h, stand.quader.h)
        else:
            q.h[:] = np.minimum(q.h, stand.hoehen_an(q.x, q.y, naechste=True))

    return start


def abtrag_seiten(teil_, bahn_, rohteil_, oben_, form=form, start=None):
    """(Rest über dem Teil in mm³, Anteil des Schnittwegs im Gleichlauf) – im Quader, Raster
    0,25: je Stück Vorschub (höchstens 1 mm), ob der Abtrag rechts der Fahrt liegt (M3:
    Gleichlauf; über 80 % rechts zählt). Danach steht in `abtrag_seiten.neben`, was neben dem
    Teil (von oben gesehen) noch über seiner Unterkante steht (mm³), in `abtrag_seiten.tiefe`
    die größte Tiefe im Eingriff (das Höchste, das ein Stück Vorschub trifft, über der Spitze –
    auch neben der Schneide: Schaft), in `abtrag_seiten.mitte` das Dickste, das unter der
    inneren Hälfte der Stirn wegkam (mm; 0: nur der Randstreifen schneidet), und in
    `abtrag_seiten.stich` das Dickste, das ein senkrechter Stich traf (mm). `start(q)` formt
    das Rohteil vorher (stand_start)."""
    q = rm.Quader(*rohteil_, teil_.BoundBox.ZMin - 1.0, oben_, 0.25)
    if start is not None:
        start(q)
    xs, ys = np.meshgrid(q.x, q.y, indexing="ij")
    gleich = schnitt = 0.0
    abtrag_seiten.tiefe = abtrag_seiten.mitte = abtrag_seiten.stich = 0.0
    for von, nach in zip(bahn_.punkte, bahn_.punkte[1:], strict=False):
        for a, b in ps._stuecke(von, nach):
            lang = math.dist(a, b)
            teile = 1 if nach.eilgang else max(1, int(math.ceil(lang / 1.0)))
            for i in range(teile):
                p = tuple(a[j] + (b[j] - a[j]) * i / teile for j in range(3))
                e = tuple(a[j] + (b[j] - a[j]) * (i + 1) / teile for j in range(3))
                aus = ps._ausschnitt(q, [(p, e)], form.radius)
                davor = q.h[aus].copy()
                q.fahre_stuecke([p], [e], form)
                weg = davor - q.h[aus]
                quer = math.hypot(e[0] - p[0], e[1] - p[1])
                if not nach.eilgang and (weg > 1e-6).any():
                    hoch = float(davor[weg > 1e-6].max()) - min(p[2], e[2])
                    abtrag_seiten.tiefe = max(abtrag_seiten.tiefe, hoch)
                    if quer < 1e-6:
                        abtrag_seiten.stich = max(abtrag_seiten.stich, float(weg.max()))
                if nach.eilgang or float(weg.sum()) <= 1e-9 or quer < 1e-6:
                    continue
                kreuz = (e[0] - p[0]) * (ys[aus] - p[1]) - (e[1] - p[1]) * (xs[aus] - p[0])
                innen = np.abs(kreuz) < 0.5 * form.radius * quer
                if innen.any():
                    abtrag_seiten.mitte = max(abtrag_seiten.mitte, float(weg[innen].max()))
                links = kreuz > 0
                schnitt += lang / teile
                if float(weg[~links].sum()) > 0.8 * float(weg.sum()):
                    gleich += lang / teile
    soll = hf.hoehen(vf.vernetze(teil_, 0.005).netz, q.x, q.y)
    da = np.isfinite(soll)
    rest = float(np.clip(q.h[da] - soll[da], 0.0, None).sum()) * 0.25 * 0.25
    abtrag_seiten.h, abtrag_seiten.soll = q.h, soll  # für dicke_senkrecht
    abtrag_seiten.neben = (
        float(np.clip(q.h[~da] - teil_.BoundBox.ZMin, 0.0, None).sum()) * 0.25 * 0.25
    )
    return rest, (gleich / schnitt if schnitt > 0 else 0.0)


def dicke_senkrecht(h, soll, raster=0.25, weite=8.0, aufmass=0.3):
    """Die größte Dicke (mm), die über Fertigteil + Aufmaß stehen bleibt – senkrecht zur Fläche:
    je Zelle der kleinste Abstand der Oberkante `h` zum Teil (das Höhenfeld `soll` als Körper),
    gesucht bis `weite` (nach abtrag_seiten: abtrag_seiten.h, abtrag_seiten.soll)."""
    da = np.isfinite(soll)
    abstand = np.where(da, np.maximum(h - soll, 0.0), np.inf)
    n = int(weite / raster)
    nx, ny = h.shape
    for di in range(-n, n + 1):
        for dj in range(-n, n + 1):
            r = math.hypot(di, dj) * raster
            if r == 0 or r > weite:
                continue
            i0, i1, j0, j1 = max(0, -di), min(nx, nx - di), max(0, -dj), min(ny, ny - dj)
            if i0 >= i1 or j0 >= j1:
                continue
            nachbar = soll[i0 + di : i1 + di, j0 + dj : j1 + dj]
            with np.errstate(invalid="ignore"):
                hoch = np.maximum(h[i0:i1, j0:j1] - nachbar, 0.0)
                bis = np.where(np.isfinite(nachbar), np.hypot(r, hoch), np.inf)
            np.minimum(abstand[i0:i1, j0:j1], bis, out=abstand[i0:i1, j0:j1])
    return float(np.max(np.clip(abstand[da] - aufmass, 0.0, None)))


if os.path.isfile(datei_schraege):
    rt_e = (bb_s.XMin, bb_s.XMax, bb_s.YMin, bb_s.YMax)
    ob_e = bb_s.ZMax
    w_e = dataclasses.replace(w_v, variante=r3.ENTLANG)
    b_e = r3.planen(teil_s, fl_s, w_e, von_unten=True)
    b_r = r3.planen(teil_s, fl_s, dataclasses.replace(w_v, variante=r3.RAEUMEN), von_unten=True)
    b_a = r3.planen(teil_s, fl_s, dataclasses.replace(w_v, variante=""), von_unten=True)
    pruefe(b_e.variante == r3.ENTLANG, f"Entlang: bekam {b_e.variante}")
    # Die Automatik nimmt hier „Entlang“ – dieselbe Bahn wie auf Wahl.
    pruefe(
        b_a.variante == r3.ENTLANG and len(b_a.punkte) == len(b_e.punkte),
        f"Automatik am testteil schraege: {b_a.variante}, {b_a.zeiten}",
    )
    k_e = ps.messen([ps.Bahnlauf(b_e.punkte, 902.0, 270.0)], teil_s, rt_e, ob_e, form, 1.5, 25.0)
    rest_e, gleich_e = abtrag_seiten(teil_s, b_e, rt_e, ob_e)
    dicke_e = dicke_senkrecht(abtrag_seiten.h, abtrag_seiten.soll)
    rest_r, _gleich_r = abtrag_seiten(teil_s, b_r, rt_e, ob_e)
    dicke_r = dicke_senkrecht(abtrag_seiten.h, abtrag_seiten.soll)
    print(
        ascii(
            f"testteil schraege entlang: {b_e.zeit:.2f} min (raeumen {b_r.zeit:.2f}), "
            f"{b_e.ringe} Zeilen, {b_e.laeufe} Laeufe, Rest {rest_e:.0f} mm3 (raeumen "
            f"{rest_r:.0f}), Gleichlauf {gleich_e * 100:.0f} % - {ps.zeile(k_e)}"
        )
    )
    pruefe(k_e.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"Entlang: Einschnitt {k_e.einschnitt:.3f}")
    pruefe(k_e.eilgang_abtrag <= 1e-9, f"Entlang: im Eilgang {k_e.eilgang_abtrag:.1f} mm3")
    pruefe(k_e.eintauchungen == 0, f"Entlang: {k_e.eintauchungen}-mal senkrecht ins Material")
    pruefe(k_e.voll <= 1e-6, f"Entlang: Vollnut {k_e.voll:.1f} mm")
    pruefe(gleich_e >= 0.9, f"Entlang: nur {gleich_e * 100:.0f} % Gleichlauf")
    # Mit dem ae des Fräsers (1,5) als Zeilenabstand: gemessen 2043 gegen 1673 mm³ (+22 %) –
    # mit Zeilenabstand 1,0 wären es 1695.
    pruefe(rest_e <= rest_r * 1.3, f"Entlang: Rest {rest_e:.0f} mm3, Raeumen {rest_r:.0f}")
    # Was fürs Schlichten zählt, ist die dickste Stelle (Manuel, 2026-12-19: „sinds 3 mm ists egal
    # fürs schlichten ... sind 30 mm wirds schwirg“), senkrecht zur Fläche über dem Aufmaß:
    # gemessen 1,34 mm (Räumen 1,01) an der steilen Flanke; geschätzt (stufe_dicke) nie weniger.
    print(
        ascii(
            f"testteil schraege: dickste Stelle entlang {dicke_e:.2f} mm (geschaetzt "
            f"{b_e.stufe_dicke:.2f}), raeumen {dicke_r:.2f} mm"
        )
    )
    pruefe(
        dicke_e <= b_e.stufe_dicke + 0.05 <= r3.ENTLANG_REST_HOECHSTENS,
        f"Entlang: dickste Stelle {dicke_e:.2f} mm, geschaetzt {b_e.stufe_dicke:.2f}",
    )
    pruefe(r3op.satz_zu_dick(b_e) is None, f"Entlang: Hinweis {r3op.satz_zu_dick(b_e)}")
    pruefe(1.2 < b_e.zeit < min(2.2, b_r.zeit), f"Entlang: {b_e.zeit:.2f} min")
    pruefe(b_e.lagen == 1, f"Entlang: {b_e.lagen} Lagen statt voller Tiefe")
    # Eine Flanke allein: alle Zeilen in derselben Richtung, im Gleichlauf.
    flanke_s = [
        n for n in r3.bereich(teil_s, fl_s)[0] if teil_s.Faces[int(n[4:]) - 1].CenterOfMass.y < -0.5
    ]
    b_f = r3.planen(teil_s, flanke_s, w_e)
    k_f = ps.messen([ps.Bahnlauf(b_f.punkte, 902.0, 270.0)], teil_s, rt_e, ob_e, form, 1.5, 25.0)
    _rest_f, gleich_f = abtrag_seiten(teil_s, b_f, rt_e, ob_e)
    print(ascii(f"eine Flanke entlang: {b_f.zeit:.2f} min, Gleichlauf {gleich_f * 100:.0f} %"))
    pruefe(gleich_f >= 0.9, f"Entlang, eine Flanke: nur {gleich_f * 100:.0f} % Gleichlauf")
    pruefe(k_f.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"Entlang, Flanke: {k_f.einschnitt:.3f}")
    pruefe(k_f.eintauchungen == 0, f"Entlang, eine Flanke: {k_f.eintauchungen}-mal senkrecht")
    # Steht mehr Material, als die Zustellung erlaubt (ap 6): in Lagen, keine tiefer als 6.
    b_l = r3.planen(teil_s, fl_s, dataclasses.replace(w_e, zustellung=6.0))
    k_l = ps.messen([ps.Bahnlauf(b_l.punkte, 902.0, 270.0)], teil_s, rt_e, ob_e, form, 1.5, 6.0)
    print(ascii(f"entlang in Lagen (ap 6): {b_l.zeit:.2f} min, {b_l.lagen} Lagen"))
    pruefe(b_l.lagen >= 3, f"Entlang, ap 6: {b_l.lagen} Lagen")
    pruefe(k_l.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"Entlang, ap 6: {k_l.einschnitt:.3f}")
    pruefe(k_l.eilgang_abtrag <= 1e-9, f"Entlang, ap 6: im Eilgang {k_l.eilgang_abtrag:.1f}")
    # Reicht das Rohteil seitlich weit über die Schräge, begänne die erste Zeile im Vollen: ein Satz.
    try:
        r3.planen(
            teil_s,
            fl_s,
            dataclasses.replace(w_e, rohteil=(rt_e[0], rt_e[1], rt_e[2] - 5.0, rt_e[3] + 5.0)),
        )
    except ValueError as grund:
        pruefe("mitten im Rohteil" in str(grund), f"Entlang, breites Rohteil: {grund}")
    else:
        pruefe(False, "Entlang, breites Rohteil: kein Satz")

    # --- Wo die Automatik „Entlang“ NICHT nimmt: still wie bisher, ohne Meldung ------------------
    w_a = dataclasses.replace(w_v, variante="")
    # Rohteil seitlich 5 mm breiter (auf Wahl abgelehnt, oben): Räumen oder Kontur.
    b_breit = r3.planen(
        teil_s,
        fl_s,
        dataclasses.replace(w_a, rohteil=(rt_e[0], rt_e[1], rt_e[2] - 5.0, rt_e[3] + 5.0)),
        von_unten=True,
    )
    print(ascii(f"Automatik, Rohteil 5 mm breiter: {b_breit.variante}, {b_breit.zeiten}"))
    pruefe(
        b_breit.variante != r3.ENTLANG and r3.ENTLANG not in b_breit.zeiten,
        f"Automatik, breites Rohteil: {b_breit.variante}",
    )
    # Nur eine Flanke gewählt: Auf Wahl geht „Entlang“ (b_f), aber über der anderen Flanke bliebe
    # alles stehen – die Automatik räumt wie bisher.
    b_fa = r3.planen(teil_s, flanke_s, w_a, von_unten=True)
    b_fr = r3.planen(teil_s, flanke_s, dataclasses.replace(w_a, variante=r3.RAEUMEN))
    print(
        ascii(
            f"Automatik, eine Flanke: {b_fa.variante}, drumherum {b_fr.drumherum:.0f} mm3, "
            f"{b_fa.zeiten}"
        )
    )
    pruefe(b_fr.drumherum > r3.ENTLANG_DRUMHERUM, f"eine Flanke: drumherum {b_fr.drumherum:.0f}")
    pruefe(b_fa.variante != r3.ENTLANG, f"Automatik, eine Flanke: {b_fa.variante}")
    # Rohteil in der Länge 5 mm weiter (längs der Zeilen): „Entlang“ ginge auf Wahl, ließe aber
    # hinter den Enden des Teils 2574 mm³ mehr stehen als das Räumen (gemessen 2026-12-19) – die
    # Automatik bleibt beim Bisherigen (ENTLANG_UEBERSTAND).
    b_lang = r3.planen(
        teil_s,
        fl_s,
        dataclasses.replace(w_a, rohteil=(rt_e[0] - 5.0, rt_e[1] + 5.0, rt_e[2], rt_e[3])),
        von_unten=True,
    )
    print(ascii(f"Automatik, Rohteil 5 mm laenger: {b_lang.variante}"))
    pruefe(
        b_lang.variante != r3.ENTLANG and r3.ENTLANG not in b_lang.zeiten,
        f"Automatik, laengeres Rohteil: {b_lang.variante}",
    )
    # Rohteil ringsum und oben 1 mm größer: Die Automatik nimmt „Entlang“ (Abschnitt e). Neben dem
    # Teil bleibt dabei mehr stehen als beim Räumen (gemessen +933 mm³) – aber über und neben dem
    # Teil zusammen nicht mehr als bei „Kontur“, das die Automatik hier bisher nahm.
    rt_1 = (rt_e[0] - 1.0, rt_e[1] + 1.0, rt_e[2] - 1.0, rt_e[3] + 1.0)
    w_1 = dataclasses.replace(w_a, rohteil=rt_1, oben=ob_e + 1.0, sicher=ob_e + 6.0)
    b_1a = r3.planen(teil_s, fl_s, w_1, von_unten=True)
    b_1k = r3.planen(teil_s, fl_s, dataclasses.replace(w_1, variante=r3.KONTUR), von_unten=True)
    rest_1a, _g = abtrag_seiten(teil_s, b_1a, rt_1, ob_e + 1.0)
    neben_1a = abtrag_seiten.neben
    rest_1k, _g = abtrag_seiten(teil_s, b_1k, rt_1, ob_e + 1.0)
    neben_1k = abtrag_seiten.neben
    print(
        ascii(
            f"Automatik, Rohteil ringsum 1 mm: {b_1a.variante} {b_1a.zeit:.2f} min, Rest "
            f"{rest_1a:.0f} mm3 + neben dem Teil {neben_1a:.0f}; Kontur {b_1k.zeit:.2f} min, "
            f"{rest_1k:.0f} + {neben_1k:.0f}"
        )
    )
    pruefe(b_1a.variante == r3.ENTLANG, f"Automatik, Rohteil ringsum 1 mm: {b_1a.variante}")
    pruefe(
        rest_1a + neben_1a <= rest_1k + neben_1k,
        f"Automatik, Rohteil ringsum 1 mm: Rest {rest_1a + neben_1a:.0f} mm3, bisher (Kontur) "
        f"{rest_1k + neben_1k:.0f}",
    )
    # Torusfräser (Ø 10, R 2, ae 2): Die Automatik bleibt beim bisherigen Vergleich – „Entlang“
    # ließe zwischen den Zeilen zu viel stehen; wählbar bleibt es.
    b_ta = r3.planen(teil_s, fl_s, dataclasses.replace(w_t, variante=""), von_unten=True)
    pruefe(
        b_ta.variante != r3.ENTLANG and r3.ENTLANG not in b_ta.zeiten,
        f"Automatik mit Torus: {b_ta.variante}, {b_ta.zeiten}",
    )
    try:
        b_te = r3.planen(teil_s, fl_s, dataclasses.replace(w_t, variante=r3.ENTLANG))
    except ValueError as grund:
        print(ascii(f"Torus, Entlang auf Wahl: {grund}"))
    else:
        rest_ta, _g = abtrag_seiten(teil_s, b_ta, rt_t, bb_s.ZMax, form_torus)
        rest_te, _g = abtrag_seiten(teil_s, b_te, rt_t, bb_s.ZMax, form_torus)
        print(
            ascii(
                f"Torus: Automatik {b_ta.variante} {b_ta.zeit:.2f} min, Rest {rest_ta:.0f} mm3; "
                f"Entlang auf Wahl {b_te.zeit:.2f} min, Rest {rest_te:.0f} mm3"
            )
        )
        pruefe(b_te.variante == r3.ENTLANG, f"Torus, Entlang auf Wahl: {b_te.variante}")

    # --- Die offenen Punkte aus 0.461.0 (geklärt 2026-12-19) --------------------------------------
    # Schräge längs Y: dasselbe Teil um 90° um Z gedreht – dieselbe Bahn (Zeit, Rest, Gleichlauf,
    # kein Einschnitt), und die Automatik nimmt „Entlang“ ebenso.
    teil_y = teil_s.copy()
    teil_y.rotate(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(0, 0, 1), 90)
    bb_y = teil_y.BoundBox
    rt_y = (bb_y.XMin, bb_y.XMax, bb_y.YMin, bb_y.YMax)
    w_y = dataclasses.replace(w_e, rohteil=rt_y)
    b_y = r3.planen(teil_y, fl_s, w_y, von_unten=True)
    b_ya = r3.planen(teil_y, fl_s, dataclasses.replace(w_y, variante=""), von_unten=True)
    k_y = ps.messen([ps.Bahnlauf(b_y.punkte, 902.0, 270.0)], teil_y, rt_y, ob_e, form, 1.5, 25.0)
    rest_y, gleich_y = abtrag_seiten(teil_y, b_y, rt_y, ob_e)
    print(
        ascii(
            f"testteil schraege um 90 Grad gedreht (laengs Y) entlang: {b_y.zeit:.2f} min, "
            f"{b_y.ringe} Zeilen, Rest {rest_y:.0f} mm3, Gleichlauf {gleich_y * 100:.0f} %, "
            f"Automatik {b_ya.variante} - {ps.zeile(k_y)}"
        )
    )
    pruefe(abs(b_y.zeit - b_e.zeit) <= 0.05, f"laengs Y: {b_y.zeit:.2f} min, X {b_e.zeit:.2f}")
    pruefe(b_y.ringe == b_e.ringe, f"laengs Y: {b_y.ringe} Zeilen, laengs X {b_e.ringe}")
    pruefe(abs(rest_y - rest_e) <= 0.02 * rest_e, f"laengs Y: Rest {rest_y:.0f}, X {rest_e:.0f}")
    pruefe(gleich_y >= 0.9, f"laengs Y: nur {gleich_y * 100:.0f} % Gleichlauf")
    pruefe(k_y.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"laengs Y: Einschnitt {k_y.einschnitt:.3f}")
    pruefe(k_y.eilgang_abtrag <= 1e-9, f"laengs Y: im Eilgang {k_y.eilgang_abtrag:.1f} mm3")
    pruefe(k_y.eintauchungen == 0, f"laengs Y: {k_y.eintauchungen}-mal senkrecht ins Material")
    pruefe(
        b_ya.variante == r3.ENTLANG and len(b_ya.punkte) == len(b_y.punkte),
        f"Automatik laengs Y: {b_ya.variante}, {b_ya.zeiten}",
    )
    # Braucht „Entlang“ Lagen (ap 6: drei), nimmt die Automatik es nur, wenn es nicht langsamer
    # ist als ihre bisherige Wahl; seine Zeit steht trotzdem beim Vergleich.
    b_la = r3.planen(teil_s, fl_s, dataclasses.replace(w_a, zustellung=6.0), von_unten=True)
    andere = min(zeit for name, zeit in b_la.zeiten.items() if name != r3.ENTLANG)
    print(
        ascii(
            f"Automatik mit ap 6: {b_la.variante} {b_la.zeit:.2f} min, entlang in {b_l.lagen} "
            f"Lagen {b_l.zeit:.2f} min, {b_la.zeiten}"
        )
    )
    pruefe(
        r3.ENTLANG in b_la.zeiten, f"Automatik mit ap 6: Entlang fehlt im Vergleich {b_la.zeiten}"
    )
    pruefe(
        (b_la.variante == r3.ENTLANG) == (b_la.zeiten.get(r3.ENTLANG, math.inf) <= andere + 1e-9),
        f"Automatik mit ap 6: {b_la.variante}, {b_la.zeiten}",
    )
    # Am Testteil ist „Entlang“ auch in Lagen nie langsamer (ap 6: 3,10 gegen 3,29 min Kontur;
    # ap 3: 5,28 gegen 7,12). Die Regel selbst darum mit einer verstellten Bahn: drei Lagen und
    # langsamer als alles andere – die Automatik bleibt beim Bisherigen, die Zeit steht dabei.
    echt_von_selbst = r3._entlang_von_selbst

    def langsam_in_lagen(*argumente, **mehr):
        bahn_ = echt_von_selbst(*argumente, **mehr)
        bahn_.lagen, bahn_.zeit = 3, 99.0
        return bahn_

    r3._entlang_von_selbst = langsam_in_lagen
    try:
        b_ll = r3.planen(teil_s, fl_s, w_a, von_unten=True)
    finally:
        r3._entlang_von_selbst = echt_von_selbst
    pruefe(
        b_ll.variante != r3.ENTLANG and b_ll.zeiten.get(r3.ENTLANG) == 99.0,
        f"Entlang in Lagen und langsamer: Automatik {b_ll.variante}, {b_ll.zeiten}",
    )
    # Davor nur plangefräst (Rohteil oben 1 mm höher, ein Planfräsen nahm es auf 40): Der
    # Materialstand ist eben – „Entlang“ beginnt auf seiner Höhe, die Automatik nimmt es, und
    # die Bahn ist die des bündigen Rohteils (nichts durch die Luft darüber).
    w_p = dataclasses.replace(w_a, oben=ob_e + 1.0, sicher=ob_e + 6.0)
    q_p = rm.Quader(*rt_e, bb_s.ZMin - 1.0, ob_e + 1.0, mst.SCHRITT)
    voll_p = q_p.h.copy()
    q_p.h[:] = np.minimum(q_p.h, ob_e)
    stand_p = mst.Materialstand(q_p, voll_p, ["Planfräsen T2"], [q_p.h < voll_p - 1e-9])
    b_p = r3.planen(teil_s, fl_s, w_p, stand=stand_p, von_unten=True)
    hoch_p = max(p.z for a, p in zip(b_p.punkte, b_p.punkte[1:], strict=False) if not p.eilgang)
    print(
        ascii(
            f"Automatik nach Planfraesen (eben): {b_p.variante} {b_p.zeit:.2f} min, {b_p.ringe} "
            f"Zeilen, Vorschub bis z {hoch_p:.2f}, davor {b_p.davor}"
        )
    )
    pruefe(b_p.variante == r3.ENTLANG, f"nach Planfraesen: {b_p.variante}, {b_p.zeiten}")
    pruefe(
        b_p.ringe == b_e.ringe and abs(b_p.zeit - b_e.zeit) <= 0.05,
        f"nach Planfraesen: {b_p.ringe} Zeilen {b_p.zeit:.2f} min, buendig {b_e.ringe}, {b_e.zeit:.2f}",
    )
    pruefe(hoch_p <= ob_e + 1e-6, f"nach Planfraesen: im Vorschub bis z {hoch_p:.2f} (Luft)")
    pruefe(b_p.davor == ["Planfräsen T2"], f"nach Planfraesen: davor {b_p.davor}")
    k_p = ps.messen([ps.Bahnlauf(b_p.punkte, 902.0, 270.0)], teil_s, rt_e, ob_e, form, 1.5, 25.0)
    pruefe(k_p.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"nach Planfraesen: {k_p.einschnitt:.3f}")
    pruefe(k_p.eilgang_abtrag <= 1e-9, f"nach Planfraesen: Eilgang {k_p.eilgang_abtrag:.1f}")
    # Ein Stand, der nicht eben ist (davor wurde über einer Hälfte etwas weggenommen): „Entlang“
    # rechnet mit ihm, und die Automatik nimmt es (Manuel, 2026-12-19: „frage 1 denke ja“), weil
    # die Treppe dünn genug bleibt (ENTLANG_REST_HOECHSTENS).
    q_u = rm.Quader(*rt_e, bb_s.ZMin - 1.0, ob_e + 1.0, mst.SCHRITT)
    voll_u = q_u.h.copy()
    q_u.h[: len(q_u.x) // 2, :] = ob_e - 2.0
    stand_u2 = mst.Materialstand(q_u, voll_u, ["Räumen T1"], [q_u.h < voll_u - 1e-9])
    b_u2 = r3.planen(teil_s, fl_s, w_p, stand=stand_u2, von_unten=True)
    print(
        ascii(
            f"Automatik nach einem Raeumen (Stand nicht eben): {b_u2.variante} {b_u2.zeit:.2f} "
            f"min, Treppe {b_u2.stufe_dicke:.2f} mm, davor {b_u2.davor}"
        )
    )
    pruefe(b_u2.variante == r3.ENTLANG, f"Stand nicht eben: {b_u2.variante}, {b_u2.zeiten}")
    pruefe(b_u2.davor == ["Räumen T1"], f"Stand nicht eben: davor {b_u2.davor}")

    # --- Unebener Materialstand (2026-12-19): „Entlang“ rechnet mit dem echten Stand -------------
    # Es lässt mehr stehen als das Räumen (gemessen 2351 gegen 1926 mm³), aber nirgends dicker:
    # dickste Stelle 1,34 gegen 1,16 mm – die Automatik nimmt es auch hier.
    # (a) Die vorderen 40 % in X sind schon entlang geschruppt: Zeilenstücke ohne Material fallen
    # weg (1,46 statt 1,59 min), es bleibt nicht mehr stehen, kein Stich ins Material.
    q_3 = rm.Quader(*rt_e, bb_s.ZMin - 1.0, ob_e, mst.SCHRITT)
    voll_3 = q_3.h.copy()
    for von_3, nach_3 in zip(b_e.punkte, b_e.punkte[1:], strict=False):
        stuecke_3 = ps._stuecke(von_3, nach_3)
        q_3.fahre_stuecke([t[0] for t in stuecke_3], [t[1] for t in stuecke_3], form)
    n_3 = int(len(q_3.x) * 0.4)
    q_3.h[n_3:, :] = voll_3[n_3:, :]
    stand_3 = mst.Materialstand(q_3, voll_3, ["3D-Schruppen T1"], [q_3.h < voll_3 - 1e-9])
    b_3 = r3.planen(teil_s, fl_s, w_e, stand=stand_3, von_unten=True)
    k_3 = ps.messen(
        [ps.Bahnlauf(b_3.punkte, 902.0, 270.0)], teil_s, rt_e, ob_e, form, 1.5, 25.0,
        start=stand_start(stand_3),
    )  # fmt: skip
    rest_3, _g = abtrag_seiten(teil_s, b_3, rt_e, ob_e, start=stand_start(stand_3))
    print(
        ascii(
            f"entlang, vordere 40 % schon geschruppt: {b_3.zeit:.2f} min (volles Rohteil "
            f"{b_e.zeit:.2f}), {b_3.laeufe} Laeufe, Rest {rest_3:.0f} mm3 (volles Rohteil "
            f"{rest_e:.0f}), Luft {k_3.luftweg:.0f} von {k_3.vorschubweg:.0f} mm - {ps.zeile(k_3)}"
        )
    )
    pruefe(b_3.variante == r3.ENTLANG, f"Stand 40 %: {b_3.variante}")
    pruefe(b_3.zeit < b_e.zeit - 0.05, f"Stand 40 %: {b_3.zeit:.2f} min, voll {b_e.zeit:.2f}")
    pruefe(rest_3 <= rest_e * 1.01, f"Stand 40 %: Rest {rest_3:.0f} mm3, voll {rest_e:.0f}")
    pruefe(k_3.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"Stand 40 %: {k_3.einschnitt:.3f}")
    pruefe(k_3.eilgang_abtrag <= 1e-9, f"Stand 40 %: im Eilgang {k_3.eilgang_abtrag:.1f} mm3")
    pruefe(k_3.eintauchungen == 0, f"Stand 40 %: {k_3.eintauchungen}-mal senkrecht ins Material")
    pruefe(abtrag_seiten.mitte <= 0.05, f"Stand 40 %: unter der Stirn {abtrag_seiten.mitte:.2f}")
    # (b) Rohteil 30 mm höher, davor bis auf 2 mm (eine Hälfte 1 mm) abgenommen: Die Tiefe kommt
    # aus dem Stand – ein Durchgang statt zwei Lagen durchs volle Rohteil (1,68 statt 3,51 min).
    w_5 = dataclasses.replace(w_e, oben=ob_e + 30.0, sicher=ob_e + 35.0)
    q_5 = rm.Quader(*rt_e, bb_s.ZMin - 1.0, ob_e + 30.0, mst.SCHRITT)
    voll_5 = q_5.h.copy()
    q_5.h[:] = ob_e + 2.0
    q_5.h[: len(q_5.x) // 2, :] = ob_e + 1.0
    stand_5 = mst.Materialstand(q_5, voll_5, ["Räumen T1"], [q_5.h < voll_5 - 1e-9])
    b_5 = r3.planen(teil_s, fl_s, w_5, stand=stand_5, von_unten=True)
    k_5 = ps.messen(
        [ps.Bahnlauf(b_5.punkte, 902.0, 270.0)], teil_s, rt_e, ob_e + 30.0, form, 1.5, 25.0,
        start=stand_start(stand_5),
    )  # fmt: skip
    _rest_5, _g = abtrag_seiten(teil_s, b_5, rt_e, ob_e + 30.0, start=stand_start(stand_5))
    print(
        ascii(
            f"entlang, Rohteil +30, Stand 2 mm ueber dem Teil: {b_5.zeit:.2f} min, {b_5.lagen} "
            f"Lage(n), Tiefe im Eingriff {abtrag_seiten.tiefe:.2f} - {ps.zeile(k_5)}"
        )
    )
    pruefe(b_5.lagen == 1, f"Stand 2 mm: {b_5.lagen} Lagen statt einem Durchgang")
    pruefe(b_5.zeit < 2.0, f"Stand 2 mm: {b_5.zeit:.2f} min")
    pruefe(abtrag_seiten.tiefe <= 25.0 + 0.05, f"Stand 2 mm: Tiefe {abtrag_seiten.tiefe:.2f}")
    pruefe(k_5.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"Stand 2 mm: {k_5.einschnitt:.3f}")
    pruefe(k_5.eilgang_abtrag <= 1e-9, f"Stand 2 mm: im Eilgang {k_5.eilgang_abtrag:.1f} mm3")
    pruefe(k_5.eintauchungen == 0, f"Stand 2 mm: {k_5.eintauchungen}-mal senkrecht")
    # (c) Eine Flanke ist schon entlang geschruppt (b_f): Die Zeilen neben ihr sahen im groben
    # Streifen des Stands Material, wo keins ist – 523 von 1152 mm Vorschub durch die Luft
    # (1,34 min). Jetzt zählt der Stand unter der Stirn (sb._unter_der_stirn, LUFT_DICKE):
    # gemessen 74 von 706 mm, 0,94 min; der Rest gegen die echte Form (die Bahn davor im Raster
    # 0,25 gefahren) bleibt 2314 mm³.
    q_f = rm.Quader(*rt_e, bb_s.ZMin - 1.0, ob_e, mst.SCHRITT)
    voll_f = q_f.h.copy()
    for von_f, nach_f in zip(b_f.punkte, b_f.punkte[1:], strict=False):
        stuecke_f = ps._stuecke(von_f, nach_f)
        q_f.fahre_stuecke([t[0] for t in stuecke_f], [t[1] for t in stuecke_f], form)
    stand_f = mst.Materialstand(q_f, voll_f, ["3D-Schruppen T1"], [q_f.h < voll_f - 1e-9])

    def flanke_echt(q):
        for von_f, nach_f in zip(b_f.punkte, b_f.punkte[1:], strict=False):
            stuecke_f = ps._stuecke(von_f, nach_f)
            q.fahre_stuecke([t[0] for t in stuecke_f], [t[1] for t in stuecke_f], form)

    b_2 = r3.planen(teil_s, fl_s, w_e, stand=stand_f, von_unten=True)
    k_2 = ps.messen(
        [ps.Bahnlauf(b_2.punkte, 902.0, 270.0)], teil_s, rt_e, ob_e, form, 1.5, 25.0,
        start=flanke_echt,
    )  # fmt: skip
    rest_2, _g = abtrag_seiten(teil_s, b_2, rt_e, ob_e, start=flanke_echt)
    print(
        ascii(
            f"entlang, eine Flanke schon geschruppt: {b_2.zeit:.2f} min, {b_2.ringe} Zeilen, "
            f"Luft {k_2.luftweg:.0f} von {k_2.vorschubweg:.0f} mm, Rest {rest_2:.0f} mm3 "
            f"(buendig {rest_e:.0f}) - {ps.zeile(k_2)}"
        )
    )
    pruefe(b_2.variante == r3.ENTLANG, f"eine Flanke fertig: {b_2.variante}")
    pruefe(b_2.zeit < 1.1, f"eine Flanke fertig: {b_2.zeit:.2f} min (vorher 1,34)")
    pruefe(k_2.luftweg <= 150.0, f"eine Flanke fertig: Luft {k_2.luftweg:.0f} mm (vorher 523)")
    pruefe(rest_2 <= rest_e * 1.01, f"eine Flanke fertig: Rest {rest_2:.0f}, buendig {rest_e:.0f}")
    pruefe(k_2.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"eine Flanke fertig: {k_2.einschnitt:.3f}")
    pruefe(k_2.eilgang_abtrag <= 1e-9, f"eine Flanke fertig: Eilgang {k_2.eilgang_abtrag:.1f}")
    pruefe(k_2.eintauchungen == 0, f"eine Flanke fertig: {k_2.eintauchungen}-mal senkrecht")
    pruefe(abtrag_seiten.mitte <= 0.05, f"eine Flanke fertig: Stirn {abtrag_seiten.mitte:.2f}")
    dicke_2 = dicke_senkrecht(abtrag_seiten.h, abtrag_seiten.soll)
    pruefe(
        dicke_2 <= b_2.stufe_dicke + 0.05 <= r3.ENTLANG_REST_HOECHSTENS,
        f"eine Flanke fertig: dickste Stelle {dicke_2:.2f} mm, geschaetzt {b_2.stufe_dicke:.2f}",
    )

    # --- Material höher als die Schneide (2026-12-19) --------------------------------------------
    # Rohteil 30 mm höher (46 mm über der tiefsten Zeile, Schneide 26, ap 25) und bündig mit
    # einer Schneide von 10: in Lagen, keine tiefer als min(ap, Schneide) – auch nichts neben der
    # Schneide (Schaft: `tiefe` zählt alles, was der Zylinder über der Spitze trifft); die Stiche
    # zu Beginn einer Lage treffen höchstens Krümel (LAGE_SCHNEIDET: 0,01 mm).
    for titel_h, w_h, ob_h, stufe_h in (
        ("Rohteil +30", dataclasses.replace(w_e, oben=ob_e + 30.0, sicher=ob_e + 35.0),
         ob_e + 30.0, 25.0),
        ("Schneide 10", dataclasses.replace(w_e, schneidenlaenge=10.0), ob_e, 10.0),
    ):  # fmt: skip
        b_h = r3.planen(teil_s, fl_s, w_h, von_unten=True)
        k_h = ps.messen(
            [ps.Bahnlauf(b_h.punkte, 902.0, 270.0)], teil_s, rt_e, ob_h, form, 1.5, stufe_h
        )
        rest_h, gleich_h = abtrag_seiten(teil_s, b_h, rt_e, ob_h)
        print(
            ascii(
                f"entlang, {titel_h}: {b_h.zeit:.2f} min, {b_h.lagen} Lagen, Tiefe im Eingriff "
                f"{abtrag_seiten.tiefe:.2f} (erlaubt {stufe_h:.0f}), Stich {abtrag_seiten.stich:.3f}, "
                f"Rest {rest_h:.0f} mm3, Gleichlauf {gleich_h * 100:.0f} % - {ps.zeile(k_h)}"
            )
        )
        pruefe(b_h.lagen >= 2, f"{titel_h}: {b_h.lagen} Lagen")
        pruefe(
            abtrag_seiten.tiefe <= stufe_h + 0.05,
            f"{titel_h}: {abtrag_seiten.tiefe:.2f} mm tief im Eingriff, erlaubt {stufe_h:.0f}",
        )
        pruefe(
            abtrag_seiten.stich <= 0.05, f"{titel_h}: Stich ins Material {abtrag_seiten.stich:.3f}"
        )
        pruefe(abtrag_seiten.mitte <= 0.05, f"{titel_h}: unter der Stirn {abtrag_seiten.mitte:.2f}")
        pruefe(
            k_h.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"{titel_h}: Einschnitt {k_h.einschnitt:.3f}"
        )
        pruefe(k_h.eilgang_abtrag <= 1e-9, f"{titel_h}: im Eilgang {k_h.eilgang_abtrag:.1f} mm3")
        pruefe(k_h.voll <= 1e-6, f"{titel_h}: Vollnut {k_h.voll:.1f} mm")
        pruefe(rest_h <= rest_e * 1.01, f"{titel_h}: Rest {rest_h:.0f} mm3, buendig {rest_e:.0f}")
        pruefe(gleich_h >= 0.9, f"{titel_h}: nur {gleich_h * 100:.0f} % Gleichlauf")

# --- Kehlen und Schrägen an einer Wand (2026-12-19): echte Formen, 60 lang, Rohteil bündig ---------
# „Entlang“ fährt vom freien Rand nach innen; liegt eine Zeile tiefer als die davor, schnitte der
# Fräser mit dem ganzen Durchmesser (gemessen an der Kehle zwischen zwei Firsten, vor der Sperre:
# 186 mm Weg mit bis 1,04 mm unter der ganzen Stirn, die Automatik nahm es). Darum: ablehnen mit
# einem Satz, der „Räumen“ nennt – oder eine Bahn, die nur mit dem Randstreifen schneidet.


def prisma(yz):
    """Ein Körper mit dem Querschnitt `yz` ([(y, z)]), 60 mm längs X."""
    draht = Part.makePolygon([V(0, y, z) for y, z in [*yz, yz[0]]])
    return Part.Face(draht).extrude(V(60, 0, 0))


for titel_k, yz_k, oben_k, satz_k in (
    # V über die ganze Breite: Die erste Zeile, die schneidet, liegt mitten im Rohteil.
    ("V-Nut", [(-20, 0), (20, 0), (20, 30), (0, 10), (-20, 30)], 30.0, "mitten im Rohteil"),
    # V-Nut mit Land beidseits.
    ("V-Nut mit Land", [(-20, 0), (20, 0), (20, 30), (12, 30), (0, 18), (-12, 30), (-20, 30)], 30.0,
     "mitten im Rohteil"),
    # Eine Schräge, die vom freien Rand (y −20) zur Wand (y 10, bis z 30) hin abfällt.
    ("Schraege faellt zur Wand", [(-20, 0), (20, 0), (20, 30), (10, 30), (10, 15), (-20, 25)],
     30.0, "Entlang"),
    # Dieselbe, zur Wand hin steigend.
    ("Schraege steigt zur Wand", [(-20, 0), (20, 0), (20, 30), (10, 30), (10, 25), (-20, 15)],
     30.0, None),
    # Zwei Firste, dazwischen eine Kehle: Die Zeilen beginnen frei, hinter dem First ginge es hinab.
    ("Kehle zwischen zwei Firsten",
     [(-20, 0), (20, 0), (20, 15), (10, 25), (0, 18), (-10, 25), (-20, 15)], 25.0,
     "ganzen Durchmesser"),
    # Ein Dach mit dem First neben der Mitte: geht – geteilt wird am First.
    ("Dach, First neben der Mitte", [(-20, 0), (20, 0), (20, 18), (8, 26), (-20, 12)], 26.0, ""),
):  # fmt: skip
    teil_k = prisma(yz_k)
    fl_k = [f"Face{i + 1}" for i in range(len(teil_k.Faces))]
    rt_k = (0.0, 60.0, -20.0, 20.0)
    w_k = werte(oben_k, rohteil=rt_k, variante=r3.ENTLANG)
    bahnen_k = []
    try:
        bahnen_k.append(("auf Wahl", r3.planen(teil_k, fl_k, w_k)))
    except ValueError as grund:
        print(ascii(f"{titel_k}, Entlang auf Wahl: {grund}"))
        pruefe(satz_k != "", f"{titel_k}: abgelehnt ({grund})")
        pruefe("Räumen" in str(grund), f"{titel_k}: der Satz nennt keinen anderen Weg: {grund}")
        pruefe(not satz_k or satz_k in str(grund), f"{titel_k}: anderer Satz: {grund}")
    else:
        pruefe(not satz_k, f"{titel_k}: nicht abgelehnt")
    b_ka = r3.planen(teil_k, fl_k, dataclasses.replace(w_k, variante=""))
    print(ascii(f"{titel_k}, Automatik: {b_ka.variante} {b_ka.zeit:.2f} min"))
    if b_ka.variante == r3.ENTLANG:
        bahnen_k.append(("Automatik", b_ka))
    pruefe(satz_k is None or bool(satz_k) == (b_ka.variante != r3.ENTLANG),
           f"{titel_k}: Automatik {b_ka.variante}")  # fmt: skip
    for wie_k, b_k in bahnen_k:
        k_k = ps.messen(
            [ps.Bahnlauf(b_k.punkte, VF, EINTAUCHEN)], teil_k, rt_k, oben_k, form, 1.5, 25.0
        )
        _rest_k, gleich_k = abtrag_seiten(teil_k, b_k, rt_k, oben_k)
        print(
            ascii(
                f"{titel_k}, Entlang {wie_k}: {b_k.zeit:.2f} min, {b_k.ringe} Zeilen, unter der "
                f"Stirnmitte {abtrag_seiten.mitte:.2f} mm, Tiefe {abtrag_seiten.tiefe:.2f}, "
                f"Gleichlauf {gleich_k * 100:.0f} % - {ps.zeile(k_k)}"
            )
        )
        pruefe(
            k_k.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"{titel_k} {wie_k}: {k_k.einschnitt:.3f}"
        )
        pruefe(k_k.eilgang_abtrag <= 1e-9, f"{titel_k} {wie_k}: Eilgang {k_k.eilgang_abtrag:.1f}")
        pruefe(k_k.eintauchungen == 0, f"{titel_k} {wie_k}: {k_k.eintauchungen}-mal senkrecht")
        pruefe(k_k.voll <= 1e-6, f"{titel_k} {wie_k}: Vollnut {k_k.voll:.1f} mm")
        pruefe(abtrag_seiten.mitte <= 0.05,
               f"{titel_k} {wie_k}: {abtrag_seiten.mitte:.2f} mm unter der ganzen Stirn")  # fmt: skip
        pruefe(
            abtrag_seiten.tiefe <= 25.0 + 0.05, f"{titel_k} {wie_k}: {abtrag_seiten.tiefe:.2f} tief"
        )
        pruefe(gleich_k >= 0.9, f"{titel_k} {wie_k}: nur {gleich_k * 100:.0f} % Gleichlauf")

# Großer Zeilenabstand: Ab ae über 2/3 R liegt kein Streifen ganz unter der schon gefahrenen Seite
# der Stirn – an der Kehle zwischen zwei Firsten ging „Entlang“ dann durch und schnitt hinten mit
# (gemessen 2026-12-19: ae 4,8 bis 0,78 mm, ae 6 bis 0,41 mm, ae 7,2 und 9,6 bis 2,43 mm, je auf
# rund 65 mm Weg). Jetzt zählt der Streifen der Zeile davor; das Dach geht bei jedem ae weiter.
# Über R lehnt planen den Zeilenabstand vorher ab (ra.fehler.zeilenabstand) – r3._entlang direkt.
for titel_g, yz_g, oben_g, ae_g, satz_g in (
    ("Kehle, ae 4,8", [(-20, 0), (20, 0), (20, 15), (10, 25), (0, 18), (-10, 25), (-20, 15)], 25.0,
     4.8, "ganzen Durchmesser"),
    ("Kehle, ae 6", [(-20, 0), (20, 0), (20, 15), (10, 25), (0, 18), (-10, 25), (-20, 15)], 25.0,
     6.0, "ganzen Durchmesser"),
    ("Kehle, ae 7,2", [(-20, 0), (20, 0), (20, 15), (10, 25), (0, 18), (-10, 25), (-20, 15)], 25.0,
     7.2, "ganzen Durchmesser"),
    ("Dach, ae 4,8", [(-20, 0), (20, 0), (20, 18), (8, 26), (-20, 12)], 26.0, 4.8, ""),
    ("Dach, ae 6", [(-20, 0), (20, 0), (20, 18), (8, 26), (-20, 12)], 26.0, 6.0, ""),
):  # fmt: skip
    teil_g = prisma(yz_g)
    fl_g = [f"Face{i + 1}" for i in range(len(teil_g.Faces))]
    rt_g = (0.0, 60.0, -20.0, 20.0)
    w_g = werte(oben_g, rohteil=rt_g, variante=r3.ENTLANG, zeilenabstand=ae_g)
    try:
        if ae_g > form.radius:
            b_g = r3._entlang(teil_g, r3.bereich(teil_g, fl_g)[0], w_g, r3.hf.TOLERANZ, None)
        else:
            b_g = r3.planen(teil_g, fl_g, w_g)
    except ValueError as grund:
        print(ascii(f"{titel_g}: {grund}"))
        pruefe(bool(satz_g) and satz_g in str(grund), f"{titel_g}: abgelehnt ({grund})")
    else:
        k_g = ps.messen(
            [ps.Bahnlauf(b_g.punkte, VF, EINTAUCHEN)], teil_g, rt_g, oben_g, form, ae_g, 25.0
        )
        print(ascii(f"{titel_g}: {b_g.zeit:.2f} min, {b_g.ringe} Zeilen - {ps.zeile(k_g)}"))
        pruefe(not satz_g, f"{titel_g}: nicht abgelehnt")
        pruefe(k_g.einschnitt > -ps.EINSCHNITT_ZULAESSIG, f"{titel_g}: {k_g.einschnitt:.3f}")
        pruefe(k_g.eintauchungen == 0, f"{titel_g}: {k_g.eintauchungen}-mal senkrecht")

# Eine abwärts laufende Zeile darf nie mit der Mitte der Stirn ins Volle drücken (sb.ZuSteil):
# nachgestellt ohne Teil – Zeilen längs x vom freien Rand (y −7,5) nach innen, jede 2 mm tiefer als
# die davor (ein Absatz zum freien Rand hin, die halbe Kehle), 5,7° geneigt. Im Gleichlauf laufen
# sie nach −x: steigt z mit x, geht es hinab, die Stirn läge bis zur Mitte im Vollen.
u_z = np.arange(0.0, 100.0 + 1e-9, 0.5)
v_z = np.arange(-13.5, 0.0 + 1e-9, 1.5)
w_z = sb.Schlichtwerte(
    form=form, oben=45.0, sicher=50.0, rohteil=(0.0, 100.0, -7.5, 7.5), umlauf=True, vom_rand=True
)


def zeilen_vom_rand(stufe, steigung, winkel):
    z_z = np.array([30.0 - stufe * (k - 1) + steigung * u_z for k in range(len(v_z))])
    maske_z = np.ones(z_z.shape, dtype=bool)
    maske_z[0] = False  # die Zeile neben dem Rohteil
    werte_z = dataclasses.replace(w_z, eintauchwinkel=winkel)
    return sb._vom_rand(maske_z, z_z, 0.5, True, True, v_z, u_z, werte_z, 1.5)


try:
    zeilen_vom_rand(2.0, 0.1, 3.0)
except sb.ZuSteil:
    pass
else:
    pruefe(False, "Absatz zum Rand, 5,7 Grad hinab, Eintauchwinkel 3: nicht abgelehnt")
# Derselbe Absatz bergauf oder mit größerem Eintauchwinkel: nicht zu steil – aber jede Zeile liegt
# 2 mm tiefer als die davor, der Fräser schnitte mit dem ganzen Durchmesser (sb.Vollschnitt).
for titel_z, argumente_z in (
    ("derselbe Absatz bergauf", (2.0, -0.1, 3.0)),
    ("derselbe Absatz, Eintauchwinkel 10", (2.0, 0.1, 10.0)),
):
    try:
        zeilen_vom_rand(*argumente_z)
    except sb.Vollschnitt:
        pass
    except sb.ImVollen as grund:
        pruefe(False, f"{titel_z}: {type(grund).__name__} statt Vollschnitt")
    else:
        pruefe(False, f"{titel_z}: nicht abgelehnt (ganzer Durchmesser, 2 mm tief)")
for titel_z, argumente_z in (
    ("ein Dach (jede Zeile höher), hinab", (-2.0, 0.1, 3.0)),
    ("ein Dach, bergauf", (-2.0, -0.1, 3.0)),
    ("eben (jede Zeile gleich hoch), hinab", (0.0, 0.1, 3.0)),
):
    try:
        folge_z = zeilen_vom_rand(*argumente_z)
    except sb.ImVollen as grund:
        pruefe(False, f"{titel_z}: abgelehnt ({type(grund).__name__})")
    else:
        pruefe(len(folge_z) >= 5, f"{titel_z}: nur {len(folge_z)} Zeilen")
        pruefe(all(not vor for _k, vor in folge_z), f"{titel_z}: Richtung {folge_z}")

# --- Wie dick bleibt die Treppe von „Entlang“, auch an großen Teilen? (2026-12-19) --------------------
# Manuel: „wenn das teil 8 meter hoch ist und die rundung proportional ist wie viel bleibt dann
# maximal stehen ??? sinds 3 mm ists egal fürs schlichten ... sind 30 mm wirds schwirg“. Ein Dach
# mit Rundung am First (R 6) und am Fuß (R 4), Flanken 48,8°, Boden 4,8° – maßstäblich × 1, × 5,
# × 20 (60 lang). Die Treppe ist so dick wie Zeilenabstand mal Neigung (sb._stufen_dicke), nicht
# wie das Teil: gemessen × 1 1,06 mm, × 5 0,99 mm (Ø 12, ae 1,5). Mit einem großen Fräser (Ø 50,
# ae 6,25) wird sie dicker als ENTLANG_REST_HOECHSTENS: Die Automatik nimmt dann das Bisherige,
# auf Wahl geht „Entlang“ mit einem Hinweis.


def dach_rund(k):
    yz = [(-20, 0), (20, 0), (20, 10), (14, 10.5), (0, 26), (-14, 10.5), (-20, 10)]
    draht = Part.makePolygon([V(0, y * k, z * k) for y, z in [*yz, yz[0]]])
    koerper = Part.Face(draht).extrude(V(60, 0, 0))

    def kante(y, z):
        return [
            e
            for e in koerper.Edges
            if e.BoundBox.XLength > 1
            and max(abs(e.BoundBox.YMin - y * k), abs(e.BoundBox.YMax - y * k)) < 1e-6
            and max(abs(e.BoundBox.ZMin - z * k), abs(e.BoundBox.ZMax - z * k)) < 1e-6
        ]

    koerper = koerper.makeFillet(6.0 * k, kante(0, 26))
    return koerper.makeFillet(4.0 * k, kante(-14, 10.5) + kante(14, 10.5))


treppe = {}
for k_d, r_d, ae_d in ((1, 6.0, 1.5), (5, 6.0, 1.5), (20, 6.0, 1.5), (5, 25.0, 6.25)):
    teil_d = dach_rund(k_d)
    fl_d = [f"Face{i + 1}" for i in range(len(teil_d.Faces))]
    rt_d = (0.0, 60.0, -20.0 * k_d, 20.0 * k_d)
    ob_d = teil_d.BoundBox.ZMax
    # ap und Schneide reichen für einen Durchgang (die Lagen ändern an der Treppe nichts).
    w_d = werte(ob_d, rohteil=rt_d, variante=r3.ENTLANG, form=ff.scheibe(r_d),
                zeilenabstand=ae_d, zustellung=5000.0, schneidenlaenge=5000.0)  # fmt: skip
    b_d = r3.planen(teil_d, fl_d, w_d, von_unten=True)
    treppe[k_d, r_d] = b_d.stufe_dicke
    satz_d = r3op.satz_zu_dick(b_d)
    gemessen_d = None
    if k_d <= 5 and r_d < 10:  # gemessen: Fräser gefahren, 3D-Abstand zum Teil
        abtrag_seiten(teil_d, b_d, rt_d, ob_d, form=ff.scheibe(r_d))
        gemessen_d = dicke_senkrecht(abtrag_seiten.h, abtrag_seiten.soll, weite=3 * ae_d)
    b_da = None
    if k_d <= 5:  # die Automatik (rechnet auch Räumen und Kontur)
        b_da = r3.planen(teil_d, fl_d, dataclasses.replace(w_d, variante="", zustellung=4 * r_d,
                         schneidenlaenge=4 * r_d), von_unten=True)  # fmt: skip
    print(
        ascii(
            f"Dach mit Rundung x{k_d}, Oe {2 * r_d:.0f} ae {ae_d}: Treppe geschaetzt "
            f"{b_d.stufe_dicke:.2f} mm, gemessen {gemessen_d}, Automatik "
            f"{b_da.variante if b_da else '-'}, Hinweis {satz_d}"
        )
    )
    if gemessen_d is not None:
        pruefe(
            gemessen_d <= b_d.stufe_dicke + 0.05,
            f"Dach x{k_d}: gemessen {gemessen_d:.2f} mm, geschaetzt {b_d.stufe_dicke:.2f}",
        )
    zu_dick = b_d.stufe_dicke > r3.ENTLANG_REST_HOECHSTENS
    pruefe(zu_dick == (r_d > 10), f"Dach x{k_d} Oe {2 * r_d:.0f}: Treppe {b_d.stufe_dicke:.2f} mm")
    pruefe(bool(satz_d) == zu_dick, f"Dach x{k_d} Oe {2 * r_d:.0f}: Hinweis {satz_d}")
    if satz_d:
        pruefe(
            "Räumen" in satz_d and "Zeilenabstand" in satz_d, f"Hinweis nennt keinen Weg: {satz_d}"
        )
    if b_da is not None:
        pruefe(
            (b_da.variante == r3.ENTLANG) == (not zu_dick),
            f"Dach x{k_d} Oe {2 * r_d:.0f}: Automatik {b_da.variante}, {b_da.zeiten}",
        )
# Mit demselben Fräser wächst die Treppe nicht mit dem Teil.
pruefe(
    max(treppe[5, 6.0], treppe[20, 6.0]) <= treppe[1, 6.0] + 0.1,
    f"Treppe wuchs mit dem Teil: {treppe}",
)

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
