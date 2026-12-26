# SPDX-License-Identifier: LGPL-2.1-or-later
"""Im Freien schnell – für jede Strategie (Manuel, 2026-10-04: „wenn es frei ist und da kein
Material ist … muss ich nicht langsam fahren, gib Gas bis kurz davor, bevor es wieder langsam
weiter geht .. bei allen Strategien .. egal was das ist“).

Die Bahn (bahn.Punkt) wird im Materialstand vor der Operation abgefahren (restmaterial.Quader,
wie raeumen_bahn.last). Ein Stück im Vorschub auf gleicher Höhe ist frei, wenn im Umkreis
R + RAND um seinen Weg nichts über der Spitze steht – vorsichtig gerechnet: An einer Wand oder
über einem Aufmaß zählt das Teil selbst als Material, dort bleibt der Schnittvorschub. Freie
Stücke, zusammen mindestens MINDEST mm lang, fahren mit dem Freivorschub (G1 – ein G0 fährt
auf vielen Steuerungen keine Gerade); die letzten VORLAUF mm vor dem nächsten Material bleiben
langsam – das Bremsen davor macht die Vorausschau der Steuerung. Auch Eintauchen und Rampen auf
einer Geraden (seit 2026-11-28: im Freien hinab bis VORLAUF vor dem Material im Freivorschub; die Wege
zählen im Raum). Eilgänge bleiben, wie sie sind; ein Bogen wird nur ganz schnell oder gar nicht,
eine Helix gar nicht.

Unten bleiben (unnoetiges Abheben weg, Manuel: „unnötige Bewegungen … kannst du auch ohne mich
einfach wegbügeln“): Hebt die Bahn am Ende eines Laufs im Eilgang ab, fährt hinüber und taucht
an einem Punkt auf derselben Höhe oder tiefer wieder ein (am Testteil beim 3D-Schruppen jeder
Lagenwechsel in der Mulde: 15–23 mm hinauf und wieder hinab für 3–10 mm hinüber), fährt sie
stattdessen auf ihrer Höhe hinüber – wenn der gerade Weg dort im Umkreis R + RAND frei ist, auch
am Rand des Rohteils (wie tief daneben, sagt das Einrichtblatt). Ist er dort nicht frei (am
Ende einer Lage berührt der Fräser die Wand), hebt sie nur LINK_LUFT über das höchste Material im
Umkreis R + RAND des Weges ab, statt bis zur Sicherheitshöhe. Und: Folgt auf einen senkrechten
Eilgang hinab ein senkrechtes Eintauchen, geht der Eilgang bis LINK_LUFT über das Material dort
– die Bahn weiß nicht, was sie selbst schon geräumt hat (an der Platte tauchte das Räumen viermal
23 mm durch die schon geräumte Tasche) –, auch am Rand und neben dem Rohteil.

Auf allen Kernen (Manuel, 2026-10-23: „bitte immer darauf achten das alle resourcen genutzt
werden“): Jeder Satz wird gegen das Material geprüft, das die Sätze davor ließen – der Reihe
nach. Abtragen ist aber ein Minimum (Reihenfolge egal): Die Bahn geht in Stücken an die
Nebenrechner, zuerst rechnet jedes nur seinen Abtrag (abtrag_stueck), daraus ergibt sich mit
np.minimum der Stand vor jedem Stück; dann geht jedes Stück von seinem Stand aus Satz für Satz ab
(abfahren_stueck) – alle gleichzeitig, je mit dem Ausschnitt des Materials, den es erreicht.
Kennt der Rechenkern die Rechnung 40, geht es ohne Nebenrechner: Strecken von Sätzen ohne Eilgang
prüft und trägt er in einer Frage ab (_strecke_im_kern) – dieselben Antworten.
"""

import math

import numpy as np

from . import bahn as bn
from . import fahrzeit as fz
from . import fraeserform as ff
from . import shape_caches

FREIVORSCHUB = fz.EILGANG  # mm/min – ohne Maschine (oder ohne ihren Höchstvorschub)
VORLAUF = 2.0  # mm vor dem Material bleibt der Schnittvorschub
MINDEST = 5.0  # mm – kürzere freie Stücke lohnen das Beschleunigen nicht
RAND = 1.0  # mm über den Radius hinaus muss es frei sein
SEHNE = 1.0  # mm – so fein wird nachgesehen
GLEICH = 0.05  # mm
_HOEHE_GLEICH = 1e-6  # mm – so gleich müssen Höhen für _ohne_ausflug sein
FERTIG_GLEICH = 0.005  # mm – a new way may lie at most this much below the finished part (_frei)
ABTRAG_SCHMALER = 0.005  # mm – um so viel kleiner trägt der Fräser hier ab (_schmaler)
LINK_LUFT = (
    2.0  # mm – so hoch über dem höchsten Material fährt ein Weg, der nicht unten bleibt (wie der
)
# Sicherheitsabstand der Strategien; das Raster des Materialstands ist 0,5 mm)
# Sehnen (etwa): darunter geht schneller() die Bahn selbst ab – Senden und Starten kosteten mehr,
# als die Nebenrechner sparen (am Testteil das Räumen: rund 1,8 s auf einem Kern beim „Anlegen“).
VERTEILT_AB = 2000
STUECKE_JE_ARBEITER = 2  # wer früher fertig ist, nimmt das nächste


def _frei(q, a, b, weite, fertig_zaehlt=False, enden_gelten=False):
    """Steht im Umkreis `weite` (Radius + RAND) um den Weg a → b (die Spitze) nichts über der
    Spitze? Für die Frage „Freivorschub?“ zählt das Fertigteil (`q.soll`) nicht als Material –
    außer dort, wo der Fräser bis auf eine Zelle an eine fertige Wand herankommt. Mit
    `fertig_zaehlt` zählt es ganz: für einen neuen Weg, der nirgends anstoßen darf
    (_unten_bleiben). Mit `enden_gelten` zählt nicht, was hinter dem Anfang oder hinter dem Ende
    liegt (am nächsten zu a oder zu b selbst): Dort steht der Fräser in der Bahn ohnehin – die
    Wand, an der er eben noch schnitt, sperrt den Weg von ihr weg nicht."""
    z = min(a[2], b[2])
    x0, x1 = min(a[0], b[0]) - weite, max(a[0], b[0]) + weite
    y0, y1 = min(a[1], b[1]) - weite, max(a[1], b[1]) + weite
    i0, i1 = np.searchsorted(q.x, x0), np.searchsorted(q.x, x1, side="right")
    j0, j1 = np.searchsorted(q.y, y0), np.searchsorted(q.y, y1, side="right")
    if i1 <= i0 or j1 <= j0:
        return True  # neben dem Rohteil
    h = q.h[i0:i1, j0:j1]
    hoch = h > z + GLEICH
    fertig = None
    soll = getattr(q, "soll", None)
    if soll is not None and fertig_zaehlt:
        # A new way may not cut into the finished part, not even by GLEICH (that is for the raster of
        # the stock): across the head of the ghost it lay 0.045 mm too deep (2026-12-26).
        hoch = hoch | (soll[i0:i1, j0:j1] > z + FERTIG_GLEICH)
    elif soll is not None:
        # Nur, was über dem Fertigteil steht: Eine fertige Wand daneben ist kein Material, vor dem
        # der Fräser langsam fahren muss (Manuel, 2026-11-06, am Testteil: „noch relativ viel in
        # der Luft“ – am Rand geräumter Böden fuhr er die Wand entlang im Arbeitsvorschub).
        roh = h > soll[i0:i1, j0:j1] + GLEICH
        fertig = hoch & ~roh
        hoch = hoch & roh
    if not hoch.any() and (fertig is None or not fertig.any()):
        return True
    gx, gy = np.meshgrid(q.x[i0:i1], q.y[j0:j1], indexing="ij")
    dx, dy = b[0] - a[0], b[1] - a[1]
    laenge2 = dx * dx + dy * dy
    if laenge2 > 1e-12:
        t = np.clip(((gx - a[0]) * dx + (gy - a[1]) * dy) / laenge2, 0.0, 1.0)
    else:
        t = np.zeros_like(gx)
    abstand = np.hypot(gx - (a[0] + t * dx), gy - (a[1] + t * dy))
    if enden_gelten:
        hoch = hoch & (t > 0.0) & (t < 1.0)
    if bool((hoch & (abstand <= weite)).any()):
        return False
    if fertig is not None and fertig.any():
        # Eine fertige Wand, an die der Fräser bis auf eine Zelle herankommt: Ein Aufmaß, das
        # schmaler ist als das Raster, steht zwischen zwei Knoten und ist nicht zu sehen – dort
        # sind Stand und Fertigteil an jedem Knoten gleich. Bis 0.366.1 lief so der Schlichtzug an
        # einer Wand mit 0,3 mm Aufmaß ganz im Freivorschub, wenn kein Knoten im Aufmaß lag
        # (nachgestellt am 2026-11-13: Wand bei x 50, Raster 0,5 – 120 mm mit dem Zehnfachen).
        nah = max(weite - RAND, 0.0) + float(q.x[1] - q.x[0])
        return not bool((fertig & (abstand <= nah)).any())
    return True


