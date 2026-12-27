# Prüft 3+2 (W-014 F1, Spezifikation Strategien 15): die Ebene einer schrägen Fläche, die
# Rundachsen dafür – aus der Kette der drei 5-Achs-Beispielmaschinen und ohne Maschine –, die
# Punkte ins Programm ohne Schwenkzyklus (die Spitze steht am gedrehten Werkstück, wo sie soll)
# und die Winkel für CYCLE800. F2: die Ebene als Job – das Modell mit der Schräge oben, das Rohteil
# des Grundjobs mit gedreht, und das Räumen fräst die Schräge wie jede Fläche nach oben.
import dataclasses
import math
import os
import re
import sys

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import numpy as np
import Part
import Path

from camaddon import beispielmaschine, sprache
from camaddon import reichweite as rw
from camaddon import schwenken as sw
from camaddon.kinematik import Kinematik

V = FreeCAD.Vector
fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


def nahe(a, b, genau=1e-6):
    return abs(a - b) <= genau


def nahe_v(a, b, genau=1e-6):
    return all(abs(x - y) <= genau for x, y in zip(a, b, strict=True))


sprache.setze_sprache("de")

# --- Das Teil: ein Block 100 × 60 × 40 mit einer Schräge vorn oben, 30° gegen die Waagerechte --
NEIGUNG = 30.0
t = math.tan(math.radians(NEIGUNG))
keil = Part.Face(
    Part.makePolygon(
        [V(-1, -1, 25 - t), V(-1, 27, 25 + 27 * t), V(-1, 27, 60), V(-1, -1, 60), V(-1, -1, 25 - t)]
    )
).extrude(V(102, 0, 0))
teil = Part.makeBox(100, 60, 40).cut(keil).removeSplitter()
schraege = next(
    f"Face{i + 1}"
    for i, f in enumerate(teil.Faces)
    if sw.aussennormale(f) is not None and nahe(sw.aussennormale(f).y, -math.sin(math.radians(30)))
)
n_soll = V(0, -math.sin(math.radians(NEIGUNG)), math.cos(math.radians(NEIGUNG)))

# --- Die Ebene -------------------------------------------------------------------------------
e = sw.ebene_aus_flaeche(teil, schraege)
n = sw.normale_der(e)
pruefe(nahe_v(n, n_soll), f"Normale {n}")
x = e.Rotation.multVec(V(1, 0, 0))
pruefe(nahe_v(x, (1, 0, 0)), f"X der Ebene {x}")
flaeche = teil.getElement(schraege)
pruefe(abs((e.Base - flaeche.Vertexes[0].Point).dot(n)) < 1e-9, "Ursprung nicht auf der Ebene")
pruefe(nahe(sw.schwenkwinkel(e), NEIGUNG), f"Schwenkwinkel {sw.schwenkwinkel(e)}")
# Das Teil in der Ebene: die Schräge zeigt nach oben, ihre Punkte liegen auf z 0.
lokal = flaeche.copy()
lokal.Placement = e.inverse().multiply(lokal.Placement)
pruefe(nahe(lokal.BoundBox.ZMin, 0.0) and nahe(lokal.BoundBox.ZMax, 0.0), f"lokal {lokal.BoundBox}")
pruefe(nahe_v(sw.aussennormale(lokal), (0, 0, 1)), "lokal nicht nach oben")
try:
    sw.ebene_aus_flaeche(Part.makeSphere(5), "Face1")
except ValueError as grund:
    pruefe("eben" in str(grund), f"Kugel: {grund}")
else:
    pruefe(False, "Kugel als Ebene")
# Die Wand einer Bohrung: die Achse zum offenen Ende. Schräg (30° gegen Z) in einen Block
# 60 × 40 × 30, 15 tief mit Bohrspitze; senkrecht durch; von unten, sacklochtief.


def wand(form):
    return next(
        f"Face{i + 1}" for i, f in enumerate(form.Faces) if isinstance(f.Surface, Part.Cylinder)
    )


achse = V(math.sin(math.radians(30.0)), 0, math.cos(math.radians(30.0)))
eintritt = V(30, 20, 30)
grund = eintritt - achse * 15.0
bohrung = Part.makeCylinder(3, 35, grund, achse).fuse(
    Part.makeCone(3, 0, 3 / math.tan(math.radians(59.0)), grund, achse * -1)
)
schraeg = Part.makeBox(60, 40, 30).cut(bohrung)
lage = sw.ebene_aus_flaeche(schraeg, wand(schraeg))
pruefe(nahe_v(sw.normale_der(lage), achse, 1e-9), f"schräge Bohrung: {sw.normale_der(lage)}")
pruefe(nahe(sw.schwenkwinkel(lage), 30.0, 1e-6), f"schräge Bohrung: {sw.schwenkwinkel(lage)}°")
pruefe(
    abs((lage.Base - eintritt).dot(achse)) < 3.0 * math.tan(math.radians(30.0)) + 1e-6,
    f"schräge Bohrung: Ebene nicht am Eintritt ({lage.Base})",
)
durch = Part.makeBox(40, 40, 20).cut(Part.makeCylinder(4, 30, V(20, 20, -5)))
lage = sw.ebene_aus_flaeche(durch, wand(durch))
pruefe(nahe_v(sw.normale_der(lage), (0, 0, 1)), f"Durchgangsbohrung: {sw.normale_der(lage)}")
unten = Part.makeBox(40, 40, 20).cut(Part.makeCylinder(4, 15, V(20, 20, -5)))
lage = sw.ebene_aus_flaeche(unten, wand(unten))
pruefe(
    nahe_v(sw.normale_der(lage), (0, 0, -1)) and nahe(lage.Base.z, 0.0),
    f"Bohrung von unten: {sw.normale_der(lage)}, {lage.Base}",
)
# Ebene parallel zu X: X des Grundjobs steht senkrecht – dann Y.
seite = sw.ebene(V(1, 0, 0), V(100, 0, 0))
pruefe(nahe_v(seite.Rotation.multVec(V(1, 0, 0)), (0, 1, 0)), "Seite: X der Ebene nicht Y")
pruefe(nahe_v(seite.Base, (100, 0, 0)), f"Seite: Ursprung {seite.Base}")

# --- Fanuc G68.2: Eulerwinkel Z, X', Z'' – Rz(α)·Rx(β)·Rz(γ) gibt die Drehung zurück, auch
# schief, kopfüber und waagerecht (β 0: α allein).
for drehung in (
    FreeCAD.Rotation(35.0, -20.0, 70.0),
    FreeCAD.Rotation(-120.0, 10.0, 170.0),
    FreeCAD.Rotation(V(0, 0, 1), 25.0),
    FreeCAD.Rotation(V(1, 0, 0), 180.0),
):
    _p, (al, be, ga) = sw.euler_zxz(FreeCAD.Placement(V(1, 2, 3), drehung))
    zurueck = (
        FreeCAD.Rotation(V(0, 0, 1), al)
        .multiply(FreeCAD.Rotation(V(1, 0, 0), be))
        .multiply(FreeCAD.Rotation(V(0, 0, 1), ga))
    )
    pruefe(
        all(
            (zurueck.multVec(a) - drehung.multVec(a)).Length < 1e-6
            for a in (V(1, 0, 0), V(0, 1, 0))
        ),
        f"Euler ZXZ {drehung.toEuler()} → {(al, be, ga)}",
    )

# --- CYCLE800: achsweise Z, Y, X -------------------------------------------------------------
punkt, winkel = sw.zyklus_winkel(e)
pruefe(nahe_v(winkel, (0.0, 0.0, NEIGUNG), 1e-6), f"CYCLE800-Winkel {winkel}")
schief = sw.ebene(V(1, 1, 1), V(0, 0, 0))
punkt, (a_z, b_y, c_x) = sw.zyklus_winkel(schief)
nachgebaut = (
    FreeCAD.Rotation(V(0, 0, 1), a_z)
    .multiply(FreeCAD.Rotation(V(0, 1, 0), b_y))
    .multiply(FreeCAD.Rotation(V(1, 0, 0), c_x))
)
pruefe(nachgebaut.isSame(schief.Rotation, 1e-9), f"ZYX nachgebaut: {a_z}, {b_y}, {c_x}")

# --- Ohne Maschine: Tisch/Tisch A, C, Drehpunkt im Ursprung ------------------------------------
rund = sw.rundachsen_ohne_maschine(n)
pruefe(nahe(rund["A"], -NEIGUNG, 1e-6) and nahe(rund["C"], 0.0, 1e-6), f"ohne Maschine: {rund}")
ab = sw.abbildung_ohne_maschine(rund)
pruefe(nahe_v(ab.richtung(n), (0, 0, 1)), f"ohne Maschine: Normale → {ab.richtung(n)}")
schraeg_oben = sw.rundachsen_ohne_maschine(V(1, 1, 1))
ab2 = sw.abbildung_ohne_maschine(schraeg_oben)
pruefe(
    nahe_v(ab2.richtung(V(1, 1, 1).normalize()), (0, 0, 1)),
    f"ohne Maschine (1,1,1): {schraeg_oben}",
)

