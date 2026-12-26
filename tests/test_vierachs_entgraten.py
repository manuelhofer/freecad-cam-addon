# Prüft „Rundum entgraten“ (W-003 Stufe V4d, W-006 S2): Welle Ø 20 mit einer Abflachung auf
# x = 8 zwischen zwei Wänden (a −30 … −10). Die Außenkanten der gewählten Flächen (kanten()):
# an der Abflachung ihre zwei langen Kanten zum Zylinder, mit den Wänden dazu deren Bögen oben
# – keine Innenkante, keine Naht, keine Stirnkante. Die Bahn mit dem Fasenfräser Ø 8 (90°,
# Spitze Ø 1): die Rundachse steht auf jedem Punkt der Kante, die Spitze 0,3 unter der Kante,
# Stücke ohne Abheben verkettet; der Kugelfräser als Kantenbruch; nah am Futter fallen Kanten
# weg; am Absatz einer Stufenwelle ein Ring rundum. Der Abtrag lässt die Fase durch (kein
# Blau). Im Gleichlauf (P-2026-10-02-25): je Kante die Richtung, mit der das Material rechts der
# Fahrt liegt (M3). Dann die CAM-Operation im Job: angelegt, gerechnet, geändert, gespeichert und
# geladen.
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

from camaddon import aufloesung as au
from camaddon import fraeserform as ff
from camaddon import job_schnittwerte as js
from camaddon import kollision as ko
from camaddon import restmaterial as rm
from camaddon import sprache
from camaddon import uebergabe_werkzeuge as ue
from camaddon import vierachs_achsen as va
from camaddon import vierachs_bahn as vb
from camaddon import vierachs_entgratbahn as ve
from camaddon import vierachs_entgraten as vent
from camaddon import vierachs_huelle as vh
from camaddon import vierachs_operation as vo
from camaddon import vierachs_rohteil as vr
from camaddon import werkzeuge as wz

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


V = FreeCAD.Vector
sprache.setze_sprache("de")
LAENGS, RADIAL = (0, 0, 1), (1, 0, 0)
KANTENWINKEL = math.degrees(math.atan2(6.0, 8.0))  # 36,87°: die lange Kante bei (8, ±6)

# --- Die Kanten: Außenkanten der gewählten Flächen -------------------------------------------
flach_welle = (
    Part.makeCylinder(10, 40, V(0, 0, -40))
    .cut(Part.makeBox(10, 30, 20, V(8, -15, -30)))
    .removeSplitter()
)
abflachung = next(
    f"Face{i + 1}"
    for i, f in enumerate(flach_welle.Faces)
    if vr.ist_eben(f) and (vr.aussennormale(f) - V(1, 0, 0)).Length < 1e-6
)
waende = [
    f"Face{i + 1}"
    for i, f in enumerate(flach_welle.Faces)
    if vr.ist_eben(f) and abs(vr.aussennormale(f).z) > 0.99 and abs(f.CenterOfMass.x - 9) < 2
]
pruefe(len(waende) == 2, f"Wände: {waende}")
k_ab = ve.kanten(flach_welle, LAENGS, RADIAL, [abflachung])
pruefe(
    len(k_ab) == 2
    and all(
        k.flaechen[0] == abflachung
        and not k.geschlossen
        and abs(k.knick - KANTENWINKEL) < 0.01
        and abs(k.laenge - 20.0) < 1e-6
        and len(k.punkte) == 81
        for k in k_ab
    ),
    f"Kanten der Abflachung: {[(k.name, k.flaechen, k.knick, k.laenge) for k in k_ab]}",
)
k_w = ve.kanten(flach_welle, LAENGS, RADIAL, [abflachung] + waende)
pruefe(
    len(k_w) == 6 and sum(abs(k.knick - 90.0) < 1e-6 for k in k_w) == 4,
    f"mit Wänden: {[(k.name, k.flaechen, round(k.knick, 1)) for k in k_w]}",
)
k_wand = ve.kanten(flach_welle, LAENGS, RADIAL, waende[:1])
pruefe(
    len(k_wand) == 2 and all(abs(k.knick - 90.0) < 1e-6 for k in k_wand),
    f"eine Wand allein (Innenkante zur Abflachung dabei?): {[k.name for k in k_wand]}",
)
k_alle = ve.kanten(flach_welle, LAENGS, RADIAL, [])
pruefe(len(k_alle) == 6, f"alle Flächen: {len(k_alle)} Kanten – die Stirnkreise zählen nicht")


def abtrag(bahn, form, stellen):
    """Unabhängig von der Rechnung der Bahn: je Stelle (n, 3) der Oberfläche des Teils (längs, u,
    v), wie tief der Fräser längs seiner Achse unter sie kommt (mm; 0: gar nicht). Die Stellen
    liegen fein auf den Flächen, die Bahn wird zwischen ihren Punkten unterteilt."""
    tief = np.zeros(len(stellen))
    for von, bis in zip(bahn.punkte, bahn.punkte[1:], strict=False):
        if bis.eilgang or not (
            min(von.a, bis.a) - form.radius < stellen[:, 0].max()
            and max(von.a, bis.a) + form.radius > stellen[:, 0].min()
        ):
            continue
        n = max(2, int(abs(bis.phi - von.phi)), int(abs(bis.a - von.a) / 0.2))
        for t in np.linspace(0.0, 1.0, n + 1):
            a, q, r = (
                getattr(von, x) + t * (getattr(bis, x) - getattr(von, x)) for x in ("a", "q", "r")
            )
            w = math.radians(von.phi + t * (bis.phi - von.phi))
            hoch = stellen[:, 1] * math.cos(w) + stellen[:, 2] * math.sin(w)
            quer = stellen[:, 2] * math.cos(w) - stellen[:, 1] * math.sin(w)
            unten = r + form.hoehe(np.hypot(stellen[:, 0] - a, quer - q))
            tief = np.maximum(tief, np.where(hoch > 0, hoch - unten, 0.0))
    return tief


def breit(tief, abstand):
    """So weit von der Kante weg (mm) nimmt der Fräser etwas ab."""
    return float(abstand[tief > 2e-3].max()) if (tief > 2e-3).any() else 0.0


# --- Die Bahn: Fase 0,3 unter der Kante, die Rundachse steht auf ihr ----------------------
netz = vh.vernetze(flach_welle, ve.TOLERANZ)
fase = ff.kegel(0.5, 4.0, 3.5)  # Fasenfräser Ø 8, 90°, Spitze Ø 1
werte = ve.Entgratwerte(
    form=fase,
    stange_radius=12.0,
    breite=0.3,
    a_stange_vorne=1.0,
    a_futter=-60.0,
    querachse=True,
)
bahn = ve.entgraten(netz, LAENGS, RADIAL, werte, k_ab)
pruefe((bahn.kanten, bahn.ausgelassen) == (2, 0), f"{bahn.kanten} Kanten, {bahn.ausgelassen}")
# Vor den Wänden bleibt der Radius der Spitze stehen (je Kante zweimal 0,5) – und es wird gesagt.
pruefe(36.5 < bahn.laenge < 38.5, f"Länge {bahn.laenge}")
pruefe(1.0 < bahn.fehlt < 3.5, f"vor den Wänden fehlen {bahn.fehlt}")
vorschub = [p for p in bahn.punkte if not p.eilgang]
pruefe(all(-29.6 <= p.a <= -10.4 for p in vorschub), "in die Wände")
# Die Fase: auf der breiteren Seite 0,3, auf der anderen höchstens so breit, dazwischen nichts
# von der Spitze – in der Mitte der Kante auf feinen Stellen beider Flächen nachgemessen.
weit = np.arange(0.0, 3.0, 0.01)
eben_nah = np.stack([np.full(len(weit), -20.0), np.full(len(weit), 8.0), 6.0 - weit], axis=1)
um = math.radians(KANTENWINKEL) + weit / 10.0
mantel_nah = np.stack([np.full(len(weit), -20.0), 10 * np.cos(um), 10 * np.sin(um)], axis=1)


