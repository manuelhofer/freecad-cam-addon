# SPDX-License-Identifier: LGPL-2.1-or-later
"""Die Form eines Fräsers als Drehprofil – für die Hüllfläche der 4-Achs-Bearbeitung
(vierachs_huelle), den Abtrag in der Simulation und die Schneide in Abfahren und Kollision
(Spezifikation W-003, Stufe V5a).

Ein Fräser, der von außen auf das Teil zeigt, trifft es mit seiner Stirn. Beschrieben wird
deren Fläche als Profil: z ist die Höhe über der Spitze längs der Werkzeugachse, ρ der Abstand
von ihr. Ein Profil ist eine Folge von Stücken, jedes mit wachsendem ρ und nie fallendem z:

- EBEN: eine Scheibe, z fest (Schaftfräser, die Spitze des Fasenfräsers),
- BOGEN: ein erhabener Kreisbogen, die untere Hälfte eines Kreises (Kugel, Eckradius),
- HOHL: ein hohler Kreisbogen, die obere Hälfte eines Kreises (Radienfräser),
- GERADE: ein Kegel (Konik-, Fasenfräser, die Platten des Planfräsers).

Über dem letzten Stück geht der Fräser zylindrisch weiter. Die Maße kommen wie für sein Bild
und für CAM aus werkzeugform – so rechnet die Bahn mit dem Werkzeug, das man sieht.

Läuft ohne Oberfläche.
"""

import functools
import math
from dataclasses import dataclass, replace
from functools import cached_property

import numpy as np

from . import werkzeuge as wz
from . import werkzeugform as wf

EBEN, BOGEN, HOHL, GERADE = "eben", "bogen", "hohl", "gerade"
_GENAU = 1e-9  # mm – so nah gilt als dieselbe Stelle
_BOGEN_SCHRITT = math.radians(0.25)  # so fein wird ein Bogen für die konvexe Hülle unterteilt


@dataclass(frozen=True)
class Stueck:
    """Ein Stück des Profils von rho_von bis rho_bis (mm).

    EBEN hat die Höhe z_von; GERADE geht von z_von nach z_bis; BOGEN und HOHL liegen auf dem
    Kreis um `mitte` (ρ, z) mit `radius` – BOGEN auf seiner unteren, HOHL auf seiner oberen
    Hälfte."""

    art: str
    rho_von: float
    rho_bis: float
    z_von: float = 0.0
    z_bis: float = 0.0
    mitte: tuple = (0.0, 0.0)
    radius: float = 0.0

    def hoehe(self, rho):
        """z an den Stellen `rho` (numpy), die im Stück liegen müssen."""
        rho = np.asarray(rho, dtype=float)
        if self.art == EBEN:
            return np.full(rho.shape, self.z_von)
        if self.art == GERADE:
            breite = self.rho_bis - self.rho_von
            if breite <= _GENAU:
                return np.full(rho.shape, self.z_von)
            return self.z_von + (rho - self.rho_von) * ((self.z_bis - self.z_von) / breite)
        quer = np.sqrt(np.maximum(self.radius**2 - (rho - self.mitte[0]) ** 2, 0.0))
        return self.mitte[1] - quer if self.art == BOGEN else self.mitte[1] + quer

    def punkt(self, rho):
        """(ρ, z) an der Stelle `rho`."""
        return float(rho), float(self.hoehe(rho))

    def normale(self, rho):
        """Die Normale (ρ, z) an der Stelle `rho`, vom Fräser weg (nach unten, außen)."""
        if self.art == EBEN:
            return 0.0, -1.0
        if self.art == GERADE:
            d_rho, d_z = self.rho_bis - self.rho_von, self.z_bis - self.z_von
            laenge = math.hypot(d_rho, d_z)
            return d_z / laenge, -d_rho / laenge
        p_rho, p_z = self.punkt(rho)
        n_rho, n_z = (p_rho - self.mitte[0]) / self.radius, (p_z - self.mitte[1]) / self.radius
        return (n_rho, n_z) if self.art == BOGEN else (-n_rho, -n_z)

    def unterteilt(self):
        """Punkte (ρ, z) auf dem Stück, Bögen fein unterteilt – für die konvexe Hülle."""
        if self.art in (EBEN, GERADE):
            return [self.punkt(self.rho_von), self.punkt(self.rho_bis)]
        von, bis = (self._winkel(r) for r in (self.rho_von, self.rho_bis))
        anzahl = max(2, int(math.ceil(abs(bis - von) / _BOGEN_SCHRITT)) + 1)
        return [
            (
                self.mitte[0] + self.radius * math.cos(w),
                self.mitte[1] + self.radius * math.sin(w),
            )
            for w in np.linspace(von, bis, anzahl)
        ]

    def _winkel(self, rho):
        p_rho, p_z = self.punkt(rho)
        return math.atan2(p_z - self.mitte[1], p_rho - self.mitte[0])


