# SPDX-License-Identifier: LGPL-2.1-or-later
"""Rundgewinde außen fräsen – an der Drehmaschine mit C und angetriebenem Werkzeug (W-043).

Manuel, 2026-11-21, an seinem Probeteil (Ø 110 × 100, Rundgewinde Steigung 5): „erst die rundung
3 tief .. dann müssen wir irgendwie in einzelschritten die rundungen an den oberkanten herstellen
... es gibt auch radien fräser .. aber es muss nicht nur mit radien fräsern funktionieren sondern
auch mit kugelfräsern und dann in einzelschritten ... hinten wird dann abgestochen ... und muss
3 mm (einstellbar) drüber gefertigt werden damit man abstechen kann“.

Ein Gewinde ist eine Wendel mit gleichem Profil in jedem Gang. Darum rechnet alles hier im
Längsschnitt (u quer zur Nutmitte längs der Achse, r von der Achse): Jede Bahn ist eine Wendel
mit fester Lage (u, r) der Spitze, und was sie am Teil macht, ist überall dasselbe – das Profil
eines Gangs genügt, die Nachbargänge liegen um die Teilung daneben. Das ist genau, solange das
Werkzeug radial steht (an der CLX gibt es keine Schwenkachse): Ein Drehkörper um die radiale
Achse schneidet im Längsschnitt durch seine Achse genau sein Profil, quer dazu höher (die
Wendel ist bei Ø 110 und Steigung 5 nur 0,8° geneigt – das verschiebt die Fläche um weniger als
1 µm, nachgerechnet in tests/test_rundgewinde.py gegen das Netz).

- erkennen(): Schnitte des Modells mit Ebenen durch die Achse (OpenCascade, genau wie die
  Geometrie, kein Netz): Je Winkel liegen die Nutmitten auf a0 + p · (φ / 360 + n / Gänge); durch
  alle Mitten aller Winkel und Gänge eine Ausgleichsrechnung – die Steigung auf weit unter
  0,001 mm (an Manuels Teil gemessen, siehe Bericht P-2026-11-21-07). Bis dahin fand das Netz
  (vierachs_wendel) 4,970 statt 5,000 – über 20 Gänge 0,6 mm Versatz. Dazu das Profil eines
  Gangs als dichter Streckenzug.
- rundung(): Schritt 1 – der Kugelfräser mittig durch die Wendel in Tiefenstufen (ap), dann der
  Grund fertig: mit der passenden Kugel eine Bahn, mit einer kleineren mehrere nebeneinander, so
  weit auseinander, dass höchstens die Kammhöhe stehen bleibt (vierachs_wendel.kamm).
- kanten(): Schritt 2 – die gerundeten Oberkanten: mit dem Radienfräser je Kante eine Bahn
  (so gestellt, dass sein Viertelkreis die Rundung trifft, gegen das Profil nachgerechnet), oder
  mit der Kugel in Einzelschritten um die Rundung herum nach der Kammhöhe.
- abweichung(): Rest und Eindringen gegen das Profil des Teils.
- bahn(): die Wendelbahnen als vierachs_bahn.Schlichtbahn – vorn in der Luft vor der Stirn
  (Anlauf im Freivorschub), hinten um den Überlauf in die Stange, mit demselben Profil weiter.

Läuft ohne Oberfläche.
"""

import contextlib
import math
from dataclasses import dataclass, field
from types import SimpleNamespace

import numpy as np

from . import einheiten
from .sprache import tr

KUGEL = "kugel"  # Weg für die Kanten: Kugelfräser in Einzelschritten
RADIENFRAESER = "radienfraeser"  # Weg für die Kanten: je Kante eine Bahn mit dem Radienfräser
WEGE = (RADIENFRAESER, KUGEL)

SCHNITTE = 6  # Ebenen durch die Achse – 12 Winkel je 30°: bis 5 Gänge eindeutig (Schritt < ½)
DISKRET = 0.0002  # mm – so genau werden die Kanten der Schnitte in Punkte gelegt
RASTER = 0.005  # mm – längs: so fein liegt das Profil je Winkel (für die Nutmitten)
TIEFE_MINDESTENS = 0.5  # mm unter dem Außenradius: dort ist Nut (wie vierachs_wendel)
GAENGE_HOECHSTENS = 4
# So weit dürfen die Nutmitten von der ausgeglichenen Wendel abweichen (mm): mehr ist kein
# Gewinde mit fester Steigung. An Manuels Teil 0,0001 (Bericht P-2026-11-21-07).
STREUUNG_HOECHSTENS = 0.02
# Gewinde: Die Gänge liegen dicht – zwischen zweien höchstens so viel Steg, wie die Nut oben
# breit ist. Eine Wendelnut mit breitem Steg (W-030, Manuels Teil Steigung 60, R 11) bleibt bei
# „der Wendel nach“.
STEG_ANTEIL = 1.0
PROFIL_SCHRITT = 0.005  # mm – so dicht liegen die Punkte des Profils eines Gangs
KONVEX = 0.05  # 1/mm – stärker gekrümmt (Radius unter 20 mm) zählt als gerundete Kante
SCHARF = 0.1  # mm – kleiner ist der Radius einer gerundeten Kante nicht: dann ist sie scharf
# mm – über so viel Weg längs des Profils zählt die Krümmung: Das Profil aus dem Schnitt ist ein
# Streckenzug (Ecken alle etwa 0,04 mm auf der Rundung R 0,5), seine Krümmung sonst nur Spitzen.
KRUEMMUNG_WEG = 0.05
SPIEL = 0.0005  # mm – so weit bleibt jede Bahn über dem Profil (Rundung der Rechnung)
# mm – so viel darf der Fräser seitlich an einer Wand nehmen: So genau ist das Modell. An Manuels
# Teil weichen die Gänge bis 0,011 voneinander ab (OpenCascade nähert die Wendel als B-Spline an),
# und die Kugel Ø 4 in der Nut R 2 klemmte sonst 0,05 über dem Grund an einer Unebenheit von
# 0,005 knapp unter dem Äquator (Bericht P-2026-11-21-07).
EINTAUCHEN = 0.002
TOLERANZ = 0.01  # mm – so viel Rest gilt als fertig (Grund, Kante)
SCHRITT_GRAD = 90.0  # Grad zwischen zwei Punkten der Wendel (wie vierachs_bahn.HOECHSTENS_GRAD)
KAMMHOEHE = 0.02  # mm – wie beim Rundum schlichten (vierachs_schlichten.KAMMHOEHE)
UEBERLAUF = 3.0  # mm – so weit hinter dem Teilende ist das Profil noch fertig (Abstechen)
SICHERHEIT = 2.0  # mm – so weit vor der Stange beginnt die Bahn in der Luft


@dataclass(eq=False)
class Gewinde:
    """Ein erkanntes Gewinde. Die Nutmitte von Gang g liegt bei a = a0 + steigung · φ / 360° +
    g · teilung (φ in Grad im Rahmen vierachs_huelle.rahmen) – wie vierachs_wendel.Wendel."""

    steigung: float  # mm je Umdrehung, mit Vorzeichen (rechtsgängig um +längs: positiv)
    a0: float
    gaenge: int
    r_aussen: float  # mm – der Außenradius des Gewindes (die Kuppen)
    tiefe: float  # mm unter dem Außenradius
    breite: float  # mm – die Nut oben (knapp unter dem Außenradius)
    profil: np.ndarray  # (n, 2): (u, r) eines Gangs von −teilung/2 bis +teilung/2, dicht
    teil_hinten: float  # a des Teils am Ende zum Futter (die Abstechseite)
    teil_vorne: float  # a der Stirn
    streuung: float = 0.0  # mm – so weit liegen die Nutmitten neben der ausgeglichenen Wendel
    profil_streuung: float = 0.0  # mm – so weit weicht das Profil der Gänge voneinander ab
    durchgehend: bool = True  # die Nut läuft vorn und hinten aus dem Teil heraus
    mitten: int = 0  # so viele Nutmitten trugen die Ausgleichsrechnung

    @property
    def teilung(self):
        """Abstand längs zwischen zwei Gängen (mm)."""
        return abs(self.steigung) / self.gaenge

    def mitte_bei(self, a_nah, winkel=0.0):
        """a der Nutmitte am Winkel `winkel` (Grad), die `a_nah` am nächsten liegt."""
        basis = self.a0 + self.steigung * winkel / 360.0
        return basis + self.teilung * round((a_nah - basis) / self.teilung)

    @property
    def drehung(self):
        """So läuft φ, wenn a von vorn nach hinten fällt (wie vierachs_bahn._wendel_drehung)."""
        return -1 if self.steigung > 0 else 1


