# Prüft „Zentrieren“ und „Senken“ aus dem Assistenten (W-006 S3g): FreeCADs Bohr-Operation mit
# einem NC-Anbohrer und einem Kegelsenker. Platte 100 × 60 × 10 mit einer Durchgangsbohrung
# Ø 6,6 bei (25, 30) und einer 90°-Senkung Ø 12,4 darüber, einer Bohrung Ø 8,5 bei (60, 30) und
# einer Sackbohrung Ø 10 × 5 bei (85, 30). Die Senkung wird erkannt (Ø, Winkel, Bohrung darunter),
# die Tiefen ((D − d) / 2 / tan(α/2)), beim Zentrieren zählt die Oberkante der Senkung; ein
# Senker mit anderem Winkel oder zu klein mit einem Satz; dann FreeCADs Operationen im Job: je
# Tiefe eine, G81 an den richtigen Stellen und Tiefen, „Zentrieren T5“, „Senken T6“. Dazu
# Ansenkungen für Zylinderschrauben M4 bis M8 (noch voll, schon offen), eine geräumte Kreistasche
# und eine höhere Wand neben Bohrung und Senkung: nirgends ins Fertigteil, nie in der Luft.
import math
import os
import pathlib
import sys
import tempfile

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import Part
from Path.Tool.camassets import user_asset_store

from camaddon import bahn as bn
from camaddon import bohren as bh
from camaddon import bohrung_bahn as bb
from camaddon import job_schnittwerte as js
from camaddon import materialstand as mst
from camaddon import senken as sk
from camaddon import sprache
from camaddon import uebergabe_werkzeuge as ue
from camaddon import werkzeuge as wz

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


V = FreeCAD.Vector
sprache.setze_sprache("de")
fraeser = wz.standardwerkzeug()
anbohrer = wz.Werkzeug(
    nummer=5,
    name="NC 10",
    art=wz.NC_ANBOHRER,
    durchmesser=10.0,
    schneiden=2,
    schneidenlaenge=20.0,
    spitzenwinkel=90.0,
    schneidstoff=wz.VHM,
)
anbohrer.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.ZENTRIEREN, vc=60.0, fz=0.05)]
senker = wz.Werkzeug(
    nummer=6,
    name="KS 20",
    art=wz.KEGELSENKER,
    durchmesser=20.0,
    schneiden=3,
    spitzenwinkel=90.0,
    spitzen_d=4.0,
    schneidstoff=wz.HSS,
)
senker.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.SENKEN, vc=20.0, fz=0.08)]

teil = Part.makeBox(100, 60, 10)
teil = teil.cut(Part.makeCylinder(3.3, 10, V(25, 30, 0)))
teil = teil.cut(Part.makeCone(3.3, 6.2, 2.9, V(25, 30, 7.1)))
teil = teil.cut(Part.makeCylinder(4.25, 10, V(60, 30, 0)))
teil = teil.cut(Part.makeCylinder(5, 5, V(85, 30, 5))).removeSplitter()

# --- Senkungen ------------------------------------------------------------------------------
liste = sk.senkungen(teil)
pruefe(len(liste) == 1, f"Senkungen: {liste}")
senkung = liste[0] if liste else None
bohrungen = {round(2 * b.radius, 2): b for b in bb.bohrungen(teil)}
pruefe(sorted(bohrungen) == [6.6, 8.5, 10.0], f"Bohrungen: {sorted(bohrungen)}")
if senkung is not None:
    pruefe(
        abs(senkung.durchmesser - 12.4) < 1e-6
        and abs(senkung.winkel - 90.0) < 1e-6
        and abs(senkung.z_oben - 10.0) < 1e-6
        and senkung.bohrung == bohrungen[6.6].name,
        f"Senkung: {senkung}",
    )
    pruefe(sk.ist_senkung(teil, senkung.name), "ist_senkung")
pruefe(not sk.ist_senkung(teil, bohrungen[8.5].name), "eine Bohrung ist keine Senkung")

