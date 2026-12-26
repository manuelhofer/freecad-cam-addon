# SPDX-License-Identifier: LGPL-2.1-or-later
"""2,5D, die Bahn „Nut“ (W-006 4.1 Punkt 6): Langlöcher – zwei gerade, parallele Wände, an den
Enden Halbkreise – mit einem Schaftfräser, der nicht breiter ist als sie; mit Rampe oder in
Bögen statt Vollschnitt.

- **Erkennung** (nuten()): Eine Wand der Nut bringt die ganze Runde mit, ihr Grund die Wände an
  seinem Rand (_waende_der_nut). Die Unterkanten werden eine Kontur (kontur_bahn.konturen);
  geschlossen, die freie Seite innen, zwei Halbkreise mit gleichem Radius und dazwischen zwei
  Geraden: eine Nut mit den Mittelpunkten A und B der Halbkreise und der halben Breite r. Ohne
  Material unter dem Grund geht sie durch.
- **In Bögen** (die Regel; Spezifikation Strategien 12.2, P-2026-10-02-53): je Lage (ap) eine
  Helix an einem Ende hinab, unten einmal rundum – der Kreis um das Ende ist dann frei –, dann
  Bögen wie in der offenen Nut (unten) bis in den Halbkreis am anderen Ende: je Bogen ein
  Halbkreis mit dem Radius r − R − Aufmaß im Gleichlauf von der einen Wand nach vorn durchs
  Material zur anderen (M3: gegen den Uhrzeigersinn), quer zurück über die freie Seite im
  Schnellvorschub, an der Wand vor in den nächsten – mit dem Schritt nach der Last
  (_bogenschritt, unten). Bis P-2026-10-02-52 volle Kreise (Trochoide), die hinten durch schon
  freie Luft liefen: je Schritt gut ein Zehntel länger. Die nächste Lage zurück.
- **Vollnut** (ist die Nut kaum breiter als der Fräser – die Bögen hätten einen Radius unter
  VOLLNUT_ANTEIL · R): je Lage (höchstens ap und VOLLNUT_AP · D) am Ende mit der Helix um r − R
  − Aufmaß hinab, unten einmal rundum, dann in voller Breite geradeaus ans andere Ende; die
  nächste Lage dort mit der Helix (Manuel, 2026-10-16, am C-Ring: „warum ? fahr doch einfach nen
  kreis“; 2026-10-12: Zickzack nur in der geschlossenen Nut, „wobei selbst da würde ich wenns
  irgendwie geht auf eine helix setzten“). Nur wo dafür kein Platz ist (r − R − Aufmaß unter
  VOLLNUT_HELIX · R), in einer Zickzack-Rampe längs der Mittellinie hinab, unten einmal eben
  hinüber – je Fahrt höchstens so viel tiefer, dass der Fräser nie mehr als ap und nie mehr als
  VOLLNUT_AP · D in voller Breite schneidet (die Rampe hin und zurück schneidet zweimal die
  Stufe). Der Vorschub so, dass der Span so dick bleibt wie beim Einsatz mit ae (dünner Span
  bei kleinem ae – in voller Breite nicht).
- **Schlichten**: zuletzt die Wand bei r − R einmal rundum im Gleichlauf, mit Halbkreisen aus
  der Mitte eines Endes hinein und wieder heraus – in Zügen von höchstens der Schneidenlänge.
  Die Vollnut fährt diese Runde immer (sonst bliebe die Nut zu schmal).
- Durchgehende Nuten um `tiefer` unter den Grund; mehrere in der Reihenfolge des kürzesten
  Wegs; die Zeit mit bahn.zeit.
- **Ringnut rundum** (Nut.ring; Manuels Messspitzenhalter, 2026-10-18: zwischen dem Bund Ø 15
  und einer Fase außen ein Ringgrund 0,8 tief – das Planfräsen fuhr dort Zeilen, „totaler
  scheissdreck … einfahren wie in eine nut und mit wellen rauskauen und dann noch die ränder
  schlichten“): der Grund ein Kreisring, innen steigt das Teil an (der Bund), außen auch (eine
  Wand oder eine Fase, die nach oben weiter wird); Löcher im Grund gehen hinab. Gerechnet
  gestreckt wie die Bogennut, aber ohne Enden (_ring_gestreckt): je Lage an derselben Stelle
  (+X, an der Drehmaschine Y 0) die Helix hinab, dann die Bögen einmal herum bis an den Kreis
  der Helix; die Vollnut in einer Wendel längs der Mittellinie hinab, unten eine Runde eben.
  Geschlichtet werden beide Wände je einmal rundum im Gleichlauf: die äußere gegen den
  Uhrzeigersinn, die innere (der Bund) mit ihm.
- **Offene Nuten** (P-2026-10-01-47): zum Rand hin offen – an einem Ende (ein Halbkreis und
  zwei Geraden, die am Rand enden) oder an beiden (zwei parallele Wände, die freien Seiten
  zueinander, der Grund dazwischen). Hinter einem offenen Ende ist Luft (geprüft): Dort fährt
  der Fräser im Eilgang hinab und von außen hinein – keine Helix. Die Bögen (unten) beginnen
  draußen und laufen bis ans andere Ende; dort hinaus ins Freie oder, am Halbkreis, hinauf und
  die nächste Lage wieder von außen. Die Vollnut in Lagen von außen geradeaus. Das Schlichten der Wände im Gleichlauf: an der einen Wand hinein, außen
  (oder um den Halbkreis) hinüber, an der anderen heraus.
- **Bögen statt Kreisen** in offenen Nuten (P-2026-10-02-22, Manuels Halbkreis): Je Schritt nur
  der Halbkreis, der schneidet – im Gleichlauf von der einen Wand nach vorn durchs Material zur
  anderen, so dass in der Mitte eine Delle entsteht –, dann quer über die freie Seite zurück
  im Schnellvorschub (RUECKWEG × Vorschub, G1: im Eilgang fährt nicht jede Steuerung gerade)
  und an der Wand vor in den nächsten Bogen. Der Eingriff wächst auf jedem Bogen von 0 an der
  Wand bis in die Mitte und fällt wieder. ae ist die Last (Spezifikation Strategien 12.1 (a),
  P-2026-10-02-56; _bogenschritt): Je Bogen nimmt der Fräser im Mittel so viel Material je mm
  Weg wie auf gerader Bahn mit ae, in der Mitte kurz bis 1,7 ae, über 1,25 ae nie länger als
  eine Fräserbreite Weg, und er umschlingt das Material nie mehr als zur Hälfte – mit dem Ø 12
  und ae 1,5 in der Nut 20 rückt er um 0,97 mm vor (bis P-2026-10-02-55 der schonende Schritt,
  0,65: in der Mitte nicht mehr Umschlingung als an einer geraden Wand mit ae). Am Anfang
  morphen die Bögen vom geraden Rand zum Halbkreis: Die Enden bleiben an der Wand stehen, die
  Mitte rückt je Bogen um den Schritt vor – keiner schneidet in der Luft. Jede Lage beginnt
  draußen am offenen Ende (keine Helix): So hat eine offene Nut keine Grenze in der Breite – in
  ihrer Mitte bleibt kein Kern.

Gerechnet in x, y, z des Jobs (bahn.Punkt). Läuft ohne Oberfläche.
"""

import math
from dataclasses import dataclass, replace

from . import bahn as bn
from . import einheiten, shape_caches
from . import formteile as ft
from . import kontur_bahn as kb
from . import vierachs_bahn as vb
from .sprache import tr

GLEICH = 1e-6
TIEFER = 0.5  # mm – so weit unter den Grund einer durchgehenden Nut
VOLLNUT_ANTEIL = 0.25  # × R: kleiner der Radius der Bögen, dann die Vollnut mit Rampe
KERN_ANTEIL = 0.9  # × R: größer der Radius der Helix, dann bliebe in ihrer Mitte ein Kern
VOLLNUT_AP = 0.5  # × D: so tief schneidet der Fräser in voller Breite höchstens
VOLLNUT_HELIX = 0.1  # × R: so viel Platz (r − R − Aufmaß) braucht die Helix der Vollnut mindestens
MIN_SCHRITT = 0.05  # mm – kürzer rücken die Bögen nicht vor
MIN_STEIGUNG = 0.05  # mm je Umlauf – flacher wird keine Helix
MIN_RAMPE = 0.01  # mm je Fahrt – flacher wird die Rampe der Vollnut nicht
DURCH_PRUEFEN = 0.05  # mm unter dem Grund wird nach Material gesehen
RUECKWEG = 3.0  # × Vorschub: so schnell quer zurück über die freie Seite (G1, nicht G0)
# × D: so lang am Stück rechnet _bogenschritt die Last über bahn.LAST_DAUERND · ae höchstens
# (erlaubt ist eine Fräserbreite) – der Fräser greift vor seiner Mitte ein, so verteilt sich die
# Last auf dem Bogen etwas breiter als gerechnet (der Prüfstand misst bis 6 % mehr).
UEBER_WEG = 0.8
MATERIAL_SPIEL = 0.01  # mm – so wenig über dem Grund gilt im Materialstand als nichts mehr
# Die Eintauchstelle (W-012 E1): So fein sucht der Vorschlag längs der Nut; liegt an einer Stelle
# so viel weniger Material im Kreis der Helix als an den Enden (eine Bohrung, eine Tasche kreuzt
# die Nut), taucht er dort ein.
EINTAUCH_RASTER = 1.0  # mm
EINTAUCH_WENIGER = 0.8  # × das Material an den Enden
# Vorbohren (Manuel, 2026-10-25: „immer wenn man eintauchen muss ists gut wenn vorgebohrt ist“):
# so viel schmaler als die Nut ohne Aufmaß darf das Loch an der Eintauchstelle sein – den Rest
# nimmt der Kreis unten um die Stelle.
VORBOHREN_SCHMALER = 1.0  # mm


@dataclass(frozen=True)
class Nut:
    """Ein Langloch im Teil."""

    waende: tuple  # die Namen der Wände („Face7“ …)
    a: tuple  # (x, y) – Mittelpunkt des einen Halbkreises
    b: tuple  # (x, y) – des anderen
    radius: float  # die halbe Breite
    z_oben: float  # Oberkante der Wände
    z_unten: float  # Grund
    durch: bool  # unter dem Grund ist kein Material
    offen_a: bool = False  # das Ende A liegt am Rand: dahinter ist Luft, kein Halbkreis
    offen_b: bool = False
    # Eine Bogennut (eine Ringnut, an beiden Enden offen): ihre Mittellinie ist ein Bogen um
    # (mx, my) mit dem Radius r_m, von Winkel w_a (bei A) nach w_b (bei B), rad; None: gerade.
    bogen: tuple = None
    # Eine Ringnut rundum (_ringnut): der Bogen geht einmal herum (w_b = w_a + 2π), A = B, sie hat
    # keine Enden.
    ring: bool = False
    # So weit ist hinter dem offenen Ende A (B) Luft, über die Breite der Nut (mm; inf: weit).
    frei_a: float = math.inf
    frei_b: float = math.inf

    @property
    def laenge(self):
        """Der Abstand von A nach B (mm), bei der Bogennut längs ihrer Mittellinie – an jedem
        geschlossenen Ende kommt r dazu."""
        if self.bogen is not None:
            return abs(self.bogen[4] - self.bogen[3]) * self.bogen[2]
        return math.hypot(self.b[0] - self.a[0], self.b[1] - self.a[1])

    @property
    def gesamtlaenge(self):
        """So lang ist die Nut über alles (mm): an geschlossenen Enden die Halbkreise dazu (die
        Ringnut hat keine)."""
        if self.ring:
            return self.laenge
        return self.laenge + self.radius * ((not self.offen_a) + (not self.offen_b))

    @property
    def offen(self):
        return self.offen_a or self.offen_b


@dataclass
class Nutwerte:
    """Was die Nut braucht; Längen in mm, z nach oben im Job."""

    fraeser_radius: float
    zustellung: float  # ap je Lage
    zeilenabstand: float  # ae: daraus der Schritt der Bögen (_bogenschritt)
    oben: float  # z, wo das Material beginnt (das Rohteil)
    sicher: float  # z für den Eilgang über allem
    aufmass: float = 0.0  # bleibt beim Schruppen an der Wand – fürs Schlichten
    # Danach die Wand einmal rundum auf Maß (im selben Durchgang). Aus: Das Aufmaß bleibt stehen –
    # für „Schlichten danach“ als eigene Operation, mit Messstopp (Manuel, 2026-10-17: „schruppen,
    # messen, schlichten … ist meist der Ablauf“); bis P-2026-10-17-41 fräste es dann gleich auf
    # Maß.
    schlichten: bool = False
    gleichlauf: bool = True
    tiefer: float = TIEFER  # nur bei durchgehenden Nuten
    schneidenlaenge: float = 0.0  # 0: unbekannt
    eintauchwinkel: float = vb.EINTAUCHWINKEL  # Grad – Rampe und Helix
    sicherheit: float = vb.SICHERHEIT
    vorschub: float = 0.0  # mm/min – für die Zeit; 0: 1000
    eintauchen: float = 0.0
    # Die gewählten Eintauchstellen (W-012 E1): je Nut (schluessel) der Anteil 0 … 1 von A nach
    # B; ohne Eintrag der Vorschlag.
    eintauchen_bei: dict = None
    # Wellen (Manuel, 2026-10-16: „D's in beide schnittrichtungen also in gleich und gegenlauf so
    # das man kaum schnellvorschub hat sondern meist schneidet“): Der nächste Bogen schneidet
    # zurück, im Gegenlauf, statt quer über die freie Seite zurückzufahren (_boegen).
    wellen: bool = False
    # Nur die Wände auf Maß – die Nut ist schon geräumt („Schlichten danach“ nach dem
    # Messstopp): an der Ringnut (die Kontur fährt nur senkrechte Wände, die Fase außen am
    # Messspitzenhalter ließe sie aus, _ring_gestreckt) und an jeder Nut, in die der Fräser des
    # Schlichtens nicht passt (am C-Ring Ø 12 in der 10 mm breiten Nut, W-029): offen von außen
    # hinein (_offen_schlichten), geschlossen auf der Mittellinie hinab und rundum (_schlichten).
    nur_schlichten: bool = False
    # Bleibt nach dem Schlichtgang an der Wand (mm, 0: auf Maß) – für zwei gleiche Schlichtschnitte
    # mit Messen dazwischen (gangfolge; Manuel, 2026-11-14: „erstes vorschlichten ... dann messsen
    # ... dann vertigschlichten“): der erste mit 0,15, der zweite auf Maß.
    schlichtrest: float = 0.0
    # Die Nut ist eben geräumt (die Leerfahrt hinter ihrer Quelle, nut.schlichtzug): Die
    # geschlossene Nut geht in der Mitte des Endes im Eilgang bis knapp über den ersten Zug hinab
    # – sonst im Vorschub von der Oberkante (8 mm durch die Luft an der Nut 16 × 8, Gegenprüfung
    # 2026-11-14).
    kern_frei: bool = False


@dataclass
class Nutbahn:
    """Ergebnis von planen()."""

    punkte: list  # [bahn.Punkt], der erste ist der Start (Eilgang, oben)
    nuten: int
    lagen: int  # Lagen in Bögen über alle Nuten (eine Vollnut zählt 1)
    boegen: int  # Bögen über alle Nuten und Lagen
    vollnut: int  # so viele Nuten in voller Breite mit Rampe
    z_min: float
    laenge: float  # mm im Vorschub
    zeit: float  # Minuten (bahn.zeit)
    # Mit Materialstand (W-012): was über den Gründen noch steht und was die Operationen davor
    # dort schon weggenommen haben (mm³), und welche das waren; ohne 0, 0, [].
    noch: float = 0.0
    weg: float = 0.0
    davor: list = None
    # Je geschlossene Nut: (schluessel, Anteil oder None – abwechselnd an den Enden,
    # vorgeschlagen?, A, B) – für die Zeile „Eintauchen bei“ im Assistenten.
    stellen: list = None
    # Je geschlossene gerade Nut, wo sie eintaucht: (x, y, z des Grunds, Ø des Lochs von, bis,
    # schon vorgebohrt?) – dort lässt sich vorbohren (nut.vorschau mit `vorbohren`).
    eintauchen: list = None


