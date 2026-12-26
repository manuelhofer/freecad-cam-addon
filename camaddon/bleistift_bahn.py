# SPDX-License-Identifier: LGPL-2.1-or-later
"""3D, die Bahn „Bleistift“ (W-006 4.2 Punkt 6): Kehlen nachfahren. Wo der Kugelfräser zwei
Flächen zugleich berührt – die gewählte Freiformfläche und ihre Nachbarin, etwa die Platte am
Fuß einer Kuppel –, knickt seine Hüllfläche nach oben: Die Zeilen des 3D-Schlichtens enden
dort, zwischen ihren Enden bleibt ein Rest. Der Bleistift fährt den Knick in einem Zug nach.

- Die Hüllfläche im Raster (RASTER) über den gewählten Flächen ± R, wie beim 3D-Schlichten
  (schlichten3d_bahn._raster): mit dem ganzen Teil, und wo die gewählten Flächen die Höhe
  bestimmen.
- **Ein Knick:** Die zweite Differenz in einer der vier Richtungen (x, y, zwei Diagonalen),
  geteilt durch den Abstand, ist größer als KNICK – die Steigung springt um mehr als KNICK
  (eine glatte Fläche bleibt weit darunter). Nur das Maximum quer zum Knick (eine Zelle breit)
  und nur an den gewählten Flächen; die Lage zwischen den Zellen aus den Nachbarn (die Spitze
  eines V), nicht aus dem Raster.
- Die Knickzellen zu **Linien** verkettet (8 Nachbarn, möglichst geradeaus), geglättet;
  kürzere als MINDESTLAENGE fallen weg. Die Höhe genau – die Hüllfläche an jedem Punkt (alle
  ABSTAND mm), nicht aus dem Raster –, dann vereinfacht (Douglas-Peucker im Raum).
- **An einer senkrechten Wand** springt die Hüllfläche vom Boden auf die Oberkante. Dort liegt
  die Linie knapp vor dem Sprung (_an_die_wand), an einer Rundung am Fuß der Wand in deren Mitte
  (_auf_den_bogen), nicht auf der Rasterzelle davor. Die fertige Bahn wird alle PRUEF_SCHRITT mm
  gegen die Hüllfläche geprüft und an einem Sprung, der bleibt, geteilt (_stuecke). Bis 0.464.0
  verband sie nur die genauen Punkte alle ABSTAND mm gerade – in einer Tasche mit Bodenrundung
  schnitt sie an den Wänden ein.
- **Fahren:** Linie für Linie, die nächste zuerst (von ihrem näheren Ende, ein Ring ab der
  nächsten Stelle), im Eilgang über dem Rohteil hin, senkrecht hinab im Eintauchvorschub, auf
  der Linie im Vorschub, hinauf.
- **Rundungen mit (fast) dem Radius der Kugel** sieht das Raster nicht: Boden und Wand halten die
  Kugel, die gewählte Rundung bestimmt nirgends die Höhe. Dort kommt die Linie aus der gezeichneten
  Rundung (rundung_bahn.zuege), nicht aus dem Raster; Knicke daneben zählen nicht noch einmal.
  Bleibt in einer Rundung etwas stehen, sagt es Bleistiftbahn.rundung.
- **Bahnen je Seite** (`bahnen`, Vorgabe 0 – nur die Kehle): daneben je Seite so viele Bahnen,
  quer im Abstand `seitlich` (0: der Zeilenabstand des Fräsers bei der Grathöhe GRATHOEHE) – im
  Raum gemessen: An einer steilen Seite rückt die nächste Bahn quer weniger weit, damit sie im
  Raum nicht weiter weg liegt (_daneben). Von außen zur Kehle, abwechselnd links und rechts, die
  Kehle zuletzt; zwischen zwei Bahnen einer Kehle ein kurzer Hub (SICHERHEIT über dem Höheren
  der beiden Enden und der Hüllfläche dazwischen) statt bis über das Rohteil.

Gerechnet in x, y, z des Jobs (bahn.Punkt). Läuft ohne Oberfläche.
"""

import math
from dataclasses import dataclass

import numpy as np

from . import bahn as bn
from . import formteile as ft
from . import hoehenfeld as hf
from . import kern, uhren
from . import schlichten3d_bahn as sb
from . import vierachs_bahn as vb
from . import vierachs_huelle as vh
from .sprache import tr

