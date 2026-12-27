# Prüft den Abtrag mit schräg stehendem Werkzeug (schraeg_abtrag.py; legros im Forum, 2026-10-10:
# ein Kegel mit „Flanke“ auf der Beispielmaschine 5-Achs Tisch/Tisch, der Abspieler trug nichts ab;
# Manuel, 2026-10-11: „dann muss man das ändern“). Ein Kegel Ø 50 → Ø 30, 30 hoch, auf einer Platte
# 80 × 80 × 10, das Rohteil ein Kasten; „Flanke“ mit einem Schaftfräser Ø 10 (35 mm Schneide: ein
# Umlauf; 12 mm: drei Lagen). Bisher kein Abtrag (restmaterial, simultan_restbild: None); jetzt
# steht auf dem Mantel noch der Kegel, unten am Fuß ist ein Ring bis auf die Platte weg, in der Ecke
# steht das Rohteil. Dazu tiefste() an einem schrägen Zylinder und einer Kapsel nachgerechnet. Und
# der Halter (flanke_bahn.halter_pruefen): mit 12 mm Schneide steht der ER16 32 mm von der Spitze,
# in den unteren Lagen im Kegel – frei wäre er ab gut 41 mm; mit 35 mm Schneide ist er frei.
import math
import os
import pathlib
import sys
import tempfile

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import numpy as np
import Part
import Path.Main.Job as PathJob
from Path.Tool.camassets import user_asset_store

from camaddon import abfahren as ab
from camaddon import beispielmaschine, simultan_restbild, sprache
from camaddon import flanke as flop
from camaddon import flanke_bahn as fb
from camaddon import fraeserform as ff
from camaddon import halter as hl
from camaddon import job_schnittwerte as js
from camaddon import nebenrechner as nr
from camaddon import reichweite as rw
from camaddon import restmaterial as rm
from camaddon import schraeg_abtrag as sa
from camaddon import uebergabe_werkzeuge as ue
from camaddon import werkzeuge as wz

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


V = FreeCAD.Vector
sprache.setze_sprache("de")

# --- tiefste(): ein schräger Zylinder und eine Kapsel, Punkt für Punkt nachgerechnet -------------
achse = np.array([math.sin(math.radians(30)), 0.0, math.cos(math.radians(30))])
# Das Raster neben den Kanten (genau auf ihnen träfe die Abtastung den Berührpunkt nicht).
xs, ys = np.meshgrid(np.linspace(-7.93, 20.07, 57), np.linspace(-7.97, 8.03, 33), indexing="ij")
for kugel in (False, True):
    z = sa.tiefste(xs, ys, (0.0, 0.0, 0.0), achse, 5.0, 20.0, kugel)
    for (i, j), zz in np.ndenumerate(z):
        # Die Senkrechte durch die Zelle, fein abgetastet: der tiefste Punkt im Körper – der
        # Zylinder über der Grundfläche bis 20 mm, mit Kugel die Halbkugel um 5 mm über der Spitze.
        hoehen = np.linspace(-6.0, 25.0, 31001)
        punkte = np.stack(
            [np.full_like(hoehen, xs[i, j]), np.full_like(hoehen, ys[i, j]), hoehen], 1
        )
        t = punkte @ achse
        abstand = np.linalg.norm(punkte - t[:, None] * achse, axis=1)
        drin = (abstand <= 5.0) & (t >= (5.0 if kugel else 0.0)) & (t <= 20.0)
        if kugel:
            drin |= np.linalg.norm(punkte - 5.0 * achse, axis=1) <= 5.0
        soll = hoehen[drin].min() if drin.any() else math.inf
        if not (abs(zz - soll) < 2e-3 or (math.isinf(zz) and math.isinf(soll))):
            pruefe(
                False,
                f"tiefste kugel={kugel} bei ({xs[i, j]:.1f}, {ys[i, j]:.1f}): {zz} statt {soll}",
            )
            break

# --- Eilgänge durch stehendes Rohteil, das Werkzeug schräg ---------------------------------------
# Kasten 60 × 60 × 20, Schaftfräser Ø 10 unter 45°. Geerbt war die Prüfung für senkrechte
# Werkzeuge: Mit der Spitze 2 mm über dem Kasten war für sie alles frei, der schräge Fräser reicht
# dort aber 1,5 mm hinein („Spitze darüber“).
SCHRAEG = (math.sin(math.radians(45)), 0.0, math.cos(math.radians(45)))


def eilgaenge(bahn, kugel=False):
    """`bahn`: [(Eilgang?, Spitze, Achse)] → [(Station, Tiefe)] und wie viele ausgelassen."""
    q = rm.Quader(0.0, 60.0, 0.0, 60.0, 0.0, 20.0)
    form = ff.kugel(5.0) if kugel else ff.scheibe(5.0)
    n = len(bahn)
    abtrag = sa.SchraegAbtrag(
        q, [p for _e, p, _a in bahn], [a for _e, _p, a in bahn], np.zeros(n, dtype=int),
        np.ones(n, dtype=bool), {0: form}, {0: (5.0, 25.0, kugel)}, 0.0, [],
    )  # fmt: skip
    funde = abtrag.eilgaenge_ins_material([e for e, _p, _a in bahn])
    pruefe(float(q.h.min()) == 20.0, "Eilgänge: das Bild im Abspieler ist nicht mehr frisch")
    return funde, getattr(abtrag, "ausgelassen", 0)


