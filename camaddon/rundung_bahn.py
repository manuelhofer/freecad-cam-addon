# SPDX-License-Identifier: LGPL-2.1-or-later
"""Fillets with (nearly) the radius of the cutter – for „3D-Schlichten“ and „Bleistift“.

In the workshop the ball usually has the radius of the bottom fillet of a pocket: one pass along
the corner finishes it. In the raster of the envelope that fillet is invisible: Floor and wall
hold the ball, the selected fillet nowhere determines its height (schlichten3d_bahn._raster,
`gewaehlt`) – up to 0.464.0 3D finishing said „nothing to mill“ and the assistant took the block
for done, the pencil found no corner. The same with a ball that is a little smaller (the strip it
rolls on is narrower than the raster) or too large (material stays).

- **Which faces** (rundungen): selected ones that are hollow like a fillet – cut across, an arc
  of the same radius from end to end, at most MEHR above the corner radius of the cutter. Measured
  on points of the face with their normals, not from the type of the surface, and cross-section by
  cross-section: Of a fillet from R 2 to R 5 the tight end counts, of one that runs under an
  overhang the part seen from above.
- **Where the cutter runs** (zuege): Per cross-section the place where it lies in the arc, or
  against both flanks if it is too large (_spitzen) – from the drawn shape, not from the raster.
  So the preview (raster 0.5 mm) and the operation (0.25) find the same fillets, both of a narrow
  slot, and the small ring at the bottom of a blind hole. Whether the cutter fits there says the
  envelope of the whole part, exactly at the place; the finished pass is checked every 0.02 mm like
  the pencil (bleistift_bahn._stuecke). Neighbouring faces make one pass.
- **What stays** (rest): Per cross-section the distance of the face to the cutter on its path – also
  where the cutter would fit but no pass runs, or does not fit at all. Only the corners where two
  walls meet are no fault. Rundungsrest says how much and which radius fits.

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
FEHLT = 0.1  # mm – this much more than a pass along it leaves: the fillet is not finished there
PROBE = 0.5  # mm – the cross-sections of a face are about this far apart
PROBEN_QUER = 9  # points across, an odd number: one is in the middle of the arc
PROBEN_HOECHSTENS = 600  # cross-sections
GLEICHER_BOGEN = 1.3  # the radii within one cross-section differ at most by this factor
HOECHSTENS_BOGEN = 185.0  # degrees – more than a groove with a round bottom: a hole, no fillet
SICHTBAR = 0.05  # mm – a point is seen from above if the part is at most this much higher there
SICHTBARE = 1 / 3  # at least so many of the points of a cross-section
# mm – so far off the wall the cutter is tried, the first that fits: In a round wall the flat
# triangles of the mesh stand a little in front of it. 0: a slot exactly as wide as the cutter
LUFT = (0.005, 0.01, 0.02, 0.04, 0.08, 0.0)
PASST = 0.15  # mm – the envelope may lie this far above the place (plus 3 times the mesh)
STEIL = 75.0  # degrees – where the fillet climbs steeper, the contours of the 3D finishing run
FUGE = 0.1  # mm – ends of two passes this close together are joined
DOPPELT = 0.02  # mm – leaves the neighbouring pass no more than this, no second one
KURZ = 1.0  # mm – a shorter line, a round corner: there the tolerance of the mesh counts as well
ECKE = 1.5  # radii of the cutter – so long is the corner of two walls at most (upright: 1)
NEBENAN = 2.0  # mm – rest finishing: also this far beside the places where something stays


@dataclass
class Rundung:
    """A concave selected face with (nearly) the radius of the cutter or a smaller one – the
    cross-sections of it that are."""

    name: str
    gitter: np.ndarray  # (n, m, 3) the points: n cross-sections, across from the floor to the wall
    gitter_normalen: np.ndarray  # (n, m, 3) outward
    radien: np.ndarray  # (n,) mm
    halb: np.ndarray  # (n,) half the angle of the arc, radians
    gilt: np.ndarray  # (n,) these cross-sections count
    abstand: float  # mm – so far apart are they
    punkte: np.ndarray  # (k, 3) the points seen from above
    normalen: np.ndarray  # (k, 3)
    reihe: np.ndarray  # (k,) the cross-section each of them belongs to
    frei: np.ndarray = None  # (n,) the cutter fits there (zuege)


@dataclass
class Zug:
    """A pass along one or several fillets."""

    xy: np.ndarray  # (n, 2) the line, closed: the last point is the first
    zur_wand: np.ndarray  # (n, 2) towards the wall
    geschlossen: bool
    bahnen: list  # [(points (n, 3), closed)] as bleistift_bahn._fahren runs them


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
    platz: bool = False  # the radius would fit, but there is no room for the cutter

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
    return (
        tr("rb.rest_platz", **_werte(rundung))
        if rundung.platz
        else tr("rb.rest", **_werte(rundung))
    )


def zu_eng(rundung):
    """ValueError: The cutter does not get into any of the selected fillets – `daten` for the
    recommendation of the assistant, like the other errors of a preview."""
    if rundung.platz:
        fehler = ValueError(tr("rb.fehler.kein_platz", **_werte(rundung)))
    else:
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
    """(points, normals, on the trimmed face?), (nu, nv, 3) and (nu, nv) – the surface goes on
    beyond the edges of the face."""
    u0, u1, v0, v1 = flaeche.ParameterRange
    punkte, normalen = np.empty((nu, nv, 3)), np.empty((nu, nv, 3))
    drin = np.zeros((nu, nv), dtype=bool)
    for i, u in enumerate(u0 + (u1 - u0) * (np.arange(nu) + 0.5) / nu):
        for j, v in enumerate(v0 + (v1 - v0) * (np.arange(nv) + 0.5) / nv):
            drin[i, j] = flaeche.isPartOfDomain(float(u), float(v))
            punkte[i, j] = tuple(flaeche.valueAt(float(u), float(v)))
            normalen[i, j] = tuple(flaeche.normalAt(float(u), float(v)))
    return punkte, normalen, drin


def _hohle_radien(punkte, normalen, achse):
    """The concave radii between neighbours along `achse` (inf where it is flat or convex): On a
    circle the normals of two points differ by chord ÷ radius, against the chord when hollow."""
    dp, dn = np.diff(punkte, axis=achse), np.diff(normalen, axis=achse)
    quer = -np.sum(dp * dn, axis=2)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(quer > 1e-9, np.sum(dp * dp, axis=2) / quer, np.inf)


def rundungen(form_teil, flaechen, netz, form, aufmass):
    """[Rundung] – the faces `flaechen` that are hollow with at most MEHR more than the corner
    radius of `form` (made larger by `aufmass`) and seen from above, each with the cross-sections
    where they are. `netz`: the whole part."""
    from . import stl_teil
    from . import vierachs_flaechen as vf

    radius, innen = eckenradius(form)
    if radius <= 0 or stl_teil.daten(form_teil) is not None:
        return []
    hoechstens = radius + aufmass + MEHR
    spitze, kern_netz = ff.kugel(0.01), None
    ergebnis = []
    for name, nummer in zip(flaechen, vf.nummern(flaechen), strict=True):
        flaeche = ft.flaeche(form_teil, nummer)
        try:
            grob = _gitter(flaeche, 7, 7)
        except Exception:  # noqa: BLE001 – OCC: no parameters
            continue
        eng = [float(np.min(_hohle_radien(*grob[:2], achse))) for achse in (0, 1)]
        quer = 0 if eng[0] <= eng[1] else 1  # the direction across the fillet
        if eng[quer] > hoechstens:
            continue
        laengs = np.sum(np.linalg.norm(np.diff(grob[0], axis=1 - quer), axis=2), axis=1 - quer)
        weit = float(np.max(laengs)) * 7 / 6
        n = [PROBEN_QUER, PROBEN_QUER]
        n[1 - quer] = int(min(max(math.ceil(weit / PROBE), PROBEN_QUER), PROBEN_HOECHSTENS))
        punkte, normalen, drin = _gitter(flaeche, *n)
        if quer == 0:
            punkte, normalen, drin = punkte.swapaxes(0, 1), normalen.swapaxes(0, 1), drin.T
        if np.sum(normalen[:, 0, 2]) < np.sum(normalen[:, -1, 2]):  # from the floor to the wall
            punkte, normalen, drin = punkte[:, ::-1], normalen[:, ::-1], drin[:, ::-1]
        je_paar = _hohle_radien(punkte, normalen, 1)
        radien = np.min(je_paar, axis=1)
        cosinus = np.clip(np.sum(normalen[:, 1:] * normalen[:, :-1], axis=2), -1.0, 1.0)
        halb = 0.5 * np.sum(np.arccos(cosinus), axis=1) * PROBEN_QUER / (PROBEN_QUER - 1)
        gilt = (
            (radien <= hoechstens)
            & (np.max(je_paar, axis=1) <= GLEICHER_BOGEN * radien)
            & (np.degrees(2.0 * halb) <= HOECHSTENS_BOGEN)
        )
        da = drin & gilt[:, None] & (normalen[:, :, 2] > -1e-3)
        if not da.any():
            continue
        # Seen from above? A little beside a wall, or the wall itself would count.
        if kern_netz is None:
            kern_netz = bb._kern_netz_fuer(netz)
        p, nn = punkte[da], normalen[da]
        oben = bb.huelle_an(netz, spitze, *(p[:, :2] + 0.02 * nn[:, :2]).T, kern_netz)
        gesehen = np.zeros_like(da)
        gesehen[da] = oben <= p[:, 2] + SICHTBAR
        gilt &= gesehen.sum(axis=1) >= np.maximum(SICHTBARE * drin.sum(axis=1), 1)
        gesehen &= gilt[:, None]
        if not gilt.any():
            continue
        r = Rundung(name, punkte, normalen, radien, halb, gilt, weit / len(gilt),
                    punkte[gesehen], normalen[gesehen], np.nonzero(gesehen)[0])  # fmt: skip
        # Up a slanted corner between two walls the contours of the 3D finishing get there.
        steil = _steil(_spitzen(r, radius + aufmass, innen)[0])
        r.gilt = gilt & ~(steil & (radien >= radius + aufmass))
        if r.gilt.any():
            ergebnis.append(r)
    return ergebnis


def _einheit(vektoren):
    laenge = np.linalg.norm(vektoren, axis=-1, keepdims=True)
    return vektoren / np.maximum(laenge, 1e-12)


def _spitzen(rundung, radius, innen, anteil=0.5):
    """((n, 3) the tip, (n, 2) away from the wall) – per cross-section where a cutter with the
    corner radius `radius` and the flat part `innen` lies in the arc, at `anteil` of the way from
    the floor to the wall; is it larger than the arc, against both flanks."""
    p, n = rundung.gitter, rundung.gitter_normalen
    m = p.shape[1]
    stelle = np.clip(np.broadcast_to(anteil, len(p)) * m - 0.5, 0.0, m - 1.0)
    j = np.minimum(stelle.astype(int), m - 2)
    k, f = np.arange(len(p)), (stelle - j)[:, None]
    pp, nn = p[k, j] * (1 - f) + p[k, j + 1] * f, _einheit(n[k, j] * (1 - f) + n[k, j + 1] * f)
    mitte = n[:, m // 2]
    r = rundung.radien[:, None]
    zu_gross = mitte * (radius - r) / np.maximum(np.cos(rundung.halb), 0.05)[:, None]
    kugel = np.where(r < radius, p[:, m // 2] + mitte * r + zu_gross, pp + nn * radius)
    seitlich = np.hypot(mitte[:, 0], mitte[:, 1])[:, None]
    weg = np.where(seitlich > 1e-3, mitte[:, :2] / np.maximum(seitlich, 1e-3), 0.0)
    return np.column_stack([kugel[:, :2] + weg * innen, kugel[:, 2] - radius]), weg


def _steil(spitzen):
    """(n,) – the line through `spitzen` climbs steeper than STEIL there."""
    d = np.gradient(spitzen, axis=0)
    return np.abs(d[:, 2]) > math.tan(math.radians(STEIL)) * np.hypot(d[:, 0], d[:, 1]) + 1e-6


def nah(liste, xs, ys, form, aufmass):
    """(nx, ny) – the raster points near the passes along the fillets `liste`: The pencil does not
    look for a corner there once more."""
    maske = np.zeros((len(xs), len(ys)), dtype=bool)
    sx, sy = float(xs[1] - xs[0]), float(ys[1] - ys[0])
    radius, innen = eckenradius(form)
    for r in liste:
        spitzen = _spitzen(r, radius + aufmass, innen)[0]
        spitzen = spitzen[r.gilt & ~_steil(spitzen)]
        i = np.rint((spitzen[:, 0] - xs[0]) / sx).astype(int)
        j = np.rint((spitzen[:, 1] - ys[0]) / sy).astype(int)
        drin = (i >= 0) & (j >= 0) & (i < len(xs)) & (j < len(ys))
        eine = np.zeros_like(maske)
        eine[i[drin], j[drin]] = True
        maske |= sb._erweitert(eine, MEHR + max(r.abstand, sx, sy), sx, sy)
    return maske


def _abstand(punkte, spitzen, radius, innen):
    """Per point of a face the distance (mm) to the cutter with its tip at the nearest of
    `spitzen` – 0: it touches, more: that much stays."""
    ergebnis = np.full(len(punkte), np.inf)
    for k in range(0, len(spitzen), 400):  # in pieces: 3600 points × 400 places × 3 are 35 MB
        d = punkte[:, None, :] - spitzen[None, k : k + 400, :]
        quer = np.hypot(d[:, :, 0], d[:, :, 1])
        ecke = np.hypot(quer - innen, d[:, :, 2] - radius) - radius
        weit = np.where(quer <= innen, -d[:, :, 2], ecke)
        ergebnis = np.minimum(ergebnis, np.maximum(weit, 0.0).min(axis=1))
    return ergebnis


def _je_reihe(rundung, spitzen, radius, innen):
    """(n,) – per cross-section the most (mm) that stays in it with the cutter at `spitzen`; inf
    where there are none near, 0 where no point of it is seen."""
    p = rundung.punkte
    weit = 2.0 * (radius + innen)
    von, bis = p[:, :2].min(axis=0) - weit, p[:, :2].max(axis=0) + weit
    nahe = spitzen[np.all((spitzen[:, :2] >= von) & (spitzen[:, :2] <= bis), axis=1)]
    ergebnis = np.zeros(len(rundung.gilt))
    np.maximum.at(ergebnis, rundung.reihe, _abstand(p, nahe, radius, innen))
    return ergebnis


def _soll(rundung, radius):
    """(n,) – what one pass in the middle leaves at the ends of the arc or, with a cutter larger
    than the arc, in its middle (mm)."""
    cosinus = np.maximum(np.cos(rundung.halb), 0.05)
    mehr = rundung.radien - radius
    return np.where(mehr >= 0, mehr * (1.0 - cosinus), -mehr * (1.0 / cosinus - 1.0))


def _dicht(raum, geschlossen):
    """The path with a point at least every 0.1 mm."""
    zug = np.vstack([raum, raum[:1]]) if geschlossen else raum
    d = np.diff(zug, axis=0)
    teile = np.maximum(1, np.ceil(np.linalg.norm(d, axis=1) / 0.1).astype(int))
    k = np.arange(int(teile.sum())) - np.repeat(np.cumsum(teile) - teile, teile)
    return np.vstack([np.repeat(zug[:-1], teile, axis=0) + np.repeat(d, teile, axis=0)
                      * (k / np.repeat(teile, teile))[:, None], zug[-1:]])  # fmt: skip


def _hinein(spitzen, weg, huelle, spiel):
    """((n, 2) the place, (n,) does the cutter fit?) – off the wall (LUFT) as little as needed: It
    fits where the envelope is no more than `spiel` away from the tip."""
    ort, frei = spitzen[:, :2] + weg * LUFT[0], np.zeros(len(spitzen), dtype=bool)
    for luft in LUFT:
        offen = np.flatnonzero(~frei)
        if not len(offen):
            break
        xy = spitzen[offen, :2] + weg[offen] * luft
        with np.errstate(invalid="ignore"):
            passt = np.abs(huelle(*xy.T) - spitzen[offen, 2]) <= spiel
        ort[offen[passt]], frei[offen[passt]] = xy[passt], True
    return ort, frei


def _verlaengert(ort, spitzen, weg, frei, von, bis, huelle, spiel):
    """The points of the run `von` … `bis` (inclusive) of one fillet, at both ends as far as the
    cutter fits, up to the next cross-section or the edge of the face half a step further."""
    enden = []
    for ende, innen, aussen in ((von, von + 1, von - 1), (bis, bis - 1, bis + 1)):
        weiter = 1.0 if 0 <= aussen < len(frei) else 0.5
        if von == bis:
            innen = 2 * ende - aussen
            if not 0 <= innen < len(frei):
                continue
        d3 = spitzen[ende] - spitzen[innen]
        frei_bis, zu_ab = 0.0, 2.0 * weiter
        for _ in range(9):  # the first look goes to the full length
            t = 0.5 * (frei_bis + zu_ab)
            xy = ort[ende] + d3[:2] * t
            z = float(huelle(xy[:1], xy[1:])[0])
            if math.isfinite(z) and abs(z - spitzen[ende, 2] - d3[2] * t) <= spiel:
                frei_bis = t
                if t >= weiter:
                    break
            else:
                zu_ab = t
        enden.append((aussen < ende, ort[ende] + d3[:2] * frei_bis, weg[ende]))
    xy, w = [ort[von : bis + 1]], [weg[von : bis + 1]]
    for vorn, punkt, richtung in enden:
        xy.insert(0, punkt[None]) if vorn else xy.append(punkt[None])
        w.insert(0, richtung[None]) if vorn else w.append(richtung[None])
    return np.vstack(xy), np.vstack(w)


def _verkettet(stuecke, fuge):
    """[(points, away from the wall, closed)] – the lines `stuecke` [(points (n, 3), away from the
    wall)] joined where their ends are at most `fuge` apart, the nearest first."""
    n = len(stuecke)
    lang = [float(np.sum(np.linalg.norm(np.diff(p, axis=0), axis=1))) for p, _w in stuecke]
    enden = np.array([p[k] for p, _w in stuecke for k in (0, -1)]).reshape(-1, 3)
    weit = np.linalg.norm(enden[:, None] - enden[None], axis=2)
    paare = sorted(
        (float(weit[a, b]), int(a), int(b))
        for a, b in zip(*np.nonzero(np.triu(weit <= fuge, 1)), strict=True)
        # a point is not joined, a ring has to be longer than its gap
        if min(lang[a // 2], lang[b // 2]) > 0 and (a // 2 != b // 2 or lang[a // 2] > 3 * fuge)
    )
    partner = {}
    for _d, a, b in paare:
        if a not in partner and b not in partner:
            partner[a], partner[b] = b, a
    ergebnis, fertig = [], set()
    # Open chains from one of their ends, then the rings.
    for anfang in [e for e in range(2 * n) if e not in partner] + list(range(2 * n)):
        if anfang // 2 in fertig:
            continue
        xyz, weg, ende = [], [], anfang
        while ende is not None and ende // 2 not in fertig:
            fertig.add(ende // 2)
            p, w = stuecke[ende // 2]
            schritt = 1 if ende % 2 == 0 else -1
            xyz.append(p[::schritt])
            weg.append(w[::schritt])
            ende = partner.get(ende ^ 1)
        geschlossen = ende is not None
        if geschlossen:
            xyz.append(xyz[0][:1])
            weg.append(weg[0][:1])
        ergebnis.append((np.vstack(xyz), np.vstack(weg), geschlossen))
    return ergebnis


def _linien(liste, huelle, radius, innen, toleranz, anteile):
    """[(points, away from the wall, closed)] – one line along the fillets `liste`, `anteile` per
    fillet the part of the arc (n,) – nan: not there."""
    stuecke, spiel = [], PASST + 3.0 * toleranz
    for r, anteil in zip(liste, anteile, strict=True):
        spitzen, weg = _spitzen(r, radius, innen, np.nan_to_num(anteil, nan=0.5))
        ort, frei = _hinein(spitzen, weg, huelle, spiel)
        frei &= r.gilt & np.isfinite(anteil) & ~_steil(spitzen)
        r.frei = frei if r.frei is None else r.frei | frei
        k = np.flatnonzero(frei)
        for lauf in np.split(k, np.flatnonzero(np.diff(k) > 1) + 1) if len(k) else ():
            von, bis = int(lauf[0]), int(lauf[-1])
            xy, w = _verlaengert(ort, spitzen, weg, frei, von, bis, huelle, spiel)
            if np.max(np.ptp(xy, axis=0)) < DOPPELT:  # all in one place: straight down, no line
                xy, w = xy[:1], w[:1]
            stuecke.append((np.column_stack([xy, huelle(*xy.T)]), w, r, lauf))
    # Two quarter arcs with the same middle (a slot as wide as the cutter), the round corner between
    # two fillets: what the neighbouring line does already.
    stuecke.sort(key=lambda s: -len(s[0]))
    behalten, spur = [], np.empty((0, 3))
    for xyz, w, r, lauf in stuecke:
        if len(spur):
            bleibt = _je_reihe(r, spur, radius, innen)[lauf]
            kurz = np.sum(np.linalg.norm(np.diff(xyz, axis=0), axis=1)) < KURZ
            erlaubt = DOPPELT + (2.0 * toleranz if kurz else 0.0)
            if np.all(bleibt <= _soll(r, radius)[lauf] + erlaubt):
                continue
        behalten.append((xyz, w))
        spur = np.vstack([spur, _dicht(xyz, False)])
    mehr = max((float(np.max(r.radien[r.gilt])) - radius for r in liste), default=0.0)
    # The coarse mesh of the preview moves the ends as well (R 2, ball Ø 4: 0.11 mm apart).
    fuge = FUGE + 2.0 * (max(mehr, 0.0) + toleranz)
    return _verkettet(behalten, fuge) if behalten else []


def zuege(liste, huelle, form, aufmass, toleranz, anteil=None):
    """[[Zug, …], …] – the passes along the fillets `liste` (rundungen), those along the same
    corner together. `anteil`: one pass there, 0 at the floor … 1 at the wall; None: in the middle,
    where the fillet is more than EIN_ZUG larger than the cutter two. `toleranz`: of the mesh."""
    radius, innen = eckenradius(form)
    radius += aufmass
    if anteil is None:
        weit = [r.radien - radius > EIN_ZUG for r in liste]
        lagen = [
            [np.where(w, 0.25, 0.5) for w in weit],
            [np.where(w & r.gilt, 0.75, np.nan) for w, r in zip(weit, liste, strict=True)],
        ]
    else:
        lagen = [[np.full(len(r.gilt), float(anteil)) for r in liste]]
    gruppen = []
    for nummer, anteile in enumerate(lagen):
        if nummer and not any(np.isfinite(a).any() for a in anteile):
            continue
        for xyz, weg, geschlossen in _linien(liste, huelle, radius, innen, toleranz, anteile):
            bahnen = bb._stuecke(xyz[:, :2], geschlossen, huelle, aufmass, -weg)
            if not bahnen:
                continue
            zug = Zug(xyz[:, :2], -weg, geschlossen, bahnen)
            naechste = None
            if nummer and gruppen:  # to the first pass beside it
                weiten = [float(np.min(np.hypot(*(g[0].xy - xyz[len(xyz) // 2, :2]).T)))
                          for g in gruppen]  # fmt: skip
                naechste = int(np.argmin(weiten))
                naechste = naechste if weiten[naechste] <= 2.0 * MEHR else None
            if naechste is None:
                gruppen.append([zug])
            else:
                gruppen[naechste].append(zug)
    return gruppen


def _bestenfalls(rundung, huelle, form, aufmass):
    """(n,) – per cross-section what the cutter leaves at best: on the envelope above the places
    where it would touch the points of the face, and in the middle of the arc."""
    radius, innen = eckenradius(form)
    radius += aufmass
    p, n = rundung.punkte, rundung.normalen
    seitlich = np.hypot(n[:, 0], n[:, 1])[:, None]
    weg = np.where(seitlich > 1e-6, n[:, :2] / np.maximum(seitlich, 1e-6), 0.0)
    ort = p[:, :2] + n[:, :2] * radius + weg * (innen + 0.02)
    mitten, hinaus = _spitzen(rundung, radius, innen)
    ort = np.vstack([ort, (mitten[:, :2] + 0.02 * hinaus)[rundung.gilt]])
    z = huelle(*ort.T)
    da = np.isfinite(z)
    return _je_reihe(rundung, np.column_stack([ort[da], z[da]]), radius, innen)


def _ohne_ecken(fehlt, rundung, spitzen, spur, weit):
    """`fehlt` without the corners where two walls meet: at most `weit` mm in a row next to a pass
    – no cutter of this size gets there, that is no fault."""
    k = np.flatnonzero(fehlt)
    if not len(k) or not len(spur):
        return fehlt
    fehlt = fehlt.copy()
    for lauf in np.split(k, np.flatnonzero(np.diff(k) > 1) + 1):
        if len(lauf) * rundung.abstand > weit:
            continue
        d = spitzen[lauf][:, None, :2] - spur[None, :, :2]
        if np.min(np.hypot(d[:, :, 0], d[:, :, 1])) <= weit:
            fehlt[lauf] = False
    return fehlt


def rest(liste, bahnen, huelle, form, aufmass, toleranz, boden=-math.inf):
    """Rundungsrest – or None: the most that stays in one of the fillets `liste` with the paths
    `bahnen` [(points, closed)]: The cutter is too large for it, or no path gets there."""
    radius, innen = eckenradius(form)
    radius += aufmass
    grenze = REST + 0.5 * aufmass  # the allowance bridges the fillet, that is no fault
    spur = np.empty((0, 3))
    if bahnen:
        spur = np.vstack([_dicht(raum, zu) for raum, zu in bahnen]) - [0.0, 0.0, aufmass]
    funde = []  # (what stays, the smallest radius there, its places)
    for r in liste:
        eng = r.radien < radius - 1e-6
        bleibt = _je_reihe(r, spur, radius, innen)
        fehlt = r.gilt & (bleibt > _soll(r, radius) + FEHLT + toleranz + 0.5 * aufmass)
        spitzen = _spitzen(r, radius, innen)[0]
        fehlt = _ohne_ecken(fehlt, r, spitzen, spur, ECKE * float(form.radius))
        frei = r.frei if r.frei is not None else np.zeros_like(fehlt)
        if fehlt.any():  # it would fit: the whole fillet stands there
            voll = r.radien * (1.0 / np.maximum(np.cos(r.halb), 0.05) - 1.0)
            hoechstens = np.where(frei, voll, _bestenfalls(r, huelle, form, aufmass))
            bleibt[fehlt] = np.minimum(bleibt, hoechstens)[fehlt]
        # Not the largest: a few hundredths off the wall beside a corner say nothing.
        da = r.gilt & eng & frei & ~fehlt
        viel = float(np.quantile(bleibt[da], 0.9)) if da.any() else 0.0
        schlecht = fehlt | (da if viel > grenze else False)
        if not schlecht.any():
            continue
        viel = max([viel, *bleibt[fehlt]])
        if viel <= grenze:
            continue
        dran = schlecht[r.reihe]
        funde.append(
            (float(viel), float(np.min(r.radien[schlecht])), r.punkte[dran], r.normalen[dran])
        )
    if not funde:
        return None
    kleinster = min(f[1] for f in funde)
    platz = kleinster >= radius - 1e-6
    passend = max(min(kleinster, radius) - aufmass, 0.0)
    weg = passend + 0.01  # a hair in front of the wall
    stellen = np.vstack([p[:, :2] + weg * n[:, :2] for _d, _r, p, n in funde])
    return Rundungsrest(max(f[0] for f in funde), passend, stellen, 0.0, float(boden), platz)


def kehlen(form_teil, flaechen, netz, geformt, form, aufmass, boden=-math.inf, davor=None,
           mindestens=0.0):  # fmt: skip
    """(corners [[(points (n, 3), closed), …], …] as bleistift_bahn._fahren runs them,
    Rundungsrest or None) – the passes along the fillets among the faces `flaechen` that the rows
    of the 3D finishing leave out. `davor`: the cutter before (rest finishing) – then only where it
    leaves more than this one, by more than `mindestens` mm."""
    liste = rundungen(form_teil, flaechen, netz, form, aufmass)
    if not liste:
        return [], None
    kern_netz = bb._kern_netz_fuer(netz)

    def huelle(x, y, der_form=geformt):
        return bb.huelle_an(netz, der_form, x, y, kern_netz)

    if davor is not None:
        for r in liste:
            vorher = _bestenfalls(r, lambda x, y: huelle(x, y, davor), davor, 0.0)
            jetzt = _bestenfalls(r, lambda x, y: huelle(x, y, form), form, 0.0)
            offen = vorher - jetzt > max(mindestens, DOPPELT)
            # A sharp corner, or a much smaller corner radius, left the fillet in steps.
            offen |= r.radien > eckenradius(davor)[0] + MEHR
            nebenan = np.ones(2 * int(math.ceil(NEBENAN / max(r.abstand, 1e-6))) + 1)
            r.gilt = r.gilt & (np.convolve(offen, nebenan)[len(nebenan) // 2 :][: len(offen)] > 0)
        liste = [r for r in liste if r.gilt.any()]
    gruppen = [[bahn for zug in gruppe for bahn in zug.bahnen]
               for gruppe in zuege(liste, huelle, form, aufmass, netz.toleranz)]  # fmt: skip
    bahnen = [bahn for gruppe in gruppen for bahn in gruppe]
    return gruppen, rest(liste, bahnen, huelle, form, aufmass, netz.toleranz, boden)
