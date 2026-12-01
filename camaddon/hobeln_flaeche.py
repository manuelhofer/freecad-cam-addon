# SPDX-License-Identifier: LGPL-2.1-or-later
"""Eine Fläche hobeln – eine Dichtfläche, über eine Skizze gewählt (Manuel, 2026-12-01: „dass man
eine Skizze zeichnet und dann sagt, okay, die Skizze auswählt und dann bearbeiten drückt und dann
als Hobeln sozusagen schon dasteht. Und natürlich sollte sie umlaufend sein … auf der Fläche sind
jetzt natürlich da erstmal 2 Zehntel Aufmaß. Wo die Skizze drauf liegt, ist das mal eine
Fertigfläche.“).

Die Skizze liegt auf einer waagrechten Fläche des Teils, der Fertigfläche. Was sie umschließt
(mit Löchern: ein Band, etwa der Ring einer Dichtung) hobelt die Klinge auf das Maß der Fläche; das
Fräsen davor lässt dort den Rest (hobeln.REST) stehen.

Der Weg wie bei der Dichtnut (Manuel, 2026-12-01, Frage 1: umlaufend): außen anfangen, Spur für
Spur nach innen, jede ganz hinab, immer dieselbe Richtung, Eintauchen auf der längsten Geraden. Eine
Spur ist die Kontur der Skizze um den Abstand d nach innen versetzt, ihre Ecken nicht enger als der
Radius, den die Klinge fährt (hobeln_bahn._eckradius) – so weit, bis nichts mehr Platz hat; ist in
der Mitte noch etwas offen, ein letzter, schmaler Umlauf mit eben diesem Radius. Die Umläufe selbst
fährt hobeln_bahn.umlaeufe_fahren, wie die der Nut.
"""

import math
from dataclasses import dataclass

from . import hobeln_bahn as hb
from .sprache import tr

EBEN = 1e-6  # so genau muss eine Fläche waagrecht sein
HOEHE_GLEICH = 1e-3  # mm – so genau muss die Skizze auf der Fläche liegen
DRIN = 0.999  # so viel der Skizze muss auf der Fläche liegen
SATZ_GERADE = 0.5  # mm – so dicht wird eine Gerade einer Spur abgetastet
BOGEN_GRAD = 1.0  # ° – so viel dreht die Klinge in einem Bogen höchstens je Satz
SATZ_KURVE = 0.1  # mm – so dicht wird eine andere Kurve abgetastet
RICHTUNG_GLEICH = 1e-7  # rad – so gleich ist die Richtung auf einer Geraden
LUECKE_SCHRITT = 0.25  # mm – so dicht werden Spuren für _luecke abgetastet (Fehler ≤ 0,125)
LETZTER = 0.01
UEBERSTAND = 0.5  # mm – so weit fährt die Klinge über eine Kante ohne Wand hinaus (_rand_frei)  # mm – so weit vor dem Ende rechnet der letzte Umlauf (sonst ist er leer)


@dataclass
class Hobelflaeche:
    name: str  # die Fläche des Teils, auf der die Skizze liegt („Face12“)
    skizze: str  # der Name der Skizze
    z: float  # die Höhe der Fertigfläche
    region: object  # Part.Face – was die Skizze umschließt, in der Höhe z
    # mm – so weit darf die Klinge über die Kanten der Skizze hinaus (UEBERSTAND, wenn dort nichts
    # höher ist als die Fläche – _rand_frei), sonst 0: die Kanten sind Wände
    rand: float = 0.0

    @property
    def flaeche_mm2(self):
        return float(self.region.Area)

    def text(self):
        bb = self.region.BoundBox
        loecher = len(self.region.Wires) - 1
        return tr(
            "hf.text",
            name=self.name,
            skizze=self.skizze,
            a=hb._mm(bb.XLength),
            b=hb._mm(bb.YLength),
            loecher_text=tr("hf.text_loecher", n=loecher) if loecher else "",
        )