# --- Tiefen -------------------------------------------------------------------------------------
pruefe(abs(sk.tiefe_fuer(12.4, 90.0) - 6.2) < 1e-9, "Tiefe spitz")
pruefe(abs(sk.tiefe_fuer(12.4, 90.0, 4.0) - 4.2) < 1e-9, "Tiefe mit Spitze Ø 4")
namen = [bohrungen[d].name for d in (6.6, 8.5)]
stellen = {round(2 * b.radius, 2): (k, z) for b, k, z in sk.zentrierstellen(teil, namen, 10.0, 90)}
# Unter der Senkung zählt ihre Oberkante (10), nicht die der Bohrung (7,1): oben Ø 7,0 → 3,5 tief.
pruefe(stellen.get(6.6) == (10.0, 6.5), f"Zentrieren Ø 6,6: {stellen.get(6.6)}")
k, z = stellen.get(8.5, (0, 0))
pruefe(abs(k - 10.0) < 1e-9 and abs(z - 5.55) < 1e-9, f"Zentrieren Ø 8,5: {(k, z)}")
# Größer als 0,9 × Ø des Anbohrers schneidet er oben nicht: Ø 10 mit einem Ø 6 – oben Ø 5,4.
k, z = sk.zentrierstellen(teil, [bohrungen[10.0].name], 6.0, 90)[0][1:]
pruefe(abs(k - 10.0) < 1e-9 and abs(z - (10.0 - 2.7)) < 1e-9, f"Anbohrer Ø 6: {(k, z)}")

# --- Welche Senkungen ein Senker kann -----------------------------------------------------------
if senkung is not None:
    pruefe(len(sk.passende_senkungen(teil, [senkung.name], 20.0, 90.0)) == 1, "passt")
    for d, winkel, satzteil in ((20.0, 60.0, "60°"), (10.0, 90.0, "Ø 10 ist kleiner")):
        try:
            sk.passende_senkungen(teil, [senkung.name], d, winkel)
        except ValueError as grund:
            pruefe(satzteil in str(grund), f"{d}/{winkel}: {grund}")
        else:
            pruefe(False, f"{d}/{winkel}: keine Fehlermeldung")
    # Ein Fasenfräser senkt wie ein Kegelsenker – seine Spitze muss in die Bohrung passen
    # (P-2026-10-24-20): Ø 0,5 ja, Ø 8 nicht (die Bohrung unter der Senkung hat Ø 6,6).
    pruefe(abs(senkung.unten - 6.6) < 1e-6, f"unten Ø {senkung.unten}")
    pruefe(len(sk.passende_senkungen(teil, [senkung.name], 16.0, 90.0, 0.5)) == 1, "Spitze Ø 0,5")
    try:
        sk.passende_senkungen(teil, [senkung.name], 20.0, 90.0, 8.0)
    except ValueError as grund:
        pruefe("Spitze" in str(grund), f"Spitze Ø 8: {grund}")
    else:
        pruefe(False, "Spitze Ø 8: keine Fehlermeldung")

# --- Bewegungen und Zeit --------------------------------------------------------------------
bahn = sk.planen([(25.0, 30.0, 10.0, 6.5), (60.0, 30.0, 10.0, 5.55)], 11.0, 16.0, 300.0)
pruefe(bahn.stellen == 2 and abs(bahn.tiefe - 4.45) < 1e-9 and bahn.zeit > 0, f"{bahn}")
weg = sum(
    abs(b.z - a.z) for a, b in zip(bahn.punkte, bahn.punkte[1:], strict=False) if not b.eilgang
)
pruefe(abs(weg - ((14.0 - 6.5) + (14.0 - 5.55))) < 1e-9, f"Weg im Vorschub {weg}")

# --- FreeCADs Operationen im Job ----------------------------------------------------------------
import Path.Main.Job as PathJob