# --- Erkennung --------------------------------------------------------------------------------


def _ist_boden(flaeche):
    """Eine ebene Fläche, die nach oben schaut?"""
    bb = flaeche.BoundBox
    if bb.ZMax - bb.ZMin > kb.NAH:
        return False
    try:
        u0, u1, v0, v1 = flaeche.ParameterRange
        return flaeche.normalAt((u0 + u1) / 2, (v0 + v1) / 2).z > 1.0 - 1e-6
    except Exception:  # OCC: keine Parameter
        return False


def _waende_der_nut(form, nummer, index):
    """Die Nummern der Wände rundum, die mit der Wand oder dem Grund `nummer` zusammenhängen –
    über gemeinsame Kanten, alle mit derselben Unterkante."""
    import Part

    flaechen = form.Faces
    start = flaechen[nummer]
    offen = []
    if kb.ist_wand(start):
        z = start.BoundBox.ZMin
        offen.append(nummer)
    elif _ist_boden(start):
        z = start.BoundBox.ZMax
        for kante in start.Edges:
            for nachbar in form.ancestorsOfType(kante, Part.Face):
                i = index.get(nachbar.hashCode())
                if i is None or i in offen or not kb.ist_wand(flaechen[i]):
                    continue
                if abs(flaechen[i].BoundBox.ZMin - z) <= kb.NAH:
                    offen.append(i)
    else:
        return ()
    gesehen = set(offen)
    ergebnis = []
    while offen:
        i = offen.pop()
        ergebnis.append(i)
        for kante in flaechen[i].Edges:
            for nachbar in form.ancestorsOfType(kante, Part.Face):
                j = index.get(nachbar.hashCode())
                if j is None or j in gesehen or not kb.ist_wand(flaechen[j]):
                    continue
                if abs(flaechen[j].BoundBox.ZMin - z) <= kb.NAH:
                    gesehen.add(j)
                    offen.append(j)
    return tuple(sorted(ergebnis))


def _langloch(kontur):
    """(A, B, r): die Mittelpunkte der Halbkreise und ihr Radius, wenn die Unterkanten der Kontur
    zwei Halbkreise mit gleichem Radius und zwei Geraden dazwischen sind – sonst None. Halbkreise
    und Geraden dürfen in Stücken kommen."""
    import Part

    kreise = {}
    geraden = []
    for kante in kontur.draht.Edges:
        kurve = kante.Curve
        if isinstance(kurve, Part.Circle):
            mitte = (round(kurve.Center.x, 4), round(kurve.Center.y, 4))
            eintrag = kreise.setdefault(mitte, [float(kurve.Radius), 0.0])
            if abs(eintrag[0] - kurve.Radius) > 1e-4:
                return None
            eintrag[1] += abs(kante.LastParameter - kante.FirstParameter)
        elif isinstance(kurve, (Part.Line, Part.LineSegment)):
            p0, p1 = kante.Vertexes[0].Point, kante.Vertexes[-1].Point
            geraden.append(((p0.x, p0.y), (p1.x, p1.y)))
        else:
            return None
    if len(kreise) != 2 or not geraden:
        return None
    # A ist immer das Ende mit dem kleineren x (bei gleichem x dem kleineren y) – nicht das, dessen
    # Halbkreis im Draht zuerst kommt: Die Reihenfolge der Kanten wechselt mit dem FreeCAD-Build
    # (Wochen-Build vom 16.12.2026: A und B vertauscht, die Bahn lief vom anderen Ende her).
    (a, (r_a, w_a)), (b, (r_b, w_b)) = sorted(kreise.items())
    if abs(r_a - r_b) > 1e-4 or abs(w_a - math.pi) > 1e-3 or abs(w_b - math.pi) > 1e-3:
        return None
    laenge = math.hypot(b[0] - a[0], b[1] - a[1])
    if laenge < 1e-3:
        return None
    ux, uy = (b[0] - a[0]) / laenge, (b[1] - a[1]) / laenge
    seiten = {1: 0.0, -1: 0.0}  # die Länge der Geraden links und rechts der Mittellinie
    for p0, p1 in geraden:
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        if abs(dx * uy - dy * ux) > 1e-4 * max(math.hypot(dx, dy), 1.0):
            return None  # nicht parallel zur Mittellinie
        abstand = (p0[0] - a[0]) * -uy + (p0[1] - a[1]) * ux
        if abs(abs(abstand) - r_a) > 1e-3:
            return None
        seiten[1 if abstand > 0 else -1] += math.hypot(dx, dy)
    if any(abs(s - laenge) > 1e-3 for s in seiten.values()):
        return None
    return (float(a[0]), float(a[1])), (float(b[0]), float(b[1])), float(r_a)


def _durch(form, a, b, r, z_unten):
    """Ist unter dem Grund kein Material – knapp innerhalb der Wände an beiden Enden und in der
    Mitte geprüft (wie bei Bohrungen: unter einer Stufe liegt am Rand ihr Boden)?"""
    import FreeCAD

    laenge = math.hypot(b[0] - a[0], b[1] - a[1])
    ux, uy = (b[0] - a[0]) / laenge, (b[1] - a[1]) / laenge
    innen = max(r - min(0.02, 0.25 * r), 0.0)
    mitte = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    stellen = [
        (a[0] - ux * innen, a[1] - uy * innen),
        (b[0] + ux * innen, b[1] + uy * innen),
    ]
    for p in (a, mitte, b):
        stellen.append((p[0] - uy * innen, p[1] + ux * innen))
        stellen.append((p[0] + uy * innen, p[1] - ux * innen))
    z = z_unten - DURCH_PRUEFEN
    return not any(form.isInside(FreeCAD.Vector(x, y, z), 1e-6, True) for x, y in stellen)


OFFEN_PRUEFEN = 0.5  # mm hinter einem offenen Ende wird nach Luft gesehen
FREI_VOR = 1.0  # mm – so weit hinter einem offenen Ende bleibt der Rand des Fräsers
BOGEN_STUECK = 0.25  # mm – in so kurzen Stücken liegt die Bahn der Bogennut auf ihrem Bogen
RING_PRUEFEN = 0.3  # mm neben dem Rand des Ringgrunds wird nach dem Anstieg des Teils gesehen …
RING_HOEHE = 0.05  # … so hoch über ihm (eine Fase steigt dort erst wenig an)
RING_PROBEN = 12  # so oft rundum


def _waende_offen(form, nummer, index):
    """Die Nummern der Wände einer offenen Nut zur Wand oder zum Grund `nummer`: von einer Wand
    über ihren Grund (die ebene Fläche nach oben an ihrer Unterkante) zu allen Wänden an seinem
    Rand – die gegenüberliegende Wand hängt nicht an ihr."""
    import Part

    flaechen = form.Faces
    start = flaechen[nummer]
    if _ist_boden(start):
        return _waende_der_nut(form, nummer, index)
    if not kb.ist_wand(start):
        return ()
    z = start.BoundBox.ZMin
    for kante in start.Edges:
        bb = kante.BoundBox
        if abs(bb.ZMax - z) > kb.NAH or abs(bb.ZMin - z) > kb.NAH:
            continue  # keine Unterkante
        for nachbar in form.ancestorsOfType(kante, Part.Face):
            i = index.get(nachbar.hashCode())
            if i is None or i == nummer:
                continue
            if _ist_boden(flaechen[i]) and abs(flaechen[i].BoundBox.ZMax - z) <= kb.NAH:
                return _waende_der_nut(form, i, index)
    return ()


def _gerade(kontur):
    """((x0, y0), (ux, uy), s_von, s_bis) – wenn alle Unterkanten der Kontur auf einer Geraden
    liegen; sonst None."""
    import Part

    punkte = []
    for kante in kontur.draht.Edges:
        if not isinstance(kante.Curve, (Part.Line, Part.LineSegment)):
            return None
        punkte.extend((v.Point.x, v.Point.y) for v in kante.Vertexes)
    p0 = punkte[0]
    fern = max(punkte, key=lambda p: math.hypot(p[0] - p0[0], p[1] - p0[1]))
    laenge = math.hypot(fern[0] - p0[0], fern[1] - p0[1])
    if laenge < 1e-3:
        return None
    ux, uy = (fern[0] - p0[0]) / laenge, (fern[1] - p0[1]) / laenge
    for p in punkte:
        if abs((p[0] - p0[0]) * -uy + (p[1] - p0[1]) * ux) > 1e-4:
            return None
    s = [(p[0] - p0[0]) * ux + (p[1] - p0[1]) * uy for p in punkte]
    return p0, (ux, uy), min(s), max(s)


def _frei_hinter(form, ende, t, v, r, z_unten, z_oben):
    """Ist hinter dem Ende `ende` (in Richtung t, quer v) Luft – quer über die Breite und mehr,
    knapp über dem Grund und unter der Oberkante?"""
    import FreeCAD

    for z in (z_unten + 0.1, (z_unten + z_oben) / 2, z_oben - 0.1):
        for k in (-1.5, -1.0, 0.0, 1.0, 1.5):
            x = ende[0] + t[0] * OFFEN_PRUEFEN + v[0] * k * r
            y = ende[1] + t[1] * OFFEN_PRUEFEN + v[1] * k * r
            if form.isInside(FreeCAD.Vector(x, y, z), 1e-6, True):
                return False
    return True


def _frei_bis(form, ende, t, r, z_unten):
    """So weit (mm) ist hinter dem offenen Ende `ende` (in Richtung t) Luft – über die Breite
    der Nut (±r), vom Grund bis über das Teil, bis 2r + FREI_VOR + 1 weit (weiter fährt der
    Fräser dort nie); inf, wenn dort nichts steht."""
    import FreeCAD
    import Part

    V = FreeCAD.Vector
    weit = 2.0 * r + FREI_VOR + 1.0
    v = (-t[1], t[0])
    z0, z1 = z_unten + 0.05, form.BoundBox.ZMax + 1.0
    ecken = [
        V(ende[0] + t[0] * s + v[0] * q, ende[1] + t[1] * s + v[1] * q, z0)
        for s, q in ((0.0, -r), (weit, -r), (weit, r), (0.0, r), (0.0, -r))
    ]
    kasten = Part.Face(Part.makePolygon(ecken)).extrude(V(0, 0, z1 - z0))
    stueck = form.common(kasten)
    if stueck.Volume < 1e-6:
        return math.inf
    ebene = Part.Face(
        Part.makePolygon(
            [ecken[0], ecken[3], ecken[3] + V(0, 0, z1 - z0), ecken[0] + V(0, 0, z1 - z0), ecken[0]]
        )
    )
    return float(stueck.distToShape(ebene)[0])


def _offene_nut(form, konturen, durch_erlaubt=False):
    """Die offene Nut aus den Konturen ihrer Wände – None, wenn es keine ist: eine Kontur aus
    einem Halbkreis und zwei Geraden, die am Rand enden (an einem Ende offen), oder zwei
    gerade Wände, parallel, die freien Seiten zueinander (an beiden Enden offen). Ohne
    `durch_erlaubt` keine, unter deren Grund Luft ist (die findet _hals)."""
    import Part

    if not konturen or any(k.geschlossen for k in konturen):
        return None
    z_unten = float(konturen[0].z_unten)
    z_oben = max(float(k.z_oben) for k in konturen)
    waende = tuple(sorted({w for k in konturen for w in k.waende}, key=lambda n: int(n[4:])))
    if len(konturen) == 2:
        bogennut = _bogennut(form, konturen, waende, z_unten, z_oben)
        if bogennut is not None:
            return bogennut
        g1, g2 = _gerade(konturen[0]), _gerade(konturen[1])
        if g1 is None or g2 is None:
            return None
        (p1, u, *_), (p2, u2, *_) = g1, g2
        if abs(u[0] * u2[1] - u[1] * u2[0]) > 1e-4:
            return None  # nicht parallel
        v = (-u[1], u[0])
        abstand = (p2[0] - p1[0]) * v[0] + (p2[1] - p1[1]) * v[1]
        if abs(abstand) < 1e-3:
            return None
        # Die freien Seiten zeigen zueinander.
        for k, zu in ((konturen[0], abstand), (konturen[1], -abstand)):
            if (k.normale[0] * v[0] + k.normale[1] * v[1]) * zu <= 0:
                return None
        r = abs(abstand) / 2
        mitte = (p1[0] + v[0] * abstand / 2, p1[1] + v[1] * abstand / 2)
        s = []
        # Jede Gerade hat ihre eigene Richtung (vom ersten Punkt ihrer Kante weg) – die zweite
        # kann der ersten entgegenlaufen: Im Wochen-Build vom 16.12.2026 liefert eine umgekehrte
        # Kante ihre Ecken in Laufrichtung, die Wand Face3 der Platte 60 × 40 begann darum bei
        # x 60 statt 0, und die Nut reichte von 60 bis −60 statt von 0 bis 60. Darum die Strecke
        # jeder Geraden mit ihrem Vorzeichen auf die gemeinsame Richtung u legen.
        for p, u_g, s_von, s_bis in (g1, g2):
            versatz = (p[0] - p1[0]) * u[0] + (p[1] - p1[1]) * u[1]
            gleich = 1.0 if u_g[0] * u[0] + u_g[1] * u[1] >= 0 else -1.0
            s.extend((versatz + gleich * s_von, versatz + gleich * s_bis))
        # A am kleineren x (bei gleichem x am kleineren y) – in jedem Build dasselbe Ende.
        if u[0] < -1e-9 or (abs(u[0]) <= 1e-9 and u[1] < 0.0):
            u, v, s = (-u[0], -u[1]), (-v[0], -v[1]), [-wert for wert in s]
        a = (mitte[0] + u[0] * min(s), mitte[1] + u[1] * min(s))
        b = (mitte[0] + u[0] * max(s), mitte[1] + u[1] * max(s))
        if not (
            _frei_hinter(form, a, (-u[0], -u[1]), v, r, z_unten, z_oben)
            and _frei_hinter(form, b, u, v, r, z_unten, z_oben)
        ):
            return None
        durch = _durch(form, a, b, r, z_unten)
        if durch and not durch_erlaubt:
            return None
        frei_a = _frei_bis(form, a, (-u[0], -u[1]), r, z_unten)
        frei_b = _frei_bis(form, b, u, r, z_unten)
        return Nut(
            waende, a, b, r, z_oben, z_unten, durch, True, True, frei_a=frei_a, frei_b=frei_b
        )
    if len(konturen) != 1:
        return None
    kreise, geraden = [], []
    for kante in konturen[0].draht.Edges:
        kurve = kante.Curve
        if isinstance(kurve, Part.Circle):
            kreise.append(
                (
                    (kurve.Center.x, kurve.Center.y),
                    float(kurve.Radius),
                    abs(kante.LastParameter - kante.FirstParameter),
                )
            )
        elif isinstance(kurve, (Part.Line, Part.LineSegment)):
            geraden.append([(p.Point.x, p.Point.y) for p in kante.Vertexes])
        else:
            return None
    if not kreise or not geraden:
        return None
    mitte, r, _w = kreise[0]
    if any(
        math.hypot(m[0] - mitte[0], m[1] - mitte[1]) > 1e-4 or abs(rr - r) > 1e-4
        for m, rr, _w in kreise
    ):
        return None
    if abs(sum(w for _m, _r, w in kreise) - math.pi) > 1e-3:
        return None
    # Die Geraden laufen von den Enden des Halbkreises weg, zum offenen Ende.
    fern = max(
        (p for g in geraden for p in g),
        key=lambda p: math.hypot(p[0] - mitte[0], p[1] - mitte[1]),
    )
    laenge = math.hypot(fern[0] - mitte[0], fern[1] - mitte[1])
    if laenge < 1e-3:
        return None
    # Die Richtung: längs der Geraden (nicht zum fernsten Punkt – der liegt um r daneben).
    g = geraden[0]
    dx, dy = g[1][0] - g[0][0], g[1][1] - g[0][1]
    lg = math.hypot(dx, dy)
    if lg < 1e-6:
        return None
    u = (dx / lg, dy / lg)
    if (fern[0] - mitte[0]) * u[0] + (fern[1] - mitte[1]) * u[1] < 0:
        u = (-u[0], -u[1])
    v = (-u[1], u[0])
    s_max = 0.0
    for g in geraden:
        for p in g:
            quer = (p[0] - mitte[0]) * v[0] + (p[1] - mitte[1]) * v[1]
            if abs(abs(quer) - r) > 1e-3:
                return None
            s_max = max(s_max, (p[0] - mitte[0]) * u[0] + (p[1] - mitte[1]) * u[1])
    b = (mitte[0] + u[0] * s_max, mitte[1] + u[1] * s_max)
    if s_max < 1e-3 or not _frei_hinter(form, b, u, v, r, z_unten, z_oben):
        return None
    flaeche_innen = (mitte[0] + u[0] * s_max / 2, mitte[1] + u[1] * s_max / 2)
    if (
        konturen[0].normale[0] * (flaeche_innen[0] - konturen[0].stelle[0])
        + konturen[0].normale[1] * (flaeche_innen[1] - konturen[0].stelle[1])
        <= 0
    ):
        return None  # die freie Seite liegt außen: ein Zapfen, keine Nut
    durch = _durch(form, mitte, b, r, z_unten)
    if durch and not durch_erlaubt:
        return None
    return Nut(
        waende,
        (float(mitte[0]), float(mitte[1])),
        b,
        r,
        z_oben,
        z_unten,
        durch,
        False,
        True,
        frei_b=_frei_bis(form, b, u, r, z_unten),
    )


