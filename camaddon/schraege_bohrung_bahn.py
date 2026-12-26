# SPDX-License-Identifier: LGPL-2.1-or-later
"""3 Achsen, die schräge Bohrung (Manuel, 2026-11-27, sein Testteil
beispiele/testteil_schräge_bohrung_mit_rundnutfraeser.FCStd: Scheibe Ø 100 × 30, darin eine
Bohrung Ø 50, 3° gegen Z geneigt): „das schräge loch mit einer dreiachs maschine … herausarbeiten
… an der drei achs muss man vorbohren … so das eben die seiten noch nicht beschädigt werden … dann
vll wenn das loch zu gross ist mit einem fräser vorarbeiten wie eine tasche … und dann eben mit so
einer rundplatte an einem halter … rausarbeiten den hinterschnitt“; gleich danach: „soll aber mit
allen vollradien gehen ... oder mit allem was nen hinterschnitt ermöglicht halt“.

Von oben gesehen hängt die eine Hälfte der Wand über (unten weiter außen als oben, bis
(z_oben − z_unten) · tan Neigung), die andere liegt offen. Drei Schritte:

- **Erkennen** (schraege_bohrungen): eine ganze Zylinderfläche mit Material außen (die Wand einer
  Bohrung), deren Achse um NEIGUNG_MIN … NEIGUNG_MAX gegen Z geneigt ist, oben offen, durchgehend
  oder mit Boden.
- **Vorbohren** (vorbohr_zylinder, vorbohrer, vorbohr_bahn): der größte senkrechte Zylinder, der
  über die ganze Höhe mit dem Aufmaß in die Bohrung passt – seine Achse mitten zwischen den Mitten
  oben und unten, sein Radius R − halber Versatz (am Testteil Ø 50 − 1,57) –, darin der größte
  Bohrer, der passt; gebohrt wie „Bohren“ (bohren.planen: Spitze unter den Grund, Hübe ab 3 × D).
- **Vorarbeiten** (vorarbeit_bohrung): bleibt nach dem Bohren rundum mehr als VORARBEITEN_AB
  stehen, räumt der Schaftfräser den senkrechten Zylinder aus wie „Bohrung fräsen“ (bohrung_bahn,
  Helix und Ringe, Gleichlauf) – nichts davon kommt näher als das Aufmaß an die Wand. Je Tiefe
  enger (der Querschnitt geschnitten mit allen darüber) brächte nichts: Die Scheibe danach fährt
  ohnehin jede Höhe; was der senkrechte Zylinder mehr stehen lässt (an der offenen Seite oben bis
  zum Versatz), ist so viel wie an der überhängenden unten und bleibt unter ihrem Überstand.
- **Fertig** (fertig_planen): mit einem Werkzeug, dessen Schneide seitlich über Hals und Schaft
  vorsteht (fraeserform.Umriss: Vollradius- und Scheibenfräser, Lollipop, Schwalbenschwanz), die
  ganze Wand in Höhenlinien (z fest, rundum), der Abstand der Höhen aus der Kammhöhe am Profil der
  Schneide. Je Höhe und Richtung rückt die Achse so weit hinaus, wie der ganze Umriss – Schneide,
  Hals, Schaft, Halter – in die Bohrung passt (die Schneide mit dem Aufmaß, alles andere mit
  SPIEL_HALS mehr): Die Schneide tangiert dann die schräge Wand, nie hinein. Wo der Hals zuerst
  anstößt, bleibt Rest (Fertigbahn.rest – „reicht nicht“ mit Zahl). Von oben nach unten: Die
  Späne fallen durch das offene Loch, die Scheibe schneidet unten frisch und oben nur noch, was die
  Höhe davor stehen ließ. Je Höhe auf der schrägen Achse hinab, auf einem Halbkreis tangential an
  die Wand, ein Umlauf im Gleichlauf (M3: gegen den Uhrzeigersinn, das Material rechts), ein Stück
  weiter, auf einem Halbkreis zurück zur Mitte; am Ende auf der Achse hinauf bis über das Teil.
  Mehrere Bohrungen nacheinander (fertig_alle). Nur, wenn Vorbohren und Vorarbeiten genug frei
  machen (vorarbeit_grund), mit Boden keine Scheibe (boden_grund).

Gerechnet wird die Wand als Zylinder (Achse, Radius) – genau, ohne Netz: Der waagrechte Schnitt
des Werkzeugs auf einer Höhe ist ein Kreis, sein Abstand zur schrägen Achse am weitesten Punkt
bestimmt, wie viel Luft zur Wand bleibt (_weitester). Über dem oberen Rand bis zur Oberkante des
Teils gilt die Bohrung als weiterlaufend (auf der sicheren Seite). Die eigene Prüfung (pruefen)
fährt jede Bahn in Stücken ab. Gerechnet in x, y, z des Jobs (bahn.Punkt, z die Spitze des
Werkzeugs). Läuft ohne Oberfläche.
"""

import math
from collections import OrderedDict
from dataclasses import dataclass, field

import numpy as np

from . import bahn as bn
from . import bohren as bh
from . import bohrung_bahn as bb
from . import einheiten, shape_caches
from . import formteile as ft
from . import fraeserform as ff
from . import vierachs_bahn as vb
from .sprache import tr

NEIGUNG_MIN = 0.05  # Grad – flacher geneigt ist es eine senkrechte Bohrung (bohrung_bahn)
NEIGUNG_MAX = 20.0  # Grad – steiler: anstellen (5 Achsen) oder umspannen
GLEICH = 1e-6
AUFMASS_VOR = 0.3  # mm – so viel lassen Vorbohren und Vorarbeiten an der Wand stehen
VORARBEITEN_AB = 1.0  # mm – steht nach dem Bohren rundum mehr, räumt erst der Schaftfräser
# mm – so weit bleiben Hals, Schaft und Halter von der Wand: das Rundlaufen eines langen Halses,
# das Toleranzfeld der Bohrung (wie ringnut_bahn.SPIEL, dort 0,3 an einer fertigen Bohrung; hier
# rechnet die Bahn mit dem Modell).
SPIEL_HALS = 0.2
KAMMHOEHE = 0.01  # mm – Vorschlag, wie beim 3D-Schlichten (schlichten3d_bahn.GRATHOEHE)
# So viel der Kammhöhe gehört den Sehnen im Umlauf (richtungen_fuer), der Rest dem Abstand der
# Höhen: Kamm und Sehne liegen an derselben Stelle übereinander – fest 180 Punkte gaben an
# Manuels Teil 0,0125–0,0135 statt 0,01 mm (Zweifler 2026-11-27). 0,15: 250–290 Punkte je
# Umlauf.
SEHNE_ANTEIL = 0.15
# … und so viel bleibt frei: Kamm und Sehne an der geneigten Wand, waagrecht gemessen auf einem
# feinen Raster (test_schraege_bohrung), gaben mit 0,85 + 0,15 noch 0,0102–0,0103 bei 0,01.
KAMM_RESERVE = 0.05
RICHTUNGEN_MIN = 36
RICHTUNGEN_MAX = 2000
RICHTUNGEN_WAHL = 48  # … für die Wahl des Werkzeugs (nur Reichweite und Zeit)
REST_OK = 0.02  # mm – so viel darf unter einem Überhang stehen bleiben (neben der Kammhöhe)
UEBERLAUF_WINKEL = 10.0  # Grad – so weit fährt der Umlauf über seinen Anfang hinaus
ZUSTELLUNG_ANTEIL = 1.0  # × Schneidenlänge – höchstens so tief je Lage beim Vorarbeiten
_FORMEN = 8  # so viele Formen merkt sich schraege_bohrungen

_GEMERKT = OrderedDict()
shape_caches.register(_GEMERKT)