OBEN = (0.0, 0.0, 1.0)
gedreht = [
    (True, (30.0, 30.0, 40.0), (math.sin(math.radians(w)), 0.0, math.cos(math.radians(w))))
    for w in range(46)
]
for name, kugel, bahn, soll in (
    ("durch die Kante", False,
     [(True, (70, -20, 15), SCHRAEG), (True, (30, -20, 15), SCHRAEG),
      (True, (30, 80, 15), SCHRAEG)], [2]),
    ("Spitze darüber", False, [(True, (30, -20, 22), SCHRAEG), (True, (30, 80, 22), SCHRAEG)], [1]),
    ("darüber", False, [(True, (30, -20, 24), SCHRAEG), (True, (30, 80, 24), SCHRAEG)], []),
    ("gefräst und zurück", False,
     [(True, (30, -20, 15), SCHRAEG), (False, (30, 80, 15), SCHRAEG),
      (True, (30, -20.2, 15), SCHRAEG)], []),
    ("gefräst und zurück, Kugel", True,
     [(True, (30, -20, 15), SCHRAEG), (False, (30, 80, 15), SCHRAEG),
      (True, (30, -20.2, 15), SCHRAEG)], []),
    ("gefräst, tiefer zurück", False,
     [(True, (30, -20, 15), SCHRAEG), (False, (30, 80, 15), SCHRAEG),
      (True, (30, 80, 13), SCHRAEG), (True, (30, -20, 13), SCHRAEG)], [3]),
    ("aus dem Loch längs der Achse", False,
     [(True, (40, 30, 30), SCHRAEG), (False, (20, 30, 10), SCHRAEG),
      (True, (40, 30, 30), SCHRAEG)], []),
    ("aus einer Nut, tiefer als die Schneide lang ist", False,
     [(False, (-20, 30, -9), SCHRAEG), (False, (30, 30, -9), SCHRAEG),
      (True, (60, 30, 21), SCHRAEG)], []),
    ("senkrecht hinein", False,
     [(True, (30, 30, 30), OBEN), (True, (30, 30, 12), OBEN)], [1]),
    ("schwenken über dem Teil", False, gedreht, []),
    ("schwenken, dann schräg hinein", False,
     [*gedreht, (True, (30, 30, 12), SCHRAEG)], [46]),
):  # fmt: skip
    funde, ausgelassen = eilgaenge(bahn, kugel)
    pruefe(
        [k for k, _t in funde] == soll and ausgelassen == 0,
        f"Eilgang {name}: {funde}, {ausgelassen}",
    )
tief = eilgaenge([(True, (30, -20, 15), SCHRAEG), (True, (30, 80, 15), SCHRAEG)])[0][0][1]
pruefe(4.0 < tief < 9.0, f"Eilgang durch die Kante: {tief:.2f} mm tief")
FLACH = (math.cos(math.radians(5)), 0.0, math.sin(math.radians(5)))
funde, ausgelassen = eilgaenge([(True, (30, -20, 10), FLACH), (True, (30, 80, 10), FLACH)])
pruefe(funde == [] and ausgelassen == 1, f"fast waagrecht: {funde}, {ausgelassen}")

# Rechenzeit, gezählt in Zellen: Ein langer Eilgang schräg über ein großes Teil rechnete je
# Teilschritt das Umrechteck des ganzen Eilgangs (200 × 150 mm: 4,1 s, 300 × 200 mm: 14 s) statt
# nur die Zellen unter dem Werkzeug – ohne Rechenkern gezählt, dort rechnet tiefste().
zellen = [0]
tiefste_echt, kern_bereit = sa.tiefste, sa.kern.bereit


def tiefste_gezaehlt(xs, *rest):
    zellen[0] += xs.size
    return tiefste_echt(xs, *rest)


sa.tiefste, sa.kern.bereit = tiefste_gezaehlt, lambda: False
try:
    gross = sa.SchraegAbtrag(
        rm.Quader(0.0, 200.0, 0.0, 150.0, 0.0, 50.0), [(10, 10, 56), (190, 140, 56)],
        [SCHRAEG, SCHRAEG], np.zeros(2, dtype=int), np.ones(2, dtype=bool), {0: ff.scheibe(10.0)},
        {0: (10.0, 30.0, False)}, 0.0, [],
    )  # fmt: skip
    funde = gross.eilgaenge_ins_material([True, True])
finally:
    sa.tiefste, sa.kern.bereit = tiefste_echt, kern_bereit
