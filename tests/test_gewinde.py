# Prüft „Gewinde bohren“ aus dem Assistenten (W-006 S3g): FreeCADs Gewinde-Operation (Tapping) mit
# einem Gewindebohrer M10 × 1,5 aus der Werkzeugverwaltung. Block 100 × 60 × 20 mit einem
# durchgehenden Kernloch Ø 8,5 bei (25, 30), einem Kernloch Ø 8,5 15 tief bei (60, 30) und einer
# Bohrung Ø 6 bei (85, 30). Das Kernloch (6H; alle Regelgewinde M2 bis M30 und die üblichen
# Feingewinde im Loch, das man dafür bohrt; Gewindeformer im größeren), welche Bohrungen passen (Ø 6
# nicht, mit einem Satz), die Tiefe (durchgehend 2 Steigungen hinaus, die Sackbohrung eine
# Steigung über dem Grund), die Bewegungen und ihre Zeit (hinein und heraus mit Steigung ·
# Drehzahl); dann FreeCADs Operation im Job: je Tiefe eine (FreeCAD fährt alle Löcher einer
# Operation bis zu ihrer einen Endtiefe), G84 an den Kernlöchern, R über dem Rohteil,
# „Gewinde M10x1.5 T4“ (nur ASCII: der Name steht als Kommentar im Programm), Art „Tapping“.
import os
import pathlib
import sys
import tempfile

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import Part
from Path.Tool.camassets import user_asset_store

from camaddon import bohrung_bahn as bb
from camaddon import gewinde as gw
from camaddon import job_schnittwerte as js
from camaddon import restmaterial as rm
from camaddon import sprache
from camaddon import uebergabe_werkzeuge as ue
from camaddon import werkzeuge as wz
from camaddon import werkzeugwahl as ww

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


V = FreeCAD.Vector
sprache.setze_sprache("de")
fraeser = wz.standardwerkzeug()
m10 = wz.Werkzeug(
    nummer=4,
    name="M10",
    art=wz.GEWINDEBOHRER_RECHTS,
    durchmesser=10.0,
    steigung=1.5,
    schneiden=3,
    schneidenlaenge=20.0,
    schneidstoff=wz.HSS,
)
m10.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.GEWINDEBOHREN, vc=8.0)]

teil = Part.makeBox(100, 60, 20)
teil = teil.cut(Part.makeCylinder(4.25, 20, V(25, 30, 0)))  # durchgehend Ø 8,5
teil = teil.cut(Part.makeCylinder(4.25, 15, V(60, 30, 5)))  # Ø 8,5, Grund 5
teil = teil.cut(Part.makeCylinder(3, 20, V(85, 30, 0))).removeSplitter()  # Ø 6
alle = bb.bohrungen(teil)
kern = [b.name for b in alle if abs(b.radius - 4.25) < 1e-6]
klein = [b.name for b in alle if abs(b.radius - 3.0) < 1e-6]
pruefe((len(kern), len(klein)) == (2, 1), f"Bohrungen: {kern}, {klein}")

# --- Kernloch, passende Bohrungen, Tiefe --------------------------------------------------------
pruefe(abs(gw.kernloch(10.0, 1.5) - 8.5) < 1e-9, "Kernloch M10")
pruefe(gw.gewinde_name(10.0, 1.5) == "M10x1.5", f"Name: {gw.gewinde_name(10.0, 1.5)}")
liste = gw.passende(teil, kern, m10)
pruefe(len(liste) == 2, f"passend: {len(liste)}")
try:
    gw.passende(teil, klein, m10)
except ValueError as grund:
    satz = str(grund).replace(",", ".")  # „Ø 8,5“ mit dem gewählten Dezimalzeichen
    pruefe("Kernloch Ø 8.38 bis 8.68 " in satz and "hat Ø 6." in satz, f"Ø 6: {grund}")
else:
    pruefe(False, "Ø 6: keine Fehlermeldung")
tiefen = sorted(round(gw.tiefe_fuer(b, 1.5), 6) for b in liste)
pruefe(tiefen == [-3.0, 6.5], f"Tiefen: {tiefen}")