def fasenbreiten(bahn, form):
    """(auf der Abflachung, auf dem Mantel) – an der Kante bei (8, 6) in der Mitte."""
    return tuple(breit(abtrag(bahn, form, stellen), weit) for stellen in (eben_nah, mantel_nah))


breiten = fasenbreiten(bahn, fase)
pruefe(abs(max(breiten) - 0.3) < 0.03 and min(breiten) > 0.12, f"Fase an der Abflachung: {breiten}")
boden = np.stack(
    [x.ravel() for x in np.meshgrid(np.arange(-30, -9.9, 0.5), [8.0], np.arange(-5.6, 5.7, 0.2))],
    axis=1,
)
pruefe(abtrag(bahn, fase, boden).max() < 1e-3, "die Abflachung neben der Fase ist verletzt")
# Ohne Querachse steht die Flanke an dieser stumpfen Kante nie richtig: ein Satz statt einer Kerbe.
try:
    ve.entgraten(netz, LAENGS, RADIAL, replace(werte, querachse=False), k_ab)
    pruefe(False, "stumpfe Kante ohne Querachse: keine Fehlermeldung")
except ValueError as grund:
    pruefe("Querachse" in str(grund) and "Kugelfr" in str(grund), f"ohne Querachse: {grund}")
start = bahn.punkte[0]
pruefe(start.eilgang and start.a == 1.0 + 4.0 + 2.0 and start.r == 14.0, f"Start: {start}")


def hinein(bahn):
    """So oft fährt er mit dem Eintauchvorschub an eine Kante."""
    paare = zip(bahn.punkte, bahn.punkte[1:], strict=False)
    return sum(1 for vorher, punkt in paare if vorher.eilgang and punkt.eintauchen)


pruefe(hinein(bahn) == 2, "zweimal hinein mit dem Eintauchvorschub")
# Im Eilgang hinab, dann mit dem Eintauchvorschub: nie näher als den Sicherheitsabstand (B-038).
tiefst, oben = vb.eilgang_tiefst(netz, LAENGS, RADIAL, fase, 2.0)
pruefe(vb.eilgaenge_sichern(bahn.punkte, tiefst, (), oben)[1] == 0, "ein Eilgang zu nah am Teil")
ende = bahn.punkte[-1]
pruefe(ende.eilgang and ende.a == 7.0 and ende.r == 14.0, f"Ende: {ende}")
pruefe(vb.dauer(bahn, 400.0) < 0.13, f"Dauer {vb.dauer(bahn, 400.0)}")

# Mit den Wänden: die Bögen oben – der Fräser steht über der Abflachung, in der Mitte 1 mm vor der
# Wand, und fast beide Seiten 0,3 breit; zu den Enden hin wird die Abflachung zu flach für seine
# Spitze: dort bleibt der Grat stehen.
bahn_w = ve.entgraten(netz, LAENGS, RADIAL, werte, k_w)
pruefe((bahn_w.kanten, bahn_w.ausgelassen) == (6, 0), f"mit Wänden: {bahn_w.kanten} Kanten")
weit_w = np.arange(0.0, 1.5, 0.01)
nichts = np.zeros(len(weit_w))
for a_wand, seite in ((-30.0, -1.0), (-10.0, 1.0)):
    mantel_w = np.stack([a_wand + seite * weit_w, nichts + 10.0, nichts], axis=1)
    flanke_w = np.stack([nichts + a_wand, 10.0 - weit_w, nichts], axis=1)
    breiten = [breit(abtrag(bahn_w, fase, x), weit_w) for x in (mantel_w, flanke_w)]
    pruefe(all(abs(b - 0.3) < 0.02 for b in breiten), f"Fase am Bogen {a_wand}: {breiten}")
pruefe(abtrag(bahn_w, fase, boden).max() < 1e-3, "die Abflachung ist verletzt")
pruefe(bahn_w.fehlt > bahn.fehlt, f"mit Wänden fehlen {bahn_w.fehlt}")
pruefe(
    all(
        abs(p.phi - q.phi) <= vb.HOECHSTENS_GRAD + 1e-6
        for p, q in zip(bahn_w.punkte, bahn_w.punkte[1:], strict=False)
    ),
    "ein Satz dreht mehr als 90°",
)

# Der Kugelfräser bricht die Kante rund: nur so tief, dass es 0,3 breit wird.
kugel = ve.Entgratwerte(
    form=ff.kugel(3.0), stange_radius=12.0, breite=0.3, a_stange_vorne=1.0, a_futter=-60.0
)
bahn_k = ve.entgraten(netz, LAENGS, RADIAL, kugel, k_ab)
breiten = fasenbreiten(bahn_k, ff.kugel(3.0))
pruefe(
    abs(max(breiten) - 0.3) < 0.03 and min(breiten) > 0.25, f"Kugel an der Abflachung: {breiten}"
)
pruefe(abtrag(bahn_k, ff.kugel(3.0), boden).max() < 1e-3, "Kugel: die Abflachung ist verletzt")
pruefe(all(p.q == 0.0 for p in bahn_k.punkte), "die Kugel braucht keine Querachse")

# Nah am Futter: die Bögen bei −30 fallen weg, die langen Kanten enden bei −26.
nah = replace(werte, a_futter=-35.0)
bahn_n = ve.entgraten(netz, LAENGS, RADIAL, nah, k_w)
pruefe((bahn_n.kanten, bahn_n.ausgelassen) == (4, 2), f"nah: {bahn_n.kanten}, {bahn_n.ausgelassen}")
pruefe(
    abs(min(p.a for p in bahn_n.punkte if not p.eilgang) + 26.0) < 1e-6
    and abs(bahn_n.hinten_frei - 10.0) < 1e-6,
    f"nah: a bis {min(p.a for p in bahn_n.punkte if not p.eilgang)}, frei {bahn_n.hinten_frei}",
)

# Fehler mit einem Satz: Breite 0, keine Kanten, zu nah am Futter für alles.
for werte_falsch, kanten_falsch, text in (
    (replace(werte, breite=0.0), k_ab, "Breite 0"),
    (werte, [], "keine Kanten"),
    (replace(werte, a_futter=-15.0), k_w, "alles zu nah am Futter"),
):
    try:
        ve.entgraten(netz, LAENGS, RADIAL, werte_falsch, kanten_falsch)
    except ValueError as grund:
        pruefe(len(str(grund)) > 10, f"{text}: kein Satz")
    else:
        pruefe(False, f"{text}: keine Fehlermeldung")

# Die Befehle: C steht neben jeder langen Kante (Y versetzt), dreht über den Bogen (Y 0).
befehle = vb.befehle(bahn_w, LAENGS, RADIAL, "C", 1, 400.0)
schnitte = [b for b in befehle if b.Name == "G1"]
pruefe(any(abs(b.Parameters.get("Y", 0.0)) > 1.0 for b in schnitte), "lange Kanten ohne Y")
c_werte = sorted({round(b.Parameters.get("C", 0.0), 1) for b in schnitte})
pruefe(len(c_werte) > 4 and min(c_werte) < -40.0 and max(c_werte) > 40.0, f"C: {c_werte[:5]}")
print(ascii(f"Abflachung entgratet: {len(bahn.punkte)} und {len(bahn_w.punkte)} Punkte"))

