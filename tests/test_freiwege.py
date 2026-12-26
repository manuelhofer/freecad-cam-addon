# Prüft „im Freien schnell“ (freiwege; Manuel, 2026-10-04: „wenn es frei ist und da kein Material
# ist … gib Gas bis kurz davor, bevor es wieder langsam weiter geht .. bei allen Strategien“).
# Ein Quader 0 … 40 × 0 … 40, oben z 10; der Fräser Ø 10 fährt auf z 5 von x −40 durch die Luft
# hinein und hindurch: draußen mit dem Freivorschub, die letzten 2 mm vor dem Material (die Stirn
# ab x −6, also bis x −8 schnell) langsam, im Material der Schnittvorschub; dahinter wieder
# schnell. Ein freies Stück unter 5 mm bleibt langsam, ein Eilgang bleibt Eilgang. Schon schnelle
# Rückwege (Anteil 3) werden noch schneller. Am Zapfen (Planfräsen, 50 × 50) wird die Bahn
# schneller, und wo sie schnell fährt, trägt sie nichts ab.
import math
import os
import sys

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import numpy as np
import Part

from camaddon import bahn as bn
from camaddon import fraeserform as ff
from camaddon import freiwege as fw
from camaddon import hoehenfeld as hf
from camaddon import materialstand as mst
from camaddon import planfraesen_bahn as pb
from camaddon import restmaterial as rm
from camaddon import sprache
from camaddon import werkzeuge as wz

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


sprache.setze_sprache("de")
V = FreeCAD.Vector
VF = 600.0
SCHNELL = fw.FREIVORSCHUB / VF


def quader():
    return rm.Quader(0.0, 40.0, 0.0, 40.0, 0.0, 10.0, mst.SCHRITT)


form = ff.scheibe(5.0)
P = bn.Punkt
bahn = [P(True, -40, 20, 20), P(True, -40, 20, 5), P(False, 60, 20, 5), P(True, 60, 20, 20)]
neu, weg = fw.schneller(bahn, form, quader(), VF)
saetze = [(round(p.x, 3), round(p.anteil, 3)) for p in neu if not p.eilgang]
print("Durch den Quader:", saetze, f"schnell {weg:.1f} mm")
schnell = [p for p in neu if not p.eilgang and math.isclose(p.anteil, SCHNELL)]
pruefe(schnell and min(p.x for p in schnell) <= -8.0 + 1.01, f"draußen nicht schnell: {saetze}")
# Der erste schnelle Satz endet 2 mm (± eine Sehne) vor x −6, wo die Stirn ans Material kommt.
erster = next((p for p in neu if not p.eilgang and math.isclose(p.anteil, SCHNELL)), None)
pruefe(erster is not None and -9.01 <= erster.x <= -7.99, f"vor dem Material: {saetze}")
im_material = [p for p in neu if not p.eilgang and 0 < p.x <= 40]
pruefe(all(p.anteil <= 1.0 for p in im_material), f"im Material schnell: {saetze}")
pruefe(any(p.x > 46 and math.isclose(p.anteil, SCHNELL) for p in neu), f"dahinter: {saetze}")

# Schräg durch die Luft (seit der Durchsicht 2026-11-28 auch nicht waagrecht): von x −40, z 25
# hinab bis x 0, z 5 – draußen schnell, die letzten 2 mm vor dem Material langsam; jeder Punkt
# dazwischen liegt auf der Geraden.
schraeg = [P(True, -40, 20, 30), P(True, -40, 20, 25), P(False, 0, 20, 5), P(True, 0, 20, 30)]
neu_s, weg_s = fw.schneller(schraeg, form, quader(), VF)
schnell_s = [p for p in neu_s if not p.eilgang and math.isclose(p.anteil, SCHNELL)]
pruefe(schnell_s and weg_s > 20.0, f"schräg nicht schnell: {weg_s:.1f} mm")
for p in neu_s[2:-1]:
    pruefe(abs(p.z - (25.0 - 0.5 * (p.x + 40.0))) < 0.05, f"schräg nicht auf der Geraden: {p}")
pruefe(
    all(p.x <= -8.0 + 1.01 for p in schnell_s),
    f"schräg zu nah am Material schnell: {[(round(p.x, 1), p.anteil) for p in neu_s]}",
)


# Unten bleiben (P-2026-10-04-59): In einer schon auf z 5 geräumten Tasche (x, y 5 … 35) hebt die
# Bahn bei x 15 ab, fährt nach x 25 und taucht auf z 4 ein – sie bleibt unten (der Weg auf z 5 ist
# frei), taucht nur noch 1 mm. Mit einer stehen gebliebenen Rippe bei x 20 (oben z 10) hebt sie
# nur bis 2 mm über die Rippe ab (LINK_LUFT), statt bis z 20; am Rand des Rohteils ebenso (seit
# 0.281.13 – wie tief der Fräser daneben fährt, sagt das Einrichtblatt).
def tasche(rippe=False):
    q = quader()
    gx, gy = q.x[:, None], q.y[None, :]
    q.h[(gx > 5) & (gx < 35) & (gy > 5) & (gy < 35)] = 5.0
    if rippe:
        q.h[(gx > 19) & (gx < 21) & (gy > 5) & (gy < 35)] = 10.0
    return q


def abheben_bei(x0, x1, y=20.0):
    return [
        P(True, x0 - 5, y, 20),
        P(True, x0 - 5, y, 5),
        P(False, x0, y, 5),
        P(True, x0, y, 20),
        P(True, x1, y, 20),
        P(True, x1, y, 7),
        P(False, x1, y, 4, True),
        P(False, x1 + 5, y, 4),
        P(True, x1 + 5, y, 20),
    ]