# Jedes Gewinde in dem Kernloch, das man dafür bohrt (DIN 336). Bis 0.464.2 galt Gewinde-Ø −
# Steigung auf 0,02 mm: M8 in Ø 6,8 und M12 in Ø 10,2 gingen nicht.
def bohrer(d, p, art=wz.GEWINDEBOHRER_RECHTS):
    return wz.Werkzeug(nummer=9, art=art, durchmesser=d, steigung=p)


REGEL = {
    (2, 0.4): 1.6, (2.5, 0.45): 2.05, (3, 0.5): 2.5, (3.5, 0.6): 2.9, (4, 0.7): 3.3,
    (5, 0.8): 4.2, (6, 1): 5.0, (7, 1): 6.0, (8, 1.25): 6.8, (10, 1.5): 8.5, (12, 1.75): 10.2,
    (14, 2): 12.0, (16, 2): 14.0, (18, 2.5): 15.5, (20, 2.5): 17.5, (22, 2.5): 19.5,
    (24, 3): 21.0, (27, 3): 24.0, (30, 3.5): 26.5,
}  # fmt: skip
FEIN = {
    (8, 1): 7.0, (10, 0.75): 9.2, (10, 1): 9.0, (10, 1.25): 8.8, (12, 1): 11.0, (12, 1.25): 10.8,
    (12, 1.5): 10.5, (14, 1): 13.0, (14, 1.5): 12.5, (16, 1): 15.0, (16, 1.5): 14.5,
    (18, 1.5): 16.5, (20, 1.5): 18.5, (22, 1.5): 20.5, (24, 1.5): 22.5, (24, 2): 22.0,
    (27, 2): 25.0, (30, 1.5): 28.5, (30, 2): 28.0,
}  # fmt: skip
for (d, p), loch in {**REGEL, **FEIN}.items():
    pruefe(gw.kernloch_passt(bohrer(d, p), loch), f"M{d} x {p} in Ø {loch} abgelehnt")
    pruefe(gw.kernloch_passt(bohrer(d, p), d - p), f"M{d} x {p} in Ø {d - p} abgelehnt")
    # Das Kernloch des groben Gewindes nimmt immer auch noch das grobe zuerst.
    andere = [bohrer(*g) for g in {**FEIN, **REGEL} if gw.kernloch_passt(bohrer(*g), loch)]
    erster = min(andere, key=lambda w, loch=loch: gw.rang(w, loch))
    if (d, p) in REGEL:
        pruefe((erster.durchmesser, erster.steigung) == (d, p), f"Ø {loch}: zuerst {erster}")
for d, p, loch in ((8, 1.25, 7.0), (8, 1.25, 6.5), (10, 1.5, 8.0), (12, 1.75, 10.5)):
    pruefe(not gw.kernloch_passt(bohrer(d, p), loch), f"M{d} x {p} in Ø {loch} angenommen")
# Zoll steht nicht in der Tabelle: weiter Gewinde-Ø − Steigung auf 0,02 (1/4-20 UNC → Ø 5,08).
unc = bohrer(6.35, 1.27)
pruefe(gw.kernloch_passt(unc, 5.09) and not gw.kernloch_passt(unc, 5.13), "1/4-20 UNC")
# Der Katalog: das Regelgewinde zuerst, M16 × 2 vor M15 × 1 bei Ø 14.
katalog = [bohrer(15, 1), bohrer(16, 2), bohrer(8, 1), bohrer(7.94, 1.1545), bohrer(8, 1.25),
           bohrer(11.112, 0.9071), bohrer(12, 1.75)]  # fmt: skip
for loch, soll in ((6.8, (8, 1.25)), (10.2, (12, 1.75)), (14.0, (16, 2))):
    gefunden = [(w.durchmesser, w.steigung) for w in ww.gewindebohrer_im_katalog(loch, katalog)]
    pruefe(gefunden[:1] == [soll], f"Katalog Ø {loch}: {gefunden}")


