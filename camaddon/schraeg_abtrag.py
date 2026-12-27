# SPDX-License-Identifier: LGPL-2.1-or-later
"""Der Abtrag im Quader beim Abfahren, auch mit schräg stehendem Werkzeug – Flanke, 3+2, 5 Achsen
simultan (legros im Forum, 2026-10-10: ein Kegel mit „Flanke“ auf der Beispielmaschine 5-Achs
Tisch/Tisch, das Rohteil blieb im Abspieler ganz; Manuel, 2026-10-11: „dann muss man das ändern“).

Wie restmaterial.QuaderAbtrag ein Höhenfeld über (x, y) des Jobs: je Zelle, bis wohin das Material
von oben weg ist. Steht das Werkzeug zwischen zwei Stationen senkrecht, trägt es mit seiner Form ab
wie dort (Quader.fahre_stuecke); steht es schräg, mit seinem Körper über die Länge der Schneide –
ein Zylinder, beim Kugelfräser eine Kapsel (Halbkugel unten) –, je Zelle der tiefste Punkt, den es
dort erreicht (`tiefste`). Andere Formen (Torus, Fase, Bohrer) zählen beim Abtragen schräg als
Zylinder mit ihrem Radius, in einem Eilgang mit ihrer Form (`stufen`). Zwischen zwei Stationen
fährt es so fein, dass weder die Spitze noch das Ende der Schneide mehr als
restmaterial.TEILSCHRITT springen.

Ein Höhenfeld kennt keine Hinterschnitte: Es zeigt, was von oben zu sehen ist. Kommt das Werkzeug
im Material flacher als FLACHSTE_ACHSE von der Seite oder von unten – mit irgendeinem Teil seiner
Schneide, nicht nur mit der Spitze –, baut fuer() keinen Abtrag (der Abspieler zeigt das Rohteil
dann wie bisher). Das Bild ersetzt nicht die Kollisionsprüfung: Was der Schaft oder der Halter
trifft, meldet „Kollision prüfen“.

Läuft ohne Oberfläche.
"""

import math

import numpy as np

from . import fraeserform as ff
from . import kern, uhren
from . import restmaterial as rm
from .job_operationen import operationen_von

FLACHSTE_ACHSE = 0.2  # z-Anteil der Werkzeugachse (zur Spindel), flacher im Material: kein Bild
SENKRECHT = 1e-9  # so wenig darf die Achse von +z abweichen, um senkrecht zu zählen
SCHNEIDE_ERSATZ = 3.0  # ohne Schneidenlänge am Werkzeug: so viele Durchmesser
VERTEILT_AB_STATIONEN = 300  # schräge Stationen sind teuer: ab so vielen die Nebenrechner
STATIONEN_JE_SCHRITT = 500  # Stationen zwischen zwei yield in bis_station_schritte()
# A rapid counts with a body this much slimmer: the grid (0.5 mm) knows the edge of a groove only
# that well, and a slanted tool going back along it would otherwise „hit“ the wall at full height.
EILGANG_SPIEL = 0.5  # mm on the radius
DREHUNG_JE_STUECK = 2.0  # degrees: rapids that swivel come in steps of 1° (reichweite.DREH_SCHRITT)
STUFEN = 8  # a rounded or conical piece of the tip as so many cylinders (stufen)
KERN_AB_TEILSCHRITTE = 10  # a rapid this long goes to the kernel: one call costs about as much