pruefe(len(funde) == 1 and abs(funde[0][1] - 0.72) < 0.1, f"diagonal: {funde}")
# 444 Teilschritte nur unter dem Werkzeug, dazu einmal abgetragen: 6,6 Millionen Zellen – mit dem
# ganzen Umrechteck je Teilschritt über 50 Millionen.
pruefe(zellen[0] < 10_000_000, f"diagonaler Eilgang: {zellen[0]} Zellen gerechnet")

# Ein Kegelsenker 90° Ø 20 unter 45°, 1 mm frei neben der Kante eines Klotzes: Als Zylinder mit
# seinem ganzen Durchmesser stünde er darin, seine Flanke steht hier senkrecht daneben.
senker = ff.kegel(0.0, 10.0, 10.0)
for name, innen, soll in (
    ("als Zylinder", None, True),
    ("mit seiner Form", {0: sa.stufen(senker, 10.0)}, False),
):
    neben = sa.SchraegAbtrag(
        rm.Quader(0.0, 30.0, 0.0, 60.0, 0.0, 20.0), [(31, -20, 15), (31, 80, 15)],
        [SCHRAEG, SCHRAEG], np.zeros(2, dtype=int), np.ones(2, dtype=bool), {0: senker},
        {0: (10.0, 10.0, False)}, 0.0, [], innen,
    )  # fmt: skip
    funde = neben.eilgaenge_ins_material([True, True])
    pruefe(bool(funde) == soll, f"Senker {name}: {funde}")
# Und mitten durch den Klotz findet er ihn mit seiner Form auch.
mitten = sa.SchraegAbtrag(
    rm.Quader(0.0, 30.0, 0.0, 60.0, 0.0, 20.0), [(20, -20, 15), (20, 80, 15)],
    [SCHRAEG, SCHRAEG], np.zeros(2, dtype=int), np.ones(2, dtype=bool), {0: senker},
    {0: (10.0, 10.0, False)}, 0.0, [], {0: sa.stufen(senker, 10.0)},
)  # fmt: skip
funde = mitten.eilgaenge_ins_material([True, True])
pruefe(len(funde) == 1 and funde[0][1] > 4.0, f"Senker durch den Klotz: {funde}")
# Der Weg von der Operation davor (anfaenge), schon mit dem neuen Werkzeug: quer durch den Klotz –
# sonst gehört das Stück zwischen zwei Operationen zu keiner. Über ihm: nichts.
for anfang, soll in (((40.0, 30.0, 10.0), True), ((-10.0, 30.0, 45.0), False), (None, False)):
    grenze = sa.SchraegAbtrag(
        rm.Quader(0.0, 30.0, 0.0, 60.0, 0.0, 20.0), [(-10, -20, 40), (-10, 30, 10 if soll else 40)],
        [(0, 0, 1), (0, 0, 1)], np.array([0, 1]), np.ones(2, dtype=bool),
        {0: ff.scheibe(5.0), 1: ff.scheibe(5.0)}, {0: (5.0, 20.0, False), 1: (5.0, 20.0, False)},
        0.0, [],
    )  # fmt: skip
    grenze.anfaenge = {} if anfang is None else {1: anfang}
    funde = grenze.eilgaenge_ins_material([True, True])
    pruefe(bool(funde) == soll, f"Übergang ab {anfang}: {funde}")
# Quer hinein am Übergang, dann nur hoch: ein Crash, nicht noch einer in der eigenen Bahn.
hoch = [(-10, 30, 40), (15, 30, 10), (15, 30, 40)]
for achse in ((0, 0, 1), SCHRAEG):
    einmal = sa.SchraegAbtrag(
        rm.Quader(0.0, 30.0, 0.0, 60.0, 0.0, 20.0), hoch, [achse] * 3, np.array([0, 1, 1]),
        np.ones(3, dtype=bool), {0: ff.scheibe(5.0), 1: ff.scheibe(5.0)},
        {0: (5.0, 20.0, False), 1: (5.0, 20.0, False)}, 0.0, [],
    )  # fmt: skip
    einmal.anfaenge = {1: (-10.0, 30.0, 10.0)}
    funde = einmal.eilgaenge_ins_material([True] * 3)
    print("quer hinein, dann hoch:", achse, funde)
    pruefe([k for k, _t in funde][:1] == [1], f"Übergang {achse}: {funde}")
    if achse == (0, 0, 1):
        pruefe(len(funde) == 1, f"doppelt gemeldet: {funde}")
# Die Zylinder liegen alle in der Form, die äußersten auf ihrem Rand.
for form in (ff.torus(10.0, 2.0), senker, ff.radien(3.0, 4.0, 7.0), ff.scheibe(5.0)):
    for versatz, radius, _laenge, _kugel in sa.stufen(form, 20.0):
        pruefe(float(form.hoehe(radius)) <= versatz + 1e-9, f"{form}: {versatz}, {radius}")
    pruefe(abs(max(k[1] for k in sa.stufen(form, 20.0)) - form.radius) < 1e-9, f"{form}: Rand")