def _sehnen(von, nach):
    """Die Sehnen von `von` nach `nach` (Bögen gesehnt), je höchstens SEHNE lang."""
    from . import materialstand as mst

    ergebnis = []
    for a, b in mst.sehnen(von, nach):
        # Nach der Länge im Raum: Ein senkrechtes Stück war bis 0.406 eine einzige Sehne – geprüft
        # an ihrem tiefsten Punkt, also nie frei, wenn unten Material wartet (Räumen am Sechskant:
        # 3 × 25 mm hinab neben dem Rohteil im Eintauchvorschub).
        n = max(1, int(math.ceil(math.dist(a, b) / SEHNE)))
        for k in range(n):
            ergebnis.append(
                (
                    tuple(a[i] + (b[i] - a[i]) * k / n for i in range(3)),
                    tuple(a[i] + (b[i] - a[i]) * (k + 1) / n for i in range(3)),
                )
            )
    return ergebnis


def schneller(punkte, form, quader, vorschub, freivorschub=FREIVORSCHUB):
    """(Punkte, Weg in mm, der jetzt schnell fährt): die Bahn `punkte` mit dem Freivorschub
    (mm/min) auf den freien Stücken – `quader` (restmaterial.Quader) ist das Material vor der
    Operation (danach unbrauchbar: abgetragen oder nicht), `vorschub` ihr Schnittvorschub
    (mm/min)."""
    if vorschub <= 0 or freivorschub <= vorschub * 1.01 or len(punkte) < 2:
        return list(punkte), 0.0
    anteil_frei = freivorschub / vorschub
    weite = float(form.radius) + RAND
    punkte = list(punkte)
    # 1. Abfahren (_abfahren) – auf den Nebenrechnern, wenn es sich lohnt.
    # Mit dem Rechenkern (Rechnung 40) hier: Er ist allein schneller als alle Nebenrechner.
    verteilt = None
    if not _strecken_im_kern(quader, punkte):
        verteilt = _abfahren_verteilt(punkte, form, quader, weite)
    if verteilt is not None:
        punkte, saetze = verteilt
    else:
        saetze = _abfahren(punkte, form, quader, weite)
    # 2. Rückwärts: wie weit bis zum nächsten Material (ein Eilgang beendet die Fahrt); vorwärts:
    # wie lang das freie Stück ist, in dem eine Sehne liegt.
    flach = [e for _f, eintraege in saetze for e in eintraege]
    grenze = []
    for (_f, eintraege), nach in zip(saetze, punkte[1:], strict=True):
        grenze.extend([nach.eilgang] * len(eintraege))
    bis = [0.0] * len(flach)
    weiter = math.inf
    for k in range(len(flach) - 1, -1, -1):
        if grenze[k]:
            weiter = math.inf
        elif not flach[k][3]:
            weiter = 0.0
        bis[k] = weiter
        if not grenze[k] and flach[k][3]:
            weiter += flach[k][2]
    lauf = [0.0] * len(flach)
    k = 0
    while k < len(flach):
        if not flach[k][3]:
            k += 1
            continue
        m = k
        while m < len(flach) and flach[m][3]:
            m += 1
        summe = sum(e[2] for e in flach[k:m])
        for i in range(k, m):
            lauf[i] = summe
        k = m
    schnell_flags = [
        flach[i][3] and lauf[i] >= MINDEST and bis[i] >= VORLAUF for i in range(len(flach))
    ]
    # 3. Neue Punkte: ein Satz, wo schnell und langsam wechseln, geteilt (Geraden); ein Bogen
    # nur ganz.
    neu = [punkte[0]]
    schnell_weg = 0.0
    k = 0
    for (frage, eintraege), von_p, nach in zip(saetze, punkte, punkte[1:], strict=False):
        von_z = von_p.z
        flags = schnell_flags[k : k + len(eintraege)]
        k += len(eintraege)
        if not frage or not any(flags):
            neu.append(nach)
            continue
        if nach.bogen is not None:
            if all(flags):
                anteil = max(anteil_frei, float(nach.anteil))
                neu.append(
                    bn.Punkt(False, nach.x, nach.y, nach.z, False, nach.bogen, anteil, nach.notiz)
                )
                schnell_weg += sum(e[2] for e in eintraege)
                continue
            # Ein Bogen, der zum Teil frei ist: in Teilbögen um denselben Mittelpunkt, je Wechsel
            # einer (die Enden der Sehnen liegen auf ihm) – sonst fuhr er ganz langsam, weil die
            # letzten VORLAUF mm vor dem Material langsam bleiben (am Testteil das 3D-Schruppen: je
            # Lage ein Bogen von 9,4 mm im Arbeitsvorschub durch die Luft).
            for i, (_a, b, _laenge, _ist_frei) in enumerate(eintraege):
                letzte = i == len(eintraege) - 1
                if not letzte and flags[i] == flags[i + 1]:
                    continue
                anteil = max(anteil_frei, float(nach.anteil)) if flags[i] else float(nach.anteil)
                x, y = (nach.x, nach.y) if letzte else (b[0], b[1])
                notiz = nach.notiz if letzte else None
                neu.append(bn.Punkt(False, x, y, nach.z, False, nach.bogen, anteil, notiz))
            schnell_weg += sum(e[2] for e, f in zip(eintraege, flags, strict=True) if f)
            continue
        for i, (_a, b, _laenge, _ist_frei) in enumerate(eintraege):
            letzte = i == len(eintraege) - 1
            if not letzte and flags[i] == flags[i + 1]:
                continue
            anteil = max(anteil_frei, float(nach.anteil)) if flags[i] else float(nach.anteil)
            # Die Notiz (Kontur mit Radiuskorrektur) gilt dem Ende des Satzes: am letzten Stück.
            notiz = nach.notiz if letzte else None
            # Waagrecht wie bisher auf der Höhe des Endes, schräg auf der Höhe der Sehne.
            z = nach.z if letzte or abs(nach.z - von_z) <= GLEICH else b[2]
            # Was vom Eintauchen langsam bleibt, bleibt im Eintauchvorschub.
            ein = bool(nach.eintauchen) and not flags[i]
            neu.append(bn.Punkt(False, b[0], b[1], z, ein, None, anteil, notiz))
        schnell_weg += sum(e[2] for e, f in zip(eintraege, flags, strict=True) if f)
    return _ohne_rueckweg(_ohne_ausflug(neu)), schnell_weg


def _abfahren(punkte, form, quader, weite, im_stueck=False):
    """Schritt 1 von schneller(): je Satz seine Sehnen, je Sehne [a, b, Länge, frei] und ob der
    Satz in Frage kommt – [(Frage, Einträge)]. Davor, wo die Bahn unnötig abhebt, unten bleiben
    (_unten_bleiben, _tiefer_im_eilgang, _eilgang_nicht_hinein) – gegen das Material genau an
    dieser Stelle; danach trägt der Satz ab. `punkte` und `quader` werden verändert. Mit
    `im_stueck` (in einem Nebenrechner) verteilt das Abtragen nicht weiter."""
    saetze = []
    strecken = _strecken_im_kern(quader, punkte)
    im_kern = _feld_im_kern(quader, _sehnenzahl(punkte) if strecken else len(punkte) - 1)
    teil = _teil_im_kern(quader) if strecken and im_kern is not None else None
    strecken = strecken and teil is not None
    hoechstens = STRECKE_HOECHSTENS
    i = 0
    while i < len(punkte) - 1:
        _unten_bleiben(punkte, i, quader, weite)
        _tiefer_im_eilgang(punkte, i, quader, float(form.radius))
        _eilgang_nicht_hinein(punkte, i, quader, form)
        _daneben_hinab(punkte, i, quader, form)
        if strecken and im_kern is not None and not punkte[i + 1].eilgang:
            fertig, hoechstens = _strecke_im_kern(
                punkte, i, quader, im_kern, teil, form, weite, hoechstens
            )
            if fertig is None:
                im_kern = None  # das Feld im Kern ist nicht mehr verlässlich
            elif fertig:
                saetze.extend(fertig)
                i += len(fertig)
                continue
        von, nach = punkte[i], punkte[i + 1]
        i += 1
        sehnen = _sehnen(von, nach)
        frage, schon = _in_frage(von, nach)
        # Je Satz gegen das Material vor ihm geprüft (was er selbst wegnimmt, zählt noch – das
        # ist vorsichtiger), dann auf einmal abgetragen.
        # Die Länge im Raum: Senkrecht hinab zählt der Weg, nicht null (MINDEST, VORLAUF).
        eintraege = [
            [a, b, math.dist(a, b), frage and (schon or _frei_sehne(quader, a, b, form, weite))]
            for a, b in sehnen
        ]
        if not nach.eilgang and sehnen:
            von_s, nach_s = [a for a, _b in sehnen], [b for _a, b in sehnen]
            if im_kern is not None and _im_kern_abtragen(quader, im_kern, von_s, nach_s, form):
                pass
            elif im_stueck:
                im_kern = None  # das Feld im Kern ist nicht mehr verlässlich
                _abtragen(quader, von_s, nach_s, form)
            else:
                im_kern = None
                quader.fahre_stuecke(von_s, nach_s, _schmaler(form))
        saetze.append((frage, eintraege))
    return saetze


