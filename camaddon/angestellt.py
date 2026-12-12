# SPDX-License-Identifier: LGPL-2.1-or-later
"""5 Achsen simultan, S2: der Kugelfräser angestellt (W-015, Spezifikation Strategien 16.3;
Manuel, 2026-10-04: „Ja, so bauen“ – nur so viel wie nötig, eine Rundachse).

Senkrecht schneidet ein Kugelfräser auf flachen Stellen mit der Spitze – dort ist die
Schnittgeschwindigkeit 0. Angestellt schneidet er mit dem Umfang. Die Kugel bleibt dabei, wo sie
ist: Nur die Achse kippt um ihre Mitte. Die Bahn des 3D-Schlichtens gilt also weiter, und mit ihr
alles, was sie liest – Restmaterial, Materialstand, das Bild in FreeCAD, ein Programm für eine
3-Achs-Maschine. Die Operation speichert ihre Bahn wie senkrecht und je Satz die Werkzeugachse
(`Werkzeugachsen`, achsen()); erst „Auf der Maschine prüfen“ und das Programm setzen die Spitze
um (Mitte − R · Achse) und rechnen die Rundachsen (befehle(): simultan.programm_ohne_tcpm, die
Mitte der Kugel auf der Geraden, G93).

**Wie weit:** nur so viel wie nötig – zwischen Achse und Flächennormale am Berührpunkt
mindestens `winkel` (WINKEL); ist die Fläche steiler, bleibt die Achse senkrecht. **Wohin:** nur
in einer Ebene – die Achse kippt um X oder um Y des Jobs (`um`), an der Maschine mit einer
Rundachse, die andere steht (kippachse()). An der Kuppel aus dem Versuch 6 % mehr Zeit als
senkrecht; Richtung frei kostete 136 %, fest voreilend 540 % (Spezifikation 16.3). Die Neigung
ändert sich längs der Bahn höchstens um AENDERUNG je mm und bleibt so nah an 0 wie erlaubt
(neigungen()); muss sie schneller, springt sie – die Kugel bleibt stehen, die Achse dreht um
ihre Mitte.

**Eilgänge:** Ein Rückzug nach oben behält die Achse; sonst fährt der Eilgang schon mit der
Achse des nächsten Schnitts – die Achse dreht sich über dem Teil, auf der sicheren Höhe (die
Spitze bleibt dabei auf der Geraden, simultan.verdichtet mit `eilgaenge`). Vor dem ersten Satz
fährt die Maschine auf die Schwenkhöhe, schwenkt und fährt darüber; am Ende wieder hinauf und
die Rundachsen auf 0 – wie 3+2 ohne Zyklus.

Läuft ohne Oberfläche.
"""

import math

import FreeCAD

from . import bahn as bn
from . import simultan as si
from .sprache import tr

WINKEL = 15.0  # Grad – so weit steht die Achse mindestens von der Flächennormale weg
LAENGE = 0.5  # mm – so lang ist ein Satz im Vorschub höchstens (eine Achse je Satz)
AENDERUNG = 2.0  # Grad je mm – so schnell ändert sich die Neigung längs der Bahn höchstens
KONTAKT = 0.05  # mm – so nah muss die Kugel dem Teil sein, damit seine Fläche zählt
UM = ("X", "Y", "frei", "frei_gesamt")  # beide freien Kandidaten im Simultanvergleich prüfen
SENKRECHT = (0.0, 0.0, 1.0)
KEINE = (0.0, 0.0, 0.0)  # in `Werkzeugachsen`: ein Satz ohne Bewegung
BEWEGUNG = ("G0", "G00", "G1", "G01")
EILGANG = ("G0", "G00")


# --- Die Bahn ---------------------------------------------------------------------------------