# --- Mit Maschine: die drei 5-Achs-Beispiele -------------------------------------------------
LAENGE = 60.0
for bauplan in (
    beispielmaschine.fuenfachs_tisch_tisch,
    beispielmaschine.fuenfachs_kopf_tisch,
    beispielmaschine.fuenfachs_kopf_kopf,
):
    asm, ma = bauplan()
    p = rw.Pruefung(asm, ma)
    aufnahme = p.werkzeugaufnahme(1)
    maschine = sw.Maschine(p, aufnahme, LAENGE, V())
    buchstaben = sorted(a.buchstabe for a in maschine.rundachsen)
    pruefe(len(buchstaben) == 2, f"{bauplan.__name__}: Rundachsen {buchstaben}")
    if bauplan is beispielmaschine.fuenfachs_tisch_tisch:
        # Gleich weit geschwenkt (A−45 C−90 und A45 C90): der kleinere Wert der ersten
        # Rundachse zuerst – wie CYCLE800 mit _DIR −1.
        erste = maschine.loese(V(1, 0, 1).normalize())[0]
        pruefe(erste == {"A": -45.0, "C": -90.0}, f"Gleichstand: {erste}")
    # D-1, D-2: Rundachse 1 und 2 wie im Siemens-Schwenkdatensatz – Tisch/Tisch die, die die
    # andere trägt, zuerst; Kopf/Tisch die des Kopfs. _DIR so, dass die Steuerung die geprüfte
    # Stellung nimmt: am Kopf/Tisch für die 45°-Fläche B45 C0 (nicht B−45 C−180) – also +1 auf
    # Rundachse 1 (B); am Tisch/Tisch A−45 C−90 – −1 auf A, auf C (−90 = 270° gegen 90°) +1.
    reihe = [a.buchstabe for a in sw.siemens_reihenfolge(maschine)]
    n45 = V(1, 0, 1).normalize()
    erste = maschine.loese(n45)[0]
    richtungen = [sw.zyklus_richtung(maschine, n45, erste, bezug) for bezug in (1, 2)]
    soll = {
        "fuenfachs_tisch_tisch": (["A", "C"], [-1, 1]),
        "fuenfachs_kopf_tisch": (["B", "C"], [1, -1]),
    }.get(bauplan.__name__)
    if soll is not None:
        pruefe(
            (reihe, richtungen) == soll,
            f"{bauplan.__name__}: Rundachsen {reihe}, _DIR {richtungen} bei {erste}",
        )
    for normale in (n_soll, V(1, 0, 1).normalize(), V(0, 0, 1)):
        loesungen = maschine.loese(normale)
        if not loesungen:
            pruefe(False, f"{bauplan.__name__}: keine Lösung für {normale}")
            continue
        rund = loesungen[0]
        d = maschine.richtung(rund)
        pruefe(d.dot(normale) > math.cos(math.radians(0.01)), f"{bauplan.__name__}: {rund} → {d}")
        pruefe(
            all(a.erlaubt(rund[a.buchstabe]) for a in maschine.rundachsen),
            f"{bauplan.__name__}: {rund} außerhalb der Grenzen",
        )
        if nahe_v(normale, (0, 0, 1)):
            pruefe(
                all(abs(w) < 1e-3 for w in rund.values()), f"{bauplan.__name__}: senkrecht {rund}"
            )
        abb = maschine.abbildung(rund)
        pruefe(abb is not None, f"{bauplan.__name__}: keine Abbildung")
        if abb is None:
            continue
        # Der Kern: Punkt p am Werkstück → Punkt im Programm (ohne TCPM) → Stellungen mit den
        # Rundachsen der Ebene → die Spitze steht am gedrehten Werkstück auf p.
        kin = Kinematik(p, aufnahme, LAENGE, V())
        for punkt in ((0, 0, 0), (50, 10, 30), (80, 0, 25)):
            programm = abb.punkt(punkt)
            st = kin.stellungen(programm, rund)
            if st is None:
                pruefe(False, f"{bauplan.__name__}: {punkt} nicht erreichbar")
                continue
            am = kin.am_werkstueck(st)
            pruefe(nahe_v(am, punkt, 1e-6), f"{bauplan.__name__} {rund}: Spitze {am} statt {punkt}")
        # Tisch/Tisch: das Werkzeug steht im Programm senkrecht – die Ebene liegt in XY.
        if bauplan is beispielmaschine.fuenfachs_tisch_tisch:
            pruefe(
                nahe_v(abb.richtung(normale), (0, 0, 1), 1e-6),
                f"Tisch/Tisch: {abb.richtung(normale)}",
            )
    FreeCAD.closeDocument(asm.Document.Name)

# --- Sätze ins Programm ohne Zyklus ------------------------------------------------------------
# Ein Quadrat und ein Halbkreis in der Ebene, ohne Maschine (Tisch/Tisch um den Ursprung).
rund = sw.rundachsen_ohne_maschine(n)
schwenkung = sw.Schwenkung(e, rund, sw.abbildung_ohne_maschine(rund))
pruefe(schwenkung.in_xy(), "ohne Maschine: Ebene nicht in XY")
saetze = [
    Path.Command("G0", {"X": 10.0, "Y": 5.0, "Z": 10.0}),
    Path.Command("G1", {"Z": -2.0, "F": 300.0}),
    Path.Command("G1", {"X": 30.0}),
    Path.Command("G2", {"X": 50.0, "Y": 5.0, "I": 10.0, "J": 0.0}),
    Path.Command("G81", {"X": 20.0, "Y": 10.0, "Z": -5.0, "R": 2.0}),
    Path.Command("G0", {"Z": 10.0}),
]
programm = sw.befehle_ohne_zyklus(saetze, schwenkung)
pruefe(
    programm[0].Name == "G0" and nahe(programm[0].Parameters["A"], rund["A"]),
    f"erster Satz: {programm[0].toGCode()}",
)
gesamt = schwenkung.gesamt()
pruefe(
    nahe_v([programm[3].Parameters[k] for k in "XYZ"], gesamt.punkt((30.0, 5.0, -2.0)), 1e-9),
    f"Gerade: {programm[3].toGCode()}",
)
bogen = programm[4]
anfang = gesamt.punkt((30.0, 5.0, -2.0))
mitte = gesamt.punkt((40.0, 5.0, -2.0))
ende = [bogen.Parameters[k] for k in "XYZ"]
pruefe(
    bogen.Name == "G2"
    and nahe(bogen.Parameters["I"], mitte[0] - anfang[0], 1e-9)
    and nahe(bogen.Parameters["J"], mitte[1] - anfang[1], 1e-9)
    and nahe(math.dist(ende[:2], mitte[:2]), 10.0, 1e-9),
    f"Bogen: {bogen.toGCode()}",
)
zyklus = programm[5]
pruefe(
    zyklus.Name == "G81" and nahe(zyklus.Parameters["R"] - zyklus.Parameters["Z"], 7.0, 1e-9),
    f"Bohrzyklus: {zyklus.toGCode()}",
)
# Liegt die Ebene im Programm nicht in XY: der Bogen als Geraden auf dem Kreis, kein Bohrzyklus.
quer = sw.Schwenkung(e, {"B": 30.0}, sw.Abbildung.aus_placement(FreeCAD.Placement()))
pruefe(not quer.in_xy(), "quer in XY?")
geraden = sw.befehle_ohne_zyklus(saetze[:4], quer)
auf_dem_kreis = [c for c in geraden[4:] if c.Name == "G1"]
mitte_job = e.multVec(V(40.0, 5.0, -2.0))
pruefe(
    len(auf_dem_kreis) > 20
    and all(
        nahe(math.dist([c.Parameters[k] for k in "XYZ"], mitte_job), 10.0, 1e-6)
        for c in auf_dem_kreis
    ),
    f"Bogen als Geraden: {len(auf_dem_kreis)} Sätze",
)
# Bohrzyklen quer zur Ebene: ausgeschrieben, die Achse der Ebene entlang. G81 (G98): über dem Loch
# auf der Höhe davor, auf R, im Vorschub auf die Tiefe, zurück auf die Höhe davor.
zurueck_in_ebene = e.inverse()


def in_der_ebene(befehle):
    """[(Befehl, (x, y, z) in der Ebene)] der Sätze mit X, Y, Z."""
    return [
        (c.Name, tuple(round(v, 6) for v in zurueck_in_ebene.multVec(V(*(c.Parameters[k] for k in "XYZ")))))
        for c in befehle
        if all(k in c.Parameters for k in "XYZ")
    ]  # fmt: skip


bohr = [s for s in in_der_ebene(sw.befehle_ohne_zyklus(saetze, quer)) if s[1][:2] == (20.0, 10.0)]
pruefe(
    bohr == [("G0", (20, 10, -2)), ("G0", (20, 10, 2)), ("G1", (20, 10, -5)), ("G0", (20, 10, -2)),
             ("G0", (20, 10, 10))],
    f"G81 ausgeschrieben: {bohr}",
)  # fmt: skip
# G83 mit G99 in Hüben von 4: zwischen ihnen auf R, wieder hinab bis 0,5 über die letzte Tiefe;
# danach auf R – und ein „G0 X Y“ ohne Z fährt dort, nicht auf der Tiefe.
tief = [
    Path.Command("G0", {"X": 0.0, "Y": 0.0, "Z": 10.0}),
    Path.Command("G99"),
    Path.Command("G83", {"X": 5.0, "Y": 5.0, "Z": -9.0, "R": 2.0, "Q": 4.0, "F": 1.0}),
    Path.Command("G83", {"X": 15.0, "Y": 5.0, "Z": -9.0, "R": 2.0, "Q": 4.0, "F": 1.0}),
    Path.Command("G80"),
    Path.Command("G0", {"X": 30.0, "Y": 5.0}),
]
gebohrt = sw.befehle_ohne_zyklus(tief, quer)
hoehen = [p[2] for _n, p in in_der_ebene(gebohrt) if p[:2] == (5.0, 5.0)]
pruefe(hoehen == [10, 2, -2, 2, -1.5, -6, 2, -5.5, -9, 2], f"G83 erstes Loch: {hoehen}")
hoehen = [p[2] for _n, p in in_der_ebene(gebohrt) if p[:2] == (15.0, 5.0)]
pruefe(hoehen == [2, -2, 2, -1.5, -6, 2, -5.5, -9, 2], f"G83 zweites Loch: {hoehen}")
pruefe(
    in_der_ebene(gebohrt)[-1] == ("G0", (30, 5, 2)), f"nach dem Zyklus: {in_der_ebene(gebohrt)[-1]}"
)
pruefe(
    not any(c.Name in ("G80", "G83", "G99") for c in gebohrt)
    and all(c.Parameters.get("F") == 1.0 for c in gebohrt if c.Name == "G1"),
    f"G83 ausgeschrieben: {[c.toGCode() for c in gebohrt]}",
)
try:
    sw.befehle_ohne_zyklus([Path.Command("G86", {"X": 1.0, "Y": 1.0, "Z": -3.0, "R": 2.0})], quer)
