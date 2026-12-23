# SPDX-License-Identifier: LGPL-2.1-or-later
"""Durchsicht: jede Bahn eines Jobs so ansehen, wie ein Fräser an der Maschine sie ansieht.

Manuel, 2026-11-28: „muss ich das nun bei jedem teil bei jedem szenario bei jedem generierten
werkzeugweg … nachschauen???? … du weist doch das das werkzeugwege sind die unnötig sind“.

Je Operation fährt sie die Bahn Satz für Satz im Materialstand ab (das Rohteil von oben als
Höhenfeld im Raster 0,5 mm, wie materialstand; jede Operation trägt ab, was sie trifft, die nächste
sieht den Rest) und zählt, was einem Fräser auffällt:

- abheben: wie oft er zwischen zwei Schnitten mehr als HEBT mm über beide Enden hinauf fährt;
  davon unnötig: der gerade Weg auf der höheren der beiden Höhen wäre frei gewesen (im Umkreis
  R + 1 mm nichts, auch kein Fertigteil), oder außen um das Rohteil herum (freiwege._aussen_herum).
- Weg im Eilgang, im Freivorschub, im Schnitt; Luft im Vorschub: Arbeitsvorschub, wo unter dem
  Fräser kein Material steht und kein Fertigteil in der Nähe ist (an einer fertigen Wand zählt
  er als Schnitt – ein Aufmaß unter 0,5 mm sieht das Raster nicht).
- Eilgang oder Freivorschub ins Material (sicherheit).
- Kehren: Umkehr der Richtung (mehr als 150°) je Meter Schnitt; Wackeln: kurze Sätze (< 2 mm),
  deren Richtung abwechselnd nach links und rechts knickt (in XY) oder auf und ab (in Z).
- Gleichlauf/Gegenlauf: wo der Fräser seitlich schneidet, auf welcher Seite das abgetragene
  Material lag (M3: rechts = Gleichlauf).
- Einweg-Rückfahrt: nach einer Zeile weit zurück an den Anfang und dieselbe Richtung noch einmal.
- doppelt gefahrene Stücke (dieselbe Strecke zweimal im Vorschub), senkrechtes Eintauchen ins
  Volle (Schaft-/Torusfräser ohne Bohrzyklus, tiefer als 0,5 mm), Sätze kürzer als 1 mm.

Und ein Bild je Operation: von oben, von vorn, von der Seite – Schnitt blau, Luft im Vorschub
orange, Freivorschub grün, Eilgang rot gestrichelt, unnötiges Abheben violett markiert; das
Rohteil als Rahmen, das Fertigteil grau (von oben: seine Höhe, sonst sein Umriss).

Aufruf ohne Oberfläche (ein gespeicherter Job):

    DS_JOB=<datei.FCStd> DS_AUS=<ordner> freecadcmd scripts/durchsicht.py

Im Szenario (mit Oberfläche): ``durchsicht.dokument_ansehen(doc, ordner)`` (alle Jobs) oder
``durchsicht.job_ansehen(job, ordner)``; tests/gui/szenario_durchsicht.py spielt ein beliebiges
Teil durch und ruft sie am Ende auf. Die Ergebnisse stehen in
<ordner>/durchsicht.json und durchsicht.txt; „AUFFÄLLIG“ steht in der Zeile, wo eine Schwelle
(SCHWELLEN) überschritten ist.
"""

import json
import math
import os

import numpy as np

from .job_operationen import operationen_von

MATERIAL = 0.05  # mm – so viel über der Fräserform zählt als Material (wie materialstand)
HEBT = 1.0  # mm über beiden Enden: ein Abheben
RAND = 1.0  # mm um den Radius: so weit frei muss ein gerader Weg sein (wie freiwege.RAND)
AM_TEIL = 1.0  # mm: so nah am Fertigteil zählt ein Stück ohne Material nicht als Luft
KURZ = 1.0  # mm – „kurzer Satz“
WACKEL_KURZ = 2.0  # mm – Wackeln: nur so kurze Sätze
WACKEL_WINKEL = 3.0  # Grad – so weit muss die Richtung mindestens knicken
UMKEHR = math.cos(math.radians(150.0))
KEHR_LANG = 2.0  # mm – nur so lange Stücke zählen für die Hauptrichtung (Kehren)
EINWEG_MIN = 20.0  # mm – so lang muss der Weg zurück mindestens sein
SEHNE = 0.5  # mm – Bögen in so langen Sehnen; lange Schrägen in so langen Stücken abtragen
LUECKE = 2.5  # mm – so kurz darf Luft zwischen zwei Schnitten sein und zählt doch als Schnitt
DOPPELT_ANTEIL = 0.8  # so viel eines Satzes muss schon einmal gefahren sein: „doppelt“

# Ab hier ist eine Operation „auffällig“ (Schwellen gegen das, was Manuel stört).
SCHWELLEN = {
    "abheben_unnoetig": 3,  # Stück
    "luft_anteil": 0.15,  # Anteil Luft am Arbeitsvorschub …
    "luft_mm": 200.0,  # … und mindestens so viel mm
    "eilgang_im_material_mm": 0.5,  # sicherheit
    "frei_im_material_mm": 2.0,  # Freivorschub im Material
    "gegenlauf_anteil": 0.2,  # Anteil Gegenlauf am seitlichen Schnitt …
    "gegenlauf_mm": 100.0,  # … und mindestens so viel mm
    "wackeln_anteil": 0.1,  # Anteil gewackelter Sätze am Schnitt
    "einweg_rueck": 5,  # Stück
    "doppelt_mm": 50.0,
    "kehren_je_m": 30.0,  # Zickzack mit kurzen Strichen (Kehren je Meter Arbeitsvorschub) …
    "kehren": 10,  # … und mindestens so viele
    "eintauchen_voll": 1,  # Stück (Schaft-/Torusfräser senkrecht ins Volle)
}


class _Feld:
    """Ein Höhenfeld wie restmaterial.Quader (x, y, h), dazu soll (das Fertigteil)."""

    def __init__(self, x, y, h, soll=None):
        self.x, self.y, self.h, self.soll = x, y, h, soll
        self.schritt = float(x[1] - x[0])