@dataclass(frozen=True)
class SchraegeBohrung:
    """Eine Bohrung, deren Achse gegen Z geneigt ist."""

    name: str  # die Zylinderfläche („Face4“)
    punkt: tuple  # (x, y, z) auf der Achse
    achse: tuple  # Einheitsvektor, nach oben (z > 0)
    radius: float
    z_oben: float  # bis hier ist die Wand ganz herum
    z_unten: float
    durch: bool
    z_frei: float  # darüber steht nichts mehr (die Oberkante des Teils)

    @property
    def neigung(self):
        """Grad gegen Z."""
        return math.degrees(math.acos(min(1.0, abs(self.achse[2]))))

    @property
    def hinterschnitt(self):
        """So weit hängt die Wand über (mm): oben gegen unten versetzt."""
        return (self.z_oben - self.z_unten) * math.tan(math.radians(self.neigung))

    def mitte(self, z):
        """(x, y) der Achse in der Höhe z."""
        t = (z - self.punkt[2]) / self.achse[2]
        return (self.punkt[0] + t * self.achse[0], self.punkt[1] + t * self.achse[1])

    def text(self):
        """„Ø 50, 3° schräg, 30 tief“ – für die Liste der Flächen."""
        return tr(
            "sb.bohrung",
            d=einheiten.text(2 * self.radius, einheiten.LAENGE),
            winkel=f"{round(self.neigung, 1):g}",
            tiefe=einheiten.text(self.z_oben - self.z_unten, einheiten.LAENGE),
        )


# --- Erkennen --------------------------------------------------------------------------------


def schraege_bohrungen(form, namen=None):
    """[SchraegeBohrung] – die geneigten Bohrungen der Form (nur `namen`, wenn gegeben). Gemerkt
    je Form: Der Assistent fragt bei jedem Klick nach denselben Flächen."""
    try:
        schluessel = form.hashCode()
    except AttributeError:
        return []
    alle = _GEMERKT.get(schluessel)
    if alle is None:
        alle = (form, _erkennen(form))
        _GEMERKT[schluessel] = alle
        while len(_GEMERKT) > _FORMEN:
            _GEMERKT.popitem(last=False)
    else:
        _GEMERKT.move_to_end(schluessel)
    liste = alle[1]
    if namen is None:
        return list(liste)
    namen = set(namen)
    return [b for b in liste if b.name in namen]


def ist_schraege_bohrung(form, name):
    """Ist die Fläche `name` die Wand einer schrägen Bohrung?"""
    return bool(schraege_bohrungen(form, [name]))


def _erkennen(form):
    import FreeCAD
    import Part

    from . import stl_teil

    if not hasattr(form, "Faces"):
        return []
    # Ein Körper aus einem STL hat nur ebene Dreiecke, keine Zylinder – nicht alle durchgehen (am
    # Geist 68 242 Flächen, sechsmal 3,2 s, in denen das Fenster stand; 2026-11-29).
    if stl_teil.daten(form) is not None:
        return []
    ergebnis = []
    z_frei = _oberkante(form)
    for nummer, flaeche in ft.mit_namen(form, None):
        zylinder = flaeche.Surface
        if not isinstance(zylinder, Part.Cylinder):
            continue
        u = zylinder.Axis
        if u.z < 0:
            u = -u
        neigung = math.degrees(math.acos(min(1.0, u.z)))
        if not NEIGUNG_MIN <= neigung <= NEIGUNG_MAX:
            continue
        u0, u1, v0, v1 = flaeche.ParameterRange
        if u1 - u0 < 2 * math.pi - 1e-6:
            continue  # nur ein Stück eines Zylinders: keine ganze Bohrung
        mitte = zylinder.Center
        punkt = flaeche.valueAt((u0 + u1) / 2, (v0 + v1) / 2)
        normale = flaeche.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
        w = mitte - punkt
        zur_achse = w - u * w.dot(u)
        if normale.dot(zur_achse) <= 0:
            continue  # die Normale zeigt von der Achse weg: ein Zapfen, keine Bohrung
        ringe = sorted(
            (k for k in flaeche.Edges if k.isClosed()),
            key=lambda k: sum(p.z for p in k.discretize(24)),
        )
        if len(ringe) != 2:
            continue
        unterer = [p.z for p in ringe[0].discretize(72)]
        z_unten = max(unterer)  # darüber ist die Wand ganz herum
        z_tiefst = min(unterer)  # darunter Luft (durchgehend) oder der Boden
        z_oben = min(p.z for p in ringe[1].discretize(72))
        if z_oben - z_unten < 1e-3:
            continue
        b = SchraegeBohrung(
            f"Face{nummer + 1}",
            (float(mitte.x), float(mitte.y), float(mitte.z)),
            (float(u.x), float(u.y), float(u.z)),
            float(zylinder.Radius),
            float(z_oben),
            float(z_unten),
            False,
            z_frei,
        )
        x, y = b.mitte(z_oben + 0.5)
        if form.isInside(FreeCAD.Vector(x, y, z_oben + 0.5), 1e-6, True):
            continue  # oben zu: von oben kommt nichts hinein
        x, y = b.mitte(z_tiefst - 0.5)
        durch = not form.isInside(FreeCAD.Vector(x, y, z_tiefst - 0.5), 1e-6, True)
        ergebnis.append(
            SchraegeBohrung(
                b.name, b.punkt, b.achse, b.radius, b.z_oben, b.z_unten, durch, b.z_frei
            )
        )
    return ergebnis


def _oberkante(form):
    """Das höchste z des Teils – genau: Die BoundBox schließt die ganze Zylinderfläche ein (am
    Testteil 32,65 statt 30)."""
    try:
        return float(form.optimalBoundingBox(True, False).ZMax)
    except Exception:  # noqa: BLE001 – ältere OpenCascade-Anbindung: die Kanten abgetastet
        return max(p.z for k in form.Edges for p in k.discretize(48))


# --- Die Wand als Zylinder -------------------------------------------------------------------


class _Rahmen:
    """Die Bohrung im Schnitt quer zu ihrer Achse: Ein waagrechter Kreis (Radius ρ) erscheint dort
    als Ellipse mit den Halbachsen ρ und ρ · cos(Neigung). In ihren Hauptachsen gerechnet ist sein
    weitester Punkt von der Achse leicht zu finden (_weitester)."""

    def __init__(self, b):
        u = np.array(b.achse, dtype=float)
        u /= np.linalg.norm(u)
        a = np.cross(u, (0.0, 0.0, 1.0))
        if np.linalg.norm(a) < 1e-12:
            a = np.array((1.0, 0.0, 0.0))
        a /= np.linalg.norm(a)
        c = np.cross(u, a)
        basis = np.stack((a, c))  # 2 × 3: in die Ebene quer zur Achse
        m = basis[:, :2]  # wohin eine waagrechte Richtung (x, y) dort zeigt
        links, sigma, rechts = np.linalg.svd(m)
        self.p0 = np.array(b.punkt, dtype=float)
        self.radius = float(b.radius)
        self.ab = links.T @ basis  # 2 × 3: in die Hauptachsen der Ellipse
        self.sigma = sigma  # die Halbachsen je ρ = 1
        self.m = links.T @ m  # 2 × 2: waagrechte Richtung -> Hauptachsen

    def q(self, x, y, z):
        """Wo der Punkt (x, y, z) quer zur Achse liegt – (…, 2), in den Hauptachsen."""
        p = np.stack(np.broadcast_arrays(x, y, z), axis=-1) - self.p0
        return p @ self.ab.T


def _weitester(qx, qy, rho, sigma):
    """(Abstand, ψ) des Punkts des Kreises mit Radius `rho` um q (quer zur Achse: die Ellipse mit
    den Halbachsen rho · sigma) am weitesten von der Achse – Newton um die Richtung von q, die
    Ellipse ist fast ein Kreis (cos 20° = 0,94)."""
    a, b = rho * sigma[0], rho * sigma[1]
    psi = np.arctan2(qy * b, qx * a)
    for _ in range(6):
        s, c = np.sin(psi), np.cos(psi)
        ex, ey = qx + a * c, qy + b * s
        d1 = -a * s * ex + b * c * ey
        d2 = -a * c * ex + a * a * s * s - b * s * ey + b * b * c * c
        schritt = np.where(np.abs(d2) > 1e-12, d1 / np.where(d2 == 0, 1.0, d2), 0.0)
        psi = psi - np.where(d2 < 0, schritt, 0.0)  # nur zum Maximum hin
    ex, ey = qx + a * np.cos(psi), qy + b * np.sin(psi)
    return np.hypot(ex, ey), psi