unten, _w = fw.schneller(abheben_bei(15.0, 25.0), form, tasche(), VF)
folge = [(p.eilgang, round(p.x, 1), round(p.z, 1)) for p in unten]
pruefe(
    not any(p.eilgang and p.z > 5 and 15 < p.x < 25 for p in unten)
    and any(not p.eilgang and abs(p.x - 25) < 1e-6 and abs(p.z - 5) < 1e-6 for p in unten),
    f"unten bleiben: {folge}",
)
oben, _w = fw.schneller(abheben_bei(15.0, 25.0), form, tasche(rippe=True), VF)
hoehen = sorted({round(p.z, 3) for p in oben if p.eilgang and 15 <= p.x <= 25 and p.z > 5})
pruefe(
    hoehen
    and max(hoehen) == 10.0 + fw.LINK_LUFT
    and not any(p.z == 20 and p.x == 25 for p in oben),
    f"über die Rippe: Eilgänge auf {hoehen}",
)


# Niedrig quer im Eilgang nur, wenn das ganze Rechteck zwischen Anfang und Ende frei ist: Viele
# Steuerungen fahren G0 nicht gerade, die kürzere Achse kommt zuerst an. Tasche 120 × 70 bis z 5,
# darin eine Rippe (oben z 10) im Weg und ein Zapfen (oben z 30) daneben: Im Knick steckte der
# Fräser bis 2026-12-26 18 mm tief im Zapfen. Jetzt gerade im Freivorschub; ohne Zapfen Eilgang.
def grosse_tasche(zapfen):
    q = rm.Quader(-20.0, 140.0, -20.0, 90.0, 0.0, 30.0, mst.SCHRITT)
    gx, gy = q.x[:, None], q.y[None, :]
    q.h[(gx > 0) & (gx < 120) & (gy > 0) & (gy < 70)] = 5.0
    q.h[(gx > 65) & (gx < 70) & (gy > 0) & (gy < 70)] = 10.0
    if zapfen:
        q.h[(gx > 45) & (gx < 60) & (gy > 48) & (gy < 63)] = 30.0
    return q


schraeg_quer = [
    P(True, 10, 15, 35),
    P(True, 10, 15, 5),
    P(False, 15, 15, 5),
    P(True, 15, 15, 35),
    P(True, 105, 55, 35),
    P(True, 105, 55, 8),
    P(False, 105, 55, 5, True),
    P(False, 110, 55, 5),
    P(True, 110, 55, 35),
]
for zapfen in (True, False):
    quer, _w = fw.schneller(schraeg_quer, form, grosse_tasche(zapfen), VF)
    drueben = [p for p in quer if abs(p.x - 105) < 1e-6 and abs(p.y - 55) < 1e-6]
    ueber = drueben[0] if drueben else P(True, 0, 0, 0)
    pruefe(
        ueber.eilgang == (not zapfen)
        and abs(ueber.z - 10.0 - fw.LINK_LUFT) < 1e-6
        and (ueber.eilgang or ueber.anteil > 1.01),
        f"schräg quer, Zapfen {zapfen}: {[(p.eilgang, p.x, p.y, round(p.z, 2)) for p in quer]}",
    )