# --- Stufenwelle: am Absatz ein Ring rundum – eine Umdrehung, endet, wo er begann ---------
stufe = (
    Part.makeCylinder(10, 30, V(0, 0, -40))
    .fuse(Part.makeCylinder(8, 10, V(0, 0, -10)))
    .removeSplitter()
)
k_s = ve.kanten(stufe, LAENGS, RADIAL, [])
pruefe(
    len(k_s) == 1 and k_s[0].geschlossen and abs(k_s[0].knick - 90.0) < 1e-6,
    f"Stufe: {[(k.name, k.geschlossen, k.knick) for k in k_s]}",
)
bahn_s = ve.entgraten(vh.vernetze(stufe, ve.TOLERANZ), LAENGS, RADIAL, werte, k_s)
ring = [p for p in bahn_s.punkte if not p.eilgang]
pruefe(
    abs(abs(ring[-1].phi - ring[0].phi) - 360.0) < 1e-6
    and max(p.a for p in ring) - min(p.a for p in ring) < 1e-6,
    f"Ring: a {ring[0].a}, φ {ring[0].phi} … {ring[-1].phi}, Länge {bahn_s.laenge}",
)


def am_absatz(bahn, form):
    """(Breite auf dem Mantel, an der Wand, tiefster Schnitt in den Zapfen Ø 16) bei φ = 20°."""
    c, s = math.cos(math.radians(20)), math.sin(math.radians(20))
    null = np.zeros(len(weit_w))
    mantel = np.stack([-10.0 - weit_w, null + 10 * c, null + 10 * s], axis=1)
    wand = np.stack([null - 10.0, (10 - weit_w) * c, (10 - weit_w) * s], axis=1)
    zapfen = np.stack([-10.0 + 5 * weit_w, null + 8 * c, null + 8 * s], axis=1)
    return (
        breit(abtrag(bahn, form, mantel), weit_w),
        breit(abtrag(bahn, form, wand), weit_w),
        float(abtrag(bahn, form, zapfen).max()),
    )


# VR-05: Die ebene Spitze Ø 1 schnitt den Mantel um ihren Radius zu breit (0,8 statt 0,3) – jetzt
# schneidet nur die Flanke, auf beiden Seiten 0,3. VR-04: Die Kugel nahm hier nichts ab.
spitzer = ff.kegel(
    0.5, 4.0, 3.5 * math.sqrt(3)
)  # 60°: an der Wand 0,3, auf dem Mantel 0,3 · tan 30°
for name, form_s, soll in (
    ("Fasenfräser", fase, 0.3),
    ("Fasenfräser 60°", spitzer, 0.3 / math.sqrt(3)),
    ("Kugel", ff.kugel(3.0), 0.3),
):
    b_mantel, b_wand, b_zapfen = am_absatz(
        ve.entgraten(
            vh.vernetze(stufe, ve.TOLERANZ), LAENGS, RADIAL, replace(werte, form=form_s), k_s
        ),
        form_s,
    )
    pruefe(
        abs(b_mantel - soll) < 0.02 and abs(b_wand - 0.3) < 0.02 and b_zapfen < 1e-3,
        f"{name} am Absatz: Mantel {b_mantel:.2f}, Wand {b_wand:.2f}, Zapfen {b_zapfen:.3f}",
    )
# Ein flacher Absatz (0,7 und 0,2 mm): Für die Spitze ist wenig oder kein Platz – der Zapfen daneben
# bleibt heil, und wo es nicht geht, sagt es ein Satz.
for hoch, geht in ((0.7, True), (0.2, False)):
    flach = (
        Part.makeCylinder(10, 30, V(0, 0, -40))
        .fuse(Part.makeCylinder(10 - hoch, 10, V(0, 0, -10)))
        .removeSplitter()
    )
    k_f = ve.kanten(flach, LAENGS, RADIAL, [])
    netz_f = vh.vernetze(flach, ve.TOLERANZ)
    neben_f = np.stack(
        [np.arange(-9.99, -4.0, 0.05), np.full(120, 10.0 - hoch), np.zeros(120)], axis=1
    )
    for name, form_f in (("Fasenfräser", fase), ("Kugel", ff.kugel(3.0))):
        try:
            bahn_f = ve.entgraten(netz_f, LAENGS, RADIAL, replace(werte, form=form_f), k_f)
        except ValueError as grund:
            pruefe(not geht and "Platz" in str(grund), f"Absatz {hoch}, {name}: {grund}")
            continue
        pruefe(geht, f"Absatz {hoch}, {name}: fährt, obwohl kein Platz ist")
        pruefe(
            abtrag(bahn_f, form_f, neben_f).max() < 1e-3, f"Absatz {hoch}, {name}: Zapfen verletzt"
        )
pruefe(hinein(bahn_s) == 1, "Ring: einmal hinein")
# Im Gleichlauf (P-2026-10-02-25): Am Absatz liegt das Material längs hinten (die dicke Seite);
# mit M3 von der Spindel aus rechts der Fahrt – φ steigt; andersherum (M4) fällt es.
gegen_s = ve.entgraten(
    vh.vernetze(stufe, ve.TOLERANZ), LAENGS, RADIAL, replace(werte, gleichlauf=False), k_s
)
ring_g = [p for p in gegen_s.punkte if not p.eilgang]
pruefe(
    ring[-1].phi > ring[0].phi and ring_g[-1].phi < ring_g[0].phi,
    f"Ring: M3 φ {ring[0].phi} → {ring[-1].phi}, M4 {ring_g[0].phi} → {ring_g[-1].phi}",
)
# An den langen Kanten steht das Werkzeug außen neben ihnen: oben (φ > 0) liegt das Material auf
# der einen, unten auf der anderen Seite – die eine fährt nach vorn, die andere nach hinten.
lang = {
    math.copysign(1, q.phi): q.a - p.a
    for p, q in zip(bahn.punkte, bahn.punkte[1:], strict=False)
    if not q.eilgang and not p.eilgang and abs(q.a - p.a) > 1.0
}
pruefe(lang.get(-1.0, 0) < 0 < lang.get(1.0, 0), f"Abflachung nicht im Gleichlauf: {lang}")

# --- Der Abtrag lässt die Fase durch: ohne sie wäre die Kante blau -----------------------
a_st, r_st, phi_st, q_st, op_st, gut_st = [], [], [], [], [], []
bahn_a = ve.entgraten(netz, LAENGS, RADIAL, replace(werte, breite=0.8), k_w)
for punkt in bahn_a.punkte:
    a_st.append(punkt.a)
    r_st.append(punkt.r)
    phi_st.append(punkt.phi)
    q_st.append(punkt.q)
    op_st.append(0)
    gut_st.append(True)
