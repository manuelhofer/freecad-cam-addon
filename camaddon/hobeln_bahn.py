# SPDX-License-Identifier: LGPL-2.1-or-later
"""Dichtnut hobeln (Spezifikation Strategien 13.10; Manuel, 2026-11-14: „eine nut in einem deckel
die mit einem "stech" oder "scharb" werkzeug sozusagen rausgekratzt wird … da man dadurch unten am
grund auch ne dichtfläche hinbekommen würde und nicht wie beim fräse querrillen in de nut hat“ –
„form muss egal sein wenn ich in einem teil eine nut zeichne soll diese nachgefahren werden ...
(natürlich wenn man spitze ecken hat geht das nicht man braucht schon rundungen sonst klappt das
nicht)“).

Schritt 1 des Bauplans – **die Nut und ihre Mittellinie**:

- **Erkennen** (hobelnuten()): der Grund einer umlaufenden Nut – eine ebene Fläche, die nach oben
  schaut, mit genau zwei Rändern (außen und innen), überall gleich breit. Die Form ist egal:
  Kreisring, Rechteck mit Radien, der Kontur des Deckels nach.
- **Mittellinie:** der äußere Rand um die halbe Breite nach innen versetzt, als Strecken und Bögen
  in Fahrtrichtung (gegen den Uhrzeigersinn) – auf ihr läuft die Schneide, die Spindel folgt
  ihrer Richtung.
- **Maße:** Breite, Tiefe (bis zur niedrigsten Oberkante der Wände), Länge der Mittellinie, der
  kleinste Radius.
- **Was nicht geht, mit Grund** (Hobelnut.grund): eine spitze Ecke in einer Wand (die Klinge kann
  sich dort nicht drehen), wechselnde Breite.
- **Die Klinge** (klinge_pruefen()): Breite höchstens die der Nut, und ihre hintere äußere Ecke
  darf in der engsten Kurve nicht an die Außenwand stoßen – die Schneide vorn auf der
  Mittellinie, der Körper um `laenge` dahinter; mitgerechnet, dass die Spindel nicht genau in
  Fahrtrichtung steht (WINKEL_FEHLER, ein halber Satzschritt). Genau an jeder Stelle der Bahn:
  _klinge_luft().

Schritt 2 – **die Bahn** (planen()): Die Schneide läuft auf der Mittellinie (ist die Klinge schmaler
als die Nut, in mehreren Spuren nebeneinander), in kleinen Schritten (SCHRITT, einstellbar), und die
Spindel steht je Satz so, dass die Klinge in Fahrtrichtung zeigt: Winkel = Richtung der Bahn +
Versatz des Werkzeugs (bei welchem Spindelwinkel die Schneide nach +X zeigt – beim Einrichten
gemessen). Der Winkel steht als Kommentar „(SPINDEL …)“ vor jedem Satz; das Programm (Schritt 5)
macht daraus je Steuerung den Spindelwinkel im Satz. Die Nut ist davor gefräst, bis auf `rest` über
dem Grund: Die Klinge kommt senkrecht nur bis 0,3 über das Material, dann flach in Fahrtrichtung auf
einem geraden Stück hinein (Manuel: „an einem geraden Stück in einer Rampe ins Bauteil“) und mit
stetigem Gefälle durch die Nut, je Umlauf um `zustellung` tiefer, bis auf das Aufmaß; dort ein
ebener Umlauf und die Leerumläufe. Gefahren wird nur vorwärts (die Klinge schneidet nur nach vorn);
mehrere Spuren wechseln sich je Umlauf ab (planen()).

Noch nicht: Nuten mit Enden (Langloch, zum Rand offen) – dort kommt der Hub mit Abheben dazu.
Das Werkzeug, die Operation und das Programm folgen in den Schritten 3 bis 5.

Läuft ohne Oberfläche.
"""

import math
from collections import OrderedDict
from dataclasses import dataclass

from . import bahn as bn
from . import kontur_bahn as kb
from . import shape_caches
from .sprache import tr

BREITE_GLEICH = 0.02  # mm – so gleich muss die Nut überall breit sein
KNICK = math.radians(6.0)  # ab diesem Winkel zwischen zwei Stücken einer Wand: eine Ecke
NETZ = 0.001  # mm – so fein werden Kurven der Wände abgetastet (Ecken von Rundungen trennen)
PROBEN = 0.5  # mm – so dicht wird die Breite an der inneren Wand gemessen
SPIEL = 0.005  # mm – so viel Luft braucht die hintere Ecke der Klinge zur Außenwand
FORMEN_GEMERKT = 8
SCHRITT = 0.5  # mm – so lang ist ein Satz der Hobelbahn (die Spindel dreht je Satz nach)
SPUR_UEBERLAPP = 0.2  # so viel der Klingenbreite überlappen zwei Spuren
# mm – so schmal darf der Rand am Grund je Seite ungehobelt bleiben, sonst eine zweite Spur: Bis
# 14.11. waren es 0,05 – die Klinge 3,5 ließ in der 3,6er Nut je Seite einen Streifen 0,05 × Rest
# stehen, eine Stufe in der O-Ring-Nut. Jetzt laufen die äußeren Spuren bis SPIEL an die Wände.
SPUR_REST = 0.001
SPUR_SCHRAEG = math.radians(2.0)  # so schräg darf die Spur seitlich ausweichen (weich, nicht quer)
SPINDEL = "SPINDEL"  # der Kommentar mit dem Spindelwinkel vor jedem Satz: „(SPINDEL 123.456)“


@dataclass(frozen=True)
class Hobelnut:
    """Eine umlaufende Nut, deren Grund sich hobeln lässt (oder warum nicht: `grund`)."""

    name: str  # die Fläche des Grunds („Face12“)
    flaechen: tuple  # Grund und Wände
    breite: float
    z_boden: float
    z_oben: float  # die niedrigste Oberkante der Wände
    segmente: tuple  # die Mittellinie: kontur_bahn._Strecke / _Bogen, gegen den Uhrzeigersinn
    laenge: float  # der Mittellinie (mm)
    r_min: float  # ihr kleinster Radius; inf: nur Geraden
    geschlossen: bool = True
    grund: str = ""  # warum sie nicht geht – leer: geht
    # Nicht überall gleich breit (Manuel, 2026-12-01: „Dann muss man halt die Schnittbreite etwas
    # variieren“): je Stelle der Mittellinie (x, y, nx, ny, Breite) – der Punkt an der Innenwand,
    # quer zu ihr zur Außenwand (Einheitsvektor) und wie weit es dort bis zur Außenwand ist. Stelle i
    # liegt am Anfang von segmente[i]. `breite` ist dann die schmalste Stelle. Leer: überall gleich.
    strahlen: tuple = ()

    @property
    def breite_max(self):
        return max((s[4] for s in self.strahlen), default=self.breite)

    @property
    def tiefe(self):
        return self.z_oben - self.z_boden

    def text(self):
        """„3 breit, 2 tief, 223 lang, kleinster Radius 10“ – die Zeile im Assistenten."""
        from . import einheiten

        radius = (
            ""
            if not math.isfinite(self.r_min)
            else tr("hn.radius", r=einheiten.text(self.r_min, einheiten.LAENGE))
        )
        breite = einheiten.text(self.breite, einheiten.LAENGE)
        if self.strahlen:
            breite = f"{breite}–{einheiten.text(self.breite_max, einheiten.LAENGE)}"
        return tr(
            "hn.text",
            breite=breite,
            tiefe=einheiten.text(self.tiefe, einheiten.LAENGE),
            laenge=einheiten.text(self.laenge, einheiten.LAENGE, 0),
            radius=radius,
        )


# --- Erkennen ---------------------------------------------------------------------------------------

_NUTEN = OrderedDict()  # hashCode → (Form, [Hobelnut])
shape_caches.register(_NUTEN)


def alle_hobelnuten(form):
    """[Hobelnut] – alle umlaufenden Nuten der Form, auch die nicht hobelbaren (Hobelnut.grund)."""
    kennung = form.hashCode()
    eintrag = _NUTEN.get(kennung)
    if eintrag is not None and eintrag[0].isSame(form):
        return eintrag[1]
    ergebnis = _nuten(form)
    _NUTEN[kennung] = (form, ergebnis)
    while len(_NUTEN) > FORMEN_GEMERKT:
        _NUTEN.popitem(last=False)
    return ergebnis


def hobelnuten(form, namen=None):
    """[Hobelnut] – die hobelbaren Nuten der Form; mit `namen` nur die, zu denen eine dieser
    Flächen gehört (der Grund oder eine Wand)."""
    gesucht = set(namen) if namen is not None else None
    return [
        n
        for n in alle_hobelnuten(form)
        if not n.grund and (gesucht is None or gesucht & set(n.flaechen))
    ]


def _ist_grund(flaeche):
    """Eine ebene Fläche, die nach oben schaut, mit genau zwei Rändern?"""
    import Part

    if not isinstance(flaeche.Surface, Part.Plane) or len(flaeche.Wires) != 2:
        return False
    # Nicht über den Kasten: Mit Freiformrändern ist er um Hundertstel zu hoch.
    if abs(abs(flaeche.Surface.Axis.z) - 1.0) > 1e-9:
        return False
    u0, u1, v0, v1 = flaeche.ParameterRange
    return flaeche.normalAt((u0 + u1) / 2, (v0 + v1) / 2).z > 1.0 - 1e-6


def _nuten(form):
    from . import stl_teil

    # Ein Körper aus einem STL hat nur ebene Dreiecke – keinen Grund mit zwei Rändern. Am Geist
    # (68 242 Flächen) ging die Suche sonst bei jeder Vorschau alle durch: neunmal 3,6 s, in
    # denen das Fenster stand (2026-11-29).
    if stl_teil.daten(form) is not None:
        return []
    alle = form.Faces
    ergebnis = []
    for nummer, flaeche in enumerate(alle):
        if not _ist_grund(flaeche):
            continue
        aussen = flaeche.OuterWire
        innen = next(w for w in flaeche.Wires if not w.isSame(aussen))
        waende, z_oben = _waende(form, alle, flaeche)
        z_boden = float(flaeche.Surface.Position.z)
        if not waende or z_oben <= z_boden + kb.NAH:
            continue  # kein Grund zwischen zwei Wänden: eine Stufe, ein Absatz
        name = f"Face{nummer + 1}"
        ergebnis.append(nut_aus_draehten(name, (name, *waende), aussen, innen, z_boden, z_oben))
    return ergebnis


def nut_aus_draehten(name, flaechen, aussen, innen, z_boden, z_oben):
    """Die Hobelnut (Hobelnut) zwischen dem Draht `aussen` und dem Draht `innen` (waagrecht, in
    der Höhe z_boden) – auch ein Band einer Fläche (hobeln_flaeche), dessen Kanten keine Wände
    sind. Geht sie nicht, steht in `grund` warum."""
    breite, schwankung = _breite(aussen, innen)
    grund = ""
    segmente, laenge, r_min, strahlen = (), 0.0, math.inf, ()
    ecke = _ecke(aussen) or _ecke(innen)
    if ecke is not None:
        grund = tr("hn.grund.ecke", x=_mm(ecke[0]), y=_mm(ecke[1]))
    elif schwankung > BREITE_GLEICH:
        # Wechselnde Breite: die Spuren teilen sie je Stelle anteilig (_spurlagen_wechselnd).
        segmente, strahlen = _mittellinie_wechselnd(aussen, innen)
        if not segmente:
            grund = tr(
                "hn.grund.breite",
                von=_mm(breite - schwankung / 2),
                bis=_mm(breite + schwankung / 2),
            )
        else:
            breite = min(st[4] for st in strahlen)
    else:
        segmente = _mittellinie(aussen, breite)
        if not segmente:
            grund = tr("hn.grund.mittellinie")
    if segmente and not grund:
        laenge = sum(sg.laenge for sg in segmente)
        r_min = _kleinster_radius(segmente)
    return Hobelnut(
        name, tuple(flaechen), breite, z_boden, z_oben, tuple(segmente), laenge, r_min, True,
        grund, tuple(strahlen),
    )  # fmt: skip


