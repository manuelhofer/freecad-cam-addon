# SPDX-License-Identifier: LGPL-2.1-or-later
"""3D, die Bahn „3D-Schlichten“ (W-006 4.2 Punkt 3, Schlichten in Zeilen): Freiformflächen –
weder eben nach oben noch senkrecht, keine gezeichnete Fase: Kuppeln, Rundungen, Schrägen –
mit einem Kugel-, Torus- oder Schaftfräser in parallelen Zeilen. Die Spitze fährt auf der
Hüllfläche des ganzen Teils (hoehenfeld.je_zeile): Der Fräser berührt das Teil, schneidet nie
hinein, auch nicht an Nachbarflächen.

- **Wo:** genau dort, wo die gewählten Flächen die Höhe des Fräsers bestimmen – die Hüllfläche
  mit dem ganzen Teil liegt dort höher als die ohne sie (zwei Rechnungen je Zeile). So endet
  die Zeile am Fuß einer Kuppel, wo der Fräser die Platte daneben berührt; nicht gewählte
  Flächen bleiben, wie sie sind.
- **Zeilenabstand** aus der Grathöhe (fraeserform.Form.kammhoehe – die Kugel Ø 6 bei 0,01 mm:
  0,49 mm), gemessen auf ebener Fläche; an steilen Stellen lägen die Zeilen im Raum weiter
  auseinander, die Grate würden höher.
- **Steil/Flach** (W-006 4.2 Punkt 4): Darum fahren die Zeilen nur, wo es flacher ist als der
  Grenzwinkel (45°); wo es steiler ist, fährt er **Höhenlinien** – die Spitze auf fester Höhe
  rund um die Fläche, in z so weit auseinander wie die Zeilen in der Ebene, von oben nach unten,
  im Gleichlauf (das Material rechts, M3). Beide überlappen an der Grenze um UEBERLAPP. Die
  Neigung und die Höhenlinien kommen aus der Hüllfläche im Raster (RASTER): ihr Gradient, ihre
  Linien gleicher Höhe (Marching Squares, raeumen_bahn).
- **Spirale** (P-2026-10-01-48): von der Mitte der Flächen nach außen, archimedisch mit dem
  Zeilenabstand je Umlauf, die Spitze auf der Hüllfläche aus dem Raster (bilinear) – ohne
  Wenden, wo die Zeilen an jedem Ende umkehren; gefräst nur, wo die gewählten Flächen die Höhe
  bestimmen und es flacher ist als der Grenzwinkel. Neben längs x und längs y gerechnet – nur mit
  Steil/Flach: Ihr Abstand liegt in der Ebene, an jeder Flanke einer Kuppel quer zur Steigung;
  ohne Höhenlinien blieben dort höhere Grate als bei Zeilen (an der Halbkugel 0,15 statt
  0,056 mm), die schnellere Zeit wäre nicht dasselbe Ergebnis.
- **Im Winkel** (Richtung „winkel“, nur auf Wahl): Zeilen unter `winkel` Grad zu X – das Teil um
  −winkel um Z gedreht, längs x gerechnet wie sonst (mit Höhenlinien), die Bahn zurückgedreht.
- **Einseitig** (nur auf Wahl): jede Zeile in dieselbe Richtung (+x bzw. +y, im Winkel längs der
  gedrehten x), zurück im Eilgang `sicherheit` über dem Höchsten der Hüllfläche zwischen beiden
  Zeilen, hinab mit dem Eintauchvorschub – gleiche Schnittbedingungen in jeder Zeile.
- **Richtung:** längs x, längs y und die Spirale gerechnet, die schnellste zählt (Grundsatz 0). Im Zickzack
  Zeile für Zeile hin und zurück; zwischen nahen Enden gleitet er hinüber (LUFT über der
  Hüllfläche beider Zeilen dazwischen), sonst Rückzug im Eilgang. Lücken in einer Zeile, kürzer
  als LUECKE_FAHREN, fährt er auf der Hüllfläche durch.
- Die Punkte längs der Zeile vereinfacht (Douglas-Peucker mit TOLERANZ_GERADE): auf geraden
  Stücken wenige Sätze, in Rundungen so viele, wie die Genauigkeit braucht.
- **Aufmaß:** der Fräser um das Aufmaß größer (Form.mit_aufmass), das Ergebnis um es gehoben –
  so bleibt es auch an steilen Stellen genau.
- **Fläche entlang** (Flowline, W-006 4.2 Punkt 7, P-2026-10-02-03): je gewählter Fläche die
  Kurven gleicher Parameter – längs u oder längs v, beide gerechnet –, quer so dicht, dass ihr
  Abstand im Raum nirgends über dem Zeilenabstand liegt (gemessen an FLUSS_PROBEN Stellen je
  Kurve); die Spitze dort, wo der Fräser die Fläche an der Kurve berührt (die Achse um seine
  Stütze zur Seite der Normale, die Kugel: P + r · n), ihre Höhe aus der Hüllfläche im Raster –
  nie ins Teil. Offene Kurven im Zickzack, geschlossene (ein Kreis um eine Kuppel) immer im
  Gleichlauf. An einer Kuppel sind die Kurven längs u die Breitenkreise: gleich weit
  auseinander auf der Fläche, flach wie steil, ohne Höhenlinien. Im Wettbewerb neben x, y und
  der Spirale – nur mit Steil/Flach, wie die Spirale.
- **Nicht über Kanten rollen** (P-2026-10-02-03): Höhenlinien, Spirale, Fläche entlang und
  Zeilen fahren nur, wo der Fräser eine gewählte Fläche innen berührt (_beruehrt). Im Saum
  dahinter rollt er nur über die Kante – an der Außenkante eines Teils, an einem Absatz –,
  fräst nichts mehr, und die Hüllfläche fällt dort fast senkrecht: aus dem Raster gerechnet
  schnitten Höhenlinien und Spirale in die Kante (an einer Welle ohne Platte 0,05 mm in die
  Seite). Eine Lücke dieser Maske entlang einer Höhenlinie, höchstens R lang, fährt sie durch
  (B-013, P-2026-10-04-12): Am Rand einer Mulde berührt die Kugel an den Ecken der Vernetzung
  die Kante statt der Fläche – der Ring zerfiel in Stücke, jedes mit einem Hub von gut 1 mm.
- **Restschlichten** (W-006 4.2 Punkt 8, P-2026-10-02-01): Mit `davor` (die Form des größeren
  Fräsers, der vorher schlichtete) fährt er nur dort, wo der davor mehr als REST stehen ließ, als
  dieser wegnimmt – in Kehlen, engen Rundungen, Ecken. Beide Flächen, die die Fräser stehen
  lassen, kommen aus ihrer Hüllfläche im Raster: je Stelle die tiefste Unterseite der Stirn über
  alle Lagen der Spitze im Umkreis (`_schnitt`, gleitendes Minimum mit dem Profil der Stirn).
  Was übersteht, ist der Rest; um R + Zeilenabstand erweitert, damit die Bahnen ihn ganz
  überdecken. Zeilen, Höhenlinien und Spirale fahren nur dort.

Gerechnet in x, y, z des Jobs (bahn.Punkt). Läuft ohne Oberfläche.
"""

import copy
import math
from dataclasses import dataclass, replace

import numpy as np

from . import bahn as bn
from . import formteile as ft
from . import hoehenfeld as hf
from . import uhren
from . import vierachs_bahn as vb
from . import vierachs_huelle as vh
from .sprache import tr

GLEICH = 1e-9
GRATHOEHE = 0.01  # mm – Vorschlag
SCHRITT = 0.2  # mm – Raster längs der Zeile
VORSCHAU_SCHRITT = 0.5  # mm – im Assistenten
TOLERANZ_NETZ = 0.01  # mm – so fein wird das Teil vernetzt
VORSCHAU_TOLERANZ = 0.05  # mm – im Assistenten
MASKE = 0.002  # mm – so viel höher muss die Hüllfläche mit den gewählten Flächen liegen
LUFT = 0.1  # mm – so hoch gleitet er zwischen zwei Zeilen über der Hüllfläche
# mm – geht es zwischen zwei Stücken weiter hinauf, dann im Eilgang hinauf und bis so hoch über
# die Hüllfläche hinab (wie freiwege.LINK_LUFT über dem Material)
HEBEN_EILGANG = 2.0
LUECKE_FAHREN = 10.0  # mm – kürzere Lücken in einer Zeile fährt er auf der Hüllfläche durch
BODEN_GLEICH = 1e-6  # mm – so genau gilt „auf dem Teilboden“
LUECKE_KNICK = 0.04  # mm – so weit darf die Hüllfläche in einer Lücke je Stelle nach unten knicken
# Steigt die Hüllfläche hinter dem Zeilenende steiler als so viele Grad und zugleich so viel mal
# stärker als auf dem letzten Stück davor, steht dort eine Wand (eine steile gewählte Fläche steigt
# schon vorher so – an ihr bleibt das letzte Stück dabei).
ENDE_STEIL = 80.0
ENDE_SPRUNG = 3.0
TOLERANZ_GERADE = 0.002  # mm – so weit darf ein ausgelassener Punkt von der Geraden liegen
NACH_OBEN = 0.05  # so weit muss eine Normale nach oben zeigen (n_z) – sonst sieht er nichts
GRENZWINKEL = 45.0  # Grad – steiler: Höhenlinien, flacher: Zeilen; 0: nur Zeilen
UEBERLAPP = 3.0  # Grad – so weit überlappen Zeilen und Höhenlinien an der Grenze
RASTER = 0.25  # mm – das Raster der Hüllfläche für Neigung, Höhenlinien und die Spirale
REST = 0.01  # mm – so viel mehr muss der Fräser davor stehen lassen, damit das Restschlichten fährt
_TIEF = -1e6  # mm – wo die Spitze nichts trifft: für den Schnitt beliebig tief
_FREI = 1e6  # mm – wo die Spitze nicht fährt (unter dem Teilboden): für den Schnitt so hoch, dass
# sie nichts nimmt
UNTERKANTE_LINIE = 0.05  # mm – so weit dürfen die Linien um den Rest an der Unterkante abweichen
UNTERKANTE_SCHRITTE = 12.0  # so viele Rasterschritte je Radius misst _unterkante höchstens
BODENRUNDE_ANFAHRT = 1.0  # mm – so weit neben der Runde auf dem Teilboden taucht die Kugel ein
VORSCHAU_RASTER = 0.5  # mm – im Assistenten
SPIRALE = "spirale"
FLAECHE = "flaeche"  # Richtung: entlang der Fläche (Flowline)
AEQUI = "aequidistant"  # Richtung: Ringe im gleichen Abstand im Raum (3D-Offset)
WINKEL = "winkel"  # Richtung: Zeilen im Winkel `Schlichtwerte.winkel` zu X
WINKEL_VORGABE = 45.0  # Grad
ABSTAND_RUNDEN = 12  # höchstens so oft hin und zurück, bis das Abstandsfeld steht
# Ab so vielen Zellen rechnet der Rechenkern das Abstandsfeld (Rechnung 19); darunter kostet
# der Weg zum Kern mehr als die Rechnung.
KERN_AB_ZELLEN = 400
# _vereinfacht (Zeile, Ebene) und _vereinfacht3d (Raum) ab so vielen Punkten im Rechenkern
# (Rechnung 28, kern.punkte_vereinfachen). Gemessen 2026-12-12 an 3353 Zeilen und 10 736 Linien
# aus test_schlichten3d: Eine Frage kostet 0,03–0,04 ms; Python braucht für eine Zeile mit 17–24
# Stellen 0,09 ms (bis 6: 0,02 ms), im Raum schon für vier Punkte 0,06 ms und für 5–64 0,1 ms.
KERN_AB_ECKEN = 16
KERN_AB_ECKEN_RAUM = 8
STUFE = 5.0  # mm – liegen die vier Rasterpunkte um eine Stelle weiter auseinander, springt dort
# die Hüllfläche (die Kugel stößt an eine Wand): dort genau gerechnet (B-014); oben an einer
# Rundung, wo sie steil wird, bis etwa 3 mm
# mm – how deep (square to the surface) the cutter may be in the part anywhere on the path, points
# and straight moves alike (_ohne_einschnitt). With ANLAUF_QUER it stays below 0.01 mm.
EINSCHNITT = 0.004
ANLAUF_LAENGS = 0.2  # mm – a straight move is probed this densely along its length …
ANLAUF_QUER = 0.005  # mm – … and, where it cuts in, this densely in the plane
ANLAUF_STELLEN = 4000  # at most so many places per move
ANLAUF_BLOCK = 500_000  # places asked for at once
ENTBEHRLICH_MINDEST = 1.0  # s – a stretch left out saves at least this (_ohne_entbehrliches)
ENTBEHRLICH_WEIT = 12.0  # mm – the link across is at most this long
ENTBEHRLICH_GLEICH = 0.003  # mm – a ring finishes a place if it leaves at most this much more
ENTBEHRLICH_MEHR = 0.005  # mm – more than this at any sample of the check: the stretch stays
ENTBEHRLICH_PROBEN = 0.2  # mm – distance of the samples on the surface
HOEHENLINIE_HALBIERUNGEN = 6  # raster 0.25 mm / 2^6: contour corners to 0.004 mm (_auf_hoehe)
GRAT_STEIGUNG = 0.5  # so flach muss ein Grat des Abstandsfelds längs laufen, damit er eine Bahn
# bekommt – an der Ecke eines Rechtecks steigt er mit 0,71 und die Ringe laufen um ihn herum
FLUSS_PROBEN = 64  # so viele Stellen je Kurve, an denen der Abstand quer gemessen wird
FLUSS_FEIN = 400  # so fein wird quer vorgerechnet


@dataclass
class Schlichtwerte:
    """Was das 3D-Schlichten braucht; Längen in mm, z nach oben im Job."""

    form: object  # fraeserform.Form des Fräsers
    oben: float  # z, über dem nichts mehr steht (das Rohteil)
    sicher: float  # z für den Eilgang über allem
    grathoehe: float = GRATHOEHE
    aufmass: float = 0.0  # bleibt auf den Flächen stehen
    richtung: str = (
        "auto"  # „auto“ (die schnellste), „x“, „y“, „spirale“, „flaeche“, „aequidistant“, „winkel“
    )
    winkel: float = WINKEL_VORGABE  # Grad zu X – die Zeilen bei Richtung „winkel“
    einseitig: bool = False  # die Zeilen alle in dieselbe Richtung statt im Zickzack
    grenzwinkel: float = GRENZWINKEL  # Grad – steiler: Höhenlinien; 0: nur Zeilen
    gleichlauf: bool = True  # Höhenlinien mit dem Material rechts (M3)
    sicherheit: float = vb.SICHERHEIT
    schritt: float = SCHRITT
    raster: float = RASTER
    vorschub: float = 0.0  # mm/min – für die Zeit; 0: 1000
    eintauchen: float = 0.0
    davor: object = (
        None  # fraeserform.Form des größeren Fräsers davor: nur der Rest (Restschlichten)
    )
    rest: float = REST
    # z des Teilbodens: Tiefer fährt die Spitze nie (planen setzt ihn aus dem Teil; −inf: aus).
    boden: float = -math.inf
    # Zum Schluss eine Runde mit der Spitze auf dem Teilboden (_bodenrunde) – nur auf Wahl.
    bodenrunde: bool = False
    # Von den Ringen (äquidistant) auslassen, was andere Ringe ohnehin fertig machen
    # (_ohne_entbehrliches) – nur auf Wahl, nur mit einer Kugel und einem Kern, der es rechnet.
    entbehrlich: bool = False
    # Die Zeilen als Umlauf im Gleichlauf (_im_umlauf): eine Seite hin, um das Ende, die andere
    # zurück – mit `rohteil` (x_von, x_bis, y_von, y_bis) ohne Abheben (_ums_ende).
    umlauf: bool = False
    rohteil: tuple = None
    # Im Winkel (_im_winkel): das gedrehte Rechteck des Rohteils ((x, y) …) – je Zeile, wo sie
    # das Rohteil verlässt (_rohteil_bei); und wie weit die Zeilen längs reichen (u_von, u_bis),
    # damit das U hinter dem Rohteil noch im Raster liegt. None: der Kasten `rohteil`.
    rohteil_ecken: tuple = None
    u_bereich: tuple = None
    # Was an der Unterkante stehen bleibt (_unterkante), mitrechnen – nicht für die Zustellungen
    # vor der fertigen Bahn (in_stufen): Dafür rechnete planen() je Stufe das ganze Raster.
    unterkante: bool = True
    # Eine Zustellung in einer Rinne (in_stufen mit `lagen`): Die Spitze fährt nie tiefer als
    # `lage` (z), und gefahren wird nur, wo sie unter `lage_davor` kommt – darüber hat die
    # Zustellung davor schon alles weggenommen. ±inf: aus.
    lage: float = -math.inf
    lage_davor: float = math.inf
    # Eine Rinne läuft durch: Hinter den Enden der Flächen fährt die Zeile auf der Höhe weiter,
    # die sie am Ende hatte, statt neben dem Teil über die Kante hinabzurollen (dort steht noch
    # Rohteil: an der Rinne R 10 mit Kugel R 4 4,2 mm tief, die Stufe war 2).
    gerade_enden: bool = False
    # In einer Rinne (auch der fertige Durchgang nach den Zustellungen in Lagen): Eine Zeile, die
    # am Rand des Rohteils beginnt, fährt von der Seite hinein (_von_aussen), nicht senkrecht.
    seitlich: bool = False
    # Eine Zustellung in der Rinne (_von_innen): die mittlere Zeile vorwärts (True) oder rückwärts
    # (False) – sie beginnt, wo die Zustellung davor endete (Schlichtbahn.ende_vorwaerts). None:
    # wie es sich ergibt.
    anfang_vorwaerts: object = None
    # Der Zeilenabstand direkt (mm) statt aus der Grathöhe – das 3D-Schruppen „Entlang“ gibt
    # das ae des Fräsers vor. 0: aus der Grathöhe wie bisher.
    zeilenabstand: float = 0.0
    # Schruppen ins volle Rohteil (_vom_rand; mit `umlauf` und `rohteil`): die Zeilen vom freien
    # Rand des Rohteils her nach innen, jede im Gleichlauf nach der Reihenfolge (das Material
    # steht dort, wo noch keine Zeile fuhr – nicht dort, wo die Fläche höher liegt); Zeilen, die
    # nichts mehr abtragen, fallen weg; beginnt eine Zeile mitten im Rohteil, gilt ImVollen.
    vom_rand: bool = False
    # Mit `vom_rand`: So steil (Grad) darf eine Zeile hinabfahren, während sie breiter schneidet
    # als mit dem Randstreifen der Stirn – sonst gilt ZuSteil (_vom_rand). 0: keine Prüfung.
    eintauchwinkel: float = 0.0
    # Mit `vom_rand`: der Materialstand davor (materialstand.Materialstand) – das Rohteil steht
    # je Streifen nur so hoch, wie er zeigt (_stand_streifen): Zeilen und Zeilenstücke ohne
    # Material fallen weg, ZuSteil und Vollschnitt gelten gegen ihn. None: das volle Rohteil.
    stand: object = None


class ImVollen(ValueError):
    """Schlichtwerte.vom_rand: Die Zeilen laufen nicht frei vom Rand des Rohteils her – die erste
    wäre eine Nut ins Volle, oder eine Zeile begänne mitten im Rohteil."""


class Vollschnitt(ImVollen):
    """Schlichtwerte.vom_rand: Eine Zeile läge tiefer als die Zeilen, die vor ihr fuhren (eine
    Kehle, eine Schräge, die vom freien Rand her nach innen abfällt) – der Fräser schnitte dort
    mit dem ganzen Durchmesser statt mit dem Streifen des Zeilenabstands."""


class ZuSteil(ImVollen):
    """Schlichtwerte.vom_rand: Eine Zeile führe steiler hinab als `eintauchwinkel` und schnitte
    dabei nicht nur mit dem Randstreifen der Stirn, sondern bis zu ihrer Mitte im Vollen."""


@dataclass
class Schlichtbahn:
    """Ergebnis von planen()."""

    punkte: list  # [bahn.Punkt], der erste ist der Start (Eilgang, oben)
    zeilen: int  # Zeilen mit Schnitt
    laengs_x: bool
    abstand: float  # der Zeilenabstand (mm)
    z_min: float
    laenge: float  # mm im Vorschub
    zeit: float  # Minuten (bahn.zeit)
    hoehenlinien: int = 0  # Höhen mit Höhenlinien (Steil/Flach)
    spirale: bool = False  # eine Spirale statt Zeilen (dann `zeilen` 0)
    umlaeufe: int = 0  # die Umläufe der Spirale
    flaeche: bool = False  # entlang der Fläche (dann `zeilen` die Kurven)
    aequidistant: bool = False  # Ringe im gleichen Abstand (dann `zeilen` die Ringe)
    winkel: float = None  # Zeilen im Winkel: Grad zu X (dann `laengs_x` im gedrehten Teil)
    unterkante: object = None  # Unterkante: der Rest, den der Teilboden stehen lässt; None: keiner
    bodenrunden: int = 0  # die Runden mit der Spitze auf dem Teilboden am Schluss (_bodenrunde)
    bodenrunde_minuten: float = 0.0  # so viel länger dauert die Bahn mit diesen Runden
    entbehrlich: float = 0.0  # so viele Minuten sparen ausgelassene Stücke (_ohne_entbehrliches)
    # Die gewählten Flächen reichen bis an den Teilboden (dort nahm er ihnen Lagen): Dann kann eine
    # Runde auf dem Boden etwas wegnehmen, auch wenn das grobe Raster der Vorschau keinen Rest an
    # der Unterkante sieht (Rippe mit 80° Schräge: in der Vorschau keiner, fertig 0,22 mm).
    boden_erreicht: bool = False
    stufen: int = 0  # Zustellungen vor der fertigen Bahn (in_stufen)
    # Die letzte Zeile lief vorwärts (True: zu größerem u) oder rückwärts – None: unbekannt.
    ende_vorwaerts: object = None
    # Nur `vom_rand` (das 3D-Schruppen „Entlang“): So dick (mm, senkrecht zur Fläche) bleibt
    # zwischen zwei Zeilen höchstens eine Stufe über dem Aufmaß stehen (_stufen_dicke).
    stufe_dicke: float = 0.0
    # Der Fräser ist zu groß für eine gewählte Rundung (rundung_bahn.Rundungsrest); None: nirgends
    rundung: object = None
    kehlen: int = 0  # so viele Rundungen mit (fast) dem Radius des Fräsers, je ein Zug am Schluss


@dataclass
class Unterkante:
    """Der Rest an der Unterkante (B-033): Reicht eine gewählte Fläche bis an den Teilboden, kommt
    die Kugel nicht ganz hinunter – tiefer als der Boden fährt die Spitze nie. Was dort stehen
    bleibt, gemessen im Raster gegen dieselbe Bahn ohne Boden."""

    hoehe: float  # mm über dem Teilboden: bis dort hinauf bleibt Rest auf der Fläche
    dicke: float  # mm, senkrecht gemessen: das meiste, das stehen bleibt
    linien: tuple = ()  # ((x, y, z), …) je Linienzug um den Rest – fürs Bild im Teil
    # Wo eine kleinere Kugel den Rest wegnähme – (n, 2) x, y im Abstand `schritt` – und der
    # Teilboden: für koerper_an_der_unterkante (bleiben Hals, Schaft und Halter dort frei?).
    stellen: object = None
    schritt: float = 0.0
    boden: float = 0.0


# --- Flächen --------------------------------------------------------------------------------


def ist_freiform(form, name):
    """Ist die Fläche `name` eine Freiformfläche fürs 3D-Schlichten – nach oben gewandt, aber
    weder eben nach oben noch eine senkrechte Wand, keine gezeichnete Fase oder Rundung (die
    fräst „Entgraten“ genau) und keine Senkung (die senkt „Senken“)?"""
    from . import entgrat_bahn as eb
    from . import kontur_bahn as kb
    from . import stl_teil
    from . import vierachs_flaechen as vf

    daten = stl_teil.daten(form)
    if daten is not None:  # ein Körper aus einem STL: aus der Normale seines Dreiecks
        nummern = daten.nummern([name])
        if not len(nummern):
            return False
        nz = float(daten.normale[nummern[0], 2])
        return NACH_OBEN < nz < 1.0 - hf.GERADE  # nach oben, nicht eben oben (keine Wand)
    nummern = vf.nummern([name])
    if not nummern or nummern[0] >= ft.anzahl(form):
        return False
    flaeche = ft.flaeche(form, nummern[0])
    if hf.ebenen_oben(form, [name]) or kb.ist_wand(flaeche):
        return False
    try:
        u0, u1, v0, v1 = flaeche.ParameterRange
        oben = False
        for i in range(4):
            for j in range(4):
                n = flaeche.normalAt(u0 + (u1 - u0) * (i + 0.5) / 4, v0 + (v1 - v0) * (j + 0.5) / 4)
                oben = oben or n.z > NACH_OBEN * max(n.Length, 1e-12)
    except Exception:  # OCC: keine Parameter
        return False
    if not oben:
        return False
    from . import senken as sk

    return not eb.ist_fase(form, name) and not sk.ist_senkung(form, name)


def freiformflaechen(form, namen):
    """Die Namen unter `namen`, die Freiformflächen sind (ist_freiform) – bei einem Körper aus
    einem STL alle auf einmal aus den Normalen seiner Dreiecke."""
    from . import stl_teil

    daten = stl_teil.daten(form)
    if daten is not None:
        nummern = daten.nummern(namen)
        nz = daten.normale[nummern, 2]
        return [f"Face{n + 1}" for n in nummern[(nz > NACH_OBEN) & (nz < 1.0 - hf.GERADE)]]
    return [n for n in namen if ist_freiform(form, n)]


def zeilenabstand(form, grathoehe):
    """Der größte Abstand zweier Zeilen, bei dem auf ebener Fläche höchstens `grathoehe` stehen
    bleibt (Form.kammhoehe) – nie mehr als 90 % des Durchmessers."""
    hoechstens = 1.8 * form.radius
    if form.kammhoehe(hoechstens) <= grathoehe:
        return hoechstens
    unten, oben = 0.0, hoechstens
    for _ in range(60):
        mitte = (unten + oben) / 2
        if form.kammhoehe(mitte) <= grathoehe:
            unten = mitte
        else:
            oben = mitte
    return max(unten, 0.01)


def _gewoelbt(form):
    """Die Form, aus der der Zeilenabstand auf gewölbten Flächen folgt: Beim Torusfräser trägt
    dort nur die Eckrundung – eine Kugel mit seinem kleinsten Bogenradius –, nicht die ebene Stirn.
    Mit der Stirn gerechnet (Abstand 4,3 mm bei R 3 / r 1 und Grathöhe 0,01) blieben auf einer
    Kuppel bis 1,6 mm stehen statt 0,01 (Sicherheitsprüfung, nachgestellt am 2026-11-13). Kugel
    und Schaftfräser bleiben, wie sie sind."""
    from . import fraeserform as ff

    stuecke = getattr(form, "stuecke", ())
    boegen = [s.radius for s in stuecke if s.art == ff.BOGEN and s.radius > 0]
    eben = any(s.art == ff.EBEN and s.rho_bis - s.rho_von > 1e-6 for s in stuecke)
    return ff.kugel(min(boegen)) if eben and boegen else form


SCHARF_STEIL = 0.98  # Anteil der gewählten Fläche (von flach nach steil), nach dem die Neigung gilt


def _abstand_scharfe_ecke(form, grathoehe, netz_gewaehlt, abstand):
    """Der Zeilenabstand für einen Fräser mit scharfer Ecke (Schaftfräser: ebene Stirn, keine
    Eckrundung) auf den gewählten Flächen – höchstens `abstand`. Auf einer geneigten Fläche
    schneidet nur die Ecke: Zeile neben Zeile bleibt eine Treppe stehen, ihre Stufen ragen um
    Abstand × sin(Neigung) über die Fläche. Mit dem Abstand für die ebene Fläche (90 % des
    Durchmessers) plante das 3D-Schlichten an Manuels „testteil schräge“ 2 Zeilen über eine
    15 mm breite Leiste mit zwei Schrägen (Manuel, 2026-12-12: „so wird das aber nichts mit dem
    abzeilen“, „alles … so exakt wie möglich darzustellen mit dem 12er fräser“). Gerechnet mit
    der Neigung, unter der SCHARF_STEIL der Fläche liegen (ein schmaler Rand, der in eine Wand
    kippt, soll nicht alles bestimmen); was dort mehr stehen bleibt, misst die Prüfung."""
    from . import fraeserform as ff

    stuecke = getattr(form, "stuecke", ())
    if not any(s.art == ff.EBEN and s.rho_bis - s.rho_von > 1e-6 for s in stuecke):
        return abstand
    if any(s.art == ff.BOGEN and s.radius > 0 for s in stuecke):
        return abstand
    punkte, dreiecke = np.asarray(netz_gewaehlt[0], float), np.asarray(netz_gewaehlt[1])
    if not len(dreiecke):
        return abstand
    ecken = punkte[dreiecke]
    normale = np.cross(ecken[:, 1] - ecken[:, 0], ecken[:, 2] - ecken[:, 0])
    doppelt = np.linalg.norm(normale, axis=1)
    gut = doppelt > 1e-12
    if not gut.any():
        return abstand
    sinus = np.sqrt(np.clip(1.0 - (normale[gut, 2] / doppelt[gut]) ** 2, 0.0, 1.0))
    reihe = np.argsort(sinus)
    anteil = np.cumsum(doppelt[gut][reihe]) / doppelt[gut].sum()
    steil = float(sinus[reihe][min(int(np.searchsorted(anteil, SCHARF_STEIL)), len(reihe) - 1)])
    if steil < 1e-3:
        return abstand
    return min(abstand, max(grathoehe / steil, 0.01))


def _netze(form_teil, namen, toleranz):
    """(das ganze Teil, das Teil ohne die Flächen `namen`) als vierachs_huelle.Netz und die
    gewählten Flächen allein (Punkte, Dreiecke, Fläche je Dreieck) – einmal vernetzt."""
    from . import vierachs_flaechen as vf

    fnetz = vf.vernetze(form_teil, toleranz)
    bleibt = ~np.isin(fnetz.flaeche, np.asarray(vf.nummern(namen), dtype=np.int64))
    dreiecke = fnetz.netz.dreiecke[bleibt]
    benutzt = np.unique(dreiecke)
    neu = np.full(len(fnetz.netz.punkte), -1, dtype=np.int64)
    neu[benutzt] = np.arange(len(benutzt))
    rest = vh.Netz(fnetz.netz.punkte[benutzt], neu[dreiecke], toleranz)
    flaeche = fnetz.flaeche[~bleibt]
    from . import stl_teil

    if stl_teil.daten(form_teil) is not None:
        # Ein Körper aus einem STL: seine Dreiecke sind eine glatte Fläche – die Normalen gemittelt
        # über alle (_beruehrt), nicht je Dreieck für sich (68.242 Durchgänge).
        flaeche = np.zeros_like(flaeche)
    gewaehlt = (fnetz.netz.punkte, fnetz.netz.dreiecke[~bleibt], flaeche)
    return fnetz.netz, rest, gewaehlt


