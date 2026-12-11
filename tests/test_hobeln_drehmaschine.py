# Prüft „Dichtnut hobeln“ an der Drehmaschine (hobeln_drehmaschine; Manuel, 2026-11-15: „bei mir auf
# der maschine muss eine auser mittige eckige nut auch hobeln gehen .. und da sollte man einfach die
# c4 (hauptspindel) und die C1 (werkzeug spindel) berechnen“). Zwei Drehteile Ø 80 im Futter, je eine
# Nut 3 breit, 2 tief in der Stirn: ein Rechteck 40 × 25 R 6 (Mittellinie) 8 mm außermittig und ein
# Kreis R 12 um (18, 0) – außermittig, um die Drehmitte läuft er nicht. Drei Drehmaschinen wie
# Manuels CLX (Hauptspindel S4/C4, Werkzeugantrieb S1/C1): mit Y (± 51 nutzbar) – die Nut fährt mit
# X und Y, C4 steht auf 0; ohne Y und mit kurzem Y (± 8,5) – polar, C4 dreht, X fährt radial.
# Das Siemens-Programm wird Satz für Satz mit eigener Kinematik gelesen (X im Durchmesser, C4 nach
# DIN 66217 mit ACP/ACN, C1 mit SPOS[1]=DC bzw. C1=DC, zwischen zwei Sätzen linear): Die Schneide
# liegt im Teil auf der Bahn des Jobs (mm), die Klinge zeigt längs der Nut (Grad), ihr Umriss bleibt
# zwischen den Wänden (nie in die Wand). Dazu: der Weg je Maschine, kein Satz durch die Drehmitte
# polar, kein TRANSMIT, die anderen Steuerungen mit einem Satz, die Fräse unverändert (SPOS ohne
# Nummer).
import math
import os
import sys

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

import FreeCAD
import numpy as np
import Part
import Path
import Path.Main.Job as PathJob

from camaddon import beispielmaschine as bm
from camaddon import hobeln as hop
from camaddon import hobeln_bahn as hb
from camaddon import hobeln_drehmaschine as hd
from camaddon import kontur_bahn as kb
from camaddon import postprozessor as pp
from camaddon import sprache
from camaddon import uebergabe_werkzeuge as ue
from camaddon import werkzeuge as wz

fehler = []


def pruefe(bedingung, text):
    if not bedingung:
        fehler.append(text)


sprache.setze_sprache("de")
V = FreeCAD.Vector
profil_ordner = os.environ.get("FREECAD_USER_HOME", "")
if not profil_ordner or not FreeCAD.getUserAppDataDir().startswith(profil_ordner):
    raise AssertionError("Kein Testprofil – die Werkzeugverwaltung würde überschrieben.")


def ring_um(draht, breite=3.0):
    aussen = Part.Face(draht.makeOffset2D(breite / 2.0, 0, False, False, False))
    innen = Part.Face(draht.makeOffset2D(-breite / 2.0, 0, False, False, False))
    return aussen.cut(innen)


def drehteil(nutflaeche):
    """Ø 80 × 20 im Futter, die Stirn bei z 0, die Nut 2 tief darin."""
    nut = nutflaeche.extrude(V(0, 0, 2.0))
    nut.translate(V(0, 0, -2.0))
    return Part.makeCylinder(40.0, 20.0, V(0, 0, -20)).cut(nut).removeSplitter()


rechteck = Part.Wire(Part.makePlane(28.0, 13.0, V(-14.0 + 8.0, -6.5, 0)).Wires[0]).makeOffset2D(
    6.0, 0, False, False, False
)
kreis = Part.Wire([Part.makeCircle(12.0, V(18.0, 0, 0))])
teile = {"rechteck": drehteil(ring_um(rechteck)), "kreis": drehteil(ring_um(kreis))}
nuten = {name: hb.hobelnuten(form)[0] for name, form in teile.items()}
pruefe(
    abs(nuten["rechteck"].breite - 3.0) < 1e-6 and abs(nuten["rechteck"].r_min - 6.0) < 1e-6,
    f"Rechteck: {nuten['rechteck'].breite} breit, R {nuten['rechteck'].r_min}",
)
stoss = hop.werkzeug_vorschlag(list(nuten.values()), 2.0)
stoss.nummer, stoss.spindelwinkel = 5, 30.0
bibliothek = wz.Bibliothek([stoss])
bibliothek.speichern()
ue.uebergeben(bibliothek)
print(ascii(f"Stoßwerkzeug {stoss.schneidenbreite} × {stoss.klingenlaenge}, Versatz 30°"))