def _fenster(f, x0, x1, y0, y1):
    i0, i1 = np.searchsorted(f.x, x0), np.searchsorted(f.x, x1, side="right")
    j0, j1 = np.searchsorted(f.y, y0), np.searchsorted(f.y, y1, side="right")
    return i0, i1, j0, j1


def _profil(form, rho):
    """Höhe der Fräserform über der Spitze bei `rho`; außerhalb inf."""
    return form.hoehe(rho)


def _stueck(f, a, b, form, abtragen=True):
    """Fährt das Stück a → b (je (x, y, z) der Spitze) im Feld ab.

    Gibt (material, am_teil, links, rechts, tiefe) zurück: stand vor dem Stück Material über der
    Fräserform? Ist das Fertigteil nah? Wie viel (mm³) wurde links/rechts der Fahrtrichtung
    abgetragen (nur seitlich, ab 0,3·R von der Achse)? Wie tief (mm) ging die Spitze unter das
    Material, das vorher über ihr stand (senkrechtes Eintauchen)?"""
    r = float(form.radius)
    weite = r + AM_TEIL
    i0, i1, j0, j1 = _fenster(
        f,
        min(a[0], b[0]) - weite,
        max(a[0], b[0]) + weite,
        min(a[1], b[1]) - weite,
        max(a[1], b[1]) + weite,
    )
    if i1 <= i0 or j1 <= j0:
        return False, False, 0.0, 0.0, 0.0, 0.0
    gx = f.x[i0:i1, None]
    gy = f.y[None, j0:j1]
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    if l2 > 1e-12:
        t = np.clip(((gx - a[0]) * dx + (gy - a[1]) * dy) / l2, 0.0, 1.0)
        z = a[2] + t * (b[2] - a[2])
    else:
        t = np.zeros((i1 - i0, j1 - j0))
        z = np.full(t.shape, min(a[2], b[2]))
    px, py = a[0] + t * dx - gx, a[1] + t * dy - gy
    abstand = np.sqrt(px * px + py * py)
    h = f.h[i0:i1, j0:j1]
    # Eine Zelle genau im Abstand R berührt der Fräser nur (an einer fertigen Wand liegt sie dort):
    # nicht als Schnitt zählen (am Testteil „schräge“ sonst 19,8 mm „Schnitttiefe“ an der Wand).
    unter = abstand <= r - 0.05
    prof = np.where(unter, _profil(form, np.minimum(abstand, r)), np.inf)
    huelle = z + prof  # so tief reicht der Fräser je Zelle
    # Dazu die beiden Enden selbst: Bei einer Schräge sieht die Zelle hinter dem Anfang sonst nur
    # die Höhe des Anfangs, auch wenn der Fräser am tieferen Ende sie noch überdeckt.
    for p in (a, b):
        d = np.hypot(gx - p[0], gy - p[1])
        huelle = np.minimum(
            huelle, np.where(d <= r - 0.05, p[2] + _profil(form, np.minimum(d, r)), np.inf)
        )
    unter = unter | (np.hypot(gx - a[0], gy - a[1]) <= r - 0.05)
    unter = unter | (np.hypot(gx - b[0], gy - b[1]) <= r - 0.05)
    with np.errstate(invalid="ignore"):
        trifft = unter & np.isfinite(h) & (h > huelle + MATERIAL)
    echt = trifft
    if f.soll is not None and trifft.any():
        # Am Rand des Fräsers eine Zelle des Fertigteils selbst (eine fertige Wand mit Aufmaß unter
        # dem Raster): Das Raster legt die Wand bis 0,35 mm zu weit herein – kein Material, nur
        # „am Teil“ (am Lagersitz sonst 68 mm „Freivorschub im Material“ an der Wand entlang).
        s_ = f.soll[i0:i1, j0:j1]
        with np.errstate(invalid="ignore"):
            wand = (abstand > r - 0.75) & np.isfinite(s_) & (h <= s_ + 0.05)
        echt = trifft & ~wand
    material = bool(echt.any())
    am_teil_wand = bool(trifft.any()) and not material
    if material and os.environ.get("DS_DEBUG") and abs(b[2] - a[2]) > 20 and l2 < 1e-9:
        ii, jj = np.nonzero(trifft)
        print(
            "DSDBG",
            a,
            b,
            [
                (
                    round(float(f.x[i0 + i]), 2),
                    round(float(f.y[j0 + j]), 2),
                    round(float(h[i, j]), 2),
                    round(float(abstand[i, j]), 2),
                )
                for i, j in list(zip(ii, jj, strict=True))[:8]
            ],
            flush=True,
        )
    am_teil = am_teil_wand
    if f.soll is not None and not material and not am_teil:
        s = f.soll[i0:i1, j0:j1]
        nah = abstand <= weite
        prof_n = _profil(form, np.minimum(abstand, r))
        with np.errstate(invalid="ignore"):
            am_teil = bool((nah & np.isfinite(s) & (s > z + prof_n - 0.5)).any())
    links = rechts = tiefe = 0.0
    ap = 0.0
    if trifft.any():
        weg = np.where(trifft, h - huelle, 0.0)
        ap = float(weg[echt].max()) if echt.any() else 0.0
        if l2 > 1e-4:
            seite = dx * (gy - a[1]) - dy * (gx - a[0])  # > 0: links der Fahrtrichtung
            seitlich = trifft & (abstand > 0.3 * r)
            links = float(weg[seitlich & (seite > 0)].sum()) * f.schritt**2
            rechts = float(weg[seitlich & (seite < 0)].sum()) * f.schritt**2
        else:
            mitte = trifft & (abstand <= max(0.5 * r, f.schritt))
            if mitte.any() and b[2] < a[2]:
                tiefe = float(min(np.max(h[mitte]), a[2]) - b[2])
        if abtragen:
            f.h[i0:i1, j0:j1] = np.where(trifft, huelle, h)
    return material, am_teil, links, rechts, max(tiefe, 0.0), ap