def _beruehrt(gewaehlt, form, xs, ys):
    """Maske im Raster (xs, ys): wo die Spitze steht, wenn der Fräser `form` eine der gewählten
    Flächen innen berührt. Jedes Dreieck wird verschoben – jeder Punkt um die Stütze des
    Fräsers (Form.stuetze) zur Seite seiner Normale (gemittelt über die Dreiecke derselben
    Fläche; die Kugel: um r · n) – und ins Raster gelegt. Was fehlt, ist der Saum, in dem er nur
    noch über eine Kante rollt (an der Außenkante eines Teils, an einem Absatz): Dort fräst er an
    den Flächen nichts mehr, und die Hüllfläche fällt fast senkrecht – aus dem Raster gerechnet,
    schnitte er dort in die Kante (an einer Welle ohne Platte 0,05 mm in die Seite)."""
    punkte, dreiecke, flaeche = gewaehlt
    beruehrt = np.zeros((len(xs), len(ys)), dtype=bool)
    for nummer in np.unique(flaeche):
        d = dreiecke[flaeche == nummer]
        a, b, c = punkte[d[:, 0]], punkte[d[:, 1]], punkte[d[:, 2]]
        n = np.cross(b - a, c - a)  # so lang wie die doppelte Fläche: gewichtet
        if float(np.sum(n[:, 2])) < 0:
            n = -n  # die Fläche andersherum vernetzt
        laenge = np.linalg.norm(n, axis=1)
        nach_oben = n[:, 2] >= NACH_OBEN * np.maximum(laenge, 1e-300)
        d, n = d[nach_oben], n[nach_oben]
        if not len(d):
            continue
        normale = np.zeros_like(punkte)
        for ecke in range(3):
            np.add.at(normale, d[:, ecke], n)
        benutzt = np.unique(d)
        nb = normale[benutzt]
        nb /= np.maximum(np.linalg.norm(nb, axis=1), 1e-300)[:, None]
        seitlich = np.hypot(nb[:, 0], nb[:, 1])
        rho, _z = form.stuetze(np.arctan2(seitlich, np.maximum(nb[:, 2], 0.0)))
        weit = np.where(seitlich > 1e-9, rho / np.maximum(seitlich, 1e-9), 0.0)
        verschoben = np.zeros((len(benutzt), 3))
        verschoben[:, 0] = punkte[benutzt, 0] + weit * nb[:, 0]
        verschoben[:, 1] = punkte[benutzt, 1] + weit * nb[:, 1]
        neu = np.full(len(punkte), -1, dtype=np.int64)
        neu[benutzt] = np.arange(len(benutzt))
        flach = vh.Netz(verschoben, neu[d], 0.0)
        beruehrt |= hf.hoehen(flach, xs, ys) > hf.KEIN_TREFFER / 2
    return beruehrt


# --- Bahn -----------------------------------------------------------------------------------


def _vereinfacht(u, z):
    """Die Stellen (Indizes) einer Zeile, die bleiben: Douglas-Peucker auf (u, z) mit
    TOLERANZ_GERADE. Ab KERN_AB_ECKEN Stellen im Rechenkern (Rechnung 28) – dieselben Stellen
    wie `_vereinfacht_selbst`; ohne Kern und wo er sich nicht festlegt, rechnet Python."""
    if (
        len(u) >= KERN_AB_ECKEN
        and isinstance(u, np.ndarray)
        and isinstance(z, np.ndarray)
        and u.dtype.char == z.dtype.char == "d"  # float64 – sonst rechnet Python in seiner Art
    ):
        from . import kern

        punkte = np.empty((len(u), 2))
        punkte[:, 0] = u
        punkte[:, 1] = z
        bleibt = kern.punkte_vereinfachen(punkte, TOLERANZ_GERADE, GLEICH)
        if bleibt is not None:
            return list(np.flatnonzero(bleibt))
    return _vereinfacht_selbst(u, z)


def _vereinfacht_selbst(u, z):
    """`_vereinfacht` in Python – der Maßstab für Rechnung 28."""
    n = len(u)
    if n <= 2:
        return list(range(n))
    behalten = np.zeros(n, dtype=bool)
    behalten[0] = behalten[-1] = True
    stapel = [(0, n - 1)]
    while stapel:
        a, b = stapel.pop()
        if b - a < 2:
            continue
        du, dz = u[b] - u[a], z[b] - z[a]
        laenge = math.hypot(du, dz)
        innen = np.arange(a + 1, b)
        if laenge < GLEICH:
            abstand = np.hypot(u[innen] - u[a], z[innen] - z[a])
        else:
            abstand = np.abs((u[innen] - u[a]) * dz - (z[innen] - z[a]) * du) / laenge
        k = int(np.argmax(abstand))
        if abstand[k] > TOLERANZ_GERADE:
            m = int(innen[k])
            behalten[m] = True
            stapel.append((a, m))
            stapel.append((m, b))
    return list(np.flatnonzero(behalten))


def _laeufe(maske, z, schritt):
    """[(von, bis)] – die Stücke einer Zeile, wo gefräst wird (Indizes, `bis` eingeschlossen),
    je um eine Stelle verlängert – nicht an einer Wand hinauf (ENDE_STEIL): Fiel die nächste
    Stelle genau auf die Taschenwand, war ihre Höhe die Oberkante, und jede Zeile rieb 13 mm an der
    fertigen Wand hoch und wieder hinab (Tasche mit Bodenrundung, 2026-12-25). Lücken kürzer als
    LUECKE_FAHREN über festem Grund zu einem Stück verbunden."""
    n = len(maske)
    stellen = np.flatnonzero(maske)
    if not len(stellen):
        return []
    laeufe = []
    von = bis = int(stellen[0])
    for i in stellen[1:]:
        i = int(i)
        if i == bis + 1:
            bis = i
            continue
        luecke = z[bis + 1 : i]
        # Eine Lücke nur durchfahren, wenn die Hüllfläche darin nirgends nach unten knickt: Über
        # einer Kante (eine Rippe zwischen zwei gewählten Flächen) rollt die Kugel mit Krümmung
        # 1/R, die Sehne zwischen zwei Stellen läge darunter – 0,05 mm im Hindernis
        # (Sicherheitsprüfung, nachgestellt am 2026-11-13). Nach oben gewölbt (der Fuß einer
        # Kuppel) ist harmlos.
        with np.errstate(invalid="ignore"):
            glatt = bool(np.all(np.diff(z[max(bis - 1, 0) : i + 2], 2) >= -LUECKE_KNICK))
        if (i - bis - 1) * schritt < LUECKE_FAHREN and np.all(np.isfinite(luecke)) and glatt:
            bis = i
            continue
        laeufe.append((von, bis))
        von = bis = i
    laeufe.append((von, bis))
    ergebnis = []
    wand = schritt * math.tan(math.radians(ENDE_STEIL))

    def weiter(aussen, rand, innen):
        """Geht es am Zeilenende noch eine Stelle weiter – oder steht dort eine Wand?"""
        if not 0 <= aussen < n or not np.isfinite(z[aussen]):
            return False
        davor = z[rand] - z[innen] if rand != innen else 0.0
        return z[aussen] - z[rand] <= max(wand, ENDE_SPRUNG * davor)

    for von, bis in laeufe:
        ergebnis.append(
            (
                von - 1 if weiter(von - 1, von, min(von + 1, bis)) else von,
                bis + 1 if weiter(bis + 1, bis, max(bis - 1, von)) else bis,
            )
        )
    return ergebnis


@dataclass
class _Raster:
    """Die Hüllfläche im Raster (x längs Achse 0, y längs Achse 1) – für Neigung und
    Höhenlinien."""

    xs: np.ndarray
    ys: np.ndarray
    z: np.ndarray  # die Spitze (mit Aufmaß); −inf, wo der Fräser nichts trifft
    gewaehlt: np.ndarray  # die gewählten Flächen bestimmen die Höhe
    neigung: np.ndarray  # rad; nan, wo es keine gibt
    innen: np.ndarray = None  # der Fräser berührt die gewählten Flächen innen (_beruehrt)
    genau: object = None  # _Genau: die Hüllfläche an einzelnen Stellen genau (B-014)
    # Für den Rest an der Unterkante (_unterkante): die Hüllfläche ohne den Teilboden (Spitze
    # ohne Aufmaß), wo die gewählten Flächen ohne ihn die Höhe bestimmten, und wo er sie nimmt.
    roh: np.ndarray = None
    ideal: np.ndarray = None
    unter: np.ndarray = None

    def index(self, x, y):
        sx = self.xs[1] - self.xs[0]
        sy = self.ys[1] - self.ys[0]
        i = np.clip(np.rint((np.asarray(x, dtype=float) - self.xs[0]) / sx), 0, len(self.xs) - 1)
        j = np.clip(np.rint((np.asarray(y, dtype=float) - self.ys[0]) / sy), 0, len(self.ys) - 1)
        return i.astype(int), j.astype(int)

    def bei(self, feld, x, y):
        i, j = self.index(x, y)
        return feld[i, j]


def _ueber_dem_boden(alle, w):
    """(Hüllfläche, Maske „darunter“): die Hüllfläche `alle` (Spitze ohne Aufmaß) auf den
    Teilboden gehoben, wo die Spitze darunter käme – dort wird nicht gefräst (die Maske nimmt die
    Stellen aus den Zeilen), aber die Verbindungen gleiten auf der Höhe des Bodens darüber.
    Reicht eine Fläche bis an die Unterkante des Teils, rollte die Kugel dort über die Kante – die
    Spitze neben dem Teil bis 1,4 mm (Kugel Ø 6) und 3,0 mm (Ø 12) unter dem Boden, auf über 700 mm
    Weg (Kuppel R 40, die am Boden endet; gemessen 2026-11-14, B-033). Dort stehen Backen,
    Unterlagen, der Tisch. Manuel, 2026-11-14: „der teilboden darf nicht überfahren werden es
    müssen dann reste bleiben“ – die Zeile endet, wo sie den Boden erreicht, an der Unterkante
    bleibt der Rest."""
    # Der Bleistift rechnet hier mit seinen eigenen Werten, ohne Boden: Er folgt nur Kehlen im
    # Teil – und ein auf den Boden gehobener Rand sähe für ihn wie eine Kehle aus.
    boden = getattr(w, "boden", -math.inf)
    if not math.isfinite(boden):
        return alle, np.zeros(alle.shape, dtype=bool)
    grenze = boden - max(w.aufmass, 0.0)
    with np.errstate(invalid="ignore"):
        darunter = np.isfinite(alle) & (alle < grenze - BODEN_GLEICH)
    return np.where(darunter, grenze, alle), darunter


def laengsrichtung(form_teil, namen):
    """Laufen alle Flächen `namen` gerade in einer Richtung durch – Ebenen und Rundungen längs
    einer Leiste, eine einzelne Schräge längs ihres Gefälles –, die Richtung im Grundriss in Grad
    zu X (0 … 180), sonst None. Dann fährt das Schlichten gerade Zeilen in dieser Richtung
    (Manuel, 2026-11-28: „generell bei schrägen das geht meistens mit einem radien fräser indem
    man entlang fährt“; an der Leiste wählte „auto“ Kurven entlang der Fläche: „warum is das so
    zickzack ???“)."""
    import FreeCAD

    achsen, normalen = [], []
    # Viele Flächen auf einmal (formteile.flaechen): getElement geht je Aufruf alle Flächen durch –
    # am Geist aus einem STL (68 242 Dreiecke) stand das Fenster beim Anlegen dreimal je 19 s
    # (2026-11-29).
    namen = list(namen)
    nummern = [int(n[4:]) - 1 for n in namen if str(n).startswith("Face") and str(n)[4:].isdigit()]
    try:
        gefunden = ft.flaechen(form_teil, nummern)
    except Exception:  # noqa: BLE001 – ein Netz (STL)
        return None
    if len(gefunden) != len(namen):
        return None  # ein fremder Name
    for _nummer, teil in gefunden:
        try:
            flaeche = teil.Surface
        except Exception:  # noqa: BLE001
            return None
        art = type(flaeche).__name__
        if art == "Plane":
            normalen.append(FreeCAD.Vector(flaeche.Axis))
        elif art == "Cylinder":
            achsen.append(FreeCAD.Vector(flaeche.Axis))
        elif art == "SurfaceOfExtrusion":
            achsen.append(FreeCAD.Vector(flaeche.Direction))
        else:
            return None
    d = None
    if achsen:
        d = achsen[0]
        if any(a.cross(d).Length > 1e-3 for a in achsen[1:]):
            return None
    else:
        for i, n1 in enumerate(normalen):
            for n2 in normalen[i + 1 :]:
                if n1.cross(n2).Length > 1e-3:
                    d = n1.cross(n2)
                    break
            if d is not None:
                break
        if d is None and normalen:
            n = normalen[0]
            d = FreeCAD.Vector(n.x, n.y, 0.0)  # eine Schräge allein: längs ihres Gefälles
    if d is None or d.Length < 1e-9:
        return None
    d.normalize()
    if any(abs(n.dot(d)) > 1e-3 for n in normalen) and (achsen or len(normalen) > 1):
        return None
    if math.hypot(d.x, d.y) < 0.2:
        return None  # fast senkrecht: keine Zeilen
    return math.degrees(math.atan2(d.y, d.x)) % 180.0


STUFEN_GRAT = 0.3  # mm Grathöhe der Zustellungen vor der fertigen Bahn (grob)
STUFEN_AUFMASS = 0.3  # mm über dem fertigen Maß endet die letzte Zustellung
STUFEN_HOECHSTENS = 30  # so viele Zustellungen über der fertigen Fläche höchstens
# mm – so weit muss die Spitze unter die Lage davor kommen, damit eine Zustellung dort fährt.
LAGE_SCHNEIDET = 0.01


@dataclass
class Rinne:
    """Eine Kehlnut: eine nach oben offene Rinne mit rundem Grund (ein hohler Zylinder mit
    waagrechter Achse), die gerade durch das Teil läuft (rinne)."""

    radius: float  # mm
    achse: tuple  # (x, y, 0), Länge 1 – die Richtung der Rinne
    punkt: tuple  # (x, y, z) auf der Achse
    unten: float  # z des Grundes
    oben: float  # z, bis wohin die Rundung reicht (ihr höchster Punkt)
    breite: float  # mm oben – so breit ist die Rundung an ihrer höchsten Stelle
    flaechen: tuple  # die Zylinderflächen der Rinne
    stirn: str = None  # eine ebene Fläche des Teils, durch die die Rinne hinausläuft (quer zu ihr)


def _hohler_zylinder(flaeche):
    """(Achse, Punkt auf der Achse, Radius) der Fläche, wenn sie ein hohler Zylinder mit
    waagrechter Achse ist (die Normale zeigt zur Achse hin: der Grund einer Rinne, keine
    gewölbte Rundung an einer Kante) – sonst None. Achse und Punkt als FreeCAD.Vector, die
    Achse mit z = 0 und Länge 1."""
    import FreeCAD

    z = flaeche.Surface
    if type(z).__name__ != "Cylinder":
        return None
    achse = FreeCAD.Vector(z.Axis)
    if abs(achse.z) > 1e-6:
        return None
    achse = FreeCAD.Vector(achse.x, achse.y, 0.0)
    achse.normalize()
    mitte = FreeCAD.Vector(z.Center)
    try:
        u0, u1, v0, v1 = flaeche.ParameterRange
        u, v = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
        p, n = flaeche.valueAt(u, v), flaeche.normalAt(u, v)
    except Exception:  # noqa: BLE001
        return None
    hin = mitte - p
    hin = hin - achse * hin.dot(achse)
    if hin.Length < 1e-9 or n.dot(hin) <= 0:
        return None  # gewölbt (eine Rundung an einer Kante), nicht hohl
    return achse, mitte, float(z.Radius)


def _punkte(flaeche):
    """Punkte auf der Fläche (Ecken und ein Netz, RINNE_NETZ fein) – für die Ausdehnung
    gekrümmter Flächen: Ihre BoundBox ist nicht knapp (an der Rinne R 10 im Job lag ZMin
    0,07 mm unter dem Grund), und Ecken allein sagen nicht, wo eine Fläche quer zur Achse
    reicht, wenn eine kreuzende Nut sie anschneidet."""
    punkte = [v.Point for v in flaeche.Vertexes]
    try:
        punkte += list(flaeche.tessellate(RINNE_NETZ)[0])
    except Exception:  # noqa: BLE001 – dann nur die Ecken
        return punkte
    return punkte


# mm – so fein wird eine Zylinderfläche für ihre Ausdehnung vernetzt (_punkte).
RINNE_NETZ = 0.05
# mm – so viel kleiner als die Rinne ist der Körper, der frei sein muss (_rinne_frei): Die Fläche
# der Rinne selbst berührt ihn dann nicht.
RINNE_SPIEL = 0.01
# mm³ – mehr Teil darf im Körper der Rinne nicht stecken (_rinne_frei); Splitter an berührenden
# Flächen sind kleiner.
RINNE_IM_TEIL = 0.01


def _symmetrisch(punkte, achse, mitte, radius):
    """Reicht die Rundung (punkte) auf beiden Seiten der Achse gleich weit – eine Rinne, nicht
    eine Kehle am Fuß einer Wand (ein Viertelkreis, nur eine Seite: Der Zweifler fand dort die
    Frage „Wie soll die Rinne werden?“ an einer Rundung R 8, 2026-11-28)?"""
    import FreeCAD

    quer = FreeCAD.Vector(-achse.y, achse.x, 0.0)
    q = [(p - mitte).dot(quer) for p in punkte]
    if not q:
        return False
    links, rechts = -min(q), max(q)
    grenze = max(0.02 * radius, 1e-3)
    return links > grenze and rechts > grenze and abs(links - rechts) <= grenze


def _rinne_frei(form_teil, achse, mitte, radius):
    """Ist der Körper der Rinne frei – der Zylinder mit ihrem Radius (RINNE_SPIEL kleiner) und
    darüber so breit wie er bis über das Teil, über die ganze Länge des Teils entlang der Achse
    und darüber hinaus? Dann läuft sie gerade durch, und nichts steht darin: kein Steg zwischen
    zwei Stücken der Rinne (der Zweifler fand: zwei Zylinderflächen auf einer Achse galten als
    eine Rinne, die Kugel R 10 fuhr 10 mm durch den Steg), kein geschlossenes Ende, kein
    Überhang. Darin bewegt sich alles, was „durchfahren“ und „vorfräsen“ fahren (die Kugel mit
    dem Radius der Rinne, der Schaftfräser darüber) – so prüfen beide das Teil mit. Anders als
    die Ecken der BoundBox geht das auch für eine schräge Rinne."""
    import FreeCAD
    import Part

    bb = form_teil.BoundBox
    ecken = [FreeCAD.Vector(x, y, 0.0) for x in (bb.XMin, bb.XMax) for y in (bb.YMin, bb.YMax)]
    von = min((e - mitte).dot(achse) for e in ecken) - 1.0
    bis = max((e - mitte).dot(achse) for e in ecken) + 1.0
    r = radius - RINNE_SPIEL
    quer = FreeCAD.Vector(-achse.y, achse.x, 0.0)
    hoch = max(bb.ZMax + 1.0 - mitte.z, 1.0)
    a = mitte + achse * von
    unten = a - FreeCAD.Vector(0, 0, r)
    links_oben, rechts_oben = a - quer * r, a + quer * r
    bogen = Part.Arc(links_oben, unten, rechts_oben).toShape()
    oben = FreeCAD.Vector(0, 0, hoch)
    draht = Part.Wire(
        [
            bogen,
            Part.makeLine(rechts_oben, rechts_oben + oben),
            Part.makeLine(rechts_oben + oben, links_oben + oben),
            Part.makeLine(links_oben + oben, links_oben),
        ]
    )
    koerper = Part.Face(draht).extrude(achse * (bis - von))
    try:
        return form_teil.common(koerper).Volume <= RINNE_IM_TEIL
    except Exception:  # noqa: BLE001 – lieber keine Rinne
        return False


def rinne(form_teil, namen):
    """Die Rinne (Rinne), wenn die Freiformflächen unter `namen` alle zu einer Kehlnut gehören:
    hohle Zylinder mit derselben waagrechten Achse und demselben Radius, nach oben offen (die
    Rundung reicht höchstens bis zur Achse), auf beiden Seiten der Achse gleich (_symmetrisch),
    alle Flächen des Teils auf diesem Zylinder gewählt, und ihr Körper frei durch das ganze Teil
    (_rinne_frei) – sonst None. Manuel, 2026-11-28: „wenn das eine rundung mit einem 10er radius
    ist .. würde ich das mit einerm runden fräser der nen radius von 4 hat abzeilen wollen“."""
    import FreeCAD
    import Part

    gewaehlt = [n for n in namen if str(n).startswith("Face")]
    zylinder = []
    try:  # viele Flächen auf einmal (formteile.flaechen), nicht getElement je Name
        geholt = dict(ft.flaechen(form_teil, [int(n[4:]) - 1 for n in gewaehlt]))
    except (Exception, ValueError):  # noqa: BLE001 – ein Netz (STL), ein fremder Name
        return None
    for name in gewaehlt:
        flaeche = geholt.get(int(name[4:]) - 1)
        if flaeche is None:
            return None
        if not ist_freiform(form_teil, name):
            continue  # eine ebene Fläche oben, eine Wand, eine Bohrung: gehört nicht dazu
        if type(flaeche.Surface).__name__ != "Cylinder":
            return None  # noch eine andere Freiformfläche dabei: keine Rinne allein
        zylinder.append((name, flaeche))
    if not zylinder:
        return None
    erste = _hohler_zylinder(zylinder[0][1])
    if erste is None:
        return None
    achse, mitte, radius = erste

    def auf_ihr(flaeche):
        """Liegt die Fläche auf dem Zylinder der Rinne (dieselbe Achse, derselbe Radius)?"""
        z = flaeche.Surface
        if type(z).__name__ != "Cylinder":
            return False
        quer = FreeCAD.Vector(z.Center) - mitte
        quer = quer - achse * quer.dot(achse)
        return (
            FreeCAD.Vector(z.Axis).cross(achse).Length <= 1e-6
            and quer.Length <= 1e-4
            and abs(z.Radius - radius) <= 1e-4
        )

    punkte = []
    unten, oben = math.inf, -math.inf
    for _name, flaeche in zylinder:
        if not auf_ihr(flaeche) or _hohler_zylinder(flaeche) is None:
            return None  # eine andere Achse, ein anderer Radius, gewölbt
        stueck = _punkte(flaeche)
        punkte += stueck
        oben = max(oben, max(p.z for p in stueck))
        # Der Grund: die unterste Linie des Zylinders, über die Länge der Fläche – nicht nur an
        # ihrem ersten Ende (eine schräge Rinne beginnt dort an der Kante des Teils, höher).
        laengs = [(p - mitte).dot(achse) for p in stueck]
        tief = FreeCAD.Vector(0, 0, radius)
        linie = Part.makeLine(
            mitte + achse * min(laengs) - tief, mitte + achse * max(laengs) - tief
        )
        try:
            if flaeche.distToShape(linie)[0] < 1e-3:
                unten = mitte.z - radius
        except Exception:  # noqa: BLE001
            pass
    if oben > mitte.z + 1e-4 or abs(unten - (mitte.z - radius)) > 1e-3:
        return None  # oben enger als unten (ein Hinterschnitt) – oder der Grund fehlt
    if not _symmetrisch(punkte, achse, mitte, radius):
        return None
    namen_gewaehlt = {n for n, _f in zylinder}
    for i, f in enumerate(form_teil.Faces, 1):
        if f"Face{i}" not in namen_gewaehlt and auf_ihr(f):
            return None  # ein Stück der Rinne ist nicht gewählt: Die Bahn führe auch dort
    if not _rinne_frei(form_teil, achse, mitte, radius):
        return None
    von = min((p - mitte).dot(achse) for p in punkte)
    hoehe = oben - (mitte.z - radius)
    breite = 2.0 * math.sqrt(max(radius**2 - (radius - hoehe) ** 2, 0.0))
    stirn = None
    for i, f in enumerate(form_teil.Faces, 1):
        if type(f.Surface).__name__ != "Plane":
            continue
        n = f.normalAt(0, 0)
        if (
            abs(abs(n.dot(achse)) - 1.0) < 1e-6
            and abs((f.CenterOfMass - mitte).dot(achse) - von) < 1e-3
        ):
            stirn = f"Face{i}"
            break
    return Rinne(
        radius=radius,
        achse=(achse.x, achse.y, 0.0),
        punkt=(mitte.x, mitte.y, mitte.z),
        unten=mitte.z - radius,
        oben=oben,
        breite=breite,
        flaechen=tuple(n for n, _f in zylinder),
        stirn=stirn,
    )


def rinnen_lagen(form_teil, namen):
    """Gehören die Freiformflächen unter `namen` alle zu Rinnen – hohle Zylinder mit waagrechter
    Achse, je Achse auf beiden Seiten gleich (_symmetrisch) –, auch wenn keine gerade durchläuft
    (rinne: ein geschlossenes Ende, zwei Rinnen nebeneinander, eine schräg im Grundriss)? Dann
    gehen die Zustellungen in Lagen (_in_lagen): Parallel zur Fläche passte der dickere Fräser
    nicht hinein und schnitt tief ins Volle (der Zweifler maß an einer Rinne R 10 mit einem
    geschlossenen Ende, Kugel R 4, Stufe 2: 7,5 mm). Eine Kehle am Fuß einer Wand hat nur eine
    Seite – dort gehen die Zustellungen parallel zur Fläche wie bisher."""
    import FreeCAD

    gruppen = []  # [(Achse, Punkt, Radius, [Punkte])]
    gesucht = [n for n in namen if str(n).startswith("Face")]
    try:  # viele Flächen auf einmal (formteile.flaechen), nicht getElement je Name
        geholt = dict(ft.flaechen(form_teil, [int(n[4:]) - 1 for n in gesucht]))
    except (Exception, ValueError):  # noqa: BLE001
        return False
    for name in gesucht:
        flaeche = geholt.get(int(name[4:]) - 1)
        if flaeche is None:
            return False
        if not ist_freiform(form_teil, name):
            continue
        zyl = _hohler_zylinder(flaeche)
        if zyl is None:
            return False
        achse, mitte, radius = zyl
        for g in gruppen:
            quer = mitte - g[1]
            quer = quer - g[0] * quer.dot(g[0])
            if (
                g[0].cross(achse).Length <= 1e-6
                and quer.Length <= 1e-4
                and abs(g[2] - radius) <= 1e-4
            ):
                g[3].extend(_punkte(flaeche))
                break
        else:
            gruppen.append((achse, mitte, radius, list(_punkte(flaeche))))
    if not gruppen:
        return False
    for achse, mitte, radius, punkte in gruppen:
        if max(p.z for p in punkte) > mitte.z + 1e-4:
            return False
        if not _symmetrisch(punkte, FreeCAD.Vector(achse), mitte, radius):
            return False
    return True


# mm – so viel kleiner als die Rinne darf die Kugel sein, die einmal durchfährt (sie lässt an den
# Seiten höchstens so viel stehen). Größer nie: Eine Kugel R 10,04 in einer U-Nut R 10 schnitt
# 0,04 mm in die Wände (der Zweifler, 2026-11-28) – RINNE_GROESSER ist nur Rechenrauschen.
RINNE_GLEICH = 0.05
RINNE_GROESSER = 1e-3


def gleicher_radius(r, rinne_radius):
    """Gilt eine Kugel mit dem Radius `r` als „mit dem Radius der Rinne“ (RINNE_GLEICH nach
    unten, RINNE_GROESSER nach oben)?"""
    return rinne_radius - RINNE_GLEICH <= r <= rinne_radius + RINNE_GROESSER


def passt_in_die_rinne(form, rinne_):
    """Macht der Fräser `form` (fraeserform.Form) die Rinne in einem Zug – eine Kugel mit ihrem
    Radius (gleicher_radius)?"""
    return (
        rinne_ is not None
        and bool(getattr(form, "nur_kugel", False))
        and gleicher_radius(float(form.radius), rinne_.radius)
    )


# mm – so viel nimmt die Kugel mit dem Radius der Rinne nach dem Vorfräsen je Durchgang höchstens
# (senkrecht): Unter der tiefsten Lage des Schaftfräsers blieben in der Rinne R 10 mit Ø 12 noch
# 2,6 mm stehen, die die Kugel mit Schlichtwerten in einem Zug nahm (der Zweifler, 2026-11-28).
RINNE_SPAN = 1.0


def durchfahren(rinne_, w, stufe=0.0, rest=0.0):
    """Die Bahn der Kugel mit dem Radius der Rinne `rinne_` (passt_in_die_rinne): einmal längs
    durch, die Spitze auf dem Grund (plus Aufmaß), von neben dem Rohteil bis neben das andere Ende
    – mit `stufe` > 0 davor je Stufe eine Lage tiefer auf derselben Linie; mit `rest` > 0 (mm über
    dem Grund, so weit hat ein Schaftfräser vorgefräst) statt der Stufen nur darunter, je
    Durchgang höchstens RINNE_SPAN. Die Hüllfläche fand
    für diese Kugel nichts (sie liegt in der Rinne an jeder Stelle an, die Netze mit und ohne die
    Rinne sind dort gleich hoch: an der Rinne R 10 mit Kugel R 10 fuhr das 3D-Schlichten nur vor
    dem Teil auf z 10 – 15 mm unter der Oberkante neben dem Rohteil). Manuel, 2026-11-28: „wenn
    ich ne runden fröser mit r10 habe .. muss auch das auf einmal durchfräsen angeboten werden“."""
    R = float(w.form.radius)
    ax, ay = rinne_.achse[0], rinne_.achse[1]
    px, py = rinne_.punkt[0], rinne_.punkt[1]
    if w.rohteil is not None:
        x0, x1, y0, y1 = w.rohteil
    else:
        x0, x1, y0, y1 = px, px, py, py
    ecken = [(x - px) * ax + (y - py) * ay for x in (x0, x1) for y in (y0, y1)]
    von = min(ecken) - R - UMS_ENDE_LUFT
    bis = max(ecken) + R + UMS_ENDE_LUFT
    unten = rinne_.unten + max(w.aufmass, 0.0)
    hoehen = []
    if rest > 0:
        # Vorgefräst bis `rest` über dem Grund (vorfraesen: die Stirn des Schaftfräsers passt
        # nicht tiefer): nur darunter, in gleichen Schritten von höchstens RINNE_SPAN.
        anzahl = int(math.ceil(rest / RINNE_SPAN - 1e-9))
        hoehen = [rinne_.unten + rest * k / anzahl for k in range(anzahl - 1, 0, -1)]
        hoehen = [z for z in hoehen if z > unten + LAGE_SCHNEIDET]
    elif stufe > 0:
        lage = w.oben - stufe
        while lage > unten + LAGE_SCHNEIDET and len(hoehen) < STUFEN_HOECHSTENS:
            hoehen.append(lage)
            lage -= stufe
    hoehen.append(unten)
    punkte = []
    vorwaerts = True
    laenge = 0.0
    for z in hoehen:
        a, b = (von, bis) if vorwaerts else (bis, von)
        xa, ya = px + a * ax, py + a * ay
        xb, yb = px + b * ax, py + b * ay
        if not punkte:
            punkte.append(bn.Punkt(True, xa, ya, w.sicher))
            punkte.append(bn.Punkt(True, xa, ya, min(w.sicher, w.oben + w.sicherheit)))
            punkte.append(bn.Punkt(False, xa, ya, z, True))
        else:
            # Neben dem Rohteil hinab auf die nächste Lage – dort ist nichts mehr.
            punkte.append(bn.Punkt(False, xa, ya, z, True))
        punkt = bn.Punkt(False, xb, yb, z)
        laenge += bn.weg(punkte[-1], punkt)
        punkte.append(punkt)
        vorwaerts = not vorwaerts
    punkte.append(bn.Punkt(True, punkte[-1].x, punkte[-1].y, w.sicher))
    zeit = bn.zeit(punkte, w.vorschub if w.vorschub > 0 else 1000.0, w.eintauchen or None)
    return Schlichtbahn(
        punkte,
        1,
        abs(ax) >= abs(ay),
        0.0,
        unten,
        laenge,
        zeit,
        stufen=len(hoehen) - 1,
    )


def vorfraesen_rest(rinne_, radius, aufmass):
    """mm über dem Grund der Rinne `rinne_`, bis wohin vorfraesen mit einem Fräser vom Radius
    `radius` und `aufmass` hinabkommt – tiefer passt seine ebene Stirn nicht in den Kreis. Den
    Rest nimmt die Kugel mit dem Radius der Rinne (durchfahren mit `rest`)."""
    R = rinne_.radius - max(aufmass, 0.0)
    if radius >= R:
        return rinne_.radius
    return rinne_.radius - math.sqrt(R * R - radius * radius)


