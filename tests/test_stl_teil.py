# Prüft „STL als Teil“ (stl_teil.py, W-017, P-2026-10-11-100): ein Netz wird ein Körper aus genau
# seinen Dreiecken – skaliert um die Mitte der Unterseite, repariert (Löcher geschlossen, Dreiecke
# nach innen umgedreht), ab VEREINFACHEN_AB vereinfacht mit nachgemessen höchstens ABWEICHUNG –,
# der Bericht dazu, der Körper im Dokument (verweist aufs Netz), die Rechnung für den Nebenrechner
# (über eine STL-Datei). Dazu im 4-Achs-Assistenten: Die ebene Standfläche liegt „umgedreht“ am
# Futter, vorne das andere Ende, und einstellung() findet sie im Job wieder; und formteile.flaechen
# holt wenige Flächen einzeln, viele auf einmal – dieselben.
import os
import sys
import tempfile
import time

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import Mesh
import MeshPart
import Part

from camaddon import formteile as ft
from camaddon import sprache, stl_teil
from camaddon import vierachs_rohteil as vr

sprache.setze_sprache("de")
V = FreeCAD.Vector
fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


def nahe(a, b, genau=1e-6):
    return abs(a - b) < genau


# Eine Figur: Kegelstumpf mit Kugel als Kopf, unten eben (z = 0), 46 hoch.
figur = Part.makeCone(15, 11, 30, V(0, 0, 0)).fuse(Part.makeSphere(12, V(0, 0, 34)))
figur = figur.removeSplitter()
netz = MeshPart.meshFromShape(Shape=figur, LinearDeflection=0.3, AngularDeflection=0.3)
pruefe(netz.isSolid(), "Testnetz nicht geschlossen")
hoehe = netz.BoundBox.ZLength

# --- vorbereiten: Maßstab um die Mitte der Unterseite, Bericht ---------------------------------
n2, b2 = stl_teil.vorbereiten(netz, 2.0)
bb = n2.BoundBox
pruefe(nahe(bb.ZMin, netz.BoundBox.ZMin, 1e-4), f"Maßstab: Unterseite verschoben ({bb.ZMin})")
pruefe(nahe(bb.ZLength, 2 * hoehe, 1e-3), f"Maßstab: Höhe {bb.ZLength}")
pruefe(nahe(bb.Center.x, netz.BoundBox.Center.x, 1e-4), "Maßstab: seitlich verschoben")
pruefe(b2.massstab == 2.0 and nahe(b2.masse[2], 2 * hoehe, 1e-3), f"Bericht: {b2}")
text = b2.text()
anzahl = f"{n2.CountFacets:,}".replace(",", " ")
pruefe(text.startswith(f"Körper aus {anzahl} Dreiecken.") and "Maßstab 2." in text, text)
for falsch in (0.0, -1.0, float("nan")):
    try:
        stl_teil.vorbereiten(netz, falsch)
        fehler.append(f"Maßstab {falsch} angenommen")
    except ValueError:
        pass

# Offen: 30 Dreiecke weg – die Löcher werden geschlossen, der Bericht sagt es.
offen = netz.copy()
offen.removeFacets(list(range(100, 130)))
pruefe(not offen.isSolid(), "offenes Testnetz ist geschlossen")
n3, b3 = stl_teil.vorbereiten(offen)
pruefe(n3.isSolid() and b3.loecher_geschlossen, f"Löcher nicht geschlossen: {b3}")
pruefe("Löcher sind geschlossen" in b3.text(), b3.text())

# Groß: ab VEREINFACHEN_AB vereinfacht, nachgemessen höchstens ABWEICHUNG.
fein = MeshPart.meshFromShape(Shape=figur, LinearDeflection=0.005, AngularDeflection=0.05)
grenze = stl_teil.VEREINFACHEN_AB
stl_teil.VEREINFACHEN_AB = fein.CountFacets - 1
try:
    n4, b4 = stl_teil.vorbereiten(fein)
finally:
    stl_teil.VEREINFACHEN_AB = grenze
pruefe(b4.vereinfacht and n4.CountFacets < fein.CountFacets, f"nicht vereinfacht: {b4}")
pruefe(0 < b4.abweichung <= stl_teil.ABWEICHUNG, f"Abweichung {b4.abweichung}")
# Die Messung selbst: ein Punkt 0,5 unter der Unterseite, einer 0,5 über dem Kopf – weiter als 1 mm
# sucht sie nicht (unendlich: so weit weg zählt jede Stufe als zu ungenau).
import numpy as np  # noqa: E402

