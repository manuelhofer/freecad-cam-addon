# Prüft 4 Achsen „C in geschwenkter Lage“ an der Beispiel-5-Achs Tisch/Tisch (Manuel, 2026-11-15:
# „wenn man so etwas auf einem tisch bearbeitetet spand man das meistens am mantel in ein drei
# backenfutter senkrcht zum tisch ! … und meist relativ mittig“): Das Rohr steht im Dreibackenfutter
# mitten auf dem Rundtisch, A schwenkt fest um 90°, C dreht das Rohr, das Werkzeug kommt von oben.
#
# Rohr Ø 60/50 × 120 mit der Kurvennut 12 breit über 200° (wie test_vierachs_kurvennut, mit dem
# Fräser selbst geschnitten), „Plan indexiert“ mit T1 Ø 8 (ER32, HSK-A63). Geprüft: von_maschine
# bietet „C, A auf 90°“ zuerst an und A zuletzt; die Stange steht auf dem Futter mittig auf C; die Bahn
# bleibt im Job (C, kein A – so zeigt FreeCAD sie richtig); die Maschine fährt A fest und C – mit
# eigener Kinematik nachgemessen trifft die Spitze die Bahn; das Programm (Siemens, Heidenhain)
# schwenkt erst hoch über Stange und Futter, dann A, und am Ende zurück; mit dem Haken „Rohr
# ungeschwenkt einrichten“ (vorbelegt an) unter TRAORI bzw. M128 / FUNCTION TCPM – das Programm
# Satz für Satz gelesen und die Transformation selbst ausgeführt trifft die Spitze die Bahn, auch
# mit dem Rohr 5 mm neben C und tiefer gespannt (Manuel, 2026-11-21); ohne Maschine geht die
# Operation nicht ins Programm; Kollision und Rest: nichts berührt sich, nirgends ins Teil; das
# Futter zählt in der Kollision (Gegenprobe mit Backen bis an die Nut).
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

from camaddon import abfahren as ab
from camaddon import beispielmaschine as bm
from camaddon import einrichtblatt as eb
from camaddon import kollision as kb
from camaddon import maschine as m
from camaddon import postprozessor as pp
from camaddon import reichweite as rw
from camaddon import restmaterial as rm
from camaddon import schwenken as sw
from camaddon import spannung, sprache
from camaddon import vierachs_achsen as va
from camaddon import vierachs_operation as vo
from camaddon import vierachs_plan as vplan
from camaddon import vierachs_planbahn as vp
from camaddon import vierachs_rohteil as vr
from camaddon import werkzeuge as wz

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


sprache.setze_sprache("de")
V = FreeCAD.Vector
RA, RI, LANG = 30.0, 25.0, 120.0
BREITE, WINKEL, A0, A1 = 12.0, 200.0, 45.0, 85.0


def mitte(phi_grad):
    return A0 + (A1 - A0) * 0.5 * (1.0 - math.cos(math.pi * phi_grad / WINKEL))


def strahl(phi_grad):
    p = math.radians(phi_grad)
    return V(0, math.cos(p), math.sin(p))


rohr = Part.makeCylinder(RA, LANG, V(), V(1, 0, 0)).cut(
    Part.makeCylinder(RI, LANG, V(), V(1, 0, 0))
)
schnitte = [
    Part.makeCylinder(BREITE / 2.0, 11.0, V(mitte(f), 0, 0) + strahl(f) * (RI - 3.0), strahl(f))
    for f in np.linspace(0.0, WINKEL, 101)
]
form = rohr.cut(schnitte[0].fuse(schnitte[1:]))

# --- Die Stangenachsen der Tisch/Tisch: „C, A auf 90°“ vorn, A zuletzt -----------------------
asm, ma = bm.fuenfachs_tisch_tisch()
achsen = va.von_maschine(asm, ma)
print(ascii(f"Achsen: {[(a.buchstabe, va.schwenk_text(a), a.anzeige) for a in achsen]}"))
achse = achsen[0]
pruefe(
    achse.buchstabe == "C" and achse.schwenk == (("A", 90.0),) and achse.laengs == V(0, 0, 1),
    f"zuerst: {achse}",
)
# A +90 (wie das Gelenk) neigt den Rundtisch nach vorn: Dorthin kommt der Kopf weiter (Y −200 von
# der Mitte aus 250 mm, nach hinten 200 mm). Im Job kommt das Werkzeug dann aus +Y.
pruefe(va.radial(achse) == V(0, 1, 0) and achse.quer, f"Werkzeug aus {va.radial(achse)}")
pruefe(achse.anzeige == "A −90°", f"an der Steuerung: {achse.anzeige!r}")  # DIN: umgedreht
pruefe([a.buchstabe for a in achsen[1:]] == ["C", "A"], f"danach: {achsen[1:]}")
pruefe(not any(a.schwenk for a in achsen[1:]), "geschwenkt doppelt")
asm_kt, ma_kt = bm.fuenfachs_kopf_tisch()  # Kopf/Tisch: C ohne Schwenken, wie bisher
pruefe(
    [(a.buchstabe, a.schwenk) for a in va.von_maschine(asm_kt, ma_kt)] == [("C", ())],
    "Kopf/Tisch bekommt eine geschwenkte Lage",
)
FreeCAD.closeDocument(asm_kt.Document.Name)

# --- Job: das Rohr im Futter auf dem Rundtisch ---------------------------------------------------
doc = FreeCAD.newDocument("RohrGeschwenkt")
teil = doc.addObject("Part::Feature", "Rohr")
teil.Shape = form
doc.recompute()
stirn = next(
    f for f in form.Faces if vr.ist_eben(f) and (vr.aussennormale(f) - V(1, 0, 0)).Length < 1e-9
)
lage = vr.berechne(form, stirn, achse, durchmesser=60)
job = vr.richte_ein(doc, teil, lage, vr.Stange(60.0), achse)
pruefe(vr.im_tischfutter(job) and vr.schwenk_text(job) == "A90", "nicht im Tischfutter")
tc = job.Tools.Group[0]
tc.Tool.Diameter = 8
tc.ToolNumber = 1
tc.HorizFeed = "800 mm/min"
tc.SpindleSpeed = 6000
bib = wz.Bibliothek()
halter = bib.neuer_halter("er32", None, "HSK-A63")
t1 = bib.neues_werkzeug()
t1.nummer, t1.durchmesser, t1.laenge_spindelnase, t1.halter = 1, 8.0, 125.0, halter.kennung
t1.schneidenlaenge = 25.0
modell = vr.modell(job).Shape
alle = [f"Face{i + 1}" for i in range(len(modell.Faces))]
nut = vp.kurvennuten(modell, tuple(achse.laengs), tuple(va.radial(achse)), alle)[0]
op = vplan.lege_an(job, tc, achse, 4.0, 2.0, aufmass=0.0, flaechen=list(nut.namen))
doc.recompute()
befehle = list(op.Path.Commands)
achsen_der_bahn = {k for b in befehle for k in b.Parameters}
# Gerechnet wie das Gelenk (A90), gezeigt wie die Steuerung (A −90°) – wie in der Liste.
pruefe(
    op.SchwenkGelenk == "A90"
    and op.Schwenkstellung == "A −90°"
    and op.Werkzeugrichtung == V(0, 1, 0),
    f"Operation: {op.SchwenkGelenk!r} {op.Schwenkstellung!r} {op.Werkzeugrichtung}",
)
pruefe("C" in achsen_der_bahn and "A" not in achsen_der_bahn, f"Bahn: {achsen_der_bahn}")
# Vorn in der Bahn: Nur über „Programm schreiben“ des Addons ist sie ein Maschinenprogramm.
pruefe(
    any(b.Name.startswith(vo.KOMMENTAR_GESCHWENKT) and "[A -90]" in b.Name for b in befehle[:3]),
    f"Bahn ohne Kommentar vorn: {[b.Name for b in befehle[:3]]}",
)