RASTER = 0.25  # mm – das Raster der Hüllfläche
VORSCHAU_RASTER = 0.5  # mm – im Assistenten
TOLERANZ_NETZ = sb.TOLERANZ_NETZ
VORSCHAU_TOLERANZ = sb.VORSCHAU_TOLERANZ
KNICK = 0.3  # so weit muss die Steigung springen (tan) – rund 17°
MINDESTLAENGE = 2.0  # mm – kürzere Linien fallen weg
ABSTAND = 0.5  # mm – so dicht wird die Höhe auf der Linie genau gerechnet
TOLERANZ_GERADE = 0.003  # mm – so weit darf ein ausgelassener Punkt von der Geraden liegen
HUB_SCHRITT = 0.1  # mm – so dicht sucht der kurze Hub das Höchste unter seinem Weg
GLAETTEN = 2  # Zellen je Seite – über so viele wird die Linie gemittelt
GRATHOEHE = 0.01  # mm – daraus der Abstand der Bahnen neben der Kehle, wenn keiner vorgegeben ist
# At a vertical wall the envelope jumps from the floor to the top edge (_an_die_wand, _stuecke).
WAND_SUCHEN = 1.5  # raster steps across the line in which the jump is looked for
WAND_HALBIEREN = 8  # the search interval is halved this often (raster 0.25 mm: to 0.003 mm)
WAND_STEIL = 88.0  # degrees – steeper than this in the last interval: a wall
WAND_BOGEN = 1.0  # mm – within this in front of the jump the middle of a fillet is looked for
WAND_LUFT = 0.005  # mm – the line stays this far in front of the jump
WAND_ZURUECK = (0.01, 0.02, 0.04)  # mm – further back where the straight move still cuts in
EINSCHNITT = 0.01  # mm – the path may lie this far below the envelope between two points
PRUEF_SCHRITT = 0.02  # mm – the finished path is checked against the envelope this densely
WAND_SCHRITT = 3.0  # the next pass lies this many times too far or too near in space: a wall
# mm – rises the envelope more between two checked spots (80 degrees), the line ends there
SPRUNG = math.tan(math.radians(80.0)) * PRUEF_SCHRITT


@dataclass
class Bleistiftwerte:
    """Was der Bleistift braucht; Längen in mm, z nach oben im Job."""

    form: object  # fraeserform.Form – am besten eine Kugel
    oben: float  # z, über dem nichts mehr steht (das Rohteil)
    sicher: float  # z für den Eilgang über allem
    aufmass: float = 0.0
    sicherheit: float = vb.SICHERHEIT
    raster: float = RASTER
    vorschub: float = 0.0  # mm/min – für die Zeit; 0: 1000
    eintauchen: float = 0.0
    bahnen: int = 0  # je Seite so viele Bahnen neben der Kehle
    seitlich: float = 0.0  # mm – ihr Abstand im Raum; 0: aus GRATHOEHE und der Form


@dataclass
class Bleistiftbahn:
    """Ergebnis von planen()."""

    punkte: list  # [bahn.Punkt], der erste ist der Start (Eilgang, oben)
    linien: int  # so viele Kehlen
    laenge: float  # mm im Vorschub
    zeit: float  # Minuten (bahn.zeit)
    z_min: float
    ringe: int = 0  # davon geschlossen (Bahnen, nicht Kehlen)
    bahnen: int = 0  # Bahnen zusammen – mit denen neben den Kehlen
    rundung: object = None  # rundung_bahn.Rundungsrest: der Fräser ist zu groß für eine Rundung


def _verschoben(a, di, dj):
    """b[i, j] = a[i + di, j + dj] – nan außerhalb."""
    b = np.full(a.shape, np.nan)
    nx, ny = a.shape
    i0, i1 = max(0, -di), min(nx, nx - di)
    j0, j1 = max(0, -dj), min(ny, ny - dj)
    if i1 > i0 and j1 > j0:
        b[i0:i1, j0:j1] = a[i0 + di : i1 + di, j0 + dj : j1 + dj]
    return b


RICHTUNGEN = ((1, 0), (0, 1), (1, 1), (1, -1))


def knicke(z, gewaehlt, schritt):
    """(Maske, Versatz (nx, ny, 2) in Zellen) – die Zellen, an denen die Hüllfläche `z` nach oben
    knickt (Kehlen), eine Zelle breit, nah an den gewählten Flächen; der Versatz zur Spitze des
    V zwischen den Zellen."""
    zz = np.where(np.isfinite(z), z, np.nan)
    werte = []
    for di, dj in RICHTUNGEN:
        abstand = schritt * math.hypot(di, dj)
        k = (_verschoben(zz, di, dj) + _verschoben(zz, -di, -dj) - 2.0 * zz) / abstand
        werte.append(np.where(np.isnan(k), -np.inf, k))
    werte = np.array(werte)
    richtung = np.argmax(werte, axis=0)
    beste = np.take_along_axis(werte, richtung[None], axis=0)[0]
    vor = np.full(z.shape, -np.inf)
    zurueck = np.full(z.shape, -np.inf)
    for k, (di, dj) in enumerate(RICHTUNGEN):
        hier = richtung == k
        vor = np.where(hier, np.nan_to_num(_verschoben(werte[k], di, dj), nan=-np.inf), vor)
        zurueck = np.where(
            hier, np.nan_to_num(_verschoben(werte[k], -di, -dj), nan=-np.inf), zurueck
        )
    nah = gewaehlt.copy()
    for _ in range(2):
        breiter = nah.copy()
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                breiter |= np.nan_to_num(_verschoben(nah.astype(float), di, dj), nan=0.0) > 0.5
        nah = breiter
    maske = (beste > KNICK) & (beste >= zurueck) & (beste > vor) & nah
    # Die Spitze des V: zwischen den Zellen, nach den Werten der Nachbarn.
    plus, minus = np.maximum(vor, 0.0), np.maximum(zurueck, 0.0)
    t = np.where(maske, (plus - minus) / np.maximum(beste + plus + minus, 1e-12), 0.0)
    d = np.array(RICHTUNGEN, dtype=float)[richtung]
    return maske, d * t[..., None]