# --- Gewindeformer ------------------------------------------------------------------------------
# Sie drücken das Gewinde hinein und brauchen ein größeres Loch. Bis 0.464.2 galt für sie das
# Kernloch zum Schneiden: M8 zum Formen in Ø 6,75.
def former(d, p, art=wz.GEWINDEBOHRER_RECHTS):
    return wz.Werkzeug(name=f"Gewindeformer M{d}", art=art, durchmesser=d, steigung=p)


FORMEN = {
    (3, 0.5): 2.8, (4, 0.7): 3.7, (5, 0.8): 4.65, (6, 1): 5.55, (8, 1.25): 7.4, (8, 1): 7.5,
    (10, 1.5): 9.3, (10, 1): 9.5, (12, 1.75): 11.2, (12, 1.5): 11.3, (12, 1.25): 11.4,
}  # fmt: skip
for (d, p), loch in FORMEN.items():
    for art in (wz.GEWINDEBOHRER_RECHTS, wz.GEWINDEBOHRER_LINKS):
        pruefe(gw.kernloch_passt(former(d, p, art), loch), f"M{d} x {p} in Ø {loch} nicht formen")
        pruefe(not gw.kernloch_passt(bohrer(d, p, art), loch), f"M{d} x {p} in Ø {loch} schneiden")
        zum_schneiden = {**REGEL, **FEIN}[(d, p)]
        pruefe(not gw.kernloch_passt(former(d, p, art), zum_schneiden), f"M{d}: {zum_schneiden}")
# Der Katalog trennt beide: Ø 7,4 nur der Former, Ø 6,8 nur der Bohrer.
katalog = [former(8, 1.25), bohrer(8, 1.25), former(10, 1.5), bohrer(10, 1.5)]
for loch, soll in (
    (7.4, [(8, True)]),
    (6.8, [(8, False)]),
    (9.3, [(10, True)]),
    (8.5, [(10, False)]),
):
    gefunden = [(w.durchmesser, w.formt) for w in ww.gewindebohrer_im_katalog(loch, katalog)]
    pruefe(gefunden == soll, f"Katalog Ø {loch}: {gefunden}")
# Passen ein Bohrer und ein Former: Ø 13 und Ø 19 bohrt man für das Feingewinde zum Schneiden, Ø 9,3
# und Ø 18,85 zum Formen des Regelgewindes.
for loch, soll in (
    (13.0, (14, 1, False)),
    (19.0, (20, 1, False)),
    (9.3, (10, 1.5, True)),
    (18.85, (20, 2.5, True)),
):
    katalog = [former(*g) for g in {**REGEL, **FEIN}]
    katalog += [bohrer(*g) for g in {**REGEL, **FEIN, (20, 1): 19.0}]
    erster = ww.gewindebohrer_im_katalog(loch, katalog)[0]
    gefunden = (erster.durchmesser, erster.steigung, erster.formt)
    pruefe(gefunden == soll, f"Ø {loch}: zuerst {gefunden}")
try:
    gw.passende(teil, kern, former(10, 1.5))
except ValueError as grund:
    satz = str(grund).replace(",", ".")
    pruefe("Ø 9.25 bis 9.4 " in satz and "Hersteller" in satz and "Ø 8.5" in satz, satz)
else:
    pruefe(False, "M10 zum Formen in Ø 8,5: keine Fehlermeldung")

# --- Bewegungen und Zeit --------------------------------------------------------------------
n, vf, _s = js.werte(m10, m10.schnittwerte[wz.ALLE][0])
pruefe(abs(vf - n * 1.5) < 1e-6, f"Vorschub {vf} statt {n * 1.5}")
bahn = gw.planen(liste, 1.5, n, 21.0, 26.0)
pruefe(
    bahn.gewinde == 2 and abs(bahn.z_min + 3.0) < 1e-9 and bahn.zeit > 0,
    f"{bahn.gewinde} Gewinde, z_min {bahn.z_min}, {bahn.zeit} min",
)
weg = sum(
    abs(b.z - a.z) for a, b in zip(bahn.punkte, bahn.punkte[1:], strict=False) if not b.eilgang
)
pruefe(abs(weg - 2 * ((24.0 + 3.0) + (24.0 - 6.5))) < 1e-6, f"Weg im Vorschub {weg}")
pruefe(bahn.zeit > weg / vf, f"Zeit {bahn.zeit} unter {weg / vf}")
print(f"Gewinde M10: {bahn.zeit:.2f} min, n {n:.0f}, vf {vf:.0f}")