def vorfraesen(rinne_, w, stufe):
    """Die Rinne `rinne_` mit dem Schaft- oder Torusfräser `w.form` vorgefräst – für „Mit dem
    Radius der Rinne durchfahren“: je `stufe` eine Lage tiefer, auf jeder Lage gerade Bahnen längs
    der Rinne, von der Mitte nach außen im Gleichlauf, so weit, wie der Fräser (als Zylinder mit
    ebener Stirn, `w.aufmass` vom Kreis der Rinne weg) dort hineinpasst, höchstens seinen Radius
    auseinander; an den Enden neben dem Rohteil hinüber (das U). Bis zur tiefsten Lage, in die er
    noch passt. Die Hüllfläche ging dafür nicht: Die Zeilen des Schaftfräsers lagen 10,8 mm
    auseinander, keine fand in der Rinne R 10 Platz für Ø 12 („nichts zu fräsen“). Manuel,
    2026-11-28: „also erst vorfräsen mit was anderem und dann druchfräsen“."""
    r = float(w.form.radius)
    R = rinne_.radius - max(w.aufmass, 0.0)
    if r >= R or stufe <= 0:
        raise ValueError(tr("s3.fehler.nichts"))
    ax, ay = rinne_.achse[0], rinne_.achse[1]
    qx, qy = -ay, ax  # quer zur Rinne, waagrecht
    px, py, zc = rinne_.punkt
    x0, x1, y0, y1 = w.rohteil if w.rohteil is not None else (px, px, py, py)
    ecken = [(x - px) * ax + (y - py) * ay for x in (x0, x1) for y in (y0, y1)]
    von = min(ecken) - r - UMS_ENDE_LUFT
    bis = max(ecken) + r + UMS_ENDE_LUFT
    tiefste = zc - math.sqrt(R * R - r * r)  # tiefer passt die Stirn nicht mehr hinein

    def halb(z):
        """So weit darf die Mitte des Fräsers auf der Höhe z von der Achse weg."""
        hoehe = min(zc - z, R)
        return math.sqrt(max(R * R - hoehe * hoehe, 0.0)) - r if z < zc else R - r

    lagen = []
    lage = w.oben - stufe
    while lage > tiefste + LAGE_SCHNEIDET and len(lagen) < STUFEN_HOECHSTENS:
        lagen.append(lage)
        lage -= stufe
    lagen.append(tiefste)
    punkte, laenge, zeilen = [], 0.0, 0

    def hin(q, u, z, eintauchen=False):
        nonlocal laenge
        punkt = bn.Punkt(False, px + u * ax + q * qx, py + u * ay + q * qy, z, eintauchen)
        if punkte and not eintauchen:
            laenge += bn.weg(punkte[-1], punkt)
        punkte.append(punkt)

    ende = von  # wo die Bahn gerade steht (längs)
    for z in lagen:
        weit = halb(z)
        if weit < -1e-9:
            continue
        weit = max(weit, 0.0)
        anzahl = int(math.ceil(weit / r - 1e-9)) if weit > 1e-9 else 0
        versatz = [weit * k / anzahl for k in range(1, anzahl + 1)] if anzahl else []
        # Gleichlauf: Das Material steht außen (wie _von_innen) – auf der Seite −q (quer zur
        # Rinne) vorwärts, auf +q rückwärts. Die Mitte beginnt, wo die Bahn steht; danach je
        # Versatz die Seite, die an diesem Ende beginnt – so geht es an den Enden im U hinüber.
        folge = [0.0]
        for v in versatz:
            folge += [v, -v] if (ende == von) else [-v, v]
        for q in folge:
            if q < 0:
                a = von
            elif q > 0:
                a = bis
            else:
                a = ende
            b = bis if a == von else von
            if not punkte:
                xa, ya = px + a * ax + q * qx, py + a * ay + q * qy
                punkte.append(bn.Punkt(True, xa, ya, w.sicher))
                punkte.append(bn.Punkt(True, xa, ya, min(w.sicher, w.oben + w.sicherheit)))
                hin(q, a, z, True)
            elif a != ende:
                # Nicht am selben Ende: über allem zum anderen (kommt nur vor, wenn eine Seite
                # mehr Versatz hat als die andere – hier nie).
                punkte.append(bn.Punkt(True, punkte[-1].x, punkte[-1].y, w.sicher))
                xa, ya = px + a * ax + q * qx, py + a * ay + q * qy
                punkte.append(bn.Punkt(True, xa, ya, w.sicher))
                punkte.append(bn.Punkt(True, xa, ya, min(w.sicher, w.oben + w.sicherheit)))
                hin(q, a, z, True)
            else:
                letzter = punkte[-1]
                if abs(letzter.z - z) > 1e-9:  # neben dem Rohteil hinab auf die nächste Lage
                    q_jetzt = (letzter.x - px) * qx + (letzter.y - py) * qy
                    hin(q_jetzt, a, z, True)
                hin(q, a, z)  # neben dem Rohteil quer hinüber
            hin(q, b, z)
            ende = b
            zeilen += 1
    punkte.append(bn.Punkt(True, punkte[-1].x, punkte[-1].y, w.sicher))
    zeit = bn.zeit(punkte, w.vorschub if w.vorschub > 0 else 1000.0, w.eintauchen or None)
    return Schlichtbahn(
        punkte, zeilen, abs(ax) >= abs(ay), r, tiefste, laenge, zeit, stufen=len(lagen) - 1
    )


def in_stufen(planen_mit, werte, fertig, stufe, lagen=False, zwischenlage=True):
    """Die Bahn `fertig` (Schlichtbahn mit `werte`) mit Zustellungen davor: dieselben Bahnen mit
    je `stufe` mm mehr Aufmaß, von oben nach unten – parallel zur Fläche, so viele, wie zwischen
    der Oberkante des Rohteils (`werte.oben`) und der tiefsten Stelle der Bahn Platz haben. Was
    davon über dem Rohteil läge, fällt weg (_ohne_luft). `planen_mit(werte)` rechnet eine Bahn.
    Manuel, 2026-11-28, an der Leiste mit 6° Schräge (am tiefen Ende 10 mm Material): „es gibt
    keinerlei grund die werkzeugbahn so aufzubauen [3D-Schruppen in Höhenlagen] einfach entlang
    der schräge fahren“ – gerade Bahnen, X und Z zugleich, in Zustellungen statt Lagen. Ohne `zwischenlage` fällt die
    Lage STUFEN_AUFMASS über dem fertigen Maß weg (das Schruppen: Die Zustellungen enden auf
    dem Aufmaß der Bahn selbst)."""
    w = werte
    if stufe <= 0:
        return fertig
    if lagen:
        return _in_lagen(planen_mit, w, fertig, stufe, zwischenlage)
    anzahl = int(math.ceil((w.oben - fertig.z_min) / stufe - 1e-6)) - 1
    anzahl = min(max(anzahl, 0), STUFEN_HOECHSTENS)
    hoch = w.oben + w.sicherheit
    punkte, gefahren = [], 0
    # Die Zustellungen grob (Zeilenabstand für STUFEN_GRAT), zuletzt eine mit STUFEN_AUFMASS über
    # dem fertigen Maß: Die feine Bahn nimmt dann überall gleich wenig.
    mehr = [k * stufe for k in range(anzahl, 0, -1)]
    if zwischenlage and stufe > STUFEN_AUFMASS + 1e-6:
        mehr.append(STUFEN_AUFMASS)
    grob = max(w.grathoehe, STUFEN_GRAT)
    for zugabe in mehr:
        try:
            # Ohne Unterkante: Sie gilt nur der fertigen Bahn – je Stufe kostete sie das ganze
            # Raster (an der Leiste mit Stufe 3: 70 von 81 s).
            vor = planen_mit(
                replace(
                    w,
                    aufmass=w.aufmass + zugabe,
                    grathoehe=grob,
                    bodenrunde=False,
                    unterkante=False,
                )
            )
        except ValueError:
            continue
        teil = _ohne_luft(vor.punkte, w.oben, hoch)
        if not any(not p.eilgang and p.z < w.oben - 1e-6 for p in teil):
            continue  # ganz über dem Rohteil
        punkte.extend(teil)
        gefahren += 1
    if not gefahren:
        return fertig
    punkte.extend(_ohne_luft(fertig.punkte, w.oben, hoch))
    laenge = bn.laenge(punkte)
    zeit = bn.zeit(punkte, w.vorschub if w.vorschub > 0 else 1000.0, w.eintauchen or None)
    return replace(fertig, punkte=punkte, laenge=laenge, zeit=zeit, stufen=gefahren)


def _in_lagen(planen_mit, w, fertig, stufe, zwischenlage=True):
    """in_stufen in einer Rinne (`lagen`): Die Zustellungen parallel zur Fläche gehen dort nicht –
    der dickere Fräser passt nicht hinein und fährt oben über die Kanten, bis er auf einmal
    hineinpasst (Rinne R 10, Kugel R 4, Stufe 2: die erste Zustellung, die schnitt, nahm 5 mm,
    die Durchsicht maß 9,3 mm tief). Darum je Zustellung dieselbe Bahn STUFEN_AUFMASS über dem
    fertigen Maß, aber nie tiefer als ihre Lage – je `stufe` tiefer, von der Oberkante des
    Rohteils bis zum Grund (Schlichtwerte.lage) –, und nur, wo sie unter die Lage davor kommt:
    gerade Zeilen längs der Rinne, von innen nach außen (_von_innen), nirgends tiefer als
    `stufe` ins Volle. Manuel, 2026-11-28: „von oben fräsen in stufen vll mit versatz“. Ohne `zwischenlage` (das Schruppen) liegen die
    Zustellungen auf dem Aufmaß der Bahn selbst, und die letzte ohne Lage ist schon die fertige –
    kein Durchgang danach."""
    hoch = w.oben + w.sicherheit
    grob = max(w.grathoehe, STUFEN_GRAT)
    zugabe = STUFEN_AUFMASS if zwischenlage else 0.0
    vor_w = replace(
        w,
        aufmass=w.aufmass + zugabe,
        grathoehe=grob,
        bodenrunde=False,
        unterkante=False,
    )
    unten = fertig.z_min + zugabe
    lagen = []
    lage = w.oben - stufe
    while lage > unten + LAGE_SCHNEIDET and len(lagen) < STUFEN_HOECHSTENS:
        lagen.append(lage)
        lage -= stufe
    lagen.append(-math.inf)  # zuletzt ohne Lage: überall STUFEN_AUFMASS über dem fertigen Maß
    davor = [w.oben] + lagen[:-1]
    punkte, gefahren = [], 0
    ende = None  # wo die Zustellung davor endete (Schlichtbahn.ende_vorwaerts)
    for lage, ueber in zip(lagen, davor, strict=True):
        anfang = None if ende is None else not ende
        try:
            vor = planen_mit(replace(vor_w, lage=lage, lage_davor=ueber, anfang_vorwaerts=anfang))
        except ImVollen:
            if w.vom_rand:
                # Das Schruppen ins Volle: Fiele diese Lage still weg, führe die nächste doppelt
                # so tief – und in der Annahme, hier sei schon frei. Dann lieber gar nicht.
                raise
            continue
        except ValueError:
            continue
        teil = _ohne_luft(vor.punkte, w.oben, hoch)
        if not any(not p.eilgang and p.z < w.oben - 1e-6 for p in teil):
            continue
        _lage_daneben(punkte, teil, w)
        punkte.extend(teil)
        gefahren += 1
        ende = vor.ende_vorwaerts
    if not gefahren:
        return fertig
    if zwischenlage:
        teil = _ohne_luft(fertig.punkte, w.oben, hoch)
        _lage_daneben(punkte, teil, w)  # auch zum fertigen Durchgang unten hinüber
        punkte.extend(teil)
    else:
        gefahren -= 1  # die letzte Zustellung ist die fertige Bahn
    laenge = bn.laenge(punkte)
    zeit = bn.zeit(punkte, w.vorschub if w.vorschub > 0 else 1000.0, w.eintauchen or None)
    return replace(fertig, punkte=punkte, laenge=laenge, zeit=zeit, stufen=gefahren)


def _neben_rohteil(w, a, b, abstand):
    """Bleibt der Weg a → b (je (x, y)) überall mindestens `abstand` neben dem Rohteil-Kasten
    `w.rohteil`? Abgetastet je halben Millimeter."""
    x0, x1, y0, y1 = w.rohteil
    n = max(1, int(math.ceil(math.dist(a, b) / 0.5)))
    for k in range(n + 1):
        x = a[0] + (b[0] - a[0]) * k / n
        y = a[1] + (b[1] - a[1]) * k / n
        dx = max(x0 - x, 0.0, x - x1)
        dy = max(y0 - y, 0.0, y - y1)
        if math.hypot(dx, dy) < abstand:
            return False
    return True


def _lage_daneben(punkte, teil, w):
    """Endet die Zustellung davor (`punkte`) neben dem Rohteil und beginnt die nächste (`teil`)
    dort ebenso: unten hinüber und hinab statt im Eilgang hinauf, hinüber, hinab – neben dem
    Rohteil steht nichts. Seit die Zeilen bis neben das Rohteil hinaus laufen (_hinaus), endeten
    die Zustellungen an der Kehlnut dort und hoben je 2 mm ab (Durchsicht 2026-11-28: 6×
    „unnötig abgehoben“). `teil` wird geändert."""
    if w.rohteil is None or not punkte or not teil:
        return
    k = len(punkte) - 1
    while k > 0 and punkte[k].eilgang:
        k -= 1
    f = next((i for i, p in enumerate(teil) if not p.eilgang), None)
    if f is None or punkte[k].eilgang or teil[f].bogen is not None:
        return
    if any(not p.eilgang for p in punkte[k + 1 :]) or any(not p.eilgang for p in teil[:f]):
        return
    # Das Hinab am Anfang geht oft in zwei Sätzen (bis zur Oberkante des Rohteils, _ohne_luft,
    # dann weiter): bis zu seinem Ende.
    while (
        f + 1 < len(teil)
        and not teil[f + 1].eilgang
        and teil[f + 1].bogen is None
        and math.hypot(teil[f + 1].x - teil[f].x, teil[f + 1].y - teil[f].y) < 1e-9
        and teil[f + 1].z < teil[f].z
    ):
        f += 1
    a, q = punkte[k], teil[f]
    if math.hypot(q.x - a.x, q.y - a.y) > 4 * w.form.radius + 1e-9:
        return  # weit weg: das bleibt dem Eilgang
    # Die Zeilen enden genau R + UMS_ENDE_LUFT daneben (_frei_ab): ein Hauch Spiel fürs Runden.
    abstand = w.form.radius + UMS_ENDE_LUFT - 0.05
    if not _neben_rohteil(w, (a.x, a.y), (q.x, q.y), abstand):
        return
    hoehe = max(a.z, q.z)
    weg = []
    if hoehe > a.z + 1e-9:
        weg.append(bn.Punkt(False, a.x, a.y, hoehe))
    weg.append(bn.Punkt(False, q.x, q.y, hoehe))
    if q.z < hoehe - 1e-9:
        weg.append(bn.Punkt(False, q.x, q.y, q.z))
    del punkte[k + 1 :]
    teil[: f + 1] = weg


def _ohne_luft(punkte, oben, hoch):
    """Die Bahn ohne die Stücke im Vorschub, auf denen die Spitze nicht unter `oben` (Oberkante
    des Rohteils) kommt: dort im Eilgang auf `hoch` hinüber und im Eintauchvorschub hinab bis
    `oben`, wo die Bahn ins Rohteil kommt. Bögen bleiben, wie sie sind."""
    grenze = oben - 1e-6

    def sprung(neu, ziel):
        letzter = neu[-1]
        if math.dist((letzter.x, letzter.y, letzter.z), (ziel.x, ziel.y, ziel.z)) < 1e-6:
            return
        z = max(hoch, letzter.z, ziel.z)
        if abs(letzter.z - z) > 1e-9:
            neu.append(bn.Punkt(True, letzter.x, letzter.y, z))
        neu.append(bn.Punkt(True, ziel.x, ziel.y, z))
        if ziel.z < z - 1e-9:
            neu.append(bn.Punkt(False, ziel.x, ziel.y, ziel.z, True))

    neu = [punkte[0]]
    vor = punkte[0]
    in_luft = False
    luft_hoch = hoch  # das Höchste, was in der Luft ausgelassen ist (ein Eilgang auf sicher)
    for p in punkte[1:]:
        gerade = not p.eilgang and p.bogen is None
        # Ist die Bahn schon in der Luft, gehört auch ein Eilgang über der Oberkante dazu (ein
        # Abheben auf sicher, wo das U um das Ende nicht ging): Der Sprung geht dann geradewegs
        # dorthin, wo die Bahn wieder ins Rohteil kommt. An der Leiste (Stufe 3) fuhr er sonst
        # im Eilgang die ausgelassene Bahn ab – 47 mm hin, 17 mm quer, 47 mm zurück – statt 17
        # mm quer (Durchsicht 2026-11-28: das eine unnötige Abheben).
        if (gerade or (in_luft and p.eilgang)) and vor.z >= grenze and p.z >= grenze:
            in_luft = True
            luft_hoch = max(luft_hoch, p.z)
            vor = p
            continue
        if in_luft:
            sprung(neu, vor)
            in_luft, luft_hoch = False, hoch
        if gerade and (vor.z >= grenze) != (p.z >= grenze) and abs(p.z - vor.z) > 1e-9:
            t = (oben - vor.z) / (p.z - vor.z)
            q = replace(p, x=vor.x + t * (p.x - vor.x), y=vor.y + t * (p.y - vor.y), z=oben)
            if vor.z >= grenze:  # von oben herein: bis q Luft
                sprung(neu, q)
                neu.append(p)
            else:  # hinaus: ab q Luft
                neu.append(q)
                in_luft = True
        else:
            neu.append(p)
        vor = p
    if in_luft and neu[-1].z < luft_hoch:
        neu.append(bn.Punkt(True, neu[-1].x, neu[-1].y, luft_hoch))
    return neu


def _ohne_einschnitt(bahn, genau, w):
    """The path with no point and no straight move deeper than EINSCHNITT in the part (plus stock
    allowance) – for every pattern, after its points have been thinned out. The patterns take the
    height at their points only (some from the raster, bilinear); between two correct points next
    to a steep wall, one below and one on top, the straight line runs through the wall over its
    whole height: at the ghost (STL) up to 0.23 mm deep (2026-12-26).

    How deep: the exact envelope of the cutter made thinner by EINSCHNITT (Form.geschrumpft) – where
    it lies above the path, the cutter is deeper than that in the part, square to the surface. Such
    points move up onto the envelope; such moves get points on the envelope, the worst place first
    (as in turning finishing, vierachs_bahn): up a wall this goes straight up first, then across,
    down a wall the other way round. A path that is fine everywhere stays exactly as it is."""
    if genau is None or bahn is None or len(bahn.punkte) < 2:
        return bahn
    aufmass = max(w.aufmass, 0.0)
    mass = aufmass - EINSCHNITT
    form = w.form.mit_aufmass(mass) if mass > 0 else w.form.geschrumpft(-mass)
    if form is None:  # an outline that cannot be made thinner exactly: measured straight up
        form, mass = w.form.mit_aufmass(aufmass), aufmass
        spiel = EINSCHNITT
    else:
        spiel = 0.0
    grenze = genau.mit_form(form, mass - spiel)

    def mindestens_bei(x, y):
        """The lowest tip height over (x, y). Where the cutter does not even reach the stock there
        is no limit: only the allowance is there, and nothing to leave it on. The U around the
        end of the rows (_ums_ende) stays level – else freiwege would drive it at cutting feed."""
        z = grenze.ganz(x, y)
        return np.where(_ganz_neben_rohteil(w, x, y), -math.inf, z)

    punkte = list(bahn.punkte)
    p = np.array([(q.x, q.y, q.z) for q in punkte])
    im_schnitt = np.array([not q.eilgang and q.bogen is None for q in punkte])
    im_schnitt[0] = False
    # Points first: every point a feed move starts or ends at.
    beruehrt = im_schnitt.copy()
    beruehrt[:-1] |= im_schnitt[1:]
    k = np.flatnonzero(beruehrt)
    zu_tief = k[mindestens_bei(p[k, 0], p[k, 1]) > p[k, 2] + GLEICH]
    if len(zu_tief):
        neu = genau.ganz(p[zu_tief, 0], p[zu_tief, 1])
        for i, z in zip(zu_tief.tolist(), neu.tolist(), strict=True):
            hub = max(z - p[i, 2], 0.0)
            p[i, 2] += hub
            # The rapid straight down to just above it keeps its distance.
            if punkte[i - 1].eilgang and math.hypot(*(p[i, :2] - p[i - 1, :2])) < GLEICH:
                p[i - 1, 2] = max(p[i - 1, 2], min(p[i - 1, 2] + hub, w.sicher))

    def stellen(nummern, laengs, quer):
        """Blocks of (moves, move of each place, share t, place) – probes on the moves `nummern`,
        both ends included, at most about ANLAUF_BLOCK places at once (memory)."""
        d = p[nummern] - p[nummern - 1]
        anzahl = np.linalg.norm(d, axis=1) / laengs
        if quer > 0:
            anzahl = np.maximum(anzahl, np.hypot(d[:, 0], d[:, 1]) / quer)
        alle_n = np.clip(np.ceil(anzahl - 1e-9), 1, ANLAUF_STELLEN).astype(int) + 1
        block = np.cumsum(alle_n) // ANLAUF_BLOCK
        for nummer in np.unique(block):
            uhren.atmen()
            hier = block == nummer
            wo, n = nummern[hier], alle_n[hier]
            wer = np.repeat(np.arange(len(wo)), n)
            t = (np.arange(len(wer)) - np.repeat(np.cumsum(n) - n, n)) / (n - 1)[wer]
            yield wo, wer, t, p[wo - 1][wer] + t[:, None] * d[hier][wer]

    # Straight moves: straight up or down needs no look, its lower end is a point.
    quer = np.hypot(np.diff(p[:, 0], prepend=p[0, 0]), np.diff(p[:, 1], prepend=p[0, 1]))
    schlecht = [
        wo[np.unique(wer[mindestens_bei(q[:, 0], q[:, 1]) > q[:, 2] + GLEICH])]
        for wo, wer, _t, q in stellen(
            np.flatnonzero(im_schnitt & (quer > GLEICH)), ANLAUF_LAENGS, 0.0
        )
    ]
    dazu = {}
    if schlecht:
        for wo, wer, t, q in stellen(np.concatenate(schlecht), ANLAUF_LAENGS, ANLAUF_QUER):
            mindestens, genau_z = mindestens_bei(q[:, 0], q[:, 1]), genau.ganz(q[:, 0], q[:, 1])
            ende = np.cumsum(np.bincount(wer))
            for i, von, bis in zip(wo, ende - np.diff(ende, prepend=0), ende, strict=True):
                innen = _ueber(t[von:bis], mindestens[von:bis], genau_z[von:bis], q[von:bis, 2])
                if innen:
                    k = von + np.array(innen)
                    dazu[int(i)] = np.column_stack([q[k, :2], genau_z[k]]).tolist()
    if not dazu and not len(zu_tief):
        return bahn
    ergebnis = []
    for i, punkt in enumerate(punkte):
        for x, y, z in dazu.get(i, ()):
            ergebnis.append(replace(punkt, x=x, y=y, z=z, notiz=None))
        ergebnis.append(replace(punkt, z=float(p[i, 2])) if p[i, 2] != punkt.z else punkt)
    return _mit_punkten(bahn, ergebnis, w)


def _ohne_entbehrliches(bahn, raster, netz, genau, w):
    """The equidistant path without the stretches whose surface other rings bring to the same size
    anyway (Schlichtwerte.entbehrlich; kern.entbehrlich says which). At nearly vertical walls the
    rings lie hundredths of a millimetre side by side – they are contours of a field on a raster –
    and every one climbs the wall and comes down again.

    Only for a ball cutter, and only with a kernel that knows the calculation: in Python it would
    take minutes. Anything else: the path as it is."""
    from . import fahrzeit as fz
    from . import kern

    if (
        not (w.entbehrlich and bahn.aequidistant and raster is not None)
        or not w.form.nur_kugel
        or any(q.bogen is not None for q in bahn.punkte)
        or not kern.kennt_entbehrlich()
    ):
        return bahn
    # The ball with its stock allowance: the same centre, a larger radius, a lower tip.
    a = max(w.aufmass, 0.0)
    punkte = bahn.punkte
    p = np.array([(q.x, q.y, q.z - a) for q in punkte])
    arten = np.array([0 if q.eilgang else 2 if q.eintauchen else 1 for q in punkte])
    vorschub = w.vorschub if w.vorschub > 0 else 1000.0
    huelle = np.where(np.isfinite(raster.z), raster.z - a, _TIEF)
    x, y = raster.xs, raster.ys
    stuecke = kern.entbehrlich(
        p,
        arten,
        netz,
        (float(x[0]), float(y[0]), float(x[1] - x[0]), float(y[1] - y[0]), huelle),
        (
            w.form.radius + a,
            vorschub / 60.0,
            (w.eintauchen or vorschub) / 60.0,
            fz.EILGANG / 60.0,
            fz.BESCHLEUNIGUNG,
            ENTBEHRLICH_MINDEST,
            ENTBEHRLICH_WEIT,
            LUFT,
            ENTBEHRLICH_GLEICH,
            ENTBEHRLICH_MEHR,
            ENTBEHRLICH_PROBEN,
        ),
    )
    if stuecke is None or not len(stuecke):
        return bahn

    def stelle(i, t):
        """The place at the share t of the move to point i."""
        if t >= 1.0:
            return punkte[i]
        von, nach = punkte[i - 1], punkte[i]
        x, y, z = (u + t * (v - u) for u, v in zip(_xyz(von), _xyz(nach), strict=True))
        return replace(nach, x=x, y=y, z=z, notiz=None)

    neu, i = [], 0
    for von, von_t, bis, bis_t, hoch, _s in stuecke.tolist():
        von, bis, hoch = int(von), int(bis), hoch + a
        neu += punkte[i:von]
        ab, an = stelle(von, von_t), stelle(bis, bis_t)
        # As _verbinden: just above the envelope across, high up as a rapid.
        neu.append(ab)
        neu.append(bn.Punkt(hoch - ab.z > HEBEN_EILGANG, ab.x, ab.y, hoch))
        neu.append(bn.Punkt(False, an.x, an.y, hoch))
        if hoch - an.z > 2 * HEBEN_EILGANG:
            neu.append(bn.Punkt(True, an.x, an.y, an.z + HEBEN_EILGANG))
        neu.append(bn.Punkt(False, an.x, an.y, an.z))
        i = bis + 1 if bis_t >= 1.0 else bis
    neu += punkte[i:]
    kurz = _ohne_einschnitt(_mit_punkten(bahn, neu, w), genau, w)
    return replace(kurz, entbehrlich=bahn.zeit - kurz.zeit) if kurz.zeit < bahn.zeit else bahn


def _xyz(punkt):
    return punkt.x, punkt.y, punkt.z


def _mit_punkten(bahn, punkte, w):
    """The path `bahn` with other points: length and time go with them."""
    laenge = sum(bn.weg(a, b) for a, b in zip(punkte, punkte[1:], strict=False) if not b.eilgang)
    zeit = bn.zeit(punkte, w.vorschub if w.vorschub > 0 else 1000.0, w.eintauchen or None)
    return replace(bahn, punkte=punkte, laenge=laenge, zeit=zeit)


def _ganz_neben_rohteil(w, x, y):
    """Per place (x, y): is the whole cutter beside the stock (Schlichtwerte.rohteil, turned:
    rohteil_ecken)? Nowhere, if the stock is not known."""
    if w.rohteil is None and w.rohteil_ecken is None:
        return np.zeros(np.shape(x), dtype=bool)
    ecken = w.rohteil_ecken
    if ecken is None:
        x0, x1, y0, y1 = w.rohteil
        ecken = ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
    abstand = np.full(np.shape(x), math.inf)
    links, rechts = np.ones(np.shape(x), dtype=bool), np.ones(np.shape(x), dtype=bool)
    for (ax, ay), (bx, by) in zip(ecken, (*ecken[1:], ecken[0]), strict=True):
        dx, dy = bx - ax, by - ay
        laenge = max(dx * dx + dy * dy, GLEICH)
        t = np.clip(((x - ax) * dx + (y - ay) * dy) / laenge, 0.0, 1.0)
        abstand = np.minimum(abstand, np.hypot(x - ax - t * dx, y - ay - t * dy))
        seite = dx * (y - ay) - dy * (x - ax)
        links &= seite >= 0.0
        rechts &= seite <= 0.0
    return ~(links | rechts) & (abstand > w.form.radius)


def _ueber(t, mindestens, genau, gerade):
    """The places (indices, in order) where a straight move needs a point on the envelope `genau`
    so that it stays above `mindestens` everywhere: the worst place first, then both halves again.
    `t`: share of the move per place, `gerade`: the height of the straight line (its ends count)."""
    letzte = len(t) - 1
    hoehe = {0: float(gerade[0]), letzte: float(gerade[letzte])}
    stapel = [(0, letzte)]
    while stapel:
        a, b = stapel.pop()
        if b - a < 2:
            continue
        anteil = (t[a + 1 : b] - t[a]) / (t[b] - t[a])
        fehlt = mindestens[a + 1 : b] - (hoehe[a] + anteil * (hoehe[b] - hoehe[a]))
        k = int(np.argmax(fehlt))
        if fehlt[k] > GLEICH:
            m = a + 1 + k
            hoehe[m] = float(genau[m])
            stapel += [(a, m), (m, b)]
    return sorted(set(hoehe) - {0, letzte})


def _nie_unter_dem_boden(bahn, w):
    """Die Bahn, kein Punkt unter dem Teilboden – die letzte Sicherung hinter _ueber_dem_boden:
    Was eine Richtung zwischen den Rasterstellen genau nachrechnet oder verbindet, kann um
    Hundertstel darunter liegen; höher als die Hüllfläche schneidet die Kugel nirgends ein."""
    if not math.isfinite(w.boden) or not any(p.z < w.boden for p in bahn.punkte):
        return bahn
    punkte = [replace(p, z=w.boden) if p.z < w.boden else p for p in bahn.punkte]
    laenge = sum(bn.weg(a, b) for a, b in zip(punkte, punkte[1:], strict=False) if not b.eilgang)
    zeit = bn.zeit(punkte, w.vorschub if w.vorschub > 0 else 1000.0, w.eintauchen or None)
    return replace(bahn, punkte=punkte, z_min=max(bahn.z_min, w.boden), laenge=laenge, zeit=zeit)


def _raster(netz_alle, netz_rest, geformt, box, w, gewaehlt_netz=None):
    """Die Hüllfläche im Raster über `box` ± R, mit und ohne die gewählten Flächen – beim
    Restschlichten ± dem größeren Radius (der Fräser davor braucht seine Lagen am Rand). Mit
    `gewaehlt_netz` (aus _netze) gilt als gewählt nur, wo der Fräser die Flächen innen berührt
    (_beruehrt), eine Zelle weiter."""
    davor = getattr(w, "davor", None)  # auch der Bleistift rechnet hier, ohne Fräser davor
    R = max(w.form.radius, davor.radius if davor is not None else 0.0)
    x0, x1 = box[0] - R, box[1] + R
    y0, y1 = box[2] - R, box[3] + R
    nx = max(3, int(math.ceil((x1 - x0) / w.raster - 1e-9)) + 1)
    ny = max(3, int(math.ceil((y1 - y0) / w.raster - 1e-9)) + 1)
    xs, ys = np.linspace(x0, x1, nx), np.linspace(y0, y1, ny)
    sx, sy = float(xs[1] - xs[0]), float(ys[1] - ys[0])
    roh = hf.je_zeile(netz_alle, geformt, ys, x0, sx, nx, True)
    alle, darunter = _ueber_dem_boden(roh, w)
    rest = hf.je_zeile(netz_rest, geformt, ys, x0, sx, nx, True)
    ideal = np.isfinite(roh) & (roh > rest + MASKE)
    gewaehlt = ideal & ~darunter  # wo darunter nichts ist, ist alle = roh
    innen = None
    if gewaehlt_netz is not None:
        innen = _erweitert(_beruehrt(gewaehlt_netz, geformt, xs, ys), 1.01 * max(sx, sy), sx, sy)
        gewaehlt &= innen
        ideal &= innen
    # Die Neigung aus der Hüllfläche, wie sie ohne den Teilboden wäre: Auf den Boden gehoben ist
    # sie dort eben – der Rand gälte als „flach“ und bekäme Zeilen statt Höhenlinien.
    endlich = np.where(np.isfinite(roh), roh, np.nan)
    gx, gy = np.gradient(endlich, sx, sy)
    neigung = np.arctan(np.hypot(gx, gy))
    genau = _Genau(netz_alle, netz_rest, geformt, max(w.aufmass, 0.0))
    raster = _Raster(xs, ys, alle + max(w.aufmass, 0.0), gewaehlt, neigung, innen, genau)
    raster.roh, raster.ideal, raster.unter = roh, ideal, darunter
    return raster