# So viele Flächen hat ein Teil höchstens, an dem _hals die gegenüberliegende Wand sucht (je Wand
# ohne Grund einmal über alle ebenen Wände) – ein Teil aus einem STL hat Tausende.
HALS_HOECHSTENS = 2000
HALS_PARALLEL = 1e-4  # so weit dürfen die Normalen zweier Wände des Halses voneinander abweichen


def _ebene_normale(flaeche):
    """(nx, ny) der ebenen senkrechten Fläche, vom Material weg – None, wenn sie nicht eben ist."""
    if flaeche.Surface.__class__.__name__ != "Plane":
        return None
    try:
        u0, u1, v0, v1 = flaeche.ParameterRange
        n = flaeche.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
    except Exception:  # noqa: BLE001 – OCC: entartete Fläche
        return None
    laenge = math.hypot(n.x, n.y)
    return (n.x / laenge, n.y / laenge) if laenge > 0.5 else None


def _hals(form, nummer, index):
    """Eine Nut ohne eigenen Grund – None, wenn die Wand `nummer` zu keiner gehört: unter ihrer
    Unterkante ist auf der freien Seite Luft (der Hals einer T-Nut geht unten in den breiteren
    Kopf über, ein Schlitz durch das Teil), und mit den Wänden an ihr (ein U, ein Ende rund) oder
    mit der gegenüberliegenden ebenen Wand gleicher Unterkante bildet sie eine offene Nut, die
    freien Seiten zueinander (_offene_nut). Ohne Grund fand die Erkennung sie nicht – sie hängt
    die Wände über ihren Grund zusammen –, und „Alles vorschlagen“ gab den Hals der T-Nut
    (12 breit, 14 tief, Ø 12) der Kontur: eine Rampe 14 mm hinab in voller Breite (Bahn-Durchsicht
    2026-11-28). Bohrungen und Taschen (geschlossene Konturen) und Außenwände (die freien Seiten
    zeigen voneinander weg) werden keine Nut."""
    import FreeCAD

    flaechen = form.Faces
    start = flaechen[nummer]
    if len(flaechen) > HALS_HOECHSTENS or not kb.ist_wand(start):
        return None
    eigene = _waende_der_nut(form, nummer, index)
    if not eigene:
        return None

    def konturen_von(nummern):
        try:
            return kb.konturen(form, [f"Face{i + 1}" for i in sorted(set(nummern))])
        except ValueError:
            return []

    erste = konturen_von(eigene)
    if len(erste) != 1 or erste[0].geschlossen:
        return None
    k = erste[0]
    # Unter der Unterkante, eine Spur zur freien Seite hin: Luft? Sonst hat sie einen Grund (oder
    # einen Absatz) – das sind die anderen Wege.
    frei = FreeCAD.Vector(
        k.stelle[0] + k.normale[0] * OFFEN_PRUEFEN,
        k.stelle[1] + k.normale[1] * OFFEN_PRUEFEN,
        float(k.z_unten) - DURCH_PRUEFEN,
    )
    if form.isInside(frei, 1e-6, True):
        return None
    nut = _offene_nut(form, erste, durch_erlaubt=True)
    if nut is not None:
        return nut  # ein U: an einem Ende rund
    n = _ebene_normale(start)
    if n is None:
        return None
    z = float(k.z_unten)
    gefunden = []
    for j, flaeche in enumerate(flaechen):
        if j in eigene or abs(flaeche.BoundBox.ZMin - z) > kb.NAH:
            continue
        m = _ebene_normale(flaeche)
        # Gegenüber: die Normale entgegen, die Wand vor der freien Seite.
        if m is None or abs(m[0] + n[0]) + abs(m[1] + n[1]) > HALS_PARALLEL:
            continue
        p = flaeche.Vertexes[0].Point
        if (p.x - k.stelle[0]) * n[0] + (p.y - k.stelle[1]) * n[1] <= GLEICH:
            continue
        if not kb.ist_wand(flaeche):
            continue
        andere = _waende_der_nut(form, j, index)
        konturen = konturen_von(tuple(eigene) + tuple(andere))
        if len(konturen) != 2:
            continue
        nut = _offene_nut(form, konturen, durch_erlaubt=True)
        if nut is not None:
            gefunden.append(nut)
    return min(gefunden, key=lambda nut: nut.radius) if gefunden else None


GABEL_WAENDE = 200  # so viele Wände hat der Umriss höchstens, in dem _gabel ein Paar sucht


def _gabel(form, nummer, index):
    """Ein Schlitz durch das Teil (eine Gabel) – None, wenn die Wand `nummer` zu keinem gehört:
    Seine Wände reichen bis zur Unterkante des Teils und hängen dort mit den Außenwänden zu EINER
    geschlossenen Kontur zusammen, deshalb fand ihn weder _offene_nut noch _hals (Zweifler zu den
    Nut-Wegen, 2026-11-28: Block 80 × 40 × 20, Schlitz 12 breit, runder Grund R 6 – es wurde gar
    nichts gefräst). Gesucht: zwei ebene Wände des Umrisses, parallel, die freien Seiten
    zueinander, am geschlossenen Ende ein Halbkreis mit dem halben Abstand (oder an beiden Enden
    offen) – _offene_nut prüft, dass hinter dem offenen Ende Luft ist. Ein eckiges Ende (Wand quer)
    bleibt Kontur wie bisher: Ein runder Fräser fährt es nicht aus. Eine Ausklinkung, kürzer als
    breit, auch."""
    import Part

    flaechen = form.Faces
    if len(flaechen) > HALS_HOECHSTENS:
        return None
    start = flaechen[nummer]
    if not kb.ist_wand(start) or abs(start.BoundBox.ZMin - form.BoundBox.ZMin) > kb.NAH:
        return None
    eigene = _waende_der_nut(form, nummer, index)
    if not eigene or len(eigene) > GABEL_WAENDE or nummer not in eigene:
        return None
    normalen = {i: _ebene_normale(flaechen[i]) for i in eigene}

    def nachbarn(i):
        ergebnis = set()
        for kante in flaechen[i].Edges:
            for nachbar in form.ancestorsOfType(kante, Part.Face):
                j = index.get(nachbar.hashCode())
                if j is not None and j != i and j in normalen:
                    ergebnis.add(j)
        return ergebnis

    # Die Wände, an denen der Schlitz hängen kann: die angeklickte, ist sie rund, ihre Nachbarn.
    kandidaten = [nummer] if normalen[nummer] is not None else sorted(nachbarn(nummer))
    for i in kandidaten:
        n = normalen.get(i)
        if n is None:
            continue
        p = flaechen[i].Vertexes[0].Point
        for j in eigene:
            m = normalen[j]
            if j == i or m is None or abs(m[0] + n[0]) + abs(m[1] + n[1]) > HALS_PARALLEL:
                continue
            q = flaechen[j].Vertexes[0].Point
            abstand = (q.x - p.x) * n[0] + (q.y - p.y) * n[1]
            if abstand <= GLEICH:
                continue  # die Wand liegt nicht vor der freien Seite: außen, kein Schlitz
            # Am geschlossenen Ende: der Halbkreis, der beide verbindet.
            rund = [
                k
                for k in nachbarn(i) & nachbarn(j)
                if normalen[k] is None
                and flaechen[k].Surface.__class__.__name__ == "Cylinder"
                and abs(float(flaechen[k].Surface.Radius) - abstand / 2) <= 1e-3
            ]
            try:
                konturen = kb.konturen(form, [f"Face{k + 1}" for k in sorted({i, j, *rund})])
            except ValueError:
                continue
            nut = _offene_nut(form, konturen, durch_erlaubt=True)
            if (
                nut is not None
                and nut.gesamtlaenge >= 2.0 * nut.radius - GLEICH
                and f"Face{nummer + 1}" in nut.waende
            ):
                return nut
    return None


def _kreis_der_kontur(kontur):
    """((mx, my), Radius, Winkel von, Winkel bis) – wenn alle Unterkanten der Kontur auf einem
    Kreis liegen (auch in Stücken); bis > von, der Bogen dazwischen gegen den Uhrzeigersinn.
    Sonst None."""
    import Part

    mitte = radius = None
    for kante in kontur.draht.Edges:
        kurve = kante.Curve
        if not isinstance(kurve, Part.Circle):
            return None
        m = (float(kurve.Center.x), float(kurve.Center.y))
        if mitte is None:
            mitte, radius = m, float(kurve.Radius)
        elif (
            math.hypot(m[0] - mitte[0], m[1] - mitte[1]) > 1e-4 or abs(kurve.Radius - radius) > 1e-4
        ):
            return None
    if mitte is None:
        return None
    # Längs der Kette, je Kante in Vierteln (so springt kein Schritt über 90°), entrollt.
    winkel = []
    ende = None
    for kante in kontur.draht.OrderedEdges:
        t0, t1 = kante.FirstParameter, kante.LastParameter
        stellen = [kante.valueAt(t0 + (t1 - t0) * i / 4.0) for i in range(5)]
        if ende is not None and (stellen[0] - ende).Length > (stellen[-1] - ende).Length:
            stellen.reverse()
        ende = stellen[-1]
        for p in stellen if not winkel else stellen[1:]:
            w = math.atan2(p.y - mitte[1], p.x - mitte[0])
            if winkel:
                w = winkel[-1] + (w - winkel[-1] + math.pi) % (2.0 * math.pi) - math.pi
            winkel.append(w)
    if abs(winkel[-1] - winkel[0]) < 1e-6:
        return None
    return mitte, radius, min(winkel[0], winkel[-1]), max(winkel[0], winkel[-1])


def _bogennut(form, konturen, waende, z_unten, z_oben):
    """Die offene Bogennut aus zwei Wänden, die Bögen um denselben Mittelpunkt sind – die äußere
    mit der freien Seite nach innen, die innere nach außen, an beiden Enden Luft (Manuels C-Ring,
    2026-10-16: eine Ringnut, zum Schlitz hin offen). Die Mittellinie läuft von dem Ende, an dem
    die erste Wand beginnt, bis dorthin, wo die letzte aufhört. None, wenn es keine ist."""
    kreise = [_kreis_der_kontur(k) for k in konturen]
    if any(k is None for k in kreise):
        return None
    (m1, r1, a1, b1), (m2, r2, a2, b2) = kreise
    if math.hypot(m1[0] - m2[0], m1[1] - m2[1]) > 1e-4 or abs(r1 - r2) < 1e-3:
        return None
    mitte = m1
    # Die freien Seiten zueinander: außen nach innen, innen nach außen.
    for k, r in zip(konturen, (r1, r2), strict=True):
        nach_aussen = (k.stelle[0] - mitte[0], k.stelle[1] - mitte[1])
        zeigt = k.normale[0] * nach_aussen[0] + k.normale[1] * nach_aussen[1]
        if (zeigt > 0) != (r < max(r1, r2)):
            return None
    # Die Bereiche in denselben Umlauf, dann die Vereinigung.
    verschoben = round(((a1 + b1) - (a2 + b2)) / (4.0 * math.pi)) * 2.0 * math.pi
    a2, b2 = a2 + verschoben, b2 + verschoben
    if min(b1, b2) - max(a1, a2) <= 0:
        return None  # die Wände liegen nicht einander gegenüber
    w_a, w_b = min(a1, a2), max(b1, b2)
    if w_b - w_a >= 2.0 * math.pi - 1e-6:
        return None  # rundum: keine offenen Enden
    r_m = 0.5 * (r1 + r2)
    radius = 0.5 * abs(r1 - r2)
    a = (mitte[0] + r_m * math.cos(w_a), mitte[1] + r_m * math.sin(w_a))
    b = (mitte[0] + r_m * math.cos(w_b), mitte[1] + r_m * math.sin(w_b))
    bogen = (float(mitte[0]), float(mitte[1]), float(r_m), float(w_a), float(w_b))
    if not (
        _frei_am_bogen(form, bogen, w_a, -1.0, radius, z_unten, z_oben)
        and _frei_am_bogen(form, bogen, w_b, 1.0, radius, z_unten, z_oben)
    ):
        return None
    if _durch_bogen(form, bogen, radius, z_unten):
        return None
    return Nut(waende, a, b, radius, z_oben, z_unten, False, True, True, bogen)


def _frei_am_bogen(form, bogen, winkel, richtung, r, z_unten, z_oben):
    """Ist hinter dem Ende der Bogennut bei `winkel` (weiter in `richtung`, ±1) Luft – quer über
    ihre Breite, knapp über dem Grund und unter der Oberkante?"""
    import FreeCAD

    mx, my, r_m = bogen[0], bogen[1], bogen[2]
    w = winkel + richtung * OFFEN_PRUEFEN / r_m
    for z in (z_unten + 0.1, (z_unten + z_oben) / 2, z_oben - 0.1):
        for k in (-0.9, -0.5, 0.0, 0.5, 0.9):
            x = mx + (r_m + k * r) * math.cos(w)
            y = my + (r_m + k * r) * math.sin(w)
            if form.isInside(FreeCAD.Vector(x, y, z), 1e-6, True):
                return False
    return True


def _durch_bogen(form, bogen, r, z_unten):
    """Ist unter dem Grund der Bogennut kein Material (wie _durch, längs des Bogens)?"""
    import FreeCAD

    mx, my, r_m, w_a, w_b = bogen
    innen = max(r - min(0.02, 0.25 * r), 0.0)
    z = z_unten - DURCH_PRUEFEN
    for t in (0.02, 0.5, 0.98):
        w = w_a + (w_b - w_a) * t
        for q in (-innen, 0.0, innen):
            p = FreeCAD.Vector(mx + (r_m + q) * math.cos(w), my + (r_m + q) * math.sin(w), z)
            if form.isInside(p, 1e-6, True):
                return False
    return True