# Tiefer im Eilgang: Über der geräumten Tasche (z 5) geht der Eilgang weiter hinab bis 2 mm über
# ihr, nicht nur bis z 12 – getaucht wird nur noch von z 7 auf z 4.
eintauchen = [
    P(True, 20, 20, 30),
    P(True, 20, 20, 12),
    P(False, 20, 20, 4, True),
    P(False, 25, 20, 4),
]
tiefer, _w = fw.schneller(eintauchen, form, tasche(), VF)
pruefe(
    [(p.eilgang, round(p.z, 3)) for p in tiefer[:4]]
    == [(True, 30.0), (True, 12.0), (True, 5.0 + fw.LINK_LUFT), (False, 4.0)],
    f"tiefer im Eilgang: {[(p.eilgang, round(p.z, 3)) for p in tiefer]}",
)
# Höher weiter mit Eintauchen („Bohrung fräsen“ von einer durchgehenden Bohrung zur nächsten,
# die oben am Rohteil z 10 beginnt): hinüber auf der Höhe, bis zu der die Bahn selbst im Eilgang
# hinab ging (z 12), nicht mit der Stirn auf dem Rohteil (z 10); dann taucht sie 2 mm ein. Bis
# 0.404.0 fuhr der Freivorschub am Flansch genau auf der geplanten Oberfläche.
hoeher = [
    P(True, 10, 20, 20),
    P(True, 10, 20, -1),
    P(False, 12, 20, -1),
    P(True, 12, 20, 20),
    P(True, 30, 20, 20),
    P(True, 30, 20, 12),
    P(False, 30, 20, 10, True),
    P(False, 32, 20, 10),
]
gelocht = quader()
gelocht.h[np.hypot(gelocht.x[:, None] - 11, gelocht.y[None, :] - 20) < 8] = -np.inf
weiter, _w = fw.schneller(hoeher, form, gelocht, VF)
# Ganz über dem Material (2 mm über dem Rohteil): im Eilgang hinüber, nicht im Vorschub mit den
# letzten VORLAUF mm langsam (Gegenprüfung 2026-11-28, Flansch T1).
quer = [
    (p.eilgang, round(p.z, 3))
    for p in weiter
    if not p.eintauchen and 12 < p.x <= 30 + 1e-6 and p.z < 19
]
pruefe(
    quer
    and all(eil for eil, _z in quer)
    and min(z_ for _e, z_ in quer) >= 12.0 - 1e-6
    and not any(p.z == 20 and p.x == 30 for p in weiter),
    f"höher weiter mit Eintauchen: {[(p.eilgang, round(p.x, 1), round(p.z, 2)) for p in weiter]}",
)
# Steht rundum noch Material bis z 16 (nur um die zweite Bohrung bis 10 geräumt): nur 2 mm darüber
# (LINK_LUFT), nicht bis z 20 – gerade nicht frei, außen herum auch nicht.
gelocht = quader()
gelocht.h[:] = 16.0
gelocht.h[np.hypot(gelocht.x[:, None] - 30, gelocht.y[None, :] - 20) < 8] = 10.0
gelocht.h[np.hypot(gelocht.x[:, None] - 11, gelocht.y[None, :] - 20) < 8] = -np.inf
weiter, _w = fw.schneller(hoeher, form, gelocht, VF)
ueber = sorted({round(p.z, 3) for p in weiter if p.eilgang and 12 <= p.x <= 30 and p.z > 12.5})
pruefe(
    ueber == [16.0 + fw.LINK_LUFT] and not any(p.z == 20 and p.x == 30 for p in weiter),
    f"höher weiter über die Rippe: {[(p.eilgang, round(p.x, 1), round(p.z, 2)) for p in weiter]}",
)
ganz_flach = quader()
ganz_flach.h[:] = 5.0
mitte, _w = fw.schneller(abheben_bei(15.0, 25.0), form, ganz_flach, VF)
pruefe(not any(p.eilgang and p.z == 20 and p.x == 25 for p in mitte), "flach: nicht unten")
ganz_flach.h[:] = 5.0
rand, _w = fw.schneller(abheben_bei(15.0, 25.0, y=2.0), form, ganz_flach, VF)
pruefe(not any(p.eilgang and p.z == 20 and p.x == 25 for p in rand), "am Rand: nicht unten")
# Hinab im Eilgang auch am Rand des Rohteils (Manuel, 2026-10-18: „was hilft da langsames
# fahren“ – stünden dort Spannmittel, hülfe es nicht; das Einrichtblatt sagt, wie tief): die Mitte
# 1 mm neben dem auf z 5 geräumten Rohteil, Eintauchen auf 4 – im Eilgang bis 5 + LINK_LUFT.
ganz_flach.h[:] = 5.0
am_rand = [P(True, -1, 20, 40), P(True, -1, 20, 30), P(False, -1, 20, 4, True)]
am_rand, _w = fw.schneller(am_rand, form, ganz_flach, VF)
pruefe(
    [round(p.z, 3) for p in am_rand if p.eilgang] == [40.0, 30.0, 5.0 + fw.LINK_LUFT],
    f"am Rand hinab: {[(p.eilgang, round(p.z, 3)) for p in am_rand]}",
)
pruefe(30.0 <= weg <= 50.0, f"schneller Weg {weg:.1f} mm")
# Kurz (frei nur von x −10 bis −7, wo R + 1 mm bis ans Material reicht): bleibt langsam.
kurz = [P(True, -10, 20, 20), P(True, -10, 20, 5), P(False, 10, 20, 5), P(True, 10, 20, 20)]
neu_kurz, weg_kurz = fw.schneller(kurz, form, quader(), VF)
pruefe(weg_kurz == 0.0 and len(neu_kurz) == len(kurz), f"kurz: {weg_kurz}, {neu_kurz}")
# Schon schneller Rückweg (Anteil 3) unten durchs Freie: noch schneller.
rueck = [P(True, -40, 20, 20), P(True, -40, 20, 5), P(False, -40, 60, 5, False, None, 3.0)]
neu_rueck, _w = fw.schneller(rueck, form, quader(), VF)
pruefe(math.isclose(neu_rueck[-1].anteil, SCHNELL), f"Rückweg: {neu_rueck[-1]}")
# Ohne Vorschub oder mit einem Freivorschub nicht über dem Vorschub: unverändert.
pruefe(fw.schneller(bahn, form, quader(), 0.0)[0] == bahn, "ohne Vorschub verändert")

# --- Am Zapfen: Planfräsen --------------------------------------------------------------------
werkzeug = wz.standardwerkzeug()
R = werkzeug.durchmesser / 2
fraeser = ff.scheibe(R)
schruppen = next(e for e in werkzeug.einsaetze(wz.ALLE) if e.art == wz.SCHRUPPEN)
teil = Part.makeBox(50, 50, 20).fuse(Part.makeCylinder(5, 10, V(25, 25, 20))).removeSplitter()
ROHTEIL, OBEN = (-1.0, 51.0, -1.0, 51.0), 30.0
ebenen = [e for e in hf.ebenen_oben(teil) if abs(e.z - 20.0) < 1e-6]
werte = pb.Planwerte(
    fraeser, schruppen.ap, schruppen.ae, 0.0, OBEN, OBEN + 5.0, ROHTEIL,
    eintauchwinkel=werkzeug.eintauchwinkel, vorschub=902.0, eintauchen=270.0,
)  # fmt: skip
plan = pb.planen(hf.netz_ohne(teil, [e.name for e in ebenen]), werte, ebenen)


def zapfen_quader():
    return rm.Quader(*ROHTEIL, 0.0, OBEN, mst.SCHRITT)


