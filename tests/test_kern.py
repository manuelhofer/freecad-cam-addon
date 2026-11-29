# Prüft den Rechenkern cam-kernel (kernel/, Brücke camaddon/kern.py) gegen die Hüllfläche in
# Python (hoehenfeld.zeilen_stueck): gleiches Ergebnis an einem Körper mit Ebenen, Schrägen und
# Rundungen für Schaft-, Kugel-, Torus- und Fasenfräser; der Rückfall, wenn der Kern fehlt; und
# dass hoehenfeld ihn bei großen Aufgaben wirklich nimmt.
import os
import sys

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # rundgewinde_teil

import FreeCAD
import numpy as np
import Part

from camaddon import fraeserform as ff
from camaddon import hoehenfeld as hf
from camaddon import kern

fehler = []
KERN_VORHER = os.environ.get(
    "CAMADDON_KERN"
)  # zum Entwickeln: ein anderer Kern als der beiliegende


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


V = FreeCAD.Vector
# Platte mit Kugelkuppe, schrägem Keil und Bohrung: Ebenen, Schrägen, Rundungen, senkrechte Wände.
koerper = Part.makeBox(60, 40, 10)
koerper = koerper.fuse(
    Part.makeSphere(12, V(18, 20, 6)).common(Part.makeBox(60, 40, 40, V(0, 0, 10)))
)
keil = Part.makeBox(20, 30, 12, V(36, 5, 10)).cut(
    Part.makeBox(40, 40, 30, V(36, 0, 10)).rotate(V(36, 0, 22), V(0, 1, 0), -25)
)
koerper = koerper.fuse(keil).cut(Part.makeCylinder(4, 30, V(48, 32, -5)))
netz = hf.netz_ohne(koerper, [], 0.02)
pruefe(len(netz.dreiecke) > 500, f"Probekörper: nur {len(netz.dreiecke)} Dreiecke")

# Das Raster liegt bewusst schief zu den Kanten des Körpers: Steht die Achse genau einen Radius
# neben einer Wand (der Fräser berührt sie nur), ist „getroffen“ Ansichtssache – dort sind sich
# auch die Python-Wege untereinander nicht einig (Kugel Ø 6, 3 mm neben dem Keil).
SCHRITT = 0.4
u0, anzahl = -8.053, int(76 / SCHRITT) + 1
v = np.arange(-8.137, 48.0 + 1e-9, 0.4)
FORMEN = {
    "Schaft Ø 12": (ff.scheibe(6.0), 1e-6),
    "Kugel Ø 6": (ff.kugel(3.0), 5e-3),
    "Torus Ø 10 R 1": (ff.torus(5.0, 1.0), 5e-3),
    "Fase 90° Ø 8": (ff.kegel(0.5, 4.0, 3.5), 5e-3),
}

if kern.pfad() is None:
    # Auf einem System ohne mitgelieferten Kern: nur der Rückfall.
    pruefe(
        sys.platform != "linux" or os.uname().machine != "x86_64", "Linux x86_64: der Kern fehlt"
    )
    pruefe(
        kern.huellflaeche(netz, ff.scheibe(6.0), v, u0, SCHRITT, anzahl) is None,
        "ohne Kern: nicht None",
    )
else:
    for name, (form, toleranz) in FORMEN.items():
        for laengs_x in (True, False):
            k = kern.huellflaeche(netz, form, v, u0, SCHRITT, anzahl, laengs_x)
            p = hf.zeilen_stueck(netz, form, v, u0, SCHRITT, anzahl, laengs_x)
            if k is None:
                pruefe(False, f"{name}: der Kern gibt nichts zurück")
                continue
            pruefe(k.shape == p.shape, f"{name}: Feld {k.shape} statt {p.shape}")
            gleich_leer = np.array_equal(np.isfinite(k), np.isfinite(p))
            pruefe(gleich_leer, f"{name} (längs x: {laengs_x}): andere Stellen ohne Treffer")
            if gleich_leer:
                ab = float(np.abs(k[np.isfinite(k)] - p[np.isfinite(p)]).max())
                pruefe(
                    ab <= toleranz, f"{name} (längs x: {laengs_x}): weicht {ab * 1000:.2f} µm ab"
                )
    # hoehenfeld nimmt den Kern bei großen Aufgaben – und rechnet ohne ihn dasselbe.
    gerufen = []
    echt = kern.huellflaeche
    kern.huellflaeche = lambda *a, **k: gerufen.append(1) or echt(*a, **k)
    try:
        mit = hf._je_zeile(netz, ff.kugel(3.0), v, u0, SCHRITT, anzahl, True)
    finally:
        kern.huellflaeche = echt
    pruefe(bool(gerufen), "hoehenfeld._je_zeile nimmt den Kern nicht")
    os.environ["CAMADDON_KERN"] = "aus"
    try:
        pruefe(kern.pfad() is None, "CAMADDON_KERN=aus schaltet den Kern nicht ab")
        ohne = hf.zeilen_stueck(netz, ff.kugel(3.0), v, u0, SCHRITT, anzahl, True)
    finally:
        os.environ.pop("CAMADDON_KERN")
        if KERN_VORHER is not None:
            os.environ["CAMADDON_KERN"] = KERN_VORHER
    beide = np.isfinite(mit) & np.isfinite(ohne)
    pruefe(float(np.abs(mit[beide] - ohne[beide]).max()) <= 5e-3, "mit und ohne Kern verschieden")
    # Ein kaputter Auftrag: None, kein Absturz.
    kaputt = hf.vh.Netz(netz.punkte, np.array([[0, 1, 10**6]]), 0.02)
    pruefe(
        kern.huellflaeche(kaputt, ff.scheibe(6.0), v, u0, SCHRITT, anzahl) is None,
        "kaputtes Netz: nicht None",
    )