def gerade(punkte, laenge=LAENGE):
    """[bahn.Punkt] – Bögen als Geraden, Vorschubsätze in Stücken von höchstens `laenge`: Ein
    Satz hat eine Werkzeugachse, längs der Bahn ändert sie sich."""
    if not punkte:
        return []
    ergebnis = [punkte[0]]
    for von, nach in zip(punkte, punkte[1:], strict=False):
        if nach.eilgang:
            ergebnis.append(nach)
            continue
        weg = bn.weg(von, nach)
        n = max(1, int(math.ceil(weg / laenge - 1e-9)))
        if nach.bogen is not None:
            mx, my, uhr = nach.bogen
            r = math.hypot(von.x - mx, von.y - my)
            w = bn.winkel(von, nach)
            a0 = math.atan2(von.y - my, von.x - mx)
        for i in range(1, n + 1):
            t = i / n
            if i == n:
                x, y = nach.x, nach.y
            elif nach.bogen is not None:
                a = a0 - w * t if uhr else a0 + w * t
                x, y = mx + r * math.cos(a), my + r * math.sin(a)
            else:
                x, y = von.x + (nach.x - von.x) * t, von.y + (nach.y - von.y) * t
            ergebnis.append(
                bn.Punkt(
                    False,
                    x,
                    y,
                    von.z + (nach.z - von.z) * t,
                    eintauchen=nach.eintauchen,
                    anteil=nach.anteil,
                )
            )
    return ergebnis


# --- Die Achse --------------------------------------------------------------------------------


def gekippt(neigung, um):
    """Die Werkzeugachse (x, y, z), um `neigung` Grad um X oder Y des Jobs gekippt."""
    a = math.radians(neigung)
    if um == "Y":
        return (math.sin(a), 0.0, math.cos(a))
    return (0.0, -math.sin(a), math.cos(a))


def verboten(normale, um, winkel=WINKEL):
    """(von, bis) in Grad: Neigungen um `um`, bei denen die Achse der Flächennormale näher steht
    als `winkel` – None, wenn jede passt (die Fläche fällt quer zur Kippebene steil genug)."""
    nx, ny, nz = normale
    quer = nx if um == "Y" else -ny  # die Normale in Richtung des Kippens
    rho = math.hypot(quer, nz)
    c = math.cos(math.radians(winkel))
    if rho <= c:
        return None
    phi = math.degrees(math.atan2(quer, nz))
    delta = math.degrees(math.acos(c / rho))
    return (phi - delta, phi + delta)


def neigungen(wege, verbote, aenderung=AENDERUNG):
    """[Grad] je Stelle: so nah an 0, wie es geht – außerhalb ihres Verbots (`verbote`: (von, bis)
    oder None) und von der Stelle davor (`wege`: mm bis hierher) aus höchstens `aenderung` je mm.
    Geht das nicht, die Grenze des Verbots, die der Neigung davor am nächsten liegt (ein
    Sprung)."""
    ergebnis = []
    davor = 0.0
    for weg, verbot in zip(wege, verbote, strict=True):
        spiel = aenderung * weg
        unten, oben = davor - spiel, davor + spiel
        neigung = min(max(0.0, unten), oben)
        if verbot is not None and verbot[0] < neigung < verbot[1]:
            im_spiel = [g for g in verbot if unten - 1e-9 <= g <= oben + 1e-9]
            if im_spiel:
                neigung = min(im_spiel, key=abs)
            else:
                neigung = min(verbot, key=lambda g: (abs(g - davor), abs(g)))
        ergebnis.append(neigung)
        davor = neigung
    return ergebnis


PARALLEL_AB_SPITZEN = 400  # ab so vielen ungerechneten Spitzen rechnen die Nebenrechner