def tiefste(xs, ys, spitze, achse, radius, laenge, kugel=False):
    """Je Zelle (xs, ys, gleich geformt) der tiefste Punkt (z) des Werkzeugs mit der Spitze
    `spitze` und der Achse `achse` (Einheitsvektor von der Spitze zur Spindel, z > 0) – inf, wo es
    die Zelle nicht trifft. `laenge`: die Schneide; `kugel`: unten eine Halbkugel mit `radius`."""
    if kugel:
        mitte = np.asarray(spitze, dtype=float) + radius * np.asarray(achse, dtype=float)
        r2 = (xs - mitte[0]) ** 2 + (ys - mitte[1]) ** 2
        unten = np.where(
            r2 <= radius * radius,
            mitte[2] - np.sqrt(np.maximum(radius * radius - r2, 0.0)),
            np.inf,
        )
        schaft = _zylinder(xs, ys, mitte, achse, radius, max(laenge - radius, 0.0))
        return np.minimum(unten, schaft)
    return _zylinder(xs, ys, spitze, achse, radius, laenge)


def _zylinder(xs, ys, fuss, achse, radius, laenge):
    """tiefste() für einen Zylinder vom Mittelpunkt seiner Grundfläche `fuss` die Achse entlang:
    Je Zelle ist die Senkrechte (x, y, z) im Zylinder, wo ihr Abstand zur Achse höchstens der
    Radius ist (eine quadratische Ungleichung in z) und ihr Stück auf der Achse zwischen 0 und
    `laenge` liegt (linear in z)."""
    dx, dy, dz = (float(v) for v in achse)
    wx, wy = xs - fuss[0], ys - fuss[1]
    s0 = wx * dx + wy * dy  # das Stück auf der Achse auf Höhe des Fußes
    von = -s0 / dz  # z − Fuß, ab dem die Senkrechte über der Grundfläche liegt …
    bis = (laenge - s0) / dz  # … und bis zu dem unter der Deckfläche
    quer = wx * wx + wy * wy - s0 * s0 - radius * radius
    a = 1.0 - dz * dz
    if a < 1e-12:  # senkrecht: in der Zelle die ganze Grundfläche
        return np.where(quer <= 0.0, fuss[2] + von, np.inf)
    b = -2.0 * dz * s0
    diskriminante = b * b - 4.0 * a * quer
    wurzel = np.sqrt(np.maximum(diskriminante, 0.0))
    unten = np.maximum((-b - wurzel) / (2.0 * a), von)
    oben = np.minimum((-b + wurzel) / (2.0 * a), bis)
    return np.where((diskriminante >= 0.0) & (unten <= oben), fuss[2] + unten, np.inf)


def stufen(form, laenge):
    """The tool with the tip `form` (fraeserform.Form), cutting up to `laenge`, as cylinders that
    all fit into it: [(offset along the axis, radius, length, ball end?)]. A rapid must not „hit“
    with a corner the tool does not have – a countersink taken as a cylinder of its full diameter
    stood in the edge beside its own chamfer."""
    if form.nur_kugel:
        return [(0.0, form.radius, laenge, True)]
    ergebnis = []
    for s in form.stuecke:
        radien = [s.rho_bis] if s.art == ff.EBEN else np.linspace(s.rho_von, s.rho_bis, STUFEN + 1)
        for rho in radien:
            hoehe = float(s.hoehe(rho))
            if rho > 0.0 and hoehe <= laenge + 1e-9:
                ergebnis.append((hoehe, float(rho), max(laenge - hoehe, 0.0), False))
    return ergebnis


def _schlank(koerper):
    """The cylinders `koerper` (stufen) slimmer by EILGANG_SPIEL around the same axis – a ball end
    keeps its centre, so its tip moves up."""
    ergebnis = []
    for versatz, radius, laenge, kugel in koerper:
        schlank = max(radius - EILGANG_SPIEL, radius / 2)
        hoch = radius - schlank if kugel else 0.0
        ergebnis.append((versatz + hoch, schlank, max(laenge - hoch, 0.0), kugel))
    return ergebnis