except ValueError as grund:
    pruefe("Bohr" in str(grund), f"G86 quer: {grund}")
else:
    pruefe(False, "G86 quer zur Ebene ohne Fehler")
# Beginnt die Ebene mit „G0 Z…“ ohne X, Y (wie jede Operation in FreeCAD): kein erfundener Punkt
# X0 Y0 der Ebene – auf der Schwenkhöhe über den ersten bekannten Punkt, dann hinunter.
hoch = sw.Schwenkung(e, rund, sw.abbildung_ohne_maschine(rund), hoehe=120.0)
anfang = sw.befehle_ohne_zyklus(
    [
        Path.Command("G0", {"Z": 10.0}),
        Path.Command("G0", {"X": 10.0, "Y": 5.0}),
        Path.Command("G1", {"Z": -2.0, "F": 300.0}),
    ],
    hoch,
)
wege = [[c.Parameters.get(k) for k in "XYZ"] for c in anfang if "A" not in c.Parameters]
soll = gesamt.punkt((10.0, 5.0, 10.0))
pruefe(
    len(wege) == 4
    and wege[0] == [None, None, 120.0]
    and nahe_v(wege[1], (soll[0], soll[1], 120.0), 1e-9)
    and nahe_v(wege[2], soll, 1e-9),
    f"Anfang der Ebene: {[c.toGCode() for c in anfang]}",
)

# --- F2: die Ebene als Job ----------------------------------------------------------------------
import Path.Main.Job as PathJob  # noqa: E402

from camaddon import job_schnittwerte as js  # noqa: E402
from camaddon import materialstand as mst  # noqa: E402
from camaddon import pruefstand as ps  # noqa: E402
from camaddon import raeumen as ra  # noqa: E402
from camaddon import uebergabe_werkzeuge as ue  # noqa: E402
from camaddon import vierachs_rohteil as vr  # noqa: E402
from camaddon import werkzeuge as wz  # noqa: E402

fraeser = wz.standardwerkzeug()
ue.uebergeben(wz.Bibliothek([fraeser]))
einsatz = next(e for e in fraeser.schnittwerte[wz.ALLE] if e.art == wz.SCHRUPPEN)
doc = FreeCAD.newDocument("Schraege")
objekt = doc.addObject("Part::Feature", "Block")
objekt.Shape = teil
doc.recompute()
grundjob = PathJob.Create("Job", [objekt])
grundjob.Stock.ExtZpos = 1.0
doc.recompute()
rohteil_grund = grundjob.Stock.Shape.copy()
planjob = sw.lege_an(grundjob, schraege)
pruefe(sw.ist_ebene(planjob) and not sw.ist_ebene(grundjob), "Ebene am Job")
pruefe(planjob.Grundjob == grundjob and planjob.Flaeche == schraege, "Grundjob, Fläche")
pruefe(sw.rundachsen_von(planjob) == {"A": -NEIGUNG, "C": 0.0}, f"Rundachsen {planjob.Rundachsen}")
pruefe(planjob.Ebene.isSame(e, 1e-9), "Ebene am Job nicht die der Fläche")
# Ohne Fläche, aus Winkeln: 15° geneigt, der Kopf nach +Y – die Ebene durch den Nullpunkt.
schief_job = sw.lege_an(grundjob, None, winkel=(15.0, 90.0))
pruefe(
    schief_job.Flaeche == ""
    and sw.rundachsen_von(schief_job) == {"A": 15.0, "C": 0.0}
    and "15° nach 90°" in schief_job.Label
    and nahe_v(sw.normale_der(schief_job.Ebene), sw.normale_aus_winkeln(15.0, 90.0))
    and nahe_v(sw.normale_aus_winkeln(15.0, 90.0), (0, math.sin(math.radians(15)), math.cos(math.radians(15))))
    and nahe_v(schief_job.Ebene.Base, (0, 0, 0)),
    f"aus Winkeln: {schief_job.Label}, {schief_job.Rundachsen}, {schief_job.Ebene}",
)  # fmt: skip
doc.removeObject(schief_job.Name)
# Im Job der Ebene zeigt die Schräge nach oben und liegt auf z 0.
klon = vr.modell(planjob)
lokal = klon.Shape.getElement(schraege)
pruefe(
    nahe(lokal.BoundBox.ZMin, 0.0)
    and nahe(lokal.BoundBox.ZMax, 0.0)
    and nahe_v(sw.aussennormale(lokal), (0, 0, 1)),
    f"Schräge im Job der Ebene: {lokal.BoundBox}",
)
# Das Rohteil ist das des Grundjobs, mit gedreht – gleich groß, an derselben Stelle am Teil.
rohteil_ebene = planjob.Stock.Shape
pruefe(nahe(rohteil_ebene.Volume, rohteil_grund.Volume, 1e-6), "Rohteil: anderes Volumen")
zurueck = rohteil_ebene.copy()
zurueck.Placement = e.multiply(zurueck.Placement)
pruefe(
    all(
        min(math.dist(v.Point, w.Point) for w in rohteil_grund.Vertexes) < 1e-6
        for v in zurueck.Vertexes
    ),
    "Rohteil der Ebene nicht das des Grundjobs",
)
pruefe(not mst._ist_quader(planjob.Stock), "gedrehtes Rohteil als Kasten")
stand = mst.fuer(planjob)
pruefe(stand is not None, "kein Materialstand in der Ebene")
if stand is not None:
    # Über der Mitte der Schräge steht das Rohteil so hoch wie die Ecke des Blocks über der
    # Schräge – plus 1 mm Aufmaß oben, schräg gemessen.
    mitte = lokal.CenterOfMass
    hoehe = float(stand.hoehen_an([mitte.x], [mitte.y])[0][0])
    pruefe(5.0 < hoehe < 20.0, f"Rohteil über der Schräge: {hoehe:.2f} mm")

# Räumen auf der Schräge – wie auf jeder Fläche nach oben.
tc = js.controller_ohne_transaktion(doc, planjob, fraeser, einsatz)
doc.recompute()
op = ra.lege_an(planjob, tc, einsatz.ap, einsatz.ae, flaechen=[schraege])
doc.recompute()
pruefe(
    op.Ebenen == 1 and len(op.Path.Commands) > 20, f"Räumen: {op.Ebenen} Flächen, {op.Gerechnet}"
)
bahn = ra.rechne(op, planjob, planjob.Model.Group, 902.0, 270.0)
bb = rohteil_ebene.BoundBox
k = ps.messen(
    [ps.Bahnlauf(bahn.punkte, 902.0, 270.0)], klon.Shape, (bb.XMin, bb.XMax, bb.YMin, bb.YMax),
    bb.ZMax, ra.vs.form_des_controllers(tc), einsatz.ae, einsatz.ap, ebenen_z=[0.0],
    aufmass=0.3,
)  # fmt: skip
pruefe(k.einschnitt > -0.02, f"Räumen der Schräge schneidet ins Teil: {ps.zeile(k)}")
pruefe(k.rest < 0.5, f"Räumen der Schräge lässt stehen: {ps.zeile(k)}")
print(f"Räumen auf der Schräge: {bahn.zeit:.2f} min, {bahn.variante} – {ps.zeile(k)}")

# --- F3: das Programm ----------------------------------------------------------------------------
from camaddon import postprozessor as pp  # noqa: E402

ohne_maschine = pp.abschnitte(grundjob)
pruefe(
    len(ohne_maschine) == 1
    and not ohne_maschine[0].befehle
    and "unbearbeitet" in ohne_maschine[0].hinweis,
    "Ebene ohne tatsächliche Maschine nicht ausgelassen",
)
nc_asm, nc_ma = beispielmaschine.fuenfachs_tisch_tisch()
nc_pruefung = rw.Pruefung(nc_asm, nc_ma)
FreeCAD.setActiveDocument(doc.Name)


def nc_je_op(operation):
    controller = operation.ToolController
    return sw.Maschine(
        nc_pruefung,
        nc_pruefung.werkzeugaufnahme(controller.ToolNumber),
        rw.einspannung(controller, None),
        rw.nullpunkt(grundjob),
    )