neu, weg = fw.schneller(plan.punkte, fraeser, zapfen_quader(), 902.0)
vorher, nachher = bn.zeit(plan.punkte, 902.0, 270.0), bn.zeit(neu, 902.0, 270.0)
print(f"Zapfen: {vorher:.2f} → {nachher:.2f} min, schnell {weg / 1000:.2f} m")
pruefe(nachher < vorher - 0.2, f"Zapfen nicht schneller: {vorher:.2f} → {nachher:.2f}")
q = zapfen_quader()
zelle = (q.x[1] - q.x[0]) * (q.y[1] - q.y[0])
abtrag = 0.0
for von, nach in zip(neu, neu[1:], strict=False):
    for a, b in fw._sehnen(von, nach):
        vor = q.h.copy()
        if not nach.eilgang:
            q.fahre_stuecke([a], [b], fraeser)
        if not nach.eilgang and nach.anteil > 1.0 + 1e-9:
            abtrag += float((vor - q.h).clip(min=0).sum()) * zelle
pruefe(abtrag < 1e-6, f"im Schnellen abgetragen: {abtrag:.3f} mm³")

# --- Hin und über den Anfang hinaus zurück: der Punkt dahinter bleibt (_ohne_ausflug)
hin_zurueck = [P(False, 0, 0, 5), P(False, 10, 0, 5, False, None, 3.0)]
hin_zurueck.append(P(False, -3, 0, 5, False, None, 3.0))
gebuegelt = [(p.x, p.y) for p in fw._ohne_ausflug(hin_zurueck)]
pruefe(gebuegelt == [(0, 0), (-3, 0)], f"über den Anfang zurück: {gebuegelt}")
# Eine flache Rampe (je Satz 0,02 mm hinab) an ihrer Wende bleibt, wie sie ist.
rampe = [P(False, 0, 0, 5.04), P(False, 1, 0, 5.02, False, None, 3.0)]
rampe.append(P(False, 0, 0, 5.0, False, None, 3.0))
pruefe(len(fw._ohne_ausflug(rampe)) == 3, f"Rampe gebügelt: {fw._ohne_ausflug(rampe)}")
ganz_zurueck = hin_zurueck[:2] + [P(False, 0, 0, 5, False, None, 3.0)]
gebuegelt = [(p.x, p.y) for p in fw._ohne_ausflug(ganz_zurueck)]
pruefe(gebuegelt == [(0, 0)], f"ganz zurück: {gebuegelt}")

# --- Ein Eilgang hinab endet nie im Material (das 3D-Schlichten: bis 2 mm über die Hüllfläche,
# das Rohteil steht dort bis z 10): nur bis LINK_LUFT darüber, der Rest im Vorschub; beginnt er
# schon tiefer, fällt er weg.
for start, soll in ((30.0, [30.0, 10.0 + fw.LINK_LUFT]), (11.0, [11.0])):
    hinab = [P(True, 20, 20, start), P(True, 20, 20, 6), P(False, 20, 20, 5)]
    neu, _weg = fw.schneller(hinab, form, quader(), VF)
    eilgaenge = [round(p.z, 3) for p in neu if p.eilgang]
    pruefe(eilgaenge == soll, f"Eilgang hinab von {start}: {eilgaenge} statt {soll}")
    pruefe(neu[-1].z == 5 and not neu[-1].eilgang, f"hinab von {start}: Ende {neu[-1]}")
frei = [P(True, 20, 20, 30), P(True, 20, 20, 12), P(False, 20, 20, 5)]
neu, _weg = fw.schneller(frei, form, quader(), VF)
pruefe([p.z for p in neu if p.eilgang] == [30, 12], f"über dem Material: {neu}")
# Am Rand des Rohteils (die Mitte 1 mm daneben, der Fräser reicht 4 mm hinein): ebenso.
rand = [P(True, -1, 20, 30), P(True, -1, 20, 6), P(False, -1, 20, 5)]
neu, _weg = fw.schneller(rand, form, quader(), VF)
pruefe([round(p.z, 3) for p in neu if p.eilgang] == [30.0, 10.0 + fw.LINK_LUFT], f"am Rand: {neu}")
# Eine Kugel R 5, deren Mitte 4 mm neben dem Rohteil steht: Sie berührt es erst, wenn ihre
# Spitze 5 − 3 = 2 mm unter seiner Oberkante ist – bis 8,5 im Eilgang geht ohne Berührung.
kugel = ff.kugel(5.0)
neben = [P(True, -4, 20, 30), P(True, -4, 20, 8.5), P(False, -4, 20, 5)]
neu, _weg = fw.schneller(neben, kugel, quader(), VF)
pruefe([p.z for p in neu if p.eilgang] == [30, 8.5], f"Kugel neben dem Rohteil: {neu}")
tiefer = [P(True, -4, 20, 30), P(True, -4, 20, 7.0), P(False, -4, 20, 5)]
neu, _weg = fw.schneller(tiefer, kugel, quader(), VF)
eilgaenge = [p.z for p in neu if p.eilgang]
pruefe(len(eilgaenge) == 2 and eilgaenge[1] >= 9.0, f"Kugel bis 7 hinab: {eilgaenge}")
# Endet die Bahn mit dem Eilgang hinab ins Material, bleibt sie oben (kein Satz fehlt).
ende = [P(True, 20, 20, 11), P(True, 20, 20, 6)]
neu, _weg = fw.schneller(ende, form, quader(), VF)
pruefe(len(neu) == 2 and neu[-1].z == 11, f"Eilgang hinab am Ende: {neu}")