class SchraegAbtrag(rm.QuaderAbtrag):
    """QuaderAbtrag mit der Achse des Werkzeugs je Station (`achsen`, Einheitsvektoren zur
    Spindel) und je Operation dem Werkzeug: `fraeser` wie dort (Form oder Radius, für senkrechte
    Stücke), `koerper` (Radius, Schneidenlänge, Kugel?) für schräge – beim Abtragen; `innen`
    (stufen) für schräge Eilgänge, ohne: wie `koerper`."""

    def __init__(
        self, quader, punkte, achsen, operation, gueltig, fraeser, koerper, aufmass, formen,
        innen=None,
    ):  # fmt: skip
        super().__init__(quader, punkte, operation, gueltig, fraeser, aufmass, formen)
        self.achsen = np.asarray(achsen, dtype=float).reshape(-1, 3)
        self.koerper = koerper
        innen = innen or {n: [(0.0, *k)] for n, k in koerper.items()}
        self.innen = {n: _schlank(k) for n, k in innen.items()}
        self.ausgelassen = 0  # rapids eilgaenge_ins_material() cannot judge

    def bis_station(self, index):
        """Trägt ab bis einschließlich Station `index`; zurück rechnet es von vorn."""
        for _ in self.bis_station_schritte(index):
            pass

    def eilgaenge_ins_material(self, eilgang, schwelle=rm.EILGANG_SCHWELLE):
        """[(station, depth in mm)] – the rapids that would take away stock still standing there,
        each along its own slanted axis (the inherited one takes every tool as upright: a rapid
        under 45° through 5 mm of stock was free for it). In order over all planes, from the full
        box – after a setup by hand from what the ones before left. Feeds only ever take stock
        away, so a rapid that is clear of an older state is clear: the feeds in between are driven
        only when one is not."""
        q = rm.Quader(*self.quader.gitter())
        q.anfang = self.quader.anfang
        if hasattr(self.quader, "anfang_umgespannt"):
            # What the setups before left is known a little too high (ANFANG_VORBEHALT).
            q.anfang = np.where(
                q.anfang < q.z_bis, np.maximum(q.anfang - rm.ANFANG_VORBEHALT, q.z_von), q.z_bis
            )
        q.zuruecksetzen()
        eilgang = np.asarray(eilgang, dtype=bool)
        faehrt = self.gueltig[1:] & self.gueltig[:-1]
        faehrt &= self.operation[1:] == self.operation[:-1]
        for k in self.anfaenge:  # the way from the operation before, with the new tool
            faehrt[k - 1] = self.gueltig[k]
        self.ausgelassen = 0
        # Feeds take away along the whole tool, as upright ones do: what the shank stands in is not
        # what this asks, and backing off along its own axis the flutes would „hit“ just that.
        box = q.x[-1] - q.x[0], q.y[-1] - q.y[0], q.z_bis - q.z_von
        lang = float(np.linalg.norm(box))
        koerper = {n: (r, laenge + lang, kugel) for n, (r, laenge, kugel) in self.koerper.items()}
        offen, ergebnis = 1, []  # the feeds from station `offen` on are not driven yet

        def uebergang(k):
            """The way from the operation before to station `k`: no axis turns on it."""
            _abtragen(q, np.array([self.anfaenge[k], self.punkte[k]]), self.achsen[[k, k]],
                      self.operation[[k, k]], np.ones(2, dtype=bool), self.fraeser, koerper,
                      np.array([1]))  # fmt: skip

        def abtragen(bis):
            k = np.arange(offen, bis)
            k = k[~eilgang[k]]
            for grenze in self.anfaenge:  # a path that begins with a feed
                if offen <= grenze < bis and not eilgang[grenze] and self.gueltig[grenze]:
                    uebergang(grenze)
            if len(k):
                _abtragen(q, self.punkte, self.achsen, self.operation, self.gueltig, self.fraeser,
                          koerper, k)  # fmt: skip

        for k in np.flatnonzero(faehrt & eilgang[1:]) + 1:
            uhren.atmen()  # only in uhren.atmend(): the window redraws
            tiefe = self._eilgang_tiefe(q, k)
            if tiefe is None:
                self.ausgelassen += 1
                continue
            if tiefe <= schwelle:
                continue
            abtragen(k)
            offen = k
            tiefe = self._eilgang_tiefe(q, k)
            if tiefe > schwelle:
                ergebnis.append((int(k), tiefe))
                if k in self.anfaenge:
                    uebergang(k)
                    continue
                _abtragen(q, self.punkte, self.achsen, self.operation, self.gueltig, self.fraeser,
                          koerper, np.array([k]))  # fmt: skip
        return ergebnis

    def _eilgang_tiefe(self, q, k):
        """How deep the rapid to station `k` goes into the stock `q` (mm) – None if it cannot
        tell: the tool too flat for a height field, or a swivel in one large step."""
        nummer = int(self.operation[k])
        koerper = self.innen[nummer]
        da, db = self.achsen[k - 1], self.achsen[k]
        a, b = self.punkte[k - 1], self.punkte[k]
        if k in self.anfaenge:  # no rotary axis turns on this way
            da, a = db, np.asarray(self.anfaenge[k], dtype=float)
        radius = max(self.koerper[nummer][0], *(r for _v, r, _l, _k in koerper))
        laenge = max(v + lang for v, _r, lang, _k in koerper)
        enden = np.array([a, b, a + laenge * da, b + laenge * db])
        unten, oben = enden.min(axis=0) - radius, enden.max(axis=0) + radius
        ix = slice(np.searchsorted(q.x, unten[0]), np.searchsorted(q.x, oben[0], "right"))
        iy = slice(np.searchsorted(q.y, unten[1]), np.searchsorted(q.y, oben[1], "right"))
        if ix.start >= ix.stop or iy.start >= iy.stop:
            return 0.0  # beside the stock
        hoch = q.h[ix, iy].max()
        if hoch <= unten[2]:
            return 0.0  # above it
        # Only the cells it can reach; and further down, each step only those under the tool: With
        # all of them for every step one diagonal rapid over a part 300 × 200 took 14 s.
        probe = q._streifen(ix.start, ix.stop)
        probe.y, probe.h = q.y[iy].copy(), probe.h[:, iy].copy()
        if min(da[2], db[2]) >= 1.0 - SENKRECHT:  # upright: with the shape of its tip
            probe.fahre_stuecke(a[None], b[None], self.fraeser[nummer])
            return float((q.h[ix, iy] - probe.h).max())
        winkel = math.degrees(math.acos(float(np.clip(np.dot(da, db), -1.0, 1.0))))
        if min(da[2], db[2]) < FLACHSTE_ACHSE or winkel > DREHUNG_JE_STUECK:
            return None
        for versatz, r, lang, kugel in koerper:
            punkte, achsen = np.array([a + versatz * da, b + versatz * db]), np.array([da, db])
            # The lowest point of the cylinder: the lower edge of its foot, or of the ball.
            tief = punkte[:, 2] + r * (achsen[:, 2] - 1.0 if kugel else -_quer(achsen))
            if hoch > tief.min():
                _stueck_fahren(probe, punkte, achsen, (r, lang, kugel))
        return float((q.h[ix, iy] - probe.h).max())

    def bis_station_schritte(self, index, je=STATIONEN_JE_SCHRITT):
        """bis_station() als Generator (der Abspieler rechnet im Takt): nach je `je` Stationen
        ein `yield`. Viele Stationen auf einmal (ab VERTEILT_AB_STATIONEN) rechnen die
        Nebenrechner in Stücken (stueck, restmaterial.verteilt_abtragen) – am Schwenkteil stand
        der Sprung im Abspieler sonst 0,8 s auf einem Kern (Manuel, 2026-10-17: „immer daran
        denken, dass alle Rechenkerne auch genutzt werden“). Rechnet der Rechenkern die schrägen
        Stücke (Rechnung 21, ein Prozess auf allen Kernen), bleiben die Nebenrechner weg – aber
        nur, wenn er sie wirklich geliefert hat: Kennt der beiliegende Kern die Rechnung nicht
        oder gibt es für das System keinen, verteilt es wie bisher."""
        index = min(max(0, index), self.letzte())
        if index + 1 < self.bis:
            self.quader.zuruecksetzen()
            self.bis = 0
        start = max(self.bis, 1)
        if index + 1 - start >= VERTEILT_AB_STATIONEN and (
            _abtragen(
                self.quader, self.punkte, self.achsen, self.operation, self.gueltig,
                self.fraeser, self.koerper, np.arange(start, index + 1), nur_kern=True,
            )
            or rm.verteilt_abtragen(
                self.quader, start, index, "schraeg_abtrag", "stueck",
                self.punkte, self.achsen, self.operation, self.gueltig, self.fraeser, self.koerper,
            )
        ):  # fmt: skip
            self.bis = index + 1
            return
        while start <= index:
            ende = min(index + 1, start + je)
            _abtragen(
                self.quader, self.punkte, self.achsen, self.operation, self.gueltig,
                self.fraeser, self.koerper, np.arange(start, ende),
            )  # fmt: skip
            self.bis = max(self.bis, ende)
            start = ende
            yield
        self.bis = max(self.bis, index + 1)