teile = pp.abschnitte(grundjob, nc_je_op)
pruefe(
    len(teile) == 1 and teile[0].schwenkung is not None and teile[0].name == op.Label,
    f"Abschnitte des Grundjobs: {[(a.name, a.schwenkung) for a in teile]}",
)
pruefe(pp.abschnitte(grundjob, mit_ebenen=False) == [], "Grundjob ohne Ebenen nicht leer")
pruefe(len(pp.abschnitte(planjob)) == 1, "Job der Ebene allein")
info = pp.Maschineninfo("5-Achs")
# Siemens: CYCLE800 mit dem Ursprung der Ebene und den Winkeln achsweise Z, Y, X; die Sätze in
# Koordinaten der Ebene, wie die Operation sie hat; am Ende zurück.
siemens = pp.programm(teile, pp.steuerung("siemens"), info, "Block").zeilen
x0, y0, z0 = (f"{v:.3f}" for v in e.Base)
# Die echte Bezugsachse A wird in DIN umgekehrt ausgegeben: ihre kleinere
# Modellstellung ist die größere NC-Stellung, deshalb _DIR +1 statt generischem −1.
zyklus = f'CYCLE800(1,"",0,27,{x0},{y0},{z0},0.000,0.000,30.000,0,0,0,1,0,1)'
pruefe(zyklus in siemens, f"kein {zyklus}: {[z for z in siemens if 'CYCLE' in z]}")
pruefe(
    siemens.index(zyklus) < next(i for i, z in enumerate(siemens) if z.startswith("M3")),
    "CYCLE800 nach dem Spindelstart",
)
# Am Ende CYCLE800() – es löscht nur die Schwenkframes: danach hoch und die Rundachsen auf 0.
k = len(siemens) - 1 - siemens[::-1].index("CYCLE800()") if "CYCLE800()" in siemens else -1
pruefe(
    k > 0 and siemens[k + 1].startswith("G0 Z") and siemens[k + 2] == "G0 A0.000 C0.000",
    f"Ende: {siemens[-8:]}",
)
# Geht es danach ohne Ebene weiter (dasselbe Werkzeug, ohne Marken): erst zum Wechselpunkt, dann
# CYCLE800() und die Rundachsen auf 0 – nicht am Teil mit schräg stehendem Werkzeug weiter.
ohne_ebene = dataclasses.replace(teile[0], name="Oben", schwenkung=None)
oben_s = pp.Maschineninfo("5-Achs")
oben_s.wechselpunkt = {"Z": 150.0}
z_frei = pp.programm(
    [teile[0], ohne_ebene], pp.steuerung("siemens", {"marken": False}), oben_s, "Block"
).zeilen
k = z_frei.index("; Oben") if "; Oben" in z_frei else -1
pruefe(
    k > 0
    and z_frei[k + 1 : k + 5] == ["M5", "CYCLE800()", "G0 SUPA D0 Z150.000", "G0 A0.000 C0.000"],
    f"Siemens aus der Ebene: {z_frei[k:k + 8]}",
)
# Mit dem Schwenkdatensatz der Maschine und der Richtung der geprüften Stellung (D-1, D-2).
info_tc = pp.Maschineninfo("5-Achs", schwenkdatensatz="TC1")
teile_plus = [
    dataclasses.replace(t, schwenkung=dataclasses.replace(t.schwenkung, richtung=1)) for t in teile
]
mit_tc = pp.programm(teile_plus, pp.steuerung("siemens"), info_tc, "Block").zeilen
zyklus_tc = f'CYCLE800(1,"TC1",0,27,{x0},{y0},{z0},0.000,0.000,30.000,0,0,0,-1,0,1)'
pruefe(zyklus_tc in mit_tc, f"kein {zyklus_tc}: {[z for z in mit_tc if 'CYCLE' in z]}")
# Nach DIN 66217 (+A: das Werkzeug dreht gegenüber dem Werkstück rechtsherum um +X): die Schräge
# (Normale Rx(30°)·Z = (0, −0,5, 0,866)) heißt A+30 – das Modell dreht das Werkstück mit A−30.
pruefe("; Ebene geschwenkt: A30 C0" in siemens, "Kommentar zur Ebene")
erster = next(c for c in op.Path.Commands if c.Name in ("G1", "G01"))
pruefe(
    any(z.startswith("G1") and f"X{erster.Parameters['X']:.3f}" in z for z in siemens),
    "Siemens: Sätze nicht in Koordinaten der Ebene",
)
pruefe(
    not any(
        " A" in z or "C=" in z
        for z in siemens
        if z.startswith("G") and z != "G0 A0.000 C0.000"  # nach CYCLE800() zurück auf 0
    ),
    "Siemens: Rundachsen",
)
# Ohne Zyklus (LinuxCNC; Siemens mit Haken aus): die Rundachsen und gerechnete X, Y, Z.
schwenkung = teile[0].schwenkung
gesamt = schwenkung.gesamt()
for s in (pp.steuerung("linuxcnc"), pp.steuerung("siemens", {"schwenkzyklus": False})):
    zeilen = pp.programm(teile, s, info, "Block").zeilen
    pruefe(not any("CYCLE800" in z for z in zeilen), f"{s.name} ohne Zyklus: CYCLE800")
    ein = next((z for z in zeilen if z.startswith("G0 A")), "")
    pruefe(ein.startswith("G0 A30.000 C0.000"), f"{s.name}: Rundachsen {ein!r}")  # DIN
    pruefe(zeilen.count("G0 A0.000 C0.000") == 1, f"{s.name}: Rundachsen nicht zurück")
    # Vor jedem Schwenken hoch genug, dass sich das Rohteil frei dreht – auch ohne Wechselpunkt.
    for k, z in enumerate(zeilen):
        if z.startswith("G0 A"):
            davor = zeilen[k - 1]
            # „G0 Z61.000“ – nach einem Wechsel „G0 G43 H1 Z61.000“ (die Werkzeuglänge).
            nur_z = davor.startswith("G0 ") and not any(f" {a}" in davor for a in "XYABC")
            hoch = float(davor.split("Z")[1]) if nur_z and "Z" in davor else -math.inf
            pruefe(
                hoch >= schwenkung.hoehe - 1e-3 and hoch > rohteil_grund.BoundBox.ZMax + 10.0,
                f"{s.name}: vor {z!r} nicht hoch genug: {davor!r}",
            )
    soll = gesamt.punkt([float(erster.Parameters.get(k, 0.0)) for k in "XYZ"])
    pruefe(
        any(z.startswith("G1") and f"X{soll[0]:.3f}" in z for z in zeilen),
        f"{s.name}: erster Satz nicht gerechnet ({soll})",
    )
# Fanuc mit „Tilted Working Plane“ (Haken an; vorbelegt aus, eine Option): G68.2 mit dem Ursprung
# der Ebene und den Eulerwinkeln I, J, K – Rz(I)·Rx(J)·Rz(K) ist die Drehung der Ebene –, dann
# G53.1; am Ende G69 vor dem Wechselpunkt, danach die Rundachsen oben auf 0.
fanuc_aus = pp.programm(teile, pp.steuerung("fanuc"), info, "Block").zeilen
pruefe(not any("G68.2" in z for z in fanuc_aus), "Fanuc G68.2 ohne Haken")
oben_f = pp.Maschineninfo("5-Achs")
oben_f.wechselpunkt = {"Z": 150.0}
programm_f = pp.programm(teile, pp.steuerung("fanuc", {"schwenkzyklus": True}), oben_f, "Block")
fanuc = programm_f.zeilen
g682 = [z for z in fanuc if z.startswith("G68.2 ")]
pruefe(len(g682) == 1, f"Fanuc G68.2: {g682}")
if g682:
    k = fanuc.index(g682[0])
    w = {a: float(v) for a, v in re.findall(r"([XYZIJK])(-?\d+\.\d+)", g682[0])}
    r = (
        FreeCAD.Rotation(V(0, 0, 1), w["I"])
        .multiply(FreeCAD.Rotation(V(1, 0, 0), w["J"]))
        .multiply(FreeCAD.Rotation(V(0, 0, 1), w["K"]))
    )
    gleich = all(
        (r.multVec(a) - e.Rotation.multVec(a)).Length < 1e-4 for a in (V(1, 0, 0), V(0, 0, 1))
    )
    pruefe(
        gleich and fanuc[k + 1] == "G53.1" and abs(w["X"] - e.Base.x) < 1e-3,
        f"Fanuc {g682[0]!r} {fanuc[k + 1]!r}: Drehung {r} statt {e.Rotation}",
    )
    ende = fanuc[k:]
    i69 = ende.index("G69") if "G69" in ende else -1
    pruefe(
        i69 > 0 and ende[i69 + 1] == "G53 G0 Z150.000" and "G0 A0.000 C0.000" in ende[i69:],
        f"Fanuc zurück: {ende[-12:]}",
    )
    befunde_f = pp.nachlesen(programm_f, pp.steuerung("fanuc", {"schwenkzyklus": True}), oben_f)[0]
    pruefe(not befunde_f, f"Fanuc G68.2 nachgelesen: {[(b.art, b.satz) for b in befunde_f[:4]]}")
# --- Nach dem Schwenkzyklus am Schwenktisch erst X/Y, dann Z ------------------------------------
# X/Y stehen noch, wo die letzte Bearbeitung aufhörte, und nach dem Schwenken steht dort vielleicht
# das Spannmittel: „G0 Z6“ vor „G0 X-20 Y0“ ging gerechnet 26,5 mm in einen 125 breiten Schraubstock
# (Teil 60). Mit den Abschnitten aus dem echten Job – am gestellten lag Issue 6 schon einmal.