stationen = tuple(np.array(x) for x in (a_st, r_st, phi_st, q_st, op_st, gut_st))
# Die Stange vorher wie das Teil: nur die Fase nimmt noch etwas weg.
stange = rm.Stange(12.0, -60.0, 1.0)
teil = rm.teilradien(vh.vernetze(flach_welle), LAENGS, RADIAL, stange)
stange.r = np.where(np.isfinite(teil) & (teil > 0), np.maximum(teil, 0.0), stange.r)
ohne = rm.Abtrag(stange, LAENGS, RADIAL, stationen, {0: fase}, 0.0, [flach_welle])
ohne.bis_station(len(a_st) - 1)
blau_ohne = int((ohne.vergleich().farbe == rm.BLAU).sum())
stange.r = np.where(np.isfinite(teil) & (teil > 0), np.maximum(teil, 0.0), 12.0)
mit = rm.Abtrag(stange, LAENGS, RADIAL, stationen, {0: fase}, 0.0, [flach_welle], fasen={0: 0.8})
mit.bis_station(len(a_st) - 1)
vergleich = mit.vergleich()
blau_mit = int((vergleich.farbe == rm.BLAU).sum())
pruefe(blau_ohne > 10 and blau_mit == 0, f"blau ohne Fase {blau_ohne}, mit {blau_mit}")
pruefe(vergleich.kleinster >= -rm.BLAU_AB - 1e-9, f"kleinster {vergleich.kleinster}")
# Zurück an den Anfang und noch einmal: dasselbe.
mit.bis_station(0)
mit.bis_station(len(a_st) - 1)
pruefe(int((mit.vergleich().farbe == rm.BLAU).sum()) == 0, "nach dem Zurückrechnen blau")
pruefe("vierachs_entgraten" in ko.INS_TEIL_ERLAUBT, "Kollision: ins Teil erlaubt")
pruefe("vierachs_entgraten" in rm.operationsarten_rundum(), "Abtrag: Rundum-Art")
print("Abtrag mit Fase ok")

# --- Die CAM-Operation im Job ---------------------------------------------------------------
fasenfraeser = wz.Werkzeug(
    nummer=3, art=wz.FASENFRAESER, durchmesser=8, schneiden=2, spitzenwinkel=90, spitzen_d=1
)
fasenfraeser.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.FASEN, vc=100, fz=0.03)]
kugelfraeser = wz.Werkzeug(nummer=2, art=wz.KUGELFRAESER, durchmesser=6, schneiden=2)
kugelfraeser.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.SCHLICHTEN, ae=0.3, ap=6, vc=150, fz=0.04)]
pruefe(vent.kann_entgraten(fasenfraeser) and vent.kann_entgraten(kugelfraeser), "kann entgraten")
pruefe(not vent.kann_entgraten(wz.Werkzeug(nummer=1, durchmesser=6)), "Schaftfräser entgratet")
bibliothek = wz.Bibliothek([fasenfraeser, kugelfraeser])
ue.uebergeben(bibliothek)

doc = FreeCAD.newDocument("Entgraten")
doc.UndoMode = 1
welle = doc.addObject("Part::Feature", "Welle")
welle.Shape = (
    Part.makeCylinder(10, 40, V(), V(1, 0, 0))
    .cut(Part.makeBox(20, 20, 20, V(10, 8, -10)))
    .removeSplitter()
)
doc.recompute()
stirn = next(
    f
    for f in welle.Shape.Faces
    if vr.ist_eben(f) and (vr.aussennormale(f) - V(1, 0, 0)).Length < 1e-9
)
achse = va.zugewiesen("C")
lage = vr.berechne(welle.Shape, stirn, achse, durchmesser=24)
job = vr.richte_ein(doc, welle, lage, vr.Stange(24.0, frei_hinten=17.5), achse, beschriftung="W")
tc3 = js.controller_ohne_transaktion(doc, job, fasenfraeser, fasenfraeser.einsaetze(wz.ALLE)[0])
tc2 = js.controller_ohne_transaktion(doc, job, kugelfraeser, kugelfraeser.einsaetze(wz.ALLE)[0])
doc.recompute()
klon = vr.modell(job)
flach_im_job = next(
    f"Face{i + 1}"
    for i, f in enumerate(klon.Shape.Faces)
    if vr.ist_eben(f) and abs(vr.aussennormale(f).dot(V(0, 0, 1))) < 1e-6
)
stirn_im_job = next(
    f"Face{i + 1}"
    for i, f in enumerate(klon.Shape.Faces)
    if vr.ist_eben(f) and abs(vr.aussennormale(f).dot(V(0, 0, 1)) - 1.0) < 1e-6
)

op = vent.lege_an(job, tc3, achse, breite=0.3, flaechen=[flach_im_job], querachse=True)
doc.recompute()
# Die Auflösung (T-009, aufloesung.py): Eigenschaft `Raster` da (0 = Vorschlag); gesetzt rechnet
# die Operation damit eine andere Bahn, 0 wieder genau die bisherige.


def _raster_bahn():
    return [(c.Name, tuple(sorted(c.Parameters.items()))) for c in op.Path.Commands]


_raster_vorgabe = _raster_bahn()
assert au.EIGENSCHAFT in op.PropertiesList and float(op.Raster) == 0.0, "Raster fehlt"
au.setze(op, 1.0)
doc.recompute()
assert _raster_bahn() != _raster_vorgabe, "das Raster ändert die Bahn nicht"
au.setze(op, 0)
doc.recompute()
assert _raster_bahn() == _raster_vorgabe, "Raster 0 ist nicht die Vorgabe"
pruefe(op.Label == "Rundum entgraten T3" and op in job.Operations.Group, f"{op.Label}")
pruefe(vo.ist_rundum(op) and vent.ist_entgraten(op) and not vo.ist_schruppen(op), "Art")
pruefe(js.operationsart(op) == "vierachs_entgraten", f"Art: {js.operationsart(op)}")
pruefe(js.EINSATZ_NACH_OPERATION["vierachs_entgraten"][0] == wz.FASEN, "Einsatz Fasen")
pruefe((op.Kanten, op.Ausgelassen) == (2, 0), f"Operation: {op.Kanten}, {op.Ausgelassen}")
befehle = op.Path.Commands
namen = [b.Name for b in befehle]
pruefe(namen[2:5] == ["G0", "G0", "G93"] and namen[-1] == "G94", f"Befehle: {namen[:6]}")
schnitte = [b for b in befehle if b.Name == "G1"]
pruefe(any(abs(b.Parameters.get("Y", 0.0)) > 1.0 for b in schnitte), "G1 ohne Y")
x_werte = [b.Parameters["X"] for b in schnitte]
# Die Rundachse steht je Kante, spiegelbildlich zu beiden Seiten der Abflachung (wo die im Job
# liegt, sagt die Einrichtung); zwischen den beiden Kanten dreht sie mehr als die 2 × 36,87°.
c_werte = sorted({round(b.Parameters.get("C", 0.0), 2) for b in schnitte})
pruefe(len(c_werte) == 2 and c_werte[1] - c_werte[0] > 2 * KANTENWINKEL + 20, f"C: {c_werte}")
pruefe(op.getEditorMode("Kanten") == ["ReadOnly"], "Kanten änderbar")