def _in_frage(von, nach):
    """(Kommt der Satz für den Freivorschub in Frage?, steht ohne Prüfen fest, dass er frei ist?)

    Auch eine Gerade, die steigt oder fällt (nicht ein Bogen): Geprüft wird gegen die tiefere
    ihrer Spitzen (_frei) – vorsichtiger als waagrecht. Bis 0.401.0 nur waagrecht: Am
    3D-Schlichten der Leiste in Stufen liefen die äußeren Zeilen schräg ganz neben dem
    Rohteil im Arbeitsvorschub (bis 127 mm je Zeile, zusammen 1,2 m; Durchsicht 2026-11-28).
    Auch ein Eintauchen auf einer Geraden (senkrecht oder als Schräge): Im Freien geht es
    mit dem Freivorschub hinab bis VORLAUF vor dem Material, erst dort im Eintauchvorschub
    (Manuel: „im Freien mit Maschinen-Eilgang“; Durchsicht 2026-11-28: am Sechskant 3 ×
    22–25 mm, am Winkel 4 × 22 mm neben dem Rohteil im Eintauchvorschub).

    Schon schneller als der Vorschub (ein Rückweg durchs Freie, den die Strategie geprüft hat –
    raeumen_bahn, nut_bahn: RUECKWEG): frei."""
    frage = not nach.eilgang and (abs(nach.z - von.z) <= GLEICH or nach.bogen is None)
    return frage, frage and float(nach.anteil) > 1.0 + 1e-9


# So viele Sätze gehen höchstens in einer Frage an den Kern (_strecke_im_kern): Dazwischen zeichnet
# das Fenster neu.
STRECKE_HOECHSTENS = 2000
# Hört der Kern vorher auf, geht es mit doppelt so vielen Sätzen weiter, wie er entschieden hat,
# mindestens mit so vielen; entscheidet er alle, dürfen es wieder doppelt so viele sein. Liegt eine
# Wand genau an der Grenze neben der Bahn (R + RAND auf einer Schräge 3 : 4), hört er fast bei jedem
# Satz auf: Mit immer 2000 Sätzen wurde die Bahn dafür tausende Male neu verpackt (5602 Sätze in 31
# statt 0,6 s). Auf die Antworten hat es keinen Einfluss.
STRECKE_MINDESTENS = 16


def _sehnenzahl(punkte):
    """Etwa so viele Sehnen hat die Bahn."""
    return sum(
        max(1, int(math.dist((a.x, a.y), (b.x, b.y)) / SEHNE))
        for a, b in zip(punkte, punkte[1:], strict=False)
    )


def _strecken_im_kern(quader, punkte):
    """Lohnt es, die Bahn in Strecken am Feld im Rechenkern abzufahren (_strecke_im_kern) – und
    kann er es?"""
    from . import kern

    if len(punkte) - 1 < KERN_AB_SAETZE or not kern.kennt_freie_wege():
        return False
    return _sehnenzahl(punkte) * KERN_ZELLEN_JE_SATZ >= quader.h.size


def _teil_im_kern(quader):
    """Legt das Fertigteil (quader.soll) neben das Feld im Kern: sein Schlüssel; 0 ohne
    Fertigteil, None, wenn es nicht ging."""
    from . import kern

    soll = getattr(quader, "soll", None)
    if soll is None:
        return 0
    return kern.feld_ablegen(quader.x, quader.y, quader._schritt, soll)


def _strecke_im_kern(punkte, i, quader, schluessel, teil, form, weite, hoechstens):
    """Die Sätze ab Punkt i, bis wieder einer der Helfer von _abfahren gefragt ist (nur Eilgänge
    und Eintauchen – der erste Satz hat sie hinter sich), höchstens `hoechstens`, in einer Frage an
    den Kern: je Sehne frei?, danach abgetragen. Dazu, wie viele es beim nächsten Mal sein dürfen.

    (Einträge für _abfahren, höchstens) – leere Einträge, wenn der Kern schon den ersten Satz nicht
    entscheidet (kern.freie_wege); None statt der Einträge, wenn es nicht ging."""
    from . import kern
    from . import restmaterial as rm

    saetze, zeilen, enden = [], [], []
    k = i
    while k < len(punkte) - 1 and k - i < hoechstens:
        von, nach = punkte[k], punkte[k + 1]
        if nach.eilgang or (nach.eintauchen and k > i):
            break
        k += 1
        frage, schon = _in_frage(von, nach)
        eintraege = []
        for a, b in _sehnen(von, nach):
            eintraege.append([a, b, math.dist(a, b), schon])
            if frage and not schon:
                za, zb, w = _gefragt(quader, a, b, form, weite)
                zeilen.append((*a, *b, za, zb, w))
            else:
                zeilen.append((*a, *b, 0.0, 0.0, -1.0))
        saetze.append((frage, eintraege))
        enden.append(len(zeilen))
    ergebnis = kern.freie_wege(
        schluessel, teil, zeilen, enden, _schmaler(form), rm.TEILSCHRITT, GLEICH, RAND
    )
    if ergebnis is None:
        return None, hoechstens
    fertig, frei, i0, i1, j0, j1, hoehen = ergebnis
    if fertig < len(saetze):
        hoechstens = max(2 * fertig, STRECKE_MINDESTENS)
    else:
        hoechstens *= 2
    if i1 > i0 and j1 > j0:
        quader.h[i0:i1, j0:j1] = hoehen
    del saetze[fertig:]
    antworten = iter(frei.tolist())
    for _frage, eintraege in saetze:
        for e in eintraege:
            e[3] = next(antworten) or e[3]
    return saetze, min(hoechstens, STRECKE_HOECHSTENS)


EINTAUCH_VERSATZ = (
    0.5,
    1.0,
    1.5,
    2.0,
    2.5,
    3.0,
)  # mm – so weit rückt das Eintauchen ab (_daneben_hinab)


def _daneben_hinab(punkte, i, quader, form):
    """Taucht die Bahn von Punkt i zu i + 1 senkrecht ein (Eintauchvorschub) und fährt danach auf
    der Tiefe weiter, steht aber das Material beim Eintauchen nur knapp neben dem Fräser (näher
    als Radius und eine Zelle – frei wäre es nie): das Eintauchen um bis zu 3 mm zurück, gegen
    die Richtung, in der es danach weitergeht, dorthin, wo die Säule frei ist; unten im Vorschub
    an die alte Stelle. So geht es im Freien hinab mit dem Freivorschub (schneller), statt
    neben dem Rohteil im Eintauchvorschub. Am Sechskant tauchte das Räumen 0,26 mm neben dem
    Rohteil je Lage 21,5 mm ein, am Winkel 0 mm daneben 22,3 mm (Durchsicht 2026-11-28). Nur,
    wenn der Weg dorthin auf der oberen Höhe frei ist und unten kein Fertigteil im Weg steht."""
    if i + 2 >= len(punkte):
        return
    von, ein, weiter = punkte[i], punkte[i + 1], punkte[i + 2]
    if not ein.eintauchen or ein.eilgang or ein.bogen is not None or weiter.eilgang:
        return
    if math.hypot(ein.x - von.x, ein.y - von.y) > GLEICH or von.z - ein.z < MINDEST:
        return
    if abs(weiter.z - ein.z) > GLEICH:
        return
    radius = float(form.radius)
    unten, oben = (ein.x, ein.y, ein.z), (ein.x, ein.y, von.z)
    weite_s = radius + _rand(quader, unten, radius)
    if _frei(quader, oben, unten, weite_s, fertig_zaehlt=True):
        return  # frei – das macht schneller() ohnehin
    # Die Richtung, in der es unten weitergeht: auf der Geraden zum nächsten Punkt, auf einem
    # Bogen die Tangente am Anfang.
    if weiter.bogen is not None:
        mx, my, uhr = weiter.bogen
        rx, ry = ein.x - mx, ein.y - my
        tx, ty = (ry, -rx) if uhr else (-ry, rx)
    else:
        tx, ty = weiter.x - ein.x, weiter.y - ein.y
    laenge = math.hypot(tx, ty)
    if laenge <= GLEICH:
        return
    tx, ty = tx / laenge, ty / laenge
    for versatz in EINTAUCH_VERSATZ:
        sx, sy = ein.x - versatz * tx, ein.y - versatz * ty
        s_unten, s_oben = (sx, sy, ein.z), (sx, sy, von.z)
        if not _frei(quader, s_oben, s_unten, radius + _rand(quader, s_unten, radius),
                     fertig_zaehlt=True):  # fmt: skip
            continue
        # Oben hinüber: im Eilgang frei auf der Höhe davor (auch kein Fertigteil); im Vorschub
        # (unten geblieben, am Ende der Lage davor) nur kein Fertigteil im Weg – wie unten zurück
        # (Material darf dort stehen: es ist der Anfang des Schnitts).
        # Was hinter dem Anfang liegt, sperrt nicht: Der Fräser stand schon dort, der Weg führt
        # von ihm weg (_frei mit enden_gelten).
        if von.eilgang and not _frei(
            quader, oben, s_oben, radius + RAND, fertig_zaehlt=True, enden_gelten=True
        ):
            return
        if not _ohne_fertigteil(quader, oben, s_oben, radius):
            return
        if not _ohne_fertigteil(quader, s_unten, unten, radius):
            return
        punkte[i + 1 : i + 2] = [
            bn.Punkt(bool(von.eilgang), sx, sy, von.z),
            bn.Punkt(False, sx, sy, ein.z, True),
            bn.Punkt(False, ein.x, ein.y, ein.z),
        ]
        return