def anfahrten(teile_, s_, info_):
    """Nach jedem Schwenkzyklus die Adressen der ersten zwei Fahrten: „XY“, „Z“."""
    ergebnis_, offen = [], None
    for zeile_ in pp.programm(teile_, s_, info_, "Block").zeilen:
        satz_ = re.sub(r"^\d+ ", "", zeile_)
        if re.match(r"CYCLE800\(1|PLANE SPATIAL|G53\.1", satz_):
            offen = []
            ergebnis_.append(offen)
        elif re.search(r"SUPA|G53|M91| [AC][-+]?\d", satz_) or offen is None or len(offen) > 1:
            continue
        elif re.match(r"(G0|G1|L) ", satz_):
            offen.append("".join(a for a in "XYZ" if re.search(rf" {a}[-+]?\d", satz_)))
    return ergebnis_


nur_oben = pp.Maschineninfo("5-Achs", wechselpunkt={"Z": 150.0})
je_op = nc_je_op(op)
seite_e = sw.ebene(V(1, 0, 0), V(40, 0, 0))
seite_r = next(r for r in je_op.loese(V(1, 0, 0)) if all(a.erlaubt(r[a.buchstabe]) for a in je_op.rundachsen))  # fmt: skip
seite_s = sw.Schwenkung(seite_e, seite_r, je_op.abbildung(seite_r), hoehe=200.0)
zwei = [teile[0], dataclasses.replace(teile[0], name="Seite", schwenkung=seite_s)]
pruefe(seite_s.in_xy() and teile[0].schwenkung.in_xy(), "Tisch/Tisch nicht in XY")
erste_bahn = [set(c.Parameters) - {"F"} for c in teile[0].befehle if c.Name in ("G0", "G00")][:2]
pruefe(erste_bahn == [{"Z"}, {"X", "Y"}], f"die Bahn beginnt anders: {erste_bahn}")
for kennung, mehr in (
    ("siemens", {}), ("siemens_alt", {}), ("heidenhain", {}), ("heidenhain_tnc640", {}),
    ("fanuc", {"schwenkzyklus": True}),
):  # fmt: skip
    for marken_ in (True, False):
        s_a = pp.steuerung(kennung, {"marken": marken_, **mehr})
        wege = anfahrten(zwei, s_a, nur_oben)
        pruefe(wege == [["XY", "Z"]] * 2, f"{kennung}, Marken {marken_}: nach dem Schwenken {wege}")
    # Ohne Wechselpunkt: CYCLE800 und PLANE … MB MAX ziehen selbst frei, G53.1 nicht.
    wege = anfahrten(zwei, pp.steuerung(kennung, mehr), pp.Maschineninfo("5-Achs"))
    soll_w = [["Z", "XY"]] * 2 if kennung == "fanuc" else [["XY", "Z"]] * 2
    pruefe(wege == soll_w, f"{kennung} ohne Wechselpunkt: {wege}")
# Ein eigener Schwenkbefehl, der nicht freifährt, und kein Wechselpunkt: bleibt „erst Z“.
ohne_frei = pp.STEUERUNGEN["siemens"].schwenken.replace("CYCLE800(1,", "CYCLE800(0,")
wege = [
    z_
    for z_ in pp.programm(
        zwei, pp.steuerung("siemens", {"schwenken": ohne_frei}), pp.Maschineninfo("5-Achs"), "B"
    ).zeilen
    if z_.startswith("G0 ")
][:2]
pruefe(" Z" in wege[0] and " X" in wege[1], f"ohne Freifahren: {wege}")
# Aus der Ebene heraus mit demselben Werkzeug, ohne Marken: ebenso.
weiter = dataclasses.replace(teile[0], name="Weiter", schwenkung=None, von_oben=True)
for kennung in ("siemens", "heidenhain"):
    s_a = pp.steuerung(kennung, {"marken": False})
    text_w = pp.programm([teile[0], weiter], s_a, nur_oben, "Block").zeilen
    ab_w = max(i for i, z_ in enumerate(text_w) if "Weiter" in z_)
    ziele = [
        z_
        for z_ in (re.sub(r"^\d+ ", "", z_) for z_ in text_w[ab_w:])
        if re.match(r"(G0|L) ", z_) and not re.search(r"SUPA|M91| [AC][-+]?\d", z_)
    ]
    pruefe(" X" in ziele[0] and " Z" in ziele[1], f"{kennung} aus der Ebene: {ziele[:3]}")
# --- Ohne Schwenkzyklus: wo der Nullpunkt gegenüber den Drehachsen liegen muss --------------------
# X, Y, Z sind dann fertig gerechnet – mit der Lage des Nullpunkts zu den Drehachsen darin. Kopf und
# Einrichtblatt nennen sie; gegengeprüft an der Abbildung selbst: Ein Punkt auf der Achse bleibt
# beim Drehen (hier um 37°), wo er ist.
from camaddon import ebenen_lage as el  # noqa: E402

eine = teile[0].schwenkung.lage
pruefe(eine is not None and set(eine.achsen) == {"A"} and not eine.kopf, f"Lage: {eine}")
beide = el.lage(je_op, {"A": 90.0, "C": 90.0})
pruefe(
    {b: "".join(w) for b, w in beide.achsen.items()} == {"A": "YZ", "C": "XY"},
    f"Lage zu den Achsen: {beide.achsen}",
)
for b, werte_l in beide.achsen.items():
    auf_achse = [-werte_l.get(a, 12.0) for a in "XYZ"]
    bleibt = je_op.abbildung({"A": 0.0, "C": 0.0} | {b: 37.0}).punkt(auf_achse)
    pruefe(nahe_v(bleibt, auf_achse, 1e-4), f"Achse {b}: {auf_achse} dreht nach {bleibt}")
register_l = str((list(grundjob.Fixtures) or ["G54"])[0])
for kennung, mehr, mit_zeile in (
    ("linuxcnc", {}, True), ("fanuc", {}, True), ("siemens", {"schwenkzyklus": False}, True),
    ("siemens", {}, False), ("heidenhain", {}, False), ("fanuc", {"schwenkzyklus": True}, False),
):  # fmt: skip
    s_l = pp.steuerung(kennung, mehr)
    kopf_l = pp.programm(zwei, s_l, nur_oben, "Block").text
    saetze_l = el.saetze([(1, eine)], register_l, lambda mm: f"{mm:.3f}")
    werte_l = " ".join(f"{a} {eine.achsen['A'][a]:.3f}" for a in "YZ")
    pruefe(
        len(saetze_l) == 3 and register_l in saetze_l[0] and saetze_l[1].endswith(werte_l),
        f"Sätze: {saetze_l}, {werte_l}",
    )
    for satz_l in saetze_l:  # Fanuc: in Großbuchstaben ohne Umlaute
        steht = pp._kommentar(s_l, satz_l) in kopf_l
        pruefe(steht == mit_zeile, f"Kopf {kennung} {mehr}: {satz_l} {steht}")
pruefe(
    "Ebenen ohne Schwenkzyklus"
    not in pp.programm(
        [dataclasses.replace(teile[0], schwenkung=None)], pp.steuerung("linuxcnc"), info, "B"
    ).text,
    "Zeile auch ohne Ebene",
)
# 1 mm höher gespannt: Die Zeile geht mit – und ein Punkt der um 90° geschwenkten Seite wandert.
hoeher = sw.Maschine(nc_pruefung, je_op.aufnahme, je_op.laenge, je_op.nullpunkt + V(0, 0, 1))
lage_h = el.lage(hoeher, {"A": 90.0, "C": 90.0})
pruefe(
    nahe(lage_h.achsen["A"]["Z"] - beide.achsen["A"]["Z"], 1.0, 1e-4)
    and nahe(lage_h.nullpunkt[2] - beide.nullpunkt[2], 1.0),
    f"1 mm höher: {beide.achsen} → {lage_h.achsen}",
)
daneben = math.dist(
    hoeher.abbildung({"A": 90.0, "C": 90.0}).punkt((10.0, 20.0, 5.0)),
    je_op.abbildung({"A": 90.0, "C": 90.0}).punkt((10.0, 20.0, 5.0)),
)
pruefe(nahe(daneben, math.sqrt(2.0), 1e-3), f"1 mm höher, bei 90° daneben: {daneben:.3f}")
# Der Hinweis im Fenster: nur, solange nichts eingetragen ist, und nur ohne Zyklus.
lcnc_l, siemens_l = pp.steuerung("linuxcnc"), pp.steuerung("siemens")
pruefe(el.hinweis(grundjob, teile, lcnc_l) == sprache.tr("el.hinweis"), "kein Hinweis")
pruefe(not el.hinweis(grundjob, teile, siemens_l), "Hinweis trotz Schwenkzyklus")
rw.setze_nullpunkt(grundjob, {"X": 0.0, "Y": 0.0, "Z": 5.0})
pruefe(not el.hinweis(grundjob, teile, lcnc_l), "Hinweis trotz Nullpunkt")
rw.setze_nullpunkt(grundjob, {})
# Am Schwenkkopf liegt X/Y der Ebene schräg im Raum: dort bleibt „erst Z, dann X/Y“ – bei 30° und 90°.
kopf_asm, kopf_ma = beispielmaschine.fuenfachs_kopf_kopf()
kopf_p = rw.Pruefung(kopf_asm, kopf_ma)
FreeCAD.setActiveDocument(doc.Name)
kopf_m = sw.Maschine(
    kopf_p, kopf_p.werkzeugaufnahme(op.ToolController.ToolNumber),
    rw.einspannung(op.ToolController, None), rw.nullpunkt(grundjob),
)  # fmt: skip
am_kopf = []
for lage_k in (teile[0].schwenkung.ebene, seite_e):
    r_k = kopf_m.loese(sw.normale_der(lage_k))[0]
    schwenk_k = sw.Schwenkung(lage_k, r_k, kopf_m.abbildung(r_k), hoehe=200.0)
    am_kopf.append(dataclasses.replace(teile[0], name=f"Kopf {r_k}", schwenkung=schwenk_k))