def stueck(gitter, punkte, achsen, operation, gueltig, fraeser, koerper):
    """Auch im Nebenrechner: die Stationen 1 … n − 1 (`punkte` (n, 3), die erste nur als Anfang)
    auf einem leeren Quader mit dem Raster `gitter` (restmaterial.Quader.gitter()) – gibt sein
    Höhenfeld zurück (restmaterial.verteilt_abtragen)."""
    q = rm.Quader(*gitter)
    punkte = np.asarray(punkte, dtype=float).reshape(-1, 3)
    achsen = np.asarray(achsen, dtype=float).reshape(-1, 3)
    _abtragen(
        q, punkte, achsen, np.asarray(operation), np.asarray(gueltig, dtype=bool), fraeser,
        koerper, np.arange(1, len(punkte)),
    )  # fmt: skip
    return q.h


def _abtragen(quader, punkte, achsen, operation, gueltig, fraeser, koerper, k, nur_kern=False):
    """Die Stationen `k` (je von k − 1 nach k) auf `quader`: senkrechte Stücke mit der Form des
    Fräsers (Quader.fahre_stuecke), schräge mit seinem Körper – je Werkzeug alle auf einmal im
    Rechenkern (Rechnung 21), sonst Stück für Stück hier (_schraeg). Die Reihenfolge ist gleich:
    Je Zelle bleibt das Tiefste.

    `nur_kern`: nur, wenn es schräge Stücke gibt und der Rechenkern sie alle rechnet – sonst
    False, und der Aufrufer nimmt seinen anderen Weg (die Nebenrechner). Was bis dahin schon
    abgetragen ist, schadet nicht: Dasselbe Stück zweimal ändert nichts."""
    k = k[gueltig[k - 1] & gueltig[k] & (operation[k - 1] == operation[k])]
    senkrecht = (achsen[k - 1, 2] >= 1.0 - SENKRECHT) & (achsen[k, 2] >= 1.0 - SENKRECHT)
    schraege = k[~senkrecht]
    mit_kern = bool(len(schraege)) and kern.bereit()
    if nur_kern and not mit_kern:
        return False
    for nummer, k_daten in koerper.items():
        stuecke = schraege[operation[schraege] == nummer]
        if not len(stuecke):
            continue
        if mit_kern:
            radius, laenge, kugel = k_daten
            neu = kern.abtragen_schraeg(
                quader.x, quader.y, quader.h, quader.z_von, rm.TEILSCHRITT, radius, laenge, kugel,
                punkte[stuecke - 1], punkte[stuecke], achsen[stuecke - 1], achsen[stuecke],
            )  # fmt: skip
            if neu is not None:
                quader.h[...] = neu
                continue
        if nur_kern:
            return False
        for i in stuecke:
            _schraeg(quader, punkte, achsen, i, k_daten)
    for nummer, form in fraeser.items():
        stuecke = k[senkrecht & (operation[k] == nummer)]
        if len(stuecke):
            quader.fahre_stuecke(punkte[stuecke - 1], punkte[stuecke], form)
    return True