def _kreis_des_drahts(draht):
    """((mx, my), Radius) – wenn der Draht geschlossen ist und alle seine Kanten auf einem
    waagerechten Kreis liegen; sonst None."""
    import Part

    if not draht.isClosed():
        return None
    mitte = radius = None
    for kante in draht.Edges:
        kurve = kante.Curve
        if not isinstance(kurve, Part.Circle) or abs(abs(kurve.Axis.z) - 1.0) > 1e-6:
            return None
        m = (float(kurve.Center.x), float(kurve.Center.y))
        if mitte is None:
            mitte, radius = m, float(kurve.Radius)
        elif (
            math.hypot(m[0] - mitte[0], m[1] - mitte[1]) > 1e-4 or abs(kurve.Radius - radius) > 1e-4
        ):
            return None
    return (mitte, radius) if mitte is not None else None


def _steigt(form, mitte, radius, z):
    """Steht das Teil RING_HOEHE über `z` rundum auf dem Kreis um `mitte` mit `radius` (an
    RING_PROBEN Stellen) – eine Wand, eine Fase, ein Bund?"""
    import FreeCAD

    for k in range(RING_PROBEN):
        winkel = 2.0 * math.pi * (k + 0.37) / RING_PROBEN
        p = FreeCAD.Vector(
            mitte[0] + radius * math.cos(winkel), mitte[1] + radius * math.sin(winkel), z
        )
        if not form.isInside(p, 1e-6, True):
            return False
    return True


def _ring_am_grund(form, nummer, index):
    """Die Ringnut rundum (Nut.ring), deren Grund die Fläche `nummer` ist – oder None. Der Grund:
    eben nach oben, außen ein Kreis, innen ein Kreis um dieselbe Mitte; an beiden steigt das Teil
    an (_steigt: außen eine Wand oder eine Fase, innen der Bund). Weitere Löcher im Grund
    (Bohrungen, Senkungen) gehen hinab – über sie fährt der Fräser hinweg; steht dort eine
    Insel, ist es keine Ringnut."""
    import FreeCAD
    import Part

    grund = form.Faces[nummer]
    if not _ist_boden(grund):
        return None
    z = float(grund.BoundBox.ZMax)
    aussen = _kreis_des_drahts(grund.OuterWire)
    if aussen is None:
        return None
    mitte, r_a = aussen
    r_i = None
    innen_draht = None
    for draht in grund.Wires:
        if draht.isSame(grund.OuterWire):
            continue
        kreis = _kreis_des_drahts(draht)
        if kreis is not None and math.hypot(kreis[0][0] - mitte[0], kreis[0][1] - mitte[1]) < 1e-4:
            if r_i is not None:
                return None
            r_i, innen_draht = kreis[1], draht
            continue
        # Ein Loch im Grund: Geht es hinab (Luft knapp darüber, mitten im Loch), stört es nicht.
        kasten = draht.BoundBox
        probe = FreeCAD.Vector(kasten.Center.x, kasten.Center.y, z + RING_HOEHE)
        if form.isInside(probe, 1e-6, True):
            return None  # eine Insel im Grund: Räumen
    if r_i is None or r_a - r_i <= 1e-3:
        return None
    hoehe = z + RING_HOEHE
    if not _steigt(form, mitte, r_a + RING_PRUEFEN, hoehe):
        return None
    if not _steigt(form, mitte, max(r_i - RING_PRUEFEN, 0.5 * r_i), hoehe):
        return None
    # Die Wände: die Flächen an den beiden Kreisen, außer dem Grund.
    if not index:
        index.update(ft.nummern(form))
    waende = []
    z_oben = z
    for draht in (grund.OuterWire, innen_draht):
        for kante in draht.Edges:
            for nachbar in form.ancestorsOfType(kante, Part.Face):
                i = index.get(nachbar.hashCode())
                if i is None or i == nummer or i in waende:
                    continue
                waende.append(i)
                z_oben = max(z_oben, float(form.Faces[i].BoundBox.ZMax))
    r_m = 0.5 * (r_a + r_i)
    breite = 0.5 * (r_a - r_i)
    # Durch? Unter dem Grund kein Material auf der Mittellinie (an drei Stellen).
    durch = not any(
        form.isInside(
            FreeCAD.Vector(
                mitte[0] + r_m * math.cos(w), mitte[1] + r_m * math.sin(w), z - DURCH_PRUEFEN
            ),
            1e-6,
            True,
        )
        for w in (0.3, 2.4, 4.5)
    )
    # Die Helix bei +X: An der Drehmaschine liegt die Stelle dort bei Y 0 (stirnseite).
    a = (mitte[0] + r_m, mitte[1])
    bogen = (float(mitte[0]), float(mitte[1]), float(r_m), 0.0, 2.0 * math.pi)
    namen = tuple(f"Face{i + 1}" for i in sorted(waende))
    return Nut(namen, a, a, breite, z_oben, z, durch, False, False, bogen, True)


def _ringnut(form, nummer, index):
    """Die Ringnut rundum (_ring_am_grund), zu der die Fläche `nummer` gehört: ihr Grund – oder
    eine Fläche, die an seinem Rand von ihm aufsteigt (die Wand des Bunds, die Fase außen)."""
    import Part

    from . import stl_teil

    if stl_teil.daten(form) is not None:
        return None  # die Dreiecke eines STL: keine Kreise (und je Dreieck zu teuer)
    flaeche = form.Faces[nummer]
    if _ist_boden(flaeche):
        return _ring_am_grund(form, nummer, index)
    if not (kb.ist_wand(flaeche) or isinstance(flaeche.Surface, Part.Cone)):
        return None  # vom Grund steigt eine Wand auf (der Bund) oder ein Kegel (die Fase)
    z = float(flaeche.BoundBox.ZMin)
    if not index:
        index.update(ft.nummern(form))
    gesehen = set()
    for kante in flaeche.Edges:
        if any(abs(v.Point.z - z) > kb.NAH for v in kante.Vertexes):
            continue
        for nachbar in form.ancestorsOfType(kante, Part.Face):
            i = index.get(nachbar.hashCode())
            if i is None or i == nummer or i in gesehen:
                continue
            gesehen.add(i)
            if abs(form.Faces[i].BoundBox.ZMax - z) <= kb.NAH:
                nut = _ring_am_grund(form, i, index)
                if nut is not None and f"Face{nummer + 1}" in nut.waende:
                    return nut
    return None


_GEMERKT = {}  # (Form, Fläche) → Nut oder None – der Assistent fragt oft dieselbe Fläche
shape_caches.register(_GEMERKT)
_GEMERKT_HOECHSTENS = 1024


def _schluessel(form):
    """Was eine Form wiedererkennt: ihr Kern (hashCode), die Zahl der Flächen, ihre Box."""
    bb = form.BoundBox
    box = tuple(round(v, 6) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax))
    return (form.hashCode(), ft.anzahl(form), *box)


def _nut_der_flaeche(form, name, schluessel, index):
    """Die Nut, zu der die Fläche `name` gehört – oder None; gemerkt je Form und Fläche."""
    from . import raeumen_bahn as rb
    from . import vierachs_flaechen as vf

    eintrag = (schluessel, name)
    if eintrag in _GEMERKT:
        return _GEMERKT[eintrag]
    gefunden = None
    nummern = vf.nummern([name])
    waende = ()
    if nummern and nummern[0] < ft.anzahl(form):
        if not index:
            index.update(ft.nummern(form))
        # Zuerst die Ringnut: Ihr äußerer Rand ist ein Kreis – als Langloch gelesen wäre sie eine
        # runde Tasche ohne den Bund in der Mitte.
        gefunden = _ringnut(form, nummern[0], index)
        if gefunden is not None:
            if len(_GEMERKT) >= _GEMERKT_HOECHSTENS:
                _GEMERKT.clear()
            _GEMERKT[eintrag] = gefunden
            return gefunden
        waende = _waende_der_nut(form, nummern[0], index)
    try:
        konturen = kb.konturen(form, [f"Face{i + 1}" for i in waende]) if waende else []
    except ValueError:
        konturen = []
    for k in konturen:
        if not k.geschlossen:
            continue
        langloch = _langloch(k)
        if langloch is None:
            continue
        flaeche = rb.kontur_flaeche(k)
        if flaeche is None or not rb.ist_tasche(k, flaeche):
            continue  # ein Langloch als Zapfen: die Kontur fährt außen
        a, b, r = langloch
        durch = _durch(form, a, b, r, float(k.z_unten))
        gefunden = Nut(k.waende, a, b, r, float(k.z_oben), float(k.z_unten), durch)
        break
    if gefunden is None and nummern and nummern[0] < ft.anzahl(form):
        offen = _waende_offen(form, nummern[0], index)
        try:
            konturen = kb.konturen(form, [f"Face{i + 1}" for i in offen]) if offen else []
        except ValueError:
            konturen = []
        gefunden = _offene_nut(form, konturen)
    if gefunden is None and nummern and nummern[0] < ft.anzahl(form):
        gefunden = _hals(form, nummern[0], index)
    if gefunden is None and nummern and nummern[0] < ft.anzahl(form):
        gefunden = _gabel(form, nummern[0], index)
    if len(_GEMERKT) >= _GEMERKT_HOECHSTENS:
        _GEMERKT.clear()
    _GEMERKT[eintrag] = gefunden
    return gefunden


def nuten(form, namen):
    """[Nut] – die Langlöcher, zu denen die Flächen `namen` gehören (eine Wand, der Grund)."""
    schluessel = _schluessel(form)
    index = {}
    ergebnis = []
    for name in namen:
        nut = _nut_der_flaeche(form, name, schluessel, index)
        if nut is not None and not any(n.waende == nut.waende for n in ergebnis):
            ergebnis.append(nut)
    return ergebnis


def ist_nut(form, name):
    """Gehört die Fläche `name` zu einer Nut (nuten())?"""
    return bool(nuten(form, [name]))


def ganze_nuten(form, namen):
    """Die Flächen `namen` („Face7“ …), jede Wand einer Nut ersetzt durch alle Wände dieser Nut –
    eine angeklickte Wand meint die Nut; ihr Grund und alles andere bleibt, wie es ist."""
    ergebnis = []
    for name in namen:
        neu = [name]
        if not ist_grund(form, name):
            gefunden = nuten(form, [name])
            if gefunden:
                neu = list(gefunden[0].waende)
        ergebnis.extend(n for n in neu if n not in ergebnis)
    return ergebnis


def ist_grund(form, name):
    """Ist die Fläche `name` eine ebene Fläche nach oben (der Grund einer Nut, wenn ist_nut)?"""
    from . import vierachs_flaechen as vf

    nummern = vf.nummern([name])
    return (
        bool(nummern) and nummern[0] < ft.anzahl(form) and _ist_boden(ft.flaeche(form, nummern[0]))
    )


# --- Bahn ---------------------------------------------------------------------------------


def _hin(punkte, x, y, z, bogen=None, anteil=1.0):
    """Ein Satz im Vorschub nach (x, y, z); gibt seine Länge zurück."""
    punkt = bn.Punkt(False, float(x), float(y), float(z), False, bogen, anteil)
    laenge = bn.weg(punkte[-1], punkt)
    punkte.append(punkt)
    return laenge


def _bogen(punkte, mitte, radius, von, bis, z_von, z_bis, uhr, anteil=1.0):
    """Bögen um `mitte` von Winkel `von` nach `bis` (rad, in Fahrtrichtung), z linear, in Stücken
    von höchstens einem Viertel, mit dem Anteil `anteil` am Vorschub. Gibt die Länge zurück."""
    anzahl = max(1, int(math.ceil(abs(bis - von) / (math.pi / 2) - 1e-9)))
    laenge = 0.0
    for i in range(1, anzahl + 1):
        t = i / anzahl
        winkel = von + (bis - von) * t
        laenge += _hin(
            punkte,
            mitte[0] + radius * math.cos(winkel),
            mitte[1] + radius * math.sin(winkel),
            z_von + (z_bis - z_von) * t,
            bogen=(mitte[0], mitte[1], uhr),
            anteil=anteil,
        )
    return laenge


def _richtung(von, nach):
    dx, dy = nach[0] - von[0], nach[1] - von[1]
    laenge = math.hypot(dx, dy)
    return dx / laenge, dy / laenge


def _geschlossene_lagen(punkte, nut, w, r_l, oben, z_ende, uhr, bei=None):
    """Die Lagen einer geschlossenen Nut in Bögen (Spezifikation Strategien 12.2): je Lage am
    einen Ende die Helix hinab, unten noch einmal rundum – der Kreis um das Ende ist dann frei –
    und weiter bis an die Wand, an der die Bögen beginnen; dann die Bögen (_boegen) bis in den
    Halbkreis am anderen Ende. Die nächste Lage zurück. Beginnt hinten am Kreis um A (der Punkt
    davor liegt dort). Mit `bei` (W-012 E1) an dieser Stelle (_lagen_bei). Gibt (Länge, Lagen,
    Bögen, das Ende, an dem sie aufhört) zurück."""
    if bei is not None:
        return _lagen_bei(punkte, nut, w, r_l, oben, z_ende, uhr, bei)
    R = w.fraeser_radius
    ap = w.zustellung if w.zustellung > GLEICH else 2 * R
    if w.schneidenlaenge > 0:
        ap = min(ap, w.schneidenlaenge)
    tiefe = oben - z_ende
    anzahl = max(1, int(math.ceil(tiefe / ap - 1e-9)))
    schritt = _bogenschritt(r_l, R, min(max(w.zeilenabstand, MIN_SCHRITT), R))
    drehung = -1.0 if uhr else 1.0
    seite = -drehung  # wie in _boegen: Gleichlauf beginnt an der Wand rechts der Fahrt
    steigung = max(
        2 * math.pi * r_l * math.tan(math.radians(max(w.eintauchwinkel, 0.1))), MIN_STEIGUNG
    )
    weg = 0.0
    boegen = 0
    start, ziel = nut.a, nut.b
    z_vorher = oben
    for lage in range(1, anzahl + 1):
        z = oben - tiefe * lage / anzahl
        u = _richtung(start, ziel)
        wand = math.atan2(u[1], u[0]) + seite * math.pi / 2
        jetzt = punkte[-1]
        winkel = math.atan2(jetzt.y - start[1], jetzt.x - start[0])
        # Die Helix ganz herum (am Ende derselbe Winkel), unten noch einmal, dann an die Wand.
        umlaeufe = max(1, int(math.ceil((z_vorher - z) / steigung - 1e-9)))
        ende = winkel + drehung * 2 * math.pi * umlaeufe
        weg += _bogen(punkte, start, r_l, winkel, ende, z_vorher, z, uhr)
        rest = (drehung * (wand - winkel)) % (2 * math.pi)
        weg += _bogen(punkte, start, r_l, ende, ende + drehung * (2 * math.pi + rest), z, z, uhr)
        stueck, n = _boegen(
            punkte, start, u, r_l, R, schritt, nut.laenge, z, uhr, s_anfang=0.0, wellen=w.wellen
        )
        weg += stueck
        boegen += n
        z_vorher = z
        start, ziel = ziel, start
    return weg, anzahl, boegen, start