# Der Abtrag im Höhenfeld (restmaterial.Quader.fahre_stuecke): Kern und Python gleich – für den
# Schaftfräser als Zahl und als Form, Kugel, Torus und den Radienfräser mit hohler Kehle.
from camaddon import restmaterial as rm

if kern.pfad() is not None:
    zufall = np.random.default_rng(7)
    ecken = np.column_stack(
        [zufall.uniform(-5, 85, 400), zufall.uniform(-5, 55, 400), zufall.uniform(2, 19, 400)]
    )
    von, nach = ecken[:-1], ecken[1:]
    for name, fraeser in {
        "Schaft als Radius 5": 5.0,
        "Schaft Ø 12": ff.scheibe(6.0),
        "Kugel Ø 6": ff.kugel(3.0),
        "Torus Ø 10 R 1": ff.torus(5.0, 1.0),
        "Radienfräser R 2": ff.radien(1.0, 2.0, 4.0),
    }.items():
        mit, ohne = rm.Quader(0, 80, 0, 50, 0, 20), rm.Quader(0, 80, 0, 50, 0, 20)
        mit.h[10:20, 10:20] = -np.inf  # eine Stelle ohne Rohteil bleibt ohne
        ohne.h[10:20, 10:20] = -np.inf
        pruefe(mit._im_kern_fahren(von, nach, fraeser), f"Abtrag {name}: der Kern fährt nicht")
        for _ in ohne.fahre_stuecke_schritte(von, nach, fraeser, verteilt=False):
            pass
        os.environ["CAMADDON_KERN"] = "aus"
        try:
            ohne.zuruecksetzen()
            ohne.h[10:20, 10:20] = -np.inf
            for _ in ohne.fahre_stuecke_schritte(von, nach, fraeser, verteilt=False):
                pass
        finally:
            os.environ.pop("CAMADDON_KERN")
        if KERN_VORHER is not None:
            os.environ["CAMADDON_KERN"] = KERN_VORHER
        gleich_leer = np.array_equal(np.isfinite(mit.h), np.isfinite(ohne.h))
        pruefe(gleich_leer, f"Abtrag {name}: andere Zellen ohne Material")
        if gleich_leer:
            da = np.isfinite(mit.h)
            ab = float(np.abs(mit.h[da] - ohne.h[da]).max())
            # Python liest die Stirn aus einer Tabelle (restmaterial._hoehe) – an der hohlen
            # Kehle des Radienfräsers, wo sie steil wird, bis 0,03 mm daneben; der Kern rechnet
            # sie genau (siehe die Gegenprobe unten).
            grenze = 0.05 if name.startswith("Radien") else 1e-4
            pruefe(ab <= grenze, f"Abtrag {name}: weicht {ab * 1000:.3f} µm ab")
        pruefe(float(mit.h[np.isfinite(mit.h)].min()) < 19.0, f"Abtrag {name}: nichts abgetragen")
    # Gegenprobe ohne Tabelle: je Teilschritt z + Form.hoehe(Abstand), genau – der Kern muss
    # das treffen, auch an der hohlen Kehle.
    for name, form in {
        "Radienfräser R 2": ff.radien(1.0, 2.0, 4.0),
        "Torus": ff.torus(5.0, 1.0),
    }.items():
        q = rm.Quader(0, 30, 0, 20, 0, 20)
        kurz_von, kurz_nach = von[:12] / 3.0, nach[:12] / 3.0
        pruefe(
            q._im_kern_fahren(kurz_von, kurz_nach, form), f"Gegenprobe {name}: der Kern fährt nicht"
        )
        soll = np.full(q.h.shape, 20.0)
        gx, gy = np.meshgrid(q.x, q.y, indexing="ij")
        for a, b in zip(kurz_von, kurz_nach, strict=True):
            teile = max(1, int(np.ceil(np.linalg.norm(b - a) / rm.TEILSCHRITT)))
            for k in range(1, teile + 1):
                p = a + (b - a) * k / teile
                # dieselben Zellen wie der Quader: das Fenster ± m um die nächste Zelle
                m = int(np.ceil(form.radius / 0.5 + 1e-9))
                i0, j0 = int(np.rint((p[0] - q.x[0]) / 0.5)), int(np.rint((p[1] - q.y[0]) / 0.5))
                fenster = (abs(np.arange(len(q.x)) - i0) <= m)[:, None] & (
                    abs(np.arange(len(q.y)) - j0) <= m
                )[None, :]
                abstand = np.hypot(gx - p[0], gy - p[1])
                tiefe = np.where(
                    fenster & (abstand <= form.radius),
                    p[2] + form.hoehe(np.minimum(abstand, form.radius)),
                    np.inf,
                )
                soll = np.minimum(soll, tiefe)
        ab = float(np.abs(q.h - soll).max())
        pruefe(
            ab <= 1e-9,
            f"Gegenprobe {name}: der Kern weicht {ab * 1000:.6f} µm von der genauen Rechnung ab",
        )
    # fahre_stuecke nimmt den Kern von selbst.
    gerufen = []
    echt = kern.abtragen
    kern.abtragen = lambda *a, **k: gerufen.append(1) or echt(*a, **k)
    try:
        rm.Quader(0, 80, 0, 50, 0, 20).fahre_stuecke(von, nach, ff.kugel(3.0))
    finally:
        kern.abtragen = echt
    pruefe(bool(gerufen), "Quader.fahre_stuecke nimmt den Kern nicht")

