# SPDX-License-Identifier: LGPL-2.1-or-later
"""3D, die Bahn „3D-Schruppen“ (W-006 4.2 Punkt 1, Schruppen ebenenweise): das Rohteil über
Freiformflächen – Kuppeln, Rundungen, Schrägen – in Lagen von oben wegräumen, mit dem Kern des
Räumens (raeumen_bahn): Ringe bei vollem ap und schmalem ae, im Gleichlauf, ohne Wenden, hinein
aus dem Freien oder über die Rampe.

- **Hauptlagen** vom Rohteil bis auf den tiefsten Punkt der gewählten Flächen plus Aufmaß, je
  höchstens ap (und die Schneidenlänge): Gesperrt ist, wo die Hüllfläche des ganzen Teils – der
  Fräser um das Aufmaß größer – über der Lage liegt; der Rest wird geräumt wie beim Räumen (die
  Varianten „rohteil“, „morph“ und „inseln“ gerechnet, die schnellste zählt).
- **Zwischenlagen:** Über einer Freiformfläche ließe jede Hauptlage eine Treppe bis ap hoch
  stehen. Darum nach jeder Hauptlage Zwischenlagen im Abstand ZWISCHEN hinauf bis zur vorigen
  Hauptlage, von oben nach unten – sie räumen nur, wo über der Lage noch Material steht, das der
  Fräser dort erreicht. Ein Raster merkt sich je Zelle, bis wohin das Material noch reicht
  (gesenkt, wo die Stirn darüber fuhr); die Ringe laufen von außen bis an die Fläche, nur wo
  unter der Stirn Material ist. Bei der kleinen Tiefe dürfen die Ringe weiter auseinander: so
  viel Material je mm wie in der Hauptlage (ae · ap gleich), höchstens der Radius.
- Der Eilgang hinab endet über dem höchsten Material unter der Stirn (das Raster).
- **Restschruppen** (W-006 4.2 Punkt 2, P-2026-10-02-02): Mit `davor` (die Form des größeren
  Fräsers, der vorher schruppte) beginnt das Raster nicht mit dem vollen Rohteil, sondern mit
  dem, was der große stehen ließ: je Zelle die tiefste Lage seiner ebenen Stirn über ihr – so
  tief, wie seine Hüllfläche ihn lässt, gleitend über seine Scheibe (`_nach_davor`; ohne die
  Treppe seiner Lagen, die nimmt das Schlichten). Dann räumt jede Lage wie eine Zwischenlage:
  nur wo darüber Material steht, das dieser erreicht – in engen Lücken, Ecken, Kehlen.
- **Materialstand** (W-012, materialstand): Mit `stand` beginnt das Raster mit dem, was die
  Operationen davor im Job übrig ließen. Steht über den Lagen nicht überall das volle Rohteil,
  räumt jede Lage wie beim Restschruppen nur, wo Material steht (die Varianten fallen dann
  weg), und die Lagen beginnen am höchsten Material, das der Fräser erreicht.

Gerechnet in x, y, z des Jobs (bahn.Punkt). Läuft ohne Oberfläche.
"""

import dataclasses
import math
from dataclasses import dataclass, field

import numpy as np

from . import bahn as bn
from . import fahrzeit as fz
from . import formteile as ft
from . import hoehenfeld as hf
from . import kern
from . import kontur_bahn as kb
from . import raeumen_bahn as rb
from . import ringgrenze as rg
from . import schlichten3d_bahn as sb
from . import vierachs_bahn as vb
from . import vierachs_planbahn as vp
from .sprache import tr

ZWISCHEN = 1.0  # mm – Vorschlag: so weit liegen die Zwischenlagen auseinander (0: keine)
KONTUR = "kontur"  # Variante: saubere Z-Stufen entlang der Kontur ohne unnötiges Abheben
RAEUMEN = "raeumen"  # nur die bisherigen Räum-Varianten (rohteil, morph, inseln)
# Variante: gerade Zeilen längs einer durchlaufenden Schräge (_entlang). Ohne Vorgabe nimmt die
# Automatik sie, wo sie geht (Manuel, 2026-12-19: „schau das C der standart ist aber man andere
# sachen irgendwie auch auswählen kann“) – planen(), _entlang_von_selbst.
ENTLANG = "entlang"
# „Entlang“ räumt nur über den gewählten Flächen. Steht laut Rohteil rings um sie mehr als das
# (mm³, `drumherum` der Räum-Varianten), bliebe es stehen: Dann bleibt die Automatik beim Räumen.
# 100 mm³ ist so gut wie nichts: Am „testteil schräge“ lässt „Entlang“ selbst 2351 mm³ Treppe
# stehen, das Räumen 1841 (test_schruppen3d, Abschnitt f).
ENTLANG_DRUMHERUM = 100.0
# Und so weit (mm) darf das Rohteil von oben gesehen über die gewählten Flächen hinausstehen:
# Hinter den Enden der Zeilen und neben ihnen räumt „Entlang“ nicht bis hinab. Gemessen am
# „testteil schräge“ (2026-12-19, gegenüber dem Räumen): Rohteil 0,5 mm länger +163 mm³, 1 mm
# länger +593, ringsum 1 mm +933, 5 mm länger +2574. Bis 1 mm (das übliche Aufmaß) bleibt
# zusammen weniger stehen als bei „Kontur“, das die Automatik dort bisher nahm; darüber bleibt
# sie beim Bisherigen.
ENTLANG_UEBERSTAND = 1.0
# So dick (mm, senkrecht zur Fläche, über dem Aufmaß) darf die Treppe zwischen zwei Zeilen von
# „Entlang“ höchstens sein, damit die Automatik es nimmt (Schruppbahn.stufe_dicke). Manuel,
# 2026-12-19: „es sollte halt immer so sein das beim schlichten nicht all zu viel steht … sinds
# 3 mm ists egal fürs schlichten ... sind 30 mm wirds schwirg“. Eine feste Grenze, nicht mit der
# Teilgröße: Die Treppe ist höchstens etwa so dick wie der Zeilenabstand (an Kanten bis 1,14-fach
# gemessen) – sie wächst mit dem Fräser (ae), nicht mit dem Teil (gemessen bis × 20, klaer4).
ENTLANG_REST_HOECHSTENS = 3.0
SCHRITT = rb.SCHRITT  # mm – das Raster
VORSCHAU_SCHRITT = rb.VORSCHAU_SCHRITT
MATERIAL = 0.05  # mm – so viel muss über der Lage stehen, damit es als Material zählt
MINDESTFLAECHE = 2.0  # mm² – weniger Material auf einer Zwischenlage: nichts zu tun
# So weit dürfen die Ringe vom Linienzug aus dem Raster abweichen (Anteil des Rasters): Die
# Höhenlinien des Abstands laufen in kleinen Zacken (die Zellen des Gesperrten), an denen die
# Maschine hielte. Zum Teil hin bleibt das Gesperrte um eine Zelle breiter – sicher.
GLAETTEN = 0.4
GLEICH = rb.GLEICH
# Der Ring an der Wand aus der genauen Grenze (ringgrenze, Spezifikation Strategien 13.6) statt
# aus den Zellen – abschaltbar für den Vergleich.
GENAUE_GRENZE = True
# Nur im Raster der fertigen Bahn: Im gröberen der Vorschau (1 mm) hält die genaue Grenze auf
# keiner Lage (gemessen vom Gegenprüfer, 2026-11-13: 19 von 19 Lagen zurück) – sie kostete dort nur
# Rechenzeit (0,5 → 2,0 s und 0,6 → 4,3 s). Mit einem um (1 ÷ 0,5)² weiter ins Freie gerückten Ring
# hielte sie auch dort, kostete am Geist aber 74 statt 2 s für die Vorschau (2026-11-13).
GENAU_BIS_RASTER = 0.5  # mm
# An der genauen Grenze zählt auf einer Zwischenlage als Material, was die Stirn des Rings an der
# Wand trifft (statt was die des Rings aus dem Raster träfe) – abschaltbar für den Vergleich.
RAND_ZAEHLT = True
# Ein Materialstand, der überall im Rohteil gleich hoch ist (so genau, mm), ist ein niedrigeres
# Rohteil (_mit_stand).
EBENER_STAND = 0.02
# Zwischenlagen von unten nach oben (Frage 4, Manuel am 2026-11-13: „a“; am 12.10. lieber „mit der
# ganzen Schneide“ als dünne Schichten): Jede Zwischenlage fräst nur den schmalen Streifen an der
# Wand, der über ihr noch steht, mit voller Tiefe bis zur Oberkante der Hauptlage – statt von oben
# je eine 1 mm dünne Scheibe über die ganze Breite (am Geist 69 Lagen, 19,2 m Vorschub für 11 % des
# Materials). Vorschlag für neue Operationen; gespeicherte behalten die alte Reihenfolge.
VON_UNTEN = True
# So breit darf die Stufe werden (mm, waagrecht, an der genauen Grenze gemessen): Eine Zwischenlage
# kommt erst dort, wo die Stufe seit der zuletzt gefrästen Lage sonst breiter würde – an steilen
# Wänden fällt so die Mehrzahl der Lagen weg, an flachen bleibt es bei jeder.
STUFE = 1.0
# Örtlich fährt der Ring nur, wo die Stufe mindestens so breit ist (kein Ring für 0,2 mm); was
# dort stehen bleibt, nimmt eine höhere Lage, sobald es breit genug ist.
STUFE_ORT = 0.5 * STUFE
# Ein Ring weiter draußen (die Stufe breiter als ae) fährt nur, wo er mehr als diesen Anteil von ae
# nimmt – den Rest nimmt der Ring dahinter mit.
STUFE_AUSSEN = 0.25
# Von unten auch mit Materialstand (Operationen davor im Job haben etwas weggenommen) – bis 0.370.0
# dann von oben. Gemessen (Bauer, 2026-11-14; Standardfräser, Aufmaß 0,3): Kuppel, Rohteil 25 auf
# 20 plangefräst 5,82 statt 6,30 min; Kuppel, ringsum schon geräumt 2,95 statt 3,42; Kegel 65°,
# Rohteil 40 auf 36 plangefräst 10,35 statt 12,94; Kuppel mit einer Tasche daneben 5,80 statt 6,27 –
# kein Einschnitt, nichts im Eilgang, nicht öfter senkrecht, Eingriff wie von oben. Die Mulde des
# Testteils bleibt bei 1,2945 min (dort öffnet sich eine Höhlung: der Abschnitt von oben).
# Abschaltbar für den Vergleich.
MIT_STAND = True
# _RUECKFALL – von unten ohne genaue Grenze (im Raster über GENAU_BIS_RASTER: die Vorschau, eine
# gröbere Auflösung; oder auf einer Lage, auf der ein Ring beim Nachrechnen nicht hält): Das Raster
# weiß je Zellmitte, bis wohin Material steht – was eine Lage stehen lässt, ist oft schmaler als
# eine Zelle. An der flachen Kuppel im Raster 1,0 endete der Eilgang hinab darum im Material
# (2,4 mm³: die Zelle galt als gefräst, ihr Rand stand noch), und das Einfahren von der freien
# Seite sah unter der Stirn nur einen dünnen Rand (Anteil 0,04, erlaubt wie im Streifen ae) statt
# der Säule bis zur Oberkante: fünfmal senkrecht ins Material (Gegenprüfer, 2026-11-13). Dort
# zählt zum Einfahren eine Zelle mehr Material, hinab und hinein geht es nur, wo nichts unter der
# Stirn steht, der Eilgang endet über dem, was sicher noch steht (`sicher`: gesenkt nur, wo auch
# die Nachbarn der Zelle gefräst sind), und die Stufe zählt eine Zelle schmaler (das Raster sieht
# sie bis eine Zelle zu breit: an der flachen Kuppel sonst zwei Ringe je Lage statt einem, die
# Vorschau 7,25 statt 6,71 min). Gemessen in der Vorschau: flache Kuppel 6,71 (fertig 6,22),
# Kuppel 4,25 (4,93), Kuppel + 5 4,74 (5,41) min – nichts im Eilgang, nie senkrecht ins Material.


@dataclass
class Schruppbahn:
    """Ergebnis von planen()."""

    punkte: list  # [bahn.Punkt], der erste ist der Start (Eilgang, oben)
    lagen: int  # Hauptlagen mit Schnitt
    zwischenlagen: int  # Zwischenlagen mit Schnitt
    ringe: int
    laeufe: int
    z_min: float  # die tiefste Spitze (mm)
    laenge: float  # mm im Vorschub
    zeit: float  # Minuten (bahn.zeit)
    variante: str  # die Variante der Hauptlagen
    zeiten: dict = field(default_factory=dict)  # Minuten je gerechneter Variante
    rampen: int = 0
    # Mit Materialstand (W-012): was über den Flächen noch steht und was die Operationen davor
    # dort schon weggenommen haben (mm³), und welche das waren.
    noch: float = 0.0
    weg: float = 0.0
    davor: list = field(default_factory=list)
    # Was rings um die Flächen noch über dem Teil steht (mm³, _nur_ueber) – mit `nur_ueber` gilt
    # es als schon gefräst, sonst nimmt die Bahn es mit weg.
    drumherum: float = 0.0
    nur_ueber: bool = False
    # Nur „Entlang“: So dick (mm, senkrecht zur Fläche, über dem Aufmaß) bleibt zwischen zwei
    # Zeilen höchstens eine Stufe stehen (schlichten3d_bahn._stufen_dicke) – fürs Schlichten.
    stufe_dicke: float = 0.0


class _Lage3D(rb._Lage):
    """Eine Lage, die weiß, bis wohin das Material steht: Der Eilgang hinab endet über dem
    höchsten Material unter der Stirn – auch über einem Rest, den das Raster der Ringe nicht
    sieht."""

    hoehe = None  # (nx, ny): bis wohin das Material je Zelle reicht
    stempel = None  # (Maske, m): die Stirn um eine Zelle größer, für _hoechstes
    # Eine Zwischenlage von unten (_ringe_streifen): Wo ein Ring fährt, ist schon an der genauen
    # Grenze entschieden – der Streifen ist oft schmaler als eine Zelle, das Raster sähe ihn nicht.
    streifen = False
    runde_durch_luft = True  # die Runde ums Teil hängt an das Stück davor an

    def _schneidet(self, x, y, streng=False):
        if self.streifen:
            return True
        return super()._schneidet(x, y, streng)

    def _luft_unter(self, p):
        oben = _hoechstes(self.feld, self.hoehe, self.stempel, p[0], p[1])
        return oben <= self.lage + MATERIAL and self._nichts_unter(p)

    def _hinab(self, start, hoch):
        knapp = min(hoch, self.lage + self.w.sicherheit)
        oben = _hoechstes(self.feld, self.hoehe, self.stempel, start[0], start[1])
        return min(hoch, max(knapp, oben + self.w.sicherheit))

    def _material_oben(self, ort=None):
        """Wie im Räumen – dazu, was unter der Stirn über `ort` wirklich noch höher steht (ein
        Rest, den die Lage darüber nicht nahm): Der Eilgang hinab endet auch vor Rampe und Helix
        darüber."""
        oben = super()._material_oben(ort)
        if ort is not None and self.hoehe is not None:
            oben = max(oben, _hoechstes(self.feld, self.hoehe, self.stempel, ort[0], ort[1]))
        return oben

    def _rampe_ab(self, x, y):
        """Das höchste Material unter der Stirn längs der Rampe – höchstens die vorige Lage."""
        hoch = self.lage
        for a, b in zip(x, y, strict=False):
            hoch = max(hoch, _hoechstes(self.feld, self.hoehe, self.stempel, a, b))
        return min(self.vorige, hoch)