def _mm(wert):
    """„4,2 mm“ – ein Maß für einen Satz im gezeigten Maßsystem."""
    return f"{einheiten.text(wert, einheiten.LAENGE)} {einheiten.einheit(einheiten.LAENGE)}"


# --- Erkennen -------------------------------------------------------------------------------


def erkennen_verteilt(form, laengs, radial):
    """erkennen() mit den Schnitten auf den Nebenrechnern (je einer je Ebene, die Form einmal je
    Arbeiter); ohne Nebenrechner hier. An Manuels Teil schneidet eine Ebene 0,5 s – sechs davon
    im Fenster standen 3 s."""
    import FreeCAD

    from . import nebenrechner as nr

    winkel = schnitt_winkel()
    daten = schnitte_im_kern(form, laengs, radial, winkel)
    if daten is not None:
        return aus_schnitten(daten)
    pool = nr.pool()
    if pool.verfuegbar() and pool.anzahl >= 2:
        try:
            form_n = nr.form_gemeinsam(pool, form)
            auftraege = [
                pool.auftrag("rundgewinde", "schnitte", form_n, tuple(laengs), tuple(radial), [w])
                for w in winkel
            ]
            teile = pool.warten(auftraege, zwischendurch=nr.ereignisse_ohne_eingaben)
            return aus_schnitten([s for teil in teile for s in teil])
        except (nr.Fehler, nr.NichtVerfuegbar) as fehler:
            FreeCAD.Console.PrintWarning(
                f"CAM-Addon: Gewinde auf den Nebenrechnern gescheitert, rechne hier: {fehler}\n"
            )
    return erkennen(form, laengs, radial)


# Ein Körper aus so vielen Flächen, alle eben, ist ein Netz (ein STL-Teil): Ihn schneidet der
# Rechenkern genau – OpenCascade brauchte am Geist (68 242 Dreiecke) je Ebene 17 s, zusammen 140
# Rechensekunden für ein Gewinde, das es dort nicht gibt (2026-11-29). Weniger Flächen schneidet
# OpenCascade schnell genug (an Manuels Rundgewinde 0,5 s je Ebene).
KERN_AB_FLAECHEN = 2000


def schnitte_im_kern(form, laengs, radial, winkel):
    """schnitte() im Rechenkern (kern.schnitte) für einen Körper aus vielen ebenen Flächen – je
    Winkel die Strecken des Schnitts als (2, 2)-Stücke (a, s), wie schnitte() sie liefert. None
    für Körper mit wenigen oder gekrümmten Flächen (dort schneidet OpenCascade genau) oder ohne
    den Kern."""
    from . import kern, stl_teil

    if form.countElement("Face") < KERN_AB_FLAECHEN or not kern.bereit():
        return None
    # A body from an STL brings its mesh along. Tessellating the ghost's 68,242 faces once more took
    # 2.2 GB and 2.6 s in the worker, the mesh at hand 17 MB and 0.1 s (2026-12-23).
    aus_stl = stl_teil.netz_fuer(form)
    if aus_stl is not None:
        return schnitte_am_netz(aus_stl[0], aus_stl[1], laengs, radial, winkel)
    if any(f.Surface.TypeId != "Part::GeomPlane" for f in form.Faces):
        return None
    punkte, dreiecke = form.tessellate(0.1)  # ebene Dreiecke: genau, gleich welche Toleranz
    if not len(dreiecke):
        return None
    punkte = np.array([(p.x, p.y, p.z) for p in punkte], dtype=float)
    return schnitte_am_netz(punkte, np.asarray(dreiecke), laengs, radial, winkel)


def schnitte_am_netz(punkte, dreiecke, laengs, radial, winkel):
    """schnitte() an einem Netz (punkte (n, 3), dreiecke (m, 3)) im Rechenkern – je Winkel die
    Strecken des Schnitts als (2, 2)-Stücke (a, s). None ohne den Kern."""
    from . import kern
    from . import vierachs_huelle as vh

    l_, u_, v_ = (np.asarray(x, dtype=float) for x in vh.rahmen(laengs, radial))
    ebenen = []
    for phi in winkel:
        w = math.radians(phi)
        quer = -math.sin(w) * u_ + math.cos(w) * v_
        richtung = math.cos(w) * u_ + math.sin(w) * v_
        ebenen.append(np.concatenate([np.zeros(3), quer, l_, richtung]))
    strecken = kern.schnitte(punkte, dreiecke, np.array(ebenen))
    if strecken is None:
        return None
    ergebnis = []
    for k, phi in enumerate(winkel):
        hier = strecken[strecken[:, 0] == k]
        ergebnis.append((float(phi), [zeile[1:].reshape(2, 2) for zeile in hier]))
    return ergebnis


def schnitt_winkel():
    """Die Winkel (Grad) der Halbebenen: je Schnitt zwei (φ und φ + 180°)."""
    return [k * 180.0 / SCHNITTE for k in range(SCHNITTE)]


def schnitte(form, laengs, radial, winkel):
    """Je Winkel in `winkel` (Grad) die Punkte des Schnitts mit der Ebene durch die Achse:
    [(φ, [Strecken als (m, 2)-Felder (a, s)])], s mit Vorzeichen (positiv: auf der Seite φ,
    negativ: φ + 180°). Auch für einen Nebenrechner (die Form als nebenrechner.Form)."""
    import FreeCAD

    from . import vierachs_huelle as vh

    l_, u_, v_ = vh.rahmen(laengs, radial)
    ergebnis = []
    for phi in winkel:
        w = math.radians(phi)
        quer = -math.sin(w) * u_ + math.cos(w) * v_
        richtung = math.cos(w) * u_ + math.sin(w) * v_
        try:
            drahte = form.slice(FreeCAD.Vector(*quer), 0.0)
        except Exception:  # noqa: BLE001 – OpenCascade schneidet nicht: dieser Winkel fehlt
            continue
        stuecke = []
        for draht in drahte:
            feld = _draht_punkte(draht)
            if len(feld) >= 2:
                stuecke.append(np.column_stack([feld @ l_, feld @ richtung]))
        ergebnis.append((float(phi), stuecke))
    return ergebnis


def _draht_punkte(draht):
    """Die Punkte eines Drahts in seiner Reihenfolge, jede Kante in Richtung der nächsten –
    ein Streckenzug längs der Schnittkontur (senkrechte Wände bleiben in ihrer Folge)."""
    kanten = list(getattr(draht, "OrderedEdges", None) or draht.Edges)
    zuege = []
    for kante in kanten:
        try:
            punkte = kante.discretize(Deflection=DISKRET)
        except Exception:  # noqa: BLE001 – eine Kante ohne Kurve
            continue
        if len(punkte) >= 2:
            zuege.append(np.array([(q.x, q.y, q.z) for q in punkte], dtype=float))
    if not zuege:
        return np.zeros((0, 3))
    if len(zuege) > 1:
        erster, zweiter = zuege[0], zuege[1]
        enden = [np.linalg.norm(erster[-1] - x) for x in (zweiter[0], zweiter[-1])]
        anfaenge = [np.linalg.norm(erster[0] - x) for x in (zweiter[0], zweiter[-1])]
        if min(anfaenge) < min(enden):
            zuege[0] = erster[::-1]
    ergebnis = [zuege[0]]
    for zug in zuege[1:]:
        ende = ergebnis[-1][-1]
        if np.linalg.norm(zug[-1] - ende) < np.linalg.norm(zug[0] - ende):
            zug = zug[::-1]
        ergebnis.append(zug[1:] if np.linalg.norm(zug[0] - ende) < 1e-6 else zug)
    return np.concatenate(ergebnis)


def _aussen_je_a(stuecke, seite, a_von, n):
    """Der größte Radius je Stelle längs (Raster RASTER ab `a_von`, `n` Stellen) auf der Seite
    `seite` (+1/−1) – die Außenkontur im Schnitt. nan, wo nichts liegt."""
    r = np.full(n, -np.inf)
    for st in stuecke:
        a = st[:, 0]
        s = st[:, 1] * seite
        for k in range(len(a) - 1):
            if s[k] <= 0 and s[k + 1] <= 0:
                continue
            a1, a2, r1, r2 = a[k], a[k + 1], max(s[k], 0.0), max(s[k + 1], 0.0)
            if a2 < a1:
                a1, a2, r1, r2 = a2, a1, r2, r1
            i1 = int(math.ceil((a1 - a_von) / RASTER - 1e-9))
            i2 = int(math.floor((a2 - a_von) / RASTER + 1e-9))
            if a2 - a1 < 1e-9 or i2 < i1:
                i = int(round((a1 - a_von) / RASTER))
                if 0 <= i < n:
                    r[i] = max(r[i], r1, r2)
                continue
            i1, i2 = max(i1, 0), min(i2, n - 1)
            if i2 < i1:
                continue
            stellen = a_von + RASTER * np.arange(i1, i2 + 1)
            werte = r1 + (stellen - a1) * ((r2 - r1) / (a2 - a1))
            np.maximum(r[i1 : i2 + 1], werte, out=r[i1 : i2 + 1])
    r[~np.isfinite(r)] = np.nan
    return r


