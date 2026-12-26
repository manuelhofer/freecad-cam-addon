# SPDX-License-Identifier: LGPL-2.1-or-later
"""Fillets with (nearly) the radius of the cutter – for „3D-Schlichten“ and „Bleistift“.

In the workshop the ball usually has the radius of the bottom fillet of a pocket: one pass along
the corner finishes it. In the raster of the envelope that fillet is invisible: Floor and wall
hold the ball, the selected fillet nowhere determines its height (schlichten3d_bahn._raster,
`gewaehlt`) – up to 0.464.0 3D finishing said „nothing to mill“ and the assistant took the block
for done, the pencil found no corner. The same with a ball that is a little smaller (the strip it
rolls on is narrower than the raster) or too large (material stays).

- **Which faces** (rundungen): concave ones whose smallest radius is at most MEHR above the corner
  radius of the cutter, seen from above. Measured on points of the face with their normals, not
  from the type of the surface.
- **Where the cutter belongs to them** (kehlen): For every point the place of the tip at which the
  cutter touches the face there. Near these places the kinks of the envelope are linked to lines
  like those of the pencil. A face counts when the cutter cannot touch it at all or only right
  beside such a line – otherwise the rows of the 3D finishing get there.
- **What stays** (_rest): the distance of the points to the cutter on its path. A ball larger than
  the fillet leaves more than REST in it: Rundungsrest says how much and which radius fits.

Bodies from an STL have no faces with a radius: nothing here for them. Runs without a GUI.
"""

import math
from dataclasses import dataclass

import numpy as np

from . import bleistift_bahn as bb
from . import formteile as ft
from . import fraeserform as ff
from . import schlichten3d_bahn as sb
from .sprache import tr

# mm – a fillet up to this much larger than the cutter is finished along its corner: The strip the
# cutter rolls on is that wide, the raster of the preview (0.5 mm) may miss it
MEHR = 0.6
EIN_ZUG = 0.05  # mm – up to this much larger one pass is enough (it leaves 0.3 times as much)
REST = 0.05  # mm – more than this left in the fillet: the cutter is too large for it
PROBE = 0.5  # mm – the points on a face are about this far apart along the fillet
PROBEN_QUER = 9  # at least so many points across
PROBEN_HOECHSTENS = 600  # per direction
SICHTBAR = 0.05  # mm – a point is seen from above if the part is at most this much higher there
ERREICHT = 0.02  # mm – the envelope may lie this far above the place of the tip that touches
ANTEIL = 0.9  # so many of the points of a face have to belong to the corner


@dataclass
class Rundung:
    """A concave selected face with (nearly) the radius of the cutter or a smaller one."""

    name: str
    radius: float  # mm – its smallest concave radius
    punkte: np.ndarray  # (n, 3) on the face
    normalen: np.ndarray  # (n, 3) outward
    reihe: np.ndarray  # (n,) the number of the cross-section a point belongs to
    abstand: float  # mm – so far apart are the cross-sections
    spitzen: np.ndarray = None  # (n, 3) the tip of the cutter touching the face at the point


@dataclass
class Rundungsrest:
    """Material that stays in a fillet because the cutter is too large for it."""

    rest: float  # mm, perpendicular to the face
    passend: float  # mm – the largest corner radius that fits (less the allowance)
    # Where a cutter that fits would run – like schlichten3d_bahn.Unterkante, for
    # empfehlung.unterkante_vorschlag (do neck, shank and holder stay clear there?).
    stellen: object = None
    schritt: float = 0.0
    boden: float = 0.0

    @property
    def hoehe(self):
        return self.rest


def _werte(rundung):
    from . import einheiten

    return {
        "rest": einheiten.text(rundung.rest, einheiten.LAENGE, 2),
        "radius": einheiten.text(rundung.passend, einheiten.LAENGE, 2),
    }


def satz(rundung):
    """What stays in the fillet and which radius fits, as a sentence."""
    return tr("rb.rest", **_werte(rundung))


def zu_eng(rundung):
    """ValueError: The cutter does not get into any of the selected fillets – `daten` for the
    recommendation of the assistant, like the other errors of a preview."""
    fehler = ValueError(tr("rb.fehler.zu_eng", **_werte(rundung)))
    fehler.daten = {"rundung": rundung}
    return fehler


def eckenradius(form):
    """(corner radius, radius of the flat part inside it) of a cutter – (0, …) with a sharp corner."""
    if form.kugel > 0:
        return (float(form.radius) if form.nur_kugel else float(form.kugel)), 0.0
    letztes = form.stuecke[-1]
    radius = float(letztes.radius) if letztes.art == ff.BOGEN else 0.0
    return radius, max(float(form.radius) - radius, 0.0)