def _quer(achsen):
    """How far the unit vectors `achsen` lean: the length of their part across z."""
    return np.hypot(achsen[:, 0], achsen[:, 1])


def _stueck_fahren(q, punkte, achsen, koerper):
    """One slanted piece from `punkte[0]` to `punkte[1]` on `q` – in the kernel if it is long."""
    if np.linalg.norm(punkte[1] - punkte[0]) >= KERN_AB_TEILSCHRITTE * rm.TEILSCHRITT:
        neu = kern.abtragen_schraeg(
            q.x, q.y, q.h, q.z_von, rm.TEILSCHRITT, *koerper, punkte[:1], punkte[1:], achsen[:1],
            achsen[1:],
        ) if kern.bereit() else None  # fmt: skip
        if neu is not None:
            q.h[...] = neu
            return
    _schraeg(q, punkte, achsen, 1, koerper)


def _schraeg(q, punkte, achsen, i, koerper):
    """Das Stück von Station i − 1 nach i mit schräger Achse, in Teilschritten."""
    radius, laenge, kugel = koerper
    a, b = punkte[i - 1], punkte[i]
    da, db = achsen[i - 1], achsen[i]
    winkel = math.acos(float(np.clip(np.dot(da, db), -1.0, 1.0)))
    schritte = max(1, math.ceil(max(np.linalg.norm(b - a), laenge * winkel) / rm.TEILSCHRITT))
    for t in np.arange(1, schritte + 1) / schritte:
        uhren.atmen()
        spitze = a + t * (b - a)
        achse = da + t * (db - da)
        achse = achse / np.linalg.norm(achse)
        ende = spitze + laenge * achse
        x_von, x_bis = min(spitze[0], ende[0]) - radius, max(spitze[0], ende[0]) + radius
        y_von, y_bis = min(spitze[1], ende[1]) - radius, max(spitze[1], ende[1]) + radius
        ix = slice(np.searchsorted(q.x, x_von), np.searchsorted(q.x, x_bis, "right"))
        iy = slice(np.searchsorted(q.y, y_von), np.searchsorted(q.y, y_bis, "right"))
        if ix.start >= ix.stop or iy.start >= iy.stop:
            continue
        xs, ys = np.meshgrid(q.x[ix], q.y[iy], indexing="ij")
        unten = tiefste(xs, ys, spitze, achse, radius, laenge, kugel)
        np.minimum(q.h[ix, iy], np.maximum(q.z_von, unten), out=q.h[ix, iy])