def luft(rahmen, x, y, z, rho):
    """Wie viel Luft der waagrechte Kreis mit Radius `rho` um (x, y) in der Höhe z zur Wand hat
    (mm; negativ: so tief in der Wand). numpy, alles wird gegeneinander gesendet."""
    q = rahmen.q(x, y, z)
    weit, _psi = _weitester(q[..., 0], q[..., 1], np.asarray(rho, dtype=float), rahmen.sigma)
    return rahmen.radius - weit


def _stellen(umriss, z_b, z_lo, z_hi, aufmass, neigung=None):
    """Die Höhen, an denen der Umriss mit der Spitze auf `z_b` gegen die Wand zählt: je Abschnitt
    seine beiden Enden, beschnitten auf [z_lo, z_hi] (darunter Luft, darüber nichts) – längs eines
    Abschnitts mit festem Radius ändert sich die Luft zur Wand linear, das Engste liegt an einem
    Ende. (z, Radius, nötige Luft, schneidet).

    Mit `neigung` (Grad) ohne die Abschnitte der Schneide, die nie zuerst anstoßen: Gegenüber der
    weitesten Stelle wandert die Wand je mm Höhe um sin(Neigung), und ein waagrechter Kreis reicht
    quer zur Achse höchstens ρ · (1 − cos Neigung) weniger weit – wer um mehr zurückbleibt, hat
    immer mehr Luft. Am Vollradius R 1 bei 3° bleiben 20 der 100 Abschnitte (5-mal schneller)."""
    h_a, h_b, r, _r_min, schneidet = umriss.arrays()
    if neigung is not None:
        behalten = _zaehlen(umriss, neigung)
        h_a, h_b, r, schneidet = h_a[behalten], h_b[behalten], r[behalten], schneidet[behalten]
    a = np.maximum(z_b + h_a, z_lo)
    b = np.minimum(z_b + h_b, z_hi)
    drin = b >= a - 1e-12
    z = np.concatenate((a[drin], b[drin]))
    rho = np.concatenate((r[drin], r[drin]))
    s = np.concatenate((schneidet[drin], schneidet[drin]))
    noetig = np.where(s, aufmass, aufmass + SPIEL_HALS)
    return z, rho, noetig, s


def _zaehlen(umriss, neigung):
    """Welche Abschnitte des Umrisses zuerst an die Wand kommen können (_stellen): alle von Hals,
    Schaft, Halter, von der Schneide nur die nahe der weitesten Stelle."""
    h_a, h_b, r, _r_min, schneidet = umriss.arrays()
    sin_n = math.sin(math.radians(neigung))
    rand = umriss.r_max * (1 - math.cos(math.radians(neigung))) + 0.002
    weg = np.maximum(np.abs(h_a - umriss.h_mitte), np.abs(h_b - umriss.h_mitte))
    return ~schneidet | (r >= umriss.r_max - weg * sin_n - rand)


def _grenzen(b):
    """(z_lo, z_hi): wo die Wand das Werkzeug hält – durchgehend darunter Luft."""
    return (b.z_unten if b.durch else -math.inf), max(b.z_frei, b.z_oben)


def reichweite(b, umriss, z_b, mitte, richtungen, aufmass, rahmen=None):
    """Je Richtung (Winkel in rad, numpy) wie weit die Achse des Werkzeugs mit der Spitze auf
    `z_b` von `mitte` (x, y) hinausrücken darf, bis ein Stück des Umrisses an die Wand käme (die
    Schneide mit `aufmass`, alles andere mit SPIEL_HALS mehr). Gibt (s, Luft der Schneide dort,
    Luft von Hals/Schaft/Halter dort) – die Luft über das Nötige hinaus, je Richtung. s < 0: das
    Werkzeug passt hier nicht einmal mittig."""
    rahmen = rahmen or _Rahmen(b)
    z_lo, z_hi = _grenzen(b)
    z, rho, noetig, schneidet = _stellen(umriss, z_b, z_lo, z_hi, aufmass, b.neigung)
    richtungen = np.asarray(richtungen, dtype=float)
    n = len(richtungen)
    if z.size == 0:
        unendlich = np.full(n, math.inf)
        return unendlich, unendlich.copy(), unendlich.copy()
    ex, ey = np.cos(richtungen), np.sin(richtungen)
    # Quer zur Achse: q(s) = q0 + s · d (je Höhe q0, je Richtung d).
    q0 = rahmen.q(np.full(z.shape, mitte[0]), np.full(z.shape, mitte[1]), z)  # (k, 2)
    d = np.stack((ex, ey), axis=-1) @ rahmen.m.T  # (n, 2)
    ziel = rahmen.radius - noetig  # (k,)
    q0x, q0y = q0[:, 0][:, None], q0[:, 1][:, None]
    dx, dy = d[:, 0][None, :], d[:, 1][None, :]
    # Anfang: der Kreis als Kreis – |q0 + s d| = ziel − ρ.
    aa = dx * dx + dy * dy
    bb_ = 2 * (q0x * dx + q0y * dy)
    cc = q0x * q0x + q0y * q0y - (ziel - rho)[:, None] ** 2
    s = (-bb_ + np.sqrt(np.maximum(bb_ * bb_ - 4 * aa * cc, 0.0))) / (2 * aa)
    sig = rahmen.sigma
    r_ = rho[:, None]
    for _ in range(8):
        qx, qy = q0x + s * dx, q0y + s * dy
        weit, psi = _weitester(qx, qy, r_, sig)
        g = weit - ziel[:, None]
        ex_, ey_ = qx + r_ * sig[0] * np.cos(psi), qy + r_ * sig[1] * np.sin(psi)
        ableitung = (ex_ * dx + ey_ * dy) / np.maximum(weit, 1e-12)
        s = s - g / np.where(np.abs(ableitung) > 1e-9, ableitung, 1e-9)
    s_min = s.min(axis=0)
    # Die Luft je Stück an der gefundenen Stelle (über das Nötige hinaus).
    qx, qy = q0x + s_min[None, :] * dx, q0y + s_min[None, :] * dy
    weit, _psi = _weitester(qx, qy, r_, sig)
    uebrig = rahmen.radius - weit - noetig[:, None]
    schneide = np.where(schneidet[:, None], uebrig, math.inf).min(axis=0)
    rest = np.where(~schneidet[:, None], uebrig, math.inf).min(axis=0)
    return s_min, schneide, rest


# --- Vorbohren und Vorarbeiten ---------------------------------------------------------------


def vorbohr_zylinder(b, aufmass=AUFMASS_VOR):
    """((x, y), Radius) des größten senkrechten Zylinders, der über die ganze Höhe der Wand mit
    `aufmass` in die Bohrung passt: seine Achse mitten zwischen den Mitten oben und unten."""
    oben, unten = b.mitte(b.z_oben), b.mitte(b.z_unten)
    mitte = ((oben[0] + unten[0]) / 2, (oben[1] + unten[1]) / 2)
    rahmen = _Rahmen(b)
    lo, hi = 0.0, b.radius
    z = np.array((b.z_unten, b.z_oben))
    for _ in range(50):
        r = (lo + hi) / 2
        if luft(rahmen, mitte[0], mitte[1], z, r).min() >= aufmass:
            lo = r
        else:
            hi = r
    return mitte, lo


def vorbohrer(b, werkzeuge, aufmass=AUFMASS_VOR):
    """Der größte Bohrer aus `werkzeuge`, der in den Zylinder (vorbohr_zylinder) jeder der
    Bohrungen `b` (eine oder mehrere) passt – oder None. Zu kurz (Schneidenlänge unter der Tiefe)
    zählt nicht."""
    from . import werkzeuge as wz

    liste = _liste(b)
    r = min(vorbohr_zylinder(x, aufmass)[1] for x in liste)
    tiefe = max(x.z_oben - x.z_unten for x in liste)
    passend = [
        w
        for w in werkzeuge
        if w.art == wz.BOHRER
        and 0 < w.durchmesser <= 2 * r + GLEICH
        and (not w.schneidenlaenge or w.schneidenlaenge >= tiefe)
    ]
    return max(passend, key=lambda w: w.durchmesser, default=None)


def _bohrung_fuer(b, mitte, radius):
    """Die senkrechte Bohrung (bohrung_bahn.Bohrung) mit diesem Radius in der schrägen."""
    return bb.Bohrung(b.name, mitte, radius, b.z_oben, b.z_unten, b.durch)