def normalen(form, spitzen, radius, aufmass=0.0, kontakt=KONTAKT, cache=None, fortschritt=None):
    """[(x, y, z) oder None] – je Spitze der Kugel (senkrecht, Radius `radius`) die Normale der
    Fläche, wo sie das Teil `form` berührt; None, wo sie es nicht berührt (mehr als `kontakt`
    weg – über dem Teil). `aufmass`: so viel bleibt stehen, die Kugel berührt um es weiter
    außen. Viele neue Spitzen rechnen die Nebenrechner in Stücken (P-2026-10-09-12); was im
    `cache` steht, kommt von dort."""
    cache = {} if cache is None else cache
    schluessel = [_schluessel(p, radius, aufmass, kontakt) for p in spitzen]
    fehlend = []
    gesehen = set()
    for key, p in zip(schluessel, spitzen, strict=True):
        if key not in cache and key not in gesehen:
            gesehen.add(key)
            fehlend.append(p)
    if len(fehlend) >= PARALLEL_AB_SPITZEN:
        # Zuerst der Rechenkern (Fußpunkt auf den genauen Flächen, P-2026-12-12-21): Was er sicher
        # weiß, steht danach im Cache; nur der Rest (Fußpunkt auf einer Kante, unklare Stellen)
        # geht wie bisher an OpenCascade.
        fehlend = _normalen_kern(form, fehlend, radius, aufmass, kontakt, cache)
    if len(fehlend) >= PARALLEL_AB_SPITZEN:
        neu = _normalen_verteilt(form, fehlend, radius, aufmass, kontakt, fortschritt)
        if neu is not None:
            for p, n in zip(fehlend, neu, strict=True):
                cache[_schluessel(p, radius, aufmass, kontakt)] = n
    ergebnis = []
    for i, (key, p) in enumerate(zip(schluessel, spitzen, strict=True)):
        if fortschritt is not None and i % 256 == 0 and not fortschritt(i / max(1, len(spitzen))):
            raise ValueError(tr("s5p.fehler.unvollstaendig"))
        if key not in cache:
            cache[key] = _normale(form, p, radius, aufmass, kontakt)
        ergebnis.append(cache[key])
    return ergebnis


def _schluessel(spitze, radius, aufmass, kontakt):
    x, y, z = spitze
    return (radius, aufmass, kontakt, round(x, 9), round(y, 9), round(z, 9))


def _normale(form, spitze, radius, aufmass, kontakt):
    """Die Normale an einer Spitze (siehe normalen) – ein distToShape."""
    import Part

    x, y, z = spitze
    mitte = FreeCAD.Vector(x, y, z + radius)
    try:
        abstand, paare, _info = form.distToShape(Part.Vertex(mitte))
    except Exception:  # eine Form, mit der OpenCascade nicht rechnen kann: senkrecht
        return None
    if not paare or abstand < 1e-9 or abstand > radius + aufmass + kontakt:
        return None
    n = mitte - paare[0][0]
    n.normalize()
    return (n.x, n.y, n.z)


KERN_FLAECHEN_HOECHSTENS = 300  # darüber liest das Auslesen der Flächen länger, als es spart
_kern_teile = {}  # Kennung der Form -> Schlüssel im Kern (kern.flaechen_ablegen), höchstens zwei


def _kern_schluessel(form):
    """Der Schlüssel, unter dem der Kern die Flächen von `form` kennt – None, wenn er sie nicht
    bekommt (kein Kern, im Nebenrechner, zu viele Flächen, ein Teil aus einem STL)."""
    import os

    from . import flaechen_nurbs, kern, stl_teil
    from . import vierachs_flaechen as vf
    from . import vierachs_huelle as vh

    if os.environ.get("CAMADDON_ARBEITER") == "1" or not kern.bereit():
        return None
    try:
        kennung = vf.kennung(form)
    except Exception:
        return None
    if kennung in _kern_teile:
        return _kern_teile[kennung]
    schluessel = None
    if len(form.Faces) <= KERN_FLAECHEN_HOECHSTENS and stl_teil.flaechennetz_fuer(form) is None:
        fnetz = vf.vernetze(form, vh.TOLERANZ)
        # Das Netz darf laut OpenCascade um die Toleranz abweichen; dem Kern das Doppelte nennen
        # (zu groß kostet nur Zeit, zu klein wäre falsch).
        schluessel = kern.flaechen_ablegen(
            flaechen_nurbs.flaechen(form),
            fnetz.netz.punkte,
            fnetz.netz.dreiecke,
            fnetz.flaeche,
            2 * vh.TOLERANZ,
            flaechen_nurbs.kanten(form),
        )
    _kern_teile[kennung] = schluessel
    while len(_kern_teile) > 2:
        del _kern_teile[next(iter(_kern_teile))]
    return schluessel