jobs = {}
for name, form in teile.items():
    doc = FreeCAD.newDocument(name)
    objekt = doc.addObject("Part::Feature", name)
    objekt.Shape = form
    doc.recompute()
    job = PathJob.Create("Job", [objekt])
    doc.recompute()
    tc = hop.controller(doc, job, stoss)
    op = hop.lege_an(job, tc, oben=0.0)
    doc.recompute()
    pruefe(op.Nuten == 1, f"{name}: {op.Nuten} Nuten")
    jobs[name] = (job, op)

# Die Maschinen: wie Manuels CLX (C4 Hauptspindel, C1 Werkzeugantrieb) – mit Y, ohne, mit kurzem Y.
maschinen = {
    "mit_y": bm.DrehmaschinenMasse(hauptspindel=4, werkzeugantrieb=1),
    "ohne_y": bm.DrehmaschinenMasse(hauptspindel=4, werkzeugantrieb=1, mit_y=False),
    "kurz_y": bm.DrehmaschinenMasse(hauptspindel=4, werkzeugantrieb=1, weg_y=(-10.0, 10.0)),
}
infos = {}
for name, masse in maschinen.items():
    asm, _maschine = bm.drehmaschine(masse)
    infos[name] = pp.maschineninfo_dokument(asm.Document)
    if name == "ohne_y":
        polar_maschine = (asm, _maschine)  # fürs Prüffenster unten
    else:
        FreeCAD.closeDocument(asm.Document.Name)
info = infos["mit_y"]
pruefe(
    info.rundachsen.get("C") == "C4" and info.antrieb_c == {"1": "C1"} and info.hauptspindel == "4",
    f"Achsen: {info.rundachsen}, {info.antrieb_c}, {info.hauptspindel}",
)
pruefe(info.angetrieben.get(5) == "1", f"T5 am Antrieb: {info.angetrieben}")

# --- Der Weg je Maschine ---------------------------------------------------------------------------
soll_weg = {
    ("rechteck", "mit_y"): hd.WEG_Y,
    ("kreis", "mit_y"): hd.WEG_Y,
    ("rechteck", "ohne_y"): hd.WEG_POLAR,
    ("kreis", "ohne_y"): hd.WEG_POLAR,
    ("rechteck", "kurz_y"): hd.WEG_POLAR,
}
for (teil, maschine), art in soll_weg.items():
    weg = hd.weg_der_bahn(jobs[teil][1].Path.Commands, infos[maschine].stirn)
    pruefe(weg.art == art, f"{teil} an {maschine}: {weg}")
    if art == hd.WEG_Y:
        pruefe(abs(weg.winkel) < 1e-9, f"{teil} an {maschine}: C4 steht auf {weg.winkel}")
    print(ascii(f"{teil} an {maschine}: {weg.text('C4', 'C1')}"))
# Durch die Drehmitte geht polar nicht – mit Y schon; der Kreis R 10 um (10, 0) läuft durch sie.
durch = [(10.0 + 10.0 * math.cos(a / 50.0), 10.0 * math.sin(a / 50.0)) for a in range(315)]
try:
    hd.weg_waehlen(durch, infos["ohne_y"].stirn)
    pruefe(False, "polar durch die Drehmitte")
except ValueError as satz:
    pruefe("Drehmitte" in str(satz), f"durch die Mitte: {satz}")
pruefe(hd.weg_waehlen(durch, info.stirn).art == hd.WEG_Y, "durch die Mitte mit Y")
# Ein Kreis um die Drehmitte, polar: Die Werkzeugspindel steht, nur das Teil dreht (Stechdrehen).
um = [Path.Command("G0", {"X": 20.0, "Y": 0.0, "Z": 1.0}), Path.Command("(SPINDEL 120.000)")]
um += [Path.Command("G1", {"Z": -1.0, "F": 100.0})]
for k in range(1, 73):
    a = math.radians(5.0 * k)
    um += [Path.Command(f"(SPINDEL {120.0 + 5.0 * k:.3f})")]
    um += [Path.Command("G1", {"X": 20.0 * math.cos(a), "Y": 20.0 * math.sin(a)})]
