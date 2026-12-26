# SPDX-License-Identifier: LGPL-2.1-or-later
"""5 Achsen simultan, S3: die Flanke (W-015, Spezifikation Strategien 16.3; Manuel, 2026-10-04:
„Ja, so bauen“ – nach dem Versuch an der Tasche mit 10° Formschräge: 0,45 statt 4,26 min).

Eine schräge Wand, deren Fläche aus Geraden besteht – eine Ebene, ein Kegel, ein schräger
Zylinder, eine Regelfläche –, fräst der Mantel eines Schaftfräsers in einem Umlauf: Seine Achse
liegt parallel zur Mantellinie der Wand (der Geraden in ihr), um seinen Radius davor. An einer
Ebene ist die Mantellinie die Fallinie, am Kegel die Linie zur Spitze, an anderen Flächen die
gerade Parameterlinie.

- **Welche Wände** (`ist_wand`): Ebene, Kegel, schräger Zylinder oder eine Fläche mit geraden
  Parameterlinien, die um 0,5° bis 45° von der Senkrechten abweicht – nach oben offen oder
  überhängend (Hinterschnitt) – senkrechte Wände fräst die Kontur, flachere das 3D-Schlichten.
- **Umläufe:** Die unteren Kanten der gewählten Wände hängen sich zu Zügen zusammen; je Zug ein
  Umlauf im Gleichlauf (das Material rechts, M3). Stoßen zwei Wände in einer scharfen Kante
  aneinander (die Normalen mehr als KNICK auseinander), endet der Umlauf dort und beginnt an der
  nächsten Wand neu.
- **Stellen:** an geraden Kanten einer Ebene alle SCHRITT_EBEN (die Achse bleibt), sonst alle
  SCHRITT. Je Stelle die Spitze: der Fuß der Mantellinie plus (Radius + Aufmaß) entlang der
  Normale – die Stirn steht dann nirgends tiefer als der Fuß (sonst wird sie so weit gehoben).
  Würde der Fräser dort in eine andere Fläche des Teils schneiden (eine scharfe Innenecke), fällt
  die Stelle weg – dort bleibt Material, wie bei jedem Schaftfräser.
- **Lagen:** Ist die Wand länger als die Schneide, mehrere Umläufe von oben nach unten.
- **Der Halter:** Mit `halter_pruefen` (die Körper über der Schneide, die dicker sind als sie:
  Halter, ein dicker Schaft) sieht die Bahn, wo er in die Wand führe – in den unteren Lagen liegt
  er dort, wo die Wand weiter oben steht (legros im Forum, 2026-10-10: ein Kegel, der ER16 im
  Kegel; Manuel, 2026-10-11: „es hilft nichts wenn der halter dann in den kegel reinballert“) –
  und wie weit das Werkzeug mindestens herausstehen müsste.
- **An- und Abfahren:** im Eilgang über dem Anfang die Achse entlang hinab, im Eintauchvorschub
  bis ABSTAND vor der Wand, quer an die Wand; am Ende quer weg und die Achse entlang hinauf. Ist
  der Weg die Achse entlang dort nicht frei (unter einem Rand hängt an der Ecke die Nachbarwand
  über), taucht der Fräser an der ersten freien Stelle ein und fährt ABSTAND vor der Wand zurück
  zum Anfang – am Ende ebenso (_zugaenge). Was davon durch die Luft geht, macht flanke_frei
  schnell; dazu die Umläufe im Keil, nie die an der Wand.

Gerechnet in x, y, z des Jobs; je Punkt die Spitze und die Werkzeugachse (von der Spitze weg).
Läuft ohne Oberfläche.
"""

import math
from collections import OrderedDict
from dataclasses import astuple, dataclass, field, replace

import FreeCAD
import numpy as np

from . import shape_caches
from .sprache import tr

NEIGUNG_MIN = 0.5  # Grad – so weit muss eine Wand mindestens von der Senkrechten abweichen
NEIGUNG_MAX = 45.0  # Grad – flacher ist es das 3D-Schlichten
SCHRITT = 0.2  # mm – so dicht liegen die Stellen an gekrümmten Kanten
SCHRITT_EBEN = 2.0  # mm – an geraden Kanten einer Ebene (die Achse bleibt; dazwischen halbiert)
KNICK = 1.0  # Grad – mehr zwischen den Normalen zweier Wände: eine scharfe Kante
ABSTAND = 2.0  # mm – so weit vor der Wand beginnt und endet ein Umlauf
ZUGANG_SPIEL = 0.5  # mm – so viel Luft hat der Fräser beim Ein- und Austauchen (_zugaenge)
ZUGANG_HUB = 1.0  # mm – ab so weit über dem Ende des Eintauchens gilt das Spiel (_hinauf)
GERADE = 1e-4  # mm je mm – so weit darf eine Parameterlinie von der Sehne abweichen
TOLERANZ = 0.002  # mm – so viel näher als der Radius darf eine andere Fläche der Achse kommen
SICHERHEIT = 2.0  # mm über dem Rohteil
HALTER_NETZ = 0.05  # mm – so fein wird das Teil für halter_pruefen vernetzt
HALTER_TIEFER = 0.1  # mm – so weit (nach Netz und Schranke) muss ein Körper ins Teil, um zu zählen
HALTER_JE_ABFRAGE = 16  # so viele Stellen fragt halter_pruefen auf einmal (nah beieinander)
HALTER_LAENGER = 300.0  # mm – weiter heraus sucht halter_pruefen nicht
HALTER_SCHRITT = 1.0  # mm – so dicht längs der Bahn prüft halter_pruefen (die Bahn hat 0,2 mm)
# Ob der Fräser an einer Stelle ins Teil schneidet (_schneidet), fragt je Stelle und Lage
# OpenCascade – am Kegel mit drei Lagen 2364-mal, 15 s. Ab so vielen rechnen die Nebenrechner,
# je Auftrag so viele Stellen.
PARALLEL_AB = 200
STELLEN_JE_STUECK = 40
UEBERLAPP = 0.5  # mm – so viel überlappen sich zwei Lagen
# Unter einem Rand läuft in unteren Lagen der Schaft über der Schneide (so dick wie sie) an der Wand
# der oberen Lage entlang: Er streifte die fertige Wand oder schliff durch das Aufmaß (Manuels
# tiefe Tasche, „Kollision prüfen“: 0,01 mm). Mit `schaft_frei` kippt die Flanke dort weiter von der
# Wand weg – um den Fuß der Lage, in Schritten bis WEITER_MAX –, bis der Schaft SCHAFT_LUFT über
# dem Aufmaß bleibt; an der Wand bleibt ein Keil, oben in der Lage höchstens ihre Höhe mal dem
# Sinus, für die Kugel (Manuel, 2026-10-26: „kann man nicht weiter anstellen einfach ? und so
# vorschlichten oder nach schruppen ??“). Längs der Wand ändert es sich höchstens WEITER_JE_MM.
SCHAFT_LUFT = 0.1  # mm
WEITER_SCHRITT = 0.25  # Grad
WEITER_MAX = 4.0  # Grad
WEITER_JE_MM = 0.5  # Grad je mm längs der Wand
ENDE_HALBIEREN = 30  # so oft halbiert mantellinie bis zum Ende der Geraden (Diagonale / 2³⁰)
# planen() merkt sich so viele Bahnen – auch die aus den Nebenrechnern (geplant_merken): „Anlegen“
# im Assistenten rechnete die Bahn der Vorschau sonst im Hauptprozess noch einmal (am 5-Achs-Teil
# „tief“ stand das Fenster dabei 2,1 s, in OpenCascade).
GEPLANT_GEMERKT = 16