def _gitter(flaeche, nu, nv):
    """(points, normals), each (nu, nv, 3) – nan outside the trimmed face."""
    u0, u1, v0, v1 = flaeche.ParameterRange
    punkte = np.full((nu, nv, 3), np.nan)
    normalen = np.full((nu, nv, 3), np.nan)
    for i, u in enumerate(u0 + (u1 - u0) * (np.arange(nu) + 0.5) / nu):
        for j, v in enumerate(v0 + (v1 - v0) * (np.arange(nv) + 0.5) / nv):
            if flaeche.isPartOfDomain(float(u), float(v)):
                punkte[i, j] = tuple(flaeche.valueAt(float(u), float(v)))
                normalen[i, j] = tuple(flaeche.normalAt(float(u), float(v)))
    return punkte, normalen


def _hohle_radien(punkte, normalen, achse):
    """The concave radii between neighbours along `achse` (inf where it is flat or convex): On a
    circle the normals of two points differ by chord ÷ radius, against the chord when hollow."""
    dp, dn = np.diff(punkte, axis=achse), np.diff(normalen, axis=achse)
    quer = -np.sum(dp * dn, axis=2)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(quer > 1e-9, np.sum(dp * dp, axis=2) / quer, np.inf)


def rundungen(form_teil, flaechen, netz, form, aufmass):
    """[Rundung] – the faces `flaechen` that are hollow with at most MEHR more than the corner
    radius of `form` (made larger by `aufmass`) and seen from above. `netz`: the whole part."""
    from . import stl_teil
    from . import vierachs_flaechen as vf

    radius, innen = eckenradius(form)
    if radius <= 0 or stl_teil.daten(form_teil) is not None:
        return []
    radius += aufmass
    spitze, kern_netz = ff.kugel(0.01), None
    ergebnis = []
    for name, nummer in zip(flaechen, vf.nummern(flaechen), strict=True):
        flaeche = ft.flaeche(form_teil, nummer)
        try:
            grob = _gitter(flaeche, 7, 7)
        except Exception:  # noqa: BLE001 – OCC: no parameters
            continue
        eng = [float(np.min(_hohle_radien(*grob, achse))) for achse in (0, 1)]
        quer = 0 if eng[0] <= eng[1] else 1  # the direction across the fillet
        if eng[quer] > radius + MEHR:
            continue
        laengs = np.nansum(np.linalg.norm(np.diff(grob[0], axis=1 - quer), axis=2), axis=1 - quer)
        weit = float(np.max(laengs)) * 7 / 6
        n = [PROBEN_QUER, PROBEN_QUER]
        n[1 - quer] = int(min(max(math.ceil(weit / PROBE), PROBEN_QUER), PROBEN_HOECHSTENS))
        punkte, normalen = _gitter(flaeche, *n)
        abstand = weit / n[1 - quer]
        eng = float(np.min(_hohle_radien(punkte, normalen, quer)))
        if eng > radius + MEHR:
            continue
        reihe = np.indices(punkte.shape[:2])[1 - quer]
        gilt = np.isfinite(punkte[:, :, 0]) & (normalen[:, :, 2] > -1e-3)
        p, nn, reihe = punkte[gilt], normalen[gilt], reihe[gilt]
        if not len(p):
            continue
        seitlich = np.hypot(nn[:, 0], nn[:, 1])
        weg = nn[:, :2] / np.maximum(seitlich, 1e-9)[:, None]
        # Seen from above? A little beside a wall, or the wall itself would count.
        if kern_netz is None:
            kern_netz = bb._kern_netz_fuer(netz)
        oben = bb.huelle_an(netz, spitze, *(p[:, :2] + 0.02 * nn[:, :2]).T, kern_netz)
        if np.mean(oben <= p[:, 2] + SICHTBAR) < 0.5:
            continue
        spitzen = np.empty_like(p)
        spitzen[:, :2] = (
            p[:, :2] + weg * (innen + radius * seitlich)[:, None] * (seitlich > 1e-6)[:, None]
        )
        spitzen[:, 2] = p[:, 2] - radius * (1.0 - np.clip(nn[:, 2], 0.0, 1.0))
        ergebnis.append(Rundung(name, eng, p, nn, reihe, abstand, spitzen))
    return ergebnis


