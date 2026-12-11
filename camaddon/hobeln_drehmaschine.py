# SPDX-License-Identifier: LGPL-2.1-or-later
"""Dichtnut hobeln an der Drehmaschine – die Hauptspindel dreht das Teil, die Werkzeugspindel
stellt die Klinge (Manuel, 2026-11-15: „bei mir auf der maschine muss eine auser mittige eckige nut
auch hobeln gehen .. und da sollte man einfach die c4 (hauptspindel) und die C1 (werkzeug spindel)
berechnen ... um die nut herstellen zu können“).

Die Bahn bleibt, wie hobeln_bahn sie für die Fräse rechnet: X, Y, Z im Teil (dem Job), je Satz der
Winkel der Klinge als Notiz „(SPINDEL w)“ – w = Richtung der Bahn im Teil + Versatz des Werkzeugs.
An der Drehmaschine steht die Nut in der Stirn eines Teils im Futter; das axiale Stoßwerkzeug sitzt
im Werkzeugantrieb. befehle() macht daraus die Sätze der Maschine, auf einem von zwei Wegen
(weg_waehlen):

- **Y** (WEG_Y): Es gibt eine feste Stellung der Hauptspindel, in der die ganze Bahn im Rahmen von
  X und Y liegt (stirnseite.Rahmen – Y bis zum eingestellten Anteil ihres Wegs). Die Hauptspindel
  steht dort (geklemmt), X und Y fahren die Nut wie an der Fräse, die Werkzeugspindel dreht die
  Klinge in Fahrtrichtung. Gesucht wird die Stellung, die am wenigsten von 0 weg ist.
- **polar** (WEG_POLAR): ohne Y oder wenn Y nirgends reicht. Die Hauptspindel dreht das Teil, X
  fährt radial (Y auf der Drehachse): der Punkt (r, α) der Nut liegt bei X = r, das Teil ist um −α
  gedreht. Zwischen zwei Sätzen fährt die Steuerung X und C linear – im Teil wird daraus ein
  Bogen statt der Sehne; die Sätze werden so geteilt, dass er höchstens TOLERANZ neben ihr liegt.
  Gefahren wird in G93 (1 ÷ Zeit): die Zeit aus dem Weg im Teil mit dem Hubvorschub, nie kürzer,
  als die Hauptspindel mit ihrer Höchstgeschwindigkeit dreht – nahe der Drehmitte dreht sie
  schnell (bei r 2 mm und 6 m/min Hub 2 700 °/s), dort fährt die Klinge langsamer. Näher als
  R_MIN an der Drehmitte (oder durch sie hindurch) geht polar nicht – ein Satz sagt es.

Mehrere feste Stellungen nacheinander (Y reicht für Teile der Nut) gibt es nicht: Beim Wechsel
müsste die Klinge mitten in der Nut senkrecht wieder hinein – ins volle Material, das sie nur
flach in Fahrtrichtung anschneiden darf (Manuel, 2026-11-14: „an einem geraden Stück in einer
Rampe ins Bauteil“).

**Der Winkel der Werkzeugspindel** ist die Fahrtrichtung im mitdrehenden Teil, ins Maschinensystem
gedreht: Ist das Teil um φ gedreht (stirnseite.gedreht: ein Punkt des Teils steht um φ gegen den
Uhrzeigersinn weiter, von vorn auf das Futter gesehen), zeigt eine Richtung θ des Teils an der
Maschine nach θ + φ – die Notiz wird w + φ. Ein Kreis um die Drehmitte (polar, φ = −α, θ = α + 90°)
hat so einen festen Winkel: Die Werkzeugspindel steht, nur das Teil dreht – wie beim Stechdrehen.
Der Winkel zählt gegen den Uhrzeigersinn von vorn (DIN 66217: +C rechtsherum um +Z, Z aus dem
Futter zum Werkzeug) wie an der Fräse; zählt die C-Achse des Antriebs gegen die Norm (Haken
„dreht nach DIN 66217“ aus), dreht das Programm das Vorzeichen um (postprozessor).

Die Sätze sind „ohne TCPM“ wie die der Stirnseite (stirnseite.befehle): X, Y im Rahmen der Maschine
bei C 0, C (die Hauptspindel) dreht das Teil darunter – so lesen sie das Prüffenster und der
Postprozessor. Läuft ohne Oberfläche.
"""

import math
from dataclasses import dataclass

from . import stirnseite as st
from .sprache import tr