def _hoechstes(f, a, b, r):
    """Das höchste Material im Umkreis r um den Weg a → b (XY)."""
    i0, i1, j0, j1 = _fenster(f, min(a[0], b[0]) - r, max(a[0], b[0]) + r,
                              min(a[1], b[1]) - r, max(a[1], b[1]) + r)  # fmt: skip
    if i1 <= i0 or j1 <= j0:
        return -math.inf
    gx, gy = f.x[i0:i1, None], f.y[None, j0:j1]
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    t = np.clip(((gx - a[0]) * dx + (gy - a[1]) * dy) / l2, 0, 1) if l2 > 1e-12 else 0 * gx
    d = np.hypot(a[0] + t * dx - gx, a[1] + t * dy - gy)
    h = f.h[i0:i1, j0:j1][d <= r]
    h = h[np.isfinite(h)]
    return float(h.max()) if h.size else -math.inf


def _frei_gerade(f, a, b, weite):
    """Ist der Weg a → b auf der Höhe max(a.z, b.z) frei (freiwege._frei, das Fertigteil zählt)?"""
    from camaddon import freiwege as fw

    z = max(a[2], b[2])
    return fw._frei(
        f, (a[0], a[1], z), (b[0], b[1], z), weite, fertig_zaehlt=True, enden_gelten=True
    )


def _aussen(f, a, b, weite, hoechstens):
    from camaddon import freiwege as fw

    z = max(a[2], b[2])
    return fw._aussen_herum(f, (a[0], a[1], z), (b[0], b[1], z), weite, hoechstens)


def _schritte(befehle):
    """(von, nach, art, satz, aus_bogen, rund) je Stück: art 'eil', 'frei' (Freivorschub) oder
    'vor' (Vorschub); Bögen in Sehnen."""
    from camaddon import reichweite as rw

    letzter = None
    for s in rw._bahn(befehle, lambda _n: None, rueckzug=True):
        rund = any(abs(w) > 1e-9 for w in s.rund.values())
        if s.art == "bogen":
            bg = s.ort
            n = max(2, int(math.ceil(abs(bg.winkel) * bg.radius / SEHNE)))
            punkte = [tuple(bg.bei(k / n)) for k in range(1, n)]
            aus_bogen = True
        else:
            punkte = [tuple(s.ort)]
            aus_bogen = False
        for p in punkte:
            if letzter is not None:
                yield letzter, p, s, aus_bogen, rund
            letzter = p


def _stuecke_teilen(a, b):
    """Lange Stücke mit Steigung in Teile (der Abtrag rechnet je Zelle eine Höhe)."""
    dz = abs(b[2] - a[2])
    lxy = math.hypot(b[0] - a[0], b[1] - a[1])
    if dz < 1e-6 or lxy < 1e-6:
        return [(a, b)]
    n = max(1, int(math.ceil(lxy / SEHNE)))
    pts = [tuple(a[i] + (b[i] - a[i]) * k / n for i in range(3)) for k in range(n + 1)]
    return list(zip(pts, pts[1:], strict=False))