# --- Der Freivorschub aus der Maschine (Manuel: „wenn nichts drinnen steht .. dann halt 10 m/min“)
from camaddon import PARAMETER_PFAD  # noqa: E402
from camaddon import maschinenspeicher as msp  # noqa: E402
from camaddon import reichweite as rw  # noqa: E402

datei = os.path.join(os.path.dirname(msp.datei_pfad()), "freiwege_maschine.FCStd")
for hoechst, soll in ((6000.0, 6000.0), (0.0, fw.FREIVORSCHUB)):
    msp.speichern([msp.Eintrag("Fräse", datei, vorschub=hoechst)])
    FreeCAD.ParamGet(PARAMETER_PFAD).SetString(rw.ZULETZT_MASCHINE, datei)
    pruefe(
        fw.freivorschub_fuer(None) == soll,
        f"Freivorschub {fw.freivorschub_fuer(None)} statt {soll}",
    )
# How fast its rotary axes turn (0: not entered, or a list from before).
pruefe(fw.turning_speed_for(None, "C") == 0.0, "turning speed out of nothing")
msp.speichern([msp.Eintrag("Fräse", datei, turning_speeds={"C": 50.0})])
speeds = [fw.turning_speed_for(None, letter) for letter in "CA"]
pruefe(speeds == [50.0, 0.0], f"turning speeds C, A: {speeds}")
FreeCAD.ParamGet(PARAMETER_PFAD).SetString(rw.ZULETZT_MASCHINE, "")

# --- Hin, zurück, wieder hin auf einer Geraden: ein Zug (_ohne_rueckweg, B-027) --------------------
P = bn.Punkt
zuege = [
    P(False, 80.0, 21.0, 18.0),
    P(False, 86.0, 27.0, 18.0, anteil=11.0),
    P(False, 86.0, 29.0, 18.0, anteil=11.0),
    P(False, 86.0, 27.0, 18.0),
    P(False, 86.0, 27.0, 18.0),  # ohne Weg
    P(False, 86.0, 33.0, 18.0, anteil=11.0),
    P(False, 80.0, 39.0, 18.0),
]
glatt = [(p.x, p.y) for p in fw._ohne_rueckweg(zuege)]
pruefe(glatt == [(80.0, 21.0), (86.0, 27.0), (86.0, 33.0), (80.0, 39.0)], f"Rückweg: {glatt}")
# Im Arbeitsvorschub hin und her (die Wandfahrt des Planfräsens) bleibt.
wandfahrt = [
    P(False, 4.0, 28.0, -10.0),
    P(False, 4.0, 30.0, -10.0),
    P(False, 4.0, 28.0, -10.0),
    P(False, 4.0, 26.0, -10.0),
]
pruefe(len(fw._ohne_rueckweg(wandfahrt)) == 4, "die Wandfahrt ist weg")

# --- Das Fertigteil: kein Material für den Freivorschub, aber ein Hindernis --------------------
# Mit `quader.soll` (so ruft fuer_operation) zählt eine fertige Wand nicht als Material, vor dem
# langsam gefahren wird. Zwei Folgen davon, in der Gegenprüfung am 2026-11-13 gefunden:


def mit_fertigteil(steht, fertig, oben):
    """Quader 0 … 100 × 0 … 100, Boden z 0: `steht(x)` noch Material bis `oben`, `fertig(x)` das
    Fertigteil bis `oben`."""
    q_ = rm.Quader(0.0, 100.0, 0.0, 100.0, -20.0, oben, 0.5)
    xx = q_.x[:, None] + 0 * q_.y[None, :]
    q_.h = np.where(steht(xx), oben, 0.0)
    q_.soll = np.where(fertig(xx), oben, 0.0)
    return q_