def _mm(wert):
    from . import einheiten

    return einheiten.text(wert, einheiten.LAENGE)


def _waende(form, alle, grund):
    """(Namen der Wände am Rand des Grunds, die niedrigste Oberkante) – Wände stehen senkrecht
    und steigen vom Grund auf. Fehlt an einer Kante die Wand, ist es keine Nut: ([], 0)."""
    import Part

    namen, oben = [], math.inf
    z = float(grund.Surface.Position.z)
    for kante in grund.Edges:
        wand = None
        for nachbar in form.ancestorsOfType(kante, Part.Face):
            if nachbar.isSame(grund):
                continue
            hoehen = [float(v.Point.z) for v in nachbar.Vertexes]  # genau, anders als der Kasten
            if kb.ist_wand(nachbar) and max(hoehen) > z + kb.NAH and min(hoehen) > z - kb.NAH:
                wand = nachbar
        if wand is None:
            return [], 0.0
        oben = min(oben, max(float(v.Point.z) for v in wand.Vertexes))
        for k, f in enumerate(alle):
            if f.isSame(wand):
                if f"Face{k + 1}" not in namen:
                    namen.append(f"Face{k + 1}")
                break
    return namen, oben


def _breite(aussen, innen):
    """(Breite, Schwankung): der Abstand der inneren Wand zur äußeren, an Stellen alle PROBEN mm
    – der Mittelwert und der Unterschied zwischen größtem und kleinstem."""
    import Part

    anzahl = max(24, int(innen.Length / PROBEN))
    abstaende = [aussen.distToShape(Part.Vertex(p))[0] for p in innen.discretize(Number=anzahl)]
    kleinste, groesste = min(abstaende), max(abstaende)
    return (kleinste + groesste) / 2.0, groesste - kleinste


def _richtung_am_ende(segment, anfang):
    """Die Fahrtrichtung (Winkel) am Anfang oder Ende eines Stücks."""
    if segment.bogen is None:
        return math.atan2(segment.nach[1] - segment.von[1], segment.nach[0] - segment.von[0])
    p = segment.von if anfang else segment.nach
    radial = math.atan2(p[1] - segment.mitte[1], p[0] - segment.mitte[0])
    return radial - math.pi / 2 if segment.uhr else radial + math.pi / 2


def _knick(a, b):
    """Der Winkel (0 … π) zwischen dem Ende von `a` und dem Anfang von `b`."""
    d = (_richtung_am_ende(b, True) - _richtung_am_ende(a, False)) % (2 * math.pi)
    return min(d, 2 * math.pi - d)


def _ecke(draht):
    """Die erste Ecke im Rand `draht` – (x, y), wo zwei Stücke mit einem Knick aneinanderstoßen;
    None, wenn alles gerundet ist."""
    segmente = kb._segmente(draht, NETZ)
    for a, b in zip(segmente, segmente[1:] + segmente[:1], strict=True):
        if _knick(a, b) > KNICK:
            return a.nach
    return None


def _mittellinie(aussen, breite):
    """Die Mittellinie als Strecken und Bögen, gegen den Uhrzeigersinn – der äußere Rand um die
    halbe Breite nach innen; [] wenn der Versatz nicht ein geschlossener Zug wird."""
    try:
        draehte = kb._versatz_draehte(aussen, -breite / 2.0, False)
    except Exception:  # noqa: BLE001 – OpenCascade: kein Versatz
        return []
    if len(draehte) != 1 or not draehte[0].isClosed():
        return []
    segmente = kb._segmente(draehte[0], NETZ)
    if not segmente:
        return []
    # Gegen den Uhrzeigersinn: die umlaufene Fläche (Gaußsche Trapezformel über die Stellen) > 0.
    proben = kb._abtasten(segmente, 0.5, True)
    x, y = proben.x, proben.y
    flaeche = 0.5 * float(
        (x * (y[list(range(1, len(y))) + [0]]) - y * x[list(range(1, len(x))) + [0]]).sum()
    )
    if flaeche < 0:
        segmente = [s.umgekehrt() for s in reversed(segmente)]
    return segmente


def _mittellinie_wechselnd(aussen, innen):
    """(Segmente der Mittellinie gegen den Uhrzeigersinn, Strahlen) einer Nut, die nicht überall
    gleich breit ist (Hobelnut.strahlen): je PROBEN mm an der Innenwand quer zu ihr bis zur
    Außenwand gemessen, auf halbem Weg die Mitte. Quer, nicht zum nächsten Punkt: Vom Innenradius
    aus ist die nächste Außenwand die gerade daneben, quer zeigt er in die Außenecke – dorthin
    müssen die Spuren (Manuels Nut innen R 8, außen R 2: 27,9 statt 20,2 breit). ((), ()) wenn
    daraus kein geschlossener Zug wird."""
    import FreeCAD
    import numpy as np
    import Part

    # Die Außenwand fein als Strecken; je Strahl der nächste Schnitt davor.
    aussen_pkt = aussen.discretize(Deflection=NETZ * 10)
    ax = np.array([p.x for p in aussen_pkt])
    ay = np.array([p.y for p in aussen_pkt])

    def treffer(ix, iy, nx, ny):
        """Je Strahl der Weg bis zur Außenwand (inf: kein Schnitt)."""
        return _strahl_schnitt(ix, iy, nx, ny, ax, ay)

    # So dicht, dass die Strahlen auch an der Außenwand höchstens PROBEN auseinander liegen: In einer
    # Ecke fächern sie auf (am Innenradius 8 alle 0,5 mm → an der Außenwand bis 3 mm), und so lang
    # würden die Sätze der äußeren Spuren – die Spindel drehte in großen Stufen.
    # Nur dort Zwischenstrahlen, wo es nötig ist – auf den Geraden bleibt es bei PROBEN.
    anzahl = max(24, int(innen.Length / PROBEN))
    punkte = innen.discretize(Number=anzahl + 1)[:-1]
    ix = np.array([p.x for p in punkte])
    iy = np.array([p.y for p in punkte])
    # Gegen den Uhrzeigersinn: Dann liegt die Nut rechts der Innenwand.
    if float((ix * np.roll(iy, -1) - np.roll(ix, -1) * iy).sum()) < 0:
        ix, iy = ix[::-1].copy(), iy[::-1].copy()
    tx, ty = np.roll(ix, -1) - np.roll(ix, 1), np.roll(iy, -1) - np.roll(iy, 1)
    lang = np.hypot(tx, ty)
    nx, ny = ty / lang, -tx / lang
    breiten = treffer(ix, iy, nx, ny)
    if np.isfinite(breiten).all():
        hx, hy = ix + nx * breiten, iy + ny * breiten
        weit = np.hypot(np.roll(hx, -1) - hx, np.roll(hy, -1) - hy)
        teile = np.minimum(
            np.ceil(weit / PROBEN - 1e-9).astype(int), 40
        )  # je Lücke so viele Stücke
        if teile.max() > 1:
            j = np.repeat(np.arange(len(ix)), np.maximum(teile, 1))
            f = np.concatenate([np.arange(k) / k for k in np.maximum(teile, 1)])
            j1 = (j + 1) % len(ix)
            ix2, iy2 = ix[j] + f * (ix[j1] - ix[j]), iy[j] + f * (iy[j1] - iy[j])
            nx2, ny2 = nx[j] + f * (nx[j1] - nx[j]), ny[j] + f * (ny[j1] - ny[j])
            lang = np.hypot(nx2, ny2)
            ix, iy, nx, ny = ix2, iy2, nx2 / lang, ny2 / lang
            breiten = treffer(ix, iy, nx, ny)
    z = float(innen.Vertexes[0].Point.z)
    if not np.isfinite(breiten).all():
        return (), ()
    mx, my = ix + nx * breiten / 2.0, iy + ny * breiten / 2.0
    try:
        zug = Part.makePolygon([FreeCAD.Vector(float(x), float(y), z) for x, y in zip(mx, my, strict=True)]
                               + [FreeCAD.Vector(float(mx[0]), float(my[0]), z)])  # fmt: skip
        segmente = kb._segmente(zug, NETZ)
    except Exception:  # noqa: BLE001 – OpenCascade: kein Zug
        return (), ()
    # Stelle i am Anfang von segmente[i]: 1 : 1, sonst taugt der Zug nicht.
    if len(segmente) != len(mx):
        return (), ()
    erster = int(np.argmin((mx - segmente[0].von[0]) ** 2 + (my - segmente[0].von[1]) ** 2))
    folge = [(erster + i) % len(mx) for i in range(len(mx))]
    strahlen = tuple(
        (float(ix[i]), float(iy[i]), float(nx[i]), float(ny[i]), float(breiten[i])) for i in folge
    )
    return tuple(segmente), strahlen


def _kleinster_radius(segmente):
    """Der kleinste Radius der Mittellinie: der der Bögen; bei Linienzügen (eine Freiformkurve)
    der Umkreis dreier Stellen nacheinander."""
    kleinster = math.inf
    for a, b in zip(segmente, segmente[1:] + segmente[:1], strict=True):
        if a.bogen is not None:
            kleinster = min(kleinster, a.radius)
        elif b.bogen is None:
            winkel = _knick(a, b)
            if winkel > 1e-4:  # zwei Sehnen einer Kurve: R ≈ mittlere Sehne ÷ Winkel
                kleinster = min(kleinster, 0.5 * (a.laenge + b.laenge) / winkel)
    return kleinster


# --- Die Klinge -------------------------------------------------------------------------------------
#
# Die Klinge ist ein Rechteck: die Schneide vorn (`breite` quer) auf dem Punkt der Bahn, der Körper
# `laenge` dahinter; sie dreht um den Punkt. Sie steht nie genau in Fahrtrichtung (Gegenprüfung vom
# 14.11.):
# - Steuerungen, die den Winkel VOR dem Satz stellen (Heidenhain Zyklus 13 + M19, LinuxCNC/Haas
#   M19 R, Fanuc/Mach M19 S), drehen am alten Punkt schon für den nächsten Satz. Das Programm gibt
#   ihnen die Mitte zweier Winkel (postprozessor) – sie steht dann bis zu einem halben Satzschritt
#   (Schritt ÷ 2R) neben der Fahrtrichtung. Mit dem Winkel des nächsten Punkts waren es am Deckel
#   (b 3,5 × 1,1, R 12) 0,032 mm hinter der Wand, bei R 3 mit 2,6 × 2 0,18 mm.
# - Fanuc stellt in ganzen Grad (M19 S, ± 0,5°); auch sonst steht eine Spindel nicht genauer:
#   WINKEL_FEHLER.
# Beides rechnen kleinster_radius_fuer() (für den Vorschlag und die erste Prüfung) und, genau an
# jeder Stelle der Bahn, _klinge_luft().

WINKEL_FEHLER = math.radians(0.5)
PROBE = 0.04  # mm – so dicht wird die Mittellinie für _klinge_luft() abgetastet (Fehler < 0,0002)


# Kürzere Sätze in Bögen (Manuel, 2026-11-14, Frage 2: „C und D“): Je kürzer der Satz, desto weniger
# dreht die Klinge bei den Steuerungen, die den Winkel vor dem Satz stellen, voraus (halber Satzschritt
# ÷ Radius) und desto kleiner die Sehne – in einem Bogen so kurz, dass der halbe Schritt höchstens
# BOGEN_WINKEL ausmacht, aber nicht kürzer als SCHRITT_MIN (sonst Sätze ohne Ende).
BOGEN_WINKEL = math.radians(0.25)
SCHRITT_MIN = 0.1  # mm