for kennung in ("siemens", "heidenhain"):
    for marken_ in (True, False):
        wege = anfahrten(am_kopf, pp.steuerung(kennung, {"marken": marken_}), nur_oben)
        pruefe(wege == [["Z", "XY"]] * 2, f"Schwenkkopf {kennung}, Marken {marken_}: {wege}")
# Aus der Ebene heraus mit demselben Werkzeug: PLANE RESET … MB MAX zieht längs des Werkzeugs zurück –
# am Kopf bei B90 waagerecht, Z steht danach neben dem Teil. Heidenhain fährt dabei nicht zum
# Wechselpunkt: am Kopf erst Z, am Tisch (Werkzeug längs Z) erst X/Y. Ebenso aus der Ebene des
# Kopfs in eine, in der das Werkzeug wieder längs Z steht (gestellt, eine Maschine mit Kopf und
# Tisch). Siemens steht am Wechselpunkt oder auf der geschriebenen Schwenkhöhe: erst X/Y.


def weiter_nach(davor, danach, s_, info_):
    """Die Adressen der ersten zwei Fahrten in `danach`, mit demselben Werkzeug nach `davor`."""
    zeilen_ = pp.programm([davor, danach], s_, info_, "Block").zeilen
    ab_ = max(i for i, z_ in enumerate(zeilen_) if danach.name in z_)
    if s_.dialekt != "klartext":  # hinter den Rundachsen – davor fährt Siemens ins Freie
        ab_ = max([ab_, *(i for i, z_ in enumerate(zeilen_) if re.match(r"G0 [ABC]", z_))])
    saetze_ = (re.sub(r"^\d+ ", "", z_) for z_ in zeilen_[ab_ + 1 :])
    fahrten_ = [z_ for z_ in saetze_ if re.match(r"(G0|L) ", z_) and not re.search("SUPA|M91", z_)]
    return ["".join(a for a in "XYZ" if re.search(rf" {a}[-+]?\d", z_)) for z_ in fahrten_[:2]]


ohne_punkt = pp.Maschineninfo("5-Achs")
laengs_z = dataclasses.replace(zwei[1], name="Senkrecht")
for kennung in ("heidenhain", "heidenhain_tnc640"):
    s_a = pp.steuerung(kennung, {"marken": False})
    for info_a in (nur_oben, ohne_punkt):
        for davor in am_kopf:
            for danach in (weiter, laengs_z):
                wege = weiter_nach(davor, danach, s_a, info_a)
                pruefe(wege == ["Z", "XY"], f"{kennung}, {davor.name} → {danach.name}: {wege}")
        for davor in zwei:
            wege = weiter_nach(davor, weiter, s_a, info_a)
            pruefe(wege == ["XY", "Z"], f"{kennung}, Tisch {davor.name} → Weiter: {wege}")
s_a = pp.steuerung("siemens", {"marken": False})
for davor in am_kopf:
    wege = weiter_nach(davor, weiter, s_a, nur_oben)
    pruefe(wege == ["XY", "Z"], f"siemens, {davor.name} → Weiter vom Wechselpunkt: {wege}")
    wege = weiter_nach(davor, weiter, s_a, ohne_punkt)
    # Vor den Rundachsen steht dort „G0 Z<Schwenkhöhe>“: Z ist oben, also erst hinüber.
    pruefe(wege == ["XY", "Z"], f"siemens, {davor.name} → Weiter ohne Wechselpunkt: {wege}")
# Am Kopf dreht sich das Werkzeug: Nicht der Nullpunkt, die Werkzeuglänge steckt in den Punkten.
nummer_k = int(op.ToolController.ToolNumber)
lage_k = el.lage(kopf_m, {a.buchstabe: 30.0 for a in kopf_m.rundachsen})
pruefe(lage_k.kopf and not lage_k.achsen and lage_k.laenge > 0, f"Lage am Kopf: {lage_k}")
for abschnitt_k in am_kopf:
    abschnitt_k.schwenkung.lage = lage_k
text_k = pp.programm(am_kopf, lcnc_l, nur_oben, "Block").text
pruefe(
    f"T{nummer_k} {lage_k.laenge:.3f}" in text_k and "Ebenen ohne Schwenkzyklus" not in text_k,
    f"Kopf am Schwenkkopf: {text_k.splitlines()[:12]}",
)
pruefe(not el.hinweis(grundjob, am_kopf, lcnc_l), "Schwenkkopf: Hinweis zum Nullpunkt")
FreeCAD.closeDocument(kopf_asm.Document.Name)
FreeCAD.setActiveDocument(doc.Name)
# Heidenhain (iTNC 530, TNC 640): PLANE SPATIAL – der Nullpunkt auf den Ursprung der Ebene
# (Zyklus 7), die Raumwinkel SPA/SPB/SPC um X, Y, Z maschinenfest; Rz(SPC)·Ry(SPB)·Rx(SPA)·Z ist
# die Normale der Ebene. Am Ende PLANE RESET und der Nullpunkt zurück; nachgelesen ohne Befund.
from camaddon import klartext as kt  # noqa: E402

for kennung in ("heidenhain", "heidenhain_tnc640"):
    s_h = pp.steuerung(kennung)
    programm_h = pp.programm(teile, s_h, info, "Block")
    zeilen = programm_h.zeilen
    plane = [z for z in zeilen if z.split(" ", 1)[-1].startswith("PLANE SPATIAL")]
    nullpunkt = [z for z in zeilen if "CYCL DEF 7.1 X" in z]
    pruefe(len(plane) == 1 and len(nullpunkt) == 2, f"{kennung}: {plane} {nullpunkt}")
    if plane:
        werte = {
            w[:3]: float(w[3:])
            for w in plane[0].split()
            if w[:3] in ("SPA", "SPB", "SPC") and w[3:4] in ("+", "-")
        }
        r = (
            FreeCAD.Rotation(V(0, 0, 1), werte["SPC"])
            .multiply(FreeCAD.Rotation(V(0, 1, 0), werte["SPB"]))
            .multiply(FreeCAD.Rotation(V(1, 0, 0), werte["SPA"]))
        )
        normale_h = r.multVec(V(0, 0, 1))
        soll_n = e.Rotation.multVec(V(0, 0, 1))
        pruefe(
            (normale_h - soll_n).Length < 1e-4 and "SPA+30.000" in plane[0] and " SEQ" in plane[0],
            f"{kennung}: {plane[0]!r} → {normale_h}, Ebene {soll_n}",
        )
        x0 = f"X{kt.zahl(e.Base.x)}"
        pruefe(x0 in nullpunkt[0], f"{kennung}: Nullpunkt {nullpunkt[0]!r} ohne {x0}")
    pruefe(
        any(z.split(" ", 1)[-1].startswith("PLANE RESET") for z in zeilen)
        and nullpunkt[-1].endswith("CYCL DEF 7.1 X+0.000"),
        f"{kennung}: nicht zurück: {zeilen[-12:]}",
    )
    befunde, _saetze = pp.nachlesen(programm_h, s_h, info)
    pruefe(not befunde, f"{kennung}: nachgelesen {[(b.art, b.satz) for b in befunde[:3]]}")

# Gegenprobe (W-041; Manuel, 2026-10-25: „das die auch wirlich alles richtig ausgeben … bei jedem
# post prozessor“): jeder Satz im Vorschub wie in der Operation – mit Zyklus (Siemens CYCLE800,
# Fanuc G68.2) in Koordinaten der Ebene, ohne mit der Drehung der Ebene gerechnet (gesamt.punkt).
# Ein Bogen darf ohne Zyklus in Geraden stehen (er liegt dann schräg zu XY).
_BEWEGUNG = {"0": "G0", "00": "G0", "1": "G1", "01": "G1", "2": "G2", "02": "G2", "3": "G3",
             "03": "G3"}  # fmt: skip


def lagen_job(abschnitte):
    """[(Art, X, Y, Z)] nach jedem Satz im Vorschub der Operationen (modal; eine Gerade ohne Weg
    lässt der Postprozessor weg)."""
    pos, aus = dict.fromkeys("XYZ"), []
    for a in abschnitte:
        for b in a.befehle:
            name, werte = (b.Name, b.Parameters) if hasattr(b, "Name") else b
            vorher = dict(pos)
            pos.update({k: float(werte[k]) for k in "XYZ" if k in werte})
            art = _BEWEGUNG.get(name.upper().lstrip("G"), "")
            bewegt = art in ("G2", "G3") or (art == "G1" and pos != vorher)
            if bewegt and None not in pos.values():
                aus.append((art, pos["X"], pos["Y"], pos["Z"]))
    return aus