@dataclass
class Flankenwerte:
    """Was die Flanke braucht; Längen in mm, z nach oben im Job."""

    radius: float  # des Schaftfräsers
    schneide: float  # Schneidenlänge
    oben: float  # z, über dem nichts mehr steht (das Rohteil)
    sicher: float  # z für den Eilgang über allem
    aufmass: float = 0.0
    vorschub: float = 0.0  # mm/min – für die Zeit; 0: 1000
    eintauchen: float = 0.0
    sicherheit: float = SICHERHEIT
    gleichlauf: bool = True
    schritt: float = SCHRITT  # so dicht liegen die Stellen an gekrümmten Kanten (T-009)
    # Am Hinterschnitt (die Wand hängt über): so weit je Umlauf von innen an die Wand – den Keil
    # unter dem Rand, den das Räumen von oben stehen lässt (_versaetze); 0: ein Umlauf.
    quer: float = 0.0
    # In unteren Lagen weiter anstellen, wo der Schaft sonst die Wand darüber streift
    # (_weiter_anstellen).
    schaft_frei: bool = True


@dataclass
class Stelle:
    """Ein Punkt der Bahn: die Spitze, die Werkzeugachse (von der Spitze weg), wie hierher."""

    spitze: tuple
    achse: tuple
    eilgang: bool = False
    eintauchen: bool = False
    # Vor der Wand oder im Keil, nicht an ihr: flanke_frei sieht nach, ob hier Material steht.
    zufahrt: bool = False
    frei: bool = False  # frei geprüft (flanke_frei): im Freivorschub


@dataclass
class Flankenbahn:
    """Ergebnis von planen()."""

    punkte: list  # [Stelle]
    umlaeufe: int  # Umläufe (je Zug und Lage)
    lagen: int
    laenge: float  # mm im Vorschub
    zeit: float  # Minuten
    neigung: float  # Grad – die größte Neigung der Achse gegen die Senkrechte
    weggelassen: int = 0  # Stellen, an denen der Fräser in eine andere Fläche schnitte
    zuege: list = field(default_factory=list)  # je Zug die Flächen
    anstoss: object = None  # Anstoss: Halter oder Schaft im Teil (halter_pruefen), sonst None
    schluessel: tuple = ()  # plan_schluessel der Eingaben – für geplant_merken
    # Schaft frei (_weiter_anstellen): an so vielen Stellen weiter angestellt, höchstens so viel
    # (Grad); so dick (mm) bleibt dort an der Wand höchstens stehen; so viele ausgelassen, weil
    # auch WEITER_MAX nicht reichte (dort bleibt Material für die Kugel).
    weiter_stellen: int = 0
    weiter: float = 0.0
    keil: float = 0.0
    streift: int = 0
    # Je weiter angestellter Stelle (z oben in ihrer Lage, Keil dort in mm): wo die Kugel danach
    # mehr als das Aufmaß vorfindet (vorschlichten_bis).
    keil_stellen: list = field(default_factory=list)


@dataclass
class Anstoss:
    """Wo die Körper über der Schneide ins Teil führen (halter_pruefen)."""

    stellen: int  # so viele der geprüften Stellen im Vorschub (etwa je HALTER_SCHRITT eine)
    heraus: float  # mm von der Spitze bis zum ersten dickeren Körper (meist der Halter)
    mindestens: float  # mm – so weit müsste er von der Spitze weg sein, damit nichts anstößt


# --- Die Wände ------------------------------------------------------------------------------


def _v(p):
    return FreeCAD.Vector(*p)


def _gerade_linie(kurve, von, bis):
    """Ist die Kurve zwischen den Parametern gerade (GERADE je mm)? Die Endpunkte dazu."""
    a, b = kurve.value(von), kurve.value(bis)
    laenge = (b - a).Length
    if laenge < 1e-6:
        return False, a, b
    for k in (0.25, 0.5, 0.75):
        p = kurve.value(von + (bis - von) * k)
        d = p - a
        quer = (d - (b - a) * (d.dot(b - a) / laenge**2)).Length
        if quer > GERADE * laenge:
            return False, a, b
    return True, a, b


def mantellinie(form, flaeche, punkt):
    """(Fuß, Kopf, Achse, Normale) der Mantellinie der Fläche (Part.Face) durch `punkt`: Fuß und
    Kopf, wo sie die Fläche unten und oben verlässt, die Achse nach oben, die Normale zur Luft
    hin und quer zur Achse. None, wenn die Fläche dort keine Gerade hat."""
    import Part

    flaeche_typ = flaeche.Surface
    u, v = flaeche_typ.parameter(punkt)
    n = flaeche.normalAt(u, v)
    if _zum_teil(form, flaeche):
        n = -n
    if _eben(flaeche):
        z = FreeCAD.Vector(0, 0, 1)
        achse = z - n * z.dot(n)
    elif isinstance(flaeche_typ, Part.Cone):
        achse = punkt - flaeche_typ.Apex
    elif isinstance(flaeche_typ, Part.Cylinder):
        achse = FreeCAD.Vector(flaeche_typ.Axis)
    else:
        u0, u1, v0, v1 = flaeche.ParameterRange
        achse = None
        for iso, von, bis in (
            (flaeche_typ.uIso(u), v0, v1),
            (flaeche_typ.vIso(v), u0, u1),
        ):
            gerade, a, b = _gerade_linie(iso, von, bis)
            if gerade and abs((b - a).z) > 1e-6:
                achse = b - a
                break
        if achse is None:
            return None
    if achse.Length < 1e-9:
        return None
    achse.normalize()
    if achse.z < 0:
        achse = -achse
    n = n - achse * n.dot(achse)
    if n.Length < 1e-9:
        return None
    n.normalize()

    # Fuß und Kopf: die Gerade so weit, wie sie in der Fläche liegt (halbieren).
    def ende(richtung):
        drin, draussen = 0.0, max(flaeche.BoundBox.DiagonalLength, 1.0)
        for _ in range(ENDE_HALBIEREN):
            mitte = (drin + draussen) / 2
            if flaeche.isInside(punkt + richtung * mitte, 1e-4, True):
                drin = mitte
            else:
                draussen = mitte
        return punkt + richtung * drin

    return ende(-achse), ende(achse), achse, n


def _zum_teil(form, flaeche):
    """Zeigt die Normale der Fläche (normalAt) ins Teil? In der Mitte der Fläche nachgesehen: An
    ihrem Rand läge der Prüfpunkt einer überhängenden Wand – die Normale zeigt schräg nach unten –
    an einer scharfen Bodenkante im Boden, und die Normale wäre falsch herum. Je Form und Fläche
    gemerkt: mantellinie fragt es an jeder Stelle (beim Anlegen an Manuels tiefer Tasche ein
    Fünftel der 25 s, in denen das Fenster stand)."""
    from . import uhren

    uhren.atmen()
    schluessel = (shape_caches.number(form), flaeche.hashCode())
    gemerkt = _ZUM_TEIL.get(schluessel)
    if gemerkt is not None and gemerkt[0].isSame(flaeche):
        return gemerkt[1]
    if len(_ZUM_TEIL) > 512:
        _ZUM_TEIL.clear()
    ergebnis = _zum_teil_rechnen(form, flaeche)
    _ZUM_TEIL[schluessel] = (flaeche, ergebnis)
    return ergebnis


_ZUM_TEIL = {}  # (Nummer der Form, hashCode der Fläche) → (Fläche, _zum_teil)
shape_caches.register(_ZUM_TEIL)


def _zum_teil_rechnen(form, flaeche):
    u0, u1, v0, v1 = flaeche.ParameterRange
    mitte = flaeche.valueAt((u0 + u1) / 2, (v0 + v1) / 2)
    if not flaeche.isInside(mitte, 1e-4, True):
        mitte = flaeche.Surface.value(*flaeche.Surface.parameter(flaeche.CenterOfMass))
    u, v = flaeche.Surface.parameter(mitte)
    return bool(form.isInside(mitte + flaeche.normalAt(u, v) * 0.05, 1e-6, False))


def _eben(flaeche):
    """Ist die Fläche eben – auch als B-Spline (ein Loft zwischen zwei Rechtecken)? Dann ist jede
    Gerade in ihr eine Mantellinie; die Flanke nimmt die Fallinie."""
    import Part

    if isinstance(flaeche.Surface, Part.Plane):
        return True
    try:
        return flaeche.findPlane(1e-6) is not None
    except Exception:  # ältere Fassung ohne findPlane
        return False