p = rw.Pruefung(asm, ma)
nullpunkt = rw.nullpunkt(job, p)
ws = p.werkstueckaufnahme
c1 = next(a for a in p.kette.achsen if p.programmbuchstabe(a) == "C")
richtung, ursprung = p.verfahren.achslage(c1)
null_asm = p._lage(ws).multiply(FreeCAD.Placement(nullpunkt, FreeCAD.Rotation())).Base
neben = (null_asm - ursprung) - richtung * (null_asm - ursprung).dot(richtung)
unten = nullpunkt.z + job.Stock.Placement.Base.z  # das hintere Ende der Stange über dem Rundtisch
futter_d, futter_h = spannung.futter_masse(RA)
print(ascii(f"Nullpunkt {tuple(nullpunkt)}, Stange {unten:.1f} über dem Tisch, Futter {futter_d}"))
pruefe(neben.Length < 1e-6, f"Die Stange steht {neben.Length:.3f} mm neben C")
pruefe(abs(unten - futter_h) < 1e-6, f"Die Stange beginnt {unten} über dem Tisch")
futter = spannung.schraubstock(job)
pruefe(
    futter is not None
    and abs(futter.BoundBox.ZMin - (job.Stock.Placement.Base.z - futter_h)) < 1e-6,
    "kein Futter unter der Stange",
)

# --- Die Maschine fährt A fest, C dreht: eigene Kinematik ---------------------------------------
aufnahme = p.werkzeugaufnahme(1)
eins = rw.einspannung(tc, bib)
gefahren = p.befehle(op, None, aufnahme, eins, nullpunkt)
bewegt = [b for b in gefahren if b.Name in ("G0", "G1")]
pruefe(
    set(bewegt[0].Parameters) == {"Z"}
    and set(bewegt[1].Parameters) == {"X", "Y"}
    and bewegt[2].Parameters == {"A": 90.0},
    f"vor der Bahn: {[(b.Name, b.Parameters) for b in bewegt[:3]]}",
)
verfahren = p.verfahren
linear, dreh = p.achsen_fuer(aufnahme)
rund = {p.programmbuchstabe(a): a for a in dreh if p.programmbuchstabe(a)}


def spitze_im_job(null):
    """Die Spitze im Teil (Job am Nullpunkt `null` an der Werkstückaufnahme, mit dem Tisch)."""
    welt = m.globale_platzierung(aufnahme.Lcs).multVec(eins.spitze())
    job_welt = m.globale_platzierung(ws.Lcs).multiply(FreeCAD.Placement(null, FreeCAD.Rotation()))
    return job_welt.inverse().multVec(welt)


def jacobi(null):
    """Je Linearachse 1 mm: wie die Spitze im Teil fährt (bei den Rundachsen, wie sie stehen)."""
    s0, spalten = spitze_im_job(null), []
    for a in linear:
        verfahren.setze(a, verfahren.stellung(a) + 1.0, grenzen=False)
        spalten.append(tuple(spitze_im_job(null) - s0))
        verfahren.setze(a, verfahren.stellung(a) - 1.0, grenzen=False)
    return np.array(spalten).T, s0


def mit_c(liste):
    stand, aus = {}, []
    for b in liste:
        stand.update({k: float(v) for k, v in b.Parameters.items() if k in "XYZABC"})
        if "C" in b.Parameters and b.Name in ("G0", "G1"):
            aus.append(dict(stand))
    return aus