def aus_skizze(form, skizze_form, skizze_name=""):
    """Die Hobelfläche (Hobelflaeche) der Skizze `skizze_form` (ihre Form, etwa Sketch.Shape) auf
    dem Teil `form`. ValueError mit einem Satz, wenn es nicht geht: die Skizze offen, nicht
    waagrecht, auf keiner Fläche oder darüber hinaus."""
    import Part

    draehte = [d for d in skizze_form.Wires if d.isClosed()]
    if not draehte:
        raise ValueError(tr("hf.grund.offen", skizze=skizze_name))
    try:
        region = Part.makeFace(draehte, "Part::FaceMakerBullseye")
    except Exception as fehler:  # noqa: BLE001 – OCC: Drähte kreuzen sich o. ä.
        raise ValueError(tr("hf.grund.offen", skizze=skizze_name)) from fehler
    if region.isNull() or region.Area < 1e-6:
        raise ValueError(tr("hf.grund.offen", skizze=skizze_name))
    bb = region.BoundBox
    if bb.ZLength > HOEHE_GLEICH:
        raise ValueError(tr("hf.grund.schraeg", skizze=skizze_name))
    z = 0.5 * (bb.ZMin + bb.ZMax)
    beste, beste_flaeche = None, 0.0
    for i, flaeche in enumerate(form.Faces):
        if not _waagrecht_oben(flaeche) or abs(flaeche.BoundBox.ZMax - z) > HOEHE_GLEICH:
            continue
        gemeinsam = flaeche.common(region).Area
        if gemeinsam > beste_flaeche:
            beste, beste_flaeche = i, gemeinsam
    if beste is None or beste_flaeche < 1e-6:
        raise ValueError(tr("hf.grund.keine_flaeche", skizze=skizze_name, z=hb._mm(z)))
    if beste_flaeche < DRIN * region.Area:
        raise ValueError(tr("hf.grund.darueber", skizze=skizze_name, name=f"Face{beste + 1}"))
    rand = UEBERSTAND if _rand_frei(form, region, z, UEBERSTAND) else 0.0
    return Hobelflaeche(f"Face{beste + 1}", skizze_name, z, region, rand)


def _rand_frei(form, region, z, breite):
    """Ist rund um die Region `region` (auch in ihren Aussparungen) auf `breite` nichts vom Teil
    höher als z? Dann darf die Klinge dort hinaus – neben der Skizze liegt Fertigmaß oder eine
    Vertiefung, keine Wand."""
    import FreeCAD

    try:
        ring = region.makeOffset2D(breite, 0, False, False, False).cut(region)
        if ring.isNull() or ring.Area < 1e-9:
            return False
        darueber = ring.extrude(FreeCAD.Vector(0, 0, 1000.0)).translated(
            FreeCAD.Vector(0, 0, HOEHE_GLEICH)
        )
        return form.common(darueber).Volume < 1e-6
    except Exception:  # noqa: BLE001 – OCC: im Zweifel eine Wand
        return False


def _waagrecht_oben(flaeche):
    """Eine ebene Fläche, deren Normale nach +Z zeigt (Material darunter)?"""
    try:
        if flaeche.Surface.TypeId != "Part::GeomPlane":
            return False
        u0, u1, v0, v1 = flaeche.ParameterRange
        normale = flaeche.normalAt(0.5 * (u0 + u1), 0.5 * (v0 + v1))
    except Exception:  # noqa: BLE001
        return False
    return normale.z > 1.0 - EBEN


def _versetzt(region, d, radius):
    """Die Drähte der Region `region` um `d` nach innen versetzt, keine Ecke enger als `radius`:
    um d + radius hinein, um radius wieder hinaus. [] wenn nichts mehr Platz hat."""
    try:
        innen = region.makeOffset2D(-(d + radius), 0, False, False, False)
        if innen.isNull() or innen.Area < 1e-9:
            return []
        zurueck = innen.makeOffset2D(radius, 0, False, False, False)
    except Exception:  # noqa: BLE001 – OCC: nichts mehr übrig
        return []
    if zurueck.isNull() or zurueck.Area < 1e-9:
        return []
    return [d for f in zurueck.Faces for d in f.Wires]


def _innenradius(region, radius, d_von, d_bis):
    """Das größte d in [d_von, d_bis], bei dem _versetzt noch etwas übrig lässt (halbiert)."""
    for _ in range(30):
        if d_bis - d_von < 1e-3:
            break
        mitte = 0.5 * (d_von + d_bis)
        if _versetzt(region, mitte, radius):
            d_von = mitte
        else:
            d_bis = mitte
    return d_von


def _punkte(draht, linksherum):
    """Der geschlossene Draht als [(x, y)] ohne Wiederholung am Ende: Geraden je SATZ_GERADE,
    Bögen je BOGEN_GRAD, andere Kurven je SATZ_KURVE; linksherum (von oben) oder rechtsherum."""
    import Part

    pts = []
    for kante in Part.Wire(draht).OrderedEdges:
        kurve = kante.Curve
        if isinstance(kurve, (Part.Line, Part.LineSegment)):
            anzahl = max(1, int(math.ceil(kante.Length / SATZ_GERADE)))
        elif isinstance(kurve, Part.Circle):
            winkel = kante.Length / max(kurve.Radius, 1e-9)
            anzahl = max(1, int(math.ceil(math.degrees(winkel) / BOGEN_GRAD)))
        else:
            anzahl = max(1, int(math.ceil(kante.Length / SATZ_KURVE)))
        teil = kante.discretize(anzahl + 1)
        if kante.Orientation == "Reversed":  # im Draht andersherum durchlaufen
            teil.reverse()
        pts.extend((float(p.x), float(p.y)) for p in teil[:-1])
    flaeche = 0.5 * sum(
        pts[i - 1][0] * pts[i][1] - pts[i][0] * pts[i - 1][1] for i in range(len(pts))
    )
    if (flaeche > 0) != linksherum:
        pts.reverse()
    # doppelte Punkte (Kanten, die aneinanderstoßen) weg
    rein = [p for i, p in enumerate(pts) if math.dist(p, pts[i - 1]) > 1e-6]
    return rein