def _lagen_bei(punkte, nut, w, r_l, oben, z_ende, uhr, bei):
    """Die Lagen mit fester Eintauchstelle P (Anteil `bei` von A nach B): je Lage die Helix um
    P hinab, unten rundum, die Bögen von P bis in den Halbkreis bei B, im Schnellvorschub durch
    die freie Nut zurück an P und die Bögen bis A; die nächste Lage wieder an P. Wer die Stelle
    wählt, hat einen Grund – vorgebohrt, eine dünne Wand am Ende –, also gilt sie für jede Lage.
    Beginnt hinten am Kreis um P. Gibt (Länge, Lagen, Bögen, das Ende, an dem sie aufhört)
    zurück."""
    R = w.fraeser_radius
    ap = w.zustellung if w.zustellung > GLEICH else 2 * R
    if w.schneidenlaenge > 0:
        ap = min(ap, w.schneidenlaenge)
    tiefe = oben - z_ende
    anzahl = max(1, int(math.ceil(tiefe / ap - 1e-9)))
    schritt = _bogenschritt(r_l, R, min(max(w.zeilenabstand, MIN_SCHRITT), R))
    drehung = -1.0 if uhr else 1.0
    seite = -drehung  # wie in _boegen: Gleichlauf beginnt an der Wand rechts der Fahrt
    steigung = max(
        2 * math.pi * r_l * math.tan(math.radians(max(w.eintauchwinkel, 0.1))), MIN_STEIGUNG
    )
    p = stelle(nut, bei)
    nach_b, nach_a = _richtung(nut.a, nut.b), _richtung(nut.b, nut.a)
    laufe = [
        (nach_b, math.hypot(nut.b[0] - p[0], nut.b[1] - p[1]), nut.b),
        (nach_a, math.hypot(nut.a[0] - p[0], nut.a[1] - p[1]), nut.a),
    ]
    laufe = [lauf for lauf in laufe if lauf[1] > GLEICH]
    weg = 0.0
    boegen = 0
    ende = nut.a
    z_vorher = oben
    for lage in range(1, anzahl + 1):
        z = oben - tiefe * lage / anzahl
        if lage > 1:  # durch die freie Nut zurück an den Kreis um P (auf der Seite des Endes)
            ux, uy = _richtung(p, ende)
            weg += _hin(punkte, p[0] + r_l * ux, p[1] + r_l * uy, z_vorher, anteil=RUECKWEG)
        jetzt = punkte[-1]
        winkel = math.atan2(jetzt.y - p[1], jetzt.x - p[0])
        u = laufe[0][0]
        wand = math.atan2(u[1], u[0]) + seite * math.pi / 2
        umlaeufe = max(1, int(math.ceil((z_vorher - z) / steigung - 1e-9)))
        unten = winkel + drehung * 2 * math.pi * umlaeufe
        weg += _bogen(punkte, p, r_l, winkel, unten, z_vorher, z, uhr)
        rest = (drehung * (wand - winkel)) % (2 * math.pi)
        weg += _bogen(punkte, p, r_l, unten, unten + drehung * (2 * math.pi + rest), z, z, uhr)
        for nummer, (u, laenge, ziel) in enumerate(laufe):
            if nummer:  # zurück an die Wand bei P, an der die Bögen in diese Richtung beginnen
                wand = math.atan2(u[1], u[0]) + seite * math.pi / 2
                ort = (p[0] + r_l * math.cos(wand), p[1] + r_l * math.sin(wand))
                weg += _hin(punkte, ort[0], ort[1], z, anteil=RUECKWEG)
            stueck, n = _boegen(
                punkte, p, u, r_l, R, schritt, laenge, z, uhr, s_anfang=0.0, wellen=w.wellen
            )
            weg += stueck
            boegen += n
            ende = ziel
        z_vorher = z
    return weg, anzahl, boegen, ende


def voll_ap(durchmesser, vollnut_ap=0.0, schneidenlaenge=0.0):
    """So tief darf ein Fräser in voller Breite schneiden (mm): das ap seines Einsatzes „Vollnut“
    (werkzeuge.VOLLNUT), höchstens VOLLNUT_AP · D und die Schneide – genau wie die Nut selbst
    (_vollnut_ap) und die Lagenzahl der Frage (BearbeitungPanel._nut_lagen). Bis zum Zweifler
    (2026-11-28) nahm die Kontur ein Katalog-ap 1 · D ungekürzt: am Hals 12 × 14 mit Ø 12 Lagen
    von 7,5 mm voll, die Nut 6. Für Kontur und Räumen, wo eine Bahn in voller Breite schneidet
    (ein Schlitz, so breit wie der Fräser; Manuel, 2026-11-28, zum Hals der T-Nut 12 × 14 mit
    Ø 12: „14 tief auf einmal wird er nicht packen“)."""
    ap = VOLLNUT_AP * float(durchmesser)
    if vollnut_ap and vollnut_ap > 0:
        ap = min(ap, float(vollnut_ap))
    if schneidenlaenge and schneidenlaenge > 0:
        ap = min(ap, float(schneidenlaenge))
    return ap


def schmal(form, namen, durchmesser):
    """Bilden die Wände `namen` eine Nut, die schmaler ist als zwei Fräserbreiten (nuten())? Dort
    schneidet der erste Zug einer Kontur in voller Breite – sie fährt höchstens voll_ap tief je
    Lage."""
    if not namen or durchmesser <= 0:
        return False
    try:
        return any(2.0 * n.radius < 2.0 * durchmesser for n in nuten(form, list(namen)))
    except Exception:  # noqa: BLE001 – OCC: dann wie bisher
        return False


def _vollnut_ap(w):
    """So tief schneidet die Vollnut je Lage höchstens: ap, VOLLNUT_AP · D, die Schneide."""
    R = w.fraeser_radius
    ap = w.zustellung if w.zustellung > GLEICH else 2 * R
    ap = min(ap, VOLLNUT_AP * 2 * R)
    if w.schneidenlaenge > 0:
        ap = min(ap, w.schneidenlaenge)
    return ap


def _vollnut_anteil(w):
    """Der Anteil am Vorschub in voller Breite: der Span so dick wie beim Einsatz mit ae
    (bahn.Punkt.anteil)."""
    k = min(max(w.zeilenabstand, GLEICH) / (2 * w.fraeser_radius), 0.5)
    return 2 * math.sqrt(k * (1 - k))


def mit_helix(nut, fraeser_radius, aufmass=0.0):
    """Taucht die geschlossene Vollnut mit der Helix ein (genug Platz für den Kreis) – sonst
    mit der Zickzack-Rampe?"""
    r_l = nut.radius - fraeser_radius - max(aufmass, 0.0)
    return r_l >= VOLLNUT_HELIX * fraeser_radius - GLEICH


def _vollnut_helix(punkte, nut, w, r_h, oben, z_ende, uhr):
    """Die Vollnut in Lagen: am Ende die Helix um r_h hinab, unten einmal rundum, dann in voller
    Breite geradeaus bis vor das andere Ende (auf dessen Kreis); die nächste Lage dort. Beginnt auf
    dem Kreis um A, zur Nut hin (der Punkt davor liegt dort). Gibt (Länge, Lagen, das Ende, an dem
    sie aufhört) zurück."""
    ap = _vollnut_ap(w)
    anteil = _vollnut_anteil(w)
    tiefe = oben - z_ende
    anzahl = max(1, int(math.ceil(tiefe / ap - 1e-9)))
    drehung = -1.0 if uhr else 1.0
    steigung = max(
        2 * math.pi * r_h * math.tan(math.radians(max(w.eintauchwinkel, 0.1))), MIN_STEIGUNG
    )
    weg = 0.0
    start, ziel = nut.a, nut.b
    z_vorher = oben
    for lage in range(1, anzahl + 1):
        z = oben - tiefe * lage / anzahl
        ux, uy = _richtung(start, ziel)
        winkel = math.atan2(uy, ux)
        umlaeufe = max(1, int(math.ceil((z_vorher - z) / steigung - 1e-9)))
        unten = winkel + drehung * 2 * math.pi * umlaeufe
        weg += _bogen(punkte, start, r_h, winkel, unten, z_vorher, z, uhr, anteil)
        weg += _bogen(punkte, start, r_h, unten, unten + drehung * 2 * math.pi, z, z, uhr, anteil)
        weg += _hin(punkte, ziel[0] - r_h * ux, ziel[1] - r_h * uy, z, anteil=anteil)
        z_vorher = z
        start, ziel = ziel, start
    return weg, anzahl, start


def _vollnut(punkte, nut, w, oben, z_ende):
    """Rampe längs der Mittellinie hinab, unten einmal eben hinüber – nur, wo für die Helix kein
    Platz ist (mit_helix). Ist die Nut so lang, dass die Rampe am Eintauchwinkel in einer Fahrt
    eine ganze Zustellung tief kommt, je Lage eine Rampe hin und eben zurück (die ebene Fahrt
    nimmt den Keil unter der Rampe) – ohne Umkehr beim Hinabfahren, gleich viele Fahrten wie
    das Zickzack. Sonst im Zickzack: hin und zurück schneidet die Rampe zweimal die Stufe, je
    Fahrt höchstens ap / 2 (Manuel, 2026-10-12: Zickzack nur in der geschlossenen Nut). Beginnt
    an A (der Punkt davor liegt dort). Gibt (Länge, das Ende, an dem sie aufhört) zurück."""
    ap = _vollnut_ap(w)
    steil = nut.laenge * math.tan(math.radians(max(w.eintauchwinkel, 0.1)))
    anteil = _vollnut_anteil(w)
    z = oben
    dort = nut.b
    weg = 0.0
    if steil >= ap - GLEICH:
        dort = nut.a  # hier steht der Fräser
        while z > z_ende + GLEICH:
            z = max(z - ap, z_ende)
            dort = nut.a if dort == nut.b else nut.b
            weg += _hin(punkte, dort[0], dort[1], z, anteil=anteil)  # die Rampe hinab
            dort = nut.a if dort == nut.b else nut.b
            weg += _hin(punkte, dort[0], dort[1], z, anteil=anteil)  # eben zurück: der Keil
        return weg, dort
    stufe = max(min(steil, ap / 2), MIN_RAMPE)
    while z > z_ende + GLEICH:
        z = max(z - stufe, z_ende)
        weg += _hin(punkte, dort[0], dort[1], z, anteil=anteil)
        dort = nut.a if dort == nut.b else nut.b
    weg += _hin(punkte, dort[0], dort[1], z_ende, anteil=anteil)
    return weg, dort


def _rundum(punkte, nut, r_w, z, ende, uhr):
    """Einmal rundum an der Wand (die Mitte des Fräsers r_w neben der Mittellinie): aus der Mitte
    des Endes `ende` im Halbkreis hinaus, die Runde, im Halbkreis zurück. Der Punkt davor liegt
    in der Mitte des Endes. Gibt die Länge zurück."""
    anderes = nut.b if ende == nut.a else nut.a
    ux, uy = _richtung(ende, anderes)
    drehung = -1.0 if uhr else 1.0
    # Gegen den Uhrzeigersinn (Gleichlauf) beginnt die Runde rechts der Mittellinie.
    qx, qy = drehung * uy, -drehung * ux
    seite = math.atan2(qy, qx)
    rand = (ende[0] + r_w * qx, ende[1] + r_w * qy)
    halb = ((ende[0] + rand[0]) / 2, (ende[1] + rand[1]) / 2, uhr)
    weg = _hin(punkte, rand[0], rand[1], z, bogen=halb)
    weg += _hin(punkte, anderes[0] + r_w * qx, anderes[1] + r_w * qy, z)
    weg += _bogen(punkte, anderes, r_w, seite, seite + drehung * math.pi, z, z, uhr)
    weg += _hin(punkte, ende[0] - r_w * qx, ende[1] - r_w * qy, z)
    gegen = seite + math.pi
    weg += _bogen(punkte, ende, r_w, gegen, gegen + drehung * math.pi, z, z, uhr)
    weg += _hin(punkte, ende[0], ende[1], z, bogen=halb)
    return weg


def _zuege(nut, w, oben, z_ende):
    """Die Höhen der Schlichtzüge an der Wand, von oben nach unten – höchstens die Schneidenlänge
    je Zug."""
    hoehe = min(oben, nut.z_oben) - z_ende
    anzahl = 1
    if 0 < w.schneidenlaenge < hoehe - GLEICH:
        anzahl = max(1, int(math.ceil(hoehe / w.schneidenlaenge - 1e-9)))
    return [min(oben, nut.z_oben) - hoehe * i / anzahl for i in range(1, anzahl + 1)]


def _schlichten(punkte, nut, w, r_w, oben, z_ende, ende, uhr):
    """Die Wand rundum in Zügen von höchstens der Schneidenlänge, von oben. Gibt die Länge
    zurück."""
    weg = 0.0
    for z in _zuege(nut, w, oben, z_ende):
        weg += _hin(punkte, ende[0], ende[1], z)
        weg += _rundum(punkte, nut, r_w, z, ende, uhr)
    return weg


def _vor_dem_ende(punkte, nut, ende, z, w, knapp):
    """Bringt den Fräser vor das offene Ende `ende` (FREI_VOR hinter dem Rand) auf die Höhe z –
    steht er schon dort, nur hinab (in der Luft); sonst hinauf, hin und im Eilgang bis knapp
    über z. Gibt (den Punkt draußen, die Länge im Vorschub) zurück."""
    anderes = nut.b if ende == nut.a else nut.a
    ux, uy = _richtung(anderes, ende)
    weit = w.fraeser_radius + FREI_VOR
    draussen = (ende[0] + ux * weit, ende[1] + uy * weit)
    letzter = punkte[-1] if punkte else None
    dort = (
        letzter is not None
        and abs(letzter.x - draussen[0]) < GLEICH
        and abs(letzter.y - draussen[1]) < GLEICH
    )
    if not dort:
        if letzter is not None:
            punkte.append(bn.Punkt(True, letzter.x, letzter.y, knapp))
        punkte.append(bn.Punkt(True, draussen[0], draussen[1], knapp))
        punkte.append(bn.Punkt(True, draussen[0], draussen[1], z + w.sicherheit))
    return draussen, _hin(punkte, draussen[0], draussen[1], z)


def _offen_bei(nut, ende):
    return nut.offen_a if ende == nut.a else nut.offen_b


def _bogenschritt(r_l, R, ae):
    """So weit rücken die Bögen vor (mm) – ae ist die Last (Spezifikation Strategien 12.1 (a);
    Manuel, 2026-10-02: „im Mittel … Sogar 25 %, solange es noch über r geht“).

    Je Bogen nimmt der Fräser (Radius R, seine Mitte auf dem Bogen mit dem Radius r_l) den
    Streifen zwischen zwei Dellen (Radius ρ = r_l + R) im Abstand s: 2 ρ s auf π r_l + s Weg
    (der Halbkreis, das Stück an der Wand; quer zurück fährt er in der Luft). Im Mittel so viel
    je mm wie auf gerader Bahn mit ae: s = π r_l ae / (2 ρ − ae). Auf dem Bogen wächst die
    Breite im Eingriff von 0 an der Wand bis in die Mitte und fällt wieder – im Winkel θ vom
    Scheitel t (2 ρ − t) / (2 r_l) mit t = s cos θ, in der Mitte etwa π/2 · ae. Dort höchstens
    bahn.LAST_KURZ · ae; über bahn.LAST_DAUERND · ae höchstens UEBER_WEG Fräserbreiten Weg am
    Stück – das begrenzt den Schritt in breiten Nuten, wo die Bögen lang sind. Nie über r: In
    der Delle umschlingt der Fräser das Material höchstens wie eine gerade Wand mit ae = R
    (Eingriffswinkel 90°) – aus den Kreisen um die alte und die neue Mitte der Delle:
    s² + 2 r_l s ≤ 2 r_l R."""
    if r_l <= GLEICH:
        return MIN_SCHRITT
    rho = r_l + R

    def bis(last, cos):
        # So groß darf s sein, damit die Breite bei cos θ höchstens `last` ist.
        rest = rho * rho - 2.0 * last * r_l
        if rest < 0.0 or cos <= GLEICH:
            return math.inf
        return (rho - math.sqrt(rest)) / cos

    schritt = math.pi * r_l * ae / (2.0 * rho - ae)
    schritt = min(schritt, bis(bn.LAST_KURZ * ae, 1.0))
    halb = UEBER_WEG * R / r_l  # der halbe Weg über LAST_DAUERND, als Winkel auf dem Bogen
    if halb < math.pi / 2:
        schritt = min(schritt, bis(bn.LAST_DAUERND * ae, math.cos(halb)))
    schritt = min(schritt, -r_l + math.sqrt(r_l * r_l + 2.0 * r_l * R))
    return max(MIN_SCHRITT, schritt)