# --- Der Kegel mit „Flanke“ auf der 5-Achs-Maschine ---------------------------------------------
platte = Part.makeBox(80, 80, 10)
kegel = Part.makeCone(25, 15, 30, V(40, 40, 10))
teil = platte.fuse(kegel).removeSplitter()
mantel = [f"Face{i + 1}" for i in range(len(teil.Faces)) if fb.ist_wand(teil, f"Face{i + 1}")]
pruefe(len(mantel) == 1, f"Wände: {mantel}")

user_asset_store.set_dir(pathlib.Path(tempfile.mkdtemp()))
asm, ma = beispielmaschine.fuenfachs_tisch_tisch()
pruefung = rw.Pruefung(asm, ma)


def abtrag_mit(schneide):
    werkzeug = wz.Werkzeug(
        nummer=5,
        name=f"VHM 10 – {schneide:g}",
        art=wz.SCHAFTFRAESER,
        durchmesser=10.0,
        schneiden=4,
        schneidenlaenge=schneide,
        schneidstoff=wz.VHM,
    )
    werkzeug.schnittwerte[wz.ALLE] = [
        wz.Einsatz(art=wz.SCHLICHTEN, ae=0.3, ap=20.0, vc=150.0, fz=0.04)
    ]
    # Mit kurzer Schneide prüft die Flanke den Halter (ohne: „ohne Halter geprüft“) – ein ER16.
    bibliothek = wz.Bibliothek([wz.standardwerkzeug(), werkzeug])
    halter = hl.aus_vorlage("er16")
    werkzeug.halter = halter.kennung
    werkzeug.gesamtlaenge = schneide + 40.0
    bibliothek.halter = [halter]
    bibliothek.speichern()
    ue.uebergeben(bibliothek)
    doc = FreeCAD.newDocument("Kegel")
    objekt = doc.addObject("Part::Feature", "Teil")
    objekt.Shape = teil
    doc.recompute()
    job = PathJob.Create("Job", [objekt])
    job.Stock.ExtZpos = 0.0
    doc.recompute()
    tc = js.controller_ohne_transaktion(doc, job, werkzeug, werkzeug.schnittwerte[wz.ALLE][0])
    doc.recompute()
    op = flop.lege_an(job, tc, flaechen=mantel)
    doc.recompute()
    fahrt = ab.abfahrt(pruefung, job, rw.nullpunkt(job), bibliothek)
    spitzen = fahrt.am_werkstueck()
    return doc, job, op, fahrt, spitzen, werkzeug, bibliothek