def _verschoben(d, n):
    """(Ziel, Quelle) als slices: Ziel[k] = Quelle[k + d] in einer Achse der Länge n."""
    return slice(max(0, -d), n - max(0, d)), slice(max(0, d), n - max(0, -d))


def _schnitt(t, form, sx, sy):
    """(nx, ny) mm: die Fläche, die der Fräser `form` stehen lässt, wenn seine Spitze überall auf
    der Hüllfläche `t` fährt (−inf: trifft nichts) – je Stelle die tiefste Unterseite der Stirn
    über alle Lagen der Spitze im Umkreis R (gleitendes Minimum mit dem Profil)."""
    R = float(form.radius)
    tief = np.where(np.isfinite(t), t, _TIEF)
    nx, ny = tief.shape
    flaeche = tief.copy()
    ni, nj = int(R / sx + 1e-9), int(R / sy + 1e-9)
    for di in range(-ni, ni + 1):
        ziel_i, quelle_i = _verschoben(di, nx)
        for dj in range(-nj, nj + 1):
            rho = math.hypot(di * sx, dj * sy)
            if (di == 0 and dj == 0) or rho > R + 1e-9:
                continue
            h = float(form.hoehe(min(rho, R)))
            ziel_j, quelle_j = _verschoben(dj, ny)
            ziel = flaeche[ziel_i, ziel_j]
            np.minimum(ziel, tief[quelle_i, quelle_j] + h, out=ziel)
    return flaeche


def _erweitert(maske, weite, sx, sy):
    """`maske` um `weite` (mm) erweitert – rund, im Raster."""
    ergebnis = maske.copy()
    nx, ny = maske.shape
    ni, nj = int(weite / sx + 1e-9), int(weite / sy + 1e-9)
    for di in range(-ni, ni + 1):
        ziel_i, quelle_i = _verschoben(di, nx)
        for dj in range(-nj, nj + 1):
            if math.hypot(di * sx, dj * sy) > weite + 1e-9:
                continue
            ziel_j, quelle_j = _verschoben(dj, ny)
            ziel = ergebnis[ziel_i, ziel_j]
            np.logical_or(ziel, maske[quelle_i, quelle_j], out=ziel)
    return ergebnis


def _ohne_unter_boden(t, boden):
    """(Hüllfläche, Maske): `t` (Spitze ohne Aufmaß), wo die Spitze unter den Teilboden käme, auf
    _FREI – dort fährt sie nicht (_ueber_dem_boden), für den Schnitt nimmt sie dort nichts."""
    if not math.isfinite(boden):
        return t, np.zeros(t.shape, dtype=bool)
    with np.errstate(invalid="ignore"):
        unter = np.isfinite(t) & (t < boden - BODEN_GLEICH)
    return np.where(unter, _FREI, t), unter


def _rest(raster, netz_alle, w, abstand):
    """(Maske, Rest, Davor) im Raster: wo der Fräser davor (`w.davor`) mehr als `w.rest` stehen
    ließ, als dieser wegnimmt – die Maske um R + Zeilenabstand erweitert; der Rest in mm; Davor:
    (die Fläche, die der Fräser davor stehen ließ, wo der Teilboden ihm Lagen nahm) für
    _unterkante."""
    xs, ys = raster.xs, raster.ys
    sx, sy = float(xs[1] - xs[0]), float(ys[1] - ys[0])
    x0, nx = float(xs[0]), len(xs)
    # Beide fahren nie unter den Teilboden (B-033): Der davor ließ an der Unterkante Rest stehen –
    # ohne den Boden gerechnet sah es so aus, als wäre er bis hinunter gekommen, und das
    # Restschlichten fuhr dort nicht (an der Kuppel R 40 mit Kugel Ø 6 bis 1,4 mm hoch).
    t_davor, unter_davor = _ohne_unter_boden(
        hf.je_zeile(netz_alle, w.davor, ys, x0, sx, nx, True), w.boden
    )
    t_klein = _ohne_unter_boden(hf.je_zeile(netz_alle, w.form, ys, x0, sx, nx, True), w.boden)[0]
    flaeche_davor = _schnitt(t_davor, w.davor, sx, sy)
    flaeche = _schnitt(t_klein, w.form, sx, sy)
    # Wohin auch dieser nicht kommt, ohne unter den Boden zu fahren, ist kein Rest für ihn.
    gueltig = (flaeche_davor > _TIEF / 2) & (flaeche > _TIEF / 2) & (flaeche < _FREI / 2)
    # Nur über dem Teil: Neben seinem Rand liegt die Hülle des größeren Fräsers, der um die Kante
    # rollt, höher – in der Luft, kein Rest (an einer Kuppel ohne Platte 0,08 mm).
    gueltig &= hf.hoehen(netz_alle, xs, ys, innen=True) > hf.KEIN_TREFFER / 2
    # Am Rand des Rasters fehlen dem Fräser davor die Lagen draußen: dort kein Rest.
    ki = int(math.ceil(float(w.davor.radius) / sx - 1e-9))
    kj = int(math.ceil(float(w.davor.radius) / sy - 1e-9))
    gueltig[:ki, :] = gueltig[-ki:, :] = False
    gueltig[:, :kj] = gueltig[:, -kj:] = False
    rest = np.where(gueltig, flaeche_davor - flaeche, 0.0)
    # Zwischen zwei Rasterpunkten bleibt unter der kleinen Stirn ein Grat (Raster² ÷ 8 r): Was
    # darunter liegt, ist Rechnung, kein Rest – doppelt genommen (im groben Raster der Vorschau
    # sonst 0,02 mm „Rest“ an einer Kuppel ohne Kehle).
    schwelle = max(w.rest, max(sx, sy) ** 2 / (4.0 * max(float(w.form.radius), GLEICH)))
    davor = (flaeche_davor, unter_davor)
    return _erweitert(rest > schwelle, w.form.radius + abstand, sx, sy), rest, davor


def _unterkante(raster, netz_alle, w, davor=None, runden=()):
    """Unterkante – oder None: der Rest, den der Teilboden an der Unterkante stehen lässt (B-033).
    Die Fläche, die der Fräser stehen lässt, wenn seine Spitze dort fährt, wo die Bahn fährt
    (`raster.gewaehlt`), gegen die, die er ohne den Boden ließe (`raster.ideal`, die Spitze auf
    `raster.roh`) – nur über dem Teil und nur in Reichweite der Lagen, die der Boden nahm (sonst
    zählte hier jede Kehle). Beim Restschlichten `davor` (aus _rest): Was der Fräser davor
    stehen ließ, nimmt dieser nicht noch einmal weg – es zählt das Kleinere von beiden. Mit
    `runden` (_bodenrunde) nimmt die Kugel dazu weg, was sie auf ihnen stehen lässt. An der
    Kuppel R 40 mit Kugel Ø 6: bis 1,4 mm hoch, bis 0,44 mm dick (nachgerechnet im Schnitt: die
    Kugel berührt die Fläche zuletzt bei z = r/2 ÷ (1 + r/40) = 1,40)."""
    if raster.roh is None or not math.isfinite(getattr(w, "boden", -math.inf)):
        return None
    weg = raster.ideal & raster.unter  # Lagen, die nur der Boden nahm
    weg_davor = davor[1] if davor is not None else None
    if not weg.any() and (weg_davor is None or not weg_davor.any()):
        return None
    sx = float(raster.xs[1] - raster.xs[0])
    sy = float(raster.ys[1] - raster.ys[0])
    aufmass = max(w.aufmass, 0.0)
    geformt = w.form.mit_aufmass(aufmass)
    R = float(w.form.radius)
    # Im groben Raster misst es genug (je Radius höchstens UNTERKANTE_SCHRITTE Schritte): ein
    # Fräser Ø 12 im Raster 0,25 hätte sonst 49 × 49 Verschiebungen je Schnitt.
    k = max(1, int(R / (UNTERKANTE_SCHRITTE * max(sx, sy))))
    xs, ys = raster.xs[::k], raster.ys[::k]
    sx, sy = sx * k, sy * k

    def duenn(feld):
        return feld[::k, ::k]

    ist = _schnitt(np.where(duenn(raster.gewaehlt), duenn(raster.z), _FREI), geformt, sx, sy)
    if runden:
        ist = np.minimum(ist, _schnitt_runden(xs, ys, runden, geformt))
    ideal = np.where(duenn(raster.ideal), duenn(raster.roh) + aufmass, _FREI)
    ideal = _schnitt(ideal, geformt, sx, sy)
    reichweite = R
    if davor is not None:
        ist = np.minimum(ist, duenn(davor[0]) + aufmass)
        reichweite = max(R, float(w.davor.radius))
        weg = weg | davor[1]
    nah = _erweitert(duenn(weg), 1.01 * reichweite + max(sx, sy), sx, sy)
    # Nur über dem Teil (wie _rest): Neben ihm rollt die Kugel ohne Boden über die Kante – was dort
    # über dem Boden bliebe, ist Rohteil, keine Fläche (an der Kuppel sonst ein Ring 5 mm draußen).
    ueber_dem_teil = hf.hoehen(netz_alle, xs, ys, innen=True) > hf.KEIN_TREFFER / 2
    ueber_dem_teil &= (ideal < _FREI / 2) & (ideal >= w.boden + aufmass - BODEN_GLEICH)
    rest = np.where(nah & ueber_dem_teil, np.minimum(ist, _FREI / 2) - ideal, 0.0)
    # Doppelt so viel wie der Grat im Raster: Beim Restschlichten liegen die Zeilen der kleinen
    # Kugel nicht überall wie ohne Boden – knapp über der Schwelle zerfiel der Ring in 70 Stücke.
    schwelle = 2.0 * max(w.rest, max(sx, sy) ** 2 / (4.0 * max(R, GLEICH)))
    band = rest > schwelle
    if not band.any():
        return None
    # Fürs Bild ein zusammenhängender Ring: Lücken bis zum Radius geschlossen (mindestens zwei
    # Rasterschritte) – nach dem Restschlichten mit Kugel Ø 2 an der Kuppel sonst 30 Flecken; dort
    # mit dem Radius der Kugel davor (`reichweite`: mit dem der kleinen blieben 27 Linienzüge,
    # Zweifler 2026-11-15).
    weite = max(2.01 * max(sx, sy), 1.01 * reichweite)
    bild = ~_erweitert(~_erweitert(band, weite, sx, sy), weite, sx, sy) & ueber_dem_teil
    hoehe = float(np.max(ideal[band])) - aufmass - w.boden
    from . import raeumen_bahn as rb

    linien = []
    # Die Linie auf der Schwelle des Rests, zwischen den Rasterpunkten eingerechnet – aus der
    # Maske allein wäre sie eine Treppe im Raster der Vorschau (0,5 mm).
    feld = np.where(bild, np.maximum(rest, 1.01 * schwelle), np.minimum(rest, 0.99 * schwelle))
    for linie, geschlossen in rb._hoehenlinien(feld, xs, ys, schwelle):
        linie = rb._vereinfacht(linie, UNTERKANTE_LINIE, geschlossen)
        if len(linie) < 2 or np.sum(np.hypot(*np.diff(linie[:, :2], axis=0).T)) < 2 * reichweite:
            continue  # ein Fleck, kürzer als die Kugel breit ist: im Bild nur Unruhe
        i = np.clip(np.rint((linie[:, 0] - xs[0]) / sx), 0, len(xs) - 1).astype(int)
        j = np.clip(np.rint((linie[:, 1] - ys[0]) / sy), 0, len(ys) - 1).astype(int)
        # Auf der Fläche: oben am Rest seine Höhe, unten am Rand des Teils der Boden.
        flaeche = np.where(ideal[i, j] < _FREI / 2, ideal[i, j] - aufmass, w.boden)
        z = np.clip(flaeche, w.boden, w.boden + max(hoehe, 0.0))
        punkte = [(float(x), float(y), float(h)) for (x, y), h in zip(linie, z, strict=True)]
        if geschlossen:
            punkte.append(punkte[0])
        linien.append(tuple(punkte))
    # Wo eine kleinere Kugel (bis R/2, empfehlung.unterkante_vorschlag) fährt: um den Rest, so
    # weit ihr Radius und zwei Rasterschritte reichen (das Restschlichten fährt R/2 + Zeilenabstand
    # um seinen Rest).
    weit = _erweitert(band, 0.51 * R + 2.01 * max(sx, sy), sx, sy)
    gx, gy = np.meshgrid(xs, ys, indexing="ij")
    return Unterkante(
        hoehe=max(hoehe, 0.0),
        dicke=float(rest.max()),
        linien=tuple(linien),
        stellen=np.column_stack([gx[weit], gy[weit]]),
        schritt=max(sx, sy),
        boden=float(w.boden),
    )


# Hals, Schaft und Halter einer kleineren Kugel an der Unterkante (koerper_an_der_unterkante): so
# viel Luft zum Teil mindestens – das Netz der Vorschau weicht bis VORSCHAU_TOLERANZ ab.
KOERPER_LUFT = 0.2  # mm


def koerper_an_der_unterkante(form_teil, unterkante, radius, koerper, netz=None):
    """Wie weit (mm) Hals, Schaft oder Halter einer Kugel `radius` an der Unterkante ins Teil kämen
    – > 0: so weit hinein, ≤ 0: so viel Luft; −inf: kein Körper dicker als die Kugel. Senkrecht,
    wie die 3-Achs-Fräse fährt: die Spitze wie beim Restschlichten auf der Hüllfläche der Kugel,
    nie unter dem Teilboden, an den Stellen `unterkante.stellen`; `koerper` [(von, bis, Radius)]
    ab der Spitze (hinterschnitt_bahn.koerper_des_werkzeugs). Das 3D-Schlichten rechnet nur mit
    der Kugel: Ein Körper, der nicht dicker ist, bleibt über ihr frei (von oben kommt sie zuerst
    an), ein dickerer stößt an steilen Wänden an – Kugel Ø 3 mit Schaft Ø 6 ab 4,5 mm über der
    Spitze an einer Kuppel R 20 mit 84° am Fuß 0,78 mm im Teil (Zweifler 2026-11-15, distToShape).
    `netz`: das des Teils (vierachs_flaechen.vernetze(…).netz), wer mehrere Fräser prüft, vernetzt
    einmal; None ohne Stellen. `unterkante.schritt` 0: genau an den Stellen statt im Raster (eine
    Rundung am Fuß einer Wand: gerundet läge die Kugel oben auf der Wand)."""
    from . import fraeserform as ff
    from . import vierachs_flaechen as vf

    stellen = getattr(unterkante, "stellen", None)
    if stellen is None or len(stellen) == 0 or radius <= 0:
        return None
    stellen = np.asarray(stellen, dtype=float).reshape(-1, 2)
    s = float(unterkante.schritt)
    if netz is None:
        netz = vf.vernetze(form_teil, VORSCHAU_TOLERANZ).netz
    if s > 0:
        x0, y0 = stellen.min(axis=0)
        i = np.rint((stellen[:, 0] - x0) / s).astype(int)
        j = np.rint((stellen[:, 1] - y0) / s).astype(int)
        nx, ys = int(i.max()) + 1, y0 + s * np.arange(int(j.max()) + 1)

        def hoehe(form):
            return hf.je_zeile(netz, form, ys, x0, s, nx, True)[i, j]

    else:
        from . import bleistift_bahn as bb

        def hoehe(form):
            return bb.huelle_an(netz, form, stellen[:, 0], stellen[:, 1])

    spitze = hoehe(ff.kugel(float(radius)))
    boden = float(unterkante.boden)
    # Wohin die Spitze nur unter dem Teilboden käme, fährt sie nicht (_nie_unter_dem_boden).
    gefahren = spitze >= boden - BODEN_GLEICH
    if not gefahren.any():
        return None
    spitze = spitze[gefahren]
    hoechstes = float(form_teil.BoundBox.ZMax)
    schlimmst = -math.inf
    for von, _bis, r in koerper:
        if r <= radius + GLEICH or hoechstes - (float(spitze.min()) + von) <= schlimmst:
            continue  # nicht dicker als die Kugel, oder höher als alles im Teil
        # Die Stirn einer Scheibe so dick wie der Körper: das Höchste des Teils in ihrem Umkreis.
        oben = hoehe(ff.scheibe(float(r)))[gefahren]
        schlimmst = max(schlimmst, float(np.max(oben - (spitze + von))))
    return schlimmst


def _stuecke(punkte, geschlossen, behalten):
    """[(punkte, geschlossen)] – die Teile eines Linienzugs, deren Ecken `behalten` sind."""
    n = len(punkte)
    if behalten.all():
        return [(punkte, geschlossen)]
    if not behalten.any():
        return []
    if geschlossen:
        k = int(np.flatnonzero(~behalten)[0])
        punkte = np.roll(punkte, -k, axis=0)
        behalten = np.roll(behalten, -k)
    ergebnis = []
    i = 0
    while i < n:
        if not behalten[i]:
            i += 1
            continue
        j = i
        while j + 1 < n and behalten[j + 1]:
            j += 1
        if j > i:
            ergebnis.append((punkte[i : j + 1], False))
        i = j + 1
    return ergebnis


def _luecken_gefuellt(punkte, geschlossen, behalten, laenge):
    """`behalten` mit den Lücken gefüllt, die zwischen zwei behaltenen Ecken liegen und entlang
    des Linienzugs höchstens `laenge` (mm) lang sind – beim geschlossenen über den Anfang
    hinweg."""
    n = len(punkte)
    if n < 3 or behalten.all() or not behalten.any():
        return behalten
    ergebnis = behalten.copy()
    reihe = np.arange(n)
    if geschlossen:
        reihe = np.roll(reihe, -int(np.flatnonzero(behalten)[0]))  # beginnt bei einer behaltenen
    werte = behalten[reihe]
    k = 0
    while k < n:
        if werte[k]:
            k += 1
            continue
        a = k
        while k < n and not werte[k]:
            k += 1
        if not geschlossen and (a == 0 or k == n):
            continue  # am offenen Ende: keine Lücke zwischen zwei Stücken
        folge = reihe[a - 1 : k + 1] if k < n else np.concatenate([reihe[a - 1 :], reihe[:1]])
        if np.sum(np.hypot(*np.diff(punkte[folge, :2], axis=0).T)) <= laenge:
            ergebnis[reihe[a:k]] = True
    return ergebnis


def _gerichtet(punkte, geschlossen, raster, gleichlauf):
    """Der Linienzug so gerichtet, dass das Material (die höhere Hüllfläche) rechts liegt –
    im Gegenlauf links."""
    rechts_hoeher = _material_rechts(punkte, geschlossen, raster)
    if rechts_hoeher is not None and rechts_hoeher != gleichlauf:
        return punkte[::-1].copy()
    return punkte


def _material_rechts(punkte, geschlossen, raster):
    """True, wenn rechts des Linienzugs `punkte` ([(x, y)]) die Hüllfläche höher liegt (das
    Material), False links, None, wo beide Seiten gleich hoch sind."""
    n = len(punkte)
    stuecke = range(n if geschlossen else n - 1)
    laengen = [math.hypot(*(punkte[(i + 1) % n] - punkte[i])) for i in stuecke]
    weit = 2.0 * float(raster.xs[1] - raster.xs[0])
    rechts_hoeher = None
    for i in sorted(stuecke, key=lambda k: -laengen[k]):
        p, q = punkte[i], punkte[(i + 1) % n]
        tx, ty = q[0] - p[0], q[1] - p[1]
        laenge = math.hypot(tx, ty) or 1.0
        mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
        links = raster.bei(raster.z, mx - ty / laenge * weit, my + tx / laenge * weit)
        rechts = raster.bei(raster.z, mx + ty / laenge * weit, my - tx / laenge * weit)
        if abs(float(links) - float(rechts)) > 1e-6:
            rechts_hoeher = float(rechts) > float(links)
            break
    return rechts_hoeher


def _verbinden(punkte, x, y, z, w, raster=None):
    """Zum Punkt (x, y, z) weiter: nah (2 R) mit dem Raster gleitend (LUFT über der
    Hüllfläche dazwischen), sonst im Eilgang über sicherer Höhe und hinab bis über das Rohteil.
    Ohne Punkt davor: hinein. Gibt die Länge im Vorschub zurück."""
    if not punkte:
        knapp = min(w.sicher, max(z, w.oben) + w.sicherheit)
        punkte.append(bn.Punkt(True, x, y, w.sicher))
        punkte.append(bn.Punkt(True, x, y, knapp))
        punkte.append(bn.Punkt(False, x, y, z, True))
        return bn.weg(punkte[-2], punkte[-1])
    jetzt = punkte[-1]
    d = math.hypot(x - jetzt.x, y - jetzt.y)
    if raster is not None and d <= 2 * w.form.radius:
        anzahl = max(2, int(math.ceil(d / float(raster.xs[1] - raster.xs[0]))) + 1)
        t = np.linspace(0.0, 1.0, anzahl)
        unter = raster.bei(raster.z, jetzt.x + (x - jetzt.x) * t, jetzt.y + (y - jetzt.y) * t)
        if np.all(np.isfinite(unter)):
            hoch = max(float(np.max(unter)), jetzt.z, z) + LUFT
            laenge = 0.0
            # Weit hinauf im Eilgang: Längs der Werkzeugachse nach oben stößt nichts an, und
            # hinab bis HEBEN_EILGANG über die Hüllfläche ist frei. Am Geist (STL) hob das
            # 3D-Schlichten zwischen zwei nahen Stücken 394-mal senkrecht im Vorschub an, über
            # einen Grat bis 13 mm, zusammen 2,8 m – rund 4 min Luft (Manuel: „im Freien mit
            # Maschinen-Eilgang“).
            if hoch - jetzt.z > HEBEN_EILGANG:
                punkte.append(bn.Punkt(True, jetzt.x, jetzt.y, hoch))
            else:
                punkt = bn.Punkt(False, jetzt.x, jetzt.y, hoch)
                laenge += bn.weg(punkte[-1], punkt)
                punkte.append(punkt)
            punkt = bn.Punkt(False, x, y, hoch)
            laenge += bn.weg(punkte[-1], punkt)
            punkte.append(punkt)
            if hoch - z > 2 * HEBEN_EILGANG:
                punkte.append(bn.Punkt(True, x, y, z + HEBEN_EILGANG))
            punkt = bn.Punkt(False, x, y, z)
            laenge += bn.weg(punkte[-1], punkt)
            punkte.append(punkt)
            return laenge
    punkte.append(bn.Punkt(True, jetzt.x, jetzt.y, w.sicher))
    punkte.append(bn.Punkt(True, x, y, w.sicher))
    punkte.append(bn.Punkt(True, x, y, min(w.sicher, max(z, w.oben) + w.sicherheit)))
    punkte.append(bn.Punkt(False, x, y, z, True))
    return bn.weg(punkte[-2], punkte[-1])


def _hoehenlinien(raster, w, abstand_z):
    """Die Höhenlinien, wo es steiler ist als der Grenzwinkel: ([bahn.Punkt], Länge, Höhen,
    z_min) – ohne den Rückzug am Ende."""
    from . import raeumen_bahn as rb

    grenze = math.radians(max(w.grenzwinkel - UEBERLAPP, 0.0))
    with np.errstate(invalid="ignore"):
        steil = raster.gewaehlt & (raster.neigung >= grenze)
    punkte = []
    if not steil.any():
        return punkte, 0.0, 0, math.inf
    z_steil = raster.z[steil]
    oben, unten = float(np.max(z_steil)), float(np.min(z_steil))
    anzahl = max(1, int(math.ceil((oben - unten) / abstand_z - 1e-9)))
    laenge = 0.0
    hoehen = 0
    z_min = math.inf
    je_hoehe = []
    for k in range(1, anzahl + 1):
        z = oben - (oben - unten) * k / anzahl
        teile = []
        for linie, geschlossen in rb._hoehenlinien(raster.z, raster.xs, raster.ys, z):
            behalten = raster.bei(steil, linie[:, 0], linie[:, 1])
            # Kurze Lücken der Maske (am Rand einer Mulde berührt die Kugel an den Ecken der
            # Vernetzung die Kante statt der Fläche) zerteilten den Ring – jede kostete einen
            # Hub. Entlang der Höhenlinie bleibt die Spitze auf der Hüllfläche: durchfahren.
            behalten = _luecken_gefuellt(linie, geschlossen, behalten, w.form.radius)
            teile.extend(_stuecke(linie, geschlossen, behalten))
        je_hoehe.append((z, teile))
    _auf_hoehe(raster, je_hoehe)
    for z, teile in je_hoehe:
        stuecke = []
        for teil, zu in teile:
            teil = rb._vereinfacht(teil, TOLERANZ_GERADE, zu)
            if len(teil) >= 2:
                stuecke.append((_gerichtet(teil, zu, raster, w.gleichlauf), zu))
        if not stuecke:
            continue
        hoehen += 1
        z_min = min(z_min, z)
        while stuecke:
            if punkte:
                ort = (punkte[-1].x, punkte[-1].y)
            else:
                ort = (stuecke[0][0][0][0], stuecke[0][0][0][1])

            def naechster(s, ort=ort):
                teil, zu = s
                if zu:
                    return float(np.min(np.hypot(teil[:, 0] - ort[0], teil[:, 1] - ort[1])))
                return math.hypot(teil[0][0] - ort[0], teil[0][1] - ort[1])

            nummer = min(range(len(stuecke)), key=lambda i: naechster(stuecke[i]))
            teil, zu = stuecke.pop(nummer)
            if zu:
                i = int(np.argmin(np.hypot(teil[:, 0] - ort[0], teil[:, 1] - ort[1])))
                teil = np.vstack([np.roll(teil, -i, axis=0), np.roll(teil, -i, axis=0)[:1]])
            laenge += _verbinden(punkte, float(teil[0][0]), float(teil[0][1]), z, w, raster)
            for px, py in teil[1:]:
                punkt = bn.Punkt(False, float(px), float(py), z)
                laenge += bn.weg(punkte[-1], punkt)
                punkte.append(punkt)
    return punkte, laenge, hoehen, z_min


def _auf_hoehe(raster, je_hoehe):
    """Moves the corners of the contour lines [(z, [(points, closed)])] exactly onto the envelope
    (in place). Marching squares puts a corner on a grid edge by linear interpolation between two
    nodes 0.25 mm apart; at a steep wall the envelope is anything but linear there: at the ghost
    (STL) 3301 moves of the contours ran more than 0.05 mm inside the wall, 90 of them more than
    0.2 mm (measured 2026-12-26). The exact place is found on the same grid edge by halving, all
    corners at once; it ends on the outer side, never in the part."""
    if raster.genau is None:
        return
    teile = [(z, teil) for z, stuecke in je_hoehe for teil, _zu in stuecke]
    if not teile:
        return
    p = np.vstack([teil for _z, teil in teile])
    hoehe = np.repeat([z for z, _teil in teile], [len(teil) for _z, teil in teile])
    xs, ys = raster.xs, raster.ys
    fx = (p[:, 0] - xs[0]) / (xs[1] - xs[0])
    fy = (p[:, 1] - ys[0]) / (ys[1] - ys[0])
    laengs_x = np.abs(fy - np.rint(fy)) < 1e-6
    laengs_y = np.abs(fx - np.rint(fx)) < 1e-6
    k = np.flatnonzero(laengs_x != laengs_y)  # both: the corner is a grid node, already exact
    if not len(k):
        return
    laengs = laengs_x[k]
    i0 = np.where(laengs, np.floor(fx[k]), np.rint(fx[k])).astype(int)
    j0 = np.where(laengs, np.rint(fy[k]), np.floor(fy[k])).astype(int)
    i1, j1 = i0 + laengs, j0 + ~laengs
    a, b = np.column_stack([xs[i0], ys[j0]]), np.column_stack([xs[i1], ys[j1]])
    z = hoehe[k]
    a_innen, b_innen = raster.z[i0, j0] > z, raster.z[i1, j1] > z
    gut = a_innen != b_innen
    k, a, b, z, a_innen = k[gut], a[gut], b[gut], z[gut], a_innen[gut]
    innen = np.where(a_innen[:, None], a, b)
    aussen = np.where(a_innen[:, None], b, a)
    for _ in range(HOEHENLINIE_HALBIERUNGEN):
        uhren.atmen()
        mitte = (innen + aussen) / 2
        drin = raster.genau.ganz(mitte[:, 0], mitte[:, 1]) > z
        innen[drin] = mitte[drin]
        aussen[~drin] = mitte[~drin]
    p[k] = aussen
    anfang = 0
    for _z, stuecke in je_hoehe:
        for nummer, (teil, zu) in enumerate(stuecke):
            stuecke[nummer] = (p[anfang : anfang + len(teil)], zu)
            anfang += len(teil)


def _bodenrunde(raster, w):
    """[(punkte (n, 3), geschlossen)] – die Runde zum Schluss mit der Spitze auf dem Teilboden (nur
    auf Wahl, Schlichtwerte.bodenrunde): je Insel, deren gewählte Flächen bis an den Boden reichen,
    die Linie, auf der die Hüllfläche (ohne Boden, `raster.roh`) genau den Boden erreicht – dort
    berührt die Kugel das Teil mit der Spitze auf dem Boden, tiefer kommt sie nie. Die Zeilen und
    Höhenlinien enden unterschiedlich weit darüber (am letzten Rasterpunkt über dem Boden); die
    Runde nimmt an der Unterkante weg, was diese Kugel überhaupt wegnehmen kann – an der Kuppel R 40
    mit Kugel Ø 6 bleiben am Fuß höchstens 0,53 statt 0,82 mm (genau die Dicke, die die Kugel auf
    dem Boden lässt), für 0,34 min mehr (im Quader gemessen 2026-11-15). Jede Ecke genau
    auf den Boden gerückt (_auf_hoehe) und nachgerechnet (_Genau.ganz, das ganze Teil): liegt sie
    höher, fährt die Spitze dort so hoch – nie ins Teil. Im Gleichlauf (das Material rechts)."""
    from . import raeumen_bahn as rb

    if raster is None or raster.roh is None or not math.isfinite(w.boden):
        return []
    weg = raster.ideal & raster.unter  # Lagen, die nur der Boden den gewählten Flächen nahm
    if not weg.any():
        return []
    sx = float(raster.xs[1] - raster.xs[0])
    sy = float(raster.ys[1] - raster.ys[0])
    zelle = 1.51 * max(sx, sy)
    # Nur, wo innen die gewählten Flächen die Höhe bestimmen und außen der Boden sie ihnen nahm –
    # nicht um eine Platte oder eine nicht gewählte Wand, die auf dem Boden steht.
    nah = _erweitert(weg, zelle, sx, sy) & _erweitert(raster.ideal & ~raster.unter, zelle, sx, sy)
    aufmass = max(w.aufmass, 0.0)
    # Where the cutter touches nothing it is below the floor – a finite height, or the corners there
    # sit on the inner node: up to 22 mm up the wall on a tower without a plate (2026-12-26).
    feld = np.where(np.isfinite(raster.roh), raster.roh + aufmass, w.boden - w.form.radius)
    teile = []
    for linie, geschlossen in rb._hoehenlinien(feld, raster.xs, raster.ys, w.boden):
        behalten = _luecken_gefuellt(
            linie, geschlossen, raster.bei(nah, linie[:, 0], linie[:, 1]), w.form.radius
        )
        teile.extend(_stuecke(linie, geschlossen, behalten))
    _auf_hoehe(raster, [(w.boden + BODEN_GLEICH, teile)])
    stuecke = []
    for teil, zu in teile:
        teil = rb._vereinfacht(teil, TOLERANZ_GERADE, zu)
        lang = float(np.sum(np.hypot(*np.diff(teil[:, :2], axis=0).T))) if len(teil) > 1 else 0
        if len(teil) >= 2 and lang >= w.form.radius:  # kürzer: Anfahrt und Abfahrt für nichts
            stuecke.append((_gerichtet(teil, zu, raster, w.gleichlauf), zu))
    if not stuecke or raster.genau is None:
        return []
    # Every corner exactly; between them _ohne_einschnitt looks (_mit_bodenrunde).
    alle = np.vstack([teil for teil, _zu in stuecke])
    hoehe = np.maximum(raster.genau.ganz(alle[:, 0], alle[:, 1]), w.boden)
    je_runde = np.split(hoehe, np.cumsum([len(teil) for teil, _zu in stuecke])[:-1])
    return [
        (np.column_stack([teil[:, :2], z]), zu)
        for (teil, zu), z in zip(stuecke, je_runde, strict=True)
    ]