def _nuten(r, r_aussen, a_von):
    """[(Mitte, innen, Tiefe)] der Nuten in einer Außenkontur je Stelle (_aussen_je_a): die Mitte
    auf halber Tiefe zwischen den Flanken (genau zwischen den Rasterstellen); „innen“: berührt
    kein Ende der Kontur."""
    tiefe = r_aussen - r
    gueltig = np.isfinite(tiefe)
    nut = gueltig & (tiefe > TIEFE_MINDESTENS)
    ergebnis = []
    if not nut.any():
        return ergebnis
    n = len(r)
    drin = np.flatnonzero(gueltig)
    erste, letzte = int(drin[0]), int(drin[-1])
    wechsel = np.flatnonzero(np.diff(nut.astype(np.int8)))
    anfaenge = list(wechsel[~nut[wechsel]] + 1)
    enden = list(wechsel[nut[wechsel]])
    if nut[0]:
        anfaenge.insert(0, 0)
    if nut[-1]:
        enden.append(n - 1)
    for i0, i1 in zip(anfaenge, enden, strict=False):
        innen = i0 > erste + 1 and i1 < letzte - 1
        t = float(np.nanmax(tiefe[i0 : i1 + 1]))
        halb = 0.5 * t

        def kreuzung(i, schritt, halb=halb):
            # Von innen nach außen bis unter die halbe Tiefe – dazwischen linear.
            while (
                0 <= i + schritt < n
                and np.isfinite(tiefe[i + schritt])
                and tiefe[i + schritt] >= halb
            ):
                i += schritt
            j = i + schritt
            if not (0 <= j < n) or not np.isfinite(tiefe[j]):
                return a_von + RASTER * i
            d1, d2 = tiefe[i], tiefe[j]
            anteil = (d1 - halb) / (d1 - d2) if d1 != d2 else 0.0
            return a_von + RASTER * (i + schritt * anteil)

        tiefster = i0 + int(np.nanargmax(tiefe[i0 : i1 + 1]))
        links, rechts = kreuzung(tiefster, -1), kreuzung(tiefster, 1)
        ergebnis.append((0.5 * (links + rechts), innen, t))
    return ergebnis


def _teilung(mitten):
    """Der häufigste Abstand zweier benachbarter Nutmitten (mm) oder None."""
    if len(mitten) < 3:
        return None
    d = np.diff(np.sort(mitten))
    d = d[d > TIEFE_MINDESTENS]
    if not len(d):
        return None
    mittel = float(np.median(d))
    nah = d[np.abs(d - mittel) < 0.2 * mittel]
    return float(np.mean(nah)) if len(nah) else mittel


def erkennen(form, laengs, radial, daten=None):
    """Das Gewinde am Teil `form` (im Job; die Achse durch den Nullpunkt) oder None – ein Gewinde
    mit fester Steigung, dessen Gänge dicht liegen (STEG_ANTEIL), in jedem Gang dasselbe Profil.
    Ringnuten und eine glatte Welle sind keins. `daten`: die Schnitte schon gerechnet (schnitte(),
    etwa verteilt auf den Nebenrechnern)."""
    if daten is None:
        daten = schnitte(form, laengs, radial, schnitt_winkel())
    return aus_schnitten(daten)