# 1. Eine fertige Rippe (x 48 … 52, Oberkante z 4) zwischen zwei Schnitten auf z 2: Das Abheben
# dazwischen bleibt – bis 0.366.1 blieb der Weg „unten“ und ging quer durch die Rippe.
rippe = mit_fertigteil(lambda x: (x >= 48) & (x <= 52), lambda x: (x >= 48) & (x <= 52), 4.0)
ueber = [
    P(False, 10.0, 50.0, 2.0),
    P(False, 20.0, 50.0, 2.0),
    P(True, 20.0, 50.0, 25.0),
    P(True, 80.0, 50.0, 25.0),
    P(False, 80.0, 50.0, 2.0, True),
    P(False, 90.0, 50.0, 2.0),
]
neu_r, _weg = fw.schneller(ueber, ff.scheibe(6.0), rippe, 1000.0)
durch = [
    (round(a.x, 1), round(b.x, 1), round(min(a.z, b.z), 1))
    for a, b in zip(neu_r, neu_r[1:], strict=False)
    if min(a.x, b.x) < 58.0 and max(a.x, b.x) > 42.0 and min(a.z, b.z) < 4.0 - 1e-6
    # Im Rohteil (y 0 … 100, der Fräser R 6): Außen um das Rohteil herum steht keine Rippe.
    and max(a.y, b.y) > -6.0 and min(a.y, b.y) < 106.0
]
pruefe(not durch, f"quer durch die fertige Rippe: {durch}")
# Seit 0.398.1 außen um das Rohteil herum statt abheben (_aussen_herum; Manuel, 2026-11-28: „so
# wie das da oben ausschaut fährt der fräser sehr oft weg und wieder hin das ist unnötig“): auf
# z 2 hinaus neben das Rohteil (R + RAND + 1 = 8 mm daneben), an ihm entlang, wieder hinein.
herum = [(round(p_.x, 1), round(p_.y, 1), round(p_.z, 1)) for p_ in neu_r]
pruefe(max(z_ for _x, _y, z_ in herum) < 4.0, f"außen herum: hebt doch ab {herum}")
pruefe((20.0, -8.0, 2.0) in herum and (80.0, -8.0, 2.0) in herum, f"außen herum: {herum}")
# Ist der Weg außen herum viel länger als das Abheben, bleibt das Abheben.
kurz_hoch = [
    P(False, 10.0, 50.0, 2.0),
    P(False, 44.0, 50.0, 2.0 + 0.0),
    P(True, 44.0, 50.0, 6.0),
    P(True, 56.0, 50.0, 6.0),
    P(False, 56.0, 50.0, 2.0, True),
    P(False, 90.0, 50.0, 2.0),
]
rippe2 = mit_fertigteil(
    lambda x: (x >= 49.5) & (x <= 50.5), lambda x: (x >= 49.5) & (x <= 50.5), 4.0
)
neu_k, _weg = fw.schneller(kurz_hoch, ff.scheibe(1.0), rippe2, 1000.0)
pruefe(max(p_.z for p_ in neu_k) > 4.0, "kurzer Sprung über die Rippe: fährt außen herum")
# Im Nebenrechner sieht der Quader nur einen Ausschnitt: Was neben ihm noch im Rohteil liegt,
# kennt er nicht – ein Weg hinaus, den er nicht ganz sieht, gilt nicht als frei.
aus = rm.Quader(0.0, 30.0, 40.0, 60.0, -20.0, 4.0, 0.5)
aus.h = np.zeros_like(aus.h)
aus.soll = np.zeros_like(aus.h)
aus.kasten = (0.0, 100.0, 0.0, 100.0)
pruefe(
    fw._aussen_herum(aus, (20.0, 50.0, 2.0), (25.0, 50.0, 2.0), 7.0, 1e9)
    in (None, [(-8.0, 50.0), (25.0, 50.0)])
    or all(
        abs(y_ - 50.0) < 1e-6
        for _x, y_ in fw._aussen_herum(aus, (20.0, 50.0, 2.0), (25.0, 50.0, 2.0), 7.0, 1e9)
    ),
    "Ausschnitt: Weg durch nicht Gesehenes",
)
pruefe(
    max(p.z for p in neu_r) <= 4.0 + fw.LINK_LUFT + 1e-6,
    f"über die Rippe nur so hoch wie nötig: {max(p.z for p in neu_r)}",
)
# 2. Der Schlichtzug an einer Wand (x 50), an der noch 0,3 mm Aufmaß stehen: Zwischen den Knoten
# des Rasters (49,5 und 50,0) ist das Aufmaß nicht zu sehen – der Zug bleibt trotzdem im
# Arbeitsvorschub (bis 0.366.1 ganz im Freivorschub). Die Enden in der Luft fahren schnell.
for wand_x in (50.0, 50.2, 50.4):
    wand = mit_fertigteil(lambda x, w_=wand_x: x > w_ - 0.3, lambda x, w_=wand_x: x >= w_, 10.0)
    zug = [
        P(True, wand_x - 6.0, -10.0, 15.0),
        P(True, wand_x - 6.0, -10.0, 0.0),
        P(False, wand_x - 6.0, 110.0, 0.0),
        P(True, wand_x - 6.0, 110.0, 15.0),
    ]
    neu_w, _weg = fw.schneller(zug, ff.scheibe(6.0), wand, 1000.0)
    schnell_an_der_wand = [
        (round(a.y, 1), round(b.y, 1))
        for a, b in zip(neu_w, neu_w[1:], strict=False)
        if not b.eilgang and b.anteil > 1.0 and max(a.y, b.y) > 0.0 and min(a.y, b.y) < 100.0
    ]
    pruefe(not schnell_an_der_wand, f"Wand bei {wand_x}: schnell am Aufmaß {schnell_an_der_wand}")
# Liegt die fertige Wand weiter weg als eine Zelle vom Fräser, zählt sie nicht: schnell.
fern = mit_fertigteil(lambda x: x >= 50.0, lambda x: x >= 50.0, 10.0)
zug = [P(True, 43.2, -10.0, 0.0), P(False, 43.2, 110.0, 0.0), P(True, 43.2, 110.0, 15.0)]
neu_f, weg_f = fw.schneller(zug, ff.scheibe(6.0), fern, 1000.0)
pruefe(weg_f > 100.0, f"0,8 mm neben der fertigen Wand: nur {weg_f:.0f} mm schnell")
# 3. Vor dem Eintauchen im Eilgang hinab (_tiefer_im_eilgang): nicht an einer Wand entlang, an der
# noch ein Aufmaß steht, das schmaler ist als das Raster – der Fräser (R 5) mit dem Rand genau an
# der fertigen Wand. Bis 0.366.4 ging der Eilgang bei einem Aufmaß unter 0,25 mm 18 mm tief
# hindurch (Rand: Radius + eine halbe Zelle; jetzt zwei Zellen).
for wand_x, aufmass in ((50.0, 0.15), (50.2, 0.1), (50.37, 0.2)):
    wand = mit_fertigteil(
        lambda x, w_=wand_x, a_=aufmass: x > w_ - a_, lambda x, w_=wand_x: x >= w_, 20.0
    )
    hinab = [
        P(True, wand_x - 5.0, 50.0, 30.0),
        P(True, wand_x - 5.0, 50.0, 25.0),
        P(False, wand_x - 5.0, 50.0, 0.0, True),
        P(False, wand_x - 5.0, 80.0, 0.0),
    ]
    neu_h, _weg = fw.schneller(hinab, ff.scheibe(5.0), wand, 1000.0)
    tief = [round(p.z, 1) for p in neu_h if p.eilgang and p.z < 20.0 - 1e-6]
    pruefe(not tief, f"Wand {wand_x}, Aufmaß {aufmass}: Eilgang hinab bis {tief}")