def op_ansehen(f, op, form, vf, m3=True, bohrzyklen=False, oben=None):
    """Kennzahlen einer Operation; fährt sie im Feld `f` ab (trägt ab). Gibt (zahlen, zeichnung)."""
    r = float(form.radius)
    z = {
        "schnitt_mm": 0.0,
        "am_teil_mm": 0.0,
        "luft_mm": 0.0,
        "frei_mm": 0.0,
        "frei_luft_mm": 0.0,
        "frei_im_material_mm": 0.0,
        "eilgang_mm": 0.0,
        "eilgang_im_material_mm": 0.0,
        "abheben": 0,
        "abheben_unnoetig": 0,
        "abheben_aussen_herum": 0,
        "abheben_weg_mm": 0.0,
        "kehren": 0,
        "kehren_mm": 0.0,
        "wackeln_xy": 0,
        "wackeln_z": 0,
        "wackeln_mm": 0.0,
        "gleichlauf_mm": 0.0,
        "gegenlauf_mm": 0.0,
        "voll_mm": 0.0,
        "einweg_rueck": 0,
        "einweg_rueck_mm": 0.0,
        "doppelt_mm": 0.0,
        "eintauchen_voll": 0,
        "eintauchen_tiefe_mm": 0.0,
        "saetze_vorschub": 0,
        "saetze_kurz": 0,
        "rundachse": False,
        "ap_max_mm": 0.0,  # die größte Schnitttiefe (Material über der Fräserform) im Vorschub
        "ap_max_bei": None,
        # Die größte Schnitttiefe, wo der Fräser in voller Breite schneidet (links und rechts
        # Material, „voll“) – je Lage höchstens das ap der Vollnut (nut_bahn.voll_ap; Manuel,
        # 2026-11-28, Hals der T-Nut 14 tief mit Ø 12: „14 tief auf einmal wird er nicht packen“).
        "ap_voll_mm": 0.0,
        "ueber_rohteil_mm": 0.0,  # Arbeitsvorschub ganz über der Oberkante des Rohteils
        "luft_bogen_mm": 0.0,  # Luft im Vorschub, davon auf Bögen (G2/G3)
    }
    zeichnung = []  # (art, a, b): 'schnitt', 'luft', 'frei', 'eil'
    marken = []  # (art, (x, y, z)): 'unnoetig', 'aussen', 'eintauchen', 'eil_material'
    gesehen = set()
    satz_laenge = {}
    doppelt_je_satz = {}  # Satz -> [Länge im Vorschub, davon schon einmal gefahren]
    letzte_s = None  # das letzte Schnittstück (a, b)
    link = []  # Stücke seit dem letzten Schnitt
    knick = []  # Vorzeichen der letzten Knicke (XY) in einer Folge kurzer Sätze
    knick_z = []
    vor_dir = None
    haupt_dir = None
    drehung = 0.0  # Grad, seit der letzten langen Richtung (Kehren: links oder rechts herum)
    letzte_kehre = 0  # so herum kehrte er zuletzt (+1 links, −1 rechts)
    # Jedes Stück der Reihe nach: (Art, Länge, a, b, aus Bogen, Satz, Index in `zeichnung`) – Art
    # 'eil', 'frei', 'schnitt', 'teil' (am Fertigteil) oder 'luft' (_luft_zaehlen).
    stuecke = []
    oben_rohteil = oben
    weite = r + RAND
    for a, b, s, aus_bogen, rund in _schritte(op.Path.Commands):
        if rund:
            z["rundachse"] = True
        laenge = math.dist(a, b)
        if laenge < 1e-9:
            continue
        if s.eilgang:
            art = "eil"
        elif s.vorschub > 1.2 * vf and vf > 0:
            art = "frei"
        else:
            art = "vor"
        if art == "vor" and not aus_bogen:
            satz_laenge[s.satz] = satz_laenge.get(s.satz, 0.0) + laenge
        material = am_teil = False
        links = rechts = tiefe = 0.0
        ap_stueck = 0.0
        if not z["rundachse"]:
            for ta, tb in _stuecke_teilen(a, b):
                m, t_, li, re_, ti, ap = _stueck(f, ta, tb, form, abtragen=True)
                ap_stueck = max(ap_stueck, ap)
                if art == "vor" and ap > z["ap_max_mm"]:
                    z["ap_max_mm"] = ap
                    z["ap_max_bei"] = [round(v, 2) for v in tb]
                material |= m
                am_teil |= t_
                links += li
                rechts += re_
                tiefe = max(tiefe, ti)
        if art == "eil":
            z["eilgang_mm"] += laenge
            if material:
                z["eilgang_im_material_mm"] += laenge
                marken.append(("eil_material", b))
                z.setdefault("eil_material_stellen", []).append(
                    [round(v, 2) for v in (*a, *b)] + [round(_hoechstes(f, a, b, r), 2)]
                )
            zeichnung.append(("eil", a, b))
        elif art == "frei":
            z["frei_mm"] += laenge
            if material:
                z["frei_im_material_mm"] += laenge
                marken.append(("frei_material", b))
                z.setdefault("frei_material_stellen", []).append(
                    [round(v, 2) for v in (*a, *b)] + [round(ap_stueck, 2), s.satz]
                )
            elif not am_teil:
                z["frei_luft_mm"] += laenge
            zeichnung.append(("frei", a, b))
        else:
            if material:
                z["schnitt_mm"] += laenge
                zeichnung.append(("schnitt", a, b))
            elif am_teil:
                z["am_teil_mm"] += laenge
                zeichnung.append(("schnitt", a, b))
            else:
                # Gezählt erst am Ende (_luft_zaehlen): eine kurze Lücke zwischen zwei Schnitten
                # ist Schnitt.
                zeichnung.append(("luft", a, b))
            stuecke.append(
                ("schnitt" if material else "teil" if am_teil else "luft", laenge, a, b,
                 aus_bogen, s.satz, len(zeichnung) - 1)
            )  # fmt: skip
            schl = tuple(
                sorted((tuple(round(v / 0.05) for v in a), tuple(round(v / 0.05) for v in b)))
            )
            if laenge > 0.2:
                doppelt_je_satz.setdefault(s.satz, [0.0, 0.0])[0] += laenge
                if schl in gesehen:
                    doppelt_je_satz[s.satz][1] += laenge
                else:
                    gesehen.add(schl)
            if material:
                gesamt = links + rechts
                if gesamt > 1e-3 and math.hypot(b[0] - a[0], b[1] - a[1]) > 0.05:
                    rechts_anteil = rechts / gesamt
                    gleich = rechts_anteil if m3 else 1.0 - rechts_anteil
                    if gleich > 0.8:
                        z["gleichlauf_mm"] += laenge
                    elif gleich < 0.2:
                        z["gegenlauf_mm"] += laenge
                    else:
                        z["voll_mm"] += laenge
                        z["ap_voll_mm"] = max(z["ap_voll_mm"], ap_stueck)
                if tiefe > 0.5 and not bohrzyklen and not form.kugel:
                    z["eintauchen_voll"] += 1
                    z["eintauchen_tiefe_mm"] += tiefe
                    marken.append(("eintauchen", b))
        if art != "vor":
            stuecke.append((art, laenge, a, b, aus_bogen, s.satz, len(zeichnung) - 1))
        # Ein Stück im Arbeitsvorschub gehört zur Bahn (auch in der Luft); Eilgang und Freivorschub
        # sind der Weg dazwischen.
        schnitt = art == "vor"
        if schnitt:
            # Abheben, Einweg-Rückfahrt: was zwischen dem letzten Schnitt und diesem lag.
            if letzte_s is not None and link:
                von, nach = letzte_s[1], a
                oben = max(max(la[2], lb[2]) for _art, la, lb in link)
                if oben > max(von[2], nach[2]) + HEBT:
                    z["abheben"] += 1
                    weg = sum(math.dist(la, lb) for _art, la, lb in link)
                    z["abheben_weg_mm"] += weg
                    z.setdefault("abheben_stellen", []).append(
                        [round(v, 1) for v in (*von, *nach, oben)]
                    )
                    if _frei_gerade(f, von, nach, weite):
                        z["abheben_unnoetig"] += 1
                        marken.append(("unnoetig", von))
                    else:
                        hinauf = oben - max(von[2], nach[2])
                        ueber = 2 * hinauf + math.hypot(nach[0] - von[0], nach[1] - von[1])
                        if _aussen(f, von, nach, weite, 2.5 * ueber) is not None:
                            z["abheben_aussen_herum"] += 1
                            marken.append(("aussen", von))
                # Einweg: zurück, und weiter in dieselbe Richtung wie vorher.
                rx, ry = nach[0] - von[0], nach[1] - von[1]
                rl = math.hypot(rx, ry)
                d_vor = (letzte_s[1][0] - letzte_s[0][0], letzte_s[1][1] - letzte_s[0][1])
                d_nach = (b[0] - a[0], b[1] - a[1])
                lv, ln = math.hypot(*d_vor), math.hypot(*d_nach)
                if rl > max(EINWEG_MIN, 3 * r) and lv > 0.05 and ln > 0.05:
                    gleich = (d_vor[0] * d_nach[0] + d_vor[1] * d_nach[1]) / (lv * ln)
                    zurueck = (d_vor[0] * rx + d_vor[1] * ry) / (lv * rl)
                    if gleich > 0.95 and zurueck < -0.7:
                        z["einweg_rueck"] += 1
                        z["einweg_rueck_mm"] += rl
            link = []
            # Kehren und Wackeln (XY-Richtung und Z) über die Schnittstücke.
            dxy = (b[0] - a[0], b[1] - a[1])
            lxy = math.hypot(*dxy)
            if lxy > 0.05:
                winkel = None
                if vor_dir is not None:
                    c = (vor_dir[0] * dxy[0] + vor_dir[1] * dxy[1]) / lxy
                    kreuz = (vor_dir[0] * dxy[1] - vor_dir[1] * dxy[0]) / lxy
                    winkel = math.degrees(math.atan2(kreuz, c))
                    drehung += winkel
                if lxy >= KEHR_LANG:
                    # Kehren gegen die letzte lange Richtung: Ein kurzer Querschritt dazwischen
                    # (Zickzack mit Zeilenvorschub) verdeckt die Umkehr sonst.
                    if haupt_dir is not None:
                        ch = (haupt_dir[0] * dxy[0] + haupt_dir[1] * dxy[1]) / lxy
                        if ch < UMKEHR:
                            # Hin und her nur, wenn er anders herum kehrt als zuletzt oder auf
                            # der Stelle (fast 180° in einem Knick): Ein Umlauf um ein Langloch
                            # kehrt an jedem Ende gleich herum – an platte_langloecher zählte
                            # die Wendel im Langloch 16× „Zickzack“ (Durchsicht 2026-11-28).
                            vz = 1 if drehung > 0 else -1
                            stelle = winkel is not None and abs(winkel) > 150.0
                            if stelle or vz != letzte_kehre:
                                z["kehren"] += 1
                                z["kehren_mm"] += laenge
                            letzte_kehre = vz
                    haupt_dir = (dxy[0] / lxy, dxy[1] / lxy)
                    drehung = 0.0
                if winkel is not None:
                    if laenge < WACKEL_KURZ and not aus_bogen and abs(winkel) > WACKEL_WINKEL:
                        knick.append((1 if winkel > 0 else -1, laenge))
                        if len(knick) >= 3 and knick[-1][0] != knick[-2][0] != knick[-3][0]:
                            z["wackeln_xy"] += 1
                            z["wackeln_mm"] += laenge
                    else:
                        knick = []
                vor_dir = (dxy[0] / lxy, dxy[1] / lxy)
            dz = b[2] - a[2]
            if laenge < WACKEL_KURZ and not aus_bogen and abs(dz) > 0.01:
                knick_z.append(1 if dz > 0 else -1)
                if len(knick_z) >= 3 and knick_z[-1] != knick_z[-2] != knick_z[-3]:
                    z["wackeln_z"] += 1
                    if not (knick and knick[-1][1] == laenge):
                        z["wackeln_mm"] += laenge
            else:
                knick_z = []
            letzte_s = (a, b)
        else:
            link.append((art, a, b))
            if art == "eil":
                vor_dir = haupt_dir = None
                knick, knick_z = [], []
    _luft_zaehlen(z, stuecke, zeichnung, oben_rohteil)
    # Doppelt: nur Sätze, die zum größten Teil (DOPPELT_ANTEIL) schon einmal gefahren waren – eine
    # Bahn zweimal programmiert. Zwei Bögen, die sich berühren (der Halbkreis von Ring zu Ring
    # in „Bohrung fräsen“ liegt an seinen Enden auf 7 mm innerhalb 0,05 mm am Ring), sind es nicht:
    # am Flansch zählte das 330 mm „doppelt gefahren“ (Bahn-Durchsicht 2026-11-28).
    z["doppelt_mm"] = sum(
        d for alle_, d in doppelt_je_satz.values() if alle_ > 0 and d >= DOPPELT_ANTEIL * alle_
    )
    z["saetze_vorschub"] = len(satz_laenge)
    z["saetze_kurz"] = sum(1 for v in satz_laenge.values() if v < KURZ)
    return z, (zeichnung, marken)