abstand = stl_teil._abstaende(np.array([[0.0, 0.0, -0.5], [0.0, 0.0, 46.5], [0, 0, 60.0]]), netz)
pruefe(nahe(abstand[0], 0.5) and nahe(abstand[1], 0.5, 0.05), f"Abstände {abstand}")
pruefe(np.isinf(abstand[2]), f"weit weg: {abstand[2]}")

# --- koerper: Solid aus den Dreiecken, auch wenn sie nach innen zeigen; offen nur die Hülle -----
form = stl_teil.koerper(netz)
pruefe(form.ShapeType == "Solid" and form.Volume > 0, f"Körper: {form.ShapeType}")
pruefe(len(form.Faces) == netz.CountFacets, "nicht genau die Dreiecke")
pruefe(nahe(form.Volume, netz.Volume, 1e-3 * netz.Volume), f"Volumen {form.Volume}")
innen = netz.copy()
innen.flipNormals()
gedreht = stl_teil.koerper(innen)
pruefe(gedreht.ShapeType == "Solid" and gedreht.Volume > 0, f"nach innen: {gedreht.Volume}")
pruefe(stl_teil.koerper(offen).ShapeType != "Solid", "offenes Netz als Solid")
# Geschlossen ohne Nähen (_schale): gültig, Fläche i auf Dreieck i – wie die Suche über die Ecken.
form_, der_reihe_nach = stl_teil._koerper(netz)
pruefe(der_reihe_nach and form_.isValid(), f"ohne Nähen: {der_reihe_nach}, {form_.isValid()}")
pruefe(
    list(stl_teil.flaechen_der_dreiecke(form_, netz)) == list(range(netz.CountFacets)),
    "ohne Nähen nicht in der Reihenfolge der Dreiecke",
)
pruefe(not stl_teil._koerper(offen)[1], "offen ohne Nähen")
# Zwei getrennte Körper in einem Netz: je ein gültiges Solid, zusammen ein Verbund (bis 0.281.9
# ein ungültiges Solid mit zwei Schalen bzw. eine unzusammenhängende Schale).
zwei = Mesh.Mesh()
zwei.addMesh(Mesh.Mesh(Part.makeBox(10, 10, 10).tessellate(0.1)))
zwei.addMesh(Mesh.Mesh(Part.makeBox(10, 10, 10, FreeCAD.Vector(20, 0, 0)).tessellate(0.1)))
beide = stl_teil.koerper(zwei)
pruefe(
    beide.ShapeType == "Compound" and len(beide.Solids) == 2 and beide.isValid(),
    f"zwei Körper: {beide.ShapeType}, {len(beide.Solids)} Solids, gültig {beide.isValid()}",
)
pruefe(nahe(beide.Volume, 2000.0, 1e-6) and stl_teil.geschlossen(beide), f"Volumen {beide.Volume}")
_f, _n, bericht_zwei, zuordnung_zwei = stl_teil.koerper_und_bericht(zwei)
pruefe(bericht_zwei.geschlossen, "zwei Körper: nicht geschlossen")
pruefe(sorted(zuordnung_zwei) == list(range(_n.CountFacets)), "zwei Körper: Fläche je Dreieck")
# vorbereiten() dreht ein Netz, dessen Dreiecke einheitlich nach innen zeigen, nach außen.
pruefe(stl_teil._volumen(innen) < 0 < stl_teil._volumen(netz), "Volumen ohne Vorzeichen")
pruefe(stl_teil._volumen(stl_teil.vorbereiten(innen)[0]) > 0, "nach innen bleibt nach innen")

# --- Für den Nebenrechner: über eine STL-Datei, dasselbe Ergebnis --------------------------------
griff, datei = tempfile.mkstemp(suffix=".stl")
os.close(griff)
try:
    netz.write(datei)
    brep, bericht, zuordnung = stl_teil.koerper_rechnen(datei, 1.0)
finally:
    os.remove(datei)
uebertragen = brep.form()
pruefe(uebertragen.ShapeType == "Solid", "über die Datei kein Solid")
pruefe(nahe(uebertragen.Volume, form.Volume, 1e-6 * form.Volume), "über die Datei ein anderes")
pruefe(bericht.dreiecke == netz.CountFacets and bericht.geschlossen, f"Bericht {bericht}")
pruefe(sorted(zuordnung) == list(range(netz.CountFacets)), "Fläche je Dreieck: nicht jede einmal")
pruefe(
    zuordnung == list(stl_teil.flaechen_der_dreiecke(uebertragen, netz)),
    "Fläche je Dreieck anders als gesucht",
)