def _boegen(punkte, start, u, r_l, R, schritt, s_bis, z, uhr, s_anfang=None, wellen=False):
    """Die Bögen einer Lage vom Ende `start` in Richtung `u` bis zum Halbkreis um die Mitte bei
    s_bis (die Mitte des Fräsers r_l neben der Mittellinie an den Wänden): je Bogen im
    Gleichlauf von der einen Wand nach vorn durchs Material zur anderen, quer über die freie
    Seite zurück im Schnellvorschub, an der Wand vor in den nächsten. Ohne `s_anfang` (offenes
    Ende) liegt der Punkt davor draußen vor dem Ende, in der Luft, und zuerst morphen die Bögen
    vom geraden Rand zum Halbkreis: ihre Enden bei −R (der Fräser berührt den Rand gerade), ihre
    Mitte je Bogen um `schritt` weiter. Mit `s_anfang` (geschlossene Nut) ist der Kreis um die
    Mitte bei s_anfang schon frei (die Helix), der Fräser steht dort an der Wand, an der die
    Bögen beginnen: gleich Halbkreise, der erste einen Schritt weiter. Mit `wellen` schneidet
    jeder zweite Bogen zurück – von der anderen Wand, im Gegenlauf –, statt dass der Fräser quer
    über die freie Seite zurückfährt; an der Wand, an der er steht, rückt er vor. Gibt (Länge,
    Bögen) zurück."""
    drehung = -1.0 if uhr else 1.0
    v = (-u[1], u[0])  # links der Fahrt
    seite = -drehung  # Gleichlauf (gegen den Uhrzeigersinn): von der Wand rechts nach links
    richtung = math.atan2(u[1], u[0])

    def ort(s, q):
        return (start[0] + u[0] * s + v[0] * q, start[1] + u[1] * s + v[1] * q)

    if s_anfang is None:
        s_w = -R
        weg = _hin(punkte, *ort(s_w, seite * r_l), z)  # draußen an die Wand, in der Luft
        tiefen = []
        b = schritt
        while b < r_l - GLEICH:
            tiefen.append(b)
            b += schritt
        tiefen.append(r_l)
    else:
        s_w = min(s_anfang + schritt, s_bis)
        weg = _hin(punkte, *ort(s_w, seite * r_l), z)  # an der Wand vor
        tiefen = [r_l]
    boegen = 0
    an = seite  # an dieser Wand steht der Fräser (quer bei an · r_l)
    while True:
        for b in tiefen:
            # Der Bogen durch die Enden an den Wänden und die Mitte b vor ihnen – von der Wand
            # `seite` im Gleichlauf, von der anderen (Wellen) andersherum, im Gegenlauf.
            rho = (r_l * r_l + b * b) / (2.0 * b)
            mitte = ort(s_w + b - rho, 0.0)
            winkel = math.atan2(an * r_l, rho - b)
            drehsinn = uhr if an == seite else not uhr
            weg += _bogen(punkte, mitte, rho, richtung + winkel, richtung - winkel, z, z, drehsinn)
            boegen += 1
            if s_w >= s_bis - GLEICH and b >= r_l - GLEICH:
                return weg, boegen
            if wellen:
                an = -an  # der nächste Bogen schneidet zurück
            else:
                # Quer zurück über die freie Seite, im Schnellvorschub.
                weg += _hin(punkte, *ort(s_w, seite * r_l), z, anteil=RUECKWEG)
        # Nur noch Halbkreise: an der Wand um `schritt` vor.
        tiefen = [r_l]
        s_w = min(s_w + schritt, s_bis) if s_w < s_bis - GLEICH else s_bis
        weg += _hin(punkte, *ort(s_w, an * r_l), z)


def _offene_lagen(punkte, nut, w, vollnut, r_l, oben, z_ende, uhr, knapp):
    """Die Lagen einer offenen Nut: jede von einem offenen Ende im Freien hinab und hinein – in
    Bögen (_boegen) oder geradeaus in voller Breite –, am anderen Ende hinaus ins Freie; vor
    einem Halbkreis hinauf und die nächste Lage wieder von außen. Gibt (Länge, Lagen, Bögen, das
    Ende, an dem sie aufhört) zurück."""
    R = w.fraeser_radius
    ap = w.zustellung if w.zustellung > GLEICH else 2 * R
    if vollnut:
        ap = min(ap, VOLLNUT_AP * 2 * R)
    if w.schneidenlaenge > 0:
        ap = min(ap, w.schneidenlaenge)
    tiefe = oben - z_ende
    anzahl = max(1, int(math.ceil(tiefe / ap - 1e-9)))
    schritt = _bogenschritt(r_l, R, min(max(w.zeilenabstand, MIN_SCHRITT), R))
    # Der Span in voller Breite so dick wie beim Einsatz mit ae (wie _vollnut).
    k = min(max(w.zeilenabstand, GLEICH) / (2 * R), 0.5)
    anteil = 2 * math.sqrt(k * (1 - k))
    start = nut.a if nut.offen_a else nut.b
    weg = 0.0
    boegen = 0
    for lage in range(1, anzahl + 1):
        z = oben - tiefe * lage / anzahl
        if not _offen_bei(nut, start):
            start = nut.b if start == nut.a else nut.a  # zurück zum offenen Ende, von außen
        ziel = nut.b if start == nut.a else nut.a
        u = _richtung(start, ziel)
        _draussen, stueck = _vor_dem_ende(punkte, nut, start, z, w, knapp)
        weg += stueck
        if vollnut:
            weg += _hin(punkte, start[0], start[1], z, anteil=anteil)
        else:
            stueck, n = _boegen(
                punkte, start, u, r_l, R, schritt, nut.laenge, z, uhr, wellen=w.wellen
            )
            weg += stueck
            boegen += n
        if _offen_bei(nut, ziel):
            weit = R + FREI_VOR
            if vollnut:
                weg += _hin(punkte, ziel[0], ziel[1], z, anteil=anteil)
            weg += _hin(punkte, ziel[0] + u[0] * weit, ziel[1] + u[1] * weit, z)
        elif vollnut:
            weg += _hin(punkte, ziel[0], ziel[1], z, anteil=anteil)
        start = ziel
    return weg, anzahl, boegen, start


def _offen_schlichten(punkte, nut, w, r_w, oben, z_ende, uhr, knapp):
    """Die Wände einer offenen Nut im Gleichlauf (das Material rechts): vom offenen Ende an der
    einen Wand hinein, außen hinüber oder um den Halbkreis, an der anderen heraus – in Zügen von
    höchstens der Schneidenlänge, von oben. Gibt die Länge zurück."""
    hoehe = min(oben, nut.z_oben) - z_ende
    anzahl = 1
    if 0 < w.schneidenlaenge < hoehe - GLEICH:
        anzahl = max(1, int(math.ceil(hoehe / w.schneidenlaenge - 1e-9)))
    start = nut.a if nut.offen_a else nut.b
    ziel = nut.b if start == nut.a else nut.a
    ux, uy = _richtung(start, ziel)
    vx, vy = -uy, ux  # links der Fahrt von start nach ziel
    weit = w.fraeser_radius + FREI_VOR
    # Gleichlauf: hinein mit der Wand rechts – auf der Seite −v; Gegenlauf auf +v.
    seite = 1.0 if uhr else -1.0
    weg = 0.0
    for i in range(1, anzahl + 1):
        z = min(oben, nut.z_oben) - hoehe * i / anzahl
        aussen = (start[0] - ux * weit, start[1] - uy * weit)
        hin = (aussen[0] + seite * vx * r_w, aussen[1] + seite * vy * r_w)
        letzter = punkte[-1]
        if abs(letzter.x - hin[0]) > GLEICH or abs(letzter.y - hin[1]) > GLEICH:
            punkte.append(bn.Punkt(True, letzter.x, letzter.y, knapp))
            punkte.append(bn.Punkt(True, hin[0], hin[1], knapp))
            punkte.append(bn.Punkt(True, hin[0], hin[1], z + w.sicherheit))
        weg += _hin(punkte, hin[0], hin[1], z)
        if _offen_bei(nut, ziel):
            draussen = (ziel[0] + ux * weit, ziel[1] + uy * weit)
            weg += _hin(punkte, draussen[0] + seite * vx * r_w, draussen[1] + seite * vy * r_w, z)
            weg += _hin(punkte, draussen[0] - seite * vx * r_w, draussen[1] - seite * vy * r_w, z)
        else:
            weg += _hin(punkte, ziel[0] + seite * vx * r_w, ziel[1] + seite * vy * r_w, z)
            von = math.atan2(seite * vy, seite * vx)
            drehung = -1.0 if uhr else 1.0
            weg += _bogen(punkte, ziel, r_w, von, von + drehung * math.pi, z, z, uhr)
        weg += _hin(punkte, aussen[0] - seite * vx * r_w, aussen[1] - seite * vy * r_w, z)
    return weg


def verfahren(nut, fraeser_radius, aufmass=0.0, offen_breit=True):
    """Wie der Fräser mit dem Radius die Nut fräst: „boegen“, „vollnut“ – oder „zu_schmal“ (er
    passt nicht hinein), „zu_breit“ (in der Mitte der Helix bliebe ein Kern; in offenen Nuten
    nicht – ihre Bögen kommen von außen –, außer `offen_breit` ist aus: Plan indexiert fräst
    eine breite Abflachung in Zeilen)."""
    R = fraeser_radius
    if nut.radius < R - 1e-3:
        return "zu_schmal"
    r_l = nut.radius - R - max(aufmass, 0.0)
    if r_l > KERN_ANTEIL * R + GLEICH and not (nut.offen and offen_breit):
        return "zu_breit"
    return "vollnut" if r_l < VOLLNUT_ANTEIL * R else "boegen"


def schluessel(nut):
    """Woran man die Nut wiedererkennt (ihre Eintauchstelle merkt sich die Operation so): der
    Name ihrer ersten Wand."""
    return nut.waende[0] if nut.waende else f"{nut.a[0]:.3f},{nut.a[1]:.3f}"


def stelle(nut, anteil):
    """Der Punkt (x, y) auf der Mittellinie beim Anteil `anteil` (0: A, 1: B)."""
    return (
        nut.a[0] + (nut.b[0] - nut.a[0]) * anteil,
        nut.a[1] + (nut.b[1] - nut.a[1]) * anteil,
    )


def anteil_bei(nut, x, y):
    """Der Anteil der Stelle auf der Mittellinie, die (x, y) am nächsten liegt (0 … 1)."""
    dx, dy = nut.b[0] - nut.a[0], nut.b[1] - nut.a[1]
    laenge2 = dx * dx + dy * dy
    if laenge2 < GLEICH:
        return 0.0
    return min(1.0, max(0.0, ((x - nut.a[0]) * dx + (y - nut.a[1]) * dy) / laenge2))


def vorschlag_bei(nut, w, stand, r_l):
    """Der Vorschlag für die Eintauchstelle (W-012 E1; Manuel: „an einer von mir aus wählbaren
    Position in der Nut … aber natürlich mit Vorschlag“): Längs der Mittellinie (alle
    EINTAUCH_RASTER) das Material im Kreis des Fräsers über dem Grund – dort taucht er ein, die
    Helix um r_l räumt danach rundum; liegt eine Stelle um EINTAUCH_WENIGER unter dem an den
    Enden – eine Bohrung oder Tasche kreuzt die Nut –, dort. Sonst None: abwechselnd an den
    Enden, wie bisher (die Lagen ohne Weg zurück). Im Kreis der ganzen Helix (r_l + R) fiele eine
    Bohrung kleiner als der Fräser kaum ins Gewicht."""
    if stand is None or nut.laenge < GLEICH or r_l <= GLEICH:
        return None
    grund = nut.z_unten - max(w.tiefer, 0.0) if nut.durch else nut.z_unten
    anzahl = max(1, int(math.ceil(nut.laenge / EINTAUCH_RASTER)))
    werte = []
    for i in range(anzahl + 1):
        anteil = i / anzahl
        q = stelle(nut, anteil)
        noch, _weg = stand.volumen(stand.maske_um(q, q, w.fraeser_radius), grund)
        werte.append((noch, anteil))
    an_den_enden = min(werte[0][0], werte[-1][0])
    wenigste = min(werte)
    if wenigste[0] < EINTAUCH_WENIGER * an_den_enden:
        return wenigste[1]
    return None


def _maske(nut, w, stand):
    """Wo der Fräser in und an der Nut fährt – die Maske im Materialstand: die Nut selbst;
    an einer offenen Nut dazu der Weg draußen vor dem offenen Ende, wo er hinab fährt."""
    if not nut.offen:
        return _maske_um(stand, nut, nut.radius)
    return _maske_um(stand, nut, nut.radius + 2.0 * w.fraeser_radius + kb.NAH + 1.0)


def _oben(nut, w, stand, z_ende):
    """Wo die Lagen der Nut beginnen: am Rohteil (w.oben) – mit Materialstand (W-012) am
    höchsten Material, das in ihr noch steht; z_ende, wenn dort nichts mehr steht."""
    if stand is None:
        return w.oben
    hoechste = stand.hoechste(_maske(nut, w, stand))
    if hoechste is None or hoechste <= z_ende + MATERIAL_SPIEL:
        return z_ende
    return min(w.oben, hoechste)


def loch_masse(nut, fraeser_radius, aufmass=0.0):
    """(Ø von, Ø bis) des Lochs, das an der Eintauchstelle der Nut vorgebohrt werden darf: so
    breit wie die Nut ohne Aufmaß, bis VORBOHREN_SCHMALER schmaler – nie schmaler als der Fräser
    (die Vollnut: der Fräser selbst)."""
    breite = 2.0 * nut.radius - 2.0 * max(aufmass, 0.0)
    durchmesser = 2.0 * fraeser_radius
    return max(durchmesser, breite - VORBOHREN_SCHMALER), max(durchmesser, breite)


def _gebohrt(stand, p, radius, z_ende):
    """Steht im Kreis `radius` um `p` bis zum Grund `z_ende` nichts mehr – vorgebohrt?"""
    if stand is None:
        return False
    return stand.hoechste_bei(p[0], p[1], radius) <= z_ende + MATERIAL_SPIEL


def _gebohrte_lagen(punkte, nut, w, r_l, oben, z_ende, uhr, p, vollnut):
    """Die Lagen einer geschlossenen geraden Nut, die an `p` vorgebohrt ist: je Lage im Loch
    senkrecht hinab – keine Helix, keine Rampe –, die Vollnut geradeaus bis ans Ende, die breite
    unten einmal rundum (der Rest um das Loch) und die Bögen von `p` in beide Richtungen; die
    nächste Lage durch die freie Nut zurück an `p`. Gibt (Länge, Lagen, Bögen, das Ende, an dem
    sie aufhört) zurück."""
    R = w.fraeser_radius
    ap = _vollnut_ap(w) if vollnut else (w.zustellung if w.zustellung > GLEICH else 2 * R)
    if w.schneidenlaenge > 0:
        ap = min(ap, w.schneidenlaenge)
    anteil = _vollnut_anteil(w) if vollnut else 1.0
    tiefe = oben - z_ende
    anzahl = max(1, int(math.ceil(tiefe / ap - 1e-9)))
    schritt = _bogenschritt(r_l, R, min(max(w.zeilenabstand, MIN_SCHRITT), R)) if not vollnut else 0
    drehung = -1.0 if uhr else 1.0
    seite = -drehung  # wie in _boegen: Gleichlauf beginnt an der Wand rechts der Fahrt
    laufe = [
        (_richtung(p, ziel), math.hypot(ziel[0] - p[0], ziel[1] - p[1]), ziel)
        for ziel in (nut.b, nut.a)
        if math.hypot(ziel[0] - p[0], ziel[1] - p[1]) > GLEICH
    ]
    weg = 0.0
    boegen = 0
    ende = p
    z_vorher = oben
    for lage in range(1, anzahl + 1):
        z = oben - tiefe * lage / anzahl
        if lage > 1:  # durch die freie Nut zurück an das Loch
            weg += _hin(punkte, p[0], p[1], z_vorher, anteil=RUECKWEG)
        hinab = bn.Punkt(False, float(p[0]), float(p[1]), float(z), True)  # im Loch hinab
        weg += bn.weg(punkte[-1], hinab)
        punkte.append(hinab)
        for nummer, (u, laenge, ziel) in enumerate(laufe):
            if vollnut:
                if nummer:
                    weg += _hin(punkte, p[0], p[1], z, anteil=RUECKWEG)
                weg += _hin(punkte, ziel[0], ziel[1], z, anteil=anteil)
            else:
                wand = math.atan2(u[1], u[0]) + seite * math.pi / 2
                ort = (p[0] + r_l * math.cos(wand), p[1] + r_l * math.sin(wand))
                weg += _hin(punkte, ort[0], ort[1], z, anteil=RUECKWEG if nummer else 1.0)
                if not nummer:  # unten einmal rundum: der Rest um das Loch
                    weg += _bogen(punkte, p, r_l, wand, wand + drehung * 2 * math.pi, z, z, uhr)
                stueck, n = _boegen(
                    punkte, p, u, r_l, R, schritt, laenge, z, uhr, s_anfang=0.0, wellen=w.wellen
                )
                weg += stueck
                boegen += n
            ende = ziel
        z_vorher = z
    return weg, anzahl, boegen, ende