w_um = [float(b.Name.strip("()").split()[1]) for b in hd.befehle(um, infos["ohne_y"].stirn)
        if b.Name.startswith("(SPINDEL")]  # fmt: skip
pruefe(max(w_um) - min(w_um) < 0.01, f"Kreis um die Mitte: Werkzeugspindel {min(w_um)}…{max(w_um)}")


# --- Das Programm lesen wie die Maschine --------------------------------------------------------
def lesen(zeilen, ohne_y):
    """[(G0?, x, y, z, c4, c1, F oder None, G93?)] je Bewegungssatz – X als Radius, C4 und C1
    fortlaufend (ACP/ACN, DC: der kürzeste Weg), Y 0 ohne Y-Achse."""
    stand = {"X": None, "Y": 0.0 if ohne_y else None, "Z": None, "C4": 0.0, "C1": 0.0}
    saetze, g93 = [], False
    for z in zeilen:
        g93 = True if z == "G93" else (False if z == "G94" else g93)
        if not z.startswith(("G0 ", "G1 ")):
            continue
        f = None
        for w in z.split()[1:]:
            if w[0] in "XYZ" and w[1:2] in "-.0123456789":
                stand[w[0]] = float(w[1:]) / (2.0 if w[0] == "X" else 1.0)
            elif w[0] == "F":
                f = float(w[1:])
            elif w.startswith("C4="):
                ziel = float(w.split("(")[1].rstrip(")"))
                d = (ziel - stand["C4"]) % 360.0 if "ACP" in w else -((stand["C4"] - ziel) % 360.0)
                stand["C4"] += 0.0 if abs(d) > 359.9995 else d
            elif w.startswith(("SPOS[1]=DC(", "C1=DC(")):
                ziel = float(w.split("(")[1].rstrip(")"))
                stand["C1"] += (ziel - stand["C1"] + 180.0) % 360.0 - 180.0
        if None not in (stand["X"], stand["Y"], stand["Z"]):
            werte = tuple(stand[a] for a in ("X", "Y", "Z", "C4", "C1"))
            saetze.append((z.startswith("G0"), *werte, f, g93))
    return saetze


def im_teil(rahmen, x, y, c4):
    """Wo die Schneide im Teil steht: nach DIN 66217 dreht +C das Werkzeug rechtsherum um das
    Teil – im Teil steht sie um +C4 weiter (wie test_stirnseite)."""
    cx, cy = rahmen.mitte
    c, s = math.cos(math.radians(c4)), math.sin(math.radians(c4))
    dx, dy = x - cx, y - cy
    return cx + c * dx - s * dy, cy + s * dx + c * dy


def bahn_des_jobs(op):
    """[(x, y, z, Winkel der Klinge im Teil)] der Schnittsätze der Operation."""
    ort, winkel, ergebnis = [None, None, None], None, []
    for b in op.Path.Commands:
        if b.Name.startswith("(SPINDEL "):
            winkel = float(b.Name.strip("()").split()[1]) - stoss.spindelwinkel
            continue
        if b.Name not in ("G0", "G1"):
            continue
        for k, a in enumerate("XYZ"):
            if a in b.Parameters:
                ort[k] = float(b.Parameters[a])
        if b.Name == "G1" and None not in ort and winkel is not None:
            ergebnis.append((*ort, winkel))
    return ergebnis


UMRISS = np.array(hb.klingen_umriss(stoss.schneidenbreite, stoss.klingenlaenge, teile=3))