def _ohne_fertigteil(q, a, b, radius):
    """Steht im Umkreis `radius` um den Weg a → b kein Fertigteil über der Spitze?"""
    soll = getattr(q, "soll", None)
    if soll is None:
        return True
    z = min(a[2], b[2])
    x0, x1 = min(a[0], b[0]) - radius, max(a[0], b[0]) + radius
    y0, y1 = min(a[1], b[1]) - radius, max(a[1], b[1]) + radius
    i0, i1 = np.searchsorted(q.x, x0), np.searchsorted(q.x, x1, side="right")
    j0, j1 = np.searchsorted(q.y, y0), np.searchsorted(q.y, y1, side="right")
    if i1 <= i0 or j1 <= j0:
        return True
    teil = soll[i0:i1, j0:j1]
    hoch = np.isfinite(teil) & (teil > z + GLEICH)
    if not hoch.any():
        return True
    gx, gy = np.meshgrid(q.x[i0:i1], q.y[j0:j1], indexing="ij")
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    t = np.clip(((gx - a[0]) * dx + (gy - a[1]) * dy) / l2, 0.0, 1.0) if l2 > 1e-12 else 0 * gx
    abstand = np.hypot(gx - (a[0] + t * dx), gy - (a[1] + t * dy))
    return not bool((hoch & (abstand <= radius)).any())


def _frei_sehne(quader, a, b, form, weite):
    """Ist die Sehne a → b frei für den Freivorschub? Fällt sie, zählt auch Material bis VORLAUF
    unter ihrem Ende: Hinab liegt der Boden in Fahrtrichtung, und _frei zählt Material auf Höhe
    der Spitze als frei. Bis 3cb90b23 fuhr so das Eintauchen mit F10000 bis 0,00 mm auf den
    geräumten Boden (Gegenprüfung 2026-11-28: 45 Stellen in 20 Jobs, Testteil 3-Achs Räumen
    G1 F10000 Z22 auf den Boden derselben Lage) – vorher endete der Eilgang LINK_LUFT darüber.
    Jetzt endet das Schnelle hinab mindestens VORLAUF über dem Material (dazu bleiben davor die
    VORLAUF mm von schneller() langsam: etwa 4 mm im Eintauchvorschub, Sicherheit vor Zeit)."""
    za, zb, w = _gefragt(quader, a, b, form, weite)
    return _frei(quader, (a[0], a[1], za), (b[0], b[1], zb), w)


def _gefragt(quader, a, b, form, weite):
    """(z am Anfang, z am Ende, wie weit) – so fragt _frei_sehne nach der Sehne a → b. Hängt vom
    Material nur daran, wo überhaupt eine Höhe steht (_rand) – das ändert kein Abtrag."""
    w = _weite(quader, a, b, form, weite)
    if b[2] < a[2] - GLEICH:
        return a[2] - VORLAUF, b[2] - VORLAUF, w
    return a[2], b[2], w


def _weite(quader, a, b, form, weite):
    """Wie weit um den Weg a → b frei sein muss: senkrecht hinab wie beim Eilgang hinab
    (_tiefer_im_eilgang: der Radius und eine Zelle, am Rand eines Körper-Rohteils zwei) – der
    Fräser streift dabei nur, was in seinem Umkreis steht; sonst `weite` (Radius + RAND). Mit
    Radius + RAND fuhr das Räumen am Sechskant jede Lage 21,5 mm im Eintauchvorschub hinab, weil
    das Material der nächsten Lage 0,5 bis 1 mm neben dem Fräser stand."""
    if math.dist(a[:2], b[:2]) > GLEICH or b[2] >= a[2] - GLEICH:
        return weite
    radius = float(form.radius)
    return min(weite, radius + _rand(quader, a, radius))


def _schmaler(form):
    """Der Fräser, mit dem hier abgetragen wird: um ABTRAG_SCHMALER kleiner. Der Quader nimmt
    auch weg, was der Umfang nur berührt (restmaterial: ≤ Radius) – fahren zwei Züge genau einen
    Durchmesser auseinander oder tangiert ein Zug eine Ecke des Stehenden (Ring bei x = 3 und
    y = 13 mit Ø 12: die Ecke bei 9; 7 liegt genau 6,000 entfernt), war sie hier weg, wirklich und
    für den Materialprüfer (simultan_abtrag: < Radius) aber nicht: Der Zug, der sie nimmt, fuhr
    0,03 mm vor ihrem Ende schon im Freivorschub (Simultan-Beispiel, 0,016 mm³; B-036). Lieber
    Material sehen, wo keins ist."""
    if not isinstance(form, ff.Form):
        return max(float(form) - ABTRAG_SCHMALER, 0.0)
    r = float(form.radius) - ABTRAG_SCHMALER
    if r <= 0:
        return form
    if form.eben:
        return ff.scheibe(r)
    if form.nur_kugel:
        return ff.kugel(r)
    return form


# Der Kern hält das Höhenfeld beim Abfahren (_feld_im_kern), wenn auf höchstens so viele Zellen ein
# Satz der Bahn kommt, und ab so vielen Sätzen. Bis 0.447.0 galt „ab 20 000 Zellen“ – verkehrt
# herum: Das Ablegen kostet umso weniger, je kleiner das Feld ist (gemessen 2026-12-11: 0,02 ms
# bei 1681 Zellen, 0,3 ms bei 90 601, 2,3 ms bei 641 601), und jeder Satz spart danach 0,03 bis
# 0,4 ms. Es lohnt ab einem Satz je 8000 Zellen (kurze Sätze, Schaft – der ungünstigste Fall);
# die Schwelle mit Faktor 3 darunter. Teile unter 70 × 70 mm rechneten ihre Freiwege bisher immer
# in Python (test_raeumen: 9 Bahnen, 4,4 von 40 s).
KERN_ZELLEN_JE_SATZ = 3000
KERN_AB_SAETZE = 8


def _feld_im_kern(quader, saetze):
    """Legt das Höhenfeld des Quaders im Kern ab (kern.feld_ablegen) – der Schlüssel, oder None
    ohne Kern oder wenn die Bahn für das Feld zu wenige `saetze` hat. Beim Abfahren trägt dann der
    Kern Satz für Satz ab und gibt nur das geänderte Fenster zurück (_im_kern_abtragen): Ein Satz
    kostete in Python 0,2–2,5 ms, am Testteil zusammen 30 Rechensekunden (2026-11-29)."""
    from . import kern

    if saetze < KERN_AB_SAETZE or saetze * KERN_ZELLEN_JE_SATZ < quader.h.size:
        return None
    if not kern.bereit():
        return None
    return kern.feld_ablegen(quader.x, quader.y, quader._schritt, quader.h)


def _im_kern_abtragen(quader, schluessel, von, nach, form):
    """Ein Satz am Feld im Kern abgetragen und das Fenster in den Quader übernommen – False, wenn
    es nicht ging (dann rechnet der Aufrufer in Python weiter)."""
    from . import kern
    from . import restmaterial as rm

    ergebnis = kern.feld_abtragen(schluessel, von, nach, _schmaler(form), rm.TEILSCHRITT)
    if ergebnis is None:
        return False
    i0, i1, j0, j1, hoehen = ergebnis
    if i1 > i0 and j1 > j0:
        quader.h[i0:i1, j0:j1] = hoehen
    return True


def _abtragen(quader, von, nach, form):
    """Wie quader.fahre_stuecke – aber nicht weiter verteilt (in einem Nebenrechner ist das
    Stück schon die Verteilung)."""
    for _ in quader.fahre_stuecke_schritte(von, nach, _schmaler(form), verteilt=False):
        pass


def _grenzen(punkte, stuecke):
    """[0, …, len − 1]: Wo die Bahn in `stuecke` etwa gleich lange Stücke geteilt wird – nur
    mitten in Vorschubstrecken (drei Punkte im Vorschub hintereinander): Dort sieht keine der
    Hilfen von _abfahren über die Grenze (sie schauen nur auf Eilgänge)."""
    n = len(punkte)
    laengen = np.array(
        [
            math.dist((a.x, a.y, a.z), (b.x, b.y, b.z))
            for a, b in zip(punkte, punkte[1:], strict=False)
        ]
    )
    bis = np.cumsum(laengen)  # bis[k]: der Weg bis Punkt k + 1
    erlaubt = [
        e
        for e in range(1, n - 1)
        if not punkte[e - 1].eilgang and not punkte[e].eilgang and not punkte[e + 1].eilgang
    ]
    if not erlaubt or bis[-1] <= 0:
        return [0, n - 1]
    erlaubt = np.array(erlaubt)
    weg = bis[erlaubt - 1]
    grenzen = [0]
    for k in range(1, stuecke):
        e = int(erlaubt[min(int(np.searchsorted(weg, bis[-1] * k / stuecke)), len(erlaubt) - 1)])
        if e > grenzen[-1] and e < n - 1:
            grenzen.append(e)
    grenzen.append(n - 1)
    return grenzen


def _fenster(quader, teil, rand):
    """(i0, i1, j0, j1): der Ausschnitt des Rasters um die Punkte `teil`, `rand` mm weiter – ein
    Bogen mit seinem ganzen Kreis. Nur die Enden reichten nicht: Was außerhalb des Ausschnitts
    liegt, hält _frei im Nebenrechner für „neben dem Rohteil“, also frei. Am Lagersitz (Räumen
    T1, Ø 62, Fräser Ø 12) lag der letzte Ring als Dreiviertelbogen von (10,9 | 29,6) nach
    (59,7 | 35) – sein unterer Teil (y bis 4,3) außerhalb –, und zwei Teilbögen fuhren mit
    F 10000 durch 1,5–1,8 mm Rest bei 20 mm Tiefe (Durchsicht 2026-11-28; der Lauf auf einem
    Kern sah das Material)."""
    xs = [p.x for p in teil]
    ys = [p.y for p in teil]
    for p in teil[1:]:
        if p.bogen is not None:
            mx, my = float(p.bogen[0]), float(p.bogen[1])
            r = math.hypot(p.x - mx, p.y - my)
            xs += [mx - r, mx + r]
            ys += [my - r, my + r]
    i0 = max(0, int(np.searchsorted(quader.x, min(xs) - rand)) - 1)
    i1 = min(len(quader.x), int(np.searchsorted(quader.x, max(xs) + rand, side="right")) + 1)
    j0 = max(0, int(np.searchsorted(quader.y, min(ys) - rand)) - 1)
    j1 = min(len(quader.y), int(np.searchsorted(quader.y, max(ys) + rand, side="right")) + 1)
    return i0, max(i1, i0 + 2), j0, max(j1, j0 + 2)