# --- FreeCADs Operation im Job ------------------------------------------------------------------
import Path.Main.Job as PathJob

user_asset_store.set_dir(pathlib.Path(tempfile.mkdtemp()))
dickere = [wz.Werkzeug.aus_dict(dict(m10.als_dict(), kennung=f"m{d}", nummer=d, name=f"M{d}",
                                     durchmesser=d, steigung=p))
           for d, p in ((8, 1.25), (12, 1.75), (24, 3), (30, 3.5))]  # fmt: skip
ue.uebergeben(wz.Bibliothek([fraeser, m10, *dickere]))
doc = FreeCAD.newDocument("Gewinde")
objekt = doc.addObject("Part::Feature", "Teil")
objekt.Shape = teil
doc.recompute()
job = PathJob.Create("Job", [objekt])
job.Stock.ExtZpos = 1.0
doc.recompute()
klon = job.Model.Group[0]
namen = [b.name for b in bb.bohrungen(klon.Shape) if abs(b.radius - 4.25) < 1e-6]
tc = js.controller_ohne_transaktion(doc, job, m10, m10.schnittwerte[wz.ALLE][0])
doc.recompute()
pruefe(abs(float(tc.Tool.Pitch) - 1.5) < 1e-9, f"Pitch {getattr(tc.Tool, 'Pitch', None)}")
op = gw.lege_an(job, tc, namen)
doc.recompute()
pruefe(op.Label == "Gewinde M10x1.5 T4" and op in job.Operations.Group, f"{op.Label}")
pruefe(gw.ist_gewinde(op) and js.operationsart(op) == "Tapping", f"Art {js.operationsart(op)}")
# FreeCAD fährt alle Löcher einer Operation bis zu ihrer einen Endtiefe – darum je Tiefe eine
# Operation: die Sackbohrung bis 6,5 (eine Steigung über dem Grund), die durchgehende bis −3.
gewinde_ops = [o for o in job.Operations.Group if gw.ist_gewinde(o)]
zyklen = [c for o in gewinde_ops for c in o.Path.Commands if c.Name in ("G84", "G74")]
pruefe(
    [o.Label for o in gewinde_ops] == ["Gewinde M10x1.5 T4", "Gewinde M10x1.5 T4 (2)"],
    f"Operationen: {[o.Label for o in gewinde_ops]}",
)
tiefe_je_ort = sorted((round(c.Parameters["X"], 3), round(c.Parameters["Z"], 6)) for c in zyklen)
pruefe(tiefe_je_ort == [(25.0, -3.0), (60.0, 6.5)], f"Tiefen je Ort {tiefe_je_ort}")
pruefe(
    len(zyklen) == 2 and all(c.Name == "G84" for c in zyklen),
    f"Zyklen: {[c.Name for c in zyklen]}",
)
pruefe(all(abs(c.Parameters["R"] - 24.0) < 1e-6 for c in zyklen), "R über dem Rohteil")
orte = sorted((round(c.Parameters["X"], 3), round(c.Parameters["Y"], 3)) for c in zyklen)
pruefe(orte == [(25.0, 30.0), (60.0, 30.0)], f"Orte {orte}")
print(ascii(f"Operation: {[c.Name for c in op.Path.Commands]}"))

# Das Prüffenster rechnet den Gewindebohrer nicht dicker als das Loch, in das er darf – mit Ø −
# Steigung wäre M12 (10,25) im üblichen Kernloch Ø 10,2 „im Teil“.
for w in dickere:
    r = rm._fraeser(js.controller_ohne_transaktion(doc, job, w, w.schnittwerte[wz.ALLE][0]))
    loch = REGEL[(w.durchmesser, w.steigung)]
    pruefe(isinstance(r, float) and 0.4 * loch < r <= loch / 2, f"Prüffenster {w.name}: r {r}")

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