def _aussen(raster, punkt, richtung, w):
    """(x, y) neben `punkt` – BODENRUNDE_ANFAHRT quer zur `richtung` (x, y), wo kein Teil ist –,
    über dem die Kugel mit der Spitze auf dem Boden frei steht: Dort taucht die Runde ein
    und fährt seitlich an (nicht senkrecht in den Rest an der Unterkante). None, wo es keine solche
    Stelle gibt (dann senkrecht hinab, an der Hüllfläche entlang).
    Das Raster reicht nur bis zum Kasten der gewählten Flächen ± R, und raster.bei nimmt außerhalb
    den Randwert – eine nicht gewählte Wand knapp dahinter sähe es nicht: An einer Rippe mit 80°
    Entformschräge zwischen senkrechten, nicht gewählten Rippen (Spalt 6,2 … 6,4 mm am Fuß, Kugel
    Ø 6) tauchte die Kugel bis 0,28 mm tief in die Wand des Fertigteils ein und fuhr im Eilgang an
    derselben Stelle hinauf (Gegenprüfung 2026-11-21). Darum die Eintauchstelle und der seitliche
    Weg zur Runde zusätzlich gegen das ganze Teil genau (_Genau.ganz: mit der Hüllfläche der Kugel
    samt Schaft von oben ist dort auch die Achse darüber frei); ohne _Genau nur im Raster."""
    laenge = math.hypot(float(richtung[0]), float(richtung[1]))
    if laenge < GLEICH:
        return None
    tx, ty = float(richtung[0]) / laenge, float(richtung[1]) / laenge
    schritt = float(raster.xs[1] - raster.xs[0])
    weit = max(BODENRUNDE_ANFAHRT, 2.0 * schritt)
    t = np.arange(1.5 * schritt, weit + 1e-9, schritt / 2)
    rand = schritt / 2 + GLEICH
    for nx, ny in ((-ty, tx), (ty, -tx)):
        x = float(punkt[0]) + nx * t
        y = float(punkt[1]) + ny * t
        frei = True
        for dx, dy in ((0, 0), (-1, -1), (1, -1), (-1, 1), (1, 1)):  # die Nachbarn im Raster dazu
            z = raster.bei(raster.z, x + dx * schritt / 2, y + dy * schritt / 2)
            frei &= bool(np.all(~np.isfinite(z) | (z <= w.boden + BODEN_GLEICH)))
        if frei and raster.genau is not None:
            z = raster.genau.ganz(x, y)
            frei = bool(np.all(np.isneginf(z) | (z <= w.boden + BODEN_GLEICH)))
        elif frei:  # ohne _Genau: außerhalb des Rasters nichts für frei halten
            frei = bool(
                np.all((x >= raster.xs[0] - rand) & (x <= raster.xs[-1] + rand))
                and np.all((y >= raster.ys[0] - rand) & (y <= raster.ys[-1] + rand))
            )
        if frei:
            return float(x[-1]), float(y[-1])
    return None


def _mit_bodenrunde(bahn, runden, raster, w):
    """Die Bahn mit den Runden auf dem Teilboden (_bodenrunde) am Schluss: je Runde im Eilgang über
    sie, hinab wie jede Zeile (Eilgang bis über das Rohteil, dann mit dem Eintauchvorschub) neben
    ihr, wo die Kugel frei steht (_aussen), seitlich an, einmal herum, seitlich ab und im Eilgang
    hinauf. Die nächste Runde zuerst, eine geschlossene ab ihrer nächsten Ecke. The rounds go
    through _ohne_einschnitt like every other move; the path before them stays as it is."""
    punkte = list(bahn.punkte)
    if punkte and punkte[-1].z < w.sicher - GLEICH:
        punkte.append(bn.Punkt(True, punkte[-1].x, punkte[-1].y, w.sicher))
    offen = list(runden)
    while offen:
        ort = (punkte[-1].x, punkte[-1].y) if punkte else (0.0, 0.0)

        def abstand(runde, ort=ort):
            return float(np.min(np.hypot(runde[0][:, 0] - ort[0], runde[0][:, 1] - ort[1])))

        nummer = min(range(len(offen)), key=lambda i: abstand(offen[i]))
        teil, zu = offen.pop(nummer)
        if zu:
            i = int(np.argmin(np.hypot(teil[:, 0] - ort[0], teil[:, 1] - ort[1])))
            teil = np.roll(teil, -i, axis=0)
            teil = np.vstack([teil, teil[:1]])
        hinein = _aussen(raster, teil[0], teil[1, :2] - teil[0, :2], w)
        hinaus = _aussen(raster, teil[-1], teil[-1, :2] - teil[-2, :2], w)
        x0, y0 = hinein if hinein is not None else (float(teil[0, 0]), float(teil[0, 1]))
        z0 = w.boden if hinein is not None else float(teil[0, 2])
        punkte.append(bn.Punkt(True, x0, y0, w.sicher))
        punkte.append(bn.Punkt(True, x0, y0, min(w.sicher, max(z0, w.oben) + w.sicherheit)))
        punkte.append(bn.Punkt(False, x0, y0, z0, True))
        start = 0 if hinein is not None else 1
        for px, py, pz in teil[start:]:
            punkte.append(bn.Punkt(False, float(px), float(py), float(pz)))
        if hinaus is not None:
            punkte.append(bn.Punkt(False, hinaus[0], hinaus[1], w.boden))
        punkte.append(bn.Punkt(True, punkte[-1].x, punkte[-1].y, w.sicher))
    # From the last point of the path on (a rapid follows it, so it stays where it is).
    ab = max(len(bahn.punkte) - 1, 0)
    dazu = _ohne_einschnitt(_mit_punkten(bahn, punkte[ab:], w), raster.genau, w).punkte
    ganz = _mit_punkten(bahn, punkte[:ab] + dazu, w)
    return replace(
        ganz,
        z_min=min(bahn.z_min, min(p.z for p in dazu if not p.eilgang)),
        bodenrunden=len(runden),
        bodenrunde_minuten=max(ganz.zeit - bahn.zeit, 0.0),
    )


def _schnitt_runden(xs, ys, runden, form):
    """(nx, ny) mm: die Fläche, die der Fräser `form` auf den Runden (_bodenrunde) stehen lässt –
    die Spitze in Schritten von einer halben Rasterweite entlang jeder Runde; _FREI, wo er nicht
    hinkommt (für _unterkante)."""
    sx, sy = float(xs[1] - xs[0]), float(ys[1] - ys[0])
    R = float(form.radius)
    flaeche = np.full((len(xs), len(ys)), _FREI)
    ni, nj = int(R / sx) + 1, int(R / sy) + 1
    for teil, zu in runden:
        ecken = np.vstack([teil, teil[:1]]) if zu else teil
        for a, b in zip(ecken, ecken[1:], strict=False):
            n = max(1, int(math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / (min(sx, sy) / 2))))
            for t in np.arange(n + 1) / n:
                px, py, pz = a + t * (b - a)
                i0 = int(round((px - xs[0]) / sx))
                j0 = int(round((py - ys[0]) / sy))
                i = np.arange(max(0, i0 - ni), min(len(xs), i0 + ni + 1))
                j = np.arange(max(0, j0 - nj), min(len(ys), j0 + nj + 1))
                if not len(i) or not len(j):
                    continue
                rho = np.hypot(xs[i][:, None] - px, ys[j][None, :] - py)
                h = np.where(rho <= R, pz + form.hoehe(np.minimum(rho, R)), _FREI)
                block = flaeche[i[0] : i[-1] + 1, j[0] : j[-1] + 1]
                np.minimum(block, h, out=block)
    return flaeche


def _eine_richtung(netz_alle, netz_rest, box, w, laengs_x, abstand, geformt, raster, vorweg):
    """Die Bahn mit den Zeilen längs x (`laengs_x`) oder längs y – nach den Höhenlinien
    `vorweg` ([bahn.Punkt], Länge, Höhen, z_min); None, wo nichts zu fräsen ist. `box`: (x_von,
    x_bis, y_von, y_bis) der gewählten Flächen; mit `raster` die Zeilen nur, wo es flacher ist
    als der Grenzwinkel."""
    R = w.form.radius
    if laengs_x:
        u_von, u_bis, v_von, v_bis = box
    else:
        v_von, v_bis, u_von, u_bis = box
    v0, v1 = v_von - R, v_bis + R
    anzahl_v = max(2, int(math.ceil((v1 - v0) / abstand - 1e-9)) + 1)
    v_werte = np.linspace(v0, v1, anzahl_v)
    u0, u1 = u_von - R, u_bis + R
    lagen = math.isfinite(w.lage) or math.isfinite(w.lage_davor)
    seitlich = lagen or w.seitlich
    if w.u_bereich is not None and laengs_x:
        u0, u1 = min(u0, w.u_bereich[0] - R), max(u1, w.u_bereich[1] + R)
    elif w.rohteil is not None and seitlich:
        # Achsparallel ebenso bis hinter das Rohteil (wie _rohteil_gedreht im Winkel): Bei einem
        # Aufmaß über R endete das Raster vor dem Rand des Rohteils – jede Lage der Rinne tauchte
        # dort senkrecht ein und hob ab (Gegenprüfung 2026-11-28, Rinne R 10, Kugel R 4, Aufmaß 5:
        # 45× senkrecht, 45× abgehoben).
        r0, r1 = (w.rohteil[0], w.rohteil[1]) if laengs_x else (w.rohteil[2], w.rohteil[3])
        luft = UMS_ENDE_LUFT + 0.5
        u0, u1 = min(u0, r0 - luft - R), max(u1, r1 + luft + R)
    anzahl_u = max(2, int(math.ceil((u1 - u0) / w.schritt - 1e-9)) + 1)
    u_werte = np.linspace(u0, u1, anzahl_u)
    schritt = float(u_werte[1] - u_werte[0])
    alle = hf.je_zeile(netz_alle, geformt, v_werte, u0, schritt, anzahl_u, laengs_x).T
    alle, darunter = _ueber_dem_boden(alle, w)
    rest = hf.je_zeile(netz_rest, geformt, v_werte, u0, schritt, anzahl_u, laengs_x).T
    z = alle + max(w.aufmass, 0.0)
    huelle = z.copy()  # die Hüllfläche des ganzen Teils, ohne Lage (_hinaus)
    maske = np.isfinite(alle) & (alle > rest + MASKE) & ~darunter
    if w.gerade_enden:
        _enden_gerade(z, maske, u_werte, u_von, u_bis)
    if math.isfinite(w.lage):
        z = np.maximum(z, w.lage)  # eine Zustellung in der Rinne: nicht tiefer als ihre Lage
    if math.isfinite(w.lage_davor):
        with np.errstate(invalid="ignore"):
            maske &= z < w.lage_davor - LAGE_SCHNEIDET  # darüber nahm die Zustellung davor alles
    if raster is not None:
        uu, vv = np.meshgrid(u_werte, v_werte)  # (Zeilen, Stellen)
        xx, yy = (uu, vv) if laengs_x else (vv, uu)
        if w.grenzwinkel > 0:
            neigung = raster.bei(raster.neigung, xx, yy)
            with np.errstate(invalid="ignore"):
                steil = neigung >= math.radians(w.grenzwinkel + UEBERLAPP)
            maske &= ~steil
        if raster.innen is not None:
            maske &= raster.bei(raster.innen, xx, yy)  # nicht über Kanten rollen
        if w.davor is not None:
            maske &= raster.bei(raster.gewaehlt, xx, yy)  # nur der Rest
    if w.rohteil is not None:
        # Eine Zeile, deren Fräser das Rohteil nicht einmal erreicht, fährt nur Luft: weg damit.
        # Mit Aufmaß (in_stufen) reicht der dickere Fräser über die Ecke des Rohteils bis an die
        # gewählte Fläche – an der Leiste (Rohteil ±7,5, Torus R 6) liefen so die Zeilen auf
        # y ±13,5 je Stufe 110–125 mm im Arbeitsvorschub neben dem Rohteil (Durchsicht
        # 2026-11-28). Das Teil liegt im Rohteil: Was das Rohteil nicht trifft, trifft es nicht.
        r_von, r_bis = (w.rohteil[2], w.rohteil[3]) if laengs_x else (w.rohteil[0], w.rohteil[1])
        maske[
            (v_werte <= r_von - R + ROHTEIL_BERUEHRT) | (v_werte >= r_bis + R - ROHTEIL_BERUEHRT)
        ] = False

    if seitlich and w.rohteil is not None:
        _hinaus(z, huelle, maske, schritt, u_werte, v_werte, w, laengs_x)

    def xy(u, v):
        return (u, v) if laengs_x else (v, u)

    punkte, laenge, hoehen, z_min = list(vorweg[0]), vorweg[1], vorweg[2], vorweg[3]
    zeilen = 0
    vorher = None  # (Zeile, Index am Ende) des vorigen Laufs
    rueckwaerts = False
    folge = [(k, None) for k in range(anzahl_v)]
    streng = bool(w.vom_rand and w.umlauf and w.rohteil is not None)
    # Vor _vom_rand, das Zeilen ohne Material aus der Maske nimmt: Dort steht schon nichts mehr
    # über der Zeile – die Treppe gilt trotzdem.
    dicke = _stufen_dicke(huelle, maske, v_werte) if streng else 0.0

    def frei(k, i):
        """vom_rand: Darf ein Lauf an (Zeile, Stelle) von oben beginnen – weil die Zustellung
        davor dort schon bis auf diese Höhe weggenommen hat? Sonst begänne er mitten im Rohteil."""
        if not streng:
            return True
        if luft is not None and luft[k, max(i - 1, 0) : i + 2].any():
            return True  # laut Materialstand steht dort nichts mehr (_vom_rand)
        return (
            math.isfinite(w.lage_davor) and float(z[k, i]) >= w.lage_davor - LAGE_SCHNEIDET - 1e-9
        )

    def nur_frei(k, i):
        if not frei(k, i):
            raise ImVollen()

    luft = None  # (Zeilen, Stellen): Zeilenstücke, die laut Materialstand nichts mehr treffen
    if streng:
        roh = None
        if w.stand is not None:
            roh = _stand_streifen(w.stand, u_werte, v_werte, abstand, laengs_x)
            luft = np.zeros(z.shape, dtype=bool)
        folge = _vom_rand(
            maske, z, schritt, laengs_x, w.gleichlauf, v_werte, u_werte, w, abstand, roh, luft
        )
    elif w.umlauf and not w.einseitig and lagen:
        folge = _von_innen(maske, z, schritt, laengs_x, w.gleichlauf, w.anfang_vorwaerts) or folge
    elif w.umlauf and not w.einseitig:
        folge = _im_umlauf(maske, z, schritt, laengs_x, w.gleichlauf) or folge
    # Ohne eine einzige Zeile (nur Höhenlinien vorweg, alles steiler als der Grenzwinkel) bleibt es
    # None – sonst war die Variable nicht gesetzt (test_schlichten3d, Halbkugel, 2026-11-28).
    ende_vorwaerts = None
    for k, vorwaerts in folge:
        laeufe = _laeufe(maske[k], z[k], schritt)
        if not laeufe:
            continue
        zeilen += 1
        if vorwaerts is not None:
            rueckwaerts = not vorwaerts
        if rueckwaerts:
            laeufe = [(bis, von) for von, bis in reversed(laeufe)]
        for anfang, ende in laeufe:
            schritt_i = 1 if ende >= anfang else -1
            idx = np.arange(anfang, ende + schritt_i, schritt_i)
            behalten = [int(idx[i]) for i in _vereinfacht(u_werte[idx], z[k, idx])]
            x0, y0 = xy(float(u_werte[behalten[0]]), float(v_werte[k]))
            z0 = float(z[k, behalten[0]])
            if vorher is None:
                aussen = (
                    _von_aussen(z[k], behalten[0], u_werte, w, laengs_x, float(v_werte[k]))
                    if seitlich
                    else None
                )
                if aussen is not None:
                    # In der Rinne von der Seite hinein, auf der Lage – nicht senkrecht
                    # an der Kante des Rohteils (dort tauchte die Kugel zur Hälfte ins Volle).
                    xa, ya = xy(aussen, float(v_werte[k]))
                    laenge += _verbinden(punkte, xa, ya, z0, w, raster)
                    punkt = bn.Punkt(False, x0, y0, z0)
                    if bn.weg(punkte[-1], punkt) > 1e-9:
                        laenge += bn.weg(punkte[-1], punkt)
                        punkte.append(punkt)
                else:
                    nur_frei(k, behalten[0])
                    laenge += _verbinden(punkte, x0, y0, z0, w, raster)
            elif w.einseitig and vorher[0] != k and not streng:
                laenge += _zurueck(punkte, vorher, (k, behalten[0]), z, u_werte, v_werte, w, xy)
            elif vorwaerts is not None and vorher[0] != k:
                ziel = (k, behalten[0])
                aussen = _ums_ende(punkte, vorher, ziel, z, u_werte, v_werte, w, xy, laengs_x)
                seite = (
                    _von_aussen(z[k], behalten[0], u_werte, w, laengs_x, float(v_werte[k]))
                    if seitlich
                    else None
                )
                if aussen is None and seite is not None:
                    # Eine Rinne mit geschlossenem Ende: Dort geht es nicht um das Ende herum –
                    # über allem zurück und wieder von der Seite hinein, auf der Lage. Senkrecht
                    # am Rand des Teils tauchte die Kugel R 4 sonst 2,7 mm ins Volle (Rinne R 10,
                    # ein Ende zu, Stufe 2).
                    aussen = _zurueck_aussen(
                        punkte, vorher, ziel, seite, z, u_werte, v_werte, w, xy
                    )
                    punkt = bn.Punkt(False, x0, y0, z0)
                    if bn.weg(punkte[-1], punkt) > 1e-9:
                        aussen += bn.weg(punkte[-1], punkt)
                        punkte.append(punkt)
                elif aussen is None:
                    nur_frei(k, behalten[0])
                    aussen = _zurueck(punkte, vorher, ziel, z, u_werte, v_werte, w, xy)
                laenge += aussen
            elif streng:
                # Ein zweiter Lauf in derselben Zeile: nur, wo die Zustellung davor schon frei
                # gemacht hat – über allem hinüber (das Gleiten knapp über der Hüllfläche ginge
                # beim Schruppen durchs Rohteil).
                nur_frei(k, behalten[0])
                laenge += _zurueck(punkte, vorher, (k, behalten[0]), z, u_werte, v_werte, w, xy)
            else:
                laenge += _hinueber(punkte, vorher, (k, behalten[0]), z, u_werte, v_werte, w, xy)
            for i in behalten[1:]:
                x, y = xy(float(u_werte[i]), float(v_werte[k]))
                punkt = bn.Punkt(False, x, y, float(z[k, i]))
                laenge += bn.weg(punkte[-1], punkt)
                punkte.append(punkt)
            z_min = min(z_min, float(np.min(z[k, idx])))
            vorher = (k, behalten[-1])
        ende_vorwaerts = not rueckwaerts
        if vorwaerts is None:
            rueckwaerts = not rueckwaerts and not w.einseitig
    if not punkte:
        return None
    letzter = punkte[-1]
    punkte.append(bn.Punkt(True, letzter.x, letzter.y, w.sicher))
    zeit = bn.zeit(punkte, w.vorschub if w.vorschub > 0 else 1000.0, w.eintauchen or None)
    return Schlichtbahn(
        punkte,
        zeilen,
        laengs_x,
        abstand,
        z_min,
        laenge,
        zeit,
        hoehen,
        ende_vorwaerts=ende_vorwaerts,
        stufe_dicke=dicke,
    )


# Zuschlag auf die Treppe (_stufen_dicke): Wo eine steile Flanke am Rand des Teils ausläuft, bleibt
# an der Kante etwas mehr stehen als in der Fläche – gemessen bis 1,14-fach („testteil schräge“
# × 5: 1,68 statt 1,48 mm, 2026-12-19).
STUFE_ZUSCHLAG = 1.2


def _stufen_dicke(huelle, maske, v_werte):
    """So dick (mm) bleibt zwischen zwei benachbarten Zeilen höchstens eine Stufe stehen –
    senkrecht zur Fläche, über dem Aufmaß (es steckt in der Hüllfläche `huelle`, (Zeilen,
    Stellen)), nur wo beide Zeilen über den Flächen liegen (`maske`). Der Schaftfräser fährt jede
    Zeile mit ebener Stirn; an einer Fläche, die quer zu den Zeilen um α steigt, liegen zwei
    Zeilen im Abstand a um d = a·tan α auseinander, und es bleibt eine Treppe: Stufen d hoch,
    a breit, senkrecht zur Fläche a·sin α = a·d/√(a² + d²) dick – nie mehr als a; dazu
    STUFE_ZUSCHLAG für die Kanten. Mit dem größten d aus der Hüllfläche, die ohnehin gerechnet
    ist (billig, keine Messung). Wo davor schon etwas weg ist, fällt eine Zeile weg, weil darunter
    nichts mehr steht – die Treppe ist dieselbe. Gemessen 2026-12-19 als 3D-Abstand des Stands
    zum Teil (klaer4): Die Dicke hängt am Zeilenabstand und an der Neigung, nicht an der Größe des
    Teils."""
    if huelle.shape[0] < 2:
        return 0.0
    beide = maske[1:] & maske[:-1]
    if not beide.any():
        return 0.0
    with np.errstate(invalid="ignore"):
        d = np.abs(huelle[1:] - huelle[:-1])[beide]
    d = d[np.isfinite(d)]
    if not d.size:
        return 0.0
    a = float(np.max(np.diff(v_werte)))
    d = float(d.max())
    return STUFE_ZUSCHLAG * a * d / math.hypot(a, d) if d > 0 else 0.0


def _im_umlauf(maske, z, schritt, laengs_x, gleichlauf):
    """Die Zeilen als Umlauf: [(Zeile, vorwärts)] – jede Zeile so herum, dass sie im Gleichlauf
    schneidet (das Material, die höhere Nachbarzeile, rechts vom Vorschub; mit `gleichlauf`
    False links), abwechselnd eine hin und eine zurück, von außen nach innen: an einem Dach die
    eine Seite hin, um das Ende, die andere zurück. None, wenn nicht beide Richtungen vorkommen
    (eine einzige Schräge quer zu den Zeilen: dann im Zickzack wie sonst). Manuel, 2026-11-28:
    „warum fährst du das nicht sozusagen in einem U ??? im gleichlauf ??“"""
    hin, her, eben = [], [], []
    n = len(maske)
    for k in range(n):
        if not _laeufe(maske[k], z[k], schritt):
            continue
        a, b = z[max(k - 1, 0)], z[min(k + 1, n - 1)]
        beide = np.isfinite(a) & np.isfinite(b) & maske[k]
        gefaelle = float(np.mean(b[beide] - a[beide])) if beide.any() else 0.0
        if abs(gefaelle) < 1e-3:
            eben.append(k)
            continue
        # Längs x: Vorschub +x, rechts liegt −y (die Zeile davor) – längs y: rechts liegt +x.
        vor = (gefaelle < 0) if laengs_x else (gefaelle > 0)
        (hin if vor == bool(gleichlauf) else her).append(k)
    if not hin or not her:
        return None
    # Von außen nach innen: die Gruppe mit den höheren Zeilen von oben herab, die andere hinauf.
    if sum(hin) / len(hin) > sum(her) / len(her):
        hin.reverse()
    else:
        her.reverse()
    folge = []
    for i in range(max(len(hin), len(her))):
        if i < len(hin):
            folge.append((hin[i], True))
        if i < len(her):
            folge.append((her[i], False))
    vor = not folge[-1][1]
    for k in eben:  # der First, der Grund: zum Schluss, hin und her
        folge.append((k, vor))
        vor = not vor
    return folge


def _stand_streifen(stand, u_werte, v_werte, abstand, laengs_x):
    """(Zeilen, Stellen): so hoch steht das Material laut Materialstand `stand` je Streifen (eine
    Zeile breit, `abstand`) höchstens – vorsichtig: das Höchste aller Zellen, die der Streifen
    berührt, und der Stellen davor und dahinter (lieber Material sehen, wo keins ist). +inf, wo
    der Stand nichts sagt (außerhalb seines Rasters): Dort gilt das volle Rohteil."""
    q = stand.quader
    zelle = max(float(stand.schritt), 1e-6)
    halb = int(math.ceil(0.5 * abstand / zelle))
    hoch = np.full((len(v_werte), len(u_werte)), -np.inf)
    for d in range(-halb, halb + 1):
        v = v_werte + d * (0.5 * abstand / max(halb, 1))
        h = stand.hoehen_an(u_werte, v).T if laengs_x else stand.hoehen_an(v, u_werte)
        np.maximum(hoch, h, out=hoch)
    weiter = max(1, int(math.ceil(zelle / max(float(u_werte[1] - u_werte[0]), 1e-6))))
    breit = hoch.copy()
    for d in range(1, weiter + 1):
        np.maximum(breit[:, d:], hoch[:, :-d], out=breit[:, d:])
        np.maximum(breit[:, :-d], hoch[:, d:], out=breit[:, :-d])
    qu, qv = (q.x, q.y) if laengs_x else (q.y, q.x)
    in_u = (u_werte >= float(qu[0]) - zelle) & (u_werte <= float(qu[-1]) + zelle)
    in_v = (v_werte >= float(qv[0]) - zelle) & (v_werte <= float(qv[-1]) + zelle)
    breit[~in_v, :] = np.inf
    breit[:, ~in_u] = np.inf
    return breit


def _unter_der_stirn(stand, u_werte, v, laengs_x, radius):
    """(Stellen,): so hoch steht laut Materialstand `stand` das Material höchstens unter der Stirn
    (Scheibe mit `radius`) um (u, v) je Stelle u der Zeile – jede Zelle, deren Mitte unter der
    Scheibe liegt (so rechnet auch der Stand: eine Zelle ist weg, wenn der Fräser ihre Mitte
    überfährt; eine Mitte genau auf dem Rand zählt als weg – die Zeile davor im selben Abstand
    hat sie weggenommen, im Raster blieb sie nur durch Rundung stehen); längs der Zeile eine
    halbe Zelle mehr, weil u auf die nächste Zelle fällt. −inf, wo keine Zelle ist."""
    q = stand.quader
    h = q.h if laengs_x else q.h.T  # (u, v)
    qu, qv = (q.x, q.y) if laengs_x else (q.y, q.x)
    cu = float(qu[1] - qu[0])
    weit = radius - RAND_GLEICH
    rand = int(math.ceil((weit + cu) / cu)) + 1
    hoch = np.full(len(qu) + 2 * rand, -np.inf)
    for j in np.flatnonzero(np.abs(qv - v) <= weit):
        spalte = np.full(len(qu) + 2 * rand, -np.inf)
        spalte[rand : rand + len(qu)] = h[:, j]
        halb = math.sqrt(max(weit * weit - (float(qv[j]) - v) ** 2, 0.0)) + 0.5 * cu
        np.maximum(hoch, spalte, out=hoch)
        for d in range(1, int(math.floor(halb / cu + 1e-9)) + 1):
            np.maximum(hoch[d:], spalte[:-d], out=hoch[d:])
            np.maximum(hoch[:-d], spalte[d:], out=hoch[:-d])
    i = np.rint((np.asarray(u_werte, dtype=float) - float(qu[0])) / cu).astype(int) + rand
    ergebnis = np.full(len(u_werte), -np.inf)
    da = (i >= 0) & (i < len(hoch))
    ergebnis[da] = hoch[i[da]]
    return ergebnis