def _ausschnitt(x, y, h, z, schritt, soll=None):
    """Ein Quader aus einem Ausschnitt des Rasters (x, y, h) – im Nebenrechner. `z`: (von, bis);
    `soll`: die Höhen des Fertigteils im selben Ausschnitt (mit_fertigteil) oder None."""
    from . import restmaterial as rm

    q = rm.Quader(float(x[0]), float(x[-1]), float(y[0]), float(y[-1]), z[0], z[1], schritt)
    q.x = np.asarray(x, dtype=float)
    q.y = np.asarray(y, dtype=float)
    q.h = np.array(h, dtype=float)
    if soll is not None:
        q.soll = np.asarray(soll, dtype=float)
    return q


def abtrag_stueck(x, y, h, z, schritt, punkte, form):
    """Auf einem Nebenrechner: die Höhen des Ausschnitts (x, y, h) nach den Vorschubsätzen von
    `punkte` (der erste ist der Anfang) – der erste Durchgang von _abfahren_verteilt."""
    q = _ausschnitt(x, y, h, z, schritt)
    von, nach = [], []
    for a, b in zip(punkte, punkte[1:], strict=False):
        if b.eilgang:
            continue
        for s, t in _sehnen(a, b):
            von.append(s)
            nach.append(t)
    if von:
        _abtragen(q, von, nach, form)
    return q.h


def abfahren_stueck(x, y, h, z, schritt, punkte, form, weite, soll=None, kasten=None):
    """Auf einem Nebenrechner: _abfahren für ein Stück der Bahn, vom Materialstand (x, y, h) vor
    ihm aus – (seine Punkte, verändert, und seine Sätze)."""
    q = _ausschnitt(x, y, h, z, schritt, soll)
    q.kasten = kasten  # das ganze Rohteil – für den Weg außen herum (_aussen_herum)
    punkte = list(punkte)
    saetze = _abfahren(punkte, form, q, weite, im_stueck=True)
    return punkte, saetze


def _abfahren_verteilt(punkte, form, quader, weite):
    """_abfahren auf den Nebenrechnern: (Punkte, Sätze) – None ohne sie oder bei kurzen Bahnen
    (dann rechnet der Aufrufer selbst). Zwei Durchgänge (siehe oben); der Stand vor einem Stück
    ist das Minimum aus dem Material vor der Operation und dem Abtrag aller Stücke davor."""
    from . import nebenrechner as nr

    if len(punkte) < 4:
        return None
    if _sehnenzahl(punkte) < VERTEILT_AB:
        return None
    pool = nr.pool()
    if not pool.verfuegbar() or pool.anzahl < 2:
        return None
    grenzen = _grenzen(punkte, pool.anzahl * STUECKE_JE_ARBEITER)
    if len(grenzen) < 3:
        return None
    teile = [punkte[a : b + 1] for a, b in zip(grenzen, grenzen[1:], strict=False)]
    rand = weite + float(form.radius) + 2.0 * float(quader.x[1] - quader.x[0])
    fenster = [_fenster(quader, teil, rand) for teil in teile]
    z = (float(quader.z_von), float(quader.z_bis))
    schritt = float(quader._schritt)

    def ausschnitt(h, f):
        i0, i1, j0, j1 = f
        return quader.x[i0:i1], quader.y[j0:j1], h[i0:i1, j0:j1]

    soll = getattr(quader, "soll", None)

    def soll_von(f):
        i0, i1, j0, j1 = f
        return soll[i0:i1, j0:j1] if soll is not None else None

    try:
        # Ohne Maus und Tastatur: Das läuft auch mitten in der Neuberechnung einer Operation.
        abtraege = pool.warten(
            [
                pool.auftrag(
                    "freiwege", "abtrag_stueck", *ausschnitt(quader.h, f), z, schritt, teil, form
                )
                for teil, f in zip(teile[:-1], fenster[:-1], strict=True)
            ],
            zwischendurch=nr.ereignisse_ohne_eingaben,
        )
        staende = [quader.h]
        jetzt = quader.h
        for (i0, i1, j0, j1), h in zip(fenster, abtraege, strict=False):
            jetzt = jetzt.copy()
            np.minimum(jetzt[i0:i1, j0:j1], h, out=jetzt[i0:i1, j0:j1])
            staende.append(jetzt)
        ergebnisse = pool.warten(
            [
                pool.auftrag(
                    "freiwege",
                    "abfahren_stueck",
                    *ausschnitt(stand, f),
                    z,
                    schritt,
                    teil,
                    form,
                    weite,
                    soll_von(f),
                    (
                        float(quader.x[0]),
                        float(quader.x[-1]),
                        float(quader.y[0]),
                        float(quader.y[-1]),
                    ),
                )
                for stand, teil, f in zip(staende, teile, fenster, strict=True)
            ],
            zwischendurch=nr.ereignisse_ohne_eingaben,
        )
    except nr.Fehler as fehler:
        import FreeCAD

        FreeCAD.Console.PrintWarning(
            f"CAM-Addon: Freiwege auf den Nebenrechnern gescheitert, rechne hier: {fehler}\n"
        )
        return None
    neu = [punkte[0]]
    saetze = []
    for teil_punkte, teil_saetze in ergebnisse:
        neu.extend(teil_punkte[1:])
        saetze.extend(teil_saetze)
    return neu, saetze


def _ohne_ausflug(punkte):
    """Fährt die Bahn im Freivorschub hinaus und auf demselben Weg zurück, fährt sie geradewegs
    dorthin, wo sie zurückkommt – frei war der Weg vor der Operation schon (das Planfräsen ging am
    Ende einer Zeile an der Wand entlang bis an den Rand, wo nichts mehr stand: bis 3,5 mm hin und
    her, Manuel: „unnötige Bewegungen … kannst du auch ohne mich einfach wegbügeln“)."""

    def schnell(p):
        return not p.eilgang and not p.eintauchen and p.bogen is None and float(p.anteil) > 1.0

    ergebnis = list(punkte[:1])
    for p in punkte[1:]:
        if len(ergebnis) >= 2 and schnell(p) and schnell(ergebnis[-1]):
            a, b = ergebnis[-2], ergebnis[-1]
            # Wirklich auf einer Höhe (nicht GLEICH): Eine flache Rampe sinkt je Satz um weniger
            # als 0,05 mm – am Planfräsen fehlten an ihrer Wende zwei Sätze, sie sank beim
            # Umkehren (eine Kehre).
            if abs(a.z - b.z) <= _HOEHE_GLEICH and abs(p.z - b.z) <= _HOEHE_GLEICH:
                hin = (b.x - a.x, b.y - a.y)
                zu = (p.x - a.x, p.y - a.y)
                laenge2 = hin[0] * hin[0] + hin[1] * hin[1]
                quer = abs(hin[0] * zu[1] - hin[1] * zu[0])
                entlang = hin[0] * zu[0] + hin[1] * zu[1]
                if laenge2 > GLEICH and quer <= GLEICH * math.sqrt(laenge2):
                    if abs(entlang) <= GLEICH * math.sqrt(laenge2):
                        ergebnis.pop()  # ganz zurück zum Anfang: beide Stücke weg
                        continue
                    if entlang < laenge2:  # auch über den Anfang zurück hinaus: von dort hin
                        ergebnis[-1] = p  # nur bis dorthin, wo es zurückkommt
                        continue
        ergebnis.append(p)
    return ergebnis


def _ohne_rueckweg(punkte):
    """Hin im Freivorschub, ein Stück zurück und wieder hin auf derselben Geraden: ein Zug. Zwei
    Züge der Kontur treffen sich so vor dem offenen Ende einer Nut – der erste läuft nach Y 33 aus,
    der zweite beginnt bei Y 27 (B-027); das Abheben dazwischen spart schon _unten_bleiben. Der
    Rückweg ist oft zu kurz für den Freivorschub und bliebe langsam. Sätze ohne Weg fallen weg."""

    def gerade(p):
        return not p.eilgang and p.bogen is None

    def schnell(p):
        return gerade(p) and not p.eintauchen and float(p.anteil) > 1.0

    ergebnis = []
    for p in punkte:
        if (
            ergebnis
            and gerade(p)
            and p.notiz is None
            and math.dist((p.x, p.y, p.z), (ergebnis[-1].x, ergebnis[-1].y, ergebnis[-1].z)) < 1e-9
        ):
            continue
        ergebnis.append(p)
        if len(ergebnis) < 4:
            continue
        a, b, c, d = ergebnis[-4:]
        if not (schnell(b) and schnell(d) and gerade(c) and not c.eintauchen and c.notiz is None):
            continue
        if max(abs(q.z - a.z) for q in (b, c, d)) > _HOEHE_GLEICH:
            continue
        laenge = math.dist((a.x, a.y), (b.x, b.y))
        if laenge <= GLEICH:
            continue
        ux, uy = (b.x - a.x) / laenge, (b.y - a.y) / laenge
        lage = []  # (entlang, quer) von c und d, von a aus
        for q in (c, d):
            dx, dy = q.x - a.x, q.y - a.y
            lage.append((dx * ux + dy * uy, abs(dx * uy - dy * ux)))
        if lage[0][1] <= GLEICH and lage[1][1] <= GLEICH and lage[0][0] < laenge <= lage[1][0]:
            ergebnis[-3:] = [d]
    return ergebnis