# Ändern: breiter – tiefer; die Stirn allein: keine Außenkante (die Stirn zählt nicht).
vent.aendere(op, tc3, breite=0.5)
doc.recompute()
x_breit = [b.Parameters["X"] for b in op.Path.Commands if b.Name == "G1"]
pruefe(abs(min(x_breit) - min(x_werte)) > 0.05, f"breiter ändert die Bahn nicht: {min(x_breit)}")
vent.aendere(op, tc3, breite=0.3, flaechen=[stirn_im_job])
doc.recompute()
pruefe("Aussenkante" in op.Path.Commands[1].Name, f"nur die Stirn: {op.Path.Commands[1].Name}")
pruefe((op.Kanten, op.Ausgelassen) == (0, 0), "nach dem Fehler nicht 0")
# Der Kugelfräser als Kantenbruch.
vent.aendere(op, tc2, breite=0.3, flaechen=[flach_im_job])
doc.recompute()
pruefe(op.Label == "Rundum entgraten T2", f"Name folgt dem Werkzeug: {op.Label}")
pruefe(
    op.Kanten == 2 and all("Y" not in b.Parameters for b in op.Path.Commands if b.Name == "G1"),
    f"Kugel: {op.Kanten} Kanten",
)
# Der Fasenfräser ohne Querachse: ein Satz in der Operation statt einer falschen Bahn.
vent.aendere(op, tc3, breite=0.3, querachse=False)
doc.recompute()
pruefe("Querachse" in op.Path.Commands[1].Name, f"ohne Y: {op.Path.Commands[1].Name}")
vent.aendere(op, tc3, breite=0.3, querachse=True)
vent.aendere(op, tc3, breite=0.3, flaechen=[flach_im_job])
doc.recompute()
pruefe(op.Kanten == 2, "zurück: Kanten")

# Speichern und Laden: dieselben Kanten, die Fase gleich tief (das Netz des geladenen Teils
# ist ein anderes – Punkte, die die Bahn zusammenfasst, können sich um Tausendstel verschieben).
anzahl = len(op.Path.Commands)
x_vorher = min(b.Parameters["X"] for b in op.Path.Commands if b.Name == "G1")
pfad = os.path.join(tempfile.mkdtemp(), "entgraten.FCStd")
doc.saveAs(pfad)
FreeCAD.closeDocument(doc.Name)
doc = FreeCAD.openDocument(pfad)
op = next(o for o in doc.Objects if vent.ist_entgraten(o))
op.touch()
doc.recompute()
pruefe((op.Kanten, op.Ausgelassen) == (2, 0), f"nach dem Laden {op.Kanten}, {op.Ausgelassen}")
x_werte = [b.Parameters["X"] for b in op.Path.Commands if b.Name == "G1"]
pruefe(
    len(op.Path.Commands) >= 17 and abs(min(x_werte) - x_vorher) < 0.01,
    f"nach dem Laden {len(op.Path.Commands)} Befehle (vorher {anzahl}), X {min(x_werte)}",
)
pruefe(op.getEditorMode("Ausgelassen") == ["ReadOnly"], "Ausgelassen nach dem Laden")
print(ascii(f"Operation: {anzahl} Befehle"))

# --- Querbohrungen an einem Drehteil: der Kugelfräser fährt den Rand rundum (mit Y) -----------
# FreeCAD-Forum, 2026-11-23: „an einem Drehteil radiale Bohrungen mittels Kugelfräser am Innen- und
# AussenØ zu entgraten … natürlich mit C-Y Achse“ (Manuel, 2026-11-28: „diese Aufgabenstellung
# bitte möglich machen … mit einem runden Fräser“). Rohr Ø 60 / Ø 40, eine Bohrung Ø 10 quer durch
# (zwei Öffnungen) und eine Ø 8 nur auf einer Seite: sechs Ränder, drei außen, drei innen.
rohr_form = (
    Part.makeCylinder(30, 80)
    .cut(Part.makeCylinder(20, 80))
    .cut(Part.makeCylinder(5, 80, V(-40, 0, 30), V(1, 0, 0)))
    .cut(Part.makeCylinder(4, 40, V(0, 0, 55), V(0, 1, 0)))
)
loecher = [
    f"Face{i + 1}"
    for i, f in enumerate(rohr_form.Faces)
    if type(f.Surface).__name__ == "Cylinder" and abs(f.Surface.Axis.z) < 0.5
]
kanten_rohr = ve.kanten_rechnen(rohr_form, LAENGS, RADIAL, loecher)
raender, rest_rohr = ve.bohrungsraender(rohr_form, LAENGS, RADIAL, kanten_rohr)
pruefe(len(raender) == 6 and not rest_rohr, f"Ränder: {len(raender)}, Rest {len(rest_rohr)}")
pruefe(sum(r_.innen for r_ in raender) == 3, f"innen: {[r_.innen for r_ in raender]}")
pruefe(
    sorted({round(r_.phi) % 360 for r_ in raender}) == [0, 90, 180],
    f"Winkel der Öffnungen: {sorted({round(r_.phi) % 360 for r_ in raender})}",
)
netz_rohr = vh.vernetze(rohr_form, 0.05)


def rohr_bahn(hals, hals_laenge=0.0, breite=0.3):
    werte_r = ve.Entgratwerte(
        form=ff.kugel(3.0),
        stange_radius=30.0,
        breite=breite,
        a_stange_vorne=80.0,
        a_futter=-20.0,
        raender=tuple(raender),
        hals=hals,
        hals_laenge=hals_laenge,
    )
    return ve.entgraten(netz_rohr, LAENGS, RADIAL, werte_r, rest_rohr)


lolli = rohr_bahn(1.5, 15.0)
pruefe(lolli.raender == 6 and lolli.ausgelassen == 0, f"Lollipop: {lolli.raender} Ränder")
# Die Rundachse steht je Rand (nur a, q und r fahren), und die Kugel bricht die Kante: Ihre Mitte
# kommt dem Teil überall näher als der Kugelradius, aber höchstens 0,3 mm (Kantenbruch 0,3 breit).
l_, u_, v_ = vh.rahmen(LAENGS, RADIAL)
tiefstes, mit_q = 0.0, 0
for vor, p_ in zip(lolli.punkte, lolli.punkte[1:], strict=False):
    if p_.eilgang:
        continue
    if abs(p_.q) > 1e-9 or abs(vor.q) > 1e-9:
        mit_q += 1
        pruefe(abs(p_.phi - vor.phi) < 1e-9, f"die Rundachse dreht am Rand: {vor.phi} → {p_.phi}")
    c_, s_ = math.cos(math.radians(p_.phi)), math.sin(math.radians(p_.phi))
    d_ = u_ * c_ + v_ * s_
    mitte_ = l_ * p_.a + d_ * (p_.r + 3.0) + np.cross(l_, d_) * p_.q
    ort_ = V(*[float(x_) for x_ in mitte_])
    abstand_ = rohr_form.distToShape(Part.Vertex(ort_))[0]
    drin_ = rohr_form.isInside(ort_, 1e-6, True)
    tiefstes = max(tiefstes, 3.0 + abstand_ if drin_ else 3.0 - abstand_)
pruefe(mit_q > 100, f"Sätze mit Querachse: {mit_q}")
pruefe(0.15 < tiefstes < 0.3, f"Kugel im Teil: {tiefstes:.3f} mm (Kantenbruch 0,3)")
# Ein gewöhnlicher Kugelfräser (Hals so dick wie die Kugel) fährt nur außen; der Satz sagt, was
# innen fehlt. Eine Kugel, die nicht durch die Bohrung passt, ebenso.
dick = rohr_bahn(3.0)
pruefe(dick.raender == 3 and dick.ausgelassen == 3, f"Kugel Ø 6: {dick.raender}/{dick.ausgelassen}")
pruefe(dick.rand_aus and "Lollipop" in dick.rand_aus[0][1], f"Grund innen: {dick.rand_aus[:1]}")
kurz_hals = rohr_bahn(1.5, 6.0)  # die Wand ist 10 mm dick
pruefe(kurz_hals.raender == 3 and "lang" in kurz_hals.rand_aus[0][1], "Hals zu kurz nicht bemerkt")
# Auch mit dem Fasenfräser, mit dem Radienfräser und mit einem Radius, den die Kugel abzeilt
# (Manuel, 2026-11-28: „Das entgraten von Bohrungen am Mantel soll natürlich auch mit fassen
# Fräsern gehen!! Es muss auch möglich sein anzugehen was für eine fase dran soll... Und vll auch
# mit einem Radien Fräser (also keine Kugel sondern das negativ davon)!! … Und einen Radius den
# man mit einem radienfraeser abzeilt (Kugel)“).
aussen_x = next(r_ for r_ in raender if not r_.innen and round(r_.phi) % 360 == 0)  # Ø 10 bei a 30