def _normalen_kern(form, spitzen, radius, aufmass, kontakt, cache):
    """Trägt in `cache` die Normalen ein, die der Rechenkern sicher weiß (Rechnung 30), und gibt
    die Spitzen zurück, die er offen lässt – alle, wenn er nicht rechnen kann. Dieselbe Regel wie
    _normale: die Richtung vom nächsten Punkt des Teils zur Kugelmitte, None außer Reichweite."""
    import numpy as np

    from . import kern

    for _versuch in range(2):
        schluessel = _kern_schluessel(form)
        if schluessel is None:
            return spitzen
        mitten = np.asarray(spitzen, dtype=float).reshape(-1, 3) + (0.0, 0.0, radius)
        weit = radius + aufmass + kontakt
        werte = kern.fusspunkte(schluessel, mitten, weit)
        if werte is not None:
            break
        _kern_teile.clear()  # der Kern hat das Teil nicht mehr: einmal neu ablegen
    else:
        return spitzen
    zustand = werte[:, 0]
    abstand = werte[:, 1]
    offen = []
    for i, p in enumerate(spitzen):
        if zustand[i] == kern.FUSS_ZU_WEIT:
            n = None
        elif zustand[i] != kern.FUSS_SICHER and zustand[i] != kern.FUSS_KANTE:
            offen.append(p)
            continue
        elif abstand[i] < 1e-9 or abstand[i] > weit:
            n = None
        else:
            v = (mitten[i] - werte[i, 2:5]) / abstand[i]
            n = (float(v[0]), float(v[1]), float(v[2]))
        cache[_schluessel(p, radius, aufmass, kontakt)] = n
    return offen


def normalen_stueck(form, spitzen, radius, aufmass, kontakt):
    """Die Normalen dieser Spitzen – ein Stück, im Nebenrechner."""
    return [_normale(form, p, radius, aufmass, kontakt) for p in spitzen]


def _normalen_verteilt(form, spitzen, radius, aufmass, kontakt, fortschritt):
    """Die Normalen in Stücken auf den Nebenrechnern (die Form einmal je Arbeiter); None ohne
    sie – dann rechnet der Aufrufer selbst."""
    from . import nebenrechner as nr

    pool = nr.pool()
    if not pool.verfuegbar() or pool.anzahl < 2:
        return None
    gemeinsam = nr.form_gemeinsam(pool, form)
    bereiche = nr.stuecke(len(spitzen), pool.anzahl, je_arbeiter=4, mindestens=50)
    auftraege = [
        pool.auftrag(
            "angestellt", "normalen_stueck", gemeinsam, spitzen[a:b], radius, aufmass, kontakt
        )
        for a, b in bereiche
    ]

    def zwischendurch():
        # Mit Fortschritt (ein Fenster mit „Abbrechen“) Maus und Tastatur, sonst – mitten in der
        # Neuberechnung einer Operation – ohne (P-2026-10-10-45; W-036).
        if fortschritt is None:
            nr.ereignisse_ohne_eingaben()
            return True
        nr.ereignisse()
        return fortschritt(nr.fortschritt_von(auftraege) * 0.99) is not False

    try:
        teile = pool.warten(auftraege, zwischendurch)
    except nr.Abgebrochen:
        raise ValueError(tr("s5p.fehler.unvollstaendig")) from None
    except nr.Fehler as fehler:
        FreeCAD.Console.PrintWarning(
            f"CAM-Addon: Normalen auf den Nebenrechnern gescheitert, rechne hier: {fehler}\n"
        )
        return None
    return [n for teil in teile for n in teil]


def vorausblick(normalen):
    """In Luftsätzen die Richtung der nächsten Kontaktstelle schon vorbereiten."""
    ergebnis, danach = list(normalen), None
    for i in range(len(ergebnis) - 1, -1, -1):
        if ergebnis[i] is not None:
            danach = ergebnis[i]
        else:
            ergebnis[i] = danach
    return ergebnis