def ist_wand(form, name):
    """Kann die Flanke die Fläche `name` fräsen? Eine Wand aus Geraden, NEIGUNG_MIN …
    NEIGUNG_MAX von der Senkrechten (Modul-Text) – nach oben offen oder überhängend (ein
    Hinterschnitt: die Tasche unten weiter als oben; Manuel, 2026-10-25, seine tiefe Tasche an
    der G550: Von oben kommt kein Fräser unter den Rand, gekippt längs der Wand schon)."""
    try:
        flaeche = form.getElement(name)
    except Exception:  # keine Fläche dieses Namens
        return False
    if not hasattr(flaeche, "Surface") or flaeche.Area < 1e-6:
        return False
    u0, u1, v0, v1 = flaeche.ParameterRange
    punkt = flaeche.valueAt((u0 + u1) / 2, (v0 + v1) / 2)
    if not flaeche.isInside(punkt, 1e-4, True):
        punkt = flaeche.CenterOfMass
        punkt = flaeche.Surface.value(*flaeche.Surface.parameter(punkt))
    linie = mantellinie(form, flaeche, punkt)
    if linie is None:
        return False
    fuss, kopf, achse, normale = linie
    neigung = math.degrees(math.acos(max(-1.0, min(1.0, achse.z))))
    return NEIGUNG_MIN <= neigung <= NEIGUNG_MAX and (kopf - fuss).Length > 1e-3


def wandflaechen(form, namen):
    """Die Namen aus `namen`, die die Flanke fräsen kann."""
    return [n for n in namen if n.startswith("Face") and ist_wand(form, n)]


# --- Die Züge ------------------------------------------------------------------------------


def _untere_kanten(form, name):
    """[(Kante, Name)] – die Kanten der Fläche, an denen ihre Mantellinien unten beginnen: An der
    Mitte der Kante liegt der Fuß der Mantellinie, ihr Kopf weit darüber, und die Kante läuft
    quer zu ihr (eine Seite der Wand ist selbst fast eine Mantellinie)."""
    flaeche = form.getElement(name)
    ergebnis = []
    for kante in flaeche.Edges:
        if kante.Length < 1e-6:
            continue
        mitte = kante.FirstParameter + 0.5 * (kante.LastParameter - kante.FirstParameter)
        p = kante.valueAt(mitte)
        linie = mantellinie(form, flaeche, p)
        if linie is None:
            continue
        fuss, kopf, achse, _normale = linie
        tangente = kante.tangentAt(mitte)
        if tangente.Length > 0:
            tangente.normalize()
        quer = abs(tangente.dot(achse)) < math.cos(math.radians(45.0))
        if quer and (fuss - p).Length < 1e-3 and (kopf - p).Length > 1e-2:
            ergebnis.append((kante, name))
    return ergebnis


def zuege(form, namen, genau=1e-3):
    """[[(Kante, Name, umgedreht)]] – die unteren Kanten der Wände, zu Zügen aneinander gehängt
    (Ende an Anfang), je Zug ob er geschlossen ist: [(Zug, geschlossen)]."""
    offen = []
    for name in namen:
        offen.extend(_untere_kanten(form, name))
    ergebnis = []
    while offen:
        kante, name = offen.pop(0)
        zug = [(kante, name, False)]
        for richtung in (1, -1):
            while True:
                if richtung == 1:
                    k, _n, um = zug[-1]
                    ende = k.Vertexes[0].Point if um else k.Vertexes[-1].Point
                else:
                    k, _n, um = zug[0]
                    ende = k.Vertexes[-1].Point if um else k.Vertexes[0].Point
                treffer = None
                for i, (k2, n2) in enumerate(offen):
                    a, b = k2.Vertexes[0].Point, k2.Vertexes[-1].Point
                    if (a - ende).Length < genau:
                        treffer = (i, k2, n2, richtung == -1)
                        break
                    if (b - ende).Length < genau:
                        treffer = (i, k2, n2, richtung == 1)
                        break
                if treffer is None:
                    break
                i, k2, n2, um2 = treffer
                offen.pop(i)
                if richtung == 1:
                    zug.append((k2, n2, um2))
                else:
                    zug.insert(0, (k2, n2, um2))
        k0, _n0, um0 = zug[0]
        k1, _n1, um1 = zug[-1]
        anfang = k0.Vertexes[-1].Point if um0 else k0.Vertexes[0].Point
        ende = k1.Vertexes[0].Point if um1 else k1.Vertexes[-1].Point
        ergebnis.append((zug, (anfang - ende).Length < genau))
    return ergebnis


def _punkte_der_kante(form, kante, name, umgedreht, schritt=SCHRITT):
    """[Punkt] entlang der Kante in Fahrrichtung: an einer geraden Kante einer Ebene alle
    SCHRITT_EBEN (die Achse bleibt dort; wo eine Innenecke beginnt, sucht _grenze genauer), sonst
    alle `schritt`."""
    import Part

    flaeche = form.getElement(name)
    eben = _eben(flaeche) and isinstance(kante.Curve, Part.Line)
    anzahl = max(1, int(math.ceil(kante.Length / (SCHRITT_EBEN if eben else schritt))))
    punkte = kante.discretize(Number=anzahl + 1)
    return list(reversed(punkte)) if umgedreht else punkte


# --- Die Bahn ------------------------------------------------------------------------------


def _winkel(a, b):
    return math.degrees(math.acos(max(-1.0, min(1.0, a.dot(b)))))


def _stelle(form, flaeche, punkt, w):
    """(Spitze, Achse, Normale, Fuß, Wandlänge, Fläche) an `punkt` auf der unteren Kante – die
    Spitze um Radius und Aufmaß vor der Mantellinie, die Stirn nirgends tiefer als der Fuß (ihr
    tiefster Punkt liegt R · sin(Neigung) unter der Mitte); None ohne Mantellinie."""
    linie = mantellinie(form, flaeche, punkt)
    if linie is None:
        return None
    fuss, kopf, achse, normale = linie
    spitze = punkt + normale * (w.radius + max(w.aufmass, 0.0))
    tiefster = spitze.z - w.radius * math.sqrt(max(0.0, 1.0 - achse.z**2))
    if tiefster < punkt.z - 1e-9:
        spitze = spitze + achse * ((punkt.z - tiefster) / max(achse.z, 1e-6))
    return (spitze, achse, normale, punkt, (kopf - fuss).Length, flaeche)


def _versetzt(stelle, versatz, w):
    """Die Stelle (_stelle) um `versatz` weiter von der Wand weg – wie _stelle mit so viel mehr
    Aufmaß gerechnet, ohne die Mantellinie neu zu suchen."""
    if versatz <= 0.0:
        return stelle
    _spitze, achse, normale, punkt, laenge, flaeche = stelle
    spitze = punkt + normale * (w.radius + max(w.aufmass, 0.0) + versatz)
    tiefster = spitze.z - w.radius * math.sqrt(max(0.0, 1.0 - achse.z**2))
    if tiefster < punkt.z - 1e-9:
        spitze = spitze + achse * ((punkt.z - tiefster) / max(achse.z, 1e-6))
    return (spitze, achse, normale, punkt, laenge, flaeche)


def _versaetze(stuecke, w):
    """[Versatz] der Umläufe eines Zugs, von innen nach außen, der letzte 0: An einer Wand, die
    überhängt, steht nach dem Räumen von oben ein Keil davor – so dick, wie die Wand auf ihrer
    Länge nach außen geht (Länge · sin Neigung). Je Umlauf höchstens `w.quer` davon (Manuel,
    2026-10-25, seine tiefe Tasche: „an den kanten muss man halt anstellen ... solange bis mit
    dem schruppwerkzeug erstmal alles weg ist“)."""
    if w.quer <= 0.0:
        return [0.0]
    dicke = max(
        (
            st[4] * math.sqrt(max(0.0, 1.0 - st[1].z ** 2))
            for stueck in stuecke
            for st in stueck
            if st[2].z < -1e-6
        ),
        default=0.0,
    )
    anzahl = int(math.ceil(dicke / w.quer - 1e-9))
    return [k * w.quer for k in range(anzahl - 1, 0, -1)] + [0.0]