def _nut(punkte, nut, w, stand=None, bei=None, eintauchen=None):
    """Eine Nut: in Bögen oder als Vollnut, dann rundum. Gibt (Länge, Lagen, Bögen, vollnut,
    z_min) zurück; (0, 0, 0, False, inf), wenn über ihr nichts steht. `stand`: der
    Materialstand (materialstand) – die Lagen beginnen dann, wo in der Nut noch Material ist.
    `bei`: die Eintauchstelle (Anteil von A nach B) – die geschlossene Nut taucht in jeder Lage
    dort ein; die Vollnut beginnt ihre Rampe am Ende, das ihr am nächsten liegt. Ist dort laut
    `stand` vorgebohrt, taucht sie senkrecht ins Loch (_gebohrte_lagen). `eintauchen`: eine
    Liste, in die die Stelle kommt (Nutbahn.eintauchen)."""
    eintauchen = [] if eintauchen is None else eintauchen
    R = w.fraeser_radius
    aufmass = max(w.aufmass, 0.0)
    z_ende = nut.z_unten - max(w.tiefer, 0.0) if nut.durch else nut.z_unten
    for offen, frei in (("offen_a", nut.frei_a), ("offen_b", nut.frei_b)):
        # Draußen hinab und die Bögen reichen 2R + FREI_VOR hinter das Ende: Steht dort das
        # Teil (die Gegenwand einer schmalen Quernut), gilt das Ende als geschlossen – dann
        # reicht der Fräser r dahinter; näher geht es nicht ohne Schnitt ins Teil. Bis 0.367.0
        # wurde hinter dem Ende nur 0,5 mm weit geprüft: An einer T-Kreuzung (Stichnut in eine
        # 4 mm breite Quernut) stand die Achse beim Eilgang hinab in der Gegenwand, mit
        # Materialstand ging der Vorschub 3 bis 5,5 mm ins Teil (Sicherheitsprüfung,
        # nachgestellt am 2026-11-13; so seit 2026-10-01).
        if getattr(nut, offen) and frei < 2.0 * R + FREI_VOR:
            if frei < nut.radius - GLEICH:
                raise ValueError(tr("nt.fehler.ende_zu_nah"))
            nut = replace(nut, **{offen: False})
    if nut.offen and stand is not None:
        nut = _offen_im_stand(nut, w, stand, z_ende)
    art = verfahren(nut, R, aufmass)
    breite = einheiten.text(2 * nut.radius, einheiten.LAENGE)
    if art == "zu_schmal":
        fraeser = einheiten.text(2 * R, einheiten.LAENGE)
        raise ValueError(tr("nt.fehler.zu_schmal", breite=breite, fraeser=fraeser))
    if art == "zu_breit":
        raise ValueError(tr("nt.fehler.zu_breit", breite=breite))
    # Die Mitte des Fräsers an der Wand (um den Schlichtrest davor)
    r_w = max(nut.radius - R - max(w.schlichtrest, 0.0), 0.0)
    r_l = nut.radius - R - aufmass  # … auf den Bögen
    # Nur schlichten: Die Nut ist geräumt – der Materialstand sähe über dem Grund nichts mehr;
    # die Wände reichen bis zu ihrer Oberkante.
    oben = min(w.oben, nut.z_oben) if w.nur_schlichten else _oben(nut, w, stand, z_ende)
    if oben <= z_ende + GLEICH:
        return 0.0, 0, 0, False, math.inf
    if nut.bogen is not None:
        return _bogennut_bahn(punkte, nut, w, oben)
    uhr = not w.gleichlauf  # Gleichlauf in der Nut: gegen den Uhrzeigersinn (G3)
    vollnut = art == "vollnut"
    knapp = min(w.sicher, oben + w.sicherheit)
    if w.nur_schlichten:
        return _nur_schlichten(punkte, nut, w, r_w, oben, z_ende, uhr, knapp)
    if nut.offen:
        start = nut.a if nut.offen_a else nut.b
        punkte.append(bn.Punkt(True, start[0], start[1], w.sicher))
        weg, lagen, boegen, _ende = _offene_lagen(
            punkte, nut, w, vollnut, r_l, oben, z_ende, uhr, knapp
        )
        # Die Vollnut fährt die Wand rundum immer (sie lässt mehr als das Aufmaß stehen) – ohne
        # Schlichtgang nur bis aufs Aufmaß, für „Schlichten danach“; bleibt dann nichts (die Nut
        # kaum breiter als der Fräser), kein Pass (Gegenleser zu P-41: einer auf r 0).
        r_s = r_w if w.schlichten else max(r_l, 0.0)
        if r_s > GLEICH and (w.schlichten or vollnut):
            weg += _offen_schlichten(punkte, nut, w, r_s, oben, z_ende, uhr, knapp)
        letzter = punkte[-1]
        punkte.append(bn.Punkt(True, letzter.x, letzter.y, w.sicher))
        return weg, (1 if vollnut else lagen), boegen, vollnut, z_ende
    if vollnut and bei is not None and bei > 0.5:
        nut = replace(nut, a=nut.b, b=nut.a)  # die Rampe beginnt am Ende bei der Stelle
    # Wo sie eintaucht – und ist dort schon vorgebohrt (das Loch im Materialstand)?
    p = stelle(nut, bei) if bei is not None and not vollnut else nut.a
    d_von, d_bis = loch_masse(nut, R, aufmass)
    gebohrt = _gebohrt(stand, p, max(R, r_l + R - VORBOHREN_SCHMALER / 2.0) - 0.05, z_ende)
    eintauchen.append((float(p[0]), float(p[1]), float(z_ende), d_von, d_bis, gebohrt))
    if gebohrt:
        punkte.append(bn.Punkt(True, p[0], p[1], w.sicher))
        punkte.append(bn.Punkt(True, p[0], p[1], knapp))
        punkte.append(bn.Punkt(False, p[0], p[1], oben, True))
        weg = bn.weg(punkte[-2], punkte[-1])
        stueck, lagen, boegen, ende = _gebohrte_lagen(
            punkte, nut, w, r_l, oben, z_ende, uhr, p, vollnut
        )
        weg += stueck
        r_s = r_w if w.schlichten else max(r_l, 0.0)
        if r_s > GLEICH and (w.schlichten or vollnut):
            weg += _schlichten(punkte, nut, w, r_s, oben, z_ende, ende, uhr)
        letzter = punkte[-1]
        punkte.append(bn.Punkt(True, letzter.x, letzter.y, w.sicher))
        return weg, (1 if vollnut else lagen), boegen, vollnut, z_ende
    helix = vollnut and mit_helix(nut, R, aufmass)
    if helix:  # auf dem Kreis um A, zur Nut hin
        ux, uy = _richtung(nut.a, nut.b)
        start = (nut.a[0] + r_l * ux, nut.a[1] + r_l * uy)
    elif vollnut:
        start = nut.a
    else:
        ux, uy = _richtung(nut.a, nut.b)
        mitte = stelle(nut, bei) if bei is not None else nut.a
        start = (mitte[0] - r_l * ux, mitte[1] - r_l * uy)  # hinten am Kreis um die Stelle
    punkte.append(bn.Punkt(True, start[0], start[1], w.sicher))
    punkte.append(bn.Punkt(True, start[0], start[1], knapp))
    punkte.append(bn.Punkt(False, start[0], start[1], oben, True))
    weg = bn.weg(punkte[-2], punkte[-1])
    if helix:  # zählt wie jede Vollnut als eine Lage (wie die offene, _offene_lagen)
        stueck, _lagen, ende = _vollnut_helix(punkte, nut, w, r_l, oben, z_ende, uhr)
        lagen, boegen = 1, 0
    elif vollnut:
        stueck, ende = _vollnut(punkte, nut, w, oben, z_ende)
        lagen, boegen = 1, 0
    else:
        stueck, lagen, boegen, ende = _geschlossene_lagen(
            punkte, nut, w, r_l, oben, z_ende, uhr, bei
        )
    weg += stueck
    r_s = r_w if w.schlichten else max(r_l, 0.0)  # die Vollnut: ohne Schlichtgang bis aufs Aufmaß
    if r_s > GLEICH and (w.schlichten or vollnut):
        weg += _schlichten(punkte, nut, w, r_s, oben, z_ende, ende, uhr)
    letzter = punkte[-1]
    punkte.append(bn.Punkt(True, letzter.x, letzter.y, w.sicher))
    return weg, lagen, boegen, vollnut, z_ende


def _nur_schlichten(punkte, nut, w, r_w, oben, z_ende, uhr, knapp):
    """Nur die Wände der geräumten geraden Nut auf Maß (Nutwerte.nur_schlichten): offen von
    außen hinein und heraus (_offen_schlichten), geschlossen in der Mitte des Endes A hinab
    (dort ist Luft) und rundum (_schlichten). Gibt zurück wie _nut()."""
    if nut.offen:
        start = nut.a if nut.offen_a else nut.b
        punkte.append(bn.Punkt(True, start[0], start[1], w.sicher))
        weg = _offen_schlichten(punkte, nut, w, r_w, oben, z_ende, uhr, knapp)
    else:
        a = nut.a
        punkte.append(bn.Punkt(True, a[0], a[1], w.sicher))
        if w.kern_frei:
            erster = _zuege(nut, w, oben, z_ende)[0]
            punkte.append(bn.Punkt(True, a[0], a[1], min(knapp, erster + w.sicherheit)))
            weg = 0.0
        else:
            punkte.append(bn.Punkt(True, a[0], a[1], knapp))
            punkte.append(bn.Punkt(False, a[0], a[1], oben, True))
            weg = bn.weg(punkte[-2], punkte[-1])
        weg += _schlichten(punkte, nut, w, r_w, oben, z_ende, a, uhr)
    letzter = punkte[-1]
    punkte.append(bn.Punkt(True, letzter.x, letzter.y, w.sicher))
    return weg, 1, 0, False, z_ende


def _bogennut_bahn(punkte, nut, w, oben):
    """Die Bogennut (Nut.bogen): gerechnet wie eine gerade Nut so lang wie ihre Mittellinie
    (_nut) – offen: D-Bögen von außen auf voller Tiefe (Manuel, 2026-10-16: „die offene nut kann
    man volle tiefe mit D's abarbeiten“); steht hinter einem Ende noch Rohteil
    (_offen_im_stand), dort wie geschlossen mit der Helix –, dann auf den Bogen gelegt
    (_auf_den_bogen). Die Lagen beginnen bei `oben` (_oben, mit dem Materialstand). Außen an der
    Nut rücken die Bögen um (r_m + r) / r_m weiter vor als auf der Mittellinie: Der Schritt ist
    um so viel kleiner, damit die Last nirgends über der der geraden Nut liegt. Gibt zurück wie
    _nut()."""
    r_m = nut.bogen[2]
    gerade = replace(nut, a=(0.0, 0.0), b=(nut.laenge, 0.0), bogen=None)
    w_gerade = replace(w, oben=oben, zeilenabstand=w.zeilenabstand * r_m / (r_m + nut.radius))
    eigene = []
    if nut.ring:
        _weg, lagen, boegen, vollnut, z_min = _ring_gestreckt(eigene, gerade, w_gerade, oben)
    else:
        _weg, lagen, boegen, vollnut, z_min = _nut(eigene, gerade, w_gerade)
    neu = _auf_den_bogen(eigene, nut)
    weg = sum(bn.weg(a, b) for a, b in zip(neu, neu[1:], strict=False) if not b.eilgang)
    punkte.extend(neu)
    return weg, lagen, boegen, vollnut, z_min


def _ring_gestreckt(punkte, nut, w, oben):
    """Die Ringnut gestreckt (A bei s 0, eine Runde ist nut.laenge lang; _auf_den_bogen legt sie
    auf den Kreis, s über eine Runde hinaus liegt wieder vorn): in Bögen (_ring_lagen) oder in
    voller Breite (_ring_vollnut), dann – mit Schlichtgang, oder als Vollnut bis aufs Aufmaß –
    beide Wände (_ring_schlichten). Gibt zurück wie _nut()."""
    R = w.fraeser_radius
    aufmass = max(w.aufmass, 0.0)
    z_ende = nut.z_unten - max(w.tiefer, 0.0) if nut.durch else nut.z_unten
    runde = nut.laenge
    r_w = max(nut.radius - R - max(w.schlichtrest, 0.0), 0.0)
    r_l = nut.radius - R - aufmass
    vollnut = verfahren(nut, R, aufmass) == "vollnut"
    uhr = not w.gleichlauf
    knapp = min(w.sicher, oben + w.sicherheit)
    if w.nur_schlichten:
        # Die Nut ist geräumt: auf der Mittellinie hinab, beide Wände auf Maß.
        punkte.append(bn.Punkt(True, 0.0, 0.0, w.sicher))
        punkte.append(bn.Punkt(True, 0.0, 0.0, knapp))
        punkte.append(bn.Punkt(False, 0.0, 0.0, z_ende, True))
        weg = bn.weg(punkte[-2], punkte[-1])
        weg += _ring_schlichten(punkte, nut, w, r_w, oben, z_ende, 0.0, uhr)
        letzter = punkte[-1]
        punkte.append(bn.Punkt(True, letzter.x, letzter.y, w.sicher))
        return weg, 1, 0, False, z_ende
    start = (0.0, 0.0) if vollnut else (-r_l, 0.0)  # die Wendel auf der Mittellinie, die Helix
    punkte.append(bn.Punkt(True, start[0], start[1], w.sicher))
    punkte.append(bn.Punkt(True, start[0], start[1], knapp))
    punkte.append(bn.Punkt(False, start[0], start[1], oben, True))
    weg = bn.weg(punkte[-2], punkte[-1])
    if vollnut:
        stueck, s_ende = _ring_vollnut(punkte, runde, w, oben, z_ende)
        lagen, boegen = 1, 0
    else:
        stueck, lagen, boegen = _ring_lagen(punkte, runde, w, r_l, oben, z_ende, uhr)
        s_ende = punkte[-1].x
    weg += stueck
    r_s = r_w if w.schlichten else max(r_l, 0.0)  # die Vollnut: ohne Schlichtgang bis aufs Aufmaß
    if r_s > GLEICH and (w.schlichten or vollnut):
        weg += _hin(punkte, s_ende, 0.0, punkte[-1].z)  # in der geräumten Nut auf die Mitte
        weg += _ring_schlichten(punkte, nut, w, r_s, oben, z_ende, s_ende, uhr)
    letzter = punkte[-1]
    punkte.append(bn.Punkt(True, letzter.x, letzter.y, w.sicher))
    return weg, lagen, boegen, vollnut, z_ende