def werte_rand(form, **mehr):
    return ve.Entgratwerte(
        form=form, stange_radius=30.0, breite=0.5, a_stange_vorne=80.0, a_futter=-20.0, **mehr
    )


# Fasenfräser 90°, Spitze Ø 1, Ø 8, Fase 0,5: Am Randpunkt längs (dort ist der Mantel gerade) liegt
# der Kegel an der Wand 0,5 unter dem Rand und auf dem Mantel 0,5 neben der Bohrung.
kegel = ff.kegel(0.5, 4.0, 3.5)
pruefe(ve.rand_art(kegel) == "fase", f"Art des Kegels: {ve.rand_art(kegel)}")
((fa, fq, fr),) = ve.rand_laeufe(aussen_x, werte_rand(kegel))
neben_f = fa[0] - aussen_x.a  # der erste Punkt liegt längs neben der Achse der Bohrung
pruefe(abs(fq[0]) < 1e-9 and 0.2 <= neben_f < 5.0, f"Fase: Achse {neben_f:.3f} neben der Bohrung")
wand_f = fr[0] + float(kegel.hoehe(5.0 - neben_f))
oben_f = fr[0] + float(kegel.hoehe(5.5 - neben_f))
pruefe(abs(wand_f - (30.0 - 0.5)) < 1e-6, f"Fase an der Wand: {wand_f:.4f} statt 29,5")
pruefe(abs(oben_f - 30.0) < 1e-6, f"Fase auf dem Mantel: {oben_f:.4f} statt 30")
# Die Höhe folgt dem Sattel: quer zur Stange liegt der Rand tiefer (√(30² − 5²) = 29,58).
sattel = 30.0 - math.sqrt(900.0 - 25.0)  # zwischen den Stützstellen: auf 0,001 genau
pruefe(abs((fr.max() - fr.min()) - sattel) < 1e-3, f"Fase: Sattel {fr.max() - fr.min():.4f}")
# Fasenbreite 1,5 mit demselben Fräser: geht noch (Kegel bis Ø 8); 4 mm nicht – ein Satz sagt es.
((ga, _gq, _gr),) = ve.rand_laeufe(aussen_x, replace(werte_rand(kegel), breite=1.5))
pruefe(abs((ga[0] - aussen_x.a) - neben_f) < 1e-9, "Fase 1,5: die Achse steht anders")
try:
    ve.rand_laeufe(aussen_x, replace(werte_rand(kegel), breite=4.0))
    pruefe(False, "Fase 4 mm mit Ø 8 nicht abgelehnt")
except ValueError as grund:
    pruefe("zu breit" in str(grund), f"Fase zu breit: {grund}")
innen_x = next(r_ for r_ in raender if r_.innen and round(r_.phi) % 360 == 0)
try:
    ve.rand_laeufe(innen_x, werte_rand(kegel))
    pruefe(False, "Fasenfräser innen nicht abgelehnt")
except ValueError as grund:
    pruefe("Kugelfr" in str(grund), f"Fase innen: {grund}")
# Radienfräser R 2, Führung Ø 4, Ø 10: Die Hohlkehle berührt die Wand 2 unter dem Rand (dort
# senkrecht) und den Mantel 2 neben der Bohrung (dort waagrecht).
radienfr = ff.radien(2.0, 2.0, 5.0)
pruefe(ve.rand_art(radienfr) == "radien", f"Art des Radienfräsers: {ve.rand_art(radienfr)}")
((ra_, rq_, rr_),) = ve.rand_laeufe(aussen_x, werte_rand(radienfr))
neben_r = ra_[0] - aussen_x.a
pruefe(abs(neben_r - 3.0) < 1e-9, f"Radienfräser: Achse {neben_r} neben der Bohrung, soll 3")
pruefe(abs(rr_[0] + float(radienfr.hoehe(5.0 - neben_r)) - 28.0) < 1e-6, "Radius an der Wand")
pruefe(abs(rr_[0] + float(radienfr.hoehe(7.0 - neben_r)) - 30.0) < 1e-6, "Radius auf dem Mantel")
# Ein Radius 1, den die Kugel Ø 6 abzeilt: mehrere Runden; die Kugel ist nie tiefer im Teil, als
# die Rundung es verlangt – längs 0,414 (rechte Kante), quer zur Stange 0,55: Dort treffen sich
# Mantel und Wand unter 80,4° (cos = 5 ÷ 30), die Rundung nimmt mehr von der spitzeren Kante.
laeufe_k = ve.rand_laeufe(aussen_x, replace(werte_rand(ff.kugel(3.0)), radius=1.0))
pruefe(len(laeufe_k) >= 5, f"Radius abzeilen: {len(laeufe_k)} Runden")
tief_k = 0.0
for ka, kq, kr in laeufe_k:
    for i_ in range(0, len(ka), 7):
        ort_ = V(float(kr[i_]) + 3.0, float(kq[i_]), float(ka[i_]))  # φ 0: Werkzeugachse = X
        ab_ = rohr_form.distToShape(Part.Vertex(ort_))[0]
        tief_k = max(tief_k, 3.0 + ab_ if rohr_form.isInside(ort_, 1e-6, True) else 3.0 - ab_)
pruefe(0.40 < tief_k < 0.56, f"Radius 1 abgezeilt: Kugel {tief_k:.3f} im Teil (0,41 … 0,55)")
try:
    ve.rand_laeufe(innen_x, replace(werte_rand(ff.kugel(3.0)), radius=1.0, hals=1.5))
    pruefe(False, "Radius innen nicht abgelehnt")
except ValueError as grund:
    pruefe("Kantenbruch" in str(grund), f"Radius innen: {grund}")
# Als Bahn: der Fasenfräser fährt die drei äußeren Ränder, die inneren bleiben aus (mit Grund).
fase_bahn = ve.entgraten(
    netz_rohr, LAENGS, RADIAL, replace(werte_rand(kegel), raender=tuple(raender)), rest_rohr
)
pruefe(fase_bahn.raender == 3 and fase_bahn.ausgelassen == 3, f"Fase: {fase_bahn.raender} Ränder")
pruefe(
    vent.kann_entgraten(wz.Werkzeug(nummer=9, art=wz.RADIENFRAESER, durchmesser=10)), "Radienfr."
)