def koerper_von(tc):
    """(Radius, Schneidenlänge, Kugel?) des Werkzeugs am Controller – für schräge Stücke."""
    from .vierachs_schlichten import form_des_controllers

    form = form_des_controllers(tc)
    durchmesser = float(tc.Tool.Diameter.getValueAs("mm"))
    radius = form.radius if form is not None else durchmesser / 2
    laenge = 0.0
    hoehe = getattr(tc.Tool, "CuttingEdgeHeight", None)
    if hoehe is not None:
        laenge = float(hoehe.getValueAs("mm") if hasattr(hoehe, "getValueAs") else hoehe)
    if laenge <= 0.0:
        laenge = SCHNEIDE_ERSATZ * 2 * radius
    return radius, laenge, bool(form is not None and form.nur_kugel)


def innen_von(tc):
    """Das Werkzeug am Controller für schräge Eilgänge: Zylinder, die ganz in ihm liegen
    (stufen). Wo über der breitesten Stelle nur noch Hals oder Schaft ist – Scheibe, Kugel am
    Hals, Taster, Schwalbenschwanz, Fase, Senker –, endet es dort; ein Gewindefräser zählt mit seinem
    Kern."""
    from . import werkzeuge as wz
    from .werkzeuge_aus_cam import vom_controller

    form = rm._fraeser(tc)
    if not isinstance(form, ff.Form):
        form = ff.scheibe(float(form))
    laenge = koerper_von(tc)[1]
    w = vom_controller(tc)
    if w is None:
        return stufen(form, laenge)
    if w.schneidenlaenge > 0:
        laenge = min(laenge, w.schneidenlaenge)
    if w.art == wz.GEWINDEFRAESER:
        form = ff.scheibe((w.hals_d or w.durchmesser / 2) / 2)
    elif w.art == wz.NUTENFRAESER and w.schneidenbreite > 0:
        laenge = min(laenge, w.schneidenbreite)
    elif w.art == wz.SCHWALBENSCHWANZFRAESER:
        laenge = 0.0
    elif w.art == wz.BOHRER:
        # CAM gives a drill only the height of its point; behind it the drill is as thick.
        laenge = max(laenge, SCHNEIDE_ERSATZ * w.durchmesser)
    elif w.art == wz.TASTER:
        form = ff.kugel(w.durchmesser / 2)
        laenge = form.hoehe_rand
    elif w.art in (wz.LOLLIPOPFRAESER, wz.FASENFRAESER):
        laenge = form.hoehe_rand
    return stufen(form, laenge)