def _keil_in_der_lage(stuecke, lage, hoehe):
    """So dick (mm) ist der Keil unter dem Rand höchstens in der Lage `lage` (von oben gezählt,
    `hoehe` je Lage): an ihrer tiefsten Stelle, so weit unter dem oberen Ende der Wand, wie die
    Lagen bis dorthin reichen, mal dem Sinus der Neigung – nur an überhängenden Wänden."""
    return max(
        (
            min(st[4], (lage + 1) * hoehe) * math.sqrt(max(0.0, 1.0 - st[1].z ** 2))
            for stueck in stuecke
            for st in stueck
            if st[2].z < -1e-6
        ),
        default=0.0,
    )


def _stellen_des_zugs(form, zug, w):
    """[[Stelle als Tupel (_stelle)]] – die Stellen eines Zugs, an scharfen Kanten in Stücke
    geteilt."""
    stuecke, stueck = [], []
    for kante, name, umgedreht in zug:
        flaeche = form.getElement(name)
        for punkt in _punkte_der_kante(form, kante, name, umgedreht, w.schritt):
            stelle = _stelle(form, flaeche, punkt, w)
            if stelle is None:
                continue
            if stueck:
                davor = stueck[-1]
                if (davor[3] - punkt).Length < 1e-6:
                    if (
                        _winkel(davor[2], stelle[2]) <= KNICK
                        and _winkel(davor[1], stelle[1]) <= KNICK
                    ):
                        continue  # dieselbe Stelle am Übergang zweier Wände
                    stuecke.append(stueck)
                    stueck = []
            stueck.append(stelle)
    if stueck:
        stuecke.append(stueck)
    return stuecke


def _schneidet(form, spitze, achse, laenge, radius):
    """Schnitte der Fräser hier ins Teil – in eine andere Fläche, eine scharfe Innenecke? Sein
    Zylinder, um TOLERANZ kleiner, darf das Teil nicht berühren (seine Wand berührt er dann
    nicht, den Boden unter der Stirn auch nicht)."""
    import Part

    zylinder = Part.makeCylinder(radius - TOLERANZ, laenge, spitze, achse)
    try:
        return form.distToShape(zylinder)[0] < 1e-9
    except Exception:  # eine Form, mit der OpenCascade nicht rechnen kann: lieber weglassen
        return True


_GEPLANT = OrderedDict()  # plan_schluessel → Flankenbahn
TREFFER = [0, 0]  # (aus dem Merker, gerechnet) – für die Prüfungen


def plan_schluessel(form, namen, werte):
    """Der Schlüssel der Eingaben von planen() – gleich auch in einem anderen Prozess: die Form
    (formteile.pruefsumme), die Wände, die Werte (gerundet). None, wenn die Form das nicht
    hergibt."""
    from . import formteile

    teil = formteile.pruefsumme(form)
    if teil is None:
        return None
    # Ohne die Vorschübe: Sie geben nur die Zeit (planen rechnet sie bei einem Treffer neu).
    ohne_vorschub = astuple(replace(werte, vorschub=0.0, eintauchen=0.0))
    werte_ = tuple(round(v, 6) if isinstance(v, float) else v for v in ohne_vorschub)
    return (teil, tuple(namen), werte_)


def geplant_merken(bahn):
    """Nimmt eine Bahn aus einem Nebenrechner (die Vorschau im Assistenten) in den Merker von
    planen() auf: Rechnet die Operation hier mit denselben Eingaben, nimmt sie diese Bahn."""
    if bahn is None or not getattr(bahn, "schluessel", ()):
        return
    _GEPLANT[bahn.schluessel] = replace(bahn, anstoss=None)
    _GEPLANT.move_to_end(bahn.schluessel)
    while len(_GEPLANT) > GEPLANT_GEMERKT:
        _GEPLANT.popitem(last=False)


def planen(form, namen, werte):
    """Die Bahn „Flanke“ (Flankenbahn) an den Wänden `namen` von `form` mit `werte`. ValueError
    mit einem Satz, wenn es nicht geht. Dieselben Eingaben ein zweites Mal: die gemerkte Bahn."""
    schluessel = plan_schluessel(form, namen, werte)
    gemerkt = _GEPLANT.get(schluessel) if schluessel is not None else None
    if gemerkt is not None:
        TREFFER[0] += 1
        _GEPLANT.move_to_end(schluessel)
        bahn = replace(gemerkt)
        bahn.laenge, bahn.zeit = _laenge_und_zeit(bahn.punkte, werte)
        return bahn
    TREFFER[1] += 1
    bahn = _planen(form, namen, werte)
    if schluessel is not None:
        bahn.schluessel = schluessel
        geplant_merken(bahn)
    return bahn


def _planen(form, namen, werte):
    w = werte
    if w.radius <= 0 or w.schneide <= 0:
        raise ValueError(tr("fl.fehler.fraeser"))
    waende = wandflaechen(form, namen)
    if not waende:
        raise ValueError(tr("fl.fehler.keine"))
    punkte, alle_teile, im_keil = [], [], []
    umlaeufe = lagen_max = weggelassen = weiter_stellen = streift = 0
    neigung = weiter = keil = 0.0
    keil_stellen = []
    namen_je_zug = []
    for zug, geschlossen in zuege(form, waende):
        stuecke = _stellen_des_zugs(form, zug, w)
        if geschlossen and stuecke and stuecke[0]:
            erste, letzte = stuecke[0][0], stuecke[-1][-1]
            glatt = _winkel(erste[2], letzte[2]) <= KNICK and _winkel(erste[1], letzte[1]) <= KNICK
            if len(stuecke) == 1 and glatt:
                stuecke[0].append(stuecke[0][0])  # rundherum: zurück zum Anfang
            elif len(stuecke) > 1 and glatt:
                stuecke[0] = stuecke.pop() + stuecke[0]  # der Anfang lag mitten in einer Wand
        # Gleichlauf: das Material rechts der Fahrrichtung (M3).
        stuecke = [_gerichtet(s, w.gleichlauf) for s in stuecke if len(s) >= 2]
        wand = max((st[4] for s in stuecke for st in s), default=0.0)
        lagen = max(1, int(math.ceil((wand - UEBERLAPP) / max(w.schneide - UEBERLAPP, 0.1))))
        lagen_max = max(lagen_max, lagen)
        hoehe = wand / lagen
        namen_je_zug.append(sorted({n for _k, n, _u in zug}))
        versaetze = _versaetze(stuecke, w)
        umlauf_stuecke = {
            v: [[_versetzt(st, v, w) for st in s] for s in stuecke] for v in versaetze
        }
        # Je Lage nur die Umläufe, die dort Material treffen: Der Keil unter dem Rand ist oben 0
        # dick – in der oberen Lage fuhren die äußeren Umläufe nur durch Luft (an Manuels Tasche
        # 64 statt 48 Umläufe).
        lagen_umlaeufe = [
            (lage, v)
            for lage in range(lagen)
            for v in versaetze
            if v <= 0.0 or v < _keil_in_der_lage(stuecke, lage, hoehe) - 1e-6
        ]
        # Erst für alle Stellen, Lagen und Umläufe, ob der Fräser dort geht – auf einmal, verteilt.
        paare = [
            (stelle, lage)
            for lage, v in lagen_umlaeufe
            for st in umlauf_stuecke[v]
            for stelle in st
        ]
        geht_liste = _gehen(form, paare, hoehe, w)
        gekippt, angestellt = (
            _weiter_anstellen(form, paare, geht_liste, hoehe, w) if w.schaft_frei else ({}, None)
        )
        if angestellt is not None:
            weiter_stellen += angestellt[0]
            weiter = max(weiter, angestellt[1])
            keil = max(keil, angestellt[2])
            streift += angestellt[3]
            keil_stellen.extend(angestellt[4])
        gehen = iter(enumerate(geht_liste))
        for lage, v in lagen_umlaeufe:
            w_v = replace(w, aufmass=w.aufmass + v)  # für _grenze: die Stellen dazwischen
            for stueck in umlauf_stuecke[v]:
                teile, aus = [], []
                davor = None  # (Stelle, geht, der Schaft ließ sie aus) der Stelle davor
                for stelle in stueck:
                    index, geht = next(gehen)
                    schaft_aus = geht and index in gekippt and gekippt[index] is None
                    if schaft_aus:
                        geht = False  # der Schaft käme auch weiter gekippt an die Wand
                    # Die Grenze genauer nur, wo der Fräser schneidet – nicht am Schaft (_grenze
                    # sieht ihn nicht und schöbe sie bis an die Stelle, an der er streift).
                    if davor is not None and davor[1] != geht and not (schaft_aus or davor[2]):
                        # Wo es von „geht“ auf „schneidet“ wechselt: die Grenze genauer.
                        grenze = _grenze(form, davor[0], stelle, davor[1], lage, hoehe, w_v)
                        if grenze is not None:
                            if davor[1]:
                                aus.append(grenze)
                            else:
                                aus = [grenze]
                    if geht:
                        hier = gekippt.get(index) or _lage(stelle, lage, hoehe)
                        aus.append(hier)
                        neigung = max(neigung, _winkel(hier[1], FreeCAD.Vector(0, 0, 1)))
                    else:
                        weggelassen += 1
                        if aus and (davor is None or davor[1]):
                            teile.append(aus)
                        aus = []
                    davor = (stelle, geht, schaft_aus)
                if aus:
                    teile.append(aus)
                for teil in teile:
                    if len(teil) >= 2:
                        alle_teile.append(teil)
                        im_keil.append(v > 0.0)
    zugaenge = _zugaenge(form, alle_teile, w)
    for teil, (anfang, ende), keil_umlauf in zip(alle_teile, zugaenge, im_keil, strict=True):
        if anfang is None:
            weggelassen += len(teil)  # nirgends frei hinein: dort bleibt Material
            continue
        punkte.extend(_umlauf(teil, w, anfang, ende, keil_umlauf))
        umlaeufe += 1
    if not punkte:
        raise ValueError(tr("fl.fehler.nichts"))
    laenge, zeit = _laenge_und_zeit(punkte, w)
    return Flankenbahn(
        punkte,
        umlaeufe,
        lagen_max,
        laenge,
        zeit,
        neigung,
        weggelassen,
        namen_je_zug,
        weiter_stellen=weiter_stellen,
        weiter=weiter,
        keil=keil,
        streift=streift,
        keil_stellen=keil_stellen,
    )