def schritt_im_bogen(radius, schritt=SCHRITT):
    """Die Satzlänge auf einem Bogen mit `radius` (der Mittellinie; inf: Gerade) – `schritt`,
    in Bögen kürzer (BOGEN_WINKEL, höchstens bis SCHRITT_MIN)."""
    if not math.isfinite(radius) or radius <= 0:
        return schritt
    return min(schritt, max(SCHRITT_MIN, 2.0 * radius * math.tan(BOGEN_WINKEL)))


# Rund geschliffene Klingen (Manuel, 2026-11-21, Horn Supermini 105: „die auf eine seite rund ist …
# der kleinste drehdurchmesser wäre 10mm also ein radius von 5mm“): Eine Seite ist mit dem Radius
# `rund` geschliffen und passt so in die Außenwand jeder Nut ab diesem Radius; die andere Seite ist
# gerade. Die Klinge darf dann so breit sein wie die Nut – direkt hinter der Schneide schabt die
# Flanke höchstens VOLL mit.
VOLL = 0.003  # mm


def klingen_umriss(breite, laenge, freiwinkel=0.0, teile=4, rund=0.0):
    """[(u, v)] Punkte des Umrisses der Klinge von oben: u längs (0 an der Schneide, nach hinten
    negativ), v quer (+ links in Fahrtrichtung, an der Schneide ± die halbe Breite). Mit seitlichem
    Freiwinkel (Grad) wird sie nach hinten je Seite um u · tan(Winkel) schmaler (ein Trapez; 0: ein
    Rechteck). `rund` (mm): Eine Seite ist mit diesem Radius rund geschliffen – > 0 die linke, < 0
    die rechte; wo die Rundung die gerade Seite trifft, endet die Klinge."""
    b2, lg = breite / 2.0, max(laenge, 0.0)
    schmaler = math.tan(math.radians(max(freiwinkel, 0.0)))
    rho = abs(rund)
    if rho > 0:
        teile = max(teile, 8)
        # Die Rundung trifft die gerade Seite nach diesem Weg – dahinter ist keine Klinge mehr.
        lg = min(lg, math.sqrt(max(rho * rho - max(rho - breite, 0.0) ** 2, 0.0)))
    punkte = [(0.0, b2), (0.0, -b2)]
    for k in range(1, teile + 1):
        u = lg * k / teile
        v = max(b2 - u * schmaler, 0.0)
        if rho <= 0:
            punkte += [(-u, v), (-u, -v)]
            continue
        runde = max(min(b2 - (rho - math.sqrt(max(rho * rho - u * u, 0.0))), v), -v)
        punkte += [(-u, runde), (-u, -v)] if rund > 0 else [(-u, v), (-u, -runde)]
    return punkte


def _halbe_luft(nut_breite, breite):
    """So weit darf die Klinge neben der Mittellinie der Nut liegen: bis SPIEL vor die Wand – ist
    sie (fast) so breit wie die Nut, bis VOLL hinter ihre eigene Schneide."""
    return max(nut_breite / 2.0 - SPIEL, breite / 2.0 + VOLL)


def _ueberstand(r, breite, laenge, schritt, r_mitte=None, freiwinkel=0.0, rund=0.0):
    """(außen, innen): so weit ragt die Klinge über die halbe Schneidenbreite neben ihrer Spur
    hinaus – auf einem Bogen, auf dem die Spur den Radius `r` hat (inf: auf einer Geraden), wenn
    sie bis zu einem halben Satzschritt (Satz im Bogen ÷ 2 · `r_mitte`, der Radius der Mittellinie)
    und WINKEL_FEHLER neben der Fahrtrichtung steht, nach beiden Seiten. Außen: was weiter vom
    Mittelpunkt kommt als die Schneide; innen: was näher kommt, dazu die Höhe der Sehne zwischen
    zwei Sätzen. Die Klinge mit ihrem Umriss (klingen_umriss, auch mit seitlichem Freiwinkel);
    `rund`: der Radius ihrer runden Seite – > 0: sie zeigt nach außen, < 0: nach innen."""
    b2 = breite / 2.0
    umriss = klingen_umriss(breite, laenge, freiwinkel, 16, rund)  # v: + nach außen
    if not math.isfinite(r):
        d = WINKEL_FEHLER
        c, s = math.cos(d), math.sin(d)
        aussen = max(max(abs(u) * s + v * c, -abs(u) * s + v * c) for u, v in umriss) - b2
        innen = max(max(abs(u) * s - v * c, -abs(u) * s - v * c) for u, v in umriss) - b2
        return max(aussen, 0.0), max(innen, 0.0)
    rm = r if r_mitte is None else r_mitte
    satz = schritt_im_bogen(rm, schritt)
    d = min(satz / (2.0 * max(rm, 1e-9)) + WINKEL_FEHLER, math.pi / 4)
    # Der Mittelpunkt im Ursprung, die Spur bei (r, 0), Fahrtrichtung +y; die Klinge um ±d gedreht.
    weitest, naechst = 0.0, math.inf
    for dd in (d, -d):
        hx, hy = -math.sin(dd), math.cos(dd)  # längs
        nx, ny = math.cos(dd), math.sin(dd)  # quer, nach außen
        for u, v in umriss:
            x, y = r + u * hx + v * nx, u * hy + v * ny
            abstand = math.hypot(x, y)
            weitest, naechst = max(weitest, abstand), min(naechst, abstand)
    # Zwischen zwei Sätzen fährt sie die Sehne: in der Mitte um ihre Höhe (s² ÷ 8R) nach innen.
    sehne = satz * satz / (8.0 * max(rm, 1e-9))
    return max(weitest - (r + b2), 0.0), max((r - b2) - naechst, 0.0) + sehne


def kleinster_radius_fuer(
    nut_breite, breite, laenge, schritt=SCHRITT, freiwinkel=0.0, rund=0.0, gegen=False
):
    """Der kleinste Radius der Mittellinie, den eine Klinge (`breite` breit, der Körper `laenge`
    hinter der Schneide) in einer Nut der Breite `nut_breite` fahren kann: Sie ragt dort nach
    keiner Seite weiter als bis SPIEL vor die Wand (_ueberstand). 0: jede Kurve; inf: die Klinge
    ist zu breit, oder sie stößt schon auf einer Geraden an (WINKEL_FEHLER). `rund`: der Radius
    ihrer runden Seite (sie zeigt nach außen – so wählt planen() die Fahrtrichtung; `gegen`: in
    einer Gegenkurve, dort zeigt sie nach innen)."""
    luft = _halbe_luft(nut_breite, breite) - breite / 2.0
    if breite > nut_breite + 1e-6:
        return math.inf

    seite = -abs(rund) if gegen else abs(rund)

    def geht(r):
        return max(_ueberstand(r, breite, laenge, schritt, None, freiwinkel, seite)) <= luft + 1e-12

    if not geht(math.inf):
        return math.inf
    unten, oben = 0.0, max(breite, 1.0)
    while not geht(oben):
        oben *= 2.0
        if oben > 1e6:
            return math.inf
    for _ in range(60):
        mitte = (unten + oben) / 2.0
        if geht(mitte):
            oben = mitte
        else:
            unten = mitte
    return oben if unten > 0 or not geht(1e-9) else 0.0


def klinge_pruefen(nut, breite, laenge, schritt=SCHRITT, freiwinkel=0.0, rund=0.0):
    """ "" wenn die Klinge die Nut fahren kann – sonst der Satz, warum nicht (zu breit; der
    Radius, den sie bräuchte)."""
    if breite <= 0:
        return tr("hn.grund.klinge_breite_fehlt")
    # So breit wie die Nut nur, wenn die Klinge hinter der Schneide schmaler wird.
    grenze = nut.breite + 1e-6 if rund or freiwinkel > 0 else nut.breite - 2 * SPIEL + 1e-9
    if breite > grenze:
        return tr("hn.grund.klinge_breit", b=_mm(breite), breite=_mm(nut.breite))
    noetig = kleinster_radius_fuer(nut.breite, breite, laenge, schritt, freiwinkel, rund)
    if not math.isfinite(noetig):
        return tr("hn.grund.klinge_gerade", b=_mm(breite), breite=_mm(nut.breite))
    if nut.r_min < noetig - 1e-9:
        return tr(
            "hn.grund.klinge_radius", r=_mm(nut.r_min), noetig=_mm(noetig), laenge=_mm(laenge)
        )
    if rund:
        # Kurven, die andersherum laufen als die Nut: dort liegt die gerade Seite außen.
        gegen = [s.radius for s in nut.segmente if s.bogen is not None and s.uhr]
        if gegen:
            noetig = kleinster_radius_fuer(
                nut.breite, breite, laenge, schritt, freiwinkel, rund, gegen=True
            )
            if min(gegen) < noetig - 1e-9:
                return tr("hn.grund.klinge_gegenkurve", r=_mm(min(gegen)), noetig=_mm(noetig))
    return ""