def _reihe(pts):
    """[(x, y, Richtung rad)] – die Richtung je Punkt die zum nächsten (auf Geraden genau die der
    Geraden; im Bogen die Sehne, wie die Nut je Satz)."""
    n = len(pts)
    return [
        (x, y, math.atan2(pts[(i + 1) % n][1] - y, pts[(i + 1) % n][0] - x))
        for i, (x, y) in enumerate(pts)
    ]


def _anfang(reihe):
    """(Reihe mit Stelle 0 dort, wo die Klinge ins Material kommt, m, gerade) wie
    hobeln_bahn._anfang: auf dem längsten geraden Stück, die Rampe in der Luft über seine erste
    Hälfte; ohne Gerade an der flachsten Stelle, die Rampe LUFT_BOGEN davor."""
    n = len(reihe)
    lang = [math.dist(reihe[i][:2], reihe[(i + 1) % n][:2]) for i in range(n)]
    gleich = [
        abs((reihe[i][2] - reihe[i - 1][2] + math.pi) % (2 * math.pi) - math.pi) < RICHTUNG_GLEICH
        for i in range(n)
    ]
    # Züge gleicher Richtung: Anfang i, Länge in Sätzen und mm
    start = 0 if all(gleich) else next(i for i in range(n) if not gleich[i])
    beste, beste_mm = None, 0.0
    i = 0
    while i < n:
        a = (start + i) % n
        j, mm = i, lang[a]
        while j + 1 < n and gleich[(start + j + 1) % n]:
            j += 1
            mm += lang[(start + j) % n]
        if mm > beste_mm:
            beste, beste_mm = (a, j - i + 1), mm
        i = j + 1
    if beste is not None and beste_mm >= hb.GERADE_MIN:
        a, saetze = beste
        luft, m = 0.0, 0
        while luft < beste_mm / 2.0 - 1e-9 and m < saetze - 1:
            luft += lang[(a + m) % n]
            m += 1
        c = (a + m) % n
        return reihe[c:] + reihe[:c], m, True
    dreh = [
        abs((reihe[i][2] - reihe[i - 1][2] + math.pi) % (2 * math.pi) - math.pi) for i in range(n)
    ]
    c = min(range(n), key=lambda k: (round(dreh[k] + dreh[(k + 1) % n], 9), k))
    luft_soll = min(hb.LUFT_BOGEN, sum(lang) / 8.0)
    luft, m = 0.0, 0
    while luft < luft_soll - 1e-9 and m < n - 1:
        m += 1
        luft += lang[(c - m) % n]
    return reihe[c:] + reihe[:c], m, False


def _stuetzen(draehte):
    """Die Drähte als numpy-Punkte [(x, y)], je LUECKE_SCHRITT (für _luecke)."""
    import numpy as np

    pts = []
    for d in draehte:
        anzahl = max(8, int(math.ceil(d.Length / LUECKE_SCHRITT)))
        pts.extend((p.x, p.y) for p in d.discretize(anzahl))
    return np.array(pts)


def _luecke(a, b):
    """Wie weit es höchstens von einem Punkt in `a` zum nächsten in `b` ist (numpy [(x, y)])."""
    import numpy as np

    groesste = 0.0
    for i in range(0, len(a), 512):
        teil = a[i : i + 512]
        d = np.hypot(teil[:, None, 0] - b[None, :, 0], teil[:, None, 1] - b[None, :, 1])
        groesste = max(groesste, float(d.min(axis=1).max()))
    return groesste