def luft_zur_wand(nut, stellungen):
    """Die kleinste Luft des Klingenumrisses zur Wand (mm, < 0: in der Wand) über alle Stellungen
    [(x, y, Winkel im Teil)] – die Wände liegen ± Breite/2 neben der Mittellinie. Erst die nächste
    Probe alle 0,5 mm, dann genau in ihrer Nähe (alle 0,01 mm)."""
    fein = kb._abtasten(nut.segmente, 0.01, True)
    fx, fy = fein.x, fein.y
    schritt = 50
    gx, gy = fx[::schritt], fy[::schritt]
    s = np.array(stellungen)
    c, si = np.cos(np.radians(s[:, 2]))[:, None], np.sin(np.radians(s[:, 2]))[:, None]
    qx = (s[:, 0][:, None] + c * UMRISS[:, 0] - si * UMRISS[:, 1]).ravel()
    qy = (s[:, 1][:, None] + si * UMRISS[:, 0] + c * UMRISS[:, 1]).ravel()
    kleinste = math.inf
    for k in range(0, len(qx), 4000):
        px, py = qx[k : k + 4000, None], qy[k : k + 4000, None]
        grob = ((px - gx) ** 2 + (py - gy) ** 2).argmin(axis=1) * schritt
        idx = (grob[:, None] + np.arange(-80, 81)[None]) % len(fx)
        d = np.sqrt(((px - fx[idx]) ** 2 + (py - fy[idx]) ** 2).min(axis=1))
        kleinste = min(kleinste, float((nut.breite / 2.0 - d).min()))
    return kleinste


def _zahl_oder_none(text):
    try:
        return float(text)
    except ValueError:
        return None


def _strecke(px, py, pz, a, b):
    """(Abstand, Anteil) des Punkts zur Strecke a–b (je (x, y, z, …)): der Anteil in X, Y, der
    Abstand mit Z – die Spuren liegen in X, Y übereinander; ohne Z fand die Suche nach feinem
    Teilen polar die Spur daneben (0,0048 mm „daneben“, nur in Z; mit Z 0,0005 mm)."""
    ax, ay = b[0] - a[0], b[1] - a[1]
    n = ax * ax + ay * ay
    t = 0.0 if n < 1e-18 else max(0.0, min(1.0, ((px - a[0]) * ax + (py - a[1]) * ay) / n))
    dz = pz - (a[2] + t * (b[2] - a[2]))
    return math.hypot(px - a[0] - t * ax, py - a[1] - t * ay, dz), t


def nachrechnen(teil, maschine, zeilen, sprung=False):
    """(Abweichung mm, Abweichung Grad, Luft zur Wand mm, Stellungen, (Hub von, bis) mm/min) des
    gelesenen Programms gegen die Bahn des Jobs: je Schnittsatz (unter der Stirn) in der Mitte und
    am Ende, im Satz linear in X, Y, C4, C1; die Sehne der Bahn des Jobs von der letzten aus
    vorwärts gesucht (nach einem Sprung – nächste Spur – über alle). Mit `sprung`: C1 steht schon
    am Satzanfang auf dem Winkel des Satzes (SPOS im Satz positioniert, bevor X, Y, C4 weit
    sind) – dann zählt nur die Luft, auch am Anfang des Satzes."""
    rahmen = infos[maschine].stirn
    saetze = lesen(zeilen, hd.ohne_y(rahmen))
    soll = bahn_des_jobs(jobs[teil][1])
    sx = np.array([p[0] for p in soll])
    sy = np.array([p[1] for p in soll])
    sz = np.array([p[2] for p in soll])
    j, weit_mm, weit_grad, stellungen, hube = 1, 0.0, 0.0, [], []
    vorher = None
    for satz in saetze:
        if satz[0] or satz[3] > -1e-6 or vorher is None:
            vorher = satz
            continue
        ende = None
        for t in (0.0, 0.5, 1.0) if sprung else (0.5, 1.0):
            m = [a + t * (b - a) for a, b in zip(vorher[1:6], satz[1:6], strict=True)]
            if sprung:
                m[4] = satz[5]
            ux, uy = im_teil(rahmen, m[0], m[1], m[3])
            phi = m[4] + m[3] - stoss.spindelwinkel
            stellungen.append((ux, uy, phi))
            d, s_ = _strecke(ux, uy, m[2], soll[j - 1], soll[j])
            while j + 1 < len(soll):
                d2, s2 = _strecke(ux, uy, m[2], soll[j], soll[j + 1])
                if d2 > d + 1e-9:
                    break
                j, d, s_ = j + 1, d2, s2
            if d > 0.05:  # ein Sprung (die nächste Spur): über alle, ab der Stelle davor
                abstand = (
                    (sx[j - 1 :] - ux) ** 2 + (sy[j - 1 :] - uy) ** 2 + (sz[j - 1 :] - m[2]) ** 2
                )
                k0 = j - 1 + int(abstand.argmin())
                j = max(1, k0)
                d, s_ = _strecke(ux, uy, m[2], soll[j - 1], soll[j])
                if j + 1 < len(soll):
                    d2, s2 = _strecke(ux, uy, m[2], soll[j], soll[j + 1])
                    if d2 < d:
                        j, d, s_ = j + 1, d2, s2
            weit_mm = max(weit_mm, d)  # mit Z (_strecke)
            w_soll = soll[j - 1][3] + s_ * (soll[j][3] - soll[j - 1][3])
            weit_grad = max(weit_grad, abs((phi - w_soll + 180.0) % 360.0 - 180.0))
            ende = (ux, uy, m[2])
        if satz[7] and satz[6]:  # G93: der Weg im Teil mal 1 ÷ Zeit
            a = im_teil(rahmen, vorher[1], vorher[2], vorher[4])
            weg = math.dist((*a, vorher[3]), ende)
            if weg > 0.05:
                hube.append(weg * satz[6])
        vorher = satz
    luft = luft_zur_wand(nuten[teil], stellungen)
    hub = (min(hube), max(hube)) if hube else (0.0, 0.0)
    return weit_mm, weit_grad, luft, len(stellungen), hub