def aus_schnitten(daten):
    """erkennen() aus den Schnitten (schnitte())."""
    halbe = []  # [(φ, Seite, Stücke)]
    for phi, stuecke in daten:
        if stuecke:
            halbe.append((phi, 1, stuecke))
            halbe.append((phi + 180.0, -1, stuecke))
    if len(halbe) < 6:
        return None
    alle = np.concatenate([st for _p, _s, stuecke in halbe for st in stuecke])
    a_von, a_bis = float(alle[:, 0].min()), float(alle[:, 0].max())
    if a_bis - a_von < 4 * TIEFE_MINDESTENS:
        return None
    n = int(math.floor((a_bis - a_von) / RASTER)) + 1
    konturen = [(phi, _aussen_je_a(stuecke, seite, a_von, n)) for phi, seite, stuecke in halbe]
    r_aussen = float(max(np.nanmax(k) for _phi, k in konturen))
    je_winkel = [(phi, _nuten(k, r_aussen, a_von)) for phi, k in konturen]
    je_winkel.sort(key=lambda e: e[0])
    innen = [(phi, [m for m, drin, _t in nuten if drin]) for phi, nuten in je_winkel]
    teilungen = [t for t in (_teilung(m) for _phi, m in innen) if t is not None]
    if len(teilungen) < len(innen) // 2:
        return None
    teilung = float(np.median(teilungen))
    # Von Winkel zu Winkel: um wie viel wandern die Mitten? Je Schritt weniger als die halbe
    # Teilung (SCHNITTE) – über eine Umdrehung zusammen die Steigung.
    schritte = []
    for k, (phi, mitten) in enumerate(innen):
        phi2, mitten2 = innen[(k + 1) % len(innen)]
        if not mitten or not mitten2:
            return None
        neu = np.array(mitten2)
        d = []
        for m in mitten:
            x = neu - m
            x = (x + 0.5 * teilung) % teilung - 0.5 * teilung
            d.append(float(x[np.argmin(np.abs(x))]))
        schritt = float(np.median(d))
        dphi = (phi2 - phi) % 360.0
        schritte.append(schritt * 30.0 / dphi if dphi > 1e-9 else 0.0)  # je 30°
    steigung_grob = float(np.sum(schritte)) * len(innen) / 12.0
    gaenge = int(round(abs(steigung_grob) / teilung))
    if not 1 <= gaenge <= GAENGE_HOECHSTENS:
        return None  # eine Ringnut (die Mitten wandern nicht) oder nichts Stimmiges
    if abs(abs(steigung_grob) - gaenge * teilung) > 0.15 * teilung:
        return None
    vorzeichen = 1.0 if steigung_grob > 0 else -1.0
    steigung = vorzeichen * gaenge * teilung
    # Ausgleich über alle Mitten aller Winkel und Gänge: a = a0 + p · (φ/360 + n/Gänge).
    phi0, mitten0 = innen[0]
    a0 = mitten0[len(mitten0) // 2] - steigung * phi0 / 360.0
    werte = [(phi, m) for phi, mitten in innen for m in mitten]
    phis = np.array([w[0] for w in werte])
    a = np.array([w[1] for w in werte])
    for _runde in range(3):
        t = abs(steigung) / gaenge
        basis = a0 + steigung * phis / 360.0
        nummer = np.round((a - basis) / t)
        x = phis / 360.0 + nummer * vorzeichen / gaenge
        matrix = np.column_stack([np.ones_like(x), x])
        (a0, steigung), *_ = np.linalg.lstsq(matrix, a, rcond=None)
        a0, steigung = float(a0), float(steigung)
    rest = a - (a0 + steigung * x)
    streuung = float(np.max(np.abs(rest)))
    if streuung > STREUUNG_HOECHSTENS:
        return None
    teilung = abs(steigung) / gaenge
    profil, profil_streuung, breite, tiefe = _profil(
        halbe, konturen, a0, steigung, teilung, r_aussen, a_von
    )
    if profil is None or tiefe < TIEFE_MINDESTENS:
        return None
    if teilung - breite > STEG_ANTEIL * breite:
        return None  # breiter Steg: eine Wendelnut, kein Gewinde (W-030)
    durchgehend = _durchgehend(je_winkel, a_von, a_bis, teilung)
    return Gewinde(
        steigung=steigung,
        a0=a0,
        gaenge=gaenge,
        r_aussen=r_aussen,
        tiefe=tiefe,
        breite=breite,
        profil=profil,
        teil_hinten=a_von,
        teil_vorne=a_bis,
        streuung=streuung,
        profil_streuung=profil_streuung,
        durchgehend=durchgehend,
        mitten=len(a),
    )


def _durchgehend(je_winkel, a_von, a_bis, teilung):
    """Läuft die Nut an jedem Winkel vorn und hinten aus dem Teil heraus (innerhalb einer
    Teilung vom Ende eine Nut, die das Ende berührt oder bis dorthin reicht)?"""
    for _phi, nuten in je_winkel:
        if not nuten:
            return False
        mitten = [m for m, _i, _t in nuten]
        if min(mitten) > a_von + 1.5 * teilung or max(mitten) < a_bis - 1.5 * teilung:
            return False
    return True


def _profil(halbe, konturen, a0, steigung, teilung, r_aussen, a_von):
    """(Profil eines Gangs als (n, 2) (u, r) von −teilung/2 bis +teilung/2, Streuung zwischen den
    Gängen, Breite oben, Tiefe). Genommen am Winkel 0 vom Gang in der Mitte des Teils, mit den
    Punkten der Schnittkanten (senkrechte Wände bleiben senkrecht); verglichen mit allen Gängen
    an allen Winkeln (je Stelle längs der Außenradius)."""
    phi, seite, stuecke = halbe[0]
    alle = np.concatenate(list(stuecke))
    a_mitte = 0.5 * (float(alle[:, 0].min()) + float(alle[:, 0].max()))
    basis = a0 + steigung * phi / 360.0
    mitte = basis + teilung * round((a_mitte - basis) / teilung)
    halb = 0.5 * teilung
    profil = None
    for st in stuecke:
        q = np.column_stack([st[:, 0] - mitte, st[:, 1] * seite])
        stueck = _gang_aus_zug(q, halb, r_aussen)
        if stueck is not None and (profil is None or len(stueck) > len(profil)):
            profil = stueck
    if profil is None:
        return None, 0.0, 0.0, 0.0
    p = profil
    profil = _gleichmaessig(p, PROFIL_SCHRITT)
    tiefe = float(r_aussen - profil[:, 1].min())
    oben_breit = profil[profil[:, 1] < r_aussen - 0.05, 0]
    breite = float(oben_breit.max() - oben_breit.min()) if len(oben_breit) else 0.0
    # Streuung: jeder Gang an jedem Winkel gegen dieses Profil, je Stelle der Außenradius – nur
    # wo das Profil nicht steil ist (dort sagt der Radius je Stelle nichts).
    u_fein = np.arange(-halb, halb, RASTER)
    r_soll = np.interp(u_fein, profil[:, 0], profil[:, 1])
    steil = np.abs(np.gradient(r_soll, u_fein)) > 3.0
    streuung = 0.0
    n = len(konturen[0][1])
    for phi_k, kontur_k in konturen:
        b = a0 + steigung * phi_k / 360.0
        stellen = a_von + RASTER * np.arange(n)
        u = (stellen - b + halb) % teilung - halb
        # Nicht die Gänge an den Enden (dort schneidet die Stirn).
        innen = (stellen > a_von + teilung) & (stellen < a_von + RASTER * (n - 1) - teilung)
        innen &= np.isfinite(kontur_k)
        j = np.clip(np.round((u + halb) / RASTER).astype(int), 0, len(u_fein) - 1)
        gut = innen & ~steil[j]
        if gut.any():
            streuung = max(streuung, float(np.max(np.abs(kontur_k[gut] - r_soll[j[gut]]))))
    return profil, streuung, breite, tiefe


def _gang_aus_zug(q, halb, r_aussen):
    """Aus dem geschlossenen Streckenzug `q` ((u, r) relativ zur Nutmitte) das Stück der
    Außenkontur von u = −halb bis +halb, in Richtung steigendes u, an den Enden genau dort
    geschnitten – oder None."""
    n = len(q)
    nah = (q[:, 1] > r_aussen - 2 * halb - 2.0) & (np.abs(q[:, 0]) <= halb + 0.2)
    if nah.sum() < 4:
        return None
    # Das längste zusammenhängende Stück (der Zug ist geschlossen: auch über das Ende hinweg).
    start = int(np.flatnonzero(~nah)[0]) if (~nah).any() else 0
    folge = np.roll(np.arange(n), -start)
    bester, jetzt = [], []
    for i in folge:
        if nah[i]:
            jetzt.append(i)
        else:
            if len(jetzt) > len(bester):
                bester = jetzt
            jetzt = []
    if len(jetzt) > len(bester):
        bester = jetzt
    zug = q[bester]
    if zug[0, 0] > zug[-1, 0]:
        zug = zug[::-1]
    if zug[0, 0] > -halb or zug[-1, 0] < halb:
        return None
    i = int(np.flatnonzero(zug[:, 0] >= -halb)[0])
    j = int(np.flatnonzero(zug[:, 0] <= halb)[-1])

    def schnitt(k0, k1, u):
        t = (u - zug[k0, 0]) / (zug[k1, 0] - zug[k0, 0])
        return zug[k0] + t * (zug[k1] - zug[k0])

    anfang = schnitt(i - 1, i, -halb) if i > 0 else zug[0]
    ende = schnitt(j, j + 1, halb) if j + 1 < len(zug) else zug[-1]
    return np.concatenate([[anfang], zug[i : j + 1], [ende]])


def _gleichmaessig(punkte, schritt):
    """Der Streckenzug `punkte` mit Punkten im Abstand `schritt` längs des Wegs (Ecken bleiben)."""
    d = np.hypot(np.diff(punkte[:, 0]), np.diff(punkte[:, 1]))
    behalten = np.concatenate([[True], d > 1e-9])
    punkte = punkte[behalten]
    d = np.hypot(np.diff(punkte[:, 0]), np.diff(punkte[:, 1]))
    s = np.concatenate([[0.0], np.cumsum(d)])
    anzahl = max(2, int(math.ceil(s[-1] / schritt)) + 1)
    neu = np.linspace(0.0, s[-1], anzahl)
    # Die Ecken genau: die alten Punkte dazu, die nicht dicht neben einem neuen liegen.
    nah = np.abs(s[:, None] - neu[None, :]).min(axis=1) if len(s) * anzahl < 4e7 else None
    if nah is not None:
        neu = np.sort(np.concatenate([neu, s[nah > 0.25 * schritt]]))
    return np.column_stack([np.interp(neu, s, punkte[:, 0]), np.interp(neu, s, punkte[:, 1])])


# --- Das Profil: Bereiche, Hüllkurve -----------------------------------------------------------


def gekachelt(g, von=-2, bis=2):
    """Das Profil der Gänge `von` … `bis` nebeneinander (um die Teilung versetzt) – das Teil im
    Längsschnitt um einen Gang herum."""
    return np.concatenate([g.profil + np.array([k * g.teilung, 0.0]) for k in range(von, bis + 1)])


def _richtungen(profil):
    """Je Punkt des Profils der Winkel der Tangente (rad, stetig) und die Normale ins Freie."""
    d = np.gradient(profil, axis=0)
    winkel = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
    laenge = np.maximum(np.hypot(d[:, 0], d[:, 1]), 1e-12)
    normale = np.column_stack([-d[:, 1], d[:, 0]]) / laenge[:, None]
    return winkel, normale


@dataclass
class Bereiche:
    """Die Bereiche eines Gangs im Profil (Stellen im Profil, von−bis einschließlich)."""

    grund: tuple  # (i, j): zwischen den Kanten – Rundung und Wände
    kante_links: tuple = None  # (i, j) oder None (scharf)
    kante_rechts: tuple = None
    kantenradius: float = 0.0  # mm – Radius der Rundung (Mittel beider Kanten), 0: scharf
    grundradius: float = 0.0  # mm – Radius am tiefsten Punkt


def bereiche(g):
    """Grund und Kanten im Profil: Kanten sind die erhabenen Rundungen links und rechts vom
    tiefsten Punkt (Krümmung stärker als KONVEX, im Profil nach außen gewölbt) – was dazwischen
    liegt, ist der Grund."""
    p = g.profil
    winkel, _n = _richtungen(p)
    s = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(p[:, 0]), np.diff(p[:, 1])))])
    w = max(1, int(round(KRUEMMUNG_WEG / PROFIL_SCHRITT)))
    vor = np.minimum(np.arange(len(p)) + w, len(p) - 1)
    zurueck = np.maximum(np.arange(len(p)) - w, 0)
    kruemmung = (winkel[vor] - winkel[zurueck]) / np.maximum(s[vor] - s[zurueck], 1e-12)
    tiefst = int(np.argmin(p[:, 1]))
    konvex = kruemmung < -KONVEX

    def kante(von, schritt):
        # Vom tiefsten Punkt nach außen bis zum ersten erhabenen Stück, dann bis zu seinem Ende.
        i = von
        while 0 <= i < len(p) and not konvex[i]:
            i += schritt
        if not 0 <= i < len(p):
            return None
        j = i
        while 0 <= j + schritt < len(p) and konvex[j + schritt]:
            j += schritt
        lo, hi = min(i, j), max(i, j)
        dreh = abs(winkel[hi] - winkel[lo])
        if dreh < 1e-6 or (s[hi] - s[lo]) / dreh < SCHARF:
            return None
        return lo, hi

    def gestutzt(k):
        # Die Glättung (KRUEMMUNG_WEG) zieht den Bereich um w Punkte in die gerade Wand daneben –
        # wieder heraus, nur nicht am Ende des Gangs (dort geht die Kuppe weiter).
        if k is None:
            return None
        lo = k[0] + (w if k[0] > 0 else 0)
        hi = k[1] - (w if k[1] < len(p) - 1 else 0)
        return (lo, hi) if hi > lo + 2 else k

    links, rechts = gestutzt(kante(tiefst, -1)), gestutzt(kante(tiefst, 1))
    i0 = links[1] if links else 0
    j0 = rechts[0] if rechts else len(p) - 1
    radien = [_kreisradius(p[k[0] : k[1] + 1]) for k in (links, rechts) if k]
    um = np.abs(p[:, 0] - p[tiefst, 0]) < 0.25 * g.teilung
    return Bereiche(
        grund=(i0, j0),
        kante_links=links,
        kante_rechts=rechts,
        kantenradius=float(np.mean(radien)) if radien else 0.0,
        grundradius=_kreisradius(p[um]) if um.sum() > 3 else math.inf,
    )