user_asset_store.set_dir(pathlib.Path(tempfile.mkdtemp()))
ue.uebergeben(wz.Bibliothek([fraeser, anbohrer, senker]))
doc = FreeCAD.newDocument("Senken")
objekt = doc.addObject("Part::Feature", "Teil")
objekt.Shape = teil
doc.recompute()
job = PathJob.Create("Job", [objekt])
job.Stock.ExtZpos = 1.0
doc.recompute()
klon = job.Model.Group[0]
im_job = {round(2 * b.radius, 2): b.name for b in bb.bohrungen(klon.Shape)}
tc5 = js.controller_ohne_transaktion(doc, job, anbohrer, anbohrer.schnittwerte[wz.ALLE][0])
op = sk.zentrieren_anlegen(job, tc5, [im_job[6.6], im_job[8.5]])
doc.recompute()
# Je Tiefe eine Operation; die zweite heißt „… (2)“ – nicht „Zentrieren T001“, wie FreeCAD einen
# doppelten Namen sonst eindeutig macht.
zentrieren = [o for o in job.Operations.Group if o.Label.startswith("Zentrieren T5")]
namen_z = [o.Label for o in zentrieren]
pruefe(namen_z == ["Zentrieren T5", "Zentrieren T5 (2)"], f"Namen: {namen_z}")
pruefe(all(bh.ist_bohren(o) for o in zentrieren), "Zentrieren: nicht FreeCADs Bohren")
zyklen = sorted(
    (round(c.Parameters["X"], 3), round(c.Parameters["Z"], 3), c.Name)
    for o in zentrieren
    for c in o.Path.Commands
    if c.Name in ("G81", "G82", "G83")
)
pruefe(zyklen == [(25.0, 6.5, "G81"), (60.0, 5.55, "G81")], f"Zentrieren: {zyklen}")
senkung_im_job = sk.senkungen(klon.Shape)
tc6 = js.controller_ohne_transaktion(doc, job, senker, senker.schnittwerte[wz.ALLE][0])
op = sk.senken_anlegen(job, tc6, [s.name for s in senkung_im_job])
doc.recompute()
zyklen = [
    (round(c.Parameters["X"], 3), round(c.Parameters["Y"], 3), round(c.Parameters["Z"], 3))
    for c in op.Path.Commands
    if c.Name == "G81"
]
pruefe(op.Label == "Senken T6" and zyklen == [(25.0, 30.0, 5.8)], f"Senken: {op.Label} {zyklen}")
pruefe(js.operationsart(op) == "Drilling", f"Art: {js.operationsart(op)}")
print(ascii(f"Senken: {zyklen}"))


# --- Unter einer Ansenkung für eine Zylinderschraube ---------------------------------------------
# M4 bis M8 (Ansenkung Ø × Tiefe über der Durchgangsbohrung) und eine Kreistasche Ø 40 × 6 über
# Ø 8,5. Bis 0.464.2 zählte immer der Grund der Ansenkung, auch wenn sie noch voll war: Der
# Anbohrer Ø 16 stand 1 mm je Seite in der Wand der Ansenkung Ø 14, 14 mm tief im Vollen.
def eingriff(form, mitte, z_spitze, d, winkel=90.0, spitze=0.0):
    """mm³, die das Werkzeug mit Kegel und vollem Ø vom Teil wegnimmt."""
    hoch = (d - spitze) / 2 / math.tan(math.radians(winkel / 2))
    koerper = Part.makeCone(spitze / 2, d / 2, hoch, V(*mitte, z_spitze))
    koerper = koerper.fuse(Part.makeCylinder(d / 2, 60, V(*mitte, z_spitze + hoch)))
    return form.common(koerper).Volume


def grund(aufruf, *teile):
    """Der Satz der ValueError von `aufruf()` – mit allen `teile` darin."""
    try:
        ergebnis = aufruf()
    except ValueError as satz:
        pruefe(all(t in str(satz).replace(",", ".") for t in teile), f"Satz: {satz}")
    else:
        pruefe(False, f"kein Satz mit {teile}: {ergebnis}")


SCHRAUBEN = {"M4": (20, 4.5, 8, 4.4), "M5": (45, 5.5, 10, 5.4), "M6": (70, 6.6, 11, 6.4),
             "M8": (95, 9, 14, 8.5)}  # fmt: skip
platte = Part.makeBox(170, 50, 20)
for x, d, d_ansenkung, tiefe in SCHRAUBEN.values():
    platte = platte.cut(Part.makeCylinder(d / 2, 20, V(x, 25, 0)))
    platte = platte.cut(Part.makeCylinder(d_ansenkung / 2, tiefe, V(x, 25, 20 - tiefe)))