siemens = pp.steuerung("siemens")
siemens_achse = siemens.ersetzt(spindel_achse=True)
for (teil, maschine), art in soll_weg.items():
    job, op = jobs[teil]
    i = infos[maschine]
    erg = pp.programm(pp.abschnitte(job), siemens, i, "H")
    zeilen = erg.zeilen
    spos = [z for z in zeilen if "SPOS[1]=DC(" in z]
    c4 = [w for z in zeilen for w in z.split() if w.startswith("C4=")]
    pruefe(
        len(spos) > 1000 and not any("SPOS=" in z for z in zeilen),
        f"{teil}/{maschine}: {len(spos)} Sätze mit SPOS[1], SPOS ohne Nummer da",
    )
    pruefe(any(z == "SPOS[4]=0" for z in zeilen), f"{teil}/{maschine}: C4 nicht eingeschaltet")
    if art == hd.WEG_Y:
        pruefe(len(c4) == 1 and "G93" not in zeilen, f"{teil}/{maschine}: C4 dreht ({len(c4)})")
    else:
        y_woerter = [w for z in zeilen for w in z.split() if w.startswith("Y")]
        x_neg = [z for z in zeilen if z.startswith("G1 X-")]
        pruefe(len(c4) > 1000 and "G93" in zeilen, f"{teil}/{maschine}: polar ohne C4/G93")
        pruefe(not x_neg, f"{teil}/{maschine}: polar hinter der Drehmitte: {x_neg[:2]}")
        if maschine == "ohne_y":
            pruefe(not y_woerter, f"{teil}/{maschine}: Y im Programm {y_woerter[:3]}")
    if maschine == "kurz_y":  # wie ohne Y, nur mit Y 0 im Programm – nicht noch einmal lesen
        pruefe(any(" Y0.000 " in z for z in zeilen), "kurz_y: ohne Y0")
        continue
    mm, grad, luft, anzahl, (von, bis) = nachrechnen(teil, maschine, zeilen)
    luft_sprung = nachrechnen(teil, maschine, zeilen, sprung=True)[2]
    print(
        ascii(
            f"{teil}/{maschine} ({art}): {len(zeilen)} Zeilen, {anzahl} Stellungen – Schneide "
            f"{mm:.4f} mm neben der Bahn, Klinge {grad:.3f} Grad neben der Richtung, Luft zur Wand "
            f"{luft:.4f} mm (SPOS springt: {luft_sprung:.4f} mm)"
            + (f", Hub {von:.0f}…{bis:.0f} mm/min" if bis else "")
        )
    )
    pruefe(mm < 0.003, f"{teil}/{maschine}: Schneide {mm:.4f} mm neben der Bahn")
    pruefe(grad < 0.01, f"{teil}/{maschine}: Klinge {grad:.4f} Grad neben der Richtung")
    pruefe(luft > -0.0005, f"{teil}/{maschine}: Klinge {-luft:.4f} mm in der Wand")
    # SPOS springt am Satzanfang: polar ohne Teilen nach ΔC1 an der Kreisnut −0,0031 mm in der Wand.
    pruefe(luft_sprung > -0.0005, f"{teil}/{maschine}: SPOS springt, {-luft_sprung:.4f} in Wand")
    if bis:
        pruefe(bis < 6000.0 * 1.01, f"{teil}/{maschine}: Hub bis {bis:.0f} mm/min")
    # Mit „Spindel als Rundachse mitführen“: M1=70, je Satz C1=DC(…) statt SPOS, danach M1=5 –
    # dieselben Winkel. SPOS steht nur, wo sich der Winkel ändert (postprozessor.WINKEL_GLEICH,
    # seit 0.438.0: auf der Geraden mit Y keine neue Orientierung) – C1 als Achswort in jedem Satz.
    mit = pp.programm(pp.abschnitte(job), siemens_achse, i, "H").zeilen
    c1_alle = [z.split("C1=DC(")[1].split(")")[0] for z in mit if "C1=DC(" in z]
    c1, steht = [], None
    for wort in c1_alle:
        neu = float(wort)
        if steht is None or abs((neu - steht + 180.0) % 360.0 - 180.0) >= pp.WINKEL_GLEICH:
            c1.append(wort)
            steht = neu
    pruefe(
        mit.count("M1=70") == 1
        and mit.count("M1=5") == 1
        and mit.index("M1=70") < mit.index("M1=5")
        and not any("SPOS[1]=DC" in z for z in mit)
        and c1 == [z.split("SPOS[1]=DC(")[1].split(")")[0] for z in spos],
        f"{teil}/{maschine} als Achse: {mit.count('M1=70')}× M1=70, {len(c1)} von {len(c1_alle)}"
        f" C1, {len(spos)} SPOS",
    )
    if (teil, maschine) == ("rechteck", "mit_y"):
        mm_a, grad_a, luft_a, _n, _hub = nachrechnen(teil, maschine, mit)
        pruefe(
            mm_a < 0.003 and grad_a < 0.01 and luft_a > -0.0005,
            f"als Achse: {mm_a:.4f} mm, {grad_a:.4f} Grad, Luft {luft_a:.4f}",
        )
        # TRANSMIT an: nicht fürs Hobeln (die Steuerung wählte C4 selbst) – ein Satz dazu.
        mit_t = pp.programm(pp.abschnitte(job), pp.steuerung("siemens", {"transmit": True}), i, "H")
        pruefe(
            "TRANSMIT" not in mit_t.zeilen and any("TRANSMIT" in h for h in mit_t.hinweise),
            f"TRANSMIT: {mit_t.hinweise}",
        )
        # Die anderen Steuerungen: ohne belegten Befehl für den Werkzeugantrieb ein Satz, kein
        # Winkel, der die Hauptspindel träfe (kein M19, kein SPOS) – und die Bearbeitung bleibt
        # aus, mit dem Grund als Kommentar: Bis 0.394.0 + ef4a52b4 schrieb Fanuc 2180 Sätze auf
        # Z −2 mit der Klinge in beliebiger Stellung (2,9 breit in der Nut 3: in die Wand).
        for kennung in (
            "fanuc", "haas", "linuxcnc", "mazak", "mach", "heidenhain", "heidenhain_tnc640", "grbl"
        ):  # fmt: skip
            for haken in (False, True):
                st_ = pp.steuerung(kennung).ersetzt(spindel_achse=haken)
                p_ = pp.programm(pp.abschnitte(job), st_, i, "H")
                gesagt = " ".join(p_.hinweise)
                tief = [
                    z for z in p_.zeilen
                    for w_ in z.replace("Z ", "Z").split()
                    if w_.startswith("Z") and _zahl_oder_none(w_[1:]) is not None
                    and _zahl_oder_none(w_[1:]) < -1e-6
                ]  # fmt: skip
                kommentar = [z for z in p_.zeilen if "werkzeugantrieb" in z.lower()]
                pruefe(
                    ("angetriebene Werkzeug" in gesagt or "nicht auf einen Winkel" in gesagt)
                    and not any(z.startswith("M19") or "SPOS" in z for z in p_.zeilen)
                    and not tief
                    and kommentar,
                    f"{kennung} (Haken {haken}) an der Drehmaschine: {len(tief)} Sätze unter Z 0"
                    f" ({tief[:2]}), Kommentar {kommentar[:1]}, {p_.hinweise}",
                )
    if (teil, maschine) == ("kreis", "ohne_y"):
        langsamer = [h for h in erg.hinweise if "langsamer" in h]
        print(ascii(f"kreis/ohne_y: {langsamer or 'nirgends gebremst'}"))