def _kreisradius(punkte):
    """Der Radius des Kreises, der am besten durch die Punkte (u, r) geht (Ausgleich nach Kåsa)."""
    x, y = punkte[:, 0], punkte[:, 1]
    x0, y0 = x.mean(), y.mean()
    x, y = x - x0, y - y0
    matrix = np.column_stack([x, y, np.ones_like(x)])
    (a, b, c), *_ = np.linalg.lstsq(matrix, x * x + y * y, rcond=None)
    return float(math.sqrt(max(c + 0.25 * (a * a + b * b), 0.0)))


def tiefste_spitze(form, u_t, modell):
    """Je Stelle `u_t` (Feld) der Achse des Werkzeugs: wie nah die Spitze der Achse kommen darf,
    ohne dass der Fräser `form` (um die radiale Werkzeugachse gedreht, über der Stirn zylindrisch)
    ins Teil `modell` ((n, 2) (u, r)) taucht – im Längsschnitt der höchste Punkt des Profils
    minus die Höhe der Stirn dort. Seitlich um EINTAUCHEN schmaler gerechnet: Die Kugel Ø 4 passt
    so genau in die Nut 4 breit, wie die Zeichnung sie will (sonst hielte sie ein Tausendstel
    an den Wänden über dem Grund). -inf, wo das Werkzeug nichts berührt."""
    u_t = np.atleast_1d(np.asarray(u_t, dtype=float))
    ergebnis = np.full(len(u_t), -np.inf)
    radius = form.radius
    ordnung = np.argsort(modell[:, 0])
    mu, mr = modell[ordnung, 0], modell[ordnung, 1]
    for k, u in enumerate(u_t):
        i0, i1 = np.searchsorted(mu, [u - radius + EINTAUCHEN, u + radius - EINTAUCHEN])
        if i1 <= i0:
            continue
        # Schmaler: Die Stirn im Abstand ρ steht so hoch wie die echte bei ρ + EINTAUCHEN.
        rho = np.minimum(np.abs(mu[i0:i1] - u) + EINTAUCHEN, radius)
        h = form.hoehe(rho)
        ergebnis[k] = float(np.max(mr[i0:i1] - h))
    return ergebnis + SPIEL


def _kandidaten(profil, idx, form, modell):
    """Je Punkt `idx` des Profils die Spitze (u, r) einer Kugel `form`, die ihn berührt: die Mitte
    einen Radius längs der Normalen ins Freie, wo die Kugel dort nicht passt höher (bis sie
    nichts berührt, tiefste_spitze)."""
    radius = form.radius
    _w, normale = _richtungen(profil)
    mitten = profil[idx] + radius * normale[idx]
    spitze = mitten[:, 1] - radius
    tiefst = tiefste_spitze(form, mitten[:, 0], modell)
    return np.column_stack([mitten[:, 0], np.maximum(spitze, tiefst)])


