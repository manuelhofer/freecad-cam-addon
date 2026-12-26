# Prüft „Rundum schruppen“ auf der Beispiel-Drehmaschine (W-003 Stufe V3e): Welle Ø 40
# in der Stange Ø 50, Rundachse C von der Maschine, T1 mit „VDI30 angetrieben radial“ auf
# P1 (W-002 Stufe E: der Halter stellt es radial). Das Prüffenster rechnet ohne TCPM – die
# Linearachsen stehen wie mit C auf 0, C dreht darunter –, die Zeit folgt G93, kein
# Hinweis zur Werkzeuglage. Die Kollisionsprüfung findet mit 125 mm ab Bezugspunkt nichts
# (auch nicht beim Rückzug nach der Lage und vor dem Futter – die Stange ragt so weit
# heraus, dass der Kopf des Halters Platz hat); mit 50 mm reichte der Halter (Nase 55 mm)
# über die Spitze hinaus – er stößt ans Teil; kein Eilgang durch die Stange (die Gegenprobe
# mit Schnitten als Eilgang findet sie); 1 mm heraus steckt die Nase des Halters in der Stange, die
# noch steht. T2 ohne Halter steht gerade (axial)
# auf P2: Ein Hinweis sagt, dass die Bahn ein radiales Werkzeug aus +X braucht. Was laut
# Magazin sonst im Revolver steckt (H4), dreht mit: ein Werkzeug Ø 300 auf P2 stößt an die
# Spindel, eins Ø 16 nicht.
import math
import os
import sys
import time

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import numpy as np
import Part

from camaddon import abfahren as ab
from camaddon import beispielmaschine as bm
from camaddon import halter as hl
from camaddon import kollision as kb
from camaddon import reichweite as rw
from camaddon import sprache
from camaddon import verfahren as vf
from camaddon import vierachs_achsen as va
from camaddon import vierachs_bahn as vb
from camaddon import vierachs_operation as vo
from camaddon import vierachs_rohteil as vr
from camaddon import werkzeuge as wz
from camaddon.kette import LINEAR

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


V = FreeCAD.Vector
sprache.setze_sprache("de")
VORSCHUB = 1500.0  # mm/min

asm, ma = bm.drehmaschine()
achsen = va.von_maschine(asm, ma)
pruefe(len(achsen) == 1 and achsen[0].buchstabe == "C", f"Rundachsen: {achsen}")
achse = achsen[0]

doc = FreeCAD.newDocument("Rundum")
welle = doc.addObject("Part::Feature", "Welle")
welle.Shape = Part.makeCylinder(20, 30, V(), V(1, 0, 0))
doc.recompute()
stirn = next(
    f
    for f in welle.Shape.Faces
    if vr.ist_eben(f) and (vr.aussennormale(f) - V(1, 0, 0)).Length < 1e-9
)
lage = vr.berechne(welle.Shape, stirn, achse, durchmesser=50)
# Die Stange ragt so weit heraus, dass der Kopf des Halters – 27,5 mm über die Werkzeugachse
# hinaus zum Futter hin – vor dem Futter bleibt: Überlauf 3,5 + 27,5 + Abstand 5 ≈ 37 mm
# (so rechnet es der Assistent, P-2026-09-30-14).
stange = vr.Stange(50.0, frei_hinten=40.0)
job = vr.richte_ein(doc, welle, lage, stange, achse, beschriftung="Welle 4 Achsen")
tc = job.Tools.Group[0]
tc.Tool.Diameter = 12
tc.HorizFeed = f"{VORSCHUB} mm/min"
tc.ToolNumber = 1
# T1 in der Werkzeugverwaltung, mit dem radialen Halter und 125 mm ab Bezugspunkt.
bib = wz.Bibliothek()
halter = bib.neuer_halter("vdi30_radial")
t1 = bib.neues_werkzeug()
t1.nummer, t1.durchmesser, t1.laenge_spindelnase, t1.halter = 1, 12.0, 125.0, halter.kennung
op = vo.lege_an(
    job, tc, achse, zustellung=2.5, steigung=6.0, aufmass=0.3, halter=hl.seitlich(halter)
)
doc.recompute()
pruefe(op.Lagen == 2, f"Lagen: {op.Lagen}")