def _klinge_luft(nut, reihe, breite, laenge, freiwinkel=0.0, rund=0.0):
    """Je Stelle der Spur `reihe` ([(x, y, Richtung)], geschlossen) die kleinste Luft der Klinge
    zur Wand, weniger SPIEL (< 0: zu nah), und die Seite (+1 links, −1 rechts der Fahrt), an der es am
    engsten ist – genau gerechnet gegen die Mittellinie (die Wände liegen ± Breite/2 neben ihr),
    in jeder Stellung, die eine Steuerung fährt: am Punkt mit seinem Winkel (Siemens, SPOS im
    Satz); mit der Mitte aus dem Winkel davor und seinem am Punkt davor, unterwegs und am Punkt
    (die Steuerungen, die vor dem Satz drehen); jeweils ± WINKEL_FEHLER."""
    import numpy as np

    proben = kb._abtasten(nut.segmente, PROBE, True)
    mx, my = proben.x, proben.y
    anzahl_m = len(mx)
    tx, ty = np.roll(mx, -1) - np.roll(mx, 1), np.roll(my, -1) - np.roll(my, 1)
    lang = np.hypot(tx, ty)
    tx, ty = tx / lang, ty / lang
    n = len(reihe)
    px = np.array([p[0] for p in reihe])
    py = np.array([p[1] for p in reihe])
    pr = np.unwrap(np.array([p[2] for p in reihe]))
    # Je Stelle die nächste Probe der Mittellinie (in Stücken: n × Proben wäre zu groß).
    naechste = np.empty(n, dtype=int)
    for k in range(0, n, 256):
        d2 = (px[k : k + 256, None] - mx[None]) ** 2 + (py[k : k + 256, None] - my[None]) ** 2
        naechste[k : k + 256] = d2.argmin(axis=1)
    vor = np.roll(np.arange(n), 1)
    dr = (pr - pr[vor] + math.pi) % (2 * math.pi) - math.pi
    mitte_r = pr[vor] + dr / 2.0
    e = WINKEL_FEHLER
    # Stellungen: (x, y, Winkel, Stelle, nächste Probe)
    teile = []
    for sx, sy, sr, sk in (
        (px, py, pr + e, naechste),
        (px, py, pr - e, naechste),
        (px[vor], py[vor], mitte_r + e, naechste[vor]),
        (px[vor], py[vor], mitte_r - e, naechste[vor]),
        ((px + px[vor]) / 2, (py + py[vor]) / 2, mitte_r + e, naechste),
        ((px + px[vor]) / 2, (py + py[vor]) / 2, mitte_r - e, naechste),
        (px, py, mitte_r + e, naechste),
        (px, py, mitte_r - e, naechste),
    ):
        teile.append((sx, sy, sr, np.arange(n), sk))
    sx = np.concatenate([t[0] for t in teile])
    sy = np.concatenate([t[1] for t in teile])
    sr = np.concatenate([t[2] for t in teile])
    stelle = np.concatenate([t[3] for t in teile])
    start = np.concatenate([t[4] for t in teile])
    b2, lg = breite / 2.0, max(laenge, 0.0)
    lokal = klingen_umriss(breite, lg, freiwinkel, rund=rund)
    lu = np.array([u for u, _v in lokal])
    lv = np.array([v for _u, v in lokal])
    fenster = int(math.ceil((lg + b2 + 0.3) / PROBE)) + 2
    versatz = np.arange(-fenster, fenster + 1)
    erlaubt = _halbe_luft(nut.breite, breite)
    luft = np.full(len(sx), np.inf)
    seite = np.zeros(len(sx))
    for k in range(0, len(sx), 256):
        sl = slice(k, k + 256)
        c, s = np.cos(sr[sl])[:, None], np.sin(sr[sl])[:, None]
        qx = sx[sl][:, None] + c * lu[None] - s * lv[None]  # (Stellungen, Punkte der Klinge)
        qy = sy[sl][:, None] + s * lu[None] + c * lv[None]
        idx = (start[sl][:, None] + versatz[None]) % anzahl_m  # (Stellungen, Fenster)
        fx, fy = mx[idx][:, None, :], my[idx][:, None, :]
        d2 = (qx[:, :, None] - fx) ** 2 + (qy[:, :, None] - fy) ** 2
        wo = d2.argmin(axis=2)
        nah = np.take_along_axis(idx[:, None, :].repeat(len(lu), 1), wo[:, :, None], 2)[:, :, 0]
        kreuz = tx[nah] * (qy - my[nah]) - ty[nah] * (qx - mx[nah])
        abstand = np.sqrt(np.take_along_axis(d2, wo[:, :, None], 2)[:, :, 0]) * np.sign(kreuz)
        l_je = erlaubt - np.abs(abstand)
        schlimm = l_je.argmin(axis=1)
        luft[sl] = l_je[np.arange(len(schlimm)), schlimm]
        seite[sl] = np.sign(abstand[np.arange(len(schlimm)), schlimm])
    je_stelle = np.full(n, np.inf)
    seite_je = np.zeros(n)
    for i in np.argsort(-luft):  # zuletzt die engste: sie bleibt stehen
        if luft[i] <= je_stelle[stelle[i]]:
            je_stelle[stelle[i]] = luft[i]
            seite_je[stelle[i]] = seite[i] or 1.0
    # Die Seite zählte bis hier längs der Mittellinie – fährt die Spur andersherum: umdrehen.
    mit = tx[naechste] * np.cos(pr) + ty[naechste] * np.sin(pr)
    return je_stelle, np.where(mit < 0, -seite_je, seite_je)


# --- Die Bahn ---------------------------------------------------------------------------------------

# Manuel, 2026-11-14: „Die Einfahrt muss flach passieren also an einem geraden Stück in einer
# Rampe ins Bauteil also 0.3 mm vor Oberkante anfangen und in Richtung der Nut fahren“ – und: „man
# kann die Zustellung auch über die komplette Nut machen ist sinnvoller ja auch die erste Zustellung
# einfach so machen .... Das es sozusagen eine stetiges gefallen durch die Nut geht“.
DUENN_XY = 0.001  # mm – so weit darf ein ausgelassener Punkt einer Spur von der Geraden liegen
DUENN_WINKEL = 0.05  # Grad – und sein Spindelwinkel von dem, der dort zwischen den Nachbarn wäre
# Grad – weiter dreht die Klinge zwischen zwei behaltenen Stellen nicht: Die Steuerungen, die den
# Winkel im Satz stellen (SPOS, M19), drehen am Satzanfang auf den Winkel des Satzendes – die
# Klinge steht dort um die ganze Drehung des Satzes quer. Die Luft zur Wand ist für den Satz im
# Bogen gerechnet (_ueberstand: halber Schritt ≤ BOGEN_WINKEL); ohne diese Grenze fasste das
# Ausdünnen Bögen bis zur Sehnenhöhe DUENN_XY zusammen (R 6: 2,1° je Satz) – gemessen
# (test_hobeln_drehmaschine, SPOS springt): Rechteck R 6 0,0124 mm, Kreis R 12 0,0033 mm in der
# Wand; mit 0,5° Luft 0,0048 und 0,0072 mm wie vor dem Ausdünnen, mit 1° am Kreis nur 0,0019 mm.
DUENN_SPRUNG = math.degrees(2.0 * BOGEN_WINKEL)
UEBER_MATERIAL = 0.3  # mm – so hoch über dem Material endet das senkrechte Hinab
GERADE_MIN = 2.0  # mm – so lang muss ein gerades Stück der Mittellinie sein, um dort anzufangen
LUFT_BOGEN = 5.0  # mm – ohne gerades Stück: so lang die Rampe in der Luft vor dem Material


@dataclass(frozen=True)
class Hobelwerte:
    """Was das Hobeln braucht; Längen in mm, Winkel in Grad, z nach oben im Job."""

    breite: float  # der Klinge (quer zur Fahrt)
    laenge: float  # der Klinge hinter der Schneide
    versatz: float  # bei diesem Spindelwinkel zeigt die Schneide nach +X
    zustellung: float  # je Umlauf tiefer (Horn: höchstens 0,3 je Hub)
    rest: float  # so viel steht nach dem Fräsen noch über dem Grund
    sicher: float  # z für den Eilgang über allem
    vorschub: float  # mm/min – die Schnittgeschwindigkeit
    eintauchen: float = 0.0  # mm/min – hinab bis über das Material; 0: wie der Vorschub
    aufmass: float = 0.0  # bleibt auf dem Grund stehen
    leerumlaeufe: int = 1  # Umläufe auf Endtiefe ohne Zustellung
    sicherheit: float = 2.0  # so weit über der Oberkante endet der Eilgang hinab
    schritt: float = SCHRITT
    freiwinkel: float = 0.0  # Grad, seitlicher Freiwinkel der Klinge (klingen_umriss)
    # mm – der Radius der runden Seite der Klinge: > 0 links in Schnittrichtung, < 0 rechts; 0: gerade
    rund: float = 0.0


@dataclass
class Hobelbahn:
    """Ergebnis von planen()."""

    punkte: list  # [bahn.Punkt], je Satz der Spindelwinkel als Notiz „SPINDEL …“
    winkel: list  # je Punkt der Spindelwinkel (Grad, fortlaufend) – None im Eilgang
    spuren: int
    umlaeufe: int  # je Spur, mit den Leerumläufen
    laenge: float  # mm im Vorschub
    zeit: float  # Minuten
    spur: list = None  # je Punkt die Spur (0 …), None außerhalb eines Umlaufs
    stelle: list = None  # je Punkt die Stelle der Spur (0: wo die Klinge ins Material kommt)
    gerade: bool = True  # angefangen auf einem geraden Stück (sonst an der flachsten Stelle)


def _stellen_je_stueck(nut, schritt):
    """[(x, y, Richtung rad, Nummer des Stücks)] längs der Mittellinie, höchstens `schritt`
    auseinander, der erste Punkt am Anfang, ohne Wiederholung am Ende (geschlossen)."""
    ergebnis = []
    for nummer, s in enumerate(nut.segmente):
        satz = schritt if s.bogen is None else schritt_im_bogen(s.radius, schritt)
        anzahl = max(1, int(math.ceil(s.laenge / satz - 1e-9)))
        for i in range(anzahl):
            t = i / anzahl
            x, y = s.bei(t)
            if s.bogen is None:
                richtung = math.atan2(s.nach[1] - s.von[1], s.nach[0] - s.von[0])
            else:
                radial = math.atan2(y - s.mitte[1], x - s.mitte[0])
                richtung = radial - math.pi / 2 if s.uhr else radial + math.pi / 2
            ergebnis.append((float(x), float(y), richtung, nummer))
    return ergebnis


def _stellen(nut, schritt):
    """[(x, y, Richtung rad)] längs der Mittellinie (_stellen_je_stueck)."""
    return [s[:3] for s in _stellen_je_stueck(nut, schritt)]


def _weg(punkte):
    """Die Längen von Punkt zu Punkt einer geschlossenen Folge [(x, y, …)]: [i] von i−1 nach i."""
    return [math.hypot(punkte[i][0] - punkte[i - 1][0], punkte[i][1] - punkte[i - 1][1])
            for i in range(len(punkte))]  # fmt: skip


def _anfang(nut, stellen):
    """(Stelle, an der die Klinge ins Material kommt; wie viele Stellen davor die Rampe in der Luft
    beginnt; auf einer Geraden?) – Manuel: „an einem geraden Stück in einer Rampe ins Bauteil“. Das
    längste gerade Stück der Mittellinie (Strecken ohne Knick hintereinander, wenigstens
    GERADE_MIN): die Rampe in der Luft über seine erste Hälfte, in der Mitte ins Material – die
    Spindel steht dort fest. Ohne gerades Stück (Kreis, Ellipse) die flachste Stelle (am
    wenigsten Drehung auf ±2 mm), die Rampe LUFT_BOGEN davor."""
    seg = nut.segmente
    n_seg = len(seg)
    beste, beste_laenge, beste_zug = None, 0.0, ()
    if any(s.bogen is not None for s in seg):
        # Bei einem Stück anfangen, vor dem keine Gerade ohne Knick liegt.
        erster = next(
            i for i in range(n_seg)
            if not (seg[i].bogen is None and seg[i - 1].bogen is None
                    and _knick(seg[i - 1], seg[i]) < 1e-6)
        )  # fmt: skip
        i = 0
        while i < n_seg:
            k = (erster + i) % n_seg
            if seg[k].bogen is not None:
                i += 1
                continue
            laenge, j, zug = 0.0, i, []
            while j < n_seg:
                kk = (erster + j) % n_seg
                vorher = (erster + j - 1) % n_seg
                if seg[kk].bogen is not None or (j > i and _knick(seg[vorher], seg[kk]) >= 1e-6):
                    break
                laenge += seg[kk].laenge
                zug.append(kk)
                j += 1
            if laenge > beste_laenge:
                beste, beste_laenge, beste_zug = k, laenge, tuple(zug)
            i = max(j, i + 1)
    n = len(stellen)
    weg = _weg(stellen)
    if beste is not None and beste_laenge >= GERADE_MIN:
        # Die erste Stelle des Zugs in Fahrtrichtung – die Stellen können andersherum laufen
        # (runde Klinge links), dann liegt sie am anderen Ende des Zugs.
        s0 = next(
            (i for i, p in enumerate(stellen)
             if p[3] in beste_zug and stellen[i - 1][3] not in beste_zug),
            next(i for i, p in enumerate(stellen) if p[3] == beste),
        )  # fmt: skip
        luft, m = 0.0, 0
        while luft < beste_laenge / 2.0 - 1e-9 and m < n - 1:
            m += 1
            luft += weg[(s0 + m) % n]
        return (s0 + m) % n, m, True
    # Die flachste Stelle: am wenigsten Drehung der Richtung auf ±2 mm.
    dreh = [((stellen[i][2] - stellen[i - 1][2] + math.pi) % (2 * math.pi)) - math.pi
            for i in range(n)]  # fmt: skip
    fenster = max(1, int(round(2.0 / max(sum(weg) / n, 1e-9))))
    summe = [abs(sum(dreh[(i + k) % n] for k in range(-fenster, fenster + 1))) for i in range(n)]
    c = min(range(n), key=lambda i: (round(summe[i], 9), i))
    luft_soll = min(LUFT_BOGEN, sum(weg) / 8.0)
    luft, m = 0.0, 0
    while luft < luft_soll - 1e-9 and m < n - 1:
        luft += weg[(c - m) % n]
        m += 1
    return c, m, False