def neben_der_bahn(
    saetze, null, nach_dem_schwenken=True, versatz=(0.0, 0.0, 0.0), ursprung=(0.0, 0.0, 0.0)
):
    """So weit (mm) steht die Spitze höchstens neben der Bahn, wenn die Maschine `saetze` fährt
    und das Teil am Nullpunkt `null` sitzt – eingerichtet wie der Einrichter: nach dem Schwenken
    (A fest, C 0) die Spitze an die Stirn auf der Achse (G54), oder bei A 0 (`versatz` dazu: so
    rechnete das Programm bis zum Fund des Zweiflers). Ohne TCPM: X, Y, Z sind die Linearachsen
    ab G54, je 1 mm wie die Spitze bei A 0 C 0 im Teil fährt; A und C wie das Gelenk.
    `ursprung`: der Punkt im Job, an dem G54 eingerichtet ist (mit dem Schwenkzyklus: ungeschwenkt
    an der Stirn der Stange – die Steuerung schwenkt ihn mit: so weit fährt sie die Linearachsen,
    dass die Spitze nach dem Schwenken an ihm steht, gerechnet mit der Kinematik der Maschine)."""
    verfahren.grundstellung()
    start = np.array([verfahren.stellung(a) for a in linear])
    j0, _s = jacobi(null)  # X, Y, Z im Programm: wie bei Rundachsen 0
    if nach_dem_schwenken:
        for buchstabe, wert in achse.schwenk:
            verfahren.setze(rund[buchstabe], wert, grenzen=False)
    js, s = jacobi(null)
    ziel = np.array(ursprung) - np.array(tuple(s))
    g54 = start + np.linalg.lstsq(js, ziel, rcond=None)[0]  # Spitze am Ursprung
    paare = list(zip(mit_c(befehle), mit_c(saetze), strict=True))
    groesste = 0.0
    for bahn, programm in paare[:: max(1, len(paare) // 15)]:
        punkt = np.array([programm.get(x, 0.0) for x in "XYZ"]) + np.array(versatz)
        wege = g54 + np.linalg.solve(j0, punkt)
        verfahren.grundstellung()
        for a, w in zip(linear, wege, strict=True):
            verfahren.setze(a, w, grenzen=False)
        for buchstabe, a in rund.items():
            verfahren.setze(a, programm.get(buchstabe, 0.0), grenzen=False)  # wie das Gelenk
        soll = FreeCAD.Rotation(V(achse.laengs), -achse.drehsinn * bahn["C"]).multVec(
            V(*(bahn.get(x, 0.0) for x in "XYZ"))
        )
        groesste = max(groesste, (spitze_im_job(null) - soll).Length)
    verfahren.grundstellung()
    return len(paare), groesste


anzahl, groesste = neben_der_bahn(gefahren, nullpunkt)
print(ascii(f"Spitze: {anzahl} Sätze, höchstens {groesste:.6f} mm neben der Bahn"))
pruefe(groesste < 1e-6, f"Spitze {groesste:.4f} mm neben der Bahn")
# Das Rohr sitzt 5 mm tiefer als im Modell (das Futter niedriger, tiefer gespannt): Eingerichtet
# nach dem Schwenken trifft dasselbe Programm die Bahn am echten Teil. Bis zum Fund des Zweiflers
# (2026-11-14) zählte es von G54 bei A 0 – mit dem Abstand Stirn–Schwenkachse aus dem Modell im
# Programm: 7,07 mm daneben und 5 mm tiefer, der Anfahrsatz 2 mm im Rohteil.
tiefer = nullpunkt + V(0, 0, -5.0)
_anzahl, echt = neben_der_bahn(gefahren, tiefer)
schwenkung = sw.schwenkung_der_operation(op, sw.Maschine(p, aufnahme, eins, nullpunkt), job)
_anzahl, frueher = neben_der_bahn(gefahren, tiefer, False, schwenkung.versatz)
print(ascii(f"5 mm tiefer gespannt: {echt:.6f} mm, früher (G54 bei A 0) {frueher:.3f} mm"))
pruefe(echt < 1e-6, f"5 mm tiefer gespannt: {echt:.4f} mm neben der Bahn")
pruefe(abs(frueher - math.hypot(5.0, 5.0)) < 0.01, f"Gegenprobe G54 bei A 0: {frueher:.4f} mm")
reich = p.pruefe_job(job, nullpunkt, bib)
pruefe(not reich.ueberschreitungen, f"über: {[u.text() for u in reich.ueberschreitungen][:2]}")
pruefe(not any("radial" in h for h in reich.hinweise), f"Hinweise: {reich.hinweise}")

# --- Ohne den Haken „Rohr ungeschwenkt einrichten“: hoch, A fest, C dreht, am Ende zurück -------
# (oder eine Steuerung, deren 5-Achs-Transformation das Addon dafür nicht schreibt: „nach dem
# Schwenken einrichten“, wie bis 0.393, mit Hinweis.)
maschine_sw = sw.Maschine(p, aufnahme, eins, nullpunkt)
info = pp.maschineninfo_dokument(asm.Document)
ohne_trafo = {k: pp.steuerung(k, {"rohr_ungeschwenkt": False}) for k in ("siemens", "heidenhain")}
mit_trafo = {k: pp.steuerung(k) for k in ("siemens", "heidenhain", "heidenhain_tnc640")}
for kennung, vorgabe in mit_trafo.items():
    # Manuels Einrichten ist der Standard (2026-11-21): vorbelegt an.
    pruefe(
        vorgabe.rohr_transformation
        and vorgabe.rohr_ungeschwenkt
        and pp.rohr_unter_transformation(vorgabe),
        f"{kennung}: Haken vorbelegt {vorgabe.rohr_transformation} {vorgabe.rohr_ungeschwenkt}",
    )
for kennung in ("fanuc", "haas", "linuxcnc", "mazak"):
    # Ohne 5-Achs-Transformation im Addon (Fanuc G43.4, Haas G234: nicht gebaut; LinuxCNC, Mazak):
    # der Nullpunkt nach dem Schwenken – mit Satz, ohne Haken.
    s_ = pp.steuerung(kennung)
    alt = pp.programm(pp.abschnitte(job, maschine=maschine_sw), s_, info, "Rohr")
    satz = [h for h in alt.hinweise if "ohne 5-Achs-Transformation" in h]
    pruefe(
        not pp.rohr_unter_transformation(s_) and satz and "Haken" not in satz[0],
        f"{kennung}: {alt.hinweise}",
    )
for kennung in ("siemens", "heidenhain"):
    # Ohne den Haken: der Weg „nach dem Schwenken“ (0.376.0) Zeile für Zeile – dasselbe Programm
    # wie mit Abschnitten, die den Weg unter der Transformation gar nicht kennen (die Basis).
    roh = pp.abschnitte(job, maschine=maschine_sw)
    basis = [dataclasses.replace(a, lage_zyklus=None, stirn_oben=None) for a in roh]
    jetzt = pp.programm(roh, ohne_trafo[kennung], info, "Rohr")
    wie_basis = pp.programm(basis, ohne_trafo[kennung], info, "Rohr")
    pruefe(
        jetzt.zeilen == wie_basis.zeilen,
        f"{kennung}: Haken aus ist nicht der Weg nach dem Schwenken "
        f"({len(jetzt.zeilen)}/{len(wie_basis.zeilen)} Zeilen)",
    )
    pruefe(
        not any(z.strip().endswith(("TRAORI", "M128")) for z in jetzt.zeilen),
        f"{kennung}: Transformation ohne Haken",
    )
for kennung, schwenken, zurueck, c_wort in (
    ("siemens", "G0 A1=-90.000", "G0 A1=0.000", r"C1="),
    ("heidenhain", "L A-90.000 R0 FMAX", "L A+0.000 R0 FMAX", r" C[+-]\d"),
):
    programm = pp.programm(
        pp.abschnitte(job, maschine=maschine_sw), ohne_trafo[kennung], info, "Rohr"
    )
    zeilen = [z.split(" ", 1)[1] if kennung == "heidenhain" else z for z in programm.zeilen]
    an = next((i for i, z in enumerate(zeilen) if z == schwenken), -1)
    erste_c = next((i for i, z in enumerate(zeilen) if re.search(c_wort, z)), -1)
    hoch = zeilen[an - 2] if an > 1 else ""  # erst hoch, dann über C, dann schwenken
    ueber_c = zeilen[an - 1] if an > 0 else ""
    print(
        ascii(
            f"{kennung} ohne Haken: {hoch} | {zeilen[an] if an >= 0 else '-'} | "
            f"Hinweise {programm.hinweise}"
        )
    )
    pruefe(
        0 < an < erste_c and "Z" in hoch and "X" in ueber_c and "Y" in ueber_c,
        f"{kennung}: Schwenken {an} ({hoch} | {ueber_c}), erstes C {erste_c}",
    )
    pruefe(sum(z.startswith(schwenken) for z in zeilen) == 1, f"{kennung}: A mehrmals")
    pruefe(zurueck in zeilen[erste_c:], f"{kennung}: am Ende nicht zurück")
    pruefe(
        len(programm.hinweise) == 1
        and "ohne 5-Achs-Transformation" in programm.hinweise[0]
        and "„Rohr ungeschwenkt einrichten“" in programm.hinweise[0],
        f"{kennung} ohne Haken: {programm.hinweise}",
    )
    pruefe(not any("CAM-Addon:" in z for z in zeilen), f"{kennung}: Kommentar der Bahn im Programm")
    # Im Kopf: G54 wird nach dem Schwenken eingerichtet (A wie die Steuerung zählt).
    kopf = [z for z in zeilen if re.search(r"G54: .*A [−-]90 und C 0 schwenken", z)]
    pruefe(kopf, f"{kennung}: Kopf ohne Nullpunkt nach dem Schwenken")

# --- Unter der 5-Achs-Transformation: ungeschwenkt eingerichtet, wie Manuel (2026-11-21) -------
# „wir stellen das rohr senkrecht auf den horizontal stehenden tisch ... in ein drei backen futter
# das auch nicht perfekt ausgerichtet ist .. dann tasten wir es an .. holen eben über 4 punkte die
# mitte des rohreres und die z oben an der strin ... dann lassen wir ... um 90 grad schwenken“:
# G54 bei A 0 C 0 mitten im Rohr, oben an der Stirn der Stange; das Programm schaltet TRAORI bzw.
# M128 / FUNCTION TCPM ein, X, Y, Z zählen die Spitze im Werkstück, das sich mit A und C dreht.
# Nachgerechnet: das Programm Satz für Satz gelesen und die Transformation selbst ausgeführt
# (Werkstückpunkt + A, C → Linearachsen der Maschine, mit ihrer Kinematik) – die Spitze trifft die
# Bahn im Job, auch mit dem Rohr 5 mm neben C und 5 mm tiefer gespannt (dann ändert sich nur der
# angetastete G54). Gegenprobe: dasselbe Programm ohne Transformation liegt daneben.
vorn = vr.stirn_oben(job)
pruefe(vorn is not None and vorn > 0.5, f"Stirn der Stange über dem Teil: {vorn}")
# Der Weg zur Stirn der Stange unabhängig von vierachs_rohteil abgeleitet: der weiteste Punkt des
# Rohteils längs der Stangenachse der Maschine (achse.laengs), im Job.
laengs_job = V(achse.laengs)
weit_vorn = max(v.Point.dot(laengs_job) for v in job.Stock.Shape.Vertexes)
d_job = tuple(float(w) for w in laengs_job * weit_vorn)
pruefe(abs(weit_vorn - vorn) < 1e-6, f"Stirn der Stange: {weit_vorn} statt {vorn}")
pruefe(
    max(abs(a - b) for a, b in zip(vr.stirn_weg(job), d_job, strict=True)) < 1e-6,
    f"stirn_weg {vr.stirn_weg(job)} statt {d_job}",
)
lage = [a for a in pp.abschnitte(job, maschine=maschine_sw) if a.lage_zyklus is not None]
pruefe(len(lage) == 1, f"Abschnitte unter der Transformation: {len(lage)}")
marken = [b[0] for b in lage[0].lage_zyklus[0] if isinstance(b, tuple)]
pruefe(marken == ["TCPM_EIN", "TCPM_AUS"], f"Marken: {marken}")

# Die Bahn im Job: je Satz mit C die Spitze am Werkstück (C dreht das Teil um laengs, −Drehsinn).
bahn = mit_c(befehle)
bahn_c = np.array([b["C"] for b in bahn])
bahn_am_teil = np.array(
    [
        tuple(FreeCAD.Rotation(V(achse.laengs), -achse.drehsinn * b["C"]).multVec(
            V(*(b.get(x, 0.0) for x in "XYZ"))
        ))
        for b in bahn
    ]
)  # fmt: skip
umgekehrt = set(info.umgekehrt)  # A und C zählen an der Steuerung gegen das Gelenk (DIN 66217)


def gelenk(buchstabe, wert):
    return -wert if buchstabe in umgekehrt else wert


def saetze_unter(zeilen, ein, aus):
    """Das Programm Satz für Satz gelesen: [(Punkt im Werkstück (X, Y, Z), A, C wie das Gelenk)]
    zwischen `ein` und `aus` – A und C, wie sie davor stehen, modal."""
    stand = {"A": 0.0, "C": 0.0}
    erg, drin = [], False
    for z in zeilen:
        satz = z.split(";")[0].strip()
        if satz == ein:
            drin = True
            continue
        if satz == aus:
            break
        werte = dict(re.findall(r"\b([XYZ])([+-]?\d+\.\d+)", satz))
        for b in "AC":  # Siemens „C1=ACP(12.000)“, Heidenhain „C+12.000“
            m = re.search(rf"\b{b}1?=?(?:AC[PN]\()?([+-]?\d+\.\d+)", satz)
            if m:
                werte[b] = m.group(1)
        stand.update({k: float(v) for k, v in werte.items()})
        if drin and set(werte) & set("XYZC"):
            erg.append(
                (
                    tuple(stand.get(k, 0.0) for k in "XYZ"),
                    gelenk("A", stand["A"]),
                    gelenk("C", stand["C"]),
                )
            )
    return erg


def am_teil_soll(c, punkt):
    """Der Punkt der Bahn mit diesem C, der `punkt` (am Teil, im Job) am nächsten liegt – sein
    Abstand (mm); inf, wenn kein Satz der Bahn dieses C hat."""
    gleich = np.abs((bahn_c - c + 180.0) % 360.0 - 180.0) < 0.003
    if not gleich.any():
        return math.inf
    return float(np.min(np.linalg.norm(bahn_am_teil[gleich] - np.array(punkt), axis=1)))


def g54_ungeschwenkt(null):
    """So tastet Manuel an: die Linearachsen, an denen die Spitze bei A 0, C 0 oben an der Stirn
    der Stange, mitten im Rohr steht (das Rohr am Nullpunkt `null`, wie es wirklich sitzt)."""
    verfahren.grundstellung()
    start = np.array([verfahren.stellung(a) for a in linear])
    j0, s = jacobi(null)
    ziel = np.array(d_job) - np.array(tuple(s))
    return start + np.linalg.lstsq(j0, ziel, rcond=None)[0], j0


def fahre(wege, a_g, c_g):
    verfahren.grundstellung()
    for a, w in zip(linear, wege, strict=True):
        verfahren.setze(a, w, grenzen=False)
    verfahren.setze(rund["A"], a_g, grenzen=False)
    verfahren.setze(rund["C"], c_g, grenzen=False)


def werkzeugachse_im_job(null):
    welt = m.globale_platzierung(aufnahme.Lcs)
    unten, oben = welt.multVec(eins.spitze()), welt.multVec(eins.spitze() + eins.achse() * 10.0)
    job_welt = m.globale_platzierung(ws.Lcs).multiply(FreeCAD.Placement(null, FreeCAD.Rotation()))
    return (job_welt.inverse().multVec(oben) - job_welt.inverse().multVec(unten)) * 0.1


def unter_trafo(saetze, null, trafo=True, proben=40):
    """Die Steuerung fährt `saetze` (saetze_unter) am Rohr, das am Nullpunkt `null` sitzt: G54
    ungeschwenkt angetastet, unter der Transformation je Satz die Rundachsen gestellt und die
    Linearachsen so, dass die Spitze am Werkstück (das sich mit A, C dreht) bei G54 + Punkt steht –
    die Kinematik der Maschine, wie die Steuerung sie kennt. `trafo` False: dasselbe Programm ohne
    Transformation (X, Y, Z sind die Linearachsen ab G54). (größte Abweichung von der Bahn (mm),
    größte der Werkzeugachse (Grad), Proben)."""
    g54, j0 = g54_ungeschwenkt(null)
    weit, winkel, n = 0.0, 0.0, 0
    for punkt, a_g, c_g in saetze[1 :: max(1, len(saetze) // proben)]:
        if trafo:
            fahre(g54, a_g, c_g)
            js, s = jacobi(null)
            ziel = np.array(d_job) + np.array(punkt) - np.array(tuple(s))
            wege = g54 + np.linalg.solve(js, ziel)
        else:
            wege = g54 + np.linalg.solve(j0, np.array(punkt))
        fahre(wege, a_g, c_g)
        weit = max(weit, am_teil_soll(c_g, tuple(spitze_im_job(null))))
        soll_achse = FreeCAD.Rotation(V(achse.laengs), -achse.drehsinn * c_g).multVec(
            op.Werkzeugrichtung
        )
        abw = math.degrees(werkzeugachse_im_job(null).getAngle(soll_achse))
        winkel = max(winkel, abw)
        n += 1
    verfahren.grundstellung()
    return weit, winkel, n


neben_c = nullpunkt + V(5.0, 0.0, -5.0)  # das Rohr 5 mm neben C und 5 mm tiefer gespannt
saetze_je = {}
for kennung, ein, aus, schwenken, zurueck in (
    ("siemens", "TRAORI", "TRAFOOF", "G0 A1=-90.000", "G0 A1=0.000"),
    ("heidenhain", "M128", "M129", "L A-90.000 R0 FMAX", "L A+0.000 R0 FMAX"),
    (
        "heidenhain_tnc640",
        "FUNCTION TCPM F TCP AXIS POS PATHCTRL AXIS",
        "FUNCTION RESET TCPM",
        "L A-90.000 R0 FMAX",
        "L A+0.000 R0 FMAX",
    ),
):
    programm = pp.programm(
        pp.abschnitte(job, maschine=maschine_sw), mit_trafo[kennung], info, "Rohr"
    )
    zeilen = [z.split(" ", 1)[1] if kennung.startswith("heid") else z for z in programm.zeilen]
    an = [i for i, z in enumerate(zeilen) if z == ein]
    aus_i = [i for i, z in enumerate(zeilen) if z == aus]
    schw = [i for i, z in enumerate(zeilen) if z == schwenken]
    zur = [i for i, z in enumerate(zeilen) if z == zurueck]
    print(
        ascii(f"{kennung}: {ein} {an}, {aus} {aus_i}, A {schw} {zur}, Hinweise {programm.hinweise}")
    )
    pruefe(not programm.hinweise, f"{kennung}: Hinweise {programm.hinweise}")
    pruefe(
        len(an) == 1 and len(aus_i) == 1 and len(schw) == 1 and len(zur) == 1,
        f"{kennung}: ein {an} aus {aus_i} schwenken {schw} zurück {zur}",
    )
    if not (an and aus_i and schw and zur):
        continue
    # Erst hoch, über C (ungeschwenkt X 0 Y 0), A schwenken, C auf den ersten Satz – dann die
    # Transformation; am Ende aus, hoch, über C, A zurück.
    davor = [z for z in zeilen[max(0, schw[0] - 8) : schw[0]] if re.match(r"(G0|L) ", z)]
    pruefe(
        len(davor) >= 2
        and "Z" in davor[-2]
        and re.search(r"X\+?0\.000 Y\+?0\.000", davor[-1])
        and schw[0] < an[0] < aus_i[0] < zur[0],
        f"{kennung}: davor {davor}, A {schw} ein {an} aus {ab} zurück {zur}",
    )
    danach = [z for z in zeilen[aus_i[0] : zur[0]] if re.match(r"(G0|L) ", z)]
    pruefe(
        len(danach) == 2 and "Z" in danach[0] and re.search(r"X\+?0\.000 Y\+?0\.000", danach[1]),
        f"{kennung}: danach {danach}",
    )
    unter = zeilen[an[0] : aus_i[0]]
    pruefe(not any(re.search(r"\bA1?=?[+-]?\d", z.split(";")[0]) for z in unter), f"{kennung}: A")
    pruefe(not any("G93" in z for z in unter), f"{kennung}: G93 unter der Transformation")
    # Kein Eilgang unter der Transformation: G1 mit Eilganggeschwindigkeit, gerade im Werkstück –
    # ein G0 führe an einer 840D mit RTLIOF achsweise (Zweifler 2026-11-27).
    eilig = [z for z in unter if re.match(r"G0 ", z) or "FMAX" in z]
    pruefe(not eilig, f"{kennung}: Eilgang unter der Transformation {eilig[:2]}")
    pruefe(not any(re.search(r"\bF0+(\.0+)?(?![\d.])", z) for z in unter), f"{kennung}: F0")
    pruefe(
        not any(z.startswith(("CYCLE800", "PLANE SPATIAL", "PLANE RESET")) for z in zeilen),
        f"{kennung}: Schwenkzyklus im Programm",
    )
    pruefe(not any(z.startswith("G55") for z in zeilen), f"{kennung}: G55 unter der Transformation")
    # Im Kopf: ungeschwenkt einrichten, das Rohr muss nicht genau mittig sitzen; die Maschine
    # braucht die Transformation. Kein Probelauf mehr (der hing am Weg mit dem Schwenkzyklus).
    kopf = zeilen[: schw[0]]
    pruefe(
        any("ungeschwenkt einrichten" in z and "nicht genau mittig" in z for z in kopf)
        and any("Braucht die 5-Achs-Transformation" in z for z in kopf)
        and not any("ohne Teil" in z for z in zeilen),
        f"{kennung}: Kopf {[z for z in kopf if 'ungeschwenkt' in z or 'Transformation' in z]}",
    )
    saetze = saetze_je[kennung] = saetze_unter(zeilen, ein, aus)
    # Alle Sätze: G54 + Punkt ist die Spitze am Teil (ohne Maschine gerechnet) – außer dem
    # ersten, über dem ersten Punkt der Bahn auf der Schwenkhöhe.
    weit_alle = [am_teil_soll(c, tuple(np.array(pk) + np.array(d_job))) for pk, _a, c in saetze]
    daneben = sum(1 for w in weit_alle[1:] if w > 0.002)
    print(
        ascii(
            f"{kennung}: {len(saetze)} Sätze unter {ein}, höchstens {max(weit_alle[1:]):.4f} mm "
            f"von der Bahn, {daneben} daneben"
        )
    )
    pruefe(len(saetze) >= len(bahn) - 5 and daneben == 0, f"{kennung}: {daneben} Sätze daneben")
    pruefe(all(abs(a - 90.0) < 1e-6 for _p, a, _c in saetze), f"{kennung}: A unter der Trafo")
    # Die Steuerung fährt es: mittig gespannt und 5 mm neben C, 5 mm tiefer – dasselbe Programm.
    mittig = unter_trafo(saetze, nullpunkt)
    neben = unter_trafo(saetze, neben_c)
    ohne = unter_trafo(saetze, neben_c, trafo=False)
    print(
        ascii(
            f"{kennung}: Spitze mittig {mittig[0]:.4f} mm / Achse {mittig[1]:.4f}°, 5 mm neben C "
            f"{neben[0]:.4f} mm / {neben[1]:.4f}° ({neben[2]} Proben); ohne Transformation "
            f"{ohne[0]:.1f} mm"
        )
    )
    pruefe(mittig[0] < 0.002 and mittig[1] < 0.01, f"{kennung}: mittig {mittig}")
    pruefe(neben[0] < 0.002 and neben[1] < 0.01, f"{kennung}: 5 mm neben C {neben}")
    pruefe(ohne[0] > 5.0, f"{kennung}: Gegenprobe ohne Transformation {ohne}")
    if kennung == "siemens":
        # Vorschub unter TRAORI: mm/min an der Spitze, so lange je Satz wie G93 der Bahn – kein
        # Sprung zwischen zwei Sätzen, in denen C dreht.
        f_c = [
            float(re.search(r"F(\d+\.\d+)", z).group(1))
            for z in unter
            if z.startswith("G1 ") and "C1=" in z and " F" in z and "F30000" not in z
        ]
        spruenge = max(abs(b - a) / a for a, b in zip(f_c, f_c[1:], strict=False))
        print(ascii(f"Vorschub unter TRAORI: {min(f_c):.1f} … {max(f_c):.1f} mm/min"))
        pruefe(spruenge < 0.2 and min(f_c) > 100.0, f"Vorschub springt um {spruenge:.0%}")
# Der alte Weg mit demselben Versatz: nach dem Schwenken eingerichtet, das Rohr 5 mm neben C –
# C dreht es um die Achse von C, nicht um seine eigene (das hing an „genau mittig“).
_anzahl, alt_neben = neben_der_bahn(gefahren, neben_c)
print(ascii(f"Ohne Transformation, nach dem Schwenken eingerichtet, 5 mm neben C: {alt_neben:.2f}"))
pruefe(alt_neben > 1.0, f"Gegenprobe alter Weg 5 mm neben C: {alt_neben:.4f} mm")

# Einrichtblatt: das Futter auf dem Rundtisch und der Nullpunkt nach dem Schwenken.
futter_text = eb.spannung_text(job, sprache.tr)
null_text = eb.nullpunkt_text(job, sprache.tr)
print(ascii(f"Einrichtblatt: {futter_text} | {null_text}"))
pruefe(f"Dreibackenfutter Ø {futter_d:g}" in futter_text, f"Einrichtblatt Spannung: {futter_text}")
pruefe("nach dem Schwenken auf A −90" in null_text, f"Einrichtblatt Nullpunkt: {null_text}")
# Unter der Transformation (Siemens, wie „Programm schreiben“ es schreibt): ungeschwenkt.
trafo_text = eb.nullpunkt_text(job, sprache.tr, steuerung=mit_trafo["siemens"])
print(ascii(f"Einrichtblatt unter TRAORI: {trafo_text}"))
pruefe(
    "ungeschwenkt" in trafo_text
    and "mittig im Rohr" in trafo_text
    and "nicht genau mittig" in trafo_text
    and f"{eb._zahl(vorn)} mm über der Stirn des Teils" in trafo_text
    and "TRAORI" in trafo_text
    and "ohne Teil" not in trafo_text,
    f"Einrichtblatt unter TRAORI: {trafo_text}",
)
ohne_text = eb.nullpunkt_text(job, sprache.tr, steuerung=ohne_trafo["siemens"])
pruefe("nach dem Schwenken" in ohne_text, f"Einrichtblatt Haken aus: {ohne_text}")
sprache.setze_sprache("en")
englisch = eb.nullpunkt_text(job, sprache.tr, steuerung=mit_trafo["heidenhain"])
sprache.setze_sprache("de")
pruefe("unswivelled" in englisch and "M128" in englisch, f"englisch: {englisch}")
ohne = pp.abschnitte(job)  # ohne Maschine: nicht ins Programm
pruefe(
    ohne and not ohne[0].befehle and "geschwenkter Lage (A −90°)" in ohne[0].hinweis,
    f"ohne Maschine: {[(a.hinweis, len(a.befehle)) for a in ohne]}",
)

# --- Kollision und Rest -------------------------------------------------------------------------
fahrt = ab.abfahrt(p, job, nullpunkt, bib)
# Das Prüffenster sagt, wovon „Spitze im Programm“ zählt: nach dem Schwenken (Haken aus); mit dem
# Haken nennt der Satz die Stirn der Stange.
bezuege = [o.bezug for o in fahrt.operationen]
pruefe(bezuege == [sprache.tr("ab.bezug.geschwenkt")], f"Spitze zählt von: {bezuege}")
satz_pruef = ab.programm_nullpunkt_text(job, p)
pruefe(satz_pruef == sprache.tr("rw.nullpunkt.geschwenkt"), f"Prüffenster: {satz_pruef!r}")
kollision = kb.kollision(fahrt, job, nullpunkt, bib)
texte = [b.text() for b in kollision.befunde]
print(ascii(f"Kollision: {len(fahrt.stationen)} Stationen, {texte[:3]}"))
pruefe(not kollision.befunde, f"Befunde: {texte[:3]}")
# Geschwenkt wird über der Achse von C (das Programm fährt dorthin, die Prüfung mit): X, Y im
# Programm bei Rundachsen 0 auf C – vom Nullpunkt nach dem Schwenken aus gezählt.
ueber = [s.punkt for s in fahrt.stationen if 1e-6 < abs(s.rund.get("A", 0.0)) < 90.0 - 1e-6]
soll_ueber = (-schwenkung.versatz[0], -schwenkung.versatz[1])
pruefe(
    ueber and all(math.dist(u[:2], soll_ueber) < 1e-6 for u in ueber),
    f"geschwenkt bei {ueber[:1]}, soll über C {soll_ueber}",
)
abtrag = rm.fuer(fahrt, job, fahrt.am_werkstueck())
abtrag.bis_station(len(fahrt.stationen) - 1)
vergleich = abtrag.vergleich()
print(ascii(f"Rest: {vergleich.kleinster:.3f} … {vergleich.groesster:.3f} mm"))
pruefe(vergleich.kleinster > -rm.BLAU_AB, f"ins Teil: {vergleich.kleinster:.3f} mm")
# Gegenprobe: Backen so hoch, dass sie bis an die Nut reichen – das Werkzeug trifft das Futter.
setattr(job, vr.EIGENSCHAFT_SPANNLAENGE, 118.0)
gegen = kb.kollision(fahrt, job, nullpunkt, bib)
futter_texte = [b.text() for b in gegen.befunde if "Dreibackenfutter" in b.text()]
pruefe(
    futter_texte, f"Gegenprobe: das Futter trifft nichts ({[b.text() for b in gegen.befunde][:2]})"
)
setattr(job, vr.EIGENSCHAFT_SPANNLAENGE, vr.SPANNLAENGE)
# Mit Siemens am Job (Haken an, wie vorbelegt): „Spitze im Programm“ zählt wie das Programm unter
# TRAORI – am Werkstück, von G54 an der Stirn der Stange –, und die Nullpunktzeile sagt es.
job.addProperty("App::PropertyString", pp.EIGENSCHAFT_STEUERUNG, "CAM-Addon", "")
setattr(job, pp.EIGENSCHAFT_STEUERUNG, "siemens")
fahrt_t = ab.abfahrt(p, job, nullpunkt, bib)
bezug_t = fahrt_t.operationen[0].bezug
satz_t = ab.programm_nullpunkt_text(job, p)
print(ascii(f"Prüffenster unter TRAORI: {bezug_t} | {satz_t}"))
pruefe("TRAORI" in bezug_t and "Stirn der Stange" in bezug_t, f"Spitze zählt von: {bezug_t}")
pruefe("TRAORI" in satz_t and "ungeschwenkt" in satz_t, f"Prüffenster: {satz_t!r}")
programm_t = saetze_je.get("siemens", [])
gezeigt, getroffen, soll_weit = 0, 0, 0.0
stationen_t = fahrt_t.stationen
for i in range(0, len(stationen_t), max(1, len(stationen_t) // 60)):
    st = stationen_t[i]
    if st.ziel or st.stellungen is None or None in st.stellungen:
        continue
    if abs(st.rund.get("A", 0.0) - 90.0) > 1e-6 or "C" not in st.rund:
        continue
    werte = fahrt_t.spitze(i, dict(zip(fahrt_t.achsen, st.stellungen, strict=True)))
    punkt = np.array([werte[k] for k in "XYZ"])
    gezeigt += 1
    beste = min(
        (
            float(np.linalg.norm(punkt - np.array(pk)))
            for pk, _a, c in programm_t
            if abs((c - werte["C"] + 180.0) % 360.0 - 180.0) < 0.003
        ),
        default=math.inf,
    )
    getroffen += beste < 0.002
    soll_t = fahrt_t.soll(i)
    soll_weit = max(soll_weit, float(np.linalg.norm(punkt - np.array([soll_t[k] for k in "XYZ"]))))
print(ascii(f"Spitze im Prüffenster: {getroffen}/{gezeigt} Stationen wie im Programm"))
pruefe(gezeigt > 10 and getroffen >= gezeigt - 2, f"Spitze im Prüffenster {getroffen}/{gezeigt}")
pruefe(soll_weit < 1e-3, f"Soll im Prüffenster: {soll_weit:.4f} mm neben der Spitze")
setattr(job, pp.EIGENSCHAFT_STEUERUNG, "")

# --- Mischjob: danach die Stirn von oben planen (A 0) --------------------------------------------
# Das Programm schwenkt nach der geschwenkten Lage zurück (hoch, über C, A 0), die Prüfung fährt
# es mit; die geschwenkte Lage bekommt den nächsten Nullpunkt (G55, nach dem Schwenken
# eingerichtet), die Stirn behält G54 bei A 0.
plan = doc.addObject("Path::Feature", "StirnPlanen")
plan.addProperty("App::PropertyLink", "ToolController")
plan.ToolController = tc
plan.addProperty("App::PropertyBool", "Active")
plan.Active = True
plan.Path = Path.Path(
    [
        Path.Command("G0", {"X": -40.0, "Y": 0.0, "Z": 10.0}),
        Path.Command("G1", {"Z": 0.5, "F": 5.0}),
        Path.Command("G1", {"X": 40.0, "F": 5.0}),
        Path.Command("G0", {"Z": 10.0}),
    ]
)
job.Operations.Group = [op, plan]
doc.recompute()
misch = ab.abfahrt(p, job, nullpunkt, bib)
erste_plan = misch.operationen[1].erste
nach = [s.rund.get("A", 0.0) for s in misch.stationen[misch.operationen[0].erste : erste_plan]]
pruefe(
    any(1e-6 < abs(a) < 90.0 - 1e-6 for a in nach[-95:]) and abs(nach[-1]) < 1e-9,
    f"Mischjob: nicht zurückgeschwenkt ({nach[-3:]})",
)
pruefe(
    all(abs(s.rund.get("A", 0.0)) < 1e-9 for s in misch.stationen[erste_plan:]),
    "Mischjob: die Stirn mit gekipptem Tisch",
)
misch_befunde = [b.text() for b in kb.kollision(misch, job, nullpunkt, bib).befunde]
pruefe(not misch_befunde, f"Mischjob: {misch_befunde[:2]}")
zeilen = pp.programm(
    pp.abschnitte(job, maschine=maschine_sw), ohne_trafo["siemens"], info, "Rohr"
).zeilen
an = next((i for i, z in enumerate(zeilen) if z == "G0 A1=-90.000"), -1)
zurueck = next((i for i, z in enumerate(zeilen) if z == "G0 A1=0.000"), -1)
g54 = [i for i, z in enumerate(zeilen) if z.startswith("G54")]
g55 = [i for i, z in enumerate(zeilen) if z.startswith("G55")]
print(ascii(f"Mischjob: G55 {g55}, A-90 {an}, A0 {zurueck}, G54 {g54}"))
pruefe(g55 and g55[0] < an < zurueck and g54 and g54[-1] > zurueck, "Mischjob: Nullpunkte")
pruefe(
    any(re.search(r"G55: .*A [−-]90 und C 0 schwenken", z) for z in zeilen),
    "Mischjob: Kopf ohne G55",
)
misch_null = eb.nullpunkt_text(job, sprache.tr)
pruefe("G54 ungeschwenkt" in misch_null and "G55 nach dem Schwenken" in misch_null, misch_null)
# Unter TRAORI: ein Nullpunkt für beide (G54 an der Stirn der Stange) – die Stirn von oben zählt
# ebenso von dort (Z 0,5 über der Stirn des Teils: 0,5 − Planaufmaß); vor ihr TRAFOOF und zurück.
zeilen = pp.programm(
    pp.abschnitte(job, maschine=maschine_sw), mit_trafo["siemens"], info, "Rohr"
).zeilen
plan_z = [float(w) for z in zeilen for w in re.findall(r"^G1 Z(-?\d+\.\d+)", z)]
erst_plan = next((i for i, z in enumerate(zeilen) if z.startswith("G1 Z")), -1)
aus_t = next((i for i, z in enumerate(zeilen) if z == "TRAFOOF"), -1)
null_t = next((i for i, z in enumerate(zeilen) if z == "G0 A1=0.000"), -1)
print(ascii(f"Mischjob unter TRAORI: G55 {[z for z in zeilen if z.startswith('G55')]}, {plan_z}"))
pruefe(not any(z.startswith("G55") for z in zeilen), "Mischjob unter TRAORI: G55")
pruefe(any(abs(z - (0.5 - vorn)) < 1e-3 for z in plan_z), f"Mischjob: Stirn Z {plan_z}")
pruefe(0 < aus_t < null_t < erst_plan, f"Mischjob: TRAFOOF {aus_t}, A 0 {null_t}, {erst_plan}")
misch_trafo = eb.nullpunkt_text(job, sprache.tr, steuerung=mit_trafo["siemens"])
pruefe("G55" not in misch_trafo and "ungeschwenkt" in misch_trafo, misch_trafo)
# Ohne Maschine kommt die geschwenkte Lage nicht ins Programm – die Stirn von oben zählt trotzdem
# von der Stirn der Stange, wie Einrichtblatt und Prüffenster ohne Maschine sagen.
ohne_m = pp.programm(pp.abschnitte(job), mit_trafo["siemens"], info, "Rohr").zeilen
plan_ohne = [float(w) for z in ohne_m for w in re.findall(r"^G1 Z(-?\d+\.\d+)", z)]
pruefe(
    pp.rohr_unter_transformation_im_job(job, mit_trafo["siemens"])
    and any(abs(z - (0.5 - vorn)) < 1e-3 for z in plan_ohne),
    f"ohne Maschine: Stirn Z {plan_ohne}",
)

# --- Mit einer Ebene (3+2) im selben Programm: nach dem Schwenken, überall gleich ---------------
# Fund des Zweiflers (2026-11-27): Das Programm fiel dann auf „Nullpunkt nach dem Schwenken“
# zurück, Einrichtblatt und Prüffenster fragten nur die Steuerung und sagten „ungeschwenkt an der
# Stirn der Stange“ – eingerichtet nach dem Einrichtblatt hätte das Programm von einem falschen
# G54 gezählt. Jetzt entscheiden alle drei mit rohr_unter_transformation_im_job.
pruefe(
    sw.lage_trafo_grund([Path.Command("G81", {"X": 0.0, "Y": 0.0, "Z": -1.0, "R": 2.0})])[0]
    and sw.lage_trafo_grund(befehle) == ("", True),
    "lage_trafo_grund: Bohrzyklus oder Bahn falsch",
)
ebene_job = sw.lege_an(job, "", maschine_sw, winkel=(30, 0))
ebene_op = doc.addObject("Path::Feature", "EbenePlanen")
ebene_op.addProperty("App::PropertyLink", "ToolController")
ebene_op.ToolController = tc
ebene_op.addProperty("App::PropertyBool", "Active")
ebene_op.Active = True
ebene_op.Path = Path.Path(
    [
        Path.Command("G0", {"X": -5.0, "Y": 0.0, "Z": 10.0}),
        Path.Command("G1", {"Z": 0.0, "F": 5.0}),
        Path.Command("G1", {"X": 5.0, "F": 5.0}),
        Path.Command("G0", {"Z": 10.0}),
    ]
)
ebene_job.Operations.Group = [ebene_op]
doc.recompute()
setattr(job, pp.EIGENSCHAFT_STEUERUNG, "siemens")
mit_ebene = pp.programm(pp.abschnitte(job, maschine=maschine_sw), mit_trafo["siemens"], info, "R")
ebene_null = eb.nullpunkt_text(job, sprache.tr, steuerung=mit_trafo["siemens"])
ebene_pruef = ab.programm_nullpunkt_text(job, p)
print(ascii(f"Mit Ebene: {mit_ebene.hinweise} | {ebene_null} | {ebene_pruef}"))
pruefe(
    not pp.rohr_unter_transformation_im_job(job, mit_trafo["siemens"])
    and not any(z.strip() == "TRAORI" for z in mit_ebene.zeilen)
    and any(sprache.tr("pp.hinweis.lage_ebene") in h for h in mit_ebene.hinweise)
    and any(re.search(r"G5[45]: .*A [−-]90 und C 0 schwenken", z) for z in mit_ebene.zeilen),
    f"mit Ebene: Programm {mit_ebene.hinweise}",
)
pruefe(
    "nach dem Schwenken" in ebene_null and "ungeschwenkt, Rundachsen" not in ebene_null,
    f"mit Ebene: Einrichtblatt {ebene_null}",
)
pruefe(ebene_pruef == sprache.tr("rw.nullpunkt.geschwenkt"), f"mit Ebene: {ebene_pruef!r}")
# Gegenprobe: die Ebene ohne aktive Bearbeitung – wieder unter TRAORI, überall.
ebene_op.Active = False
pruefe(
    pp.rohr_unter_transformation_im_job(job, mit_trafo["siemens"])
    and "TRAORI" in ab.programm_nullpunkt_text(job, p)
    and any(
        z.strip() == "TRAORI"
        for z in pp.programm(
            pp.abschnitte(job, maschine=maschine_sw), mit_trafo["siemens"], info, "R"
        ).zeilen
    ),
    "Ebene ohne Bearbeitung: nicht unter TRAORI",
)
setattr(job, pp.EIGENSCHAFT_STEUERUNG, "")

FreeCAD.closeDocument(doc.Name)
FreeCAD.closeDocument(asm.Document.Name)
if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