def achsen(
    befehle,
    form,
    radius,
    aufmass=0.0,
    um="X",
    winkel=WINKEL,
    aenderung=AENDERUNG,
    vorausschau=False,
    normalen_cache=None,
    fortschritt=None,
):
    """[(x, y, z)] je Befehl (Path.Command, senkrecht gerechnet): die Werkzeugachse im Job –
    KEINE bei einem Satz ohne Bewegung. Im Vorschub aus der Fläche am Berührpunkt (verboten,
    neigungen); ein Eilgang nach oben behält die Achse davor, jeder andere nimmt die des nächsten
    Vorschubs."""
    if um in ("frei", "frei_gesamt"):
        from . import anstellung_frei

        return anstellung_frei.achsen(
            befehle,
            form,
            radius,
            aufmass,
            winkel,
            normalen_cache,
            fortschritt,
            gesamt=um == "frei_gesamt",
        )
    stellen = []  # (Index des Befehls, Punkt, Eilgang)
    stand = [None, None, None]
    for i, befehl in enumerate(befehle):
        name = befehl.Name.upper()
        if name not in BEWEGUNG:
            continue
        werte = befehl.Parameters
        stand = [float(werte[k]) if k in werte else stand[j] for j, k in enumerate("XYZ")]
        if None not in stand:
            stellen.append((i, tuple(stand), name in EILGANG))
    vorschub = [s for s in stellen if not s[2]]
    flaeche = normalen(
        form,
        [p for _i, p, _e in vorschub],
        radius,
        aufmass,
        cache=normalen_cache,
        fortschritt=fortschritt,
    )
    if vorausschau:
        flaeche = vorausblick(flaeche)
    wege, davor = [], None
    for _i, p, _e in vorschub:
        wege.append(math.dist(davor, p) if davor is not None else 0.0)
        davor = p
    verbote = [verboten(n, um, winkel) if n is not None else None for n in flaeche]
    je_satz = {
        i: gekippt(w, um)
        for (i, _p, _e), w in zip(vorschub, neigungen(wege, verbote, aenderung), strict=True)
    }
    ergebnis = [KEINE] * len(befehle)
    letzte, punkt_davor = None, None
    naechste = [None] * len(stellen)  # je Stelle die Achse des nächsten Vorschubs
    kommend = None
    for k in range(len(stellen) - 1, -1, -1):
        i, _p, eilgang = stellen[k]
        if not eilgang:
            kommend = je_satz[i]
        naechste[k] = kommend
    for k, (i, p, eilgang) in enumerate(stellen):
        if not eilgang:
            achse = je_satz[i]
        elif letzte is not None and _nach_oben(punkt_davor, p):
            achse = letzte
        else:
            achse = naechste[k] or letzte or SENKRECHT
        ergebnis[i] = achse
        letzte, punkt_davor = achse, p
    return ergebnis


def _nach_oben(von, nach):
    """Fährt der Satz `von` → `nach` nur hinauf (X, Y bleiben)?"""
    return (
        von is not None
        and abs(von[0] - nach[0]) < 1e-6
        and abs(von[1] - nach[1]) < 1e-6
        and nach[2] >= von[2]
    )


def kippachse(maschine):
    """„X“ oder „Y“: um welche Achse des Jobs die Werkzeugachse an `maschine` (schwenken.Maschine)
    mit einer Rundachse kippt – die erste, die das Werkzeug aus der Senkrechten neigt. None,
    wenn keine es tut (keine 5-Achs-Maschine)."""
    loesungen = maschine.loese(FreeCAD.Vector(*SENKRECHT))
    if not loesungen:
        return None
    grund = dict(loesungen[0])
    for achse in maschine.rundachsen:
        versuch = dict(grund)
        versuch[achse.buchstabe] = grund[achse.buchstabe] + 1.0
        d = maschine.richtung(versuch)
        if math.hypot(d.x, d.y) > 1e-3:
            return "X" if abs(d.y) >= abs(d.x) else "Y"
    return None


# --- Die Operation ----------------------------------------------------------------------------