for schneide, lagen in ((35.0, 1), (12.0, 3)):
    doc, job, op, fahrt, spitzen, werkzeug, bibliothek = abtrag_mit(schneide)
    # Der Halter (flanke_bahn.halter_pruefen): mit 12 mm Schneide steht der ER16 in den unteren
    # Lagen im Kegel – die Bahn sagt es und wie weit das Werkzeug herausstehen müsste. Seit dem
    # Kegel in Stufen (P-2026-10-30-02/-03) 34,5 statt 40–44 mm – genau nachgemessen (OpenCascade,
    # die Körper an jeder zweiten Stelle): 34 mm heraus noch 2 mm³ im Teil, 34,5 mm frei.
    koerper = flop.koerper_ueber_der_schneide(werkzeug, bibliothek)
    bahn = flop.bahn_fuer(job, job.Model.Group, 5.0, schneide, mantel, koerper=koerper)
    anstoss = bahn.anstoss
    print(ascii(f"Schneide {schneide}: Koerper {koerper}, Anstoss {anstoss}"))
    if lagen == 1:
        pruefe(anstoss is None, f"Schneide {schneide}: Halter stößt an: {anstoss}")
    else:
        pruefe(
            anstoss is not None
            and abs(anstoss.heraus - 32.0) < 1e-6
            and 34.0 < anstoss.mindestens < 35.0,
            f"Schneide {schneide}: Anstoß {anstoss}",
        )
    pruefe(op.Lagen == lagen, f"Schneide {schneide}: {op.Lagen} Lagen statt {lagen}")
    pruefe(rm.fuer(fahrt, job, spitzen) is None, "restmaterial trägt schon ab?")
    pruefe(simultan_restbild.fuer(fahrt, job, spitzen) is None, "simultan_restbild trägt schon ab?")
    abtrag = sa.fuer(fahrt, job, spitzen)
    pruefe(abtrag is not None, f"Schneide {schneide}: kein Abtrag")
    if abtrag is None:
        FreeCAD.closeDocument(doc.Name)
        continue
    abtrag.bis_station(abtrag.letzte())
    q = abtrag.quader

    def hoehe(x, y, q=q):
        return float(q.h[np.argmin(np.abs(q.x - x)), np.argmin(np.abs(q.y - y))])

    oben = q.z_bis
    for winkel in range(0, 360, 30):
        w = math.radians(winkel)
        # Auf dem Mantel (r 20 → z 25): der Kegel steht, kaum mehr.
        mantel_z = hoehe(40 + 20 * math.cos(w), 40 + 20 * math.sin(w))
        pruefe(
            24.5 < mantel_z < 25.6,
            f"Schneide {schneide}, {winkel}°: auf dem Mantel {mantel_z:.2f} statt 25",
        )
        # Am Fuß außen (r 28): weg bis auf die Stirn des Fräsers – schräg wie seine Achse, am Fuß
        # auf der Platte, 3 mm weiter außen 1 mm höher (tan 18,4°).
        fuss_z = hoehe(40 + 28 * math.cos(w), 40 + 28 * math.sin(w))
        pruefe(
            10.5 < fuss_z < 11.3, f"Schneide {schneide}, {winkel}°: am Fuß {fuss_z:.2f} statt 11"
        )
        # Weiter draußen (r 37) reicht er nicht hin: das Rohteil.
        aussen_z = hoehe(40 + 37 * math.cos(w), 40 + 37 * math.sin(w))
        pruefe(aussen_z == oben, f"Schneide {schneide}, {winkel}°: außen {aussen_z:.2f}")
    pruefe(hoehe(3, 3) == oben, f"Schneide {schneide}: in der Ecke {hoehe(3, 3):.2f} statt {oben}")
    # Zurück an den Anfang: das Rohteil ganz; wieder vor: dasselbe.
    vorher = q.h.copy()
    abtrag.bis_station(0)
    pruefe(np.all(q.h == oben), "zurück an den Anfang: nicht das ganze Rohteil")
    abtrag.bis_station(abtrag.letzte())
    pruefe(np.array_equal(q.h, vorher), "noch einmal abgefahren: anders")
    # Auf den Nebenrechnern in Stücken (P-2026-10-17-39): dieselben Höhen wie allein (das
    # Minimum je Zelle hängt nicht von der Reihenfolge ab) – und sie haben wirklich gerechnet.
    alt_ab = sa.VERTEILT_AB_STATIONEN
    sa.VERTEILT_AB_STATIONEN = 1
    try:
        abtrag.bis_station(0)
        abtrag.bis_station(abtrag.letzte())
        pruefe(nr.pool().arbeiter > 0, "Stücke nicht auf den Nebenrechnern")
        pruefe(np.allclose(q.h, vorher, atol=1e-9), "verteilt anders als allein")
        sa.VERTEILT_AB_STATIONEN = 10**9
        abtrag.bis_station(0)
        abtrag.bis_station(abtrag.letzte())
        pruefe(np.array_equal(q.h, vorher), "allein (im Takt) anders")
    finally:
        sa.VERTEILT_AB_STATIONEN = alt_ab
    vergleich = abtrag.vergleich()
    pruefe(vergleich is not None, "kein Vergleich am Ende")
    FreeCAD.closeDocument(doc.Name)

# --- „Auf der Maschine prüfen“: kein Rot, wo das Höhenfeld es nicht wissen kann -------------------
import Path.Op.Custom as PathCustom  # noqa: E402

from camaddon import kollision as kb  # noqa: E402
from camaddon import schwenken as sw  # noqa: E402
from camaddon import werkzeuge_aus_cam as wac  # noqa: E402


def job_mit(form, name):
    doc = FreeCAD.newDocument(name)
    objekt = doc.addObject("Part::Feature", "Teil")
    objekt.Shape = form
    doc.recompute()
    return doc, PathJob.Create("Job", [objekt])


def eigene(job, bahn, durchmesser=10.0):
    op = PathCustom.Create("Eigene", parentJob=job)
    op.ToolController.Tool.Diameter = durchmesser
    op.Gcode = bahn
    job.Document.recompute()
    return op


def im_teil(job, op, null, a):
    """(x, y, z) am Teil → das Programmwort bei stehendem A = `a`, an der Maschine gelesen."""
    vorher = op.Gcode
    op.Gcode = ["G0 X0 Y0 Z150", f"G0 A{a:g}", "G1 X10 F100"]
    job.Document.recompute()
    kin = ab.abfahrt(pruefung, job, null, None).kinematik(0)

    def am(punkt):
        return np.array(kin.am_werkstueck(kin.stellungen(punkt, {"A": a})))

    ursprung = am((0.0, 0.0, 0.0))
    matrix = np.column_stack([am(tuple(v)) - ursprung for v in np.eye(3)])
    op.Gcode = vorher
    achse = matrix @ np.array((0.0, 0.0, 1.0))
    return (
        lambda q: "X{:.6f} Y{:.6f} Z{:.6f}".format(
            *np.linalg.solve(matrix, np.array(q) - ursprung)
        ),
        achse,
    )


def eilgaenge_am(job, null, bibliothek=None):
    """(Befunde, Gründe der Lücken) der Eilgänge durch stehendes Rohteil – mit `bibliothek`: Halter
    und Schaft darin."""
    ergebnis = kb.Ergebnis(1.0)
    fahrt = ab.abfahrt(pruefung, job, null, bibliothek)
    pruefe(all(s.stellungen is not None for s in fahrt.stationen), "nicht erreichbar")
    befunde = kb._ins_rohteil(fahrt, job, ergebnis, bibliothek)
    befunde = [b for b in befunde if (b.im_rohteil > 0) == (bibliothek is not None)]
    return befunde, [(luecke.kurz, luecke.gelb) for luecke in ergebnis.luecken]