# Die Höhen des Netzes im Raster (hoehenfeld.hoehen): Kern und Python Zahl für Zahl gleich – auch
# auf Kanten (Raster genau auf den Wänden des Körpers) und mit `innen`.
if kern.pfad() is not None:
    for name, (gx, gy) in {
        "schief": (np.arange(-3.01, 63.0, 0.3), np.arange(-3.02, 43.0, 0.3)),
        "auf den Kanten": (np.arange(-2.0, 62.5, 0.5), np.arange(-2.0, 42.5, 0.5)),
    }.items():
        for innen in (False, True):
            k = kern.netzhoehen(netz, gx, gy, innen)
            os.environ["CAMADDON_KERN"] = "aus"
            try:
                p = hf.hoehen(netz, gx, gy, innen)
            finally:
                os.environ.pop("CAMADDON_KERN")
                if KERN_VORHER is not None:
                    os.environ["CAMADDON_KERN"] = KERN_VORHER
            if k is None:
                pruefe(False, f"Netzhöhen {name}: der Kern gibt nichts zurück")
                continue
            gleich_leer = np.array_equal(np.isfinite(k), np.isfinite(p))
            pruefe(gleich_leer, f"Netzhöhen {name} (innen {innen}): andere Zellen ohne Treffer")
            if gleich_leer:
                da = np.isfinite(k)
                ab = float(np.abs(k[da] - p[da]).max()) if da.any() else 0.0
                pruefe(ab <= 1e-12, f"Netzhöhen {name} (innen {innen}): weicht {ab:.3e} mm ab")
            pruefe(bool(np.isfinite(k).any()), f"Netzhöhen {name}: kein Treffer")
    gerufen = []
    echt = kern.netzhoehen
    kern.netzhoehen = lambda *a, **k: gerufen.append(1) or echt(*a, **k)
    try:
        hf.hoehen(netz, np.arange(-2.0, 62.5, 0.5), np.arange(-2.0, 42.5, 0.5))
    finally:
        kern.netzhoehen = echt
    pruefe(
        bool(gerufen) == (len(netz.dreiecke) >= hf.KERN_AB_DREIECKE),
        "hoehenfeld.hoehen: Kern nicht wie erwartet",
    )

# Die Hüllfläche je Stellung (vierachs_huelle.je_stellung, 4-Achs): Kern gegen Python an
# zufälligen Stellungen rund um den Körper – Richtungen, Versatz quer und Stelle längs.
from camaddon import vierachs_huelle as vh