def lagen_programm(zeilen):
    """Dasselbe aus dem G-Code, wie die Steuerung ihn liest: modal, ohne Kommentare, Marken,
    Maschinenkoordinaten (SUPA, G53) und Zyklen."""
    pos, art, aus = dict.fromkeys("XYZ"), "G0", []
    for z in zeilen:
        z = re.sub(r"\([^)]*\)", "", z).split(";", 1)[0].strip().upper()
        z = re.sub(r"^N\d+\s*", "", z)
        if not z or "SUPA" in z or "CYCLE" in z or z.endswith(":") or z.startswith("G68.2"):
            continue
        if re.search(r"\bG53\b", z):
            continue
        for code in re.findall(r"\bG(\d+)\b", z):
            art = _BEWEGUNG.get(code, art)
        vorher = dict(pos)
        for k, v in re.findall(r"\b([XYZ])(-?\d+\.?\d*)", z):
            pos[k] = float(v)
        woerter = re.search(r"\b[XYZIJK]-?\d", z)
        bewegt = art in ("G2", "G3") or (art == "G1" and pos != vorher)
        if woerter and bewegt and None not in pos.values():
            aus.append((art, pos["X"], pos["Y"], pos["Z"]))
    return aus


def in_folge_lagen(soll, ist):
    """Die größte Abweichung, wenn jede Lage des Jobs in derselben Folge im Programm steht (nach
    einem Bogen dürfen Zwischenpunkte stehen, eine Gerade ist der nächste Satz) – sonst None."""
    k, weit = 0, 0.0
    for i, p in enumerate(soll):
        bis = len(ist) if p[0] != "G1" else min(k + 1, len(ist))
        while k < bis and max(abs(a - b) for a, b in zip(p[1:], ist[k][1:], strict=True)) > 0.0015:
            k += 1
        if k >= bis:
            return None, i
        weit = max(weit, max(abs(a - b) for a, b in zip(p[1:], ist[k][1:], strict=True)))
        k += 1
    return weit, len(soll)


lagen_soll = lagen_job(teile)
for kennung, aenderung in (
    ("siemens", {}),
    ("fanuc", {"schwenkzyklus": True}),
    ("siemens", {"schwenkzyklus": False}),
    ("fanuc", {}),
    ("linuxcnc", {}),
    ("haas", {}),
    ("mazak", {}),
    ("mach", {}),
):
    # Satz für Satz: ohne „Kurze Geraden zu Bögen fassen“ (seit 0.364.0 an – mit Schwenkzyklus
    # fasst das Programm sonst die Ketten der Ebene; das prüft der Block darunter).
    s_g = pp.steuerung(kennung, {**aenderung, "boegen": False})
    mit_zyklus = bool(s_g.schwenkzyklus and s_g.schwenken)
    soll_l = [p if mit_zyklus else (p[0], *gesamt.punkt(list(p[1:]))[:3]) for p in lagen_soll]
    if not mit_zyklus:
        soll_l = [(("G1" if p[0] == "G1" else "G2"), *p[1:]) for p in soll_l]
    ist_l = lagen_programm(pp.programm(teile, s_g, info, "Block").zeilen)
    weit, bis = in_folge_lagen(soll_l, ist_l)
    pruefe(
        weit is not None and (not mit_zyklus or len(ist_l) == len(soll_l)),
        f"Gegenprobe {kennung} {aenderung}: Satz {bis + 1} von {len(soll_l)} fehlt "
        f"({len(ist_l)} im Programm) {soll_l[bis:bis + 1]}",
    )
# Mit dem Haken (vorbelegt) und Schwenkzyklus: weniger Sätze, nachgelesen ohne Befund – die Bögen
# stehen in den Koordinaten der Ebene.
for kennung, aenderung in (("siemens", {}), ("fanuc", {"schwenkzyklus": True})):
    s_b = pp.steuerung(kennung, aenderung)
    programm_b = pp.programm(teile, s_b, info, "Block")
    befunde_b, _saetze = pp.nachlesen(programm_b, s_b, info)
    pruefe(
        s_b.boegen and len(lagen_programm(programm_b.zeilen)) < len(lagen_soll) and not befunde_b,
        f"gefasst {kennung}: {len(lagen_programm(programm_b.zeilen))} Sätze, "
        f"Befunde {[(b.art, b.satz) for b in befunde_b[:3]]}",
    )
daneben = [(p[0], p[1] + 0.01, *p[2:]) for p in lagen_soll]
pruefe(in_folge_lagen(daneben, lagen_programm(siemens))[0] is None, "Gegenprobe: 0,01 mm übersehen")
print(f"3+2 Gegenprobe: {len(lagen_soll)} Vorschubsätze, acht Steuerungen")

# Mit Wechselpunkt Z in MKS (ganz oben) schwenkt die Maschine dort – nicht erst wieder hinunter
# auf die Schwenkhöhe, weder hin noch zurück.
oben = pp.Maschineninfo("5-Achs")
oben.wechselpunkt = {"Z": 150.0}
zeilen = pp.programm(teile, pp.steuerung("linuxcnc"), oben, "Block").zeilen
davor = [
    next(v for v in reversed(zeilen[:k]) if v.startswith(("G0", "G1", "G53")))
    for k, z in enumerate(zeilen)
    if z.startswith("G0 A")
]
pruefe(
    len(davor) == 2 and all(z == "G53 G0 Z150.000" for z in davor),
    f"mit Wechselpunkt vor dem Schwenken: {davor}",
)

# --- F4: auf der Maschine prüfen – an allen drei 5-Achs-Beispielen ---------------------------------
from camaddon import abfahren as ab  # noqa: E402

for bauplan, schwenkachse in (
    (beispielmaschine.fuenfachs_tisch_tisch, "A1"),
    (beispielmaschine.fuenfachs_kopf_tisch, "B1"),
    (beispielmaschine.fuenfachs_kopf_kopf, "A1"),
):
    name = bauplan.__name__
    asm, ma = bauplan()
    p = rw.Pruefung(asm, ma)
    null = rw.nullpunkt(grundjob)
    pruefe(rw.nullpunkt(planjob) == null, "Nullpunkt der Ebene nicht der des Grundjobs")
    pruefe(rw.grundjob_von(planjob) is grundjob, "grundjob_von")
    ergebnis = p.pruefe_job(planjob, null)
    pruefe(
        not [h for h in ergebnis.hinweise if "Ebene" in h or "Rundachsen" in h],
        f"{name}: Prüfen der Ebene: {ergebnis.hinweise}",
    )
    schwenk = [b for b in ergebnis.bereiche if b.name == schwenkachse]
    pruefe(
        schwenk and nahe(max(abs(schwenk[0].von), abs(schwenk[0].bis)), NEIGUNG, 1e-4),
        f"{name}: {[(b.name, b.von, b.bis) for b in ergebnis.bereiche]}",
    )
    fahrt = ab.abfahrt(p, grundjob, null)
    nummer = next(i for i, o in enumerate(fahrt.operationen) if o.name == op.Label)
    punkte = fahrt.am_werkstueck()
    zurueck_in_ebene = e.inverse()
    tiefste = math.inf
    anzahl = 0
    for station, am in zip(fahrt.stationen, punkte, strict=True):
        if station.operation != nummer or station.ziel or station.eilgang:
            continue
        if station.stellungen is None:
            continue
        lokal = zurueck_in_ebene.multVec(V(*am))
        tiefste = min(tiefste, lokal.z)
        anzahl += 1
    pruefe(anzahl > 50, f"{name}: {anzahl} Stationen im Vorschub")
    pruefe(tiefste > -1e-6, f"{name}: die Spitze {tiefste:.4f} mm unter der Schräge")
    # Der erste Satz im Vorschub der Operation: am gedrehten Werkstück genau dort, wo die Bahn
    # der Ebene ihn hat – durch den Grundjob, die Rundachsen und die Linearachsen ohne TCPM.
    erster_lokal = [float(erster.Parameters.get(k, 0.0)) for k in "XYZ"]
    soll = e.multVec(V(*erster_lokal))
    pruefe(
        any(math.dist(am, soll) < 1e-5 for am in punkte),
        f"{name}: erster Satz am Werkstück nicht bei {soll}",
    )
    FreeCAD.closeDocument(asm.Document.Name)
FreeCAD.closeDocument(doc.Name)