# Eine Stufe (Boden Z 25) unter A90 quer durchgefräst, die Spitze 4 mm hinter dem Teil, dann
# senkrecht im Eilgang bis 1 mm über ihren Boden: Dort steht nichts mehr – gemeldet wurde ein Crash,
# „bis 15.00 mm tief“. Nur an der Spitze gemessen, lief die Rechnung weiter, ohne das Gefräste.
stufe = Part.makeBox(60, 20, 40).cut(Part.makeBox(30, 20, 15, V(0, 0, 25)))
doc, job = job_mit(stufe, "Stufe")
op = eigene(job, ["G0 X0 Y0 Z150"])
null = rw.nullpunkt(job, pruefung)
for a in (90.0, -90.0, 100.0):
    wort, achse = im_teil(job, op, null, a)
    seite = 1 if achse[1] > 0 else -1
    y = -4.0 if seite > 0 else 24.0
    weg = y + seite * 60
    bahn = [
        "G0 X-20 Y10 Z150",
        f"G0 A{a:g}",
        "G0 " + wort((-20, weg, 38)),
        "G0 " + wort((-20, y, 38)),
    ]
    for z in (38, 34, 30):
        bahn += [
            f"G1 {wort((-20, y, z))} F500",
            "G1 " + wort((25, y, z)),
            "G1 " + wort((-20, y, z)),
        ]
    bahn += ["G0 " + wort((-20, weg, 38)), "G0 " + wort((-20, weg, 150)), "G0 A0"]
    op.Gcode = [*bahn, "G0 X15 Y10 Z150", "G0 X15 Y10 Z26", "G1 Z25", "G0 Z150"]
    doc.recompute()
    befunde, luecken = eilgaenge_am(job, null)
    pruefe(befunde == [], f"Stufe unter A{a:g}: {[b.text() for b in befunde]}")
    pruefe(
        luecken
        == [
            (
                "Eilgänge, Halter und Schaft durch stehendes Rohteil (ein Werkzeug kommt von der Seite)",
                False,
            )
        ],
        f"Stufe unter A{a:g}, nicht geprüft: {luecken}",
    )
# Unter A45 fährt derselbe Weg durch stehendes Rohteil: weiter ein Crash, nichts ausgelassen.
wort, achse = im_teil(job, op, null, 45.0)
op.Gcode = ["G0 X-20 Y10 Z150", "G0 A45", "G0 " + wort((-20, 10, 34)), "G0 " + wort((25, 10, 34))]
doc.recompute()
befunde, luecken = eilgaenge_am(job, null)
pruefe(len(befunde) == 1 and befunde[0].ins_rohteil > 5.0, f"unter A45: {befunde}")
pruefe(luecken == [], f"unter A45, nicht geprüft: {luecken}")
# Ein Scheibenfräser zählt schräg nur mit seiner Scheibe, nicht mit 3 · D voller Breite.
pruefe(sa.innen_von(op.ToolController)[0][1] == 5.0, "Schaftfräser: innen")
vom_controller, wac.vom_controller = wac.vom_controller, lambda _tc: wz.Werkzeug(
    nummer=1, art=wz.NUTENFRAESER, durchmesser=10.0, schneidenbreite=3.0
)
try:
    pruefe(sa.innen_von(op.ToolController) == [(0.0, 5.0, 3.0, False)], "Scheibenfräser: innen")
finally:
    wac.vom_controller = vom_controller
FreeCAD.closeDocument(doc.Name)

# Von Hand umgespannt: Rechts standen 8 mm Rohteil über, die Kontur der ersten Aufspannung hat sie
# geholt. Danach dort im Eilgang hinunter, senkrecht und unter A20: Der volle Kasten hieß „bis
# 16 mm tief“.
fraeser = wz.standardwerkzeug()
ue.uebergeben(wz.Bibliothek([fraeser]))
einsatz = next(e for e in fraeser.schnittwerte[wz.ALLE] if e.art == wz.SCHRUPPEN)
from camaddon import kontur as ko  # noqa: E402

doc, job = job_mit(Part.makeBox(100, 60, 40), "Umgespannt")
for seite in ("ExtXneg", "ExtYneg", "ExtYpos", "ExtZneg", "ExtZpos"):
    setattr(job.Stock, seite, 1.0)