def ist_kasten(form):
    """Ist der Körper `form` ein Kasten längs der Achsen?"""
    box = form.BoundBox
    volumen = box.XLength * box.YLength * box.ZLength
    return volumen > 0 and abs(form.Volume - volumen) <= 1e-6 * volumen


def _von_der_seite(box, punkte, achsen, k, koerper, operation):
    """Fährt ein Vorschub nach einer der Stationen `k` flacher als FLACHSTE_ACHSE oder von unten
    mit seiner Schneide durch den Kasten – auch, wenn die Spitze neben ihm bleibt? Was er dort
    wegnimmt, kann ein Höhenfeld nicht sagen: Eine Stufe, unter 90° quer durchgefräst (Spitze
    4 mm hinter dem Teil), blieb in voller Höhe stehen."""
    k = k[np.minimum(achsen[k - 1, 2], achsen[k, 2]) < FLACHSTE_ACHSE]
    if not len(k):
        return False
    radius, laenge = (np.array([koerper[n][i] for n in operation[k]])[:, None] for i in (0, 1))
    enden = np.stack([
        punkte[k - 1], punkte[k], punkte[k - 1] + laenge * achsen[k - 1],
        punkte[k] + laenge * achsen[k],
    ])  # fmt: skip
    unten, oben = enden.min(axis=0) - radius, enden.max(axis=0) + radius
    kasten = np.array([[box.XMin, box.YMin, box.ZMin], [box.XMax, box.YMax, box.ZMax]])
    return bool(np.any(np.all((oben > kasten[0] + 1e-6) & (unten < kasten[1] - 1e-6), axis=1)))