if kern.pfad() is not None:
    LAENGS, RADIAL = (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)
    zufall = np.random.default_rng(11)
    n = 6000
    # Wenige Richtungen mit vielen Stellungen und viele mit wenigen – wie Zeilen und Spiralen.
    phi_s = np.concatenate(
        [
            zufall.choice(np.radians(np.arange(0, 360, 7.5)), n // 2),
            zufall.uniform(0, 2 * np.pi, n // 2),
        ]
    )
    q_s = zufall.uniform(-22.0, 22.0, n) + 0.0137
    a_s = zufall.uniform(-6.0, 66.0, n) + 0.0071
    for name, (form, toleranz) in FORMEN.items():
        k = vh._je_stellung_im_kern(netz, LAENGS, RADIAL, form, phi_s, q_s, a_s)
        p = vh.je_stellung_stueck(netz, LAENGS, RADIAL, form, phi_s, q_s, a_s)
        if k is None:
            pruefe(False, f"Stellungen {name}: der Kern gibt nichts zurück")
            continue
        anders = int((np.isfinite(k) != np.isfinite(p)).sum())
        nur_python = int((~np.isfinite(k) & np.isfinite(p)).sum())
        pruefe(nur_python == 0, f"Stellungen {name}: {nur_python} Treffer nur in Python")
        pruefe(anders <= 3, f"Stellungen {name}: {anders} Stellungen mit anderem Treffer")
        beide = np.isfinite(k) & np.isfinite(p)
        pruefe(int(beide.sum()) > n // 4, f"Stellungen {name}: nur {int(beide.sum())} Treffer")
        tiefer = float((p[beide] - k[beide]).max())  # > 0: der Kern liegt tiefer als Python
        hoeher = float((k[beide] - p[beide]).max())
        pruefe(
            tiefer <= max(toleranz, 1e-6), f"Stellungen {name}: Kern {tiefer * 1000:.2f} µm tiefer"
        )
        pruefe(
            hoeher <= max(toleranz, 1e-6), f"Stellungen {name}: Kern {hoeher * 1000:.2f} µm höher"
        )
    gerufen = []
    echt = kern.huellflaeche_stellungen
    kern.huellflaeche_stellungen = lambda *a, **k: gerufen.append(1) or echt(*a, **k)
    try:
        vh.je_stellung(netz, LAENGS, RADIAL, ff.kugel(3.0), phi_s, q_s, a_s)
    finally:
        kern.huellflaeche_stellungen = echt
    pruefe(bool(gerufen), "vierachs_huelle.je_stellung nimmt den Kern nicht")

# Die Hüllflächen auf einem Raster rundum (vierachs_huelle.schaftfraeser, je_winkel, je_versatz)
# gehen über Rechnung 4: Kern gegen Python (CAMADDON_KERN=aus) gleich.
if kern.pfad() is not None:

    def ohne_kern(funktion, *args):
        os.environ["CAMADDON_KERN"] = "aus"
        try:
            return funktion(*args)
        finally:
            os.environ.pop("CAMADDON_KERN")
            if KERN_VORHER is not None:
                os.environ["CAMADDON_KERN"] = KERN_VORHER

    a_raster = np.arange(-4.003, 64.0, 0.5)
    phi_raster = np.radians(np.arange(0.0, 360.0, 3.0) + 0.17)
    faelle = {
        "Schaftfräser rundum": lambda: vh.schaftfraeser(
            netz, LAENGS, RADIAL, 6.0, a_raster, phi_raster
        ).r,
        "je Winkel, Kugel": lambda: vh.je_winkel(
            netz,
            LAENGS,
            RADIAL,
            ff.kugel(3.0),
            a_raster[0] + 0.11 * np.arange(len(phi_raster)) % 0.5,
            0.5,
            len(a_raster),
            phi_raster,
        ),
        "je Versatz, Torus": lambda: vh.je_versatz(
            netz,
            LAENGS,
            RADIAL,
            ff.torus(5.0, 1.0),
            0.7,
            a_raster[0],
            0.5,
            len(a_raster),
            np.arange(-20.013, 20.0, 0.4),
        ),
    }
    for name, rechnen in faelle.items():
        gerufen = []
        echt = kern.huellflaeche_stellungen
        kern.huellflaeche_stellungen = lambda *a, g=gerufen, e=echt, **k: g.append(1) or e(*a, **k)
        try:
            mit = rechnen()
        finally:
            kern.huellflaeche_stellungen = echt
        ohne = ohne_kern(rechnen)
        pruefe(bool(gerufen), f"{name}: nimmt den Kern nicht")
        nur_python = int((~np.isfinite(mit) & np.isfinite(ohne)).sum())
        pruefe(nur_python == 0, f"{name}: {nur_python} Treffer nur in Python")
        beide = np.isfinite(mit) & np.isfinite(ohne)
        pruefe(int(beide.sum()) > mit.size // 5, f"{name}: nur {int(beide.sum())} Treffer")
        ab = float(np.abs(mit[beide] - ohne[beide]).max())
        pruefe(ab <= 5e-3, f"{name}: weicht {ab * 1000:.2f} µm ab")

# Schnitte eines Netzes mit Ebenen (Rechnung 6) für die Gewinde-Erkennung: ein Rundgewinde als
# Körper aus ebenen Dreiecken (wie ein STL-Teil), grob vernetzt, damit OpenCascade ihn in
# vertretbarer Zeit schneidet. Der Kern muss dieselben Schnittkonturen liefern (je Winkel und
# Seite der größte Radius längs der Achse, rundgewinde._aussen_je_a); am glatten Teil schneidet
# weiter OpenCascade.
if kern.pfad() is not None:
    import MeshPart  # noqa: E402
    import rundgewinde_teil as rt  # noqa: E402

    from camaddon import rundgewinde as rg  # noqa: E402

    gewinde_doc = FreeCAD.newDocument("KernGewinde")
    echt = rt.rundgewinde(gewinde_doc).Shape
    G_L, G_R = (0.0, 0.0, 1.0), (1.0, 0.0, 0.0)
    pruefe(rg.schnitte_im_kern(echt, G_L, G_R, [0.0]) is None, "Gewinde: glattes Teil im Kern")
    grob = MeshPart.meshFromShape(Shape=echt, LinearDeflection=0.2, AngularDeflection=0.35)
    flaechig = Part.Shape()
    flaechig.makeShapeFromMesh(grob.Topology, 0.001)
    flaechig = Part.makeSolid(flaechig)
    pruefe(
        len(flaechig.Faces) >= rg.KERN_AB_FLAECHEN, f"Gewinde: nur {len(flaechig.Faces)} Flächen"
    )
    # Leicht schräg: Bei 0° und 90° liegen Eckpunkte des groben Netzes genau in der Ebene, und
    # OpenCascade schneidet den (für es ungültigen) Körper aus Dreiecken dort bis 0,03 mm daneben.
    winkel = [w + 0.37 for w in rg.schnitt_winkel()]
    im_kern = rg.schnitte_im_kern(flaechig, G_L, G_R, winkel)
    pruefe(im_kern is not None, "Gewinde: der Kern schneidet nicht")
    if im_kern is not None:
        occ = rg.schnitte(flaechig, G_L, G_R, winkel)
        alle = np.concatenate([st for _phi, stuecke in occ for st in stuecke])
        a_von = float(alle[:, 0].min()) + 0.05  # die Stirnflächen selbst nicht (dort senkrecht)
        n = int((float(alle[:, 0].max()) - 0.05 - a_von) / rg.RASTER)
        for (phi, so), (phi_k, sk) in zip(occ, im_kern, strict=True):
            pruefe(phi == phi_k, f"Gewinde: Winkel {phi_k} statt {phi}")
            for seite in (1, -1):
                ko = rg._aussen_je_a(so, seite, a_von, n)
                kk = rg._aussen_je_a(sk, seite, a_von, n)
                pruefe(np.array_equal(np.isfinite(ko), np.isfinite(kk)), f"Gewinde {phi}°: Lücken")
                da = np.isfinite(ko) & np.isfinite(kk)
                ab = float(np.abs(ko[da] - kk[da]).max()) if da.any() else 0.0
                pruefe(ab < 1e-6, f"Gewinde {phi}° Seite {seite}: weicht {ab:.2e} mm ab")
    FreeCAD.closeDocument(gewinde_doc.Name)

# Die Lastmessung des Räumens (Rechnung 8, raeumen_bahn._last_volumen): Stück für Stück der
# Reihe nach, das abgetragene Volumen je gemessenem Stück – Kern wie Python.
from camaddon import raeumen_bahn as rb

if kern.pfad() is not None:
    zufall = np.random.default_rng(41)
    k = 300
    ecken = np.column_stack(
        [zufall.uniform(-3, 63, k + 1), zufall.uniform(-3, 43, k + 1), zufall.uniform(4, 9, k + 1)]
    )
    von_l, nach_l = ecken[:-1].tolist(), ecken[1:].tolist()
    gemessen = (zufall.uniform(0, 1, k) < 0.7).tolist()
    for name, fraeser in {
        "Schaft 4": 4.0,
        "Kugel Ø 6": ff.kugel(3.0),
        "Torus": ff.torus(5.0, 1.0),
    }.items():
        mit_q, ohne_q = rm.Quader(0, 60, 0, 40, 0, 10), rm.Quader(0, 60, 0, 40, 0, 10)
        mit = rb._last_volumen_im_kern(
            mit_q,
            von_l,
            nach_l,
            gemessen,
            ff.scheibe(fraeser) if isinstance(fraeser, float) else fraeser,
        )
        os.environ["CAMADDON_KERN"] = "aus"
        try:
            ohne = rb._last_volumen(
                ohne_q,
                von_l,
                nach_l,
                gemessen,
                ff.scheibe(fraeser) if isinstance(fraeser, float) else fraeser,
            )
        finally:
            os.environ.pop("CAMADDON_KERN")
            if KERN_VORHER is not None:
                os.environ["CAMADDON_KERN"] = KERN_VORHER
        if mit is None:
            pruefe(False, f"Last {name}: der Kern rechnet nicht")
            continue
        pruefe(
            np.array_equal(np.isnan(mit), np.isnan(ohne)), f"Last {name}: andere Stücke ohne Wert"
        )
        da = ~np.isnan(ohne)
        ab = float(np.abs(mit[da] - ohne[da]).max())
        gross = float(np.abs(ohne[da]).max())
        pruefe(gross > 1.0, f"Last {name}: kaum Abtrag")
        grenze = 1e-6 * gross if name.startswith("Schaft") else 2e-3 * gross
        pruefe(ab <= grenze, f"Last {name}: Volumen weicht {ab:.4f} mm³ ab (größtes {gross:.1f})")
        pruefe(float(np.abs(mit_q.h - ohne_q.h).max()) < 1e-3, f"Last {name}: Feld danach anders")

# Der Kern als Dauerläufer (Rechnung 9 und 10, freiwege._abfahren): Feld ablegen, Satz für Satz
# abtragen, nur das Fenster zurück – dieselben Sätze, dieselbe Freigabe, dasselbe Feld wie in Python.
from camaddon import bahn as bn
from camaddon import freiwege as fw

if kern.pfad() is not None:
    zufall = np.random.default_rng(53)
    pfad_punkte = [bn.Punkt(True, 5.0, 5.0, 25.0)]
    for k in range(400):
        x, y = float(zufall.uniform(2, 198)), float(zufall.uniform(2, 148))
        z = float(zufall.choice([12.0, 15.0, 18.0, 31.0]))
        pfad_punkte.append(
            bn.Punkt(bool(k % 37 == 0), x, y, z, anteil=float(zufall.choice([1.0, 1.5])))
        )
    ergebnisse = {}
    for art in ("mit", "ohne"):
        if art == "ohne":
            os.environ["CAMADDON_KERN"] = "aus"
        try:
            q = rm.Quader(0, 200, 0, 150, 0, 20)
            pkt = list(pfad_punkte)
            saetze_fw = fw._abfahren(pkt, ff.kugel(3.0), q, 3.0 + fw.RAND, im_stueck=True)
            ergebnisse[art] = (pkt, saetze_fw, q.h.copy())
        finally:
            if art == "ohne":
                os.environ.pop("CAMADDON_KERN")
                if KERN_VORHER is not None:
                    os.environ["CAMADDON_KERN"] = KERN_VORHER
    (p_m, s_m, h_m), (p_o, s_o, h_o) = ergebnisse["mit"], ergebnisse["ohne"]
    pruefe(len(s_m) == len(s_o), f"Freiwege: {len(s_m)} statt {len(s_o)} Sätze")
    frei_m = [e[3] for _f, eintraege in s_m for e in eintraege]
    frei_o = [e[3] for _f, eintraege in s_o for e in eintraege]
    pruefe(
        frei_m == frei_o,
        f"Freiwege: {sum(a != b for a, b in zip(frei_m, frei_o, strict=False))} Sehnen anders frei",
    )
    pruefe(sum(frei_o) > 10 and sum(not f for f in frei_o) > 10, "Freiwege: Probe einseitig")
    pruefe(
        float(np.abs(h_m - h_o).max()) < 1e-3,
        f"Freiwege: Feld weicht {float(np.abs(h_m - h_o).max()):.4f} ab",
    )
    pruefe(kern._dauer is not None and kern._dauer.lebt(), "Freiwege: kein Dauerläufer")

# Die Voxelstange (Rechnung 7, voxelstange.Voxelstange.fahre): der Reihe nach wie _fahre_selbst –
# dieselben Zahlen je Satz und dieselbe Stange danach, für Schaft- und Kugelfräser.
from camaddon import voxelstange as vx

if kern.pfad() is not None:
    zufall = np.random.default_rng(31)
    k = 120
    saetze = np.column_stack(
        [
            np.cumsum(zufall.uniform(-1.0, 1.5, k)) + 2.0,
            zufall.uniform(4.0, 16.0, k),
            zufall.uniform(-3.0, 3.0, k),
            np.cumsum(zufall.uniform(-20.0, 40.0, k)),
        ]
    )
    for kugel in (False, True):
        mit = vx.Voxelstange(14.0, -2.0, 70.0, h=0.7)
        ohne = vx.Voxelstange(14.0, -2.0, 70.0, h=0.7)
        weg_mit = mit._fahre_im_kern(saetze, 2.5, kugel)
        weg_ohne = ohne._fahre_selbst(saetze, 2.5, kugel)
        pruefe(weg_mit is not None, f"Voxelstange (Kugel {kugel}): der Kern fährt nicht")
        if weg_mit is not None:
            pruefe(int(weg_ohne.sum()) > 1000, f"Voxelstange (Kugel {kugel}): kaum Abtrag")
            pruefe(
                np.array_equal(weg_mit, weg_ohne),
                f"Voxelstange (Kugel {kugel}): Zahlen je Satz anders",
            )
            pruefe(
                np.array_equal(mit.material, ohne.material),
                f"Voxelstange (Kugel {kugel}): Stange anders",
            )

# Abstand von Kapseln und Zylindern zum Netz (netzabstand.Netz.kapseln mit zylinder_schranke; die
# Halterprüfung flanke_bahn.stoesst_an): Kern und Python gleich.
from camaddon import flanke_bahn as fb
from camaddon import netzabstand as na

if kern.pfad() is not None:
    abstandsnetz = na.Netz(koerper, 0.05)
    zufall = np.random.default_rng(23)
    k = 400
    von = np.column_stack(
        [zufall.uniform(-5, 65, k), zufall.uniform(-5, 45, k), zufall.uniform(2, 30, k)]
    )
    richtung = zufall.normal(size=(k, 3))
    richtung /= np.linalg.norm(richtung, axis=1)[:, None]
    nach = von + richtung * zufall.uniform(0.0, 25.0, k)[:, None]
    radien = zufall.uniform(0.5, 8.0, k)
    for flach in (False, True):
        flach_je = np.full(k, flach)
        os.environ["CAMADDON_KERN"] = "aus"  # kapseln() fragt sonst selbst den Kern
        try:
            python = np.concatenate(
                [
                    abstandsnetz.kapseln(
                        von[i : i + 8],
                        nach[i : i + 8],
                        12.0,
                        radien[i : i + 8],
                        flach_je[i : i + 8],
                    )
                    for i in range(0, k, 8)
                ]
            )
        finally:
            os.environ.pop("CAMADDON_KERN")
            if KERN_VORHER is not None:
                os.environ["CAMADDON_KERN"] = KERN_VORHER
        im_kern = kern.kapsel_abstaende(abstandsnetz.ecken, von, nach, radien, flach_je, 12.0)
        # Dasselbe über den Dauerläufer (Rechnung 13/14, kapseln() selbst): gleich wie Python.
        abgelegt = abstandsnetz.kapseln(von, nach, 12.0, radien, flach_je)
        pruefe(
            float(np.abs(abgelegt - python).max()) <= 1e-6,
            f"Kapseln (flach {flach}) im Dauerläufer: weicht {float(np.abs(abgelegt - python).max()):.2e} ab",
        )
        if im_kern is None:
            pruefe(False, f"Kapseln (flach {flach}): der Kern gibt nichts zurück")
            continue
        im_kern = im_kern - abstandsnetz.toleranz
        beruehrt = python <= 0.0
        pruefe(
            int(beruehrt.sum()) > 20 and int((~beruehrt).sum()) > 20,
            f"Kapseln (flach {flach}): Probe einseitig",
        )
        ab = float(np.abs(im_kern[beruehrt] - python[beruehrt]).max())
        pruefe(
            ab <= 1e-6,
            f"Kapseln (flach {flach}): weicht {ab * 1000:.4f} µm ab, wo sie das Teil berühren",
        )
        groesser = float((im_kern - python).max())
        pruefe(
            groesser <= 1e-6,
            f"Kapseln (flach {flach}): Kern bis {groesser * 1000:.4f} µm weiter weg als Python",
        )
    # Die Halterprüfung: dieselbe Entscheidung mit und ohne Kern.
    spitzen = np.column_stack(
        [zufall.uniform(0, 60, 300), zufall.uniform(0, 40, 300), zufall.uniform(5, 25, 300)]
    )
    achsen = np.tile([0.0, 0.0, 1.0], (300, 1))
    teile = [(2.0, 12.0, 4.0), (12.0, 40.0, 9.0)]
    mit = fb.stoesst_an(abstandsnetz, spitzen, achsen, teile, np.zeros(300))
    os.environ["CAMADDON_KERN"] = "aus"
    try:
        ohne = fb.stoesst_an(abstandsnetz, spitzen, achsen, teile, np.zeros(300))
    finally:
        os.environ.pop("CAMADDON_KERN")
        if KERN_VORHER is not None:
            os.environ["CAMADDON_KERN"] = KERN_VORHER
    pruefe(
        0 < int(ohne.sum()) < 300, f"Halter: Probe einseitig ({int(ohne.sum())} von 300 stoßen an)"
    )
    pruefe(
        np.array_equal(mit, ohne), f"Halter: {int((mit != ohne).sum())} Stellen anders entschieden"
    )

# Rechnung 15: Deckung der Flächenzellen durch die Kapseln einer Kugelbahn – dieselbe Zahl und
# dieselben Zellen wie simultan_abtrag.deckung_stueck (gleiches Gitter der Kandidaten).
if kern.bereit():
    from camaddon import simultan_abtrag as sa

    gx, gy = np.meshgrid(np.linspace(0, 20, 21), np.linspace(0, 16, 17), indexing="ij")
    gz = 0.6 * np.sin(gx / 3.0) * np.cos(gy / 4.0)
    ecke = np.stack([gx, gy, gz], axis=-1)
    a_, b_, c_, d_ = ecke[:-1, :-1], ecke[1:, :-1], ecke[1:, 1:], ecke[:-1, 1:]
    flaeche = np.concatenate(
        [np.stack([a_, b_, c_], axis=-2).reshape(-1, 3, 3),
         np.stack([a_, c_, d_], axis=-2).reshape(-1, 3, 3)]
    )  # fmt: skip
    r_kugel, grat = 2.0, 0.02
    for zeile in (0.35, 0.5, 0.62):
        xs = np.linspace(-1, 21, 89)
        von_l, nach_l = [], []
        for y in np.arange(-1, 17.01, zeile):
            mitte = np.column_stack(
                [xs, np.full_like(xs, y), 0.6 * np.sin(xs / 3.0) * np.cos(y / 4.0) + r_kugel]
            )
            von_l.append(mitte[:-1])
            nach_l.append(mitte[1:])
        von_k, nach_k = np.concatenate(von_l), np.concatenate(nach_l)
        breite = max(sa.ZELLE_FEIN, r_kugel / 4.0)
        gedeckt_r = r_kugel - sa.NETZ - sa.SEHNENFEHLER
        im_kern = kern.kapsel_deckung(flaeche, von_k, nach_k, breite, r_kugel, gedeckt_r, grat, 6)
        python = sa.deckung_stueck(flaeche, von_k, nach_k, r_kugel, grat)
        pruefe(im_kern is not None, "Deckung: Kern antwortet nicht")
        if im_kern is None:
            break
        pruefe(
            int(im_kern.sum()) == python,
            f"Deckung bei Zeilen {zeile}: Kern {int(im_kern.sum())}, Python {python} Zellen offen",
        )
        einzeln = np.array(
            [sa.deckung_stueck(flaeche[i : i + 1], von_k, nach_k, r_kugel, grat) for i in range(0, len(flaeche), 7)]
        )  # fmt: skip
        pruefe(
            np.array_equal(einzeln > 0, im_kern[::7]),
            f"Deckung bei Zeilen {zeile}: {int(((einzeln > 0) != im_kern[::7]).sum())} Zellen anders",
        )
        print(f"Deckung bei Zeilen {zeile}: {python} von {len(flaeche)} Zellen offen")

# Rechnung 16: der genaue Abtrag einer Kugel/Schaftstirn längs Strecken – Höhen und Volumen wie
# simultan_abtrag._abtragen Strecke für Strecke.
if kern.bereit():
    from camaddon import simultan_abtrag as sa

    gx_ = np.arange(0, 30.0001, 0.1)
    gy_ = np.arange(-5, 20.0001, 0.1)
    for kugel in (True, False):
        start = np.full((len(gx_), len(gy_)), 3.0)
        weg_xy = np.cumsum(zufall.normal(0, 0.8, (400, 2)), axis=0) * 0.3 + (15, 7)
        bahn = np.column_stack([weg_xy, 1.5 + np.sin(np.arange(400) / 9.0)])
        bahn[[50, 51, 200], 2] = [-1.0, -1.0, 4.0]  # unter den Boden, über das Material
        bahn[120] = bahn[119]  # eine Strecke der Länge 0
        form = sa._Form(kugel, 2.0)
        h_py = start.copy()
        vol_py = np.array(
            [sa._abtragen(gx_, gy_, h_py, 0.5, 0.1, bahn[i], bahn[i + 1], form, 0, len(gx_)) for i in range(len(bahn) - 1)]
        )  # fmt: skip
        im_kern = kern.strecken_abtragen(gx_, gy_, start, 0.5, 0.1, bahn, 2.0, kugel)
        pruefe(im_kern is not None, "Strecken-Abtrag: Kern antwortet nicht")
        if im_kern is None:
            break
        h_k, vol_k = im_kern
        art = "Kugel" if kugel else "Schaft"
        pruefe(
            np.abs(h_k - h_py).max() <= 1e-12,
            f"Strecken-Abtrag {art}: Höhen bis {np.abs(h_k - h_py).max():.3g} anders",
        )
        pruefe(
            np.allclose(vol_k, vol_py, rtol=1e-9, atol=1e-12),
            f"Strecken-Abtrag {art}: Volumen bis {np.abs(vol_k - vol_py).max():.3g} anders",
        )
        print(
            f"Strecken-Abtrag {art}: {vol_py.sum():.1f} mm³, Höhen bis {np.abs(h_k - h_py).max():.3g}"
        )

# Rechnung 17: Höhenlinien – dieselben Linien, Punkte und Reihenfolge wie raeumen_bahn.
if kern.bereit():
    from camaddon import raeumen_bahn as rbh

    zufall_h = np.random.default_rng(17)
    hx, hy = np.linspace(-3.0, 9.0, 61), np.linspace(2.0, 11.0, 47)
    gx_h, gy_h = np.meshgrid(hx, hy, indexing="ij")
    glatt = np.sin(gx_h * 1.3) * np.cos(gy_h * 0.9) + 0.3 * np.sin(gx_h * gy_h * 0.2)
    rauh = zufall_h.normal(0, 1, glatt.shape)  # viele Sattelpunkte
    stufen = np.round(glatt * 2) / 2  # Werte genau auf dem Niveau, gleiche Ecken
    sonder = glatt.copy()
    sonder[5:9, 5:9], sonder[20, :], sonder[30:33, 10] = np.inf, -np.inf, np.nan
    sperre_h = zufall_h.random(glatt.shape) < 0.03
    vorher_ab = rbh.KERN_AB_KNOTEN
    faelle = 0
    for name_h, feld_h in (
        ("glatt", glatt),
        ("rauh", rauh),
        ("stufen", stufen),
        ("sonder", sonder),
    ):
        for niveau in (0.0, 0.5, -0.25):
            for sp in (None, sperre_h):
                rbh.KERN_AB_KNOTEN = 10**12
                python_h = rbh._hoehenlinien(feld_h, hx, hy, niveau, sp)
                im_kern_h = kern.hoehenlinien(feld_h, hx, hy, niveau, sp)
                faelle += 1
                gleich = (
                    im_kern_h is not None
                    and len(im_kern_h) == len(python_h)
                    and all(
                        g1 == g2 and np.array_equal(p1, p2)
                        for (p1, g1), (p2, g2) in zip(python_h, im_kern_h, strict=True)
                    )
                )
                pruefe(
                    gleich,
                    f"Höhenlinien {name_h} {niveau} {'mit' if sp is not None else 'ohne'} Sperre anders",
                )
    rbh.KERN_AB_KNOTEN = vorher_ab
    print(f"Höhenlinien: {faelle} Fälle verglichen")

if fehler:
    raise AssertionError("\n".join(fehler))
print()  # OpenCascade schreibt Warnungen ohne Zeilenende
print("OK test_kern")