def _hoechstes(q, a, b, weite):
    """Das höchste Material (z) im Umkreis `weite` um den Weg a → b (xy) – −inf ohne."""
    x0, x1 = min(a[0], b[0]) - weite, max(a[0], b[0]) + weite
    y0, y1 = min(a[1], b[1]) - weite, max(a[1], b[1]) + weite
    i0, i1 = np.searchsorted(q.x, x0), np.searchsorted(q.x, x1, side="right")
    j0, j1 = np.searchsorted(q.y, y0), np.searchsorted(q.y, y1, side="right")
    if i1 <= i0 or j1 <= j0:
        return -math.inf
    gx, gy = np.meshgrid(q.x[i0:i1], q.y[j0:j1], indexing="ij")
    dx, dy = b[0] - a[0], b[1] - a[1]
    laenge2 = dx * dx + dy * dy
    if laenge2 > 1e-12:
        t = np.clip(((gx - a[0]) * dx + (gy - a[1]) * dy) / laenge2, 0.0, 1.0)
    else:
        t = np.zeros_like(gx)
    nah = np.hypot(gx - (a[0] + t * dx), gy - (a[1] + t * dy)) <= weite
    return float(q.h[i0:i1, j0:j1][nah].max()) if nah.any() else -math.inf


def _hoechstes_im_rechteck(q, a, b, weite):
    """Das höchste Material (z) im achsparallelen Rechteck um a und b (xy), um `weite` größer –
    dort bleibt ein Eilgang, auch wenn die Achsen nicht gemeinsam ankommen; −inf ohne."""
    x0, x1 = min(a[0], b[0]) - weite, max(a[0], b[0]) + weite
    y0, y1 = min(a[1], b[1]) - weite, max(a[1], b[1]) + weite
    i0, i1 = np.searchsorted(q.x, x0), np.searchsorted(q.x, x1, side="right")
    j0, j1 = np.searchsorted(q.y, y0), np.searchsorted(q.y, y1, side="right")
    if i1 <= i0 or j1 <= j0:
        return -math.inf
    return float(q.h[i0:i1, j0:j1].max())


def _tiefer_im_eilgang(punkte, i, quader, radius):
    """Endet der Eilgang zu Punkt i + 1 über einem senkrechten Eintauchen (Punkt i + 2): ein
    Eilgang senkrecht hinab bis LINK_LUFT über das höchste Material unter der Stirn (`radius` und
    eine halbe Zelle des Rasters – senkrecht hinab streift der Fräser nur, was unter ihr liegt;
    taucht er neben einer Wand mit Aufmaß ein, zählt sie nicht), nie tiefer als das Eintauchen
    endet. Auch am Rand und neben dem Rohteil (dort zählt nur, was im Quader steht): Stünden dort
    Spannmittel, hülfe langsames Hinabfahren nicht (Manuel, 2026-10-18: „was hilft da langsames
    fahren“) – wie tief jeder Fräser neben dem Rohteil fährt, sagt das Einrichtblatt
    (spannung.neben_dem_rohteil)."""
    if i + 2 >= len(punkte):
        return
    oben, ein = punkte[i + 1], punkte[i + 2]
    if not oben.eilgang or ein.eilgang or ein.bogen is not None:
        return
    if math.hypot(ein.x - oben.x, ein.y - oben.y) > GLEICH or ein.z >= oben.z - GLEICH:
        return
    stelle = (oben.x, oben.y, oben.z)
    weite = radius + _rand(quader, stelle, radius)
    ziel = max(_hoechstes(quader, stelle, stelle, weite) + LINK_LUFT, ein.z)
    if ziel < oben.z - GLEICH:
        punkte.insert(i + 2, bn.Punkt(True, oben.x, oben.y, ziel))


def _rand(q, stelle, radius):
    """So weit über den Radius hinaus zählt Material unter der Stirn beim Eilgang hinab: eine
    Zelle – zwischen zwei Knoten kann die Kante des Materials bis dahin näher liegen (ein Aufmaß
    an der Wand, schmaler als das Raster) –, zwei, wo im Umkreis Knoten ohne Höhe stehen: Dort
    ist der Rand eines Körper-Rohteils, und den zieht der Materialstand um einen Knoten ein
    (`materialstand._eingezogen`). Mit einer halben Zelle fuhr der Eilgang am Mantel von
    Rundmaterial hinab durchs Material (Ø 60: in 110 von 200 Lagen, bis 37 mm³) und an einer Wand
    durch ein Aufmaß unter 0,25 mm (Sicherheitsprüfung, nachgestellt am 2026-11-13; so seit
    2026-10-04 bzw. -18). Zwei Zellen überall kosteten am Testteil 0,44 min (das Räumen taucht
    0,3 mm neben seinen Wänden ein)."""
    zelle = float(q.x[1] - q.x[0])
    weit = radius + 2.0 * zelle
    x, y = stelle[0], stelle[1]
    i0, i1 = np.searchsorted(q.x, x - weit), np.searchsorted(q.x, x + weit, side="right")
    j0, j1 = np.searchsorted(q.y, y - weit), np.searchsorted(q.y, y + weit, side="right")
    if i1 <= i0 or j1 <= j0:
        return zelle
    gx, gy = np.meshgrid(q.x[i0:i1], q.y[j0:j1], indexing="ij")
    nah = np.hypot(gx - x, gy - y) <= weit
    ohne_hoehe = ~np.isfinite(q.h[i0:i1, j0:j1][nah])
    return 2.0 * zelle if bool(ohne_hoehe.any()) else zelle


def _eilgang_nicht_hinein(punkte, i, quader, form):
    """Geht der Eilgang von Punkt i zu Punkt i + 1 senkrecht hinab und endet er im Material unter
    dem Fräser (`form`, fraeserform.Form – eine Kugel reicht am Rand höher hinauf als ihre
    Spitze): nur bis LINK_LUFT darüber – oder gar nicht, wenn das höher ist, als er beginnt (dann
    hinab im Vorschub). Das 3D-Schlichten fährt zwischen zwei nahen Stücken im Eilgang bis 2 mm
    über die Hüllfläche hinab; ließ das Schruppen dort mehr stehen (Treppen, Aufmaß), wäre das ein
    Eilgang ins Material. Auch am Rand des Rohteils (dort zählt nur, was im Quader steht)."""
    if i + 1 >= len(punkte):
        return
    von, hinab = punkte[i], punkte[i + 1]
    if not hinab.eilgang or hinab.z >= von.z - GLEICH:
        return
    if math.hypot(hinab.x - von.x, hinab.y - von.y) > GLEICH:
        return
    grenze = _tiefste_spitze(quader, (hinab.x, hinab.y), form)
    if hinab.z >= grenze + GLEICH:
        return
    ziel = grenze + LINK_LUFT
    if ziel < von.z - GLEICH:
        punkte[i + 1] = bn.Punkt(True, hinab.x, hinab.y, ziel)
    elif i + 2 < len(punkte):
        del punkte[i + 1]  # hinab im Vorschub
    else:
        punkte[i + 1] = bn.Punkt(True, hinab.x, hinab.y, von.z)  # der letzte Punkt: oben bleiben


def _tiefste_spitze(q, stelle, form):
    """Wie tief die Spitze des Fräsers `form` über `stelle` (x, y) höchstens darf, ohne das
    Material im Quader zu berühren (z) – −inf ohne Material darunter. Je Zelle ihre Höhe weniger
    die Höhe des Fräsers in ihrem Abstand von der Achse, eine halbe Zelle näher gerechnet: Das
    Raster kennt die Höhe nur an seinen Punkten, eine Stufe dazwischen kann so weit näher liegen
    (mit der Zellmitte reichte LINK_LUFT ab einer Kugel R 4,25 nicht mehr; am Geist kostet die
    halbe Zelle nichts)."""
    halb = 0.5 * float(q.x[1] - q.x[0])
    radius = float(form.radius)
    x, y = stelle
    weite = radius + _rand(q, stelle, radius)  # eine Zelle, am Rand eines Körper-Rohteils zwei
    i0, i1 = np.searchsorted(q.x, x - weite), np.searchsorted(q.x, x + weite, side="right")
    j0, j1 = np.searchsorted(q.y, y - weite), np.searchsorted(q.y, y + weite, side="right")
    if i1 <= i0 or j1 <= j0:
        return -math.inf
    gx, gy = np.meshgrid(q.x[i0:i1], q.y[j0:j1], indexing="ij")
    abstand = np.hypot(gx - x, gy - y)
    nah = abstand <= weite
    if not nah.any():
        return -math.inf
    rho = np.clip(abstand[nah] - halb, 0.0, radius)
    return float(np.max(q.h[i0:i1, j0:j1][nah] - form.hoehe(rho)))