def _scheibe(radius, schritt):
    """(Maske, m): die Zellen einer Scheibe mit dem Radius um die Mitte (2m + 1)²."""
    m = max(0, int(math.ceil(radius / schritt)))
    d = np.arange(-m, m + 1) * schritt
    return (d[:, None] ** 2 + d[None, :] ** 2) <= radius * radius + 1e-12, m


def _hoechstes(feld, hoehe, stempel, x, y):
    """Das höchste Material unter dem Stempel um (x, y) – −inf, wenn keins."""
    maske, m = stempel
    i, j = feld.zellen([x], [y])
    ci, cj = int(i[0]), int(j[0])
    a0, b0 = max(ci - m, 0), max(cj - m, 0)
    a1, b1 = min(ci + m + 1, feld.nx), min(cj + m + 1, feld.ny)
    if a1 <= a0 or b1 <= b0:
        return -math.inf
    fenster = hoehe[a0:a1, b0:b1][maske[a0 - ci + m : a1 - ci + m, b0 - cj + m : b1 - cj + m]]
    return float(fenster.max()) if fenster.size else -math.inf


def _stempel_trifft(feld, maske, stempel, xs, ys):
    """Je Stelle (xs[k], ys[k]) wahr, wenn unter `stempel` mind. eine gesetzte Zelle der
    `maske` liegt – gerechnet im Rust-Rechenkern (`kern.stempel_zaehlen`, Rechnung 26); ohne Kern
    als Rückfall in Python."""
    xs = np.asarray(xs, dtype=float)
    ys = np.asarray(ys, dtype=float)
    if not len(xs):
        return np.zeros(0, dtype=bool)
    ci, cj = feld.zellen(xs, ys)
    if kern.bereit():
        anz = kern.stempel_zaehlen(maske, stempel[0], ci, cj)
        if anz is not None:
            return anz > 0.0
    s_maske, m = stempel
    out = np.zeros(len(ci), dtype=bool)
    for idx, (i0, j0) in enumerate(zip(ci, cj, strict=False)):
        i0, j0 = int(i0), int(j0)
        a0, b0 = max(i0 - m, 0), max(j0 - m, 0)
        a1, b1 = min(i0 + m + 1, feld.nx), min(j0 + m + 1, feld.ny)
        if a1 > a0 and b1 > b0:
            out[idx] = bool(
                maske[a0:a1, b0:b1][
                    s_maske[a0 - i0 + m : a1 - i0 + m, b0 - j0 + m : b1 - j0 + m]
                ].any()
            )
    return out


class _Aufweiten:
    """Masken um einen Radius aufweiten (Faltung mit der Scheibe über die FFT), je Radius die
    Scheibe im Frequenzraum einmal."""

    def __init__(self, feld):
        self.feld = feld
        self._kerne = {}
        self._zeilen = {}  # je Radius die Scheibe in Zeilen (raeumen_bahn._scheibe_zeilen)

    def __call__(self, maske, radius):
        if radius <= 0:
            return maske.copy()
        feld = self.feld
        m = max(0, int(math.ceil(radius / feld.schritt)))
        schluessel = (m, round(radius, 6))
        if schluessel not in self._zeilen:
            self._zeilen[schluessel] = rb._scheibe_zeilen(_scheibe(radius, feld.schritt)[0])
        zeilen = self._zeilen[schluessel]
        if rb.AUFWEITEN_OHNE_FFT and zeilen is not None and maske.dtype == bool:
            # Dieselbe Maske in ganzen Zahlen, ohne FFT (raeumen_bahn._aufgeweitet).
            return rb._aufgeweitet(maske, zeilen)
        scheibe, m = _scheibe(radius, feld.schritt)
        groesse = (feld.nx + 2 * m + 1, feld.ny + 2 * m + 1)
        if schluessel not in self._kerne:
            kern = np.zeros(groesse)
            kern[: 2 * m + 1, : 2 * m + 1] = scheibe
            self._kerne[schluessel] = np.fft.rfft2(kern)
        feld_g = np.zeros(groesse)
        feld_g[: feld.nx, : feld.ny] = maske
        gefaltet = np.fft.irfft2(np.fft.rfft2(feld_g) * self._kerne[schluessel], s=groesse)
        return gefaltet[m : m + feld.nx, m : m + feld.ny] > 0.5


def _breiter(gesperrt):
    """Das Gesperrte um eine Zelle breiter, auch diagonal (wie raeumen_bahn._flaeche)."""
    breiter = gesperrt.copy()
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            if di or dj:
                breiter |= np.roll(np.roll(gesperrt, di, 0), dj, 1)
    return breiter


def _ringe_zwischen(ablauf, feld, w, D, material, material_links, schritt, toleranz, aufweiten):
    """Die Ringe einer Zwischenlage: Höhenlinien des Abstands D zum Gesperrten, von außen nach
    innen bis an die Fläche. Der erste so weit draußen, dass er gerade ae vom äußersten Material
    nimmt (kein Ring für einen Span am Rand), die übrigen gleich weit bis D = 0, je höchstens
    1,1 · ae; jeder nur, wo unter seiner Stirn Material (`material`) ist – 3 mm Zugabe, damit
    kein Lauf an einer Zelle endet."""
    ae = w.zeilenabstand
    werte = D[material & np.isfinite(D)]
    if not werte.size:
        return
    erster = float(werte.max()) + feld.r - ae
    if erster <= 0:
        niveaus = [0.0]
    else:
        anzahl = max(1, int(math.ceil(erster / (1.1 * ae) - 1e-9)))
        niveaus = [erster * (anzahl - k) / anzahl for k in range(anzahl + 1)]
    breit = max(1, int(round(3.0 / schritt)))
    for nummer, niveau in enumerate(niveaus):
        ringe, nur = [], {}
        unter_stirn = aufweiten(material & ~feld.frei, feld.r - 0.01)
        if niveau <= 0.0 and feld.grenze is not None:
            # Die Ringe an der Wand: aus der genauen Grenze (ringgrenze), schon nachgerechnet.
            linien = [(None, ring) for ring in feld.grenze.ringe]
        else:
            linien = rb._hoehenlinien(D, feld.xs, feld.ys, niveau)
        for punkte, geschlossen in linien:
            if punkte is None:
                ring = geschlossen
            else:
                if len(punkte) < 2:
                    continue
                laenge = float(np.sum(np.hypot(*np.diff(punkte, axis=0).T)))
                if geschlossen and laenge < 2 * math.pi * min(ae, 1.0):
                    continue  # winzig
                ring = rb._ring_des_feldes(
                    punkte, geschlossen, material_links, feld, niveau, D, schritt, toleranz
                )
            if ring is None:
                continue
            noetig = unter_stirn[feld.zellen(ring.proben.x, ring.proben.y)]
            if not noetig.any():
                continue
            nur[id(ring)] = rb.verbreitert(noetig, breit, ring.geschlossen)
            ringe.append(ring)
        rb._naechster_zuerst(ablauf, ringe, True, f"zwischen {nummer}", nur)


# --- Zwischenlagen von unten (VON_UNTEN) ---------------------------------------------------------