# Frei (keine Wand in der Nähe) bleibt der Eilgang bis knapp über den Boden.
frei_q = mit_fertigteil(lambda x: x >= 80.0, lambda x: x >= 80.0, 20.0)
hinab = [P(True, 30.0, 50.0, 30.0), P(True, 30.0, 50.0, 25.0), P(False, 30.0, 50.0, 0.0, True)]
neu_h, _weg = fw.schneller(hinab + [P(False, 30.0, 80.0, 0.0)], ff.scheibe(5.0), frei_q, 1000.0)
pruefe(
    min(p.z for p in neu_h if p.eilgang) <= fw.LINK_LUFT + 1e-6,
    f"frei: Eilgang nur bis {min(p.z for p in neu_h if p.eilgang)}",
)
print("Fertigteil ok")

# --- Ein Zug tangiert eine Ecke genau (B-036) ---------------------------------------------------
# Rohteil 20 × 16, Ø 12 auf einem Ring bei x = 3, y = 13, x = 17, dann bei y = 3 zurück: Nach den
# ersten drei Seiten steht der Streifen x 9 … 11 unter y 7; seine Ecke bei (9; 7) liegt genau
# 6,000 von den Zügen bei x = 3 und y = 13. Der Quader nahm sie beim Berühren weg (≤ Radius),
# wirklich nimmt sie erst der letzte Zug bei x = 13,47 – bis 0.371.2 fuhr er ab x = 13,5 schon im
# Freivorschub (der Materialprüfer simultan_abtrag meldete 0,016 mm³). Geprüft mit dessen Regel
# (< Radius): Kein schnelles Stück nimmt etwas weg.
from camaddon import simultan_abtrag as sa

ring = [P(True, 3.0, -10.0, 30.0), P(True, 3.0, -10.0, 16.4), P(False, 3.0, 13.0, 16.4),
        P(False, 17.0, 13.0, 16.4), P(False, 17.0, 3.0, 16.4)]  # fmt: skip
ring += [P(False, 17.0 - 0.5 * k, 3.0, 16.4) for k in range(1, 61)]
klein = rm.Quader(0.0, 20.0, 0.0, 16.0, 0.0, 18.0, 0.1)
neu_r, weg_r = fw.schneller(ring, ff.scheibe(6.0), klein, 902.0)
pruefer = rm.Quader(0.0, 20.0, 0.0, 16.0, 0.0, 18.0, 0.1)
schnell_abtrag, schnell_weg = 0.0, 0.0
for a, b in zip(neu_r, neu_r[1:], strict=False):
    volumen = sa._abtragen(
        pruefer.x, pruefer.y, pruefer.h, pruefer.z_von, pruefer._schritt,
        np.array((a.x, a.y, a.z)), np.array((b.x, b.y, b.z)), ff.scheibe(6.0), 0, len(pruefer.x),
    )  # fmt: skip
    if not b.eilgang and b.anteil > 1.0 + 1e-8:
        schnell_abtrag += volumen
        schnell_weg += bn.weg(a, b)
pruefe(
    schnell_abtrag < 1e-7 and schnell_weg > 5.0,
    f"Ecke tangiert: {schnell_abtrag:.4f} mm³ im Freivorschub auf {schnell_weg:.1f} mm",
)
print(f"Ecke tangiert ok: {schnell_weg:.1f} mm schnell, {schnell_abtrag:.4f} mm³")

# Der Ausschnitt für die Nebenrechner (_fenster) umfasst den ganzen Kreis eines Bogens, nicht nur
# seine Enden: Am Lagersitz (Durchsicht 2026-11-28) lag der untere Teil des letzten Rings außerhalb,
# galt im Nebenrechner als frei und fuhr mit F 10000 durch 1,5 mm Rest bei 20 mm Tiefe.
gross = rm.Quader(0.0, 90.0, 0.0, 90.0, 0.0, 30.0, 0.5)
bogen = [P(False, 10.9, 29.57, 10.0), P(False, 59.7, 35.0, 10.0, bogen=(35.0, 35.0, False))]
i0, i1, j0, j1 = fw._fenster(gross, bogen, 7.0)
pruefe(
    gross.y[j0] <= 35.0 - 24.7 - 7.0 and gross.y[j1 - 1] >= 35.0 + 24.7 + 7.0,
    f"Ausschnitt um den Bogen: y {gross.y[j0]:.1f} … {gross.y[j1 - 1]:.1f}",
)

