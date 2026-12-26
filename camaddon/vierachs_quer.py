# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die Spirale mit der Querachse für jeden Fräser (Spezifikation W-003, V5e).

Manuel (2026-10-03): „das Spiralisieren um das Bauteil herum nicht nur mit X und Z und C,
sondern eben auch Y mitnehmen … die lange Gerade exakt vom Winkel her zur Y-Achse … mit der
Y-Achse fahren, ohne C zu bewegen“; danach: „ja, mach weiter“ – für Schaft- und Torusfräser und
fürs Schruppen.

Der Plan kommt von einer Kugel mit dem Radius des Fräsers (vierachs_bahn.normale_quer): je Punkt
die Richtung ψ der Werkzeugachse (die Normale der Hüllfläche im Querschnitt) und die Mitte der
Kugel. Für die Kugel ist das schon die Stellung. Ein anderer Fräser steht mit seiner Achse durch
dieselbe Mitte: Auf einer ebenen Fläche liegt seine Stirn dann flach auf (die Mitte steht um R
über dem Berührpunkt, die Stirn genau darauf), um eine Außenkante dreht er sich um die Kante. Wie
tief seine Spitze darf, rechnet die Hüllfläche des echten Fräsers in genau dieser Stellung
(vierachs_huelle.je_stellung) – so schneidet er nirgends ins Teil, auch nicht in Kehlen, in die
die Kugel passt und die Scheibe nicht.

Damit Stellungen sich die Rechnung teilen, rechnet die Hüllfläche nur Richtungen auf dem Raster
PSI_RASTER – je Punkt die beiden neben ψ –, die Maschine fährt ψ selbst mit der Spitze
dazwischen (stellungen); je Richtung rechnet je_stellung alle Versätze in einem Zug.