def _vom_rand(
    maske, z, schritt, laengs_x, gleichlauf, v_werte, u_werte, w, abstand, roh=None, luft=None
):
    """Die Zeilen fürs Schruppen ins volle Rohteil (Schlichtwerte.vom_rand): [(Zeile, vorwärts)] –
    je Gruppe benachbarter Zeilen vom freien Rand des Rohteils her nach innen (dort greift die
    erste Zeile höchstens einen Zeilenabstand breit ein), von beiden Rändern abwechselnd, wenn
    beide frei sind (ein Dach: eine Seite hin, um das Ende, die andere zurück), sonst alle von
    dem einen her in derselben Richtung. Jede Zeile im Gleichlauf nach der Reihenfolge: Das
    Material steht auf der Seite, auf der noch keine Zeile fuhr (_im_umlauf liest es aus dem
    Gefälle – beim Schlichten richtig, beim Schruppen einer einzelnen Flanke oder einer Kehle
    nicht: `einseitig` fuhr die Flanke am „testteil schräge“ zu 100 % im Gegenlauf, Messung
    2026-12-19). Zeilen, die nichts mehr abtragen, fallen weg (über dem First eines Dachs, wo die
    Stirn schon von beiden Seiten darüber war): mitgerechnet je Zeile ein Streifen des Rohteils,
    vorsichtig – weggenommen gilt nur, was ganz unter der ebenen Stirn lag, abtragen kann der
    ganze Durchmesser. ImVollen, wenn eine Gruppe an keinem Rand frei beginnt. Vollschnitt, wenn
    unter der schon gefahrenen Seite der Stirn mehr als VOLL_TIEFE stehen blieb (die Zeile liegt
    tiefer als die davor: eine Kehle – der Fräser schnitte mit dem ganzen Durchmesser, je Zeile
    um Zeilenabstand · Gefälle tief). Mit `roh` (_stand_streifen) steht das Rohteil nur so hoch
    wie der Materialstand; Zeilenstücke ohne Material fallen weg und stehen danach in `luft` –
    Material ist, was die Streifen und der Stand genau unter der Stirn (_unter_der_stirn) zeigen,
    dicker als LUFT_DICKE. Bei großem Zeilenabstand (über 2/3 R) gilt für Vollschnitt der Streifen
    der Zeile davor, der nur teils unter der gefahrenen Seite liegt.
    ZuSteil (mit `w.eintauchwinkel`), wenn eine Zeile steiler hinabführe als dieser Winkel und
    dabei Material unter der Mitte der Stirn läge (`innen`) – eine Kehle, ein Absatz zum
    freien Rand hin. Am Dach schneidet eine abwärts laufende Zeile nur mit dem Randstreifen in
    Breite des Zeilenabstands (gemessen am „testteil schräge“, 5,7° hinab bei 3° Eintauchwinkel:
    Abtrag nie näher als 4,5 mm an der Achse des Ø 12, unter der Stirn 0,8 mm² je mm Weg – das
    Kreissegment des Streifens mal der Neigung): das bleibt erlaubt."""
    from . import vierachs_planbahn as vp

    R = float(w.form.radius)
    n = len(maske)
    laeufe = {k: _laeufe(maske[k], z[k], schritt) for k in range(n)}
    zeilen = [k for k in range(n) if laeufe[k]]
    if not zeilen:
        return []
    r_von, r_bis = (w.rohteil[2], w.rohteil[3]) if laengs_x else (w.rohteil[0], w.rohteil[1])
    l_von, l_bis = (w.rohteil[0], w.rohteil[1]) if laengs_x else (w.rohteil[2], w.rohteil[3])
    eng = abstand + ROHTEIL_BERUEHRT + 1e-6
    gruppen = [[zeilen[0]]]
    for k in zeilen[1:]:
        if k - gruppen[-1][-1] > 1:
            gruppen.append([])
        gruppen[-1].append(k)
    folge = []
    for gruppe in gruppen:
        unten_frei = float(v_werte[gruppe[0]]) + R - r_von <= eng
        oben_frei = r_bis - (float(v_werte[gruppe[-1]]) - R) <= eng
        if not unten_frei and not oben_frei:
            raise ImVollen()
        # Das Material liegt bei größerem k (von unten herein): längs x rechts vom Vorschub −x.
        von_unten = [(k, (not laengs_x) == bool(gleichlauf)) for k in gruppe]
        von_oben = [(k, bool(laengs_x) == bool(gleichlauf)) for k in reversed(gruppe)]
        if unten_frei and oben_frei:
            # Geteilt wird am First (der höchsten Zeile; bei mehreren gleich hohen die mittlere):
            # Jede Zeile liegt dann höher als die davor – über den First hinaus führe sie hinab
            # und schnitte mit dem ganzen Durchmesser (ein Dach mit dem First neben der Mitte).
            halb = (len(gruppe) + 1) // 2
            hoch = [float(np.mean(z[k][maske[k]])) for k in gruppe]
            first = [i for i, h in enumerate(hoch) if h >= max(hoch) - LAGE_SCHNEIDET]
            halb = min(first, key=lambda i: abs(i - (halb - 1))) + 1
            a, b = von_unten[:halb], von_oben[: len(gruppe) - halb]
            for i in range(max(halb, len(b))):
                if i < len(a):
                    folge.append(a[i])
                if i < len(b):
                    folge.append(b[i])
        else:
            folge.extend(von_unten if unten_frei else von_oben)
    # Was steht je Streifen (eine Zeile breit) noch? Außerhalb des Rohteils nichts.
    start = min(float(w.oben), float(w.lage_davor))
    stand = np.full(z.shape, -np.inf)
    quer = (v_werte >= r_von - abstand) & (v_werte <= r_bis + abstand)
    laengs = (u_werte >= l_von - schritt) & (u_werte <= l_bis + schritt)
    stand[np.ix_(quer, laengs)] = start
    if roh is not None:
        stand = np.minimum(stand, roh)  # der Materialstand davor (Schlichtwerte.stand)
    # So weit vor und hinter dem Material bleibt eine Zeile im Vorschub (wie am Rand des Rohteils).
    vorlauf = int(math.ceil((R + UMS_ENDE_LUFT + 0.5) / schritt)) + 1
    eben = vp.ebener_radius(w.form) - 0.5 * abstand  # so weit ist sicher weggenommen
    # Die Mitte der Stirn (ZuSteil): Streifen, die näher an der Achse liegen als der Randstreifen
    # und der daneben (der Stand ist je Streifen vorsichtig: bis einen Zeilenabstand zu viel) –
    # bei großem Zeilenabstand der Streifen, in dem die Achse läuft. Nur Streifen im Rohteil.
    steil = math.tan(math.radians(w.eintauchwinkel)) * schritt if w.eintauchwinkel > 0 else None
    innen = max(R - 2.0 * abstand, 0.5 * abstand) - 1e-6
    im_rohteil = (v_werte + 0.5 * abstand > r_von + 1e-6) & (v_werte - 0.5 * abstand < r_bis - 1e-6)
    # Die schon gefahrene Seite: Zeilen, die im Gleichlauf rückwärts laufen (längs x), kamen von
    # unten herein (von_unten) – hinter ihnen liegen die kleineren v.
    kam_von_unten = (not laengs_x) == bool(gleichlauf)
    behalten = []
    for k, vorwaerts in folge:
        v = float(v_werte[k])
        seite = 1.0 if vorwaerts == kam_von_unten else -1.0
        quer_ab = (v_werte - v) * seite
        hinten = np.flatnonzero(
            (quer_ab < -0.5 * abstand + 1e-9)
            & (quer_ab >= -(R - 0.5 * abstand) - 1e-9)
            & im_rohteil
        )
        if not len(hinten):
            # Zeilenabstand über 2/3 R: Kein Streifen liegt ganz unter der schon gefahrenen Seite
            # der Stirn – dann der Streifen der Zeile davor, der teils darunter liegt. Sie nahm
            # ihre ganze Stirn auf ihre Höhe, der Stand dort ist also höchstens diese Höhe; liegt
            # diese Zeile tiefer, schneidet sie auch hinten (Kehle zwischen zwei Firsten: ae 4,8 bis
            # 0,78 mm, ae 7,2 bis 2,43 mm auf je rund 65 mm Weg – gemessen 2026-12-19).
            hinten = np.flatnonzero(
                (quer_ab < -0.5 * abstand + 1e-9)
                & (quer_ab > -(R + 0.5 * abstand) + 1e-9)
                & im_rohteil
            )
        trifft = np.flatnonzero(np.abs(v_werte - v) <= R + 1e-9)
        raeumt = np.flatnonzero(np.abs(v_werte - v) <= eben + 1e-9)
        mitte = np.flatnonzero((np.abs(v_werte - v) < innen) & im_rohteil)
        schneidet = False
        if roh is not None and len(u_werte) > 2 * vorlauf + 1:
            # Zeilenstücke, die laut Materialstand nichts treffen, fallen weg (`luft` merkt sie:
            # dort darf der nächste Lauf von oben beginnen).
            with np.errstate(invalid="ignore"):
                trifft_hier = np.any(stand[trifft] > z[k] + LAGE_SCHNEIDET, axis=0)
            if w.stand is not None and trifft_hier.any():
                # Die Streifen sind grob (je Streifen das Höchste, bis über den Fräser hinaus):
                # Neben einer schon gefahrenen Zeile sahen sie Material, wo keins ist. Darum
                # zusätzlich der Stand genau unter der Stirn (_unter_der_stirn) – Material ist
                # nur, was beides zeigt; unter LUFT_DICKE gilt als Luft.
                unter = _unter_der_stirn(w.stand, u_werte, float(v_werte[k]), laengs_x, R)
                with np.errstate(invalid="ignore"):
                    trifft_hier &= unter > z[k] + LUFT_DICKE
                if not trifft_hier.any():
                    maske[k] = False  # die ganze Zeile durch die Luft (der Stand bleibt)
                    laeufe[k] = []
                    continue
            nah = np.convolve(trifft_hier, np.ones(2 * vorlauf + 1), "same") > 0.5
            leer = maske[k] & ~nah
            if leer.any() and nah.any():
                maske[k] &= nah
                luft[k] = leer
                laeufe[k] = _laeufe(maske[k], z[k], schritt)
        for von, bis in laeufe[k]:
            hoehe = z[k, von : bis + 1]
            if np.any(stand[trifft, von : bis + 1] > hoehe + LAGE_SCHNEIDET):
                schneidet = True
            if steil is not None and len(mitte) and bis > von:
                voll = np.any(stand[mitte, von : bis + 1] > hoehe + LAGE_SCHNEIDET, axis=0)
                hinab = -np.diff(hoehe) if vorwaerts else np.diff(hoehe)
                if np.any((hinab > steil + 1e-9) & (voll[:-1] | voll[1:])):
                    raise ZuSteil()
            if len(hinten) and np.any(stand[hinten, von : bis + 1] > hoehe + VOLL_TIEFE):
                raise Vollschnitt()
            if len(raeumt):
                stand[raeumt, von : bis + 1] = np.minimum(stand[raeumt, von : bis + 1], hoehe)
        if schneidet:
            behalten.append((k, vorwaerts))
        else:
            maske[k] = False  # die Hauptschleife fragt _laeufe neu
    return behalten


def _enden_gerade(z, maske, u_werte, u_von, u_bis):
    """Schlichtwerte.gerade_enden: je Zeile hinter dem Anfang `u_von` und dem Ende `u_bis` der
    Flächen die Höhe dort (nie tiefer), und dort wird gefahren, wo die Zeile am Ende fuhr – in
    `z` und `maske` (Zeilen, Stellen)."""
    vorn = np.flatnonzero(u_werte < u_von)
    hinten = np.flatnonzero(u_werte > u_bis)
    if len(vorn) and vorn[-1] + 1 < len(u_werte):
        i = vorn[-1] + 1
        with np.errstate(invalid="ignore"):
            z[:, vorn] = np.maximum(z[:, vorn], z[:, i : i + 1])
        maske[:, vorn] = maske[:, i : i + 1]
    if len(hinten) and hinten[0] > 0:
        i = hinten[0] - 1
        with np.errstate(invalid="ignore"):
            z[:, hinten] = np.maximum(z[:, hinten], z[:, i : i + 1])
        maske[:, hinten] = maske[:, i : i + 1]


def _von_innen(maske, z, schritt, laengs_x, gleichlauf, anfang=None):
    """Die Zeilen einer Zustellung in der Rinne (Schlichtwerte.lage) als Umlauf von innen nach
    außen: [(Zeile, vorwärts)] – zuerst die mittlere (ein flacher Schlitz, so tief wie die
    Stufe), dann abwechselnd die nächste links und rechts davon, jede im Gleichlauf: Das
    Material steht außen, die Zeile davor hat innen schon weggenommen. Links und rechts laufen
    gegeneinander, so geht es an den Enden im U hinüber (_ums_ende). None ohne Zeilen.
    _im_umlauf liest das Material aus dem Gefälle der Hüllfläche – auf der waagrechten Lage
    gibt es keins (alles „eben“, hin und her: die Hälfte im Gegenlauf)."""
    zeilen = [k for k in range(len(maske)) if _laeufe(maske[k], z[k], schritt)]
    if not zeilen:
        return None
    # Je Rinne für sich (Zeilen ohne Lücke): Bei zwei Rinnen nebeneinander lag die Mitte sonst
    # zwischen beiden – jede Lage begann am Rand einer Rinne, die Hälfte im Gegenlauf (der
    # Zweifler: zwei parallele Rinnen R 10).
    gruppen = [[zeilen[0]]]
    for k in zeilen[1:]:
        if k - gruppen[-1][-1] > 1:
            gruppen.append([])
        gruppen[-1].append(k)
    ergebnis = []
    for gruppe in gruppen:
        if ergebnis:
            anfang = not ergebnis[-1][1]  # die nächste Rinne beginnt, wo die davor endete
        mitte = 0.5 * (gruppe[0] + gruppe[-1])
        innen = min(gruppe, key=lambda k: (abs(k - mitte), k))
        links = sorted((k for k in gruppe if k < innen), reverse=True)
        rechts = sorted(k for k in gruppe if k > innen)

        def vorwaerts(k, innen=innen):
            # Das Material liegt bei kleinerem k (links) – wie ein Gefälle < 0 in _im_umlauf.
            vor = laengs_x if k < innen else not laengs_x
            return vor == bool(gleichlauf)

        # Die mittlere (ein Schlitz, beide Seiten im Material) darf in beide Richtungen: von dem
        # Ende, an dem die Zustellung davor aufhörte (`anfang`) – dann zuerst die Seite, die dort
        # beginnt, wo die mittlere endet. Sonst begann jede Zustellung am selben Ende, und es ging
        # 64 mm schräg über die Rinne zurück, je Zustellung, im Freivorschub (Rinne R 10, Kugel
        # R 4: 0,65 m, gut 2 min Luft).
        seiten = (links, rechts)
        if anfang is not None:
            erste_seite = links if links else rechts
            if erste_seite and vorwaerts(erste_seite[0]) == bool(anfang):
                seiten = (rechts, links)
        folge = []
        for i in range(max(len(links), len(rechts))):
            for seite in seiten:
                if i < len(seite):
                    folge.append((seite[i], vorwaerts(seite[i])))
        # Die mittlere so herum, dass sie dort endet, wo die nächste anfängt.
        erste = not folge[0][1] if folge else (vorwaerts(innen) if anfang is None else anfang)
        ergebnis += [(innen, erste)] + folge
    return ergebnis


ROHTEIL_BERUEHRT = 0.05  # mm – so weit muss der Fräser einer Zeile ins Rohteil reichen
UMS_ENDE_STEIGT = 0.05  # mm darf die Hüllfläche hinter dem Ende einer Zeile noch steigen
# mm neben dem Rohteil läuft die Verbindung um das Ende einer Zeile – mehr als freiwege.RAND
# (1 mm) und eine halbe Zelle des Materialstands: Mit 1,0 sah freiwege das Rohteil genau am Rand
# seines Umkreises und fuhr das Quer-Stück im Arbeitsvorschub (an der Leiste je U bis 17 mm).
UMS_ENDE_LUFT = 1.5
# mm darf sie dort beim Schruppen vom Rand (Schlichtwerte.vom_rand) steigen – die Zeile läuft dann
# auf dem Höchsten hinaus: Rollt die Stirn über die Endkante eines Dachs, das längs ansteigt, liegt
# die Hüllfläche dahinter Zehntel höher (am „testteil schräge“ 0,03 bis 0,18 mm); mit 0,05 begann
# dort jede zweite Zeile mitten im Rohteil.
VOM_RAND_STEIGT = 0.5
# mm – so dick darf unter der schon gefahrenen Seite der Stirn noch Material stehen (_vom_rand):
# mehr ist ein Schnitt mit dem ganzen Durchmesser (Vollschnitt). Wie materialstand.MATERIAL.
VOLL_TIEFE = 0.05
# mm – so dick muss das Material laut Materialstand unter der Stirn einer Zeile stehen, damit sie
# dort fährt (_vom_rand mit `stand`); dünner gilt als Luft. Wie materialstand.MATERIAL. Was
# stehen bleibt, liegt höchstens so viel über der Zeile, die wegfiel. Am „testteil schräge“, eine
# Flanke schon entlang geschruppt: Luft 523 → 74 mm, 1,34 → 0,94 min; die weggefallenen Zeilen
# hätten gegen die echte Form höchstens 0,04 mm (zusammen 0,4 mm³) genommen, Rest gleich 2314 mm³
# (gemessen 2026-12-19).
LUFT_DICKE = 0.05
RAND_GLEICH = 1e-3  # mm – eine Zellmitte so nah am Rand der Stirn gilt als auf dem Rand


def _rohteil_bei(w, v, laengs_x):
    """(von, bis): wo die Zeile bei `v` im Rohteil liegt – im Winkel (rohteil_ecken) der Schnitt
    der Geraden mit dem gedrehten Rechteck, sonst der Kasten `rohteil`. None ohne Rohteil."""
    if w.rohteil is None:
        return None
    if w.rohteil_ecken is not None and laengs_x:
        ecken = w.rohteil_ecken
        schnitte = []
        for k, a in enumerate(ecken):
            b = ecken[(k + 1) % len(ecken)]
            if (a[1] - v) * (b[1] - v) <= 0 and abs(b[1] - a[1]) > 1e-12:
                schnitte.append(a[0] + (v - a[1]) / (b[1] - a[1]) * (b[0] - a[0]))
        if schnitte:
            return min(schnitte), max(schnitte)
    return (w.rohteil[0], w.rohteil[1]) if laengs_x else (w.rohteil[2], w.rohteil[3])


def _hinaus(z, huelle, maske, schritt, u_werte, v_werte, w, laengs_x):
    """In einer Rinne von der Seite (Schlichtwerte.seitlich, mit Rohteil): Jede Zeile läuft an
    ihren Enden auf ihrer Höhe gerade weiter bis an den Rand des Rasters (hinter das Rohteil),
    wenn die Hüllfläche `huelle` des ganzen Teils dort nirgends über diese Höhe steigt (nichts
    vom Teil im Weg – das Teil endet dort). So räumt jede Lage auch das Aufmaß des Rohteils vor
    dem Ende der Rinne ab (nie tiefer als ihre Lage, wie in der Rinne), und das U um das Ende
    (_ums_ende) und das Hinein von der Seite (_von_aussen) gehen auch, wo das Rohteil weiter als
    R über das Teil reicht. Bis 0.406 endete die Zeile am Rand der Fläche: Im Winkel (45°, Aufmaß
    3; 60°, Aufmaß 2) und achsparallel mit Aufmaß 5 tauchte jede Lage senkrecht ein (32, 40, 45
    Mal) und hob ab (Gegenprüfung 2026-11-28). Hinaus nur bis R und UMS_ENDE_LUFT hinter den
    Rand des Rohteils in dieser Zeile (_rohteil_bei; im Winkel liegt er je Zeile anders) – weiter
    wäre Luft. `z`, `maske` (Zeilen, Stellen) werden geändert."""
    R = w.form.radius
    for k in range(len(maske)):
        if not _laeufe(maske[k], z[k], schritt):
            continue
        frei = _frei_ab(w, float(v_werte[k]), laengs_x, R + UMS_ENDE_LUFT)
        if frei is None:
            continue  # die Zeile liegt ganz neben dem Rohteil
        bis_vorn = int(np.searchsorted(u_werte, frei[0] - 1e-6))
        bis_hinten = int(np.searchsorted(u_werte, frei[1] + 1e-6, side="right"))
        stellen = np.flatnonzero(maske[k])
        erste, letzte = int(stellen[0]), int(stellen[-1])
        for ende, weg in ((erste, slice(min(bis_vorn, erste), erste)),
                          (letzte, slice(letzte + 1, max(bis_hinten, letzte + 1)))):  # fmt: skip
            hoehe = float(z[k, ende])
            davor = huelle[k, weg]
            if not math.isfinite(hoehe) or not davor.size:
                continue
            erlaubt = VOM_RAND_STEIGT if w.vom_rand else UMS_ENDE_STEIGT
            with np.errstate(invalid="ignore"):
                steigt = np.isfinite(davor) & (davor > hoehe + erlaubt)
            if steigt.any():
                continue  # dort steht das Teil (ein geschlossenes Ende): nicht hinaus
            if w.vom_rand and np.isfinite(davor).any():
                hoehe = max(hoehe, float(np.max(davor[np.isfinite(davor)])))
            z[k, weg] = hoehe
            maske[k, weg] = True


def _frei_ab(w, v, laengs_x, abstand):
    """(von, bis): wo auf der Zeile bei `v` ein Kreis mit `abstand` um die Spitze das Rohteil
    (gedreht: rohteil_ecken, sonst der Kasten) berührt – davor bzw. dahinter ist der Fräser ganz
    daneben. None, wenn die Zeile ihm nirgends so nahe kommt. Längs der Zeile gemessen reichte
    am schrägen Rand nicht: Liegt die Kante im Winkel θ zur Zeile, ist R + UMS_ENDE_LUFT längs nur
    (R + UMS_ENDE_LUFT)·sin θ quer – an der Rinne unter 60° (Zeilen 30°) tauchte die Kugel R 4
    dort 1,25 mm ins Aufmaß des Rohteils (Gegenprüfung 2026-11-28)."""
    if w.rohteil is None:
        return None
    if w.rohteil_ecken is not None and laengs_x:
        ecken = list(w.rohteil_ecken)
    else:
        x0, x1, y0, y1 = w.rohteil
        ecken = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        if not laengs_x:
            ecken = [(b, a) for a, b in ecken]
    werte = []
    for k, a in enumerate(ecken):
        b = ecken[(k + 1) % len(ecken)]
        # die Kreise um die Ecken
        if abs(v - a[1]) <= abstand:
            h = math.sqrt(abstand * abstand - (v - a[1]) ** 2)
            werte += [a[0] - h, a[0] + h]
        # das Band um die Kante: das Rechteck a ± n·abstand, b ± n·abstand
        du, dv = b[0] - a[0], b[1] - a[1]
        lang = math.hypot(du, dv)
        if lang < 1e-12:
            continue
        nu, nv = -dv / lang * abstand, du / lang * abstand
        band = [(a[0] + nu, a[1] + nv), (b[0] + nu, b[1] + nv), (b[0] - nu, b[1] - nv),
                (a[0] - nu, a[1] - nv)]  # fmt: skip
        for m, p in enumerate(band):
            q = band[(m + 1) % 4]
            if (p[1] - v) * (q[1] - v) <= 0 and abs(q[1] - p[1]) > 1e-12:
                werte.append(p[0] + (v - p[1]) / (q[1] - p[1]) * (q[0] - p[0]))
    if not werte:
        return None
    return min(werte), max(werte)


def _von_aussen(zeile, i, u_werte, w, laengs_x, v=None):
    """Wo die erste Zeile einer Zustellung in der Rinne beginnt, wenn sie von der Seite hinein
    soll: u neben dem Rohteil (wie das U, _ums_ende) – None, wenn die Zeile nicht am Rand des
    Rohteils beginnt oder davor die Hüllfläche steigt (dort steht etwas). `v`: wo die Zeile
    quer liegt (im Winkel: der Rand des gedrehten Rohteils dort)."""
    if w.rohteil is None:
        return None
    R = w.form.radius
    u = float(u_werte[i])
    if v is not None:
        r_von, r_bis = _rohteil_bei(w, v, laengs_x)
    else:
        r_von, r_bis = (w.rohteil[0], w.rohteil[1]) if laengs_x else (w.rohteil[2], w.rohteil[3])
    hoehe = float(zeile[i])
    # Beginnt die Zeile schon hinter dem Rohteil (_hinaus), dort: kein Weg erst hinein und zurück.
    frei = _frei_ab(w, float(v), laengs_x, R + UMS_ENDE_LUFT) if v is not None else None
    if frei is None:
        frei = (r_von - R - UMS_ENDE_LUFT, r_bis + R + UMS_ENDE_LUFT)
    if u <= r_von + R:
        stueck, ziel = zeile[:i], min(frei[0], u)
    elif u >= r_bis - R:
        stueck, ziel = zeile[i + 1 :], max(frei[1], u)
    else:
        return None
    if np.any(stueck[np.isfinite(stueck)] > hoehe + UMS_ENDE_STEIGT):
        return None
    return ziel


def _ums_ende(punkte, von, nach, z, u_werte, v_werte, w, xy, laengs_x):
    """Im Umlauf vom Ende (Zeile, Index) `von` zum Anfang `nach` der nächsten Zeile, ohne
    abzuheben: in Zeilenrichtung hinaus neben das Rohteil (`w.rohteil`), dort quer hinüber, wieder
    herein – das U. Gibt die Länge im Vorschub zurück; None, wenn das nicht frei ist (kein
    Rohteil bekannt, das Teil geht hinter den Zeilen weiter, auf dem Weg hinaus steht etwas)."""
    if w.rohteil is None:
        return None
    k0, i0 = von
    k1, i1 = nach
    R = w.form.radius
    u_a, u_b = float(u_werte[i0]), float(u_werte[i1])
    mitte = 0.5 * (float(u_werte[0]) + float(u_werte[-1]))
    if (u_a > mitte) != (u_b > mitte):
        return None  # nicht am selben Ende
    # Im Winkel liegt der Rand des gedrehten Rohteils je Zeile anders: der weitere der beiden.
    a_von, a_bis = _rohteil_bei(w, float(v_werte[k0]), laengs_x)
    b_von, b_bis = _rohteil_bei(w, float(v_werte[k1]), laengs_x)
    r_von, r_bis = min(a_von, b_von), max(a_bis, b_bis)
    # Quer hinüber ganz neben dem Rohteil: je Zeile dazwischen, wo der Kreis R + UMS_ENDE_LUFT
    # es nicht mehr berührt (_frei_ab; am schrägen Rand weiter als längs R + UMS_ENDE_LUFT).
    frei = [_frei_ab(w, float(v_werte[k]), laengs_x, R + UMS_ENDE_LUFT)
            for k in range(min(k0, k1), max(k0, k1) + 1)]  # fmt: skip
    frei = [f for f in frei if f is not None]
    if u_a > mitte:
        u_aus = max([u_a, u_b, r_bis + R + UMS_ENDE_LUFT] + [f[1] for f in frei])
        gitter = float(u_werte[-1])
    else:
        u_aus = min([u_a, u_b, r_von - R - UMS_ENDE_LUFT] + [f[0] for f in frei])
        gitter = float(u_werte[0])
    if w.rohteil_ecken is not None and laengs_x:
        # Das Raster reicht bis hinter das gedrehte Rohteil (u_bereich): Was auf dem Weg hinaus
        # steht, sieht die Hüllfläche unten (stueck) – nur muss u_aus noch im Raster liegen.
        weit = u_aus < float(u_werte[0]) - 1e-6 or u_aus > float(u_werte[-1]) + 1e-6
    else:
        weit = abs(u_aus - gitter) > UMS_ENDE_LUFT + 1.0
    # Enden beide Zeilen schon ganz neben dem Rohteil (_hinaus), liegt der ganze Weg daneben – dann
    # auch weiter als 4 R: An der Rinne unter 60° (Aufmaß 2) lagen die Enden zweier Zeilen links
    # und rechts der Mitte bis 20 mm auseinander; statt des U hob es dort 8× ab (2026-11-28).
    fa = _frei_ab(w, float(v_werte[k0]), laengs_x, R + UMS_ENDE_LUFT)
    fb = _frei_ab(w, float(v_werte[k1]), laengs_x, R + UMS_ENDE_LUFT)
    if u_a > mitte:
        daneben = (fa is None or u_a >= fa[1] - 0.05) and (fb is None or u_b >= fb[1] - 0.05)
    else:
        daneben = (fa is None or u_a <= fa[0] + 0.05) and (fb is None or u_b <= fb[0] + 0.05)
    if weit or (not daneben and max(abs(u_aus - u_a), abs(u_aus - u_b)) > 4 * R):
        return None  # hinter den Zeilen geht das Rohteil (und vielleicht das Teil) weiter
    z0, z1 = float(z[k0, i0]), float(z[k1, i1])
    for k, i, hoehe in ((k0, i0, z0), (k1, i1, z1)):
        stueck = z[k, i:] if u_a > mitte else z[k, : i + 1]
        if np.any(stueck[np.isfinite(stueck)] > hoehe + UMS_ENDE_STEIGT):
            return None  # auf dem Weg hinaus steigt die Hüllfläche: dort steht etwas
    laenge = 0.0
    # Quer hinüber waagrecht auf der höheren der beiden Höhen, davor bzw. danach senkrecht: So
    # fährt freiwege das Quer-Stück im Freivorschub (nur waagrechte Sätze). Schräg von z0 nach z1
    # blieb es im Arbeitsvorschub neben dem Rohteil (an der Leiste mit Stufen je U bis 27 mm).
    oben = max(z0, z1)
    weg = [(u_aus, k0, z0), (u_aus, k0, oben), (u_aus, k1, oben), (u_aus, k1, z1), (u_b, k1, z1)]
    for u, k, hoehe in weg:
        x, y = xy(u, float(v_werte[k]))
        punkt = bn.Punkt(False, x, y, hoehe)
        if bn.weg(punkte[-1], punkt) > 1e-9:
            laenge += bn.weg(punkte[-1], punkt)
            punkte.append(punkt)
    return laenge


def _bilinear(raster, x, y, stufe=None):
    """Die Hüllfläche aus dem Raster an (x, y), bilinear zwischen den vier Knoten – nan, wo einer
    nichts trifft oder (x, y) außerhalb liegt. Mit `stufe` (mm): Wo die vier weiter auseinander
    liegen, springt die Hüllfläche (die Kugel stößt an eine Wand) – bilinear läge die Spitze dort
    zu tief (an einer Kavität mit runden Ecken bis 0,09 mm in der Wand) oder zu hoch, je nach
    Seite (B-014): dort genau gerechnet (_Genau), und nur, wenn die gewählten Flächen die Höhe
    bestimmen."""
    uhren.atmen()  # je Kurve; nur in uhren.atmend() (Anlegen)
    tx, ty, ecken, endlich, sprung = _ecken(raster, x, y, stufe)
    if sprung is not None:
        endlich &= ~sprung
    with np.errstate(invalid="ignore"):
        wert = (
            ecken[0] * (1 - tx) * (1 - ty)
            + ecken[1] * tx * (1 - ty)
            + ecken[2] * (1 - tx) * ty
            + ecken[3] * tx * ty
        )
    wert = np.where(endlich, wert, np.nan)
    if sprung is not None and sprung.any() and raster.genau is not None:
        k = np.flatnonzero(np.atleast_1d(sprung))
        xa, ya = np.atleast_1d(np.asarray(x, dtype=float)), np.atleast_1d(
            np.asarray(y, dtype=float)
        )
        wert = np.atleast_1d(wert)
        wert[k] = raster.genau.hoehen(xa[k], ya[k])
    return wert


def _ecken(raster, x, y, stufe=None):
    """Für _bilinear: (tx, ty, die vier Knoten, endlich, Sprung oder None) an (x, y)."""
    xs, ys, z = raster.xs, raster.ys, raster.z
    sx, sy = float(xs[1] - xs[0]), float(ys[1] - ys[0])
    fx = (np.asarray(x, dtype=float) - xs[0]) / sx
    fy = (np.asarray(y, dtype=float) - ys[0]) / sy
    drin = (fx >= 0) & (fy >= 0) & (fx <= len(xs) - 1) & (fy <= len(ys) - 1)
    i0 = np.clip(np.floor(np.where(drin, fx, 0.0)).astype(int), 0, len(xs) - 2)
    j0 = np.clip(np.floor(np.where(drin, fy, 0.0)).astype(int), 0, len(ys) - 2)
    tx, ty = fx - i0, fy - j0
    ecken = (z[i0, j0], z[i0 + 1, j0], z[i0, j0 + 1], z[i0 + 1, j0 + 1])
    endlich = np.all([np.isfinite(e) for e in ecken], axis=0) & drin
    sprung = None
    if stufe is not None:
        with np.errstate(invalid="ignore"):
            spanne = np.maximum.reduce(ecken) - np.minimum.reduce(ecken)
        sprung = endlich & (np.nan_to_num(spanne, nan=np.inf) > stufe)
        if raster.gewaehlt is not None:
            # Auch genau, wo die vier Knoten gemischt gewählt sind und ein NICHT gewählter höher
            # liegt als ein gewählter: eine Wand oder Rippe, niedriger als `stufe`. Bilinear läge
            # die Spitze dort in ihr – an einer 2 mm hohen Wand 0,07 mm (äquidistant) und 0,13 mm
            # (Spirale; Sicherheitsprüfung, nachgestellt am 2026-11-13). Liegt der fremde Knoten
            # tiefer (die Kehle am Fuß), bleibt es bilinear.
            g = raster.gewaehlt
            gk = (g[i0, j0], g[i0 + 1, j0], g[i0, j0 + 1], g[i0 + 1, j0 + 1])
            gemischt = ~(gk[0] & gk[1] & gk[2] & gk[3])
            with np.errstate(invalid="ignore"):
                fremd = np.maximum.reduce([np.where(gk[k], -np.inf, ecken[k]) for k in range(4)])
                eigen = np.minimum.reduce([np.where(gk[k], ecken[k], np.inf) for k in range(4)])
            sprung = sprung | (endlich & gemischt & (fremd > eigen + MASKE))
    return tx, ty, ecken, endlich, sprung


def _genau_vorrechnen(raster, kurven, stufe=STUFE):
    """Die genauen Höhen aller Stellen der Kurven [(x, y)], an denen _bilinear springt – auf
    einmal, ab GENAU_VERTEILT_AB auf den Nebenrechnern (_Genau.vorrechnen). Sonst rechnete jede
    Kurve ihre Stellen einzeln nacheinander im Fenster: am Geist in der 8-Eck-Stange beim Anlegen
    des 3D-Schlichtens 7 von 14 s auf einem Kern (2026-10-12)."""
    if raster.genau is None or not kurven:
        return
    x = np.concatenate([np.atleast_1d(np.asarray(k[0], dtype=float)) for k in kurven])
    y = np.concatenate([np.atleast_1d(np.asarray(k[1], dtype=float)) for k in kurven])
    _tx, _ty, _ecken_, _endlich, sprung = _ecken(raster, x, y, stufe)
    if sprung is not None and sprung.any():
        raster.genau.vorrechnen(x[sprung], y[sprung])


# Stellen: ab so vielen rechnen die Nebenrechner die genauen Höhen (_Genau.vorrechnen).
GENAU_VERTEILT_AB = 64
# Stellen: ab so vielen rechnet der Rechenkern die genauen Höhen in einer Frage (_Genau._im_kern,
# Rechnung 11/12 am ganzen Netz im Dauerläufer) statt Stelle für Stelle in Python gegen ein
# Teilnetz (_an, rund 135 µs je Stelle und Netz). Wie vierachs_huelle.KERN_AB_STELLUNGEN: Darunter
# gewinnt Python an großen Netzen, und kleine Fragen (die Runde auf dem Teilboden fragt je 4
# Stellen) bleiben damit Bit für Bit wie bisher.
KERN_AB_STELLEN_GENAU = 16