def _naechste(punkte, frage):
    """(Abstand, Index) je Stelle in `frage` (n, 2) zum nächsten der `punkte` (m, 2), m > 0."""
    try:
        from scipy.spatial import cKDTree
    except ImportError:
        cKDTree = None
    if cKDTree is not None:
        abstand, index = cKDTree(punkte).query(frage)
        return np.asarray(abstand, dtype=float), np.asarray(index, dtype=int)
    abstand = np.empty(len(frage))
    index = np.empty(len(frage), dtype=int)
    block = max(1, 2_000_000 // max(len(punkte), 1))
    for a in range(0, len(frage), block):
        d2 = ((frage[a : a + block, None, :] - punkte[None, :, :]) ** 2).sum(axis=2)
        index[a : a + block] = d2.argmin(axis=1)
        abstand[a : a + block] = np.sqrt(d2.min(axis=1))
    return abstand, index


def _wandlinien(feld, lage, z_unten, grenze):
    """[(Punkte (m, 2), geschlossen)]: wo die Spitze auf der Lage an die Wand kommt – die Proben der
    Ringe an der genauen Grenze (ringgrenze, 0,015 mm davor), ohne sie die Höhenlinie der
    Hüllfläche aus dem Raster, zwischen den Knoten linear (zum Messen der Stufe, nicht zum Fahren:
    an einer senkrechten Wand bis eine halbe Zelle daneben)."""
    if grenze is not None:
        return [
            (np.column_stack([ring.proben.x, ring.proben.y]), ring.geschlossen)
            for ring in grenze.ringe
            if len(ring.proben.x) >= 2
        ]
    # Erlaubt wie feld.erlaubt_feld: die Hüllfläche nicht über der Lage, oder nichts über dem Ziel.
    # Nach unten begrenzt: Wo der Fräser das Teil nicht trifft (KEIN_TREFFER), läge die Linie
    # sonst am Knoten daneben.
    f = np.maximum(feld.roh + feld.zugabe - lage, -2.0)
    f = np.where(feld.roh <= z_unten + GLEICH, np.minimum(f, -GLEICH), f)
    return [(p, g) for p, g in rb._hoehenlinien(f, feld.xs, feld.ys, 0.0) if len(p) >= 2]


class _Treppe:
    """Von unten nach oben: bis wohin die Spitze seit der letzten Hauptlage an der Wand war (Punkte
    auf den Wandlinien der gefrästen Lagen, _wandlinien). Die Stufe an einer Stelle der Wand einer
    höheren Lage ist ihr Abstand zum nächsten dieser Punkte – so breit ist der Streifen, der dort
    über der Lage noch steht (die Stirn reicht an beiden Stellen gleich weit zur Wand hin)."""

    def __init__(self):
        self.punkte = np.zeros((0, 2))

    def leer(self):
        return not len(self.punkte)

    def setze(self, linien):
        self.punkte = np.zeros((0, 2))
        self.dazu([p for p, _g in linien])

    def dazu(self, stuecke):
        stuecke = [np.asarray(p, dtype=float).reshape(-1, 2) for p in stuecke]
        stuecke = [p for p in stuecke if len(p)]
        if stuecke:
            self.punkte = np.vstack([self.punkte, *stuecke])

    def breite(self, punkte):
        """Je Stelle (m, 2) die Stufe (mm) – inf ohne Punkte."""
        punkte = np.asarray(punkte, dtype=float).reshape(-1, 2)
        if self.leer() or not len(punkte):
            return np.full(len(punkte), np.inf)
        return _naechste(self.punkte, punkte)[0]


def _stufe(p, treppe, erreichbar, voll, steht, feld, r, schritt, fehler=0.0, stand=False):
    """Je Punkt der Wand (m, 2) die Stufe (mm): der Abstand zur Treppe – höchstens so breit, wie das
    Raster unter der Stirn Material sieht (`voll`: Knoten (k, 2) über der Lage in Reichweite der
    Wand), plus eine Zelle (ein Streifen schmaler als sie ist im Raster nicht zu sehen); mindestens,
    was es eine Zelle weniger weit sieht (`erreichbar`); 0, wo nichts über der Lage steht
    (`steht`); beide Schranken um `fehler` schmaler (_RUECKFALL). Die Grenze nach oben: Die
    Treppe weiß nicht, was andere Operationen davor nahmen (Materialstand) – in der Mulde des
    Testteils öffnete sich auf −22,2 ein Absatz, den das Räumen schon geräumt hatte, die Treppe
    maß dort 33 mm.

    Mit `stand` (Materialstand, MIT_STAND): Wo die Treppe die Wand nicht kennt (ihr Abstand ist
    breiter als die Grenze aus dem Raster), zählt nur, was das Raster eine Zelle weniger weit sieht
    (die obere Schranke fällt dort auf 0, es bleibt die untere aus `erreichbar`) – wie bei der
    Zwischenlage von oben. Über einer solchen Wand hat eine Operation davor das
    Material genommen; was das Raster in der Zelle an der Wand noch sieht, ist ihr Aufmaß oder das
    großzügige Raster des Stands (hoehen_an: das Höchste der Zellen um den Knoten). In der Mulde des
    Testteils fuhr sonst auf −21,27 ein Ring ums ganze Teil (Stufe 0,85 nur aus diesem Rand, die
    Treppe 18,6 mm weit): 1,32 statt 1,29 min, 948 statt 158 Halte (Bauer, 2026-11-14)."""
    b = treppe.breite(p)
    oben = np.full(len(p), schritt)
    if len(voll):
        oben = np.maximum(oben, r + schritt - fehler - _naechste(voll, p)[0])
    if stand:
        oben = np.where(b > oben, 0.0, oben)
    b = np.minimum(b, oben)
    if len(erreichbar):
        b = np.maximum(b, r - 0.5 * schritt - fehler - _naechste(erreichbar, p)[0])
    return np.where(steht[feld.zellen(p[:, 0], p[:, 1])], b, 0.0)


def _hauptlinien(feld, lage, z_unten, grenze):
    """Die Wandlinien einer Hauptlage für die Treppe: die der genauen Grenze, dazu die aus dem
    Raster, wo keine genaue in der Nähe liegt (die genaue hat Ringe nur, wo der Fräser das Rohteil
    trifft – fehlte eine Wand, sähe die Lage darüber dort eine viel zu breite Stufe). Nur aus dem
    Raster läge die Linie an einer senkrechten Wand bis eine halbe Zelle neben der genauen der
    Lagen darüber – das sähe aus wie eine Stufe (in der Mulde des Testteils ein Ring ums ganze
    Teil)."""
    raster = _wandlinien(feld, lage, z_unten, None)
    if grenze is None:
        return raster
    genau = _wandlinien(feld, lage, z_unten, grenze)
    if not genau:
        return raster
    alle = np.vstack([p for p, _g in genau])
    dazu = []
    for p, _g in raster:
        weit = _naechste(alle, p)[0] > 2.0 * feld.schritt
        if weit.any():
            dazu.append((p[weit], False))
    return genau + dazu


def _ringe_streifen(ablauf, feld, w, D, wand, breite, fahren, material_links, schritt, toleranz):
    """Die Ringe einer Zwischenlage von unten: an der Wand (D = 0) nur, wo `fahren` (je Punkt der
    Wandlinien `wand`, schon verbreitert); ist die Stufe (`breite`, je Punkt) breiter als ae, davor
    Ringe auf den Höhenlinien von D, je gleich weit bis höchstens 1,1 · ae (wie _ringe_zwischen),
    jeder nur, wo hinter ihm die Stufe weiter reicht als er (mehr als STUFE_AUSSEN · ae). Je Probe
    zählt der nächste Punkt der Wand."""
    ae = w.zeilenabstand
    alle = np.vstack([p for p, _g in wand])
    b = np.concatenate(breite)
    f = np.concatenate(fahren)
    if not f.any():
        return
    endlich = np.isfinite(D)
    erster = float(b[f].max()) - ae
    if endlich.any():
        erster = min(erster, float(D[endlich].max()))
    if erster <= 0:
        niveaus = [0.0]
    else:
        anzahl = max(1, int(math.ceil(erster / (1.1 * ae) - 1e-9)))
        niveaus = [erster * (anzahl - k) / anzahl for k in range(anzahl + 1)]
    breit = max(1, int(round(3.0 / schritt)))
    for nummer, niveau in enumerate(niveaus):
        ringe, nur = [], {}
        if niveau <= 0.0 and feld.grenze is not None:
            linien = [(None, ring) for ring in feld.grenze.ringe]
        else:
            linien = rb._hoehenlinien(D, feld.xs, feld.ys, niveau)
        for punkte, geschlossen in linien:
            if punkte is None:
                ring = geschlossen
            else:
                if len(punkte) < 2:
                    continue
                laenge = float(np.sum(np.hypot(*np.diff(punkte, axis=0).T)))
                if geschlossen and laenge < 2 * math.pi * min(ae, 1.0):
                    continue  # winzig
                ring = rb._ring_des_feldes(
                    punkte, geschlossen, material_links, feld, niveau, D, schritt, toleranz
                )
            if ring is None or len(ring.proben.x) < 2:
                continue
            _abstand, k = _naechste(alle, np.column_stack([ring.proben.x, ring.proben.y]))
            noetig = f[k]
            if niveau > 0.0:
                noetig = noetig & (b[k] - niveau > STUFE_AUSSEN * ae)
            if not noetig.any():
                continue
            nur[id(ring)] = rb.verbreitert(noetig, breit, ring.geschlossen)
            ringe.append(ring)
        # Nicht „eng“: Der Streifen ist schmaler als R − ae, die Mitte des Fräsers liegt weiter als
        # ae neben dem Material – „eng“ ließe jeden Ring an der Wand aus.
        rb._naechster_zuerst(ablauf, ringe, False, f"zwischen {nummer}", nur)


def _nach_davor(feld, netz, davor, aufmass, toleranz, ziel):
    """(nx, ny) mm: bis wohin das Material reicht, nachdem der größere Fräser `davor` (Form mit
    ebener Stirn) überall so tief fuhr, wie er kann – je Zelle die tiefste Lage seiner ebenen
    Stirn über ihr (gleitendes Minimum über die Scheibe); wo ihn nichts hält, bis aufs Ziel."""
    geformt = rb.form_mit_aufmass(davor, aufmass + toleranz)
    roh = hf.je_zeile(netz, geformt, feld.ys, feld.x0, feld.schritt, feld.nx, True)
    zugabe = aufmass + toleranz + vb.RAND
    spitze = np.where(roh <= ziel + GLEICH, ziel, np.maximum(roh + zugabe, ziel))
    radius = max(float(vp.ebener_radius(davor)) - 0.01, feld.schritt)
    m = int(radius / feld.schritt + 1e-9)
    hoehe = spitze.copy()
    for di in range(-m, m + 1):
        ziel_i, quelle_i = sb._verschoben(di, feld.nx)
        for dj in range(-m, m + 1):
            if (di == 0 and dj == 0) or math.hypot(di, dj) * feld.schritt > radius + 1e-9:
                continue
            ziel_j, quelle_j = sb._verschoben(dj, feld.ny)
            teil = hoehe[ziel_i, ziel_j]
            np.minimum(teil, spitze[quelle_i, quelle_j], out=teil)
    return hoehe


def _lagen(oben, ziel, zustellung, zwischen, von_unten=False):
    """([(z, ist_zwischenlage, vorige)], ap der Hauptlagen) – die Hauptlagen von oben bis
    `ziel`, je höchstens `zustellung` und gleich weit, nach jeder die Zwischenlagen darüber bis
    zur vorigen Hauptlage, von oben nach unten (`von_unten`: von unten nach oben, dann reicht das
    Material über jeder bis zur Oberkante der Hauptlage); `vorige`: bis wohin das Material über
    der Lage höchstens reicht."""
    anzahl = max(1, int(math.ceil((oben - ziel - hf.LAGEN_SPIEL) / zustellung)))
    folge = []
    oberkante = oben
    for k in range(1, anzahl + 1):
        lage = oben - (oben - ziel) * k / anzahl
        folge.append((lage, False, oberkante))
        if zwischen > 0:
            teile = int(math.ceil((oberkante - lage) / zwischen - 1e-9))
            vorige = oberkante
            if von_unten:
                for m in range(1, teile):
                    folge.append((lage + (oberkante - lage) * m / teile, True, oberkante))
            else:
                for m in range(teile - 1, 0, -1):
                    z = lage + (oberkante - lage) * m / teile
                    folge.append((z, True, vorige))
                    vorige = z
        oberkante = lage
    return folge, (oben - ziel) / anzahl


def _hoehlung(feld, lage, hoehen, z_unten, im_raster):
    """Öffnet sich auf einer der Höhen `hoehen` (die Zwischenlagen über der Hauptlage `lage`) eine
    Höhlung – ein Stück des Erlaubten, das nichts vom Erlaubten der Hauptlage enthält?"""
    from scipy import ndimage

    unten = feld.erlaubt_feld(lage, z_unten) & im_raster
    for z in hoehen:
        oben = feld.erlaubt_feld(z, z_unten) & im_raster
        stuecke, anzahl = ndimage.label(oben)
        if anzahl and np.setdiff1d(np.arange(1, anzahl + 1), stuecke[unten & oben]).size:
            return True
    return False


def _spalt(feld, lage, hoehen, z_unten, im_raster, hoehe, r):
    """Öffnet sich auf einer der Höhen `hoehen` über der Hauptlage `lage` ein Spalt zwischen zwei
    Wänden – Erlaubtes, das die Hauptlage nicht erreichte, mittendrin gleich weit von zwei
    getrennten Stücken des Gesperrten und weiter als R von ihrem Erlaubten, mit Material darüber?
    Von unten käme der erste Ring dort mitten in den vollen Spalt (zwei Kuppeln, der Spalt öffnet
    sich 1,9 mm über der Hauptlage: 6,1 statt 3,3 ae, 3,87 statt 3,48 min; Gegenprüfer)."""
    from scipy import ndimage

    unten = feld.erlaubt_feld(lage, z_unten) & im_raster
    # So weit (mm) liegt jede Zelle vom Erlaubten der Hauptlage – von dort ginge ein Ring hinein.
    vom_freien = ndimage.distance_transform_edt(~unten) * feld.schritt
    for z in hoehen:
        erlaubt = feld.erlaubt_feld(z, z_unten) & im_raster
        neu = erlaubt & ~unten & (vom_freien > r) & (hoehe > z + MATERIAL)
        if not neu.any():
            continue
        stuecke, anzahl = ndimage.label(~erlaubt & im_raster)
        if anzahl < 2:
            continue
        # Je Zelle das nächste Stück des Gesperrten; wo zwei Nachbarn verschiedene haben, liegt
        # die Mitte zwischen ihnen.
        naechstes = ndimage.distance_transform_edt(
            stuecke == 0, return_distances=False, return_indices=True
        )
        welches = stuecke[naechstes[0], naechstes[1]]
        mitte = np.zeros_like(neu)
        mitte[1:, :] |= welches[1:, :] != welches[:-1, :]
        mitte[:, 1:] |= welches[:, 1:] != welches[:, :-1]
        if (mitte & neu).any():
            return True
    return False


def _von_oben(folge, ab):
    """Die Zwischenlagen in `folge` ab Stelle `ab` bis zur nächsten Hauptlage wieder von oben nach
    unten (wie _lagen ohne `von_unten`), an Ort und Stelle."""
    bis = ab
    while bis < len(folge) and folge[bis][1]:
        bis += 1
    if bis == ab:
        return
    vorige = folge[ab][2]  # von unten: die Oberkante des Abschnitts
    for k, z in enumerate(sorted((folge[i][0] for i in range(ab, bis)), reverse=True)):
        folge[ab + k] = (z, True, vorige)
        vorige = z


def _schruppen(
    st,
    netz,
    w,
    z_unten,
    variante,
    r,
    schritt,
    zwischen,
    davor=None,
    stand=None,
    nur=None,
    von_unten=False,
    haupt_vom_stand=False,
):
    """Alle Lagen in der Variante (die der Hauptlagen); gibt (Hauptlagen, Zwischenlagen) mit
    Schnitt zurück. Mit `davor` (Form des größeren Fräsers davor) nur der Rest: jede Lage wie
    eine Zwischenlage, das Material aus _nach_davor. Mit `stand` (Materialstand) ebenso, wenn
    er nicht überall das volle Rohteil zeigt. Mit `nur` (_Nur) zählt es, was rings um die Flächen
    noch steht (`st.drumherum`), und gilt `nur.an`, dort schon als gefräst: nur über den Flächen,
    jede Lage wie eine Zwischenlage. Mit `von_unten` die Zwischenlagen von unten nach oben, je ein
    Streifen an der Wand mit voller Tiefe (VON_UNTEN, _ringe_streifen) – nicht im Rest (dann wie
    bisher von oben); mit Materialstand nur, wo die Treppe oder das Raster dort Material sieht
    (MIT_STAND)."""
    aufmass = max(w.aufmass, 0.0)
    ziel = z_unten + aufmass
    oben = w.oben
    if oben <= ziel + GLEICH:
        return 0, 0
    zustellung = w.zustellung
    if w.schneidenlaenge > 0:
        zustellung = min(zustellung, w.schneidenlaenge)
    x_von, x_bis, y_von, y_bis = w.rohteil
    ae = w.zeilenabstand
    rand = 3.0 * r + ae
    toleranz = netz.toleranz
    glatt = max(toleranz, GLAETTEN * schritt)  # für die Ringe
    zugabe = aufmass + toleranz + vb.RAND
    geformt = rb.form_mit_aufmass(w.form, aufmass + toleranz)
    feld = rb._Feld(
        netz,
        geformt,
        zugabe,
        r,
        x_von - rand,
        x_bis + rand,
        y_von - rand,
        y_bis + rand,
        schritt,
        w.rohteil,
        ae + schritt,
    )
    rechteck = (feld.rohteil_zellen, feld.beruehrt, feld.eng)
    hoehe = np.where(feld.rohteil_zellen, oben, -np.inf)
    if davor is not None:
        nach = _nach_davor(feld, netz, davor, aufmass, toleranz, ziel)
        hoehe = np.where(feld.rohteil_zellen, np.minimum(oben, nach), -np.inf)
    mit_stand = False
    if stand is not None:
        hoehe, oben, mit_stand = _mit_stand(
            st, feld, netz, stand, hoehe, oben, ziel, z_unten, zugabe
        )
        if oben <= ziel + MATERIAL:
            return 0, 0  # über den Flächen steht nichts mehr, was der Fräser erreicht
        if mit_stand and variante != "rohteil":
            raise rb._KeinMorph()  # jede Lage wie eine Zwischenlage: keine Varianten
    vom_material = False  # die Hauptlagen: Ringe vom Rand dessen her, was noch steht
    if nur is not None:
        hoehe, oben, vom_material = _nur_ueber(st, feld, nur, hoehe, oben, ziel, z_unten, zugabe, w)
        if vom_material:
            if oben <= ziel + MATERIAL:
                return 0, 0
            if variante != "rohteil":
                raise rb._KeinMorph()
    aufweiten = _Aufweiten(feld)
    stempel = _scheibe(r, schritt)
    gx, gy = np.meshgrid(feld.xs, feld.ys, indexing="ij")
    im_raster = feld.im_raster(gx, gy)
    r_ein = w.einfahrradius if w.einfahrradius and w.einfahrradius > 0 else kb.EINFAHRT_ANTEIL * r
    gerade = kb.GERADE_ANTEIL * r
    material_links = not w.gleichlauf  # Gleichlauf (M3): das Material rechts
    haupt = zwischenlagen = 0
    # Nicht im Rest (davor: dort steht kein Streifen an einer Wand, sondern was der große Fräser in
    # Ecken und Kehlen ließ). Mit Materialstand (MIT_STAND) zählt an einer Wand, die die Treppe
    # nicht kennt, nur, was das Raster eine Zelle weniger weit sieht (_stufe).
    von_unten = bool(von_unten) and davor is None and (MIT_STAND or not mit_stand)
    genau = GENAUE_GRENZE and schritt <= GENAU_BIS_RASTER + 1e-9
    nachrechner = rg.Nachrechner(feld, netz, geformt) if genau else None
    folge, ap_haupt = _lagen(oben, ziel, zustellung, zwischen, von_unten)
    stehen_bis = None  # bis hierhin steht Material über einer Zwischenlage, die ausfiel
    treppe = _Treppe()  # von unten: bis wohin die Spitze an der Wand war
    waende = {}  # von unten: je Lage (erlaubt, genaue Grenze, Wandlinien) – für den Blick voraus

    def wand_bei(z):
        """(erlaubt, Grenze oder None, Wandlinien) der Lage z – einmal gerechnet."""
        schluessel = round(z, 9)
        if schluessel not in waende:
            erl = feld.erlaubt_feld(z, z_unten)
            grenze = None
            if nachrechner is not None:
                wo = (rechteck[1] | rechteck[2]) & aufweiten(hoehe > z + MATERIAL, r + schritt)
                grenze = nachrechner.grenze(z, z_unten, erl, material_links, schritt, wo)
            waende[schluessel] = (erl, grenze, _wandlinien(feld, z, z_unten, grenze))
        return waende[schluessel]

    unten = von_unten  # in diesem Abschnitt (bis zur nächsten Hauptlage) von unten
    # Von unten ohne genaue Grenze (_RUECKFALL): bis wohin das Material je Zelle sicher noch reicht
    # – gesenkt nur, wo die ganze Zelle gefräst ist. Für den Eilgang hinab; `hoehe` für die Ringe.
    sicher = None
    for nummer, (lage, zwischenlage, vorige) in enumerate(folge):
        if not zwischenlage:
            stehen_bis = None
            waende.clear()
            if sicher is not None:
                hoehe = np.maximum(hoehe, sicher)  # auch die Lagen darunter rechnen damit
                sicher = None
            unten = von_unten
            if von_unten:
                # Bis an die Wand der Hauptlage ist danach alles frei – auch wenn sie ausfällt.
                treppe.setze(_hauptlinien(feld, lage, z_unten, wand_bei(lage)[1]))
                hoehen = []
                for z, ist, _v in folge[nummer + 1 :]:
                    if not ist:
                        break
                    hoehen.append(z)
                if (
                    treppe.leer()
                    or _hoehlung(feld, lage, hoehen, z_unten, im_raster)
                    or _spalt(feld, lage, hoehen, z_unten, im_raster, hoehe, r)
                ):
                    # Öffnet sich über der Hauptlage eine Höhlung, die nicht an ihr Freies grenzt:
                    # Von unten ginge die erste Lage darin mit voller Tiefe über die Rampe, der
                    # erste Ring um die Mitte in voller Breite (an der Schale 4,4 ae auf 50 mm). In
                    # diesem Abschnitt wie bisher von oben, je über die Rampe der dünnen Lage –
                    # ebenso ein Spalt zwischen zwei Wänden (_spalt).
                    unten = False
                    _von_oben(folge, nummer + 1)
        elif stehen_bis is not None and not unten:
            # Fiel die Zwischenlage darüber aus, steht ihr Material noch: Die Einfahrt rechnet
            # mit der Höhe davor, nicht mit der ausgefallenen Lage (sonst endet der Eilgang hinab
            # im Material – an der Schale mit 5 mm Rohteil darüber 1,9 mm tief, 217 mm³;
            # Sicherheitsprüfung, nachgestellt am 2026-11-13).
            vorige = max(vorige, stehen_bis)
        erlaubt = feld.erlaubt_feld(lage, z_unten)
        gesperrt = _breiter(~erlaubt)
        werte = w
        # Der Rest (davor, Materialstand, nur über den Flächen): nur, wo Material steht.
        # Die Hauptlage mit Materialstand (`haupt_vom_stand`, in planen eine Variante): Ringe vom
        # Rand des stehenden Materials her – wie das Räumen mit Materialstand und wie `vom_material`
        # – statt wie eine Zwischenlage mit Ringen um das Teil. Die nehmen die volle Tiefe an den
        # geraden Seiten des Rohteils in breiten Kappen: Kuppel mit einer geräumten Tasche daneben
        # 191 statt 42 mm über 1,25 ae, bis 5,8 ae, fünf Rampen, 5,80 statt 4,79 min. Steht nur
        # noch wenig (ringsum geräumt), ist es wie eine Zwischenlage schneller – darum beides.
        haupt_stand = bool(haupt_vom_stand) and mit_stand and not zwischenlage and davor is None
        ist_zwischen = zwischenlage or davor is not None or (mit_stand and not haupt_stand)
        # Eine Lage über dem ganzen Teil (nichts gesperrt): Das Rohteil steht über dem Teil. Sie
        # fährt wie ein Klotz im Freien – Ringe vom Rand des Materials her (wie `vom_material`).
        # Bis 0.366.5 fiel sie aus (die Ringe der Zwischenlage folgen dem Gesperrten): Über einer
        # Kuppel blieb die Säule Rohteil stehen, in der Schale tauchte die erste Lage darunter
        # senkrecht mit voller Stirn ein.
        ueber_allem = ist_zwischen and not bool((gesperrt & im_raster).any())
        # Von unten nach oben nimmt die unterste Lage über dem ganzen Teil alles darüber mit (bis
        # zur Oberkante der Hauptlage, nie tiefer als die Zustellung) – die darüber finden nichts.
        if (
            ueber_allem
            and zwischenlage
            and not unten
            and nummer + 1 < len(folge)
            and folge[nummer + 1][1]
        ):
            # Ist auch die Zwischenlage darunter noch über dem ganzen Teil, nimmt die das Material
            # mit – eine Lage mit voller Tiefe statt mehrerer dünner (an der Schale mit 5 mm
            # darüber 16 statt 4 min), solange es nicht tiefer wird als die Zustellung.
            tiefer = folge[nummer + 1][0]
            hoch = float(hoehe[np.isfinite(hoehe)].max()) if np.isfinite(hoehe).any() else lage
            frei_darunter = not bool(
                (_breiter(~feld.erlaubt_feld(tiefer, z_unten)) & im_raster).any()
            )
            if frei_darunter and hoch - tiefer <= zustellung + GLEICH:
                if bool((hoehe > lage + MATERIAL).any()):
                    stehen_bis = vorige if stehen_bis is None else max(stehen_bis, vorige)
                continue
        streifen = unten and zwischenlage and not ueber_allem and not treppe.leer()
        if streifen:
            # Von unten nach oben (VON_UNTEN): nur der Streifen an der Wand, mit voller Tiefe.
            ueber = hoehe > lage + MATERIAL
            if not ueber.any():
                continue
            erlaubt, grenze, wand = wand_bei(lage)
            gesperrt = _breiter(~erlaubt)
            D = grenze.abstand if grenze is not None else feld.abstand_zu(gesperrt & im_raster)
            # Material steht, wo die Stirn an der Wand etwas trifft, das höher reicht als die
            # Lage (der Streifen selbst ist oft schmaler als eine Zelle, die Säule dahinter nicht).
            steht = aufweiten(ueber, r + schritt)
            # Was das Raster in Reichweite der Wand selbst als Material sieht: Ein Spalt, der sich
            # erst über der Hauptlage öffnet, hat keine Wand der Hauptlage in sich – die Treppe
            # mäße zur Wand daneben, und der Spalt bliebe voll. Eine Zelle weniger weit als die
            # Stirn (wie die Zwischenlage von oben): Der Rand an einer senkrechten Wand zählte sonst
            # jede Lage (in der Mulde des Testteils ein Ring ums ganze Teil, Eingriff 3,6 ae).
            erreichbar = np.argwhere(ueber & (-(r - schritt - 0.01) < D) & im_raster)
            erreichbar = np.column_stack([feld.xs[erreichbar[:, 0]], feld.ys[erreichbar[:, 1]]])
            voll = np.argwhere(ueber & (-(r - 0.01) < D) & im_raster)
            voll = np.column_stack([feld.xs[voll[:, 0]], feld.ys[voll[:, 1]]])
            # Material weiter als R von jeder Wand der Lage – über einer Fläche, die mit dieser
            # Lage auf einmal frei wird (ein Absatz): Dort fährt kein Streifen; es räumt wie die
            # Zwischenlage von oben, von außen nach innen (am Geist blieben sonst an beiden Enden
            # 20 mm über dem Teil stehen).
            frei_material = ueber & aufweiten(~gesperrt, r - schritt - 0.01) & im_raster
            if wand and frei_material.any():
                ij = np.argwhere(frei_material)
                xy = np.column_stack([feld.xs[ij[:, 0]], feld.ys[ij[:, 1]]])
                nah = _naechste(np.vstack([p for p, _g in wand]), xy)[0] <= r
                frei_material[ij[nah, 0], ij[nah, 1]] = False
            absatz = frei_material.sum() * schritt * schritt >= MINDESTFLAECHE

            # _RUECKFALL: Das Raster sieht die Stufe bis eine Zelle zu breit.
            fehler = 0.0 if grenze is not None else schritt

            def stufe(p, treppe=treppe, erreichbar=erreichbar, voll=voll, steht=steht, f=fehler):
                return _stufe(p, treppe, erreichbar, voll, steht, feld, r, schritt, f, mit_stand)

            breite, fahren = [], []
            for p, geschlossen in wand:
                b = stufe(p)
                breite.append(b)
                fahren.append(
                    rb.verbreitert(b >= STUFE_ORT, max(1, int(round(3.0 / schritt))), geschlossen)
                    & (b > 0.0)
                )
            breitest = max((float(b.max()) for b in breite), default=0.0)
            if breitest < STUFE_ORT and not absatz:
                continue
            # Der Blick voraus: Würde die Stufe bis zur nächsten Lage (oder bis zur Oberkante der
            # Hauptlage) breiter als STUFE, kommt diese Lage – sonst fällt sie aus.
            if breitest < STUFE - GLEICH and not absatz:
                naechste = folge[nummer + 1] if nummer + 1 < len(folge) else None
                if naechste is not None and naechste[1]:
                    voraus = wand_bei(naechste[0])[2]
                else:
                    voraus = _wandlinien(feld, vorige, z_unten, None)
                weiter_breit = max((float(stufe(p).max()) for p, _g in voraus), default=0.0)
                if weiter_breit <= STUFE + GLEICH:
                    continue
            # So viel Material je mm Weg wie in der Hauptlage (ae · ap), höchstens der Radius.
            weiter = min(r, max(ae, ae * ap_haupt / max(vorige - lage, GLEICH)))
            werte = dataclasses.replace(w, zeilenabstand=weiter)
            feld.grenze = grenze
            # Rohteil ist, was über der Lage steht und die Stirn von der Wand aus trifft – für das
            # Einfahren (ungeschnitten); berührt (für die Läufe) auch die Säule dahinter.
            feld.rohteil_zellen = ueber & (-(r - 0.01) < D)
            if grenze is None:
                # _RUECKFALL: zum Einfahren eine Zelle mehr Material, auch hinter der Stirn.
                feld.rohteil_zellen = _breiter(ueber) & (-(r + schritt) < D)
            feld.beruehrt = aufweiten(ueber & aufweiten(erlaubt, r + schritt), r + schritt)
            feld.eng = feld.beruehrt
            feld.frei[:] = False
            ablauf = _Lage3D(
                st, feld, werte, r, r_ein, gerade, lage, vorige, erlaubt, schritt, oben
            )
            ablauf.hoehe = hoehe
            if grenze is None:  # _RUECKFALL: hinab nur bis über das, was sicher noch steht
                if sicher is None:
                    sicher = hoehe.copy()
                ablauf.hoehe = sicher
            ablauf.stempel = stempel
            ablauf.streifen = True
            ablauf.schwelle = _Lage3D(
                st, feld, w, r, r_ein, gerade, lage, vorige, erlaubt, schritt, oben
            ).schwelle
            if grenze is None:
                # _RUECKFALL: Unter der Stirn stünde kein dünner Rand (wie im Streifen ae), sondern
                # die Säule bis zur Oberkante – hinab und hinein nur, wo nichts darunter steht.
                ablauf.schwelle = 0.0
            vorher = st.ringe
            if absatz and np.isfinite(D).any():
                _ringe_zwischen(
                    ablauf, feld, werte, D, frei_material, material_links, schritt, glatt, aufweiten
                )
            if wand and breitest >= STUFE_ORT:
                _ringe_streifen(
                    ablauf, feld, werte, D, wand, breite, fahren, material_links, schritt, glatt
                )
            ablauf.reste_fahren()
            ablauf.heben()
            if sicher is not None:
                # _RUECKFALL: sicher gefräst nur, wo auch die Nachbarn der Zelle frei sind.
                ganz = feld.frei if grenze is not None else ~_breiter(~feld.frei)
                sicher[ganz] = np.minimum(sicher[ganz], lage)
            hoehe[feld.frei] = np.minimum(hoehe[feld.frei], lage)
            if st.ringe > vorher:
                zwischenlagen += 1
                treppe.dazu([p[f] for (p, _g), f in zip(wand, fahren, strict=True)])
            continue
        if ueber_allem:
            if not feld.material_setzen(hoehe, hoehe, lage, erlaubt):
                if zwischenlage and bool((hoehe > lage + MATERIAL).any()):
                    stehen_bis = vorige if stehen_bis is None else max(stehen_bis, vorige)
                continue
            # Die Schicht ist dünner als die Hauptlage: die Ringe so weit auseinander, dass je mm
            # Weg so viel Material fällt wie dort (ae · ap), höchstens 0,8 · Radius – wie in den
            # Zwischenlagen darunter (dort bis zum Radius). Mit ae blieb es bei 6 Ringen (470 mm
            # Weg) für 2,4 mm über einer Kuppel von 20 × 16 mm.
            dick = float(hoehe[np.isfinite(hoehe)].max()) - lage
            # Nicht ganz der Radius: Der letzte Ring muss die Mitte sicher decken, auch wenn die
            # Höhenlinie dort zu klein für einen Ring ist.
            breit = max(ae, min(0.8 * r, r - 2.0 * schritt))
            weiter = min(breit, max(ae, ae * ap_haupt / max(dick, GLEICH)))
            werte = dataclasses.replace(w, zeilenabstand=weiter)
        elif ist_zwischen:
            # Die Ringe nur für das, was über der Lage steht und der Fräser hier erreicht – eine
            # Zelle weniger weit als die Stirn vom Freien, damit der Rand am Gesperrten (den der
            # Ring bei D = 0 nicht nimmt) nicht jede Lage zählt. Für das Einfahren zählt alles
            # Material, das die Stirn treffen kann.
            ueber = hoehe > lage + MATERIAL
            material = ueber & aufweiten(~gesperrt, r - schritt - 0.01)
            if material.sum() * schritt * schritt < MINDESTFLAECHE:
                if zwischenlage and bool(ueber.any()):
                    stehen_bis = vorige if stehen_bis is None else max(stehen_bis, vorige)
                continue
            # So viel Material je mm Weg wie in der Hauptlage (ae · ap), höchstens der Radius.
            weiter = min(r, max(ae, ae * ap_haupt / max(vorige - lage, GLEICH)))
            werte = dataclasses.replace(w, zeilenabstand=weiter)
            feld.rohteil_zellen = ueber & aufweiten(erlaubt, r - 0.01)
            feld.beruehrt = aufweiten(feld.rohteil_zellen, r)
            feld.eng = aufweiten(feld.rohteil_zellen, weiter + schritt)
        elif vom_material or haupt_stand:
            # Nur über den Flächen, ringsum gefräst: ein Klotz im Freien. Die Ringe vom Rohteil
            # her beginnen an seinem Rand, hinab geht es daneben, quer hinein mit vollem ap – wie
            # das Räumen mit Materialstand (raeumen_bahn._Feld.material_setzen). Als Zwischenlage
            # führe die Hauptlage per Helix am Rand hinab (Kuppel: 3,6 statt 3,4 min).
            if not feld.material_setzen(hoehe, hoehe, lage, erlaubt):
                continue
        else:
            feld.rohteil_zellen, feld.beruehrt, feld.eng = rechteck
        feld.frei[:] = False
        ablauf = _Lage3D(st, feld, werte, r, r_ein, gerade, lage, vorige, erlaubt, schritt, oben)
        ablauf.hoehe = hoehe
        ablauf.stempel = stempel
        if ((vom_material or haupt_stand) and not ist_zwischen) or ueber_allem:
            ablauf.stand_hoehe = hoehe
        ablauf.hinab_daneben = ueber_allem
        if ist_zwischen:
            # Einfahren wie in der Hauptlage: unter der Stirn höchstens so viel Material wie im
            # Streifen ae der Hauptlage – nicht die breiteren Ringe der Zwischenlage.
            ablauf.schwelle = _Lage3D(
                st, feld, w, r, r_ein, gerade, lage, vorige, erlaubt, schritt, oben
            ).schwelle
        # Die Grenze zwischen den Knoten, aus der Hüllfläche selbst (ringgrenze): Der Ring an der
        # Wand folgt ihr statt den Zellen, die Ringe davor ihrem Abstand. Hält sie nicht (ein Ring
        # träfe beim Nachrechnen das Teil), bleibt es auf dieser Lage beim Raster.
        feld.grenze = None
        if nachrechner is not None and not ueber_allem:  # über dem ganzen Teil: keine Grenze
            # Nur die Linien, an denen ein Ring fahren kann: wo die Stirn das Rohteil trifft – auf
            # einer Zwischenlage nur nahe dem Material, das sie nimmt (die anderen Ringe fallen in
            # _ringe_zwischen ohnehin weg; am Testteil die halbe Rechenzeit).
            wo = feld.beruehrt | feld.eng
            if ist_zwischen:
                wo &= aufweiten(material, r + schritt)
            feld.grenze = nachrechner.grenze(lage, z_unten, erlaubt, material_links, schritt, wo)
        if feld.grenze is not None:
            D = feld.grenze.abstand
            if ist_zwischen and RAND_ZAEHLT:
                # Der Ring an der genauen Grenze reicht weiter an die Wand als der aus dem Raster:
                # Material ist, was seine Stirn trifft (wieder eine Zelle weniger) – sonst fiele
                # er aus, wo nur der Rand an der Wand steht (im Tal zwischen zwei Kuppeln blieben
                # 0,7 mm mehr stehen als aus dem Raster).
                material = ueber & (-(r - schritt - 0.01) < D)
        else:
            D = feld.abstand_zu(gesperrt & im_raster)
        vorher = st.ringe
        if ueber_allem:
            rb._ringe_vom_rohteil(ablauf, feld, werte, r, D, material_links, schritt, glatt)
        elif ist_zwischen:
            if np.isfinite(D).any():
                _ringe_zwischen(
                    ablauf, feld, werte, D, material, material_links, schritt, glatt, aufweiten
                )
        else:
            art = variante
            if art == "inseln" and not np.isfinite(D).any():
                art = "rohteil"  # keine Insel: nur die Ringe vom Rohteil her
            if art == "rohteil":
                rb._ringe_vom_rohteil(ablauf, feld, w, r, D, material_links, schritt, glatt)
                rb._ringe_um_inseln(ablauf, feld, w, D, material_links, schritt, glatt, True)
            elif art == "morph":
                rb._ringe_morph(ablauf, feld, w, r, D, material_links, schritt, glatt)
                rb._ringe_um_inseln(ablauf, feld, w, D, material_links, schritt, glatt, True)
            else:
                rb._ringe_um_inseln(ablauf, feld, w, D, material_links, schritt, glatt, False)
        ablauf.reste_fahren()
        ablauf.heben()
        if feld.mit_material:
            feld.ganzes_rohteil()
        hoehe[feld.frei] = np.minimum(hoehe[feld.frei], lage)
        if st.ringe > vorher:
            stehen_bis = None
            if zwischenlage:
                zwischenlagen += 1
            else:
                haupt += 1
        elif zwischenlage and bool((hoehe > lage + MATERIAL).any()):
            stehen_bis = vorige if stehen_bis is None else max(stehen_bis, vorige)
        if unten and zwischenlage and st.ringe > vorher and treppe.leer():
            # Die erste Zwischenlage, die etwas nahm, wo die Hauptlage nichts fand (eine Höhlung):
            # Bis an ihre Wand war die Spitze.
            treppe.setze(_hauptlinien(feld, lage, z_unten, feld.grenze))
    feld.rohteil_zellen, feld.beruehrt, feld.eng = rechteck
    feld.grenze = None
    return haupt, zwischenlagen


@dataclass
class _Nur:
    """Für _schruppen: die Freiformflächen als Dreiecke (_flaechen_netze – für den Bereich über
    ihnen; eine Form ginge nicht an einen Nebenrechner) und ob dort nur geschruppt wird („Nur über
    den gewählten Flächen“); `maske` merkt den Bereich für die Varianten (dasselbe Raster)."""

    netze: list
    an: bool = False
    maske: object = None


def _flaechen_netze(form_teil, namen, schritt):
    """[(Punkte (n, 2) in x, y, Dreiecke (m, 3))] je Fläche `namen` – vernetzt so fein wie das
    Raster `schritt` (mindestens 0,05 mm); eine Fläche ohne Netz fehlt."""
    from . import vierachs_flaechen as vf

    netze = []
    for nummer in vf.nummern(namen):
        try:
            # Eine Kopie vernetzen: tessellate am Original ersetzt dessen Netz, und alles danach
            # (Simultanschlichten, Materialstand) rechnete mit anderen Dreiecken (P-2026-10-18-64).
            flaeche = ft.flaeche(form_teil, nummer).copy()
            punkte, dreiecke = flaeche.tessellate(max(schritt, 0.05))
        except Exception:  # noqa: BLE001 – eine Fläche ohne Netz: ohne sie
            continue
        if not punkte or not dreiecke:
            continue
        netze.append(
            (
                np.array([(q.x, q.y) for q in punkte], dtype=float),
                np.asarray(dreiecke, dtype=np.int64).reshape(-1, 3),
            )
        )
    return netze


# So viel Rohteil (mm³) muss rings um die Flächen stehen, damit der Assistent davon spricht.
DRUMHERUM_AB = 1000.0


def _nur_ueber(st, feld, nur, hoehe, oben, ziel, z_unten, zugabe, w):
    """„Nur über den gewählten Flächen“ (Manuel, 2026-10-17, Frage 6: „hey schau mal du das
    rohteil ist dort noch komplett voll mit material .. wir müssen erst die schräge fläche
    wegplanen und dann können wir die tasche fräsen oder ist rohteil schon fertig so das nurnoch
    die tasche zu fräsen ist“): Der Bereich über den Flächen, bis Radius und Zeilenabstand darüber
    hinaus (sonst bliebe ihr Rand stehen, und am Fuß einer Kuppel hat ein Ring Platz). Was
    außerhalb noch über dem Teil steht, zählt `st.drumherum` (mm³) – für den Satz im Assistenten.
    Mit `nur.an` gilt es als schon gefräst (etwa in einem anderen Job): Die Höhen dort sind frei,
    die Lagen beginnen am höchsten Material im Bereich. Gibt (Höhen, oben, ob nur dort) zurück."""
    if nur.maske is None or nur.maske.shape != hoehe.shape:
        nur.maske = feld.aufweiten(_ueber_den_flaechen(feld, nur.netze), feld.r + w.zeilenabstand)
    bereich = nur.maske
    spitze = np.where(feld.roh <= z_unten + GLEICH, z_unten, feld.roh + zugabe)
    boden = np.maximum(spitze, ziel)
    draussen = feld.rohteil_zellen & ~bereich & (hoehe > boden + MATERIAL)
    st.drumherum = float(np.sum((hoehe - boden)[draussen])) * feld.schritt * feld.schritt
    if not nur.an:
        return hoehe, oben, False
    hoehe = np.where(bereich, hoehe, -np.inf)
    tief = rb._kleinstes_um(spitze, int(max(feld.r - feld.schritt - 0.01, 0.0) / feld.schritt))
    erreicht = bereich & (hoehe > np.maximum(tief, ziel) + MATERIAL)
    if not erreicht.any():
        return hoehe, ziel, True
    return hoehe, min(oben, float(hoehe[erreicht].max())), True


def _ueber_den_flaechen(feld, netze):
    """(nx, ny): Knoten, über denen von oben gesehen eine der Flächen liegt – aus ihren Netzen
    (_flaechen_netze), je Dreieck die Knoten darin (und die nächsten an seinen Ecken: ein steiles,
    schmales Dreieck trifft sonst keinen)."""
    maske = np.zeros((feld.nx, feld.ny), dtype=bool)
    xs, ys = np.asarray(feld.xs), np.asarray(feld.ys)
    for p, dreiecke in netze:
        i = np.clip(np.rint((p[:, 0] - xs[0]) / feld.schritt).astype(int), 0, feld.nx - 1)
        j = np.clip(np.rint((p[:, 1] - ys[0]) / feld.schritt).astype(int), 0, feld.ny - 1)
        maske[i, j] = True
        for a, b, c in p[dreiecke]:
            i0, i1 = np.searchsorted(xs, min(a[0], b[0], c[0])), np.searchsorted(
                xs, max(a[0], b[0], c[0]), side="right"
            )
            j0, j1 = np.searchsorted(ys, min(a[1], b[1], c[1])), np.searchsorted(
                ys, max(a[1], b[1], c[1]), side="right"
            )
            if i0 >= i1 or j0 >= j1:
                continue
            gx, gy = np.meshgrid(xs[i0:i1], ys[j0:j1], indexing="ij")
            d1 = (gx - b[0]) * (a[1] - b[1]) - (a[0] - b[0]) * (gy - b[1])
            d2 = (gx - c[0]) * (b[1] - c[1]) - (b[0] - c[0]) * (gy - c[1])
            d3 = (gx - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (gy - a[1])
            negativ = (d1 < 0) | (d2 < 0) | (d3 < 0)
            positiv = (d1 > 0) | (d2 > 0) | (d3 > 0)
            maske[i0:i1, j0:j1] |= ~(negativ & positiv)
    return maske


def _mit_stand(st, feld, netz, stand, hoehe, oben, ziel, z_unten, zugabe):
    """Der Materialstand im Raster (W-012): (Höhen, wo die Lagen beginnen, ob er gilt) – die
    Höhen nicht über dem, was der Stand zeigt; gilt er (nicht überall das volle Rohteil über den
    Lagen), beginnen die Lagen am höchsten Material, das der Fräser erreicht. Zählt dazu, was
    über dem Teil noch steht und was die Operationen davor dort schon weggenommen haben."""
    rohteil = feld.rohteil_zellen
    vom_stand = np.where(rohteil, stand.hoehen_an(feld.xs, feld.ys), -np.inf)
    bereich = rohteil & feld.aufweiten(feld.erlaubt_feld(ziel, z_unten), feld.r)
    maske = stand.maske_aus(feld.xs, feld.ys, bereich)
    wer = stand.wer(maske)
    if wer:  # nur dann steht die Zeile darunter: über dem Teil, nicht über seinem Tiefsten
        teil = hf.hoehen(netz, stand.quader.x, stand.quader.y)
        noch, weg = stand.volumen(maske, ziel, np.where(np.isfinite(teil), teil, ziel))
        st.noch += noch
        st.weg += weg
        st.davor += [name for name in wer if name not in st.davor]
    if not (rohteil & (vom_stand < oben - GLEICH)).any():
        return hoehe, oben, False
    # Überall gleich hoch und tiefer als das Rohteil (nur plangefräst): ein niedrigeres Rohteil,
    # kein Materialstand – mit Hauptlagen und der Wahl der Varianten statt jeder Lage als
    # Zwischenlage (Kuppel R 25, Rohteil von 25 auf 20 plangefräst: 5,82 min und Eingriff bis
    # 5,8 ae; so 5,00 min und 2,0 ae; gemessen 2026-11-14). Knoten genau auf dem Rand des Rohteils
    # liegen neben den Zellen des Stands (−inf) – sie zählen dafür nicht.
    endlich = rohteil & np.isfinite(vom_stand)
    if endlich.any():
        eben = float(vom_stand[endlich].max())
        if eben < oben - GLEICH and eben - float(vom_stand[endlich].min()) <= EBENER_STAND:
            return np.where(rohteil, np.minimum(hoehe, eben), -np.inf), eben, False
    hoehe = np.where(rohteil, np.minimum(hoehe, vom_stand), -np.inf)
    spitze = np.where(feld.roh <= z_unten + GLEICH, z_unten, feld.roh + zugabe)
    tief = rb._kleinstes_um(spitze, int(max(feld.r - feld.schritt - 0.01, 0.0) / feld.schritt))
    erreicht = rohteil & (hoehe > np.maximum(tief, ziel) + MATERIAL)
    if not erreicht.any():
        return hoehe, ziel, True
    return hoehe, min(oben, float(hoehe[erreicht].max())), True


def bereich(form_teil, namen):
    """(Namen der Freiformflächen unter `namen`, ihr tiefster Punkt z) – ValueError mit einem
    Satz, wenn keine darunter ist."""
    from . import vierachs_flaechen as vf

    flaechen = sb.freiformflaechen(form_teil, namen)
    if not flaechen:
        raise ValueError(tr("r3.fehler.keine"))
    from . import stl_teil

    daten = stl_teil.daten(form_teil)
    if daten is not None:  # ein Körper aus einem STL: alle Dreiecke auf einmal
        z_unten = daten.kasten(daten.nummern(flaechen))[4]
    else:
        z_unten = min(ft.flaeche(form_teil, n).BoundBox.ZMin for n in vf.nummern(flaechen))
    return flaechen, z_unten


def _schruppen_kontur(
    st,
    netz,
    w,
    z_unten,
    r,
    schritt,
    zwischen,
    davor=None,
    stand=None,
    nur=None,
    explizit=False,
):
    """Kontur-Schruppen in sauberen Z-Stufen von oben nach unten, ohne unnötiges Abheben:
    Fährt je Z-Stufe geschlossene Konturringe von außen nach innen (eng am Rohteil gehalten,
    damit kein Ring aus dem Raster fällt oder unnötig weit ins Leere ausschwenkt) und wechselt
    zwischen Ringen und Z-Stufen direkt im freien Raum, ohne zur Sicherheitshöhe zu heben.
    Hebt nur am Anfang und Ende – bei inneren Taschen/Höhlungen (oder im Automatik-Modus bei
    flachen Kuppeln) fällt es mit `_KeinMorph` auf das normale Räumen zurück."""
    from scipy import ndimage

    if davor is not None or (nur is not None and nur.an):
        raise rb._KeinMorph()
    aufmass = max(w.aufmass, 0.0)
    ziel = z_unten + aufmass
    oben = w.oben
    if oben <= ziel + GLEICH:
        return 0, 0
    ap_haupt = w.zustellung
    if w.schneidenlaenge > 0:
        ap_haupt = min(ap_haupt, w.schneidenlaenge)
    # Stufenhöhe: bei Standard-HSM-Zustellung (> 10 mm) und Zwischenlagen > 0 saubere gröbere
    # Stufen (z. B. 6 mm bei 1 mm Zwischenlagen); stellt der Benutzer Zustellung <= 10 mm oder
    # Zwischenlagen = 0 ein, gilt seine Zustellung unmittelbar.
    if zwischen > 0 and ap_haupt > 10.0:
        dz = min(ap_haupt, max(6.0, 5.0 * zwischen))
    else:
        dz = ap_haupt
    ae_haupt = w.zeilenabstand
    # Bei kleinerer Stufenhöhe darf ae sanft mitwachsen (gleicher Spanquerschnitt), höchstens
    # 2 * ae_haupt und höchstens 0,45 * R – keine Vollnut!
    ae_ebene = min(0.45 * r, max(ae_haupt, min(2.0 * ae_haupt, ae_haupt * ap_haupt / max(dz, 0.1))))
    x0, x1, y0, y1 = w.rohteil
    rand = 3.0 * r + ae_ebene
    toleranz = netz.toleranz
    glatt = max(toleranz, GLAETTEN * schritt)
    zugabe = aufmass + toleranz + vb.RAND
    geformt = rb.form_mit_aufmass(w.form, aufmass + toleranz)
    feld = rb._Feld(
        netz,
        geformt,
        zugabe,
        r,
        x0 - rand,
        x1 + rand,
        y0 - rand,
        y1 + rand,
        schritt,
        w.rohteil,
        ae_ebene + schritt,
    )
    hoehe = np.where(feld.rohteil_zellen, oben, -np.inf)
    if stand is not None:
        hoehe, oben, mit_stand = _mit_stand(
            st, feld, netz, stand, hoehe, oben, ziel, z_unten, zugabe
        )
        if mit_stand:
            raise rb._KeinMorph()
        if oben <= ziel + GLEICH:
            return 0, 0
    aufweiten = _Aufweiten(feld)
    stempel = _scheibe(max(r - 0.01, schritt), schritt)
    stempel_frei = _scheibe(r + 0.25, schritt)
    stempel_luft = _scheibe(r + 1.0, schritt)
    feld_schluessel = kern.feld_ablegen(feld.xs, feld.ys, schritt, hoehe) if kern.bereit() else None
    gx, gy = np.meshgrid(feld.xs, feld.ys, indexing="ij")
    im_raster = feld.im_raster(gx, gy)
    material_links = not w.gleichlauf
    genau = GENAUE_GRENZE and schritt <= GENAU_BIS_RASTER + 1e-9
    nachrechner = rg.Nachrechner(feld, netz, geformt) if genau else None

    if not explizit:
        # Im Automatik-Modus nicht für flache Kuppeln (dort lassen grobe Z-Stufen hohe Treppen)
        # und nicht bei dicker Rohteilschicht weit über dem Teil.
        teil_zellen = feld.rohteil_zellen & (feld.roh > z_unten + GLEICH)
        if not teil_zellen.any():
            raise rb._KeinMorph()
        spitze_max = float(feld.roh[teil_zellen].max()) + zugabe
        if oben > spitze_max + 2.0:
            raise rb._KeinMorph()
        # Neigung der echten Teile-Oberfläche über den Freiformbereichen (via Rust-Kern
        # hf.hoehen, werkzeugunabhängig): ein Torusfräser rundet scharfe Kanten in feld.roh ab
        # und würde steile Schrägen sonst als flache Kuppel verkennen. Hat das Teil selbst viel
        # flache Kuppel-Fläche (10° … 42°), bleibt es bei den feinen Zwischenlagen.
        xs_t = feld.xs[(feld.xs >= x0) & (feld.xs <= x1)]
        ys_t = feld.ys[(feld.ys >= y0) & (feld.ys <= y1)]
        if len(xs_t) >= 3 and len(ys_t) >= 3:
            z_teil = hf.hoehen(netz, xs_t, ys_t)
            teil_z = np.where(np.isfinite(z_teil) & (z_teil > z_unten + GLEICH), z_teil, np.nan)
        else:
            teil_z = np.where(teil_zellen, feld.roh, np.nan)
        dx = (teil_z[2:, 1:-1] - teil_z[:-2, 1:-1]) / (2.0 * schritt)
        dy = (teil_z[1:-1, 2:] - teil_z[1:-1, :-2]) / (2.0 * schritt)
        gueltig = np.isfinite(dx) & np.isfinite(dy)
        if gueltig.any():
            steigung = np.hypot(dx[gueltig], dy[gueltig])
            flache_kuppel = (steigung >= math.tan(math.radians(10.0))) & (
                steigung <= math.tan(math.radians(42.0))
            )
            if float(flache_kuppel.mean()) > 0.34:
                raise rb._KeinMorph()

    anzahl = max(1, int(math.ceil((oben - ziel - hf.LAGEN_SPIEL) / dz)))
    lagen = [oben - (oben - ziel) * k / anzahl for k in range(1, anzahl + 1)]

    erlaubt_cache = {}

    def erlaubt_auf(z):
        k = round(z, 6)
        if k not in erlaubt_cache:
            erlaubt_cache[k] = feld.erlaubt_feld(z, z_unten)
        return erlaubt_cache[k]

    # Innere Taschen / Höhlungen ausschließen: jedes freie Stück mit Material muss an den Außenrand
    # grenzen (sonst übernimmt das normale Räumen mit Rampe/Helix).
    aussen_maske = np.zeros((feld.nx, feld.ny), dtype=bool)
    aussen_maske[0, :] = aussen_maske[-1, :] = aussen_maske[:, 0] = aussen_maske[:, -1] = True
    for lage in lagen:
        erl = erlaubt_auf(lage) & im_raster
        stuecke, n_st = ndimage.label(erl)
        if n_st > 1:
            aussen_labels = set(np.unique(stuecke[aussen_maske & erl])) - {0}
            for lbl in range(1, n_st + 1):
                if lbl not in aussen_labels:
                    if (
                        (stuecke == lbl) & feld.rohteil_zellen
                    ).sum() * schritt * schritt >= MINDESTFLAECHE:
                        raise rb._KeinMorph()

    # Abstand zum Rohteilrand: begrenzt äußere Konturringe eng auf (Rohteil + r + 1 mm), sodass
    # sie nie aus dem Raster fallen (keine Vollnut) und nicht weit ins Leere ausschwenken.
    d_rand = np.maximum(
        np.maximum(x0 - gx, gx - x1),
        np.maximum(y0 - gy, gy - y1),
    )

    def punkte_frei(xs, ys, z):
        return ~_stempel_trifft(feld, hoehe > z + 0.05, stempel_frei, xs, ys)

    def punkt_frei(x, y, z):
        return _hoechstes(feld, hoehe, stempel_frei, float(x), float(y)) <= z + 0.05

    def linie_erlaubt(p0, p1, z):
        dist = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        n = max(2, int(math.ceil(dist / (0.25 * schritt))) + 1)
        xs = np.linspace(p0[0], p1[0], n)
        ys = np.linspace(p0[1], p1[1], n)
        if not feld.im_raster(xs, ys).all():
            return False
        if feld.grenze is not None:
            return bool(feld.grenze.erlaubt_an(xs, ys).all())
        return bool(feld.bei(erlaubt_auf(z), xs, ys).all())

    def freier_einstieg(x, y, z):
        """Liefert (x, y) selbst, wenn der Fräser dort frei über dem Material abtauchen kann,
        sonst den nächsten freien Anlaufpunkt knapp außerhalb des Rohteils für eine saubere
        seitliche Einfahrt ohne Eintauchen ins Volle und ohne Vollnut."""
        x, y = float(x), float(y)
        if punkt_frei(x, y, z):
            return (x, y)
        ab = r + 0.6
        kandidaten = [
            (x0 - ab, y),
            (x1 + ab, y),
            (x, y0 - ab),
            (x, y1 + ab),
        ]
        kandidaten.sort(key=lambda p: math.hypot(p[0] - x, p[1] - y))
        for ax, ay in kandidaten:
            if not feld.im_raster(np.array([ax]), np.array([ay])).all():
                continue
            if not punkt_frei(ax, ay, z):
                continue
            if not linie_erlaubt((ax, ay), (x, y), z):
                continue
            # Sicherstellen, dass die seitliche Einfahrt nicht quer durch volles Material zieht
            # (ein Aufruf im Rust-Kern statt einer Python-Schleife):
            dist = math.hypot(x - ax, y - ay)
            n = max(2, int(math.ceil(dist / (0.5 * schritt))) + 1)
            xs = np.linspace(ax, x, n)
            ys = np.linspace(ay, y, n)
            schnitt = int((~punkte_frei(xs, ys, z)).sum())
            if schnitt * (dist / max(n - 1, 1)) <= max(ae_ebene + 2.0, 0.8 * r):
                return (float(ax), float(ay))
        return None

    def linie_frei(p0, p1, z):
        dist = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        n = max(2, int(math.ceil(dist / (0.5 * schritt))) + 1)
        xs = np.linspace(p0[0], p1[0], n)
        ys = np.linspace(p0[1], p1[1], n)
        if not feld.im_raster(xs, ys).all():
            return False
        erl = erlaubt_auf(z)
        if len(xs) > 1 and not feld.bei(erl, xs[1:], ys[1:]).all():
            return False
        return bool(punkte_frei(xs[1:], ys[1:], z).all()) if len(xs) > 1 else True

    punkte = st.punkte
    haupt_n = 0
    r_ein = w.einfahrradius if w.einfahrradius and w.einfahrradius > 0 else kb.EINFAHRT_ANTEIL * r
    gerade = kb.GERADE_ANTEIL * r
    frei_anteil = (
        fz.EILGANG / w.vorschub if w.vorschub > 0 and fz.EILGANG > w.vorschub * 1.01 else 1.0
    )

    def _anhaengen_ring_mit_luft(einfach_pts, z, material_maske):
        """Hängt alle Segmente eines Rings auf `z` an; zusammenhängende Luftabschnitte (>= 5 mm,
        mind. r + 1 mm Abstand zu Material, 2 mm Vorlauf) werden in einem einzigen Rust-Kern-Aufruf
        (`kern.stempel_zaehlen`) bestimmt und direkt mit Freivorschub-Anteil ausgegeben."""
        if frei_anteil <= 1.0:
            for qx, qy in einfach_pts[1:]:
                q = bn.Punkt(False, float(qx), float(qy), z)
                st.laenge += bn.weg(punkte[-1], q)
                punkte.append(q)
            return
        # Proben für alle langen Segmente (>= 5 mm) sammeln -> 1 Rust-Aufruf je Ring.
        seg_meta = []
        proben_x, proben_y = [], []
        offset = 0
        px, py = punkte[-1].x, punkte[-1].y
        for qx, qy in einfach_pts[1:]:
            qx, qy = float(qx), float(qy)
            dist = math.hypot(qx - px, qy - py)
            if dist >= 5.0:
                n = max(2, int(math.ceil(dist / 1.0)) + 1)
                xs = np.linspace(px, qx, n)
                ys = np.linspace(py, qy, n)
                seg_meta.append((qx, qy, dist, offset, n, xs, ys))
                proben_x.append(xs)
                proben_y.append(ys)
                offset += n
            else:
                seg_meta.append((qx, qy, dist, -1, 0, None, None))
            px, py = qx, qy
        if proben_x:
            alle_x = np.concatenate(proben_x)
            alle_y = np.concatenate(proben_y)
            im_r = feld.im_raster(alle_x, alle_y)
            alle_frei = np.zeros(len(alle_x), dtype=bool)
            if im_r.any():
                alle_frei[im_r] = ~_stempel_trifft(
                    feld, material_maske, stempel_luft, alle_x[im_r], alle_y[im_r]
                )
        else:
            alle_frei = np.zeros(0, dtype=bool)
        for qx, qy, dist, off, n, xs, ys in seg_meta:
            if off < 0:
                q = bn.Punkt(False, qx, qy, z)
                st.laenge += bn.weg(punkte[-1], q)
                punkte.append(q)
                continue
            frei = alle_frei[off : off + n]
            seg_frei = frei[:-1] & frei[1:]
            seg_len = dist / (n - 1)
            vorlauf_k = max(1, int(math.ceil(2.0 / max(seg_len, 1e-6))))
            m = len(seg_frei)
            if m > 0:
                bereinigt = seg_frei.copy()
                for k in range(m):
                    if not seg_frei[k]:
                        bereinigt[max(0, k - vorlauf_k) : min(m, k + 1)] = False
                seg_frei = bereinigt
            i = 0
            while i < m:
                if seg_frei[i]:
                    j = i
                    while j < m and seg_frei[j]:
                        j += 1
                    if (j - i) * seg_len < 5.0:
                        seg_frei[i:j] = False
                    i = j
                else:
                    i += 1
            i = 0
            while i < m:
                ist_frei = bool(seg_frei[i])
                j = i + 1
                while j < m and bool(seg_frei[j]) == ist_frei:
                    j += 1
                nx_p, ny_p = (qx, qy) if j == m else (float(xs[j]), float(ys[j]))
                q = bn.Punkt(False, nx_p, ny_p, z, anteil=(frei_anteil if ist_frei else 1.0))
                st.laenge += bn.weg(punkte[-1], q)
                punkte.append(q)
                i = j

    def _abtragen_ring(einfach_pts, rx_p, ry_p, z_lage):
        """Senkt das Höhenfeld entlang des gefahrenen Rings ab – im Rust-Rechenkern
        (`kern.feld_abtragen`, Rechnung 10 im Dauerläufer); ohne Kern per Raster-Aufweiten."""
        nonlocal feld_schluessel
        if feld_schluessel is not None and len(einfach_pts) >= 2:
            z_vec = np.full(len(einfach_pts) - 1, float(z_lage))
            von = np.column_stack([einfach_pts[:-1, 0], einfach_pts[:-1, 1], z_vec])
            nach = np.column_stack([einfach_pts[1:, 0], einfach_pts[1:, 1], z_vec])
            neu = kern.feld_abtragen(feld_schluessel, von, nach, max(r - 0.01, schritt), schritt)
            if neu is not None:
                i0, i1, j0, j1, ausschnitt = neu
                hoehe[i0:i1, j0:j1] = ausschnitt
                return
            feld_schluessel = None
        ci, cj = feld.zellen(rx_p, ry_p)
        spur = np.zeros((feld.nx, feld.ny), dtype=bool)
        spur[ci, cj] = True
        gesenkt = aufweiten(spur, r - 0.01)
        hoehe[gesenkt] = np.minimum(hoehe[gesenkt], z_lage)

    for lage in lagen:
        erlaubt = erlaubt_auf(lage)
        gesperrt = _breiter(~erlaubt)
        ueber = hoehe > lage + MATERIAL
        if not ueber.any():
            continue
        material = ueber & aufweiten(~gesperrt, r - schritt - 0.01)
        if material.sum() * schritt * schritt < MINDESTFLAECHE:
            continue
        if not (gesperrt & im_raster).any():
            # Ebene komplett über dem Teil (z. B. Deckschicht bei explizit=True): vom Rohteil her
            # abräumen, falls nötig.
            if not explizit:
                raise rb._KeinMorph()
            if punkte:
                punkte.append(bn.Punkt(True, punkte[-1].x, punkte[-1].y, w.sicher))
            werte_oben = dataclasses.replace(w, zeilenabstand=ae_ebene)
            if not feld.material_setzen(hoehe, hoehe, lage, erlaubt):
                continue
            feld.frei[:] = False
            ablauf_o = _Lage3D(
                st, feld, werte_oben, r, r_ein, gerade, lage, oben, erlaubt, schritt, oben
            )
            ablauf_o.hoehe = hoehe
            ablauf_o.stempel = stempel
            ablauf_o.stand_hoehe = hoehe
            rb._ringe_vom_rohteil(
                ablauf_o,
                feld,
                werte_oben,
                r,
                np.full_like(gx, np.inf),
                material_links,
                schritt,
                glatt,
            )
            ablauf_o.reste_fahren()
            ablauf_o.heben()
            feld.ganzes_rohteil()
            hoehe[feld.frei] = np.minimum(hoehe[feld.frei], lage)
            if kern.bereit():
                feld_schluessel = kern.feld_ablegen(feld.xs, feld.ys, schritt, hoehe)
            haupt_n += 1
            continue

        feld.grenze = (
            nachrechner.grenze(
                lage, z_unten, erlaubt, material_links, schritt, aufweiten(material, r + schritt)
            )
            if nachrechner is not None
            else None
        )
        D = (
            feld.grenze.abstand
            if feld.grenze is not None
            else feld.abstand_zu(gesperrt & im_raster)
        )
        if not np.isfinite(D).any():
            continue
        werte_d = D[ueber & np.isfinite(D)]
        if not werte_d.size:
            continue
        erster = float(werte_d.max()) + r - ae_ebene
        min_niv = 0.0 if feld.grenze is not None else max(0.05, 0.25 * schritt)
        if erster <= min_niv:
            niveaus = [min_niv]
        else:
            n_r = max(1, int(math.ceil((erster - min_niv) / ae_ebene - 1e-9)))
            niveaus = [min_niv + (erster - min_niv) * (n_r - k) / n_r for k in range(n_r + 1)]

        ringe_vorher = st.ringe
        for niveau in niveaus:
            material_maske = hoehe > lage + MATERIAL
            if niveau <= 0.0 and feld.grenze is not None:
                linien = [(None, ring) for ring in feld.grenze.ringe]
            else:
                rand_limit = r + 1.0 + schritt
                D_begrenzt = np.where(
                    (d_rand > rand_limit) & (D > min_niv),
                    np.maximum(D, niveau + (d_rand - rand_limit)),
                    D,
                )
                linien = rb._hoehenlinien(D_begrenzt, feld.xs, feld.ys, niveau)
            for pts, geschlossen in linien:
                ring = (
                    geschlossen
                    if pts is None
                    else rb._ring_des_feldes(
                        pts, geschlossen, material_links, feld, niveau, D, schritt, glatt
                    )
                )
                if ring is None or len(ring.proben.x) < 2 or not ring.geschlossen:
                    continue
                rx, ry = ring.proben.x, ring.proben.y
                if not _stempel_trifft(feld, material_maske, stempel, rx, ry).any():
                    continue
                if not (
                    feld.im_raster(rx, ry).all() and (ring.genau or feld.bei(erlaubt, rx, ry).all())
                ):
                    continue

                frei_p = punkte_frei(rx, ry, lage)
                if punkte:
                    px, py, pz = punkte[-1].x, punkte[-1].y, punkte[-1].z
                    dists = np.hypot(rx - px, ry - py)
                    if abs(pz - lage) <= 1e-6:
                        start = int(np.argmin(dists))
                    elif frei_p.any():
                        start = int(np.argmin(np.where(frei_p, dists, np.inf)))
                    else:
                        extrema = [
                            int(np.argmin(rx)),
                            int(np.argmax(rx)),
                            int(np.argmin(ry)),
                            int(np.argmax(ry)),
                        ]
                        reihenfolge = np.argsort(dists)
                        kandidaten_idx = (
                            list(reihenfolge[:: max(1, len(reihenfolge) // 32)]) + extrema
                        )
                        start = -1
                        for idx in kandidaten_idx:
                            if freier_einstieg(rx[idx], ry[idx], lage) is not None:
                                start = int(idx)
                                break
                        if start < 0:
                            raise rb._KeinMorph()
                elif frei_p.any():
                    start = int(np.argmax(frei_p))
                else:
                    abstand_rand = np.minimum(
                        np.minimum(np.abs(rx - x0), np.abs(x1 - rx)),
                        np.minimum(np.abs(ry - y0), np.abs(y1 - ry)),
                    )
                    reihenfolge = np.argsort(abstand_rand)
                    start = -1
                    for idx in reihenfolge[:: max(1, len(reihenfolge) // 32)]:
                        if freier_einstieg(rx[idx], ry[idx], lage) is not None:
                            start = int(idx)
                            break
                    if start < 0:
                        raise rb._KeinMorph()

                loop = np.column_stack([np.roll(rx, -start), np.roll(ry, -start)])
                einfach = rb._vereinfacht(loop, glatt, True)
                einfach = np.vstack([einfach, einfach[:1]])
                sx, sy = float(einfach[0, 0]), float(einfach[0, 1])

                def _seitlich_an(ax, ay):
                    if math.hypot(sx - ax, sy - ay) > 1e-6:
                        p_ein = bn.Punkt(False, sx, sy, lage)
                        st.laenge += bn.weg(punkte[-1], p_ein)
                        punkte.append(p_ein)

                if not punkte:
                    einstieg = freier_einstieg(sx, sy, lage)
                    if einstieg is None:
                        raise rb._KeinMorph()
                    ax, ay = einstieg
                    punkte.append(bn.Punkt(True, ax, ay, w.sicher))
                    oben_h = _hoechstes(feld, hoehe, stempel_frei, ax, ay)
                    anf_z = min(w.sicher, max(lage + w.sicherheit, oben_h + w.sicherheit))
                    punkte.append(bn.Punkt(True, ax, ay, anf_z))
                    punkte.append(bn.Punkt(False, ax, ay, lage, True))
                    _seitlich_an(ax, ay)
                    st.laeufe += 1
                else:
                    p_cur = punkte[-1]
                    z_ueber = max(p_cur.z, lage)
                    dist = math.hypot(sx - p_cur.x, sy - p_cur.y)
                    einstieg = freier_einstieg(sx, sy, lage)
                    if (
                        abs(p_cur.z - lage) <= 1e-6
                        and dist <= 1.3 * ae_ebene + schritt
                        and (
                            (
                                feld.grenze is not None
                                and bool(
                                    feld.grenze.erlaubt_an(
                                        np.linspace(
                                            p_cur.x, sx, max(2, int(math.ceil(dist / 0.1)) + 1)
                                        ),
                                        np.linspace(
                                            p_cur.y, sy, max(2, int(math.ceil(dist / 0.1)) + 1)
                                        ),
                                    ).all()
                                )
                            )
                            or feld.bei(erlaubt, np.array([sx]), np.array([sy])).all()
                        )
                    ):
                        p_neu = bn.Punkt(False, sx, sy, lage)
                        st.laenge += bn.weg(punkte[-1], p_neu)
                        punkte.append(p_neu)
                    elif einstieg is not None and linie_frei((p_cur.x, p_cur.y), einstieg, z_ueber):
                        ax, ay = einstieg
                        if math.hypot(ax - p_cur.x, ay - p_cur.y) > 1e-6:
                            p_neu = bn.Punkt(False, ax, ay, z_ueber)
                            st.laenge += bn.weg(punkte[-1], p_neu)
                            punkte.append(p_neu)
                        if z_ueber > lage + 1e-6:
                            p_dn = bn.Punkt(False, ax, ay, lage, True)
                            st.laenge += bn.weg(punkte[-1], p_dn)
                            punkte.append(p_dn)
                        _seitlich_an(ax, ay)
                    elif einstieg is not None and linie_frei(
                        (p_cur.x, p_cur.y), einstieg, z_ueber + 0.5
                    ):
                        ax, ay = einstieg
                        for q in (
                            bn.Punkt(False, p_cur.x, p_cur.y, z_ueber + 0.5),
                            bn.Punkt(False, ax, ay, z_ueber + 0.5),
                            bn.Punkt(False, ax, ay, lage, True),
                        ):
                            st.laenge += bn.weg(punkte[-1], q)
                            punkte.append(q)
                        _seitlich_an(ax, ay)
                    elif einstieg is not None:
                        ax, ay = einstieg
                        punkte.append(bn.Punkt(True, p_cur.x, p_cur.y, w.sicher))
                        punkte.append(bn.Punkt(True, ax, ay, w.sicher))
                        oben_h = _hoechstes(feld, hoehe, stempel_frei, ax, ay)
                        anf_z = min(w.sicher, max(lage + w.sicherheit, oben_h + w.sicherheit))
                        punkte.append(bn.Punkt(True, ax, ay, anf_z))
                        punkte.append(bn.Punkt(False, ax, ay, lage, True))
                        _seitlich_an(ax, ay)
                        st.laeufe += 1
                    else:
                        raise rb._KeinMorph()

                _anhaengen_ring_mit_luft(einfach, lage, material_maske)
                st.z_min = min(st.z_min, lage)
                st.ringe += 1
                _abtragen_ring(einfach, rx, ry, lage)
        if st.ringe > ringe_vorher:
            haupt_n += 1

    if punkte:
        punkte.append(bn.Punkt(True, punkte[-1].x, punkte[-1].y, w.sicher))
    feld.grenze = None
    return haupt_n, 0


def _ohne_leere_stiche(punkte, oben):
    """`punkte` ohne die Stiche in die Luft: im Vorschub senkrecht hinab bis über die Oberkante
    des Rohteils `oben` und gleich im Eilgang wieder weg. Sie bleiben, wo eine Zeile über dem
    Rohteil begänne und sb._ohne_luft ihren Anfang zum Eilgang macht (am „testteil schräge“
    dreimal je 1,7 mm im Eintauchvorschub, gemessen 2026-12-19)."""
    bleibt = []
    for i, p in enumerate(punkte):
        if (
            0 < i < len(punkte) - 1
            and not p.eilgang
            and p.bogen is None
            and p.z >= oben - 1e-6
            and punkte[i - 1].eilgang
            and punkte[i + 1].eilgang
            and math.hypot(p.x - punkte[i - 1].x, p.y - punkte[i - 1].y) < 1e-9
        ):
            continue
        bleibt.append(p)
    return bleibt


def _ebener_stand(stand):
    """Die Höhe (mm), auf der das Material laut Materialstand überall gleich hoch steht (nur
    plangefräst, EBENER_STAND wie in _mit_stand) – None, wenn es keinen Stand gibt oder er
    nicht eben ist (dann weiß „Entlang“ nicht, wo noch etwas steht)."""
    if stand is None:
        return None
    h = stand.quader.h
    da = np.isfinite(h)
    if not da.any():
        return None
    hoch = float(h[da].max())
    if hoch - float(h[da].min()) > EBENER_STAND:
        return None
    return hoch


def _unebener_stand(stand, w):
    """(Materialstand, sein höchstes Material) für „Entlang“, wenn der Stand nicht eben ist (davor
    lief mehr als ein Planfräsen) und das ganze Rohteil `w.rohteil` überdeckt – sonst (None, None):
    Dann gilt das volle Rohteil (sicher, aber mit Luft)."""
    if stand is None or _ebener_stand(stand) is not None:
        return None, None
    q = stand.quader
    da = np.isfinite(q.h)
    x0, x1, y0, y1 = w.rohteil
    rand = stand.schritt + GLEICH
    if (
        not da.any()
        or float(q.x[0]) > x0 + rand
        or float(q.x[-1]) < x1 - rand
        or float(q.y[0]) > y0 + rand
        or float(q.y[-1]) < y1 - rand
    ):
        return None, None
    return stand, float(q.h[da].max())


def _tiefe_im_stand(punkte, stand, radius, oben):
    """So tief (mm) fährt die Bahn `punkte` höchstens ins Material, das laut Materialstand noch
    steht: je Millimeter Vorschub das Höchste unter dem Fräser (bis `oben`) über der Spitze."""
    tiefe = 0.0
    for a, b in zip(punkte, punkte[1:], strict=False):
        if b.eilgang:
            continue
        n = max(1, int(math.ceil(math.hypot(b.x - a.x, b.y - a.y))))
        for i in range(n + 1):
            t = i / n
            hoch = stand.hoechste_bei(a.x + t * (b.x - a.x), a.y + t * (b.y - a.y), radius)
            tiefe = max(tiefe, min(hoch, oben) - (a.z + t * (b.z - a.z)))
    return tiefe


def _entlang(form_teil, flaechen, w, toleranz, davor, stand=None):
    """Die Variante ENTLANG (Schruppbahn): gerade Zeilen längs der Richtung, in der alle Flächen
    `flaechen` durchlaufen (sb.laengsrichtung) – X/Y und Z zugleich, Zeile neben Zeile im Abstand
    ae, im Gleichlauf vom freien Rand des Rohteils her, mit dem Aufmaß, von der Seite hinein statt
    senkrecht (Manuel, 2026-12-19: Schruppen wie das Schlichten, „nur das die z sprünge einfach
    größer sind“). Gerechnet mit der Bahn des 3D-Schlichtens (sb.planen: Hüllfläche des ganzen
    Teils – nirgends tiefer als Teil plus Aufmaß). Volle Tiefe in einem Durchgang, solange das
    Rohteil nirgends höher über der Bahn steht, als Zustellung (ap) und Schneidenlänge erlauben;
    sonst in Lagen je min(ap, Schneidenlänge), keine tiefer als ihre Lage (sb._in_lagen ohne
    Zwischenlage – Zustellungen parallel zur Fläche hielten ap an steilen Flanken nicht: gemessen
    11,6 mm bei Stufe 6). Mit `stand` (Materialstand), wenn er eben ist (davor nur plangefräst):
    Das Rohteil beginnt auf dieser Höhe – keine Zeile und keine Lage durch die Luft darüber. Ist
    er uneben (_unebener_stand), beginnt es am höchsten Material, und die Zeilen rechnen mit ihm
    (sb.Schlichtwerte.stand): Zeilen und Zeilenstücke ohne Material fallen weg, die Tiefe für
    die Lagen kommt aus dem Stand (_tiefe_im_stand); ein Stand, der das Rohteil nicht überdeckt,
    zählt nicht (volles Rohteil: sicher, aber mit Luft). ValueError mit einem Satz, wo das nicht
    sicher geht: keine gemeinsame Richtung längs X oder Y, im Restschruppen, die Zeilen begännen
    im vollen Rohteil, eine führe steiler hinab als der Eintauchwinkel und schnitte dabei mit der
    Mitte der Stirn (sb.ZuSteil), oder eine läge tiefer als die davor – eine Kehle: der ganze
    Durchmesser im Schnitt (sb.Vollschnitt)."""
    if davor is not None:
        raise ValueError(tr("r3.fehler.entlang_rest"))
    eben = _ebener_stand(stand)
    uneben, hoechstes = _unebener_stand(stand, w)
    if uneben is not None:
        eben = hoechstes  # darüber steht nichts mehr
    if eben is not None and eben < w.oben - GLEICH:
        w = dataclasses.replace(w, oben=eben)
    laengs = sb.laengsrichtung(form_teil, list(flaechen))
    if laengs is None:
        raise ValueError(tr("r3.fehler.entlang_richtung"))
    if min(laengs, 180.0 - laengs) < 0.5:
        richtung = "x"
    elif abs(laengs - 90.0) < 0.5:
        richtung = "y"
    else:
        # Schräg im Grundriss liegt der Rand des Rohteils je Zeile anders: Ob die erste Zeile
        # dort frei beginnt, ist so nicht sicher zu sagen.
        raise ValueError(tr("r3.fehler.entlang_richtung"))
    werte = sb.Schlichtwerte(
        form=w.form,
        oben=w.oben,
        sicher=w.sicher,
        aufmass=w.aufmass,
        richtung=richtung,
        grenzwinkel=0.0,
        gleichlauf=w.gleichlauf,
        sicherheit=w.sicherheit,
        vorschub=w.vorschub,
        eintauchen=w.eintauchen,
        umlauf=True,
        rohteil=tuple(w.rohteil),
        unterkante=False,
        seitlich=True,
        zeilenabstand=w.zeilenabstand,
        vom_rand=True,
        eintauchwinkel=w.eintauchwinkel if w.eintauchwinkel > 0 else vb.EINTAUCHWINKEL,
        stand=uneben,
    )

    def rechnen(werte_):
        return sb.planen(form_teil, list(flaechen), werte_, toleranz)

    try:
        try:
            fertig = rechnen(werte)
        except ValueError as nichts:
            from . import materialstand as mst  # erst hier: es bringt den Job mit

            wer = uneben.wer(np.ones(uneben.quader.h.shape, dtype=bool)) if uneben else []
            if not wer or not isinstance(nichts, mst.SchonWeg):
                raise
            raise mst.schon_weg(wer) from None  # alles schon weg: wie bei den anderen Varianten
        stufe = w.zustellung
        if w.schneidenlaenge > 0:
            stufe = min(stufe, w.schneidenlaenge)
        tiefe = w.oben - fertig.z_min
        if uneben is not None:
            # Die Tiefe aus dem echten Stand: Wo davor schon etwas weg ist, steht weniger an.
            tiefe = min(tiefe, _tiefe_im_stand(fertig.punkte, uneben, float(w.form.radius), w.oben))
        if tiefe > stufe + 1e-6:
            ganz = fertig
            fertig = sb.in_stufen(rechnen, werte, ganz, stufe, lagen=True, zwischenlage=False)
            if fertig is ganz:  # keine Lage fuhr: die volle Tiefe bleibt verboten
                raise sb.ImVollen()
            punkte = fertig.punkte
        else:
            punkte = sb._ohne_luft(fertig.punkte, w.oben, w.oben + w.sicherheit)
    except sb.ZuSteil:
        raise ValueError(tr("r3.fehler.entlang_hinab")) from None
    except sb.Vollschnitt:
        raise ValueError(tr("r3.fehler.entlang_kehle")) from None
    except sb.ImVollen:
        raise ValueError(tr("r3.fehler.entlang_frei")) from None
    punkte = _ohne_leere_stiche(punkte, w.oben)
    laeufe = sum(1 for a, b in zip(punkte, punkte[1:], strict=False) if a.eilgang and not b.eilgang)
    zeit = bn.zeit(punkte, w.vorschub if w.vorschub > 0 else 1000.0, w.eintauchen or None)
    return Schruppbahn(
        punkte,
        fertig.stufen + 1,
        0,
        fertig.zeilen,
        laeufe,
        fertig.z_min,
        bn.laenge(punkte),
        zeit,
        ENTLANG,
        zeiten={ENTLANG: zeit},
        stufe_dicke=fertig.stufe_dicke,
    )


def _entlang_von_selbst(form_teil, flaechen, w, toleranz, davor, nur, geraeumt, stand=None):
    """Die Bahn ENTLANG für die Automatik – oder None, dann bleibt es beim Vergleich wie bisher,
    ohne Meldung. Sie gilt nur, wenn alles zutrifft:
    – ein Schaftfräser ohne Eckradius (mit Torus, Radien- und Kugelfräser bleibt zwischen den
      Zeilen zu viel stehen: gemessen bis 2,5 mm bei ae 6 – dort nur auf Wahl);
    – kein Restschruppen, kein Teil aus einem STL, nicht „Nur über den gewählten Flächen“;
    – das Räumen hat gerechnet (`geraeumt`: seine Bahnen). Hat eine Operation davor schon etwas
      weggenommen, rechnet „Entlang“ mit dem Materialstand `stand` (eben: beginnt auf seiner
      Höhe; uneben: _unebener_stand). Dass es dort mehr Rest lässt als das Räumen (gemessen
      2026-12-19 am „testteil schräge“: Entlang 2312–2351 mm³ in 1,3–1,6 min, Räumen 1705–1926
      mm³ in 3,6–3,9 min), ist Manuel recht, solange die Treppe nicht zu dick wird (2026-12-19:
      „frage 1 denke ja“);
    – die Treppe zwischen den Zeilen ist nirgends dicker als ENTLANG_REST_HOECHSTENS
      (Schruppbahn.stufe_dicke, aus der Hüllfläche, die ohnehin gerechnet ist – keine Messung);
    – rings um die Flächen steht laut Rohteil nichts, was „Entlang“ stehen ließe
      (ENTLANG_DRUMHERUM): Flächen daneben, ein Rohteil, das weiter reicht;
    – das Rohteil steht von oben gesehen nirgends mehr als ENTLANG_UEBERSTAND über den Kasten
      der Flächen hinaus (das sieht `drumherum` bis Radius + ae neben den Flächen nicht);
    – _entlang lehnt nicht ab (durchlaufende Richtung längs X oder Y, freier Rand am Rohteil)."""
    from . import vierachs_flaechen as vf

    if davor is not None or nur is None or nur.an or not w.form.eben or not geraeumt:
        return None
    if max(b.drumherum for b in geraeumt) > ENTLANG_DRUMHERUM:
        return None
    try:
        kaesten = [ft.flaeche(form_teil, n).BoundBox for n in vf.nummern(flaechen)]
    except Exception:  # noqa: BLE001 – ohne Kasten keine Aussage: wie bisher
        return None
    if not kaesten:
        return None
    x0, x1, y0, y1 = w.rohteil
    ueber = max(
        min(k.XMin for k in kaesten) - x0,
        x1 - max(k.XMax for k in kaesten),
        min(k.YMin for k in kaesten) - y0,
        y1 - max(k.YMax for k in kaesten),
    )
    if ueber > ENTLANG_UEBERSTAND + GLEICH:
        return None
    try:
        bahn = _entlang(form_teil, flaechen, w, toleranz, None, stand)
    except Exception:  # noqa: BLE001 – abgelehnt oder gescheitert: still wie bisher
        return None
    if bahn.stufe_dicke > ENTLANG_REST_HOECHSTENS + 1e-9:
        return None  # zu viel fürs Schlichten: die bisherige Wahl (auf Wahl mit Hinweis)
    return bahn


def variante_rechnen(
    netz,
    w,
    z_unten,
    r,
    schritt,
    zwischen,
    davor,
    stand,
    nur,
    variante,
    von_unten=False,
    haupt_vom_stand=False,
):
    """Auch im Nebenrechner: alle Lagen in einer Variante – (_Stand, Hauptlagen, Zwischenlagen),
    None, wo es die Variante nicht gibt (_KeinMorph)."""
    st = rb._Stand()
    try:
        if variante == KONTUR:
            haupt, zwischenlagen = _schruppen_kontur(
                st,
                netz,
                w,
                z_unten,
                r,
                schritt,
                zwischen,
                davor,
                stand,
                nur,
                explizit=(w.variante == KONTUR),
            )
        else:
            haupt, zwischenlagen = _schruppen(
                st, netz, w, z_unten, variante, r, schritt, zwischen, davor, stand, nur, von_unten,
                haupt_vom_stand,
            )  # fmt: skip
    except rb._KeinMorph:
        return None
    return st, haupt, zwischenlagen


def _varianten_verteilt(argumente, varianten):
    """{(Variante, von unten, Hauptlage vom Stand): was variante_rechnen ergab} – die Tupel
    `varianten` je auf einem
    Nebenrechner,
    gleichzeitig (sie hängen nicht voneinander ab; vorher nacheinander im Fenster, W-036). Das
    Fenster zeichnet beim Warten neu; in einem Nebenrechner (die Vorschau) als Unteraufträge. Leer
    mit einer Variante oder ohne Nebenrechner; was ein Arbeiter nicht lieferte, fehlt – das
    rechnet planen() selbst, mit genau seinem Fehler."""
    import secrets

    if len(varianten) < 2:
        return {}
    try:
        from . import nebenrechner as nr
    except ImportError:
        return {}
    netz, w, z_unten, r, schritt, zwischen, davor, stand, nur = argumente
    auftraege, schluessel = {}, []
    try:
        pool = nr.pool()
        if not pool.verfuegbar():
            return {}
        gemeinsam = []
        for name, wert in (("netz", netz), ("stand", stand), ("nur", nur)):
            if wert is None:
                gemeinsam.append(None)
                continue
            kennung = f"schruppen3d-{name}-{secrets.token_hex(8)}"
            schluessel.append(kennung)
            gemeinsam.append(pool.gemeinsam(kennung, wert))
        for v in varianten:
            auftraege[v] = pool.auftrag(
                "schruppen3d_bahn",
                "variante_rechnen",
                gemeinsam[0],
                w,
                z_unten,
                r,
                schritt,
                zwischen,
                davor,
                gemeinsam[1],
                gemeinsam[2],
                *v,
            )
        pool.warten(list(auftraege.values()), zwischendurch=nr.ereignisse_ohne_eingaben)
    except nr.Fehler:
        for a in auftraege.values():  # was fertig ist, gilt; den Rest rechnet planen() selbst
            if not a.fertig:
                a.abbrechen()
    finally:
        for kennung in schluessel:
            pool.vergessen(kennung)
    return {
        v: a.ergebnis
        for v, a in auftraege.items()
        if a.fertig and a.fehler is None and not a.abgebrochen
    }


def planen(
    form_teil,
    namen,
    werte,
    zwischen=ZWISCHEN,
    toleranz=hf.TOLERANZ,
    schritt=SCHRITT,
    davor=None,
    stand=None,
    nachbereiten=None,
    nur_ueber=False,
    von_unten=False,
):
    """Die Bahn „3D-Schruppen“ (Schruppbahn) über den Freiformflächen `namen` von `form_teil`
    mit den Werten `werte` (raeumen_bahn.Raeumwerte; `aufmass` gilt überall, auch unten) – mit
    `davor` (Form des größeren Fräsers davor, ebene Stirn) nur der Rest, den er ließ; mit
    `stand` (materialstand, W-012) nur, was die Operationen davor im Job übrig ließen; mit
    `nur_ueber` gilt das Rohteil rings um die Freiformflächen als schon gefräst: nur über ihnen
    (nicht an einem Teil aus einem STL, nicht im Rest); mit `von_unten` die Zwischenlagen von unten
    nach oben, je ein Streifen an der Wand mit voller Tiefe (VON_UNTEN; nicht im Rest) – gerechnet
    werden dann beide Reihenfolgen, die schnellere gilt (`bahn.von_unten`). ValueError mit einem
    Satz, wenn es nicht geht."""
    from . import vierachs_flaechen as vf

    w = werte
    r = float(w.form.radius)
    if r <= 0 or vp.ebener_radius(w.form) <= 0:
        raise ValueError(tr("ra.fehler.form"))
    if w.zustellung <= 0 or w.zeilenabstand <= 0:
        raise ValueError(tr("ra.fehler.werte"))
    if w.zeilenabstand > r + GLEICH:
        raise ValueError(tr("ra.fehler.zeilenabstand"))
    _flaechen, z_unten = bereich(form_teil, namen)
    if w.variante == ENTLANG:
        bahn = _entlang(form_teil, _flaechen, w, toleranz, davor, stand)
        if nachbereiten is not None:
            nachbereiten(bahn)
        bahn.von_unten = bahn.haupt_vom_stand = False
        return bahn
    netz = vf.vernetze(form_teil, toleranz).netz
    from . import stl_teil

    # Ein Teil aus einem STL: jedes Dreieck eine Fläche – ohne „nur über den Flächen“.
    nur = None
    if davor is None and stl_teil.daten(form_teil) is None:
        nur = _Nur(_flaechen_netze(form_teil, _flaechen, schritt), bool(nur_ueber))
    if davor is not None and vp.ebener_radius(davor) <= 0:
        raise ValueError(tr("ra.fehler.form"))
    if w.variante == KONTUR:
        varianten = (KONTUR,)
    elif w.variante in rb.VARIANTEN:
        varianten = (w.variante,)
    else:
        varianten = rb.VARIANTEN
    if davor is not None:
        varianten = ("rohteil",)  # jede Lage wie eine Zwischenlage: keine Varianten
    ergebnisse = {}
    wer_davor = []  # wer vorher dort weggenommen hat (für den Satz, wenn nichts zu tun ist)
    # Mit dem Haken „von unten“ zählt die Reihenfolge der Zwischenlagen wie eine weitere Variante:
    # beide rechnen, die schnellere gilt (Grundsatz 0 – die Zeit entscheidet). Von unten ist meist
    # schneller (Geist 31,1 statt 48,9 min), aber nicht immer: ohne genaue Grenze an dünnen Wänden
    # (Rippe im Raster 1,0: 11,3 statt 5,4 min) und mit Materialstand an einer kleinen Kuppel mit
    # Rohteil darüber (Simultan-Beispiel: 0,61 statt 0,52 min – die Folge 99,8 statt 94,4 s). So
    # ist es mit Haken nie langsamer als ohne. Bei Gleichstand: von unten.
    # Ebenso mit Materialstand die Hauptlage: vom Rand des stehenden Materials her oder wie eine
    # Zwischenlage (_schruppen, `haupt_vom_stand`) – je nachdem, wie viel noch steht.
    reihenfolgen = (True, False) if von_unten and davor is None else (False,)
    hauptlagen = (True, False) if stand is not None and davor is None else (False,)
    if w.variante == KONTUR:
        paare = [(KONTUR, False, False)]
    else:
        paare = [
            (variante, unten, haupt)
            for haupt in hauptlagen
            for unten in reihenfolgen
            for variante in varianten
        ]
        # „Kontur“ (Z-Stufen in einem Zug, ohne Abheben) tritt in der Automatik mit an und
        # gewinnt, wenn sie schneller ist (Manuel, 2026-12-19: „deutlich schöner und ruhiger … da
        # würde ich diese bevorzugen“). Sie lässt an Schrägen gröbere Stufen stehen (keine
        # Zwischenlagen: am „testteil schräge“ 14,4 statt 18,4 cm³) – das nimmt das Schlichten.
        # Nicht nach einer Operation davor und nicht bei „nur diese Flächen“.
        if (
            w.variante not in rb.VARIANTEN
            and w.variante != RAEUMEN
            and davor is None
            and not (nur is not None and nur.an)
        ):
            paare.append((KONTUR, False, False))
    argumente = (netz, w, z_unten, r, schritt, zwischen, davor, stand, nur)
    verteilt = _varianten_verteilt(argumente, paare)
    for paar in paare:
        variante, unten, haupt_so = paar
        gerechnet = verteilt[paar] if paar in verteilt else variante_rechnen(*argumente, *paar)
        if gerechnet is None:
            continue
        st, haupt, zwischenlagen = gerechnet
        wer_davor = st.davor
        if st.ringe == 0:
            continue
        zeit = bn.zeit(st.punkte, w.vorschub if w.vorschub > 0 else 1000.0, w.eintauchen or None)
        bahn = Schruppbahn(
            st.punkte,
            haupt,
            zwischenlagen,
            st.ringe,
            st.laeufe,
            st.z_min if math.isfinite(st.z_min) else 0.0,
            st.laenge,
            zeit,
            variante,
            rampen=st.rampen,
            noch=st.noch,
            weg=st.weg,
            davor=st.davor,
            drumherum=getattr(st, "drumherum", 0.0),
            nur_ueber=bool(nur is not None and nur.an),
        )
        if nachbereiten is not None:
            # Rampen und freie Verbindungen gehören zur gefahrenen Zeit: erst
            # danach vergleichen, statt den Sieger der Rohbahn zu verändern.
            nachbereiten(bahn)
        bahn.von_unten = unten
        bahn.haupt_vom_stand = haupt_so
        ergebnisse[paar] = bahn
    # Falls „Kontur“ ausdrücklich gewählt war, aber wegen einer inneren Tasche ausfiel: sauber
    # auf das normale Räumen zurückfallen statt mit Fehler abzubrechen.
    if not ergebnisse and w.variante == KONTUR:
        w_rueckfall = dataclasses.replace(w, variante=RAEUMEN)
        return planen(
            form_teil,
            namen,
            w_rueckfall,
            zwischen,
            toleranz,
            schritt,
            davor,
            stand,
            nachbereiten,
            nur_ueber=nur_ueber,
            von_unten=von_unten,
        )
    if not ergebnisse and wer_davor:
        from . import materialstand as mst  # erst hier: es bringt den Job mit

        raise mst.schon_weg(wer_davor)
    if not ergebnisse and davor is not None:
        raise ValueError(tr("r3.fehler.kein_rest"))
    if not ergebnisse:
        from . import materialstand as mst

        # Nichts zu tun: Der Assistent nimmt dem Block den Haken (wie bei „schon weg“) – in einer
        # Ebene der Kette hat oft die Ebene davor alles genommen, und „Anlegen“ ging sonst nicht.
        raise mst.SchonWeg(tr("r3.fehler.nichts"))
    bahn = min(ergebnisse.values(), key=lambda b: b.zeit)
    zeiten = {}
    for (variante, _unten, _haupt), b in ergebnisse.items():
        zeiten[variante] = min(zeiten.get(variante, math.inf), b.zeit)
    # Ohne Vorgabe: „Entlang“, wo es geht (_entlang_von_selbst) – nicht, weil es schneller wäre,
    # sondern weil Manuel Schrägen so schruppt (2026-12-19). Die Zeiten der anderen bleiben zum
    # Vergleich dabei. Braucht „Entlang“ aber mehrere Lagen (kleines ap, Material höher als die
    # Schneide), fährt es jede Zeile mehrmals: Dann tritt es nur an, wenn es nicht langsamer ist
    # als die bisherige Wahl (am „testteil schräge“ mit ap 6: 3,1 min in 3 Lagen) – seine Zeit
    # steht trotzdem beim Vergleich; wählen kann man es weiter.
    if w.variante not in rb.VARIANTEN and w.variante not in (RAEUMEN, KONTUR):
        geraeumt = [b for (v, _u, _h), b in ergebnisse.items() if v in rb.VARIANTEN]
        entlang = _entlang_von_selbst(
            form_teil, _flaechen, w, toleranz, davor, nur, geraeumt, stand
        )
        if entlang is not None:
            if nachbereiten is not None:
                nachbereiten(entlang)
            entlang.von_unten = entlang.haupt_vom_stand = False
            entlang.drumherum = max(b.drumherum for b in geraeumt)
            zeiten[ENTLANG] = entlang.zeit
            if entlang.lagen <= 1 or entlang.zeit <= bahn.zeit + 1e-9:
                # Was die Operationen davor nahmen, steht weiter dabei (Materialstand).
                mit_stand = next((b for b in geraeumt if b.davor), None)
                if mit_stand is not None:
                    entlang.davor = list(mit_stand.davor)
                    entlang.noch, entlang.weg = mit_stand.noch, mit_stand.weg
                bahn = entlang
    bahn.zeiten = zeiten
    return bahn