def _linien(maske):
    """[(Zellen [(i, j)], geschlossen)] – die Knickzellen zu Linien verkettet: von einem Ende
    (oder irgendwo im Ring) aus immer zur Nachbarzelle, die am wenigsten abbiegt."""
    rest = set(zip(*np.nonzero(maske), strict=True))
    nachbarn = [(di, dj) for di in (-1, 0, 1) for dj in (-1, 0, 1) if di or dj]

    def grad(c):
        return sum((c[0] + di, c[1] + dj) in rest for di, dj in nachbarn)

    ergebnis = []
    while rest:
        start = min(rest, key=lambda c: (grad(c) != 1, c))
        zug = [start]
        rest.discard(start)
        richtung = None
        while True:
            jetzt = zug[-1]
            frei = [(di, dj) for di, dj in nachbarn if (jetzt[0] + di, jetzt[1] + dj) in rest]
            if not frei:
                break
            if richtung is None:
                wahl = min(frei, key=lambda d: (abs(d[0]) + abs(d[1]), d))
            else:
                wahl = max(
                    frei,
                    key=lambda d: (d[0] * richtung[0] + d[1] * richtung[1]) / math.hypot(*d),
                )
            richtung = wahl
            naechste = (jetzt[0] + wahl[0], jetzt[1] + wahl[1])
            zug.append(naechste)
            rest.discard(naechste)
        geschlossen = (
            len(zug) > 8 and max(abs(zug[-1][0] - zug[0][0]), abs(zug[-1][1] - zug[0][1])) <= 1
        )
        ergebnis.append((zug, geschlossen))
    # Wo der Knick schräg durchs Raster läuft, ist er stellenweise zwei Zellen breit: Die zweite
    # Zelle wird ein kurzes Stück neben der Linie – es fällt weg, wenn es fast ganz neben einer
    # längeren liegt.
    ergebnis.sort(key=lambda linie: -len(linie[0]))
    belegt = set()
    behalten = []
    for zug, geschlossen in ergebnis:
        neben = sum(
            any((c[0] + di, c[1] + dj) in belegt for di in range(-2, 3) for dj in range(-2, 3))
            for c in zug
        )
        if neben > len(zug) / 2:
            continue
        behalten.append((zug, geschlossen))
        belegt.update(zug)
    return behalten


def _geglaettet(punkte, geschlossen):
    """Gleitender Mittelwert über GLAETTEN Punkte je Seite – an offenen Enden kürzer."""
    n = len(punkte)
    if n < 3:
        return punkte
    ergebnis = np.empty_like(punkte)
    for k in range(n):
        if geschlossen:
            fenster = [(k + m) % n for m in range(-GLAETTEN, GLAETTEN + 1)]
        else:
            breite = min(GLAETTEN, k, n - 1 - k)
            fenster = range(k - breite, k + breite + 1)
        ergebnis[k] = punkte[list(fenster)].mean(axis=0)
    return ergebnis


def _dichter(punkte, geschlossen, abstand):
    """Die Punkte so ergänzt, dass keine zwei weiter als `abstand` auseinanderliegen."""
    zug = np.vstack([punkte, punkte[:1]]) if geschlossen else punkte
    ergebnis = [zug[0]]
    for a, b in zip(zug[:-1], zug[1:], strict=True):
        teile = max(1, int(math.ceil(math.hypot(*(b - a)) / abstand)))
        for k in range(1, teile + 1):
            ergebnis.append(a + (b - a) * k / teile)
    return np.array(ergebnis)


def _kern_netz_fuer(netz):
    """Bereitet `netz` einmal für wiederholte Rust-Kern-Abfragen (`huellflaeche_stellungen` mit
    phi=0: a=x, u=z+hub, v=y) auf – gibt (punkte_auv, dreiecke, schluessel, hub) oder None zurück.
    """
    if not kern.an() or not len(netz.punkte):
        return None
    punkte = netz.punkte
    z = punkte[:, 2]
    hub = hf._UEBER_NULL - float(z.min()) if z.min() <= 0.0 else 0.0
    punkte_auv = np.column_stack([punkte[:, 0], z + hub, punkte[:, 1]])
    p_c, d_c, schluessel = kern.netz_fuer_stellungen(punkte_auv, netz.dreiecke)
    return (p_c, d_c, schluessel, hub)