def _spuren(nut, breite):
    """Die Versätze der Spuren quer zur Mittellinie (mm, + nach links): eine, wenn die Klinge die
    Nut füllt; sonst so viele, dass sie mit SPUR_UEBERLAPP überlappen und die äußeren an den
    Wänden laufen."""
    frei = max(nut.breite - breite - 2 * SPIEL, 0.0) / 2.0
    if frei <= SPUR_REST + 1e-9:
        return [0.0]
    abstand = breite * (1.0 - SPUR_UEBERLAPP)
    anzahl = int(math.ceil(2 * frei / abstand - 1e-9)) + 1
    return [-frei + 2 * frei * k / (anzahl - 1) for k in range(anzahl)]


KRUEMMUNG_WEG = 0.05  # mm


def _kruemmung(stellen, laenge):
    """Je Stelle der kleinste Krümmungsradius (mit Vorzeichen: + Linkskurve) über die Länge der
    Klinge dahinter – dort schwenkt ihre hintere Ecke aus; inf auf Geraden."""
    n = len(stellen)
    radien = []
    for i in range(n):
        # Über wenigstens KRUEMMUNG_WEG: Stücke einer Freiform, deren Stellen nur 0,001 auseinander
        # liegen, ergaben sonst Scheinradien (0,1 statt 17) und daraus einen Versatz ins Unendliche.
        ds, dr, k = 0.0, 0.0, i
        while k > i - n:
            x0, y0, r0 = stellen[k - 1][:3]
            x1, y1, r1 = stellen[k][:3]
            ds += math.hypot(x1 - x0, y1 - y0)
            dr += (r1 - r0 + math.pi) % (2 * math.pi) - math.pi
            k -= 1
            if ds >= KRUEMMUNG_WEG:
                break
        radien.append(ds / dr if abs(dr) > 1e-9 else math.inf)
    ergebnis = []
    for i in range(n):
        kleinster, weg, k = math.inf, 0.0, i
        while weg <= laenge + 1e-9 and k > i - n:
            r = radien[k % n]
            if abs(r) < abs(kleinster):
                kleinster = r
            x0, y0 = stellen[(k - 1) % n][:2]
            x1, y1 = stellen[k % n][:2]
            weg += math.hypot(x1 - x0, y1 - y0)
            k -= 1
        ergebnis.append(kleinster)
    return ergebnis


def _weich(stellen, versaetze, d_spur, schraeg=SPUR_SCHRAEG):
    """Die Versätze je Stelle so geglättet, dass die Spur höchstens um SPUR_SCHRAEG seitlich
    ausweicht – nur in die sichere Richtung (weiter weg von d_spur), nie zurück: Sonst spränge die
    Klinge am Anfang einer Kurve quer (am Rechteck R 10 um 19°)."""
    n = len(versaetze)
    basis = d_spur if isinstance(d_spur, list) else [d_spur] * n  # je Stelle: wechselnde Breite
    s = [d - b for d, b in zip(versaetze, basis, strict=True)]
    k = math.tan(schraeg)
    wege = _weg(stellen)
    for _ in range(4 * n):
        geaendert = False
        for i in list(range(n)) + list(range(n - 1, -1, -1)):
            for j, weg in ((i - 1, wege[i]), ((i + 1) % n, wege[(i + 1) % n])):
                nachbar = s[j % n]
                grenze = abs(nachbar) - k * weg
                if grenze > abs(s[i]) + 1e-12 and (s[i] == 0 or (s[i] > 0) == (nachbar > 0)):
                    s[i] = math.copysign(grenze, nachbar)
                    geaendert = True
        if not geaendert:
            break
    return [b + v for b, v in zip(basis, s, strict=True)]


# _versatz_erlaubt: (Nutbreite, Klingenbreite, Länge, |Radius|, Schritt, Freiwinkel) → Versatz. Die
# Stellen einer Nut haben nur wenige verschiedene Radien (am Deckel 101, gerundet 2), gefragt wurde
# je Stelle und Spur: 2200 Mal je planen(), mit 40 Halbierungen zu je einem _ueberstand – die halbe
# Zeit von planen() am Deckel (1,4 von 2,5 s, gemessen 2026-11-15).
_ERLAUBT = OrderedDict()
ERLAUBT_GEMERKT = 4096


def _versatz_erlaubt(nut, breite, laenge, radius, schritt=SCHRITT, freiwinkel=0.0, rund=0.0):
    """So weit darf die Spur in einer Kurve mit `radius` (der Mittellinie) zur Außenwand hin liegen,
    damit die Klinge dort (_ueberstand, außen) vor ihr bleibt – −inf: nirgends. Gemerkt (_ERLAUBT,
    genau dieselben Werte). `rund`: wie _ueberstand (> 0: die runde Seite außen)."""
    schluessel = (
        float(nut.breite), float(breite), float(laenge), abs(float(radius)), float(schritt),
        float(freiwinkel), float(rund),
    )  # fmt: skip
    wert = _ERLAUBT.get(schluessel)
    if wert is None:
        wert = _versatz_rechnen(nut, breite, laenge, radius, schritt, freiwinkel, rund)
        _ERLAUBT[schluessel] = wert
        while len(_ERLAUBT) > ERLAUBT_GEMERKT:
            _ERLAUBT.popitem(last=False)
    return wert


def _versatz_rechnen(nut, breite, laenge, radius, schritt=SCHRITT, freiwinkel=0.0, rund=0.0):
    """_versatz_erlaubt ohne Merken."""
    r = abs(radius)
    if not math.isfinite(r):
        return math.inf
    wand = r + nut.breite / 2.0 - SPIEL

    def luft(d):
        aussen, _innen = _ueberstand(r + d, breite, laenge, schritt, r, freiwinkel, rund)
        return wand - (r + d + breite / 2.0) - aussen

    unten, oben = -nut.breite / 2.0, nut.breite / 2.0
    if luft(unten) < 0:
        return -math.inf
    if luft(oben) >= 0:
        return oben
    for _ in range(40):
        mitte = (unten + oben) / 2.0
        if luft(mitte) >= 0:
            unten = mitte
        else:
            oben = mitte
    return unten


def _spur_lage(stellen, versaetze):
    """[(x, y, Richtung)] der Spur: die Stellen um ihren Versatz quer verschoben."""
    return [
        (x + d * -math.sin(richtung), y + d * math.cos(richtung), richtung)
        for (x, y, richtung, *_n), d in zip(stellen, versaetze, strict=True)
    ]


def _spur_planen(nut, w, stellen, d_spur, kruemmung, mehrere):
    """[(x, y, Richtung)] einer Spur, die Klinge an jeder Stelle ganz im Grund (_klinge_luft): In
    der Kurve rückt die Spur zur Mitte (am Rechteck R 10 mit der Klinge 2,6 × 2 sonst 0,11 mm² über
    die Wand), wo es danach noch eng ist, weiter – bei der Ellipse mit zwei Spuren lag die Klinge
    sonst 0,015 mm in der Wand. ValueError, wenn es nicht geht."""
    reihe = [d_spur] * len(stellen)
    if mehrere:
        for i, radius in enumerate(kruemmung):
            # Linkskurve: außen ist rechts – dort liegt die runde Seite bei w.rund < 0.
            aussen = -w.rund if radius > 0 else w.rund
            erlaubt = _versatz_erlaubt(
                nut, w.breite, w.laenge, radius, w.schritt, w.freiwinkel, aussen
            )
            erlaubt = max(erlaubt, -nut.breite / 2.0)  # −inf: die genaue Prüfung unten lehnt ab
            if radius > 0:  # Linkskurve: die Außenwand liegt rechts (−)
                reihe[i] = max(reihe[i], -erlaubt)
            elif radius < 0:
                reihe[i] = min(reihe[i], erlaubt)
        reihe = _weich(stellen, reihe, d_spur)
    for _versuch in range(12):
        lage = _spur_lage(stellen, reihe)
        luft, seite = _klinge_luft(nut, lage, w.breite, w.laenge, w.freiwinkel, w.rund)
        if not all(math.isfinite(v) for p in lage for v in p[:2]) or not all(
            math.isfinite(float(v)) for v in luft
        ):
            raise ValueError(tr("hn.grund.klinge_eng"))
        zu_nah = [i for i in range(len(lage)) if luft[i] < -1e-4]
        if not zu_nah:
            return lage
        if not mehrere:
            break
        n = len(reihe)
        for i in zu_nah:  # weg von der Wand, an der es eng ist – auch der Punkt davor (er dreht)
            schub = -seite[i] * (-luft[i] + 0.002)
            for k in (i, (i - 1) % n):
                reihe[k] += schub
        reihe = _weich(stellen, reihe, d_spur)
    i = min(range(len(lage)), key=lambda k: luft[k])
    raise ValueError(
        tr("hn.grund.klinge_wand", x=_mm(lage[i][0]), y=_mm(lage[i][1]), mm=_mm(-luft[i]),
           laenge=_mm(w.laenge))
    )  # fmt: skip


# Die Spurlagen je Nut und Klinge (_spurlagen) – auch die aus den Nebenrechnern (geplant_merken):
# „Anlegen“ rechnete sonst im Fenster noch einmal, was die Vorschau gerade geplant hatte (am Deckel
# 3,1 s Neuberechnung der Operation, gemessen 2026-11-15).
_SPURLAGEN = OrderedDict()
SPURLAGEN_GEMERKT = 16


def _spurlagen_schluessel(nut, w):
    """Wovon die Spurlagen abhängen: die Nut und die Klinge, nicht Höhen, Vorschub, Umläufe."""
    return (
        nut, float(w.breite), float(w.laenge), max(float(w.schritt), 0.05), float(w.freiwinkel),
        float(w.rund),
    )  # fmt: skip


def _spurlagen(nut, w):
    """(Stellen ab dem Anfang, m, gerade, Spuren, [Spur je Spur]) für planen() – gemerkt."""
    schluessel = _spurlagen_schluessel(nut, w)
    gemerkt = _SPURLAGEN.get(schluessel)
    if gemerkt is not None:
        _SPURLAGEN.move_to_end(schluessel)
        return gemerkt
    if nut.strahlen:
        ergebnis = _spurlagen_wechselnd(nut, w)
        _SPURLAGEN[schluessel] = ergebnis
        while len(_SPURLAGEN) > SPURLAGEN_GEMERKT:
            _SPURLAGEN.popitem(last=False)
        return ergebnis
    stellen = _stellen_je_stueck(nut, max(w.schritt, 0.05))
    if w.rund > 0:
        # Die Mittellinie läuft gegen den Uhrzeigersinn, die Außenwand liegt rechts. Ist die linke
        # Seite der Klinge die runde, fährt sie andersherum – dann zeigt die runde Seite nach außen
        # („da müssen wir dann zwar auf die drehrichtung achten“, Manuel, 2026-11-21).
        stellen = [(x, y, richtung + math.pi, nr) for x, y, richtung, nr in reversed(stellen)]
    c, m, gerade = _anfang(nut, stellen)
    stellen = stellen[c:] + stellen[:c]  # die Stelle, an der die Klinge ins Material kommt, zuerst
    spuren = _spuren(nut, w.breite)
    # Außen anfangen (Manuel, 2026-12-01: „Du fängst an der äußeren Seite an … dann die nächste
    # … so lange bis du an der engen Kante angekommen bist. Immer in die gleiche Richtung“): Gegen den
    # Uhrzeigersinn liegt die Außenwand rechts (−); fährt die Klinge andersherum, links.
    if w.rund > 0:
        spuren = list(reversed(spuren))
    kruemmung = _kruemmung(stellen, w.laenge) if len(spuren) > 1 else None
    reihen = [_spur_planen(nut, w, stellen, d, kruemmung, len(spuren) > 1) for d in spuren]
    ergebnis = (stellen, m, gerade, spuren, reihen)
    _SPURLAGEN[schluessel] = ergebnis
    while len(_SPURLAGEN) > SPURLAGEN_GEMERKT:
        _SPURLAGEN.popitem(last=False)
    return ergebnis