def vorbohr_bahn(b, werkzeug, oben, vorschub, aufmass=AUFMASS_VOR, hub=0.0):
    """Die Bewegungen des Bohrzyklus (bohren.Bohrbahn) für den Bohrer `werkzeug` mittig im
    Zylinder (vorbohr_zylinder) jeder der Bohrungen `b` (eine oder mehrere) – durchgehend mit
    vollem Ø bis zum Grund, die Spitze darunter; mit Boden die Spitze um das Aufmaß über dem
    tiefsten Punkt der Wand. ValueError ohne Platz."""
    d = float(werkzeug.durchmesser)
    winkel = float(werkzeug.spitzenwinkel or bh.SPITZENWINKEL)
    loecher = []
    for x in _liste(b):
        mitte, r = vorbohr_zylinder(x, aufmass)
        if d / 2 > r + GLEICH:
            raise ValueError(
                tr("sb.fehler.bohrer_gross", d=einheiten.text(2 * r, einheiten.LAENGE))
            )
        _m, _r, z_voll = vorbohr_stelle(x, werkzeug, aufmass)
        loecher.append(bb.Bohrung(x.name, mitte, d / 2, x.z_oben, z_voll, x.durch))
    return bh.planen(loecher, d, winkel, oben, oben + 5.0, vorschub, hub)


def vorbohr_stellen(bohrungen, werkzeug, aufmass=AUFMASS_VOR):
    """[(x, y, z)] für bohren.an_stellen_anlegen – je Bohrung eine Stelle (vorbohr_stelle)."""
    return [vorbohr_stelle(b, werkzeug, aufmass) for b in _liste(bohrungen)]


def vorbohr_stelle(b, werkzeug, aufmass=AUFMASS_VOR):
    """(x, y, z) für bohren.an_stellen_anlegen: die Mitte und bis wohin der volle Ø reicht."""
    mitte, _r = vorbohr_zylinder(b, aufmass)
    d = float(werkzeug.durchmesser)
    winkel = float(werkzeug.spitzenwinkel or bh.SPITZENWINKEL)
    z_voll = b.z_unten if b.durch else b.z_unten + aufmass + bh.spitze(d, winkel)
    return (mitte[0], mitte[1], z_voll)


def vorarbeit_bohrung(b, aufmass=AUFMASS_VOR):
    """Die senkrechte Bohrung (bohrung_bahn.Bohrung), die das Vorarbeiten ausräumt."""
    mitte, r = vorbohr_zylinder(b, aufmass)
    return _bohrung_fuer(b, mitte, r)


def vorarbeiten_noetig(b, bohrer_d, aufmass=AUFMASS_VOR, ueberstand=None):
    """Steht nach dem Bohren mit `bohrer_d` (0: ohne Bohrer) an einer der Bohrungen `b` rundum
    mehr als VORARBEITEN_AB – oder, mit dem `ueberstand` des Werkzeugs fürs Fertigfräsen, mehr
    vor der Wand, als es auf einmal nimmt (vorarbeit_grund)? Ohne das ließ „unnötig“ an Manuels
    Teil bis 2,87 mm vor der überhängenden Wand – die Simtek-Platte nimmt 2,5 (Zweifler
    2026-11-27)."""
    for x in _liste(b):
        mitte, r = vorbohr_zylinder(x, aufmass)
        if r - bohrer_d / 2 > VORARBEITEN_AB:
            return True
        zu_viel = ueberstand is not None and (
            bohrer_d <= 0 or stehen_bleibt(x, mitte, bohrer_d / 2) > ueberstand - RAND_VORARBEIT
        )
        if zu_viel:
            return True
    return False


def vorarbeit_bahn(b, werkzeug, einsatz, oben, sicher, aufmass=AUFMASS_VOR, gleichlauf=True,
                   vorschub=0.0, eintauchen=0.0, stand=None, helix_min=None):  # fmt: skip
    """Die Bahn „Bohrung fräsen“ (bohrung_bahn.Bohrbahn) mit dem Schaftfräser `werkzeug` im
    senkrechten Zylinder (vorarbeit_bohrung) jeder der Bohrungen `b` (eine oder mehrere) –
    geschruppt bis an ihn, ohne Schlichtzug: Die Wand macht die Scheibe fertig. `helix_min`:
    bohrung_bahn.Bohrwerte (None: HELIX_MIN; die Operation gibt ihre Eigenschaft HelixMin, aus
    älteren Dateien 0). ValueError mit einem Satz."""
    from . import werkzeuge as wz

    loecher = [vorarbeit_bohrung(x, aufmass) for x in _liste(b)]
    d = float(werkzeug.durchmesser)
    lc = float(wz.mass(werkzeug, "schneidenlaenge")) or 2 * d
    ap = float(getattr(einsatz, "ap", 0.0) or 0.0) or lc
    ae = float(getattr(einsatz, "ae", 0.0) or 0.0) or 0.2 * d
    werte = bb.Bohrwerte(
        fraeser_radius=d / 2,
        zustellung=min(ap, lc * ZUSTELLUNG_ANTEIL),
        zeilenabstand=ae,
        aufmass=0.0,
        oben=oben,
        sicher=sicher,
        schlichten=False,
        gleichlauf=gleichlauf,
        schneidenlaenge=lc,
        eintauchwinkel=float(werkzeug.eintauchwinkel or vb.EINTAUCHWINKEL),
        vorschub=vorschub,
        eintauchen=eintauchen,
        helix_min=bb.HELIX_MIN if helix_min is None else max(float(helix_min), 0.0),
        form=ff.von_werkzeug(werkzeug),  # ein Eckradius lässt in der Achse einen Zapfen stehen
    )
    return bb.planen(werte, loecher, stand)


# --- Fertig: die Wand mit dem Werkzeug, das unter den Rand reicht ----------------------------


@dataclass
class Fertigwerte:
    """Was das Fertigfräsen braucht; Längen in mm."""

    umriss: object  # fraeserform.Umriss des Werkzeugs (mit Halter)
    kammhoehe: float = KAMMHOEHE
    aufmass: float = 0.0
    gleichlauf: bool = True  # Spindel M3: gegen den Uhrzeigersinn
    sicher: float = 0.0  # z für den Eilgang über allem
    sicherheit: float = vb.SICHERHEIT
    vorschub: float = 0.0  # mm/min an der Schneide – für die Zeit; 0: 1000
    eintauchen: float = 0.0
    richtungen: int = 0  # Punkte je Höhenlinie; 0: aus der Kammhöhe (richtungen_fuer)
    # Eine durchgehende Wendel von Höhe zu Höhe statt einzelner Ringe (oben und unten je ein ebener
    # Umlauf): keine Ansatzstelle je Höhe an der Wand, und der Weg hinein und heraus fällt je Höhe
    # weg – an Manuels Testteil mit der Simtek R 1 24,6 → 16,6 m (133 Höhen). Die Wand ist längs der
    # schrägen Achse gerade, zwischen zwei Ringen liegt das Werkzeug darum genau wie auf ihnen.
    spirale: bool = True


@dataclass
class Fertigbahn:
    """Ergebnis von fertig_planen() / fertig_alle()."""

    punkte: list
    hoehen: int
    abstand: float  # mm zwischen zwei Höhen
    laenge: float  # mm im Vorschub
    zeit: float  # Minuten
    z_min: float
    rest: float  # mm – das meiste, was unter einem Überhang stehen bleibt (der Hals stößt an)
    hals: float  # mm – der kleinste Abstand von Hals, Schaft, Halter zur Wand
    namen: tuple = ()
    lagen: list = field(default_factory=list)  # [(z_b, Mitte, Richtungen, s)] – für die Prüfung
    # [(SchraegeBohrung, von, bis)] – welche Punkte zu welcher Bohrung gehören (pruefen je Stück)
    stuecke: list = field(default_factory=list)
    hals_geschaetzt: float = 0.0  # mm – ohne eingetragene Halslänge so lang angenommen

    @property
    def reicht(self):
        return self.rest <= REST_OK