Läuft ohne Oberfläche.
"""

import math

import numpy as np

from . import fraeserform as ff
from . import vierachs_huelle as vh

PSI_RASTER = 0.25  # Grad – darauf rastet die Richtung der Werkzeugachse ein
# Grad – so wenig ändert sich ψ über eine ebene Fläche (die Vernetzung: an einer Abflachung
# ±0,035°, Punkt für Punkt); dort hält die Rundachse genau (_halten), über mindestens
# HALTEN_PUNKTE Punkte. Auf einer flachen Rundung wandert ψ um 0,1° und mehr je Punkt – über so
# viele Punkte nie weniger als HALTEN.
HALTEN = 0.1
HALTEN_PUNKTE = 6
HALTEN_RASTER = 0.05  # Grad – so nah am Raster rastet sie dort ein


def stellungen(
    netz,
    laengs,
    radial,
    form,
    zugabe,
    a,
    x_kugel,
    q_kugel,
    psi,
    a_von,
    a_bis,
    psi_raster=PSI_RASTER,
):
    """Die Stellungen des Fräsers `form` (fraeserform.Form) zum Plan einer Kugel mit seinem
    Radius: je Punkt die Spitze der Kugel x_kugel und der Versatz ihrer Mitte q_kugel in der
    Richtung psi (Grad). Gibt (ψ in Grad, Spitze längs der Werkzeugachse, Versatz quer) zurück –
    ψ wie gegeben, die Spitze gemittelt aus den beiden Rasterstellungen daneben, je aus der
    Hüllfläche des Fräsers in dieser Stellung plus `zugabe` (Aufmaß und Vernetzung, wie
    vierachs_bahn._spirale_rechnen). Längs rechnet sie
    zwischen a_von und a_bis (das Teil): davor und dahinter wie an seinem Ende – gerade weiter
    (wie _auffuellen). Wo der Fräser in seiner Stellung nichts trifft, steht die Spitze dort, wo
    die der Kugel stünde."""
    radius = form.radius
    psi_plan = np.asarray(psi, dtype=float)  # der Rahmen, in dem die Mitte gegeben ist
    psi = _halten(psi_plan, psi_raster)
    mitte_x = np.asarray(x_kugel, dtype=float) + radius
    mitte_q = np.asarray(q_kugel, dtype=float)
    stelle = np.clip(np.asarray(a, dtype=float), a_von, a_bis)
    # Der Schaftfräser mit Aufmaß wäre ein Torus mit Eckradius = Aufmaß – der teure Weg der Kerne;
    # eine Scheibe mit Radius + Aufmaß liegt außen um ihn herum (bleibt höchstens so viel höher).
    geformt = ff.scheibe(radius + zugabe) if form.eben else form.mit_aufmass(zugabe)
    stufen = int(round(360.0 / psi_raster))
    # Gerechnet wird je Rasterstellung (Gleiche Richtungen exakt gleich – die Rechnung teilt sie);
    # gefahren wird ψ selbst, die Spitze zwischen den beiden Rasterstellungen daneben gemittelt.
    # Eingerastet gefahren hielt ψ Punkt um Punkt oder sprang um den Raster, und Y pendelte jedes
    # Mal zurück (Manuel, 2026-10-05: „es hackt ziemlich extrem beim Schwenken, vor allem an den
    # Kanten“ – in seinem Programm Y ±0,15 mm Satz um Satz, C abwechselnd 0 und 0,25°). Das
    # Mittel weicht um höchstens R · Δψ² / 8 ab (Δψ = Raster: 0,00002 mm bei R 6).
    unten = np.floor(psi / psi_raster) * psi_raster
    anteil = np.clip((psi - unten) / psi_raster, 0.0, 1.0)
    psi_s = np.concatenate([unten, unten + psi_raster])  # beide Rasterstellungen in einem Zug
    drehen = np.radians(np.concatenate([psi_plan, psi_plan]) - psi_s)  # die Mitte im Raster
    c, s = np.cos(drehen), np.sin(drehen)
    mitte_x2, mitte_q2 = np.concatenate([mitte_x, mitte_x]), np.concatenate([mitte_q, mitte_q])
    mx = mitte_x2 * c - mitte_q2 * s
    q_s = mitte_x2 * s + mitte_q2 * c
    # ψ auf dem Raster und auf eine Umdrehung gebracht (ψ zählt fortlaufend, die Hüllfläche
    # nicht), als Zahl in Bogenmaß.
    richtung = np.radians(np.mod(np.round(psi_s / psi_raster), stufen) * psi_raster)
    hoehe = vh.je_stellung(
        netz, laengs, radial, geformt, richtung, q_s, np.concatenate([stelle, stelle])
    )
    x_s = np.where(np.isfinite(hoehe), hoehe + zugabe, mx - radius)
    # Die Spitze im Querschnitt (Achse in Richtung ψ_s, quer dazu q).
    rad_s = np.radians(psi_s)
    sx = x_s * np.cos(rad_s) - q_s * np.sin(rad_s)
    sy = x_s * np.sin(rad_s) + q_s * np.cos(rad_s)
    n = len(psi)
    ux, uy, ox, oy = sx[:n], sy[:n], sx[n:], sy[n:]
    px = (1.0 - anteil) * ux + anteil * ox
    py = (1.0 - anteil) * uy + anteil * oy
    rad = np.radians(psi)
    x = px * np.cos(rad) + py * np.sin(rad)
    q = -px * np.sin(rad) + py * np.cos(rad)
    return psi, x, q


def _halten(psi, psi_raster):
    """ψ, wo es über mehrere Punkte nur um weniger als HALTEN rauscht, ohne zu wandern (eine
    ebene Fläche – Manuel, 2026-10-03: „die lange Gerade … mit der Y-Achse fahren, ohne C zu
    bewegen“), genau auf einem Wert: auf dem Raster, wenn er so nahe liegt (HALTEN_RASTER),
    sonst ihrer Mitte. Auf einer flachen Rundung kippt der Fräser langsam – dort bleibt ψ, wie es
    ist: Hielte C, sprünge es danach, und Y pendelte zurück. Sonst ψ, wie es ist."""
    psi = np.array(psi, dtype=float)
    n = len(psi)
    i = 0
    while i < n:
        j, unten, oben = i, psi[i], psi[i]
        while j + 1 < n and max(oben, psi[j + 1]) - min(unten, psi[j + 1]) < HALTEN:
            j += 1
            unten, oben = min(unten, psi[j]), max(oben, psi[j])
        if j - i + 1 >= HALTEN_PUNKTE:
            mitte = 0.5 * (unten + oben)
            gerastet = round(mitte / psi_raster) * psi_raster
            psi[i : j + 1] = gerastet if abs(gerastet - mitte) < HALTEN_RASTER else mitte
        i = j + 1
    return psi


def lagen_grenze(stange_radius, q, radius, tiefer):
    """Beim Schruppen mit der Querachse: so hoch muss die Spitze in einer Lage mindestens
    stehen, damit der Fräser höchstens `tiefer` (mm, Lage · Zustellung) unter die Stange
    schneidet – gemessen an der höchsten Stelle der Stange unter seiner Stirn (quer von
    |q| − R bis |q| + R). Auf dem Strahl (q = 0) ist das stange_radius − tiefer, wie die Lagen
    rundum."""
    naechste = np.maximum(np.abs(np.asarray(q, dtype=float)) - radius, 0.0)
    unter = naechste < stange_radius
    hoch = np.sqrt(np.maximum(stange_radius * stange_radius - naechste * naechste, 0.0))
    return np.where(unter, hoch - tiefer, -math.inf)


# --- The final check: the finished path against the envelope -----------------------------------

CHECK_SAG = 0.002  # mm – between two samples the envelope of a ball bulges no more than this
# mm – so densely other tools are sampled: Where the rim of an end mill runs along a sloping edge
# while the tool turns, their envelope has a ridge, not a bulge.
CHECK_SPACING = 0.1
CHECK_JUMP = 0.01  # mm – a jump of the envelope between two samples is narrowed down to this width
CHECK_NOTHING = -1e3  # mm – the height where the tool touches nothing: a number to compare with
CHECK_ROUNDS = 16
CHECK_RASTER = 0.02  # degrees – poses are checked on this raster (tip moves by R · 0.0002 at most)
CHECK_LOW = 0.25  # mm – beside a jump at least this high the foot of the wall gets a point, too


def envelope(netz, laengs, radial, form, extra, a, q, psi, a_von, a_bis):
    """How deep the tip of the tool `form` may go in the poses (a, q, psi in degrees) so that it
    keeps `extra` from the part – the envelope in exactly this pose (stellungen averages two poses
    of the coarse raster, which is wrong where the envelope jumps between them). -inf where the
    tool does not touch the part. Along the axis beyond a_von … a_bis as at its end."""
    shape = ff.scheibe(form.radius + extra) if form.eben else form.mit_aufmass(extra)
    psi = np.asarray(psi, dtype=float)
    steps = int(round(360.0 / CHECK_RASTER))
    direction = np.radians(np.mod(np.round(psi / CHECK_RASTER), steps) * CHECK_RASTER)
    where = np.clip(np.asarray(a, dtype=float), a_von, a_bis)
    height = vh.je_stellung(netz, laengs, radial, shape, direction, np.asarray(q, float), where)
    return height + extra


def keep_off(a, x, q, psi, free, radius, ball, lowest, target):
    """The finished path (a, tip x, offset q, psi in degrees; between two points the machine moves
    all of them linearly at once) lifted wherever it cuts into the part: the last check, whatever
    calculated the points. `lowest`(a, q, psi): deeper than this the tip cuts (the envelope minus
    the tolerance, measured square to the surface – a tool smaller by the tolerance), `target`
    (a, q, psi): the height a new point gets. `free` per point: the move to it runs through air.
    Each move is sampled so densely that the envelope of a `ball` cannot bulge by more than
    CHECK_SAG in between (others: every CHECK_SPACING mm); where it jumps (a wall parallel to the
    tool axis), the jump is narrowed down to CHECK_JUMP. Where a sample is too deep, the move gets
    a point there at the height of the envelope, and both halves are checked again. What is still
    too deep after CHECK_ROUNDS goes up first, then across and down again: material stays, the
    part is not touched. Returns (a, x, q, psi, free)."""
    a, x, q, psi = (np.array(v, dtype=float) for v in (a, x, q, psi))
    free = np.array(free, dtype=bool)
    if len(a) < 2:
        return a, x, q, psi, free

    def deepest(a_s, q_s, psi_s):
        return np.maximum(lowest(a_s, q_s, psi_s), CHECK_NOTHING)

    floor = deepest(a, q, psi)
    deep = x < floor
    if deep.any():
        x[deep] = np.maximum(x[deep], target(a[deep], q[deep], psi[deep]))
    pending = np.ones(len(a) - 1, dtype=bool)
    spacing = math.sqrt(8.0 * radius * CHECK_SAG) if ball else CHECK_SPACING
    for turn in range(CHECK_ROUNDS + 1):
        moves = np.flatnonzero(pending)
        if not len(moves):
            break
        move, t, height = _samples(a, x, q, psi, floor, moves, radius, spacing, deepest)
        tip = x[move] + t * (x[move + 1] - x[move])
        missing = height - tip
        # The deepest sample of each move (sorted by move, then by depth).
        order = np.lexsort((-missing, move))
        first = np.unique(move[order], return_index=True)[1]
        worst = order[first]
        worst = worst[missing[worst] > 0.0]
        pending[:] = False
        if not len(worst):
            break
        if turn == CHECK_ROUNDS:
            a, x, q, psi, free = _over(a, x, q, psi, free, move, height, move[worst])
            break
        new_move, new_t = move[worst], t[worst]
        # The foot of the wall: the neighbouring sample, if the envelope falls steeply towards it –
        # otherwise the move would go straight across the corner and leave it standing. Not deeper
        # than the lower end of the move: a gap the plan does not visit stays closed.
        feet = []
        for side in (-1, 1):
            beside = np.clip(worst + side, 0, len(move) - 1)
            ok = (move[beside] == move[worst]) & (height[worst] - height[beside] > CHECK_LOW)
            ok &= np.abs(t[beside] - t[worst]) * _way(a, x, q, psi, move[worst], radius) <= spacing
            ok &= (t[beside] > 0.0) & (t[beside] < 1.0) & ~free[move[worst] + 1]
            feet.append(beside[ok])
        feet = np.concatenate(feet)
        least = np.concatenate(
            [np.full(len(worst), -np.inf), np.minimum(x[move[feet]], x[move[feet] + 1])]
        )
        new_move = np.concatenate([new_move, move[feet]])
        new_t = np.concatenate([new_t, t[feet]])
        order = np.lexsort((new_t, new_move))
        new_move, new_t, least = new_move[order], new_t[order], least[order]
        a_n, q_n, psi_n = (
            v[new_move] + new_t * (v[new_move + 1] - v[new_move]) for v in (a, q, psi)
        )
        line = x[new_move] + new_t * (x[new_move + 1] - x[new_move])
        floor_n, x_n = deepest(a_n, q_n, psi_n), target(a_n, q_n, psi_n)
        x_n = np.maximum(np.where(np.isfinite(x_n), x_n, line), least)
        at = new_move + 1
        a, x, q, psi = (
            np.insert(v, at, n) for v, n in ((a, a_n), (x, x_n), (q, q_n), (psi, psi_n))
        )
        floor = np.insert(floor, at, floor_n)
        free = np.insert(free, at, free[at])
        place = at + np.arange(len(at))
        pending = np.zeros(len(a) - 1, dtype=bool)
        pending[place - 1] = True
        pending[place] = True
    return a, x, q, psi, free


def _way(a, x, q, psi, move, radius):
    """At most this far (mm) any point of the tool near its tip travels across the part."""
    turned = np.radians(np.abs(psi[move + 1] - psi[move]))
    reach = np.maximum(np.hypot(x[move], q[move]), np.hypot(x[move + 1], q[move + 1])) + radius
    return np.hypot(np.hypot(a[move + 1] - a[move], q[move + 1] - q[move]), turned * reach)


def _samples(a, x, q, psi, floor, moves, radius, spacing, deepest):
    """Samples along the `moves` (keep_off), sorted: (move, share t of the way, height that the tip
    must not be below there) – both ends, in between every `spacing` mm, and around jumps of the
    envelope down to CHECK_JUMP."""

    def ask(move, t):
        a_s, q_s, psi_s = (v[move] + t * (v[move + 1] - v[move]) for v in (a, q, psi))
        return deepest(a_s, q_s, psi_s)

    way = _way(a, x, q, psi, moves, radius)
    parts = np.maximum(1, np.ceil(way / spacing)).astype(np.int64)
    count = parts + 1
    move = np.repeat(moves, count)
    number = np.arange(len(move)) - np.repeat(np.cumsum(count) - count, count)
    t = number / np.repeat(parts, count)
    height = np.empty(len(move))
    start, end = number == 0, number == np.repeat(parts, count)
    height[start], height[end] = floor[moves], floor[moves + 1]
    inner = ~(start | end)
    if inner.any():
        height[inner] = ask(move[inner], t[inner])
    # Between which neighbours could the envelope jump up through the path?
    same = move[:-1] == move[1:]
    rise = np.where(same, np.diff(height), np.nan)
    # As steep as both neighbours: a slope, no jump.
    alike = np.abs(np.diff(rise)) <= 0.25 * np.abs(rise[1:])
    alike_before = np.abs(np.diff(rise)) <= 0.25 * np.abs(rise[:-1])
    slope = np.zeros(len(rise), dtype=bool)
    slope[1:-1] = alike[:-1] & alike_before[1:]
    left = np.flatnonzero(same & ~slope)
    lo = np.stack([
        move[left].astype(float), t[left], t[left + 1], height[left], height[left + 1],
        np.zeros(len(left)),
    ])  # fmt: skip
    extra = []
    while lo.shape[1]:
        m = lo[0].astype(np.int64)
        up = x[m + 1] - x[m]
        low_tip = np.minimum(x[m] + lo[1] * up, x[m] + lo[2] * up)
        top = np.maximum(lo[3], lo[4])
        wide = (lo[2] - lo[1]) * _way(a, x, q, psi, m, radius) > CHECK_JUMP
        lo = lo[:, wide & (np.abs(lo[4] - lo[3]) > CHECK_JUMP) & (low_tip < top)]
        if not lo.shape[1]:
            break
        m, middle = lo[0].astype(np.int64), (lo[1] + lo[2]) / 2.0
        found = ask(m, middle)
        extra.append((m, middle, found))
        # A steady slope lies half way in the middle – twice in a row, for a jump can hit that once
        # by chance; everything else goes on.
        steady = np.abs(found - (lo[3] + lo[4]) / 2.0) <= 0.25 * np.abs(lo[4] - lo[3])
        on = ~(steady & (lo[5] > 0.0))
        go, middle, found, steady = lo[:, on], middle[on], found[on], steady[on].astype(float)
        lo = np.concatenate(
            [np.stack([go[0], go[1], middle, go[3], found, steady]),
             np.stack([go[0], middle, go[2], found, go[4], steady])], axis=1,
        )  # fmt: skip
    if extra:
        move = np.concatenate([move, *(e[0] for e in extra)])
        t = np.concatenate([t, *(e[1] for e in extra)])
        height = np.concatenate([height, *(e[2] for e in extra)])
        order = np.lexsort((t, move))
        move, t, height = move[order], t[order], height[order]
    return move, t, height


def _over(a, x, q, psi, free, move, height, stuck):
    """The moves `stuck` as a detour over the part: up along the tool axis to the highest envelope
    on the way, across at that height, down again."""
    top = np.full(len(a) - 1, -np.inf)
    np.maximum.at(top, move, height)
    top = np.maximum(top[stuck], np.maximum(x[stuck], x[stuck + 1])) + CHECK_JUMP
    at = np.repeat(stuck + 1, 2)
    end = np.stack([stuck, stuck + 1], axis=1).ravel()
    return (
        np.insert(a, at, a[end]),
        np.insert(x, at, np.repeat(top, 2)),
        np.insert(q, at, q[end]),
        np.insert(psi, at, psi[end]),
        np.insert(free, at, free[at]),
    )