platte = platte.cut(Part.makeCylinder(4.25, 20, V(140, 25, 0)))
platte = platte.cut(Part.makeCylinder(20, 6, V(140, 25, 14))).removeSplitter()
objekt2 = doc.addObject("Part::Feature", "Platte")
objekt2.Shape = platte
doc.recompute()
job2 = PathJob.Create("Job2", [objekt2])
job2.Stock.ExtZpos = 1.0
doc.recompute()
form2 = job2.Model.Group[0].Shape
je_ort = {
    (round(b.mitte[0]), round(2 * b.radius, 2)): b
    for b in bb.bohrungen(form2)
}  # fmt: skip
durch = {m: je_ort[(x, d)] for m, (x, d, _da, _t) in SCHRAUBEN.items()}
ansenkung = {m: je_ort[(x, da)] for m, (x, _d, da, _t) in SCHRAUBEN.items()}
tasche, in_tasche = je_ort[(140, 40.0)], je_ort[(140, 8.5)]
voll = mst.fuer(job2)
# Alles noch zu: an der Oberkante (20), nur die kleine Fase, nirgends in der Wand.
for m, b in durch.items():
    for d in (10.0, 12.0, 16.0):
        _b, kante, spitze_z = sk.zentrierstellen(form2, [b.name], d, 90.0, voll)[0]
        oben = min(2 * b.radius + 0.4, 0.9 * d)
        pruefe(kante == 20.0 and abs(spitze_z - (20 - oben / 2)) < 1e-9, f"{m} Ø {d}: {kante}")
        weg = eingriff(form2, b.mitte, spitze_z, d)
        pruefe(weg < 0.01, f"{m} mit Ø {d}: {weg:.2f} mm³ vom Fertigteil weg")
# Bohrung und Ansenkung zusammen gewählt: einmal zentriert, nach der engen Bohrung.
beide = sk.zentrierstellen(form2, [durch["M8"].name, ansenkung["M8"].name], 10.0, 90.0, voll)
pruefe([b.name for b, _k, _z in beide] == [durch["M8"].name], f"je Achse einmal: {beide}")
# Ohne Materialstand: Nur was „Bohrung fräsen“ danach öffnet, ist noch zu.
k = sk.zentrierstellen(form2, [durch["M8"].name], 10.0, 90.0, None, [ansenkung["M8"].name])[0][1]
pruefe(k == 20.0, f"ohne Stand, danach gefräst: {k}")
k = sk.zentrierstellen(form2, [durch["M8"].name], 10.0, 90.0)[0][1]
pruefe(abs(k - 11.5) < 1e-6, f"ohne Stand, schon offen: {k}")


# Schon offen: am Grund – und nur, was hineinpasst.
def offen(stand, b):
    """Der Stand, nachdem ein Fräser die Bohrung `b` bis auf ihren Grund geräumt hat."""
    x, y = b.mitte
    hin = [bn.Punkt(True, x, y, 30.0), bn.Punkt(False, x, y, b.z_unten, True)]
    return mst.mit_bahn(stand, "Räumen", [*hin, bn.Punkt(True, x, y, 30.0)], b.radius)


stand8 = offen(voll, ansenkung["M8"])
_b, kante, spitze_z = sk.zentrierstellen(form2, [durch["M8"].name], 10.0, 90.0, stand8)[0]
pruefe(abs(kante - 11.5) < 1e-6 and abs(spitze_z - 7.0) < 1e-6, f"offen: {kante}, {spitze_z}")
grund(
    lambda: sk.zentrierstellen(form2, [durch["M8"].name], 16.0, 90.0, stand8), "Ø 16", "Ø 13.8"
)  # fmt: skip
sk.zentrierstellen(form2, [durch["M8"].name], 13.8, 90.0, stand8)
grund(
    lambda: sk.zentrierstellen(form2, [durch["M4"].name], 10.0, 90.0, offen(voll, ansenkung["M4"])),
    "Ø 10", "Ø 7.8",
)  # fmt: skip
# Die große Kreistasche: voll an ihrer Oberkante, geräumt an ihrem Grund, nicht in der Luft.
for stand, soll in ((voll, 20.0), (offen(voll, tasche), 14.0)):
    k = sk.zentrierstellen(form2, [in_tasche.name], 16.0, 90.0, stand)[0][1]
    pruefe(abs(k - soll) < 1e-6, f"Kreistasche: Kante {k} statt {soll}")