def _abheben(punkte, i, hoeher=False):
    """Hebt die Bahn nach dem Punkt i (im Vorschub) im Eilgang ab, fährt hinüber und hinab und
    taucht senkrecht auf derselben Höhe oder tiefer wieder ein? Dann der Index des letzten
    Eilgangs, sonst None."""
    a = punkte[i]
    if a.eilgang or i + 2 >= len(punkte):
        return None
    hoch = punkte[i + 1]
    if not hoch.eilgang or math.hypot(hoch.x - a.x, hoch.y - a.y) > GLEICH or hoch.z <= a.z:
        return None
    j = i + 1
    while j + 1 < len(punkte) and punkte[j + 1].eilgang:
        j += 1
    if j + 1 >= len(punkte):
        return None  # das Ende der Bahn: hinauf bleibt
    b, p = punkte[j], punkte[j + 1]
    if p.bogen is not None or math.hypot(p.x - b.x, p.y - b.y) > GLEICH:
        return None
    # `hoeher`: nur, wenn es danach höher weitergeht – by however little: at the height of `a` the way
    # would end below p, and p may lie on the finished part.
    if (p.z > a.z + _HOEHE_GLEICH) != hoeher:
        return None
    if any(punkte[k].z < a.z - GLEICH for k in range(i + 1, j)):
        return None
    return j


UMWEG_HOECHSTENS = 2.5  # so viel länger als hinauf, hinüber, hinab darf der Weg außen herum sein
UMWEG_RAND = 1.0  # mm – so weit über `weite` hinaus neben dem Rohteil


def _aussen_herum(q, von, nach, weite, hoechstens):
    """Ein Weg auf der Höhe von `von` um das Rohteil herum nach `nach` ([(x, y)] ohne den Anfang,
    mit dem Ende) – oder None: von `von` gerade hinaus neben das Rohteil, dort am Rohteil entlang
    (Abstand `weite` + UMWEG_RAND – neben dem Rohteil steht nichts), gegenüber von `nach` wieder
    hinein. Jedes Stück muss frei sein (_frei, das Fertigteil zählt), der ganze Weg höchstens
    `hoechstens` lang. Von den beiden Richtungen um das Rohteil die kürzere, die geht."""
    m = weite + UMWEG_RAND
    ganz = getattr(q, "kasten", None)  # im Nebenrechner ist q nur ein Ausschnitt
    if ganz is None:
        ganz = (float(q.x[0]), float(q.x[-1]), float(q.y[0]), float(q.y[-1]))
    x0, x1, y0, y1 = ganz[0] - m, ganz[1] + m, ganz[2] - m, ganz[3] + m
    eine = float(q.x[1] - q.x[0])

    def gedeckt(p, r):
        """Sieht q alles, was um den Weg p → r im Rohteil liegt? (Ein Ausschnitt sieht nur sich:
        Was neben ihm noch im Rohteil liegt, hielte _frei für Luft.)"""
        ax = max(min(p[0], r[0]) - weite, ganz[0]), min(max(p[0], r[0]) + weite, ganz[1])
        ay = max(min(p[1], r[1]) - weite, ganz[2]), min(max(p[1], r[1]) + weite, ganz[3])
        if ax[0] > ax[1] or ay[0] > ay[1]:
            return True  # ganz neben dem Rohteil
        return (
            ax[0] >= float(q.x[0]) - eine
            and ax[1] <= float(q.x[-1]) + eine
            and ay[0] >= float(q.y[0]) - eine
            and ay[1] <= float(q.y[-1]) + eine
        )

    z = von[2]

    def hinaus(p):
        """Die vier Punkte auf dem Rahmen gerade neben p, der nächste zuerst."""
        wahl = [(x0, p[1]), (x1, p[1]), (p[0], y0), (p[0], y1)]
        return sorted(wahl, key=lambda r: math.hypot(r[0] - p[0], r[1] - p[1]))

    ecken = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

    def lage(r):
        """Wo der Punkt r auf dem Rahmen liegt: Weg ab der Ecke (x0, y0) gegen den Uhrzeigersinn."""
        b, h = x1 - x0, y1 - y0
        if abs(r[1] - y0) < 1e-9:
            return r[0] - x0
        if abs(r[0] - x1) < 1e-9:
            return b + r[1] - y0
        if abs(r[1] - y1) < 1e-9:
            return b + h + x1 - r[0]
        return 2 * b + h + y1 - r[1]

    umfang = 2 * ((x1 - x0) + (y1 - y0))
    eck_lagen = [lage(e) for e in ecken]
    beste, beste_laenge = None, hoechstens
    for ra in hinaus(von)[:2]:
        for rb in hinaus(nach)[:2]:
            la, lb = lage(ra), lage(rb)
            for richtung in (1, -1):
                strecke = (lb - la) * richtung % umfang
                # Die Ecken, die auf dem Weg von ra nach rb liegen, in Fahrtrichtung.
                unterwegs = sorted(
                    (((le - la) * richtung % umfang), e)
                    for le, e in zip(eck_lagen, ecken, strict=True)
                    if 1e-9 < (le - la) * richtung % umfang < strecke - 1e-9
                )
                weg = [ra, *[e for _l, e in unterwegs], rb, (nach[0], nach[1])]
                laenge, p = 0.0, (von[0], von[1])
                for r in weg:
                    laenge += math.hypot(r[0] - p[0], r[1] - p[1])
                    p = r
                if laenge >= beste_laenge:
                    continue
                p, frei = (von[0], von[1]), True
                for r in weg:
                    if math.hypot(r[0] - p[0], r[1] - p[1]) > 1e-9 and not (
                        gedeckt(p, r)
                        and _frei(
                            q,
                            (p[0], p[1], z),
                            (r[0], r[1], z),
                            weite,
                            fertig_zaehlt=True,
                            enden_gelten=True,
                        )
                    ):
                        frei = False
                        break
                    p = r
                if frei:
                    beste, beste_laenge = weg, laenge
    if beste is None:
        return None
    # Doppelte Punkte heraus (von liegt schon auf dem Rahmen).
    sauber, p = [], (von[0], von[1])
    for r in beste:
        if math.hypot(r[0] - p[0], r[1] - p[1]) > 1e-9:
            sauber.append(r)
            p = r
    return sauber or None


def _ueber_dem_weg(quader, a, b, link, weite):
    """Up to `link` and across to b, LINK_LUFT above everything along the straight way (_hoechstes).
    Many controls do not run a rapid straight: the shorter axis arrives first, the way has a kink.
    Across in a rapid therefore only if the whole rectangle between a and b is clear by LINK_LUFT;
    else in feed (G1), which is straight on every control and gets the free feed. Beside the way a
    boss of the finished part up to 18 mm above the link stood in the kink (2 of 47 random links).
    """
    eilgang = link >= _hoechstes_im_rechteck(quader, (a.x, a.y), (b.x, b.y), weite) + LINK_LUFT
    return [bn.Punkt(True, a.x, a.y, link), bn.Punkt(eilgang, b.x, b.y, link)]


def _hoeher_weiter(punkte, i, quader, weite):
    """Wie _unten_bleiben, wenn die Bahn nach dem Abheben höher weitergeht (die Zwischenlagen des
    3D-Schruppens von unten nach oben): nur bis auf die neue Höhe hinauf und dort hinüber –
    gerade oder außen um das Rohteil herum (_aussen_herum), wenn das frei ist."""
    j = _abheben(punkte, i, hoeher=True)
    if j is None:
        return
    a, b, p = punkte[i], punkte[j], punkte[j + 1]
    oben = max(punkte[k].z for k in range(i + 1, j + 1))
    hoehe = p.z
    if p.eintauchen and p.z < b.z < oben - 1.0:
        # Taucht die Bahn dort ein, beginnt bei p ihr Material: hinüber auf der Höhe, bis zu der
        # sie selbst im Eilgang hinab ging (ihr Sicherheitsabstand), nicht auf p. Sonst fuhr der
        # Fräser mit der Stirn auf der geplanten Oberfläche im Freivorschub von Bohrung zu Bohrung
        # („Bohrung fräsen“ am Flansch, Bahn-Durchsicht 2026-11-28).
        hoehe = b.z
    if hoehe > oben - 1.0:
        return  # kaum tiefer als das Abheben: nichts zu holen
    von, nach = (a.x, a.y, hoehe), (b.x, b.y, hoehe)
    if _frei(quader, von, nach, weite, fertig_zaehlt=True, enden_gelten=True):
        weg = [(b.x, b.y)]
        if hoehe > p.z and hoehe >= _hoechstes_im_rechteck(quader, von, nach, weite) + LINK_LUFT:
            # Ganz über dem Material (wie der Weg auf LINK_LUFT unten): im Eilgang hinüber. Im
            # Vorschub blieben die letzten VORLAUF mm vor dem Eintauchen langsam – am Flansch je
            # Senkung 3 mm im Schnittvorschub über dem Rohteil (Gegenprüfung 2026-11-28: Bohrung
            # fräsen T1 1,80 → 1,82 min statt schneller). Im ganzen Rechteck zwischen beiden
            # Enden, nicht nur längs des Wegs: Ein G0 fährt auf vielen Steuerungen keine Gerade.
            punkte[i + 1 : j + 1] = [
                bn.Punkt(True, a.x, a.y, hoehe),
                bn.Punkt(True, b.x, b.y, hoehe),
            ]
            return
    else:
        ueber = 2.0 * (oben - hoehe) + math.hypot(b.x - a.x, b.y - a.y)
        weg = _aussen_herum(quader, von, nach, weite, UMWEG_HOECHSTENS * ueber)
        if weg is None:
            # Nur so hoch, wie das Material im Umkreis es verlangt (wie _unten_bleiben). Bis
            # 0.404.0 bis zur Sicherheitshöhe: „Bohrung fräsen“ am Flansch je Bohrung bis z 24
            # statt 22 über das Rohteil (z 20).
            link = max(_hoechstes(quader, von, nach, weite) + LINK_LUFT, hoehe)
            if link >= oben - GLEICH:
                return
            ersatz = _ueber_dem_weg(quader, a, b, link, weite)
            if b.z < link - GLEICH:
                ersatz.append(b)
            punkte[i + 1 : j + 1] = ersatz
            return
    punkte[i + 1 : j + 1] = [bn.Punkt(True, a.x, a.y, hoehe)] + [
        bn.Punkt(False, x, y, hoehe) for x, y in weg
    ]