# Eintauchen neben dem Rohteil (Bahn-Durchsicht 2026-11-28: Räumen am Sechskant 0,26 mm, am Winkel
# 0 mm neben dem Rohteil je Lage 21,5–22,3 mm im Eintauchvorschub hinab): Der Quader x 0 … 40
# steht bis z 10, Ø 10 taucht bei x −5,26 von z 30 auf z 2 ein und fährt nach +x hinein. Das
# Eintauchen rückt ab (gegen die Richtung danach), bis die Säule frei ist; dort geht es im
# Freivorschub hinab bis VORLAUF vor dem Material, unten im Vorschub an die alte Stelle. Nichts
# Schnelles nimmt Material weg; frei heißt hier wie beim Eilgang hinab: Radius und eine Zelle.
daneben = [P(True, -5.26, 20, 30), P(False, -5.26, 20, 2, True), P(False, 10, 20, 2)]
neu_d, weg_d = fw.schneller(daneben, form, quader(), VF)
folge_d = [
    (p.eilgang, round(p.x, 2), round(p.z, 2), p.eintauchen, round(p.anteil, 2)) for p in neu_d
]
schnell_d = [p for p in neu_d if not p.eilgang and p.anteil > 1.0 + 1e-9]
pruefe(
    schnell_d and min(p.z for p in schnell_d) <= 2.0 + fw.VORLAUF + fw.SEHNE + 1e-6,
    f"neben dem Rohteil nicht schnell hinab: {folge_d}",
)
pruefe(
    all(p.x <= -5.0 - mst.SCHRITT + 1e-6 for p in schnell_d),  # Radius und eine Zelle frei
    f"schnell hinab zu nah am Rohteil: {folge_d}",
)
pruefe(
    any(abs(p.x + 5.26) < 1e-6 and abs(p.z - 2.0) < 1e-6 and not p.eilgang for p in neu_d),
    f"unten nicht an die alte Stelle: {folge_d}",
)
print(f"Eintauchen neben dem Rohteil: {weg_d:.1f} mm schnell")

# Eintauchen auf einen geräumten Boden (Gegenprüfung 2026-11-28: am Testteil 3-Achs das Räumen
# G0 Z24, dann G1 F10000 Z22 bis 0,00 mm auf den Boden derselben Lage; 45 Stellen in 20 Jobs):
# Im Quader ist ein Feld x 10 … 30 bis z 4 geräumt, Ø 10 taucht in seiner Mitte von z 30 auf
# z 4 ein und fährt auf dem Boden weiter. Das Schnelle hinab muss mindestens VORLAUF über dem
# Boden enden, der Rest im Eintauchvorschub.
q_b = quader()
q_b.h[(q_b.x[:, None] >= 10) & (q_b.x[:, None] <= 30) & (q_b.y[None, :] >= 10)
      & (q_b.y[None, :] <= 30)] = 4.0  # fmt: skip
boden = [P(True, 20, 20, 30), P(False, 20, 20, 4, True), P(False, 24, 20, 4)]
neu_b, _weg_b = fw.schneller(boden, form, q_b, VF)
folge_b = [(p.eilgang, round(p.z, 2), p.eintauchen, round(p.anteil, 2)) for p in neu_b]
schnell_b = [p for p in neu_b if not p.eilgang and p.anteil > 1.0 + 1e-9]
pruefe(schnell_b, f"auf den Boden gar nicht schnell hinab: {folge_b}")
pruefe(
    all(p.z >= 4.0 + fw.VORLAUF - 1e-6 for p in schnell_b),
    f"schnell hinab bis auf den Boden: {folge_b}",
)
pruefe(
    neu_b[-2].eintauchen
    and neu_b[-2].z <= 4.0 + 1e-6
    or any(p.eintauchen and abs(p.z - 4.0) < 1e-6 for p in neu_b),
    f"Rest nicht eingetaucht: {folge_b}",
)
print(f"Eintauchen auf den Boden: {folge_b}")

# A new way across the finished part never cuts into it, not even by hundredths (at the head of the
# ghost 0.045 mm deep, 2026-12-26): the finished block is 5 high, `mehr` higher where `wo` says. The
# path lifts at x 5 and goes on at x 35; it must not take a straight way below the finished part.
for was, wo, z_nach in (
    ("eine flache Kuppe dazwischen", lambda x: abs(x - 20.0) < 3.0, 5.0),
    ("eine flache Kuppe dazwischen, tiefer weiter", lambda x: abs(x - 20.0) < 3.0, 4.0),
    ("das Ziel wenig höher", lambda x: x > 28.0, 5.04),
):
    q_f = quader()
    q_f.soll = np.where(wo(q_f.x)[:, None], 5.04, 5.0) * np.ones_like(q_f.h)
    if z_nach < 5.0:
        q_f.soll[q_f.x > 28.0] = z_nach
    q_f.h[:] = q_f.soll
    soll_f = q_f.soll.copy()
    ueber = [P(False, 5, 15, 5), P(False, 5, 20, 5), P(True, 5, 20, 20), P(True, 35, 20, 20),
             P(False, 35, 20, z_nach), P(False, 35, 25, z_nach)]  # fmt: skip
    neu_f, _weg_f = fw.schneller(ueber, form, q_f, VF)
    tief_f = 0.0
    for a, b in zip(neu_f, neu_f[1:], strict=False):
        for t in np.linspace(0.0, 1.0, 121):
            x, y, z = a.x + t * (b.x - a.x), a.y + t * (b.y - a.y), a.z + t * (b.z - a.z)
            unter = (q_f.x[:, None] - x) ** 2 + (q_f.y[None, :] - y) ** 2 < 4.9**2
            tief_f = max(tief_f, float((soll_f[unter] - z).max(initial=0.0)))
    folge_f = [(p.eilgang, round(p.x, 2), round(p.z, 3)) for p in neu_f]
    print(ascii(f"Über das Fertigteil, {was}: {tief_f:.3f} mm tief, {folge_f}"))
    pruefe(tief_f < 0.006, f"Über das Fertigteil, {was}: {tief_f:.3f} mm tief im Teil {folge_f}")
    pruefe(max(p.z for p in neu_f) < 10.0, f"Über das Fertigteil, {was}: hebt ganz ab {folge_f}")

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
