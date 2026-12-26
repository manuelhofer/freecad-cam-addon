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
    # Auf einem System ohne mitgelieferten Kern oder mit CAMADDON_KERN=aus: nur der Rückfall.
    pruefe(
        KERN_VORHER == "aus" or sys.platform != "linux" or os.uname().machine != "x86_64",
        "Linux x86_64: der Kern fehlt",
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

    # Die genaue Grenze des Räumens (ringgrenze.Nachrechner.hoehe) stellt viele kleine Fragen –
    # ab ringgrenze.KERN_AB_ARBEIT gehen auch sie an den Kern: dieselben Höhen wie in Python
    # (CAMADDON_KERN=aus), und ein Treffer nie nur in Python (Grundsatz 3).
    from camaddon import ringgrenze as rg

    zufall_rg = np.random.default_rng(12)
    x_rg = zufall_rg.uniform(-5.0, 65.0, 60) + 0.0137
    y_rg = zufall_rg.uniform(-5.0, 45.0, 60) + 0.0071
    pruefe(
        rg.KERN_AB_ARBEIT <= len(x_rg) * len(netz.dreiecke) < vh.KERN_AB_ARBEIT,
        "Grenze: die Frage ist nicht klein (unter der Schwelle von je_stellung)",
    )
    gerufen_rg = []
    for name, (form, toleranz) in FORMEN.items():
        rechner = rg.Nachrechner(None, netz, form)
        gerufen_rg.clear()
        kern.huellflaeche_stellungen = lambda *a, **k: gerufen_rg.append(1) or echt(*a, **k)
        try:
            k = rechner.hoehe(x_rg, y_rg)
            k_zwei = rechner.hoehe(x_rg[:2], y_rg[:2])  # auch die kleinste (P-2026-12-12-04)
        finally:
            kern.huellflaeche_stellungen = echt
        pruefe(len(gerufen_rg) == 2, f"Grenze {name}: die kleine Frage geht nicht an den Kern")
        pruefe(
            np.array_equal(k_zwei, k[:2]), f"Grenze {name}: zwei Stellen allein anders: {k_zwei}"
        )
        os.environ["CAMADDON_KERN"] = "aus"
        try:
            p = rechner.hoehe(x_rg, y_rg)
        finally:
            os.environ.pop("CAMADDON_KERN")
            if KERN_VORHER is not None:
                os.environ["CAMADDON_KERN"] = KERN_VORHER
        nur_python = int((~np.isfinite(k) & np.isfinite(p)).sum())
        pruefe(nur_python == 0, f"Grenze {name}: {nur_python} Treffer nur in Python")
        beide = np.isfinite(k) & np.isfinite(p)
        pruefe(int(beide.sum()) > 20, f"Grenze {name}: nur {int(beide.sum())} Treffer")
        ab_rg = float(np.abs(k[beide] - p[beide]).max())
        pruefe(ab_rg <= max(toleranz, 1e-6), f"Grenze {name}: Kern {ab_rg * 1000:.2f} µm anders")
        print(f"Grenze {name}: Kern gegen Python {ab_rg:.3g} mm, {int(beide.sum())} Treffer")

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
    # A body from an STL is cut with the mesh it brings along, in its place in the job: tessellating
    # its faces once more took 2.2 GB at 68,242 faces. The segments are the same.
    from camaddon import stl_teil  # noqa: E402

    netz_objekt = gewinde_doc.addObject("Mesh::Feature", "Netz")
    netz_objekt.Mesh = grob
    stl_koerper, _bericht = stl_teil.koerper_aus_netz(gewinde_doc, netz_objekt)
    gewinde_doc.recompute()
    im_job = stl_koerper.Shape.copy()
    im_job.Placement = FreeCAD.Placement(
        FreeCAD.Vector(0, 0, 3), FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1), 7.3)
    )
    mitgebracht = []
    netz_fuer = stl_teil.netz_fuer
    stl_teil.netz_fuer = lambda form: mitgebracht.append(netz_fuer(form)) or mitgebracht[-1]
    try:
        am_stl = rg.schnitte_im_kern(im_job, G_L, G_R, winkel)
    finally:
        stl_teil.netz_fuer = netz_fuer
    pruefe(
        bool(mitgebracht) and mitgebracht[0] is not None, "Gewinde: STL-Körper wird neu vernetzt"
    )
    neu_vernetzt = rg.schnitte_am_netz(*map(np.array, im_job.tessellate(0.1)), G_L, G_R, winkel)
    for (phi, sk), (_phi, sn) in zip(am_stl, neu_vernetzt, strict=True):
        laenge = [sum(float(np.hypot(*(st[1] - st[0]))) for st in x) for x in (sk, sn)]
        pruefe(len(sk) == len(sn), f"Gewinde STL {phi}°: {len(sk)} Strecken statt {len(sn)}")
        pruefe(abs(laenge[0] - laenge[1]) < 1e-3, f"Gewinde STL {phi}°: Schnitt {laenge} mm lang")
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
    # Viele Stellen gehen in Blöcken hin, das Netz nur einmal: dieselbe Entscheidung je Stelle, und
    # der Kern bleibt klein (in einer Frage: 58 MB Spitze, in Blöcken 8 MB).
    if kern.bereit():
        kern._dauer_beenden()
        viele_h = np.tile(spitzen, (700, 1))
        viele_a = np.tile(achsen, (700, 1))
        mit_viele = fb.stoesst_an(abstandsnetz, viele_h, viele_a, teile, np.zeros(len(viele_h)))
        pruefe(
            np.array_equal(mit_viele, np.tile(ohne, 700)), "Halter in Blöcken: anders entschieden"
        )
        if sys.platform == "linux" and kern._dauer is not None:
            with open(f"/proc/{kern._dauer._prozess.pid}/status", encoding="ascii") as datei_h:
                spitze_h = next(int(z.split()[1]) for z in datei_h if z.startswith("VmHWM")) / 1024
            pruefe(spitze_h < 40.0, f"Halter: der Kern braucht {spitze_h:.0f} MB")
            print(f"Halter, 420 000 Kapseln: der Kern braucht {spitze_h:.0f} MB")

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

# --- Rechnung 18–25: je ein kleiner Vergleich Kern gegen den Python-Weg --------------------------
# Der Python-Weg läuft mit abgeschaltetem Kern (ohne_kern); der Kern wird direkt gefragt
# (kern.<funktion>), damit kein Vergleich still Kern gegen Kern oder Python gegen Python prüft.
# Kennt der Kern eine Rechnung nicht (ein älterer beiliegender), muss seine Funktion None geben,
# ohne dafür einen Dauerläufer zu starten – und der Aufrufer rechnet in Python dasselbe.
import contextlib

from camaddon import bogenfit as bf
from camaddon import fertigteil as ft
from camaddon import raeumen_bahn as rbh
from camaddon import restmaterial as rm
from camaddon import schlichten3d_bahn as s3d
from camaddon import schraeg_abtrag as sab


@contextlib.contextmanager
def ohne_kern():
    """Der Rechenkern ist aus (CAMADDON_KERN=aus) – danach wieder wie vorher."""
    os.environ["CAMADDON_KERN"] = "aus"
    try:
        yield
    finally:
        os.environ.pop("CAMADDON_KERN")
        if KERN_VORHER is not None:
            os.environ["CAMADDON_KERN"] = KERN_VORHER


def kennt(rechnung):
    """Kennt der Kern, der hier geprüft wird, die Rechnung?"""
    return kern.bereit() and rechnung in kern._rechnungen(kern.pfad())


def vom_kern(rechnung, name, ergebnis):
    """`ergebnis` einer Kern-Funktion: nicht None, wenn der Kern die Rechnung kennt – sonst None.
    True, wenn es etwas zu vergleichen gibt."""
    if kennt(rechnung):
        pruefe(ergebnis is not None, f"{name}: der Kern kennt Rechnung {rechnung}, gibt aber None")
        return ergebnis is not None
    pruefe(ergebnis is None, f"{name}: Rechnung {rechnung} ohne Kern müsste None geben")
    return False