def richtungen_fuer(b, umriss, kammhoehe):
    """So viele Punkte je Höhenlinie, dass die Sehnen zwischen ihnen höchstens SEHNE_ANTEIL der
    Kammhöhe an der Wand stehen lassen: Die Achse läuft auf einem Kreis mit Radius s, die Sehne
    bleibt in der Mitte s · (1 − cos(π/n)) zurück. Fest 180 ließen an Manuels Teil (s ≈ 19–21)
    0,003 mm dazu – gemessen 0,0125–0,0135 mm Rest bei Kammhöhe 0,01 (Zweifler 2026-11-27)."""
    fehler = max(SEHNE_ANTEIL * max(kammhoehe, 1e-4), 1e-6)
    # s höchstens so weit, wie die Wand waagrecht von der Mitte weg ist (die Ellipse R / cos).
    s = max(b.radius / math.cos(math.radians(b.neigung)) + b.hinterschnitt - umriss.r_max, 1.0)
    n = math.pi / math.acos(max(1.0 - fehler / s, -1.0))
    return int(min(max(math.ceil(n), RICHTUNGEN_MIN), RICHTUNGEN_MAX))


def hoehen(b, umriss, kammhoehe, aufmass=0.0):
    """Die Höhen der Spitze (z_b) von oben nach unten und ihr Abstand: Die weiteste Stelle der
    Schneide (Umriss.h_mitte) fährt vom oberen Rand bis zum unteren (mit Boden: so tief, wie die
    Spitze um das Aufmaß über ihm bleibt). Von der Kammhöhe gilt hier (1 − SEHNE_ANTEIL −
    KAMM_RESERVE), SEHNE_ANTEIL gehört den Sehnen im Umlauf (richtungen_fuer)."""
    kamm = max(kammhoehe, 1e-4) * (1.0 - SEHNE_ANTEIL - KAMM_RESERVE)
    abstand = umriss.abstand_fuer(kamm, b.neigung)
    # Über die Ränder hinaus, so weit die Berührstelle neben der weitesten Stelle liegt: An der
    # geneigten Wand berührt eine Kugel R 4 bei 5° 0,35 mm darunter – auf h_mitte am Rand blieben
    # dort 0,015 mm stehen (gemessen am Skript-Teil, test_schraege_bohrung).
    zugabe = umriss.kontakt_versatz(b.neigung)
    oben = b.z_oben - umriss.h_mitte + zugabe
    unten = b.z_unten - umriss.h_mitte - zugabe
    if not b.durch:
        unten = max(unten, b.z_unten + aufmass)
    if oben < unten:
        return [], abstand
    anzahl = max(1, int(math.ceil((oben - unten) / abstand - 1e-9)))
    return [oben - (oben - unten) * i / anzahl for i in range(anzahl + 1)], abstand


def _anteil(s, r):
    """Vorschub der Mitte je Vorschub an der Schneide (innen läuft die Schneide schneller)."""
    return min(1.0, s / (s + r)) if s > GLEICH else 1.0


def _auf_der_achse(b, umriss, z):
    """(x, y) der Werkzeugachse mit der Spitze auf z, mittig in der Bohrung: Die weiteste Stelle
    der Schneide liegt auf der schrägen Achse."""
    return b.mitte(z + umriss.h_mitte)


def fertig_planen(b, werte, namen=()):
    """Die Bahn (Fertigbahn) an der schrägen Bohrung `b`. ValueError mit einem Satz, wenn das
    Werkzeug nicht passt (keine Schneide, die vorsteht; mittig zu groß).

    Hinein, von Höhe zu Höhe und heraus fährt das Werkzeug auf der schrägen Achse (_auf_der_achse):
    Dort passt es auf jeder Höhe (s ≥ 0), und weil Bohrung und Werkzeug längs der Achse gleich
    gegeneinander liegen, auch dazwischen und darüber. Senkrecht aus der untersten Mitte hinauf
    schnitt die Scheibe in einer engen Bohrung (Ø 12, 3°, 20 tief, Simtek Ø 11,7) im Eilgang
    0,89 mm in die fertige Wand (Zweifler 2026-11-27); erst über der Oberkante (z_frei +
    sicherheit) im Eilgang."""
    w = werte
    u = w.umriss
    if u is None or u.ueberstand <= 0:
        raise ValueError(tr("sb.fehler.kein_ueberstand"))
    lagen, abstand = hoehen(b, u, w.kammhoehe, w.aufmass)
    if not lagen:
        raise ValueError(tr("sb.fehler.flach"))
    n = int(w.richtungen) if w.richtungen and w.richtungen > 0 else None
    n = max(n or richtungen_fuer(b, u, w.kammhoehe), 12)
    uhr = not w.gleichlauf
    r_max = u.r_max
    punkte = []
    laenge = 0.0
    rest = 0.0
    hals = math.inf
    gerechnet = []
    z_frei = b.z_frei + w.sicherheit  # darüber im Eilgang
    oben = _auf_der_achse(b, u, z_frei)
    punkte.append(bn.Punkt(True, oben[0], oben[1], max(w.sicher, z_frei)))
    punkte.append(bn.Punkt(True, oben[0], oben[1], z_frei))
    ringe = []  # je Höhe (z_b, Mitte, xs, ys, s) – alle mit derselben ersten Richtung
    j0 = None
    for z_b, mitte, richtungen, s, luft_schneide, luft_rest in _lagen_verteilt(
        b, u, lagen, n, w.aufmass, uhr
    ):
        if not np.all(np.isfinite(s)) or s.min() < -GLEICH:
            raise ValueError(tr("sb.fehler.zu_gross"))
        # Beginnen, wo die Achse am weitesten hinaus darf: Der Halbkreis von der Mitte bleibt dann
        # innerhalb des Umlaufs (Thales: jeder seiner Punkte liegt näher an der Mitte als s). Mit
        # der Wendel für alle Höhen dieselbe Stelle (die der ersten) – sonst spränge sie.
        if j0 is None or not w.spirale:
            j0 = int(np.argmax(s))
        reihe = np.roll(np.arange(n), -j0)
        s, richtungen = s[reihe], richtungen[reihe]
        luft_schneide, luft_rest = luft_schneide[reihe], luft_rest[reihe]
        rest = max(rest, float(np.max(np.where(np.isfinite(luft_schneide), luft_schneide, 0.0))))
        hals = min(hals, float(np.min(luft_rest)) + w.aufmass + SPIEL_HALS)
        gerechnet.append((z_b, mitte, richtungen, s))
        xs = mitte[0] + s * np.cos(richtungen)
        ys = mitte[1] + s * np.sin(richtungen)
        ringe.append((z_b, mitte, xs, ys, s))
    weiter = int(math.ceil(UEBERLAUF_WINKEL / (360.0 / n)))

    def umlauf(ring, von, bis):
        nonlocal laenge
        z_b, _mitte, xs, ys, s = ring
        for j in list(range(von, n)) + list(range(0, bis + 1)):
            p = bn.Punkt(False, float(xs[j]), float(ys[j]), z_b, anteil=_anteil(float(s[j]), r_max))
            laenge += bn.weg(punkte[-1], p)
            punkte.append(p)

    def hinein(ring):
        nonlocal laenge
        z_b, mitte, xs, ys, _s = ring
        # Auf der Achse hinab (von oben oder von der Höhe davor).
        punkte.append(bn.Punkt(False, mitte[0], mitte[1], z_b, eintauchen=True))
        laenge += bn.weg(punkte[-2], punkte[-1])
        # Auf einem Halbkreis tangential an die Wand.
        laenge += _halbkreis(punkte, mitte, (xs[0], ys[0]), z_b, uhr, r_max)

    def heraus(ring):
        nonlocal laenge
        laenge += _halbkreis(punkte, (punkte[-1].x, punkte[-1].y), ring[1], ring[0], uhr, r_max)

    if not w.spirale or len(ringe) < 2:
        for ring in ringe:
            hinein(ring)
            umlauf(ring, 1, weiter)  # der Umlauf, ein Stück über den Anfang hinaus
            heraus(ring)
    else:
        hinein(ringe[0])
        umlauf(ringe[0], 1, 0)  # oben ein ebener Umlauf: der Rand wird sauber
        for (z0, m0, _x0, _y0, s0), (z1, m1, _x1, _y1, s1) in zip(ringe, ringe[1:], strict=False):
            richtung = gerechnet[0][2]  # für alle Höhen dieselben Richtungen, gleich gerollt
            for j in list(range(1, n)) + [0]:
                t = (j if j else n) / n
                # Zwischen zwei Höhen so weit hinaus wie auf der engeren: Am Rand der Bohrung darf
                # die Achse auf der Höhe ohne Wand weiter hinaus als eine Höhe tiefer – dazwischen
                # gemittelt lag die Schneide 0,0029 mm in der Wand (gemessen, pruefen).
                s_j = float(min(s0[j], s1[j]))
                mx = m0[0] + (m1[0] - m0[0]) * t
                my = m0[1] + (m1[1] - m0[1]) * t
                p = bn.Punkt(
                    False,
                    float(mx + s_j * math.cos(richtung[j])),
                    float(my + s_j * math.sin(richtung[j])),
                    z0 + (z1 - z0) * t,
                    anteil=_anteil(s_j, r_max),
                )
                laenge += bn.weg(punkte[-1], p)
                punkte.append(p)
        umlauf(ringe[-1], 1, weiter)  # unten ein ebener Umlauf, ein Stück über den Anfang hinaus
        heraus(ringe[-1])
    # Auf der Achse hinauf bis über die Oberkante – erst dort im Eilgang.
    punkte.append(bn.Punkt(False, oben[0], oben[1], z_frei, anteil=1.0))
    laenge += bn.weg(punkte[-2], punkte[-1])
    punkte.append(bn.Punkt(True, oben[0], oben[1], max(w.sicher, z_frei)))
    zeit = bn.zeit(punkte, w.vorschub if w.vorschub > 0 else 1000.0, w.eintauchen or None)
    return Fertigbahn(
        punkte,
        len(lagen),
        abstand,
        laenge,
        zeit,
        min(lagen),
        rest,
        hals,
        tuple(namen) or (b.name,),
        gerechnet,
        [(b, 0, len(punkte))],
    )