# --- Im Dokument: Körper verweist aufs Netz, Name, nur lesen -------------------------------------
dok = FreeCAD.newDocument("StlTeil")
netzobjekt = dok.addObject("Mesh::Feature", "Figur")
netzobjekt.Mesh = netz
pruefe(stl_teil.ist_netz(netzobjekt) and not stl_teil.aus_stl(netzobjekt), "Netz erkannt?")
teil, _bericht = stl_teil.koerper_aus_netz(dok, netzobjekt)
dok.recompute()
pruefe(stl_teil.aus_stl(teil) and not stl_teil.ist_netz(teil), "Körper nicht erkannt")
pruefe(getattr(teil, stl_teil.EIGENSCHAFT_STL) is netzobjekt, "Verweis aufs Netz fehlt")
pruefe("ReadOnly" in teil.getEditorMode(stl_teil.EIGENSCHAFT_STL), "Verweis änderbar")
pruefe(teil.Label == "Figur (Körper)", f"Name {teil.Label!r}")
# Das Volumen aus dem Netz (formteile.volumen, P-2026-10-17-36): derselbe Wert wie OpenCascade,
# ohne dessen 0,8 s am Geist – und gemerkt.
pruefe(ft._netz_volumen(teil.Shape) is not None, "Volumen nicht aus dem Netz")
pruefe(
    nahe(ft.volumen(teil.Shape), teil.Shape.Volume, 1e-6 * teil.Shape.Volume),
    f"Volumen aus dem Netz {ft.volumen(teil.Shape)} statt {teil.Shape.Volume}",
)
pruefe(nahe(ft.volumen(Part.makeBox(2, 3, 4)), 24.0, 1e-9), "Volumen eines Kastens")
ft.volumen(teil.Shape)
pruefe(ft._VOLUMEN[0][0].isSame(teil.Shape), "volumen nicht gemerkt")

# --- 4 Achsen: die Standfläche am Futter, vorne der Kopf; wiedergefunden im Job ------------------
form = teil.Shape
standflaeche = next(
    f"Face{i}"
    for i, f in enumerate(form.Faces, 1)
    if abs(f.CenterOfMass.z) < 1e-6 and vr.aussennormale(f).z < -0.99
)
mess = vr.vermesse(form, form.getElement(standflaeche), None, True)
pruefe((mess.normale - V(0, 0, 1)).Length < 1e-9, f"Normale am Futter {mess.normale}")
pruefe(nahe(mess.vorne, 0) and nahe(mess.hinten, -hoehe, 1e-4), f"{mess.vorne} … {mess.hinten}")
vorne = vr.vermesse(form, form.getElement(standflaeche))  # nicht umgedreht: die Fläche vorne
pruefe((vorne.normale - V(0, 0, -1)).Length < 1e-9, f"nicht umgedreht: {vorne.normale}")
pruefe(nahe(vorne.vorne, 0) and nahe(vorne.hinten, -hoehe, 1e-4), "nicht umgedreht: Länge")
lage = vr.lage(mess, "A", vr.MITTE_AUTO, 0.0, 40)
stange = vr.Stange(40.0, 1.0, 3.0, 25.0)
job = vr.richte_ein(dok, teil, lage, stange, "A")
dok.recompute()
klon = vr.modell(job)
a = [e.Point.x for e in klon.Shape.Vertexes]
pruefe(nahe(max(a), 0, 1e-4) and nahe(min(a), -hoehe, 1e-4), f"Klon längs {min(a)} … {max(a)}")
e = vr.einstellung(job)
pruefe(e is not None and e.umgedreht and e.flaeche == standflaeche, f"Einstellung {e}")
pruefe(e is not None and e.stange == stange and e.mitte == vr.MITTE_TEIL, f"Einstellung {e}")

# Statt der Standfläche eine Achse des Teils (vermesse_achse): X längs der Stange, Plus-Ende vorne
# – wiedergefunden im Job als „X“; umgedreht das Minus-Ende vorne.
achse_x = vr.vermesse_achse(form, "X")
pruefe((achse_x.normale - V(1, 0, 0)).Length < 1e-12, f"Achse X: {achse_x.normale}")
breite = form.BoundBox.XLength
pruefe(nahe(achse_x.vorne, 0) and nahe(achse_x.hinten, -breite, 1e-3), "Achse X: Länge")
dok_x = FreeCAD.newDocument("StlAchse")
netz_x = dok_x.addObject("Mesh::Feature", "Figur")
netz_x.Mesh = netz
teil_x, _b = stl_teil.koerper_aus_netz(dok_x, netz_x)
dok_x.recompute()
for umgedreht in (False, True):
    mess_x = vr.vermesse_achse(teil_x.Shape, "X", umgedreht)
    job_x = vr.richte_ein(dok_x, teil_x, vr.lage(mess_x, "A", vr.MITTE_AUTO, 0.0, 40), stange, "A")
    dok_x.recompute()
    e_x = vr.einstellung(job_x)
    pruefe(
        e_x is not None and e_x.flaeche == "X" and e_x.umgedreht == umgedreht,
        f"Achse X (umgedreht {umgedreht}) nicht wiedergefunden: {e_x}",
    )