def genau_stueck(netz_alle, netz_rest, form, aufmass, x, y):
    """Auf einem Nebenrechner: die genauen Höhen an den Stellen (x, y) – _Genau._rechnen."""
    return _Genau(netz_alle, netz_rest, form, aufmass)._rechnen(x, y)


def ganz_stueck(netz_alle, netz_rest, form, aufmass, x, y):
    """Auf einem Nebenrechner: die genauen Höhen des ganzen Teils an (x, y) – _Genau._ganz."""
    return _Genau(netz_alle, netz_rest, form, aufmass)._ganz(x, y)


class _Genau:
    """Die Hüllfläche an einzelnen Stellen genau – gegen die Dreiecke im Umkreis des Fräsers
    (hoehenfeld._je_zeile mit einem Teilnetz: gegen das ganze Netz 23 ms je Stelle). Nan, wo die
    gewählten Flächen die Höhe nicht bestimmen (mit ihnen nicht höher als ohne sie)."""

    def __init__(self, netz_alle, netz_rest, form, aufmass):
        self.netze = [(n, _dreieck_kaesten(n)) for n in (netz_alle, netz_rest)]
        self.form = form
        self.aufmass = aufmass
        self._gerechnet = {}  # (x, y) → Höhe (vorrechnen)
        self._fuer_kern = {}  # Nummer des Netzes → Netz nur mit benutzten Punkten (_im_kern)

    def hoehen(self, x, y):
        """Die genauen Höhen an (x, y) – vorgerechnete nachgeschlagen, die anderen gerechnet."""
        x = np.atleast_1d(np.asarray(x, dtype=float))
        y = np.atleast_1d(np.asarray(y, dtype=float))
        ergebnis = np.full(len(x), np.nan)
        offen = []
        for k, stelle in enumerate(zip(x.tolist(), y.tolist(), strict=True)):
            wert = self._gerechnet.get(stelle)
            if wert is None:
                offen.append(k)
            else:
                ergebnis[k] = wert
        if offen:
            ergebnis[offen] = self._rechnen(x[offen], y[offen])
        return ergebnis

    def vorrechnen(self, x, y):
        """Rechnet die genauen Höhen an (x, y) auf einmal und merkt sie (für hoehen) – ab
        GENAU_VERTEILT_AB Stellen in Stücken auf den Nebenrechnern."""
        xs, ys = np.asarray(x, dtype=float).tolist(), np.asarray(y, dtype=float).tolist()
        stellen = list(dict.fromkeys(zip(xs, ys, strict=True)))
        stellen = [st for st in stellen if st not in self._gerechnet]
        if not stellen:
            return
        xa = np.array([st[0] for st in stellen])
        ya = np.array([st[1] for st in stellen])
        # Erst der Rechenkern (eine Frage, alle Kerne), dann die Nebenrechner, sonst hier.
        werte = self._rechnen_im_kern(xa, ya)
        if werte is None and len(stellen) >= GENAU_VERTEILT_AB:
            werte = self._verteilt(xa, ya)
        if werte is None:
            werte = self._rechnen(xa, ya, kern_fragen=False)
        self._gerechnet.update(zip(stellen, werte.tolist(), strict=True))

    def ganz(self, x, y):
        """Die Hüllfläche des ganzen Teils an (x, y) genau, mit Aufmaß – ohne die Maske der
        gewählten Flächen (für die Runde auf dem Teilboden, _bodenrunde); −inf, wo der Fräser
        nichts trifft. Ab GENAU_VERTEILT_AB Stellen in Stücken auf den Nebenrechnern."""
        x = np.atleast_1d(np.asarray(x, dtype=float))
        y = np.atleast_1d(np.asarray(y, dtype=float))
        werte = self._ganz_im_kern(x, y)
        if werte is None and len(x) >= vh.PARALLEL_AB_STELLUNGEN:
            # Many places without the kernel (_ohne_einschnitt): all at once with numpy, 30 µs
            # each instead of 800 (ghost, 2026-12-26) – and on the helper processes.
            netz = self._benutztes_netz(0)
            werte = vh.je_stellung(
                netz, (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), self.form, np.zeros(len(x)), x, y
            )
            werte = np.where(np.isfinite(werte) & (werte > hf.KEIN_TREFFER), werte, -np.inf)
            werte = werte + self.aufmass
        if werte is None and len(x) >= GENAU_VERTEILT_AB:
            werte = self._verteilt(x, y, "ganz_stueck")
        return werte if werte is not None else self._ganz(x, y, kern_fragen=False)

    def mit_form(self, form, aufmass):
        """The same meshes with another cutter shape (the values looked up so far do not apply)."""
        neu = copy.copy(self)
        neu.form, neu.aufmass, neu._gerechnet = form, aufmass, {}
        return neu

    def _benutztes_netz(self, nummer):
        """Das Netz `nummer` (0: alle, 1: Rest) nur mit Punkten, die ein Dreieck braucht."""
        netz = self._fuer_kern.get(nummer)
        if netz is None:
            # Der Kern rechnet auch gegen Punkte, die kein Dreieck braucht (_an nicht: es nimmt
            # nur die Punkte seiner Dreiecke) – ein solcher Punkt höbe die Spitze.
            netz = self.netze[nummer][0]
            benutzt, neu = np.unique(netz.dreiecke, return_inverse=True)
            if len(benutzt) != len(netz.punkte):
                netz = vh.Netz(
                    netz.punkte[benutzt], neu.reshape(netz.dreiecke.shape), netz.toleranz
                )
            self._fuer_kern[nummer] = netz
        return netz

    def _im_kern(self, nummer, x, y):
        """Die Spitze an allen Stellen (x, y) gegen das Netz `nummer` (0: alle, 1: Rest) in einer
        Frage an den Rechenkern – was _an je Stelle rechnet (dort gegen die Dreiecke im Umkreis,
        hier gegen das ganze Netz: dieselben Dreiecke bestimmen die Höhe). None unter
        KERN_AB_STELLEN_GENAU, ohne Kern oder wenn er scheitert – dann rechnet der Aufrufer
        Stelle für Stelle. Gleich bis auf die Rechengenauigkeit (test_kern), nicht Bit für Bit:
        wie die Hüllfläche des Rasters."""
        from . import hoehenfeld as hf
        from . import kern

        if len(x) < KERN_AB_STELLEN_GENAU or not kern.bereit():
            return None
        netz = self._benutztes_netz(nummer)
        if not len(netz.dreiecke):
            return np.full(len(x), hf.KEIN_TREFFER)
        # Längs y, die Höhe z, quer x – wie ringgrenze.Nachrechner.hoehe.
        roh = vh._je_stellung_im_kern(
            netz, (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), self.form, np.zeros(len(x)), x, y
        )
        if roh is None or len(roh) != len(x):
            return None
        return np.where(np.isfinite(roh), roh, hf.KEIN_TREFFER)

    def _verteilt(self, x, y, funktion="genau_stueck"):
        """Die Stellen in Stücken auf den Nebenrechnern – None ohne sie."""
        from . import hoehenfeld as hf
        from . import nebenrechner as nr

        pool = nr.pool()
        if not pool.verfuegbar() or pool.anzahl < 2:
            return None
        netze = [pool.gemeinsam("netz-" + hf._kennung(n).hex(), n) for n, _k in self.netze]
        auftraege = [
            pool.auftrag(
                "schlichten3d_bahn", funktion, *netze, self.form, self.aufmass,
                x[a:b], y[a:b],
            )  # fmt: skip
            for a, b in nr.stuecke(len(x), pool.anzahl, je_arbeiter=4, mindestens=16)
        ]
        try:
            # Ohne Maus und Tastatur – mitten in der Neuberechnung (P-2026-10-10-45; W-036).
            teile = pool.warten(auftraege, zwischendurch=nr.ereignisse_ohne_eingaben)
        except nr.Fehler as fehler:
            import FreeCAD

            FreeCAD.Console.PrintWarning(
                f"CAM-Addon: genaue Höhen auf den Nebenrechnern gescheitert, rechne hier: {fehler}\n"
            )
            return None
        return np.concatenate(teile)

    def _rechnen_im_kern(self, x, y):
        """_rechnen als zwei Fragen an den Rechenkern (je Netz eine) – None, wenn er nicht
        rechnet (_im_kern)."""
        from . import hoehenfeld as hf

        x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
        alle = self._im_kern(0, x, y)
        rest = None if alle is None else self._im_kern(1, x, y)
        if rest is None:
            return None
        # Dieselbe Entscheidung wie in _rechnen, für alle Stellen zugleich.
        ergebnis = np.full(len(x), np.nan)
        gilt = np.isfinite(alle) & (alle > hf.KEIN_TREFFER) & (alle > rest + MASKE)
        ergebnis[gilt] = alle[gilt] + self.aufmass
        return ergebnis

    def _ganz_im_kern(self, x, y):
        """_ganz als eine Frage an den Rechenkern – None, wenn er nicht rechnet (_im_kern)."""
        from . import hoehenfeld as hf

        werte = self._im_kern(0, np.asarray(x, dtype=float), np.asarray(y, dtype=float))
        if werte is None:
            return None
        werte = np.where(np.isfinite(werte) & (werte > hf.KEIN_TREFFER), werte, -np.inf)
        return werte + self.aufmass

    def _rechnen(self, x, y, kern_fragen=True):
        """Die genauen Höhen an (x, y) – im Rechenkern, wenn es sich lohnt (`kern_fragen`: der
        Aufrufer hat ihn nicht schon vergeblich gefragt), sonst Stelle für Stelle."""
        from . import hoehenfeld as hf

        if kern_fragen:
            ergebnis = self._rechnen_im_kern(x, y)
            if ergebnis is not None:
                return ergebnis
        ergebnis = np.full(len(x), np.nan)
        for k, (px, py) in enumerate(zip(x, y, strict=True)):
            alle, rest = (self._an(netz, kaesten, px, py) for netz, kaesten in self.netze)
            if np.isfinite(alle) and alle > hf.KEIN_TREFFER and alle > rest + MASKE:
                ergebnis[k] = alle + self.aufmass
        return ergebnis

    def _ganz(self, x, y, kern_fragen=True):
        """Die Hüllfläche des ganzen Teils an (x, y) genau (ganz) – im Rechenkern, wenn es sich
        lohnt, sonst Stelle für Stelle."""
        from . import hoehenfeld as hf

        if kern_fragen:
            werte = self._ganz_im_kern(x, y)
            if werte is not None:
                return werte
        netz, kaesten = self.netze[0]
        werte = np.array([self._an(netz, kaesten, px, py) for px, py in zip(x, y, strict=True)])
        werte = np.where(np.isfinite(werte) & (werte > hf.KEIN_TREFFER), werte, -np.inf)
        return werte + self.aufmass

    def _an(self, netz, kaesten, px, py):
        """Die Spitze an (px, py) gegen die Dreiecke von `netz` im Umkreis des Fräsers."""
        from . import hoehenfeld as hf

        r = float(self.form.radius) + 1e-6
        nah = (
            (kaesten[:, 0] <= px + r)
            & (kaesten[:, 1] >= px - r)
            & (kaesten[:, 2] <= py + r)
            & (kaesten[:, 3] >= py - r)
        )
        if not nah.any():
            return hf.KEIN_TREFFER
        dreiecke = netz.dreiecke[nah]
        benutzt, neu = np.unique(dreiecke, return_inverse=True)
        teil = vh.Netz(netz.punkte[benutzt], neu.reshape(dreiecke.shape), netz.toleranz)
        return float(hf._je_zeile(teil, self.form, np.array([py]), px, 1.0, 1, True)[0, 0])


def _dreieck_kaesten(netz):
    """Je Dreieck (x_min, x_max, y_min, y_max)."""
    p = netz.punkte[netz.dreiecke]
    return np.column_stack(
        [
            p[:, :, 0].min(axis=1),
            p[:, :, 0].max(axis=1),
            p[:, :, 1].min(axis=1),
            p[:, :, 1].max(axis=1),
        ]
    )


def _vereinfacht3d(punkte):
    """Douglas-Peucker im Raum mit TOLERANZ_GERADE – die Indizes, die bleiben. Ab
    KERN_AB_ECKEN_RAUM Punkten im Rechenkern (Rechnung 28): dieselben Rechenschritte wie
    `_vereinfacht3d_selbst`, also dieselben Indizes; ohne Kern rechnet Python."""
    if len(punkte) >= KERN_AB_ECKEN_RAUM:
        from . import kern

        bleibt = kern.punkte_vereinfachen(np.asarray(punkte, dtype=float), TOLERANZ_GERADE, GLEICH)
        if bleibt is not None:
            return list(np.flatnonzero(bleibt))
    return _vereinfacht3d_selbst(punkte)


def _vereinfacht3d_selbst(punkte):
    """`_vereinfacht3d` in Python – der Maßstab für Rechnung 28. Stufe für Stufe über alle
    offenen Stücke auf einmal (vektorisiert; dieselben Zahlen und dieselbe Wahl bei Gleichstand
    wie Stück für Stück: der erste fernste Punkt, P-2026-10-10-33)."""
    n = len(punkte)
    if n <= 2:
        return list(range(n))
    punkte = np.asarray(punkte, dtype=float)
    behalten = np.zeros(n, dtype=bool)
    behalten[0] = behalten[-1] = True
    von = np.array([0])
    bis = np.array([n - 1])
    while len(von):
        laengen = bis - von - 1  # innere Punkte je Stück
        offen = laengen > 0
        von, bis, laengen = von[offen], bis[offen], laengen[offen]
        if not len(von):
            break
        # Die inneren Punkte liegen Stück für Stück hintereinander: Stück k ab anfang[k].
        anfang = np.cumsum(laengen) - laengen
        stueck = np.repeat(np.arange(len(von)), laengen)
        innen = np.arange(int(laengen.sum())) + (von + 1 - anfang)[stueck]
        p = punkte[von]
        d = punkte[bis] - p
        laenge = np.sqrt(d[:, 0] * d[:, 0] + d[:, 1] * d[:, 1] + d[:, 2] * d[:, 2])
        q = punkte[innen] - p[stueck]
        kurz = laenge < GLEICH
        # Das Kreuzprodukt und seine Länge ausgeschrieben: dieselben Rechenschritte in derselben
        # Reihenfolge wie np.cross und np.linalg.norm (Byte für Byte gleich, test_schlichten3d
        # und test_restschlichten doppelt gerechnet, 2026-12-12), ohne deren Umweg je Aufruf.
        qx, qy, qz = q[:, 0], q[:, 1], q[:, 2]
        e = d[stueck]
        ex, ey, ez = e[:, 0], e[:, 1], e[:, 2]
        k0, k1, k2 = qy * ez - qz * ey, qz * ex - qx * ez, qx * ey - qy * ex
        abstand = np.sqrt(k0 * k0 + k1 * k1 + k2 * k2) / np.where(kurz, 1.0, laenge)[stueck]
        if kurz.any():
            abstand = np.where(kurz[stueck], np.sqrt(qx * qx + qy * qy + qz * qz), abstand)
        groesste = np.maximum.reduceat(abstand, anfang)
        # Je Stück der erste fernste Punkt (wie np.argmax Stück für Stück).
        erster = np.minimum.reduceat(np.where(abstand == groesste[stueck], innen, n), anfang)
        teilen = groesste > TOLERANZ_GERADE
        mitte = erster[teilen]
        behalten[mitte] = True
        von = np.concatenate([von[teilen], mitte])
        bis = np.concatenate([mitte, bis[teilen]])
    return list(np.flatnonzero(behalten))


def _spirale(raster, w, abstand, vorweg):
    """Die Bahn als Spirale von der Mitte der gewählten Flächen nach außen – nach den
    Höhenlinien `vorweg`; None, wo nichts zu fräsen ist."""
    maske_raster = raster.gewaehlt.copy()
    if w.grenzwinkel > 0:
        with np.errstate(invalid="ignore"):
            maske_raster &= ~(raster.neigung >= math.radians(w.grenzwinkel + UEBERLAPP))
    zellen = np.argwhere(maske_raster)
    if not len(zellen):
        return None
    gx, gy = raster.xs[zellen[:, 0]], raster.ys[zellen[:, 1]]
    mitte = (float(gx.mean()), float(gy.mean()))
    weite = float(np.max(np.hypot(gx - mitte[0], gy - mitte[1]))) + float(
        raster.xs[1] - raster.xs[0]
    )
    b = abstand / (2 * math.pi)  # r = b · θ
    winkel = [0.0]
    theta = 0.0
    while b * theta < weite:
        theta += w.schritt / math.hypot(b * theta, b)
        winkel.append(theta)
    theta = np.array(winkel)
    x = mitte[0] + b * theta * np.cos(theta)
    y = mitte[1] + b * theta * np.sin(theta)
    # Wie die Zeilen: an Stufen genau (bis 0.367.0 ganz ohne – die Spirale ging 0,13 bis 0,16 mm in
    # die Oberkante einer nicht gewählten Wand). Das Aufmaß steckt schon im Raster.
    _genau_vorrechnen(raster, [(x, y)])
    z = _bilinear(raster, x, y, STUFE) + 0.0
    maske = raster.bei(maske_raster, x, y) & np.isfinite(z)
    laeufe = _laeufe(maske, z, w.schritt)
    if not laeufe:
        return None
    punkte, laenge, hoehen, z_min = list(vorweg[0]), vorweg[1], vorweg[2], vorweg[3]
    for anfang, ende in laeufe:
        idx = np.arange(anfang, ende + 1)
        raum = np.column_stack([x[idx], y[idx], z[idx]])
        behalten = _vereinfacht3d(raum)
        x0, y0, z0 = (float(v) for v in raum[behalten[0]])
        laenge += _verbinden(punkte, x0, y0, z0, w, raster)
        for i in behalten[1:]:
            punkt = bn.Punkt(False, float(raum[i, 0]), float(raum[i, 1]), float(raum[i, 2]))
            laenge += bn.weg(punkte[-1], punkt)
            punkte.append(punkt)
        z_min = min(z_min, float(np.min(raum[:, 2])))
    letzter = punkte[-1]
    punkte.append(bn.Punkt(True, letzter.x, letzter.y, w.sicher))
    zeit = bn.zeit(punkte, w.vorschub if w.vorschub > 0 else 1000.0, w.eintauchen or None)
    # Die Umläufe, in denen gefräst wird – beim Restschlichten liegt innen oft nichts.
    gefraest = float(theta[laeufe[-1][1]] - theta[laeufe[0][0]])
    umlaeufe = max(1, int(math.ceil(gefraest / (2 * math.pi) - 1e-9)))
    return Schlichtbahn(punkte, 0, True, abstand, z_min, laenge, zeit, hoehen, True, umlaeufe)


class _FlussFlaeche:
    """Punkte und Normalen einer Fläche `f` (Part.Face) an vielen Parametern auf einmal: eine
    B-Spline-Fläche im Rechenkern (Rechnung 42), alles andere – und ohne Kern – Stelle für Stelle
    bei OpenCascade. Beide geben dasselbe bis auf Rundung (1e-13 mm); OpenCascade richtete die
    Fläche je Frage neu ein: an einer Freiform 160 × 110 mm 20 von 40 s „3D-Schlichten“."""

    def __init__(self, f):
        from . import flaechen_nurbs, kern

        self.f = f
        self.nurbs = None
        self.herum = -1.0 if f.Orientation == "Reversed" else 1.0
        if f.Surface.TypeId == "Part::GeomBSplineSurface" and kern.kennt_flaechenpunkte():
            self.nurbs = flaechen_nurbs.flaeche(f)
            if not self._wie_opencascade():
                self.nurbs = None

    def _wie_opencascade(self):
        """Geben Kern und OpenCascade an neun Stellen dasselbe? Sonst liest `flaechen_nurbs` die
        Fläche anders, als sie im Teil liegt (Parameter, Lage, Seite), und OpenCascade rechnet."""
        u0, u1, v0, v1 = self.f.ParameterRange
        u, v = (np.linspace(a, b, 5)[1:4] for a, b in ((u0, u1), (v0, v1)))
        u, v = np.repeat(u, 3), np.tile(v, 3)
        werte = self._im_kern(u, v)
        if werte is None:
            return False
        for a, b, zeile in zip(u.tolist(), v.tolist(), werte, strict=True):
            try:
                normale = tuple(self.f.normalAt(a, b))
            except Exception:  # an einem Pol hat die Fläche keine Normale
                continue
            soll = np.array([*self.f.valueAt(a, b), *normale])
            ist = np.concatenate([zeile[:3], self.herum * zeile[3:]])
            if not (np.abs(ist - soll) <= 1e-9 * (1.0 + np.abs(soll))).all():
                return False
        return True

    def _im_kern(self, u, v):
        if self.nurbs is None:
            return None
        from . import kern

        werte = kern.flaechenpunkte(self.nurbs, u, v)
        if werte is None or not np.isfinite(werte[:, :3]).all():
            self.nurbs = None  # ab hier OpenCascade
            return None
        return werte

    def punkte(self, u, v):
        """(n, 3) – die Punkte an den Parametern `u`, `v` (n,)."""
        werte = self._im_kern(u, v)
        if werte is not None:
            return werte[:, :3]
        paare = zip(u.tolist(), v.tolist(), strict=True)
        return np.array([tuple(self.f.valueAt(a, b)) for a, b in paare]).reshape(-1, 3)

    def nach_oben(self, u, v):
        """(Punkte, Normalen), je (n, 3) – nan, wo die Fläche nicht nach oben schaut (NACH_OBEN)."""
        werte = self._im_kern(u, v)
        p, n = np.full((len(u), 3), np.nan), np.full((len(u), 3), np.nan)
        offen = np.arange(len(u))
        if werte is not None:
            normalen = self.herum * werte[:, 3:]
            with np.errstate(invalid="ignore"):
                oben = normalen[:, 2] >= NACH_OBEN
                # Ohne Normale oder mit einer genau an der Grenze entscheidet OpenCascade.
                unklar = ~(np.abs(normalen[:, 2] - NACH_OBEN) > 1e-9)
            oben &= ~unklar
            p[oben], n[oben] = werte[oben, :3], normalen[oben]
            offen = np.flatnonzero(unklar)
        for k in offen.tolist():
            a, b = float(u[k]), float(v[k])
            try:
                normale = self.f.normalAt(a, b)
            except Exception:  # an einem Pol hat die Fläche keine Normale
                continue
            if normale.z < NACH_OBEN:
                continue
            p[k] = tuple(self.f.valueAt(a, b))
            n[k] = tuple(normale)
        return p, n


def _fluss_gitter(flaeche, laengs_u, ss, tt):
    """[len(tt), len(ss), 3] – die Punkte der `flaeche` (_FlussFlaeche) an den Parametern längs
    `ss` und quer `tt` (längs u: u = s, v = t)."""
    s, t = np.tile(ss, len(tt)), np.repeat(tt, len(ss))
    p = flaeche.punkte(s, t) if laengs_u else flaeche.punkte(t, s)
    return p.reshape(len(tt), len(ss), 3)


def _fluss_kurven(flaeche, laengs_u, abstand):
    """[t] – die Werte des Querparameters der Kurven einer `flaeche` (längs u: v je Kurve),
    so dicht, dass zwei Nachbarn im Raum nirgends weiter als `abstand` auseinander liegen.
    Quer erst grob, dann so fein vorgerechnet, dass auf einen Abstand vier Schritte kommen."""
    u0, u1, v0, v1 = flaeche.f.ParameterRange
    s0, s1, t0, t1 = (u0, u1, v0, v1) if laengs_u else (v0, v1, u0, u1)
    ss = np.linspace(s0, s1, FLUSS_PROBEN)
    grob = _fluss_gitter(flaeche, laengs_u, ss, np.linspace(t0, t1, 17))
    quer = float(np.linalg.norm(np.diff(grob, axis=0), axis=2).max(axis=1).sum())
    fein = int(min(FLUSS_FEIN, max(16, math.ceil(4.0 * quer / abstand))))
    tt = np.linspace(t0, t1, fein + 1)
    P = _fluss_gitter(flaeche, laengs_u, ss, tt)
    schritte = np.linalg.norm(np.diff(P, axis=0), axis=2).max(axis=1)
    weg = np.concatenate([[0.0], np.cumsum(schritte)])
    if weg[-1] <= GLEICH:
        return np.array([t0])
    anzahl = max(1, int(math.ceil(weg[-1] / abstand - 1e-9)))
    return np.interp(np.linspace(0.0, weg[-1], anzahl + 1), weg, tt)


def _fluss_spitzen(flaeche, laengs_u, quer, schritt, form):
    """[(x, y)] der Spitze längs der Kurven der `flaeche` (_FlussFlaeche) an den Querparametern
    `quer`, etwa `schritt` auseinander: dort, wo der Fräser `form` die Fläche an der Kurve berührt –
    seine Achse um den Abstand der Stütze (Form.stuetze) von P weg, zur Seite, zu der die Normale
    zeigt (die Kugel: P + r · n). Stellen, an denen die Fläche nicht nach oben schaut, fallen weg
    (nan)."""
    u0, u1, v0, v1 = flaeche.f.ParameterRange
    s0, s1 = (u0, u1) if laengs_u else (v0, v1)
    grob = np.linspace(s0, s1, FLUSS_PROBEN)
    laengs = []
    for pg in _fluss_gitter(flaeche, laengs_u, grob, quer):
        weg = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pg, axis=0), axis=1))])
        anzahl = max(2, int(math.ceil(weg[-1] / schritt - 1e-9)) + 1)
        laengs.append(np.interp(np.linspace(0.0, weg[-1], anzahl), weg, grob))
    enden = np.cumsum([len(ss) for ss in laengs])
    s, t = np.concatenate(laengs), np.repeat(quer, [len(ss) for ss in laengs])
    p, n = flaeche.nach_oben(s, t) if laengs_u else flaeche.nach_oben(t, s)
    linien = []
    for ab, bis in zip([0, *enden[:-1].tolist()], enden.tolist(), strict=True):
        pk, nk = p[ab:bis], n[ab:bis]
        seitlich = np.hypot(nk[:, 0], nk[:, 1])
        with np.errstate(invalid="ignore"):
            neigung = np.arctan2(seitlich, nk[:, 2])
            rho, _z = form.stuetze(np.nan_to_num(neigung))
            weit = np.where(seitlich > 1e-9, rho / np.where(seitlich > 1e-9, seitlich, 1.0), 0.0)
        linien.append((pk[:, 0] + weit * nk[:, 0], pk[:, 1] + weit * nk[:, 1]))
    return linien


def _geschlossen(x, y, schritt):
    """Ob die Kurve dort endet, wo sie beginnt (ein Kreis um eine Kuppel)."""
    if not (np.isfinite(x[0]) and np.isfinite(x[-1])):
        return False
    return math.hypot(x[-1] - x[0], y[-1] - y[0]) <= schritt


def _flaeche_entlang(form_teil, flaechen, raster, w, abstand, laengs_u, geformt):
    """Die Bahn entlang der Flächen (Flowline): je Fläche die Kurven längs u (`laengs_u`) oder
    längs v (_fluss_kurven), die Spitze auf der Hüllfläche aus dem Raster, nur wo die gewählten
    Flächen die Höhe bestimmen. Offene Kurven im Zickzack, geschlossene immer mit dem Material
    rechts (im Gegenlauf links) – von einer zur nächsten nur ein Schritt quer. None, wo nichts
    zu fräsen ist."""
    linien = _fluss_linien(form_teil, flaechen, w, abstand, laengs_u, geformt)
    return _entlang(linien, raster, w, abstand, laengs_u)


def _fluss_linien(form_teil, flaechen, w, abstand, laengs_u, geformt):
    """[(x, y)] – je Fläche ihre Kurven (_fluss_kurven, _fluss_spitzen), wie _flaeche_entlang sie
    fährt: das Einzige daran, das die Flächen (OpenCascade) braucht."""
    from . import vierachs_flaechen as vf

    linien = []
    for nummer in vf.nummern(flaechen):
        flaeche = _FlussFlaeche(ft.flaeche(form_teil, nummer))
        quer = _fluss_kurven(flaeche, laengs_u, abstand)
        linien += _fluss_spitzen(flaeche, laengs_u, quer, w.schritt, geformt)
    return linien


def _entlang(linien, raster, w, abstand, laengs_u):
    """_flaeche_entlang mit den Kurven `linien` (_fluss_linien) – ohne Flächen, auch in einem
    Nebenrechner."""
    punkte = []
    laenge = 0.0
    kurven = 0
    z_min = math.inf
    rueckwaerts = False
    # Erst alle Kurven, dann ihre Sprungstellen auf einmal genau (_genau_vorrechnen, ab
    # GENAU_VERTEILT_AB auf den Nebenrechnern) – wie Spirale und Äquidistant. Bis 0.383.2 rechnete
    # jede Kurve ihre Stellen einzeln im eigenen Prozess: an der Mulde von Manuels Testteil beim
    # Anlegen 7,7 von 8,7 s auf einem Kern im Fenster (gemessen 2026-11-15).
    _genau_vorrechnen(raster, linien)
    for x, y in linien:
        zu = _geschlossen(x, y, w.schritt)
        if zu:
            gueltig = np.isfinite(x)
            rechts = _material_rechts(np.column_stack([x[gueltig], y[gueltig]]), True, raster)
            umkehren = rechts is not None and rechts != w.gleichlauf
        else:
            umkehren = rueckwaerts
        if umkehren:
            x, y = x[::-1], y[::-1]
        with np.errstate(invalid="ignore"):
            z = _bilinear(raster, x, y, STUFE)
            maske = np.isfinite(x) & np.isfinite(z)
        if maske.any():
            maske &= raster.bei(raster.gewaehlt, np.nan_to_num(x), np.nan_to_num(y))
        laeufe = _laeufe(maske, np.where(np.isfinite(x), z, np.nan), w.schritt)
        if not laeufe:
            continue
        kurven += 1
        if not zu:
            rueckwaerts = not rueckwaerts
        for anfang, ende in laeufe:
            idx = np.arange(anfang, ende + 1)
            idx = idx[np.isfinite(x[idx]) & np.isfinite(z[idx])]
            if len(idx) < 2:
                continue
            raum = np.column_stack([x[idx], y[idx], z[idx]])
            behalten = _vereinfacht3d(raum)
            x0, y0, z0 = (float(v) for v in raum[behalten[0]])
            laenge += _verbinden(punkte, x0, y0, z0, w, raster)
            for i in behalten[1:]:
                punkt = bn.Punkt(False, float(raum[i, 0]), float(raum[i, 1]), float(raum[i, 2]))
                laenge += bn.weg(punkte[-1], punkt)
                punkte.append(punkt)
            z_min = min(z_min, float(np.min(raum[:, 2])))
    if not punkte:
        return None
    letzter = punkte[-1]
    punkte.append(bn.Punkt(True, letzter.x, letzter.y, w.sicher))
    zeit = bn.zeit(punkte, w.vorschub if w.vorschub > 0 else 1000.0, w.eintauchen or None)
    return Schlichtbahn(
        punkte, kurven, laengs_u, abstand, z_min, laenge, zeit, 0, False, 0, flaeche=True
    )