def _luft_zaehlen(z, stuecke, zeichnung, oben):
    """Luft im Vorschub aus den Stücken (op_ansehen): Eine Lücke ohne Material zwischen zwei
    Schnitten, höchstens LUECKE lang, zählt als Schnitt – so kurz kann kein Fräser schneller
    fahren (freiwege beschleunigt erst ab 5 mm), und meist ist es keine: Das Raster 0,5 mm sieht
    einen Span schmaler als eine Zelle nur, wo ein Knoten in ihm liegt. Bis 0.404.0 zählte so am
    Flansch die Bohrung Ø 50 (Ringe mit ae 0,6, je 10 mm tief) 2,5 m „Luft“ – je Sehne 0,5 mm traf
    der neue Span ein bis drei Knoten oder keinen (nachgesehen 2026-11-28). Dazu die Läufe in der
    Luft (ab 5 mm, die längsten acht), die Luft auf Bögen und über dem Rohteil (`oben`)."""
    n = len(stuecke)
    i = 0
    while i < n:
        if stuecke[i][0] != "luft":
            i += 1
            continue
        j = i
        while j < n and stuecke[j][0] == "luft":
            j += 1
        laenge = sum(s[1] for s in stuecke[i:j])
        if i > 0 and j < n and stuecke[i - 1][0] == stuecke[j][0] == "schnitt" and laenge <= LUECKE:
            for k in range(i, j):
                art, lg, a, b, bg, satz, zi = stuecke[k]
                stuecke[k] = ("schnitt", lg, a, b, bg, satz, zi)
                zeichnung[zi] = ("schnitt", a, b)
                z["schnitt_mm"] += lg
        i = j
    laeufe = []
    lauf = None  # [von, Länge, bis]
    for art, laenge, a, b, aus_bogen, satz, _zi in stuecke:
        if art != "luft":
            if lauf is not None and lauf[1] >= 5.0:
                laeufe.append((round(lauf[1], 1), [round(v, 1) for v in lauf[0]],
                               [round(v, 1) for v in lauf[2]], satz))  # fmt: skip
            lauf = None
            continue
        z["luft_mm"] += laenge
        if aus_bogen:
            z["luft_bogen_mm"] += laenge
        if oben is not None and min(a[2], b[2]) > oben + 0.05:
            z["ueber_rohteil_mm"] += laenge
        if lauf is None:
            lauf = [a, 0.0, b]
        lauf[1] += laenge
        lauf[2] = b
    if lauf is not None and lauf[1] >= 5.0:
        laeufe.append((round(lauf[1], 1), [round(v, 1) for v in lauf[0]],
                       [round(v, 1) for v in lauf[2]], None))  # fmt: skip
    z["luft_laeufe"] = sorted(laeufe, key=lambda e: e[0], reverse=True)[:8]
    z["luft_laeufe_anzahl"] = len(laeufe)