FreeCAD.closeDocument(dok_x.Name)

# Vernetzen (vierachs_huelle.vernetze): Körper und Klon bringen die Dreiecke des Netzes mit, in
# ihrer Lage – ohne OpenCascade; eine kleine Form, die keiner ist, vernetzt OCC wie bisher.
from camaddon import vierachs_huelle as vh  # noqa: E402

pruefe(getattr(teil, stl_teil.EIGENSCHAFT_NETZ).CountFacets == netz.CountFacets, "Netz am Körper")
pruefe(netz.CountFacets >= stl_teil.NETZ_AB, f"Testnetz zu klein: {netz.CountFacets}")
pruefe(stl_teil.netz_fuer(klon.Shape) is not None, "Klon nicht als Körper aus einem STL erkannt")
for name, objekt in (("Körper", teil), ("Klon", klon)):
    vernetzt = vh.vernetze(objekt.Shape)
    kasten = objekt.Shape.BoundBox
    pruefe(len(vernetzt.dreiecke) == netz.CountFacets, f"{name}: {len(vernetzt.dreiecke)} Dreiecke")
    unten, oben = vernetzt.punkte.min(axis=0), vernetzt.punkte.max(axis=0)
    pruefe(
        abs(unten[0] - kasten.XMin) < 1e-3 and abs(oben[2] - kasten.ZMax) < 1e-3,
        f"{name}: Netz liegt woanders ({unten}, {oben}; {kasten})",
    )
pruefe(stl_teil.netz_fuer(Part.makeBox(1, 2, 3)) is None, "ein Quader gilt als STL")
# Je Fläche vernetzt (vierachs_flaechen.vernetze): die Dreiecke mit der Nummer ihrer Fläche –
# makeShapeFromMesh ordnet die Flächen anders als die Dreiecke.
from camaddon import vierachs_flaechen as vfl  # noqa: E402