def _unten_bleiben(punkte, i, quader, weite):
    """Ersetzt in `punkte` ein unnötiges Abheben nach Punkt i (_abheben) durch den Weg auf seiner
    Höhe – wenn der frei ist (`quader`: das Material genau hier). Auch am Rand des Rohteils, wo
    der Fräser hinausragt (dort zählt nur, was im Quader steht), wie _tiefer_im_eilgang: Ragt der
    Weg hinaus, ragt schon sein Anfang oder sein Ende hinaus (das Rohteil ist ein Quader oder ein
    Zylinder) – auf dieser Höhe, und wie tief jeder Fräser neben dem Rohteil fährt, sagt das
    Einrichtblatt (spannung.neben_dem_rohteil; Manuel, 2026-10-18: „was hilft da langsames
    fahren“). Bis 0.281.12 nur ganz über dem Rohteil: Am Geist hob das 3D-Schruppen so 495-mal
    aus der Tiefe bis über das Rohteil ab und wieder hinab (45 m), meist für ein paar Zentimeter."""
    j = _abheben(punkte, i)
    if j is None:
        _hoeher_weiter(punkte, i, quader, weite)
        return
    a, b = punkte[i], punkte[j]
    von, nach = (a.x, a.y, a.z), (b.x, b.y, a.z)
    # Mit dem Fertigteil als Hindernis: Bis 0.366.1 zählte eine fertige Rippe hier nicht (die
    # Frage war die des Freivorschubs) – der Weg ging in der Tiefe quer durch sie hindurch
    # (Gegenprüfung, nachgestellt am 2026-11-13; so seit 0.348.2).
    if _frei(quader, von, nach, weite, fertig_zaehlt=True, enden_gelten=True):
        ersatz = [bn.Punkt(False, b.x, b.y, a.z)]
        if b.z < a.z - GLEICH:
            ersatz.append(b)  # tiefer war Luft: im Eilgang dorthin, wie die Strategie es wollte
        punkte[i + 1 : j + 1] = ersatz
        return
    # Nicht frei – aber vielleicht außen herum: Neben dem Rohteil ist Luft. Manuel, 2026-11-28, an
    # seiner Leiste mit Schrägen (zwei Streifen je Lage, einer vorn, einer hinten): „man fährt
    # einfach nur von der einen seite an … das ist sozusagen immer eine kreisfahrt … so wie das da
    # oben ausschaut fährt der fräser sehr oft weg und wieder hin das ist unnötig“ – dort hob das
    # 3D-Schruppen 46-mal 21 mm ab, um auf die andere Seite des Teils zu kommen.
    oben = max(punkte[k].z for k in range(i + 1, j + 1))
    ueber = 2.0 * (oben - a.z) + math.hypot(b.x - a.x, b.y - a.y)
    umweg = _aussen_herum(quader, von, nach, weite, UMWEG_HOECHSTENS * ueber)
    if umweg is not None:
        ersatz = [bn.Punkt(False, x, y, a.z) for x, y in umweg]
        if b.z < a.z - GLEICH:
            ersatz.append(b)
        punkte[i + 1 : j + 1] = ersatz
        return
    # Nicht frei: nur so hoch, wie das Material im Umkreis es verlangt.
    link = max(_hoechstes(quader, von, nach, weite), a.z) + LINK_LUFT
    if link >= oben - GLEICH:
        return
    ersatz = _ueber_dem_weg(quader, a, b, link, weite)
    if b.z < link - GLEICH:
        ersatz.append(b)
    punkte[i + 1 : j + 1] = ersatz


def zeit_im_freien(form, stand, punkte, vorschub, eintauchen, freivorschub, job=None):
    """Die Zeit (min) der Bahn `punkte` mit dem Freivorschub im Freien – wie die Operation fährt
    (schneller), im Materialstand `stand` (materialstand) vor ihr; ohne ihn oder ohne Form die
    Zeit wie bisher. Für die Vorschau des Assistenten „Bearbeitung“, auch im Nebenrechner."""
    from . import materialstand as mst

    if not punkte or stand is None or form is None:
        return bn.zeit(punkte or [], vorschub, eintauchen)
    quader = mst._kopie(stand).quader
    if job is not None:
        # Wie fuer_operation: ohne das Fertigteil zeigte die Vorschau an einer fertigen Wand bis
        # zum Fünffachen der Zeit der Operation (nachgestellt am 2026-11-13).
        quader.soll = fertigteil_hoehen(job, quader)
    neu, _weg = schneller(punkte, form, quader, vorschub, freivorschub)
    return bn.zeit(neu, vorschub, eintauchen)


def freivorschub_fuer(job):
    """Der Freivorschub (mm/min) für einen Job: der kleinste Höchstvorschub der Linearachsen
    seiner Maschine (die gemerkte – maschinenspeicher kennt ihn, ohne die Datei zu öffnen);
    ohne Maschine oder ohne eingetragenen Höchstvorschub FREIVORSCHUB (Manuel, 2026-10-04: „die
    Eilganggeschwindigkeit sollte ja in der Maschine stehen … wenn nichts drinnen steht, dann
    halt 10 m/min“)."""
    vorschub = float(getattr(_machine_of(job), "vorschub", 0.0) or 0.0)
    return vorschub if vorschub > 0 else FREIVORSCHUB


def turning_speed_for(job, letter):
    """How fast the rotary axis `letter` of the job's machine turns at most (rev/min); 0 without a
    machine or without a speed entered. Near the axis the free feed alone asked for up to
    530 rev/min."""
    return float((getattr(_machine_of(job), "turning_speeds", None) or {}).get(letter, 0.0))


def _machine_of(job):
    """The entry of the job's machine in the list (maschinenspeicher) – None without."""
    from . import maschinenspeicher as msp
    from . import reichweite as rw

    try:
        pfad = rw.gemerkte_maschine(job)
        return msp.finde(msp.laden(), pfad) if pfad else None
    except Exception:
        return None


_SOLL = {}  # (Form, Raster) → Höhen des Fertigteils
shape_caches.register(_SOLL)


def fertigteil_hoehen(job, quader):
    """Die Höhen des Fertigteils (das Modell des Jobs von oben) im Raster des Materialstands – −inf,
    wo kein Teil ist; None, wenn es sich nicht rechnen lässt. Je Form und Raster gemerkt."""
    from . import formteile as ft
    from . import hoehenfeld as hf
    from . import vierachs_flaechen as vf
    from . import vierachs_schlichten as vs

    try:
        form = vs._teil(job.Model.Group)
        schluessel = (
            ft.kennung(form),
            len(quader.x),
            len(quader.y),
            round(float(quader.x[0]), 6),
            round(float(quader.y[0]), 6),
            round(float(quader.x[1] - quader.x[0]), 6),
        )
        if schluessel not in _SOLL:
            soll = hf.hoehen(vf.vernetze(form, hf.VORSCHAU_TOLERANZ).netz, quader.x, quader.y)
            soll = np.where(np.isfinite(soll), soll, -np.inf)
            if len(_SOLL) > 8:
                _SOLL.clear()
            _SOLL[schluessel] = soll
        return _SOLL[schluessel]
    except Exception:  # noqa: BLE001 – ohne Fertigteil wie bisher (alles zählt als Material)
        return None


def fuer_operation(job, op, punkte, vorschub, form=None, freivorschub=None, finishing=None):
    """schneller() für die Operation `op` im Job: das Material vor ihr (materialstand), ihr
    Fräser, der Freivorschub ihrer Maschine (`freivorschub`: höchstens so viel) – unverändert
    ohne Rohteil im Quader oder ohne Form. Die Operation merkt sich dabei, woraus ihre schnellen
    Wege gerechnet sind (materialstand.remember_key): Hier vergisst es keine Strategie.
    `finishing`: Sie schlichtet – fehlt davor deutlich das Schruppen, wird es gesagt; der Anteil
    des Wegs, ab dem es zählt (schruppen_fehlt.SHARE)."""
    from . import materialstand as mst
    from . import schruppen_fehlt as sf
    from . import vierachs_schlichten as vs

    if form is None:
        form = vs.form_des_controllers(getattr(op, "ToolController", None))
    stand = mst.fuer(job, vor=op) if form is not None else None
    if mst._echtes_objekt(op):
        mst.remember_key(job, op, stand)
        if finishing is not None:
            sf.check(op, stand, punkte, 2 * float(getattr(form, "radius", 0.0)), finishing)
    if stand is None:
        return list(punkte), 0.0
    quader = mst._kopie(stand).quader
    quader.soll = fertigteil_hoehen(job, quader)
    maschine = freivorschub_fuer(job)
    frei = min(freivorschub, maschine) if freivorschub else maschine
    return schneller(punkte, form, quader, vorschub, frei)