def urteil(z):
    """Die Schwellen, die die Operation überschreitet (Texte)."""
    s = SCHWELLEN
    auf = []
    arbeit = z["schnitt_mm"] + z["am_teil_mm"] + z["luft_mm"]
    if z["abheben_unnoetig"] >= s["abheben_unnoetig"]:
        auf.append(f"{z['abheben_unnoetig']}× unnötig abgehoben (von {z['abheben']})")
    if arbeit and z["luft_mm"] / arbeit > s["luft_anteil"] and z["luft_mm"] > s["luft_mm"]:
        auf.append(f"Luft im Vorschub {z['luft_mm']:.0f} mm ({100 * z['luft_mm'] / arbeit:.0f} %)")
    if z["eilgang_im_material_mm"] > s["eilgang_im_material_mm"]:
        auf.append(f"EILGANG IM MATERIAL {z['eilgang_im_material_mm']:.1f} mm")
    if z["frei_im_material_mm"] > s["frei_im_material_mm"]:
        auf.append(f"Freivorschub im Material {z['frei_im_material_mm']:.1f} mm")
    seitlich = z["gleichlauf_mm"] + z["gegenlauf_mm"]
    if (
        seitlich
        and z["gegenlauf_mm"] / seitlich > s["gegenlauf_anteil"]
        and z["gegenlauf_mm"] > s["gegenlauf_mm"]
    ):
        auf.append(
            f"Gegenlauf {z['gegenlauf_mm']:.0f} mm ({100 * z['gegenlauf_mm'] / seitlich:.0f} %)"
        )
    if arbeit and z["wackeln_mm"] / arbeit > s["wackeln_anteil"]:
        auf.append(f"Wackeln {z['wackeln_mm']:.0f} mm ({100 * z['wackeln_mm'] / arbeit:.0f} %)")
    if arbeit and z["kehren"] >= s["kehren"] and 1000 * z["kehren"] / arbeit > s["kehren_je_m"]:
        auf.append(f"Zickzack: {z['kehren']}× gekehrt ({1000 * z['kehren'] / arbeit:.0f} je m)")
    if z["einweg_rueck"] >= s["einweg_rueck"]:
        auf.append(f"{z['einweg_rueck']}× zurück an den Anfang ({z['einweg_rueck_mm']:.0f} mm)")
    if z["doppelt_mm"] > s["doppelt_mm"]:
        auf.append(f"doppelt gefahren {z['doppelt_mm']:.0f} mm")
    if z["eintauchen_voll"] >= s["eintauchen_voll"]:
        auf.append(
            f"{z['eintauchen_voll']}× senkrecht ins Volle ({z['eintauchen_tiefe_mm']:.1f} mm)"
        )
    return auf


FARBE = {"schnitt": "#1f5fbf", "luft": "#ff8c00", "frei": "#2ca02c", "eil": "#d62728"}