def vorschlichten_bis(bahn, aufmass, mehr_als):
    """z, bis zu der hinauf die Kugel nach dieser Flanke (mit `aufmass`) an der Wand mehr als
    `mehr_als` mm vorfindet – Aufmaß und Keil, wo die Flanke weiter angestellt ist (Schaft frei);
    None: nirgends."""
    hoehen = [z for z, keil in getattr(bahn, "keil_stellen", ()) if keil + aufmass > mehr_als]
    return max(hoehen) if hoehen else None


def halter_pruefen(form, bahn, koerper, radius):
    """Anstoss oder None: Führen die Körper über der Schneide – `koerper` [(von, bis, Radius)],
    von und bis in mm längs der Achse ab der Spitze (Hals, Schaft, Halter) – an einer Stelle der
    Bahn im Vorschub ins Teil `form`? Es zählen nur die dicker als die Schneide (`radius`): Ein
    Schaft wie sie liegt an der Wand nur an, wie sie (halter_an_stellen)."""
    stellen = [p for p in bahn.punkte if not p.eilgang]
    if not stellen:
        return None
    spitzen = np.array([tuple(p.spitze) for p in stellen], dtype=float)
    achsen = np.array([tuple(p.achse) for p in stellen], dtype=float)
    return halter_an_stellen(form, spitzen, achsen, koerper, radius)


def dickere_koerper(koerper, radius):
    """Die Körper aus `koerper`, die dicker sind als die Schneide (`radius`) und Länge haben."""
    return [(a, b, r) for a, b, r in koerper if r > radius + 1e-3 and b - a > 1e-6]


def ausgewaehlt(spitzen, schritt=HALTER_SCHRITT):
    """Die Indizes der Stellen, etwa je `schritt` Weg eine – ein Halter ist breit, er steckt nie
    nur 0,2 mm im Teil (am Kegel 2400 Stellen in drei Lagen: 15 statt 2 s)."""
    if len(spitzen) < 2:
        return np.arange(len(spitzen))
    weg = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(spitzen, axis=0), axis=1))])
    marken = np.arange(0.0, weg[-1] + schritt, schritt)
    return np.unique(np.minimum(np.searchsorted(weg, marken), len(weg) - 1))


# So viele Kapseln gehen auf einmal zum Kern (3 MB): Am Geist waren es 456 000 in einer Frage, und
# Kern und Python hielten sie mehrfach (Spitze des Kerns 176 MB, 2026-12-23).
KAPSELN_JE_FRAGE = 50_000