def spuren(fl, w):
    """[(Reihe, m, gerade)] der Spuren auf der Hobelfläche `fl` mit der Klinge von `w`
    (hobeln_bahn.Hobelwerte), außen zuerst. Eine Spur je Draht eines Versatzes (_versetzt).

    Die erste Spur liegt die halbe Klinge innerhalb der Kante. Jede weitere so weit innen, dass sie
    nirgends weiter als der Spurabstand (Klinge − SPUR_UEBERLAPP) von der vorigen liegt, in beiden
    Richtungen: Ihre Ecken haben alle den Radius der Klinge, an einer rechtwinkligen Ecke lägen zwei
    Spuren im vollen Abstand diagonal √2-mal so weit auseinander – dazwischen bliebe ein Grat
    stehen. Ist die Mitte weiter als die halbe Klinge von der innersten Spur, kommt ein letzter,
    schmaler Umlauf. ValueError, wenn die Klinge nicht hineinpasst."""
    radius = hb._eckradius(w)
    abstand = w.breite * (1.0 - hb.SPUR_UEBERLAPP)
    linksherum = w.rund <= 0  # runde Klinge links: andersherum (wie die Nut)
    bb = fl.region.BoundBox
    d_max = _innenradius(fl.region, radius, 0.0, 0.5 * max(bb.XLength, bb.YLength))
    if d_max <= LETZTER:
        raise ValueError(tr("hf.grund.zu_schmal", b=hb._mm(w.breite), r=hb._mm(radius)))
    d_letzt = d_max - LETZTER
    ebenen = []  # (d, Drähte)
    d = min(w.breite / 2.0, d_letzt)
    draehte = _versetzt(fl.region, d, radius)
    while draehte:
        ebenen.append((d, draehte))
        if d_max + radius <= d + w.breite / 2.0 + 1e-6 or d >= d_letzt - 1e-9:
            break  # die Mitte ist gehobelt
        vorher = _stuetzen(draehte)

        def passt(x, vorher=vorher):
            neu = _versetzt(fl.region, x, radius)
            if not neu:
                return None
            pts = _stuetzen(neu)
            if max(_luecke(vorher, pts), _luecke(pts, vorher)) > abstand + 1e-6:
                return None
            return neu

        x = min(d + abstand, d_letzt)
        neu = passt(x)
        if neu is None:  # näher heran (halbiert), wenigstens ein Zehntel des Abstands
            unten, oben = d + 0.1 * abstand, x
            neu, x_neu = passt(unten), unten
            for _ in range(12):
                if oben - unten < 0.01:
                    break
                mitte = 0.5 * (unten + oben)
                versuch = passt(mitte)
                if versuch is not None:
                    unten, neu, x_neu = mitte, versuch, mitte
                else:
                    oben = mitte
            if neu is None:  # gar nicht näher möglich: wie es kommt
                x_neu = min(d + abstand, d_letzt)
                neu = _versetzt(fl.region, x_neu, radius)
            x = x_neu
        d, draehte = x, neu
    ergebnis = [
        _anfang(_reihe(_punkte(draht, linksherum))) for _d, draehte in ebenen for draht in draehte
    ]
    if not ergebnis:
        raise ValueError(tr("hf.grund.zu_schmal", b=hb._mm(w.breite), r=hb._mm(radius)))
    return ergebnis


def als_nut(fl, rest):
    """Ein Band (die Skizze mit genau einer Aussparung) als Hobelnut (hobeln_bahn.Hobelnut) – von
    außen nach innen Spur neben Spur, die Breite je Stelle anteilig, wie die Dichtnut. Ihre Wände
    sind die Kanten des Bands, um fl.rand hinausgeschoben: Die Nut hält das hintere Ende der Klinge
    in den Bögen von den Wänden fern; ohne Wand dort (_rand_frei) bliebe sonst an der äußeren Kante
    jedes Bogens ein Streifen stehen (am Band 120 × 60 R 10 bis 0,47 mm breit). None ohne genau
    eine Aussparung."""
    if len(fl.region.Wires) != 2:
        return None
    region = fl.region
    if fl.rand > 0:
        try:
            gross = region.makeOffset2D(fl.rand, 0, False, False, False)
            if len(gross.Wires) == 2:
                region = gross
        except Exception:  # noqa: BLE001 – OCC: dann ohne
            region = fl.region
    aussen = region.OuterWire
    innen = next(d for d in region.Wires if not d.isSame(aussen))
    return hb.nut_aus_draehten(
        fl.name, (fl.name,), aussen, innen, fl.z, fl.z + max(float(rest), 0.0)
    )


def planen(fl, w, mit_zeit=True):
    """Die Hobelbahn (hobeln_bahn.Hobelbahn) für die Hobelfläche `fl` mit den Werten `w`: Spuren
    außen zuerst, jede vom Rest (w.rest über der Fläche) ganz hinab auf das Aufmaß.
    ValueError mit einem Satz, wenn es nicht geht."""
    if w.zustellung <= 0 or w.vorschub <= 0:
        raise ValueError(tr("hn.fehler.werte"))
    nut = als_nut(fl, w.rest)
    if nut is not None:
        if nut.grund:
            raise ValueError(nut.grund)
        return hb.planen(nut, w, mit_zeit)
    z_ende = fl.z + max(w.aufmass, 0.0)
    z_oben = max(fl.z + max(w.rest, 0.0), z_ende)
    return hb.umlaeufe_fahren(spuren(fl, w), w, z_ende, z_oben, z_oben, mit_zeit)