def nah(liste, xs, ys):
    """(nx, ny) – the raster points near the places of the tip at which the cutter touches the
    fillets `liste`."""
    maske = np.zeros((len(xs), len(ys)), dtype=bool)
    sx, sy = float(xs[1] - xs[0]), float(ys[1] - ys[0])
    for r in liste:
        i = np.rint((r.spitzen[:, 0] - xs[0]) / sx).astype(int)
        j = np.rint((r.spitzen[:, 1] - ys[0]) / sy).astype(int)
        drin = (i >= 0) & (j >= 0) & (i < len(xs)) & (j < len(ys))
        eine = np.zeros_like(maske)
        eine[i[drin], j[drin]] = True
        weite = 0.75 * max(r.abstand, PROBE) + max(sx, sy)
        maske |= sb._erweitert(eine, weite, sx, sy)
    return maske


def _abstand(punkte, spitzen, form, aufmass):
    """Per point of a face the distance (mm) to the cutter with its tip at the nearest of
    `spitzen` – 0: it touches, more: that much stays."""
    radius, innen = eckenradius(form)
    radius += aufmass
    ergebnis = np.full(len(punkte), np.inf)
    for k in range(0, len(spitzen), 400):  # in pieces: 3600 points × 400 places × 3 are 35 MB
        d = punkte[:, None, :] - spitzen[None, k : k + 400, :]
        quer = np.hypot(d[:, :, 0], d[:, :, 1])
        ecke = np.hypot(quer - innen, d[:, :, 2] - radius) - radius
        weit = np.where(quer <= innen, -d[:, :, 2], ecke)
        ergebnis = np.minimum(ergebnis, np.maximum(weit, 0.0).min(axis=1))
    return ergebnis


def beruehrt(liste, raum, form, aufmass):
    """Does the cutter get to one of the fillets `liste` on the path `raum`? Not so the pieces of a
    line that lie on the rim of the wall next to it – in a sharp upright corner of a pocket."""
    radius = eckenradius(form)[0] + aufmass
    spitzen = _dicht(raum, False) - [0.0, 0.0, aufmass]
    return any(
        _abstand(r.punkte, spitzen, form, aufmass).min() < max(radius - r.radius, 0.0) + MEHR
        for r in liste
    )


def _rest(rundung, spitzen, form, aufmass):
    """What stays in the fillet (mm): across it the most, along it the middle one – at its ends
    (a sharp upright corner of the pocket) no cutter gets in."""
    d = _abstand(rundung.punkte, spitzen, form, aufmass)
    return float(np.median([d[rundung.reihe == k].max() for k in np.unique(rundung.reihe)]))


def _dicht(raum, geschlossen):
    """The path with a point at least every 0.1 mm."""
    zug = np.vstack([raum, raum[:1]]) if geschlossen else raum
    d = np.diff(zug, axis=0)
    teile = np.maximum(1, np.ceil(np.linalg.norm(d, axis=1) / 0.1).astype(int))
    k = np.arange(int(teile.sum())) - np.repeat(np.cumsum(teile) - teile, teile)
    return np.vstack([np.repeat(zug[:-1], teile, axis=0) + np.repeat(d, teile, axis=0)
                      * (k / np.repeat(teile, teile))[:, None], zug[-1:]])  # fmt: skip


def _reste(liste, bahnen, form, aufmass):
    """Per fillet of `liste` what stays in it (mm) with the paths `bahnen` [(points, closed)];
    math.inf where none of them gets near it."""
    if not liste or not bahnen:
        return [math.inf] * len(liste)
    spitzen = np.vstack([_dicht(raum, zu) for raum, zu in bahnen]) - [0.0, 0.0, aufmass]
    weit = 2.0 * float(form.radius) + aufmass
    ergebnis = []
    for r in liste:
        von, bis = r.punkte[:, :2].min(axis=0) - weit, r.punkte[:, :2].max(axis=0) + weit
        nahe = spitzen[np.all((spitzen[:, :2] >= von) & (spitzen[:, :2] <= bis), axis=1)]
        ergebnis.append(_rest(r, nahe, form, aufmass) if len(nahe) else math.inf)
    return ergebnis


def _weit(stellen, linie):
    """Per place of `stellen` the distance (mm, in the plane) to the nearest point of `linie`."""
    ergebnis = np.full(len(stellen), np.inf)
    for k in range(0, len(linie), 500):
        d = stellen[:, None, :] - linie[None, k : k + 500, :]
        ergebnis = np.minimum(ergebnis, np.hypot(d[:, :, 0], d[:, :, 1]).min(axis=1))
    return ergebnis