job.Stock.ExtXpos = 8.0
doc.recompute()
tc = js.controller_ohne_transaktion(doc, job, fraeser, einsatz)
doc.recompute()
flaechen = job.Model.Group[0].Shape.Faces
waende = [f"Face{i + 1}" for i, f in enumerate(flaechen) if abs(f.normalAt(0, 0).z) < 1e-6]
ko.lege_an(job, tc, einsatz.ap, einsatz.ae, flaechen=waende)
doc.recompute()
vorn = next(f"Face{i + 1}" for i, f in enumerate(flaechen) if f.normalAt(0, 0).y < -0.9)
zweite = sw.lege_an(job, vorn, None)
sw.umspannen_setzen(zweite)
op = eigene(zweite, ["G0 X0 Y0 Z150"], 5.0)
null = rw.vorschlag_nullpunkt(zweite)
teil_box, roh_box = zweite.Model.Group[0].Shape.BoundBox, zweite.Stock.Shape.BoundBox
pruefe(roh_box.XMax - teil_box.XMax > 7.9, f"Überstand nicht rechts: {roh_box} {teil_box}")
x, y, z = teil_box.XMax + 4.0, (teil_box.YMin + teil_box.YMax) / 2, teil_box.ZMax - 15.0
wort, achse = im_teil(zweite, op, null, 20.0)
unten, oben = np.array((x + 1.0, y, z)), np.array((x + 1.0, y, z)) + 60.0 * achse
wege = {
    "senkrecht": [f"G0 X{x} Y{y} Z{z + 60}", f"G0 Z{z}", f"G1 Z{z - 1} F100", f"G0 Z{z + 60}"],
    "unter A20": [f"G0 X{x} Y{y} Z{z + 90}", "G0 A20", "G0 " + wort(oben), "G0 " + wort(unten)],
}
davor = rm._anfang_umgespannt
for name, bahn in wege.items():
    op.Gcode = bahn
    doc.recompute()
    befunde, luecken = eilgaenge_am(zweite, null)
    pruefe(befunde == [], f"umgespannt {name}: {[b.text() for b in befunde]}")
    pruefe(luecken == [], f"umgespannt {name}, nicht geprüft: {luecken}")
    # Ist der Stand davor nicht zu rechnen: nicht geprüft, statt rot.
    rm._anfang_umgespannt = lambda *_a: None
    try:
        befunde, luecken = eilgaenge_am(zweite, null)
    finally:
        rm._anfang_umgespannt = davor
    pruefe(
        befunde == []
        and [k for k, _g in luecken]
        == [
            "Eilgänge, Halter und Schaft durch stehendes Rohteil (was davor weg ist, ist nicht bekannt)"
        ],
        f"umgespannt {name}, Stand unbekannt: {befunde} {luecken}",
    )
# Durch das, was wirklich noch steht (über dem Teil 1 mm bis zur Oberkante), weiter ein Crash.
op.Gcode = [f"G0 X{x} Y{y} Z{z + 60}", f"G0 X{x - 30} Z{z + 60}", f"G0 Z{teil_box.ZMax - 5}"]
doc.recompute()
befunde, luecken = eilgaenge_am(zweite, null)
pruefe(len(befunde) == 1 and befunde[0].ins_rohteil > 4.0, f"umgespannt ins Teil: {befunde}")


# Der Halter dort (Ø 40): Die Spitze steht 16 mm unter der Oberkante des Teils, wo der Überstand
# schon weg ist. 20 mm heraus ist seine Unterkante 4 mm darüber: frei. 12 mm heraus steht sie 4 mm
# darunter; über dem Teil stehen noch die 0,3 mm Aufmaß der ersten Aufspannung, 0,5 mm weniger
# zählt sie (ANFANG_VORBEHALT): 3,8 mm tief. Kennt man den Stand davor nicht, sagt er nichts.
def mit_halter(heraus):
    gerade = hl.Halter(kennung="gerade", abschnitte=[hl.Abschnitt(60.0, 40.0, 40.0)])
    werkzeug = wz.Werkzeug(
        nummer=op.ToolController.ToolNumber, durchmesser=5.0, schneidenlaenge=10.0, schaft=5.0,
        gesamtlaenge=90.0, laenge_spindelnase=60.0 + heraus, halter="gerade",
    )  # fmt: skip
    bibliothek = wz.Bibliothek([werkzeug])
    bibliothek.halter.append(gerade)
    return bibliothek


op.Gcode = wege["senkrecht"]
doc.recompute()
for heraus, tief in ((20.0, 0.0), (12.0, 3.8)):
    befunde, luecken = eilgaenge_am(zweite, null, mit_halter(heraus))
    ist = [round(b.im_rohteil, 1) for b in befunde]
    pruefe(ist == ([tief] if tief else []), f"umgespannt, {heraus:g} heraus: {ist}")
    pruefe(luecken == [], f"umgespannt mit Halter, nicht geprüft: {luecken}")
rm._anfang_umgespannt = lambda *_a: None
befunde, luecken = eilgaenge_am(zweite, null, mit_halter(12.0))
rm._anfang_umgespannt = davor
pruefe(befunde == [] and len(luecken) == 1, f"Halter, Stand unbekannt: {befunde} {luecken}")
FreeCAD.closeDocument(doc.Name)