# Die Operation im Job rechnet mit dem, was dort noch steht – hier dem vollen Rohteil.
anbohrer16 = wz.Werkzeug.aus_dict(dict(anbohrer.als_dict(), nummer=7, name="NC 16", durchmesser=16))
ue.uebergeben(wz.Bibliothek([fraeser, anbohrer, senker, anbohrer16]))
tc16 = js.controller_ohne_transaktion(doc, job2, anbohrer16, anbohrer16.schnittwerte[wz.ALLE][0])
sk.zentrieren_anlegen(job2, tc16, [b.name for b in durch.values()])
doc.recompute()
weg = {
    round(c.Parameters["X"]): eingriff(
        form2, (c.Parameters["X"], c.Parameters["Y"]), c.Parameters["Z"], 16.0
    )
    for o in job2.Operations.Group
    for c in o.Path.Commands
    if c.Name == "G81"
}
pruefe(len(weg) == 4 and max(weg.values()) < 0.01, f"Operation Ø 16, mm³ vom Teil weg: {weg}")


# --- Verrundete oder in zwei Hälften gefaste Kante ------------------------------------------------
# Bohrung Ø 9 mit R 1, mit Fase 1 aus zwei Halbschalen (so steht sie in vielen STEP-Dateien) und mit
# Fase 1 aus einem Stück. Beim Zentrieren ist alles noch voll: Es zählt die Oberkante. Bis dahin galt
# die Rundung als Wand („höchstens Ø 8,8“), und der Satz hielt den ganzen Block an.
def rand(profil, stuecke):
    """Platte 40 × 40 × 20 mit Bohrung Ø 9, deren Kante `profil` (Edge von r 4,5 / z 19 bis
    r 5,5 / z 20) hat, gedreht in `stuecke` Stücken."""
    zu = Part.makePolygon([profil.lastVertex().Point, V(20, 20, 20), V(20, 20, 0), V(24.5, 20, 0),
                           profil.firstVertex().Point])  # fmt: skip
    flaeche = Part.Face(Part.Wire([profil, *zu.Edges]))
    bogen = 360 / stuecke
    kerne = [flaeche.revolve(V(20, 20, 0), V(0, 0, 1), bogen) for _ in range(stuecke)]
    for i, kern_ in enumerate(kerne):
        kern_.rotate(V(20, 20, 0), V(0, 0, 1), i * bogen)
    form = Part.makeBox(40, 40, 20)
    for kern_ in kerne:
        form = form.cut(kern_)
    return form


gerade = Part.makeLine(V(24.5, 20, 19), V(25.5, 20, 20))
s45 = math.sqrt(0.5)
rund = Part.Arc(V(24.5, 20, 19), V(25.5 - s45, 20, 19 + s45), V(25.5, 20, 20)).toShape()
RAENDER = {
    "R 1": (rund, 1, 1), "R 1 in zwei Hälften": (rund, 2, 2),
    "Fase 1 in zwei Hälften": (gerade, 2, 2), "Fase 1": (gerade, 1, 1),
}  # fmt: skip
for nummer, (was, (profil, stuecke, anzahl)) in enumerate(RAENDER.items()):
    objekt3 = doc.addObject("Part::Feature", f"Rand{nummer}")
    objekt3.Shape = rand(profil, stuecke)
    doc.recompute()
    job3 = PathJob.Create(f"JobRand{nummer}", [objekt3])
    job3.Stock.ExtZpos = 1.0
    doc.recompute()
    form3 = job3.Model.Group[0].Shape
    schraege = [f for f in form3.Faces if isinstance(f.Surface, (Part.Cone, Part.Toroid))]
    pruefe(len(schraege) == anzahl, f"{was}: {len(schraege)} Flächen statt {anzahl}")
    loch3 = [b.name for b in bb.bohrungen(form3)]
    pruefe(len(loch3) == 1, f"{was}: Bohrungen {loch3}")
    stand3 = mst.fuer(job3)
    for stand in (stand3, None):
        for d in (10.0, 16.0):
            for winkel in (90.0, 120.0, 142.0):
                try:
                    b, kante, spitze_z = sk.zentrierstellen(form3, loch3, d, winkel, stand)[0]
                except ValueError as satz:
                    pruefe(False, f"{was}, Ø {d}, {winkel}°: {satz}")
                    continue
                pruefe(abs(kante - 20.0) < 1e-6, f"{was}, Ø {d}, {winkel}°: Kante {kante}")
                weg = eingriff(form3, b.mitte, spitze_z, d, winkel)
                pruefe(weg < 0.01, f"{was}, Ø {d}, {winkel}°: {weg:.2f} mm³ vom Fertigteil weg")
    # Schon halb weggeräumt: ab dort, wo noch Material steht.
    if profil is gerade:
        x, y = bb.bohrungen(form3)[0].mitte
        hin = [bn.Punkt(True, x, y, 30.0), bn.Punkt(False, x, y, 19.5, True)]
        flach = mst.mit_bahn(stand3, "Räumen", [*hin, bn.Punkt(True, x, y, 30.0)], 10.0)
        kante = sk.zentrierstellen(form3, loch3, 10.0, 90.0, flach)[0][1]
        pruefe(abs(kante - 19.5) < 1e-6, f"{was}, bis 19,5 geräumt: Kante {kante}")