def huelle_an(netz, form, x, y, _kern_netz=None):
    """Die Hüllfläche (so tief darf die Spitze) an den Punkten (x, y) – genau, nicht aus dem
    Raster; KEIN_TREFFER, wo der Fräser das Teil nicht trifft. Läuft im Rust-Kern
    (`kern.huellflaeche_stellungen` bei phi = 0) mit Python-Rückfall."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if not len(x):
        return np.empty(0, dtype=float)
    if kern.an() and len(netz.punkte):
        vorbereitet = _kern_netz if _kern_netz is not None else _kern_netz_fuer(netz)
        if vorbereitet is not None:
            p_c, d_c, schluessel, hub = vorbereitet
            phi = np.zeros(len(x), dtype=float)
            treffer = kern.huellflaeche_stellungen(p_c, d_c, form, phi, y, x, schluessel=schluessel)
            if treffer is not None:
                ergebnis = np.asarray(treffer, dtype=float)
                ok = np.isfinite(ergebnis)
                ergebnis[ok] -= hub
                return ergebnis
    punkte = netz.punkte
    a, quer, z = punkte[:, 0], punkte[:, 1], punkte[:, 2]
    hub = hf._UEBER_NULL - float(z.min()) if len(z) and z.min() <= 0.0 else 0.0
    hoehe = z + hub
    kanten = vh._kanten(netz.dreiecke)
    ergebnis = np.full(len(x), hf.KEIN_TREFFER)
    for k, (px, py) in enumerate(zip(x, y, strict=True)):
        uhren.atmen()  # nur in uhren.atmend() (Anlegen): das Fenster zeichnet neu
        spalte = np.full(1, hf.KEIN_TREFFER)
        vh._form_treffen(
            spalte, a, hoehe, quer - float(py), kanten, netz.dreiecke, form, float(px), 1.0
        )
        if np.isfinite(spalte[0]):
            ergebnis[k] = spalte[0] - hub
    return ergebnis


def _vereinfacht3d(punkte):
    """Douglas-Peucker im Raum mit TOLERANZ_GERADE – die Indizes, die bleiben. Nutzt den
    Rust-Kern (`kern.punkte_vereinfachen`, Rechnung 28) mit Python-Rückfall."""
    n = len(punkte)
    if n <= 2:
        return list(range(n))
    if kern.an():
        bleibt = kern.punkte_vereinfachen(
            np.asarray(punkte, dtype=np.float64), TOLERANZ_GERADE, 1e-12
        )
        if bleibt is not None:
            return list(np.flatnonzero(bleibt))
    behalten = np.zeros(n, dtype=bool)
    behalten[0] = behalten[-1] = True
    stapel = [(0, n - 1)]
    while stapel:
        i, j = stapel.pop()
        if j - i < 2:
            continue
        p, q = punkte[i], punkte[j]
        d = q - p
        laenge = float(np.linalg.norm(d))
        innen = punkte[i + 1 : j]
        if laenge < 1e-12:
            abstand = np.linalg.norm(innen - p, axis=1)
        else:
            abstand = np.linalg.norm(np.cross(innen - p, d), axis=1) / laenge
        k = int(np.argmax(abstand))
        if abstand[k] > TOLERANZ_GERADE:
            m = i + 1 + k
            behalten[m] = True
            stapel.append((i, m))
            stapel.append((m, j))
    return list(np.flatnonzero(behalten))


def _quer(punkte, geschlossen):
    """(n, 2) – the unit normals of the line `punkte` in the plane, left of its direction."""
    zug = np.vstack([punkte[-1:], punkte, punkte[:1]]) if geschlossen else punkte
    tangente = np.gradient(zug, axis=0)
    if geschlossen:
        tangente = tangente[1:-1]
    laenge = np.hypot(tangente[:, 0], tangente[:, 1])
    laenge[laenge < 1e-12] = 1.0
    return np.column_stack([-tangente[:, 1], tangente[:, 0]]) / laenge[:, None]


def _an_die_wand(xy, geschlossen, schritt, huelle):
    """(points, directions) – the line `xy` moved to just in front of a vertical wall next to it:
    There the envelope `huelle`(x, y) jumps from the floor to the top edge of the wall. The jump is
    searched across the line (WAND_SUCHEN raster steps to both sides) by halving towards the larger
    rise. `directions`: per point the unit vector towards the wall, (0, 0) where there is none –
    those points stay as they are (a smooth corner, the foot of a dome)."""
    normale = _quer(xy, geschlossen)
    weit = WAND_SUCHEN * schritt
    links = huelle(*(xy + normale * weit).T)
    rechts = huelle(*(xy - normale * weit).T)
    gilt = np.isfinite(links) & np.isfinite(rechts)
    hinauf = normale * np.where(links >= rechts, 1.0, -1.0)[:, None]
    von, bis = np.full(len(xy), -weit), np.full(len(xy), weit)
    z_von = np.where(gilt, np.minimum(links, rechts), 0.0)
    z_bis = np.where(gilt, np.maximum(links, rechts), 0.0)
    for _ in range(WAND_HALBIEREN):
        mitte = 0.5 * (von + bis)
        z_mitte = huelle(*(xy + hinauf * mitte[:, None]).T)
        gilt &= np.isfinite(z_mitte)
        z_mitte = np.where(gilt, z_mitte, 0.0)
        oben = z_bis - z_mitte >= z_mitte - z_von  # the larger rise is in the upper half
        von, z_von = np.where(oben, mitte, von), np.where(oben, z_mitte, z_von)
        bis, z_bis = np.where(oben, bis, mitte), np.where(oben, z_bis, z_mitte)
    wand = gilt & (z_bis - z_von > math.tan(math.radians(WAND_STEIL)) * (bis - von))
    neu = np.where(wand[:, None], xy + hinauf * (von - WAND_LUFT)[:, None], xy)
    if geschlossen and len(xy) > 1 and np.allclose(xy[0], xy[-1]):
        neu[-1], wand[-1], hinauf[-1] = neu[0], wand[0], hinauf[0]
    return neu, np.where(wand[:, None], hinauf, 0.0)


def _auf_den_bogen(xy, zur_wand, huelle, anteil=0.5):
    """The line `xy` in front of a wall (from _an_die_wand) moved back to the middle of a fillet at
    its foot: There the cutter rolls on a narrow strip, its envelope rising from the slope of the
    floor to upright – to `anteil` of that angle, at most WAND_BOGEN mm back. Without a fillet
    larger than the cutter it stays at the wall."""
    wand = np.any(zur_wand != 0.0, axis=1)
    if not wand.any():
        return xy
    p, d = xy[wand], zur_wand[wand]
    kurz = 0.004  # mm – so close together the slope is measured

    def steigung(t):
        """The angle of the envelope `t` mm in front of the line, towards the wall."""
        hier = huelle(*(p - d * (t + kurz)[:, None]).T)
        dort = huelle(*(p - d * t[:, None]).T)
        with np.errstate(invalid="ignore"):
            return np.nan_to_num(np.arctan((dort - hier) / kurz), nan=0.0)

    weit = np.full(len(p), WAND_BOGEN)
    fern = steigung(weit)
    ziel = fern + (0.5 * math.pi - fern) * anteil
    von, bis = np.zeros(len(p)), weit
    for _ in range(WAND_HALBIEREN):
        mitte = 0.5 * (von + bis)
        steil = steigung(mitte) >= ziel
        von, bis = np.where(steil, mitte, von), np.where(steil, bis, mitte)
    neu = xy.copy()
    neu[wand] = p - d * np.where(von > 0.0, bis, 0.0)[:, None]
    return neu


def _dicht_geprueft(raum, huelle, aufmass):
    """(points every PRUEF_SCHRITT mm along the path `raum`, the envelope there with the allowance,
    the number of the piece each point lies on)."""
    d = np.diff(raum, axis=0)
    teile = np.maximum(1, np.ceil(np.hypot(d[:, 0], d[:, 1]) / PRUEF_SCHRITT).astype(int))
    stueck = np.repeat(np.arange(len(d)), teile)
    k = np.arange(len(stueck)) - np.repeat(np.cumsum(teile) - teile, teile)
    fein = raum[stueck] + d[stueck] * (k / teile[stueck])[:, None]
    fein = np.vstack([fein, raum[-1:]])
    return fein, huelle(fein[:, 0], fein[:, 1]) + aufmass, np.append(stueck, max(len(d) - 1, 0))


def _schneidet_ein(raum, huelle, aufmass):
    """The numbers of the straight pieces of the path `raum` that dip below the envelope by more
    than EINSCHNITT somewhere or run across a jump of it. On a steep flank the TOLERANZ_GERADE of
    the simplified path is a multiple of that in z: What the envelope allows that far to the side
    does not count – except at a wall."""
    if len(raum) < 2:
        return np.empty(0, dtype=int)
    fein, unter, stueck = _dicht_geprueft(raum, huelle, aufmass)
    with np.errstate(invalid="ignore"):
        k = np.flatnonzero(np.isfinite(unter) & (unter - fein[:, 2] > EINSCHNITT))
        # From the floor onto the wall within one step: both ends lie on the envelope.
        spruenge = stueck[:-1][np.abs(np.diff(unter)) > SPRUNG]
    if not len(k):
        return np.unique(spruenge)
    winkel = np.arange(8) * math.pi / 4
    x = fein[k, 0] + TOLERANZ_GERADE * np.cos(winkel)[:, None]
    y = fein[k, 1] + TOLERANZ_GERADE * np.sin(winkel)[:, None]
    ringsum = huelle(x.ravel(), y.ravel()).reshape(x.shape).min(axis=0) + aufmass
    wand = unter[k] - ringsum > math.tan(math.radians(WAND_STEIL)) * TOLERANZ_GERADE  # no slope
    tief = stueck[k[wand | (ringsum - fein[k, 2] > EINSCHNITT)]]
    return np.unique(np.concatenate([tief, spruenge]))


def _stuecke(xy, geschlossen, huelle, aufmass, zur_wand=None):
    """[(points (n, 3), closed)] – the line `xy` on the envelope, simplified, nowhere more than
    EINSCHNITT below it between two points. Where a straight move still cuts in, the points in
    front of a wall (`zur_wand`, from _an_die_wand) move back a little; where that does not help,
    the line follows the envelope densely and ends at a jump instead of running through it. Empty
    where the cutter does not touch the part somewhere."""
    for zurueck in (*WAND_ZURUECK, None):
        z = huelle(xy[:, 0], xy[:, 1])
        if not np.all(np.isfinite(z)):
            return []
        raum = np.column_stack([xy, z + aufmass])
        bleibt = np.asarray(_vereinfacht3d(raum), dtype=int)
        schlecht = _schneidet_ein(raum[bleibt], huelle, aufmass)
        if not len(schlecht):
            return [(raum[bleibt], geschlossen)]
        if zurueck is None or zur_wand is None:
            break
        ruecken = np.zeros(len(xy), dtype=bool)
        for k in schlecht:
            ruecken[max(bleibt[k] - 1, 0) : bleibt[k + 1] + 2] = True
        if geschlossen and (ruecken[0] or ruecken[-1]):
            ruecken[0] = ruecken[-1] = True
        xy = xy - zur_wand * (zurueck * ruecken)[:, None]
    return _geteilt(raum, geschlossen, huelle, aufmass)


def _geteilt(raum, geschlossen, huelle, aufmass):
    """_stuecke where the line runs across an edge or a jump: every PRUEF_SCHRITT mm on the
    envelope, cut where it jumps; pieces shorter than MINDESTLAENGE are dropped."""
    fein, unter, _stueck = _dicht_geprueft(raum, huelle, aufmass)
    fein[:, 2] = unter
    with np.errstate(invalid="ignore"):
        schnitte = np.flatnonzero(~(np.abs(np.diff(unter)) <= SPRUNG)) + 1
    teile = np.split(fein, schnitte)
    if geschlossen and len(schnitte):  # the ring goes on across its start
        teile = [np.vstack([teile[-1][:-1], teile[0]]), *teile[1:-1]]
        geschlossen = False
    ergebnis = []
    for teil in teile:
        weg = float(np.sum(np.hypot(*np.diff(teil[:, :2], axis=0).T))) if len(teil) > 1 else 0.0
        if weg < MINDESTLAENGE or not np.all(np.isfinite(teil[:, 2])):
            continue
        kurz = teil[_vereinfacht3d(teil)]
        ergebnis.append((teil if len(_schneidet_ein(kurz, huelle, aufmass)) else kurz, geschlossen))
    return ergebnis


def linienzuege(z, nah, xs, ys, huelle, ohne=None):
    """(points every ABSTAND mm, directions to the wall, closed) per corner of the envelope `z` in
    the raster `xs`, `ys`, near the places `nah`, not at `ohne` – at a vertical wall just in front
    of it (_an_die_wand)."""
    schritt = float(xs[1] - xs[0])
    maske, versatz = knicke(z, nah, schritt)
    if ohne is not None:
        maske &= ~ohne
    for zellen, geschlossen in _linien(maske):
        i = np.array([c[0] for c in zellen])
        j = np.array([c[1] for c in zellen])
        xy = np.column_stack(
            [xs[i] + versatz[i, j, 0] * schritt, ys[j] + versatz[i, j, 1] * schritt]
        )
        xy = _geglaettet(xy, geschlossen)
        laenge = float(np.sum(np.hypot(*np.diff(xy, axis=0).T)))
        if laenge < MINDESTLAENGE:
            continue
        dicht, zur_wand = _an_die_wand(
            _dichter(xy, geschlossen, ABSTAND), geschlossen, schritt, huelle
        )
        yield dicht, zur_wand, geschlossen


def planen(form_teil, namen, werte, toleranz=TOLERANZ_NETZ):
    """Die Bahn „Bleistift“ (Bleistiftbahn) an den Kehlen der Freiformflächen `namen` von
    `form_teil`. ValueError mit einem Satz, wenn es nicht geht."""
    from . import rundung_bahn as rb
    from . import vierachs_flaechen as vf

    w = werte
    if w.form is None or w.form.radius <= 0:
        raise ValueError(tr("bs.fehler.form"))
    flaechen = sb.freiformflaechen(form_teil, namen)
    if not flaechen:
        raise ValueError(tr("s3.fehler.keine"))
    box = None
    for nummer in vf.nummern(flaechen):
        bb = ft.flaeche(form_teil, nummer).BoundBox
        teil = (bb.XMin, bb.XMax, bb.YMin, bb.YMax)
        box = (
            teil
            if box is None
            else (
                min(box[0], teil[0]),
                max(box[1], teil[1]),
                min(box[2], teil[2]),
                max(box[3], teil[3]),
            )
        )
    netz_alle, netz_rest, _gewaehlt = sb._netze(form_teil, flaechen, toleranz)
    aufmass = max(w.aufmass, 0.0)
    geformt = w.form.mit_aufmass(aufmass)
    raster = sb._raster(netz_alle, netz_rest, geformt, box, w)
    kern_netz = _kern_netz_fuer(netz_alle)

    def huelle(x, y):
        return huelle_an(netz_alle, geformt, x, y, kern_netz)

    linien = []  # je Kehle die Bahnen in ihrer Reihenfolge: [(raum, geschlossen), …]
    seitlich = w.seitlich if w.seitlich > 0 else sb.zeilenabstand(w.form, GRATHOEHE)

    def dazu(dicht, geschlossen, bahnen):
        if w.bahnen > 0 and len(dicht) > 2:
            z = huelle(dicht[:, 0], dicht[:, 1])
            seiten = [
                _daneben(dicht, z, geschlossen, s, seitlich, w.bahnen, huelle, aufmass)
                for s in (1.0, -1.0)
            ]
            neben = []
            for k in range(w.bahnen - 1, -1, -1):  # von außen zur Kehle
                for seite in seiten:
                    if k < len(seite):
                        neben.extend(seite[k])
            bahnen = neben + bahnen
        linien.append(bahnen)

    enge = rb.rundungen(form_teil, flaechen, netz_alle, w.form, aufmass)
    ohne = rb.nah(enge, raster.xs, raster.ys, w.form, aufmass) if enge else None
    for dicht, zur_wand, geschlossen in linienzuege(
        raster.z, raster.gewaehlt, raster.xs, raster.ys, huelle, ohne
    ):
        if w.bahnen <= 0:  # with passes beside it the line stays at the wall, they do the rest
            dicht = _auf_den_bogen(dicht, zur_wand, huelle)
        bahnen = _stuecke(dicht, geschlossen, huelle, aufmass, zur_wand)
        if bahnen:
            dazu(dicht, geschlossen, bahnen)
    anteil = 1.0 if w.bahnen > 0 else 0.5
    for gruppe in rb.zuege(enge, huelle, w.form, aufmass, toleranz, anteil):
        for zug in gruppe:
            dazu(zug.xy, zug.geschlossen, zug.bahnen)
    gefahren = [bahn for gruppe in linien for bahn in gruppe]
    rundung = rb.rest(enge, gefahren, huelle, w.form, aufmass, toleranz)
    if not linien:
        if rundung is not None:
            raise rb.zu_eng(rundung)
        raise ValueError(tr("bs.fehler.keine_kehle"))
    # Ein kurzer Hub nur zwischen den Bahnen nebeneinander – weiter weg (die Stücke einer
    # geteilten Kehle) über das Rohteil.
    nah = 2.0 * ((w.bahnen + 1) * seitlich + w.form.radius)
    bahn = _fahren(linien, w, netz_alle, geformt, aufmass, kern_netz, nah)
    bahn.rundung = rundung
    return bahn


def _daneben(dicht, z, geschlossen, seite, seitlich, anzahl, huelle, aufmass):
    """Die Bahnen neben einer Kehle auf einer Seite (`seite` +1: links der Laufrichtung, −1:
    rechts): je Bahn ihre Stücke [(Punkte (n, 3), geschlossen)] (_stuecke), von innen nach außen,
    höchstens `anzahl`. Quer zur Linie (in der Ebene) so weit, dass die nächste Bahn im Raum
    `seitlich` neben der vorigen liegt – an einer steilen Seite quer weniger weit (ein Schritt mit
    dem Höhenunterschied, dann nachgerechnet). Eine Bahn, an der der Fräser irgendwo nichts
    trifft, beendet die Seite. Wo die nächste Bahn über einen Sprung der Hüllfläche läge – oben auf
    einer senkrechten Wand –, endet die Seite an dieser Stelle."""
    normale = _quer(dicht, geschlossen) * seite
    weit = np.zeros(len(dicht))
    z_vorher = np.asarray(z, dtype=float)
    frei = np.ones(len(dicht), dtype=bool)
    ergebnis = []
    for _k in range(anzahl):
        versuch = weit + seitlich
        z_versuch = huelle(*(dicht + normale * versuch[:, None]).T)
        if not np.all(np.isfinite(z_versuch)):
            break
        # Im Raum soll die Bahn `seitlich` neben der vorigen liegen: quer nur so weit, wie es
        # bei diesem Anstieg dafür reicht.
        dz = z_versuch - z_vorher
        vorher = weit
        weit = weit + seitlich * seitlich / np.sqrt(seitlich * seitlich + dz * dz)
        xy = _geglaettet(dicht + normale * weit[:, None], geschlossen)
        z_neu = huelle(xy[:, 0], xy[:, 1])  # genau dort, wo die Bahn liegt
        if not np.all(np.isfinite(z_neu)):
            break
        # Vor einem Sprung wird der Schritt winzig, dahinter riesig: Dort ist die Wand.
        schritt = np.hypot(weit - vorher, z_neu - z_vorher) / seitlich
        frei &= (schritt <= WAND_SCHRITT) & (schritt >= 1.0 / WAND_SCHRITT)
        if not frei.any():
            break
        ergebnis.append(
            [
                stueck
                for lauf, zu in _laeufe(xy, frei, geschlossen)
                for stueck in _stuecke(lauf, zu, huelle, aufmass)
            ]
        )
        z_vorher = z_neu
    return ergebnis


def _laeufe(xy, frei, geschlossen):
    """[(points, closed)] – the runs of the line `xy` where `frei` holds, at least MINDESTLAENGE
    long; the whole line where it holds everywhere."""
    if frei.all():
        return [(xy, geschlossen)]
    if geschlossen:
        k = int(np.flatnonzero(~frei)[0])
        xy, frei = np.roll(xy, -k, axis=0), np.roll(frei, -k)
    grenzen = np.flatnonzero(np.diff(frei.astype(int))) + 1
    laeufe = [
        teil
        for teil, gilt in zip(np.split(xy, grenzen), np.split(frei, grenzen), strict=True)
        if gilt[0] and len(teil) > 1
    ]
    return [
        (teil, False)
        for teil in laeufe
        if float(np.sum(np.hypot(*np.diff(teil, axis=0).T))) >= MINDESTLAENGE
    ]


def _hub(von, nach, w, netz, form, aufmass, kern_netz=None):
    """Wie hoch der kurze Hub zwischen zwei Bahnen einer Kehle geht: SICHERHEIT über dem
    Höheren der beiden Enden und der Hüllfläche dazwischen (alle HUB_SCHRITT mm, mindestens
    fünf Stellen)."""
    weit = math.hypot(nach[0] - von[0], nach[1] - von[1])
    t = np.linspace(0.0, 1.0, max(5, int(math.ceil(weit / HUB_SCHRITT)) + 1))
    x = von[0] + (nach[0] - von[0]) * t
    y = von[1] + (nach[1] - von[1]) * t
    unter = huelle_an(netz, form, x, y, kern_netz)
    hoechstes = (
        float(np.max(unter[np.isfinite(unter)])) + aufmass if np.isfinite(unter).any() else w.oben
    )
    return min(w.sicher, max(hoechstes, von[2], nach[2]) + w.sicherheit)


def _fahren(linien, w, netz=None, form=None, aufmass=0.0, kern_netz=None, nah=math.inf):
    """Die Kehlen abfahren, die nächste zuerst; je Kehle ihre Bahnen der Reihe nach (von außen
    zur Kehle), dazwischen ein kurzer Hub (weiter als `nah` mm: über das Rohteil), die nächste
    Bahn vom näheren Ende."""
    knapp = min(w.sicher, w.oben + w.sicherheit)
    offen = list(linien)
    ort = None
    punkte = []
    laenge = 0.0
    z_min = math.inf
    ringe = 0
    zaehlen = sum(len(gruppe) for gruppe in linien)
    while offen:
        if ort is None:
            k, umkehren, beginn = 0, False, 0
        else:
            beste = None
            for n, gruppe in enumerate(offen):
                raum, geschlossen = gruppe[0]
                abstand = np.hypot(raum[:, 0] - ort[0], raum[:, 1] - ort[1])
                if geschlossen:
                    m = int(np.argmin(abstand))
                    kandidat = (float(abstand[m]), n, False, m)
                else:
                    kandidat = min(
                        (float(abstand[0]), n, False, 0), (float(abstand[-1]), n, True, 0)
                    )
                if beste is None or kandidat < beste:
                    beste = kandidat
            _, k, umkehren, beginn = beste
        gruppe = offen.pop(k)
        for nummer, (raum, geschlossen) in enumerate(gruppe):
            if (
                nummer
            ):  # die nächste Bahn derselben Kehle: vom näheren Ende bzw. der nächsten Stelle
                abstand = np.hypot(raum[:, 0] - ort[0], raum[:, 1] - ort[1])
                beginn = int(np.argmin(abstand)) if geschlossen else 0
                umkehren = not geschlossen and abstand[-1] < abstand[0]
            if geschlossen:
                gerollt = np.roll(raum, -beginn, axis=0)
                raum = np.vstack([gerollt, gerollt[:1]])
                ringe += 1
            elif umkehren:
                raum = raum[::-1]
            x0, y0, z0 = (float(v) for v in raum[0])
            if nummer and math.hypot(x0 - ort[0], y0 - ort[1]) <= nah:
                letzter = punkte[-1]
                hoch = _hub(
                    (letzter.x, letzter.y, letzter.z),
                    (x0, y0, z0),
                    w,
                    netz,
                    form,
                    aufmass,
                    kern_netz,
                )
                punkte.append(bn.Punkt(True, letzter.x, letzter.y, hoch))
                punkte.append(bn.Punkt(True, x0, y0, hoch))
            else:
                if nummer:
                    punkte.append(bn.Punkt(True, punkte[-1].x, punkte[-1].y, knapp))
                punkte.append(bn.Punkt(True, x0, y0, w.sicher if ort is None else knapp))
                punkte.append(bn.Punkt(True, x0, y0, z0 + w.sicherheit))
            punkte.append(bn.Punkt(False, x0, y0, z0, True))
            for x, y, z in raum[1:]:
                punkt = bn.Punkt(False, float(x), float(y), float(z))
                laenge += bn.weg(punkte[-1], punkt)
                punkte.append(punkt)
            z_min = min(z_min, float(raum[:, 2].min()))
            ort = (punkte[-1].x, punkte[-1].y)
        letzter = punkte[-1]
        punkte.append(bn.Punkt(True, letzter.x, letzter.y, knapp))
    punkte.append(bn.Punkt(True, punkte[-1].x, punkte[-1].y, w.sicher))
    zeit = bn.zeit(punkte, w.vorschub if w.vorschub > 0 else 1000.0, w.eintauchen or None)
    return Bleistiftbahn(punkte, len(linien), laenge, zeit, z_min, ringe, zaehlen)