def _liste(bohrungen):
    """Eine Bohrung oder mehrere – immer als Liste."""
    if isinstance(bohrungen, SchraegeBohrung):
        return [bohrungen]
    return list(bohrungen)


def fertig_alle(bohrungen, werte):
    """Die Bahn (Fertigbahn) über alle schrägen Bohrungen, eine nach der anderen (die nächste
    zuerst), verbunden im Eilgang auf `werte.sicher`. Vorher fräste nur die erste (liste[0]) –
    die anderen galten im Assistenten trotzdem als fertig (Zweifler 2026-11-27)."""
    liste = _reihenfolge(_liste(bohrungen))
    if not liste:
        raise ValueError(tr("sb.fehler.keine"))
    teile = [fertig_planen(b, werte) for b in liste]
    if len(teile) == 1:
        return teile[0]
    punkte, stuecke, lagen = [], [], []
    for b, teil in zip(liste, teile, strict=True):
        stuecke.append((b, len(punkte), len(punkte) + len(teil.punkte)))
        punkte.extend(teil.punkte)
        lagen.extend(teil.lagen)
    zeit = bn.zeit(punkte, werte.vorschub if werte.vorschub > 0 else 1000.0,
                   werte.eintauchen or None)  # fmt: skip
    return Fertigbahn(
        punkte,
        sum(t.hoehen for t in teile),
        min(t.abstand for t in teile),
        sum(t.laenge for t in teile),
        zeit,
        min(t.z_min for t in teile),
        max(t.rest for t in teile),
        min(t.hals for t in teile),
        tuple(b.name for b in liste),
        lagen,
        stuecke,
    )


def _reihenfolge(liste):
    """Die Bohrungen auf kurzem Weg: von der ersten (nach Namen) jeweils die nächste."""
    offen = sorted(liste, key=lambda b: (len(b.name), b.name))
    if len(offen) <= 1:
        return offen
    folge = [offen.pop(0)]
    while offen:
        x, y = folge[-1].mitte(folge[-1].z_oben)
        naechste = min(offen, key=lambda b: math.hypot(b.mitte(b.z_oben)[0] - x,
                                                       b.mitte(b.z_oben)[1] - y))  # fmt: skip
        offen.remove(naechste)
        folge.append(naechste)
    return folge


LAGEN_VERTEILT_AB = 24  # so viele Höhen: auf die Nebenrechner (darunter lohnt der Weg nicht)


def lagen_stueck(b, umriss, lagen, n, aufmass, uhr):
    """Je Höhe (Spitze auf z_b) die Reichweite rundum: [(z_b, Mitte, Richtungen, s, Luft der
    Schneide, Luft von Hals/Schaft/Halter)] – auch im Nebenrechner für ein Stück der Höhen."""
    rahmen = _Rahmen(b)
    vorzeichen = -1.0 if uhr else 1.0
    ergebnis = []
    for z_b in lagen:
        mitte = _auf_der_achse(b, umriss, z_b)
        richtungen = vorzeichen * np.arange(n) * (2 * math.pi / n)
        s, schneide, rest = reichweite(b, umriss, z_b, mitte, richtungen, aufmass, rahmen)
        ergebnis.append((z_b, mitte, richtungen, s, schneide, rest))
    return ergebnis


def _lagen_verteilt(b, umriss, lagen, n, aufmass, uhr):
    """lagen_stueck über alle Höhen – ab LAGEN_VERTEILT_AB auf den Nebenrechnern, in Stücken
    (Arbeitsregeln 2.5: alle Kerne); ohne sie oder wenn sie scheitern hier. Am Testteil mit der
    Simtek-Platte 109 Höhen × 180 Richtungen: 1,1 s auf einem Kern."""
    from . import nebenrechner as nr

    try:
        pool = nr.pool()
        if len(lagen) < LAGEN_VERTEILT_AB or not pool.verfuegbar() or pool.anzahl < 2:
            raise nr.NichtVerfuegbar("hier")
        bereiche = nr.stuecke(len(lagen), pool.anzahl, je_arbeiter=1, mindestens=8)
        auftraege = [
            pool.auftrag(
                "schraege_bohrung_bahn", "lagen_stueck", b, umriss, lagen[a:z], n, aufmass, uhr
            )
            for a, z in bereiche
        ]
        teile = pool.warten(auftraege, zwischendurch=nr.ereignisse_ohne_eingaben)
        return [lage for teil in teile for lage in teil]
    except Exception as fehler:  # noqa: BLE001 – dann rechnet es hier
        if not isinstance(fehler, nr.NichtVerfuegbar):
            import FreeCAD

            FreeCAD.Console.PrintWarning(
                f"CAM-Addon: schräge Bohrung auf den Nebenrechnern gescheitert: {fehler}\n"
            )
        return lagen_stueck(b, umriss, lagen, n, aufmass, uhr)


def _halbkreis(punkte, von, nach, z, uhr, r):
    """Ein Halbkreis von `von` nach `nach` (sein Durchmesser), in der Drehrichtung des Umlaufs."""
    mx, my = (von[0] + nach[0]) / 2, (von[1] + nach[1]) / 2
    radius = math.hypot(nach[0] - mx, nach[1] - my)
    if radius < GLEICH:
        return 0.0
    p = bn.Punkt(False, nach[0], nach[1], z, bogen=(mx, my, uhr), anteil=_anteil(radius, r))
    laenge = bn.weg(punkte[-1], p)
    punkte.append(p)
    return laenge


# --- Was das Werkzeug vorfindet --------------------------------------------------------------


@dataclass(frozen=True)
class Geraeumt:
    """Was vor dem Fertigfräsen ausgeräumt ist: der Bohrer (Ø, 0: keiner) und das Vorarbeiten
    (sein Aufmaß, None: nicht vorgearbeitet) – beide mittig im senkrechten Zylinder
    (vorbohr_zylinder)."""

    vorgebohrt: float = 0.0
    vorarbeit_aufmass: float = None

    def loch(self, b):
        """((x, y), Radius) des senkrechten Lochs, das vor dem Fertigfräsen frei ist."""
        if self.vorarbeit_aufmass is not None:
            return vorbohr_zylinder(b, self.vorarbeit_aufmass)
        mitte, _r = vorbohr_zylinder(b, AUFMASS_VOR)
        return mitte, max(self.vorgebohrt, 0.0) / 2