def _lagen_nach_rest(punkte, kandidaten, form, kammhoehe, schon=None):
    """Bahnen aus den `kandidaten` (je Punkt in `punkte` einer, gleiche Reihenfolge): von der
    ersten an je die weiteste, bis zu der zwischen zwei Bahnen am wirklichen Profil höchstens
    `kammhoehe` stehen bleibt – gerechnet mit dem ganzen Fräser (Kugel und Zylinder darüber: Die
    Kugel Ø 4 nimmt mit ihrem Zylinder die Wand über dem Grund mit). Danach fällt jede Bahn weg,
    ohne die nirgends mehr als die Kammhöhe stehen bliebe (die höchsten zuerst geprüft). `schon`:
    je Punkt der Rest nach den Bahnen davor (Schritt 1) – was die schon fertig haben, braucht
    keine Bahn mehr."""
    n = len(kandidaten)
    if n == 0:
        return []
    schon = np.full(n, np.inf) if schon is None else np.asarray(schon, dtype=float)
    # Was an einer Stelle mit allen Kandidaten zusammen bleibt, bleibt sowieso (eine Ecke, in die
    # die Kugel nicht kommt) – dort gilt das als Grenze, sonst die Kammhöhe.
    bestes = schon.copy()
    for k in range(0, n, max(1, n // 400)):
        bestes = np.minimum(
            bestes, np.maximum(_abstand_zum_werkzeug(punkte, form, *kandidaten[k]), 0.0)
        )
    grenze = np.maximum(kammhoehe, bestes + 0.1 * kammhoehe)

    def geht(i, j):
        teil = punkte[i : j + 1]
        r = np.minimum.reduce(
            [
                np.maximum(_abstand_zum_werkzeug(teil, form, *kandidaten[i]), 0.0),
                np.maximum(_abstand_zum_werkzeug(teil, form, *kandidaten[j]), 0.0),
                schon[i : j + 1],
            ]
        )
        return bool(np.all(r <= grenze[i : j + 1]))

    gewaehlt = [0]
    i = 0
    while i < n - 1:
        if geht(i, n - 1):
            j = n - 1
        else:
            unten, oben = i + 1, n - 1
            while oben - unten > 1:
                probe = (unten + oben) // 2
                if geht(i, probe):
                    unten = probe
                else:
                    oben = probe
            j = unten
        gewaehlt.append(j)
        i = j
    lagen = _ohne_doppelte([tuple(kandidaten[k]) for k in gewaehlt])
    # Überflüssige weg: die höchsten zuerst (eine tiefere nimmt mit dem Zylinder mehr mit).
    for lage in sorted(lagen, key=lambda x: -x[1]):
        ohne = [x for x in lagen if x is not lage]
        if np.all(np.minimum(_reste_mit(punkte, form, ohne), schon) <= grenze):
            lagen = ohne
    return lagen


def _reste_mit(punkte, form, lagen):
    """Je Punkt in `punkte` der Rest nach den Bahnen `lagen` ([(u, r)]) des Fräsers `form`."""
    r = np.full(len(punkte), np.inf)
    for u, rr in lagen:
        r = np.minimum(r, np.maximum(_abstand_zum_werkzeug(punkte, form, u, rr), 0.0))
    return r


def _ohne_doppelte(lagen, genau=0.002):
    """Lagen (u, r) ohne die, die einer früheren gleichen (auf `genau` mm)."""
    ergebnis = []
    for u, r in lagen:
        if not any(abs(u - u2) < genau and abs(r - r2) < genau for u2, r2 in ergebnis):
            ergebnis.append((float(u), float(r)))
    return ergebnis


def kugel_passt(g, modell=None):
    """Der größte Kugelradius (mm), der den tiefsten Punkt des Grunds noch erreicht (Rest dort
    höchstens TOLERANZ / 2)."""
    from . import fraeserform as ff

    modell = gekachelt(g) if modell is None else modell
    tiefst = g.profil[np.argmin(g.profil[:, 1])]
    unten, oben = 0.01, max(g.teilung, 0.02)
    for _ in range(40):
        mitte = 0.5 * (unten + oben)
        form = ff.kugel(mitte)
        u = tiefst[0] + np.linspace(-0.05, 0.05, 21)
        spitze = tiefste_spitze(form, u, modell)
        k = int(np.argmin(spitze))
        rest = _abstand_zum_werkzeug(tiefst[None, :], form, u[k], spitze[k])
        if rest[0] <= TOLERANZ / 2:
            unten = mitte
        else:
            oben = mitte
    return unten


@dataclass
class Plan:
    """Die Bahnen eines Schritts: je Bahn (u, r der Spitze) – für jeden Gang dieselben."""

    lagen: list  # [(u, r_spitze)] in der Reihenfolge der Bahnen
    form: object  # fraeserform.Form
    stufen: int = 0  # davon Tiefenstufen (Schritt 1)
    satz: str = ""  # was nicht geht (leer: es geht)
    bereiche: object = None
    extra: dict = field(default_factory=dict)


def rundung(
    g, form, zustellung, kammhoehe=KAMMHOEHE, r_oben=None, seitlich=None, seitenbahnen=True
):
    """Schritt 1 – die Rundung: der Kugelfräser `form` (nur Kugel) mittig durch die Wendel in
    Tiefenstufen von `zustellung` (ap) ab `r_oben` (der Stangenradius, ohne: der Außenradius),
    dann der Grund fertig – die passende Kugel in einer Bahn, eine kleinere in mehreren nach der
    `kammhoehe`. In einer Stufe, in der die Nut breiter ist als die Kugel, liegen die Bahnen
    höchstens `seitlich` (ae, ohne: der Kugelradius) auseinander. Plan.satz sagt, was nicht
    geht (zu große Kugel: welche passt).

    `seitenbahnen` False ist ein Versuch, den bisher niemand einschaltet (die Vorwahl entscheidet
    Manuel): Macht eine Bahn den Grund fertig, fährt die Kugel im Gewinde je Stufe nur sie, ohne
    Bahnen daneben. Je Bahn nimmt sie dann bis zu Ø · ap (fast volle Nut), und an den Oberkanten
    bleibt für Schritt 2 mehr stehen – beides ist gegen die Werkzeuge zu prüfen, bevor das eine
    Wahl im Fenster wird."""
    modell = gekachelt(g)
    b = bereiche(g)
    radius = form.radius
    if not form.nur_kugel:
        return Plan([], form, satz=tr("rg.fehler.keine_kugel"), bereiche=b)
    passt = kugel_passt(g, modell)
    if radius > passt + TOLERANZ / 2:
        return Plan(
            [],
            form,
            satz=tr(
                "rg.fehler.kugel_gross",
                d=_mm(2 * radius),
                passt=_mm(math.floor(2 * passt * 100 + 1e-6) / 100),
            ),
            bereiche=b,
        )
    # Der Grund fertig: die Kugel rollt ihn ab, die Bahnen nach der Kammhöhe.
    idx = stellen(b.grund)
    fertig = _lagen_nach_rest(
        g.profil[idx], _kandidaten(g.profil, idx, form, modell), form, kammhoehe
    )
    fertig.sort(key=lambda lage: lage[0])
    # Tiefenstufen von oben bis über die tiefste Bahn: je Stufe so breit, wie die Kugel dort
    # das fertige Profil nicht berührt – mit dem Zylinder über der Kugel räumt eine Bahn alles
    # über sich, so weit sie breit ist.
    oben = float(g.r_aussen if r_oben is None else max(r_oben, g.r_aussen))
    tiefste = min(fertig, key=lambda lage: lage[1])
    ap = max(float(zustellung), 0.01)
    seitlich = float(seitlich) if seitlich and seitlich > 0 else radius
    u_fein = np.arange(-0.5 * g.teilung, 0.5 * g.teilung + 1e-9, PROFIL_SCHRITT)
    spitze_fein = tiefste_spitze(form, u_fein, modell)
    stufen = []
    k = 1
    while oben - k * ap > tiefste[1] + TOLERANZ:
        r_stufe = oben - k * ap
        frei = spitze_fein <= r_stufe
        um = int(np.argmin(np.abs(u_fein - tiefste[0])))
        if frei[um] and not seitenbahnen and len(fertig) == 1 and r_stufe < g.r_aussen:
            stufen.append((tiefste[0], r_stufe))
        elif frei[um]:
            lo = hi = um
            while lo > 0 and frei[lo - 1]:
                lo -= 1
            while hi < len(u_fein) - 1 and frei[hi + 1]:
                hi += 1
            u_lo, u_hi = float(u_fein[lo]), float(u_fein[hi])
            anzahl = max(0, int(math.ceil((u_hi - u_lo) / seitlich - 1e-9)))
            if anzahl == 0:
                stufen.append((0.5 * (u_lo + u_hi), r_stufe))
            else:
                # Von der Mitte nach außen: zuerst mittig, dann abwechselnd links und rechts.
                lagen = list(np.linspace(u_lo, u_hi, anzahl + 1))
                mitte = 0.5 * (u_lo + u_hi)
                lagen.sort(key=lambda u, mitte=mitte: abs(u - mitte))
                stufen.extend((float(u), r_stufe) for u in lagen)
        k += 1
    lagen = _ohne_doppelte(stufen + fertig)
    # Tiefen: die Stufen (je Tiefe eine oder mehrere Bahnen nebeneinander) und die fertige Tiefe.
    tiefen = len({r for _u, r in stufen}) + 1
    extra = {"passt": passt, "tiefen": tiefen}
    return Plan(lagen, form, stufen=len(stufen), bereiche=b, extra=extra)


def kanten(g, form, weg, kammhoehe=KAMMHOEHE, vorher=()):
    """Schritt 2 – die gerundeten Oberkanten. `weg` RADIENFRAESER: der Radienfräser `form` je Kante
    eine Bahn, so gestellt, dass seine Hohlkehle die Rundung trifft (die Stelle mit dem kleinsten
    Rest auf der Kante, ohne ins Profil zu tauchen – auch nicht in den Nachbargang); KUGEL: die
    Kugel `form` in Einzelschritten über die Kuppe zwischen zwei Gängen, nach der `kammhoehe`.
    Plan.satz sagt, was nicht geht. `vorher`: [(Form, Lagen)] der Schritte davor (die Rundung) –
    was die schon fertig haben, braucht keine Bahn mehr."""
    modell = gekachelt(g)
    b = bereiche(g)
    if b.kante_links is None and b.kante_rechts is None:
        return Plan([], form, satz=tr("rg.fehler.scharf"), bereiche=b)
    if weg == KUGEL:
        if not form.nur_kugel:
            return Plan([], form, satz=tr("rg.fehler.keine_kugel"), bereiche=b)
        # Über die Kuppe: die rechte Kante dieses Gangs, dann die linke des nächsten.
        profil2 = g.profil + np.array([g.teilung, 0.0])
        rechts = stellen(b.kante_rechts or (b.grund[1], b.grund[1]))
        links = stellen(b.kante_links or (b.grund[0], b.grund[0]))
        punkte = np.concatenate([g.profil[rechts], profil2[links]])
        kand = np.concatenate(
            [
                _kandidaten(g.profil, rechts, form, modell),
                _kandidaten(profil2, links, form, modell),
            ]
        )
        schon = np.full(len(punkte), np.inf)
        for form_v, lagen_v in vorher:
            for u, r in lagen_v:
                for versatz in (0.0, g.teilung):
                    d = _abstand_zum_werkzeug(punkte, form_v, u + versatz, r)
                    schon = np.minimum(schon, np.maximum(d, 0.0))
        lagen = _lagen_nach_rest(punkte, kand, form, kammhoehe, schon)
        lagen.sort(key=lambda lage: lage[0])
        return Plan(lagen, form, bereiche=b)
    # Radienfräser: Hohlkehle wie die Rundung?
    hohl = [s for s in form.stuecke if s.art == "hohl"]
    if not hohl:
        return Plan([], form, satz=tr("rg.fehler.kein_radienfraeser"), bereiche=b)
    profilradius = hohl[0].radius
    if abs(profilradius - b.kantenradius) > max(0.02, 0.05 * b.kantenradius):
        return Plan(
            [],
            form,
            satz=tr(
                "rg.fehler.radius",
                r=_mm(profilradius),
                kante=_mm(round(b.kantenradius, 2)),
            ),
            bereiche=b,
        )
    lagen = []
    reste = []
    for kante in (b.kante_rechts, b.kante_links):
        if kante is None:
            continue
        ziel = g.profil[kante[0] : kante[1] + 1]
        # Kandidaten: die Achse des Fräsers überall um die Kante herum.
        # Erst grob (0,05 mm), dann fein (PROFIL_SCHRITT) um die beste Stelle.
        mitte = float(np.mean(ziel[:, 0]))
        bester = None
        for weite, schritt in ((form.radius + 0.5, 0.05), (0.06, PROFIL_SCHRITT)):
            um = mitte if bester is None else bester[1]
            u_kand = um + np.arange(-weite, weite + 1e-9, schritt)
            spitzen = tiefste_spitze(form, u_kand, modell)
            for u_t, r_t in zip(u_kand, spitzen, strict=True):
                if not np.isfinite(r_t):
                    continue
                rest = float(np.max(_abstand_zum_werkzeug(ziel, form, u_t, r_t)))
                if bester is None or rest < bester[0] - 1e-6:
                    bester = (rest, float(u_t), float(r_t))
        if bester is None:
            continue
        reste.append(bester[0])
        lagen.append((bester[1], bester[2]))
    lagen = _ohne_doppelte(lagen, genau=0.01)
    if not lagen or max(reste) > 2 * TOLERANZ:
        return Plan(
            [], form, satz=tr("rg.fehler.radienfraeser_passt_nicht"), bereiche=b,
            extra={"rest": max(reste) if reste else math.inf},
        )  # fmt: skip
    return Plan(lagen, form, bereiche=b, extra={"rest": max(reste)})


# --- Rest und Eindringen -----------------------------------------------------------------------


def _umriss(form, u_t, r_t, schritt=0.005):
    """Der Umriss der Stirn im Längsschnitt (Punkte (u, r)): das Profil links und rechts der
    Achse, dazu die Seiten des Zylinders darüber (5 mm hoch). Der Umriss um die Spitze hängt nur
    an der Form: einmal je Form gerechnet (an Manuels Teil rechneten „Anlegen“ die Kanten sonst je
    Kandidat neu, zusammen 1,1 s im Fenster)."""
    schluessel = ("_rg_umriss", schritt)
    gemerkt = getattr(form, "_rg_umriss", None)
    if gemerkt is not None and gemerkt[0] == schluessel:
        return gemerkt[1] + np.array([u_t, r_t])
    umriss = _umriss_um_null(form, schritt)
    # fraeserform.Form ist eingefroren: am Feld vorbei gemerkt (zählt nicht zum Vergleich); eine
    # Form ohne eigene Attribute rechnet ihn eben jedes Mal.
    with contextlib.suppress(AttributeError, TypeError):
        object.__setattr__(form, "_rg_umriss", (schluessel, umriss))
    return umriss + np.array([u_t, r_t])


def _umriss_um_null(form, schritt):
    """_umriss() mit der Spitze bei (0, 0)."""
    rho = np.linspace(0.0, form.radius, max(3, int(form.radius / schritt) + 1))
    h = form.hoehe(rho)
    h = np.where(np.isfinite(h), h, form.hoehe_rand)
    seite = form.hoehe_rand + np.arange(0.0, 5.0, schritt)
    rechts = np.column_stack(
        [np.concatenate([rho, np.full(len(seite), form.radius)]), np.concatenate([h, seite])]
    )
    # Dicht längs des Wegs: Die Hohlkehle steht an der Führung senkrecht – in ρ gleich verteilt
    # lagen dort 0,1 mm zwischen zwei Punkten.
    rechts = _gleichmaessig(rechts, schritt)
    links = rechts * np.array([-1.0, 1.0])
    return np.concatenate([links, rechts])


def _abstand_zum_werkzeug(punkte, form, u_t, r_t):
    """Je Punkt (u, r) sein Abstand zum Fräser `form` mit der Spitze bei (u_t, r_t) – über der
    Stirn zylindrisch: positiv außerhalb (Rest), negativ innen (eingetaucht). Die Kugel genau,
    andere Formen am dichten Umriss (_umriss)."""
    punkte = np.atleast_2d(punkte)
    du = punkte[:, 0] - u_t
    if form.nur_kugel:
        # Über der Mitte der Zylinder (Abstand zu seiner Wand), darunter die Kugel.
        radius = form.radius
        dr = punkte[:, 1] - (r_t + radius)
        return np.where(dr >= 0, np.abs(du) - radius, np.hypot(du, dr) - radius)
    umriss = _umriss(form, u_t, r_t)
    d = np.empty(len(punkte))
    for k in range(0, len(punkte), 2000):
        teil = punkte[k : k + 2000]
        d[k : k + 2000] = np.sqrt(
            np.min(
                (teil[:, None, 0] - umriss[None, :, 0]) ** 2
                + (teil[:, None, 1] - umriss[None, :, 1]) ** 2,
                axis=1,
            )
        )
    h = form.hoehe(np.abs(du))
    innen = np.isfinite(h) & (punkte[:, 1] > r_t + h + 1e-12)
    return np.where(innen, -d, d)


def abweichung(g, schritte, nur=None):
    """Wie weit die gefertigte Fläche vom Profil abweicht, gegen das Teil gerechnet: `schritte`
    [(Form, [(u, r)])] – alle Bahnen (für jeden Gang und die Nachbargänge um die Teilung
    versetzt). Gibt (Rest höchstens, Eindringen höchstens) in mm über die Punkte `nur` des
    Profils (Stellen; ohne: alle)."""
    punkte = g.profil if nur is None else g.profil[nur]
    rest = np.full(len(punkte), np.inf)
    eindringen = np.zeros(len(punkte))
    for form, lagen in schritte:
        for u, r in lagen:
            for k in range(-2, 3):
                versatz = k * g.teilung
                if abs(u + versatz) > 0.5 * g.teilung + form.radius + 0.1:
                    continue
                d = _abstand_zum_werkzeug(punkte, form, u + versatz, r)
                rest = np.minimum(rest, np.maximum(d, 0.0))
                eindringen = np.maximum(eindringen, -np.minimum(d, 0.0))
    return float(np.max(rest)), float(np.max(eindringen))


def stellen(bereich):
    """Die Stellen (i, j) eines Bereichs als Feld (leer bei None)."""
    if bereich is None:
        return np.array([], dtype=int)
    return np.arange(bereich[0], bereich[1] + 1)


# --- Die Bahn ---------------------------------------------------------------------------------


@dataclass
class Enden:
    """Wo die Bahnen anfangen und aufhören dürfen (a längs, r radial)."""

    stange_radius: float
    a_stange_vorne: float
    a_futter: float  # die Spannfläche
    ueberlauf: float = UEBERLAUF
    sicherheit: float = SICHERHEIT
    abstand_futter: float = 5.0
    halter: float = 0.0  # so weit reicht der Halter seitlich über die Werkzeugachse (zum Futter)
    r_oben: float = None  # ab hier stuft die Rundung (stufen_ab); None: ab der rohen Stange


@dataclass(frozen=True)
class Geschruppt:
    """Was stufen_ab() von einem „Rundum schruppen“ (ohne gewählte Flächen) vor der Rundung
    braucht – aus der Operation im Job oder aus den Feldern des Assistenten."""

    form: object  # fraeserform.Form
    steigung: float  # Vorschub je Umdrehung
    aufmass: float
    ueberlauf: float
    abstand_futter: float
    halter: float


def stufen_ab(g, form, enden, geschruppt=()):
    """Der Radius, ab dem die Tiefenstufen der Rundung mit der Kugel `form` beginnen: die rohe
    Stange, nach einem Schruppen aus `geschruppt` ([Geschruppt]) das, was es stehen lässt – sonst
    führe die Kugel den schon abgenommenen Mantel noch einmal in der Luft ab (Stange Ø 115 am
    Gewinde Ø 110: 87 statt 25 Bahnen, 16 Stunden zu viel).

    Ein Schruppen zählt nur, wenn es hinten mindestens so weit reicht wie der Rand der Kugel, auch
    nach der Begrenzung am Futter: Das Gewinde läuft weiter über das Teil hinaus als das Schruppen,
    und dort führe die Kugel sonst seitlich in die rohe Stange. (Vorn beginnt es immer vor der
    Stange.) Der Eilgang bleibt über der rohen Stange: bahn() nimmt Enden.stange_radius."""
    from . import vierachs_bahn as vb
    from . import vierachs_huelle as vh

    oben = max(enden.stange_radius, g.r_aussen)
    rand = g.teil_hinten - enden.ueberlauf - 2 * form.radius  # wie bahn_enden()
    for s in geschruppt:
        radius, stirn = s.form.radius, s.form.stuecke[0]
        flach = stirn.rho_bis if stirn.art == "eben" else 0.0  # so breit schneidet er ganz unten
        futter = SimpleNamespace(
            a_futter=enden.a_futter, abstand_futter=s.abstand_futter, halter=s.halter
        )
        if vb._ende(g.teil_hinten, s.ueberlauf, radius, futter) - flach > rand + 1e-6:
            continue
        # Über dem Aufmaß bleibt, was die Schruppbahn an Netz und Raster zugibt, dazu die Rillen
        # zwischen ihren Umdrehungen – sonst wäre die erste Stufe um das tiefer als ap.
        zugabe = vh.TOLERANZ + vb.RAND + max(vb.BAHN_TOLERANZ, vb.schrupp_spiel(s.aufmass))
        rille = float(np.max(s.form.hoehe(np.linspace(0.0, min(s.steigung / 2, radius), 200))))
        oben = min(oben, g.r_aussen + s.aufmass + zugabe + rille)
    return oben


def breite_bis(form, h):
    """So weit reicht das Werkzeug `form` (radial gestellt) längs über seine Mitte hinaus, so weit
    es bis zur Höhe `h` über der Spitze liegt – davor berührt es eine Stange, die `h` über der
    Spitze endet, nicht. Früher immer der volle Radius: an der obersten Stufe (Kugel Ø 4, Spitze
    0,5 unter der Stange) 0,76 mm längs, am Ø 40 rund 18 mm Wendelweg Luft im Schnittvorschub."""
    if h >= form.hoehe_rand - 1e-9:
        return float(form.radius)
    if h <= 0.0:
        return 0.0
    rho = np.linspace(0.0, form.radius, 2001)
    unter = rho[form.hoehe(rho) <= h]
    # Eine Rasterweite dazu: lieber ein Hauch früher im Schnittvorschub als zu spät.
    return float(min(form.radius, (unter.max() if len(unter) else 0.0) + form.radius / 2000))


def bahn_enden(g, form, enden):
    """(a vorn, a hinten) der Mitte des Werkzeugs: vorn den Sicherheitsabstand vor der Stange (in
    der Luft), hinten den Überlauf hinter dem Teilende plus den Radius – bis dorthin ist das Profil
    fertig. ValueError mit einem Satz, wenn die Stange dafür nicht weit genug herausragt."""
    vorne = max(enden.a_stange_vorne, g.teil_vorne) + form.radius + enden.sicherheit
    hinten = g.teil_hinten - enden.ueberlauf - form.radius
    grenze = enden.a_futter + enden.abstand_futter + max(form.radius, enden.halter)
    if hinten < grenze - 1e-6:
        raise ValueError(
            tr(
                "rg.fehler.stange_kurz",
                fehlt=_mm(math.ceil((grenze - hinten) * 10) / 10),
                ueberlauf=_mm(enden.ueberlauf),
            )
        )
    return vorne, hinten


def bahn(g, form, lagen, enden, schritt_grad=SCHRITT_GRAD, kammhoehe=0.0):
    """Die Bahnen `lagen` ([(u, r Spitze)]) für jeden Gang als eine Schlichtbahn
    (vierachs_bahn.Schlichtbahn, wendel_bahnen = Anzahl): je Bahn eine Wendel mit der Steigung des
    Gewindes von vorn in der Luft (Freivorschub, bis freiwege.VORLAUF vor der Stange) bis hinter
    das Teilende (Überlauf), dann radial heraus und im Eilgang über der Stange nach vorn – C dreht
    dabei weiter, nie zurück. Die Winkel: genau auf der Wendel, a = Mitte + Steigung · φ / 360.
    ValueError wie bahn_enden()."""
    from . import freiwege as fw
    from . import vierachs_bahn as vb

    vorne, hinten = bahn_enden(g, form, enden)
    p = g.steigung
    sicher = max(enden.stange_radius, g.r_aussen) + enden.sicherheit
    punkte = [vb.Punkt(True, vorne, sicher, 0.0)]
    phi = 0.0
    umdrehungen = 0.0
    r_min = math.inf
    for gang in range(g.gaenge):
        for u, r in lagen:
            luft_bis = enden.a_stange_vorne + breite_bis(form, enden.stange_radius - r)
            basis = g.a0 + gang * g.teilung + u  # a = basis + p · φ / 360
            phi_start = (vorne - basis) * 360.0 / p
            # C dreht nur in eine Richtung (g.drehung): den Anfang um ganze Umdrehungen dorthin,
            # wo C gerade steht oder ein Stück weiter.
            if g.drehung < 0:
                phi_start -= 360.0 * math.ceil((phi_start - phi) / 360.0 - 1e-9)
            else:
                phi_start += 360.0 * math.ceil((phi - phi_start) / 360.0 - 1e-9)
            phi_ende = phi_start + (hinten - vorne) * 360.0 / p
            schritte = max(1, int(math.ceil(abs(phi_ende - phi_start) / schritt_grad - 1e-9)))
            winkel = phi_start + (phi_ende - phi_start) * np.arange(schritte + 1) / schritte
            # Der Schnittvorschub beginnt freiwege.VORLAUF Weg vor der Stange: dort ein Punkt.
            # Längs der Wendel ist das kaum Weg in a (2 mm Weg am Ø 40 sind 0,08 mm längs) – mit
            # VORLAUF längs gerechnet fuhr der Anlauf 0,4 Umdrehungen im Schnittvorschub.
            umfang = math.hypot(2 * math.pi * max(r, 1.0), p)
            grenze = luft_bis + fw.VORLAUF * abs(p) / umfang
            if hinten < grenze < vorne:
                winkel = np.sort(np.append(winkel, phi_start + (grenze - vorne) * 360.0 / p))
                if g.drehung < 0:
                    winkel = winkel[::-1]
            # Auf der Wendel: a fällt je Umdrehung um die Steigung. Der Anfang liegt um ganze
            # Umdrehungen verschoben (oben) – am Teil derselbe Winkel, a ab „vorne“ gezählt.
            a = vorne + p * (winkel - phi_start) / 360.0
            a[-1] = hinten  # genau (ohne Rundung)
            punkte.append(vb.Punkt(True, vorne, sicher, float(winkel[0])))
            punkte.append(vb.Punkt(True, vorne, float(r), float(winkel[0])))
            for k in range(1, len(a)):
                # Frei, solange das Werkzeug dorthin noch vor der Stange ist (bis VORLAUF davor).
                frei = a[k] >= grenze - 1e-9
                punkte.append(vb.Punkt(False, float(a[k]), float(r), float(winkel[k]), frei=frei))
            punkte.append(vb.Punkt(True, hinten, sicher, float(winkel[-1])))
            phi = float(winkel[-1])
            umdrehungen += abs(phi_ende - phi_start) / 360.0
            r_min = min(r_min, float(r))
    punkte.append(vb.Punkt(True, vorne, sicher, phi))
    return vb.Schlichtbahn(
        punkte,
        umdrehungen,
        r_min,
        kammhoehe,
        wendel_bahnen=len(lagen) * g.gaenge,
    )


# --- Die Vorschau im Assistenten ---------------------------------------------------------------


@dataclass
class Vorschau:
    """Beide Schritte grob genug für das Fenster – genau wie die Operationen (dieselben Bahnen)."""

    rundung: object = None  # vierachs_bahn.Schlichtbahn
    kanten: object = None
    lagen_rundung: list = field(default_factory=list)
    lagen_kanten: list = field(default_factory=list)
    stufen: int = 0  # Tiefen der Rundung (Stufen nach ap und die fertige Tiefe)
    rest_grund: float = 0.0
    rest_kanten: float = 0.0
    eindringen: float = 0.0
    satz: str = ""  # was nicht geht (leer: es geht)
    satz_kanten: str = ""  # die Kanten gehen nicht so (die Rundung schon)


def vorschau(
    g, kugel, kanten_form, weg, zustellung, seitlich, kammhoehe, enden_kugel, enden_kanten
):
    """Schritt 1 mit der Kugel `kugel`, Schritt 2 mit `kanten_form` auf dem Weg `weg` (None: ohne
    Kanten) – Bahnen, Rest und Eindringen gegen das Profil. Auch für einen Nebenrechner (nur Daten
    hinein und heraus)."""
    r_oben = enden_kugel.stange_radius if enden_kugel.r_oben is None else enden_kugel.r_oben
    plan_r = rundung(g, kugel, zustellung, kammhoehe, r_oben=r_oben, seitlich=seitlich)
    if plan_r.satz:
        return Vorschau(satz=plan_r.satz)
    b = plan_r.bereiche
    try:
        bahn_r = bahn(g, kugel, plan_r.lagen, enden_kugel, kammhoehe=kammhoehe)
    except ValueError as fehler:
        return Vorschau(satz=str(fehler))
    ergebnis = Vorschau(
        rundung=bahn_r, lagen_rundung=plan_r.lagen, stufen=plan_r.extra.get("tiefen", 1)
    )
    schritte = [(kugel, plan_r.lagen)]
    ergebnis.rest_grund, _e = abweichung(g, schritte, stellen(b.grund))
    if kanten_form is not None and (b.kante_links or b.kante_rechts):
        plan_k = kanten(g, kanten_form, weg, kammhoehe, vorher=schritte)
        if plan_k.satz:
            ergebnis.satz_kanten = plan_k.satz
        else:
            try:
                ergebnis.kanten = bahn(g, kanten_form, plan_k.lagen, enden_kanten)
                ergebnis.lagen_kanten = plan_k.lagen
                schritte.append((kanten_form, plan_k.lagen))
            except ValueError as fehler:
                ergebnis.satz_kanten = str(fehler)
    kante = np.concatenate([stellen(b.kante_links), stellen(b.kante_rechts)])
    if len(kante):
        ergebnis.rest_kanten, _e = abweichung(g, schritte, kante)
    _r, ergebnis.eindringen = abweichung(g, schritte)
    return ergebnis