def _ring_lagen(punkte, runde, w, r_l, oben, z_ende, uhr):
    """Die Lagen der Ringnut in Bögen, gestreckt: je Lage an derselben Stelle (s = Lage · Runde)
    die Helix hinab, unten rundum und an die Wand, an der die Bögen beginnen, dann die Bögen
    (_boegen) einmal herum bis an den Kreis der Helix (Runde − R: an den Wänden hat die Helix dort
    schon geräumt). Zur nächsten Lage durch die geräumte Nut an den Kreis der nächsten Helix.
    Beginnt hinten am Kreis um A (der Punkt davor liegt dort). Gibt (Länge, Lagen, Bögen)
    zurück."""
    R = w.fraeser_radius
    ap = w.zustellung if w.zustellung > GLEICH else 2 * R
    if w.schneidenlaenge > 0:
        ap = min(ap, w.schneidenlaenge)
    tiefe = oben - z_ende
    anzahl = max(1, int(math.ceil(tiefe / ap - 1e-9)))
    schritt = _bogenschritt(r_l, R, min(max(w.zeilenabstand, MIN_SCHRITT), R))
    drehung = -1.0 if uhr else 1.0
    seite = -drehung  # wie in _boegen: Gleichlauf beginnt an der Wand rechts der Fahrt
    wand = seite * math.pi / 2
    steigung = max(
        2 * math.pi * r_l * math.tan(math.radians(max(w.eintauchwinkel, 0.1))), MIN_STEIGUNG
    )
    weg = 0.0
    boegen = 0
    z_vorher = oben
    for lage in range(anzahl):
        z = oben - tiefe * (lage + 1) / anzahl
        mitte = (lage * runde, 0.0)
        if lage:  # durch die geräumte Nut hinten an den Kreis der nächsten Helix
            weg += _hin(punkte, mitte[0] - r_l, 0.0, z_vorher, anteil=RUECKWEG)
        jetzt = punkte[-1]
        winkel = math.atan2(jetzt.y - mitte[1], jetzt.x - mitte[0])
        umlaeufe = max(1, int(math.ceil((z_vorher - z) / steigung - 1e-9)))
        ende = winkel + drehung * 2 * math.pi * umlaeufe
        weg += _bogen(punkte, mitte, r_l, winkel, ende, z_vorher, z, uhr)
        rest = (drehung * (wand - winkel)) % (2 * math.pi)
        weg += _bogen(punkte, mitte, r_l, ende, ende + drehung * (2 * math.pi + rest), z, z, uhr)
        stueck, n = _boegen(
            punkte,
            mitte,
            (1.0, 0.0),
            r_l,
            R,
            schritt,
            max(runde - R, schritt),
            z,
            uhr,
            s_anfang=0.0,
            wellen=w.wellen,
        )
        weg += stueck
        boegen += n
        z_vorher = z
    return weg, anzahl, boegen


def _ring_vollnut(punkte, runde, w, oben, z_ende):
    """Die Ringnut in voller Breite, gestreckt: längs der Mittellinie in einer Wendel hinab – je
    Runde höchstens so tief, wie die Vollnut schneiden darf (_vollnut_ap) und der Eintauchwinkel
    erlaubt –, unten eine Runde eben. Kein Zickzack und keine Umkehr: Die Runde schließt sich.
    Beginnt auf der Mittellinie bei s 0. Gibt (Länge, s am Ende) zurück."""
    ap = _vollnut_ap(w)
    anteil = _vollnut_anteil(w)
    je_runde = min(ap, max(runde * math.tan(math.radians(max(w.eintauchwinkel, 0.1))), MIN_RAMPE))
    s, z = 0.0, oben
    weg = 0.0
    while z > z_ende + GLEICH:
        tiefer = min(je_runde, z - z_ende)
        s += runde * tiefer / je_runde
        z -= tiefer
        weg += _hin(punkte, s, 0.0, z, anteil=anteil)
    s += runde
    weg += _hin(punkte, s, 0.0, z_ende, anteil=anteil)
    return weg, s


def _ring_schlichten(punkte, nut, w, r_s, oben, z_ende, s, uhr):
    """Beide Wände der Ringnut je einmal rundum, die Mitte des Fräsers r_s neben der Mittellinie
    – gestreckt: Die äußere liegt rechts der Fahrt nach +s (_auf_den_bogen), im Gleichlauf fährt
    er sie nach +s, die innere (den Bund) nach −s; im Gegenlauf andersherum. Je Wand aus der
    Mitte im Halbkreis an die Wand, eine Runde, im Halbkreis zurück; in Zügen von höchstens der
    Schneidenlänge, von oben. Beginnt auf der Mittellinie bei s. Gibt die Länge zurück."""
    runde = nut.laenge
    hoehe = min(oben, nut.z_oben) - z_ende
    anzahl = 1
    if 0 < w.schneidenlaenge < hoehe - GLEICH:
        anzahl = max(1, int(math.ceil(hoehe / w.schneidenlaenge - 1e-9)))
    fahrt = -1.0 if uhr else 1.0  # so fährt er die äußere Wand
    weg = 0.0
    for i in range(1, anzahl + 1):
        z = min(oben, nut.z_oben) - hoehe * i / anzahl
        weg += _hin(punkte, s, 0.0, z)
        for q, richtung in ((-r_s, fahrt), (r_s, -fahrt)):
            mitte = (s, q / 2.0, uhr)
            weg += _hin(punkte, s, q, z, bogen=mitte)  # im Halbkreis an die Wand
            s += richtung * runde
            weg += _hin(punkte, s, q, z)  # die Runde
            weg += _hin(punkte, s, 0.0, z, bogen=(s, q / 2.0, uhr))  # im Halbkreis zurück
    return weg


def _hinter_dem_ende(nut, ende, s, q):
    """Die Stelle (x, y) `s` mm hinter dem Ende `ende` (A oder B), `q` quer zur Mittellinie –
    bei der Bogennut längs ihres Bogens weiter."""
    if nut.bogen is not None:
        mx, my, r_m, w_a, w_b = nut.bogen
        nach_b = 1.0 if w_b >= w_a else -1.0
        winkel = w_a - nach_b * s / r_m if ende == nut.a else w_b + nach_b * s / r_m
        return mx + (r_m + q) * math.cos(winkel), my + (r_m + q) * math.sin(winkel)
    anderes = nut.b if ende == nut.a else nut.a
    ux, uy = _richtung(anderes, ende)
    return ende[0] + ux * s - uy * q, ende[1] + uy * s + ux * q


def _offen_im_stand(nut, w, stand, z_ende):
    """Die Nut mit den Enden, hinter denen auch im Materialstand Luft ist. Ein offenes Ende liegt
    am Rand des Teils; draußen davor fährt der Fräser im Eilgang hinab (_vor_dem_ende). Steht
    dort, wo er hinabfährt, noch Rohteil über dem Grund – am C-Ring ist der Schlitz noch nicht
    gefräst –, führe er im Eilgang ins Material. Dann gilt das Ende als geschlossen: hinein mit
    der Helix. Ein schmaler Rand des Rohteils zwischen Ende und Fräser (bis FREI_VOR) stört nicht:
    Den nehmen die ersten Bögen mit."""
    R = w.fraeser_radius
    # Eine Zelle des Rasters weniger: Die Zelle auf der Kante eines Aufmaßes von FREI_VOR zählte
    # sonst als Material – eine Nut quer durch den Klotz (1 mm Aufmaß) galt so als geschlossen
    # und „zu breit“ (szenario_nut_durch, seit P-2026-10-16-07).
    pruefen = max(R - float(getattr(stand, "schritt", 0.0) or 0.0), 0.0)
    neu = {}
    for ende, schluessel in ((nut.a, "offen_a"), (nut.b, "offen_b")):
        if not getattr(nut, schluessel):
            continue
        x, y = _hinter_dem_ende(nut, ende, R + FREI_VOR, 0.0)
        if stand.hoechste_bei(x, y, pruefen) > z_ende + MATERIAL_SPIEL:
            neu[schluessel] = False
    return replace(nut, **neu) if neu else nut


def _auf_den_bogen(punkte, nut):
    """Die Bahn einer gestreckten Nut (A bei (0, 0), B bei (L, 0)) auf den Bogen der Bogennut
    gelegt: x längs der Mittellinie, y quer (links der Fahrt von A nach B). Im Vorschub in Stücken
    von höchstens BOGEN_STUECK – Bögen der gestreckten Bahn dazu aufgeteilt –, Eilgänge nur mit
    ihren Enden (sie liegen über dem Material oder draußen). Die Abbildung erhält den Drehsinn:
    Gleichlauf bleibt Gleichlauf."""
    mx, my, r_m, w_a, w_b = nut.bogen
    richtung = 1.0 if w_b >= w_a else -1.0

    def ort(s, q):
        winkel = w_a + richtung * s / r_m
        rho = r_m - richtung * q
        return mx + rho * math.cos(winkel), my + rho * math.sin(winkel)

    ergebnis = []
    vorher = None
    for p in punkte:
        if p.eilgang and vorher is not None and abs(p.x - vorher.x) > GLEICH:
            # Längs der Nut auch im Eilgang auf dem Bogen (5°-Sehnen): als Gerade wäre er eine
            # Sehne quer über die Mitte – dort gilt „knapp“ nicht. An einer halben Scheibe mit
            # Nabe (r 8, 15 mm höher) lief der Eilgang zwischen zwei Lagen 3,5 mm durch die Nabe
            # (Sicherheitsprüfung, nachgestellt am 2026-11-13; so seit 2026-10-16).
            anzahl = max(1, int(math.ceil(abs(p.x - vorher.x) / (r_m * math.radians(5.0)))))
            for i in range(1, anzahl):
                t = i / anzahl
                x, y = ort(vorher.x + (p.x - vorher.x) * t, vorher.y + (p.y - vorher.y) * t)
                ergebnis.append(bn.Punkt(True, x, y, vorher.z + (p.z - vorher.z) * t))
        if vorher is None or p.eilgang:
            x, y = ort(p.x, p.y)
            ergebnis.append(replace(p, x=x, y=y, bogen=None))
            vorher = p
            continue
        if p.bogen is not None:
            cx, cy, uhr = p.bogen
            r = math.hypot(vorher.x - cx, vorher.y - cy)
            w0 = math.atan2(vorher.y - cy, vorher.x - cx)
            w1 = math.atan2(p.y - cy, p.x - cx)
            if uhr and w1 > w0:
                w1 -= 2.0 * math.pi
            elif not uhr and w1 < w0:
                w1 += 2.0 * math.pi
            anzahl = max(1, int(math.ceil(abs(w1 - w0) * r / BOGEN_STUECK)))
            stellen = [
                (cx + r * math.cos(w0 + (w1 - w0) * i / anzahl),
                 cy + r * math.sin(w0 + (w1 - w0) * i / anzahl))
                for i in range(1, anzahl + 1)
            ]  # fmt: skip
        else:
            laenge = math.hypot(p.x - vorher.x, p.y - vorher.y)
            anzahl = max(1, int(math.ceil(laenge / BOGEN_STUECK)))
            stellen = [
                (vorher.x + (p.x - vorher.x) * i / anzahl, vorher.y + (p.y - vorher.y) * i / anzahl)
                for i in range(1, anzahl + 1)
            ]
        for i, (sx, sy) in enumerate(stellen, 1):
            x, y = ort(sx, sy)
            z = vorher.z + (p.z - vorher.z) * i / anzahl
            ergebnis.append(bn.Punkt(False, x, y, z, p.eintauchen, None, p.anteil))
        vorher = p
    return ergebnis


def _maske_um(stand, nut, abstand):
    """Die Zellen des Materialstands höchstens `abstand` von der Mittellinie – bei der Bogennut
    aus Sehnen von höchstens 5° (bei r 22,5 weicht die Sehne 0,02 mm ab)."""
    if nut.bogen is None:
        return stand.maske_um(nut.a, nut.b, abstand)
    mx, my, r_m, w_a, w_b = nut.bogen
    anzahl = max(1, int(math.ceil(abs(w_b - w_a) / math.radians(5.0))))
    stellen = [
        (mx + r_m * math.cos(w_a + (w_b - w_a) * i / anzahl),
         my + r_m * math.sin(w_a + (w_b - w_a) * i / anzahl))
        for i in range(anzahl + 1)
    ]  # fmt: skip
    maske = None
    for p, q in zip(stellen, stellen[1:], strict=False):
        m = stand.maske_um(p, q, abstand)
        maske = m if maske is None else (maske | m)
    return maske


def planen(werte, liste, stand=None):
    """Die Bahn „Nut“ (Nutbahn) für die Nuten `liste` ([Nut]) mit den Werten `werte`.
    `stand`: der Materialstand vor der Nut (W-012) – jede Nut beginnt dann, wo in ihr noch
    Material steht, und die Bahn sagt, was noch zu tun ist. ValueError mit einem Satz, wenn es
    nicht geht."""
    w = werte
    if w.fraeser_radius <= 0:
        raise ValueError(tr("nt.fehler.form"))
    if w.zustellung <= 0 or w.zeilenabstand <= 0:
        raise ValueError(tr("nt.fehler.werte"))
    if not liste:
        raise ValueError(tr("nt.fehler.keine"))
    # Die kürzeste Reihenfolge: immer zur nächsten.
    offen = list(liste)
    folge = []
    ort = offen[0].a
    while offen:
        naechste = min(offen, key=lambda n: math.hypot(n.a[0] - ort[0], n.a[1] - ort[1]))
        offen.remove(naechste)
        folge.append(naechste)
        ort = naechste.b
    punkte = []
    laenge = 0.0
    lagen = boegen = vollnut = gefraest = 0
    z_min = math.inf
    noch = weg = 0.0
    davor = []
    stellen = []
    eintauchen = []
    for nut in folge:
        if stand is not None:
            maske = _maske_um(stand, nut, nut.radius)
            grund = nut.z_unten - max(w.tiefer, 0.0) if nut.durch else nut.z_unten
            n_noch, n_weg = stand.volumen(maske, grund)
            noch += n_noch
            weg += n_weg
            davor += [name for name in stand.wer(maske) if name not in davor]
        bei, vorgeschlagen = _bei(nut, w, stand)
        if not nut.offen and not nut.ring:
            stellen.append((schluessel(nut), bei, vorgeschlagen, nut.a, nut.b))
        stueck, n_lagen, n_boegen, ist_voll, z = _nut(punkte, nut, w, stand, bei, eintauchen)
        if not n_lagen:
            continue
        gefraest += 1
        laenge += stueck
        lagen += n_lagen
        boegen += n_boegen
        vollnut += int(ist_voll)
        z_min = min(z_min, z)
    if not gefraest:
        if davor:
            from . import materialstand as mst  # erst hier: es bringt den Job mit

            raise mst.schon_weg(davor)
        raise ValueError(tr("nt.fehler.nichts"))
    zeit = bn.zeit(punkte, w.vorschub if w.vorschub > 0 else 1000.0, w.eintauchen or None)
    return Nutbahn(
        punkte,
        gefraest,
        lagen,
        boegen,
        vollnut,
        z_min,
        laenge,
        zeit,
        noch,
        weg,
        davor,
        stellen,
        eintauchen,
    )


def _bei(nut, w, stand):
    """(Anteil oder None, vorgeschlagen?) – die gewählte Eintauchstelle der Nut, sonst der
    Vorschlag; offene Nuten tauchen draußen ein (None)."""
    if nut.offen or nut.ring:  # die Ringnut taucht an ihrer Stelle ein (+X, _ring_am_grund)
        return None, True
    gewaehlt = (w.eintauchen_bei or {}).get(schluessel(nut))
    if gewaehlt is not None:
        return min(1.0, max(0.0, float(gewaehlt))), False
    aufmass = max(w.aufmass, 0.0)
    r_l = nut.radius - w.fraeser_radius - aufmass
    return vorschlag_bei(nut, w, stand, max(r_l, 0.0)), True