# Ist die Fase am Rand schon modelliert (das Teil aus dem Forum: Rohr Ø 40 / Ø 26, 6 × Ø 6, Fase
# 0,1 an beiden Rändern), liegt zwischen Bohrung und Mantel eine schmale Fläche: Der Rand gilt mit
# ihrer Größe, und gefast wird so breit wie im Modell – nie tiefer als das Fertigteil. Hier ein
# eigenes Rohr Ø 40 / Ø 26 mit einer Bohrung Ø 6 quer durch und Fasen 0,2.
scharf = (
    Part.makeCylinder(20, 60)
    .cut(Part.makeCylinder(13, 60))
    .cut(Part.makeCylinder(3, 60, V(-30, 0, 25), V(1, 0, 0)))
)
rand_kanten = [
    e_
    for e_ in scharf.Edges
    if e_.Length > 1.0
    and abs(e_.BoundBox.ZMin - 22.0) < 0.05
    and abs(e_.BoundBox.ZMax - 28.0) < 0.05
]
gefast = scharf.makeChamfer(0.2, rand_kanten)
pruefe(
    gefast.isValid() and len(gefast.Faces) > len(scharf.Faces), "Probeteil mit Fase nicht gebaut"
)
waende = [
    f"Face{i + 1}"
    for i, f in enumerate(gefast.Faces)
    if type(f.Surface).__name__ == "Cylinder" and abs(f.Surface.Radius - 3.0) < 1e-6
]
schmal = [
    f"Face{i + 1}"
    for i, f in enumerate(gefast.Faces)
    if type(f.Surface).__name__ not in ("Cylinder", "Plane")
]
for wahl_, namen_ in (("Wände", waende), ("Fasenflächen", schmal)):
    kanten_g = ve.kanten_rechnen(gefast, LAENGS, RADIAL, namen_)
    raender_g, rest_g = ve.bohrungsraender(gefast, LAENGS, RADIAL, kanten_g)
    pruefe(
        len(raender_g) == 4 and not rest_g and sum(r_.innen for r_ in raender_g) == 2,
        f"modellierte Fase, {wahl_} gewählt: {len(raender_g)} Ränder, Rest {len(rest_g)}",
    )
    pruefe(
        all(abs(r_.fase - 0.2) < 0.02 for r_ in raender_g),
        f"Größe der modellierten Fase: {[round(r_.fase, 3) for r_ in raender_g]}",
    )
netz_g = vh.vernetze(gefast, 0.02)
werte_g = ve.Entgratwerte(
    form=ff.kugel(2.0),
    stange_radius=20.0,
    breite=0.5,  # im Feld steht mehr – es gilt die Fase des Modells
    a_stange_vorne=60.0,
    a_futter=-20.0,
    raender=tuple(raender_g),
    hals=1.0,
    hals_laenge=12.0,
)
bahn_g = ve.entgraten(netz_g, LAENGS, RADIAL, werte_g, rest_g)
pruefe(bahn_g.raender == 4 and bahn_g.ausgelassen == 0, f"modellierte Fase: {bahn_g.raender}")
tief_g = 0.0
for p_ in bahn_g.punkte:
    if p_.eilgang:
        continue
    c_, s_ = math.cos(math.radians(p_.phi)), math.sin(math.radians(p_.phi))
    d_ = u_ * c_ + v_ * s_
    mitte_ = l_ * p_.a + d_ * (p_.r + 2.0) + np.cross(l_, d_) * p_.q
    ort_ = V(*[float(x_) for x_ in mitte_])
    abstand_ = gefast.distToShape(Part.Vertex(ort_))[0]
    tief_g = max(tief_g, 2.0 + abstand_ if gefast.isInside(ort_, 1e-6, True) else 2.0 - abstand_)
pruefe(tief_g < 0.02, f"Kugel im Fertigteil mit modellierter Fase: {tief_g:.3f} mm")

# Rückwärts fasen am inneren Rand (Manuel, 2026-11-28: „wenn es eine 45 Grad Fase ist muss das auch
# mit einem Entgrater-Fräser gehen“): ein Fräser, der unten am breitesten ist und nach oben schmaler
# wird (Schwalbenschwanzfräser, Flanke 45°) – Ø 8, Schneide 3 hoch, Hals Ø 3. Am Randpunkt längs
# berührt sein Kegel die Innenbohrung 0,5 neben der Bohrung und die Wand 0,5 über dem inneren Rand.
schwalbe = wz.Werkzeug(
    nummer=7, art=wz.SCHWALBENSCHWANZFRAESER, durchmesser=8, schneiden=4, schneidenlaenge=3,
    flankenwinkel=45, hals_d=3, hals_laenge=14,
)  # fmt: skip
rueck_w = vent.hals_des_werkzeugs(schwalbe)
pruefe(
    rueck_w["rueck"][0] == 4.0 and abs(rueck_w["rueck"][1] - 1.0) < 1e-9 and rueck_w["hals"] == 1.5,
    f"Rückwärtsfräser aus dem Werkzeug: {rueck_w}",
)
pruefe(vent.kann_entgraten(schwalbe), "Schwalbenschwanzfräser kann nicht entgraten")
werte_s = replace(werte_rand(ff.scheibe(4.0)), **rueck_w)
((sa, sq, sr),) = ve.rand_laeufe(innen_x, werte_s)
neben_s = sa[0] - innen_x.a
unten_s, schmaler_s, _hoch_s, _ab_s = rueck_w["rueck"]
# Der Kegel in der Höhe h über der Unterkante: Radius unten − h. An der Innenbohrung (Radius 20,
# längs gerade): 0,5 neben der Bohrung – an der Wand: 0,5 darüber.
h_mantel = 20.0 - sr[0]
pruefe(abs((unten_s - schmaler_s * h_mantel) - (5.5 - neben_s)) < 1e-6, "rückwärts: Innenbohrung")
pruefe(abs((unten_s - schmaler_s * (h_mantel + 0.5)) - (5.0 - neben_s)) < 1e-6, "rückwärts: Wand")
pruefe(neben_s + 1.5 <= 5.0 - 0.2 + 1e-9, f"rückwärts: Hals an der Wand ({neben_s:.2f} + 1,5)")
try:
    ve.rand_laeufe(aussen_x, werte_s)
    pruefe(False, "Rückwärtsfräser außen nicht abgelehnt")
except ValueError as grund:
    pruefe("Fasenfr" in str(grund), f"rückwärts außen: {grund}")
try:  # Ø 12 geht nicht durch die Bohrung Ø 10
    ve.rand_laeufe(innen_x, replace(werte_s, rueck=(6.0, 1.0, 3.0, 0.0)))
    pruefe(False, "Rückwärtsfräser Ø 12 in Ø 10 nicht abgelehnt")
except ValueError as grund:
    pruefe("passt nicht" in str(grund), f"rückwärts zu groß: {grund}")
rueck_bahn = ve.entgraten(
    netz_rohr, LAENGS, RADIAL, replace(werte_s, raender=tuple(raender)), rest_rohr
)
pruefe(rueck_bahn.raender >= 2 and rueck_bahn.ausgelassen >= 3, f"rückwärts: {rueck_bahn.raender}")