def stehen_bleibt(b, mitte, radius, punkte=720):
    """So viel steht nach dem Ausräumen des senkrechten Lochs (`mitte`, `radius`) waagrecht
    höchstens noch vor der Wand (mm) – am oberen und unteren Rand, dazwischen weniger (der
    Abstand zur Wand ändert sich längs der Höhe linear mit der wandernden Mitte)."""
    u = np.array(b.achse, dtype=float)
    rahmen = _Rahmen(b)
    a, c = rahmen.ab[0], rahmen.ab[1]
    t = np.linspace(0.0, 2 * math.pi, punkte, endpoint=False)
    kreis = b.radius * (np.cos(t)[:, None] * a[None, :] + np.sin(t)[:, None] * c[None, :])
    dicke = 0.0
    for z in (b.z_unten, b.z_oben):
        # Den Kreis quer zur Achse längs der Achse auf die Höhe z geschoben: der waagrechte Schnitt.
        p = np.array(b.punkt, dtype=float)[None, :] + kreis
        p = p + ((z - p[:, 2]) / u[2])[:, None] * u[None, :]
        weit = np.hypot(p[:, 0] - mitte[0], p[:, 1] - mitte[1]).max()
        dicke = max(dicke, float(weit - radius))
    return dicke


RAND_VORARBEIT = 0.05  # mm – so viel weniger als ihr Überstand nimmt die Schneide auf einmal


def vorarbeit_grund(bohrungen, umriss, geraeumt):
    """Ein Satz, warum das Werkzeug nach dem, was `geraeumt` (Geraeumt) ausgeräumt hat, nicht
    fertigfräsen kann – oder None. Es taucht je Höhe auf der Achse ein (das muss im Freien sein)
    und nimmt dann auf einmal, was vor der Wand steht (höchstens sein Überstand: mehr, und Hals
    oder Plattenkörper rieben am Material). Ohne Vorbohren und Vorarbeiten führe die Scheibe
    vom Mittelpunkt aus ins Volle (Zweifler 2026-11-27)."""
    if geraeumt is None or umriss is None:
        return None
    for b in _liste(bohrungen):
        mitte, radius = geraeumt.loch(b)
        if radius <= GLEICH:
            return tr("sb.grund.ohne_vorarbeit")
        versatz = max(
            math.hypot(x - mitte[0], y - mitte[1])
            for x, y in (b.mitte(b.z_oben), b.mitte(b.z_unten))
        )
        if umriss.r_max + versatz > radius + GLEICH:
            return tr(
                "sb.grund.eintauchen",
                d=einheiten.text(2 * umriss.r_max, einheiten.LAENGE),
                loch=einheiten.text(2 * radius, einheiten.LAENGE),
            )
        dicke = stehen_bleibt(b, mitte, radius)
        if dicke > umriss.ueberstand - RAND_VORARBEIT:
            return tr(
                "sb.grund.vorarbeit",
                dicke=einheiten.text(dicke, einheiten.LAENGE),
                ueberstand=einheiten.text(umriss.ueberstand, einheiten.LAENGE),
            )
    return None


def boden_grund(bohrungen, werkzeug):
    """Ein Satz, warum `werkzeug` an einer Bohrung mit Boden (noch) nicht fertigfräst – oder
    None. Unter der Schneide einer Scheibe kann ein Plattenkörper sitzen, dicker als die Schneide
    breit ist (Simtek simmill PX: S 3,5 bei w 2, „neutral“ – mittig wären es 0,75 mm unter der
    Schneide): Das Modell kennt ihn nicht, an der untersten Höhe führe er in den Boden (Zweifler
    2026-11-27). Durchgehend ist unten Luft. Lollipop und Schwalbenschwanz haben unter der
    Schneide nichts."""
    from . import werkzeuge as wz

    if werkzeug is None or werkzeug.art != wz.NUTENFRAESER:
        return None
    if all(b.durch for b in _liste(bohrungen)):
        return None
    return tr("sb.grund.boden_scheibe")


# --- Werkzeug wählen -------------------------------------------------------------------------

HALS_RESERVE = 5.0  # mm – so viel länger als die Bohrung tief ist ein geschätzter Hals


def hals_schaetzbar(werkzeug):
    """Steht beim Werkzeug ein Hals-Ø dünner als die Schneide, aber keine Halslänge? Dann nimmt
    die schräge Bohrung den Hals so lang an, wie sie tief ist (umriss_fuer) – und sagt es. Die
    Simtek-Platte aus „Werkzeuge der Hersteller“ (Hals Ø 6,7, die Länge hängt am Klemmhalter)
    hatte sonst keinen Überstand und tauchte im Assistenten nicht auf (Zweifler 2026-11-27)."""
    if werkzeug is None or werkzeug.art not in ff.HINTERSCHNEIDEND or werkzeug.durchmesser <= 0:
        return False
    if ff._eingetragen(werkzeug, "hals_laenge") > 0:
        return False
    hals_d = ff._eingetragen(werkzeug, "hals_d")
    return 0 < hals_d < float(werkzeug.durchmesser) - 0.1


def kann(werkzeug):
    """Kommt `werkzeug` für das Fertigfräsen in Frage (die Schneide steht über, eingetragen oder
    mit geschätzter Halslänge)?"""
    return ff.hinterschneidend(werkzeug) or hals_schaetzbar(werkzeug)


def umriss_fuer(bohrungen, werkzeug, halter=None, laenge=0.0):
    """(fraeserform.Umriss, geschätzte Halslänge in mm oder 0) – ohne eingetragene Halslänge
    (hals_schaetzbar) mit einem Hals so lang wie die tiefste Bohrung plus HALS_RESERVE."""
    import copy

    if werkzeug is None:
        return None, 0.0
    if not hals_schaetzbar(werkzeug):
        return ff.umriss(werkzeug, halter, laenge), 0.0
    w = copy.deepcopy(werkzeug)
    u = ff.umriss(w)
    tiefe = max(max(b.z_frei, b.z_oben) - b.z_unten for b in _liste(bohrungen))
    w.hals_laenge = float(math.ceil(tiefe + (u.schneide_oben if u else 0.0) + HALS_RESERVE))
    return ff.umriss(w, halter, laenge), w.hals_laenge


EINDRINGEN_OK = 1e-4  # mm – so viel zeigt die eigene Prüfung an Rundung, ohne dass es zählt


def bahn_pruefen(bahn, umriss, aufmass=0.0, nur_verbindungen=False):
    """Die eigene Prüfung (pruefen) je Bohrung über ihr Stück der Bahn: (Luft der Schneide, Luft
    von Hals/Schaft/Halter) – die kleinste."""
    schneide = rest = math.inf
    for b, von, bis in bahn.stuecke:
        a, r = pruefen(b, bahn.punkte[von:bis], umriss, aufmass, nur_verbindungen)
        schneide, rest = min(schneide, a), min(rest, r)
    return schneide, rest


def werkzeug_pruefen(bohrungen, werkzeug, halter=None, laenge=0.0, kammhoehe=KAMMHOEHE,
                     vorschub=0.0, geraeumt=None):  # fmt: skip
    """(Fertigbahn mit wenigen Richtungen, None) – oder (None, Satz), warum das Werkzeug hier
    nicht geht: keine Schneide, die vorsteht; Scheibe in einer Bohrung mit Boden; mit dem, was
    `geraeumt` (Geraeumt) frei hat, nicht (vorarbeit_grund); zu groß fürs Loch; reicht nicht weit
    genug unter den Rand (mit Zahl, wie weit es reicht und was fehlt); die eigene Prüfung findet
    die Bahn an der Wand (bahn_pruefen)."""
    liste = _liste(bohrungen)
    u, geschaetzt = umriss_fuer(liste, werkzeug, halter, laenge)
    if u is None or u.ueberstand <= 0.05:
        return None, tr("sb.grund.kein_ueberstand")
    grund = boden_grund(liste, werkzeug) or vorarbeit_grund(liste, u, geraeumt)
    if grund:
        return None, grund
    werte = Fertigwerte(umriss=u, kammhoehe=kammhoehe, vorschub=vorschub,
                        richtungen=RICHTUNGEN_WAHL,
                        sicher=max(b.z_frei for b in liste) + 10.0)  # fmt: skip
    try:
        bahn = fertig_alle(liste, werte)
    except ValueError as fehler:
        return None, str(fehler)
    bahn.hals_geschaetzt = geschaetzt
    if not bahn.reicht:
        schlimmste = max(liste, key=lambda b: b.hinterschnitt)
        return None, reicht_nicht_text(schlimmste, u, bahn.rest)
    schneide, rest = bahn_pruefen(bahn, u, nur_verbindungen=True)
    if schneide < -EINDRINGEN_OK or rest < SPIEL_HALS - EINDRINGEN_OK:
        return None, tr(
            "sb.grund.an_der_wand",
            tief=einheiten.text(max(-schneide, SPIEL_HALS - rest, 0.0), einheiten.LAENGE),
        )
    return bahn, None