def ist_angestellt(op):
    """Hat die Operation Werkzeugachsen (eine Bahn mit angestelltem oder weggekipptem
    Kugelfräser, wegkippen.py, oder unter dem Rand, hinterschnitt_bahn)?"""
    gekippt = (
        getattr(op, "Anstellen", False)
        or getattr(op, "Wegkippen", False)
        or str(getattr(op, "Richtung", "")) == "hinterschnitt"
    )
    return bool(gekippt) and bool(getattr(op, "Werkzeugachsen", None))


def radius_von(op):
    """Der Radius des Kugelfräsers der Operation – None, wenn er keiner ist."""
    from . import vierachs_operation as vo

    tc = getattr(op, "ToolController", None)
    form = vo.form_des_controllers(tc) if tc is not None else None
    if form is None or not form.nur_kugel:
        return None
    return float(form.radius)


def punkte(befehle, achsen_je_satz, radius):
    """[simultan.Punkt] – die Sätze (senkrecht gerechnet) mit ihren Achsen: die Spitze um die
    Mitte der Kugel gekippt (Mitte − R · Achse). Sätze, bevor X, Y und Z bekannt sind (der übliche
    erste „G0 Z…“), fallen weg – davor fährt die Maschine auf die Schwenkhöhe."""
    ergebnis = []
    stand = [None, None, None]
    achse = SENKRECHT
    for befehl, neu in zip(befehle, achsen_je_satz, strict=True):
        name = befehl.Name.upper()
        if name not in BEWEGUNG:
            continue
        werte = befehl.Parameters
        stand = [float(werte[k]) if k in werte else stand[j] for j, k in enumerate("XYZ")]
        if tuple(neu) != KEINE:
            achse = tuple(neu)
        if None in stand:
            continue
        mitte = (stand[0], stand[1], stand[2] + radius)
        spitze = tuple(m - radius * a for m, a in zip(mitte, achse, strict=True))
        ergebnis.append(
            si.Punkt(spitze, achse, eilgang=name in EILGANG, vorschub=float(werte.get("F", 0.0)))
        )
    return ergebnis


def befehle(op, maschine, rohteil=None, tcpm=False, bei_null=False):
    """Die Sätze der Operation, wie `maschine` (schwenken.Maschine) sie fährt: die Spitze um die
    Mitte der Kugel gekippt (punkte), die Mitte auf der Geraden (simultan.befehle_auf_maschine
    mit dem Radius als Bezug; `rohteil` ohne: das des Jobs); mit `tcpm` für eine Steuerung, die
    die Spitze führt (simultan.befehle_mit_tcpm). ValueError mit einem Satz, wenn es nicht
    geht."""
    if rohteil is None:
        rohteil = rohteil_von(op)
    radius = radius_von(op)
    if radius is None:
        raise ValueError(tr("an.fehler.kugel", operation=op.Label))
    alle = list(op.Path.Commands)
    achsen_je_satz = [tuple(v) for v in op.Werkzeugachsen]
    if len(achsen_je_satz) != len(alle):
        raise ValueError(tr("an.fehler.veraltet", operation=op.Label))
    punkte_ = punkte(alle, achsen_je_satz, radius)
    if tcpm:
        return si.befehle_mit_tcpm(maschine, punkte_, rohteil, radius, bei_null=bei_null)
    toleranz = (
        min(si.TOLERANZ, 0.00025) if float(getattr(op, "BahnGrathoehe", 0.0)) > 0 else si.TOLERANZ
    )
    return si.befehle_auf_maschine(
        maschine,
        punkte_,
        rohteil,
        radius,
        toleranz=toleranz,
        materialdaten=getattr(op, "_pruefmaterial", None),
    )


def rohteil_von(op):
    """Die Form des Rohteils im Job der Operation – None ohne."""
    for gruppe in op.InList:
        for job in [gruppe, *gruppe.InList]:
            operationen = getattr(job, "Operations", None)
            if operationen is not None and op in getattr(operationen, "Group", []):
                return getattr(getattr(job, "Stock", None), "Shape", None)
    return None