# Der Vor- und Rückwärtsentgrater (Manuel, 2026-11-28: „Bau ihn“): ein Doppelkegel Ø 8, unten 90°
# mit Plateau Ø 1, oben 45° bis zum Hals Ø 3. Außen fast er mit dem Kegel unten wie ein
# Fasenfräser, innen mit dem Kegel oben rückwärts – beide Ränder mit einem Werkzeug.
doppel = wz.Werkzeug(
    nummer=8, art=wz.ENTGRATER, durchmesser=8, schneiden=3, spitzenwinkel=90, spitzen_d=1,
    flankenwinkel=45, hals_d=3, hals_laenge=14,
)  # fmt: skip
pruefe(vent.kann_entgraten(doppel), "Entgrater kann nicht entgraten")
form_d = ff.von_werkzeug(doppel)
pruefe(ve.rand_art(form_d) == "fase", f"Entgrater von unten: {ve.rand_art(form_d)}")
hals_d = vent.hals_des_werkzeugs(doppel)
pruefe(
    hals_d["rueck"][0] == 4.0
    and abs(hals_d["rueck"][1] - 1.0) < 1e-9
    and abs(hals_d["rueck"][2] - 2.5) < 1e-9  # von R 4 auf den Hals R 1,5
    and abs(hals_d["rueck"][3] - 3.5) < 1e-9,  # der Kegel unten: (4 − 0,5) hoch
    f"Entgrater: {hals_d}",
)
werte_d = replace(werte_rand(form_d), **hals_d)
((da, _dq, dr),) = ve.rand_laeufe(aussen_x, werte_d)  # außen: wie der Fasenfräser
neben_d = da[0] - aussen_x.a
pruefe(abs(dr[0] + float(form_d.hoehe(5.0 - neben_d)) - 29.5) < 1e-6, "Entgrater außen: Wand")
pruefe(abs(dr[0] + float(form_d.hoehe(5.5 - neben_d)) - 30.0) < 1e-6, "Entgrater außen: Mantel")
((ia, _iq, ir),) = ve.rand_laeufe(innen_x, werte_d)  # innen: rückwärts
neben_i = ia[0] - innen_x.a
h_innen = 20.0 - ir[0] - 3.5  # so hoch über der breitesten Stelle liegt die Innenbohrung
pruefe(abs((4.0 - h_innen) - (5.5 - neben_i)) < 1e-6, "Entgrater innen: Innenbohrung")
pruefe(abs((4.0 - (h_innen + 0.5)) - (5.0 - neben_i)) < 1e-6, "Entgrater innen: Wand")
doppel_bahn = ve.entgraten(
    netz_rohr, LAENGS, RADIAL, replace(werte_d, raender=tuple(raender)), rest_rohr
)
# Die Bohrung Ø 8 ist innen für Ø 8 zu eng (er geht nicht hindurch; außen fast sein Kegel sie),
# die Ø 10 geht außen und innen auf beiden Seiten: fünf Ränder, einer bleibt aus.
pruefe(
    doppel_bahn.raender == 5 and doppel_bahn.ausgelassen == 1,
    f"Entgrater: {doppel_bahn.raender} Ränder, {doppel_bahn.ausgelassen} aus {doppel_bahn.rand_aus}",
)
pruefe("passt nicht" in doppel_bahn.rand_aus[0][1], f"Grund: {doppel_bahn.rand_aus}")
# Sein Umriss (für die Kollision): unten der Kegel, an der breitesten Stelle Ø 8, oben der Hals.
umriss_d = ff.umriss(doppel)


def radius_bei(hoehe_):
    """Der größte Radius des Umrisses in dieser Höhe über der Spitze."""
    return max(
        (r_ for von_, bis_, r_ in zip(umriss_d.h_von, umriss_d.h_bis, umriss_d.radius, strict=True)
         if von_ - 1e-9 <= hoehe_ <= bis_ + 1e-9),
        default=0.0,
    )  # fmt: skip


pruefe(abs(radius_bei(3.5) - 4.0) < 0.1, f"Umriss breiteste Stelle: {radius_bei(3.5)}")
pruefe(1.4 < radius_bei(7.0) < 2.0, f"Umriss am Hals: {radius_bei(7.0)}")

# Als Operation im Job: mit Querachse fährt sie die Ränder (Y im Programm), ohne wie bisher.
lollipop = wz.Werkzeug(
    nummer=4, art=wz.LOLLIPOPFRAESER, durchmesser=6, schneiden=2, hals_d=3, hals_laenge=15
)
lollipop.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.SCHLICHTEN, ae=0.3, ap=3, vc=120, fz=0.03)]
pruefe(vent.kann_entgraten(lollipop), "Lollipop kann nicht entgraten")
pruefe(
    vent.hals_des_werkzeugs(lollipop) == {"hals": 1.5, "hals_laenge": 15.0}, "Hals des Lollipops"
)
bibliothek_r = wz.Bibliothek([fasenfraeser, kugelfraeser, lollipop])
ue.uebergeben(bibliothek_r)
doc_r = FreeCAD.newDocument("Querbohrung")
doc_r.UndoMode = 1
rohr = doc_r.addObject("Part::Feature", "Rohr")
rohr.Shape = rohr_form
doc_r.recompute()
stirn_r = next(
    f
    for f in rohr.Shape.Faces
    if vr.ist_eben(f) and (vr.aussennormale(f) - V(0, 0, 1)).Length < 1e-9
)
lage_r = vr.berechne(rohr.Shape, stirn_r, achse, durchmesser=62)
job_r = vr.richte_ein(
    doc_r, rohr, lage_r, vr.Stange(62.0, frei_hinten=20.0), achse, beschriftung="R"
)
tc4 = js.controller_ohne_transaktion(doc_r, job_r, lollipop, lollipop.einsaetze(wz.ALLE)[0])
doc_r.recompute()
# Woher die Operation den Hals kennt: aus der Werkzeugverwaltung (wie bei Manuel – nur sie kennt
# ihn in jeder FreeCAD-Version), sonst aus dem ToolBit. Die Form „Lollipop“ hat CAM erst seit dem
# Wochen-Build 2026.11.11; in FreeCAD 26.3 kommt der Lollipop als Kugelfräser an (Näherung,
# uebergabe_werkzeuge.NAEHERUNGEN) – ohne Werkzeugverwaltung bleibt dann nur der Schaft Ø 6 als
# Hals, und die Ränder innen blieben zu Recht aus („Operation: 3/3“ in 26.3, solange die Prüfung
# die Bibliothek nicht speicherte).
pruefe(
    vent.hals_des_controllers(tc4)
    == (
        {"hals": 1.5, "hals_laenge": 15.0}
        if ue._cam_hat_form("lollipop")
        else {"hals": 3.0, "hals_laenge": 0.0}
    ),
    f"Hals aus dem ToolBit allein: {vent.hals_des_controllers(tc4)}",
)
bibliothek_r.speichern()
pruefe(
    vent.hals_des_controllers(tc4) == {"hals": 1.5, "hals_laenge": 15.0},
    f"Hals aus der Werkzeugverwaltung: {vent.hals_des_controllers(tc4)}",
)
form_job = vr.modell(job_r).Shape
loecher_job = [
    f"Face{i + 1}"
    for i, f in enumerate(form_job.Faces)
    if type(f.Surface).__name__ == "Cylinder" and abs(V(f.Surface.Axis).dot(V(*achse.laengs))) < 0.5
]
op_r = vent.lege_an(job_r, tc4, achse, breite=0.3, flaechen=loecher_job, querachse=True)
doc_r.recompute()
namen_r = [c_.Name for c_ in op_r.Path.Commands]
mit_y = [c_ for c_ in op_r.Path.Commands if "Y" in c_.Parameters and abs(c_.Parameters["Y"]) > 1e-6]
pruefe(op_r.Kanten == 6 and op_r.Ausgelassen == 0, f"Operation: {op_r.Kanten}/{op_r.Ausgelassen}")
pruefe(len(mit_y) > 100, f"Sätze mit Y in der Operation: {len(mit_y)} von {len(namen_r)}")
print(
    ascii(f"Querbohrung: {op_r.Kanten} Raender, {len(mit_y)} Saetze mit Y, {len(namen_r)} Saetze")
)
op_r.Querachse = False
doc_r.recompute()
pruefe(
    not any("Y" in c_.Parameters and abs(c_.Parameters["Y"]) > 1e-6 for c_ in op_r.Path.Commands),
    "ohne Querachse steht Y im Programm",
)
FreeCAD.closeDocument(doc_r.Name)

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