if kern.bereit():
    NEUE = [n for n in range(18, 26) if kennt(n)]
    print(
        f"Neue Rechnungen im geprüften Kern: {NEUE or 'keine (älterer Kern: Rückfall auf Python)'}"
    )
    if not kennt(23):
        # Ein Fehlversuch kostet nichts: kein Dauerläufer nur für eine Rechnung, die er nicht kennt.
        kern._dauer_beenden()
        pruefe(
            kern.netz_aus_hoehen(np.arange(3.0), np.arange(3.0), np.ones((3, 3)), 0.0) is None,
            "Rechnung 23 ohne Kern müsste None geben",
        )
        pruefe(kern._dauer is None, "unbekannte Rechnung: der Dauerläufer wurde trotzdem gestartet")

    # Rechnung 18: harmonisches Feld – dieselben Schritte in derselben Reihenfolge, Zahl für Zahl
    # gleich; einmal klein (ein Faden) und einmal über der Schwelle, ab der der Kern in Bändern
    # rechnet.
    for nx_h, ny_h in ((45, 53), (220, 220)):
        wert_h = np.zeros((nx_h, ny_h))
        unbekannt_h = np.ones((nx_h, ny_h), dtype=bool)
        wert_h[0, :] = wert_h[-1, :] = wert_h[:, 0] = wert_h[:, -1] = 1.0
        unbekannt_h[0, :] = unbekannt_h[-1, :] = unbekannt_h[:, 0] = unbekannt_h[:, -1] = False
        unbekannt_h[nx_h // 3 : 2 * nx_h // 3, ny_h // 3 : 2 * ny_h // 3] = False  # die Insel: 0
        start_h = np.full((nx_h, ny_h), 0.5)
        with ohne_kern():
            py_h = rbh._harmonisch(wert_h, unbekannt_h, start_h, genau=1e-6)
        u_h = np.where(unbekannt_h, start_h, wert_h)
        rk_h = kern.harmonisch(u_h, unbekannt_h, 1e-6, 0)
        if vom_kern(18, "Harmonisch", rk_h):
            pruefe(
                np.array_equal(rk_h, py_h),
                f"Harmonisch {nx_h}×{ny_h}: weicht {np.abs(rk_h - py_h).max():.3g} ab",
            )
        pruefe(
            np.array_equal(rbh._harmonisch(wert_h, unbekannt_h, start_h, genau=1e-6), py_h),
            f"Harmonisch {nx_h}×{ny_h}: raeumen_bahn._harmonisch mit Kern anders als ohne",
        )

    # Rechnung 19: Abstandsfeld auf der Hüllfläche (16 Richtungen), mit Zellen neben dem Teil.
    ax_d, ay_d = np.linspace(0.0, 20.0, 81), np.linspace(0.0, 16.0, 65)
    gx_d, gy_d = np.meshgrid(ax_d, ay_d, indexing="ij")
    z_d = 3.0 * np.sin(gx_d / 4.0) * np.cos(gy_d / 3.5)
    z_d[5:8, 5:8] = -np.inf
    maske_d = np.ones_like(z_d, dtype=bool)
    maske_d[0, :] = maske_d[-1, :] = maske_d[:, 0] = maske_d[:, -1] = False
    maske_d[30:45, 25:40] = False
    raster_d = type("_R", (), {"xs": ax_d, "ys": ay_d, "z": z_d})()
    with ohne_kern():
        py_d = s3d._abstandsfeld(raster_d, maske_d)
    rk_d = kern.abstandsfeld(
        np.where(np.isfinite(z_d), z_d, np.nan), maske_d, 0.25, 0.25, s3d.ABSTAND_RUNDEN
    )
    if vom_kern(19, "Abstandsfeld", rk_d):
        ab_d = float(np.abs(rk_d - py_d).max())
        pruefe(ab_d <= 1e-11, f"Abstandsfeld: weicht {ab_d:.3g} mm ab")
        print(f"Abstandsfeld: Kern gegen Python {ab_d:.3g} mm")
    ab_d = float(np.abs(s3d._abstandsfeld(raster_d, maske_d) - py_d).max())
    pruefe(ab_d <= 1e-11, f"Abstandsfeld: _abstandsfeld mit Kern {ab_d:.3g} mm anders als ohne")

    # Rechnung 20: kürzester Weg um Gesperrtes. Der Python-Weg trennt die Abschnitte einer Zeile
    # mit einem Versatz von 1e7 (raeumen_bahn._GROSS) und verliert dabei Stellen (gemessen
    # 1,3e-7 mm); der Kern rechnet ohne Versatz. Deshalb 1e-4 mm – weit unter allem, was eine
    # Höhenlinie im Raster verschiebt – und dieselben erreichbaren Zellen.
    frei_g = np.ones((80, 90), dtype=bool)
    frei_g[25:55, 15:75] = False
    frei_g[10:20, 40:45] = False
    start_g = np.full(frei_g.shape, np.inf)
    start_g[0, :] = 0.0
    with ohne_kern():
        py_g = rbh._geodaetisch(start_g, frei_g, 0.5)
    rk_g = kern.geodaetisch(start_g, frei_g, 0.5, rbh.GEODAETISCH_UMLAEUFE)
    if vom_kern(20, "Geodätisch", rk_g):
        endlich_g = np.isfinite(py_g)
        pruefe(np.array_equal(endlich_g, np.isfinite(rk_g)), "Geodätisch: andere Zellen erreicht")
        ab_g = float(np.abs(rk_g[endlich_g] - py_g[endlich_g]).max())
        pruefe(ab_g <= 1e-4, f"Geodätisch: weicht {ab_g:.3g} mm ab")
        print(f"Geodätisch: Kern gegen Python {ab_g:.3g} mm")
    mit_g = rbh._geodaetisch(start_g, frei_g, 0.5)
    pruefe(
        np.array_equal(np.isfinite(mit_g), np.isfinite(py_g))
        and float(np.abs(mit_g - py_g)[np.isfinite(py_g)].max()) <= 1e-4,
        "Geodätisch: _geodaetisch mit Kern anders als ohne",
    )

    # Rechnung 21: Abtrag mit schrägem Werkzeug, Zylinder und Kugel; die Achse kippt unterwegs.
    n_s = 40
    t_s = np.linspace(0.0, 2.0 * np.pi, n_s)
    pkt_s = np.column_stack(
        [30 + 14 * np.cos(t_s), 30 + 14 * np.sin(t_s), 10 + 3 * np.sin(2 * t_s)]
    )
    kipp_s = 0.3 + 0.15 * np.sin(t_s)
    ach_s = np.column_stack(
        [np.sin(kipp_s) * np.cos(t_s), np.sin(kipp_s) * np.sin(t_s), np.cos(kipp_s)]
    )
    op_s, guelt_s = np.zeros(n_s, dtype=int), np.ones(n_s, dtype=bool)
    for kugel_s in (False, True):
        koerper_s = {0: (4.0, 20.0, kugel_s)}
        q_py = rm.Quader(0.0, 60.0, 0.0, 60.0, 0.0, 30.0)
        with ohne_kern():
            sab._abtragen(q_py, pkt_s, ach_s, op_s, guelt_s, {}, koerper_s, np.arange(1, n_s))
        pruefe(float(q_py.h.min()) < 29.0, "Schräg-Abtrag: der Python-Weg trägt nichts ab")
        q_rk = rm.Quader(0.0, 60.0, 0.0, 60.0, 0.0, 30.0)
        rk_s = kern.abtragen_schraeg(
            q_rk.x, q_rk.y, q_rk.h, q_rk.z_von, rm.TEILSCHRITT, 4.0, 20.0, kugel_s,
            pkt_s[:-1], pkt_s[1:], ach_s[:-1], ach_s[1:],
        )  # fmt: skip
        if vom_kern(21, "Schräg-Abtrag", rk_s):
            ab_s = float(np.abs(rk_s - q_py.h).max())
            pruefe(ab_s <= 1e-11, f"Schräg-Abtrag Kugel={kugel_s}: weicht {ab_s:.3g} mm ab")
            print(f"Schräg-Abtrag Kugel={kugel_s}: Kern gegen Python {ab_s:.3g} mm")
        q_mit = rm.Quader(0.0, 60.0, 0.0, 60.0, 0.0, 30.0)
        sab._abtragen(q_mit, pkt_s, ach_s, op_s, guelt_s, {}, koerper_s, np.arange(1, n_s))
        pruefe(
            float(np.abs(q_mit.h - q_py.h).max()) <= 1e-11,
            f"Schräg-Abtrag Kugel={kugel_s}: _abtragen mit Kern anders als ohne",
        )
        # „Nur im Kern“ sagt ehrlich, ob der Kern geliefert hat – sonst bleiben die Nebenrechner.
        q_nur = rm.Quader(0.0, 60.0, 0.0, 60.0, 0.0, 30.0)
        nur_s = sab._abtragen(
            q_nur, pkt_s, ach_s, op_s, guelt_s, {}, koerper_s, np.arange(1, n_s), nur_kern=True
        )
        pruefe(
            nur_s == kennt(21), f"Schräg-Abtrag: nur_kern meldet {nur_s}, Kern kennt {kennt(21)}"
        )
        with ohne_kern():
            pruefe(
                not sab._abtragen(
                    q_nur,
                    pkt_s,
                    ach_s,
                    op_s,
                    guelt_s,
                    {},
                    koerper_s,
                    np.arange(1, n_s),
                    nur_kern=True,
                ),
                "Schräg-Abtrag: nur_kern meldet Erfolg, obwohl der Kern aus ist",
            )

    # Rechnung 22: Bögen und Geraden fassen – dieselben Stücke; die Mitte auf 1e-6 mm (sie kommt
    # aus einer Ausgleichsrechnung, deren Summen numpy in anderer Reihenfolge bildet: gemessen
    # bis 7e-8 mm).
    w_b = np.linspace(0.0, 2.0 * np.pi, 161)
    pts_b = [(10.0 * float(np.cos(a)), 10.0 * float(np.sin(a)), -1.0) for a in w_b]
    pts_b += [(10.0 + k * 0.5, 0.02 * np.sin(k), -1.0) for k in range(1, 30)]
    pts_b += [(24.5 + 6.0 * np.sin(a), 6.0 - 6.0 * np.cos(a), -1.0) for a in w_b[1:60]]
    with ohne_kern():
        py_b = list(bf.stuecke(pts_b, 0.005))
    rk_b = kern.boegen_fassen(np.asarray(pts_b, dtype=float), 0.005)
    pruefe(any(b is not None for _i, b in py_b), "Bogenfit: der Python-Weg findet keinen Bogen")
    for name_b, kette_b in (("Kern", rk_b), ("stuecke() mit Kern", list(bf.stuecke(pts_b, 0.005)))):
        if name_b == "Kern" and not vom_kern(22, "Bogenfit", kette_b):
            continue
        gleich_b = len(kette_b) == len(py_b) and all(
            i_r == i_p
            and (b_r is None) == (b_p is None)
            and (
                b_r is None
                or (
                    b_r[2] == b_p[2]
                    and abs(b_r[0] - b_p[0]) <= 1e-6
                    and abs(b_r[1] - b_p[1]) <= 1e-6
                )
            )
            for (i_r, b_r), (i_p, b_p) in zip(kette_b, py_b, strict=False)
        )
        pruefe(gleich_b, f"Bogenfit ({name_b}): {kette_b} statt {py_b}")

    # Rechnung 23: das geschlossene Netz über einem Höhenfeld – dieselben Dreiecke (als Punkte,
    # mit Umlaufsinn; die Reihenfolge und die Nummern der Punkte dürfen anders sein), dasselbe
    # Volumen. Mit Stufen, Löchern, einer Zelle ohne Material und fast gleichen Höhen.
    def dreiecke_als_menge(punkte, dreiecke):
        ecken = np.round(np.asarray(punkte)[np.asarray(dreiecke)], 6)  # (m, 3, 3)
        menge = []
        for d in ecken.tolist():
            k = min(range(3), key=lambda i: d[i])  # zyklisch gedreht: derselbe Umlaufsinn
            menge.append(tuple(tuple(d[(k + i) % 3]) for i in range(3)))
        return sorted(menge)

    def volumen(punkte, dreiecke):
        e = np.asarray(punkte)[np.asarray(dreiecke)]
        return float(np.einsum("ij,ij->i", e[:, 0], np.cross(e[:, 1], e[:, 2])).sum() / 6.0)

    zufall_n = np.random.default_rng(23)
    x_n, y_n = 1.0 + 0.5 * np.arange(14), -2.0 + 0.5 * np.arange(11)
    h_n = np.round(zufall_n.uniform(0.5, 6.0, (14, 11)), 1)
    h_n[3:6, 4:7] = -np.inf  # ein Loch
    h_n[9, 2] = 1.0  # nicht über `unten`: kein Material
    h_n[11, 5:8] = h_n[11, 5] + np.array([0.0, 4e-7, -4e-7])  # gilt als gleich hoch
    with ohne_kern():
        p_py, d_py = ft.netz_aus_hoehen(x_n, y_n, h_n, 1.0)
    p_py, d_py = np.asarray(p_py, dtype=float), np.asarray(d_py, dtype=np.int64)
    rk_n = kern.netz_aus_hoehen(x_n, y_n, ft.ohne_ueber_eck(h_n, 1.0), 1.0, ft.GLEICH)
    paare_n = [("netz_aus_hoehen() mit Kern", ft.netz_aus_hoehen(x_n, y_n, h_n, 1.0))]
    if vom_kern(23, "Netz aus Höhen", rk_n):
        paare_n.append(("Kern", rk_n))
    for name_n, (p_rk, d_rk) in paare_n:
        p_rk, d_rk = np.asarray(p_rk, dtype=float), np.asarray(d_rk, dtype=np.int64)
        pruefe(
            dreiecke_als_menge(p_rk, d_rk) == dreiecke_als_menge(p_py, d_py),
            f"Netz aus Höhen ({name_n}): andere Dreiecke ({len(d_rk)} statt {len(d_py)})",
        )
        pruefe(
            abs(volumen(p_rk, d_rk) - volumen(p_py, d_py)) <= 1e-9 and volumen(p_py, d_py) > 10.0,
            f"Netz aus Höhen ({name_n}): Volumen {volumen(p_rk, d_rk)} statt {volumen(p_py, d_py)}",
        )

    # Rechnung 24: Abtrag an der runden Stange – Schaft (als Radius und als Form), Kugel und Torus,
    # mit Versatz quer und über 0°/360° hinweg. Schaft und Kugel sind geschlossen gerechnet und
    # stimmen auf 1e-9 mm. Am Torus sucht die Rechnung die Stirn: Python liest sie aus einer
    # Tabelle mit 4096 geraden Stücken (restmaterial._hoehe), der Kern aus der genauen Form –
    # gegen Python mit der genauen Form stimmt er auf 1e-9 mm, gegen die Tabelle auf 1e-5 mm.
    def genaue_hoehe(form, quer):
        """Wie restmaterial._hoehe, aber z und Steigung aus der Form selbst statt aus der
        Tabelle (nur für den Torus dieser Prüfung: eben, dann der Bogen)."""
        eben, bogen = form.stuecke
        d = np.clip(quer - bogen.mitte[0], 0.0, bogen.radius)
        tief = np.sqrt(np.maximum(bogen.radius**2 - d * d, 0.0))
        innen = quer <= eben.rho_bis
        z = np.where(innen, 0.0, bogen.mitte[1] - tief)
        with np.errstate(divide="ignore"):
            steigung = np.where(innen, 0.0, np.where(tief > 1e-12, d / tief, 1e12))
        return np.where(quer <= form.radius, z, np.inf), steigung

    von_st = np.array(
        [
            (4.0, 11.0, -20.0, 0.0),
            (10.0, 8.0, 0.0, 1.5),
            (16.0, 9.0, 350.0, -2.0),
            (22.0, 6.0, 90.0, 0.0),
        ]
    )
    nach_st = np.array(
        [
            (10.0, 8.0, 0.0, 1.5),
            (16.0, 9.0, 350.0, -2.0),
            (22.0, 6.0, 370.0, 0.5),
            (22.0, 6.0, 200.0, 0.0),
        ]
    )
    torus_st = ff.torus(5.0, 1.0)
    pruefe(
        len(torus_st.stuecke) == 2 and torus_st.stuecke[0].art == "eben",
        "Torus: andere Stücke als erwartet (genaue_hoehe anpassen)",
    )
    for name_st, fraeser_st, grenze_st in (
        ("Schaft (Radius)", 4.0, 1e-9),
        ("Schaft (Form)", ff.scheibe(4.0), 1e-9),
        ("Kugel", ff.kugel(3.0), 1e-9),
        ("Torus, Tabelle", torus_st, 1e-5),
        ("Torus, genau", torus_st, 1e-9),
    ):
        st_py = rm.Stange(12.0, 0.0, 26.0)
        hoehe_vorher = rm._hoehe
        if name_st == "Torus, genau":
            rm._hoehe = genaue_hoehe
        try:
            with ohne_kern():
                st_py.fahre_stuecke(von_st, nach_st, fraeser_st)
        finally:
            rm._hoehe = hoehe_vorher
        pruefe(float(st_py.r.min()) < 9.0, f"Stange {name_st}: der Python-Weg trägt nichts ab")
        st_rk = rm.Stange(12.0, 0.0, 26.0)
        rk_st = kern.stange_abtragen(
            st_rk.a, st_rk.r, st_rk.radius, von_st, nach_st, fraeser_st, rm.TEILSCHRITT
        )
        if vom_kern(24, f"Stange {name_st}", rk_st):
            ab_st = float(np.abs(rk_st - st_py.r).max())
            pruefe(ab_st <= grenze_st, f"Stange {name_st}: weicht {ab_st:.3g} mm ab")
            print(f"Stange {name_st}: Kern gegen Python {ab_st:.3g} mm")
        st_mit = rm.Stange(12.0, 0.0, 26.0)
        st_mit.fahre_stuecke(von_st, nach_st, fraeser_st)
        if name_st != "Torus, genau":
            pruefe(
                float(np.abs(st_mit.r - st_py.r).max()) <= grenze_st,
                f"Stange {name_st}: fahre_stuecke mit Kern anders als ohne",
            )

    # Rechnung 25: die Last im gleitenden Fenster (raeumen_bahn._last_auswerten). Verglichen wird
    # ohne Toleranz – größte Last, längste Strecke, die Stellen und die Last je Satz müssen Bit für
    # Bit dieselben sein: Ob ein Stück das Fenster (3 mm) verlässt, entscheidet ein „>=“ an einer
    # Summe von Längen, und Bahnen bestehen aus gleich langen Stücken (0,25/0,5/1 mm – die Summe
    # trifft die 3 mm genau). Ein letztes Bit anders, und ein Stück mehr oder weniger liegt im
    # Fenster: Das ändert die Last um Prozente, nicht um 1e-15. Der Kern rechnet deshalb in
    # derselben Reihenfolge und summiert wie Pythons sum() (seit 3.12 mit Ausgleich).
    import math
    from types import SimpleNamespace

    w_l = SimpleNamespace(form=ff.scheibe(6.0))

    def last_fall(zufall, saetze_n, art):
        """Eine zufällige Messung wie aus _last_stuecke/_last_volumen: (von, nach, Sätze,
        Volumen). `art`: wie lang die Stücke sind."""
        von, nach, saetze, volumen = [], [], [], []
        x = y = 0.0
        for satz in range(1, saetze_n + 1):
            anfang = len(von)
            zaehlt = zufall.random() > 0.15
            tiefe = float(zufall.choice([2.0, 5.0, 7.5])) if zaehlt else None
            ae = float(zufall.choice([1.2, 3.0, 4.8]))
            anteil = float(zufall.choice([1.0, 1.0, 0.6, 0.3, 1.4]))
            winkel = float(zufall.uniform(0.0, 2.0 * math.pi))
            if art == "gleich":  # genau darstellbare Längen: die Summe trifft 3,0 genau
                winkel = float(zufall.choice([0.0, 0.5, 1.0, 1.5])) * math.pi
                lang = float(zufall.choice([0.25, 0.5, 1.0]))
            elif art == "null":
                lang = float(zufall.choice([0.0, 0.0, 1e-10, 0.75]))
            else:  # wie _last_stuecke teilt: ein Satz in n gleiche Stücke
                lang = float(zufall.uniform(0.05, 1.0))
            dx, dy = math.cos(winkel) * lang, math.sin(winkel) * lang
            if art == "gleich":
                dx, dy = round(dx, 6), round(dy, 6)
            for _ in range(int(zufall.integers(0, 9))):
                a = (x, y, 0.0)
                x, y = x + dx, y + dy
                von.append(a)
                nach.append((x, y, 0.0))
                if not zaehlt or zufall.random() < 0.05:
                    volumen.append(math.nan)  # nicht gemessen, oder neben dem Raster
                else:
                    spitze = 4.0 if zufall.random() < 0.08 else 1.0
                    menge = lang * ae * (tiefe or 1.0) * spitze * zufall.uniform(0.6, 1.3)
                    volumen.append(float(menge))
            saetze.append((satz, anfang, len(von), tiefe, ae, anteil))
        return von, nach, saetze, np.asarray(volumen, dtype=float)

    def last_beide(fall, vorher=None):
        """((größte, lang, Stellen, je Satz) in Python, dasselbe aus dem Kern oder None)."""
        von, nach, saetze, volumen = fall
        s_py, d_py = [], dict(vorher or {})
        py = rbh._last_auswerten_hier(von, nach, saetze, volumen, w_l, s_py, d_py)
        s_rk, d_rk = [], dict(vorher or {})
        rk = rbh._last_auswerten_im_kern(von, nach, saetze, volumen, w_l, s_rk, d_rk)
        return (py, s_py, d_py), (None if rk is None else (rk, s_rk, d_rk))

    pruefe(
        kern.summe_gleicht_aus() == (sys.version_info >= (3, 12)),
        "summe_gleicht_aus(): Pythons sum() rechnet anders, als seine Version sagt",
    )
    zufall_l = np.random.default_rng(25)
    faelle_l = stellen_l = saetze_l = 0
    groesste_l = 0.0
    for nummer_l in range(400):
        art_l = ("gleich", "frei", "null")[nummer_l % 3]
        fall_l = last_fall(zufall_l, int(zufall_l.integers(1, 80)), art_l)
        py_l, rk_l = last_beide(fall_l)
        if not vom_kern(25, f"Lastfenster {nummer_l}", rk_l):
            break
        faelle_l += 1
        stellen_l += len(py_l[1])
        saetze_l += len(py_l[2])
        groesste_l = max(groesste_l, py_l[0][0])
        pruefe(
            rk_l[0] == py_l[0],
            f"Lastfenster {nummer_l} ({art_l}): {rk_l[0]} statt {py_l[0]}",
        )
        pruefe(rk_l[1] == py_l[1], f"Lastfenster {nummer_l} ({art_l}): andere Stellen")
        pruefe(
            list(rk_l[2].items()) == list(py_l[2].items()),
            f"Lastfenster {nummer_l} ({art_l}): andere Last je Satz",
        )
    if faelle_l:
        pruefe(
            stellen_l > 500 and saetze_l > 500 and groesste_l > 2.0,
            f"Lastfenster: die Fälle sprengen den Rahmen kaum ({stellen_l} Stellen, {saetze_l} Sätze)",
        )
        print(
            f"Lastfenster: {faelle_l} Fälle Bit für Bit gleich ({stellen_l} Stellen, "
            f"{saetze_l} Sätze mit Last, größte {groesste_l:.2f})"
        )
    # Randfälle: nichts, kein Satz zählt, nur Stücke ohne Volumen, ein Fenster, das nie voll wird,
    # und Sätze, für die schon eine größere Last vermerkt ist (die bleibt).
    lang_l = last_fall(np.random.default_rng(251), 3000, "frei")  # eine lange Bahn
    rand_l = {
        "leer": ([], [], [], np.zeros(0)),
        "kein Satz zählt": (
            [(0.0, 0.0, 0.0)] * 300,
            [(1.0, 0.0, 0.0)] * 300,
            [(1, 0, 300, None, 3.0, 1.0)],
            np.full(300, math.nan),
        ),
        "ohne Volumen": (
            [(0.0, 0.0, 0.0)] * 300,
            [(1.0, 0.0, 0.0)] * 300,
            [(1, 0, 300, 5.0, 3.0, 1.0)],
            np.full(300, math.nan),
        ),
        "Fenster nie voll": (
            [(0.0, 0.0, 0.0)] * 300,
            [(0.5, 0.0, 0.0)] * 300,
            [(k + 1, 4 * k, 4 * k + 4, 5.0 if k % 2 else None, 3.0, 1.0) for k in range(75)],
            np.full(300, 500.0),
        ),
        "lange Bahn": lang_l,
    }
    for name_l, fall_l in rand_l.items():
        vorher_l = {2: 99.0, 5: 0.0} if name_l == "lange Bahn" else None
        py_l, rk_l = last_beide(fall_l, vorher_l)
        if name_l == "leer":
            pruefe(rk_l is None or rk_l == py_l, "Lastfenster leer: anders als Python")
            continue
        if vom_kern(25, f"Lastfenster {name_l}", rk_l):
            pruefe(rk_l == py_l, f"Lastfenster {name_l}: Kern {rk_l[0]} statt {py_l[0]}")
    pruefe(len(lang_l[0]) > 5000, "Lastfenster: die lange Bahn ist kurz")
    # Die Einhängung: _last_auswerten nimmt den Kern ab KERN_AB_LASTSTUECKE und gibt dasselbe wie
    # ohne ihn (CAMADDON_KERN=aus) – auch mit einem Kern, der die Rechnung nicht kennt.
    s_mit, d_mit, s_ohne, d_ohne = [], {}, [], {}
    mit_l = rbh._last_auswerten(*lang_l, w_l, s_mit, d_mit)
    with ohne_kern():
        ohne_l = rbh._last_auswerten(*lang_l, w_l, s_ohne, d_ohne)
        pruefe(
            rbh._last_auswerten_im_kern(*lang_l, w_l, None, None) is None,
            "Lastfenster: _last_auswerten_im_kern rechnet trotz CAMADDON_KERN=aus",
        )
    pruefe(
        mit_l == ohne_l and s_mit == s_ohne and list(d_mit.items()) == list(d_ohne.items()),
        f"_last_auswerten mit Kern {mit_l} anders als ohne {ohne_l}",
    )
    pruefe(len(s_ohne) > 20 and len(d_ohne) > 20, "Lastfenster: die lange Bahn hat keine Stellen")
    # Sätze, die nicht der Reihe nach durch die Stücke gehen, rechnet der Kern nicht (None) –
    # Python schon, und _last_auswerten gibt dann dessen Ergebnis.
    rueckwaerts_l = (lang_l[0], lang_l[1], lang_l[2][::-1], lang_l[3])
    pruefe(
        rbh._last_auswerten_im_kern(*rueckwaerts_l, w_l, None, None) is None,
        "Lastfenster: Sätze rückwärts müssten im Kern eine Fehlermeldung geben",
    )
    pruefe(
        rbh._last_auswerten(*rueckwaerts_l, w_l) == rbh._last_auswerten_hier(*rueckwaerts_l, w_l),
        "Lastfenster: Sätze rückwärts – _last_auswerten anders als der Python-Weg",
    )

    # Kaputte Anfragen an die Abtrag-Rechnungen: eine Fehlermeldung (None), kein Hänger und kein
    # Griff nach Gigabytes – Koordinaten wie 1e300 oder ein Teilschritt von 1e-300.
    q_k = rm.Quader(0.0, 20.0, 0.0, 20.0, 0.0, 10.0)
    weit_k = np.array([[1e300, 5.0, 5.0]])
    nah_k = np.array([[5.0, 5.0, 5.0]])
    hoch_k = np.array([[0.0, 0.0, 1.0]])
    kaputt_k = {
        "2, weit": lambda: kern.abtragen(
            q_k.x, q_k.y, q_k._schritt, q_k.h, nah_k, weit_k, ff.kugel(3.0), 0.5
        ),
        "2, Teilschritt": lambda: kern.abtragen(
            q_k.x, q_k.y, q_k._schritt, q_k.h, nah_k, nah_k + 3, ff.kugel(3.0), 1e-300
        ),
        "21, weit": lambda: kern.abtragen_schraeg(
            q_k.x, q_k.y, q_k.h, 0.0, 0.5, 3.0, 12.0, True, nah_k, weit_k, hoch_k, hoch_k
        ),
        "21, Teilschritt": lambda: kern.abtragen_schraeg(
            q_k.x, q_k.y, q_k.h, 0.0, 1e-300, 3.0, 12.0, True, nah_k, nah_k + 3, hoch_k, hoch_k
        ),
        "24, weit": lambda: kern.stange_abtragen(
            st_rk.a, st_rk.r, 12.0, [(4.0, 8.0, 0.0, 0.0)], [(1e300, 8.0, 0.0, 0.0)], 4.0, 0.5
        ),
        "24, Teilschritt": lambda: kern.stange_abtragen(
            st_rk.a, st_rk.r, 12.0, [(4.0, 8.0, 0.0, 0.0)], [(9.0, 8.0, 0.0, 0.0)], 4.0, 1e-300
        ),
        # Stücke der Länge 0 verlassen das Fenster nie: je Stück eine Summe über alle davor.
        "25, Fenster leert sich nie": lambda: kern.lastfenster(
            np.zeros(70_000), np.ones(70_000), [(0, 70_000, 5.0, 3.0, 1.0)], 3.0, 2.997, 1e-9,
            1.25, 1.8, 12.0,
        ),  # fmt: skip
        "25, ae 0": lambda: kern.lastfenster(
            np.ones(8), np.ones(8), [(0, 8, 5.0, 0.0, 1.0)], 3.0, 2.997, 1e-9, 1.25, 1.8, 12.0
        ),
        "25, Stück außerhalb": lambda: kern.lastfenster(
            np.ones(8), np.ones(8), [(0, 9, 5.0, 3.0, 1.0)], 3.0, 2.997, 1e-9, 1.25, 1.8, 12.0
        ),
    }
    for name_k, frage_k in kaputt_k.items():
        if name_k.startswith("2,") and not kennt(18):
            # Der ältere beiliegende Kern hat die Obergrenze noch nicht: Er hinge hier fest.
            continue
        pruefe(frage_k() is None, f"Kaputte Anfrage an Rechnung {name_k}: keine Fehlermeldung")

    # Aus ist aus: Läuft der Dauerläufer schon, antwortet er nach dem Abschalten trotzdem nicht
    # mehr – weder über CAMADDON_KERN=aus noch über die Einstellung „Rechenkern“ –, und er ist
    # beendet. (Vorher gab kern._dauerlaeufer() den laufenden zurück, ohne nachzusehen.)
    from camaddon import PARAMETER_PFAD

    def fragen():
        """Je Dauerläufer-Funktion eine kleine Frage: die Ergebnisse."""
        return {
            "feld_ablegen": kern.feld_ablegen(q_k.x, q_k.y, q_k._schritt, q_k.h),
            "hoehenlinien": kern.hoehenlinien(
                py_h[:45, :53], np.arange(45.0), np.arange(53.0), 0.5
            ),
            "harmonisch": kern.harmonisch(u_h, unbekannt_h, 1e-6, 0),
            "abstandsfeld": kern.abstandsfeld(np.zeros((30, 30)), maske_d[:30, :30], 0.25, 0.25),
            "geodaetisch": kern.geodaetisch(start_g, frei_g, 0.5),
            "abtragen_schraeg": kern.abtragen_schraeg(
                q_k.x, q_k.y, q_k.h, 0.0, 0.5, 3.0, 12.0, True, nah_k, nah_k + 3, hoch_k, hoch_k
            ),
            "boegen_fassen": kern.boegen_fassen(np.asarray(pts_b, dtype=float), 0.005),
            "netz_aus_hoehen": kern.netz_aus_hoehen(x_n, y_n, ft.ohne_ueber_eck(h_n, 1.0), 1.0),
            "stange_abtragen": kern.stange_abtragen(
                st_rk.a, st_rk.r, 12.0, von_st, nach_st, 4.0, rm.TEILSCHRITT
            ),
            "lastfenster": kern.lastfenster(
                np.ones(8), np.ones(8), [(0, 8, 5.0, 3.0, 1.0)], 3.0, 2.997, 1e-9, 1.25, 1.8, 12.0
            ),
        }

    an_f = fragen()
    pruefe(
        an_f["feld_ablegen"] is not None,
        "Dauerläufer: feld_ablegen gibt None, obwohl der Kern an ist",
    )
    pruefe(kern._dauer is not None and kern._dauer.lebt(), "der Dauerläufer läuft nicht")
    einstellung = FreeCAD.ParamGet(PARAMETER_PFAD)
    for wie in ("CAMADDON_KERN=aus", "Einstellung"):
        pruefe(kern._dauer is not None and kern._dauer.lebt(), f"{wie}: vorher kein Dauerläufer")
        laeufer = kern._dauer
        if wie == "Einstellung":
            einstellung.SetBool(kern.EINSTELLUNG, False)
            try:
                aus_f = fragen()
                py_aus = rbh._harmonisch(wert_h, unbekannt_h, start_h, genau=1e-6)
            finally:
                einstellung.RemBool(kern.EINSTELLUNG)
        else:
            with ohne_kern():
                aus_f = fragen()
                py_aus = rbh._harmonisch(wert_h, unbekannt_h, start_h, genau=1e-6)
        for name_f, wert_f in aus_f.items():
            pruefe(wert_f is None, f"{wie}: kern.{name_f} antwortet trotzdem")
        pruefe(kern._dauer is None and not laeufer.lebt(), f"{wie}: der Dauerläufer läuft weiter")
        pruefe(np.array_equal(py_aus, py_h), f"{wie}: _harmonisch rechnet nicht wie der Python-Weg")
        pruefe(fragen()["feld_ablegen"] is not None, f"nach {wie}: der Kern kommt nicht wieder")
    print("Aus ist aus: kein Dauerläufer antwortet nach dem Abschalten")


# Rechnung 26: was unter der Stirn noch steht (raeumen_bahn._Feld.ungeschnitten), viele Stellen in
# einer Frage – der Kern zählt Zellen (ganze Zahlen), also Bit für Bit wie die Schleife in Python.
# Dazu die Sammelfrage der Eingangssuche (_Lage.frei_viele, _eingang_gesammelt) gegen den Weg
# Stelle für Stelle (frei, _eingang_einzeln), der ohne Kern läuft.
import time
import types


def feld_26(zufall_f, r_f, schritt_f, breite_f, tiefe_f):
    """Ein Feld ohne Teil mit zufällig gefahrenen Flecken und einem Rohteil mit Löchern."""
    leer_f = vh.Netz(np.zeros((0, 3)), np.zeros((0, 3), dtype=int), 0.05)
    feld_f = rbh._Feld(
        leer_f, None, 0.0, r_f, 0.0, breite_f, 0.0, tiefe_f, schritt_f,
        (2.0, breite_f - 2.0, 2.0, tiefe_f - 2.0), r_f,
    )  # fmt: skip
    for _ in range(12):
        feld_f.merke(
            zufall_f.uniform(-3.0, breite_f + 3.0, 5), zufall_f.uniform(-3.0, tiefe_f + 3.0, 5)
        )
    feld_f.rohteil_zellen = feld_f.rohteil_zellen & (zufall_f.random(feld_f.frei.shape) > 0.03)
    return feld_f


if kern.bereit():
    zufall_u = np.random.default_rng(26)
    zellen_je_stelle_u = rbh.KERN_STEMPEL_ZELLEN_JE_STELLE
    # Erst alles mit Kern rechnen, dann alles ohne (ein Abschalten beendet den Dauerläufer, der
    # nächste Aufruf startet ihn neu – einmal je Abschnitt statt je Fall).
    faelle_u = []  # (Name, Feld, x, y, direkt vom Kern, ungeschnitten() mit Kern)
    for r_u, schritt_u, breite_u, tiefe_u in (
        (6.0, 0.5, 60.0, 40.0),
        (3.0, 0.25, 30.0, 22.0),
        (10.0, 0.7, 25.0, 90.0),
        (1.0, 0.5, 12.0, 9.0),
        (8.0, 0.5, 6.0, 5.0),  # der Stempel ist größer als das Feld
        (0.4, 0.5, 20.0, 20.0),  # der Stempel ist eine Zelle
    ):
        feld_u = feld_26(zufall_u, r_u, schritt_u, breite_u, tiefe_u)
        stellen_je_u = {
            "Zufall": (
                zufall_u.uniform(-9, breite_u + 9, 700),
                zufall_u.uniform(-9, tiefe_u + 9, 700),
            ),
            "eine Stelle": (np.array([breite_u / 2]), np.array([tiefe_u / 2])),
            "Ecken": (
                np.array([-50.0, breite_u + 50.0, -50.0, breite_u + 50.0] * 10),
                np.array([-50.0, -50.0, tiefe_u + 50.0, tiefe_u + 50.0] * 10),
            ),
            "dieselbe Stelle": (np.full(64, 5.0137), np.full(64, 4.0071)),
            "eine Zeile": (np.linspace(-2.0, breite_u + 2.0, 300), np.full(300, tiefe_u / 3)),
        }
        for name_u, (x_u, y_u) in stellen_je_u.items():
            faelle_u.append([f"Stempel R {r_u} Raster {schritt_u} {name_u}", feld_u, x_u, y_u])
    # Leeres und volles Feld.
    for name_u, roh_u, frei_u in (("alles gefahren", 1, 1), ("kein Rohteil", 0, 0), ("voll", 1, 0)):
        feld_u = feld_26(zufall_u, 4.0, 0.5, 30.0, 30.0)
        feld_u.rohteil_zellen = np.full(feld_u.frei.shape, bool(roh_u))
        feld_u.frei = np.full(feld_u.frei.shape, bool(frei_u))
        faelle_u.append(
            [
                f"Stempel {name_u}",
                feld_u,
                zufall_u.uniform(5, 25, 200),
                zufall_u.uniform(5, 25, 200),
            ]
        )
    for fall_u in faelle_u:
        _name_u, feld_u, x_u, y_u = fall_u
        i_u, j_u = feld_u.zellen(x_u, y_u)
        rbh.KERN_STEMPEL_ZELLEN_JE_STELLE = 10**12  # hier auch die weit verstreuten Stellen
        try:
            fall_u.append(feld_u._ungeschnitten_im_kern(i_u, j_u))
        finally:
            rbh.KERN_STEMPEL_ZELLEN_JE_STELLE = zellen_je_stelle_u
        fall_u.append(feld_u.ungeschnitten(x_u, y_u))
    stellen_u = 0
    kennt_26 = kennt(26)
    with ohne_kern():
        pruefe(
            faelle_u[0][1]._ungeschnitten_im_kern(*faelle_u[0][1].zellen(*faelle_u[0][2:4]))
            is None,
            "Stempel: _ungeschnitten_im_kern rechnet trotz CAMADDON_KERN=aus",
        )
        for name_u, feld_u, x_u, y_u, direkt_u, mit_u in faelle_u:
            ohne_u = feld_u.ungeschnitten(x_u, y_u)
            pruefe(np.array_equal(mit_u, ohne_u), f"{name_u}: ungeschnitten() mit Kern anders")
            pruefe(
                (direkt_u is not None) == kennt_26,
                f"{name_u}: der Kern {'kennt' if kennt_26 else 'kennt nicht'} Rechnung 26, gibt aber"
                f" {'nichts' if direkt_u is None else 'etwas'}",
            )
            if direkt_u is not None:
                zahl_u = float(feld_u._stempel.sum())
                pruefe(np.array_equal(direkt_u / zahl_u, ohne_u), f"{name_u}: Kern zählt anders")
                stellen_u += len(x_u)
            if name_u.endswith("Zufall") and "R 8.0" not in name_u:
                pruefe(0.0 < float(ohne_u.max()) <= 1.0, f"{name_u}: die Probe trifft nichts")
            if name_u in ("Stempel alles gefahren", "Stempel kein Rohteil", "Stempel voll"):
                soll_u = 1.0 if name_u == "Stempel voll" else 0.0
                pruefe(
                    float(ohne_u.min()) == float(ohne_u.max()) == soll_u,
                    f"{name_u}: Anteil {float(ohne_u.min())} … {float(ohne_u.max())}",
                )
    pruefe(len(feld_u.ungeschnitten([], [])) == 0, "Stempel: eine Frage ohne Stellen gibt etwas")
    if kennt_26:
        pruefe(stellen_u > 5000, f"Stempel: nur {stellen_u} Stellen verglichen")
        kaputt_u = {
            "Stempel mit gerader Seite": kern.stempel_zaehlen(
                np.ones((5, 5), bool), np.ones((4, 4), bool), np.array([1]), np.array([1])
            ),
            "Stelle keine Zahl": kern.stempel_zaehlen(
                np.ones((5, 5), bool), np.ones((3, 3), bool), np.array([np.nan]), np.array([1])
            ),
        }
        for name_u, wert_u in kaputt_u.items():
            pruefe(wert_u is None, f"Stempel, {name_u}: müsste eine Fehlermeldung geben")
        # Eine Stelle weit außerhalb der Maske ist kein Fehler: Unter dem Stempel liegt dort nichts.
        fern_u = kern.stempel_zaehlen(
            np.ones((5, 5), bool), np.ones((3, 3), bool), np.array([1e15, 2]), np.array([1, -7])
        )
        pruefe(
            fern_u is not None and list(fern_u) == [0.0, 0.0], f"Stempel: weit außerhalb {fern_u}"
        )

    # Die Sammelfrage: eine Lage mit zufälligem Erlaubten, ohne und mit genauer Grenze (hier eine
    # feste Regel statt der Rechnung am Netz), viele zufällige Wege – je Weg wie frei().
    class Grenze26:
        gefragt = 0

        def erlaubt_an(self, x, y):
            Grenze26.gefragt += 1
            return (np.floor(np.asarray(x) * 3.0) + np.floor(np.asarray(y) * 3.0)) % 5 != 0

    lagen_u = []  # (Name, Lage, Wege, Urteil, gesammelt, Ringe mit (x, y, Orte, Stelle, Fragen))
    for r_u, schritt_u, mit_grenze_u in ((6.0, 0.5, False), (6.0, 0.5, True), (2.0, 0.25, True)):
        feld_u = feld_26(zufall_u, r_u, schritt_u, 60.0, 40.0)
        feld_u.grenze = Grenze26() if mit_grenze_u else None
        lage_u = object.__new__(rbh._Lage)
        lage_u.feld, lage_u.r, lage_u.schritt = feld_u, r_u, schritt_u
        gx_u, gy_u = np.meshgrid(feld_u.xs, feld_u.ys, indexing="ij")
        lage_u.erlaubt = (np.hypot(gx_u - 30.0, gy_u - 20.0) > 7.0) & (gx_u < 55.0)
        lage_u._gesperrt = None
        lage_u.schwelle = 0.12
        lage_u.r_ein, lage_u.gerade, lage_u.frei_rechts = 0.5 * r_u, 1.0, False
        lage_u.w = types.SimpleNamespace(zeilenabstand=0.4 * r_u)
        wege_u = []
        for _ in range(600):
            anzahl_u = int(zufall_u.integers(1, 20))
            von_u, nach_u = zufall_u.uniform(-3, 63, 2), zufall_u.uniform(-3, 43, 2)
            if zufall_u.random() < 0.7:  # kurze Wege, wie das Ein- und Ausfahren
                nach_u = von_u + zufall_u.uniform(-r_u, r_u, 2)
            wege_u.append(
                (
                    np.linspace(von_u[0], nach_u[0], anzahl_u),
                    np.linspace(von_u[1], nach_u[1], anzahl_u),
                )
            )
        urteil_u = lage_u.frei_viele(wege_u)
        gesammelt_u = [
            bool(u == 1 or (u == 2 and lage_u._erlaubt_bei(qx, qy)))
            for u, (qx, qy) in zip(urteil_u, wege_u, strict=True)
        ]
        ringe_u = []
        for _ in range(12):
            mitte_u = (zufall_u.uniform(10, 50), zufall_u.uniform(8, 32))
            halb_u = zufall_u.uniform(3.0, 16.0)
            winkel_u = np.linspace(
                0.0, 2 * np.pi, int(2 * np.pi * halb_u / schritt_u), endpoint=False
            )
            x_u = mitte_u[0] + halb_u * np.cos(winkel_u)
            y_u = mitte_u[1] + 0.7 * halb_u * np.sin(winkel_u)
            weite_u = max(1, int(round(1.0 / schritt_u)))
            orte_u = [int(m) for m in zufall_u.permutation(len(x_u)) if not int(m) % weite_u]
            Grenze26.gefragt = 0
            m_mit = lage_u._eingang_gesammelt(x_u, y_u, len(x_u), orte_u)
            ringe_u.append((x_u, y_u, orte_u, m_mit, Grenze26.gefragt))
        name_u = f"Sammelfrage R {r_u}{' mit Grenze' if mit_grenze_u else ''}"
        lagen_u.append((name_u, lage_u, wege_u, urteil_u, gesammelt_u, ringe_u))
    ohne_eingang_u = 0
    with ohne_kern():
        for name_u, lage_u, wege_u, urteil_u, gesammelt_u, ringe_u in lagen_u:
            einzeln_u = [bool(lage_u.frei(qx, qy)) for qx, qy in wege_u]
            anders_u = sum(a != b for a, b in zip(gesammelt_u, einzeln_u, strict=True))
            pruefe(anders_u == 0, f"{name_u}: {anders_u} von {len(wege_u)} Wegen anders als frei()")
            pruefe(
                np.array_equal(urteil_u, lage_u.frei_viele(wege_u)),
                f"{name_u}: frei_viele ohne Kern anders",
            )
            pruefe(
                20 < sum(einzeln_u) < len(wege_u) - 20,
                f"{name_u}: die Probe ist einseitig ({sum(einzeln_u)} frei)",
            )
            pruefe(
                lage_u.feld.grenze is None or (urteil_u == 2).any(),
                f"{name_u}: die Grenze wurde nie gefragt",
            )
            # Die Suche auf Ringen: dieselbe Stelle wie Stelle für Stelle – und die genaue Grenze
            # wird gleich oft gefragt (sie zählt mit und merkt sich, was sie gerechnet hat).
            gefunden_u = 0
            for x_u, y_u, orte_u, m_mit, fragen_mit in ringe_u:
                Grenze26.gefragt = 0
                m_ohne = lage_u._eingang_einzeln(x_u, y_u, len(x_u), orte_u)
                pruefe(m_mit == m_ohne, f"{name_u}: Eingang an Stelle {m_mit} statt {m_ohne}")
                pruefe(
                    fragen_mit == Grenze26.gefragt,
                    f"{name_u}: die Grenze {fragen_mit}-mal gefragt statt {Grenze26.gefragt}-mal",
                )
                gefunden_u += m_ohne is not None
            pruefe(gefunden_u > 0, f"{name_u}: auf keinem der Ringe ein Eingang")
            ohne_eingang_u += len(ringe_u) - gefunden_u
        pruefe(ohne_eingang_u > 0, "Sammelfrage: jeder Ring hat einen Eingang (nie ganz gesucht)")
    print("Rechnung 26: ungeschnitten und die Sammelfrage der Eingangssuche wie in Python")


# Die genauen Höhen des 3D-Schlichtens (schlichten3d_bahn._Genau._rechnen, _ganz) als Sammelfrage
# an Rechnung 11/12 statt Stelle für Stelle in Python (_an, P-2026-12-12-04): gleich bis auf die
# Rechengenauigkeit, dieselben Stellen ohne Wert; kleine Fragen und alles ohne Kern wie bisher.
if kern.bereit():
    zufall_g = np.random.default_rng(28)
    x_g = zufall_g.uniform(-4.0, 64.0, 700) + 0.0137
    y_g = zufall_g.uniform(-4.0, 44.0, 700) + 0.0071
    echt_an = s3d._Genau._an
    gerufen_g = []
    s3d._Genau._an = lambda self, *a: gerufen_g.append(1) or echt_an(self, *a)
    try:
        for tief_g in (0.0, -17.3):  # auch mit einem Netz, das unter 0 reicht
            punkte_g = netz.punkte + np.array([0.0, 0.0, tief_g])
            alle_g = vh.Netz(punkte_g, netz.dreiecke, netz.toleranz)
            ecken_g = punkte_g[netz.dreiecke]
            kuppe_g = (ecken_g[:, :, 2].max(axis=1) > 10.01 + tief_g) & (
                ecken_g[:, :, 0].max(axis=1) < 33.0
            )
            # Der Rest behält hier alle Punkte, auch die nur der Kuppe: Die zählen nicht mit.
            rest_g = vh.Netz(punkte_g, netz.dreiecke[~kuppe_g], netz.toleranz)
            pruefe(50 < int(kuppe_g.sum()) < len(kuppe_g) - 50, "Genau: die Kuppe fehlt im Netz")
            for name, (form, toleranz) in FORMEN.items():
                name_g = f"Genau {name}{' unter 0' if tief_g else ''}"
                genau_g = s3d._Genau(alle_g, rest_g, form, 0.3)
                gerufen_g.clear()
                mit_g = genau_g._rechnen(x_g, y_g)
                ganz_mit_g = genau_g._ganz(x_g, y_g)
                pruefe(not gerufen_g, f"{name_g}: {len(gerufen_g)} Stellen einzeln trotz Kern")
                klein_mit_g = genau_g._rechnen(x_g[:5], y_g[:5]), genau_g._ganz(x_g[:5], y_g[:5])
                pruefe(len(gerufen_g) == 15, f"{name_g}: die kleine Frage ging an den Kern")
                with ohne_kern():
                    ohne_g = genau_g._rechnen(x_g, y_g)
                    ganz_ohne_g = genau_g._ganz(x_g, y_g)
                    klein_ohne_g = (
                        genau_g._rechnen(x_g[:5], y_g[:5]),
                        genau_g._ganz(x_g[:5], y_g[:5]),
                    )
                pruefe(
                    all(
                        a.tobytes() == b.tobytes()
                        for a, b in zip(klein_mit_g, klein_ohne_g, strict=True)
                    ),
                    f"{name_g}: die kleine Frage rechnet mit Kern anders",
                )
                for was_g, k_g, p_g in (
                    ("gewählt", mit_g, ohne_g),
                    ("ganz", ganz_mit_g, ganz_ohne_g),
                ):
                    anders_g = int((np.isfinite(k_g) != np.isfinite(p_g)).sum())
                    nur_python = int((~np.isfinite(k_g) & np.isfinite(p_g)).sum())
                    beide_g = np.isfinite(k_g) & np.isfinite(p_g)
                    pruefe(
                        anders_g <= 2, f"{name_g} {was_g}: {anders_g} Stellen mit anderem Treffer"
                    )
                    pruefe(
                        was_g != "ganz" or nur_python == 0,
                        f"{name_g} {was_g}: {nur_python} Treffer nur in Python",
                    )
                    pruefe(
                        int(beide_g.sum()) > (40 if was_g == "gewählt" else 400),
                        f"{name_g} {was_g}: nur {int(beide_g.sum())} Treffer",
                    )
                    ab_g = float(np.abs(k_g[beide_g] - p_g[beide_g]).max())
                    pruefe(
                        ab_g <= max(toleranz, 1e-6),
                        f"{name_g} {was_g}: Kern {ab_g * 1000:.2f} µm anders",
                    )
                    print(
                        f"{name_g} {was_g}: Kern gegen Python {ab_g:.3g} mm,"
                        f" {int(beide_g.sum())} Treffer, {anders_g} anders"
                    )
        # Ein Rest ohne Dreiecke (alles gewählt) ist kein Fehler.
        leer_g = vh.Netz(netz.punkte, netz.dreiecke[:0], netz.toleranz)
        nur_g = s3d._Genau(netz, leer_g, ff.kugel(3.0), 0.0)
        mit_g = nur_g._rechnen(x_g, y_g)
        with ohne_kern():
            ohne_g = nur_g._rechnen(x_g, y_g)
        pruefe(
            np.array_equal(np.isfinite(mit_g), np.isfinite(ohne_g))
            and float(np.nanmax(np.abs(mit_g - ohne_g))) <= 5e-3,
            "Genau ohne Rest: Kern anders als Python",
        )
    finally:
        s3d._Genau._an = echt_an
    print("Genaue Höhen des 3D-Schlichtens: Sammelfrage an den Kern wie Stelle für Stelle")


# Die Wege der Eingangssuche für viele Stellen auf einmal (P-2026-12-12-04: _Lage._wege_gesammelt,
# kontur_bahn._anfahrt_kandidaten_viele in numpy) – Byte für Byte wie Weg für Weg
# (_anfahrt_kandidaten, _seitlich_kandidaten). Braucht keinen Kern.
from camaddon import kontur_bahn as kbh

zufall_w = np.random.default_rng(27)
wege_w = stellen_w = 0
for fall_w in range(40):
    lage_w = object.__new__(rbh._Lage)
    lage_w.r = float(zufall_w.choice([0.5, 1.5, 3.0, 6.0, 10.0, 12.5]))
    lage_w.schritt = float(zufall_w.choice([0.1, 0.25, 0.3, 0.5, 0.7]))
    lage_w.r_ein = float(zufall_w.choice([0.5 * lage_w.r, 0.37 * lage_w.r, 1e-12, 0.0]))
    lage_w.gerade = float(zufall_w.choice([0.0, 1.0, 0.3 * lage_w.r]))
    lage_w.frei_rechts = bool(fall_w % 2)
    lage_w.w = types.SimpleNamespace(
        zeilenabstand=float(zufall_w.choice([0.4 * lage_w.r, 0.05 * lage_w.r, 0.0]))
    )
    anzahl_w = int(zufall_w.integers(3, 400))
    winkel_w = np.linspace(0.0, 2 * np.pi, anzahl_w, endpoint=False)
    weit_w = float(zufall_w.choice([0.0, 1.0, 250.0, 1e6]))  # auch weit weg vom Nullpunkt
    x_w = weit_w * zufall_w.uniform(-1, 1) + zufall_w.uniform(2, 40) * np.cos(winkel_w)
    y_w = weit_w * zufall_w.uniform(-1, 1) + zufall_w.uniform(2, 40) * np.sin(3 * winkel_w)
    if fall_w % 3 == 0:
        x_w, y_w = np.round(x_w, 1), np.round(y_w, 1)  # achsparallele Stücke
    if fall_w % 4 == 0 and anzahl_w > 6:
        x_w[3], y_w[3] = x_w[4], y_w[4]  # zwei Stellen aufeinander: keine Richtung
        x_w[-1], y_w[-1] = x_w[0], y_w[0]
    orte_w = zufall_w.permutation(anzahl_w)[: int(zufall_w.integers(1, anzahl_w + 1))]
    einzeln_w = lage_w._wege_einzeln(x_w, y_w, anzahl_w, orte_w)
    gesammelt_w = lage_w._wege_gesammelt(x_w, y_w, anzahl_w, orte_w)
    for name_w, a_w, b_w in zip(("x", "y", "Längen"), einzeln_w, gesammelt_w, strict=True):
        pruefe(
            a_w.dtype == b_w.dtype and a_w.shape == b_w.shape and a_w.tobytes() == b_w.tobytes(),
            f"Wege der Eingangssuche, Fall {fall_w}: {name_w} nicht Byte für Byte gleich",
        )
    wege_w += len(einzeln_w[2])
    stellen_w += len(einzeln_w[0])
    # … und kontur_bahn allein, auch fürs Ausfahren (hinein = False).
    k_w = (orte_w + 1) % anzahl_w
    tx_w, ty_w = kbh._einheit_viele(x_w[k_w] - x_w[orte_w], y_w[k_w] - y_w[orte_w])
    for hinein_w in (True, False):
        viele_w = kbh._anfahrt_kandidaten_viele(
            x_w[orte_w], y_w[orte_w], tx_w, ty_w, lage_w.r_ein, lage_w.gerade, hinein_w,
            lage_w.frei_rechts,
        )  # fmt: skip
        for nr_w, m_w in enumerate(orte_w.tolist()):
            n_w = (m_w + 1) % anzahl_w
            t_w = kbh._einheit(float(x_w[n_w] - x_w[m_w]), float(y_w[n_w] - y_w[m_w]))
            pruefe(
                (float(tx_w[nr_w]), float(ty_w[nr_w])) == t_w,
                f"Wege der Eingangssuche, Fall {fall_w}: Richtung an Stelle {m_w} anders",
            )
            einzelne_w = list(
                kbh._anfahrt_kandidaten(
                    (float(x_w[m_w]), float(y_w[m_w])), t_w, lage_w.r_ein, lage_w.gerade,
                    hinein_w, lage_w.frei_rechts,
                )
            )  # fmt: skip
            pruefe(
                len(einzelne_w) == len(viele_w)
                and all(
                    qx.tobytes() == vx[nr_w].tobytes() and qy.tobytes() == vy[nr_w].tobytes()
                    for (qx, qy, _masse), (vx, vy) in zip(einzelne_w, viele_w, strict=False)
                ),
                f"Wege der Eingangssuche, Fall {fall_w}: Anfahrt an Stelle {m_w} anders",
            )
pruefe(
    wege_w > 20000 and stellen_w > 300000,
    f"Wege der Eingangssuche: nur {wege_w} Wege mit {stellen_w} Stellen verglichen",
)
pruefe(
    rbh._wege_gleich is not False,
    "Wege der Eingangssuche: der Vergleich beim ersten Gebrauch (_wege_gleich) schlug fehl",
)
print(f"Wege der Eingangssuche: {wege_w} Wege, {stellen_w} Stellen Byte für Byte wie einzeln")


# Die Schwellen der Einhängungen (P-2026-12-12-03, nachgemessen über den Dauerläufer): Kleine Fragen,
# die bis 0.447.0 in Python blieben, gehen jetzt an den Kern – und was er dafür gibt, ist dasselbe
# wie der Python-Weg (CAMADDON_KERN=aus).
@contextlib.contextmanager
def gezaehlt(name_z):
    """Zählt die Aufrufe von kern.<name_z> (eine Liste, je Aufruf ein Eintrag)."""
    echt_z, rufe_z = getattr(kern, name_z), []
    setattr(kern, name_z, lambda *a, **k: rufe_z.append(1) or echt_z(*a, **k))
    try:
        yield rufe_z
    finally:
        setattr(kern, name_z, echt_z)


if kern.bereit():
    # Die Hüllfläche je Zeile ab KERN_AB_STELLEN, auch am kleinen Netz (ein Quader: 12 Dreiecke).
    klein_netz = vh.vernetze(Part.makeBox(30, 20, 8), 0.05)
    ys_s = -3.0 + 0.5 * np.arange(52) + 0.0137
    pruefe(
        len(ys_s) * 80 >= hf.KERN_AB_STELLEN > len(ys_s) * 30
        and len(ys_s) * 80 * len(klein_netz.dreiecke) < hf.KERN_AB_ARBEIT,
        "Schwellen: die Frage an die Hüllfläche liegt nicht zwischen alter und neuer Schwelle",
    )
    for name, (form, toleranz) in FORMEN.items():
        with gezaehlt("huellflaeche") as rufe_s:
            viele_s = hf._je_zeile(klein_netz, form, ys_s, -5.0071, 0.5, 80, True)
            wenige_s = hf._je_zeile(klein_netz, form, ys_s, -5.0071, 0.5, 30, True)
        pruefe(len(rufe_s) == 1, f"Schwellen {name}: Hüllfläche {len(rufe_s)}-mal im Kern statt 1")
        py_s = hf.zeilen_stueck(klein_netz, form, ys_s, -5.0071, 0.5, 80, True)
        da_s = (viele_s > hf.KEIN_TREFFER) & (py_s > hf.KEIN_TREFFER)
        pruefe(
            int(((viele_s > hf.KEIN_TREFFER) != (py_s > hf.KEIN_TREFFER)).sum()) <= 3,
            f"Schwellen {name}: Hüllfläche am kleinen Netz trifft andere Stellen",
        )
        ab_s = float(np.abs(viele_s[da_s] - py_s[da_s]).max())
        pruefe(ab_s <= max(toleranz, 1e-6), f"Schwellen {name}: Hüllfläche weicht {ab_s:.2e} ab")
        pruefe(
            np.array_equal(
                wenige_s, hf.zeilen_stueck(klein_netz, form, ys_s, -5.0071, 0.5, 30, True)
            ),
            f"Schwellen {name}: die kleine Frage rechnet nicht wie Python",
        )
    # Die Hüllfläche je Stellung ab KERN_AB_STELLUNGEN.
    phi_w = np.radians(np.arange(40) * 9.0)
    q_w, a_w = np.linspace(-9.0, 9.0, 40) + 0.0137, np.linspace(2.0, 28.0, 40) + 0.0071
    for anzahl_w, soll_w in ((vh.KERN_AB_STELLUNGEN - 1, 0), (vh.KERN_AB_STELLUNGEN, 1), (40, 1)):
        with gezaehlt("huellflaeche_stellungen") as rufe_s:
            k_w = vh.je_stellung(
                klein_netz, (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), ff.kugel(3.0),
                phi_w[:anzahl_w], q_w[:anzahl_w], a_w[:anzahl_w],
            )  # fmt: skip
        pruefe(len(rufe_s) == soll_w, f"Schwellen: {anzahl_w} Stellungen {len(rufe_s)}-mal im Kern")
        with ohne_kern():
            p_w = vh.je_stellung(
                klein_netz, (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), ff.kugel(3.0),
                phi_w[:anzahl_w], q_w[:anzahl_w], a_w[:anzahl_w],
            )  # fmt: skip
        pruefe(
            np.array_equal(np.isfinite(k_w), np.isfinite(p_w))
            and float(np.abs(k_w[np.isfinite(p_w)] - p_w[np.isfinite(p_w)]).max(initial=0.0))
            <= 1e-6,
            f"Schwellen: {anzahl_w} Stellungen im Kern anders als in Python",
        )
    # Der Abtrag: je kleiner das Feld, desto früher der Kern; nie über KERN_AB_TEILSCHRITTE.
    q_klein, q_gross = rm.Quader(0, 20, 0, 20, 0, 10), rm.Quader(0, 400, 0, 400, 0, 10)
    pruefe(
        q_klein._kern_ab() == rm.KERN_AB_TEILSCHRITTE_MINDESTENS
        and q_gross._kern_ab() == rm.KERN_AB_TEILSCHRITTE,
        f"Schwellen: Quader ab {q_klein._kern_ab()} und {q_gross._kern_ab()} Teilschritten",
    )
    von_q = np.array([[2.0, 2.0 + 0.4 * k, 6.0] for k in range(40)])
    nach_q = von_q + np.array([16.0, 0.0, 0.0])
    kurz_q = np.array([[5.0, 5.0, 4.0]])  # ein kurzer Satz: bleibt in Python
    with gezaehlt("abtragen") as rufe_s:
        for _ in q_klein.fahre_stuecke_schritte(von_q, nach_q, ff.kugel(3.0), verteilt=False):
            pass
        for _ in q_klein.fahre_stuecke_schritte(
            kurz_q, kurz_q + 2.0, ff.kugel(3.0), verteilt=False
        ):
            pass
    pruefe(len(rufe_s) == 1, f"Schwellen: Abtrag am kleinen Feld {len(rufe_s)}-mal im Kern statt 1")
    q_ohne = rm.Quader(0, 20, 0, 20, 0, 10)
    with ohne_kern():
        for _ in q_ohne.fahre_stuecke_schritte(von_q, nach_q, ff.kugel(3.0), verteilt=False):
            pass
        for _ in q_ohne.fahre_stuecke_schritte(kurz_q, kurz_q + 2.0, ff.kugel(3.0), verteilt=False):
            pass
    ab_q = float(np.abs(q_klein.h - q_ohne.h).max())
    pruefe(ab_q < 1e-3, f"Schwellen: Abtrag am kleinen Feld weicht {ab_q:.4f} ab")
    # Die Freiwege: das Feld im Kern, wenn die Bahn für seine Größe genug Sätze hat.
    pruefe(
        fw._feld_im_kern(q_klein, fw.KERN_AB_SAETZE) is not None
        and fw._feld_im_kern(q_klein, fw.KERN_AB_SAETZE - 1) is None
        and fw._feld_im_kern(q_gross, q_gross.h.size // fw.KERN_ZELLEN_JE_SATZ - 1) is None
        and fw._feld_im_kern(q_gross, q_gross.h.size // fw.KERN_ZELLEN_JE_SATZ + 1) is not None,
        "Schwellen: Freiwege legen das Feld nicht nach Sätzen je Zelle ab",
    )
    # Halter gegen das Netz: kapseln() schon am Quader im Kern, abstand() erst ab 2000 Dreiecken.
    klein_ab = na.Netz(Part.makeBox(30, 20, 8), 0.05)
    von_k = np.array([[-5.0 + 4.0 * k, 3.0 + k, 9.0 + 0.3 * k] for k in range(10)])
    nach_k = von_k + np.array([0.0, 0.0, 20.0])
    with gezaehlt("kapsel_abstaende_abgelegt") as rufe_s:
        k_k = klein_ab.kapseln(von_k, nach_k, 12.0, np.full(10, 2.0), np.zeros(10, dtype=bool))
        k_p = klein_ab.abstand(von_k)
    pruefe(len(rufe_s) == 1, f"Schwellen: Kapseln am Quader {len(rufe_s)}-mal im Kern statt 1")
    with ohne_kern():
        p_k = klein_ab.kapseln(von_k, nach_k, 12.0, np.full(10, 2.0), np.zeros(10, dtype=bool))
        p_p = klein_ab.abstand(von_k)
    ab_k = float(np.abs(k_k - p_k).max())
    pruefe(ab_k < 1e-9, f"Schwellen: Kapseln am Quader weichen {ab_k:.2e} ab")
    pruefe(np.array_equal(k_p, p_p), "Schwellen: abstand() am Quader rechnet nicht in Python")
    viele_p = np.vstack([von_k] * 4)  # 40 Punkte >= KERN_AB_PUNKTE → im Kern
    with gezaehlt("kapsel_abstaende_abgelegt") as rufe_v:
        kv_p = klein_ab.abstand(viele_p)
    pruefe(len(rufe_v) == 1, f"Schwellen: abstand(40) am Quader {len(rufe_v)}-mal im Kern statt 1")
    with ohne_kern():
        pv_p = klein_ab.abstand(viele_p)
    ab_vp = float(np.abs(kv_p - pv_p).max())
    pruefe(ab_vp < 1e-9, f"Schwellen: abstand(40) am Quader weicht {ab_vp:.2e} ab")
    print("Schwellen: kleine Fragen gehen an den Kern und geben dasselbe wie Python")

# Lässt sich das Programm nicht starten (keine ausführbare Datei, sofort beendet – etwa von einem
# Virenscanner gesperrt), meldet sich der Kern für die Sitzung ab: bereit() ist danach falsch
# (die Aufrufer verteilen dann wieder auf die Nebenrechner, statt alles in einem Prozess in
# Python zu rechnen), es wird nicht bei jedem Aufruf neu versucht, und genau eine Warnung nennt
# die Datei. Vorher: jedes Mal ein neuer Versuch, still None, bereit() blieb wahr.
if kern.bereit() and os.name == "posix":
    import stat
    import tempfile

    from camaddon import sprache as sprache_k

    warnungen = []
    tr_vorher = sprache_k.tr

    def tr_zaehlt(schluessel, *args, **werte):
        if schluessel == "re.kern_abgemeldet":
            warnungen.append(werte)
        return tr_vorher(schluessel, *args, **werte)

    ordner_k = tempfile.mkdtemp()
    kein_programm = os.path.join(ordner_k, "kein-programm")  # da, aber nicht ausführbar
    with open(kein_programm, "w") as datei:
        datei.write("kein Programm\n")
    endet_sofort = os.path.join(ordner_k, "endet-sofort")  # startet und endet mit Rückgabe 7
    with open(endet_sofort, "w") as datei:
        datei.write("#!/bin/sh\nexit 7\n")
    os.chmod(endet_sofort, os.stat(endet_sofort).st_mode | stat.S_IXUSR)
    fragen_k = {
        "einzeln": lambda: kern.huellflaeche(netz, ff.scheibe(6.0), v, u0, SCHRITT, anzahl),
        "Dauerläufer": lambda: kern.feld_ablegen(
            np.arange(3.0), np.arange(3.0), 1.0, np.ones((3, 3))
        ),
        "neue Rechnung": lambda: kern.geodaetisch(
            np.zeros((3, 3)), np.ones((3, 3), dtype=bool), 0.5
        ),
    }
    sprache_k.tr = tr_zaehlt
    try:
        for programm_k in (kein_programm, endet_sofort):
            for name_k, frage_k in fragen_k.items():
                kern._abgemeldet.pop(programm_k, None)
                warnungen.clear()
                os.environ["CAMADDON_KERN"] = programm_k
                was = f"Start scheitert ({os.path.basename(programm_k)}, {name_k})"
                pruefe(
                    kern.bereit(), f"{was}: vor dem ersten Versuch müsste der Kern als da gelten"
                )
                pruefe(frage_k() is None, f"{was}: kein None")
                pruefe(
                    not kern.bereit() and kern.pfad() is None, f"{was}: der Kern gilt weiter als da"
                )
                pruefe(kern._dauer is None, f"{was}: ein Dauerläufer blieb stehen")
                for frage_2 in fragen_k.values():
                    pruefe(frage_2() is None, f"{was}: danach kein None")
                pruefe(
                    len(warnungen) == 1 and warnungen[0].get("pfad") == programm_k,
                    f"{was}: {len(warnungen)} Warnungen statt einer mit dem Pfad",
                )
    finally:
        sprache_k.tr = tr_vorher
        os.environ.pop("CAMADDON_KERN", None)
        if KERN_VORHER is not None:
            os.environ["CAMADDON_KERN"] = KERN_VORHER
        for datei_k in (kein_programm, endet_sofort):
            os.remove(datei_k)
        os.rmdir(ordner_k)
    pruefe(kern.bereit(), "nach den gescheiterten Starts ist der richtige Kern nicht mehr da")
    pruefe(
        kern.huellflaeche(netz, ff.scheibe(6.0), v, u0, SCHRITT, anzahl) is not None,
        "nach den gescheiterten Starts rechnet der richtige Kern nicht mehr",
    )
    print("Start scheitert: der Kern meldet sich ab und warnt einmal")

# P-2026-12-12-09: drei Umbauten am Weg, die nichts am Ergebnis ändern dürfen – je gegen den alten
# Weg, ohne Toleranz. (a) Masken aufweiten ohne FFT (raeumen_bahn._aufgeweitet, _Feld.aufweiten,
# schruppen3d_bahn._Aufweiten) und die Frage nur an einigen Zellen (_Feld.trifft_scheibe).
from camaddon import schruppen3d_bahn as r3b

zufall_a = np.random.default_rng(1209)
masken_a = zellen_a = fragen_a = 0
for r_a, schritt_a, breite_a, tiefe_a in (
    (6.0, 0.5, 60.0, 40.0),
    (6.5, 0.5, 100.0, 65.0),  # 227 × 157 – an solchen Größen ist die FFT langsam
    (3.0, 0.25, 30.0, 22.0),
    (10.0, 0.7, 25.0, 90.0),
    (1.0, 0.5, 12.0, 9.0),
    (8.0, 0.5, 6.0, 5.0),  # die Scheibe ist größer als das Feld
):
    feld_a = feld_26(zufall_a, r_a, schritt_a, breite_a, tiefe_a)
    weiter_a = r3b._Aufweiten(feld_a)
    for dichte_a in (0.0, 0.0005, 0.02, 0.5, 1.0):
        maske_a = zufall_a.random(feld_a.frei.shape) < dichte_a
        if dichte_a == 0.02:
            maske_a[:, : feld_a.ny // 3] = False  # ein Rand ganz ohne, einer ganz mit
            maske_a[: feld_a.nx // 4] = True
        for radius_a in (r_a - 0.01, r_a + schritt_a, r_a - schritt_a - 0.01, 0.3 * schritt_a):
            if radius_a <= 0:
                continue
            i_a = zufall_a.integers(0, feld_a.nx, 40)
            j_a = zufall_a.integers(0, feld_a.ny, 40)
            neu_a = (
                feld_a.aufweiten(maske_a, radius_a),
                weiter_a(maske_a, radius_a),
                [feld_a.trifft_scheibe(maske_a, radius_a, i_a[k : k + 5], j_a[k : k + 5])
                 for k in range(0, 40, 5)],
            )  # fmt: skip
            rbh.AUFWEITEN_OHNE_FFT = False
            try:
                alt_a = (
                    feld_a.aufweiten(maske_a, radius_a),
                    weiter_a(maske_a, radius_a),
                    [feld_a.trifft_scheibe(maske_a, radius_a, i_a[k : k + 5], j_a[k : k + 5])
                     for k in range(0, 40, 5)],
                )  # fmt: skip
            finally:
                rbh.AUFWEITEN_OHNE_FFT = True
            masken_a += 2
            zellen_a += 2 * maske_a.size
            fragen_a += 8
            pruefe(
                neu_a[0].dtype == bool and np.array_equal(neu_a[0], alt_a[0]),
                f"Aufweiten {feld_a.nx}x{feld_a.ny} Radius {radius_a}: anders als die FFT",
            )
            pruefe(
                neu_a[1].dtype == bool and np.array_equal(neu_a[1], alt_a[1]),
                f"_Aufweiten {feld_a.nx}x{feld_a.ny} Radius {radius_a}: anders als die FFT",
            )
            pruefe(
                neu_a[2] == alt_a[2] and all(type(t) is bool for t in neu_a[2]),
                f"trifft_scheibe {feld_a.nx}x{feld_a.ny} Radius {radius_a}: {neu_a[2]} "
                f"statt {alt_a[2]}",
            )
pruefe(
    rbh._scheibe_zeilen(np.array([[1, 0, 1], [1, 1, 1], [0, 1, 0]], dtype=bool)) is None,
    "Aufweiten: eine Scheibe mit Lücke gilt als Zeilen",
)
print(f"Aufweiten ohne FFT: {masken_a} Masken ({zellen_a} Zellen), {fragen_a} Fragen wie die FFT")

# (b) Der Abstand zur Grenze quer zu den Linien (ringgrenze._quer), Linie für Linie.
from camaddon import ringgrenze as rg_q

felder_q = 0
for n_q, m_q, anteil_q in ((40, 31, 0.5), (7, 90, 0.1), (64, 64, 1.0), (30, 20, 0.0), (3, 1, 1.0)):
    g_q = zufall_a.uniform(0.0, 400.0, (n_q, m_q))
    g_q[:, zufall_a.random(m_q) >= anteil_q] = np.inf  # Linien ohne Punkt der Grenze
    ys_q = 1.25 + 0.3 * np.arange(m_q)
    neu_q = rg_q._quer(g_q, ys_q)
    rg_q.QUER_JE_LINIE = False
    try:
        alt_q = rg_q._quer(g_q, ys_q)
    finally:
        rg_q.QUER_JE_LINIE = True
    felder_q += 1
    pruefe(
        neu_q.shape == alt_q.shape and neu_q.tobytes() == alt_q.tobytes(),
        f"ringgrenze._quer {n_q}x{m_q}: nicht Byte für Byte wie das ganze Feld",
    )
print(f"Abstand quer: {felder_q} Felder Byte für Byte wie vorher")

# Rechnung 27 (kern.linien_kleinstes): dasselbe Kleinste derselben Summen im Kern – gegen das
# ganze Feld in Python, Byte für Byte; über ringgrenze._quer und raeumen_bahn._Feld.abstand_zu.
# Ein Kern ohne Rechnung 27 gibt None, und beide rechnen still wie bisher.
gross_q = zufall_a.uniform(0.0, 900.0, (70, 80))
gross_q[:, zufall_a.random(80) < 0.6] = np.inf
gross_q[zufall_a.random((70, 80)) < 0.02] = 0.0
ys_gross_q = -7.3 + 0.25 * np.arange(80)
if vom_kern(27, "linien_kleinstes", kern.linien_kleinstes(gross_q, ys_gross_q)):
    faelle_27 = [(gross_q, ys_gross_q)]
    for n_q, m_q, anteil_q in (
        (40, 31, 0.5),
        (7, 90, 0.1),
        (64, 64, 1.0),
        (30, 20, 0.0),
        (3, 1, 1.0),
    ):
        g_q = zufall_a.uniform(0.0, 400.0, (n_q, m_q))
        g_q[:, zufall_a.random(m_q) >= anteil_q] = np.inf
        faelle_27.append((g_q, 1.25 + 0.3 * np.arange(m_q)))
    # Auch wo die Abkürzung des Kerns nicht gilt: Linien nicht aufsteigend, negative Werte.
    faelle_27.append((zufall_a.uniform(-5.0, 30.0, (20, 30)), zufall_a.uniform(0.0, 9.0, 30)))
    for g_q, ys_q in faelle_27:
        vom_kern_q = kern.linien_kleinstes(g_q, ys_q)
        python_q = (g_q[:, None, :] + ((ys_q[:, None] - ys_q[None, :]) ** 2)[None, :, :]).min(
            axis=2
        )
        pruefe(
            vom_kern_q is not None
            and vom_kern_q.shape == python_q.shape
            and vom_kern_q.tobytes() == python_q.tobytes(),
            f"Rechnung 27 {g_q.shape}: nicht Byte für Byte wie Python",
        )
    mit_nan_q = gross_q.copy()
    mit_nan_q[3, 4] = np.nan
    pruefe(kern.linien_kleinstes(mit_nan_q, ys_gross_q) is None, "Rechnung 27: NaN angenommen")
    pruefe(
        kern.huellflaeche(netz, ff.scheibe(6.0), v, u0, SCHRITT, anzahl) is not None,
        "Rechnung 27: nach der abgelehnten Frage rechnet der Kern nicht mehr",
    )
    with gezaehlt("linien_kleinstes") as rufe_q:
        quer_kern_q = rg_q._quer(gross_q, ys_gross_q)
    pruefe(len(rufe_q) == 1, f"ringgrenze._quer: {len(rufe_q)} Fragen an Rechnung 27 statt 1")
    with ohne_kern():
        quer_python_q = rg_q._quer(gross_q, ys_gross_q)
    pruefe(
        quer_kern_q.tobytes() == quer_python_q.tobytes(),
        "ringgrenze._quer: mit Kern nicht Byte für Byte wie ohne",
    )
    felder_27 = 0
    for r_q, schritt_q, breite_q, tiefe_q in ((6.0, 0.5, 60.0, 40.0), (3.0, 0.25, 30.0, 22.0)):
        feld_q = feld_26(zufall_a, r_q, schritt_q, breite_q, tiefe_q)
        for dichte_q in (0.0005, 0.02, 0.6):
            gesperrt_q = zufall_a.random(feld_q.frei.shape) < dichte_q
            gesperrt_q[: feld_q.nx // 5, : feld_q.ny // 2] = True
            with gezaehlt("linien_kleinstes") as rufe_q:
                mit_q = feld_q.abstand_zu(gesperrt_q)
            pruefe(len(rufe_q) == 1, "abstand_zu: nicht über Rechnung 27")
            with ohne_kern():
                ohne_q = feld_q.abstand_zu(gesperrt_q)
            felder_27 += 1
            pruefe(
                mit_q.tobytes() == ohne_q.tobytes(),
                f"abstand_zu {gesperrt_q.shape}, Dichte {dichte_q}: mit Kern nicht Byte für Byte "
                f"wie ohne",
            )
    print(
        f"Rechnung 27: {len(faelle_27)} Felder, _quer und {felder_27}-mal abstand_zu Byte für "
        f"Byte wie Python"
    )
else:
    pruefe(
        rg_q._quer(gross_q, ys_gross_q).shape == gross_q.shape,
        "ringgrenze._quer ohne Rechnung 27: kein Ergebnis",
    )
    print("Rechnung 27: der geprüfte Kern kennt sie nicht (oder ist aus) – Python rechnet")

# (c) Die Fragen der Grenze an den Kern mit gemerktem Netz und Fingerabdruck
# (ringgrenze.Nachrechner._im_kern) gegen den Weg, der je Frage dreht, packt und den Fingerabdruck
# rechnet (vierachs_huelle._je_stellung_im_kern): dieselben Bytes – am ganzen Netz, an Teilnetzen
# (_ueber) im Wechsel, mehr Netze als gemerkt werden, und nach einem neu gestarteten Kern.
if kern.bereit():
    rechner_g = rg_q.Nachrechner(None, netz, ff.scheibe(6.0))
    netze_g = [None] + [
        rechner_g._ueber(hoch_g, x_g, y_g)
        for hoch_g, x_g, y_g in (
            (2.0, None, None),
            (6.0, None, None),
            (2.0, np.array([10.0, 20.0]), np.array([10.0, 15.0])),
            (4.0, np.array([30.0, 50.0]), np.array([5.0, 30.0])),
            (8.0, None, None),
            (1.0, np.array([0.0, 60.0]), np.array([0.0, 40.0])),
        )
    ]
    pruefe(len(netze_g) > rg_q._NETZE_GEMERKT, "Grenze: nicht mehr Netze als gemerkt werden")
    L_G, R_G = (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
    fragen_g = anders_g = 0
    for runde_g in range(3):
        if runde_g == 2:
            kern._dauer_beenden()  # ein neuer Dauerläufer hat kein Netz mehr
        for netz_g in netze_g + netze_g[::-1]:
            x_g = zufall_a.uniform(-5.0, 65.0, 50)
            y_g = zufall_a.uniform(-5.0, 45.0, 50)
            teil_g = rechner_g.netz if netz_g is None else netz_g
            if not len(teil_g.dreiecke):
                continue
            neu_g = rechner_g._im_kern(teil_g, L_G, R_G, np.zeros(50), x_g, y_g)
            alt_g = vh._je_stellung_im_kern(
                teil_g, L_G, R_G, rechner_g.form, np.zeros(50), x_g, y_g
            )
            fragen_g += 1
            if neu_g is None or alt_g is None or neu_g.tobytes() != alt_g.tobytes():
                anders_g += 1
    pruefe(fragen_g >= 30, f"Grenze mit gemerktem Netz: nur {fragen_g} Fragen")
    pruefe(anders_g == 0, f"Grenze mit gemerktem Netz: {anders_g} von {fragen_g} Fragen anders")
    pruefe(
        len(rechner_g._netze_im_kern) <= rg_q._NETZE_GEMERKT,
        f"Grenze: {len(rechner_g._netze_im_kern)} Netze gemerkt",
    )
    print(f"Grenze mit gemerktem Netz: {fragen_g} Fragen Byte für Byte wie vorher")

# Rechnung 28 (kern.punkte_vereinfachen): welche Punkte eines Linienzugs beim Vereinfachen bleiben –
# dieselben wie in Python, ohne Toleranz. In der Ebene (raeumen_bahn._vereinfacht,
# schlichten3d_bahn._vereinfacht) nimmt Python die Sehnenlänge mit math.hypot; der Kern antwortet
# dort nur, wenn die Entscheidung nicht an deren letzter Stelle hängt, sonst gibt es None und
# Python rechnet. Im Raum (schlichten3d_bahn._vereinfacht3d) rechnet er Schritt für Schritt wie
# numpy. Ein Kern ohne Rechnung 28 gibt None, und alle drei rechnen still wie bisher.
import math

zufall_v = np.random.default_rng(1213)


def linien_28():
    """Linienzüge in der Ebene, wie sie vorkommen: Bögen mit und ohne Rauschen, Treppen auf dem
    Raster (viele gleich weite Punkte, Sehnen mit genauer Länge wie 3-4-5), fast Gerades,
    Zufallswege – (Punkte, geschlossen)."""
    linien = []
    for n_l, radius_l, rauschen_l in (
        (40, 8.0, 0.0),
        (333, 25.0, 0.0),
        (500, 12.5, 0.004),
        (64, 3.0, 0.05),
    ):
        winkel_l = np.linspace(0.0, 2.0 * math.pi, n_l, endpoint=False)
        kreis_l = np.column_stack(
            [30.0 + radius_l * np.cos(winkel_l), 20.0 + radius_l * np.sin(winkel_l)]
        )
        kreis_l += zufall_v.normal(0.0, rauschen_l, kreis_l.shape) if rauschen_l else 0.0
        linien += [(kreis_l, True), (kreis_l, False), (kreis_l[: n_l // 3], False)]
    for schritt_l in (0.5, 1.0, 0.3):
        for _ in range(6):
            schritte_l = zufall_v.integers(-1, 2, (int(zufall_v.integers(5, 400)), 2))
            schritte_l[:, 0] = np.abs(schritte_l[:, 0])  # läuft nach rechts: kreuzt sich nicht
            treppe_l = np.cumsum(schritte_l, axis=0) * schritt_l
            linien += [(treppe_l, False), (treppe_l, True)]
    # Ein Rechteck mit Zwischenpunkten und ein 3-4-5-Dreieck auf dem Raster.
    seite_l = np.arange(0.0, 20.0, 0.5)
    rechteck_l = np.vstack(
        [
            np.column_stack([seite_l, 0.0 * seite_l]),
            np.column_stack([20.0 + 0.0 * seite_l, seite_l]),
            np.column_stack([20.0 - seite_l, 20.0 + 0.0 * seite_l]),
            np.column_stack([0.0 * seite_l, 20.0 - seite_l]),
        ]
    )
    linien += [(rechteck_l, True), (rechteck_l, False)]
    linien.append(
        (
            np.array(
                [[0.0, 3.0], [1.0, 2.0], [2.0, 2.0], [3.0, 1.0], [4.0, 0.0], [2.0, 0.0], [0.0, 0.0]]
            ),
            True,
        )
    )
    for n_l in (3, 4, 7, 31, 32, 33, 200, 1500):
        gerade_l = np.column_stack([np.linspace(0.0, 80.0, n_l), np.linspace(5.0, 9.0, n_l)])
        linien.append((gerade_l + zufall_v.normal(0.0, 0.003, gerade_l.shape), False))
        linien.append((np.cumsum(zufall_v.normal(0.0, 0.4, (n_l, 2)), axis=0), n_l % 2 == 0))
    return linien


linien_v = linien_28()
toleranzen_v = (0.002, 0.02, 0.05, 0.4, 1e-9)
faelle_v = punkte_v = 0
for linie_v, zu_v in linien_v:
    for toleranz_v in toleranzen_v:
        neu_v = rbh._vereinfacht(linie_v, toleranz_v, zu_v)
        selbst_v = rbh._vereinfacht_selbst(linie_v, toleranz_v, zu_v)
        faelle_v += 1
        punkte_v += len(linie_v)
        pruefe(
            neu_v.dtype == selbst_v.dtype
            and neu_v.shape == selbst_v.shape
            and neu_v.tobytes() == selbst_v.tobytes(),
            f"raeumen_bahn._vereinfacht ({len(linie_v)} Punkte, {toleranz_v}, zu={zu_v}): andere "
            f"Punkte als Python",
        )
    if not zu_v:
        u_v, z_v = np.ascontiguousarray(linie_v[:, 0]), np.ascontiguousarray(linie_v[:, 1])
        neu_v, selbst_v = s3d._vereinfacht(u_v, z_v), s3d._vereinfacht_selbst(u_v, z_v)
        faelle_v += 1
        punkte_v += len(linie_v)
        pruefe(
            neu_v == selbst_v
            and all(type(a) is type(b) for a, b in zip(neu_v, selbst_v, strict=True)),
            f"schlichten3d_bahn._vereinfacht ({len(linie_v)} Stellen): andere Stellen als Python",
        )
raum_v = []
for n_l in (2, 3, 7, 8, 9, 60, 400, 3000):
    t_l = np.linspace(0.0, 9.0, n_l)
    wendel_l = np.column_stack([10.0 * np.cos(t_l), 10.0 * np.sin(t_l), 0.7 * t_l])
    raum_v += [
        wendel_l,
        wendel_l + zufall_v.normal(0.0, 0.001, wendel_l.shape),
        np.cumsum(zufall_v.normal(0.0, 0.01, (n_l, 3)), axis=0),
        np.round(np.cumsum(zufall_v.normal(0.0, 0.3, (n_l, 3)), axis=0) * 2.0) / 2.0,  # Raster
        np.vstack([wendel_l, wendel_l[::-1]]),  # hin und zurück: Sehne ohne Länge
    ]
for linie_v in raum_v:
    neu_v, selbst_v = s3d._vereinfacht3d(linie_v), s3d._vereinfacht3d_selbst(linie_v)
    faelle_v += 1
    punkte_v += len(linie_v)
    pruefe(
        neu_v == selbst_v and all(type(a) is type(b) for a, b in zip(neu_v, selbst_v, strict=True)),
        f"schlichten3d_bahn._vereinfacht3d ({len(linie_v)} Punkte): andere Punkte als Python",
    )
print(f"Vereinfachen: {faelle_v} Linienzüge ({punkte_v} Punkte) wie der Python-Weg")

lang_v = linien_v[4][0]  # der Kreis mit 333 Punkten
if vom_kern(28, "punkte_vereinfachen", kern.punkte_vereinfachen(lang_v, 0.02, 1e-9, True)):
    beantwortet_v = offen_v = 0
    for linie_v, zu_v in linien_v:
        for toleranz_v in toleranzen_v:
            if len(linie_v) < 3:
                continue
            bleibt_v = kern.punkte_vereinfachen(linie_v, toleranz_v, rbh._WINZIG, zu_v)
            if bleibt_v is None:
                offen_v += 1  # unentschieden: Python rechnet
                continue
            beantwortet_v += 1
            selbst_v = rbh._vereinfacht_selbst(linie_v, toleranz_v, zu_v)
            pruefe(
                bleibt_v.dtype == bool
                and bleibt_v.shape == (len(linie_v),)
                and linie_v[bleibt_v].tobytes() == selbst_v.tobytes(),
                f"Rechnung 28 Ebene ({len(linie_v)} Punkte, {toleranz_v}, zu={zu_v}): andere "
                f"Punkte als Python",
            )
    pruefe(
        beantwortet_v > 8 * offen_v,
        f"Rechnung 28 Ebene: nur {beantwortet_v} beantwortet, {offen_v} unentschieden",
    )
    for linie_v in raum_v:
        if len(linie_v) < 3:
            continue
        bleibt_v = kern.punkte_vereinfachen(linie_v, s3d.TOLERANZ_GERADE, s3d.GLEICH)
        pruefe(
            bleibt_v is not None
            and list(np.flatnonzero(bleibt_v)) == s3d._vereinfacht3d_selbst(linie_v),
            f"Rechnung 28 Raum ({len(linie_v)} Punkte): andere Punkte als Python",
        )
    # Was der Kern nicht entscheiden darf oder nicht annimmt, gibt None – und er rechnet weiter.
    schleife_v = np.vstack([lang_v, lang_v[:1]])  # Anfang = Ende: Python misst mit numpys hypot
    pruefe(
        kern.punkte_vereinfachen(schleife_v, 0.02, 1e-9) is None,
        "Rechnung 28: Sehne ohne Länge in der Ebene entschieden",
    )
    kaputt_v = lang_v.copy()
    kaputt_v[5, 1] = np.nan
    for was_v, frage_v in (
        ("NaN", lambda: kern.punkte_vereinfachen(kaputt_v, 0.02, 1e-9)),
        ("Toleranz 0", lambda: kern.punkte_vereinfachen(lang_v, 0.0, 1e-9)),
        ("float32", lambda: kern.punkte_vereinfachen(lang_v.astype(np.float32), 0.02, 1e-9)),
        ("vier Spalten", lambda: kern.punkte_vereinfachen(np.zeros((9, 4)), 0.02, 1e-9)),
        ("zwei Punkte", lambda: kern.punkte_vereinfachen(lang_v[:2], 0.02, 1e-9)),
    ):
        pruefe(frage_v() is None, f"Rechnung 28: {was_v} angenommen")
    pruefe(
        kern.punkte_vereinfachen(lang_v, 0.02, 1e-9, True) is not None,
        "Rechnung 28: nach der abgelehnten Frage rechnet der Kern nicht mehr",
    )
    # Die Einhängungen: eine Frage je Linienzug ab der Schwelle, keine darunter; ohne Kern dasselbe.
    with gezaehlt("punkte_vereinfachen") as rufe_v:
        mit_v = (
            rbh._vereinfacht(lang_v, 0.02, True),
            s3d._vereinfacht(lang_v[:150, 0].copy(), lang_v[:150, 1].copy()),
            s3d._vereinfacht3d(raum_v[-5]),
        )
        pruefe(len(rufe_v) == 3, f"Vereinfachen: {len(rufe_v)} Fragen an Rechnung 28 statt 3")
        rbh._vereinfacht(lang_v[: rbh.KERN_AB_ECKEN - 1], 0.02, False)
        s3d._vereinfacht(lang_v[: s3d.KERN_AB_ECKEN - 1, 0], lang_v[: s3d.KERN_AB_ECKEN - 1, 1])
        s3d._vereinfacht3d(raum_v[-5][: s3d.KERN_AB_ECKEN_RAUM - 1])
        pruefe(len(rufe_v) == 3, "Vereinfachen: unter der Schwelle gefragt")
    with ohne_kern():
        ohne_v = (
            rbh._vereinfacht(lang_v, 0.02, True),
            s3d._vereinfacht(lang_v[:150, 0].copy(), lang_v[:150, 1].copy()),
            s3d._vereinfacht3d(raum_v[-5]),
        )
    pruefe(
        mit_v[0].tobytes() == ohne_v[0].tobytes() and mit_v[1:] == ohne_v[1:],
        "Vereinfachen: mit Kern nicht dasselbe wie ohne",
    )
    print(
        f"Rechnung 28: {beantwortet_v} Linienzüge der Ebene beantwortet ({offen_v} unentschieden "
        f"– Python), {len(raum_v)} im Raum, alle wie Python"
    )
else:
    print("Rechnung 28: der geprüfte Kern kennt sie nicht (oder ist aus) – Python rechnet")

# Rechnung 29/30: Fußpunkt auf den genauen Flächen – jeder „sichere“ Punkt gegen OpenCascade, und
# angestellt.normalen mit Kern dasselbe wie ohne.
if kennt(30):
    from camaddon import angestellt as an_f
    from camaddon import flaechen_nurbs as fn_f
    from camaddon import vierachs_flaechen as vf

    quader_f = Part.makeBox(30, 20, 10)
    koerper_f = quader_f.makeFillet(3.0, quader_f.Edges[:4])
    koerper_f = koerper_f.fuse(Part.makeSphere(6, FreeCAD.Vector(15, 10, 10))).removeSplitter()
    fnetz_f = vf.vernetze(koerper_f, 0.02)
    schluessel_f = kern.flaechen_ablegen(
        fn_f.flaechen(koerper_f),
        fnetz_f.netz.punkte,
        fnetz_f.netz.dreiecke,
        fnetz_f.flaeche,
        0.04,
        fn_f.kanten(koerper_f),
    )
    zufall_f30 = np.random.default_rng(30)
    fragen_f = zufall_f30.uniform((-5, -5, -5), (35, 25, 22), (4000, 3))
    werte_f = kern.fusspunkte(schluessel_f, fragen_f, 4.0)
    if vom_kern(30, "Fußpunkte", werte_f):
        sicher_f = np.flatnonzero(werte_f[:, 0] == kern.FUSS_SICHER)
        pruefe(len(sicher_f) > 500, f"Fußpunkte: nur {len(sicher_f)} von 4000 sicher")
        groesste_f = 0.0
        for i in sicher_f[:1500]:
            d_occ = koerper_f.distToShape(Part.Vertex(FreeCAD.Vector(*fragen_f[i])))[0]
            groesste_f = max(groesste_f, abs(d_occ - werte_f[i, 1]))
        pruefe(
            groesste_f < 1e-9, f"Fußpunkte: Abstand weicht um {groesste_f} mm von OpenCascade ab"
        )
        # Rechnung 31: mit den Kanten des Teils beantwortet der Kern auch Punkte, deren nächster
        # Punkt auf einer Kante liegt. OpenCascade ist dort selbst nur auf rund 1e-7 mm genau.
        kante_f = np.flatnonzero(werte_f[:, 0] == kern.FUSS_KANTE)
        groesste_k = 0.0
        if kennt(31):
            pruefe(len(kante_f) > 20, f"Fußpunkte: nur {len(kante_f)} von 4000 auf einer Kante")
            offen_f = int(np.count_nonzero(werte_f[:, 0] == kern.FUSS_UNENTSCHIEDEN))
            pruefe(
                4 * offen_f < len(sicher_f) + len(kante_f),
                f"Fußpunkte: mit Kanten {offen_f} unentschieden bei {len(sicher_f)} sicheren",
            )
            for i in kante_f[:600]:
                punkt_f = FreeCAD.Vector(*fragen_f[i])
                d_occ = koerper_f.distToShape(Part.Vertex(punkt_f))[0]
                groesste_k = max(groesste_k, abs(d_occ - werte_f[i, 1]))
                fuss_f = FreeCAD.Vector(*werte_f[i, 2:5])
                pruefe(
                    abs(punkt_f.distanceToPoint(fuss_f) - werte_f[i, 1]) < 1e-9,
                    "Fußpunkte: Kantenfuß und Abstand passen nicht zusammen",
                )
                pruefe(
                    koerper_f.distToShape(Part.Vertex(fuss_f))[0] < 1e-6,
                    "Fußpunkte: Kantenfuß liegt nicht auf dem Teil",
                )
            pruefe(
                groesste_k < 1e-6,
                f"Fußpunkte: Abstand an Kanten weicht um {groesste_k} mm von OpenCascade ab",
            )
        else:
            pruefe(len(kante_f) == 0, "Fußpunkte: „Kante“ von einem Kern ohne Rechnung 31")
        for i in np.flatnonzero(werte_f[:, 0] == kern.FUSS_ZU_WEIT)[:300]:
            d_occ = koerper_f.distToShape(Part.Vertex(FreeCAD.Vector(*fragen_f[i])))[0]
            pruefe(d_occ > 4.0, f"Fußpunkte: „zu weit“ bei Abstand {d_occ} (Reichweite 4)")
        spitzen_f = [tuple(p) for p in zufall_f30.uniform((0, 0, 8), (30, 20, 18), (1200, 3))]
        mit_f = an_f.normalen(koerper_f, spitzen_f, 3.0)
        with ohne_kern():
            ohne_f = [an_f._normale(koerper_f, p, 3.0, 0.0, an_f.KONTAKT) for p in spitzen_f]
        pruefe(
            [n is None for n in mit_f] == [n is None for n in ohne_f],
            "Normalen: mit Kern andere Stellen ohne Berührung als ohne",
        )
        abw_f = max(
            (
                float(np.abs(np.subtract(a, b)).max())
                for a, b in zip(mit_f, ohne_f, strict=True)
                if a is not None
            ),
            default=0.0,
        )
        pruefe(abw_f < 1e-9, f"Normalen: mit Kern um {abw_f} anders als ohne")
        print(
            f"Rechnung 30: {len(sicher_f)} von 4000 Fußpunkten sicher, größte Abweichung gegen "
            f"OpenCascade {groesste_f:.1e} mm; {sum(n is not None for n in mit_f)} Normalen wie ohne Kern"
        )
        print(
            f"Rechnung 31: {len(kante_f)} Fußpunkte auf einer Kante, größte Abweichung gegen "
            f"OpenCascade {groesste_k:.1e} mm; "
            f"{int(np.count_nonzero(werte_f[:, 0] == kern.FUSS_UNENTSCHIEDEN))} unentschieden"
            if kennt(31)
            else "Rechnung 31: der geprüfte Kern kennt sie nicht – Kanten bleiben unentschieden"
        )
else:
    print("Rechnung 30: der geprüfte Kern kennt sie nicht (oder ist aus) – OpenCascade rechnet")

# Rechnung 32: kleinster Abstand ganzer Strecken zum Teil – jede sichere Antwort gegen OpenCascade.
if kennt(32):
    from camaddon import simultan_abtrag as sa_f

    zufall_f32 = np.random.default_rng(32)
    anfang_f = zufall_f32.uniform((-5, -5, -5), (35, 25, 22), (1500, 3))
    ende_f = anfang_f + zufall_f32.normal(0.0, 1.5, (1500, 3))
    ende_f[:50] = anfang_f[:50]  # zum Punkt entartet
    # ganz im Teil (der Quader 30 × 20 × 10 unter der Kugel)
    anfang_f[50:150] = zufall_f32.uniform((5, 5, 3), (25, 15, 6), (100, 3))
    ende_f[50:150] = anfang_f[50:150] + zufall_f32.uniform(-1, 1, (100, 3))
    strecken_f = np.hstack((anfang_f, ende_f))
    werte_s = kern.streckenabstaende(schluessel_f, strecken_f)
    if vom_kern(32, "Streckenabstände", werte_s):
        # Am Vollkörper gemessen: Im Teil meldet OpenCascade dort 0 – an einem Verbund, der den
        # Körper nur enthält (wie koerper_f nach dem Vereinigen), dagegen den Abstand zur Haut.
        voll_f = koerper_f.Solids[0]
        occ_s = np.array([sa_f._abstand_occ(voll_f, s[:3], s[3:]) for s in strecken_f])
        zustand_s = werte_s[:, 0]
        sicher_s = zustand_s == kern.STRECKE_SICHER
        innen_s = zustand_s == kern.STRECKE_IM_TEIL
        offen_s = int(np.count_nonzero(zustand_s == kern.STRECKE_UNENTSCHIEDEN))
        pruefe(sicher_s.sum() > 900, f"Strecken: nur {int(sicher_s.sum())} von 1500 sicher")
        groesste_s = float(np.abs(werte_s[sicher_s, 1] - occ_s[sicher_s]).max())
        pruefe(groesste_s < 1e-6, f"Strecken: Abstand weicht um {groesste_s} mm von OpenCascade ab")
        pruefe(
            float(occ_s[innen_s].max(initial=0.0)) < 1e-9,
            "Strecken: „im Teil“, aber OpenCascade misst einen Abstand",
        )
        pruefe(
            innen_s[50:150].sum() > 80,
            f"Strecken: nur {int(innen_s[50:150].sum())} von 100 inneren als „im Teil“ erkannt",
        )
        pruefe(
            not np.any((occ_s < 1e-9) & sicher_s & (werte_s[:, 1] > 1e-6)),
            "Strecken: OpenCascade misst 0 (im Teil oder Schnitt), der Kern einen sicheren Abstand",
        )
        # Gegen die eigenen Punktantworten: Kein sicherer Streckenabstand darf größer sein als der
        # sichere Abstand eines Punkts der Strecke (so fiel am Freiformteil ein Fehler an den
        # Außenkanten auf, 2026-12-12).
        stellen_s = np.linspace(0.0, 1.0, 33)
        orte_s = (
            anfang_f[:, None, :] + stellen_s[None, :, None] * (ende_f - anfang_f)[:, None, :]
        ).reshape(-1, 3)
        punkt_s = kern.fusspunkte(schluessel_f, orte_s)
        genau_s = (punkt_s[:, 0] == kern.FUSS_SICHER) | (punkt_s[:, 0] == kern.FUSS_KANTE)
        kleinste_s = np.where(genau_s, punkt_s[:, 1], np.inf).reshape(-1, 33).min(axis=1)
        zu_gross_s = sicher_s & (werte_s[:, 1] > kleinste_s + 1e-9)
        pruefe(
            not zu_gross_s.any(),
            f"Strecken: {int(zu_gross_s.sum())} sichere Abstände größer als ein Punkt der Strecke",
        )
        print(
            f"Rechnung 32: {int(sicher_s.sum())} von 1500 Strecken sicher, {int(innen_s.sum())} im "
            f"Teil, {offen_s} unentschieden; größte Abweichung gegen OpenCascade {groesste_s:.1e} mm"
        )
else:
    print("Rechnung 32: der geprüfte Kern kennt sie nicht (oder ist aus) – OpenCascade rechnet")


# ---------------------------------------------------------------------------------------------
# Rechnung 33: der Adaptiv-Kern (raeumen_bahn.adaptiv_kern) – FreeCADs area.Adaptive2d, nach Rust
# übertragen. Verglichen wird an einer geschlossenen Tasche (Helix ins Volle) und an einer nach
# einer Seite offenen Fläche mit Insel (von außen hinein): dieselben Gebiete, Stücke und Ecken
# wie FreeCADs Kern; dazu zweimal dieselbe Bahn (FreeCADs Kern streut) und der Rückfall.
def _adaptiv_laenge(gebiete, schneidend):
    summe = 0.0
    for _start, _mitte, stuecke in gebiete:
        for schneidet, _frei, ecken in stuecke:
            if bool(schneidet) == schneidend and len(ecken) > 1:
                summe += float(np.hypot(*np.diff(np.asarray(ecken, dtype=float), axis=0).T).sum())
    return summe


_rechteck = [(0.0, 0.0), (60.0, 0.0), (60.0, 40.0), (0.0, 40.0)]
_insel = [(25.0, 15.0), (25.0, 25.0), (35.0, 25.0), (35.0, 15.0)]
_weit = [(-20.0, -20.0), (80.0, -20.0), (80.0, 60.0), (-20.0, 60.0)]
_faelle_33 = (
    ("Tasche", [_rechteck], [_rechteck], 0.1),
    ("offen mit Insel", [_rechteck], [_weit, _insel], 0.05),
)
_gerechnet_33 = 0
for _name, _material, _grenzen, _genau in _faelle_33:
    _einst = {
        "durchmesser": 12.0,
        "genau": _genau,
        "schritt": rbh.ADAPTIV_SCHRITT * 1.5 / 12.0,
        "helix": 2.0 * rbh.ADAPTIV_HELIX * 6.0,
        "spiegeln": False,
    }
    _rust = rbh._adaptiv_im_rechenkern(_material, _grenzen, _einst)
    if _rust is None:
        continue
    _gerechnet_33 += 1
    _nochmal = rbh._adaptiv_im_rechenkern(_material, _grenzen, _einst)
    pruefe(
        len(_rust) == len(_nochmal)
        and all(
            a[0] == b[0]
            and a[1] == b[1]
            and len(a[2]) == len(b[2])
            and all(np.array_equal(x[2], y[2]) for x, y in zip(a[2], b[2], strict=True))
            for a, b in zip(_rust, _nochmal, strict=True)
        ),
        f"Rechnung 33 {_name}: zweimal gerechnet, zwei Bahnen",
    )
    try:
        _cpp = rbh._adaptiv_in_freecad(_material, _grenzen, _einst)
    except rbh._KeinAdaptiv:
        _cpp = None
    if _cpp is None:
        print(f"Rechnung 33 {_name}: FreeCADs Kern rechnet hier nicht – kein Vergleich")
        continue
    _schnitt_r, _schnitt_c = _adaptiv_laenge(_rust, True), _adaptiv_laenge(_cpp, True)
    pruefe(_schnitt_r > 100.0, f"Rechnung 33 {_name}: Schnittweg nur {_schnitt_r:.1f} mm")
    pruefe(len(_rust) == len(_cpp), f"Rechnung 33 {_name}: {len(_rust)} Gebiete statt {len(_cpp)}")
    pruefe(
        abs(_schnitt_r - _schnitt_c) <= 0.02 * _schnitt_c,
        f"Rechnung 33 {_name}: Schnittweg {_schnitt_r:.1f} mm, FreeCAD {_schnitt_c:.1f} mm",
    )
    _gleich = len(_rust) == len(_cpp) and all(
        len(a[2]) == len(b[2])
        and all(
            x[0] == y[0]
            and x[1] == y[1]
            and x[2].shape == y[2].shape
            and np.allclose(x[2], y[2], atol=1e-6)
            for x, y in zip(a[2], b[2], strict=True)
        )
        for a, b in zip(_rust, _cpp, strict=True)
    )
    print(
        f"Rechnung 33 {_name}: Schnittweg {_schnitt_r:.1f} mm (FreeCAD {_schnitt_c:.1f}), "
        f"{sum(len(g[2]) for g in _rust)} Stücke – "
        + (
            "Ecke für Ecke wie FreeCADs Kern"
            if _gleich
            else "nicht Ecke für Ecke gleich (FreeCADs Kern streut)"
        )
    )
if _gerechnet_33:
    _vorher_33 = os.environ.get("CAMADDON_ADAPTIV")
    os.environ["CAMADDON_ADAPTIV"] = "freecad"
    try:
        pruefe(
            rbh._adaptiv_im_rechenkern([_rechteck], [_rechteck], _einst) is None,
            "Rechnung 33: CAMADDON_ADAPTIV=freecad fragt trotzdem den Kern",
        )
    finally:
        if _vorher_33 is None:
            del os.environ["CAMADDON_ADAPTIV"]
        else:
            os.environ["CAMADDON_ADAPTIV"] = _vorher_33
    pruefe(
        kern.adaptiv([_rechteck], [_rechteck], float("nan"), 0.1, 0.1, 9.6) is None,
        "Rechnung 33: NaN als Durchmesser nicht abgelehnt",
    )
else:
    print("Rechnung 33: der geprüfte Kern kennt sie nicht (oder ist aus) – FreeCADs Kern rechnet")

# --- Rechnung 34: den Stempel der Stirn ins Feld „schon gefahren“ setzen (_Feld.merke) ---------
# Nur Wahrheitswerte: Der Kern setzt Zelle für Zelle dasselbe wie die Schleife in Python.
if kern.bereit():
    zufall_m = np.random.default_rng(34)
    kennt_34 = kennt(34)
    ab_m, je_m = rbh.KERN_AB_MERKSTELLEN, rbh.KERN_MERKE_ZELLEN_JE_STELLE
    faelle_m = []  # [Name, Feld, frei davor, x, y, frei nach merke() mit Kern, ging es im Kern?]
    for r_m, schritt_m, breite_m, tiefe_m in (
        (6.0, 0.5, 60.0, 40.0),
        (3.0, 0.25, 30.0, 22.0),
        (10.0, 0.7, 25.0, 90.0),
        (8.0, 0.5, 6.0, 5.0),  # der Stempel ist größer als das Feld
        (0.4, 0.5, 20.0, 20.0),  # der Stempel ist eine Zelle
    ):
        feld_m = feld_26(zufall_m, r_m, schritt_m, breite_m, tiefe_m)
        winkel_m = np.linspace(0.0, 2.0 * np.pi, 400)
        stellen_je_m = {
            "Zufall": (
                zufall_m.uniform(-9, breite_m + 9, 300),
                zufall_m.uniform(-9, tiefe_m + 9, 300),
            ),
            "Ring": (
                breite_m / 2 + 0.3 * breite_m * np.cos(winkel_m),
                tiefe_m / 2 + 0.3 * tiefe_m * np.sin(winkel_m),
            ),
            "Ecken": (
                np.array([-50.0, breite_m + 50.0, -50.0, breite_m + 50.0] * 10),
                np.array([-50.0, -50.0, tiefe_m + 50.0, tiefe_m + 50.0] * 10),
            ),
            "dieselbe Stelle": (np.full(64, 5.0137), np.full(64, 4.0071)),
            "wenige Stellen": (np.array([1.0, breite_m - 1.0]), np.array([1.0, tiefe_m - 1.0])),
        }
        for name_m, (x_m, y_m) in stellen_je_m.items():
            titel_m = f"Merken R {r_m} Raster {schritt_m} {name_m}"
            faelle_m.append([titel_m, feld_m, feld_m.frei.copy(), x_m, y_m])
    for fall_m in faelle_m:
        _name_m, feld_m, davor_m, x_m, y_m = fall_m
        # Erst direkt (auch wenige und weit verstreute Stellen), dann merke() mit seinen Schwellen.
        feld_m.frei = davor_m.copy()
        rbh.KERN_MERKE_ZELLEN_JE_STELLE = 10**12
        try:
            ging_m = feld_m._merke_im_kern(*feld_m.zellen(x_m, y_m))
        finally:
            rbh.KERN_MERKE_ZELLEN_JE_STELLE = je_m
        direkt_m = feld_m.frei
        feld_m.frei = davor_m.copy()
        feld_m.merke(x_m, y_m)
        fall_m.extend([feld_m.frei, ging_m, direkt_m])
    zellen_m = 0
    with ohne_kern():
        pruefe(
            not faelle_m[0][1]._merke_im_kern(*faelle_m[0][1].zellen(*faelle_m[0][3:5])),
            "Merken: _merke_im_kern rechnet trotz CAMADDON_KERN=aus",
        )
        for name_m, feld_m, davor_m, x_m, y_m, mit_m, ging_m, direkt_m in faelle_m:
            feld_m.frei = davor_m.copy()
            feld_m.merke(x_m, y_m)
            ohne_m = feld_m.frei
            pruefe(ohne_m.dtype == mit_m.dtype == bool, f"{name_m}: frei ist kein Bool-Feld mehr")
            pruefe(np.array_equal(mit_m, ohne_m), f"{name_m}: merke() mit Kern setzt andere Zellen")
            pruefe(
                ging_m == kennt_34,
                f"{name_m}: der Kern {'kennt' if kennt_34 else 'kennt nicht'} Rechnung 34,"
                f" _merke_im_kern gibt aber {ging_m}",
            )
            if ging_m:
                pruefe(np.array_equal(direkt_m, ohne_m), f"{name_m}: der Kern setzt andere Zellen")
                zellen_m += int(ohne_m.sum() - davor_m.sum())
            # (An den kleinen Feldern mit großem Stempel ist nach feld_26 schon alles gefahren.)
            gross_m = name_m.startswith(("Merken R 6", "Merken R 3"))
            if gross_m and name_m.endswith(("Zufall", "Ring")):
                pruefe(int(ohne_m.sum()) > int(davor_m.sum()), f"{name_m}: die Probe setzt nichts")
    pruefe(ab_m == rbh.KERN_AB_MERKSTELLEN, "Merken: Schwelle verstellt")
    if kennt_34:
        pruefe(zellen_m > 5000, f"Merken: nur {zellen_m} neu gesetzte Zellen verglichen")
        maske_m = np.zeros((5, 5), bool)
        gesetzt_m = kern.stempel_setzen(
            maske_m, np.ones((3, 3), bool), np.array([1]), np.array([4])
        )
        pruefe(
            gesetzt_m is not None
            and gesetzt_m.dtype == bool
            and int(gesetzt_m.sum()) == 6
            and bool(gesetzt_m[0:3, 3:5].all()),
            f"Merken: Stempel am Rand setzt {gesetzt_m}",
        )
        pruefe(not maske_m.any(), "Merken: stempel_setzen ändert die übergebene Maske")
        kaputt_m = {
            "Stempel mit gerader Seite": kern.stempel_setzen(
                np.ones((5, 5), bool), np.ones((4, 4), bool), np.array([1]), np.array([1])
            ),
            "Stelle keine Zahl": kern.stempel_setzen(
                np.ones((5, 5), bool), np.ones((3, 3), bool), np.array([np.nan]), np.array([1])
            ),
        }
        for name_m, wert_m in kaputt_m.items():
            pruefe(wert_m is None, f"Merken, {name_m}: müsste eine Fehlermeldung geben")
        fern_m = kern.stempel_setzen(
            np.zeros((5, 5), bool), np.ones((3, 3), bool), np.array([1e15, 2]), np.array([1, -7])
        )
        pruefe(fern_m is not None and not fern_m.any(), f"Merken: weit außerhalb setzt {fern_m}")
    else:
        print("Rechnung 34: der geprüfte Kern kennt sie nicht – merke() läuft in Python")
    # Leere Eingaben: keine Ausnahme (bis 2026-12-19 „memoryview: cannot cast view with zeros in
    # shape or strides“), sondern die Maske, wie sie kam – None nur, wenn der Kern die Rechnung
    # nicht kennt, und bei einem Stempel ohne Zellen.
    keine_m = np.zeros(0, dtype=int)
    eine_m = np.array([1])
    maske_l = zufall_m.random((6, 7)) < 0.4
    voll_m = np.ones((3, 3), bool)
    try:
        leer_m = {
            "keine Stellen": (kern.stempel_setzen(maske_l, voll_m, keine_m, keine_m), maske_l),
            "Maske 0 × 4": (
                kern.stempel_setzen(np.zeros((0, 4), bool), voll_m, eine_m, eine_m),
                np.zeros((0, 4), bool),
            ),
            "Maske 3 × 0, keine Stellen": (
                kern.stempel_setzen(np.zeros((3, 0), bool), voll_m, keine_m, keine_m),
                np.zeros((3, 0), bool),
            ),
        }
        ohne_stempel_m = kern.stempel_setzen(maske_l, np.zeros((0, 0), bool), eine_m, eine_m)
    except TypeError as ausnahme_m:
        pruefe(False, f"Merken, leere Eingabe: {ausnahme_m}")
    else:
        for name_m, (wert_m, soll_m) in leer_m.items():
            if vom_kern(34, f"Merken, {name_m}", wert_m):
                pruefe(
                    wert_m.dtype == bool
                    and wert_m.shape == soll_m.shape
                    and np.array_equal(wert_m, soll_m)
                    and not np.shares_memory(wert_m, soll_m),
                    f"Merken, {name_m}: gibt {wert_m}",
                )
        pruefe(ohne_stempel_m is None, "Merken, Stempel 0 × 0: müsste None geben")
    # Antwortet der Kern mit einem Fehler (hier: ein Stempel mit gerader Seite), bleibt `frei`,
    # wie es war, und merke() rechnet in Python.
    feld_e, davor_e, x_e, y_e = faelle_m[0][1:5]
    feld_e.frei = davor_e.copy()
    stempel_e = feld_e._stempel
    feld_e._stempel = np.ones((stempel_e.shape[0] + 1,) * 2, bool)
    rbh.KERN_MERKE_ZELLEN_JE_STELLE = 10**12
    try:
        with gezaehlt("stempel_setzen") as rufe_e:
            ging_e = feld_e._merke_im_kern(*feld_e.zellen(x_e, y_e))
    finally:
        rbh.KERN_MERKE_ZELLEN_JE_STELLE = je_m
        feld_e._stempel = stempel_e
    pruefe(len(rufe_e) == 1, f"Merken, Fehler vom Kern: {len(rufe_e)} Fragen statt einer")
    pruefe(
        not ging_e and np.array_equal(feld_e.frei, davor_e),
        "Merken: nach einem Fehler vom Kern ist `frei` verändert oder die Antwort gilt als gut",
    )
    if kennt_34:
        # Ein Stempel mit Loch (Ring mit Insel): Unter dem Loch bleibt die Maske, wie sie war.
        loch_m = np.ones((5, 5), bool)
        loch_m[1:4, 1:4] = False
        loch_m[2, 2] = True
        maske_m = zufall_m.random((12, 14)) < 0.2
        i_m, j_m = np.array([0, 5, 6, 11, 3, 8]), np.array([0, 6, 7, 13, 20, 2])
        soll_m = maske_m.copy()
        for ci_m, cj_m in zip(i_m, j_m, strict=True):
            i0_m, j0_m = ci_m - 2, cj_m - 2
            a0_m, a1_m = max(i0_m, 0), min(i0_m + 5, 12)
            b0_m, b1_m = max(j0_m, 0), min(j0_m + 5, 14)
            if a0_m < a1_m and b0_m < b1_m:
                soll_m[a0_m:a1_m, b0_m:b1_m] |= loch_m[
                    a0_m - i0_m : a1_m - i0_m, b0_m - j0_m : b1_m - j0_m
                ]
        ist_m = kern.stempel_setzen(maske_m, loch_m, i_m, j_m)
        pruefe(
            ist_m is not None and np.array_equal(ist_m, soll_m),
            "Merken: Stempel mit Loch setzt andere Zellen als die Schleife",
        )
        allein_m = kern.stempel_setzen(np.zeros((9, 9), bool), loch_m, np.array([4]), np.array([4]))
        pruefe(
            allein_m is not None
            and int(allein_m.sum()) == 17
            and bool(allein_m[4, 4])
            and not allein_m[3:6, 3:6].sum() > 1,
            f"Merken: Stempel mit Loch allein setzt {allein_m}",
        )

# --- Rechnung 35: der Prüfstand fährt und misst alle Sätze in einer Frage (pruefstand.messen) ---
# Dieselben Teilschritte und Zellen wie Quader.fahre_stuecke. Schaftfräser: die Höhen Bit für
# Bit gleich, die Summen bis auf ihre Rundung (der Kern addiert der Reihe nach, numpy paarweise –
# relativ 1e-13; verlangt 1e-9). Geformte Fräser: Python liest die Stirn aus einer Tabelle
# (restmaterial._hoehe), der Kern rechnet sie genau – derselbe Unterschied wie bei Rechnung 2 oben
# (Kugel und Torus 1e-4 mm, am Knick der Fase 5e-4 mm; verlangt 1e-3 mm).
from camaddon import pruefstand as pst


def bahn_35(zufall_p, hoch_p):
    """Eine Bahn mit allem, was messen() unterscheidet: Eilgang, Eintauchen, Rampe, Bögen (beide
    Richtungen, einer als Wendel hinab), Schnellvorschub, Sätze in der Luft und neben dem Teil."""
    P = bn.Punkt
    punkte_p = [P(True, 5.0, 5.0, hoch_p + 5.0), P(False, 5.0, 5.0, hoch_p - 2.0, eintauchen=True)]
    z_p = hoch_p - 2.0
    for k_p in range(6):
        y_p = 5.0 + 4.0 * k_p
        punkte_p.append(P(False, 45.0, y_p, z_p))
        punkte_p.append(P(False, 45.0, y_p + 4.0, z_p, bogen=(45.0, y_p + 2.0, False)))
        punkte_p.append(P(False, 5.0, y_p + 4.0, z_p))
        punkte_p.append(P(False, 5.0, y_p + 8.0, z_p, bogen=(5.0, y_p + 6.0, True)))
    punkte_p.append(P(False, 25.0, 20.0, z_p - 1.5))  # Rampe hinab
    punkte_p.append(P(False, 35.0, 20.0, z_p - 3.0, bogen=(30.0, 20.0, False)))  # Wendel hinab
    punkte_p.append(P(False, 25.0, 20.0, z_p - 3.0, bogen=(30.0, 20.0, False)))
    punkte_p.append(P(False, 60.0, 20.0, z_p - 3.0))  # über den Rand des Rohteils hinaus
    punkte_p.append(P(False, 60.0, 5.0, z_p - 3.0, anteil=3.0))  # schnell durchs Freie
    punkte_p.append(P(False, 20.0, 5.0, z_p - 3.0, anteil=3.0))  # schnell ins Material
    punkte_p.append(P(True, 20.0, 5.0, hoch_p + 5.0))
    punkte_p.append(P(True, 30.0, 30.0, hoch_p + 5.0))
    punkte_p.append(P(True, 30.0, 30.0, hoch_p - 4.0))  # Eilgang ins Material
    for _ in range(40):
        punkte_p.append(
            P(
                False,
                float(zufall_p.uniform(-4, 54)),
                float(zufall_p.uniform(-4, 44)),
                float(zufall_p.uniform(hoch_p - 6.0, hoch_p + 1.0)),
            )
        )
    return punkte_p


if kern.bereit():
    kennt_35 = kennt(35)
    zufall_p = np.random.default_rng(35)
    teil_p = Part.makeBox(50.0, 40.0, 10.0)
    davor_p = [
        pst.Bahnlauf([bn.Punkt(True, -8.0, 2.0, 19.0), bn.Punkt(False, 58.0, 2.0, 19.0)], 800.0)
    ]
    laeufe_p = [
        pst.Bahnlauf(bahn_35(zufall_p, 20.0), 1200.0, 300.0),
        pst.Bahnlauf([], 1200.0),
        pst.Bahnlauf(bahn_35(zufall_p, 17.0), 900.0),
    ]
    faelle_p = {
        "Schaft als Radius 4": (4.0, 0.5, True),
        "Schaft Ø 10": (ff.scheibe(5.0), 0.5, True),
        "Schaft Ø 6 Raster 0,25": (ff.scheibe(3.0), 0.25, True),
        "Kugel Ø 6": (ff.kugel(3.0), 0.5, False),
        "Torus Ø 10 R 1": (ff.torus(5.0, 1.0), 0.5, False),
        "Fase 90° Ø 8": (ff.kegel(0.5, 4.0, 3.5), 0.5, False),
    }
    gemessen_p = {}
    for name_p, (form_p, raster_p, _eben_p) in faelle_p.items():
        hoehen_p = []
        k_p = pst.messen(
            laeufe_p, teil_p, (0.0, 50.0, 0.0, 40.0), 20.0, form_p, 2.0, 3.0,
            ebenen_z=(10.0,), unten=0.0, vorher=davor_p, raster=raster_p,
            start=hoehen_p.append,
        )  # fmt: skip
        # Die Gruppen einzeln: der Kern direkt, gegen _gruppe_fahren weiter unten.
        q_p = rm.Quader(0.0, 50.0, 0.0, 40.0, 0.0, 20.0, raster_p)
        gefahren_p = pst._im_kern_gefahren(q_p, laeufe_p, form_p)
        pruefe(
            (gefahren_p is not None) == kennt_35,
            f"Prüfstand {name_p}: der Kern {'kennt' if kennt_35 else 'kennt nicht'} Rechnung 35,"
            f" _im_kern_gefahren gibt aber {'nichts' if gefahren_p is None else 'etwas'}",
        )
        gruppen_p = None if gefahren_p is None else (list(gefahren_p[0]), list(gefahren_p[1]))
        gemessen_p[name_p] = (k_p, hoehen_p[0].h.copy(), gruppen_p, q_p.h.copy())
    with ohne_kern():
        pruefe(
            pst._im_kern_gefahren(rm.Quader(0, 50, 0, 40, 0, 20), laeufe_p, 4.0) is None,
            "Prüfstand: _im_kern_gefahren rechnet trotz CAMADDON_KERN=aus",
        )
        for name_p, (form_p, raster_p, eben_p) in faelle_p.items():
            mit_p, mit_h_p, gruppen_p, mit_q_p = gemessen_p[name_p]
            hoehen_p = []
            ohne_p = pst.messen(
                laeufe_p, teil_p, (0.0, 50.0, 0.0, 40.0), 20.0, form_p, 2.0, 3.0,
                ebenen_z=(10.0,), unten=0.0, vorher=davor_p, raster=raster_p,
                start=hoehen_p.append,
            )  # fmt: skip
            ohne_h_p = hoehen_p[0].h
            ab_h_p = float(np.abs(mit_h_p - ohne_h_p).max())
            if eben_p:
                pruefe(
                    np.array_equal(mit_h_p, ohne_h_p),
                    f"Prüfstand {name_p}: Höhen danach anders ({ab_h_p:.2e} mm)",
                )
            else:
                pruefe(ab_h_p <= 1e-3, f"Prüfstand {name_p}: Höhen weichen {ab_h_p:.2e} mm ab")
            pruefe(ohne_p.volumen > 1000.0, f"Prüfstand {name_p}: kaum Abtrag ({ohne_p.volumen})")
            pruefe(
                ohne_p.eilgang_abtrag > 1.0 and ohne_p.schnell_abtrag > 1.0 and ohne_p.rampen > 0,
                f"Prüfstand {name_p}: die Probe trifft nicht alles ({ohne_p})",
            )
            for groesse_p, wert_p in vars(ohne_p).items():
                kern_p = getattr(mit_p, groesse_p)
                if isinstance(wert_p, int):
                    pruefe(
                        kern_p == wert_p,
                        f"Prüfstand {name_p}: {groesse_p} {kern_p} statt {wert_p}",
                    )
                    continue
                # Wege und Zeit hängen nicht am Abtrag: immer gleich.
                if groesse_p in ("zeit", "vorschubweg", "eilgangweg"):
                    grenze_p = 0.0
                elif eben_p:
                    grenze_p = 1e-9 * max(1.0, abs(wert_p))
                elif groesse_p in ("rest", "einschnitt"):
                    grenze_p = 1e-3  # mm, wie die Höhen
                else:
                    grenze_p = 2e-3 * max(1.0, abs(wert_p))  # wie die Last (Rechnung 8) oben
                pruefe(
                    abs(kern_p - wert_p) <= grenze_p,
                    f"Prüfstand {name_p}: {groesse_p} {kern_p!r} statt {wert_p!r}",
                )
            if gruppen_p is None:
                continue
            # Gruppe für Gruppe: Summe der gesenkten Höhen und Tiefe des Schnitts.
            saetze_p, werte_p = gruppen_p
            q_p = rm.Quader(0.0, 50.0, 0.0, 40.0, 0.0, 20.0, raster_p)
            radius_p = float(getattr(form_p, "radius", form_p))
            einzeln_p = [
                pst._gruppe_fahren(q_p, gruppe_p, radius_p, form_p)
                for _zaehlt_p, satz_p in saetze_p
                for gruppe_p in satz_p
            ]
            pruefe(
                len(einzeln_p) == len(werte_p) > 400,
                f"Prüfstand {name_p}: {len(werte_p)} Gruppen vom Kern, {len(einzeln_p)} in Python",
            )
            if len(einzeln_p) != len(werte_p):
                continue
            unterschied_p = np.abs(np.asarray(werte_p) - np.asarray(einzeln_p))
            gross_p = np.maximum(1.0, np.abs(np.asarray(einzeln_p)))
            if eben_p:
                pruefe(
                    np.array_equal(mit_q_p, q_p.h), f"Prüfstand {name_p}: Feld der Gruppen anders"
                )
                pruefe(
                    float((unterschied_p[:, 0] / gross_p[:, 0]).max()) <= 1e-9,
                    f"Prüfstand {name_p}: Summe einer Gruppe weicht"
                    f" {float(unterschied_p[:, 0].max()):.2e} ab",
                )
                pruefe(
                    float(unterschied_p[:, 1].max()) == 0.0,
                    f"Prüfstand {name_p}: Tiefe einer Gruppe weicht"
                    f" {float(unterschied_p[:, 1].max()):.2e} mm ab",
                )
            else:
                pruefe(
                    float(np.abs(mit_q_p - q_p.h).max()) <= 1e-3,
                    f"Prüfstand {name_p}: Feld der Gruppen weicht ab",
                )
    if kennt_35:
        q_p = rm.Quader(0.0, 20.0, 0.0, 20.0, 0.0, 10.0)
        von_p = [(0.0, 10.0, 8.0), (20.0, 10.0, 8.0)]
        nach_p = [(20.0, 10.0, 8.0), (20.0, 15.0, 8.0)]
        gut_p = kern.abtragen_gruppen(
            q_p.x, q_p.y, 0.5, q_p.h, von_p, nach_p, [True, True], 3.0, 0.5, 1e-6
        )
        pruefe(
            gut_p is not None
            and gut_p[1].shape == (2, 3)
            and float(gut_p[1][0, 1]) == 10.0
            and float(gut_p[1][0, 2]) == 8.0
            and float(q_p.h.min()) == 10.0,
            f"Prüfstand: einfache Nut im Kern {None if gut_p is None else gut_p[1]}",
        )
        kaputt_p = {
            "zu wenige Gruppenanfänge": kern.abtragen_gruppen(
                q_p.x, q_p.y, 0.5, q_p.h, von_p, nach_p, [True], 3.0, 0.5, 1e-6
            ),
            "negative Schwelle": kern.abtragen_gruppen(
                q_p.x, q_p.y, 0.5, q_p.h, von_p, nach_p, [True, True], 3.0, 0.5, -1.0
            ),
            "Stück nicht endlich": kern.abtragen_gruppen(
                q_p.x, q_p.y, 0.5, q_p.h, [(0.0, np.inf, 8.0)], [(1.0, 1.0, 8.0)], [True], 3.0,
                0.5, 1e-6,
            ),  # fmt: skip
            "Weg viel zu lang": kern.abtragen_gruppen(
                q_p.x, q_p.y, 0.5, q_p.h, [(0.0, 0.0, 8.0)], [(1e300, 1.0, 8.0)], [True], 3.0,
                0.5, 1e-6,
            ),  # fmt: skip
        }
        for name_p, wert_p in kaputt_p.items():
            pruefe(wert_p is None, f"Prüfstand, {name_p}: müsste None geben")
    else:
        print("Rechnung 35: der geprüfte Kern kennt sie nicht – der Prüfstand misst in Python")

    def gerade_35(anzahl_g):
        """Eine Bahn aus genau `anzahl_g` geraden Stücken: Eintauchen, dann im Zickzack."""
        punkte_g = [
            bn.Punkt(True, 2.0, 2.0, 25.0),
            bn.Punkt(False, 2.0, 2.0, 18.0, eintauchen=True),
        ]
        for k_g in range(anzahl_g - 1):
            punkte_g.append(bn.Punkt(False, 2.0 + 46.0 * ((k_g + 1) % 2), 2.0 + 0.9 * k_g, 18.0))
        return punkte_g

    def kennzahlen_gleich(name_g, mit_g, ohne_g, geformt_g=False):
        """Die Kennzahlen mit Kern gegen die ohne: Schaft bis auf die Rundung der Summen, geformte
        Fräser in den Grenzen von oben (Tabelle der Stirn gegen die genaue Rechnung)."""
        for groesse_g, wert_g in vars(ohne_g).items():
            kern_g = getattr(mit_g, groesse_g)
            if isinstance(wert_g, int) or groesse_g in ("zeit", "vorschubweg", "eilgangweg"):
                grenze_g = 0.0
            elif not geformt_g:
                grenze_g = 1e-9 * max(1.0, abs(wert_g))
            elif groesse_g in ("rest", "einschnitt"):
                grenze_g = 1e-3
            else:
                grenze_g = 2e-3 * max(1.0, abs(wert_g))
            pruefe(
                abs(kern_g - wert_g) <= grenze_g,
                f"Prüfstand {name_g}: {groesse_g} {kern_g!r} statt {wert_g!r}",
            )

    def messen_35(laeufe_g, form_g, **mehr_g):
        return pst.messen(
            laeufe_g, teil_p, (0.0, 50.0, 0.0, 40.0), 20.0, form_g, 2.0, 3.0,
            ebenen_z=(10.0,), unten=0.0, **mehr_g,
        )  # fmt: skip

    # Leere Eingaben: None (Python rechnet) statt einer Ausnahme beim Verschicken.
    q_l = rm.Quader(0.0, 20.0, 0.0, 20.0, 0.0, 10.0)
    try:
        leer_p = {
            "keine Stücke": kern.abtragen_gruppen(
                q_l.x, q_l.y, 0.5, q_l.h, [], [], [], 3.0, 0.5, 1e-6
            ),
            "leeres Feld": kern.abtragen_gruppen(
                np.zeros(0), q_l.y, 0.5, np.zeros((0, len(q_l.y))), [(0.0, 0.0, 8.0)],
                [(1.0, 0.0, 8.0)], [True], 3.0, 0.5, 1e-6,
            ),  # fmt: skip
        }
    except TypeError as ausnahme_p:
        pruefe(False, f"Prüfstand, leere Eingabe: {ausnahme_p}")
    else:
        for name_p, wert_p in leer_p.items():
            pruefe(wert_p is None, f"Prüfstand, {name_p}: müsste None geben")
    pruefe(kern.kennt_abtrag_gruppen() == kennt_35, "kennt_abtrag_gruppen() stimmt nicht")

    # Genau an der Schwelle: 31 Stücke misst Python, 32 der Kern – mit denselben Kennzahlen. Die
    # Läufe kommen als Generator: messen() durchläuft sie zweimal und muss sie vorher fassen.
    pruefe(pst.KERN_AB_STUECKE == 32, "Prüfstand: Schwelle verstellt – stimmt die Messung noch?")
    schwelle_p = {}
    for anzahl_p in (pst.KERN_AB_STUECKE - 1, pst.KERN_AB_STUECKE):
        with gezaehlt("abtragen_gruppen") as rufe_p:
            schwelle_p[anzahl_p] = messen_35(
                (lauf_p for lauf_p in [pst.Bahnlauf(gerade_35(anzahl_p), 1000.0)]), 4.0
            )
        soll_p = int(kennt_35 and anzahl_p >= pst.KERN_AB_STUECKE)
        pruefe(
            len(rufe_p) == soll_p,
            f"Prüfstand, {anzahl_p} Stücke: {len(rufe_p)} Fragen an Rechnung 35 statt {soll_p}",
        )

    # Bahnen davor mit mehreren Sätzen (Bogen, zweiter Lauf, Eintauchen) und geformtem Fräser:
    # messen() fährt sie in einem Zug – dasselbe wie Satz für Satz (das Minimum je Zelle).
    kugel_v = ff.kugel(3.0)
    davor_v = [
        pst.Bahnlauf(
            [
                bn.Punkt(True, -8.0, 2.0, 19.0),
                bn.Punkt(False, 58.0, 2.0, 19.0),
                bn.Punkt(False, 58.0, 6.0, 19.0, bogen=(58.0, 4.0, False)),
                bn.Punkt(False, -8.0, 6.0, 18.5),
            ],
            800.0,
        ),
        pst.Bahnlauf(
            [
                bn.Punkt(True, 10.0, 36.0, 25.0),
                bn.Punkt(False, 10.0, 36.0, 18.0, eintauchen=True),
                bn.Punkt(False, 58.0, 38.0, 18.5),
            ],
            800.0,
        ),
    ]
    lauf_v = [pst.Bahnlauf(bahn_35(np.random.default_rng(351), 20.0), 1200.0, 300.0)]

    def davor_einzeln(q_g):
        for lauf_g in davor_v:
            for von_g, nach_g in zip(lauf_g.punkte, lauf_g.punkte[1:], strict=False):
                for stueck_g in pst._stuecke(von_g, nach_g):
                    q_g.fahre_stuecke([stueck_g[0]], [stueck_g[1]], kugel_v)

    mit_v = messen_35(lauf_v, kugel_v, vorher=davor_v)
    with ohne_kern():
        for anzahl_p, mit_p in schwelle_p.items():
            ohne_p = messen_35([pst.Bahnlauf(gerade_35(anzahl_p), 1000.0)], 4.0)
            pruefe(
                ohne_p.volumen > 500.0,
                f"Prüfstand, {anzahl_p} Stücke: die Probe trägt kaum ab ({ohne_p})",
            )
            kennzahlen_gleich(f"{anzahl_p} Stücke", mit_p, ohne_p)
        ohne_v = messen_35(lauf_v, kugel_v, vorher=davor_v)
        einzeln_v = messen_35(lauf_v, kugel_v, start=davor_einzeln)
        nichts_v = messen_35(lauf_v, kugel_v)
    pruefe(
        ohne_v.volumen < nichts_v.volumen - 1.0,
        f"Prüfstand, Bahnen davor: sie nehmen nichts weg ({ohne_v.volumen}, {nichts_v.volumen})",
    )
    kennzahlen_gleich("Bahnen davor in einem Zug gegen Satz für Satz", ohne_v, einzeln_v)
    kennzahlen_gleich("Bahnen davor, Kugel Ø 6", mit_v, ohne_v, geformt_g=True)

    # Antwortet der Kern mit einem Fehler (ein Stück viel zu lang), bleibt der Quader, wie er war.
    q_e = rm.Quader(0.0, 50.0, 0.0, 40.0, 0.0, 20.0)
    q_e.h[::3, ::2] = 17.5
    davor_e = q_e.h.copy()
    punkte_e = [*gerade_35(40), bn.Punkt(False, 1e300, 5.0, 18.0)]
    with gezaehlt("abtragen_gruppen") as rufe_p:
        gefahren_e = pst._im_kern_gefahren(q_e, [pst.Bahnlauf(punkte_e, 1000.0)], 4.0)
    pruefe(
        len(rufe_p) == int(kennt_35),
        f"Prüfstand, Fehler vom Kern: {len(rufe_p)} Fragen an Rechnung 35",
    )
    pruefe(
        gefahren_e is None and np.array_equal(q_e.h, davor_e),
        "Prüfstand: nach einem Fehler vom Kern ist der Quader verändert oder die Antwort gilt",
    )

# Rechnung 36–38: rund um die Stange (kernel/src/bar_rest.rs, cross_chain.rs) – an erfundenen Bahnen
# gegen Python. Ein älterer Kern kennt sie nicht: Dann geben die Brücken None, und das Addon rechnet
# in Python weiter.
from collections import namedtuple

from camaddon import vierachs_bahn as vba
from camaddon import vierachs_schlichten as vsl

Weg36 = namedtuple("Weg36", "eilgang a r phi q")
zufall_36 = np.random.default_rng(36)


def bahn_36(z, radius, a_bis):
    """Ein paar Stücke Bahn mit Eilgang dazwischen: rundum, längs, schräg; auch neben dem Raster,
    mit der Spitze jenseits der Achse (r < 0) und versetzter Werkzeugachse (q)."""
    punkte, phi = [], z.uniform(-500.0, 500.0)
    for _ in range(int(z.integers(1, 5))):
        n = int(z.integers(1, 50))
        t = np.linspace(0.0, 1.0, n)
        a, r, q = z.uniform(-15, a_bis + 15, 2), z.uniform(-3, radius, 2), z.uniform(-9, 9, 2)
        if z.random() < 0.4:
            q[:] = 0.0
        winkel = phi + float(z.choice([0.0, 5.0, 31.7])) * np.arange(n)
        phi = float(winkel[-1])
        reihen = zip(
            a[0] + t * (a[1] - a[0]), r[0] + t * (r[1] - r[0]), winkel, q[0] + t * (q[1] - q[0]),
            strict=True,
        )  # fmt: skip
        for k, werte in enumerate(reihen):
            punkte.append(Weg36(k == 0 and z.random() < 0.8, *(float(w) for w in werte)))
    return types.SimpleNamespace(punkte=punkte)


def kette_36(z):
    """Eine erfundene Spirale mit Querachse: Bögen, Ebenen (ψ steht), Rauschen."""
    n = int(z.integers(2, 1500))
    psi = np.cumsum(z.choice([0.0, 0.5, 1.0, 3.0], n)) * float(z.choice([-1.0, 1.0]))
    x = 20.0 + np.cumsum(z.normal(0.0, float(z.choice([0.0, 0.002, 0.02])), n))
    q = np.cumsum(float(z.choice([0.0, 0.05])) * z.choice([1.0, 1.0, -1.0], n))
    if z.random() < 0.4:
        psi = 60.0 * (np.arange(n) // 200)
        q, x = np.tile(np.linspace(-15.0, 15.0, 200), n // 200 + 1)[:n], np.full(n, 20.0)
    normale = None if z.random() < 0.5 else psi + z.normal(0.0, 3.0, n)
    fest = z.integers(0, n, int(z.integers(0, 12))).tolist()
    return {
        "x": x, "q": q, "psi": psi, "radius": float(z.choice([0.0, 3.0])), "toleranz": 0.002,
        "hoechstens": int(z.choice([1, 40, 300])), "fest": fest, "neigung": float(z.choice([0.0, 12.0])),
        "innen": vba.QUER_INNEN, "normale": normale,
    }  # fmt: skip


formen_36 = {
    "Schaft": ff.scheibe(6.0),
    "Kugel": ff.kugel(3.0),
    "Torus": ff.torus(5.0, 1.0),
    "Radien": ff.radien(2.0, 3.0, 5.0),
}
for name_36, form_36 in formen_36.items():
    ab_36 = {"Rest": 0.0, "tiefste Spitze": 0.0}
    for _ in range(3):
        radius_36, a_bis_36 = float(zufall_36.uniform(8, 25)), float(zufall_36.uniform(2, 12))
        schruppen_36 = [(bahn_36(zufall_36, radius_36, a_bis_36), form_36, 0.0) for _ in range(2)]

        def rechnen_36(schruppen=schruppen_36, radius=radius_36, a_bis=a_bis_36, form=form_36):
            rest = vsl.rest_nach(schruppen, radius, 0.0, a_bis)
            vba._tiefste_gemerkt = (None, None, None)
            return rest[2], vba._tiefste(rest, form)

        with gezaehlt("stangenrest") as rufe_36, gezaehlt("tiefste") as rufe_38:
            mit_36 = rechnen_36()
        with ohne_kern():
            ohne_36 = rechnen_36()
        pruefe(len(rufe_36) == 2 and len(rufe_38) == 1, f"{name_36}: der Kern wird nicht gefragt")
        pruefe((ohne_36[0] < radius_36).any(), f"Rest {name_36}: die Probe trägt nichts ab")
        for was_36, k, o in zip(ab_36, mit_36, ohne_36, strict=True):
            pruefe(np.isfinite(k).all() and np.isfinite(o).all(), f"{was_36} {name_36}: Lücken")
            ab_36[was_36] = max(ab_36[was_36], float(np.abs(k - o).max()))
    for was_36, ab in ab_36.items():
        pruefe(ab <= 1e-12, f"{was_36} {name_36}: Kern und Python {ab:.3e} mm verschieden")
    print(f"Rechnung 36/38 {name_36}: " + ", ".join(f"{w} {ab:.1e} mm" for w, ab in ab_36.items()))

punkte_37 = 0
for _ in range(60):
    frage_37 = kette_36(zufall_36)
    mit_37 = vba._zusammen_quer(**frage_37)
    with ohne_kern():
        ohne_37 = vba._zusammen_quer(**frage_37)
    pruefe(mit_37 == ohne_37, f"Kette mit Y: {len(mit_37)} statt {len(ohne_37)} Punkte bleiben")
    punkte_37 += len(ohne_37)
print(f"Rechnung 37: {punkte_37} bleibende Punkte in 60 Ketten, alle gleich")

rest_38 = np.full((9, 360), 10.0)
grad_38 = math.radians(1.0)
if vom_kern(36, "stangenrest", kern.stangenrest((9, 360), 9.0, 0.0, 0.5, 0.2, formen_36["Schaft"],
                                                 [(1.0, 5.0, 0.0, 0.0)])):  # fmt: skip

    def rest_mit(gestalt=(9, 360), radius=9.0, schritt=0.5, bogen=0.2, a=1.0, r=5.0):
        weg = [(0.0, 5.0, 0.0, 0.0), (a, r, 1.0, 0.0)]
        return kern.stangenrest(gestalt, radius, 0.0, schritt, bogen, formen_36["Schaft"], weg)

    # Kaputte oder uferlose Fragen lehnt der Kern ab (None), statt zu hängen oder zu sterben.
    beginn_36 = time.monotonic()
    pruefe(rest_mit() is not None, "Rest: die heile Frage geht nicht")
    kaputt_36 = {
        "Schritt 0": {"schritt": 0.0},
        "Schritt nan": {"schritt": math.nan},
        "Weg endlos": {"a": 1e300},
        "Weg inf": {"a": math.inf},
        "Radius nan": {"r": math.nan},
        "Stange inf": {"radius": math.inf},
        "Bogen winzig": {"bogen": 1e-14},
        "Raster riesig": {"gestalt": (1 << 40, 360)},
        "kein Raster": {"gestalt": (0, 360)},
    }
    for name_36, wert_36 in kaputt_36.items():
        pruefe(rest_mit(**wert_36) is None, f"Rest, {name_36}: müsste None geben")
    krumm_38 = rest_38.copy()
    krumm_38[2, 2] = math.nan
    for name_36, frage_36 in {
        "nan": (krumm_38, 0.5, grad_38, 20),
        "Schritt 0": (rest_38, 0.0, grad_38, 20),
        "Spalten": (rest_38, 0.5, grad_38, 9999),
    }.items():
        pruefe(kern.tiefste(*frage_36, formen_36["Kugel"]) is None, f"tiefste Spitze, {name_36}")
    gut_37 = (np.arange(5.0), np.zeros(5), np.zeros(5), np.zeros(5))
    pruefe(kern.quer_kette(*gut_37, [0, 4], 9, 3.0, 0.1, 0.1, 0.1) == [0, 4], "Kette: gerade")
    for name_36, (fest_37, hoechstens_37, toleranz_37) in {
        "Grenze fehlt": ([0, 3], 9, 0.1),
        "Grenze doppelt": ([0, 2, 2, 4], 9, 0.1),
        "kein Schritt": ([0, 4], 0, 0.1),
        "nan": ([0, 4], 9, math.nan),
    }.items():
        antwort_37 = kern.quer_kette(*gut_37, fest_37, hoechstens_37, 3.0, toleranz_37, 0.1, 0.1)
        pruefe(antwort_37 is None, f"Kette, {name_36}: müsste None geben")
    # Rechnung 7 ebenso: Ein Satz ohne Ende hielt den Kern bis 2026-12-23 fest (kein Ende in Sicht).
    endlos_7 = np.array([[1.0, 5.0, 0.0, 0.0], [1.0, 5.0, 0.0, 1e300]])
    voll_7 = np.ones((10, 20, 20), dtype=bool)
    pruefe(
        kern.voxelstange(10.0, 0.0, 1.0, voll_7, endlos_7, 2.0, False) is None,
        "Voxelstange: ein Satz ohne Ende müsste None geben",
    )
    pruefe(time.monotonic() - beginn_36 < 20.0, "kaputte Fragen halten den Kern auf")
vom_kern(38, "tiefste", kern.tiefste(rest_38, 0.5, grad_38, 20, formen_36["Kugel"]))

# Die Hüllfläche je Stellung sucht seit 2026-12-23 in einem Quaderbaum statt in Gittern je
# Richtungssektor. Gezählt wird die Rechenzeit des Kerns, nicht die Uhr – sie hängt nicht davon ab, was
# der Rechner sonst tut: Diese Frage kostete 6,5 s und kostet 0,7 s. Ein Kern mit Rechnung 36 hat den Baum.
if sys.platform == "linux" and kennt(36):
    laengs_h, rund_h = np.meshgrid(np.linspace(0.0, 90.0, 301), np.arange(120), indexing="ij")
    winkel_h = np.radians(3.0 * rund_h)
    halb_h = 20.0 + 2.0 * np.sin(5 * winkel_h) + np.sin(laengs_h / 4.0)
    punkte_h = np.stack(
        [laengs_h, halb_h * np.cos(winkel_h), halb_h * np.sin(winkel_h)], axis=-1
    ).reshape(-1, 3)
    ecke_h = (np.arange(300)[:, None] * 120 + np.arange(120)).ravel()
    weiter_h = (np.arange(300)[:, None] * 120 + (np.arange(120) + 1) % 120).ravel()
    dreiecke_h = np.concatenate(
        [
            np.stack([ecke_h, weiter_h, ecke_h + 120], axis=1),
            np.stack([weiter_h, weiter_h + 120, ecke_h + 120], axis=1),
        ]
    )
    n_h = 28800
    phi_h = np.radians(np.linspace(0.0, 360.0, n_h, endpoint=False))
    kern._dauer_beenden()
    antwort_h = kern.huellflaeche_stellungen(
        punkte_h, dreiecke_h, ff.kugel(6.0), phi_h, np.zeros(n_h), np.linspace(1.0, 89.0, n_h)
    )
    with open(f"/proc/{kern._dauerlaeufer()._prozess.pid}/stat", encoding="ascii") as datei_h:
        takte_h = datei_h.read().rsplit(")", 1)[1].split()[11:13]
    zeit_h = sum(int(t) for t in takte_h) / os.sysconf("SC_CLK_TCK")
    pruefe(antwort_h is not None and np.isfinite(antwort_h).all(), "Stellungen, großes Netz: Lücke")
    pruefe(zeit_h < 2.5, f"Stellungen, großes Netz: der Kern rechnet {zeit_h:.1f} s")
    print(f"Stellungen, 72000 Dreiecke rundum: der Kern rechnet {zeit_h:.2f} s")

# Operation 39: stretches that others make up for (kernel/src/spare_passes.rs) – a plate, a ball R 3 in
# lines 0.5 mm apart, every line driven three times: two of three passes go. Broken questions: None.
punkte_39 = [(0.0, 5.0, 10.0)]
for k_39 in range(60):
    x_39 = (5.0, 35.0) if k_39 % 2 == 0 else (35.0, 5.0)
    punkte_39 += [(x, 5.0 + 0.5 * (k_39 // 3), 0.0) for x in x_39]
punkte_39 = np.array(punkte_39)
arten_39 = np.array([0] + [1] * 120)
netz_39 = vh.Netz(
    np.array([(0.0, 0.0, 0.0), (40.0, 0.0, 0.0), (40.0, 20.0, 0.0), (0.0, 20.0, 0.0)]),
    np.array([(0, 1, 2), (0, 2, 3)]),
    0.01,
)
raster_39 = (0.0, 0.0, 1.0, 1.0, np.zeros((41, 21)))
zahlen_39 = (3.0, 10.0, 3.0, 160.0, 1000.0, 1.0, 12.0, 0.1, 0.002, 0.005, 0.2)
stuecke_39 = kern.entbehrlich(punkte_39, arten_39, netz_39, raster_39, zahlen_39)
if vom_kern(39, "entbehrliche Wege", stuecke_39):
    ab_39 = stuecke_39[:, 0] + stuecke_39[:, 1]
    bis_39 = stuecke_39[:, 2] + stuecke_39[:, 3]
    pruefe(np.all(ab_39 < bis_39) and np.all(bis_39[:-1] <= ab_39[1:]), "Wege: Reihenfolge")
    pruefe(80.0 < stuecke_39[:, 5].sum() < 125.0, f"Wege: {stuecke_39[:, 5].sum():.0f} s von 120")
    # The link crosses 0.1 mm above the plate – except from the way down at the start.
    pruefe(np.allclose(stuecke_39[stuecke_39[:, 0] > 1, 4], 0.1), "Wege: Höhe der Verbindung")
    einfach_39 = np.r_[0, np.flatnonzero(np.arange(120) // 2 % 3 == 0) + 1]
    antwort_39 = kern.entbehrlich(
        punkte_39[einfach_39], arten_39[einfach_39], netz_39, raster_39, zahlen_39
    )
    pruefe(antwort_39 is not None and len(antwort_39) == 0, "Wege: Einfache Zeilen ausgelassen")
    for name_39, (p_39, a_39, r_39, z_39) in {
        "nan": (np.where(punkte_39 == 35.0, np.nan, punkte_39), arten_39, raster_39, zahlen_39),
        "Art": (punkte_39, arten_39 + 5, raster_39, zahlen_39),
        "Höhen": (punkte_39, arten_39, (*raster_39[:4], raster_39[4] - np.inf), zahlen_39),
        "Vorschub 0": (punkte_39, arten_39, raster_39, (3.0, 0.0, *zahlen_39[2:])),
        "zu fein": (punkte_39, arten_39, raster_39, (*zahlen_39[:-1], 1e-6)),
        "zu lang": (punkte_39 * 1e6, arten_39, raster_39, zahlen_39),
        # Rapid 3 m away and 5 mm of feed there: too many samples beside the part. They were left
        # out, and with them what keeps the stretches beside the part.
        "weit weg": (
            np.vstack((punkte_39, [(3e3, 3e3, 10.0), (3e3, 3e3, 0.0), (3e3 + 5.0, 3e3, 0.0)])),
            np.r_[arten_39, 0, 1, 1],
            raster_39,
            zahlen_39,
        ),
    }.items():
        antwort_39 = kern.entbehrlich(p_39, a_39, netz_39, r_39, z_39)
        pruefe(antwort_39 is None, f"Wege, {name_39}: müsste None geben")
    print(f"Rechnung 39: {len(stuecke_39)} Stücke, {stuecke_39[:, 5].sum():.0f} s")


# Rechnung 40 (freiwege._abfahren, _strecke_im_kern): ganze Strecken in einer Frage – dieselbe Bahn,
# dieselben Antworten je Sehne, dasselbe Feld auf das Bit wie Satz für Satz: mit Rechnung 9/10 und in
# Python (dort nur der Schaft – die Kugel trägt Python nach einer Tabelle ab, Rechnung 2). Zufallsbahnen auf dem Raster (viele Zellen genau an der
# Grenze) und daneben, mit Eilgängen, Eintauchen, Bögen, mit und ohne Fertigteil.
def freie_wege_40(saat, form, auf_raster, mit_teil):
    """(Punkte, Sätze, Feld) je Weg: im Kern in Strecken, im Kern Satz für Satz, in Python."""
    zufall_40 = np.random.default_rng(saat)
    bahn_40 = [bn.Punkt(True, 5.0, 5.0, 25.0)]
    ort = np.array([5.0, 5.0])
    for _ in range(260):
        ort = np.clip(ort + zufall_40.uniform(-14, 14, 2), -6, 86)
        if auf_raster:
            ort = np.round(ort * 2) / 2
        x_40, y_40 = float(ort[0]), float(ort[1])
        z_40 = float(zufall_40.choice([4.0, 8.0, 8.0, 8.0, 12.0]))
        art = zufall_40.integers(12)
        if art == 0:  # abheben, hinüber, eintauchen
            davor = bahn_40[-1]
            bahn_40 += [bn.Punkt(True, davor.x, davor.y, 25.0), bn.Punkt(True, x_40, y_40, 25.0)]
            bahn_40.append(bn.Punkt(False, x_40, y_40, z_40, True))
        elif art == 1:  # ein Bogen auf der Höhe davor
            davor = bahn_40[-1]
            mitte = ((davor.x + x_40) / 2, (davor.y + y_40) / 2, bool(zufall_40.integers(2)))
            bahn_40.append(bn.Punkt(False, x_40, y_40, davor.z, bogen=mitte))
        else:
            anteil = float(zufall_40.choice([1.0, 1.0, 1.0, 1.5]))
            bahn_40.append(bn.Punkt(False, x_40, y_40, z_40, anteil=anteil))
    ergebnis = []
    kennt_40 = kern.kennt_freie_wege
    for weg in ("strecken", "satz", "python"):
        q = rm.Quader(0, 80, 0, 80, 0, 20)
        xx, yy = np.meshgrid(q.x, q.y, indexing="ij")
        q.h = np.where(xx + yy < 40.0, 9.0, 14.0) - np.where(xx > 70.0, np.inf, 0.0)
        if mit_teil:
            q.soll = np.where((np.abs(xx - 40.0) < 8.0) & (yy > 30.0), 14.0, 2.0)
        punkte_w = list(bahn_40)
        kern.kennt_freie_wege = kennt_40 if weg == "strecken" else (lambda: False)
        if weg == "python":
            os.environ["CAMADDON_KERN"] = "aus"
        try:
            saetze_w = fw._abfahren(punkte_w, form, q, form.radius + fw.RAND, im_stueck=True)
        finally:
            kern.kennt_freie_wege = kennt_40
            os.environ.pop("CAMADDON_KERN", None)
            if KERN_VORHER is not None:
                os.environ["CAMADDON_KERN"] = KERN_VORHER
        ergebnis.append((punkte_w, saetze_w, q.h))
    return ergebnis


if kennt(40):
    fragen_40, alt_40, sehnen_40, frei_40 = [], kern.freie_wege, 0, 0
    kern.freie_wege = lambda *a: fragen_40.append(alt_40(*a)) or fragen_40[-1]
    for saat_40 in range(16):
        form_40 = (ff.scheibe(4.0), ff.kugel(3.0))[saat_40 % 2]
        lauf_40 = freie_wege_40(saat_40, form_40, saat_40 % 4 < 2, saat_40 % 8 < 4)
        p_s, s_s, h_s = lauf_40[0]
        vergleich_40 = [(lauf_40[1], "Satz für Satz"), (lauf_40[2], "Python")][: 2 - saat_40 % 2]
        for (p_a, s_a, h_a), name_40 in vergleich_40:
            pruefe(p_s == p_a, f"freie Wege {saat_40}: andere Bahn als {name_40}")
            pruefe(s_s == s_a, f"freie Wege {saat_40}: andere Antworten als {name_40}")
            pruefe(np.array_equal(h_s, h_a), f"freie Wege {saat_40}: anderes Feld als {name_40}")
        sehnen_40 += sum(len(e) for _f, e in lauf_40[0][1])
        frei_40 += sum(bool(e[3]) for _f, eintraege in lauf_40[0][1] for e in eintraege)
    kern.freie_wege = alt_40
    pruefe(all(a is not None for a in fragen_40), "freie Wege: eine Frage scheiterte")
    pruefe(sehnen_40 * 0.1 < frei_40 < sehnen_40 * 0.9, f"freie Wege einseitig: {frei_40}")
    print(f"Rechnung 40: {sehnen_40} Sehnen, {frei_40} frei, {len(fragen_40)} Fragen")
    # Eine Zelle steht 1 | 1 neben der Sehne, die Grenze ist Wurzel 2: Das hängt an der letzten Stelle
    # von hypot – der Kern hört vor dem Satz auf, Python beurteilt ihn, danach geht es im Kern weiter.
    offen_40 = []
    kern.freie_wege = lambda *a: offen_40.append(alt_40(*a)) or offen_40[-1]
    pfosten = rm.Quader(0, 20, 0, 20, 0, 10)
    pfosten.h[:] = np.where(
        np.isclose(pfosten.x[:, None], 10) & np.isclose(pfosten.y, 10), 10.0, 0.0
    )
    weg_40 = [bn.Punkt(False, x, 9.0, 1.0) for x in np.arange(0.0, 9.5, 1.0)]
    weg_40 += [bn.Punkt(False, 9.0, y, 1.0) for y in np.arange(8.0, 1.0, -1.0)]
    saetze_40 = fw._abfahren(weg_40, ff.scheibe(0.3), pfosten, math.sqrt(2.0), im_stueck=True)
    kern.freie_wege = alt_40
    pruefe(len(saetze_40) == len(weg_40) - 1, "freie Wege, letzte Stelle: Sätze fehlen")
    pruefe([a[0] for a in offen_40][:2] == [8, 0], f"letzte Stelle: {[a[0] for a in offen_40]}")
    # Eine Wand längs einer Schräge 3 : 4, genau um die Grenze neben der Bahn: fast jeder Satz hängt an
    # der letzten Stelle. Die Fragen werden dort kurz (vorher ging die Bahn hundertfach hin) und danach
    # wieder lang; Bahn, Antworten und Feld bleiben gleich.
    schraeg_40 = [bn.Punkt(False, 10.0, 10.0, 5.0)]
    for zug_40 in range(4):
        reihe_40 = range(1, 141) if zug_40 % 2 == 0 else range(139, -1, -1)
        schraeg_40 += [bn.Punkt(False, 10 + 0.8 * k, 10 + 0.6 * k, 5.0) for k in reihe_40]
    schraeg_40 += [bn.Punkt(False, 10.0 + 0.1 * k, 5.0, 5.0) for k in range(1, 1001)]
    laeufe_40, laengen_40 = [], []
    for kennt_s in (kern.kennt_freie_wege, lambda: False):
        q_40 = rm.Quader(0, 160, 0, 160, 0, 20)
        links_40 = (4 * (q_40.y[None, :] - 10) - 3 * (q_40.x[:, None] - 10)) / 5
        q_40.h = np.where(links_40 >= 5 - 1e-9, 20.0, 0.0)
        kennt_alt, kern.kennt_freie_wege = kern.kennt_freie_wege, kennt_s
        kern.freie_wege = lambda *a: laengen_40.append(len(a[3])) or alt_40(*a)
        punkte_s = list(schraeg_40)
        saetze_s = fw._abfahren(punkte_s, ff.scheibe(4.0), q_40, 4.0 + fw.RAND, im_stueck=True)
        kern.kennt_freie_wege, kern.freie_wege = kennt_alt, alt_40
        laeufe_40.append((punkte_s, saetze_s, q_40.h))
    pruefe(laeufe_40[0][:2] == laeufe_40[1][:2], "freie Wege, Wand an der Grenze: andere Bahn")
    pruefe(np.array_equal(laeufe_40[0][2], laeufe_40[1][2]), "Wand an der Grenze: anderes Feld")
    print(
        f"Wand an der Grenze: {len(schraeg_40)} Sätze, {sum(laengen_40)} in {len(laengen_40)} Fragen"
    )
    pruefe(
        len(laengen_40) > 100, f"Wand an der Grenze: nur {len(laengen_40)} Fragen – prüft nichts"
    )
    pruefe(sum(laengen_40) < 20 * len(schraeg_40), f"zu oft verpackt: {sum(laengen_40)} Sätze")
    pruefe(max(laengen_40[-3:]) > 200, f"danach bleiben die Fragen kurz: {laengen_40[-5:]}")
    feld_40 = rm.Quader(0, 20, 0, 20, 0, 10)
    ort_40 = kern.feld_ablegen(feld_40.x, feld_40.y, feld_40._schritt, feld_40.h)
    zeile_40 = [1.0, 1.0, 5.0, 9.0, 1.0, 5.0, 5.0, 5.0, 4.0]
    for name_40, anders_40 in {
        "nan": {"sehnen": [[np.nan, *zeile_40[1:]]]},
        "Enden": {"enden": [2]},
        "unbekanntes Teil": {"teil": 12345},
        "zu fein": {"teilschritt": 1e-300},
        "zu lang": {"sehnen": [[*zeile_40[:3], 1e300, *zeile_40[4:]]]},
    }.items():
        frage_40 = {
            "schluessel": ort_40, "teil": None, "sehnen": [zeile_40], "enden": [1],
            "fraeser": 3.0, "teilschritt": 0.5, "gleich": 0.05, "rand": 1.0,
        }  # fmt: skip
        pruefe(kern.freie_wege(**{**frage_40, **anders_40}) is None, f"freie Wege, {name_40}")
    pruefe(kern.freie_wege(**frage_40) is not None, "freie Wege: nach Fehlern antwortet er nicht")
else:
    pruefe(not kern.kennt_freie_wege(), "Rechnung 40 ohne Kern")

# Rechnung 41 (Netz.kapseln_weit, scharf): ein flacher Zylinder neben einer Schräge und einer Kugel
# bekommt seinen wahren Abstand – gegen OpenCascade: nie mehr, höchstens die Netztoleranz weniger;
# die Schranke der Rechnung 14 liegt dort um Millimeter darunter. Andere Fragen: wie bisher.
V_41 = FreeCAD.Vector
schraeg_41 = Part.makeWedge(0, 0, 0, 0, 20, 40, 60, 12, 20, 40)
schraeg_41 = schraeg_41.fuse(Part.makeSphere(14.0, V_41(75, 0, 12)))
netz_41 = na.Netz(schraeg_41, 0.01)
zufall_41 = np.random.default_rng(41)
fragen_41 = []
for _ in range(160):
    ab_41 = [float(zufall_41.uniform(a, b)) for a, b in ((-5, 95), (-15, 45), (12, 40))]
    hin_41 = [0.0, 0.0, 30.0] if len(fragen_41) % 2 else zufall_41.normal(size=3) * 10.0
    fragen_41.append([*ab_41, *(np.array(ab_41) + hin_41), float(zufall_41.uniform(1, 8)), 1.0])
fragen_41 = np.array(fragen_41)
weit_41 = netz_41.kapseln_weit(fragen_41, 80.0)
if kennt(41) and vom_kern(41, "Zylinder", weit_41):
    wahr_41 = []
    for *ab_41, x_41, y_41, z_41, r_41, _flach in fragen_41.tolist():
        achse_41 = V_41(x_41, y_41, z_41) - V_41(*ab_41)
        stange_41 = Part.makeCylinder(r_41, achse_41.Length, V_41(*ab_41), achse_41)
        wahr_41.append(schraeg_41.distToShape(stange_41)[0])
    wahr_41 = np.array(wahr_41)
    frei_41 = wahr_41 > 0.05
    pruefe(80 < frei_41.sum() < 160, f"Zylinder: {frei_41.sum()} frei")
    fehlt_41 = (wahr_41 - weit_41)[frei_41]
    pruefe(fehlt_41.min() >= -1e-6, f"Zylinder: {-fehlt_41.min():.6f} mm zu viel")
    pruefe(fehlt_41.max() <= 0.025, f"Zylinder: {fehlt_41.max():.4f} mm zu wenig")
    pruefe(weit_41[~frei_41].max() <= 0.05, "Zylinder: berührt, aber frei gemeldet")
    alt_41 = netz_41._strecken_im_kern(fragen_41, 80.0) - netz_41.toleranz
    pruefe((alt_41 <= weit_41 + 1e-6).all(), "Zylinder: die Schranke liegt über dem Abstand")
    pruefe((wahr_41 - alt_41)[frei_41].max() > 1.0, "Zylinder: Probe zeigt den Unterschied nicht")
    rund_41 = np.concatenate([fragen_41[:, :7], np.zeros((len(fragen_41), 1))], axis=1)
    pruefe(
        np.array_equal(
            netz_41._strecken_im_kern(rund_41, 80.0),
            netz_41._strecken_im_kern(rund_41, 80.0, scharf=True),
        ),
        "Kapseln: scharf ändert die Antwort",
    )
    print(f"Rechnung 41: höchstens {fehlt_41.max():.4f} mm unter OpenCascade")
    # Stirn genau gegenüber einer schrägen Fläche – der Alltag eines Fräsers über einer Fläche. Dort
    # kam bis 2026-12-26 manchmal mehr als der wahre Abstand heraus (Halter Ø 400: über 10 mm).
    # Erst das kleinste gefundene Beispiel, dann Dreiecke vor beliebig gedrehten Körpern.
    lagen_41 = [
        (
            (-0.10736289852235359, -1.129393988776799, 1.426180637785551),
            (-44.21116287252108, 35.108093013991784, 9.024126493143374),
            6.008488663188493,
            (
                (-61.04284300675262, 49.39123668108457, 10.078153842315183),
                (-60.31642484221037, 48.972499298717736, 9.955134343706026),
                (-60.561614514673735, 49.47026946804649, 9.93818262254989),
            ),
        )
    ]
    for nummer_41 in range(240):
        achse_41 = zufall_41.normal(size=3)
        achse_41 /= np.linalg.norm(achse_41)
        quer_41 = np.cross(achse_41, zufall_41.normal(size=3))
        quer_41 /= np.linalg.norm(quer_41)
        hoch_41 = np.cross(achse_41, quer_41)
        r_41 = (3.0, 6.0, 31.5, 60.0, 200.0)[nummer_41 % 5]
        von_41 = zufall_41.uniform(-50, 50, size=3)
        nach_41 = von_41 + achse_41 * (1.0 if r_41 == 200.0 else 60.0)
        mitte_41 = nach_41 + achse_41 * (1.0, 20.0, 50.0)[nummer_41 % 3]
        weg_41 = zufall_41.uniform(-3 * r_41, 3 * r_41, size=(3, 2))
        lagen_41.append((von_41, nach_41, r_41, mitte_41 + weg_41 @ np.array([quer_41, hoch_41])))
    zu_viel_41, zu_wenig_41 = 0.0, 0.0
    for nummer_41, (von_41, nach_41, r_41, ecken_41) in enumerate(lagen_41):
        von_41, nach_41 = V_41(*von_41), V_41(*nach_41)
        stange_41 = Part.makeCylinder(
            r_41, von_41.distanceToPoint(nach_41), von_41, nach_41 - von_41
        )
        punkte_41 = [V_41(*ecke) for ecke in ecken_41]
        dreieck_41 = Part.Face(Part.makePolygon([*punkte_41, punkte_41[0]]))
        gesagt_41 = kern.kapsel_strecken_abgelegt(
            4_100_000 + nummer_41,
            np.array([ecken_41], dtype=float),
            np.array([[*von_41, *nach_41, r_41, 1.0]]),
            1000.0,
            scharf=True,
        )[0]
        mehr_41 = gesagt_41 - dreieck_41.distToShape(stange_41)[0]
        zu_viel_41, zu_wenig_41 = max(zu_viel_41, mehr_41), min(zu_wenig_41, mehr_41)
    pruefe(zu_viel_41 < 1e-6, f"Stirn gegenüber der Fläche: {zu_viel_41:.6f} mm zu viel")
    pruefe(zu_wenig_41 > -1e-4, f"Stirn gegenüber der Fläche: {-zu_wenig_41:.6f} mm zu wenig")
    print(f"Rechnung 41, Stirn gegenüber: {zu_wenig_41:.1e} bis {zu_viel_41:.1e} mm daneben")
os.environ["CAMADDON_KERN"] = "aus"
try:
    pruefe(netz_41.kapseln_weit(fragen_41, 80.0) is None, "Zylinder ohne Kern: nicht None")
finally:
    os.environ.pop("CAMADDON_KERN")
    if KERN_VORHER is not None:
        os.environ["CAMADDON_KERN"] = KERN_VORHER

# Rechnung 42 (schlichten3d_bahn._FlussFlaeche): Punkte und Normalen einer B-Spline-Fläche auf einmal –
# gegen valueAt/normalAt von OpenCascade, an einer Freiform, ihrer umgedrehten, einer verschobenen und
# gedrehten, einer rationalen Kuppel (mit Pol) und einem rund geschlossenen Rohr; dann die Kurven
# „entlang der Fläche“ mit und ohne Kern.
V_42 = FreeCAD.Vector
wellen_42 = Part.BSplineSurface()
wellen_42.interpolate(
    [
        [V_42(x, y, 20 + 5 * np.sin(x / 9) * np.cos(y / 7)) for y in np.linspace(0, 50, 12)]
        for x in np.linspace(0, 80, 17)
    ]
)
eben_42 = wellen_42.toShape()
gedreht_42 = eben_42.copy()
gedreht_42.Placement = FreeCAD.Placement(V_42(7, -3, 4), FreeCAD.Rotation(V_42(1, 2, 9), 33))
kopf_42 = eben_42.copy()  # auf den Kopf gestellt: umgedreht schaut sie wieder nach oben
kopf_42.Placement = FreeCAD.Placement(V_42(0, 50, 0), FreeCAD.Rotation(V_42(1, 0, 0), 180))
kugel_42 = Part.makeSphere(15.0).toNurbs().Faces[0]
rohr_42 = Part.BSplineSurface()
rohr_42.buildFromPolesMultsKnots(
    [
        [V_42(z / 3, (9 + z / 9) * np.cos(w), (9 + z / 9) * np.sin(w)) for z in (0, 10, 25, 60)]
        for w in np.linspace(0, 2 * np.pi, 9)[:-1]
    ],
    [1] * 9, [4, 4], list(range(9)), [0, 1], True, False, 3, 3,
)  # fmt: skip
flaechen_42 = {
    "Freiform": eben_42,
    "umgedreht": kopf_42.reversed(),
    "gedreht": gedreht_42,
    "Kugel": kugel_42,
    "Rohr": rohr_42.toShape(),
}
zufall_42 = np.random.default_rng(42)
if kennt(42):
    for name_42, f_42 in flaechen_42.items():
        f_42 = f_42.Faces[0]
        flaeche_42 = s3d._FlussFlaeche(f_42)
        pruefe(flaeche_42.nurbs is not None, f"Flächenpunkte, {name_42}: nicht im Kern")
        u0, u1, v0, v1 = f_42.ParameterRange
        u_42 = np.r_[u0, u1, u0, u1, zufall_42.uniform(u0, u1, 300)]
        v_42 = np.r_[v0, v1, v1, v0, zufall_42.uniform(v0, v1, 300)]
        p_k, n_k = flaeche_42.nach_oben(u_42, v_42)
        nur_p_k = flaeche_42.punkte(u_42, v_42)
        flaeche_42.nurbs = None
        p_o, n_o = flaeche_42.nach_oben(u_42, v_42)
        nur_p_o = flaeche_42.punkte(u_42, v_42)
        pruefe(
            np.array_equal(np.isnan(p_k), np.isnan(p_o)),
            f"Flächenpunkte, {name_42}: andere Stellen schauen nach oben",
        )
        pruefe(np.isfinite(p_o[:, 0]).sum() > 100, f"Flächenpunkte, {name_42}: kaum Stellen")
        weg_42 = max(
            float(np.nanmax(np.abs(a - b))) for a, b in ((p_k, p_o), (n_k, n_o), (nur_p_k, nur_p_o))
        )
        pruefe(weg_42 <= 1e-11, f"Flächenpunkte, {name_42}: {weg_42:.1e} neben OpenCascade")
        print(ascii(f"Rechnung 42, {name_42}: {weg_42:.1e} neben OpenCascade"))
    for laengs_42 in (True, False):
        linien_42 = []
        for im_kern in (True, False):
            flaeche_42 = s3d._FlussFlaeche(eben_42.Faces[0])
            if not im_kern:
                flaeche_42.nurbs = None
            quer_42 = s3d._fluss_kurven(flaeche_42, laengs_42, 0.7)
            linien_42.append(s3d._fluss_spitzen(flaeche_42, laengs_42, quer_42, 0.5, ff.kugel(3.0)))
        mit_42, ohne_42 = linien_42
        pruefe(
            [len(a[0]) for a in mit_42] == [len(a[0]) for a in ohne_42],
            "Kurven entlang der Fläche: andere Punktzahl",
        )
        paare_42 = zip(mit_42, ohne_42, strict=True)
        weg_42 = max(float(np.nanmax(np.abs(np.array(a) - b))) for a, b in paare_42)
        pruefe(weg_42 <= 1e-10, f"Kurven entlang der Fläche: {weg_42:.1e} mm verschieden")
    nurbs_42 = s3d._FlussFlaeche(eben_42.Faces[0]).nurbs
    for name_42, u_42, v_42 in (
        ("nan", np.nan, 0.5),
        ("unendlich", 0.5, np.inf),
        ("neben der Fläche", 2.0, 0.5),
    ):
        antwort_42 = kern.flaechenpunkte(nurbs_42, np.array([0.5, u_42]), np.array([0.5, v_42]))
        pruefe(antwort_42 is None, f"Flächenpunkte, {name_42}: müsste None geben")
    leer_42 = kern.flaechenpunkte(nurbs_42, np.empty(0), np.empty(0))
    pruefe(leer_42 is not None and leer_42.shape == (0, 6), "Flächenpunkte: leere Frage")
    pol_42 = kern.flaechenpunkte(
        s3d._FlussFlaeche(kugel_42).nurbs, *(np.array([w]) for w in (1.0, np.pi / 2))
    )
    pruefe(np.isnan(pol_42[0, 3:]).all(), f"Flächenpunkte am Pol: {pol_42}")
else:
    pruefe(not kern.kennt_flaechenpunkte(), "Rechnung 42 ohne Kern")
    pruefe(s3d._FlussFlaeche(eben_42.Faces[0]).nurbs is None, "Flächenpunkte ohne Kern")

if fehler:
    raise AssertionError("\n".join(fehler))
print()  # OpenCascade schreibt Warnungen ohne Zeilenende
print("OK test_kern")