def _stoesst_an_im_kern(netz, spitzen, achsen, teile, weiter, reichweite):
    """stoesst_an im Rechenkern (Rechnung 13/14: das Netz liegt einmal dort, die Kapseln gehen in
    Blöcken hin) – None, wenn er aus ist, fehlt oder scheitert.
    Dieselbe Entscheidung: Abstand − Toleranz des Netzes < −HALTER_TIEFER. Am Geist legte der
    Python-Weg je 16 Stellen ein Feld von 447 MB an, und ein Nebenrechner scheiterte daran; bei
    mehr als PAARE_HOECHSTENS Paaren gab er „nichts entschieden“ zurück (zählte als frei) – der
    Kern entscheidet auch dort (2026-11-29)."""
    from . import kern

    if not len(spitzen) or not kern.bereit():
        return None
    grenze = float(netz.toleranz) - HALTER_TIEFER
    ergebnis = np.zeros(len(spitzen), dtype=bool)
    je_frage = max(1, KAPSELN_JE_FRAGE // len(teile))
    for anfang in range(0, len(spitzen), je_frage):
        hier = slice(anfang, anfang + je_frage)
        s, a, w = spitzen[hier], achsen[hier], weiter[hier]
        strecken = np.ones((len(teile), len(s), 8))  # von, nach, Radius, flach (1)
        for koerper, (von, nach, radius) in zip(strecken, teile, strict=True):
            koerper[:, 0:3] = s + (von + w)[:, None] * a
            koerper[:, 3:6] = s + (nach + w)[:, None] * a
            koerper[:, 6] = radius
        abstand = netz._strecken_im_kern(
            strecken.reshape(-1, 8), reichweite, ab=0, stop=grenze - 1e-9
        )
        if abstand is None:
            return None
        ergebnis[hier] = (abstand.reshape(len(teile), -1) < grenze).any(axis=0)
    return ergebnis


def stoesst_an(netz, spitzen, achsen, teile, weiter):
    """[bool] je Stelle: führt einer der Körper `teile` ins Teil (das Netz `netz`), um `weiter`
    (je Stelle) zur Spindel geschoben? Auch in einem Nebenrechner für ein Stück der Stellen."""
    reichweite = max(r for _a, _b, r in teile) + 1.0
    im_kern = _stoesst_an_im_kern(netz, spitzen, achsen, teile, weiter, reichweite)
    if im_kern is not None:
        return im_kern
    ergebnis = np.zeros(len(spitzen), dtype=bool)
    for anfang in range(0, len(spitzen), HALTER_JE_ABFRAGE):
        hier = slice(anfang, anfang + HALTER_JE_ABFRAGE)
        s, a, w = spitzen[hier], achsen[hier], weiter[hier]
        von = np.concatenate([s + (t[0] + w)[:, None] * a for t in teile])
        nach = np.concatenate([s + (t[1] + w)[:, None] * a for t in teile])
        radien = np.concatenate([np.full(len(s), t[2]) for t in teile])
        abstand = netz.kapseln(von, nach, reichweite, radien, np.ones(len(von), dtype=bool))
        ergebnis[hier] = (abstand.reshape(len(teile), -1) < -HALTER_TIEFER).any(axis=0)
    return ergebnis


def noetig_weiter(netz, spitzen, achsen, teile):
    """(Indizes der Stellen, die anstoßen, so viel weiter heraus wäre es je davon frei – mm):
    erst alle Stellen, dann für die anstoßenden eine Halbierung bis HALTER_LAENGER, auf 0,1 mm
    genau. Auch in einem Nebenrechner für ein Stück der Stellen."""
    alle = np.arange(len(spitzen))
    an = alle[stoesst_an(netz, spitzen, achsen, teile, np.zeros(len(alle)))]
    if not len(an):
        return an, np.zeros(0)
    unten, oben = np.zeros(len(an)), np.full(len(an), HALTER_LAENGER)
    for _ in range(12):  # auf 0,1 mm genau
        mitte = (unten + oben) / 2
        noch = stoesst_an(netz, spitzen[an], achsen[an], teile, mitte)
        unten = np.where(noch, mitte, unten)
        oben = np.where(noch, oben, mitte)
    return an, oben


def halter_an_stellen(form, spitzen, achsen, koerper, radius, netz=None):
    """Anstoss oder None für die Stellen (Spitzen und Werkzeugachsen zur Spindel, (n, 3)):
    etwa je HALTER_SCHRITT eine geprüft (ausgewaehlt), gerechnet mit dem Netz des Teils
    (netzabstand), je HALTER_JE_ABFRAGE Stellen auf einmal; `mindestens` aus einer Halbierung je
    anstoßender Stelle: um wie viel weiter oben die Körper frei wären (noetig_weiter)."""
    from . import netzabstand as na

    teile = dickere_koerper(koerper, radius)
    if not teile or not len(spitzen):
        return None
    if netz is None:
        netz = na.Netz(form, HALTER_NETZ)
    waehle = ausgewaehlt(spitzen)
    an, weiter = noetig_weiter(netz, spitzen[waehle], achsen[waehle], teile)
    if not len(an):
        return None
    heraus = min(a for a, _b, _r in teile)
    return Anstoss(len(an), heraus, heraus + float(weiter.max()))


def _lage(stelle, lage, hoehe):
    """(Spitze, Achse, Normale) der Stelle in der Lage `lage` (von oben gezählt)."""
    spitze, achse, normale, _fuss, laenge, _flaeche = stelle
    return (spitze + achse * max(0.0, laenge - (lage + 1) * hoehe), achse, normale)


def _pruef_laenge(stelle, lage, hoehe, w):
    """So lang (mm ab der Spitze) ist der Zylinder, den _geht prüft: die Schneide – in einer
    unteren Lage auch Hals und Schaft bis über die Wand. Unter einem Rand hängt dort an der Ecke
    die Nachbarwand herein (Manuels tiefe Tasche, „Kollision prüfen“: Schaft und Hals im Teil)."""
    laenge = stelle[4]
    return max(min(w.schneide, laenge + 1.0), min(laenge, (lage + 1) * hoehe) + 1.0)


def _geht(form, stelle, lage, hoehe, w):
    """Schneidet der Fräser an der Stelle in dieser Lage nirgends ins Teil?"""
    spitze, achse, _normale = _lage(stelle, lage, hoehe)
    return not _schneidet(form, spitze, achse, _pruef_laenge(stelle, lage, hoehe, w), w.radius)


def _gekippt(lage_stelle, fuss_z, grad, w, richtung=None):
    """(Spitze, Achse, Normale) – die Stelle in ihrer Lage um `grad` weiter gekippt, um den
    Punkt, an dem die Schneide unten an der Wand anliegt: darüber geht sie von der Wand weg (der
    Keil), unten bleibt sie dran. `richtung`: wohin die Achse oben geht (quer zu ihr; ohne: von
    der Wand weg, die Normale) – in einer Ecke weg von der Nachbarwand, die hereinhängt. Die
    Stirn nirgends tiefer als der Fuß der Wand (`fuss_z`; wie _stelle)."""
    spitze, achse, normale = lage_stelle
    abstand = w.radius + max(w.aufmass, 0.0)
    an_der_wand = spitze - normale * abstand
    um = achse.cross(richtung if richtung is not None else normale)
    if um.Length < 1e-9:
        um = achse.cross(normale)
    drehung = FreeCAD.Rotation(um, grad)
    neu = drehung.multVec(achse)
    n_neu = drehung.multVec(normale)
    spitze = an_der_wand + n_neu * abstand
    tiefster = spitze.z - w.radius * math.sqrt(max(0.0, 1.0 - neu.z**2))
    if tiefster < fuss_z - 1e-9:
        spitze = spitze + neu * ((fuss_z - tiefster) / max(neu.z, 1e-6))
    return (spitze, neu, n_neu)


def _schaft_frage(lage_stelle, laenge, w):
    """(Spitze, Achse, Länge) für _schneidet: der Schaft über der Schneide bis über die Wand."""
    spitze, achse, _normale = lage_stelle
    return (tuple(spitze + achse * w.schneide), tuple(achse), laenge - w.schneide)


def _weiter_anstellen(form, paare, geht, hoehe, w):
    """({Index in `paare`: (Spitze, Achse, Normale) weiter gekippt – None: auslassen, auch
    WEITER_MAX reicht nicht}, (Stellen, Grad höchstens, Keil mm höchstens, ausgelassene
    Stellen, [(z oben in der Lage, Keil dort)] je weiter gekippter Stelle)) – in unteren Lagen, wo
    der Schaft über der Schneide (so dick wie sie) näher als Aufmaß plus SCHAFT_LUFT an die Wand
    darüber kommt, in Schritten weiter von der Wand weg (_gekippt), bis er frei ist und der
    Fräser nirgends ins Teil schneidet. Längs der Wand ändert es sich höchstens WEITER_JE_MM."""
    frei_radius = w.radius + max(w.aufmass, 0.0) + SCHAFT_LUFT + TOLERANZ
    laengen = [_pruef_laenge(stelle, lage, hoehe, w) for stelle, lage in paare]
    unten = [i for i, g in enumerate(geht) if g and laengen[i] - w.schneide > 0.5]
    if not unten:
        return {}, None
    lagen_ = {i: _lage(*paare[i], hoehe) for i in unten}
    frei = _gehen_fragen(
        form, [_schaft_frage(lagen_[i], laengen[i], w) for i in unten], frei_radius
    )
    offen = [i for i, f in zip(unten, frei, strict=True) if not f]
    # Wohin kippen: von der eigenen Wand weg (die Normale), oder – in einer Ecke, wo die
    # Nachbarwand hereinhängt – weg von der Stelle, an der der Schaft dem Teil am nächsten kommt,
    # oder zwischen beidem; je Schritt die erste, die geht.
    flucht = _fluchtrichtungen(form, [_schaft_frage(lagen_[i], laengen[i], w) for i in offen])
    wege = {}
    for i, e in zip(offen, flucht, strict=True):
        normale = lagen_[i][2]
        wege[i] = [None]
        if e is not None and e.getAngle(normale) > math.radians(1.0):
            mitte = normale + e
            if mitte.Length > 1e-9:
                wege[i].append(FreeCAD.Vector(mitte).normalize())
            wege[i].append(e)
    gewaehlt = {}  # Index → Richtung (None: die Normale)
    noetig = {}  # Index → Grad
    grad = 0.0
    while offen and grad < WEITER_MAX - 1e-9:
        grad += WEITER_SCHRITT
        versuche = [(i, r) for i in offen for r in wege[i]]
        kandidat = [_gekippt(lagen_[i], paare[i][0][3].z, grad, w, r) for i, r in versuche]
        schaft = _gehen_fragen(
            form,
            [
                _schaft_frage(k, laengen[i], w)
                for (i, _r), k in zip(versuche, kandidat, strict=True)
            ],
            frei_radius,
        )
        ganz = _gehen_fragen(
            form,
            [
                (tuple(k[0]), tuple(k[1]), laengen[i])
                for (i, _r), k in zip(versuche, kandidat, strict=True)
            ],
            w.radius,
        )
        for (i, r), s, g in zip(versuche, schaft, ganz, strict=True):
            if s and g and i not in noetig:
                noetig[i], gewaehlt[i] = grad, r
        offen = [i for i in offen if i not in noetig]
    if not noetig:
        return dict.fromkeys(offen), (0, 0.0, 0.0, len(offen), [])
    # Längs der Wand höchstens WEITER_JE_MM je mm: vorwärts und rückwärts geglättet (nur mehr
    # gekippt, nie weniger); was dabei mehr kippt, noch einmal nachgesehen.
    folge = sorted(set(unten))
    grade = {i: noetig.get(i, 0.0) for i in folge}
    for reihe in (folge, folge[::-1]):
        for a, b in zip(reihe, reihe[1:], strict=False):
            weg = (paare[a][0][3] - paare[b][0][3]).Length
            grade[b] = max(grade[b], grade[a] - WEITER_JE_MM * weg)
    mehr = [i for i in folge if grade[i] > noetig.get(i, 0.0) + 1e-9]
    if mehr:
        kandidat = {
            i: _gekippt(lagen_[i], paare[i][0][3].z, grade[i], w, gewaehlt.get(i)) for i in mehr
        }
        ganz = _gehen_fragen(
            form,
            [(tuple(kandidat[i][0]), tuple(kandidat[i][1]), laengen[i]) for i in mehr],
            w.radius,
        )
        for i, g in zip(mehr, ganz, strict=True):
            if not g:
                grade[i] = noetig.get(i, 0.0)
    gekippt = {
        i: _gekippt(lagen_[i], paare[i][0][3].z, g, w, gewaehlt.get(i))
        for i, g in grade.items()
        if g > 0.0
    }
    keil = max(
        (min(hoehe, w.schneide) * math.sin(math.radians(g)) for g in grade.values()), default=0.0
    )
    # Oben in der Lage ist der Keil am dicksten: dort (z) so dick.
    keil_stellen = [
        (
            round(float(lagen_[i][0].z + min(hoehe, w.schneide) * lagen_[i][1].z), 3),
            round(min(hoehe, w.schneide) * math.sin(math.radians(g)), 4),
        )
        for i, g in grade.items()
        if g > 0.0
    ]
    gekippt.update(dict.fromkeys(offen))  # auch WEITER_MAX reicht nicht: auslassen
    return gekippt, (
        len(gekippt) - len(offen),
        max(grade.values()),
        keil,
        len(offen),
        keil_stellen,
    )


def _fluchtrichtungen(form, fragen):
    """Je (Anfang, Achse, Länge) des Schafts (Tupel): die Richtung quer zur Achse, weg von der
    Stelle des Teils, die der Achse am nächsten kommt (FreeCAD.Vector; None, wenn OpenCascade
    keine findet) – ab PARALLEL_AB auf den Nebenrechnern (fluchtrichtungen_stueck)."""
    roh = None
    if len(fragen) >= PARALLEL_AB:
        roh = _verteilt(form, "fluchtrichtungen_stueck", fragen)
    if roh is None:
        roh = fluchtrichtungen_stueck(form, fragen)
    return [FreeCAD.Vector(*r) if r is not None else None for r in roh]


def fluchtrichtungen_stueck(form, fragen):
    """_fluchtrichtungen für ein Stück – auch im Nebenrechner; Tupel oder None."""
    import Part

    v = FreeCAD.Vector
    aus = []
    for anfang, achse, laenge in fragen:
        a, r = v(*anfang), v(*achse)
        try:
            _d, paare, _info = form.distToShape(Part.LineSegment(a, a + r * laenge).toShape())
            auf_teil, auf_achse = paare[0]
        except Exception:  # noqa: BLE001 – OCC
            aus.append(None)
            continue
        weg = auf_achse - auf_teil
        weg = weg - r * weg.dot(r)
        aus.append(tuple(weg.normalize()) if weg.Length > 1e-9 else None)
    return aus


def _gehen_fragen(form, fragen, radius):
    """geht_stueck für `fragen` – ab PARALLEL_AB auf den Nebenrechnern."""
    if len(fragen) >= PARALLEL_AB:
        verteilt = _gehen_verteilt(form, fragen, radius)
        if verteilt is not None:
            return verteilt
    return geht_stueck(form, fragen, radius)


def _gehen(form, paare, hoehe, w):
    """[_geht] je (Stelle, Lage) aus `paare` – ab PARALLEL_AB auf den Nebenrechnern
    (geht_stueck), sonst oder wenn sie scheitern hier. Dieselbe Rechnung, dasselbe Ergebnis."""
    fragen = []
    for stelle, lage in paare:
        spitze, achse, _normale = _lage(stelle, lage, hoehe)
        fragen.append((tuple(spitze), tuple(achse), _pruef_laenge(stelle, lage, hoehe, w)))
    if len(fragen) >= PARALLEL_AB:
        verteilt = _gehen_verteilt(form, fragen, w.radius)
        if verteilt is not None:
            return verteilt
    return geht_stueck(form, fragen, w.radius)


def _gehen_verteilt(form, fragen, radius):
    """geht_stueck in Stücken auf den Nebenrechnern – None ohne sie oder wenn sie scheitern."""
    return _verteilt(form, "geht_stueck", fragen, radius)


def _verteilt(form, funktion, fragen, *weiter):
    """`funktion` dieses Moduls (form, Stück der Fragen, *weiter) in Stücken auf den
    Nebenrechnern, die Ergebnisse aneinander – None ohne sie oder wenn sie scheitern."""
    import hashlib

    from . import nebenrechner as nr

    pool = nr.pool()
    if not pool.verfuegbar() or pool.anzahl < 2:
        return None
    bereiche = nr.stuecke(len(fragen), pool.anzahl, je_arbeiter=3, mindestens=STELLEN_JE_STUECK)
    if len(bereiche) < 2:
        return None
    try:
        brep = form.exportBrepToString()
        teil = pool.gemeinsam("fl-teil-" + hashlib.sha1(brep.encode()).hexdigest(), nr.Form(brep))
        auftraege = [
            pool.auftrag("flanke_bahn", funktion, teil, fragen[von:bis], *weiter)
            for von, bis in bereiche
        ]
        teile = pool.warten(auftraege, zwischendurch=nr.ereignisse_ohne_eingaben)
    except Exception as fehler:  # noqa: BLE001 – dann rechnet es hier, wie bisher
        FreeCAD.Console.PrintWarning(
            f"CAM-Addon: Flanke auf den Nebenrechnern gescheitert, rechne hier: {fehler}\n"
        )
        return None
    return [ergebnis for teil_ in teile for ergebnis in teil_]


def geht_stueck(form, fragen, radius):
    """Je (Spitze, Achse, Länge) aus `fragen` (Tupel): schneidet der Fräser dort nirgends ins Teil
    (_schneidet)? Auch im Nebenrechner für ein Stück davon."""
    v = FreeCAD.Vector
    return [not _schneidet(form, v(*s), v(*a), laenge, radius) for s, a, laenge in fragen]


def _grenze(form, a, b, a_geht, lage, hoehe, w, schritte=12):
    """(Spitze, Achse, Normale) der letzten Stelle zwischen `a` und `b` (Stellen), an der der
    Fräser noch nicht ins Teil schneidet – halbiert auf der Geraden zwischen ihren Füßen; None,
    wenn sie zu nah beieinander liegen."""
    if (a[3] - b[3]).Length <= w.schritt * 1.01:
        return None
    gut, schlecht = (a, b) if a_geht else (b, a)
    for _ in range(schritte):
        mitte = _zwischen(form, gut, schlecht, w)
        if mitte is None:
            return None
        if _geht(form, mitte, lage, hoehe, w):
            gut = mitte
        else:
            schlecht = mitte
    return _lage(gut, lage, hoehe) if gut is not a and gut is not b else None


def _zwischen(form, a, b, w):
    """Die Stelle in der Mitte zwischen `a` und `b` – ihr Fuß halb zwischen den Füßen, auf ihrer
    Wand; None, wenn dort keine Mantellinie ist."""
    fuss = (a[3] + b[3]) * 0.5
    for flaeche in (a[5], b[5]):
        if flaeche.isInside(fuss, 1e-4, True):
            return _stelle(form, flaeche, fuss, w)
    return None


def _gerichtet(stueck, gleichlauf):
    """Das Stück so herum, dass das Material rechts liegt (Gleichlauf mit M3) – sonst links."""
    rechts = 0.0
    for (s0, _a0, n0, *_r0), (s1, *_r1) in zip(stueck, stueck[1:], strict=False):
        t = s1 - s0
        rechts += -t.y * n0.x + t.x * n0.y  # (t × z) · (−n): das Material rechts
    if (rechts > 0) != gleichlauf:
        return list(reversed(stueck))
    return stueck


def _weg(normale):
    """Wohin es zum An- und Abfahren von der Wand weg geht: die Normale – an einer überhängenden
    Wand (sie zeigt nach unten) waagerecht, sonst tauchte die gekippte Stirn vor der Wand in den
    Boden."""
    if normale.z >= 0.0:
        return normale
    waagerecht = FreeCAD.Vector(normale.x, normale.y, 0.0)
    return waagerecht.normalize() if waagerecht.Length > 1e-9 else normale


def _vor_der_wand(punkt):
    """(Spitze, Achse) ABSTAND vor der Wand – wo ein Umlauf beginnt und endet."""
    s, a, n = punkt
    return s + _weg(n) * ABSTAND, a


def _hinauf(punkt, w):
    """(Spitze, Achse, Länge) – der Weg beim Ein- und Austauchen: ab ZUGANG_HUB über dem Fräser
    vor der Wand (_vor_der_wand) die Achse entlang bis über das Rohteil. Erst ab dort mit Spiel:
    Unten steht die Stirn des gekippten Fräsers auf dem Fuß der Wand, um das Spiel breiter sänke
    ihr Rand in den Boden (dort prüft _geht)."""
    frei, a = _vor_der_wand(punkt)
    oben = w.oben + w.sicherheit
    laenge = (oben - frei.z) / max(a.z, 1e-6) - ZUGANG_HUB
    return (tuple(frei + a * ZUGANG_HUB), tuple(a), max(0.01, laenge))


def _erste_freie(folge, frei):
    """Die erste Stelle in `folge` (Indizes), an der `frei` gilt – None, wenn keine: erst in
    verdoppelten Schritten, dann halbiert; versperrt ist nur der Anfang (an der Ecke)."""
    schlecht, schritt = 0, 1
    while True:
        gut = min(schlecht + schritt, len(folge) - 1)
        if frei(folge[gut]):
            break
        if gut == len(folge) - 1:
            return None
        schlecht, schritt = gut, schritt * 2
    while gut - schlecht > 1:
        mitte = (gut + schlecht) // 2
        if frei(folge[mitte]):
            gut = mitte
        else:
            schlecht = mitte
    return folge[gut]


def _zugaenge(form, teile, w):
    """[(anfang, ende)] je Umlauf (Teil): An welcher Stelle er eintaucht und an welcher er
    austaucht – die Achse entlang muss der Fräser dort frei vom Teil sein. Unter einem Rand ist
    das am Anfang und Ende einer Wand oft nicht so: Dort hängt die Nachbarwand über (Manuels tiefe
    Tasche, „Kollision prüfen“: in der unteren Lage strich der Fräser beim Eintauchen 2,5 mm durch
    die Nachbarwand). Erst alle Enden auf einmal (_gehen), für die versperrten dann die erste
    freie Stelle (_erste_freie) – mit ZUGANG_SPIEL Luft: Im Eilgang strich er an der Tasche 0,04 mm
    an der Wand vorbei. (None, None): nirgends frei."""
    if not teile:
        return []
    enden = _gehen_hinauf(
        form, [_hinauf(t[i], w) for t in teile for i in (0, -1)], w.radius + ZUGANG_SPIEL
    )
    ergebnis = []
    for k, teil in enumerate(teile):
        n = len(teil)

        def frei(i, teil=teil):
            return geht_stueck(form, [_hinauf(teil[i], w)], w.radius + ZUGANG_SPIEL)[0]

        anfang = 0 if enden[2 * k] else _erste_freie(list(range(n)), frei)
        if anfang is None:
            ergebnis.append((None, None))
            continue
        ende = n - 1 if enden[2 * k + 1] else _erste_freie(list(range(n - 1, anfang - 1, -1)), frei)
        ergebnis.append((anfang, anfang if ende is None else ende))
    return ergebnis


def _gehen_hinauf(form, fragen, radius):
    """geht_stueck für `fragen` – ab PARALLEL_AB auf den Nebenrechnern."""
    if len(fragen) >= PARALLEL_AB:
        verteilt = _gehen_verteilt(form, fragen, radius)
        if verteilt is not None:
            return verteilt
    return geht_stueck(form, fragen, radius)


def _umlauf(teil, w, anfang=0, ende=None, keil=False):
    """[Stelle] – ein Umlauf mit An- und Abfahren: hinein bei der Stelle `anfang`, ABSTAND vor
    der Wand zurück zur ersten, den Umlauf, ABSTAND vor der Wand zurück bis `ende`, hinaus. `keil`:
    ein Umlauf vor der Wand (_versaetze), der nur den Keil nimmt – nie die Wand selbst."""
    ende = len(teil) - 1 if ende is None else ende
    ergebnis = []
    frei, a0 = _vor_der_wand(teil[anfang])
    oben = w.oben + w.sicherheit
    for hoehe, eilgang in ((w.sicher, True), (oben, True)):
        lam = max(0.0, (hoehe - frei.z) / max(a0.z, 1e-6))
        ergebnis.append(Stelle(tuple(frei + a0 * lam), tuple(a0), eilgang=eilgang))
    ergebnis.append(Stelle(tuple(frei), tuple(a0), eintauchen=True))
    for i in range(anfang - 1, -1, -1):
        s, a = _vor_der_wand(teil[i])
        ergebnis.append(Stelle(tuple(s), tuple(a), zufahrt=True))
    for s, a, _n in teil:
        ergebnis.append(Stelle(tuple(s), tuple(a), zufahrt=keil))
    for i in range(len(teil) - 1, ende - 1, -1):
        s, a = _vor_der_wand(teil[i])
        # Das erste Stück geht von der Wand weg, dort steht noch der Span.
        ergebnis.append(Stelle(tuple(s), tuple(a), zufahrt=i < len(teil) - 1))
    weg, a1 = _vor_der_wand(teil[ende])
    lam = max(0.0, (w.sicher - weg.z) / max(a1.z, 1e-6))
    ergebnis.append(Stelle(tuple(weg + a1 * lam), tuple(a1), eilgang=True))
    return ergebnis


def _laenge_und_zeit(punkte, w):
    """(mm im Vorschub, Minuten) – wie bahn.zeit, dazu dreht die Achse: Ändert sie ihre
    Richtung um die Senkrechte (an einer Tisch/Tisch-Maschine dreht C), zählt der Winkel in Grad
    wie mm (wie G93 in „Auf der Maschine prüfen“)."""
    from . import fahrzeit as fz

    vorschub = (w.vorschub or 1000.0) / 60.0
    eintauchen = (w.eintauchen or w.vorschub or 1000.0) / 60.0
    schnell = fz.EILGANG / 60.0
    a = fz.BESCHLEUNIGUNG
    saetze, laenge = [], 0.0
    for von, nach in zip(punkte, punkte[1:], strict=False):
        d = [q - p for p, q in zip(von.spitze, nach.spitze, strict=True)]
        if nach.eilgang:
            fest = fz.eilgangzeit(d, (schnell, schnell, schnell), (a, a, a))
            saetze.append(fz.Satz(0.0, schnell, a, fest=fest))
            continue
        weg = math.sqrt(sum(x * x for x in d))
        laenge += weg
        drehung = 0.0
        if math.hypot(von.achse[0], von.achse[1]) > 1e-3 and math.hypot(*nach.achse[:2]) > 1e-3:
            w0 = math.atan2(von.achse[1], von.achse[0])
            w1 = math.atan2(nach.achse[1], nach.achse[0])
            drehung = abs(math.degrees((w1 - w0 + math.pi) % (2 * math.pi) - math.pi))
        f = eintauchen if nach.eintauchen else vorschub
        saetze.append(fz.Satz(max(weg, drehung), f, a, tuple(d), tuple(d)))
    return laenge, sum(fz.zeiten(saetze)) / 60.0