# Ein Antrieb, der gegen DIN 66217 zählt: der Winkel mit dem anderen Vorzeichen.
gegen = pp.Maschineninfo(**{**info.__dict__, "antrieb_din": {"1": False}})
z_gegen = pp.programm(pp.abschnitte(jobs["rechteck"][0]), siemens, gegen, "H").zeilen
w_din = [float(z.split("SPOS[1]=DC(")[1].split(")")[0]) for z in
         pp.programm(pp.abschnitte(jobs["rechteck"][0]), siemens, info, "H").zeilen
         if "SPOS[1]=DC(" in z]  # fmt: skip
w_gegen = [float(z.split("SPOS[1]=DC(")[1].split(")")[0]) for z in z_gegen if "SPOS[1]=DC(" in z]
pruefe(
    len(w_din) == len(w_gegen)
    and max(abs((a + b + 180.0) % 360.0 - 180.0) for a, b in zip(w_din, w_gegen, strict=True))
    < 0.0011,
    "gegen DIN: nicht umgedreht",
)
# An der Fräse bleibt es, wie es war: SPOS ohne Nummer, keine Hauptspindel (test_hobeln prüft die
# Programme Zeile für Zeile).
fraese = pp.programm(pp.abschnitte(jobs["rechteck"][0]), siemens, None, "H").zeilen
pruefe(
    any("SPOS=DC(" in z for z in fraese) and not any("SPOS[" in z or "C4" in z for z in fraese),
    "Fräse: anders geschrieben",
)
# Das Prüffenster (reichweite) rechnet dieselben Sätze wie das Programm – polar ohne Grenze.
from camaddon import reichweite as rw  # noqa: E402