# --- Wechselnde Breite --------------------------------------------------------------------------------
# Manuel, 2026-12-01, an einer Nut 18 breit mit Innenradius 8 und Außenradius 2 (in den Ecken 27,9):
# „Dann muss man halt die Schnittbreite etwas variieren“. Jede Spur liegt auf den Strahlen quer zur
# Innenwand (Hobelnut.strahlen) im selben Anteil der freien Breite: die äußerste SPIEL vor der
# Außenwand, die innerste SPIEL vor der Innenwand, die übrigen gleich weit dazwischen – wo die Nut
# breiter wird, rücken sie auseinander. Die Spindel folgt der Spur selbst (die Klinge fährt immer
# längs ihrer Schneide), geprüft wird gegen die echten Wände (_klinge_luft_waende).
# Die Richtung kommt aus der Spur ohne Korrektur (glatt); muss die Klinge irgendwo von einer Wand
# weg, rückt sie auf ihrem Strahl und kehrt höchstens so schräg zurück – so weit schneidet sie dabei
# seitlich (mit 20° zackte die Spur, die Klinge stand auf der Geraden 20° schräg und stieß an).
SPUR_SCHRAEG_WECHSELND = math.radians(5.0)


def _richtung_der_spur(lage):
    """Die Spur mit der Richtung, in der sie selbst fährt (Mittel aus dem Weg davor und danach) –
    nie andersherum als zuvor (die Fahrtrichtung bleibt, auch wo die Spur still steht)."""
    n = len(lage)
    ergebnis = []
    for i in range(n):
        x0, y0, _r = lage[i - 1]
        x1, y1, _r = lage[(i + 1) % n]
        if math.hypot(x1 - x0, y1 - y0) < 1e-9:
            ergebnis.append(lage[i])
            continue
        r = math.atan2(y1 - y0, x1 - x0)
        if math.cos(r - lage[i][2]) < 0:
            r += math.pi
        ergebnis.append((lage[i][0], lage[i][1], r))
    return ergebnis


WAND_SCHRITT = (
    0.25  # mm – so dicht liegen die Punkte der Wände in den Prüfungen der wechselnden Breite
)
_WAENDE = OrderedDict()
shape_caches.register(_WAENDE)


def _waende_gleichmaessig(nut):
    """(Innenwand x, y, Außenwand x, y, je Strahl der Index an der Innen- und Außenwand) – beide
    Wände in gleichen Abständen (WAND_SCHRITT) gegen den Uhrzeigersinn, unabhängig davon, wie dicht
    die Strahlen liegen: Ein Fenster über eine feste Zahl von Strahlen war, wo sie dicht liegen
    (Ecken), kürzer als die Klinge."""
    import numpy as np

    eintrag = _WAENDE.get(id(nut.strahlen))
    if eintrag is not None and eintrag[0] is nut.strahlen:
        return eintrag[1]
    st = np.array(nut.strahlen)
    ix, iy, nx, ny, wb = st[:, 0], st[:, 1], st[:, 2], st[:, 3], st[:, 4]

    def gleich(x, y):
        s = np.concatenate(
            [[0.0], np.cumsum(np.hypot(np.diff(np.append(x, x[0])), np.diff(np.append(y, y[0]))))]
        )
        gesamt = s[-1]
        u = np.arange(0.0, gesamt, WAND_SCHRITT)
        gx = np.interp(u, s, np.append(x, x[0]))
        gy = np.interp(u, s, np.append(y, y[0]))
        return gx, gy, np.floor(s[:-1] / WAND_SCHRITT).astype(int) % len(u)

    innen = gleich(ix, iy)
    aussen = gleich(ix + nx * wb, iy + ny * wb)
    ergebnis = (innen[0], innen[1], aussen[0], aussen[1], innen[2], aussen[2])
    _WAENDE[id(nut.strahlen)] = (nut.strahlen, ergebnis)
    while len(_WAENDE) > FORMEN_GEMERKT:
        _WAENDE.popitem(last=False)
    return ergebnis


def _zur_wand(qx, qy, wx, wy, links, start, fenster):
    """Je Zeile von (qx, qy) die kleinste vorzeichenbehaftete Entfernung der Punkte zur Wand (wx, wy,
    gegen den Uhrzeigersinn, geschlossen) im Fenster ± `fenster` um `start`: + auf der Seite der
    Nut (`links`: sie liegt links der Wand)."""
    import numpy as np

    anzahl = len(wx)
    j = (start[:, None] + np.arange(-fenster, fenster + 1)[None]) % anzahl
    j1 = (j + 1) % anzahl
    ax, ay = wx[j][:, None, :], wy[j][:, None, :]
    bx, by = wx[j1][:, None, :] - ax, wy[j1][:, None, :] - ay
    qx3, qy3 = qx[:, :, None], qy[:, :, None]
    laenge2 = np.maximum(bx * bx + by * by, 1e-18)
    t = np.clip(((qx3 - ax) * bx + (qy3 - ay) * by) / laenge2, 0.0, 1.0)
    dx, dy = qx3 - (ax + t * bx), qy3 - (ay + t * by)
    d = np.hypot(dx, dy)
    wo = d.argmin(axis=2)
    d_min = np.take_along_axis(d, wo[:, :, None], 2)[:, :, 0]
    kx = np.take_along_axis(bx, wo[:, :, None], 2)[:, :, 0]
    ky = np.take_along_axis(by, wo[:, :, None], 2)[:, :, 0]
    ex = np.take_along_axis(dx, wo[:, :, None], 2)[:, :, 0]
    ey = np.take_along_axis(dy, wo[:, :, None], 2)[:, :, 0]
    seite = np.sign(kx * ey - ky * ex)  # + links der Wand
    if not links:
        seite = -seite
    return (d_min * np.where(seite == 0, 1.0, seite)).min(axis=1)


def _klinge_luft_waende(nut, lage, idx, breite, laenge, freiwinkel=0.0, rund=0.0):
    """Wie _klinge_luft, aber gegen die echten Wände einer Nut mit wechselnder Breite (_waende_gleichmaessig) – je
    Stelle der Spur `lage` (Strahl `idx`) die kleinste Luft der Klinge, weniger SPIEL, in jeder
    Stellung, die eine Steuerung fährt (± WINKEL_FEHLER, unterwegs), und welche Wand am engsten ist
    (+1 die Innenwand, −1 die Außenwand)."""
    import numpy as np

    inx, iny, aux, auy, in_start, au_start = _waende_gleichmaessig(nut)
    n = len(lage)
    px = np.array([p[0] for p in lage])
    py = np.array([p[1] for p in lage])
    pr = np.unwrap(np.array([p[2] for p in lage]))
    idx = np.asarray(idx, dtype=int)
    vor = np.roll(np.arange(n), 1)
    dr = (pr - pr[vor] + math.pi) % (2 * math.pi) - math.pi
    mitte_r = pr[vor] + dr / 2.0
    e = WINKEL_FEHLER
    teile = (
        (px, py, pr + e), (px, py, pr - e),
        (px[vor], py[vor], mitte_r + e), (px[vor], py[vor], mitte_r - e),
        ((px + px[vor]) / 2, (py + py[vor]) / 2, mitte_r + e),
        ((px + px[vor]) / 2, (py + py[vor]) / 2, mitte_r - e),
        (px, py, mitte_r + e), (px, py, mitte_r - e),
    )  # fmt: skip
    sx = np.concatenate([t[0] for t in teile])
    sy = np.concatenate([t[1] for t in teile])
    sr = np.concatenate([t[2] for t in teile])
    stelle = np.tile(np.arange(n), len(teile))
    lg = max(laenge, 0.0)
    lokal = klingen_umriss(breite, lg, freiwinkel, rund=rund)
    lu = np.array([u for u, _v in lokal])
    lv = np.array([v for _u, v in lokal])
    # Die Klinge reicht lg + b/2 vom Punkt weg; der Strahl kann an der Außenwand seitlich versetzt
    # treffen – das Fenster in mm, nicht in Strahlen.
    fenster = int(math.ceil((lg + breite + 2.0) / WAND_SCHRITT))
    luft = np.empty(len(sx))
    wand = np.empty(len(sx))
    for k in range(0, len(sx), 256):
        sl = slice(k, k + 256)
        c, s = np.cos(sr[sl])[:, None], np.sin(sr[sl])[:, None]
        qx = sx[sl][:, None] + c * lu[None] - s * lv[None]
        qy = sy[sl][:, None] + s * lu[None] + c * lv[None]
        j = idx[stelle[sl]]
        # Gegen den Uhrzeigersinn liegt die Nut rechts der Innenwand und links der Außenwand.
        innen = _zur_wand(qx, qy, inx, iny, False, in_start[j], fenster)
        aussen = _zur_wand(qx, qy, aux, auy, True, au_start[j], fenster)
        luft[sl] = np.minimum(innen, aussen) - SPIEL
        wand[sl] = np.where(innen <= aussen, 1.0, -1.0)
    je_stelle = np.full(n, np.inf)
    wand_je = np.zeros(n)
    for i in np.argsort(-luft):  # zuletzt die engste: sie bleibt stehen
        if luft[i] <= je_stelle[stelle[i]]:
            je_stelle[stelle[i]] = luft[i]
            wand_je[stelle[i]] = wand[i]
    return je_stelle, wand_je


def _aeusserste_lage(nut, abstand):
    """Je Strahl, wie weit hinaus (ab der Innenwand) die Mitte einer Spur darf, damit sie überall
    wenigstens `abstand` vor der Außenwand bleibt – in einer engen Außenecke weniger weit als bis
    `abstand` vor dem Treffpunkt des Strahls: Dort berühren die Enden der Klinge sonst beide Wände,
    bevor ihre Mitte in die Spitze kommt."""
    import numpy as np

    st = np.array(nut.strahlen)
    ix, iy, nx, ny, wb = st[:, 0], st[:, 1], st[:, 2], st[:, 3], st[:, 4]
    _inx, _iny, aux, auy, _in_start, au_start = _waende_gleichmaessig(nut)
    fenster = int(math.ceil((3.0 * abstand + 2.0) / WAND_SCHRITT))
    anzahl = len(ix)

    def frei(d):
        ergebnis = np.empty(anzahl)
        for k in range(0, anzahl, 512):
            sl = slice(k, k + 512)
            cx, cy = (ix[sl] + nx[sl] * d[sl])[:, None], (iy[sl] + ny[sl] * d[sl])[:, None]
            ergebnis[sl] = _zur_wand(cx, cy, aux, auy, True, au_start[sl], fenster)
        return ergebnis

    unten = np.zeros(anzahl)
    oben = np.maximum(wb - abstand, 0.0)
    gut = frei(oben) >= abstand - 1e-9
    for _ in range(30):  # halbieren: die weiteste Lage, die noch `abstand` Luft hat
        mitte = (unten + oben) / 2.0
        ok = frei(mitte) >= abstand - 1e-9
        unten = np.where(ok, mitte, unten)
        oben = np.where(ok, oben, mitte)
    return np.where(gut, np.maximum(wb - abstand, 0.0), unten)


ECKE_UEBERSTAND = (
    0.5  # mm – so weit darf das hintere Ende der Klinge in einer gerundeten Ecke überstehen
)