def reicht_nicht_text(b, umriss, rest):
    """„reicht 1,3 mm unter den Rand, nötig 1,8 – 0,5 mm bleiben stehen“."""
    noetig = b.hinterschnitt + SPIEL_HALS
    return tr(
        "sb.grund.reicht_nicht",
        reicht=einheiten.text(max(umriss.ueberstand - SPIEL_HALS, 0.0), einheiten.LAENGE),
        noetig=einheiten.text(noetig, einheiten.LAENGE),
        rest=einheiten.text(rest, einheiten.LAENGE),
    )


def waehlen(bohrungen, werkzeuge, halter_von=None, vorschub_von=None, kammhoehe=KAMMHOEHE,
            geraeumt=None):  # fmt: skip
    """(bestes Werkzeug oder None, {Kennung: Grund}): von den Werkzeugen, deren Schneide unter den
    Rand reicht und die ins Loch passen, das mit der kürzesten Zeit bei dieser Kammhöhe – die
    schönste Fläche in der kürzesten Zeit (größerer Profilradius: weniger Höhen). `halter_von(w)`
    -> (Halter, Länge), `vorschub_von(w)` -> mm/min."""
    beste, beste_zeit, gruende = None, math.inf, {}
    for w in werkzeuge:
        if w.art not in ff.HINTERSCHNEIDEND:
            continue
        halter, laenge = halter_von(w) if halter_von else (None, 0.0)
        vorschub = (vorschub_von(w) if vorschub_von else 0.0) or 1000.0
        bahn, grund = werkzeug_pruefen(bohrungen, w, halter, laenge, kammhoehe, vorschub,
                                       geraeumt)  # fmt: skip
        if bahn is None:
            gruende[w.kennung] = grund
            continue
        if bahn.zeit < beste_zeit - 1e-9:
            beste, beste_zeit = w, bahn.zeit
    return beste, gruende


# Je Bohrung der Vorschlag (vorschlag_werkzeug): „Nicht fertig“ fragt bei jeder Vorschau danach.
_VORSCHLAG = OrderedDict()


def vorschlag_werkzeug(bohrungen, werkzeug=None):
    """Ein Werkzeug, das unter den Überhang aller `bohrungen` reicht: `werkzeug` oder die
    Vollradius-Platte aus der Werkzeugkiste der Hersteller (werkzeugkiste.SIMTEK_VOLLRADIUS) –
    ohne eingetragene Halslänge mit einem Hals so lang wie die Bohrung tief plus HALS_RESERVE
    (der Klemmhalter muss so weit reichen). None, wenn es auch so nicht reicht oder die eigene
    Prüfung es an der Wand findet (werkzeug_pruefen)."""
    import copy

    from . import werkzeugkiste as wk

    liste = _liste(bohrungen)
    if werkzeug is None:
        schluessel = tuple(liste)
        if schluessel in _VORSCHLAG:
            return copy.deepcopy(_VORSCHLAG[schluessel])
        vorschlag = vorschlag_werkzeug(liste, wk.werkzeuge(wk.simtek_vollradius())[0])
        _VORSCHLAG[schluessel] = vorschlag
        while len(_VORSCHLAG) > _FORMEN:
            _VORSCHLAG.popitem(last=False)
        return copy.deepcopy(vorschlag)
    w = copy.deepcopy(werkzeug)
    _u, geschaetzt = umriss_fuer(liste, w)
    if geschaetzt:
        w.hals_laenge = geschaetzt
    # Mit dem, was der Assistent davor bestenfalls frei macht (vorbohren und vorarbeiten): In
    # einer engen Bohrung (Ø 12) passt die Platte Ø 11,7 nicht ins vorgearbeitete Loch.
    bahn, _grund = werkzeug_pruefen(liste, w, geraeumt=Geraeumt(0.0, AUFMASS_VOR))
    return w if bahn is not None else None


# --- Die eigene Prüfung ----------------------------------------------------------------------


def _verbindung(von, nach):
    """Ein Satz, der nicht im Umlauf liegt: Eilgang, Bogen oder einer, der die Höhe wechselt –
    hinein, hinaus und von Höhe zu Höhe. Den Umlauf selbst setzt fertig_planen an die Grenze."""
    return nach.eilgang or nach.bogen is not None or abs(nach.z - von.z) > GLEICH


def _abgefahren(punkte, schritt=0.5, nur=None):
    """Die Bahn in Stücken: (x, y, z) alle `schritt` mm, Bögen auf dem Bogen – auch die Eilgänge
    (was über der Oberkante liegt, lässt pruefen aus)."""
    xs, ys, zs = [], [], []
    for von, nach in zip(punkte, punkte[1:], strict=False):
        if nur is not None and not nur(von, nach):
            continue
        laenge = bn.weg(von, nach)
        anzahl = max(1, int(math.ceil(laenge / schritt)))
        t = np.linspace(0.0, 1.0, anzahl + 1)
        if nach.bogen is None:
            x = von.x + (nach.x - von.x) * t
            y = von.y + (nach.y - von.y) * t
        else:
            mx, my, _uhr = nach.bogen
            r = math.hypot(von.x - mx, von.y - my)
            a0 = math.atan2(von.y - my, von.x - mx)
            dw = bn.winkel(von, nach) * (-1.0 if nach.bogen[2] else 1.0)
            x = mx + r * np.cos(a0 + dw * t)
            y = my + r * np.sin(a0 + dw * t)
        xs.append(x)
        ys.append(y)
        zs.append(von.z + (nach.z - von.z) * t)
    if not xs:
        return np.zeros(0), np.zeros(0), np.zeros(0)
    return np.concatenate(xs), np.concatenate(ys), np.concatenate(zs)


def pruefen(b, punkte, umriss, aufmass=0.0, nur_verbindungen=False):
    """Die eigene Prüfung: jede Stelle der Bahn (in Stücken) mit dem Umriss gegen die Wand – von
    der Schneide die Abschnitte, die zuerst anstoßen können (_zaehlen). Mit `nur_verbindungen`
    nur hinein, hinaus und von Höhe zu Höhe (_verbindung): für die Wahl des Werkzeugs, dort
    kostete die ganze Bahn 1–5 s je Werkzeug im Fenster. Gibt (kleinste Luft der Schneide über
    das Aufmaß hinaus, kleinste Luft von Hals/Schaft/Halter zur Wand) in mm – negativ: so weit
    hinein."""
    rahmen = _Rahmen(b)
    z_lo, z_hi = _grenzen(b)
    x, y, z = _abgefahren(punkte, nur=_verbindung if nur_verbindungen else None)
    h_a, h_b, r, _r_min, schneidet = umriss.arrays()
    schneide = rest = math.inf
    if x.size == 0:
        return schneide, rest
    zaehlt = _zaehlen(umriss, b.neigung)
    for i in np.flatnonzero(zaehlt):
        for h in (h_a[i], h_b[i]):
            zz = np.clip(z + h, z_lo, z_hi)
            gilt = (z + h_b[i] >= z_lo) & (z + h_a[i] <= z_hi)
            if not gilt.any():
                continue
            wert = luft(rahmen, x[gilt], y[gilt], zz[gilt], r[i])
            if schneidet[i]:
                schneide = min(schneide, float(wert.min()) - aufmass)
            else:
                rest = min(rest, float(wert.min()))
    return schneide, rest