def zeichnen(pfad, titel, zeichnung, marken, kasten, soll_feld, unterzeile="", vorher=None):
    """Drei Ansichten: von oben (XY), von vorn (XZ), von der Seite (YZ)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection

    x0, x1, y0, y1, z0, z1 = kasten
    fig = plt.figure(figsize=(17, 10))
    gs = fig.add_gridspec(2, 2, width_ratios=[max(x1 - x0, 1), max(y1 - y0, 1)],
                          height_ratios=[max(y1 - y0, 1), max(z1 - z0, 1) + 10],
                          left=0.04, right=0.72, top=0.92, bottom=0.05)  # fmt: skip
    ax_oben = fig.add_subplot(gs[0, 0])
    ax_vorn = fig.add_subplot(gs[1, 0], sharex=ax_oben)
    ax_seite = fig.add_subplot(gs[1, 1], sharey=ax_vorn)
    if soll_feld is not None:
        fx, fy, soll = soll_feld
        bild = np.where(np.isfinite(soll), soll, np.nan).T
        ax_oben.imshow(bild, origin="lower", extent=(fx[0], fx[-1], fy[0], fy[-1]), cmap="Greys",
                       alpha=0.5, aspect="equal", interpolation="nearest",
                       vmin=z0 - 0.5 * (z1 - z0), vmax=z1)  # fmt: skip
        with np.errstate(invalid="ignore"):
            s = np.where(np.isfinite(soll), soll, -np.inf)
            vorn = s.max(axis=1)
            seite = s.max(axis=0)
        if vorher is not None:
            with np.errstate(invalid="ignore"):
                dick = np.where(np.isfinite(vorher) & (vorher > np.where(np.isfinite(soll), soll,
                                                                         -np.inf) + 0.3),
                                1.0, np.nan).T  # fmt: skip
            ax_oben.imshow(dick, origin="lower", extent=(fx[0], fx[-1], fy[0], fy[-1]),
                           cmap="Oranges", vmin=0, vmax=4, alpha=0.35, aspect="equal",
                           interpolation="nearest")  # fmt: skip
            with np.errstate(invalid="ignore"):
                v = np.where(np.isfinite(vorher), vorher, -np.inf)
            ok = np.isfinite(v.max(axis=1))
            ax_vorn.step(fx[ok], v.max(axis=1)[ok], where="mid", color="#8c564b", lw=0.7, ls=":")
            ok = np.isfinite(v.max(axis=0))
            ax_seite.step(fy[ok], v.max(axis=0)[ok], where="mid", color="#8c564b", lw=0.7, ls=":")
        ok = np.isfinite(vorn)
        ax_vorn.fill_between(fx[ok], z0, vorn[ok], color="0.75", alpha=0.6, step="mid")
        ok = np.isfinite(seite)
        ax_seite.fill_betweenx([0], 0, 0)
        ax_seite.fill_between(fy[ok], z0, seite[ok], color="0.75", alpha=0.6, step="mid")
    for ax, (u0, u1, v0, v1) in (
        (ax_oben, (x0, x1, y0, y1)),
        (ax_vorn, (x0, x1, z0, z1)),
        (ax_seite, (y0, y1, z0, z1)),
    ):
        ax.add_patch(plt.Rectangle((u0, v0), u1 - u0, v1 - v0, fill=False, color="0.3", lw=1.2))
    for art, breite, stil in (("eil", 0.5, "--"), ("frei", 0.6, "-"), ("schnitt", 0.5, "-"),
                              ("luft", 0.9, "-")):  # fmt: skip
        st = [(a, b) for k, a, b in zeichnung if k == art]
        if not st:
            continue
        for ax, (i, j) in ((ax_oben, (0, 1)), (ax_vorn, (0, 2)), (ax_seite, (1, 2))):
            lc = LineCollection([((a[i], a[j]), (b[i], b[j])) for a, b in st], colors=FARBE[art],
                                linewidths=breite, linestyles=stil, alpha=0.85)  # fmt: skip
            ax.add_collection(lc)
    for art, farbe, zeichen in (("unnoetig", "#9b30ff", "o"), ("aussen", "#e377c2", "s"),
                                ("eintauchen", "#000000", "v"),
                                ("eil_material", "#ff0000", "X"),
                                ("frei_material", "#00aa00", "X")):  # fmt: skip
        p = [m for k, m in marken if k == art]
        if p:
            ax_oben.scatter([q[0] for q in p], [q[1] for q in p], s=18, c=farbe, marker=zeichen)
            ax_vorn.scatter([q[0] for q in p], [q[2] for q in p], s=18, c=farbe, marker=zeichen)
    alle = [a for _k, a, _b in zeichnung] + [b for _k, _a, b in zeichnung]
    if alle:
        arr = np.array(alle)
        lo, hi = arr.min(axis=0), arr.max(axis=0)
    else:
        lo, hi = np.array([x0, y0, z0]), np.array([x1, y1, z1])
    rx = (min(lo[0], x0) - 3, max(hi[0], x1) + 3)
    ry = (min(lo[1], y0) - 3, max(hi[1], y1) + 3)
    rz = (min(lo[2], z0) - 3, max(hi[2], z1) + 3)
    ax_oben.set_xlim(*rx)
    ax_oben.set_ylim(*ry)
    ax_vorn.set_ylim(*rz)
    ax_seite.set_xlim(*ry)
    ax_oben.set_aspect("equal", adjustable="box")
    ax_oben.set_title("von oben (X/Y)", fontsize=9)
    ax_vorn.set_title("von vorn (X/Z)", fontsize=9)
    ax_seite.set_title("von der Seite (Y/Z)", fontsize=9)
    for ax in (ax_oben, ax_vorn, ax_seite):
        ax.grid(alpha=0.2)
        ax.tick_params(labelsize=7)
    import textwrap

    zeilen = []
    for z_ in unterzeile.split("\n"):
        zeilen += textwrap.wrap(z_, 52) or [""]
    legende = ("blau Schnitt · orange Luft im Vorschub · grün Freivorschub · rot -- Eilgang\n"
               "● violett unnötig abgehoben · ■ rosa außen herum ginge · ▼ ins Volle · ✕ Eilgang"
               " im Material")  # fmt: skip
    fig.text(0.74, 0.92, "\n".join(zeilen), va="top", ha="left", fontsize=8.5, family="monospace")
    fig.text(0.04, 0.005, legende, va="bottom", ha="left", fontsize=8)
    fig.suptitle(titel, fontsize=11)
    fig.savefig(pfad, dpi=90)
    plt.close(fig)


def _feld_fuer(job):
    """Das Rohteil von oben (materialstand) und das Fertigteil (freiwege.fertigteil_hoehen)."""
    from camaddon import freiwege as fw
    from camaddon import materialstand as mst

    stand = mst._rohteil(job, "durchsicht")
    if stand is None:
        return None
    q = stand.quader
    soll = fw.fertigteil_hoehen(job, q)
    f = _Feld(q.x, q.y, q.h.copy(), soll)
    bb = job.Stock.Shape.BoundBox
    kasten = (bb.XMin, bb.XMax, bb.YMin, bb.YMax, bb.ZMin, bb.ZMax)
    return f, kasten


def _zeile(name, z, auf):
    arbeit = z["schnitt_mm"] + z["am_teil_mm"] + z["luft_mm"]
    seitlich = z["gleichlauf_mm"] + z["gegenlauf_mm"]
    return (
        f"{name}: Schnitt {z['schnitt_mm']:.0f} + am Teil {z['am_teil_mm']:.0f} mm, Luft im "
        f"Vorschub {z['luft_mm']:.0f} mm ({100 * z['luft_mm'] / arbeit if arbeit else 0:.0f} %), "
        f"Freivorschub {z['frei_mm']:.0f} (Luft {z['frei_luft_mm']:.0f}, im Material "
        f"{z['frei_im_material_mm']:.0f}), Eilgang {z['eilgang_mm']:.0f} (im Material "
        f"{z['eilgang_im_material_mm']:.1f}); abheben {z['abheben']} (unnötig "
        f"{z['abheben_unnoetig']}, außen herum {z['abheben_aussen_herum']}, "
        f"{z['abheben_weg_mm']:.0f} mm); kehren {z['kehren']} "
        f"({1000 * z['kehren'] / arbeit if arbeit else 0:.0f}/m); wackeln {z['wackeln_mm']:.0f} mm "
        f"(xy {z['wackeln_xy']}, z {z['wackeln_z']}); Gleichlauf {z['gleichlauf_mm']:.0f} / "
        f"Gegenlauf {z['gegenlauf_mm']:.0f} mm "
        f"({100 * z['gegenlauf_mm'] / seitlich if seitlich else 0:.0f} %), voll {z['voll_mm']:.0f};"
        f" Einweg-Rück {z['einweg_rueck']} ({z['einweg_rueck_mm']:.0f} mm); doppelt "
        f"{z['doppelt_mm']:.0f} mm; eintauchen ins Volle {z['eintauchen_voll']} "
        f"({z['eintauchen_tiefe_mm']:.1f} mm); Sätze {z['saetze_vorschub']}, kürzer 1 mm "
        f"{z['saetze_kurz']}; Luft auf Bögen {z['luft_bogen_mm']:.0f} mm; tiefster Schnitt "
        f"{z['ap_max_mm']:.1f} mm (voll {z['ap_voll_mm']:.1f} mm); über dem Rohteil "
        f"{z['ueber_rohteil_mm']:.0f} mm"
        + (" [Rundachse: kein Materialstand]" if z["rundachse"] else "")
        + (("  AUFFÄLLIG: " + "; ".join(auf)) if auf else "")
    )


def _ist_job(o):
    return hasattr(o, "Operations") and hasattr(o, "Stock") and hasattr(o, "Model")


def job_ansehen(job, ordner, praefix=""):
    """Sieht jede Operation des Jobs an; schreibt Bilder, durchsicht.json und durchsicht.txt."""
    from camaddon import vierachs_schlichten as vs

    os.makedirs(ordner, exist_ok=True)
    feld = _feld_fuer(job)
    ergebnis = []
    if feld is None:
        return ergebnis
    f, kasten = feld
    for nr, op in enumerate(operationen_von(job), 1):
        if not getattr(op, "Active", True) or not hasattr(op, "Path"):
            continue
        tc = getattr(op, "ToolController", None)
        form = vs.form_des_controllers(tc) if tc is not None else None
        if form is None:
            continue
        vf = float(tc.HorizFeed.Value) if tc is not None else 0.0
        m3 = str(getattr(tc, "SpindleDir", "Forward")) != "Reverse"
        bohr = any(c.Name.upper().lstrip("G0") in ("81", "82", "83", "73", "84", "85", "86")
                   or c.Name.upper() in ("G81", "G82", "G83", "G73", "G84", "G85")
                   for c in op.Path.Commands)  # fmt: skip
        vorher = f.h.copy()
        z, (zeichnung, marken) = op_ansehen(f, op, form, vf, m3=m3, bohrzyklen=bohr, oben=kasten[5])
        auf = urteil(z)
        name = f"{praefix}{nr:02d}_{op.Label}"
        datei = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in name) + ".png"
        zeile = _zeile(op.Label, z, auf)
        text = zeile.replace("; ", "\n").replace(": Schnitt", ":\nSchnitt")
        try:
            zeichnen(os.path.join(ordner, datei), f"{job.Label}: {op.Label} – {tc.Label}",
                     zeichnung, marken, kasten, (f.x, f.y, f.soll) if f.soll is not None else None,
                     text, vorher=vorher)  # fmt: skip
        except Exception as fehler:  # noqa: BLE001
            print("DS bild ging nicht", op.Label, fehler, flush=True)
        ergebnis.append({"op": op.Label, "werkzeug": tc.Label, "bild": datei, "zahlen": z,
                         "auffaellig": auf, "zeile": zeile})  # fmt: skip
        print("DS", zeile, flush=True)
    rest = rest_ansehen(f, kasten, os.path.join(ordner, f"{praefix}rest.png"), job.Label)
    if rest:
        ergebnis.append({"op": "Rest nach dem Job", "werkzeug": "", "bild": f"{praefix}rest.png",
                         "zahlen": rest, "auffaellig": [], "zeile": rest["zeile"]})  # fmt: skip
        print("DS", rest["zeile"], flush=True)
    return ergebnis


def rest_ansehen(f, kasten, pfad, titel):
    """Was nach allen Operationen über dem Fertigteil stehen bleibt (von oben, im Raster 0,5 –
    an steilen Wänden ungenau: dort zählt erst, was mehr als 0,5 mm übersteht)."""
    if f.soll is None:
        return None
    with np.errstate(invalid="ignore"):
        soll = np.where(np.isfinite(f.soll), f.soll, -np.inf)
        h = np.where(np.isfinite(f.h), f.h, -np.inf)
        ueber = np.where(np.isfinite(h) & (h > soll), h - np.maximum(soll, kasten[4]), 0.0)
    viel = ueber > 0.5
    zahlen = {
        "rest_max_mm": float(ueber.max()) if ueber.size else 0.0,
        "rest_flaeche_cm2": float(viel.sum()) * f.schritt**2 / 100.0,
        "rest_volumen_cm3": float(ueber[viel].sum()) * f.schritt**2 / 1000.0,
    }
    zahlen["zeile"] = (
        f"Rest nach dem Job: höchstens {zahlen['rest_max_mm']:.1f} mm über dem Fertigteil, "
        f"{zahlen['rest_flaeche_cm2']:.1f} cm² mit mehr als 0,5 mm "
        f"({zahlen['rest_volumen_cm3']:.2f} cm³)"
    )
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(9, 7))
        bild = np.where(viel, ueber, np.nan).T
        ax.imshow(np.where(np.isfinite(soll), soll, np.nan).T, origin="lower", cmap="Greys",
                  alpha=0.4, extent=(f.x[0], f.x[-1], f.y[0], f.y[-1]))  # fmt: skip
        m = ax.imshow(bild, origin="lower", cmap="autumn_r", vmin=0.5,
                      vmax=max(2.0, zahlen["rest_max_mm"]),
                      extent=(f.x[0], f.x[-1], f.y[0], f.y[-1]))  # fmt: skip
        fig.colorbar(m, ax=ax, label="mm über dem Fertigteil")
        ax.set_title(f"{titel}: {zahlen['zeile']}", fontsize=8)
        fig.savefig(pfad, dpi=90)
        plt.close(fig)
    except Exception as fehler:  # noqa: BLE001
        print("DS restbild ging nicht", fehler, flush=True)
    return zahlen


def dokument_ansehen(doc, ordner):
    alle = []
    for k, job in enumerate([o for o in doc.Objects if _ist_job(o)], 1):
        alle.append({"job": job.Label, "ops": job_ansehen(job, ordner, praefix=f"j{k}_")})
    with open(os.path.join(ordner, "durchsicht.json"), "w", encoding="utf-8") as fh:
        json.dump(alle, fh, ensure_ascii=False, indent=1)
    with open(os.path.join(ordner, "durchsicht.txt"), "w", encoding="utf-8") as fh:
        for j in alle:
            fh.write(f"== {j['job']}\n")
            fh.writelines(o["zeile"] + "\n" for o in j["ops"])
    return alle


def _haupt():
    import FreeCAD

    pfad = os.environ["DS_JOB"]
    ordner = os.environ["DS_AUS"]
    doc = FreeCAD.openDocument(pfad)
    dokument_ansehen(doc, ordner)
    FreeCAD.closeDocument(doc.Name)
    print("OK durchsicht")


if __name__ == "__main__" and os.environ.get("DS_JOB"):
    _haupt()