@dataclass(frozen=True)
class Form:
    """Die Stirn eines Fräsers als Folge von Stücken (Stueck), von der Spitze (ρ = 0, z = 0)
    nach außen."""

    stuecke: tuple

    @property
    def radius(self):
        """Der größte Radius der Stirn (mm) – darüber geht der Fräser zylindrisch weiter."""
        return self.stuecke[-1].rho_bis

    @property
    def hoehe_rand(self):
        """z am Rand (ρ = radius)."""
        return float(self.stuecke[-1].hoehe(self.radius))

    @property
    def eben(self):
        """Nur eine Scheibe – der Schaftfräser."""
        return len(self.stuecke) == 1 and self.stuecke[0].art == EBEN

    @property
    def kugel(self):
        """Der Radius der Kugel an der Spitze (Kugel-, Konikfräser), sonst 0."""
        erstes = self.stuecke[0]
        if erstes.art == BOGEN and abs(erstes.mitte[0]) < _GENAU and erstes.rho_von < _GENAU:
            return erstes.radius
        return 0.0

    @property
    def nur_kugel(self):
        """Nichts als die Kugel – der Kugelfräser."""
        return len(self.stuecke) == 1 and self.kugel > 0

    @property
    def konvex(self):
        """Ohne hohle Stücke: Längs einer Kante ist die Höhe unter dem Fräser dann konkav."""
        return all(s.art != HOHL for s in self.stuecke)

    def aussen(self):
        """Die Form ohne Hohlkehle: jedes hohle Stück durch seine Sehne ersetzt. Die Sehne liegt
        unter dem Bogen – ein Fräser mit ihr bleibt höher, das Teil sicher. So rechnet die
        Hüllfläche den Radienfräser; seine Kehle rundet beim 4-Achs-Fräsen keine Kante."""
        if self.konvex:
            return self
        return Form(
            tuple(
                (
                    Stueck(
                        GERADE,
                        s.rho_von,
                        s.rho_bis,
                        z_von=float(s.hoehe(s.rho_von)),
                        z_bis=float(s.hoehe(s.rho_bis)),
                    )
                    if s.art == HOHL
                    else s
                )
                for s in self.stuecke
            )
        )

    def scheiben(self):
        """(Radius, Höhe) der ebenen Stücke und des Rands: Dort endet eine Kante, die unter dem
        Fräser herauskommt – diese Stellen rechnet vierachs_huelle genau."""
        ergebnis = [(s.rho_bis, s.z_von) for s in self.stuecke if s.art == EBEN]
        if not ergebnis or abs(ergebnis[-1][0] - self.radius) > _GENAU:
            ergebnis.append((self.radius, self.hoehe_rand))
        return ergebnis

    def hoehe(self, rho):
        """z über der Spitze im Abstand `rho` von der Achse (numpy); inf, wo der Fräser nicht
        ist (rho > radius)."""
        rho = np.asarray(rho, dtype=float)
        z = np.full(rho.shape, np.inf)
        for stueck in self.stuecke:
            drin = (rho >= stueck.rho_von - _GENAU) & (rho <= stueck.rho_bis + _GENAU)
            if drin.any():
                wert = stueck.hoehe(np.clip(rho, stueck.rho_von, stueck.rho_bis))
                z = np.where(drin, np.minimum(z, wert), z)
        return z

    def kammhoehe(self, schrittweite):
        """So hoch bleibt zwischen zwei Bahnen im Abstand `schrittweite` stehen (mm): die Höhe
        der Stirn in der Mitte dazwischen – 0 unter der Scheibe, inf, wenn die Bahnen weiter
        auseinander liegen als der Fräser breit ist."""
        return float(self.hoehe(schrittweite / 2))

    @cached_property
    def _huelle(self):
        """Die konvexe Hülle des Profils von unten: Punkte (ρ, z) und je Kante ihr Winkel gegen
        die Ebene quer zur Achse (rad, steigend) – die Seite des Fräsers als letzte, senkrecht."""
        punkte = [p for stueck in self.stuecke for p in stueck.unterteilt()]
        punkte.append((self.radius, self.hoehe_rand + max(self.radius, 1.0)))
        punkte.sort()
        unten = []
        for p in punkte:
            while len(unten) >= 2 and _kreuz(unten[-2], unten[-1], p) <= _GENAU * _GENAU:
                unten.pop()
            unten.append(p)
        rho = np.array([p[0] for p in unten])
        z = np.array([p[1] for p in unten])
        winkel = np.arctan2(np.diff(z), np.diff(rho))
        return rho, z, np.maximum.accumulate(winkel)

    def stuetze(self, neigung):
        """(ρ, z) der Stelle, mit der der Fräser eine Ebene zuerst berührt, deren Normale um
        `neigung` (rad, numpy, 0 … < π/2) gegen die Werkzeugachse geneigt ist – auf der Seite, zu
        der die Ebene ansteigt. Quer zur Achse (0) berührt die Mitte."""
        rho, z, winkel = self._huelle
        i = np.searchsorted(winkel, np.asarray(neigung, dtype=float), side="left")
        return rho[i], z[i]

    def mit_aufmass(self, aufmass):
        """Der Fräser um `aufmass` größer – rundum, wie von einer Kugel mit diesem Radius
        abgerollt –, wieder mit der Spitze bei z = 0. Wer damit rechnet, hebt das Ergebnis um
        `aufmass`: So bleibt das Aufmaß auch an steilen Wänden genau."""
        if aufmass <= 0:
            return self
        neu = []
        vorher = None  # (Punkt am Ende, Normale dort) des vorigen Stücks
        erstes = self.stuecke[0]
        if erstes.rho_von <= _GENAU and erstes.art != EBEN:
            # Eine Spitze auf der Achse (Bohrer, Kegel ohne ebene Stirn): Die Kugel rollt auch über
            # sie – ein Bogen von der Achse (Normale nach unten) bis zur Flanke. Ohne ihn begann die
            # Form erst neben der Achse, und die Zelle in der Mitte eines Lochs blieb im
            # Materialstand stehen (eine Nadel in voller Höhe, P-2026-10-25-41).
            neu.extend(
                _ecke(erstes.punkt(erstes.rho_von), (0.0, -1.0), erstes.normale(0.0), aufmass)
            )
        for stueck in self.stuecke:
            if vorher is not None:
                neu.extend(_ecke(vorher[0], vorher[1], stueck.normale(stueck.rho_von), aufmass))
            versetzt = _versetzt(stueck, aufmass)
            if versetzt is not None:
                neu.append(versetzt)
            vorher = (stueck.punkt(stueck.rho_bis), stueck.normale(stueck.rho_bis))
        neu.extend(_ecke(vorher[0], vorher[1], (1.0, 0.0), aufmass))  # zur Seite hin
        return Form(tuple(_gehoben(s, aufmass) for s in neu))

    def geschrumpft(self, mass):
        """The cutter thinner by `mass` all around (the body worn down by a ball of that radius),
        tip at z = 0 again – the counterpart of mit_aufmass. It answers "how deep is it in the
        part": moved up by `mass`, the thinner cutter touches the part exactly when the real one
        is `mass` deep in it, measured square to the surface. None where the outline has a sharp
        joint or a hollow piece (offsetting piece by piece would not be exact there)."""
        if mass <= 0:
            return self
        rand = self.radius - mass  # the shank gets thinner, too
        neu = []
        vorher = None
        for s in self.stuecke:
            if s.art == HOHL or (s.art == BOGEN and s.radius <= mass):
                return None
            von = s.normale(s.rho_von)
            if vorher is not None and math.hypot(von[0] - vorher[0], von[1] - vorher[1]) > 1e-6:
                return None
            vorher = s.normale(s.rho_bis)
            neu.append(_gehoben(_versetzt(s, -mass), -mass))
        if neu[0].rho_von > _GENAU or neu[-1].rho_von >= rand - _GENAU:
            return None  # a sharp tip on the axis, or nothing left of the last piece
        letztes = neu[-1]
        if letztes.rho_bis > rand:
            z_bis = float(letztes.hoehe(rand)) if letztes.art == GERADE else letztes.z_bis
            neu[-1] = replace(letztes, rho_bis=rand, z_bis=z_bis)
        return Form(tuple(neu))