def _abstandsfeld(raster, maske):
    """mm je Knoten: der kürzeste Weg auf der Hüllfläche – im Raum gemessen, über die Nachbarn
    bis zum Rösselsprung (16 Richtungen: höchstens 2,7 % zu lang, die Ringe also eher enger) –
    von außerhalb der `maske` (dort 0). Zeile für Zeile hin und zurück, bis sich nichts mehr
    ändert; in einer Zeile entlang mit der laufenden Summe der Schritte (der Weg längs der Zeile
    ist ihre Summe: das Minimum über alle Anfänge in einem Zug)."""
    xs, ys = raster.xs, raster.ys
    sx, sy = float(xs[1] - xs[0]), float(ys[1] - ys[0])
    z = np.where(np.isfinite(raster.z), raster.z, np.nan)
    if np.size(z) >= KERN_AB_ZELLEN:
        from . import kern

        if kern.bereit():
            feld = kern.abstandsfeld(z, maske, sx, sy, ABSTAND_RUNDEN)
            if feld is not None:
                return feld
    nx, ny = z.shape
    d = np.where(maske, np.inf, 0.0)

    def schritt(z1, z2, di, dj):
        dz = np.nan_to_num(z2 - z1, nan=0.0)  # neben dem Teil: eben
        return np.sqrt((di * sx) ** 2 + (dj * sy) ** 2 + dz * dz)

    laengs = schritt(z[:, :-1], z[:, 1:], 0, 1)
    summe = np.concatenate([np.zeros((nx, 1)), np.cumsum(laengs, axis=1)], axis=1)
    nachbarn = ((1, 0), (1, 1), (1, -1), (1, 2), (1, -2), (2, 1), (2, -1))
    for _runde in range(ABSTAND_RUNDEN):
        vorher = d.copy()
        for vor in (1, -1):
            for i in range(nx) if vor == 1 else range(nx - 1, -1, -1):
                uhren.atmen()  # nur in uhren.atmend() (Anlegen): das Fenster zeichnet neu
                zeile = d[i]
                for di, dj in nachbarn:
                    k = i - vor * di
                    if not 0 <= k < nx:
                        continue
                    ziel, quelle = _verschoben(dj, ny)  # (i, j) von (k, j + dj)
                    kandidat = d[k, quelle] + schritt(z[i, ziel], z[k, quelle], di, dj)
                    np.minimum(zeile[ziel], kandidat, out=zeile[ziel])
                c = summe[i]
                np.minimum(zeile, c + np.minimum.accumulate(zeile - c), out=zeile)
                r = c[-1] - c
                np.minimum(zeile, r + np.minimum.accumulate((zeile - r)[::-1])[::-1], out=zeile)
        if np.array_equal(vorher, d):
            break
    return d


def _aequidistant(raster, w, abstand):
    """Die Bahn äquidistant (3D-Offset): Ringe vom Rand der gewählten Flächen nach innen, im
    Raum überall `abstand` auseinander – die Linien gleichen Abstands vom Rand
    (_abstandsfeld, Marching Squares), die Spitze auf der Hüllfläche aus dem Raster; flach wie
    steil derselbe Abstand, ohne Höhenlinien. Im Gleichlauf (das Material rechts), von Ring zu
    Ring der nächste Anfang. Der innerste Ring liegt höchstens einen halben Abstand unter dem
    höchsten Wert. None, wo nichts zu fräsen ist."""
    from . import raeumen_bahn as rb

    maske = raster.gewaehlt
    if not maske.any():
        return None
    feld = _abstandsfeld(raster, maske)
    zelle = float(max(raster.xs[1] - raster.xs[0], raster.ys[1] - raster.ys[0]))
    hoechst = float(np.max(feld[maske]))
    erste = min(0.6 * zelle, 0.5 * hoechst)
    letzte = max(erste, hoechst - 0.5 * abstand)
    anzahl = int(math.ceil((letzte - erste) / abstand - 1e-9)) + 1
    punkte = []
    laenge = 0.0
    ringe = 0
    z_min = math.inf
    je_stufe = []
    for stufe in np.linspace(erste, letzte, anzahl):
        stuecke = []
        for linie, geschlossen in rb._hoehenlinien(feld, raster.xs, raster.ys, float(stufe)):
            behalten = raster.bei(maske, linie[:, 0], linie[:, 1])
            for teil, zu in _stuecke(linie, geschlossen, behalten):
                if len(teil) >= 2:
                    stuecke.append((_gerichtet(teil, zu, raster, w.gleichlauf), zu))
        je_stufe.append(stuecke)
    grate = list(_grate(feld, maske, raster, np.linspace(erste, letzte, anzahl), abstand))
    # Die genauen Höhen aller Stellen auf einmal (auf allen Kernen), dann der Reihe nach.
    _genau_vorrechnen(
        raster,
        [(t[:, 0], t[:, 1]) for stuecke in je_stufe for t, _zu in stuecke] + list(grate),
    )
    for stuecke in je_stufe:
        if not stuecke:
            continue
        ringe += 1
        while stuecke:
            ort = (punkte[-1].x, punkte[-1].y) if punkte else tuple(stuecke[0][0][0])
            abstaende = [
                (
                    float(np.min(np.hypot(t[:, 0] - ort[0], t[:, 1] - ort[1])))
                    if zu
                    else math.hypot(t[0][0] - ort[0], t[0][1] - ort[1])
                )
                for t, zu in stuecke
            ]
            teil, zu = stuecke.pop(int(np.argmin(abstaende)))
            if zu:
                i = int(np.argmin(np.hypot(teil[:, 0] - ort[0], teil[:, 1] - ort[1])))
                teil = np.vstack([np.roll(teil, -i, axis=0), np.roll(teil, -i, axis=0)[:1]])
            with np.errstate(invalid="ignore"):
                z = _bilinear(raster, teil[:, 0], teil[:, 1], STUFE)
            gut = np.isfinite(z)
            for anfang, ende in _laeufe(gut, z, w.schritt):
                raum = np.column_stack([teil[anfang : ende + 1], z[anfang : ende + 1]])
                raum = raum[np.isfinite(raum[:, 2])]
                if len(raum) < 2:
                    continue
                behalten = _vereinfacht3d(raum)
                x0, y0, z0 = (float(v) for v in raum[behalten[0]])
                laenge += _verbinden(punkte, x0, y0, z0, w, raster)
                for k in behalten[1:]:
                    punkt = bn.Punkt(False, float(raum[k, 0]), float(raum[k, 1]), float(raum[k, 2]))
                    laenge += bn.weg(punkte[-1], punkt)
                    punkte.append(punkt)
                z_min = min(z_min, float(np.min(raum[:, 2])))
    # Die Grate: Wo die Ringe beider Seiten an einem flachen Grat des Abstandsfelds enden (die
    # Mitte eines Rechtecks), liegt der letzte Ring um feld − Stufe neben dem Grat – mehr als ein
    # halber Abstand, und zwischen beiden Seiten bliebe mehr als ein Abstand. Dort einmal den
    # Grat entlang.
    for x, y in grate:
        with np.errstate(invalid="ignore"):
            z = _bilinear(raster, x, y, STUFE)
        raum = np.column_stack([x, y, z])
        raum = raum[np.isfinite(raum[:, 2])]
        if len(raum) < 2:
            continue
        behalten = _vereinfacht3d(raum)
        x0, y0, z0 = (float(v) for v in raum[behalten[0]])
        laenge += _verbinden(punkte, x0, y0, z0, w, raster)
        for k in behalten[1:]:
            punkt = bn.Punkt(False, float(raum[k, 0]), float(raum[k, 1]), float(raum[k, 2]))
            laenge += bn.weg(punkte[-1], punkt)
            punkte.append(punkt)
        z_min = min(z_min, float(np.min(raum[:, 2])))
    if not punkte:
        return None
    letzter = punkte[-1]
    punkte.append(bn.Punkt(True, letzter.x, letzter.y, w.sicher))
    zeit = bn.zeit(punkte, w.vorschub if w.vorschub > 0 else 1000.0, w.eintauchen or None)
    return Schlichtbahn(
        punkte, ringe, True, abstand, z_min, laenge, zeit, 0, False, 0, aequidistant=True
    )


def _grate(feld, maske, raster, stufen, abstand):
    """[(x, y)] – die Linien längs der flachen Grate des Abstandsfelds `feld`, an denen der
    nächste Ring darunter mehr als einen halben `abstand` entfernt liegt: der Grat (in einer der
    vier Richtungen nicht niedriger als beide Nachbarn), längs flacher als GRAT_STEIGUNG, zu
    Linien verkettet wie beim Bleistift."""
    from . import bleistift_bahn as bb

    xs, ys = raster.xs, raster.ys
    sx, sy = float(xs[1] - xs[0]), float(ys[1] - ys[0])
    f = np.where(maske, feld, -np.inf)
    kamm = np.zeros(f.shape, dtype=bool)
    for di, dj in bb.RICHTUNGEN:
        vor = np.nan_to_num(bb._verschoben(f, di, dj), nan=-np.inf)
        zurueck = np.nan_to_num(bb._verschoben(f, -di, -dj), nan=-np.inf)
        kamm |= (f >= vor) & (f >= zurueck) & ((f > vor) | (f > zurueck))
    unter = stufen[np.clip(np.searchsorted(stufen, feld, side="right") - 1, 0, len(stufen) - 1)]
    gx, gy = np.gradient(np.where(maske, feld, 0.0), sx, sy)
    grat = kamm & maske & (feld - unter > 0.5 * abstand) & (np.hypot(gx, gy) < GRAT_STEIGUNG)
    linien = []
    for zellen, _zu in bb._linien(grat):
        if len(zellen) < 2:
            continue
        ij = np.array(zellen)
        linien.append((xs[ij[:, 0]], ys[ij[:, 1]]))
    return linien


def _hinueber(punkte, von, nach, z, u_werte, v_werte, w, xy):
    """Vom Ende (Zeile, Index) `von` zum Anfang `nach`: in der Nachbarzeile und nah gleitend
    (LUFT über der Hüllfläche beider Zeilen dazwischen), sonst im Eilgang über sicherer Höhe.
    Gibt die Länge im Vorschub zurück."""
    k0, i0 = von
    k1, i1 = nach
    x0, y0 = xy(float(u_werte[i0]), float(v_werte[k0]))
    x1, y1 = xy(float(u_werte[i1]), float(v_werte[k1]))
    z1 = float(z[k1, i1])
    a, b = min(i0, i1), max(i0, i1)
    zwischen = np.concatenate((z[k0, a : b + 1], z[k1, a : b + 1]))
    nah = abs(k1 - k0) == 1 and abs(float(u_werte[i1] - u_werte[i0])) <= 2 * w.form.radius
    if nah and np.all(np.isfinite(zwischen)):
        hoch = float(np.max(zwischen)) + LUFT
        laenge = 0.0
        for x, y, zz in ((x0, y0, hoch), (x1, y1, hoch), (x1, y1, z1)):
            punkt = bn.Punkt(False, x, y, zz)
            laenge += bn.weg(punkte[-1], punkt)
            punkte.append(punkt)
        return laenge
    punkte.append(bn.Punkt(True, x0, y0, w.sicher))
    punkte.append(bn.Punkt(True, x1, y1, w.sicher))
    punkte.append(bn.Punkt(True, x1, y1, min(w.sicher, max(z1, w.oben) + w.sicherheit)))
    punkte.append(bn.Punkt(False, x1, y1, z1, True))
    return bn.weg(punkte[-2], punkte[-1])


def _zurueck(punkte, von, nach, z, u_werte, v_werte, w, xy):
    """Einseitig: vom Ende (Zeile, Index) `von` zurück zum Anfang `nach` der nächsten Zeile – im
    Eilgang `w.sicherheit` über dem Höchsten der Hüllfläche zwischen beiden Zeilen (über das
    Rohteil, wo sie nichts trifft), im Eilgang hinab bis `w.sicherheit` über den Anfang (dort
    liegt die Hüllfläche genau auf seiner Höhe), das letzte Stück mit dem Eintauchvorschub.
    Gibt die Länge im Vorschub zurück."""
    k0, i0 = von
    k1, i1 = nach
    x0, y0 = xy(float(u_werte[i0]), float(v_werte[k0]))
    x1, y1 = xy(float(u_werte[i1]), float(v_werte[k1]))
    z1 = float(z[k1, i1])
    a, b = min(i0, i1), max(i0, i1)
    zwischen = z[min(k0, k1) : max(k0, k1) + 1, a : b + 1]
    hoechstes = (
        float(np.max(zwischen[np.isfinite(zwischen)])) if np.isfinite(zwischen).any() else w.oben
    )
    if w.rohteil is not None and (math.isfinite(w.lage) or w.seitlich):
        # In der Rinne in Lagen über das Rohteil: Die Hüllfläche kennt nur das Teil – neben dem
        # Ende der Rinne steht das Aufmaß des Rohteils noch bis oben. Auf der Lage + sicherheit
        # streifte der Eilgang es dort (Gegenprüfung 2026-11-28: achsparallel, Aufmaß 5: 49 mm
        # bis 0,39 mm tief; Rinne unter 60°: 151 mm bis 0,09 mm).
        hoechstes = max(hoechstes, w.oben)
    hoch = min(w.sicher, max(hoechstes, punkte[-1].z, z1) + w.sicherheit)
    punkte.append(bn.Punkt(True, x0, y0, hoch))
    punkte.append(bn.Punkt(True, x1, y1, hoch))
    if hoch > z1 + w.sicherheit:
        punkte.append(bn.Punkt(True, x1, y1, z1 + w.sicherheit))
    punkte.append(bn.Punkt(False, x1, y1, z1, True))
    return bn.weg(punkte[-2], punkte[-1])


def _zurueck_aussen(punkte, von, nach, u_aussen, z, u_werte, v_werte, w, xy):
    """Wie _zurueck, aber zum Punkt neben dem Rohteil vor dem Anfang `nach` (u `u_aussen`,
    _von_aussen), auf dessen Höhe – von dort fährt die Zeile von der Seite hinein. Über allem
    zwischen beiden Zeilen bis zum Rand, mindestens über das Rohteil (`w.oben`). Gibt die Länge
    im Vorschub zurück."""
    k0, i0 = von
    k1, i1 = nach
    x0, y0 = xy(float(u_werte[i0]), float(v_werte[k0]))
    xa, ya = xy(float(u_aussen), float(v_werte[k1]))
    z1 = float(z[k1, i1])
    rand = 0 if u_aussen < u_werte[i1] else len(u_werte) - 1
    a, b = min(i0, i1, rand), max(i0, i1, rand)
    zwischen = z[min(k0, k1) : max(k0, k1) + 1, a : b + 1]
    hoechstes = float(np.max(zwischen[np.isfinite(zwischen)])) if np.isfinite(zwischen).any() else 0
    hoch = min(w.sicher, max(hoechstes, w.oben, punkte[-1].z, z1) + w.sicherheit)
    punkte.append(bn.Punkt(True, x0, y0, hoch))
    punkte.append(bn.Punkt(True, xa, ya, hoch))
    if hoch > z1 + w.sicherheit:
        punkte.append(bn.Punkt(True, xa, ya, z1 + w.sicherheit))
    punkte.append(bn.Punkt(False, xa, ya, z1, True))
    return bn.weg(punkte[-2], punkte[-1])


def planen(form_teil, namen, werte, toleranz=TOLERANZ_NETZ):
    """Die Bahn „3D-Schlichten“ (Schlichtbahn) über die Flächen `namen` von `form_teil` mit den
    Werten `werte`. ValueError mit einem Satz, wenn es nicht geht."""
    w = werte
    if w.richtung == WINKEL:
        return _im_winkel(form_teil, namen, w, toleranz)
    if w.form is None or w.form.radius <= 0:
        raise ValueError(tr("s3.fehler.form"))
    if w.grathoehe <= 0:
        raise ValueError(tr("s3.fehler.grathoehe"))
    flaechen = freiformflaechen(form_teil, namen)
    if not flaechen:
        raise ValueError(tr("s3.fehler.keine"))
    if w.boden == -math.inf:  # der Teilboden: tiefer nie (_ueber_dem_boden)
        w = replace(w, boden=float(form_teil.BoundBox.ZMin))
    from . import stl_teil
    from . import vierachs_flaechen as vf

    box = None
    daten = stl_teil.daten(form_teil)
    if daten is not None:  # ein Körper aus einem STL: die Kästen aller Dreiecke auf einmal
        box = daten.kasten(daten.nummern(flaechen))[:4]
    for nummer in vf.nummern(flaechen) if daten is None else ():
        bb = ft.flaeche(form_teil, nummer).BoundBox
        teil = (bb.XMin, bb.XMax, bb.YMin, bb.YMax)
        if box is None:
            box = teil
        else:
            box = (
                min(box[0], teil[0]),
                max(box[1], teil[1]),
                min(box[2], teil[2]),
                max(box[3], teil[3]),
            )
    netz_alle, netz_rest, netz_gewaehlt = _netze(form_teil, flaechen, toleranz)
    geformt = w.form.mit_aufmass(max(w.aufmass, 0.0))
    abstand = zeilenabstand(_gewoelbt(w.form), w.grathoehe)
    abstand = _abstand_scharfe_ecke(w.form, w.grathoehe, netz_gewaehlt, abstand)
    if w.zeilenabstand > 0:
        abstand = float(w.zeilenabstand)
    raster = None
    vorweg = ([], 0.0, 0, math.inf)
    steil_flach = 0 < w.grenzwinkel < 90
    richtungen = {
        "x": (True,),
        "y": (False,),
        SPIRALE: (SPIRALE,),
        FLAECHE: (FLAECHE,),
        AEQUI: (AEQUI,),
    }.get(w.richtung, (True, False, SPIRALE, FLAECHE, AEQUI) if steil_flach else (True, False))
    if daten is not None:  # Dreiecke haben kein u, v, an dem man entlangfahren könnte
        richtungen = tuple(r for r in richtungen if r != FLAECHE) or (True, False)
    if steil_flach or {SPIRALE, FLAECHE, AEQUI} & set(richtungen) or w.davor is not None:
        raster = _raster(netz_alle, netz_rest, geformt, box, w, netz_gewaehlt)
    davor = None
    if w.davor is not None:
        maske, _rest_mm, davor = _rest(raster, netz_alle, w, abstand)
        raster.gewaehlt = raster.gewaehlt & maske
        if not raster.gewaehlt.any():
            richtungen = ()  # nur noch die Rundungen, die der Fräser davor nicht ausfuhr
    if steil_flach and set(richtungen) - {FLAECHE, AEQUI}:  # die beiden ohne Höhenlinien
        vorweg = _hoehenlinien(raster, w, abstand)
    beste, bahnen = None, []
    verteilt = _richtungen_verteilt(
        form_teil, flaechen, netz_alle, netz_rest, box, w, richtungen, abstand, geformt, raster,
        vorweg,
    )  # fmt: skip
    for richtung in richtungen:
        if richtung == FLAECHE:
            # Entlang der Fläche liegen die Kurven im Raum gleich weit auseinander, flach wie
            # steil – ohne Höhenlinien; längs u und längs v, die schnellere.
            bahn = None
            for laengs_u in (True, False):
                if (FLAECHE, laengs_u) in verteilt:
                    kandidat = verteilt[FLAECHE, laengs_u]
                else:
                    kandidat = _flaeche_entlang(
                        form_teil, flaechen, raster, w, abstand, laengs_u, geformt
                    )
                if kandidat is not None and (bahn is None or kandidat.zeit < bahn.zeit):
                    bahn = kandidat
        elif richtung in verteilt:
            bahn = verteilt[richtung]
        else:
            bahn = richtung_stueck(
                netz_alle, netz_rest, box, w, richtung, abstand, geformt, raster, vorweg
            )
        if bahn is not None:
            bahnen.append(bahn)
    # Nowhere into the part (_ohne_einschnitt) – going around costs time, so the fastest path is
    # the first one that, corrected, is no slower than the others uncorrected.
    genau = raster.genau if raster is not None else None
    if genau is None and bahnen:
        genau = _Genau(netz_alle, netz_rest, geformt, max(w.aufmass, 0.0))
    bahnen.sort(key=lambda b: b.zeit)
    for bahn in bahnen:
        if beste is not None and bahn.zeit >= beste.zeit:
            break
        bahn = _ohne_einschnitt(bahn, genau, w)
        if beste is None or bahn.zeit < beste.zeit:
            beste = bahn

    linien, rundung = [], None
    # Nur zur fertigen Bahn, nicht zu den Zustellungen davor (in_stufen) und nicht beim Schruppen.
    if w.unterkante and not w.vom_rand and w.zeilenabstand <= 0:
        from . import rundung_bahn as rb

        linien, rundung = rb.kehlen(
            form_teil, flaechen, netz_alle, geformt, w.form, max(w.aufmass, 0.0), w.boden,
            w.davor, w.rest,
        )  # fmt: skip
    if linien:
        beste = _mit_kehlen(beste, linien, w, abstand, netz_alle, geformt)
    if beste is None and rundung is not None:
        raise rb.zu_eng(rundung)
    if beste is None and not richtungen:
        raise ValueError(tr("s3.fehler.kein_rest"))
    if beste is None:
        from . import materialstand as mst

        # Nichts zu tun wie nach dem Materialstand: Der Assistent nimmt dem Block den Haken – in
        # der Kette der Ebenen am Geist ging „Anlegen“ sonst nicht (die 16 Dreiecke von hinten
        # verdeckt).
        raise mst.SchonWeg(tr("s3.fehler.nichts"))
    # After the choice: leaving out never changes which pattern is taken.
    beste = _ohne_entbehrliches(beste, raster, netz_alle, genau, w)
    # Was an der Unterkante stehen bleibt, sagt der Assistent – gezeigt im Teil (B-033).
    if raster is None and math.isfinite(w.boden) and w.unterkante:
        raster = _raster(netz_alle, netz_rest, geformt, box, w, netz_gewaehlt)
    # Auf Wahl zum Schluss je Insel eine Runde mit der Spitze auf dem Teilboden; ohne sie bleibt
    # die Bahn Satz für Satz, wie sie war.
    runden = _bodenrunde(raster, w) if getattr(w, "bodenrunde", False) else []
    unterkante = _unterkante(raster, netz_alle, w, davor, runden) if raster is not None else None
    if runden:
        beste = _mit_bodenrunde(beste, runden, raster, w)
    erreicht = (
        raster is not None and raster.roh is not None and bool(np.any(raster.ideal & raster.unter))
    )
    return replace(
        _nie_unter_dem_boden(beste, w),
        unterkante=unterkante,
        boden_erreicht=erreicht,
        rundung=rundung,
    )


def _mit_kehlen(bahn, linien, w, abstand, netz, geformt):
    """Die `bahn` (None: keine Zeilen) und danach ein Zug je Rundung mit (fast) dem Radius des
    Fräsers (`linien` aus rundung_bahn.kehlen) – die Zeilen lassen sie aus."""
    from . import bleistift_bahn as bb

    knapp = 2.0 * float(w.form.radius)  # zwischen zwei Zügen derselben Rundung nur kurz heben
    zug = bb._fahren(linien, w, netz, geformt, max(w.aufmass, 0.0), None, knapp)
    if bahn is None:
        return Schlichtbahn(zug.punkte, 0, True, abstand, zug.z_min, zug.laenge, zug.zeit,
                            kehlen=zug.linien)  # fmt: skip
    return replace(
        bahn,
        punkte=list(bahn.punkte) + zug.punkte,
        z_min=min(bahn.z_min, zug.z_min),
        laenge=bahn.laenge + zug.laenge,
        zeit=bahn.zeit + zug.zeit,
        kehlen=zug.linien,
    )


def richtung_stueck(
    netz_alle, netz_rest, box, w, richtung, abstand, geformt, raster, vorweg, linien=None
):
    """Die Schlichtbahn einer Richtung (oder None) – im eigenen Prozess oder auf einem
    Nebenrechner (_richtungen_verteilt): x/y (True/False, _eine_richtung), SPIRALE, AEQUI, und
    (FLAECHE, längs u) mit den Kurven `linien` (_fluss_linien, die Flächen braucht es hier
    nicht)."""
    if richtung == SPIRALE:
        return _spirale(raster, w, abstand, vorweg)
    if richtung == AEQUI:
        return _aequidistant(raster, w, abstand)
    if isinstance(richtung, tuple) and richtung[0] == FLAECHE:
        return _entlang(linien, raster, w, abstand, richtung[1])
    return _eine_richtung(netz_alle, netz_rest, box, w, richtung, abstand, geformt, raster, vorweg)


# So viele Rasterpunkte braucht es, damit die Richtungen auf die Nebenrechner gehen: Darunter
# rechnet eine Richtung in Hundertsteln, das Verschicken des Rasters kostete mehr.
RICHTUNGEN_VERTEILT_AB = 4000


def _richtungen_verteilt(
    form_teil, flaechen, netz_alle, netz_rest, box, w, richtungen, abstand, geformt, raster,
    vorweg,
):  # fmt: skip
    """{Richtung oder (FLAECHE, längs u): Schlichtbahn oder None} – die Richtungen gleichzeitig,
    je auf einem Nebenrechner (richtung_stueck): Sie hängen nicht voneinander ab, gewählt wird
    danach die schnellste. Bis 0.383.2 nacheinander, beim Anlegen im Fenster (Kuppel R 40 mit
    Ø 6: 2,8 s, davon die längste Richtung 1,1 s; gemessen 2026-11-15). In einem Nebenrechner
    (die Vorschau) als Unteraufträge. Leer ohne Nebenrechner, mit einer Richtung oder einem
    kleinen Raster; was ein Arbeiter nicht lieferte, fehlt – das rechnet planen() selbst."""
    import secrets

    if raster is None or len(richtungen) < 2 or raster.z.size < RICHTUNGEN_VERTEILT_AB:
        return {}
    try:
        from . import nebenrechner as nr
    except ImportError:
        return {}
    pool = nr.pool()
    if not pool.verfuegbar() or pool.anzahl < 2:
        return {}
    auftraege, schluessel = {}, []
    try:
        gemeinsam = []
        for name, wert in (("alle", netz_alle), ("rest", netz_rest), ("raster", raster)):
            kennung = f"schlichten3d-{name}-{secrets.token_hex(8)}"
            schluessel.append(kennung)
            gemeinsam.append(pool.gemeinsam(kennung, wert))
        stuecke = []
        for richtung in richtungen:
            if richtung != FLAECHE:
                stuecke.append((richtung, None))
                continue
            for laengs_u in (True, False):  # die Kurven brauchen die Flächen: hier
                linien = _fluss_linien(form_teil, flaechen, w, abstand, laengs_u, geformt)
                stuecke.append(((FLAECHE, laengs_u), linien))
        for richtung, linien in stuecke:
            auftraege[richtung] = pool.auftrag(
                "schlichten3d_bahn", "richtung_stueck", gemeinsam[0], gemeinsam[1], box, w,
                richtung, abstand, geformt, gemeinsam[2], vorweg, linien,
            )  # fmt: skip
        # Ohne Maus und Tastatur – mitten in der Neuberechnung (P-2026-10-10-45; W-036).
        pool.warten(list(auftraege.values()), zwischendurch=nr.ereignisse_ohne_eingaben)
    except nr.Fehler:
        for a in auftraege.values():  # was fertig ist, gilt; den Rest rechnet planen() selbst
            if not a.fertig:
                a.abbrechen()
    finally:
        for kennung in schluessel:
            pool.vergessen(kennung)
    return {
        r: a.ergebnis
        for r, a in auftraege.items()
        if a.fertig and a.fehler is None and not a.abgebrochen
    }


def _rohteil_gedreht(gedreht, namen, rohteil, c, s, radius):
    """(Kasten, Ecken, Bereich längs) des Rohteils für die Zeilen längs x im gedrehten Teil
    (_im_winkel; Schlichtwerte.rohteil, rohteil_ecken, u_bereich): Das Rohteil dreht mit (`c`,
    `s`: cos und sin des Winkels). Quer (y): der Kasten um sein gedrehtes
    Rechteck – was außerhalb liegt, liegt sicher daneben. Längs (x): wie weit das gedrehte
    Rechteck im Streifen der Zeilen reicht (die gewählten Flächen ± Radius) – so endet eine Zeile
    knapp hinter dem Rohteil und kehrt dort im U um (_ums_ende), statt erst hinter dem Kasten um
    das ganze gedrehte Rohteil. Bis 0.406 rechnete die gedrehte Bahn mit dem ungedrehten Kasten:
    An der schrägen Rinne tauchte jede Lage am Rand senkrecht ein, an den Enden kein U
    (Bahn-Durchsicht 2026-11-28)."""
    from . import vierachs_flaechen as vf

    x0, x1, y0, y1 = rohteil
    ecken = [(c * x + s * y, -s * x + c * y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    quer = (min(e[1] for e in ecken), max(e[1] for e in ecken))
    try:
        kaesten = [ft.flaeche(gedreht, n).BoundBox for n in vf.nummern(namen)]
    except Exception:  # noqa: BLE001 – ohne Flächen: der Kasten um das Ganze
        kaesten = []
    if not kaesten:
        return (min(e[0] for e in ecken), max(e[0] for e in ecken), *quer), None, None
    v0 = min(b.YMin for b in kaesten) - radius
    v1 = max(b.YMax for b in kaesten) + radius

    def schneiden(punkte, innen, grenze):
        """Das Vieleck `punkte`, beschnitten an y = grenze (innen: y ≥ grenze bzw. ≤)."""
        neu = []
        for k, a in enumerate(punkte):
            b = punkte[(k + 1) % len(punkte)]
            a_in, b_in = innen(a[1]), innen(b[1])
            if a_in:
                neu.append(a)
            if a_in != b_in and abs(b[1] - a[1]) > 1e-12:
                t = (grenze - a[1]) / (b[1] - a[1])
                neu.append((a[0] + t * (b[0] - a[0]), grenze))
        return neu

    streifen = schneiden(ecken, lambda y: y >= v0, v0)
    streifen = schneiden(streifen, lambda y: y <= v1, v1) if streifen else []
    if not streifen:
        return (min(e[0] for e in ecken), max(e[0] for e in ecken), *quer), None, None
    von, bis = min(p[0] for p in streifen), max(p[0] for p in streifen)
    luft = UMS_ENDE_LUFT + 0.5  # das U hinter dem Rohteil liegt noch im Raster
    return (von, bis, *quer), tuple(ecken), (von - luft, bis + luft)


def _im_winkel(form_teil, namen, w, toleranz):
    """Zeilen im Winkel `w.winkel` zu X: das Teil um −Winkel um Z gedreht, längs X gerechnet –
    mit Höhenlinien, Maske und Rest wie sonst –, die Bahn zurückgedreht. 0° ist längs X, 90°
    längs Y (gerechnet wie dort)."""
    import FreeCAD

    winkel = w.winkel % 180.0
    if min(winkel, 180.0 - winkel) < 1e-6:
        return replace(planen(form_teil, namen, replace(w, richtung="x"), toleranz), winkel=0.0)
    if abs(winkel - 90.0) < 1e-6:
        return replace(planen(form_teil, namen, replace(w, richtung="y"), toleranz), winkel=90.0)
    gedreht = form_teil.copy()
    gedreht.rotate(FreeCAD.Vector(), FreeCAD.Vector(0, 0, 1), -winkel)
    c, s = math.cos(math.radians(winkel)), math.sin(math.radians(winkel))
    rohteil, ecken, bereich = w.rohteil, None, None
    if rohteil is not None:
        rohteil, ecken, bereich = _rohteil_gedreht(
            gedreht, namen, rohteil, c, s, float(w.form.radius)
        )
    gedreht_w = replace(w, richtung="x", rohteil=rohteil, rohteil_ecken=ecken, u_bereich=bereich)
    bahn = planen(gedreht, namen, gedreht_w, toleranz)

    def zurueck(x, y):
        return c * x - s * y, s * x + c * y

    punkte = []
    for p in bahn.punkte:
        x, y = zurueck(p.x, p.y)
        bogen = p.bogen
        if bogen is not None:  # gedreht bleibt der Umlaufsinn
            bogen = (*zurueck(bogen[0], bogen[1]), bogen[2])
        punkte.append(replace(p, x=x, y=y, bogen=bogen))
    unterkante = bahn.unterkante
    if unterkante is not None:  # die Linien um den Rest ebenso
        linien = tuple(tuple((*zurueck(x, y), z) for x, y, z in li) for li in unterkante.linien)
        stellen = unterkante.stellen
        if stellen is not None and len(stellen):
            stellen = np.column_stack(zurueck(stellen[:, 0], stellen[:, 1]))
        unterkante = replace(unterkante, linien=linien, stellen=stellen)
    rundung = bahn.rundung
    if rundung is not None:
        stellen = np.column_stack(zurueck(rundung.stellen[:, 0], rundung.stellen[:, 1]))
        rundung = replace(rundung, stellen=stellen)
    return replace(bahn, punkte=punkte, winkel=winkel, unterkante=unterkante, rundung=rundung)