p = rw.Pruefung(asm, ma)
nullpunkt = rw.vorschlag_nullpunkt(job)
ergebnis = p.pruefe_job(job, nullpunkt, bib)
hinweise = " | ".join(ergebnis.hinweise)
pruefe("radial aus" not in hinweise, f"Hinweis zur Lage trotz P1: {hinweise}")
pruefe("längs Z gerechnet" not in hinweise, f"Hinweis für 3-Achs-Bahnen: {hinweise}")
pruefe("rundachse" not in hinweise.lower(), f"Hinweis zur Rundachse: {hinweise}")
pruefe(
    not ergebnis.ueberschreitungen,
    f"über der Grenze: {[u.text() for u in ergebnis.ueberschreitungen]}",
)

# --- Abfahren: ohne TCPM, Zeit nach G93 --------------------------------------------------
beginn = time.time()
fahrt = ab.abfahrt(p, job, nullpunkt, bib)
dauer_abfahren = time.time() - beginn
aufnahme = p.werkzeugaufnahme(1)
laenge = fahrt.operationen[0].einspannung
c1 = next(a for a in fahrt.achsen if vf.namen(ma, a) == "C1")
gedreht = [
    i
    for i, s in enumerate(fahrt.stationen)
    if abs(s.rund.get("C", 0.0)) > 1.0 and s.stellungen is not None
]
pruefe(len(gedreht) > 100, f"Stationen mit C: {len(gedreht)}")
# Am Werkstück (so zeigt das Fenster die Bahn): der Punkt um −C gedreht, wie in FreeCAD.
am_teil = fahrt.am_werkstueck()
for i in gedreht[:: max(1, len(gedreht) // 7)]:
    station = fahrt.stationen[i]
    ohne = p.stellungen(station.punkt, aufnahme, laenge, nullpunkt)
    werte = dict(zip(fahrt.achsen, station.stellungen, strict=True))
    linear = [a for a in ohne if a.art == LINEAR]
    pruefe(
        all(abs(werte[a] - ohne[a]) < 1e-6 for a in linear),
        f"Linearachsen hängen an C (TCPM?) bei {station.punkt}, C {station.rund['C']}",
    )
    pruefe(abs(werte[c1] - station.rund["C"]) < 1e-6, f"C1 {werte[c1]}, C {station.rund['C']}")
    soll = FreeCAD.Rotation(V(0, 0, 1), -station.rund["C"]).multVec(V(*station.punkt))
    pruefe(
        (V(*am_teil[i]) - soll).Length < 1e-6,
        f"am Werkstück {am_teil[i]} statt {tuple(soll)} (C {station.rund['C']})",
    )
bahn = vo.rechne(op, job, job.Model.Group, 6.0)
# C dreht fortlaufend (endlos) – am Ende so weit, wie die Spiralen zusammen drehen.
tiefstes_c = min(s.rund.get("C", 0.0) for s in fahrt.stationen)
pruefe(
    abs(tiefstes_c + bahn.punkte[-1].phi) < 1e-6, f"C bis {tiefstes_c}, Bahn {bahn.punkte[-1].phi}"
)
im_vorschub = vb.dauer(bahn, VORSCHUB) * 60.0
pruefe(
    im_vorschub <= fahrt.dauer <= im_vorschub + 30.0,
    f"Dauer {fahrt.dauer:.1f} s, im Vorschub {im_vorschub:.1f} s",
)
print(ascii(f"Abfahren: {len(fahrt.stationen)} Stationen in {dauer_abfahren:.1f} s"))

# --- Kollision: mit 125 mm nichts -------------------------------------------------------------
# Eine Lage mit der größten Steigung (D) – weniger Stationen, dieselben Stellen: vorne
# hinein, rundum am Teil, 2 mm vor dem Futter, Rückzug im Eilgang.
op.Zustellung = 5.0
op.VorschubJeUmdrehung = 12.0
doc.recompute()
pruefe(op.Lagen == 1, f"Lagen: {op.Lagen}")
fahrt = ab.abfahrt(p, job, nullpunkt, bib)
beginn = time.time()
kollision = kb.kollision(fahrt, job, nullpunkt, bib)
dauer_kollision = time.time() - beginn
pruefe(not kollision.befunde, f"Befunde: {[b.text() for b in kollision.befunde][:3]}")
# Je Station kaum mehr als zwei Stellen: Futter und Welle sind rund um C, sie bewegen sich
# beim Drehen nicht (P-2026-09-27-50).
pruefe(
    kollision.stellen < 3 * len(fahrt.stationen),
    f"{kollision.stellen} Stellen für {len(fahrt.stationen)} Stationen",
)
print(
    ascii(
        f"Kollision: {len(fahrt.stationen)} Stationen, {kollision.stellen} Stellen in "
        f"{dauer_kollision:.1f} s"
    )
)

# --- Eilgang durch die Stange (das Fenster prüft mit rohteil=True) ---------------------------
# Die Rundum-Bahn fährt im Eilgang nur außen herum: kein Befund. Gegenprobe am Abtrag der Stange:
# Stücke, die in der Stange schneiden, als Eilgang gefahren – sie nähmen bis 2,5 mm weg.
from camaddon import restmaterial as rm  # noqa: E402

mit_rohteil = kb.kollision(fahrt, job, nullpunkt, bib, rohteil=True)
pruefe(not mit_rohteil.befunde, f"mit Rohteil: {[b.text() for b in mit_rohteil.befunde][:3]}")
abtrag = rm.fuer(fahrt, job, fahrt.am_werkstueck())
eilgang = [s.eilgang for s in fahrt.stationen]
drin = [
    k
    for k in range(1, len(eilgang))
    if not eilgang[k] and abtrag.gueltig[k] and abtrag.a[k] < -5.0 and abtrag.r[k] < 24.0
]
falsch = list(eilgang)
for k in drin[:20]:
    falsch[k] = True
treffer = abtrag.eilgaenge_ins_material(falsch)
pruefe(
    len(treffer) >= 10 and max(t for _k, t in treffer) > 1.0,
    f"Gegenprobe an der Stange: {treffer[:3]}",
)

# --- Was sonst im Revolver steckt (W-002 Stufe H4) -----------------------------------------
# Laut Magazin der (gespeicherten) Maschine steckt auf P2 ein Werkzeug Ø 300: Es dreht mit dem
# Revolver und stößt an die Spindel, während T1 schruppt. Ein übliches (Ø 16, 125 mm) nicht.
import tempfile  # noqa: E402

asm.Document.saveAs(os.path.join(tempfile.mkdtemp(), "drehmaschine.FCStd"))
for durchmesser, stoesst in ((300.0, True), (16.0, False)):
    mit_magazin = wz.Bibliothek.aus_dict(bib.als_dict())
    gross = mit_magazin.neues_werkzeug()
    gross.nummer, gross.durchmesser, gross.laenge_spindelnase = 0, durchmesser, 125.0
    gross.halter = halter.kennung
    magazin = mit_magazin.neues_magazin("Drehmaschine", asm.Document.FileName)
    magazin.hinzufuegen(gross, 20).platz = 2
    befunde = kb.kollision(ab.abfahrt(p, job, nullpunkt, mit_magazin), job, nullpunkt, mit_magazin)
    texte = [b.text() for b in befunde.beruehrungen]
    im_revolver = [t for t in texte if "von T2 (steckt im Revolver)" in t and "T1" in t]
    pruefe(
        bool(im_revolver) == stoesst and (stoesst or not texte),
        f"Ø {durchmesser} auf P2: {texte[:2]}",
    )

# --- Der gewinkelte Halter im Rohteil, das noch steht (Manuel, 2026-12-26) -----------------------
# Die Prüfung dreht seine Lage mit der Stange mit (halter_rohteil.um_die_stange) – sie muss an jeder
# Station die der Maschine sein, und das Werkzeug zeigt längs der Richtung, in der der Abtrag es
# fährt. Mit 125 mm nichts (oben geprüft, mit_rohteil). 1 mm heraus steht die Nase (Ø 55) in der
# letzten Lage 21,3 mm über der Drehmitte; neben der Bahn ist die Stange noch 25 mm dick.
from camaddon import halter_rohteil as hr  # noqa: E402

je_station = kb._aufnahme_im_teil(fahrt, 0, abtrag, halter)
werkstueck_glied, am_nullpunkt = p._glied(p.werkstueckaufnahme), kb._am_nullpunkt(fahrt)
stand = hr.stand_von(abtrag)
spitzen, richtungen = stand.lage(stand.bahn)
stellen = [i for i in range(0, len(fahrt.stationen), 97) if abtrag.gueltig[i]]
schief = daneben = 0.0
for i in stellen:
    lage = kb._halter_im_teil(
        p, fahrt.operationen[0], werkstueck_glied, am_nullpunkt, fahrt.stellungen_an(i)
    )
    soll = np.array(lage.toMatrix().A).reshape(4, 4)
    schief = max(schief, float(np.abs(je_station(np.array([i]))[0] - soll[:3, :3]).max()))
    im_halter = hl.lage(halter)
    achse_da = lage.Rotation.multVec(im_halter.Rotation.multVec(V(0, 0, 1)))
    spitze = lage.multVec(im_halter.multVec(V(0, 0, -fahrt.operationen[0].laenge)))
    daneben = max(daneben, float(np.abs(np.array(spitze) - spitzen[i]).max()))
    schief = max(schief, float(np.abs(np.array(achse_da) - richtungen[i]).max()))
pruefe(len(stellen) > 5 and schief < 1e-6, f"Lage des Halters: {schief}, {len(stellen)} Stellen")
pruefe(daneben < 1e-6, f"Spitze: {daneben} mm daneben")
# Nach einem Werkzeugwechsel trägt die erste Station noch den Winkel der Operation davor, die
# Rundachse steht schon woanders: Weder die Drehung des Halters noch die Bahn dürfen daran hängen.
letzte = np.array([stellen[-1]])
richtig = je_station(letzte)
abtrag.phi[0] += 180.0
abtrag._punkte[0, 1:3] = -abtrag._punkte[0, 1], abtrag.phi[0]
versetzt = kb._aufnahme_im_teil(fahrt, 0, abtrag, halter)(letzte)
schief = float(np.abs(versetzt - richtig).max())
pruefe(schief < 1e-6, f"Drehung nach dem Wechsel: {schief}")
block = hr._bahn(hr.stand_von(abtrag), np.flatnonzero(abtrag.gueltig))
pruefe(block.station[0] == np.flatnonzero(abtrag.gueltig)[1], "die Station vom Wechsel zählt noch")
t1.laenge_spindelnase = halter.laenge + 1.0
ergebnis = kb.Ergebnis(1.0)
knapp = ab.abfahrt(p, job, nullpunkt, bib)
im_rohteil = [b for b in kb._ins_rohteil(knapp, job, ergebnis, bib) if b.im_rohteil]
pruefe(
    len(im_rohteil) == 1 and im_rohteil[0].a.startswith("der Halter von T1"),
    f"gewinkelter Halter, 1 mm heraus: {[b.text() for b in im_rohteil]}",
)
if im_rohteil:
    print(ascii(im_rohteil[0].text()))
    pruefe(abs(im_rohteil[0].im_rohteil - 3.7) < 0.05, f"{im_rohteil[0].im_rohteil} statt 3,7")
    pruefe(im_rohteil[0].mindestens < 6.0, f"mindestens {im_rohteil[0].mindestens}")
pruefe(ergebnis.luecken == [], f"gewinkelt nicht geprüft: {ergebnis.luecken}")
t1.laenge_spindelnase = 125.0

# --- Mit 50 mm ab Bezugspunkt: Der Halter (Nase 55 mm) stößt ans Teil ----------------------
t1.laenge_spindelnase = 50.0
fahrt = ab.abfahrt(p, job, nullpunkt, bib)
anfang = ab.Abfahrt(p, fahrt.achsen, fahrt.stationen[:40], fahrt.operationen)
anfang._fertig()
paare = {(b.a, b.b) for b in kb.kollision(anfang, job, nullpunkt, bib).beruehrungen}
pruefe(any("Halter von T1" in a for a, _b in paare), f"Halter stößt nicht an: {paare}")

# --- T2 ohne Halter sitzt gerade (axial): Hinweis -------------------------------------------
tc.ToolNumber = 2
doc.recompute()
hinweise = " | ".join(rw.Pruefung(asm, ma).pruefe_job(job, nullpunkt, bib).hinweise)
pruefe(
    "radial aus +X zur Achse zeigt – T2 sitzt auf" in hinweise,
    f"kein Hinweis für T2 auf P2: {hinweise}",
)
pruefe(math.isfinite(fahrt.dauer), "Dauer")

FreeCAD.closeDocument(doc.Name)
FreeCAD.closeDocument(asm.Document.Name)
if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