# --- Der Halter im Rohteil, das Werkzeug schräg ---------------------------------------------------
# Kasten 120 × 80 × 60, Fräser Ø 10 unter 30°, eine Nut 45 mm tief längs der Achse, quer durch. Halter
# Ø 40: Die Mitte seiner Unterkante steht `heraus` − 45 mm über der Oberseite, der Rand reicht 10 mm
# tiefer – frei ist er ab 45 + 20 · tan 30° = 56,5 mm.
from camaddon import halter_rohteil as hr  # noqa: E402

GRAD30 = np.array((0.5, 0.0, math.sqrt(0.75)))
bahn = [np.array((60.0, -30.0, 60.0)) + 40 * GRAD30]
for t in range(5, 46, 5):
    ende = np.array((60.0, 0.0, 60.0)) - t * GRAD30
    bahn += [ende + (0, y, 0) for y in ((-30, 110) if t % 2 else (110, -30))]
halter40 = hl.Halter(abschnitte=[hl.Abschnitt(60.0, 40.0, 40.0)])
masse10 = rw.Werkzeugmasse(10.0, 22.0, 0.0, 0.0, 10.0, 120.0)


def halter_schraeg(bahn, achsen, heraus, halter=halter40):
    n = len(bahn)
    abtrag = sa.SchraegAbtrag(
        rm.Quader(0.0, 120.0, 0.0, 80.0, 0.0, 60.0), bahn, achsen, np.zeros(n, dtype=int),
        np.ones(n, dtype=bool), {0: ff.scheibe(5.0)}, {0: (5.0, 22.0, False)}, 0.0, [],
    )  # fmt: skip
    return hr.pruefen(abtrag, {0: (masse10, heraus + halter.laenge, halter)})


frei_ab = 45.0 + 20.0 * math.tan(math.radians(30))
for heraus in (40.0, 50.0, 58.0):
    funde, nicht = halter_schraeg(bahn, [GRAD30] * len(bahn), heraus)
    soll = max(frei_ab - heraus, 0.0)
    if soll:
        ist, mehr = (funde[0].tiefe, funde[0].mehr) if funde else (0.0, 0.0)
        pruefe(soll - 0.4 < ist <= soll, f"30°, {heraus:g} heraus: {ist:.2f} statt {soll:.2f}")
        pruefe(soll <= mehr < soll + 0.5, f"30°, {heraus:g} heraus: {mehr:.2f} mehr, {soll:.2f}")
    pruefe(bool(funde) == (soll > 0) and nicht == {}, f"30°, {heraus:g} heraus: {funde} {nicht}")
# Halter mit Kegel und Stufen: Die genannte Ausspannung reicht, 3 mm weniger reichen nicht. (Je Stufe
# allein gerechnet hieß es bei 45° „mindestens 40“, frei war er erst ab 52.)
for vorlage, grad, tief, heraus in (
    ("schrumpf_12", 30, 30, 20), ("schrumpf_12", 45, 40, 25), ("schrumpf_12", 60, 30, 20),
    ("er16", 30, 40, 25), ("er16_lang", 45, 30, 20),
):  # fmt: skip
    achse = np.array((math.sin(math.radians(grad)), 0.0, math.cos(math.radians(grad))))
    bahn = [np.array((60.0, -30.0, 60.0)) + 40 * achse]
    for t in range(5, tief + 1, 5):
        ende = np.array((60.0, 0.0, 60.0)) - t * achse
        bahn += [ende + (0, y, 0) for y in ((-30, 110) if t % 2 else (110, -30))]
    achsen, form = [achse] * len(bahn), hl.aus_vorlage(vorlage)
    funde, nicht = halter_schraeg(bahn, achsen, heraus, form)
    pruefe(set(funde) == {0} and nicht == {}, f"{vorlage}, {grad}°: {funde} {nicht}")
    if funde:
        genug = math.ceil(heraus + funde[0].mehr)
        dort, knapper = (halter_schraeg(bahn, achsen, w, form)[0] for w in (genug, genug - 3))
        pruefe(funde[0].mehr_hilft is True, f"{vorlage}, {grad}°: hilft {funde[0].mehr_hilft}")
        pruefe(dort == {}, f"{vorlage}, {grad}°, {genug} heraus: noch {dort}")
        pruefe(set(knapper) == {0}, f"{vorlage}, {grad}°: {genug} genannt, frei schon 3 mm davor")
# Waagrecht im Rohteil: Was da schon weg ist, zeigt kein Höhenfeld – nicht geprüft statt rot.
funde, nicht = halter_schraeg([(60.0, 40.0, 30.0)], [(1.0, 0.0, 0.0)], 20.0)
pruefe(funde == {} and nicht == {0: hr.SEITE}, f"waagrecht: {funde} {nicht}")
# Über dem Rohteil schwenken: nichts.
funde, nicht = halter_schraeg(
    [(60.0, 40.0, 61.0)] * 91,
    [(math.sin(math.radians(w)), 0.0, math.cos(math.radians(w))) for w in range(-45, 46)],
    40.0,
)
pruefe(funde == {} and nicht == {}, f"schwenken: {funde} {nicht}")

if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