WEG_Y = "y"
WEG_POLAR = "polar"
WINKEL_RASTER = 0.5  # ° – so fein wird die feste Stellung der Hauptspindel für den Y-Weg gesucht
R_MIN = 1.0  # mm – näher an der Drehmitte fährt der polare Weg nicht
TOLERANZ = (
    0.001  # mm – so weit darf die Schneide im Teil zwischen zwei Sätzen neben der Sehne liegen
)
# In höchstens so viele Stücke wird ein Satz geteilt. Seit die Bahn Geraden als einen Satz bringt
# (hobeln_bahn._ausduennen), dreht C4 polar in einem Satz bis knapp 180° – in SPRUNG_MIN geteilt
# 360 Stücke. Mit 64 blieben am Rechteck 40 × 25 (lange Seite: 90° in einem Satz) 1,4° je Stück:
# SPOS springt, 0,0009 mm in der Wand, die Schneide 0,0019 mm neben der Bahn (TOLERANZ 0,001).
TEILE_MAX = 1024
# ° – so weit darf C1 polar je Satz mindestens springen (_gerade), auch wo die Richtung im Teil
# gleich bleibt (gerade Seite: dort hat die Klinge die volle Luft, Nut 3 – Klinge 2,9). Gemessen
# (test_hobeln_drehmaschine, SPOS springt am Satzanfang): 0,1° und 0,5° Kreisnut Luft 0,0074 mm,
# Rechteck 0,0063 mm – 0,5° mit 53 153 statt 163 970 Zeilen (Rechteck); 1° Kreis 0,0023 mm;
# ohne Teilen −0,0031 mm.
SPRUNG_MIN = 0.5
# °/min – so schnell dreht die Hauptspindel ohne Angabe an der Maschine (export: 100 U/min).
C_GESCHWINDIGKEIT = 36000.0
SPINDEL = "SPINDEL"  # wie hobeln_bahn.SPINDEL – die Notiz mit dem Winkel vor einem Satz
GENAU = 1e-9


@dataclass(frozen=True)
class Weg:
    """Wie die Drehmaschine die Nut fährt (weg_waehlen)."""

    art: str  # WEG_Y oder WEG_POLAR
    winkel: float = 0.0  # WEG_Y: so weit steht das Teil gedreht (Grad, stirnseite.gedreht)
    r_min: float = math.inf  # mm – so nah kommt die Bahn der Drehmitte
    r_max: float = 0.0
    ohne_y: bool = False  # die Maschine hat keine Y-Achse

    def text(self, haupt="C", werkzeug="C"):
        """Die Zeile im Assistenten: welcher Weg, mit den Namen der Achsen (`haupt`, `werkzeug`)."""
        if self.art == WEG_Y:
            return tr("hd.weg.y", haupt=haupt, werkzeug=werkzeug, winkel=_grad(self.winkel))
        if self.ohne_y:
            return tr("hd.weg.polar_ohne_y", haupt=haupt, werkzeug=werkzeug, r=_mm(self.r_min))
        return tr("hd.weg.polar", haupt=haupt, werkzeug=werkzeug, r=_mm(self.r_min))


def _mm(wert):
    from . import einheiten

    return einheiten.text(wert, einheiten.LAENGE)


def _grad(wert):
    w = (wert + 180.0) % 360.0 - 180.0
    return f"{w:.1f}".replace("-0.0", "0.0").rstrip("0").rstrip(".")


def ist_hobeln(befehle_):
    """Trägt die Bahn Winkel der Klinge (Dichtnut hobeln, „(SPINDEL …)“)?"""
    return any(_spindel_wert(b.Name) is not None for b in befehle_)


def _spindel_wert(name):
    """Der Winkel einer Notiz „(SPINDEL 12.345)“ – None, wenn sie keine ist."""
    if not name.startswith("(" + SPINDEL + " "):
        return None
    try:
        return float(name.strip("()").split()[1])
    except (IndexError, ValueError):
        return None


def ohne_y(rahmen):
    """Hat die Maschine keine Y-Achse (der Rahmen in Y nur die Drehachse)?"""
    return rahmen.y_max - rahmen.y_min < st.SCHRITTE_AB_Y