pruefung = rw.Pruefung(*polar_maschine)
job_r = jobs["rechteck"][0]
ergebnis_r = pruefung.pruefe_job(job_r, rw.nullpunkt(job_r))
pruefe(
    not ergebnis_r.ueberschreitungen,
    f"Prüffenster polar: {[u.text() for u in ergebnis_r.ueberschreitungen][:2]}",
)
# … mit derselben Geschwindigkeit der C-Achse der Hauptspindel wie das Programm (_info_aus): bis
# ef4a52b4 rechnete das Prüffenster G93 immer mit 100 U/min.
from camaddon import maschine as mm_  # noqa: E402

pruefe(
    abs((pruefung._c_geschwindigkeit() or 0.0) - infos["ohne_y"].c_geschwindigkeit) < 1e-6,
    f"Prüffenster C4: {pruefung._c_geschwindigkeit()} statt {infos['ohne_y'].c_geschwindigkeit}",
)
mm_.spindeln(polar_maschine[1]).haupt_c.Geschwindigkeit = 37.0  # U/min
pruefe(
    abs((pruefung._c_geschwindigkeit() or 0.0) - 37.0 * 360.0) < 1e-6,
    f"Prüffenster C4 mit 37 U/min: {pruefung._c_geschwindigkeit()} °/min",
)
# Gegenprobe: Mit dem Winkel des Teils statt des gedrehten (C1 ohne C4, wie das Programm bis
# 0.394.0 schrieb) dreht die Klinge polar quer zur Nut und steht in der Wand – das Nachrechnen
# findet es.
_notiz = hd._Umrechnung._notiz
hd._Umrechnung._notiz = lambda self, w, winkel: self.raus.append(self.befehl(f"(SPINDEL {w:.3f})"))
try:
    falsch = pp.programm(pp.abschnitte(job_r), siemens, infos["ohne_y"], "H").zeilen
finally:
    hd._Umrechnung._notiz = _notiz
mm_f, grad_f, luft_f, _n, _h = nachrechnen("rechteck", "ohne_y", falsch)
print(ascii(f"Gegenprobe ohne C4 im Winkel: {grad_f:.1f} Grad daneben, Luft {luft_f:.3f} mm"))
pruefe(grad_f > 10.0 and luft_f < -0.05, f"Gegenprobe: {grad_f:.2f} Grad, Luft {luft_f:.3f}")

for name in list(FreeCAD.listDocuments()):
    FreeCAD.closeDocument(name)
if fehler:
    raise AssertionError("\n".join(fehler))
print()
print("OK", os.path.basename(__file__))