def _kreuz(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _ecke(punkt, von, bis, radius):
    """Wo die Normale springt (eine Ecke), rollt die Kugel um die Ecke: ein Bogen um sie."""
    w_von, w_bis = math.atan2(von[1], von[0]), math.atan2(bis[1], bis[0])
    if w_bis - w_von <= 1e-12:
        return []
    return [
        Stueck(
            BOGEN,
            punkt[0] + radius * von[0],
            punkt[0] + radius * bis[0],
            mitte=punkt,
            radius=radius,
        )
    ]


def _versetzt(stueck, d):
    """Das Stück um `d` nach außen versetzt (längs seiner Normale); None, wenn es verschwindet."""
    s = stueck
    if s.art == EBEN:
        return Stueck(EBEN, s.rho_von, s.rho_bis, z_von=s.z_von - d)
    if s.art == GERADE:
        n_rho, n_z = s.normale(s.rho_von)
        return Stueck(
            GERADE,
            s.rho_von + d * n_rho,
            s.rho_bis + d * n_rho,
            z_von=s.z_von + d * n_z,
            z_bis=s.z_bis + d * n_z,
        )
    radius = s.radius + d if s.art == BOGEN else s.radius - d
    if radius <= _GENAU:
        return None
    faktor = radius / s.radius
    return Stueck(
        s.art,
        s.mitte[0] + (s.rho_von - s.mitte[0]) * faktor,
        s.mitte[0] + (s.rho_bis - s.mitte[0]) * faktor,
        mitte=s.mitte,
        radius=radius,
    )


def _gehoben(stueck, d):
    """Das Stück um `d` höher."""
    s = stueck
    return Stueck(
        s.art,
        s.rho_von,
        s.rho_bis,
        z_von=s.z_von + d,
        z_bis=s.z_bis + d,
        mitte=(s.mitte[0], s.mitte[1] + d),
        radius=s.radius,
    )


# --- Die Formen --------------------------------------------------------------------------


def scheibe(radius):
    """Schaftfräser: eine ebene Stirn."""
    return Form((Stueck(EBEN, 0.0, radius),))


def kugel(radius):
    """Kugelfräser: die untere Hälfte einer Kugel."""
    return Form((Stueck(BOGEN, 0.0, radius, mitte=(0.0, radius), radius=radius),))


def torus(radius, eckradius):
    """Torusfräser: eben bis radius − eckradius, dann gerundet."""
    if eckradius <= _GENAU:
        return scheibe(radius)
    if eckradius >= radius - _GENAU:
        return kugel(radius)
    innen = radius - eckradius
    return Form(
        (
            Stueck(EBEN, 0.0, innen),
            Stueck(BOGEN, innen, radius, mitte=(innen, eckradius), radius=eckradius),
        )
    )


def konik(radius, kegelwinkel, schneidenlaenge, radius_oben):
    """Konikfräser: Kugel mit `radius` an der Spitze, darüber der Kegel mit `kegelwinkel` (Grad,
    je Seite) bis zur Schneidenlänge, wo er `radius_oben` hat (werkzeugform.konus)."""
    alpha = math.radians(kegelwinkel)
    if alpha <= 1e-9:
        return kugel(radius)
    rho_t, z_t = radius * math.cos(alpha), radius * (1 - math.sin(alpha))
    if schneidenlaenge <= z_t + _GENAU or radius_oben <= rho_t + _GENAU:
        return kugel(radius)
    return Form(
        (
            Stueck(BOGEN, 0.0, rho_t, mitte=(0.0, radius), radius=radius),
            Stueck(GERADE, rho_t, radius_oben, z_von=z_t, z_bis=schneidenlaenge),
        )
    )


def kegel(radius_spitze, radius, hoehe, eckradius=0.0):
    """Fasenfräser: eben bis `radius_spitze` (0 = spitz), dann der Kegel bis `radius` in der
    Höhe `hoehe`. Mit `eckradius` ist die Ecke zwischen Plateau und Kegel gerundet (die
    Wendeplatte, etwa R 0,4): Der Bogen liegt tangential an beiden, die Kegellinie bleibt, wo
    sie ohne ihn läge – nur das Stück unter dem Ende des Bogens fehlt der Schneide. Ohne Plateau
    (oder mit einem schmaleren als der Bogen braucht) sitzt der Bogen auf der Achse."""
    breite = radius - radius_spitze
    e = max(float(eckradius), 0.0)
    if e <= _GENAU or breite <= _GENAU or hoehe <= _GENAU:
        stuecke = []
        if radius_spitze > _GENAU:
            stuecke.append(Stueck(EBEN, 0.0, radius_spitze))
        stuecke.append(Stueck(GERADE, radius_spitze, radius, z_von=0.0, z_bis=hoehe))
        return Form(tuple(stuecke))
    beta = math.atan2(hoehe, breite)  # der Kegel gegen die Waagerechte
    mitte = max(radius_spitze - e * math.tan(beta / 2), 0.0)
    ende = mitte + e * math.sin(beta)
    if ende >= radius - _GENAU:  # der Bogen wäre größer als der Kegel: ohne ihn
        return kegel(radius_spitze, radius, hoehe)
    z_ende = e * (1.0 - math.cos(beta))
    stuecke = []
    if mitte > _GENAU:
        stuecke.append(Stueck(EBEN, 0.0, mitte))
    stuecke.append(Stueck(BOGEN, mitte, ende, mitte=(mitte, e), radius=e))
    stuecke.append(
        Stueck(GERADE, ende, radius, z_von=z_ende, z_bis=z_ende + (radius - ende) * math.tan(beta))
    )
    return Form(tuple(stuecke))


def radien(radius_spitze, profilradius, radius):
    """Radienfräser: eben bis `radius_spitze` (die Führung), dann die Hohlkehle mit
    `profilradius` bis `radius` – ihr Mittelpunkt liegt auf der Höhe der Spitze, wie in
    werkzeugform.radienprofil."""
    mitte = radius_spitze + profilradius
    stuecke = []
    if radius_spitze > _GENAU:
        stuecke.append(Stueck(EBEN, 0.0, radius_spitze))
    stuecke.append(Stueck(HOHL, radius_spitze, radius, mitte=(mitte, 0.0), radius=profilradius))
    return Form(tuple(stuecke))


# Welche Arten eine Form haben; Form- und Gewindefräser kennt das Addon nicht genau genug.
ARTEN = (
    wz.SCHAFTFRAESER,
    wz.KUGELFRAESER,
    wz.TORUSFRAESER,
    wz.KONIKFRAESER,
    wz.SCHWALBENSCHWANZFRAESER,
    wz.LOLLIPOPFRAESER,
    wz.FASENFRAESER,
    wz.ENTGRATER,
    wz.RADIENFRAESER,
    wz.PLANFRAESER,
    wz.NUTENFRAESER,
)


def von_werkzeug(werkzeug):
    """Die Form eines Fräsers aus der Werkzeugverwaltung – mit denselben Maßen wie sein Bild
    (werkzeugform) –, oder None, wenn das Addon sie nicht kennt."""
    w = werkzeug
    r = w.durchmesser / 2
    if r <= 0 or w.art not in ARTEN:
        return None
    if w.art in (wz.KUGELFRAESER, wz.LOLLIPOPFRAESER):
        return kugel(r)
    if w.art == wz.TORUSFRAESER:
        return torus(r, min(wz.mass(w, "eckradius"), r))
    if w.art == wz.KONIKFRAESER:
        schneidenlaenge, winkel, oben = wf.konus(w)
        return konik(r, winkel, schneidenlaenge, oben)
    if w.art == wz.ENTGRATER:
        # Von unten gesehen der Kegel des Fasenfräsers – der Kegel darüber liegt in seinem
        # Schatten (hinterschneidend, umriss()).
        spitze, hoehe, _oben, _hals, _schraege = wf.entgrater(w)
        return kegel(spitze / 2, r, hoehe)
    if w.art == wz.FASENFRAESER:
        spitze, hoehe, _winkel = wf.kegel(w)
        ecke = float(w.eckradius or 0.0) if wz.hat_feld(w, "eckradius") else 0.0
        return kegel(spitze / 2, r, hoehe, ecke)
    if w.art == wz.RADIENFRAESER:
        profil, spitze, _hoehe = wf.radienprofil(w)
        return radien(spitze / 2, profil, r)
    if w.art == wz.PLANFRAESER:
        return _planfraeser(w, r)
    if w.art == wz.NUTENFRAESER and wz.wert(w, "eckradius") > 0:
        # Die Scheibe mit Eckradius (die Vollradius-Platte): von unten wie ein Torusfräser.
        return torus(r, min(wz.wert(w, "eckradius"), wz.mass(w, "schneidenbreite") / 2, r))
    # Schaft-, Nuten-, Schwalbenschwanzfräser: Was über der Stirn schmaler wird, trifft von
    # außen nichts zuerst.
    return scheibe(r)


def _planfraeser(w, r):
    """Die Platten schneiden unten mit dem Einstellwinkel – wie im Bild (werkzeugform)."""
    ap = wz.mass(w, "schneidenlaenge")
    kappa = wz.wert(w, "einstellwinkel") or 90.0
    innen = ap / math.tan(math.radians(kappa)) if kappa < 89.9 else 0.0
    if innen <= _GENAU or innen >= r:
        return scheibe(r)
    return kegel(r - innen, r, ap)


# --- Der Umriss von der Seite (Schräge Bohrung) --------------------------------------------
# Die Form oben beschreibt nur die Stirn – was von unten zuerst trifft. Unter einen Überhang
# reicht ein Werkzeug nur, wenn seine Schneide seitlich über Hals und Schaft vorsteht (Manuel,
# 2026-11-27: „soll aber mit allen vollradien gehen ... oder mit allem was nen hinterschnitt
# eröglicht halt“): Vollradius- und Scheibenfräser, Lollipop, Schwalbenschwanz. Dafür der ganze
# Fräser als Drehkörper, je Höhe sein Radius – dieselben Maße wie sein Bild (werkzeugform).

SCHNEIDE, HALS, SCHAFT, HALTER = "schneide", "hals", "schaft", "halter"
UMRISS_SCHRITT = 0.02  # mm – so fein wird eine gerundete Schneide in der Höhe unterteilt
# Arten, deren Schneide über Hals und Schaft vorstehen kann. Formfräser fehlen: Ihr Profil
# kennt das Addon nicht (sein Bild deutet es nur an).
HINTERSCHNEIDEND = (
    wz.NUTENFRAESER,
    wz.LOLLIPOPFRAESER,
    wz.SCHWALBENSCHWANZFRAESER,
    wz.ENTGRATER,
)


@dataclass(frozen=True)
class Umriss:
    """Der ganze Fräser von der Seite als Drehkörper: Abschnitte [h_von, h_bis] (mm über der
    Spitze) mit dem größten Radius darin (`radius`, für Kollision und Lage) und dem kleinsten
    (`radius_min`, für den Rest zwischen zwei Bahnen), je Abschnitt sein Stück (SCHNEIDE, HALS,
    SCHAFT, HALTER). Abschnitte dürfen sich überlappen (der Hals sitzt mitten auf der Kugel des
    Lollipops) – es zählt jeder."""

    h_von: tuple
    h_bis: tuple
    radius: tuple
    radius_min: tuple
    stueck: tuple

    def arrays(self):
        """(h_von, h_bis, radius, radius_min, schneidet) als numpy-Felder."""
        return self._arrays

    @cached_property
    def _arrays(self):
        return (
            np.array(self.h_von, dtype=float),
            np.array(self.h_bis, dtype=float),
            np.array(self.radius, dtype=float),
            np.array(self.radius_min, dtype=float),
            np.array([s == SCHNEIDE for s in self.stueck]),
        )

    @property
    def r_max(self):
        """Der größte Radius der Schneide (mm)."""
        return max(r for r, s in zip(self.radius, self.stueck, strict=True) if s == SCHNEIDE)

    @property
    def h_mitte(self):
        """Die Höhe über der Spitze, in der die Schneide am weitesten reicht – die Mitte der
        Abschnitte mit dem größten Radius (Scheibe: ihre Mitte, Lollipop: die Kugelmitte)."""
        r = self.r_max
        hoehen = [
            (a, b)
            for a, b, rr, s in zip(self.h_von, self.h_bis, self.radius, self.stueck, strict=True)
            if s == SCHNEIDE and rr >= r - 1e-6
        ]
        return (min(a for a, _b in hoehen) + max(b for _a, b in hoehen)) / 2

    @property
    def schneide_oben(self):
        """Bis wohin die Schneide reicht (mm über der Spitze)."""
        return max(b for b, s in zip(self.h_bis, self.stueck, strict=True) if s == SCHNEIDE)

    @property
    def ueberstand(self):
        """So weit steht die Schneide seitlich über das vor, was über ihrer weitesten Stelle sitzt
        (Hals, Schaft, Halter) – so tief reicht sie höchstens unter einen Rand (mm; Simtek nennt es
        tmax). 0, wenn darüber nichts schmaler ist."""
        mitte = self.h_mitte
        darueber = [
            (a, r)
            for a, b, r, s in zip(self.h_von, self.h_bis, self.radius, self.stueck, strict=True)
            if s != SCHNEIDE and b > mitte + 1e-9
        ]
        if not darueber:
            return 0.0
        # Das Stück gleich darüber (der Hals): Was weiter oben dicker ist (Schaft, Halter), bleibt
        # über dem Teil oder stößt an – das rechnet die Bahn.
        return max(self.r_max - min(darueber)[1], 0.0)

    def _tiefe(self, versatz):
        """Wie weit die Schneide in der Höhe h_mitte + versatz (numpy) hinter ihrer weitesten
        Stelle zurückbleibt (mm, mit dem kleinsten Radius je Abschnitt); inf außerhalb."""
        h_a, h_b, _r, r_min, schneidet = self.arrays()
        h = self.h_mitte + np.asarray(versatz, dtype=float)
        drin = schneidet[None, :] & (h[:, None] >= h_a[None, :] - 1e-9)
        drin &= h[:, None] <= h_b[None, :] + 1e-9
        r = np.where(drin, r_min[None, :], -np.inf).max(axis=1)
        return self.r_max - r

    def _neigungen(self, neigung):
        steigung = math.tan(math.radians(abs(neigung)))
        return np.linspace(-steigung, steigung, 5) if steigung > 0 else np.zeros(1)

    def _kontakt(self, steigung):
        """(Versatz der Berührstelle von h_mitte, Tiefe dort) an einer Wand mit `steigung`."""
        h_a, h_b, _r, _r_min, schneidet = self.arrays()
        t = np.linspace(h_a[schneidet].min(), h_b[schneidet].max(), 801) - self.h_mitte
        d = self._tiefe(t) + steigung * t
        i = int(np.argmin(d))
        return float(t[i]), float(d[i])

    def kammhoehe(self, abstand, neigung=0.0):
        """So viel bleibt an einer Wand zwischen zwei Bahnen stehen, die `abstand` (mm)
        übereinander liegen – aus dem Profil der Schneide. Mit `neigung` (Grad) ist die Wand
        gegen die Achse geneigt, je nach Seite bis so weit hin und her: Eine gerade Schneide
        (T-Nutenfräser) liegt dann nur mit einer Ecke an – an Manuels Testteil (3°) ließ der
        Abstand für die senkrechte Wand 0,06 statt 0,01 mm stehen."""
        schlimmste = 0.0
        for steigung in self._neigungen(neigung):
            c, d0 = self._kontakt(steigung)
            t = np.linspace(c, c + max(abstand, 0.0), 81)
            hier = self._tiefe(t) + steigung * t
            davor = self._tiefe(t - abstand) + steigung * (t - abstand)
            schlimmste = max(schlimmste, float((np.minimum(hier, davor) - d0).max()))
        return schlimmste

    @functools.lru_cache(maxsize=64)  # noqa: B019 – der Umriss ist unveränderlich und klein
    def kontakt_versatz(self, neigung=0.0):
        """So weit (mm) liegt die Berührstelle an einer um `neigung` (Grad) geneigten Wand
        höchstens über oder unter h_mitte – um so viel müssen die Höhen über die Ränder hinaus,
        damit die Wand bis an die Kante fertig wird."""
        return max(abs(self._kontakt(s)[0]) for s in self._neigungen(neigung))

    @functools.lru_cache(maxsize=64)  # noqa: B019 – der Umriss ist unveränderlich und klein
    def abstand_fuer(self, kammhoehe, neigung=0.0):
        """Der größte Abstand zweier Bahnen (mm), bei dem höchstens `kammhoehe` stehen bleibt."""
        unten, oben = 0.0, max(self.schneide_oben, UMRISS_SCHRITT)
        if self.kammhoehe(oben, neigung) <= kammhoehe:
            return oben
        for _ in range(30):
            mitte = (unten + oben) / 2
            if self.kammhoehe(mitte, neigung) <= kammhoehe:
                unten = mitte
            else:
                oben = mitte
        return max(unten, UMRISS_SCHRITT)


def _eingetragen(werkzeug, feld):
    """Das Maß, wie es eingetragen ist – 0, wenn nicht (keine Schätzung wie werkzeuge.mass): Ein
    geschätzter Hals gäbe einen Hinterschnitt vor, den das Werkzeug nicht hat."""
    if not wz.hat_feld(werkzeug, feld):
        return 0.0
    return float(getattr(werkzeug, feld, 0.0) or 0.0)


def _gerundet(von, bis, radius_bei):
    """Abschnitte eines gerundeten Stücks: je UMRISS_SCHRITT der größte und kleinste Radius."""
    anzahl = max(1, int(math.ceil((bis - von) / UMRISS_SCHRITT - 1e-9)))
    ergebnis = []
    for i in range(anzahl):
        a = von + (bis - von) * i / anzahl
        b = von + (bis - von) * (i + 1) / anzahl
        werte = [radius_bei(x) for x in np.linspace(a, b, 5)]
        ergebnis.append((a, b, max(werte), min(werte), SCHNEIDE))
    return ergebnis


def _schneide_umriss(w):
    """[(h_von, h_bis, radius, radius_min, SCHNEIDE)] der Schneide – und bis wohin sie reicht."""
    r = w.durchmesser / 2
    if w.art == wz.NUTENFRAESER:
        b = _eingetragen(w, "schneidenbreite") or float(wz.mass(w, "schneidenbreite"))
        e = min(wz.wert(w, "eckradius"), b / 2, r)
        if e <= _GENAU:
            return [(0.0, b, r, r, SCHNEIDE)], b

        def rand(h):
            if h < e:
                return r - e + math.sqrt(max(e * e - (e - h) ** 2, 0.0))
            if h > b - e:
                return r - e + math.sqrt(max(e * e - (h - (b - e)) ** 2, 0.0))
            return r

        teile = _gerundet(0.0, e, rand)
        if b - 2 * e > _GENAU:
            teile.append((e, b - e, r, r, SCHNEIDE))
        return teile + _gerundet(b - e, b, rand), b
    if w.art == wz.LOLLIPOPFRAESER:
        return _gerundet(0.0, 2 * r, lambda h: math.sqrt(max(r * r - (h - r) ** 2, 0.0))), r
    if w.art == wz.ENTGRATER:
        spitze, unten, oben, hals, _schraege = wf.entgrater(w)

        def doppelkegel(x):
            if x <= unten:
                return spitze / 2 + (r - spitze / 2) * (x / unten if unten > 0 else 1.0)
            return r + (hals - r) * ((x - unten) / oben if oben > 0 else 1.0)

        return _gerundet(0.0, unten + oben, doppelkegel), unten + oben
    if w.art == wz.SCHWALBENSCHWANZFRAESER:
        h = float(wz.mass(w, "schneidenlaenge"))
        oben = max(r - h / math.tan(math.radians(min(max(wz.wert(w, "flankenwinkel"), 1.0), 89.0))),
                   r * 0.15)  # fmt: skip
        return _gerundet(0.0, h, lambda x: r + (oben - r) * x / h if h > 0 else r), h
    lc = float(wz.mass(w, "schneidenlaenge")) or 2 * r
    return [(0.0, lc, r, r, SCHNEIDE)], lc


def umriss(werkzeug, halter=None, laenge=0.0):
    """Der Umriss (Umriss) eines Fräsers aus der Werkzeugverwaltung – Schneide, Hals, Schaft und
    mit einem geraden Halter (halter.Halter) und der Länge ab Spindelnase `laenge` auch der Halter
    –, oder None, wenn das Addon die Art nicht kennt. Hals nur, wenn seine Länge eingetragen ist
    (ohne: der Schaft gleich über der Schneide), sein Ø eingetragen oder so dick wie der Schaft;
    der Schaft eingetragen oder so dick wie die Schneide – wie ringnut_bahn.profil."""
    w = werkzeug
    if w is None or w.durchmesser <= 0 or w.art not in ARTEN:
        return None
    teile, oben = _schneide_umriss(w)
    d = float(w.durchmesser)
    schaft = _eingetragen(w, "schaft") or d
    hals_d = _eingetragen(w, "hals_d") or schaft
    hals_l = _eingetragen(w, "hals_laenge")
    if hals_l > 0:
        teile.append((oben, oben + hals_l, hals_d / 2, hals_d / 2, HALS))
        oben += hals_l
    gerade = halter is not None and not getattr(halter, "gewinkelt", False) and laenge > 0
    ende = laenge - halter.laenge if gerade else max(float(wz.laenge_fuer_cam(w)), oben)
    if ende > oben + _GENAU:
        teile.append((oben, ende, schaft / 2, schaft / 2, SCHAFT))
    if gerade:
        z = 0.0
        for abschnitt in halter.abschnitte:
            if abschnitt.laenge <= 0:
                continue
            r = max(abschnitt.d_oben, abschnitt.d_unten) / 2
            teile.append((laenge - z - abschnitt.laenge, laenge - z, r, r, HALTER))
            z += abschnitt.laenge
    return Umriss(*(tuple(t[i] for t in teile) for i in range(5)))


def hinterschneidend(werkzeug, halter=None, laenge=0.0):
    """Reicht die Schneide dieses Werkzeugs seitlich unter einen Rand (Umriss.ueberstand > 0)?"""
    if werkzeug is None or werkzeug.art not in HINTERSCHNEIDEND:
        return False
    u = umriss(werkzeug, halter, laenge)
    return u is not None and u.ueberstand > 0.05