def _eckradius(w):
    """Der Radius, mit dem die äußerste Spur eine enge Außenecke rundet: Auf einem Bogen steht das
    hintere Ende der Klinge (Länge L hinter der Schneide) um etwa L² ÷ 2(r + b/2) nach außen über –
    höchstens ECKE_UEBERSTAND; den Rest gleicht die Prüfung aus (_spurlagen_wechselnd)."""
    return max(w.laenge**2 / (2.0 * ECKE_UEBERSTAND) - w.breite / 2.0, 0.5)


def _gerundet(nut, aussen_d, radius):
    """Die äußerste Lage je Strahl (aussen_d), ihr Zug in engen Ecken mit `radius` gerundet – ein
    Kreis mit dem Radius rollt in der Ecke: je Strahl erst, wo sein Mittelpunkt wenigstens `radius`
    vom Zug weg liegt, dann je Strahl, wie weit hinaus ihn diese Kreise reichen lassen. Ohne Rundung
    knickte die Spur in der Ecke von Manuels Nut (außen R 2) um 90°, die Klinge schwenkte mit ihrem
    hinteren Ende in die Wand, und der Rückzug zog sich 45 mm die Wände entlang."""
    import numpy as np

    st = np.array(nut.strahlen)
    ix, iy, nx, ny = st[:, 0], st[:, 1], st[:, 2], st[:, 3]
    anzahl = len(ix)
    zx, zy = ix + nx * aussen_d, iy + ny * aussen_d  # der Zug der äußersten Lage
    # Der Zug in gleichen Abständen, je Strahl sein Index (wie _waende_gleichmaessig).
    s = np.concatenate(
        [[0.0], np.cumsum(np.hypot(np.diff(np.append(zx, zx[0])), np.diff(np.append(zy, zy[0]))))]
    )
    u = np.arange(0.0, s[-1], WAND_SCHRITT)
    gx, gy = np.interp(u, s, np.append(zx, zx[0])), np.interp(u, s, np.append(zy, zy[0]))
    start = np.floor(s[:-1] / WAND_SCHRITT).astype(int) % len(u)
    fenster = int(math.ceil((3.0 * radius + 2.0) / WAND_SCHRITT))

    def abstand_zum_zug(d):
        ergebnis = np.empty(anzahl)
        for k in range(0, anzahl, 512):
            sl = slice(k, k + 512)
            cx, cy = (ix[sl] + nx[sl] * d[sl])[:, None], (iy[sl] + ny[sl] * d[sl])[:, None]
            ergebnis[sl] = _zur_wand(cx, cy, gx, gy, True, start[sl], fenster)
        return ergebnis

    # 1. Je Strahl der Mittelpunkt, der gerade `radius` vom Zug weg liegt (halbieren).
    unten, oben = np.zeros(anzahl), np.asarray(aussen_d, dtype=float).copy()
    for _ in range(30):
        mitte = (unten + oben) / 2.0
        ok = abstand_zum_zug(mitte) >= radius - 1e-9
        unten = np.where(ok, mitte, unten)
        oben = np.where(ok, oben, mitte)
    cx, cy = ix + nx * unten, iy + ny * unten
    passt = abstand_zum_zug(unten) >= radius - 1e-6  # wo gar kein Kreis passt: nichts runden
    # 2. Je Strahl, wie weit ihn die Kreise um die Mittelpunkte in der Nähe hinaus reichen lassen.
    ergebnis = np.asarray(aussen_d, dtype=float).copy()
    nah = int(math.ceil(4 * anzahl * radius / max(s[-1], 1e-9))) + 8  # Strahlen über ± 4 Radien
    versatz = np.arange(-nah, nah + 1)
    for k in range(0, anzahl, 256):
        sl = np.arange(k, min(k + 256, anzahl))
        j = (sl[:, None] + versatz[None]) % anzahl
        wx, wy = cx[j] - ix[sl, None], cy[j] - iy[sl, None]  # Mittelpunkt relativ zum Strahl
        laengs = wx * nx[sl, None] + wy * ny[sl, None]
        quer2 = wx * wx + wy * wy - laengs * laengs
        rest = radius * radius - quer2
        weit = np.where((rest >= 0) & passt[j], laengs + np.sqrt(np.maximum(rest, 0.0)), -np.inf)
        bis = weit.max(axis=1)
        ergebnis[sl] = np.where(np.isfinite(bis), np.minimum(ergebnis[sl], bis), ergebnis[sl])
    return ergebnis


def _strahl_schnitt(ix, iy, nx, ny, ax, ay):
    """Je Strahl (ix, iy) + t·(nx, ny) das kleinste t > 0, an dem er den geschlossenen Zug (ax, ay)
    schneidet – inf ohne Schnitt."""
    import numpy as np

    bx, by = np.roll(ax, -1) - ax, np.roll(ay, -1) - ay
    ergebnis = np.full(len(ix), np.inf)
    for k in range(0, len(ix), 256):
        sl = slice(k, k + 256)
        # Strahl p + t·n gegen Strecke a + u·b: t = ((a−p)×b) / (n×b), u = ((a−p)×n) / (n×b).
        rx, ry = nx[sl, None], ny[sl, None]
        kreuz = rx * by[None] - ry * bx[None]
        dx, dy = ax[None] - ix[sl, None], ay[None] - iy[sl, None]
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (dx * by[None] - dy * bx[None]) / kreuz
            u = (dx * ry - dy * rx) / kreuz
        treffer = (np.abs(kreuz) > 1e-12) & (t > 1e-9) & (u >= -1e-9) & (u <= 1 + 1e-9)
        ergebnis[sl] = np.where(treffer, t, np.inf).min(axis=1)
    return ergebnis


def _spurlagen_wechselnd(nut, w):
    """_spurlagen für eine Nut mit wechselnder Breite (Hobelnut.strahlen): je Spur der Abstand von
    der Innenwand längs der Strahlen anteilig, so viele Spuren, wie die breiteste Stelle braucht.
    ValueError, wenn die Klinge an einer Stelle nicht in die Nut passt."""
    st = nut.strahlen
    anzahl = len(st)
    mx = [x + nx_ * b / 2.0 for x, _y, nx_, _ny, b in st]
    my = [y + ny_ * b / 2.0 for _x, y, _nx, ny_, b in st]
    stellen, idx = [], []
    for i in range(anzahl):
        richtung = math.atan2(my[(i + 1) % anzahl] - my[i - 1], mx[(i + 1) % anzahl] - mx[i - 1])
        stellen.append((mx[i], my[i], richtung, i))
        idx.append(i)
    if w.rund > 0:  # andersherum, damit die runde Seite nach außen zeigt (wie _spurlagen)
        stellen = [(x, y, richtung + math.pi, nr) for x, y, richtung, nr in reversed(stellen)]
        idx = list(reversed(idx))
    c, m, gerade = _anfang(nut, stellen)
    stellen = stellen[c:] + stellen[:c]
    idx = idx[c:] + idx[:c]
    # Die innerste Spur SPIEL vor der Innenwand, die äußerste so weit hinaus, wie die Klinge passt
    # (_aeusserste_lage); die übrigen anteilig dazwischen.
    innen = SPIEL + w.breite / 2.0
    aussen_d = _gerundet(nut, _aeusserste_lage(nut, SPIEL + w.breite / 2.0), _eckradius(w))
    frei_je = [max(float(aussen_d[i]) - innen, 0.0) for i in range(anzahl)]
    frei_max = max(frei_je)
    abstand = w.breite * (1.0 - SPUR_UEBERLAPP)
    spuren = (
        1 if frei_max <= 2 * SPUR_REST + 1e-9 else int(math.ceil(frei_max / abstand - 1e-9)) + 1
    )
    reihen = []
    for k in range(spuren):
        anteil = 0.5 if spuren == 1 else 1.0 - k / (spuren - 1)  # außen zuerst (wie _spurlagen)
        basis = []
        for i in idx:
            if frei_je[i] <= 0:  # die Klinge füllt die Nut hier: in der Mitte
                basis.append(st[i][4] / 2.0)
            else:
                basis.append(innen + anteil * frei_je[i])
        reihe = list(basis)
        # Die Richtung der Spur ohne Korrektur: Sie folgt der Aufweitung in den Ecken, bleibt glatt.
        richtung = [
            r
            for _x, _y, r in _richtung_der_spur(
                [
                    (st[i][0] + st[i][2] * d, st[i][1] + st[i][3] * d, s[2])
                    for i, d, s in zip(idx, basis, stellen, strict=True)
                ]
            )
        ]
        for _versuch in range(24):
            lage = [
                (st[i][0] + st[i][2] * d, st[i][1] + st[i][3] * d, r)
                for i, d, r in zip(idx, reihe, richtung, strict=True)
            ]
            luft, wand = _klinge_luft_waende(
                nut, lage, idx, w.breite, w.laenge, w.freiwinkel, w.rund
            )
            zu_nah = [i for i in range(anzahl) if luft[i] < -1e-4]
            if not zu_nah:
                break
            for i in zu_nah:  # auf dem Strahl weg von der Wand, an der es eng ist
                schub = (-luft[i] + 0.002) * wand[i]
                for j in (i, (i - 1) % anzahl):
                    reihe[j] += schub
            reihe = _weich(stellen, reihe, basis, SPUR_SCHRAEG_WECHSELND)
        else:
            i = min(range(anzahl), key=lambda j: luft[j])
            raise ValueError(
                tr("hn.grund.klinge_wand", x=_mm(lage[i][0]), y=_mm(lage[i][1]),
                   mm=_mm(-luft[i]), laenge=_mm(w.laenge))
            )  # fmt: skip
        reihen.append(lage)
    return stellen, m, gerade, list(range(spuren)), reihen


def geplant():
    """Die gemerkten Spurlagen [(Schlüssel, Spurlagen)] – ein Nebenrechner gibt sie mit der
    Vorschau zurück, das Fenster nimmt sie auf (geplant_merken)."""
    return list(_SPURLAGEN.items())


def geplant_merken(eintraege):
    """Merkt Spurlagen aus geplant() (eines Nebenrechners) – planen() trifft sie dann."""
    for schluessel, wert in eintraege or ():
        _SPURLAGEN[schluessel] = wert
        _SPURLAGEN.move_to_end(schluessel)
    while len(_SPURLAGEN) > SPURLAGEN_GEMERKT:
        _SPURLAGEN.popitem(last=False)


def gemerkt_fuer(nut, werte):
    """Die gemerkten Spurlagen [(Schlüssel, Spurlagen)] der Nut mit der Klinge von `werte` – leer,
    wenn sie noch nicht geplant ist (für planen_stueck in einem anderen Nebenrechner)."""
    schluessel = _spurlagen_schluessel(nut, werte)
    gemerkt = _SPURLAGEN.get(schluessel)
    return [] if gemerkt is None else [(schluessel, gemerkt)]