# Ein Trichter Ø 9 bis Ø 60 ist keine Senkung: noch voll an seiner Oberkante, ohne Materialstand
# (dann ist er eher schon gefräst) an der Bohrung.
schale = Part.makeBox(80, 80, 40).cut(Part.makeCylinder(4.5, 40, V(40, 40, 0)))
objekt4 = doc.addObject("Part::Feature", "Trichter")
objekt4.Shape = schale.cut(Part.makeCone(4.5, 30, 25.5, V(40, 40, 14.5)))
doc.recompute()
job4 = PathJob.Create("JobTrichter", [objekt4])
form4 = job4.Model.Group[0].Shape
for stand, soll in ((mst.fuer(job4), 40.0), (None, 14.5)):
    kante = sk.zentrierstellen(form4, [], 10.0, 90.0, stand)[0][1]
    pruefe(abs(kante - soll) < 1e-6, f"Trichter: Kante {kante} statt {soll}")
# Kugel- und Kegelspitzen (entartete Kanten) daneben stören nicht.
spitzen = Part.makeBox(60, 40, 20).cut(Part.makeSphere(8, V(15, 20, 20)))
spitzen = spitzen.cut(Part.makeCone(0, 5, 5, V(45, 20, 15))).cut(
    Part.makeCylinder(3, 20, V(30, 8, 0))
)
kante = sk.zentrierstellen(spitzen, [], 10.0, 90.0)[0][1]
pruefe(kante == 20.0, f"neben Spitzen: Kante {kante}")

# --- Neben einer höheren Wand --------------------------------------------------------------------
# Senkung Ø 12,4 über Ø 6,6, 8 mm daneben eine 10 mm höhere Wand: Senker Ø 20 schnitte 2 mm hinein.
stufe = Part.makeBox(60, 40, 10).fuse(Part.makeBox(22, 40, 20, V(38, 0, 0)))
stufe = stufe.cut(Part.makeCylinder(3.3, 10, V(30, 20, 0)))
stufe = stufe.cut(Part.makeCone(3.3, 6.2, 2.9, V(30, 20, 7.1))).removeSplitter()
an_wand = sk.senkungen(stufe)
pruefe(len(an_wand) == 1, f"Senkung an der Stufe: {an_wand}")
namen_s = [s.name for s in an_wand]
grund(lambda: sk.passende_senkungen(stufe, namen_s, 20.0, 90.0, 4.0), "Ø 20", "Ø 16 ")
pruefe(len(sk.passende_senkungen(stufe, namen_s, 16.0, 90.0, 4.0)) == 1, "Senker Ø 16 daneben")
pruefe(len(sk.passende_senkungen(stufe, namen_s, 12.4, 90.0, 4.0)) == 1, "Senker Ø 12,4 daneben")
# Auf einer Schräge (30°) zentriert er wie bisher; ein Sackloch von unten erreicht er nicht.
keil = Part.makeBox(60, 40, 40).cut(
    Part.makeBox(100, 60, 60, V(0, -10, 0), V(0, 0, 1)).rotated(V(0, 0, 0), V(0, 1, 0), -30)
    .translated(V(0, 0, 5))
)  # fmt: skip
keil = keil.cut(Part.makeCylinder(3, 60, V(25, 20, 0))).removeSplitter()
schraeg = [b.name for b in bb.bohrungen(keil)]
pruefe(len(schraeg) == 1, f"Bohrung in der Schräge: {schraeg}")
pruefe(len(sk.zentrierstellen(keil, schraeg, 10.0, 90.0)) == 1, "auf der Schräge")
von_unten = Part.makeBox(40, 40, 20).cut(Part.makeCylinder(3, 12, V(20, 20, 0)))
unten = [b.name for b in bb.bohrungen(von_unten)]
if unten:
    grund(lambda: sk.zentrierstellen(von_unten, unten, 10.0, 90.0), "von oben")

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