fnetz = vfl._vernetze(klon.Shape, 0.01)
pruefe(len(fnetz.flaeche) == netz.CountFacets and fnetz.anzahl == netz.CountFacets, "Flächennetz")
for j in (1, len(fnetz.flaeche) // 3, len(fnetz.flaeche) - 1):
    ecken = sorted(
        tuple(round(c, 4) for c in v.Point)
        for v in klon.Shape.getElement(f"Face{fnetz.flaeche[j] + 1}").Vertexes
    )
    soll = sorted(tuple(round(c, 4) for c in q) for q in fnetz.netz.punkte[fnetz.netz.dreiecke[j]])
    pruefe(ecken == soll, f"Dreieck {j} gehört nicht zu Face{fnetz.flaeche[j] + 1}")
schieben = FreeCAD.Matrix()
schieben.move(V(0, 0, 1))
anders = teil.Shape.transformGeometry(schieben)  # verschoben in der Geometrie, nicht in der Lage
pruefe(stl_teil.netz_fuer(anders) is None, "verschobene Geometrie ohne Lage erkannt")
bewegt = teil.Shape.copy()
bewegt.Placement = FreeCAD.Placement(V(5, 0, 0), FreeCAD.Rotation(V(0, 1, 0), 30))
gefunden = stl_teil.netz_fuer(bewegt)
pruefe(
    gefunden is not None and abs(gefunden[0][:, 0].min() - bewegt.BoundBox.XMin) < 1e-3,
    "bewegte Form (Lage) nicht erkannt",
)

# --- Zwei Fassungen eines Teils: jede bekommt ihr eigenes Netz ------------------------------------
# Dieselbe Platte mit einer Tasche 8 und 5 mm tief: gleich viele Dreiecke, derselbe Hüllquader, und
# der Körper heißt immer „TeilAusStl“. Gelöscht und neu geholt, kam das alte Netz zurück – das
# 3D-Schlichten fuhr 3 mm in den Taschenboden.
import numpy as np  # noqa: E402

from camaddon import stl_anzeige  # noqa: E402


def platte(tief, n=16):
    """Das Netz einer Platte 60 × 60 × 30 mit einer Tasche in der Mitte, `tief` mm tief."""
    x = np.linspace(0, 60, n + 1)
    z = np.full((n + 1, n + 1), 30.0)
    z[5:12, 5:12] -= tief

    def p(i, j, oben):
        return V(x[i], x[j], z[i, j] if oben else 0.0)

    ecken = []
    for i in range(n):
        for j in range(n):
            for oben in (1, 0):
                a, b, c, e = (p(i + k, j + m, oben) for k, m in ((0, 0), (1, 0), (1, 1), (0, 1)))
                ecken += [a, b, c, a, c, e] if oben else [a, c, b, a, e, c]
        for wand in (
            lambda k, o: p(k, 0, o),
            lambda k, o: p(n - k, n, o),
            lambda k, o: p(0, n - k, o),
            lambda k, o: p(n, k, o),
        ):
            a, b, c, e = wand(i, 0), wand(i + 1, 0), wand(i + 1, 1), wand(i, 1)
            ecken += [a, b, c, a, c, e]
    return Mesh.Mesh(ecken)


def taschenboden(punkte):
    """Das kleinste z über der Unterseite in der Mitte der Platte."""
    q = np.asarray([tuple(p)[:3] for p in punkte], dtype=float)
    mitte = (abs(q[:, 0] - 30) < 5) & (abs(q[:, 1] - 30) < 5) & (q[:, 2] > 1)
    return round(float(q[mitte][:, 2].min()), 3)


def geholt(dokument, tief):
    n = dokument.addObject("Mesh::Feature", "Platte")
    n.Mesh = platte(tief)
    t, _b = stl_teil.koerper_aus_netz(dokument, n)
    dokument.recompute()
    return n, t


dok_p = FreeCAD.newDocument("StlPlatte")
netz_a, teil_a = geholt(dok_p, 8.0)
name_a = teil_a.Name
pruefe(teil_a.Shape.countElement("Face") >= stl_teil.NETZ_AB, "Platte: zu wenige Flächen")
pruefe(taschenboden(vh.vernetze(teil_a.Shape).punkte) == 22.0, "Platte, Tasche 8 tief")
pruefe(taschenboden(stl_anzeige._daten(teil_a)[0]) == 22.0, "Anzeige, Tasche 8 tief")
dok_p.removeObject(teil_a.Name)
dok_p.removeObject(netz_a.Name)
_netz_b, teil_b = geholt(dok_p, 5.0)
pruefe(teil_b.Name == name_a, f"der neue Körper heißt anders ({teil_b.Name}): nichts geprüft")
boden = taschenboden(vh.vernetze(teil_b.Shape).punkte)
pruefe(boden == 25.0, f"geänderte Fassung geholt: Taschenboden im Netz {boden} statt 25")
boden = taschenboden(vfl._vernetze(teil_b.Shape, 0.01).netz.punkte)
pruefe(boden == 25.0, f"geänderte Fassung geholt: Taschenboden im Flächennetz {boden} statt 25")
boden = taschenboden(stl_anzeige._daten(teil_b)[0])
pruefe(boden == 25.0, f"geänderte Fassung geholt: Taschenboden in der Anzeige {boden} statt 25")

# Beide zugleich offen, gefragt mit einer Kopie wie im Nebenrechner (dieselbe Geometrie, aber für
# OpenCascade eine andere Form): jede das eigene, eine dritte Fassung keins.
_netz_c, teil_c = geholt(dok_p, 8.0)
schraeg = FreeCAD.Placement(V(7, -3, 0), FreeCAD.Rotation(V(0, 0, 1), 30))
for objekt, soll in ((teil_b, 25.0), (teil_c, 22.0)):
    kopie = objekt.Shape.copy()
    pruefe(taschenboden(vh.vernetze(kopie).punkte) == soll, f"beide offen: nicht {soll}")
    je_flaeche = stl_teil.flaechennetz_fuer(kopie)
    pruefe(je_flaeche is not None, "beide offen: keine Flächen zum Netz")
    gedreht = objekt.Shape.copy()
    gedreht.Placement = schraeg
    gefunden = stl_teil.netz_fuer(gedreht)
    pruefe(gefunden is not None, "beide offen: gedreht nicht erkannt")
    if gefunden is not None:
        zurueck = [schraeg.inverse().multVec(V(*p)) for p in gefunden[0]]
        pruefe(taschenboden(zurueck) == soll, f"beide offen, gedreht: nicht {soll}")
dritte = stl_teil.koerper(platte(6.5))
pruefe(dritte.countElement("Face") == teil_b.Shape.countElement("Face"), "dritte: andere Zahl")
pruefe(stl_teil.netz_fuer(dritte) is None, "eine Form ohne eigenes Netz bekommt ein fremdes")
FreeCAD.closeDocument(dok_p.Name)

zufall = np.random.default_rng(1)
wolke = np.round(zufall.uniform(-900, 900, (4000, 3)) * 8) / 8  # auch genau auf den Würfelkanten
gestoert = zufall.permutation(wolke + zufall.uniform(-9e-4, 9e-4, wolke.shape))
pruefe(stl_teil._dieselben_punkte(wolke, gestoert), "dieselben Punkte nicht erkannt")
gestoert[17, 1] += 0.01
pruefe(not stl_teil._dieselben_punkte(wolke, gestoert), "ein Punkt 0,01 mm daneben gilt als gleich")
pruefe(not stl_teil._dieselben_punkte(wolke, wolke[1:]), "ein fehlender Punkt fällt nicht auf")

# --- Kollision (P-2026-10-11-101): genau, aber nur mit den Flächen in der Nähe -------------------
import types  # noqa: E402

from camaddon import kollision as kb  # noqa: E402

verbund = Part.makeCompound([klon.Shape.copy()])  # wie kollision._teil_form
stl_daten = stl_teil.flaechennetz_fuer(verbund)
pruefe(stl_daten is not None, "Verbund aus dem Klon nicht als STL erkannt")
if stl_daten is not None:
    teil_k = kb.Koerper("Teil", kb.TEIL, verbund, None, FreeCAD.Placement(), stl=stl_daten)
    welt = types.SimpleNamespace(_fehler=set(), ergebnis=None)
    welt._abstand_stl = lambda stl, werkzeug: kb._Welt._abstand_stl(welt, stl, werkzeug)
    welt._abstand_stl_netz = lambda stl, anderer: kb._Welt._abstand_stl_netz(welt, stl, anderer)
    kasten = verbund.BoundBox
    for name, quader in (
        ("nah", Part.makeBox(4, 4, 4, V(kasten.XMin + 20, kasten.YMax + 2, -2))),
        ("weit", Part.makeBox(4, 4, 4, V(kasten.XMin + 20, kasten.YMax + 60, -2))),
        ("drin", Part.makeBox(4, 4, 4, V(kasten.XMin + 20, -2, -2))),
    ):
        anderer = kb.Koerper(name, kb.MASCHINE, quader, None, FreeCAD.Placement())
        ist, _stelle = kb._Welt._abstand(welt, teil_k, anderer)
        wahr = verbund.distToShape(quader)[0]
        if name == "weit":
            pruefe(kb.AUSSCHNITT_RAND <= ist <= wahr + 1e-9, f"weit: {ist} (wahr {wahr})")
        else:
            pruefe(abs(ist - wahr) < 1e-6, f"{name}: {ist} statt {wahr}")
    pruefe(teil_k.netz() is not None and teil_k.netz().toleranz > 0, "Netz des Teils fehlt")
    # Ein Werkzeugteil mit Kapsel (P-2026-10-11-109): nur die Dreiecke, die näher sein können –
    # derselbe Abstand wie OpenCascade gegen das ganze Teil, nah, schräg und weit weg.
    for name, lage in (
        (
            "schaft nah",
            FreeCAD.Placement(V(kasten.XMin + 20, kasten.YMax + 1.5, 0), FreeCAD.Rotation()),
        ),
        (
            "schaft schräg",
            FreeCAD.Placement(
                V(kasten.XMin + 15, kasten.YMax + 3, 5), FreeCAD.Rotation(V(1, 0, 0), 60)
            ),
        ),
        (
            "schaft weit",
            FreeCAD.Placement(V(kasten.XMin + 20, kasten.YMax + 40, 0), FreeCAD.Rotation()),
        ),
        # Ein Schaft im Teil (P-2026-10-18-73/-74): Abstand 0 – ohne alle Dreiecke in seiner
        # Kapsel auf einmal an OpenCascade (am Geist 36 s und 319 s je Stelle).
        (
            "schaft durch",
            FreeCAD.Placement(V(kasten.XMin + 20, kasten.YMax - 3, -2), FreeCAD.Rotation()),
        ),
        (
            "schaft quer durch",
            FreeCAD.Placement(
                V(kasten.XMin + 20, kasten.YMax + 2, 0), FreeCAD.Rotation(V(1, 0, 0), 90)
            ),
        ),
    ):
        zylinder = Part.makeCylinder(2.0, 12.0)
        schaft = kb.Koerper(
            name, kb.MASCHINE, zylinder, None, FreeCAD.Placement(),
            kapseln=(((0.0, 0.0, 0.0), (0.0, 0.0, 12.0), 2.0, True),),
        )  # fmt: skip
        schaft.form.Placement = lage
        teil_k.form.Placement = FreeCAD.Placement()
        beginn = time.perf_counter()
        ist, _stelle = kb._Welt._abstand(welt, teil_k, schaft)
        dauer = time.perf_counter() - beginn
        wahr = verbund.distToShape(schaft.form)[0]
        print(f"Kollision {name}: {ist:.4f} (wahr {wahr:.4f}) in {dauer:.2f} s")
        if name == "schaft weit":
            pruefe(kb.AUSSCHNITT_RAND <= ist <= wahr + 1e-9, f"{name}: {ist} (wahr {wahr})")
        else:
            pruefe(abs(ist - wahr) < 1e-6, f"{name}: {ist} statt {wahr}")
    # Gegenleser zu P-74: Ein Halter (Kapsel R 25 mit runder Kappe) in einer Tasche, 20 mm über
    # dem Boden, 12 mm neben den Wänden. Der Boden liegt in der Kappe (Schranke < 0), die Wände
    # haben die Schranke 12 – über AUSSCHNITT_RAND, nicht in der Auswahl. Ehrlich ist dann
    # höchstens AUSSCHNITT_RAND, nicht die 20 bis zum Boden (sonst führe die Kollision im Schritt
    # bis 8 mm in die Wand).
    tasche = Part.makeBox(100, 100, 40).cut(Part.makeBox(74, 74, 31, V(13, 13, 10)))
    tasche_netz = MeshPart.meshFromShape(Shape=tasche, MaxLength=8.0)
    dok_t = FreeCAD.newDocument("StlTasche")
    netz_t = dok_t.addObject("Mesh::Feature", "Tasche")
    netz_t.Mesh = tasche_netz
    teil_t, _b = stl_teil.koerper_aus_netz(dok_t, netz_t)
    dok_t.recompute()
    verbund_t = Part.makeCompound([teil_t.Shape.copy()])
    stl_t = stl_teil.flaechennetz_fuer(verbund_t)
    pruefe(stl_t is not None, f"Tasche nicht als STL erkannt ({tasche_netz.CountFacets} Dreiecke)")
    if stl_t is not None:
        tasche_k = kb.Koerper("Tasche", kb.TEIL, verbund_t, None, FreeCAD.Placement(), stl=stl_t)
        halter_k = kb.Koerper(
            "Halter", kb.MASCHINE, Part.makeCylinder(25.0, 10.0), None, FreeCAD.Placement(),
            kapseln=(((0.0, 0.0, 0.0), (0.0, 0.0, 10.0), 25.0, True),),
        )  # fmt: skip
        halter_k.form.Placement = FreeCAD.Placement(V(50, 50, 30), FreeCAD.Rotation())
        ist, _stelle = kb._Welt._abstand(welt, tasche_k, halter_k)
        wahr = verbund_t.distToShape(halter_k.form)[0]
        print(f"Kollision Halter in der Tasche: {ist:.4f} (wahr {wahr:.4f})")
        pruefe(
            min(wahr, kb.AUSSCHNITT_RAND) - 1e-6 <= ist <= wahr + 1e-6,
            f"Halter in der Tasche: {ist} (wahr {wahr}) – mehr als der wahre Abstand",
        )
    FreeCAD.closeDocument(dok_t.Name)

# --- „Bearbeitung“ (P-2026-10-11-103): die Fragen je Fläche aus den Dreiecken ------------------
# Gegen den gewöhnlichen Weg (Fläche für Fläche bei OpenCascade) an einer Kopie, deren Geometrie
# verschoben ist – die erkennt netz_fuer() nicht.
from camaddon import hoehenfeld as hf  # noqa: E402
from camaddon import schlichten3d_bahn as s3b  # noqa: E402
from camaddon import zugang as zg  # noqa: E402

pruefe(stl_teil.daten(form) is not None, "Dreiecksdaten fehlen")
verschieben = FreeCAD.Matrix()
verschieben.move(V(0, 0, 100))
gewoehnlich = form.transformGeometry(verschieben)
pruefe(stl_teil.daten(gewoehnlich) is None, "verschobene Kopie gilt als STL")
alle_namen = [f"Face{i + 1}" for i in range(len(form.Faces))]
oben_stl = sorted(e.name for e in hf.ebenen_oben(form))
oben_occ = sorted(e.name for e in hf.ebenen_oben(gewoehnlich))
pruefe(oben_stl == oben_occ, f"Ebenen oben: {len(oben_stl)} statt {len(oben_occ)}")
frei_stl = s3b.freiformflaechen(form, alle_namen)
frei_occ = [n for n in alle_namen if s3b.ist_freiform(gewoehnlich, n)]
pruefe(frei_stl == frei_occ, f"Freiform: {len(frei_stl)} statt {len(frei_occ)}")
pruefe(
    all(s3b.ist_freiform(form, n) for n in frei_stl[:50])
    and not any(s3b.ist_freiform(form, n) for n in oben_stl),
    "ist_freiform je Name",
)
unten_name = zg.spannflaeche_unten(form)
pruefe(
    unten_name is not None and nahe(form.getElement(unten_name).BoundBox.ZMax, 0.0, 1e-6),
    f"Spannfläche unten: {unten_name}",
)
z = zg.zugang(form, spannflaeche=unten_name)
von_oben = z.richtungen[0] if z.richtungen else None
pruefe(von_oben is not None and von_oben.achse[2] > 0.999, "Zugang: nicht zuerst von oben")
gesehen = set(von_oben.flaechen) if von_oben else set()
irgendwo = set().union(*(r.flaechen for r in z.richtungen)) | set(z.unerreichbar)
pruefe(irgendwo == set(alle_namen) - {unten_name}, "Zugang: Flächen fehlen oder doppelt")
pruefe(sum(len(r.flaechen) for r in z.richtungen) + len(z.unerreichbar) == len(irgendwo), "doppelt")
pruefe(unten_name not in gesehen, "Zugang: die Standfläche von oben gesehen")
# Der Kopf (Kugel) von oben ganz zu sehen, der Kegel darunter von der Seite: oben mehr als die
# Hälfte der Freiform, und 3D-Schlichten fräst sie.
pruefe(len(gesehen & set(frei_stl)) > len(frei_stl) / 2, f"von oben {len(gesehen)}")
from camaddon import fraeserform as ff  # noqa: E402
from camaddon import werkzeuge as wz  # noqa: E402

kugel = ff.von_werkzeug(wz.Werkzeug(nummer=2, art=wz.KUGELFRAESER, durchmesser=6, schneiden=2))
werte = s3b.Schlichtwerte(kugel, oben=hoehe + 2, sicher=hoehe + 10, grathoehe=0.05)
bahn = s3b.planen(form, sorted(gesehen & set(frei_stl)), werte)
pruefe(len(bahn.punkte) > 100, f"3D-Schlichten: {len(bahn.punkte)} Punkte")

# Ein Maschinenteil ohne Kapseln (P-2026-10-11-110): die Netzschranke Netz gegen Netz ist nie mehr
# als der wahre Abstand und liegt nah an ihm (ein Quader: sein Netz ist er selbst).
if stl_daten is not None:
    welt._netz_fehl = {}
    for name, ort in (
        ("nah", V(kasten.XMin + 20, kasten.YMax - 2.0, -2)),
        ("weiter", V(kasten.XMin + 20, kasten.YMax + 1.8, -2)),
    ):
        quader = kb.Koerper(name, kb.MASCHINE, Part.makeBox(6, 6, 6), None, FreeCAD.Placement())
        quader.form.Placement = FreeCAD.Placement(ort, FreeCAD.Rotation())
        teil_k.form.Placement = FreeCAD.Placement()
        paar = types.SimpleNamespace(a=quader, b=teil_k)
        schranke, _knapp = kb._Welt._netzschranke_stl(
            welt, paar, lambda k: k.form.Placement, kb.WARNABSTAND
        )
        wahr = verbund.distToShape(quader.form)[0]
        pruefe(schranke <= wahr + 1e-9, f"{name}: Schranke {schranke} über dem Abstand {wahr}")
        deckel = kb.WARNABSTAND + kb.NETZ_SCHRITT  # weiter sucht sie nicht
        pruefe(
            schranke >= min(wahr, deckel) - 0.1, f"{name}: Schranke {schranke} zu klein ({wahr})"
        )
        if name == "nah":
            pruefe(0 < wahr < deckel, f"Quader nicht nah genug: {wahr}")

# --- formteile.flaechen: wenige einzeln, viele auf einmal – dieselben ------------------------
wenige = ft.flaechen(form, [0, 5, len(form.Faces), -1, 7])
pruefe([n for n, _f in wenige] == [0, 5, 7], f"wenige: {[n for n, _f in wenige]}")
alle = list(range(len(form.Faces)))
viele = ft.flaechen(form, alle)
pruefe(len(viele) == len(form.Faces) > ft.EINZELN_BIS, "viele: Anzahl")
pruefe(
    all(f.isSame(form.getElement(f"Face{n + 1}")) for n, f in viele[:: max(1, len(viele) // 50)]),
    "viele: andere Flächen",
)
FreeCAD.closeDocument(dok.Name)

if fehler:
    raise AssertionError("\n".join(fehler))
print()  # FreeCADCmd 1.1 schreibt Fortschritt ohne Zeilenende davor
print("OK test_stl_teil.py", flush=True)