def fuer(abfahrt, job, spitzen):
    """Der Abtrag für den Job, wenn sein Rohteil (im Grundjob) ein Kasten ist und jedes Werkzeug
    im Material von oben kommt – senkrecht oder schräg; sonst None. Eine von Hand umgespannte
    Aufspannung beginnt mit dem, was die davor übrig ließen (`quader.anfang`). `spitzen`: je
    Station die Spitze am Werkstück (abfahren.Abfahrt.am_werkstueck)."""
    from . import reichweite as rw
    from .kinematik import Kinematik

    grund = rw.grundjob_von(job)
    rohteil = getattr(grund, "Stock", None)
    form = getattr(rohteil, "Shape", None)
    if form is None or form.isNull() or hasattr(rohteil, "Radius"):
        return None
    if not ist_kasten(form):
        return None
    box = form.BoundBox
    if not abfahrt.stationen or not abfahrt.operationen:
        return None
    formen = [
        o.Shape
        for o in getattr(grund.Model, "Group", [])
        if getattr(o, "Shape", None) is not None and not o.Shape.isNull()
    ]
    if not formen:
        return None
    fraeser, koerper, innen, laenger = {}, {}, {}, {}
    for k, op in enumerate(abfahrt.operationen):
        if op.tc is None or getattr(op.tc, "Tool", None) is None:
            continue
        fraeser[k] = rm._fraeser(op.tc)
        koerper[k] = koerper_von(op.tc)
        innen[k] = innen_von(op.tc)
        laenger[k] = Kinematik(
            abfahrt.pruefung,
            op.aufnahme,
            rw.Einspannung(op.laenge + 1.0, op.lage),
            abfahrt.nullpunkt,
        )
    if not fraeser:
        return None
    punkte = np.asarray(spitzen, dtype=float).reshape(-1, 3)
    achsen = np.zeros_like(punkte)
    achsen[:, 2] = 1.0
    gueltig = np.zeros(len(abfahrt.stationen), dtype=bool)
    operation = np.array([s.operation for s in abfahrt.stationen], dtype=int)
    gemerkt = {}  # (Operation, Rundachsen) → Achse: In einer Ebene (3+2) bleibt sie gleich
    for i, s in enumerate(abfahrt.stationen):
        if s.operation not in fraeser or s.stellungen is None:
            continue
        # Simultan je Station eine Achse aus der Kinematik: das Prüffenster stand dabei 1,7 s
        # (szenario_wegkippen) – so zeichnet es sich zwischendurch neu (nur in uhren.atmend()).
        uhren.atmen()
        schluessel = (s.operation, tuple(sorted((b, round(w, 9)) for b, w in s.rund.items())))
        achse = gemerkt.get(schluessel)
        if achse is None:
            laenger_hier = np.asarray(laenger[s.operation].am_werkstueck(abfahrt.stellungen_an(i)))
            achse = punkte[i] - laenger_hier
            achse = achse / np.linalg.norm(achse)
            gemerkt[schluessel] = achse
        im_material = (
            punkte[i][2] < box.ZMax
            and box.XMin - 1.0 <= punkte[i][0] <= box.XMax + 1.0
            and box.YMin - 1.0 <= punkte[i][1] <= box.YMax + 1.0
        )
        if im_material and achse[2] < FLACHSTE_ACHSE:
            return None  # von der Seite oder von unten: das zeigt kein Höhenfeld
        achsen[i] = achse
        gueltig[i] = True
    eilgang = np.array([bool(s.eilgang) for s in abfahrt.stationen])
    vorschub = gueltig[1:] & gueltig[:-1] & (operation[1:] == operation[:-1]) & ~eilgang[1:]
    if _von_der_seite(box, punkte, achsen, np.flatnonzero(vorschub) + 1, koerper, operation):
        return None
    # Auch alles senkrecht: Gerufen wird es erst, wenn restmaterial.fuer_quader nicht ging – in
    # einer Ebene (3+2: die Rundachse steht, das Rohteil ist das des Grundjobs) nie. An Manuels
    # tiefer Tasche zeigte „Räumen T1 – Ebene A−90“ geprüft keinen Abtrag (2026-10-30: „vorschau
    # kein abtrag ? warum ?“).
    aufmass = next(
        (
            float(o.Aufmass)
            for o in reversed(operationen_von(job))
            if getattr(o, "Active", True) and hasattr(o, "Aufmass")
        ),
        0.0,
    )
    quader = rm.Quader(box.XMin, box.XMax, box.YMin, box.YMax, box.ZMin, box.ZMax)
    anfang = rm._anfang_umgespannt(grund, quader)
    if anfang is not None:
        quader.anfang = anfang
        quader.zuruecksetzen()
        quader.anfang_umgespannt = anfang.copy()
    return SchraegAbtrag(
        quader, punkte, achsen, operation, gueltig, fraeser, koerper, aufmass, formen, innen
    )