# --- F6: was der Grundjob weggefräst hat, kennt die Ebene ------------------------------------------
doc = FreeCAD.newDocument("Vorher")
objekt = doc.addObject("Part::Feature", "Block")
objekt.Shape = teil
doc.recompute()
grundjob = PathJob.Create("Job", [objekt])
grundjob.Stock.ExtZpos = 3.0
doc.recompute()
planjob = sw.lege_an(grundjob, schraege)
tc = js.controller_ohne_transaktion(doc, planjob, fraeser, einsatz)
doc.recompute()
op_ebene = ra.lege_an(planjob, tc, einsatz.ap, einsatz.ae, flaechen=[schraege])
doc.recompute()
vorher = mst.fuer(planjob, vor=op_ebene)  # vor dem Räumen der Schräge
zeit_vorher = ra.rechne(op_ebene, planjob, planjob.Model.Group, 902.0, 270.0).zeit
# Der Grundjob räumt die Oberseite (z 40): Über der Schräge fehlen dann 3 mm Rohteil.
oben = next(
    f"Face{i + 1}"
    for i, f in enumerate(vr.modell(grundjob).Shape.Faces)
    if sw.aussennormale(f) is not None
    and nahe(f.BoundBox.ZMin, 40.0)
    and nahe(f.BoundBox.ZMax, 40.0)
)
tc_g = js.controller_ohne_transaktion(doc, grundjob, fraeser, einsatz)
doc.recompute()
ra.lege_an(grundjob, tc_g, einsatz.ap, einsatz.ae, flaechen=[oben])
doc.recompute()
stand_grund = mst.fuer(grundjob)
nachher = mst.fuer(planjob, vor=op_ebene)
pruefe(nachher is not None and nachher.kennung != vorher.kennung, "Kennung der Ebene gleich")
if nachher is not None and stand_grund is not None:
    endlich = np.isfinite(nachher.quader.h) & np.isfinite(vorher.quader.h)
    pruefe(
        np.all(nachher.quader.h[endlich] <= vorher.quader.h[endlich] + 1e-9),
        "die Ebene sieht mehr Material als vorher",
    )
    weniger = float(np.max(vorher.quader.h[endlich] - nachher.quader.h[endlich]))
    pruefe(weniger > 1.0, f"die Ebene sieht nicht, was der Grundjob weggeräumt hat: {weniger:.2f}")
    # Stichprobe: knapp unter der Oberkante der Ebene steht im Grundjob Material, darüber nicht
    # (2,5 mm: Am Rand des Rasters zählt die nächste Zelle mit – lieber Material sehen; an der
    # Stirnseite des Rohteils liegt „darüber“ schräg vor ihm).
    xs, ys = np.meshgrid(nachher.quader.x, nachher.quader.y, indexing="ij")
    wahl = np.flatnonzero(np.isfinite(nachher.quader.h).ravel())[::97]
    unter = über = 0
    for k in wahl:
        x_, y_, h_ = xs.ravel()[k], ys.ravel()[k], nachher.quader.h.ravel()[k]
        for dz, zaehle in ((-0.5, "unter"), (2.5, "über")):
            p_ = e.multVec(V(x_, y_, h_ + dz))
            drin = mst._im_stand(stand_grund, np.array([[p_.x, p_.y, p_.z]]))[0]
            if zaehle == "unter" and drin:
                unter += 1
            if zaehle == "über" and not drin:
                über += 1
    pruefe(unter >= 0.95 * len(wahl), f"unter der Oberkante: {unter} von {len(wahl)} im Material")
    pruefe(über >= 0.95 * len(wahl), f"über der Oberkante: {über} von {len(wahl)} frei")
zeit_nachher = ra.rechne(op_ebene, planjob, planjob.Model.Group, 902.0, 270.0).zeit
pruefe(
    zeit_nachher < zeit_vorher, f"Räumen der Schräge: {zeit_vorher:.2f} → {zeit_nachher:.2f} min"
)
print(f"Räumen der Schräge nach dem Grundjob: {zeit_vorher:.2f} → {zeit_nachher:.2f} min")
FreeCAD.closeDocument(doc.Name)

# --- Bohren auf der Schräge: FreeCADs Bohr-Operation im Job der Ebene ----------------------------
from camaddon import bohren as bh  # noqa: E402
from camaddon import bohrung_bahn as bb  # noqa: E402

ORT = V(50.0, 13.0, 0.0)  # in der Ebene
loch = Part.makeCylinder(4.25, 30.0, V(ORT.x, ORT.y, -15.0)).fuse(
    Part.makeCone(
        0.0,
        4.25,
        4.25 / math.tan(math.radians(59.0)),
        V(ORT.x, ORT.y, -15.0 - 4.25 / math.tan(math.radians(59.0))),
    )
)
loch.Placement = e.multiply(loch.Placement)
mit_loch = teil.cut(loch).removeSplitter()
b85 = wz.Werkzeug(
    nummer=2, name="HSS 8,5", art=wz.BOHRER, durchmesser=8.5, schneiden=2, schneidenlaenge=60.0,
    spitzenwinkel=118.0, schneidstoff=wz.HSS,
)  # fmt: skip
b85.schnittwerte[wz.ALLE] = [wz.Einsatz(art=wz.BOHREN, vc=25.0, fz=0.1)]
ue.uebergeben(wz.Bibliothek([fraeser, b85]))
doc = FreeCAD.newDocument("Bohren")
objekt = doc.addObject("Part::Feature", "Block")
objekt.Shape = mit_loch
doc.recompute()
grundjob = PathJob.Create("Job", [objekt])
grundjob.Stock.ExtZpos = 1.0
doc.recompute()
pruefe(not bb.bohrungen(vr.modell(grundjob).Shape), "die schräge Bohrung im Grundjob als Bohrung")
planjob = sw.lege_an(grundjob, schraege)
klon = vr.modell(planjob)
bohrungen = bb.bohrungen(klon.Shape)
pruefe(len(bohrungen) == 1, f"Bohrungen in der Ebene: {[b.name for b in bohrungen]}")
if bohrungen:
    tc = js.controller_ohne_transaktion(doc, planjob, b85, b85.schnittwerte[wz.ALLE][0])
    bohr_op = bh.lege_an(planjob, tc, [bohrungen[0].name])
    doc.recompute()
    zyklen = [c for c in bohr_op.Path.Commands if c.Name in ("G81", "G83")]
    pruefe(
        len(zyklen) == 1
        and nahe(zyklen[0].Parameters["X"], ORT.x, 1e-3)
        and nahe(zyklen[0].Parameters["Y"], ORT.y, 1e-3)
        and zyklen[0].Parameters["Z"] < -15.0,
        f"Bohren in der Ebene: {[c.toGCode() for c in zyklen]}",
    )
    teile = pp.abschnitte(grundjob, nc_je_op)
    lcnc = pp.programm(teile, pp.steuerung("linuxcnc"), pp.Maschineninfo("5-Achs"), "B").zeilen
    soll = teile[0].schwenkung.gesamt().punkt((ORT.x, ORT.y, float(zyklen[0].Parameters["Z"])))
    pruefe(
        any(z.startswith(("G81", "G83")) and f"X{soll[0]:.3f} Y{soll[1]:.3f}" in z for z in lcnc),
        f"LinuxCNC: Bohrzyklus nicht gerechnet ({soll}): {[z for z in lcnc if z.startswith('G8')]}",
    )
    # Am Schwenkkopf (Kopf/Kopf) liegt die Ebene im Programm nicht in XY: der Bohrzyklus
    # ausgeschrieben. Mit der Maschine je Werkzeug (seine Länge) stehen im Programm dieselben
    # Sätze, die „Auf der Maschine prüfen“ fährt – und die Spitze erreicht am gedrehten
    # Werkstück den Grund der Bohrung.
    asm, ma = beispielmaschine.fuenfachs_kopf_kopf()
    p = rw.Pruefung(asm, ma)
    null = rw.nullpunkt(grundjob)
    bib = wz.Bibliothek([fraeser, b85])

    def je_op(o):
        t = o.ToolController
        return sw.Maschine(p, p.werkzeugaufnahme(t.ToolNumber), rw.einspannung(t, bib), null)

    teile_kopf = pp.abschnitte(grundjob, je_op)
    abschnitt = next(t for t in teile_kopf if t.name == bohr_op.Label)
    pruefe(not abschnitt.schwenkung.in_xy(), "Kopf/Kopf: die Ebene im Programm in XY")
    kopf = pp.programm(teile_kopf, pp.steuerung("linuxcnc"), pp.Maschineninfo("5-Achs"), "B")
    pruefe(
        not any(z.startswith(("G81", "G83")) for z in kopf.zeilen)
        and not any("Bohr" in h for h in kopf.hinweise),
        f"Kopf/Kopf: {kopf.hinweise}, {[z for z in kopf.zeilen if z.startswith('G8')]}",
    )
    im_programm = sw.befehle_ohne_zyklus(abschnitt.befehle, abschnitt.schwenkung)
    gefahren = p.befehle(bohr_op, planjob, p.werkzeugaufnahme(2), rw.einspannung(tc, bib), null)
    pruefe(
        [c.Name for c in im_programm] == [c.Name for c in gefahren]
        and all(
            nahe(a.Parameters.get(k, 0.0), b.Parameters.get(k, 0.0), 1e-9)
            for a, b in zip(im_programm, gefahren, strict=True)
            for k in "XYZAC"
        ),
        "Kopf/Kopf: Programm und Prüfen fahren verschieden",
    )
    fahrt = ab.abfahrt(p, grundjob, null, bib)
    nummer = next(i for i, o in enumerate(fahrt.operationen) if o.name == bohr_op.Label)
    grund = e.multVec(V(ORT.x, ORT.y, float(zyklen[0].Parameters["Z"])))
    am_teil = [
        am for s, am in zip(fahrt.stationen, fahrt.am_werkstueck(), strict=True)
        if s.operation == nummer
    ]  # fmt: skip
    pruefe(
        am_teil and min(math.dist(am, grund) for am in am_teil) < 1e-4,
        f"Kopf/Kopf: die Spitze nicht am Grund {grund}",
    )
    FreeCAD.closeDocument(asm.Document.Name)
# Statt der Schräge die Wand der Bohrung angeklickt: dieselbe Ebene, die Bohrung darin senkrecht.
wand_im_grundjob = wand(vr.modell(grundjob).Shape)
ueber_wand = sw.lege_an(grundjob, wand_im_grundjob)
doc.recompute()
pruefe(
    ueber_wand.Ebene.isSame(planjob.Ebene, 1e-6) and ueber_wand.Rundachsen == planjob.Rundachsen,
    f"über die Wand: {ueber_wand.Ebene} statt {planjob.Ebene}",
)
pruefe(len(bb.bohrungen(vr.modell(ueber_wand).Shape)) == 1, "über die Wand: keine Bohrung")
FreeCAD.closeDocument(doc.Name)

if fehler:
    raise AssertionError("\n".join(fehler))
print("OK", os.path.basename(__file__))