def rest(liste, bahnen, huelle, form, aufmass, boden=-math.inf):
    """Rundungsrest – or None: the most that stays in one of the fillets `liste` that are smaller
    than the cutter, with the paths `bahnen` [(points, closed)]."""
    radius = eckenradius(form)[0] + aufmass
    enge = [r for r in liste if r.radius < radius - 1e-6]
    reste = _reste(enge, bahnen, form, aufmass)
    for k, r in enumerate(enge):
        if not reste[k] < math.inf:
            # No path there: as much as stays with the cutter as low as it gets at the fillet.
            z = huelle(*r.spitzen[:, :2].T)
            da = np.isfinite(z)
            if da.any():
                reste[k] = _rest(r, np.column_stack([r.spitzen[da, :2], z[da]]), form, aufmass)
    grenze = REST + 0.5 * aufmass  # the allowance bridges the fillet, that is no fault
    enge = [(r, d) for r, d in zip(enge, reste, strict=True) if grenze < d < math.inf]
    if not enge:
        return None
    passend = max(min(r.radius for r, _d in enge) - aufmass, 0.0)
    weg = passend + 0.01  # a hair in front of the wall
    stellen = np.vstack([r.punkte[:, :2] + weg * r.normalen[:, :2] for r, _d in enge])
    return Rundungsrest(max(d for _r, d in enge), passend, stellen, 0.0, float(boden))


def zugehoerig(liste, zuege, huelle, radius, schritt):
    """(per line of `zuege` (bleistift_bahn.linienzuege) the fillets of `liste` that belong to it,
    those that belong to none): The cutter cannot touch them, or only right beside the line."""
    je_zug, ausgelassen = [[] for _ in zuege], []
    spiel = max(1.5 * schritt, MEHR + 0.1)
    for r in liste:
        verdeckt = huelle(*r.spitzen[:, :2].T) > r.spitzen[:, 2] + ERREICHT
        if not zuege:
            if np.mean(verdeckt) >= ANTEIL:
                ausgelassen.append(r)
            continue
        weit = np.array([_weit(r.spitzen[:, :2], xy) for xy, _wand, _zu in zuege])
        if np.mean(verdeckt | (weit.min(axis=0) <= spiel)) < ANTEIL:
            continue  # the rows of the 3D finishing get there
        dran = [
            k
            for k in np.unique(np.argmin(weit, axis=0))
            if np.min(weit[k]) <= max(radius - r.radius, 0.0) + spiel
        ]
        for k in dran:
            je_zug[k].append(r)
        if not dran:
            ausgelassen.append(r)
    return je_zug, ausgelassen


def kehlen(form_teil, flaechen, raster, netz, geformt, form, aufmass, boden=-math.inf, wo=None):
    """(corners [[(points (n, 3), closed), …], …] as bleistift_bahn._fahren runs them,
    Rundungsrest or None) – the passes along the fillets among the faces `flaechen` that the rows
    of the 3D finishing leave out. `raster`(): the raster of the envelope, only computed if there
    is such a fillet. `wo`: a mask in it, only there (rest finishing)."""
    liste = rundungen(form_teil, flaechen, netz, form, aufmass)
    if not liste:
        return [], None
    raster = raster()
    radius = eckenradius(form)[0] + aufmass
    xs, ys = raster.xs, raster.ys
    schritt = max(float(xs[1] - xs[0]), float(ys[1] - ys[0]))
    kern_netz = bb._kern_netz_fuer(netz)

    def huelle(x, y):
        return bb.huelle_an(netz, geformt, x, y, kern_netz)

    zuege = list(bb.linienzuege(raster.roh, nah(liste, xs, ys), xs, ys, huelle))
    if wo is not None:
        zuege = [z for z in zuege if np.mean(raster.bei(wo, *z[0].T)) > 0.5]
        liste = [r for r in liste if np.mean(raster.bei(wo, *r.spitzen[:, :2].T)) > 0.5]
    linien, dabei = [], {}
    je_zug, ausgelassen = zugehoerig(liste, zuege, huelle, radius, schritt)
    for (dicht, zur_wand, geschlossen), eigene in zip(zuege, je_zug, strict=True):
        if not eigene:
            continue
        groesser = max(r.radius for r in eigene) - radius
        gruppe = []
        for anteil in (0.25, 0.75) if groesser > EIN_ZUG else (0.5,):
            xy = bb._auf_den_bogen(dicht, zur_wand, huelle, anteil)
            gruppe.extend(bb._stuecke(xy, geschlossen, huelle, aufmass, zur_wand))
        gruppe = [(raum, zu) for raum, zu in gruppe if beruehrt(eigene, raum, form, aufmass)]
        dabei.update({r.name: r for r in eigene})
        # The cutter does not get in at all (a slot narrower than the ball): no pass in the air.
        if gruppe and min(_reste(eigene, gruppe, form, aufmass)) < radius:
            linien.append(gruppe)
    dabei.update({r.name: r for r in ausgelassen})
    bahnen = [bahn for gruppe in linien for bahn in gruppe]
    return linien, rest(list(dabei.values()), bahnen, huelle, form, aufmass, boden)