def _ausduennen(reihe, fest=()):
    """Die Stellen 1 … n einer Spur `reihe` [(x, y, Richtung rad)] (geschlossen, n = Stelle 0
    wieder), die ein Umlauf braucht: Auf einer Geraden mit gleichem Spindelwinkel genügt ihr Ende
    (Manuel, 01.12.: mit der Klinge b 4 wurden es 693 Umläufe zu je ~2000 Sätzen, jeder mit
    eigener Spindelorientierung – Anlegen und Programm schreiben dauerten Minuten). Weggelassen
    wird eine Stelle nur, wenn sie höchstens DUENN_XY neben der Strecke zwischen den behaltenen
    liegt, ihr Winkel höchstens DUENN_WINKEL von dem gleichmäßig dazwischen und die Klinge zwischen
    den behaltenen höchstens DUENN_SPRUNG dreht (Bögen bleiben so fein, wie die Luft zur Wand
    gerechnet ist); z fällt längs des Weges gleichmäßig (planen) und bleibt so auch auf der
    Strecke. `fest`: Stellen, die bleiben."""
    import numpy as np

    n = len(reihe)
    if n < 3:
        return list(range(1, n + 1))
    idx = np.arange(n + 1) % n
    xs = np.array([reihe[i][0] for i in idx])
    ys = np.array([reihe[i][1] for i in idx])
    ws = np.degrees(np.unwrap(np.array([reihe[i][2] for i in idx])))
    fest = set(fest) | {n}
    behalten = []

    def geht(a, c):
        if c - a < 2:
            return True
        dx, dy = xs[c] - xs[a], ys[c] - ys[a]
        lang = math.hypot(dx, dy)
        if lang < 1e-9:
            return False
        mx, my = xs[a + 1 : c] - xs[a], ys[a + 1 : c] - ys[a]
        if np.max(np.abs(mx * dy - my * dx)) / lang > DUENN_XY:
            return False
        t = (mx * dx + my * dy) / (lang * lang)
        if np.any(t < -1e-9) or np.any(t > 1 + 1e-9):  # nicht zurück
            return False
        if abs(ws[c] - ws[a]) > DUENN_SPRUNG + 1e-9:
            return False
        soll = ws[a] + (ws[c] - ws[a]) * t
        return bool(np.max(np.abs(ws[a + 1 : c] - soll)) <= DUENN_WINKEL)

    a = 0
    while a < n:
        # So weit wie möglich: verdoppeln, dann halbieren – höchstens bis zur nächsten festen.
        grenze = min([f for f in fest if f > a] or [n])
        c, schritt = a + 1, 1
        while c < grenze and geht(a, min(c + schritt, grenze)):
            c = min(c + schritt, grenze)
            schritt *= 2
        schritt //= 2
        while schritt >= 1:
            if c + schritt <= grenze and geht(a, c + schritt):
                c += schritt
            schritt //= 2
        behalten.append(c)
        a = c
    return behalten


def planen_stueck(nut, werte, gemerkt=None):
    """Eine Nut für hobeln.vorschau in einem Nebenrechner: (Punkte, Umläufe, Spuren, Zeit, None,
    Spurlagen, [s je Satz]) oder (None, …, Satz, …), wenn sie nicht geht. `gemerkt`: ihre
    Spurlagen, wenn der Aufrufer sie schon hat (gemerkt_fuer) – dann rechnet sie nur die Punkte.
    Die Zeit wie in planen(); die Sätze einzeln (bahn.satzzeiten), damit die Zeit aller Nuten
    hintereinander nicht noch einmal über alle Punkte läuft."""
    geplant_merken(gemerkt)
    try:
        b = planen(nut, werte, mit_zeit=False)
    except ValueError as fehler:
        return None, 0, 0, 0.0, str(fehler), [], []
    saetze = bn.satzzeiten(b.punkte, werte.vorschub, werte.eintauchen or None)
    zeit = sum(saetze) / 60.0  # wie bahn.zeit in planen()
    return b.punkte, b.umlaeufe, b.spuren, zeit, None, gemerkt_fuer(nut, werte), saetze


def planen(nut, werte, mit_zeit=True):
    """Die Hobelbahn (Hobelbahn) für die Nut `nut` (Hobelnut) mit den Werten `werte`
    (Hobelwerte). ValueError mit einem Satz, wenn es nicht geht. Ohne `mit_zeit` ist die Zeit nan
    (die Operation braucht nur die Punkte; über alle 167 000 Sätze am Deckel 0,6 s).

    Der Ablauf: Über dem Anfang (_anfang: auf dem längsten geraden Stück, sonst an der flachsten
    Stelle) dreht die Spindel in Richtung, im Eilgang hinab bis über die Nut, im Eintauchvorschub
    senkrecht nur bis UEBER_MATERIAL über das Material (Grund + Rest), dann in Fahrtrichtung flach
    bis auf das Material und von dort mit stetigem Gefälle durch die Nut – je Umlauf um die
    Zustellung (Zustellung ÷ Länge des Umlaufs je mm), bis auf das Aufmaß; dort ein ebener Umlauf
    und die Leerumläufe. Das Material: `rest` über dem Grund – aus dem Vollen die Oberkante des
    Teils oder Rohteils über der Nut, vorgefräst der Rest.

    Ist die Klinge schmaler als die Nut, fährt sie mehrere Spuren, jede eine eigene schmale Nut von
    oben bis unten (Manuel, 2026-11-14: „das man die schmale Nut fährt auf der einen Seite und dann
    wieder oben anfängt und dann an der anderen Seite entlang die selbe Nut fährt“): Spur 1 an der
    einen Wand ganz hinab, dann hinauf auf UEBER_MATERIAL über alles, zurück an den Anfang der
    Geraden und die nächste Spur wie beim ersten Mal (ohne Gerade über dem Teil, weil die Spindel
    dreht); sie überlappen um SPUR_UEBERLAPP der Klingenbreite."""
    w = werte
    grund = klinge_pruefen(nut, w.breite, w.laenge, w.schritt, w.freiwinkel, w.rund)
    if grund:
        raise ValueError(grund)
    if w.zustellung <= 0 or w.vorschub <= 0:
        raise ValueError(tr("hn.fehler.werte"))
    z_ende = nut.z_boden + max(w.aufmass, 0.0)
    z_oben_material = nut.z_boden + max(w.rest, 0.0)  # aus dem Vollen auch über der Nut (Rohteil)
    if z_oben_material < z_ende:
        z_oben_material = z_ende
    stellen, m, gerade, spuren, reihen = _spurlagen(nut, w)
    return umlaeufe_fahren(
        [(reihe, m, gerade) for reihe in reihen], w, z_ende, z_oben_material, nut.z_oben, mit_zeit
    )


def umlaeufe_fahren(spuren, w, z_ende, z_oben_material, z_kante, mit_zeit=True):
    """Die Hobelbahn (Hobelbahn) aus den Spuren `spuren` [(Reihe, m, gerade)] – je Spur die
    geschlossene Folge [(x, y, Richtung rad)] mit Stelle 0 dort, wo die Klinge ins Material kommt,
    wie viele Stellen davor die Rampe in der Luft beginnt und ob das auf einer Geraden ist
    (_anfang). Die Spuren dürfen verschieden lang sein (hobeln_flaeche). `z_kante`: die Oberkante
    neben den Spuren (bei der Nut ihre Kante) – darüber geht es zwischen zwei Spuren zurück. Der
    Ablauf steht bei planen()."""
    reihen = [r for r, _m, _g in spuren]
    hoch = max(z_kante, z_oben_material + UEBER_MATERIAL) + w.sicherheit
    punkte, winkel_, spur_, stelle_ = [], [], [], []
    letzter_winkel = None

    def winkel_bei(richtung):
        """Der Spindelwinkel (Grad) zur Fahrtrichtung, fortlaufend – ohne Sprung um 360°."""
        nonlocal letzter_winkel
        wert = math.degrees(richtung) + w.versatz
        if letzter_winkel is not None:
            wert += 360.0 * round((letzter_winkel - wert) / 360.0)
        letzter_winkel = wert
        return wert

    def setze(punkt, winkel, spur=None, stelle=None):
        notiz = None if winkel is None else f"{SPINDEL} {winkel:.3f}"
        punkte.append(bn.Punkt(punkt[0], punkt[1], punkt[2], punkt[3], punkt[4], None, 1.0, notiz))
        winkel_.append(winkel)
        spur_.append(spur)
        stelle_.append(stelle)

    tiefe = z_oben_material - z_ende
    umlaeufe = max(1, int(math.ceil(tiefe / w.zustellung - 1e-9))) if tiefe > 1e-9 else 0
    gesamt = umlaeufe + 1 + max(int(w.leerumlaeufe), 0)
    wege = []  # je Spur: der Weg vom Anfang (Stelle 0) bis zur Stelle i, [n] = ein Umlauf
    for reihe in reihen:
        n = len(reihe)
        weg, summe = [0.0], 0.0
        for i in range(1, n + 1):
            summe += math.hypot(
                reihe[i % n][0] - reihe[i - 1][0], reihe[i % n][1] - reihe[i - 1][1]
            )
            weg.append(summe)
        wege.append(weg)

    def z_bei(j, u):
        """z der Spur j nach dem Weg u ab dem Anfang: das stetige Gefälle, nicht unter z_ende."""
        if tiefe <= 1e-9:
            return z_ende
        return max(z_ende, z_oben_material - w.zustellung * u / wege[j][-1])

    # Je Spur die Stellen, die ein Umlauf braucht (_ausduennen) – die Rampe in der Luft und der
    # Anfang bleiben ganz.
    duenn = [_ausduennen(r, range(len(r) - m, len(r) + 1)) for r, m, _g in spuren]
    lage = None  # wo die Klinge gerade ist (x, y, z) – None: oben
    for j, (reihe, m, gerade) in enumerate(spuren):
        n = len(reihe)
        for k in range(1, gesamt + 1):
            weg = wege[j]
            umlauf = weg[n]
            luft_weg = umlauf - weg[n - m]
            if k == 1:
                # Einfahren: senkrecht bis UEBER_MATERIAL über das Material am Anfang der Rampe,
                # dann in Fahrtrichtung flach bis auf das Material an Stelle 0.
                x0, y0, r0 = reihe[(n - m) % n]
                material = z_oben_material if k == 1 else z_bei(j, (k - 1) * umlauf - luft_weg)
                oben = material + UEBER_MATERIAL
                if lage is not None and gerade:
                    # Zurück an den Anfang der Geraden, die Spindel steht: aus dem Vollen knapp über
                    # dem Material im Vorschub. Vorgefräst läge das zwischen den Wänden, und die
                    # Klinge führe dort schräg quer von Spur zu Spur (mit ± 0,5° kratzte ihre
                    # hintere Ecke die Innenwand an) – dann im Eilgang über der Oberkante der Nut.
                    frei = z_kante <= z_oben_material + 1e-9
                    ueber_allem = max(z_oben_material, z_kante) + UEBER_MATERIAL
                    setze((True, lage[0], lage[1], ueber_allem, False), None)
                    setze((not frei, x0, y0, ueber_allem, False), winkel_bei(r0))
                    if oben < ueber_allem - 1e-9:
                        setze((False, x0, y0, oben, True), winkel_bei(r0))
                else:
                    if lage is not None:
                        setze((True, lage[0], lage[1], w.sicher, False), None)
                    a0 = winkel_bei(r0)
                    setze((True, x0, y0, w.sicher, False), a0)
                    setze((True, x0, y0, hoch, False), None)
                    setze((False, x0, y0, oben, True), a0)
                z_anfang = z_bei(j, (k - 1) * umlauf)
                for i in range(n - m + 1, n + 1):
                    x, y, richtung = reihe[i % n]
                    t = (weg[i] - weg[n - m]) / luft_weg if luft_weg > 1e-12 else 1.0
                    setze((False, x, y, oben + (z_anfang - oben) * t, False), winkel_bei(richtung))
            for i in duenn[j]:
                x, y, richtung = reihe[i % n]
                z = z_bei(j, (k - 1) * umlauf + weg[i])
                setze((False, x, y, z, False), winkel_bei(richtung), j, i % n)
            lage = (reihe[0][0], reihe[0][1], z_bei(j, k * umlauf))
    setze((True, lage[0], lage[1], w.sicher, False), None)  # senkrecht hinaus
    laenge = bn.laenge(punkte)
    zeit = bn.zeit(punkte, w.vorschub, w.eintauchen or None) if mit_zeit else math.nan
    return Hobelbahn(punkte, winkel_, len(spuren), gesamt, laenge, zeit, spur_, stelle_,
                     all(g for _r, _m, g in spuren))  # fmt: skip