def _huelle(punkte):
    """Die konvexe Hülle [(x, y)] der Punkte (Andrews Monotone Chain) – für den Y-Weg reicht sie:
    Liegt sie im Rahmen (einem Rechteck), liegt alles darin."""
    p = sorted({(round(x, 6), round(y, 6)) for x, y in punkte})
    if len(p) <= 2:
        return p

    def kreuz(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    unten, oben = [], []
    for q in p:
        while len(unten) >= 2 and kreuz(unten[-2], unten[-1], q) <= 0:
            unten.pop()
        unten.append(q)
    for q in reversed(p):
        while len(oben) >= 2 and kreuz(oben[-2], oben[-1], q) <= 0:
            oben.pop()
        oben.append(q)
    return unten[:-1] + oben[:-1]


def _xy_der_bahn(befehle_):
    """[(x, y)] aller Stellen der Bahn mit X und Y (auch der Eilgänge über der Nut)."""
    x = y = None
    ergebnis = []
    for b in befehle_:
        if b.Name.upper() not in ("G0", "G00", "G1", "G01"):
            continue
        x = float(b.Parameters["X"]) if "X" in b.Parameters else x
        y = float(b.Parameters["Y"]) if "Y" in b.Parameters else y
        if x is not None and y is not None:
            ergebnis.append((x, y))
    return ergebnis


def weg_waehlen(punkte, rahmen):
    """Der Weg (Weg) für eine Bahn durch die Stellen `punkte` [(x, y)] im Teil an der Maschine mit
    dem Rahmen `rahmen` (stirnseite.Rahmen): mit Y, wenn eine feste Stellung der Hauptspindel alle
    in den Rahmen bringt – die nächste an 0 –, sonst polar. ValueError mit einem Satz, wenn beides
    nicht geht."""
    if not punkte:
        raise ValueError(tr("hd.grund.leer"))
    cx, cy = rahmen.mitte
    radien = [math.hypot(x - cx, y - cy) for x, y in punkte]
    r_min, r_max = min(radien), max(radien)
    keine_y = ohne_y(rahmen)
    if not keine_y:
        huelle = _huelle(punkte)
        schritte = int(round(360.0 / WINKEL_RASTER))
        # Von 0 aus abwechselnd nach beiden Seiten: die erste Stellung, die passt, ist die nächste.
        for k in range(schritte // 2 + 1):
            for winkel in ((0.0,) if k == 0 else (k * WINKEL_RASTER, -k * WINKEL_RASTER)):
                if all(st.erreichbar(rahmen, x, y, winkel) for x, y in huelle):
                    return Weg(WEG_Y, winkel, r_min, r_max, False)
    if r_min < R_MIN:
        raise ValueError(tr("hd.grund.mitte", r=_mm(r_min), r_min=_mm(R_MIN)))
    if cx + r_max > rahmen.x_max + st.KANTE or cx + r_min < rahmen.x_min - st.KANTE:
        raise ValueError(tr("hd.grund.x", r=_mm(r_max)))
    if not (rahmen.y_min - st.KANTE <= cy <= rahmen.y_max + st.KANTE):
        raise ValueError(tr("hd.grund.x", r=_mm(r_max)))
    return Weg(WEG_POLAR, 0.0, r_min, r_max, keine_y)


def weg_der_bahn(befehle_, rahmen):
    """weg_waehlen() für die Sätze einer Operation (Path-Befehle)."""
    return weg_waehlen(_xy_der_bahn(befehle_), rahmen)


def befehle(befehle_, rahmen, weg=None, c_geschwindigkeit=None, programm=False, bericht=None):
    """Die Sätze der Hobelbahn `befehle_` (Path-Befehle im Teil, mit „(SPINDEL w)“) an der
    Drehmaschine mit dem Rahmen `rahmen`: X, Y im Rahmen bei C 0, C (die Hauptspindel, mit dem
    Buchstaben und Drehsinn des Rahmens) und je Satz die Notiz „(SPINDEL w)“ mit dem Winkel der
    Werkzeugspindel an der Maschine. `weg`: ohne weg_der_bahn(). `c_geschwindigkeit` (°/min): so
    schnell dreht die Hauptspindel höchstens (polar). `programm`: ohne Y-Achse kein Y-Wort (wie
    stirnseite.befehle). `bericht` (ein dict): bekommt den Weg und „langsamer“ – das kleinste
    Verhältnis von Hub zu gefahrenem Vorschub (1: nirgends gebremst). ValueError mit einem Satz,
    wenn es nicht geht."""
    import Path

    befehle_ = list(befehle_)
    if weg is None:
        weg = weg_der_bahn(befehle_, rahmen)
    umrechnung = _Umrechnung(rahmen, weg, c_geschwindigkeit, Path.Command, programm)
    raus = umrechnung.rechne(befehle_)
    if bericht is not None:
        bericht.update(weg=weg, langsamer=umrechnung.langsamer)
    return raus


class _Umrechnung:
    def __init__(self, rahmen, weg, c_geschwindigkeit, befehl, programm):
        self.r = rahmen
        self.weg = weg
        self.c_max = max(float(c_geschwindigkeit or C_GESCHWINDIGKEIT), 1.0)  # °/min
        self.befehl = befehl
        self.ohne_y = programm and ohne_y(rahmen)
        self.pos = [None, None, None]  # die Schneide im Teil
        self.winkel = None  # so weit ist das Teil gedreht (Grad, fortlaufend)
        self.w = None  # der Winkel der Klinge im Teil (Grad, fortlaufend) – zuletzt gefahren
        self.w_neu = None  # … aus der Notiz vor dem nächsten Satz
        self.f = None  # mm/s, wie FreeCAD ihn führt
        self.g93 = False
        self.f_g93 = None
        self.langsamer = 1.0  # das kleinste Verhältnis Zeit nach Vorschub ÷ Zeit des Satzes
        self.raus = []

    # --- Lage ------------------------------------------------------------------------------

    def _winkel_fuer(self, x, y):
        """Wie weit das Teil gedreht steht, wenn die Schneide auf (x, y) im Teil ist."""
        if self.weg.art == WEG_Y:
            return self.weg.winkel
        cx, cy = self.r.mitte
        ziel = -math.degrees(math.atan2(y - cy, x - cx))
        if self.winkel is None:
            return ziel
        return self.winkel + ((ziel - self.winkel + 180.0) % 360.0 - 180.0)

    def _xy(self, x, y, winkel):
        if self.weg.art == WEG_POLAR:
            cx, cy = self.r.mitte
            return cx + math.hypot(x - cx, y - cy), cy  # genau auf der Drehachse, ohne Rundung
        return st.gedreht(self.r, x, y, winkel)

    def _woerter_xy(self, mx, my):
        return {"X": mx} if self.ohne_y else {"X": mx, "Y": my}

    # --- Ausgabe ---------------------------------------------------------------------------

    def _notiz(self, w, winkel):
        """Die Notiz mit dem Winkel der Werkzeugspindel an der Maschine (w im Teil + Drehung)."""
        self.raus.append(self.befehl(f"({SPINDEL} {w + winkel:.3f})"))

    def _g94(self):
        if self.g93:
            self.raus.append(self.befehl("G94"))
            self.g93 = False
            self.f_g93 = None
            return True
        return False

    def _c_wort(self, winkel):
        return winkel * self.r.drehsinn

    def _eilgang(self, ziel, w):
        self._g94()
        x, y, z = ziel
        werte = {}
        if x is not None and y is not None:
            winkel = self._winkel_fuer(x, y)
            werte.update(self._woerter_xy(*self._xy(x, y, winkel)))
            if self.winkel is None or abs(winkel - self.winkel) > GENAU:
                werte[self.r.buchstabe] = self._c_wort(winkel)
            self.winkel = winkel
        if z is not None:
            werte["Z"] = z
        if w is not None and self.winkel is not None:
            self._notiz(w, self.winkel)
            self.w = w
        elif w is not None:
            self.w_neu = w  # noch keine Stelle in X, Y: der Winkel gilt dem nächsten Satz
        if werte:
            self.raus.append(self.befehl("G0", werte))
        self.pos = [x, y, z]

    def _abweichung(self, von, nach, winkel0, winkel1):
        """Wie weit die Schneide im Teil neben der Sehne von `von` nach `nach` liegt, wenn die
        Maschine X, Y und C linear fährt – in der Mitte des Satzes (dort am weitesten)."""
        m0, m1 = self._xy(von[0], von[1], winkel0), self._xy(nach[0], nach[1], winkel1)
        mx, my, mw = (m0[0] + m1[0]) / 2.0, (m0[1] + m1[1]) / 2.0, (winkel0 + winkel1) / 2.0
        ux, uy = st.gedreht(self.r, mx, my, -mw)
        return math.hypot(ux - (von[0] + nach[0]) / 2.0, uy - (von[1] + nach[1]) / 2.0)

    def _gerade(self, ziel, w, f):
        von = list(self.pos)
        if None in von or None in ziel or self.winkel is None:
            # Noch keine Stelle in X, Y: der Satz, wie er ist (nur Z).
            werte = {k: v for k, v in zip("XYZ", ziel, strict=True) if v is not None}
            if f is not None:
                werte["F"] = f
            self._g94()
            if w is not None and self.winkel is not None:
                self._notiz(w, self.winkel)
                self.w = w
            self.raus.append(self.befehl("G1", werte))
            self.pos = [ziel[k] if ziel[k] is not None else von[k] for k in range(3)]
            return
        w0 = self.w if self.w is not None else w
        w1 = w if w is not None else w0
        winkel0, winkel1 = self.winkel, self._winkel_fuer(ziel[0], ziel[1])
        teile = 1
        if self.weg.art == WEG_POLAR and abs(winkel1 - winkel0) > GENAU:
            abw = self._abweichung(von, ziel, winkel0, winkel1)
            if abw > TOLERANZ:
                # Die Abweichung fällt mit dem Quadrat der Teilung.
                teile = min(TEILE_MAX, int(math.ceil(math.sqrt(abw / TOLERANZ))))
        if self.weg.art == WEG_POLAR and w0 is not None:
            # Polar dreht C1 je Satz um die Richtung im Teil UND die Drehung von C4 (C1 = θ + φ).
            # Springt die Werkzeugspindel am Satzanfang auf den neuen Winkel (SPOS im Satz), steht
            # die Klinge dort um ΔC1 quer – an der Fräse nur um Δθ. Kreisnut R 12 um (18, 0) ohne
            # Teilen: 0,003 mm in der Wand (linear 0,010 Luft). Darum so fein geteilt, dass ΔC1 je
            # Satz nicht über Δθ des ganzen Satzes liegt (was die Fräse fährt), mindestens
            # SPRUNG_MIN.
            d_c1 = abs((w1 - w0) + (winkel1 - winkel0))
            grenze = max(abs(w1 - w0), SPRUNG_MIN)
            if d_c1 > grenze:
                teile = min(TEILE_MAX, max(teile, int(math.ceil(d_c1 / grenze))))
        for k in range(1, teile + 1):
            t = k / teile
            q = tuple(a + t * (b - a) for a, b in zip(von, ziel, strict=True))
            wq = None if w0 is None else w0 + t * (w1 - w0)
            self._satz(q, wq, f if k == 1 else None)

    def _satz(self, q, w, f):
        """Ein Satz im Vorschub zur Stelle `q` im Teil mit dem Winkel `w` der Klinge im Teil."""
        winkel = self._winkel_fuer(q[0], q[1])
        mx, my = self._xy(q[0], q[1], winkel)
        werte = {**self._woerter_xy(mx, my), "Z": q[2]}
        dreht = abs(winkel - self.winkel) > GENAU
        if dreht:
            werte[self.r.buchstabe] = self._c_wort(winkel)
        vorschub = f if f is not None else self.f
        if w is not None:
            self._notiz(w, winkel)
        if dreht and vorschub:
            from .vierachs_bahn import _anderes_f

            if not self.g93:
                self.raus.append(self.befehl("G93"))
                self.g93 = True
            weg = math.dist(self.pos, q)
            zeit = max(weg, 1e-6) / (vorschub * 60.0)  # min, mit dem Hub im Teil
            # Nie schneller, als die Hauptspindel dreht (nahe der Drehmitte).
            zeit_c = abs(winkel - self.winkel) / self.c_max
            if zeit_c > zeit:
                self.langsamer = min(self.langsamer, zeit / zeit_c)
                zeit = zeit_c
            self.f_g93 = _anderes_f(1.0 / zeit / 60.0, self.f_g93)
            werte["F"] = self.f_g93
        else:
            zurueck = self._g94()
            if (zurueck or f is not None) and vorschub:
                werte["F"] = vorschub
        self.raus.append(self.befehl("G1", werte))
        self.winkel = winkel
        self.pos = list(q)
        if w is not None:
            self.w = w

    # --- Lesen -----------------------------------------------------------------------------

    def rechne(self, befehle_):
        for b in befehle_:
            name = b.Name.upper()
            wert = _spindel_wert(b.Name)
            if wert is not None:
                self.w_neu = wert
                continue
            if name.startswith("(") or not name:
                self.raus.append(b)
                continue
            p = dict(b.Parameters)
            if name == "G91":
                raise ValueError(tr("st.g91"))
            if name in ("G0", "G00", "G1", "G01"):
                ziel = tuple(float(p[a]) if a in p else self.pos[k] for k, a in enumerate("XYZ"))
                w, self.w_neu = self.w_neu, None
                if name in ("G0", "G00"):
                    self._eilgang(ziel, w)
                else:
                    f = float(p["F"]) if "F" in p else None
                    if f is not None:
                        self.f = f
                    self._gerade(ziel, w, f)
                continue
            if name in ("G2", "G02", "G3", "G03"):
                raise ValueError(tr("hd.grund.bogen"))  # die Hobelbahn hat nur Geraden
            self.raus.append(b)
        self._g94()
        return self.raus
