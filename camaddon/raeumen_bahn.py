# SPDX-License-Identifier: LGPL-2.1-or-later
"""2,5D, die Bahn „Räumen mit Versätzen“ (W-006 S3f): eine ebene Fläche nach oben – die
Oberseite eines Teils oder der Boden einer Tasche – wird mit Ringen geräumt, bei vollem ap und
schmalem ae, ohne Wenden, wie ein HSM-Weg (Manuel, 2026-10-01: „von außen kreisend zur Mitte,
immer volle Tiefe, mit ae Zustellung“).

- Die Ringe liegen auf einem Raster (hoehenfeld.je_zeile, wie bei der Kontur): dort, wo die
  Hüllfläche des Teils ohne die Fläche – mit dem Fräser um das Aufmaß vergrößert – nicht höher
  liegt als die Lage, darf die Spitze hin. Was höher steht (Inseln wie ein Zapfen, die Wände
  einer Tasche, Absätze), ist für den Fräser gesperrt; der Abstand D jeder Stelle zum
  Gesperrten ist das Feld, dessen Höhenlinien die Ringe sind (Marching Squares).
- **Offene Fläche** (die Oberseite): Variante „rohteil“ – Ringe vom Rand des Rohteils her nach
  innen, der erste außen in der Luft (Mitte R − ae außerhalb), dann je ae weiter hinein; wo
  eine Insel sie unterbricht, Läufe; zuletzt um jede Insel die Ringe des Feldes D von außen
  nach innen, so viele, wie dort noch etwas steht. Variante „inseln“ – nur die Ringe des
  Feldes D, von weit außen (am Rand des Rohteils) nach innen bis an die Inseln. Alle werden
  gerechnet, die schnellste zählt (Grundsatz 0) – wenn sie die Last hält (siehe „Adaptiv“).
- **Tasche** (eine geschlossene Kontur um die Fläche, die freie Seite innen): die Ringe des
  Feldes D von innen (der Mitte) nach außen bis an die Wände, mit Aufmaß; hinein über die
  Rampe auf dem innersten Ring, nur einmal je Lage. Die Ringe bleiben in der Kontur der Tasche
  – auch wenn das Teil neben ihr tiefer liegt als ihr Boden (eine Tasche auf einer Insel). Die
  Lagen beginnen am Rohteil; hat dieselbe Bahn die Fläche um die Tasche schon geräumt, an der
  Oberkante ihrer Wände.
- **Mehrere Flächen** (Spezifikation Strategien 13.5, T1 – Manuels Testteil mit Platte, Insel
  und oberer Stufe): die offenen Flächen von unten nach oben. Die tiefste zuerst, gleich auf
  ihre ganze Tiefe (so viele Lagen, wie Zustellung und Schneide verlangen); jede höhere danach
  nur, wo über ihr noch Material steht – der Materialstand in der Bahn selbst (_Material) –, in
  Ringen vom Rand dessen her, was noch steht (_Feld._tiefe_vom_material): außen in der Luft
  beginnend, wie am Rand des Rohteils. Die Taschen zuletzt, von oben nach unten. Höhe für Höhe
  von oben räumte jede Fläche alles, was über ihr steht – auch dort, wo eine tiefere danach
  noch einmal hinfuhr: am Testteil 26 statt 12 min.
- **Adaptiv** (Spezifikation Strategien 12.1, Frage 6, und 13.5, T5): als weitere Variante räumt
  FreeCADs Adaptiv-Kern (area.Adaptive2d) jede Lage in Bahnen, die ihren Eingriff halten – von
  außen durch die Luft hinein (in der Tasche über eine Helix), an Wänden entlang ohne quer in
  den Streifen zu fahren, zurück unten durchs Freie statt abzuheben; den schmalen Rand an den
  Wänden nimmt danach der genaue Ring. Die Ringe greifen dort, wo einer an einer Wand beginnt
  oder in die Ecke einer Tasche fährt, kurz mit dem Drei- bis Fünffachen von ae. Darum gewinnt
  die schnellste Variante nur, wenn sie die Last hält (last(): kurz höchstens bahn.LAST_KURZ,
  über bahn.LAST_DAUERND höchstens eine Fräserbreite am Stück); sonst die nächste. An Manuels
  Testteil: adaptiv 10,7 min, 5-mal abgehoben, Last bis 1,4 ae – die Ringe 12,4 min, 56-mal,
  bis 5 ae. Mit der Vorgabe „ringe“ bleibt es bei den Ringen.
- Gleichlauf: das Material rechts der Fahrtrichtung (Spindel rechtsdrehend, M3 – wie G41);
  Gegenlauf wählbar (Grundsatz 4).
- Eintauchen nur, wo schon frei ist: Ein Raster merkt sich je Lage, wo der Fräser war; das
  tangentiale Ein- und Ausfahren (kontur_bahn._anfahrt) darf nur durch Freies oder Luft. Passt
  nichts, geht es über die Rampe längs des Laufs (vierachs_bahn._rampe). Aufeinanderfolgende
  Ringe hängen aneinander, wenn der Weg dazwischen frei ist (die Spirale); sonst Eilgang knapp
  über dem Rohteil.
- Die Zeit je Variante mit bahn.zeit (Vorschub, Eilgang, Beschleunigung, Ecken).
- Mit Materialstand (W-012, materialstand): Was die Operationen davor schon weggenommen haben,
  fräst es nicht noch einmal. Die Lagen beginnen am höchsten Material, das es wegnehmen kann; je
  Lage fahren die Ringe nur, wo ihre Stirn solches Material trifft – eine Lage ohne fällt aus
  (Manuel, 2026-10-02: „wenn ich erst die Nut anklicke … und dann den Zapfen will, denke ich,
  dass er die Nut ebenfalls mit bearbeiten würde“). Der Eilgang hinab endet über dem höchsten
  Material unter der Stirn. Steht über allen Lagen überall noch das volle Rohteil, rechnet es
  wie ohne.

Gerechnet in x, y, z des Jobs (bahn.Punkt). Läuft ohne Oberfläche.
"""

import contextlib
import copy
import dataclasses
import hashlib
import math
from collections import OrderedDict
from dataclasses import dataclass, field

import numpy as np

from . import bahn as bn
from . import hoehenfeld as hf
from . import kontur_bahn as kb
from . import nut_bahn as nb
from . import uhren
from . import vierachs_bahn as vb
from . import vierachs_planbahn as vp
from .sprache import tr

SCHRITT = 0.5  # mm – das Raster und der Abstand der Stellen auf den Ringen
VORSCHAU_SCHRITT = 1.0  # mm – für die Vorschau im Assistenten
AUSTRITT_ANTEIL = 0.5  # vom Vorschub: so langsam beim Austritt aus dem Rohteil
VARIANTEN = ("rohteil", "morph", "inseln")  # die Ringe – auch die des 3D-Schruppens
STICHE = "stiche"  # Manuels Räumen (unten, _ringe_stiche) – nur das Räumen, nur als Vorgabe
ALLE_VARIANTEN = (*VARIANTEN, "adaptiv", STICHE)  # dazu FreeCADs Adaptiv-Kern (nur das Räumen)
# Ohne Vorgabe rechnen diese – „stiche“ nicht: Manuels Räumen (Spezifikation Strategien 14) ist
# am Testteil 20 % langsamer als adaptiv; Manuel, 2026-10-03: „wir lassen adaptiv“. Es bleibt
# als Wahl in der Eigenschaft „Variante“.
AUTOMATISCH = (*VARIANTEN, "adaptiv")
RINGE = "ringe"  # als Vorgabe: nur die Ringe, die schnellste von ihnen – ohne Blick auf die Last
ECKE_BOGEN = 45.0  # Grad – ab so viel Richtungswechsel nach rechts (Gleichlauf) die Eckenbögen
ECKE_BLICK = 2.0  # mm – so weit vor und nach der Ecke wird die Richtung gemessen
SICHEL_VOLL = 0.3  # Anteil der Sichel an einer Ecke, der noch Material sein muss für Eckenbögen
STICHE_ANFAHRT = 0.25  # × R: Bogen und Gerade der Anfahrt eines Stichs (mindestens ae)
ENG_BLICK = 2.0  # mm – so weit auseinander liegen die drei Stellen für den Radius eines Bogens
RUECKLAUF_ABSTAND = (
    2.0  # mm neben dem Rohteil läuft der Rücklauf außen herum (Eilgang, achsparallel)
)
STICHE_LUECKE = 2.0  # × R: so lange Lücken im Material fährt ein Stich im Vorschub durch
# Der Morph nimmt an seiner breitesten Stelle so viel Eingriff wie ein gerader Schnitt mit
# ae mal diesem Faktor – nicht mehr (Manuels ae ist die Grenze); anderswo weniger.
MORPH_EINGRIFF = 1.0
MORPH_SCHRITTE = 18  # Halbierungen bei der Suche nach dem nächsten Ring
# Ist der Abstand vom ersten Ring zur Insel ringsum so ungleich (kleinster ÷ größter), lohnt der
# Morph nicht: Wo der Spalt schmal ist, lägen die Ringe viel zu eng (die Platte mit dem Zapfen
# außerhalb der Mitte: 66 statt 33 min). Dann wird er gar nicht gerechnet.
MORPH_VERHAELTNIS = 0.4
# Kommt der Morph so oft nacheinander nicht voran (je ein Viertel weiter), endet er – dann nimmt
# der Ring an der Insel den Rest (sonst rechnete er an zwei Inseln fast endlos, P-2026-10-02-02).
MORPH_OHNE_FORTSCHRITT = 12


# Mit Materialstand: So viel muss über einer Lage stehen, damit es als Material zählt, und so viel
# Fläche davon braucht eine Lage – sonst gibt es auf ihr nichts zu tun (wie im 3D-Schruppen).
MATERIAL = 0.05  # mm
MINDESTFLAECHE = 2.0  # mm²
# Eine Lücke im Weggefrästen, so lang wie höchstens LUECKE Durchmesser (mindestens LUECKE_MIN), fährt
# der Ring im Vorschub durch, statt abzuheben und wieder einzufahren – das dauert länger (an Manuels
# Klotz, die Nut zuerst: 25 Ringe über der Nut, je zweimal einfahren, eine Minute mehr).
LUECKE = 2.0
LUECKE_MIN = 20.0  # mm
# So weit neben dem Material (mm) geht es hinab, wenn das Einfahren sonst über ihm begänne
# (_daneben_hinab): eine Zelle des Materialstands – näher daran lässt freiwege._rand den Eilgang
# nur bis über das Rohteil hinab, und der Rest ginge im Eintauchvorschub durch die Luft.
LUFT_DANEBEN = 0.5


class _KeinMorph(Exception):
    """Der Morph passt nicht zu dieser Fläche – die Variante entfällt."""


class _KeinAdaptiv(Exception):
    """Der Adaptiv-Kern passt nicht zu dieser Fläche (oder fehlt) – sie bekommt Ringe."""


# Die Variante „adaptiv“ (Spezifikation Strategien 12.1, Frage 6, und 13.5, T5): FreeCADs
# Adaptiv-Kern (area.Adaptive2d) hält den Eingriff – er rückt je Bahn um ADAPTIV_SCHRITT · ae,
# gemessen bleibt die Last damit unter bahn.LAST_DAUERND.
ADAPTIV_SCHRITT = 0.9  # × ae
# So fein rechnet der Kern (mm). Mit 0,1 griff er am Anfang einer Bahn an einer Wand kurz bis
# 2,4 ae; mit 0,05 bleibt er an Manuels Testteil unter 1,9 (0,5 mm über 1,7) und ist nicht langsamer.
ADAPTIV_GENAU = 0.05
ADAPTIV_GENAU_VORSCHAU = (
    0.1  # … in der Vorschau des Assistenten (gröberes Raster): doppelt so schnell
)
ADAPTIV_HALTEN = 3.0  # × D – so weit fährt er unten durchs Freie, statt abzuheben
ADAPTIV_HELIX = 0.8  # × R – der Radius der Helix ins Volle (unter R: in der Mitte bleibt nichts)
ADAPTIV_HELIX_ENG = 0.5  # × R – die Helix, wenn die mit ADAPTIV_HELIX nicht in die Tasche passt
ADAPTIV_ENGER = (0.7, 0.5)  # × ADAPTIV_SCHRITT, wo er eng arbeitet und die Last nicht hält
ADAPTIV_ECKEN = 0.02  # mm – so genau folgen die Vielecke für den Kern den Höhenlinien
RUECKWEG = 3.0  # × Vorschub: so schnell unten durchs Freie (G1, wie nut_bahn.RUECKWEG)
# Der Kern rechnet bei gleicher Eingabe nicht jedes Mal dieselbe Bahn (an Manuels Platte 33,3 …
# 33,7 min). Damit dieselbe Rechnung in einer Sitzung dieselbe Bahn gibt – die Vorschau, das
# Anlegen, das Nachrechnen –, bleiben seine letzten Ergebnisse je Eingabe gemerkt. Je Fläche sind
# es bis zu vier (die Helix kleiner, enger gerechnet): Mit 12 verdrängte „Rest räumen“ am Testteil
# die des Räumens, und „adaptiv_frei“ rechnete eine andere Bahn als die Vorschau davor.
# Jeder Nebenrechner hat seinen eigenen Merker: Was er vom Hauptprozess bekam oder selbst rechnete,
# behält er (_adaptiv_mitschreiben), auch wenn der Hauptprozess es verdrängt oder geleert hat –
# was er davon nimmt, kommt mit seiner Bahn in den Merker hier zurück, die Bahn bleibt so in sich
# gleich. Wer zum Vergleich „ohne Merker“ rechnen will, leert _ADAPTIV und beendet die Arbeiter
# (nebenrechner.pool().beenden()).
ADAPTIV_GEMERKT = 48
_ADAPTIV = OrderedDict()  # Prüfsumme der Eingabe → [(Start, Mitte der Helix, Stücke)]
# Was ein Nebenrechner für das Räumen lädt (nebenrechner.vorwaermen, die Assistenten beim
# Öffnen): raeumen_bahn und, was es erst beim Rechnen holt – materialstand und restmaterial (für
# last() und den Materialstand; sie bringen den Job und die CAM-Werkzeuge mit), ringgrenze (der
# genaue Ring an der Wand, _Nachpruefen). Ohne sie lud der Arbeiter das beim ersten Auftrag: mit
# nur raeumen_bahn vorgewärmt feiner() an der engen Nut 0,33 statt 0,16 s. Im Assistenten
# „Bearbeitung“ brachte bearbeitung_vorschau das meiste schon mit – test_raeumen_verteilt hält
# fest, dass ein vorgewärmter Arbeiter nichts mehr nachlädt. Der 4-Achs-Assistent wärmt sie mit
# Absicht nicht vor: Sein erster Stich der Planbahn wartet einmal 0,09 s (0,23 statt 0,14 s), jeder
# Arbeiter belegte sonst 34 MB mehr (151 statt 117 MB).
NEBENRECHNER_MODULE = ("raeumen_bahn", "materialstand", "restmaterial", "ringgrenze")
_BENUTZT = None  # {Schlüssel: Gebiete}, die ein Lauf brauchte (adaptiv_benutzt_beginnen)
# Anteil der Stirn, der auf dem Weg durchs Freie Rohteil treffen darf – nur das Rauschen des
# Rasters. Bis 0.350.4 waren es 2 %: Mit FreeCADs altem Adaptiv-Kern traf kein Weg je etwas, mit dem
# neuen (Clipper2, Wochen-Build 2026.11.11) nahmen die Wege an Manuels Platte damit 85 mm³ im
# Freivorschub mit (test_pruefstand). Mit 0,5 % nichts mehr; in 1.1.4 und im alten Wochen-Build
# bleiben die Bahnen, wie sie waren (mit 0 hob 1.1.4 an einer Tasche zweimal mehr ab).
FREI_ZULAESSIG = 0.005
# Die Last einer Bahn (last): der Querschnitt, den der Fräser je mm Weg abträgt, durch
# ae · Lagentiefe – über LAST_FENSTER mm gemittelt, in Stücken von LAST_SEHNE; LAST_SPIEL: so
# viel misst das Raster zu viel.
LAST_FENSTER = 3.0  # mm
LAST_SEHNE = 1.0  # mm
LAST_SPIEL = 1.06
NAEHE_STUECK = 256  # Stellen auf einmal (_Naehe): was schon nah ist, fragt die nächsten nicht mehr
# Die Last auf den Nebenrechnern (_last_messen): Was ein Stück der Bahn abträgt, hängt nur vom
# Material vor ihm ab – und das Minimum je Zelle nicht von der Reihenfolge, in der die Stücke davor
# abgefahren werden. So trägt erst jeder Abschnitt einer Bahn für sich ab (auf einmal), dann misst
# je Auftrag ein Nebenrechner einen Abschnitt im Stand vor ihm, Stück für Stück; das Fenster bildet
# nur noch die Mittel – dieselben Zahlen wie nacheinander. Bis 0.384.0 maß das Fenster die Varianten
# nacheinander auf einem Kern: am Testteil (Ø 12, drei Höhen) 6,3 s von 7,3 s planen, an der Platte
# 200 × 200 17,5 von 19,3 s (je Stück etwa 70 µs; die ganze Bahn auf einmal abgefahren 0,15 s).
LAST_VERTEILT = True  # abschaltbar zum Vergleich
LAST_VERTEILT_AB = 2000  # gemessene Stücke (etwa 0,14 s hier) – darunter misst es hier
LAST_JE_AUFTRAG = 300  # gemessene Stücke – mindestens so viele je Auftrag
LAST_AUFTRAEGE_JE_ARBEITER = 2  # wer früher fertig ist, nimmt den nächsten
# Hält keine Bahn die Last – auch feiner gerechnet nicht –, senkt planen den Vorschub in den
# Sätzen, wo sie sie sprengt (_gebremst): bis auf LAST_DAUERND, höchstens auf LAST_LANGSAMER.
LAST_LANGSAMER = 0.3  # × Vorschub


GLEICH = vb.GLEICH
_WINZIG = 1e-9
# Ab so vielen Knoten rechnet _hoehenlinien im Rechenkern (über den Dauerläufer, ~0,3 ms je Frage).
KERN_AB_KNOTEN = 400
# Ab so vielen Stücken wertet _last_auswerten im Rechenkern aus (Rechnung 25): Eine Frage an den
# Dauerläufer kostet rund 0,1 ms, ein Stück hier 3 µs.
KERN_AB_LASTSTUECKE = 200
# Ab so vielen Stellen zählt der Rechenkern, was unter der Stirn noch steht (_Feld.ungeschnitten,
# Rechnung 26). Gemessen 2026-12-11 (Stempel 13 … 41 Zellen breit, Felder 26 569 … 363 609 Zellen):
# Die Schleife in Python kostet 0,010–0,027 ms und 3,3 µs je Stelle, der Kern 0,055 ms, 0,05 µs je
# Stelle und 1,7 µs je 1000 Zellen des Ausschnitts, der hingeht. Schnittpunkt bei 13 Stellen
# nebeneinander (ein Ein- oder Ausfahren – das bleibt in Python), bei verstreuten Stellen bei einer
# je 1900 Zellen Ausschnitt; die Schwellen mit Faktor 3 darüber. 200 Stellen: 10-mal, 2000: 30- bis
# 45-mal schneller.
KERN_AB_STEMPELSTELLEN = 40
# Masken aufweiten (_Feld.aufweiten, schruppen3d_bahn._Aufweiten) ohne FFT: dieselbe Maske, in
# ganzen Zahlen gerechnet (_aufgeweitet). Der Schalter ist für den Vergleich da – an ganzen
# Prüfdateien jede Maske doppelt gerechnet (2026-12-12), keine einzige Zelle anders.
AUFWEITEN_OHNE_FFT = True
# _Feld.abstand_zu ab so vielen Summen (Zeilen × Spalten × Spalten) im Rechenkern (Rechnung 27,
# kern.linien_kleinstes) – wie ringgrenze.KERN_AB_SUMMEN.
KERN_AB_ABSTAND_SUMMEN = 100_000
# _vereinfacht ab so vielen Punkten im Rechenkern (Rechnung 28, kern.punkte_vereinfachen).
# Gemessen 2026-12-12 an 9397 Linien aus vier Prüfdateien: Eine Frage kostet 0,03 ms, Python bis
# 24 Punkte ebenso viel, bei 33–64 Punkten 0,05 ms, bei 129–256 0,32 ms, darüber 1,1 ms und mehr.
KERN_AB_ECKEN = 32
KERN_STEMPEL_ZELLEN_JE_STELLE = 600
# Ab so vielen Stellen setzt der Rechenkern den Stempel der Stirn ins Feld „schon gefahren“
# (_Feld.merke, Rechnung 34) – gemessen wie KERN_AB_STEMPELSTELLEN, siehe dort; der Ausschnitt geht
# hier hin und zurück, deshalb höchstens KERN_MERKE_ZELLEN_JE_STELLE Zellen je Stelle.
KERN_AB_MERKSTELLEN = 40
KERN_MERKE_ZELLEN_JE_STELLE = 300
# Die Suche nach einem Eingang auf einem ganzen Ring (_eingang_irgendwo) fragt mit Kern so viele
# Stellen des Rings auf einmal – erst wenige (meist passt schon eine der nächsten), dann je Frage
# doppelt so viele.
EINGANG_JE_FRAGE = (8, 256)
# Ob _wege_gesammelt (numpy) hier dieselben Bytes baut wie _wege_einzeln – beim ersten Gebrauch
# an echten Stellen verglichen (None: noch nicht); falsch hieße: weiter Weg für Weg.
_wege_gleich = None
# Der genaue Ring an der Wand einer Tasche auch, wo der aus dem Raster eine spitze Ecke abschneidet
# (_genau, _Nachpruefen) – abschaltbar zum Vergleich. An Manuels Testteil lag der Ring aus dem
# Raster in der dreieckigen Tasche (Ecken 60°) 0,72 … 1,19 mm vor der Wand statt 0,3.
GENAU_ECKE = True
# Nachgerechnet wird der genaue Ring mit einem Fräser, der um die Toleranz des Netzes und dieses
# Maß kleiner ist als Radius + Aufmaß: An der eigenen Wand hält er (das Netz liegt höchstens um
# seine Toleranz neben ihr), ein Hindernis, das mehr als diese 0,04 mm ins Aufmaß ragt, nicht.
GENAU_WENIGER = 0.02  # mm
GENAU_PRUEFEN = 0.2  # mm – so dicht (wie ringgrenze.PRUEFEN)
# Nur nahe einer spitzen Ecke (_genau, (c)): Wo der genaue Ring weiter als 1,25 mm vom Ring aus
# dem Raster liegt, höchstens so viele 1,25 mm ÷ sin(halber Eckwinkel) von einer scharfen Ecke des
# genauen Rings entfernt. Gemessen (Zweifler-Fälle, 13.11.): Ecken 20 … 70° und die Tasche in der
# Insel bis 0,41; eine Nut 6,7 bzw. 7,2 breit (2 R + 2 · Aufmaß + 0,1 bzw. 0,6) 4,4, der Spalt
# 7,0 zwischen Insel und Wand 2,3 – dort schnitt der genaue Ring 7 … 9 mm in voller Breite.
GENAU_ECKE_MASS = 1.0
# Als Ecke zählt dabei nur eine Ecke der Tasche: Der Ring knickt dort in seinem Umlaufsinn, der
# Eckwinkel ist höchstens 100°, und die nächste solche Ecke liegt weiter weg als 0,35 · Radius.
# Das Ende einer Nut, kaum breiter als der Fräser, sind zwei Knicke dicht beieinander – sie zählen
# nicht: Bis dahin gab eine kurze Nut (6,9 breit, 3,5 lang) den genauen Ring frei, er schnitt
# 2,6 mm in voller Breite, drei solche Nuten 7,75 mm (Zweifler, zweite Runde, 13.11.).
GENAU_ECKWINKEL = math.radians(100.0)
GENAU_ECKE_ALLEIN = 0.35  # × Radius
_KNICK = math.radians(10.0)  # ab so viel Knick zählt eine Stelle des genauen Rings als Ecke
# … und dort vor der Stirn höchstens so viel ungeschnittenes Rohteil (Anteil der Stirn, nach dem
# Ring aus dem Raster; _Nachpruefen.material_vorn): Ecken 20° 0,62, 40° 0,43, 60° 0,33; in Nut
# und Spalt 1,0 (die Stirn ganz im Vollen).
GENAU_MATERIAL = 0.75


@dataclass(frozen=True)
class Raeumwerte:
    """Was das Räumen braucht; Längen in mm, z nach oben im Job."""

    form: object  # fraeserform.Form des Fräsers – mit ebener Stirn
    zustellung: float  # ap: höchstens so tief je Lage
    zeilenabstand: float  # ae: so weit rücken die Ringe – höchstens der Radius
    aufmass: float  # bleibt an Wänden und Inseln stehen
    oben: float  # z, wo die Lagen beginnen (das Rohteil)
    sicher: float  # z für den Eilgang über allem
    rohteil: tuple  # (x_von, x_bis, y_von, y_bis) des Rohteils von oben
    aufmass_boden: float = 0.0  # bleibt auf der Fläche stehen (0: fertig)
    gleichlauf: bool = True  # das Material rechts der Fahrtrichtung; sonst links (Gegenlauf)
    # „rohteil“, „morph“, „inseln“, „adaptiv“ – oder „ringe“ (RINGE): die schnellste der Ringe;
    # None: alle rechnen, die schnellste, die die Last hält.
    variante: str = None
    # In einer Tasche mit „morph“ die Morph-Spirale (_ringe_morph_tasche): Helix um die Mitte,
    # dann von innen bis an die Wand – im Wettbewerb mit den Ringen (Frage 2, B; Manuel,
    # 2026-10-25: „in einer helix soweit es geht … dann mit morphkreisen von da aus rauskaut“).
    morph_tasche: bool = True
    einfahrradius: float = None  # der Viertelkreis hinein und heraus; None: der Vorschlag
    schneidenlaenge: float = 0.0  # 0: unbekannt – sonst höchstens so tief je Lage
    sicherheit: float = vb.SICHERHEIT  # so weit über dem Material endet der Eilgang hinab
    eintauchwinkel: float = vb.EINTAUCHWINKEL  # Grad, für die Rampe ins Material
    austritt: float = AUSTRITT_ANTEIL
    vorschub: float = 0.0  # mm/min – für die Zeit; 0: 1000
    eintauchen: float = 0.0  # mm/min senkrecht; 0: wie der Vorschub
    freivorschub: float = 0.0  # mm/min im Freien; 0: wie bisher RUECKWEG × Vorschub
    # Die Maschine des Jobs (maschinenspeicher.dynamik_des_jobs; Frage 13): Eilgang (mm/min) und
    # Beschleunigung (mm/s²) für die Zeit, nach der die Variante fällt; 0: die Vorgaben.
    eilgang: float = 0.0
    beschleunigung: float = 0.0
    # Wo die Ringe die Last nicht hielten ((x, y) …): Dort kommen zwischen zwei Ringe Teilstücke,
    # `teilung` Schritte statt einem (_ringe_um_inseln; planen misst und teilt bei Bedarf).
    verdichten: tuple = ()
    teilung: int = 1
    # Wo der Adaptiv-Kern eng arbeitet (_Stand.eng) und die Last nicht hält: × ADAPTIV_SCHRITT
    # (planen misst und rechnet bei Bedarf enger).
    adaptiv_enger: float = 1.0
    # Nur über den gewählten Flächen räumen: {Fläche: [Schleife [(x, y) …] …]} – ihr Umriss von
    # oben (raeumen.umrisse). None: wie bisher, vom Rand des Rohteils her (_flaeche).
    nur_ueber: dict = None
    # Enge Gebiete einem kleineren Fräser lassen (_eng_von_aussen; Manuel, 2026-10-18: „wenn …
    # man von ausen einfahren kann mit einem fräser der klein genug ist kann man das von ausen
    # rausarbeiten“ – und zum C-Ring „Ja, dort der kleinere“): Was die Mitte nur durch eine
    # Engstelle schmaler als 2 D erreicht, bleibt aus und steht in `ausgelassen`.
    eng_lassen: bool = False
    # „Rest räumen“ nach einem Räumen mit eng_lassen: nur, was der größere Fräser (dieser Radius)
    # dort als eng ausließ – sonst führe es auch um alles, was er schon geräumt hat (am C-Ring aus
    # der Platte einmal um den Mantel, wo im Raster ein Hauch stand). 0: alles.
    nur_eng: float = 0.0
    # Je Fläche ein eigener Rest am Boden statt `aufmass_boden`: ((Fläche, mm) …) – der Grund einer
    # Dichtnut, die danach gehobelt wird (Spezifikation Strategien 13.10; hobeln.REST 0,2), bleibt
    # so hoch stehen, die anderen Böden kommen auf Maß. Leer: wie bisher.
    boden_rest: tuple = ()


def aufmass_boden_von(w, name):
    """Was auf der Fläche `name` stehen bleibt: ihr Rest aus `w.boden_rest`, sonst das Aufmaß am
    Boden (nie unter 0)."""
    for flaeche, rest in w.boden_rest or ():
        if flaeche == name:
            return max(float(rest), 0.0)
    return max(w.aufmass_boden, 0.0)


@dataclass
class Raeumbahn:
    """Ergebnis von planen()."""

    punkte: list  # [bahn.Punkt], der erste ist der Start (Eilgang, oben)
    flaechen: int  # so viele Flächen geräumt
    lagen: int  # Lagen, über alle Flächen
    ringe: int  # Ringe, über alle Flächen und Lagen
    laeufe: int  # Läufe (ein Ring kann in mehreren Läufen gefahren werden)
    z_min: float  # die tiefste Spitze (mm)
    laenge: float  # mm im Vorschub
    zeit: float  # Minuten (bahn.zeit)
    variante: str  # die gerechnete Variante („rohteil“, „morph“, „inseln“, „adaptiv“)
    zeiten: dict = field(default_factory=dict)  # Minuten je gerechneter Variante
    rampen: int = 0  # Läufe über die Rampe ins Material
    einfahrten: int = 0  # Läufe, die im Freien eintauchten und tangential oder quer hineinfuhren
    anschluesse: int = 0  # Läufe, die an den vorigen anschlossen (die Spirale)
    rampen_bei: list = field(default_factory=list)  # je Rampe: (Ring, Zahl der Stellen)
    nachgeholt: int = 0  # Anfangsstücke, die nach den Ringen um die Insel nachkamen
    # Mit Materialstand (W-012): was über den Flächen noch steht und was die Operationen davor
    # dort schon weggenommen haben (mm³), und welche das waren.
    noch: float = 0.0
    weg: float = 0.0
    davor: list = field(default_factory=list)
    # Die Böden von Taschen („Face26“ …), in die der Fräser nicht passt: Dort steht noch
    # Material, aber kein Ring hat Platz – sie bleiben stehen (ein kleinerer Fräser).
    ausgelassen: list = field(default_factory=list)
    # Varianten, die die Last nicht halten: {Variante: größte Last in ae} (bahn.LAST_KURZ,
    # bahn.LAST_DAUERND) – die schneller gewesen wären; hält keine, steht die gewählte dabei.
    ueberlastet: dict = field(default_factory=dict)
    tiefen: dict = field(default_factory=dict)  # {z der Lage: so tief schneidet sie} – für last()
    haelt: bool = True  # die gewählte Variante hält die Last (False: keine hält sie)
    breit: dict = field(default_factory=dict)  # {z einer dünnen Lage: ihr ae} (bahn.DUENN)
    ecken: int = 0  # Ecken mit Eckenbögen (Manuels Räumen, _ringe_stiche)
    verdichtet: int = 1  # so viele Schritte zwischen zwei Ringen, wo die Last es verlangte
    gebremst: int = 0  # Sätze mit gesenktem Vorschub, wo sonst nichts die Last hielt
    # Wo es ins Volle eintaucht (Helix oder Rampe): [(x, y, z der Lage)] – dort lässt sich
    # vorbohren (raeumen.vorbohr_stellen; Manuel, 2026-10-25, Frage 4).
    eintauchen: list = field(default_factory=list)


# --- Das Raster: Hüllfläche, Rohteil, Freies ---------------------------------------------------


def _scheibe_zeilen(scheibe):
    """Die Scheibe ((2m + 1)², wahr = gehört dazu) als Zeilen für _aufgeweitet: eine Liste
    (halbe Breite w, Versätze di der Zeilen mit dieser Breite) – oder None, wenn sie nicht aus
    Zeilen besteht, die je ein Stück symmetrisch um die Mitte sind (dann bleibt die FFT)."""
    scheibe = np.asarray(scheibe, dtype=bool)
    m = (len(scheibe) - 1) // 2
    breite = scheibe.sum(axis=1)
    halb = (breite - 1) // 2
    probe = np.abs(np.arange(-m, m + 1))[None, :] <= halb[:, None]
    if scheibe.shape != (2 * m + 1, 2 * m + 1) or not np.array_equal(probe, scheibe):
        return None
    zeilen = np.flatnonzero(breite)
    return [
        (int(w), [int(d) for d in zeilen[halb[zeilen] == w] - m]) for w in np.unique(halb[zeilen])
    ]


def _aufgeweitet(maske, zeilen):
    """Die Maske (bool) um die Scheibe `zeilen` (_scheibe_zeilen) weiter: wahr, wo die Scheibe um
    den Knoten etwas Wahres trifft – genau das, was die Faltung über die FFT mit „> 0,5“ sagt
    (dort wird gezählt, hier nur gefragt, ob es eins gibt), ohne Gleitkommazahlen: je Zeile der
    Abstand zum nächsten Wahren längs der Zeile, dann je Zeile der Scheibe ein Vergleich mit ihrer
    halben Breite. Gemessen 2026-12-12 mit FreeCADs numpy: 0,17 statt 0,63 ms (121², Ø 12 im
    Raster 0,5), 0,28 statt 1,65 ms (200 × 130 – die FFT ist an ungünstigen Größen langsam)."""
    nx, ny = maske.shape
    aus = np.zeros((nx, ny), dtype=bool)
    if not maske.any():
        return aus
    j = np.arange(ny, dtype=np.int64)
    fern = 4 * (ny + 1)
    links = np.maximum.accumulate(np.where(maske, j, -fern), axis=1)
    rechts = np.minimum.accumulate(np.where(maske, j, fern)[:, ::-1], axis=1)[:, ::-1]
    naechstes = np.minimum(j - links, rechts - j)
    for w, versaetze in zeilen:
        nah = naechstes <= w
        for d in versaetze:
            if d >= nx or -d >= nx:
                continue
            if d >= 0:
                aus[d:] |= nah[: nx - d]
            else:
                aus[: nx + d] |= nah[-d:]
    return aus


class _Feld:
    """Das Raster über dem Bereich: die Hüllfläche (so tief darf die Spitze), ob der Fräser das
    Rohteil berührt, und – je Lage – wo er schon war (`frei`)."""

    def __init__(
        self, netz, geformt, zugabe, r, x0, x1, y0, y1, schritt, rohteil, rand_eng, roh=None
    ):
        self.schritt = float(schritt)
        self.zugabe = zugabe
        self.r = r
        self.x0 = x0 - schritt
        self.y0 = y0 - schritt
        self.nx = max(3, int(math.ceil((x1 - self.x0) / schritt)) + 2)
        self.ny = max(3, int(math.ceil((y1 - self.y0) / schritt)) + 2)
        self.xs = self.x0 + schritt * np.arange(self.nx)
        self.ys = self.y0 + schritt * np.arange(self.ny)
        if roh is not None and roh.shape == (self.nx, self.ny):
            self.roh = roh  # schon gerechnet (eine andere Variante derselben Fläche)
        elif len(netz.dreiecke):
            self.roh = hf.je_zeile(netz, geformt, self.ys, self.x0, schritt, self.nx, True)
        else:
            self.roh = np.full((self.nx, self.ny), hf.KEIN_TREFFER)
        gx, gy = np.meshgrid(self.xs, self.ys, indexing="ij")
        self.tiefe = _rohteil_tiefe(gx, gy, rohteil)  # so tief liegt die Zelle im Rohteil
        self.beruehrt = kb._im_rohteil(gx, gy, rohteil, r)  # die Stirn trifft das Rohteil
        # Die Mitte höchstens `rand_eng` außerhalb des Rohteils – für die Ringe des Feldes, die
        # sonst bis R in die Luft schnitten.
        self.eng = kb._im_rohteil(gx, gy, rohteil, rand_eng)
        self.frei = np.zeros((self.nx, self.ny), dtype=bool)
        x0r, x1r, y0r, y1r = rohteil
        self.rohteil_zellen = (gx >= x0r) & (gx <= x1r) & (gy >= y0r) & (gy <= y1r)
        m = int(math.ceil((r - 0.01) / schritt))
        dx = np.arange(-m, m + 1)[:, None] * schritt
        dy = np.arange(-m, m + 1)[None, :] * schritt
        self._stempel = (dx * dx + dy * dy) <= (r - 0.01) ** 2
        self._m = m
        self._kern = None  # die Scheibe im Frequenzraum, für eingriff()
        self._ganz = (self.beruehrt, self.eng, self.rohteil_zellen)  # das ganze Rohteil
        self.mit_material = False  # gerade mit Materialstand (material_setzen)
        self._scheiben = {}  # je Radius die Scheibe im Frequenzraum, für aufweiten()
        self._scheiben_zeilen = {}  # je Radius die Scheibe in Zeilen (_scheibe_zeilen)
        # In einer Tasche: nur die Knoten in ihrer Kontur (_flaeche) – sonst dürfte die Spitze
        # überall hin, wo das Teil tiefer liegt als ihr Boden.
        self.nur = None
        # Mit Materialstand zählt `tiefe` vom Rand dessen, was noch steht (_tiefe_vom_material).
        self._tiefe_rohteil = self.tiefe
        self.vom_material = False
        # Die genaue Grenze der Lage (ringgrenze.Grenze, nur im 3D-Schruppen): Dann ist D der
        # Abstand zu ihr, der Ring an der Wand kommt von ihr, die davor sind in Bögen gefasst.
        self.grenze = None
        self._streng = None  # (Aufmaß, ringgrenze.Nachrechner) für _Nachpruefen

    def zellen(self, x, y):
        """(i, j) der Zellen, in denen (x, y) liegen – auf das Raster begrenzt."""
        i = np.clip(np.rint((np.asarray(x, dtype=float) - self.x0) / self.schritt), 0, self.nx - 1)
        j = np.clip(np.rint((np.asarray(y, dtype=float) - self.y0) / self.schritt), 0, self.ny - 1)
        return i.astype(int), j.astype(int)

    def im_raster(self, x, y):
        x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
        return (x >= self.xs[0]) & (x <= self.xs[-1]) & (y >= self.ys[0]) & (y <= self.ys[-1])

    def erlaubt_feld(self, lage, ziel):
        """(nx, ny): darf die Spitze auf der Lage in die Zelle? Nicht, wo die Hüllfläche höher
        liegt – es sei denn, nichts steht höher als das Ziel (die Fläche selbst) –, und in einer
        Tasche nur in ihrer Kontur (`nur`)."""
        erlaubt = (self.roh + self.zugabe <= lage + GLEICH) | (self.roh <= ziel + GLEICH)
        return erlaubt if self.nur is None else erlaubt & self.nur

    def bei(self, feld, x, y):
        """Der Wert des Feldes an (x, y) – der strengste der vier Nachbarn bei Wahrheitswerten
        (alle müssen), sonst der nächste Knoten."""
        fx = (np.asarray(x, dtype=float) - self.x0) / self.schritt
        fy = (np.asarray(y, dtype=float) - self.y0) / self.schritt
        i0 = np.clip(np.floor(fx).astype(int), 0, self.nx - 1)
        j0 = np.clip(np.floor(fy).astype(int), 0, self.ny - 1)
        i1 = np.minimum(i0 + 1, self.nx - 1)
        j1 = np.minimum(j0 + 1, self.ny - 1)
        if feld.dtype == bool:
            return feld[i0, j0] & feld[i1, j0] & feld[i0, j1] & feld[i1, j1]
        return feld[
            np.clip(np.rint(fx).astype(int), 0, self.nx - 1),
            np.clip(np.rint(fy).astype(int), 0, self.ny - 1),
        ]

    def ungeschnitten(self, x, y):
        """Je Stelle der Anteil der Stirn, unter dem noch ungeschnittenes Rohteil liegt (0 … 1)."""
        i, j = self.zellen(x, y)
        m = self._m
        zahl = float(self._stempel.sum())
        if len(i) >= KERN_AB_STEMPELSTELLEN:
            gezaehlt = self._ungeschnitten_im_kern(i, j)
            if gezaehlt is not None:
                return gezaehlt / zahl
        roh = self.rohteil_zellen & ~self.frei
        ergebnis = np.zeros(len(i))
        for k, (ci, cj) in enumerate(zip(i, j, strict=True)):
            i0, j0 = ci - m, cj - m
            a0, b0 = max(i0, 0), max(j0, 0)
            a1, b1 = min(i0 + 2 * m + 1, self.nx), min(j0 + 2 * m + 1, self.ny)
            if a1 <= a0 or b1 <= b0:
                continue
            fenster = roh[a0:a1, b0:b1] & self._stempel[a0 - i0 : a1 - i0, b0 - j0 : b1 - j0]
            ergebnis[k] = fenster.sum() / zahl
        return ergebnis

    def _ungeschnitten_im_kern(self, i, j):
        """Je Zelle (i, j) die Zahl der ungeschnittenen Rohteil-Zellen unter dem Stempel – im
        Rechenkern (Rechnung 26), None ohne ihn. Hin geht nur der Ausschnitt um die Stellen, nicht
        das Feld: `frei` und `rohteil_zellen` ändern sich laufend und an vielen Stellen (merke,
        Materialstand, die Runden des 3D-Schruppens) – ein im Kern abgelegtes Feld müsste jede
        davon nachführen, der Ausschnitt ist immer der Stand von jetzt. Ganze Zahlen: Die
        Teilung durch die Zellen des Stempels macht der Aufrufer wie die Schleife, Bit für Bit."""
        from . import kern

        if not kern.bereit():
            return None
        m = self._m
        a0, a1 = max(int(i.min()) - m, 0), min(int(i.max()) + m + 1, self.nx)
        b0, b1 = max(int(j.min()) - m, 0), min(int(j.max()) + m + 1, self.ny)
        if (a1 - a0) * (b1 - b0) > KERN_STEMPEL_ZELLEN_JE_STELLE * len(i):
            return (
                None  # wenige Stellen weit verstreut: der Ausschnitt kostet mehr als die Schleife
            )
        roh = self.rohteil_zellen[a0:a1, b0:b1] & ~self.frei[a0:a1, b0:b1]
        return kern.stempel_zaehlen(roh, self._stempel, i - a0, j - b0)

    def eingriff(self):
        """(nx, ny): je Zelle der Anteil der Stirn über ungeschnittenem Rohteil, wenn die Mitte
        dort steht – wie ungeschnitten(), für alle Zellen auf einmal (Faltung mit der Scheibe
        über die FFT)."""
        m = self._m
        groesse = (self.nx + 2 * m + 1, self.ny + 2 * m + 1)
        if self._kern is None:
            kern = np.zeros(groesse)
            kern[: 2 * m + 1, : 2 * m + 1] = self._stempel
            self._kern = np.fft.rfft2(kern)
        roh = np.zeros(groesse)
        roh[: self.nx, : self.ny] = self.rohteil_zellen & ~self.frei
        gefaltet = np.fft.irfft2(np.fft.rfft2(roh) * self._kern, s=groesse)
        return gefaltet[m : m + self.nx, m : m + self.ny] / float(self._stempel.sum())

    def aufweiten(self, maske, radius):
        """Die Maske um `radius` weiter: wahr, wo eine Scheibe mit dem Radius um den Knoten
        etwas Wahres trifft – gezählt in ganzen Zahlen (_aufgeweitet); die Faltung über die FFT
        (je Radius die Scheibe einmal) bleibt für Masken, die keine Wahrheitswerte sind."""
        if radius <= 0:
            return maske.copy()
        m = max(0, int(math.ceil(radius / self.schritt)))
        groesse = (self.nx + 2 * m + 1, self.ny + 2 * m + 1)
        schluessel = (m, round(radius, 6))
        if schluessel not in self._scheiben_zeilen:
            d = np.arange(-m, m + 1) * self.schritt
            self._scheiben_zeilen[schluessel] = _scheibe_zeilen(
                (d[:, None] ** 2 + d[None, :] ** 2) <= radius**2
            )
        zeilen = self._scheiben_zeilen[schluessel]
        if AUFWEITEN_OHNE_FFT and zeilen is not None and maske.dtype == bool:
            return _aufgeweitet(maske, zeilen)
        kern = self._scheiben.get(schluessel)
        if kern is None:
            d = np.arange(-m, m + 1) * self.schritt
            scheibe = np.zeros(groesse)
            scheibe[: 2 * m + 1, : 2 * m + 1] = (d[:, None] ** 2 + d[None, :] ** 2) <= radius**2
            kern = self._scheiben[schluessel] = np.fft.rfft2(scheibe)
        werte = np.zeros(groesse)
        werte[: self.nx, : self.ny] = maske
        gefaltet = np.fft.irfft2(np.fft.rfft2(werte) * kern, s=groesse)
        return gefaltet[m : m + self.nx, m : m + self.ny] > 0.5

    def trifft_scheibe(self, maske, radius, i, j):
        """Trifft eine Scheibe mit dem Radius um eine der Zellen (i, j) etwas Wahres der Maske –
        dasselbe wie aufweiten(maske, radius)[i, j].any(), ohne die ganze Maske aufzuweiten: je
        Zeile der Scheibe die Zahl der Wahren in ihrem Stück, aus den Summen längs der Zeilen.
        Für wenige Stellen (die Proben eines Rings, _Lage._schneidet: je Ring eine Frage, am
        3D-Schruppen 3248 Fragen)."""
        i, j = np.atleast_1d(i), np.atleast_1d(j)
        schluessel = (max(0, int(math.ceil(radius / self.schritt))), round(radius, 6))
        zeilen = self._scheiben_zeilen.get(schluessel) if radius > 0 else None
        if (
            not AUFWEITEN_OHNE_FFT
            or zeilen is None
            or maske.dtype != bool
            or len(i) * (2 * schluessel[0] + 1) > self.nx * self.ny
        ):
            # Auch beim ersten Mal je Radius: aufweiten legt die Zeilen der Scheibe an.
            return bool(self.aufweiten(maske, radius)[i, j].any())
        if not len(i):
            return False
        summen = np.zeros((self.nx, self.ny + 1), dtype=np.int64)
        np.cumsum(maske, axis=1, out=summen[:, 1:])
        for w, versaetze in zeilen:
            von = np.clip(j - w, 0, self.ny)
            bis = np.clip(j + w + 1, 0, self.ny)
            for d in versaetze:
                zeile = i + d
                drin = (zeile >= 0) & (zeile < self.nx)
                if not drin.any():
                    continue
                z = zeile[drin]
                if (summen[z, bis[drin]] > summen[z, von[drin]]).any():
                    return True
        return False

    def material_setzen(self, hoehe, naechste, lage, erlaubt):
        """Mit Materialstand (W-012), je Lage: Rohteil ist nur noch, was über der Lage steht
        (`hoehe`: so hoch steht es je Knoten); die Ringe fahren nur, wo ihre Stirn davon trifft,
        was sie hier wegnehmen kann (`naechste`: die Höhe der nächsten Zelle des Materialstands
        – eine Zelle weniger weit als die Stirn vom Erlaubten, wie im 3D-Schruppen: Der Rand am
        Gesperrten, den eine Operation davor stehen ließ, zählt nicht jede Lage). Gibt zurück, ob
        es auf der Lage etwas zu tun gibt."""
        beruehrt, eng, rohteil = self._ganz
        abtragbar = rohteil & (naechste > lage + MATERIAL)
        abtragbar &= self.aufweiten(erlaubt, self.r - self.schritt - 0.01)
        if abtragbar.sum() * self.schritt * self.schritt < MINDESTFLAECHE:
            return False
        um = self.aufweiten(abtragbar, self.r)
        self.rohteil_zellen = rohteil & (hoehe > lage + MATERIAL)
        self.beruehrt = beruehrt & um
        self.eng = eng & um
        self.mit_material = True
        self._tiefe_vom_material()
        return True

    def _tiefe_vom_material(self):
        """Mit Materialstand beginnen die Ringe vom Rohteil her am Rand dessen, was noch steht
        (Spezifikation Strategien 13.5, T1): `tiefe` ist dann außerhalb davon der Abstand zu
        ihm, negativ – wie am Rand des Rohteils. An Manuels Testteil steht nach dem Räumen um die
        Insel über ihr noch ein Klotz mit ihrem Umriss; die Ringe der nächsten Fläche legen sich
        um ihn, statt als Rechtecke des Rohteils durch die Luft zu laufen. Als außen gilt nur,
        wohin der Fräser vom Rand her durch die Luft kommt: Ein Loch im Material (eine Nut, die
        schon gefräst ist) beginnt keine Ringe, die Ringe von außen fahren darüber hinweg. Reicht
        die Luft nirgends ins Rohteil, bleibt es beim Rechteck des Rohteils – genau, mit Bögen."""
        material = self.rohteil_zellen
        rand = np.zeros_like(material)
        rand[0, :] = rand[-1, :] = rand[:, 0] = rand[:, -1] = True
        start = np.where(rand & ~material, 0.0, np.inf)
        aussen = np.isfinite(_geodaetisch(start, ~material, self.schritt))
        luft = aussen & self._ganz[2]
        if luft.sum() * self.schritt * self.schritt < MINDESTFLAECHE:
            self.tiefe, self.vom_material = self._tiefe_rohteil, False
            return
        weit = self.r + 2.0 * self.schritt
        self.tiefe = np.where(aussen, -self._abstand_bis(material, aussen, weit), self.schritt)
        self.vom_material = True

    def _abstand_bis(self, maske, wo, weit):
        """(nx, ny) mm: je Knoten in `wo` sein Abstand zur Maske, höchstens `weit` – sonst
        überall `weit`."""
        abstand = np.full((self.nx, self.ny), float(weit))
        band = wo & self.aufweiten(maske, weit)
        if not band.any():
            return abstand
        innen = np.ones_like(maske)
        innen[1:, :] &= maske[:-1, :]
        innen[:-1, :] &= maske[1:, :]
        innen[:, 1:] &= maske[:, :-1]
        innen[:, :-1] &= maske[:, 1:]
        ri, rj = np.nonzero(maske & ~innen)
        rx, ry = self.xs[ri], self.ys[rj]
        bi, bj = np.nonzero(band)
        block = max(1, 2_000_000 // max(len(rx), 1))
        for a in range(0, len(bi), block):
            i, j = bi[a : a + block], bj[a : a + block]
            dx = self.xs[i][:, None] - rx[None, :]
            dy = self.ys[j][:, None] - ry[None, :]
            abstand[i, j] = np.minimum(np.sqrt((dx * dx + dy * dy).min(axis=1)), weit)
        return abstand

    def ganzes_rohteil(self):
        """Wieder das ganze Rohteil (ohne Materialstand)."""
        self.beruehrt, self.eng, self.rohteil_zellen = self._ganz
        self.mit_material = False
        self.tiefe, self.vom_material = self._tiefe_rohteil, False

    def hoechstes(self, hoehe, x, y, lage):
        """Das höchste Material (`hoehe`) unter der Stirn um (x, y), um eine Zelle größer –
        wo der Fräser auf dieser `lage` schon war (frei), höchstens sie; −inf, wenn keins."""
        m = int(math.ceil(self.r / self.schritt)) + 1
        i, j = self.zellen([x], [y])
        ci, cj = int(i[0]), int(j[0])
        a0, b0 = max(ci - m, 0), max(cj - m, 0)
        a1, b1 = min(ci + m + 1, self.nx), min(cj + m + 1, self.ny)
        if a1 <= a0 or b1 <= b0:
            return -math.inf
        dx = (np.arange(a0, a1) - ci)[:, None] * self.schritt
        dy = (np.arange(b0, b1) - cj)[None, :] * self.schritt
        werte = hoehe[a0:a1, b0:b1]
        werte = np.where(self.frei[a0:a1, b0:b1], np.minimum(werte, lage), werte)
        fenster = werte[dx * dx + dy * dy <= (self.r + self.schritt) ** 2]
        return float(fenster.max()) if fenster.size else -math.inf

    def frei_bei(self, x, y):
        """Ist (x, y) frei: der Fräser war schon da – oder er trifft dort kein Rohteil?"""
        i, j = self.zellen(x, y)
        return self.frei[i, j] | ~self.beruehrt[i, j]

    def merke(self, x, y):
        """Der Fräser ist über (x, y) gefahren: die Zellen unter seiner Stirn sind frei."""
        i, j = self.zellen(x, y)
        m = self._m
        if len(i) >= KERN_AB_MERKSTELLEN and self._merke_im_kern(i, j):
            uhren.atmen()
            return
        for ci, cj in zip(i, j, strict=True):
            uhren.atmen()  # nur in uhren.atmend() (Anlegen): das Fenster zeichnet neu
            i0, j0 = ci - m, cj - m
            a0, b0 = max(i0, 0), max(j0, 0)
            a1, b1 = min(i0 + 2 * m + 1, self.nx), min(j0 + 2 * m + 1, self.ny)
            if a1 <= a0 or b1 <= b0:
                continue
            self.frei[a0:a1, b0:b1] |= self._stempel[a0 - i0 : a1 - i0, b0 - j0 : b1 - j0]

    def _merke_im_kern(self, i, j):
        """merke() für die Zellen (i, j) im Rechenkern (Rechnung 34) – True, wenn es so ging;
        `frei` ist dann nachgeführt. Hin und zurück geht nur der Ausschnitt um die Stellen (wie
        _ungeschnitten_im_kern: kein im Kern abgelegtes Feld, `frei` ändert sich an vielen
        Stellen). Nur Wahrheitswerte – Zelle für Zelle dasselbe wie die Schleife."""
        from . import kern

        if not kern.bereit():
            return False
        m = self._m
        a0, a1 = max(int(i.min()) - m, 0), min(int(i.max()) + m + 1, self.nx)
        b0, b1 = max(int(j.min()) - m, 0), min(int(j.max()) + m + 1, self.ny)
        if a1 <= a0 or b1 <= b0:
            return True  # der Stempel reicht nirgends ins Feld
        if (a1 - a0) * (b1 - b0) > KERN_MERKE_ZELLEN_JE_STELLE * len(i):
            return False  # wenige Stellen weit verstreut: der Ausschnitt kostet mehr
        neu = kern.stempel_setzen(self.frei[a0:a1, b0:b1], self._stempel, i - a0, j - b0)
        if neu is None:
            return False
        self.frei[a0:a1, b0:b1] = neu
        return True

    def abstand_zu(self, gesperrt):
        """(nx, ny) mm: der Abstand jeder Zelle zum Rand des Gesperrten (`gesperrt`: bool), im
        Gesperrten selbst negativ; +inf, wenn nichts gesperrt ist."""
        if not gesperrt.any():
            return np.full((self.nx, self.ny), np.inf)
        # Der Rand des Gesperrten: gesperrte Zellen mit einem freien Nachbarn (der Rand des
        # Rasters zählt nicht als frei).
        innen = np.ones_like(gesperrt)
        innen[1:, :] &= gesperrt[:-1, :]
        innen[:-1, :] &= gesperrt[1:, :]
        innen[:, 1:] &= gesperrt[:, :-1]
        innen[:, :-1] &= gesperrt[:, 1:]
        rand = gesperrt & ~innen
        if not rand.any():
            # Ohne Rand ist alles gesperrt (sonst grenzte eine gesperrte Zelle an eine freie): jede
            # Zelle ist ihr eigener nächster Punkt, der Abstand überall 0 – gemessen hatte es das
            # am 3-Achs-Testteil mit 38 009 × 38 009 Abständen, dreimal 4,3 s (P-2026-10-11-02).
            return np.full((self.nx, self.ny), -0.0 - self.schritt)
        # Derselbe kleinste Abstand zu einer Randzelle, nach Achsen getrennt: je Spalte der Abstand
        # in x zur nächsten Randzelle darin, dann je Zeile das Kleinste über die Spalten von
        # dy² + dx² – O(nx · ny²) statt jede Zelle gegen jede Randzelle; bitgleich. An den
        # Testteilen stand „Anlegen“ hier bis 7 s (formplatte, flanke; P-2026-10-11-67).
        nx, ny = self.nx, self.ny
        xs, ys = np.asarray(self.xs, dtype=float), np.asarray(self.ys, dtype=float)
        nummer = np.broadcast_to(np.arange(nx)[:, None], (nx, ny))
        unten = np.maximum.accumulate(np.where(rand, nummer, -1), axis=0)
        oben = np.minimum.accumulate(np.where(rand, nummer, nx)[::-1], axis=0)[::-1]
        dx = np.where(unten >= 0, xs[:, None] - xs[np.clip(unten, 0, nx - 1)], np.inf)
        dx = np.minimum(dx, np.where(oben < nx, xs[np.clip(oben, 0, nx - 1)] - xs[:, None], np.inf))
        dx2 = dx * dx
        abstand = None
        if nx * ny * ny >= KERN_AB_ABSTAND_SUMMEN:
            # Dasselbe Kleinste derselben Summen im Rechenkern (Rechnung 27), Bit für Bit.
            from . import kern

            abstand = kern.linien_kleinstes(dx2, ys)
        if abstand is None:
            dy2 = (ys[:, None] - ys[None, :]) ** 2
            abstand = np.empty((nx, ny))
            block = max(1, 2_000_000 // max(ny * ny, 1))
            for a in range(0, nx, block):
                abstand[a : a + block] = (dx2[a : a + block, None, :] + dy2[None, :, :]).min(axis=2)
        abstand = np.sqrt(abstand)
        return np.where(gesperrt, -abstand - self.schritt, abstand)


# --- Höhenlinien (Marching Squares) ------------------------------------------------------------

# Je Fall (Bits: unten links 1, unten rechts 2, oben rechts 4, oben links 8 – über dem Niveau)
# die Kanten, die eine Linie verbindet: 0 unten, 1 rechts, 2 oben, 3 links.
_FAELLE = {
    1: [(3, 0)],
    2: [(0, 1)],
    3: [(3, 1)],
    4: [(1, 2)],
    6: [(0, 2)],
    7: [(3, 2)],
    8: [(2, 3)],
    9: [(0, 2)],
    11: [(1, 2)],
    12: [(1, 3)],
    13: [(0, 1)],
    14: [(3, 0)],
}


def _hoehenlinien(feld, xs, ys, niveau, sperre=None):
    """[(punkte (m, 2), geschlossen)] – die Linien, auf denen `feld` (nx, ny) das Niveau hat;
    Marching Squares mit Interpolation auf den Zellkanten. `sperre` (nx, ny, bool): durch Zellen,
    die eine gesperrte Ecke haben, läuft keine Linie – sie endet davor. Ab KERN_AB_KNOTEN im
    Rechenkern (Rechnung 17, dieselben Linien in derselben Reihenfolge)."""
    if np.size(feld) >= KERN_AB_KNOTEN:
        from . import kern

        if kern.bereit():
            linien = kern.hoehenlinien(feld, xs, ys, niveau, sperre)
            if linien is not None:
                return linien
    f = np.where(np.isfinite(feld), feld, np.where(feld > 0, 1e9, -1e9))
    ueber = f > niveau
    c0 = ueber[:-1, :-1]
    c1 = ueber[1:, :-1]
    c2 = ueber[1:, 1:]
    c3 = ueber[:-1, 1:]
    fall = c0 * 1 + c1 * 2 + c2 * 4 + c3 * 8
    if sperre is not None:
        gesperrt = sperre[:-1, :-1] | sperre[1:, :-1] | sperre[1:, 1:] | sperre[:-1, 1:]
        fall = np.where(gesperrt, 0, fall)
    ii, jj = np.nonzero((fall > 0) & (fall < 15))
    if not len(ii):
        return []
    faelle = fall[ii, jj]
    f00, f10, f11, f01 = f[ii, jj], f[ii + 1, jj], f[ii + 1, jj + 1], f[ii, jj + 1]

    def anteil(a, b):
        d = b - a
        return np.where(
            np.abs(d) > _WINZIG,
            np.clip((niveau - a) / np.where(np.abs(d) > _WINZIG, d, 1.0), 0.0, 1.0),
            0.5,
        )

    sx = xs[1] - xs[0]
    sy = ys[1] - ys[0]
    # Die Schnittpunkte auf den vier Kanten jeder Zelle: unten, rechts, oben, links.
    kante_x = [xs[ii] + sx * anteil(f00, f10), xs[ii + 1], xs[ii] + sx * anteil(f01, f11), xs[ii]]
    kante_y = [ys[jj], ys[jj] + sy * anteil(f10, f11), ys[jj + 1], ys[jj] + sy * anteil(f00, f01)]
    # Die Kennung jeder Kante (gemeinsam für Nachbarzellen): waagerecht (0, i, j), senkrecht (1, i, j).
    kennung = [
        (0, ii, jj),  # unten
        (1, ii + 1, jj),  # rechts
        (0, ii, jj + 1),  # oben
        (1, ii, jj),  # links
    ]
    mitte = (f00 + f10 + f11 + f01) / 4 > niveau
    segmente = []  # (kennung_a, kennung_b, (xa, ya), (xb, yb))
    for nummer in range(len(ii)):
        fall_n = int(faelle[nummer])
        if fall_n == 5:
            paare = [(3, 2), (0, 1)] if mitte[nummer] else [(3, 0), (1, 2)]
        elif fall_n == 10:
            paare = [(0, 1), (2, 3)] if mitte[nummer] else [(0, 3), (1, 2)]
        else:
            paare = _FAELLE[fall_n]
        for a, b in paare:
            ka = (kennung[a][0], int(kennung[a][1][nummer]), int(kennung[a][2][nummer]))
            kb_ = (kennung[b][0], int(kennung[b][1][nummer]), int(kennung[b][2][nummer]))
            segmente.append(
                (
                    ka,
                    kb_,
                    (float(kante_x[a][nummer]), float(kante_y[a][nummer])),
                    (float(kante_x[b][nummer]), float(kante_y[b][nummer])),
                )
            )
    return _verketten(segmente)


def _verketten(segmente):
    """Segmente (Kante, Kante, Punkt, Punkt) zu Linienzügen – geschlossen, wo der Zug zu seiner
    ersten Kante zurückkommt."""
    an_kante = {}
    for nummer, (ka, kb_, _pa, _pb) in enumerate(segmente):
        an_kante.setdefault(ka, []).append(nummer)
        an_kante.setdefault(kb_, []).append(nummer)
    benutzt = [False] * len(segmente)
    ergebnis = []
    for start in range(len(segmente)):
        if benutzt[start]:
            continue
        benutzt[start] = True
        ka, kb_, pa, pb = segmente[start]
        kette = [pa, pb]
        geschlossen = False
        # vorwärts ab kb_, dann rückwärts ab ka
        for richtung in (1, -1):
            kante = kb_ if richtung == 1 else ka
            while True:
                naechste = [n for n in an_kante.get(kante, ()) if not benutzt[n]]
                if not naechste:
                    break
                n = naechste[0]
                benutzt[n] = True
                na, nb, qa, qb = segmente[n]
                if na == kante:
                    punkt, kante = qb, nb
                else:
                    punkt, kante = qa, na
                if richtung == 1:
                    kette.append(punkt)
                else:
                    kette.insert(0, punkt)
                if kante == (ka if richtung == 1 else kb_):
                    geschlossen = True
                    break
            if geschlossen:
                break
        punkte = np.array(kette, dtype=float)
        if geschlossen and len(punkte) > 1 and np.hypot(*(punkte[0] - punkte[-1])) <= _WINZIG:
            punkte = punkte[:-1]
        ergebnis.append((punkte, geschlossen))
    return ergebnis


def _vereinfacht(punkte, toleranz, geschlossen):
    """Douglas–Peucker: so wenige Ecken, dass der Linienzug höchstens `toleranz` abweicht. Ab
    KERN_AB_ECKEN Punkten im Rechenkern (Rechnung 28) – dieselben Punkte wie
    `_vereinfacht_selbst`; ohne Kern und wo er sich nicht festlegt, rechnet Python."""
    if len(punkte) >= KERN_AB_ECKEN:
        from . import kern

        bleibt = kern.punkte_vereinfachen(punkte, toleranz, _WINZIG, geschlossen)
        if bleibt is not None:
            return punkte[bleibt]
    return _vereinfacht_selbst(punkte, toleranz, geschlossen)


def _vereinfacht_selbst(punkte, toleranz, geschlossen):
    """`_vereinfacht` in Python – der Maßstab für Rechnung 28."""
    if len(punkte) < 3:
        return punkte
    if geschlossen:
        # Zwei Hälften, damit das Ende nicht mit dem Anfang verschmilzt.
        h = len(punkte) // 2
        a = _vereinfacht_selbst(punkte[: h + 1], toleranz, False)
        b = _vereinfacht_selbst(np.vstack([punkte[h:], punkte[:1]]), toleranz, False)
        return np.vstack([a[:-1], b[:-1]])
    behalten = np.zeros(len(punkte), dtype=bool)
    behalten[0] = behalten[-1] = True
    stapel = [(0, len(punkte) - 1)]
    while stapel:
        i, j = stapel.pop()
        if j <= i + 1:
            continue
        p, q = punkte[i], punkte[j]
        d = q - p
        laenge = math.hypot(d[0], d[1])
        zwischen = punkte[i + 1 : j]
        if laenge <= _WINZIG:
            abstand = np.hypot(zwischen[:, 0] - p[0], zwischen[:, 1] - p[1])
        else:
            abstand = (
                np.abs((zwischen[:, 0] - p[0]) * d[1] - (zwischen[:, 1] - p[1]) * d[0]) / laenge
            )
        k = int(np.argmax(abstand))
        if abstand[k] > toleranz:
            behalten[i + 1 + k] = True
            stapel.append((i, i + 1 + k))
            stapel.append((i + 1 + k, j))
    return punkte[behalten]


def _segmente_aus(punkte, geschlossen):
    """[_Strecke] aus einem Linienzug."""
    ergebnis = []
    n = len(punkte)
    for i in range(n if geschlossen else n - 1):
        p, q = punkte[i], punkte[(i + 1) % n]
        if math.hypot(q[0] - p[0], q[1] - p[1]) > _WINZIG:
            ergebnis.append(kb._Strecke((float(p[0]), float(p[1])), (float(q[0]), float(q[1]))))
    return ergebnis


def _umlauf(punkte):
    """Die Fläche des Umlaufs: > 0 gegen den Uhrzeigersinn."""
    x, y = punkte[:, 0], punkte[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def _im_vieleck(xs, ys, px, py):
    """(len(xs), len(ys)) – liegt der Knoten (xs[i], ys[j]) im geschlossenen Vieleck mit den
    Ecken (px, py)? Zeile für Zeile: Zwischen dem ersten und zweiten, dem dritten und vierten …
    Schnitt der Zeile mit den Kanten liegt sie innen."""
    px, py = np.asarray(px, dtype=float), np.asarray(py, dtype=float)
    qx, qy = np.roll(px, -1), np.roll(py, -1)
    xs = np.asarray(xs, dtype=float)
    maske = np.zeros((len(xs), len(ys)), dtype=bool)
    for j, y in enumerate(ys):
        kreuzt = (py <= y) != (qy <= y)
        if not kreuzt.any():
            continue
        anteil = (y - py[kreuzt]) / (qy[kreuzt] - py[kreuzt])
        schnitte = np.sort(px[kreuzt] + anteil * (qx[kreuzt] - px[kreuzt]))
        maske[:, j] = np.searchsorted(schnitte, xs) % 2 == 1
    return maske


# --- Die Ringe ------------------------------------------------------------------------------------


@dataclass
class _Ring:
    """Ein Ring: seine Segmente und Proben (kontur_bahn), ob geschlossen; `genau`: aus der
    Geometrie gerechnet (der Versatz einer Insel) – das Raster prüft ihn nicht nach."""

    segmente: list
    proben: object
    geschlossen: bool
    genau: bool = False
    tasche: bool = False  # genau, an der Wand einer Tasche (das Material außen)
    # Aus der genauen Grenze (ringgrenze), überall nachgerechnet: Eine kurze Lücke fährt er auf
    # sich selbst durch statt quer über die Sehne – die liefe an einer Kuppel bis 0,1 mm näher an
    # die Fläche als das Aufmaß (am Prüfteil der Kuppel 0,20 statt 0,30).
    grenze: bool = False
    # Nur auf einer Lage gültig: der genaue Ring einer Tasche, der in der spitzen Ecke weiter als
    # der aus dem Raster reicht und dafür nachgerechnet wurde (_Nachpruefen) – auch die Wege auf
    # ihn rechnet er nach (_Lage._lauf, _schwenke_ein).
    streng: object = None


def _ring_aus_linie(
    punkte, geschlossen, material_links, feld, niveau, werte, schritt, toleranz, material_hoch=False
):
    """Ein Ring aus einer Höhenlinie des Feldes `werte`: vereinfacht, so gerichtet, dass das
    Material links liegt – oder rechts (Gegenlauf). Das Material liegt, wo das Feld kleiner ist
    (D: näher am Gesperrten) oder, mit `material_hoch`, wo es größer ist (F: tiefer im Rest)."""
    punkte = _vereinfacht(punkte, toleranz, geschlossen)
    if len(punkte) < 2:
        return None
    # Liegt das Material links? Neben der Mitte der längsten Stücke nachsehen – an einer Ecke
    # oder in einer Kerbe trifft die Probe sonst beidseits denselben Knoten.
    n = len(punkte)
    stuecke = range(n if geschlossen else n - 1)
    laengen = [math.hypot(*(punkte[(i + 1) % n] - punkte[i])) for i in stuecke]
    material_ist_links = not material_hoch
    for i in sorted(stuecke, key=lambda k: -laengen[k]):
        p, q = punkte[i], punkte[(i + 1) % n]
        tx, ty = q[0] - p[0], q[1] - p[1]
        laenge = math.hypot(tx, ty) or 1.0
        mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
        weit = 1.5 * schritt
        links = (mx - ty / laenge * weit, my + tx / laenge * weit)
        rechts = (mx + ty / laenge * weit, my - tx / laenge * weit)
        d_links = float(feld.bei(werte, [links[0]], [links[1]])[0])
        d_rechts = float(feld.bei(werte, [rechts[0]], [rechts[1]])[0])
        if abs(d_links - d_rechts) > _WINZIG:
            material_ist_links = (d_links > d_rechts) if material_hoch else (d_links < d_rechts)
            break
    if material_ist_links != material_links:
        punkte = punkte[::-1].copy()
    segmente = _segmente_aus(punkte, geschlossen)
    if not segmente:
        return None
    return _Ring(segmente, kb._abtasten(segmente, schritt, geschlossen), geschlossen)


def _ring_des_feldes(punkte, geschlossen, material_links, feld, niveau, D, schritt, toleranz):
    """Ein Ring aus einer Höhenlinie des Abstands D: mit genauer Grenze (feld.grenze) in Geraden
    und Bögen gefasst (ringgrenze.ring_glatt) – ihre Höhenlinien haben keine Zacken mehr –, sonst
    wie bisher (_ring_aus_linie)."""
    if feld.grenze is not None:
        return feld.grenze.ring_glatt(punkte, geschlossen, material_links, feld, D, schritt)
    return _ring_aus_linie(punkte, geschlossen, material_links, feld, niveau, D, schritt, toleranz)


def _rohteil_tiefe(gx, gy, rohteil):
    """Je Zelle, wie tief sie im Rohteil liegt (mm): drinnen der Abstand zum nächsten Rand,
    draußen der Abstand zum Rohteil, negativ – die Höhenlinien sind die Ringe von
    _rohteil_ring (draußen mit runden Ecken)."""
    x0, x1, y0, y1 = rohteil
    innen = np.minimum(np.minimum(gx - x0, x1 - gx), np.minimum(gy - y0, y1 - gy))
    dx = np.maximum(np.maximum(x0 - gx, 0.0), gx - x1)
    dy = np.maximum(np.maximum(y0 - gy, 0.0), gy - y1)
    return np.where(innen >= 0, innen, -np.hypot(dx, dy))


def _rohteil_ring(rohteil, tiefe, material_links, schritt):
    """Der Ring um das Rohteil, um `tiefe` nach innen gerückt (negativ: außerhalb, die Ecken
    rund mit dem Radius −tiefe); None, wenn er nicht mehr hineinpasst. Gegen den Uhrzeigersinn
    (Material innen = links), sonst umgekehrt."""
    x0, x1, y0, y1 = rohteil
    a0, a1, b0, b1 = x0 + tiefe, x1 - tiefe, y0 + tiefe, y1 - tiefe
    if a1 - a0 <= GLEICH or b1 - b0 <= GLEICH:
        return None
    if tiefe >= 0:
        ecken = [(a0, b0), (a1, b0), (a1, b1), (a0, b1)]
        segmente = [kb._Strecke(ecken[i], ecken[(i + 1) % 4]) for i in range(4)]
    else:
        r = -tiefe
        segmente = [
            kb._Strecke((a0 + r, b0), (a1 - r, b0)),
            kb._Bogen((a1 - r, b0), (a1, b0 + r), (a1 - r, b0 + r), False),
            kb._Strecke((a1, b0 + r), (a1, b1 - r)),
            kb._Bogen((a1, b1 - r), (a1 - r, b1), (a1 - r, b1 - r), False),
            kb._Strecke((a1 - r, b1), (a0 + r, b1)),
            kb._Bogen((a0 + r, b1), (a0, b1 - r), (a0 + r, b1 - r), False),
            kb._Strecke((a0, b1 - r), (a0, b0 + r)),
            kb._Bogen((a0, b0 + r), (a0 + r, b0), (a0 + r, b0 + r), False),
        ]
        segmente = [s for s in segmente if s.laenge > GLEICH]
    if not material_links:
        segmente = [s.umgekehrt() for s in reversed(segmente)]
    return _Ring(segmente, kb._abtasten(segmente, schritt, True), True)


# --- Der Ablauf je Lage -----------------------------------------------------------------------------


@dataclass
class _Stand:
    punkte: list = field(default_factory=list)
    flaechen: int = 0
    lagen: int = 0
    ringe: int = 0
    laeufe: int = 0
    rampen: int = 0  # Läufe, die über die Rampe ins Material gingen
    einfahrten: int = 0  # Läufe, die im Freien eintauchten und tangential hineinfuhren
    seitlich: int = 0  # Läufe, die im Freien eintauchten und quer in die Bahn fuhren
    anschluesse: int = 0  # Läufe, die an den vorigen anschlossen (die Spirale)
    rampen_bei: list = field(default_factory=list)  # je Rampe: (Ring, Zahl der Stellen)
    nachgeholt: int = 0  # Anfangsstücke, die nach den Ringen um die Insel nachkamen
    nadeln: int = 0  # Nadeln, die der Adaptiv-Kern stehen ließ, nachgeholt (_nadeln_fahren)
    ecken: int = 0  # Ecken mit Eckenbögen (Manuels Räumen)
    z_min: float = math.inf
    laenge: float = 0.0
    noch: float = 0.0  # mit Materialstand: was über den Flächen noch steht (mm³)
    weg: float = 0.0  # … und was die Operationen davor dort schon weggenommen haben
    davor: list = field(default_factory=list)  # … und welche das waren
    ausgelassen: list = field(default_factory=list)  # Taschenböden, in die der Fräser nicht passt
    tiefen: dict = field(default_factory=dict)  # {z der Lage: so tief schneidet sie} – für last()
    breit: dict = field(default_factory=dict)  # {z einer dünnen Lage: ihr ae} – für last()
    eng: bool = False  # der Adaptiv-Kern hatte kaum Platz (_ringe_adaptiv) – nachmessen
    eintauchen: list = field(default_factory=list)  # [(x, y, z der Lage)] – ins Volle

    def dazu(self, teil):
        """Hängt die Bahn einer Fläche (`teil`, ein eigener _Stand) an."""
        self.punkte += teil.punkte
        self.eng = self.eng or teil.eng
        for z, tiefe in teil.tiefen.items():
            self.tiefen[z] = max(self.tiefen.get(z, 0.0), tiefe)
        self.breit.update(teil.breit)
        self.rampen_bei += teil.rampen_bei
        self.eintauchen += teil.eintauchen
        self.ausgelassen += teil.ausgelassen
        self.davor += [name for name in teil.davor if name not in self.davor]
        self.z_min = min(self.z_min, teil.z_min)
        for zahl in (
            "flaechen", "lagen", "ringe", "laeufe", "rampen", "einfahrten", "seitlich",
            "anschluesse", "nachgeholt", "nadeln", "ecken", "laenge", "noch", "weg",
        ):  # fmt: skip
            setattr(self, zahl, getattr(self, zahl) + getattr(teil, zahl))


class _Lage:
    """Eine Lage: fährt Ringe als Läufe, merkt sich Freies, hängt Läufe aneinander."""

    # Mit Materialstand (W-012): (nx, ny), bis wohin das Material je Knoten reicht.
    stand_hoehe = None
    # Rechnet den genauen Ring an der Wand einer Tasche gegen das Netz nach (_Nachpruefen; nur das
    # Räumen setzt es, _flaeche) – None: wie bisher nur der Blick aufs Raster (_genau).
    nachpruefen = None

    def __init__(
        self, st, feld, w, r, r_ein, gerade, lage, vorige, erlaubt, schritt, oben=None, decke=None
    ):
        self.st = st
        self.beginn = len(st.punkte)  # hier beginnen die Punkte dieser Lage (_nadeln_fahren)
        self.feld = feld
        self.w = w
        self.r = r
        self.r_ein = r_ein
        self.gerade = gerade
        self.lage = lage
        self.vorige = vorige
        self.erlaubt = erlaubt
        self._gesperrt = None  # ~erlaubt, für _erlaubt_bei
        self.schritt = schritt
        # Wo das Material über der Fläche beginnt (in der Tasche ihre Oberkante) – und die Decke:
        # die Oberkante des Rohteils. Über der ersten Lage einer Tasche darf der Eilgang nur bis
        # über die Decke hinab, denn ob jemand das Rohteil darüber schon weggefräst hat, weiß die
        # Bahn nicht (der Prüfstand fand 2034 mm³ im Eilgang, P-2026-10-01-26) – mit
        # Materialstand das höchste Material im Raster.
        self.oben = w.oben if oben is None else oben
        self.decke = w.oben if decke is None else decke
        self.unten = False  # die Spitze steht auf der Lage (am Ende des letzten Laufs)
        self.ort = None  # (x, y) der Spitze dort
        self.knapp = min(w.sicher, self.decke + w.sicherheit)  # Eilgang über dem Rohteil
        # So viel der Stirn darf beim Ein- und Ausfahren über ungeschnittenem Rohteil liegen:
        # anderthalbmal der Streifen ae, den jeder Ring ohnehin nimmt (Kreisabschnitt).
        h = min(w.zeilenabstand, r)
        abschnitt = r * r * math.acos((r - h) / r) - (r - h) * math.sqrt(2 * r * h - h * h)
        self.schwelle = 1.5 * abschnitt / (math.pi * r * r) + 0.02
        self.reste = []  # [(Ring, Stellen)]: Anfangsstücke, die nach den Ringen nachkommen
        self.verschieben = True
        # Was der Fräser auf dieser Lage überhaupt wegnehmen kann: Rohteil, das seine Stirn von
        # einer erlaubten Stelle aus trifft (_schneidet).
        self._abtragbar = None
        # Nach dem Adaptiv-Kern: auf einen ganzen Ring gleitend einschwenken (_schwenke_ein).
        self.einschwenken = False
        self.gedreht = False  # gerade ein ganzer Ring, der anderswo anfängt (_eingang_irgendwo)
        # Die freie Seite der Bahn: links im Gleichlauf (das Material rechts), sonst rechts –
        # dorthin gehen das Einfahren und der Weg quer hinein.
        self.frei_rechts = not w.gleichlauf
        # Manuels Räumen (_ringe_stiche): Eckenbögen an scharfen Ecken zur Materialseite, und
        # der Rücklauf zu einem Stich außen um das Rohteil herum, unten im Eilgang.
        self.eckenboegen = False
        self.kennung = ""
        # Die Mitte der Helix, um die der nächste Ring hinabgeht (_ringe_morph_tasche) – für
        # st.eintauchen: Dort gehört das Vorbohrloch hin.
        self.eintauch_ort = None

    runde_durch_luft = False  # 3D-Schruppen: _runde_durch_die_luft
    # Begänne das Einfahren über Material, daneben hinab (_daneben_hinab). Nur in der Lage des
    # 3D-Schruppens über dem ganzen Teil: Dort steht ein Klotz im Freien. Überall gemessen
    # (2026-12-22) war es schlechter – in einer Tasche nur ein längerer Weg, und neben einer
    # geräumten Tasche führte er durch eine Ecke des Materials (Eingriff bis 3,6 statt 2,0 ae).
    hinab_daneben = False

    def hinab_im_freien(self, p):
        """Senkrecht hinab an `p`, wo unter der Stirn nichts mehr steht (ein Vorbohrloch): der
        Anfang einer Lage ohne Helix und ohne Rampe – wie der Zweig „nichts unter der Stirn“ in
        _lauf, nur ohne Ring. Danach steht die Spitze dort auf der Lage."""
        punkte = self.st.punkte
        hoch = self.knapp if self.unten else self.w.sicher
        if self.unten and self.ort is not None:
            punkte.append(bn.Punkt(True, self.ort[0], self.ort[1], hoch))
        punkte.append(bn.Punkt(True, float(p[0]), float(p[1]), hoch))
        knapp = self._hinab(p, hoch)
        punkte.append(bn.Punkt(True, float(p[0]), float(p[1]), knapp))
        punkte.append(bn.Punkt(False, float(p[0]), float(p[1]), self.lage, True))
        self.feld.merke([p[0]], [p[1]])
        self.unten = True
        self.ort = (float(p[0]), float(p[1]))
        self.st.laenge += max(knapp - self.lage, 0.0)
        self.st.z_min = min(self.st.z_min, self.lage)

    def frei(self, qx, qy, ohne_sperre=False, schwelle=None):
        """Darf das Ein- und Ausfahren dorthin: im Raster, erlaubt, und unter der Stirn höchstens
        so viel ungeschnittenes Rohteil wie im Streifen ae (`schwelle`: ein anderer Anteil) – bis
        auf den letzten Punkt, der liegt auf der Bahn? `ohne_sperre`: ohne den Blick auf das
        Erlaubte – für den Schritt auf den genauen Ring an der Wand, der im Raster eine Zelle im
        Gesperrten liegt."""
        qx, qy = np.asarray(qx, dtype=float), np.asarray(qy, dtype=float)
        if not self.feld.im_raster(qx, qy).all():
            return False
        if not ohne_sperre and not self.feld.bei(self.erlaubt, qx, qy).all():
            if self.feld.grenze is None:
                return False
            nachrechnen = True  # mit genauer Grenze erst nach dem Blick aufs Material (billiger)
        else:
            nachrechnen = False
        if len(qx) >= 2:
            grenze = self.schwelle if schwelle is None else schwelle
            if not (self.feld.ungeschnitten(qx[:-1], qy[:-1]) <= grenze).all():
                return False
        return not nachrechnen or self._erlaubt_bei(qx, qy)

    def frei_viele(self, wege):
        """frei() für viele Wege [(qx, qy), …] in einer Frage: je Weg 0 (nein), 1 (ja) oder 2 –
        ja, wenn ihn die genaue Grenze erlaubt (`_erlaubt_bei(qx, qy)`: das fragt der Aufrufer
        der Reihe nach selbst und nur für die Wege, die er wirklich braucht, wie frei() es täte).
        Dieselben Entscheidungen wie frei() je Weg: Jede Stelle wird gleich gerechnet, nur alle
        zusammen – der Blick aufs Material (ungeschnitten) in einem Aufruf des Rechenkerns."""
        if not len(wege):
            return np.zeros(0, dtype=int)
        x = np.concatenate([np.asarray(qx, dtype=float) for qx, _qy in wege])
        y = np.concatenate([np.asarray(qy, dtype=float) for _qx, qy in wege])
        return self._frei_flach(x, y, np.array([len(qx) for qx, _qy in wege]))

    def _frei_flach(self, x, y, laenge):
        """frei_viele für Wege, die schon hintereinander in (x, y) liegen – `laenge` je Weg die
        Zahl seiner Stellen."""
        ergebnis = np.zeros(len(laenge), dtype=int)
        if not len(laenge):
            return ergebnis
        if int(laenge.min()) < 1:
            raise ValueError("frei_viele: ein Weg ohne Stellen")
        anfang = np.concatenate([[0], np.cumsum(laenge)[:-1]])
        drin = np.logical_and.reduceat(self.feld.im_raster(x, y), anfang)
        erlaubt = np.logical_and.reduceat(self.feld.bei(self.erlaubt, x, y), anfang)
        offen = drin & (erlaubt | (self.feld.grenze is not None))
        # Der Blick aufs Material: alle Stellen bis auf die letzte jedes Weges, der noch offen ist.
        mit = offen & (laenge >= 2)
        if mit.any():
            nummer = np.repeat(np.arange(len(laenge)), laenge)
            letzte = np.zeros(len(x), dtype=bool)
            letzte[anfang + laenge - 1] = True
            waehlen = mit[nummer] & ~letzte
            zu_viel = self.feld.ungeschnitten(x[waehlen], y[waehlen]) > self.schwelle
            schlecht = np.zeros(len(laenge), dtype=bool)
            schlecht[nummer[waehlen][zu_viel]] = True
            offen &= ~schlecht
        ergebnis[offen] = np.where(erlaubt[offen], 1, 2)
        return ergebnis

    def _erlaubt_bei(self, qx, qy, geschlossen=False):
        """Darf die Spitze auf dieser Lage den Weg durch die Stellen (qx, qy) fahren? Im Raster:
        an jeder Stelle alle vier Nachbarknoten erlaubt. Mit genauer Grenze (feld.grenze) zählt,
        was das Raster dort nicht erlaubt, nachgerechnet – der Weg dicht abgetastet –: Der Ring an
        der Wand liegt bis 0,015 mm vor dem Gesperrten, im Raster in Zellen mit gesperrter Ecke;
        jedes Einfahren auf ihn sähe sonst gesperrt aus (an der Kuppel zwei Rampen mehr)."""
        erlaubt = self.feld.bei(self.erlaubt, qx, qy)
        if erlaubt.all():
            return True
        grenze = self.feld.grenze
        if grenze is None:
            return False
        x, y = np.asarray(qx, dtype=float), np.asarray(qy, dtype=float)
        nein = np.flatnonzero(~erlaubt)
        # Liegt eine Stelle zwischen lauter gesperrten Knoten, gilt sie ohne Rechnung als gesperrt
        # (die Suche nach einem Eingang probiert viele Wege quer durchs Teil: an der Kuppel
        # 9 300 Rechnungen, 6 statt 1,6 s) …
        if self._gesperrt is None:
            self._gesperrt = ~self.erlaubt
        if self.feld.bei(self._gesperrt, x[nein], y[nein]).any():
            return False
        # … dann nur diese Stellen (die meisten Wege, die nicht gehen, scheitern schon da) …
        if not grenze.erlaubt_an(x[nein], y[nein]).all():
            return False
        # … dann die Stücke zu ihren Nachbarn, dicht.
        stuecke = np.concatenate([nein - 1, nein])
        if geschlossen:
            stuecke = np.where(stuecke < 0, len(x) - 1, stuecke)  # das Stück zurück zum Anfang
            x, y = np.append(x, x[0]), np.append(y, y[0])
        stuecke = np.unique(np.clip(stuecke, 0, len(x) - 2))
        if len(x) < 2 or not len(stuecke):
            return True
        a, b = stuecke, stuecke + 1
        teile = np.maximum(1, np.ceil(np.hypot(x[b] - x[a], y[b] - y[a]) / 0.1)).astype(int)
        t = np.concatenate([np.arange(1, k) / k for k in teile])
        von = np.repeat(a, teile - 1)
        return bool(
            grenze.erlaubt_an(x[von] + t * (x[von + 1] - x[von]),
                              y[von] + t * (y[von + 1] - y[von])).all()
        )  # fmt: skip

    def ring(self, ring, eng=False, kennung="", nur=None, luft=False):
        """Fährt einen Ring – in Läufen, wo erlaubt und Rohteil ist (`eng`: die Mitte höchstens
        ae außerhalb des Rohteils, sonst bis R; `nur`: je Probe, ob sie überhaupt gefahren
        werden soll; `luft`: auch, wo der Fräser kein Rohteil trifft – ein Ring des Morphs
        bleibt ganz, statt an einer Ecke in der Luft in Läufe zu zerfallen). Gibt die Zahl der
        Läufe."""
        self.kennung = kennung
        proben = ring.proben
        x, y = proben.x, proben.y
        n = len(x)
        if n < 2:
            return 0
        im_rohteil = self.feld.eng if eng else self.feld.beruehrt
        drin = self.feld.im_raster(x, y)
        if not ring.genau:
            drin &= self.feld.bei(self.erlaubt, x, y)
        if nur is not None:
            drin &= nur
        if not luft:
            zellen = self.feld.zellen(x, y)
            ganz = drin & self.feld._ganz[1 if eng else 0][zellen]  # wie ohne Materialstand
            drin &= im_rohteil[zellen]
            if self.feld.mit_material:
                # Über eine kurze Lücke im Weggefrästen im Vorschub hinweg (LUECKE).
                laenge = max(LUECKE * 2.0 * self.r, LUECKE_MIN)
                drin = _luecken_zu(drin, ganz, proben, ring.geschlossen, laenge)
        if ring.grenze:
            weit = 2.0 * self.w.zeilenabstand + self.schritt  # so weit hängt _lauf Läufe an
            drin = _luecken_zu(drin, self.feld.im_raster(x, y), proben, ring.geschlossen, weit)
        if not drin.any():
            return 0
        if not self._schneidet(x[drin], y[drin], ring.streng is not None):
            return 0  # der ganze Ring führe durch die Luft (T1b)
        laeufe = []  # [(Stellen, Austritt hinten)]
        if ring.geschlossen and drin.all():
            start = self._start(x, y)
            if self.einschwenken or ring.grenze:
                # Auf den Ring an der genauen Grenze auch: Er nimmt den Rand, den der Ring aus dem
                # Raster stehen ließ (an der Kuppel quer hinein 2,2 statt 1,7 ae).
                start = self._schwenke_ein(ring, start)
            laeufe.append((np.arange(start, start + n + 1) % n, False))
        elif ring.geschlossen and (rund := self._runde_durch_die_luft(ring, drin, nur)) is not None:
            laeufe.append((np.arange(rund, rund + n + 1) % n, False))
        elif ring.geschlossen:
            luecke = int(np.flatnonzero(~drin)[0])
            for von, bis in vb._stuecke(np.roll(drin, -luecke)):
                naechste = (bis + 1 + luecke) % n
                laeufe.append(
                    (
                        (np.arange(von, bis + 1) + luecke) % n,
                        bool(not im_rohteil[self.feld.zellen(x[naechste], y[naechste])]),
                    )
                )
        else:
            for von, bis in vb._stuecke(drin):
                hinten = bis + 1 < n and bool(
                    not im_rohteil[self.feld.zellen(x[bis + 1], y[bis + 1])]
                )
                laeufe.append((np.arange(von, bis + 1), hinten))
        laeufe = [lauf for lauf in laeufe if len(lauf[0]) >= 2]
        if not laeufe:
            return 0
        # Der nächste Lauf: der, dessen Anfang der Spitze am nächsten liegt.
        while laeufe:
            if self.ort is None:
                naechster = 0
            else:
                naechster = min(
                    range(len(laeufe)),
                    key=lambda k: math.hypot(
                        x[laeufe[k][0][0]] - self.ort[0], y[laeufe[k][0][0]] - self.ort[1]
                    ),
                )
            stellen, hinten = laeufe.pop(naechster)
            self._lauf(ring, stellen, hinten, ring.geschlossen and len(stellen) == n + 1)
        self.st.ringe += 1
        return 1

    def _runde_durch_die_luft(self, ring, drin, nur):
        """Ein geschlossener Ring, der nur ein kurzes Stück durch die Luft führt (neben dem
        Rohteil, schon Geräumtes), während die Spitze unten gleich daneben steht: die Stelle, an
        der er als ganze Runde beginnt – sonst None (dann in Läufen, jeder von der Lücke aus).
        Manuel, 2026-11-28, an der Leiste mit Schrägen: „man fährt einfach nur von der einen
        seite an … das ist sozusagen immer eine kreisfahrt … so wie das da oben ausschaut fährt
        der fräser sehr oft weg und wieder hin das ist unnötig“ – das Vorstück am einen Ende
        endete 3 mm neben der Runde, die Runde begann 100 mm weiter an ihrer Lücke am anderen."""
        if not self.runde_durch_luft or not self.unten or self.ort is None:
            return None
        x, y = ring.proben.x, ring.proben.y
        luft = ~drin
        darf = self.feld.im_raster(x, y)
        darf &= self.feld.bei(self.erlaubt, x, y)
        if nur is not None:
            darf &= nur
        if not darf[luft].all():
            return None  # die Lücke ist gesperrt, nicht leer
        stuecke = np.hypot(np.diff(np.append(x, x[0])), np.diff(np.append(y, y[0])))
        if float(stuecke[luft].sum()) > RUNDE_LUFT * float(stuecke.sum()):
            return None
        start = int(np.argmin(np.where(drin, np.hypot(x - self.ort[0], y - self.ort[1]), np.inf)))
        weg = math.hypot(x[start] - self.ort[0], y[start] - self.ort[1])
        if weg > 2.0 * self.w.zeilenabstand + self.schritt:
            return None  # nicht daneben: _lauf hinge sie nicht an
        return start

    def _schneidet(self, x, y, streng=False):
        """Trifft die Stirn an den Stellen (x, y) irgendwo noch Rohteil, das auf dieser Lage weg
        kann und das die Ringe davor nicht schon genommen haben? Die Ringe vom Rand her laufen,
        bis die Mitte des Fräsers die Mitte des Materials erreicht – die letzten (R ÷ ae, beim
        Ø 12 mit ae 1,5 vier) träfen nur noch, was der Ring davor mit seinem Radius schon
        weggenommen hat (Spezifikation Strategien 13.5, T1b; Manuel am Klotz: „effektiv ist da
        nur ein Kreis“)."""
        feld = self.feld
        if self._abtragbar is None:
            # Mit dem ganzen Radius: Der Ring an der Wand nimmt nach dem Adaptiv-Kern nur noch
            # einen Rand, schmaler als eine Zelle – eine Zelle weniger gerechnet, fiele er als
            # „Luft“ aus, und an der Wand bliebe bis 0,9 mm statt des Aufmaßes.
            self._abtragbar = feld.aufweiten(self.erlaubt, max(self.r - 0.01, 0.0))
        roh = feld.rohteil_zellen & ~feld.frei
        if not streng:
            # Ein streng nachgerechneter Ring (_Nachpruefen) steht, wo er darf – auch wo das Raster
            # nichts Erlaubtes sieht (eine Tasche, kaum breiter als der Fräser, _kleine_tasche).
            roh &= self._abtragbar
        if not roh.any():
            return False
        return feld.trifft_scheibe(roh, self.r - 0.01, *feld.zellen(x, y))

    def _start(self, x, y):
        """Wo ein ganzer Ring beginnt: der Spitze am nächsten – sonst auf der längsten Geraden."""
        if self.ort is not None:
            return int(np.argmin(np.hypot(x - self.ort[0], y - self.ort[1])))
        return 0

    def _schwenke_ein(self, ring, start):
        """Nach dem Adaptiv-Kern steht der Fräser neben dem Ring an der Wand, davor ein schmaler
        Rand. Quer in ihn hinein hätte er kurz die drei- bis vierfache Breite im Eingriff – er
        schwenkt stattdessen längs des Rings über 2 R gleitend auf ihn ein (wie die Spirale des
        Morphs, _spirale); das Stück, das er dabei überspringt, schneidet der Ring an seinem Ende.
        Gibt die Stelle zurück, an der der Ring dann beginnt – `start`, wenn es nicht passt."""
        if not self.unten or self.ort is None:
            return start
        x, y = ring.proben.x, ring.proben.y
        n = len(x)
        abstand = math.hypot(x[start] - self.ort[0], y[start] - self.ort[1])
        if not _WINZIG < abstand <= 2.0 * self.w.zeilenabstand + self.schritt:
            return start
        stuecke = np.hypot(np.diff(np.append(x, x[0])), np.diff(np.append(y, y[0])))
        weit = 2.0 * self.r
        if float(stuecke.sum()) < 2.0 * weit:
            return start
        folge = (start + np.arange(n)) % n
        weg = np.concatenate([[0.0], np.cumsum(stuecke[folge])])
        k = int(np.searchsorted(weg, weit))
        stellen = folge[: k + 1]
        tx, ty = x[(stellen + 1) % n] - x[stellen], y[(stellen + 1) % n] - y[stellen]
        lang = np.maximum(np.hypot(tx, ty), _WINZIG)
        seite = 1.0 if self.frei_rechts else -1.0
        qx, qy = seite * ty / lang, -seite * tx / lang  # zur freien Seite
        if (self.ort[0] - x[start]) * qx[0] + (self.ort[1] - y[start]) * qy[0] < 0.5 * abstand:
            return start  # der Fräser steht nicht auf der freien Seite
        rest = abstand * (1.0 - weg[: k + 1] / weg[k])
        px, py = x[stellen] + qx * rest, y[stellen] + qy * rest
        if not self.feld.im_raster(px, py).all():
            return start
        if ring.grenze and not self._erlaubt_bei(
            np.append(self.ort[0], px), np.append(self.ort[1], py)
        ):
            return start  # an der genauen Grenze: auch der Weg dorthin nachgerechnet
        if ring.streng is not None and not _dicht_erlaubt(
            ring.streng, np.append(self.ort[0], px), np.append(self.ort[1], py)
        ):
            return start  # der genaue Ring in der spitzen Ecke: ebenso
        punkte = self.st.punkte
        for i in range(1, k + 1):
            punkt = bn.Punkt(False, float(px[i]), float(py[i]), self.lage)
            self.st.laenge += bn.weg(punkte[-1], punkt)
            punkte.append(punkt)
        self.feld.merke(px, py)
        self.ort = (float(x[stellen[-1]]), float(y[stellen[-1]]))
        self.st.anschluesse += 1
        return int(stellen[-1])

    def _lauf(self, ring, stellen, hinten, ganz):
        """Ein Lauf; `ganz`: der ganze geschlossene Ring (die Stellen enden am Anfang)."""
        w, r = self.w, self.r
        proben, segmente = ring.proben, ring.segmente
        x, y = proben.x[stellen], proben.y[stellen]
        p0 = (float(x[0]), float(y[0]))
        p1 = (float(x[-1]), float(y[-1]))
        t0 = kb._einheit(float(x[1] - x[0]), float(y[1] - y[0]))
        punkte = self.st.punkte
        laenge = 0.0
        # Hängt der Lauf an den vorigen an? Kurzer Weg, und der Weg ist frei (die Spirale).
        angehaengt = False
        if self.unten and self.ort is not None:
            weg = math.hypot(p0[0] - self.ort[0], p0[1] - self.ort[1])
            if weg <= 2.0 * w.zeilenabstand + self.schritt and weg > _WINZIG:
                anzahl = max(2, int(math.ceil(weg / self.schritt)) + 1)
                qx = np.linspace(self.ort[0], p0[0], anzahl)
                qy = np.linspace(self.ort[1], p0[1], anzahl)
                kurz = weg <= w.zeilenabstand + self.schritt
                if kurz and self.feld.grenze is not None:
                    # Mit genauer Grenze liegt der Ring an der Wand bis 0,015 mm am Erlaubten: Der
                    # kurze Weg quer muss nachgerechnet halten (das Raster sähe es nicht).
                    dicht = max(2, int(math.ceil(weg / 0.1)) + 1)
                    kurz = bool(
                        self.feld.grenze.erlaubt_an(
                            np.linspace(self.ort[0], p0[0], dicht),
                            np.linspace(self.ort[1], p0[1], dicht),
                        ).all()
                    )
                elif kurz and ring.streng is not None:
                    # Auf den genauen Ring in der spitzen Ecke (_genau): Er liegt dort, wo das
                    # Raster nichts mehr erlaubt – auch der kurze Weg quer wird nachgerechnet.
                    kurz = _dicht_erlaubt(ring.streng, [self.ort[0], p0[0]], [self.ort[1], p0[1]])
                if (
                    self.frei(qx, qy)
                    or kurz
                    or (
                        self.eckenboegen
                        and ring.genau
                        and ring.streng is None
                        and self.frei(qx, qy, True, 2.0 * self.schwelle)
                    )
                ):
                    punkt = bn.Punkt(False, p0[0], p0[1], self.lage)
                    laenge += bn.weg(punkte[-1], punkt)
                    punkte.append(punkt)
                    angehaengt = True
            elif weg <= _WINZIG:
                angehaengt = True
            if angehaengt:
                self.st.anschluesse += 1
        ein = (
            None
            if angehaengt
            else kb._anfahrt(p0, t0, self.r_ein, self.gerade, self.frei, True, self.frei_rechts)
        )
        seitlich = None if angehaengt or ein is not None else self._seitlich(p0, t0)
        if not angehaengt and ein is None and seitlich is None and ganz and not self.gedreht:
            # Ein ganzer Ring, an dessen Anfang kein Eingang passt: anderswo anfangen, wo einer
            # passt – der Spitze am nächsten (die Zwickel neben einer Insel, P-2026-10-01-26).
            m = self._eingang_irgendwo(proben, stellen)
            if m is not None:
                grund = np.asarray(stellen[:-1])
                gedreht = np.concatenate([np.roll(grund, -m), grund[m : m + 1]])
                self.gedreht = True
                try:
                    return self._lauf(ring, gedreht, hinten, True)
                finally:
                    self.gedreht = False
        if not angehaengt and ein is None and seitlich is None and not ganz and self.verschieben:
            # Kein Eingang am Anfang (dahinter die Insel, daneben noch Material): weiter vorn
            # suchen – das Anfangsstück kommt nach den Ringen um die Insel nach.
            m = self._eingang_voraus(proben, stellen)
            if m is not None:
                self.reste.append((ring, stellen[: m + 1]))
                self.st.nachgeholt += 1
                return self._lauf(ring, stellen[m:], hinten, False)
        aussen = laengs = None
        if not angehaengt and ein is None and seitlich is None:
            aussen = self._von_aussen(p0)
            if aussen is None:
                laengs = self._von_aussen_laengs(p0, t0, ganz)
        if not angehaengt:
            # Senkrecht hinauf (knapp über das Rohteil), hin, hinab bis knapp über die Lage –
            # oder, bei Manuels Räumen, unten außen um das Rohteil herum (_rueckweg_aussen). Oben
            # gleich dorthin, wo es hinabgeht – bis 0.280.8 erst über den Anfang des Laufs, dann
            # daneben (an der Formschräge zwölf Umwege in der Tasche).
            start = next(
                (
                    q
                    for q in (ein.aussen if ein is not None else None, seitlich, aussen, laengs)
                    if q is not None
                ),
                p0,
            )
            unten_hin = (
                self.eckenboegen and (ein is not None or seitlich is not None)
            ) and self._rueckweg_aussen(start)
            bogen_ab = None  # hier beginnt das Einfahren, wenn es daneben hinabgeht
            if self.hinab_daneben and not unten_hin and (ein is not None or seitlich is not None):
                daneben = self._daneben_hinab(start)
                if daneben is not None:
                    bogen_ab, start = start, daneben
            hoch = self.knapp if self.unten else w.sicher
            if not unten_hin:
                if self.unten and self.ort is not None:
                    punkte.append(bn.Punkt(True, self.ort[0], self.ort[1], hoch))
                punkte.append(bn.Punkt(True, start[0], start[1], hoch))
            if ein is not None:
                # Eintauchen im Freien oder in der Luft, dann tangential hinein.
                if not unten_hin:
                    knapp = self._hinab(start, hoch)
                    punkte.append(bn.Punkt(True, start[0], start[1], knapp))
                    punkte.append(bn.Punkt(False, start[0], start[1], self.lage, True))
                    laenge += self._zum_bogen(bogen_ab)
                laenge += kb._anfahrt_punkte(punkte, ein, self.lage, hinein=True)
                self.st.einfahrten += 1
            elif seitlich is not None:
                # Eintauchen im Freien neben der Bahn, dann quer hinein (hinter dem Anfang ist
                # Gesperrtes – etwa die Insel, an der der Ring abriss).
                if not unten_hin:
                    knapp = self._hinab(start, hoch)
                    punkte.append(bn.Punkt(True, start[0], start[1], knapp))
                    punkte.append(bn.Punkt(False, start[0], start[1], self.lage, True))
                    laenge += self._zum_bogen(bogen_ab)
                punkt = bn.Punkt(False, p0[0], p0[1], self.lage)
                laenge += bn.weg(punkte[-1], punkt)
                punkte.append(punkt)
                self.st.seitlich += 1
            elif aussen is not None:
                # Daneben steht nichts (der Rand des Rohteils, schon Geräumtes): dort hinab und
                # quer hinein – mit vollem ap von außen statt Helix oder Rampe (Manuel,
                # 2026-10-12, am Ring: „du bist hier auserhalb vom rohteil ... warum zirkulierst
                # du da nach unten“; Spezifikation Strategien, Abschnitt 5).
                knapp = self._hinab(aussen, hoch)
                punkte.append(bn.Punkt(True, aussen[0], aussen[1], knapp))
                punkte.append(bn.Punkt(False, aussen[0], aussen[1], self.lage, True))
                punkt = bn.Punkt(False, p0[0], p0[1], self.lage)
                laenge += bn.weg(punkte[-1], punkt)
                punkte.append(punkt)
                self.st.seitlich += 1
            elif laengs is not None:
                # Der Lauf beginnt am Rand des Rohteils: rückwärts in Bahnrichtung verlängert liegt
                # Luft – dort hinab und längs hinein, mit dem Eingriff der Bahn selbst (Grundsatz
                # Einfahren 1; am Flansch fuhr das Räumen sonst in den Ecken des Rohteils eine
                # Rampe hin und her, Manuel, 2026-10-18: „alle Zickzack einfahren weg“).
                knapp = self._hinab(laengs, hoch)
                punkte.append(bn.Punkt(True, laengs[0], laengs[1], knapp))
                punkte.append(bn.Punkt(False, laengs[0], laengs[1], self.lage, True))
                punkt = bn.Punkt(False, p0[0], p0[1], self.lage)
                laenge += bn.weg(punkte[-1], punkt)
                punkte.append(punkt)
                self.st.einfahrten += 1
            elif self._nichts_unter(p0):
                # Unter der Stirn steht nichts (neben dem Rohteil, schon geräumt): senkrecht hinab
                # – keine Helix, keine Rampe in der Luft (Manuel, 2026-10-12, am Ring: „du bist
                # hier auserhalb vom rohteil ... warum zirkulierst du da nach unten“).
                knapp = self._hinab(p0, hoch)
                punkte.append(bn.Punkt(True, p0[0], p0[1], knapp))
                punkte.append(bn.Punkt(False, p0[0], p0[1], self.lage, True))
            else:
                # Im Material: über die Rampe hinab – rundum auf einem ganzen Ring (dann der
                # Ring in der Tiefe, ab dort, wo die Rampe ankam), sonst längs des Laufs hin
                # und her.
                oben_hier = self.vorige
                knapp = min(hoch, self._material_oben(p0) + w.sicherheit)
                # Wo vorzubohren wäre: am Anfang des Laufs – bei der Helix des Morphs in der Tasche
                # in ihrer Mitte (eintauch_ort), nicht an ihrem Anfang auf dem Kreis.
                stelle = self.eintauch_ort or p0
                self.st.eintauchen.append((float(stelle[0]), float(stelle[1]), float(self.lage)))
                # Ein ganzer Ring rundum hinab – außer er kehrt um (ein schmaler Zipfel: die Rampe
                # rundum wäre dort das Zickzack, am Ring von vorn viermal; Manuel, 2026-10-18:
                # „alle Zickzack einfahren weg“), dann die Helix, wenn eine passt.
                helix = (
                    None
                    if ganz and not _kehrt_um(proben.x[stellen], proben.y[stellen])
                    else self._helix_radius(p0)
                )
                if helix is not None:
                    # Eine Helix statt der Rampe hin und her (Manuel, 2026-10-12; Spezifikation
                    # Strategien, Abschnitt 5) – über dem höchsten Material auf dem Kreis.
                    kreis = [
                        (p0[0] + helix * math.cos(t), p0[1] + helix * math.sin(t))
                        for t in np.linspace(0.0, 2 * math.pi, 8, endpoint=False)
                    ]
                    oben_kreis = max(self._material_oben(q) for q in kreis)
                    knapp = min(hoch, max(oben_kreis, self._material_oben(p0)) + w.sicherheit)
                    punkte.append(bn.Punkt(True, p0[0], p0[1], knapp))
                    laenge += kb._helix_hinab(punkte, p0, helix, knapp, oben_hier, self.lage, w)
                else:
                    # Weiß die Lage, wo das Material längs der Rampe endet (3D-Schruppen als Rest
                    # oder mit Materialstand), beginnt die Rampe dort statt an der vorigen Lage –
                    # im Tal zwischen zwei Kuppeln rampte der Restfräser sonst 3 mm in der Luft.
                    ab = self._rampe_ab(x, y)
                    if ab < oben_hier - GLEICH:
                        oben_hier = ab
                        knapp = min(knapp, ab + w.sicherheit)
                    punkte.append(bn.Punkt(True, p0[0], p0[1], knapp))
                    punkte.append(bn.Punkt(False, p0[0], p0[1], oben_hier, True))
                    self.st.rampen += 1
                    self.st.rampen_bei.append((getattr(self, "kennung", ""), int(len(stellen))))
                    if ganz:
                        laenge += self._rampe_rundum(ring, stellen, oben_hier)
                        return self._fertig(ring, laenge, ein)
                    laenge += kb._rampe(punkte, None, x, y, self.lage, oben_hier, w, self.schritt)
        if self.eckenboegen:
            laenge += self._bahn_mit_ecken(ring, stellen, hinten)
        else:
            laenge += kb._bahnpunkte(
                punkte, segmente, proben, stellen, self.lage, hinten, w.austritt, r
            )
        self._fertig(ring, laenge, ein, x, y, p1)

    def _aussen(self, p):
        """Wie weit die Stirn an (x, y) neben dem Rohteil liegt (mm; 0: sie berührt es)."""
        x0, x1, y0, y1 = self.w.rohteil
        dx = max(x0 - p[0], 0.0, p[0] - x1)
        dy = max(y0 - p[1], 0.0, p[1] - y1)
        return math.hypot(dx, dy) - self.r

    def _kasten_frei(self, p, q):
        """Steht im Kasten um p und q (um R + eine Zelle breiter) nichts mehr, und ist dort
        nichts gesperrt?"""
        feld = self.feld
        weit = self.r + feld.schritt
        i0, j0 = feld.zellen([min(p[0], q[0]) - weit], [min(p[1], q[1]) - weit])
        i1, j1 = feld.zellen([max(p[0], q[0]) + weit], [max(p[1], q[1]) + weit])
        a0, b0, a1, b1 = int(i0[0]), int(j0[0]), int(i1[0]) + 1, int(j1[0]) + 1
        if not feld.im_raster([p[0], q[0]], [p[1], q[1]]).all():
            return False
        kasten_roh = feld.rohteil_zellen[a0:a1, b0:b1] & ~feld.frei[a0:a1, b0:b1]
        if kasten_roh.any():
            return False
        return bool(self.erlaubt[a0:a1, b0:b1].all())

    def _rueckweg_frei(self, p, q):
        """Von p nach q unten im Eilgang durchs Freie (Zellen, deren Stirn kein Material mehr
        trifft, nicht gesperrt) – um das Gesperrte herum: der kürzeste Weg im Raster
        (_geodaetisch), in so wenige gerade Sätze gefasst, dass der Kasten um jeden frei bleibt
        (_kasten_frei). Gibt zurück, ob die Spitze nun bei q steht."""
        feld = self.feld
        gitter = np.meshgrid(feld.xs, feld.ys, indexing="ij")
        material = feld.rohteil_zellen & ~feld.frei & feld.im_raster(*gitter)
        frei = ~feld.aufweiten(material, self.r + feld.schritt) & self.erlaubt
        iq, jq = feld.zellen([q[0]], [q[1]])
        ip, jp = feld.zellen([p[0]], [p[1]])
        ziel = (int(iq[0]), int(jq[0]))
        ort = (int(ip[0]), int(jp[0]))
        frei[ziel] = frei[ort] = True
        start = np.full(frei.shape, np.inf)
        start[ziel] = 0.0
        G = _geodaetisch(start, frei, feld.schritt)
        if not np.isfinite(G[ort]):
            return False
        # Bergab von der Spitze zum Ziel.
        weg = [ort]
        i, j = ort
        for _ in range(frei.size):
            if (i, j) == ziel:
                break
            beste, naechste = G[i, j], None
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    a, b = i + di, j + dj
                    if (di or dj) and 0 <= a < feld.nx and 0 <= b < feld.ny and G[a, b] < beste:
                        beste, naechste = G[a, b], (a, b)
            if naechste is None:
                return False
            i, j = naechste
            weg.append((i, j))
        else:
            return False
        punkte = [(float(feld.xs[i]), float(feld.ys[j])) for i, j in weg]
        punkte[0], punkte[-1] = (float(p[0]), float(p[1])), (float(q[0]), float(q[1]))

        def korridor_frei(a, b):
            """Bleibt die Stirn auf der Geraden von a nach b im Freien?"""
            n = max(1, int(math.ceil(math.dist(a, b) / feld.schritt)))
            xs = a[0] + (b[0] - a[0]) * np.arange(n + 1) / n
            ys = a[1] + (b[1] - a[1]) * np.arange(n + 1) / n
            return bool(frei[feld.zellen(xs, ys)].all())

        # In wenige gerade Sätze fassen: so weit voraus, wie der Korridor frei bleibt. Im Eilgang,
        # wo auch der Kasten frei ist (die Achsen dürfen einzeln fahren); sonst im Schnellvorschub
        # (G1, RUECKWEG × F – wie nut_bahn: im Eilgang fährt nicht jede Steuerung gerade). Wird
        # der Weg im Schnellvorschub länger als ADAPTIV_HALTEN · D, ist Abheben schneller.
        saetze = []
        k = 0
        while k < len(punkte) - 1:
            m = len(punkte) - 1
            while m > k + 1 and not korridor_frei(punkte[k], punkte[m]):
                m -= 1
            saetze.append((punkte[m], self._kasten_frei(punkte[k], punkte[m])))
            k = m
        langsam = sum(
            math.dist(a, b)
            for (a, _e), (b, eil) in zip([(punkte[0], True)] + saetze, saetze, strict=False)
            if not eil
        )
        if langsam > ADAPTIV_HALTEN * 2.0 * self.r:
            return False
        for (x, y), eil in saetze:
            if math.hypot(x - self.st.punkte[-1].x, y - self.st.punkte[-1].y) > _WINZIG:
                if eil:
                    self.st.punkte.append(bn.Punkt(True, x, y, self.lage))
                else:
                    self.st.punkte.append(bn.Punkt(False, x, y, self.lage, anteil=RUECKWEG))
        return True

    def _rueckweg_aussen(self, start):
        """Manuels Räumen: Von der Spitze (unten, neben dem Rohteil) zu `start` (auch neben dem
        Rohteil) unten im Eilgang außen herum – auf dem Rechteck RUECKLAUF_ABSTAND neben dem
        Rohteil, achsparallel (auch ein Eilgang, der die Achsen einzeln fährt, bleibt so
        draußen), statt hinauf, hin und wieder hinab. Gibt zurück, ob die Spitze nun bei `start`
        steht."""
        if not self.unten or self.ort is None:
            return False
        x0, x1, y0, y1 = self.w.rohteil
        punkte = self.st.punkte
        p, q = self.ort, start
        # Gerade hin, wenn im Kasten um beide Punkte (um R breiter) nichts mehr steht und nichts
        # gesperrt ist – so bleibt auch ein Eilgang, der die Achsen einzeln fährt, im Freien.
        if self._kasten_frei(p, q):
            punkte.append(bn.Punkt(True, float(q[0]), float(q[1]), self.lage))
            return True
        if self._aussen(p) < -1.0 or self._aussen(q) < -1.0:
            return self._rueckweg_frei(p, q)
        a = self.r + RUECKLAUF_ABSTAND
        ecken = [(x0 - a, y0 - a), (x1 + a, y0 - a), (x1 + a, y1 + a), (x0 - a, y1 + a)]

        def auf_dem_rahmen(p):
            """(Kante, Weg auf ihr, Punkt): der nächste Punkt des Rahmens zu p."""
            beste = None
            for k in range(4):
                a_, b_ = ecken[k], ecken[(k + 1) % 4]
                lx, ly = b_[0] - a_[0], b_[1] - a_[1]
                l2 = lx * lx + ly * ly
                t = min(max(((p[0] - a_[0]) * lx + (p[1] - a_[1]) * ly) / l2, 0.0), 1.0)
                q = (a_[0] + lx * t, a_[1] + ly * t)
                d = math.hypot(q[0] - p[0], q[1] - p[1])
                if beste is None or d < beste[0]:
                    beste = (d, k, t * math.sqrt(l2), q)
            return beste[1:]

        laengen = [
            math.hypot(ecken[(k + 1) % 4][0] - ecken[k][0], ecken[(k + 1) % 4][1] - ecken[k][1])
            for k in range(4)
        ]
        umfang = sum(laengen)
        k_a, s_a, q_a = auf_dem_rahmen(self.ort)
        k_b, s_b, q_b = auf_dem_rahmen(start)
        w_a = sum(laengen[:k_a]) + s_a
        w_b = sum(laengen[:k_b]) + s_b
        vor = (w_b - w_a) % umfang
        folge = [q_a]
        if vor <= umfang - vor:
            k = k_a
            while k != k_b:
                k = (k + 1) % 4
                folge.append(ecken[k])
        else:
            k = k_a
            while k != k_b:
                folge.append(ecken[k])
                k = (k - 1) % 4
        folge.append(q_b)
        folge.append((start[0], start[1]))
        for p in folge:
            if math.hypot(p[0] - punkte[-1].x, p[1] - punkte[-1].y) > _WINZIG:
                punkte.append(bn.Punkt(True, float(p[0]), float(p[1]), self.lage))
        return True

    def _bahn_mit_ecken(self, ring, stellen, hinten):
        """Die Sätze des Laufs wie kb._bahnpunkte – aber an jeder scharfen Ecke zur Materialseite
        (ab ECKE_BOGEN Grad, zwischen zwei Geraden) Eckenbögen: Beim Drehen auf der Stelle
        schnitte der Fräser die Sichel zwischen dem Ring davor und diesem auf einmal (Last bis
        3 ae). Stattdessen hält er vor der Ecke an (bei Q1, dem Lot von der Ecke des Rings davor
        C1 auf die Gerade) und fährt um C1 Bögen, je ae weiter hinaus bis zur Ecke dieses Rings
        – im Gleichlauf, zurück über die freie Innenseite im Schnellvorschub (wie die Halbkreise
        der Nut, Manuel 2026-10-03) –, der letzte endet auf der zweiten Geraden. Gibt die Länge
        zurück."""
        w, r = self.w, self.r
        proben, segmente = ring.proben, ring.segmente
        seg = proben.segment
        ae = w.zeilenabstand
        punkte = self.st.punkte
        # An engen Bögen von dem Material weg (_enge) so viel weniger Vorschub, wie der Streifen
        # dort länger ist als der Weg: Die Last je Zeit bleibt bei ae (Vorschub nach Eingriff).
        anteile = np.minimum(
            1.0,
            bn.LAST_DAUERND
            / _enge(ring, r, ae, material_links=self.frei_rechts, schritt=self.schritt),
        )
        ecken = []
        n = len(stellen)
        # Die Richtung vor und nach einer Ecke über ECKE_BLICK mm gemessen: Die Höhenlinien
        # wellen sich im Raster um Hundertstel, zwei Wellenstücke knicken bis 50° – das ist
        # keine Ecke. Je Ecke die Stelle mit dem größten Knick.
        blick = max(2, int(round(ECKE_BLICK / self.schritt)))
        px, py = proben.x[stellen], proben.y[stellen]
        kandidaten = []
        if ae >= 0.75 * r:
            n = 0  # die dünne Lage (ae = R, bahn.DUENN): keine Ecken – die Sichel ist das Band
        for pos in range(blick, n - blick):
            i, h = int(stellen[pos]), int(stellen[pos - 1])
            if seg[i] == seg[h]:
                continue
            s1, s2 = segmente[int(seg[h])], segmente[int(seg[i])]
            if s1.bogen is not None or s2.bogen is not None:
                continue
            u1 = kb._einheit(float(px[pos] - px[pos - blick]), float(py[pos] - py[pos - blick]))
            u2 = kb._einheit(float(px[pos + blick] - px[pos]), float(py[pos + blick] - py[pos]))
            kreuz = u1[0] * u2[1] - u1[1] * u2[0]
            zum_material = kreuz < 0 if not self.frei_rechts else kreuz > 0
            beta = math.acos(min(max(u1[0] * u2[0] + u1[1] * u2[1], -1.0), 1.0))
            if not zum_material or math.degrees(beta) < ECKE_BOGEN or beta > math.radians(150):
                continue
            kandidaten.append((pos, u1, u2, beta))
        kandidaten.sort(key=lambda k: -k[3])
        belegt = set()
        for pos, u1, u2, beta in kandidaten:
            if any(abs(pos - p) <= blick for p in belegt):
                continue
            belegt.add(pos)
            ecken.append((pos, u1, u2, beta))
        ecken.sort(key=lambda k: k[0])
        n = len(stellen)
        laenge = 0.0
        von = 0
        for pos, u1, u2, beta in ecken:
            c2 = (float(proben.x[stellen[pos]]), float(proben.y[stellen[pos]]))
            alpha = math.pi - beta  # der Winkel zwischen den Geraden auf der Materialseite
            d = ae / math.sin(alpha / 2.0)  # so weit liegt die Ecke des Rings davor außen
            # Die Normalen zur Materialseite und die Halbierende nach außen (zur freien Seite).
            n1 = (u1[1], -u1[0]) if not self.frei_rechts else (-u1[1], u1[0])
            n2 = (u2[1], -u2[0]) if not self.frei_rechts else (-u2[1], u2[0])
            b = kb._einheit(u1[0] - u2[0], u1[1] - u2[1])
            c1 = (c2[0] + d * b[0], c2[1] + d * b[1])
            q1 = (c1[0] + ae * n1[0], c1[1] + ae * n1[1])  # das Lot auf die erste Gerade
            # Der Lauf muss vor Q1 beginnen und hinter der Ecke weitergehen – sonst bleibt sie
            # scharf. Steht in der Sichel nichts mehr (der erste Ring, die Luft), auch.
            x, y = proben.x[stellen], proben.y[stellen]
            weg = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
            weg_q1 = weg[pos] - math.hypot(q1[0] - c2[0], q1[1] - c2[1])
            if weg_q1 <= weg[von] + self.schritt or weg[pos] >= weg[-1] - self.schritt:
                continue
            if self._sichel_leer(c1, c2):
                continue
            # Bis Q1 (das letzte Stück gerade), ohne Austritt.
            bis = int(np.searchsorted(weg, weg_q1 - GLEICH))  # die erste Stelle hinter Q1
            if bis > von + 1:
                laenge += kb._bahnpunkte(
                    punkte, segmente, proben, stellen[von:bis], self.lage, False, w.austritt, r,
                    anteile,
                )  # fmt: skip
            laenge += nb._hin(punkte, q1[0], q1[1], self.lage)
            # Die Bögen um C1: von der Normalen der zweiten Geraden zu der der ersten, je ae
            # weiter hinaus; zurück über die Innenseite im Schnellvorschub.
            anzahl = max(1, int(math.ceil(d / ae - 1e-9)))
            uhr = self.frei_rechts  # Gleichlauf: gegen den Uhrzeigersinn um C1 (Material rechts)
            von_winkel = math.atan2(n2[1], n2[0])
            drehung = -beta if uhr else beta
            sehnen = 0.0
            # Von Q1 über C1 (die Stirn reicht dort nur bis R: nichts Neues) nach innen.
            sehnen += nb._hin(punkte, c1[0], c1[1], self.lage, anteil=RUECKWEG)
            for k in range(1, anzahl + 1):
                rk = d * k / anzahl
                a_k = (c1[0] + rk * math.cos(von_winkel), c1[1] + rk * math.sin(von_winkel))
                if k > 1:
                    # Zurück über die Innenseite auf dem Radius des Bogens davor (geräumt).
                    r_vor = d * (k - 1) / anzahl
                    a_vor = (
                        c1[0] + r_vor * math.cos(von_winkel),
                        c1[1] + r_vor * math.sin(von_winkel),
                    )
                    sehnen += nb._hin(punkte, a_vor[0], a_vor[1], self.lage, anteil=RUECKWEG)
                laenge += nb._hin(punkte, a_k[0], a_k[1], self.lage)  # radial hinaus, schneidend
                bis_winkel = von_winkel + drehung
                laenge += nb._bogen(
                    punkte, c1, rk, von_winkel, bis_winkel, self.lage, self.lage, uhr
                )
                self._merke_bogen(c1, rk, von_winkel, bis_winkel)
            laenge += sehnen
            # Zur Ecke – die Sichel ist weg, das Drehen dort schneidet nichts mehr – und weiter.
            laenge += nb._hin(punkte, c2[0], c2[1], self.lage)
            self.st.ecken += 1
            von = pos
        if von < n - 1:
            rest = stellen[von:] if von > 0 else stellen
            laenge += kb._bahnpunkte(
                punkte, segmente, proben, rest, self.lage, hinten, w.austritt, r, anteile
            )
        return laenge

    def _sichel_leer(self, c1, c2):
        """Steht in der Sichel – unter der Stirn an der Ecke C2, aber nicht mehr unter der an
        C1 (der Ecke des Rings davor) – kaum noch Material? Dann braucht die Ecke keine Bögen
        (der erste Ring, die Luft, ein Rand, den die Nut schon nahm)."""
        feld, r = self.feld, self.r
        i, j = feld.zellen([c2[0]], [c2[1]])
        m = feld._m
        a0, b0 = max(int(i[0]) - m, 0), max(int(j[0]) - m, 0)
        a1, b1 = min(int(i[0]) + m + 1, feld.nx), min(int(j[0]) + m + 1, feld.ny)
        if a1 <= a0 or b1 <= b0:
            return True
        gx = feld.xs[a0:a1][:, None]
        gy = feld.ys[b0:b1][None, :]
        unter_c2 = (gx - c2[0]) ** 2 + (gy - c2[1]) ** 2 <= r * r
        unter_c1 = (gx - c1[0]) ** 2 + (gy - c1[1]) ** 2 <= r * r
        sichel = unter_c2 & ~unter_c1
        if not sichel.any():
            return True
        roh = feld.rohteil_zellen[a0:a1, b0:b1] & ~feld.frei[a0:a1, b0:b1]
        return float((sichel & roh).sum()) / float(sichel.sum()) < SICHEL_VOLL

    def _merke_bogen(self, mitte, radius, von, bis):
        """Die Zellen unter der Stirn längs des Bogens als frei merken."""
        anzahl = max(2, int(math.ceil(abs(bis - von) * radius / self.schritt)) + 1)
        t = np.linspace(von, bis, anzahl)
        self.feld.merke(mitte[0] + radius * np.cos(t), mitte[1] + radius * np.sin(t))

    def _zum_bogen(self, ort):
        """Nach dem Hinab daneben (_daneben_hinab): gerade zum Anfang des Einfahrens `ort`; gibt
        die Länge zurück (0 ohne `ort`)."""
        if ort is None:
            return 0.0
        punkte = self.st.punkte
        punkt = bn.Punkt(False, float(ort[0]), float(ort[1]), self.lage)
        weg = bn.weg(punkte[-1], punkt)
        punkte.append(punkt)
        return weg

    def _luft_unter(self, p):
        """Steht unter der Stirn an `p` auf dieser Lage gar nichts – nicht nur nichts, was diese
        Lage noch nehmen will (_Lage3D sieht auch die Höhen)?"""
        return self._nichts_unter(p)

    def _daneben_hinab(self, start):
        """Beginnt das Einfahren über Material – es darf bis zur `schwelle` unter die Stirn ragen –,
        der nächste Punkt daneben, unter dem nichts steht, bis 2 R weit und mit freiem Weg zu
        `start`; None, wenn schon `start` in der Luft liegt oder es keinen gibt. Regel 1 zum
        Einfahren: senkrecht in der Luft hinab, dann seitlich hinein. Bei breiten Zeilen (die Lage
        über dem Teil: bis 0,8 R) endet der Bogen so nah am Rohteil, dass er über ihm beginnt – am
        vollen Rohteil tauchte der Fräser dort 1,4 mm überdeckt 2,4 mm tief senkrecht ein (B-036).
        """
        if self._luft_unter(start):
            return None
        weiten = np.arange(self.schritt, 2.0 * self.r + self.schritt, self.schritt)
        winkel = np.linspace(0.0, 2 * math.pi, 16, endpoint=False)
        qx = start[0] + weiten[:, None] * np.cos(winkel)[None, :]
        qy = start[1] + weiten[:, None] * np.sin(winkel)[None, :]
        leer = self.feld.im_raster(qx.ravel(), qy.ravel())
        leer[leer] = self.feld.ungeschnitten(qx.ravel()[leer], qy.ravel()[leer]) <= 0.0
        for k in np.flatnonzero(leer).tolist():  # die nächsten zuerst
            q = (float(qx.ravel()[k]), float(qy.ravel()[k]))
            if not self._luft_unter(q):
                continue
            weite = float(weiten[k // len(winkel)])
            weiter = (weite + LUFT_DANEBEN + self.schritt) / weite
            aussen = (
                start[0] + (q[0] - start[0]) * weiter,
                start[1] + (q[1] - start[1]) * weiter,
            )
            anzahl = max(2, int(math.ceil(weite * weiter / self.schritt)) + 1)
            for ort in (aussen, q):  # ein Stück weiter draußen, wo auch dort Luft ist
                wx = np.linspace(ort[0], start[0], anzahl)
                wy = np.linspace(ort[1], start[1], anzahl)
                if self.frei(wx, wy) and self._luft_unter(ort):
                    return ort
        return None

    def _von_aussen(self, p0):
        """Ein Punkt neben `p0` (ein bis zwei Fräserradien weit), unter dessen Stirn nichts
        Ungeschnittenes steht und von dem der Weg quer zu `p0` erlaubt ist (nicht ins Teil) –
        None, wenn keiner. Unter der Stirn an `p0` selbst muss etwas stehen, sonst taucht er dort
        ein (_nichts_unter)."""
        if self._nichts_unter(p0):
            return None
        # Nicht mehr unter der Stirn als bei einem Zeilenabstand: sonst würde quer hinein ein
        # Stoß in voller Breite mit vollem ap – dann lieber die Helix.
        h = min(max(self.w.zeilenabstand, 0.0), 2 * self.r)
        r = self.r
        segment = r * r * math.acos((r - h) / r) - (r - h) * math.sqrt(max(2 * r * h - h * h, 0.0))
        if float(self.feld.ungeschnitten([p0[0]], [p0[1]])[0]) > segment / (math.pi * r * r):
            return None
        winkel = np.linspace(0.0, 2 * math.pi, 16, endpoint=False)
        for weite in (self.r + self.w.zeilenabstand, 2 * self.r):
            for t in winkel:
                q = (p0[0] + weite * math.cos(t), p0[1] + weite * math.sin(t))
                anzahl = max(2, int(math.ceil(weite / self.schritt)) + 1)
                qx = np.linspace(q[0], p0[0], anzahl)
                qy = np.linspace(q[1], p0[1], anzahl)
                if not (self.feld.im_raster(qx, qy).all() and self._erlaubt_bei(qx, qy)):
                    continue
                if self._nichts_unter(q):
                    return q
        return None

    def _von_aussen_laengs(self, p0, t0, ganz):
        """Ein Punkt in der Luft vor `p0` – auf der Verlängerung des Laufs rückwärts (gegen `t0`),
        sonst um 30, 60, 90° davon weggedreht, bis drei Radien weit –, unter dessen Stirn nichts
        steht (im Raster nichts Ungeschnittenes, außerhalb: neben dem Rohteil) und der Weg von dort
        nicht ins Teil geht; None, wenn keiner oder der Lauf ein ganzer Ring ist (der beginnt
        nicht am Rand)."""
        if ganz:
            return None
        feld = self.feld
        # Nicht ins Teil: die Hüllfläche liegt unter der Lage (das Erlaubte des Laufs grenzt
        # dazu auf das Gebiet über den gewählten Flächen ein – davor ist hier die Luft).
        teil_frei = feld.roh + feld.zugabe <= self.lage + GLEICH
        for grad in (0.0, 30.0, -30.0, 60.0, -60.0, 90.0, -90.0):
            w_ = math.radians(grad)
            rx = -(t0[0] * math.cos(w_) - t0[1] * math.sin(w_))
            ry = -(t0[0] * math.sin(w_) + t0[1] * math.cos(w_))
            for d in np.arange(self.schritt, 3.0 * self.r + self.schritt, self.schritt):
                q = (p0[0] + rx * float(d), p0[1] + ry * float(d))
                anzahl = max(2, int(math.ceil(float(d) / self.schritt)) + 1)
                qx = np.linspace(q[0], p0[0], anzahl)
                qy = np.linspace(q[1], p0[1], anzahl)
                drin = feld.im_raster(qx, qy)
                # Die letzten zwei Zellen vor p0 nicht: Der genaue Ring an der Wand liegt im
                # Raster eine Zelle im Gesperrten (wie frei(ohne_sperre)).
                weg = drin & (np.hypot(qx - p0[0], qy - p0[1]) > 2.0 * self.schritt)
                if weg.any() and not feld.bei(teil_frei, qx[weg], qy[weg]).all():
                    break  # in dieser Richtung ginge es ins Teil
                if not drin[0]:
                    # Außerhalb des Rasters ist Luft (es umfasst das Rohteil): weiter, bis die
                    # Stirn neben dem Rohteil liegt.
                    if self._aussen(q) > 0.0:
                        return q
                    continue
                if self._nichts_unter(q):
                    return q
        return None

    def _nichts_unter(self, p):
        """Steht unter der Stirn an `p` nichts Ungeschnittenes (eine Zelle Zugabe rundum, wie
        _hinab)?"""
        d = self.schritt
        xs = [p[0], p[0] + d, p[0] - d, p[0], p[0]]
        ys = [p[1], p[1], p[1], p[1] + d, p[1] - d]
        return float(np.max(self.feld.ungeschnitten(xs, ys))) <= 0.0

    def _hinab(self, start, hoch):
        """Bis wohin der Eilgang über `start` hinab darf: knapp über die Lage, wenn unter der
        Stirn nichts mehr steht – sonst nur knapp über das Material (ein wenig ungeschnittenes
        Rohteil darf die Stirn beim Einfahren treffen, aber im Vorschub, nicht im Eilgang; der
        Prüfstand fand 189 mm³ im Eilgang, P-2026-10-01-26)."""
        knapp = min(hoch, self.lage + self.w.sicherheit)
        # Mit einer Zelle Zugabe rundum (das Raster rundet auf Knoten): Streift die Stirn das
        # Rohteil nur am Rand, zählt die Simulation die Randzelle mit (1 mm³ am Absatz,
        # P-2026-10-01-49).
        d = self.schritt
        xs = [start[0], start[0] + d, start[0] - d, start[0], start[0]]
        ys = [start[1], start[1], start[1], start[1] + d, start[1] - d]
        if float(np.max(self.feld.ungeschnitten(xs, ys))) <= 0.0:
            return knapp
        if self.stand_hoehe is not None:  # mit Materialstand: über dem Material unter der Stirn
            oben = self.feld.hoechstes(self.stand_hoehe, start[0], start[1], self.lage)
            return min(hoch, max(knapp, oben + self.w.sicherheit))
        return min(hoch, max(knapp, self._material_oben() + self.w.sicherheit))

    def _rampe_ab(self, x, y):
        """Ab welcher Höhe die Rampe längs der Stellen (x, y) im Material sein kann: die vorige
        Lage (_Lage3D weiß es genauer)."""
        return self.vorige

    def _material_oben(self, ort=None):
        """Bis wohin das Material über der Spitze reichen kann: die vorige Lage – über der
        ersten Lage die Decke (das Rohteil, auch wenn die Fläche in einer Tasche tiefer
        beginnt). Mit Materialstand auch, was unter der Stirn über `ort` höher steht (ein Rest
        am Gesperrten, den die Lagen nicht nehmen)."""
        oben = self.vorige if self.vorige < self.oben - GLEICH else self.decke
        if self.stand_hoehe is not None and ort is not None:
            oben = max(oben, self.feld.hoechstes(self.stand_hoehe, ort[0], ort[1], self.lage))
        return oben

    def _fertig(self, ring, laenge, ein, x=None, y=None, ende=None):
        """Nach dem Lauf: das Freie merken, wo die Spitze steht, die Zähler."""
        if x is None:
            x, y = ring.proben.x, ring.proben.y
        self.feld.merke(x, y)
        if ein is not None:
            self.feld.merke(
                [ein.aussen[0], ein.bogen_punkt[0]], [ein.aussen[1], ein.bogen_punkt[1]]
            )
        letzter = self.st.punkte[-1]
        self.unten = True
        self.ort = ende if ende is not None else (float(letzter.x), float(letzter.y))
        self.st.laenge += laenge
        self.st.laeufe += 1
        self.st.z_min = min(self.st.z_min, self.lage)

    def _eingang_voraus(self, proben, stellen):
        """Die erste Stelle (Index in `stellen`, ab 1) innerhalb von 3 R, an der ein Eingang
        passt – tangential oder quer; None, wenn keine."""
        x, y = proben.x[stellen], proben.y[stellen]
        weg = 0.0
        for m in range(1, len(stellen) - 1):
            weg += math.hypot(float(x[m] - x[m - 1]), float(y[m] - y[m - 1]))
            if weg > 3.0 * self.r:
                return None
            p = (float(x[m]), float(y[m]))
            t = kb._einheit(float(x[m + 1] - x[m]), float(y[m + 1] - y[m]))
            if (
                kb._anfahrt(p, t, self.r_ein, self.gerade, self.frei, True, self.frei_rechts)
                is not None
            ):
                return m
            if self._seitlich(p, t) is not None:
                return m
        return None

    def _eingang_irgendwo(self, proben, stellen):
        """Die Stelle (Index in `stellen`) auf einem ganzen Ring, an der ein Eingang passt –
        tangential oder quer –, der Spitze am nächsten; None, wenn nirgends."""
        grund = np.asarray(stellen[:-1])
        n = len(grund)
        if n < 3:
            return None
        x, y = proben.x[grund], proben.y[grund]
        if self.ort is None:
            reihenfolge = range(n)
        else:
            reihenfolge = np.argsort(np.hypot(x - self.ort[0], y - self.ort[1]))
        schrittweite = max(1, int(round(1.0 / self.schritt)))  # alle 1 mm nachsehen
        orte = [int(m) for m in reihenfolge if not int(m) % schrittweite]
        from . import kern

        if kern.bereit():
            return self._eingang_gesammelt(x, y, n, orte)
        return self._eingang_einzeln(x, y, n, orte)

    def _eingang_einzeln(self, x, y, n, orte):
        """_eingang_irgendwo ohne Rechenkern: Stelle für Stelle, Weg für Weg."""
        for m in orte:
            p = (float(x[m]), float(y[m]))
            k = (m + 1) % n
            t = kb._einheit(float(x[k] - x[m]), float(y[k] - y[m]))
            if kb._anfahrt(p, t, self.r_ein, self.gerade, self.frei, True, self.frei_rechts):
                return m
            if self._seitlich(p, t) is not None:
                return m
        return None

    def _eingang_gesammelt(self, x, y, n, orte):
        """_eingang_irgendwo mit Rechenkern: Statt je Stelle des Rings bis zu acht Wege einzeln
        zu fragen (an einem Ring um eine Insel passt oft nirgends einer: 11 800 Stellen mit
        108 000 Fragen in test_materialstand, 9,6 von 58 s im Profil), gehen die Wege vieler
        Stellen in eine Frage (frei_viele). Dieselbe Stelle wie Stelle für Stelle: dieselben Wege
        in derselben Reihenfolge, dieselbe Entscheidung je Weg, und die genaue Grenze wird wie
        dort nur für die Wege gefragt, die bis zu ihr kommen."""
        global _wege_gleich
        je_frage, hoechstens = EINGANG_JE_FRAGE
        orte = np.asarray(orte, dtype=int)
        anfang = 0
        while anfang < len(orte):
            block = orte[anfang : anfang + je_frage]
            if _wege_gleich is None:
                # Einmal je Prozess: Baut numpy hier die Wege wirklich Bit für Bit wie Weg für
                # Weg (eine andere numpy-Fassung könnte anders runden)? Sonst bleibt es beim Alten.
                _wege_gleich = all(
                    a.tobytes() == b.tobytes()
                    for a, b in zip(
                        self._wege_gesammelt(x, y, n, block),
                        self._wege_einzeln(x, y, n, block),
                        strict=True,
                    )
                )
            bauen = self._wege_gesammelt if _wege_gleich else self._wege_einzeln
            wx, wy, laenge = bauen(x, y, n, block)
            urteil = self._frei_flach(wx, wy, laenge)
            treffer = np.flatnonzero(urteil)
            if len(treffer):
                je_ort = len(laenge) // len(block)  # an jeder Stelle gleich viele Wege
                ende = np.cumsum(laenge)
                for k in treffer.tolist():
                    von, bis = int(ende[k] - laenge[k]), int(ende[k])
                    if urteil[k] == 1 or self._erlaubt_bei(wx[von:bis], wy[von:bis]):
                        return int(block[k // je_ort])
            anfang += je_frage
            je_frage = min(2 * je_frage, hoechstens)
        return None

    def _wege_einzeln(self, x, y, n, orte):
        """Die Wege, die _eingang_einzeln an den Stellen `orte` des Rings der Reihe nach
        versucht – je Stelle erst die tangentialen, dann die quer –, hintereinander: (x, y, Zahl
        der Stellen je Weg). Weg für Weg mit kontur_bahn._anfahrt_kandidaten und
        _seitlich_kandidaten gebaut: der Maßstab für _wege_gesammelt."""
        wx, wy, laenge = [], [], []
        for m in orte:
            m = int(m)
            p = (float(x[m]), float(y[m]))
            k = (m + 1) % n
            t = kb._einheit(float(x[k] - x[m]), float(y[k] - y[m]))
            wege = [
                (qx, qy)
                for qx, qy, _masse in kb._anfahrt_kandidaten(
                    p, t, self.r_ein, self.gerade, True, self.frei_rechts
                )
            ]
            wege.extend(self._seitlich_kandidaten(p, t))
            for qx, qy in wege:
                wx.append(qx)
                wy.append(qy)
                laenge.append(len(qx))
        if not wx:
            return np.zeros(0), np.zeros(0), np.zeros(0, dtype=int)
        return np.concatenate(wx), np.concatenate(wy), np.array(laenge, dtype=int)

    def _wege_gesammelt(self, x, y, n, orte):
        """Wie _wege_einzeln, aber alle Stellen auf einmal in numpy – Bit für Bit dieselben
        Zahlen (test_kern vergleicht Byte für Byte). Das Bauen der Wege in Python kostete in
        der Suche auf einem ganzen Ring rund 110 µs je Stelle (7,8 s in test_schruppen3d)."""
        m = np.asarray(orte, dtype=int)
        k = (m + 1) % n
        x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
        px, py = x[m], y[m]
        tx, ty = kb._einheit_viele(x[k] - px, y[k] - py)
        wege = kb._anfahrt_kandidaten_viele(
            px, py, tx, ty, self.r_ein, self.gerade, True, self.frei_rechts
        )
        rx, ry = (ty, -tx) if self.frei_rechts else (-ty, tx)
        for weite in (self.r + self.w.zeilenabstand, self.r, self.r / 2, self.w.zeilenabstand):
            if weite <= _WINZIG:
                continue
            anzahl = max(2, int(math.ceil(weite / self.schritt)) + 1)
            hin = np.linspace(weite, 0.0, anzahl)[None, :]
            wege.append((px[:, None] + rx[:, None] * hin, py[:, None] + ry[:, None] * hin))
        if not wege or not len(m):
            return np.zeros(0), np.zeros(0), np.zeros(0, dtype=int)
        laenge = np.tile(np.array([qx.shape[1] for qx, _qy in wege], dtype=int), len(m))
        return (
            np.hstack([qx for qx, _qy in wege]).ravel(),
            np.hstack([qy for _qx, qy in wege]).ravel(),
            laenge,
        )

    def reste_fahren(self):
        """Die liegen gebliebenen Anfangsstücke – jetzt ist rundum geschnitten."""
        self.verschieben = False
        reste, self.reste = self.reste, []
        for ring, stellen in reste:
            if len(stellen) >= 2:
                self._lauf(ring, stellen, False, False)

    def _helix_radius(self, mitte):
        """Der Radius einer Helix um `mitte` (wie kontur_bahn._helix_radius), wenn der Kreis im
        Raster und erlaubt ist (nicht ins Teil) – im Material darf er liegen; sonst None."""
        from . import bohrung_bahn as bb

        winkel = np.linspace(0.0, 2 * math.pi, kb.HELIX_PROBEN, endpoint=False)
        for anteil in (bb.KERN_ANTEIL, bb.KERN_ANTEIL / 2):
            radius = anteil * self.r
            qx = mitte[0] + radius * np.cos(winkel)
            qy = mitte[1] + radius * np.sin(winkel)
            if self.feld.im_raster(qx, qy).all() and self._erlaubt_bei(qx, qy, True):
                return radius
        return None

    def _seitlich(self, p0, t0):
        """Der Punkt neben dem Anfang auf der freien Seite (links im Gleichlauf, rechts im
        Gegenlauf), von dem aus der Fräser quer in die Bahn fährt: so weit wie möglich bis
        R + ae, mindestens ae, und der Weg frei."""
        for qx, qy in self._seitlich_kandidaten(p0, t0):
            if self.frei(qx, qy):
                return (float(qx[0]), float(qy[0]))
        return None

    def _seitlich_kandidaten(self, p0, t0):
        """Die Wege quer, die _seitlich der Reihe nach versucht: je (qx, qy)."""
        rechts = (t0[1], -t0[0]) if self.frei_rechts else (-t0[1], t0[0])
        for weite in (self.r + self.w.zeilenabstand, self.r, self.r / 2, self.w.zeilenabstand):
            if weite <= _WINZIG:
                continue
            anzahl = max(2, int(math.ceil(weite / self.schritt)) + 1)
            qx = p0[0] + rechts[0] * np.linspace(weite, 0.0, anzahl)
            qy = p0[1] + rechts[1] * np.linspace(weite, 0.0, anzahl)
            yield qx, qy

    def _rampe_rundum(self, ring, stellen, oben_hier):
        """Die Rampe rundum auf einem geschlossenen Ring: mit dem Eintauchwinkel längs des
        Rings hinab, so viele Umläufe, wie es braucht, dann der ganze Ring in der Tiefe von
        dort aus. Gibt die Länge zurück."""
        w = self.w
        proben, segmente = ring.proben, ring.segmente
        n = len(proben.x)
        folge = stellen[:-1]  # ohne den Schlusspunkt (= Anfang)
        steil = math.tan(
            math.radians(w.eintauchwinkel if w.eintauchwinkel > 0 else vb.EINTAUCHWINKEL)
        )
        punkte = self.st.punkte
        laenge = 0.0
        hoehe = oben_hier
        seit = 0.0  # Weg seit dem letzten Satz
        letzte_seg = None
        k = 0
        for _ in range(100000):
            i, j = int(folge[k % len(folge)]), int(folge[(k + 1) % len(folge)])
            weg = math.hypot(proben.x[j] - proben.x[i], proben.y[j] - proben.y[i])
            hoehe -= steil * weg
            seit += weg
            k += 1
            unten = hoehe <= self.lage + GLEICH
            seg = int(proben.segment[j])
            if unten or seg != letzte_seg or seit >= 3.0:
                punkt = bn.Punkt(
                    False, float(proben.x[j]), float(proben.y[j]), max(hoehe, self.lage)
                )
                laenge += bn.weg(punkte[-1], punkt)
                punkte.append(punkt)
                seit = 0.0
                letzte_seg = seg
            if unten:
                break
        # Der ganze Ring in der Tiefe, ab der Stelle, wo die Rampe ankam.
        start = int(folge[k % len(folge)])
        rundum = (np.arange(start, start + n + 1)) % n
        laenge += kb._bahnpunkte(
            punkte, segmente, proben, rundum, self.lage, False, w.austritt, self.r
        )
        return laenge

    def heben(self):
        """Am Ende der Lage: tangential heraus, wo es geht, und hinauf."""
        punkte = self.st.punkte
        if not self.unten or not punkte:
            return
        letzter = punkte[-1]
        punkte.append(bn.Punkt(True, letzter.x, letzter.y, self.w.sicher))
        self.unten = False
        self.ort = None


# --- planen ------------------------------------------------------------------------------------


def planen(netz, werte, ebenen, konturen=(), schritt=SCHRITT, stand=None):
    """Die Bahn „Räumen“ (Raeumbahn) über die Flächen `ebenen` ([hoehenfeld.Ebene]) mit den
    Werten `werte`; `netz` ist das Teil ohne diese Flächen (hoehenfeld.netz_ohne – oder je
    Fläche das ohne die Flächen ihrer Höhe, hoehenfeld.netze_je_hoehe); `konturen`
    ([kontur_bahn.Kontur]) die Unterkanten der Wände des Teils – eine geschlossene um die
    Fläche mit der freien Seite innen macht sie zur Tasche. `stand`: der Materialstand vor dem
    Räumen (materialstand, W-012) – was die Operationen davor weggenommen haben, fräst es nicht
    noch einmal, und die Bahn sagt, was noch zu tun ist. ValueError mit einem Satz, wenn es
    nicht geht."""
    verteilt = []  # _Verteilt, wenn es Nebenrechner gibt: seine Daten gelten bis zum Ende
    try:
        return _planen(netz, werte, ebenen, konturen, schritt, stand, verteilt)
    finally:
        for v in verteilt:
            v.vergessen()


def _planen(netz, werte, ebenen, konturen, schritt, stand, verteilt_halter):
    """planen(); `verteilt_halter` bekommt den _Verteilt, den planen() am Ende freigibt."""
    w = werte
    form = w.form
    r = float(form.radius)
    if r <= 0 or vp.ebener_radius(form) <= 0:
        raise ValueError(tr("ra.fehler.form"))
    if w.zustellung <= 0 or w.zeilenabstand <= 0:
        raise ValueError(tr("ra.fehler.werte"))
    if w.zeilenabstand > r + GLEICH:
        raise ValueError(tr("ra.fehler.zeilenabstand"))
    if not ebenen:
        raise ValueError(tr("ra.fehler.keine_ebene"))
    if w.variante == RINGE:
        varianten = VARIANTEN
    else:
        varianten = (w.variante,) if w.variante in ALLE_VARIANTEN else AUTOMATISCH
    folge = _folge(ebenen, konturen)
    if all(tasche is not None for _e, tasche in folge) and w.variante != "adaptiv":
        # Nur Taschen: Die Ringe haben dort eine Art, von innen nach außen.
        ringe = w.variante == RINGE or w.variante in VARIANTEN
        varianten = ("inseln",) if ringe else ("inseln", "adaptiv")
        if w.morph_tasche and w.variante == "morph":
            varianten = ("morph",)
        elif w.morph_tasche and w.variante in (None, RINGE):
            varianten = (*varianten, "morph")  # die Morph-Spirale (_ringe_morph_tasche) dazu
    huellen = {}  # je Fläche die Hüllfläche im Raster – für jede Variante dieselbe
    verteilt = _Verteilt.anlegen(netz, w, folge, konturen, schritt, stand, huellen)
    if verteilt is not None:
        verteilt_halter.append(verteilt)
    ergebnisse = {}
    davor = []  # wer vorher an den Flächen weggenommen hat (für den Satz, wenn nichts zu tun ist)

    def rechnen(variante, w):
        """(Variante, _Stand) – None, wenn sie nirgends passt; die Variante wird „rohteil“, wo
        eine vorgegebene nicht passt."""
        return _variante(
            netz, w, folge, konturen, r, schritt, stand, huellen, variante, len(varianten) > 1
        )

    def zeit_von(st):
        return _zeit(st, w)

    # Alle Varianten gleichzeitig auf den Nebenrechnern (_Verteilt), auch der Adaptiv-Kern: Sein
    # Merker _ADAPTIV geht als Abzug mit, und was er gebraucht hat, kommt zurück – „adaptiv mit
    # Freivorschub“ wiederholt so genau die Bahn der automatischen Wahl, das Anlegen die der
    # genauen Vorschau. Ohne Nebenrechner hier, eine nach der anderen. Ausgewertet wird in der
    # Reihenfolge der Varianten – auch ein Fehler kommt, wo er nacheinander käme.
    unterwegs = {}
    if verteilt is not None:
        unterwegs = verteilt.varianten(w, ebenen, schritt, varianten, len(varianten) > 1)
    hier = {}
    try:
        for variante in varianten:
            if variante not in unterwegs:
                try:
                    hier[variante] = rechnen(variante, w)
                except Exception as fehler:  # noqa: BLE001 – kommt an seiner Stelle
                    hier[variante] = fehler
    finally:
        geliefert, zeiten = verteilt.abholen(unterwegs, huellen) if unterwegs else ({}, {})
    for variante in varianten:
        if variante in hier:
            gerechnet = hier[variante]
            if isinstance(gerechnet, Exception):
                raise gerechnet
        elif variante in geliefert:
            gerechnet = geliefert[variante]
        else:
            gerechnet = rechnen(variante, w)  # der Arbeiter lieferte nicht: hier, mit seinem Fehler
        if gerechnet is None:
            continue
        variante, st = gerechnet
        davor = st.davor
        if st.flaechen == 0:
            continue
        ergebnisse[variante] = (st, zeiten[id(st)] if id(st) in zeiten else zeit_von(st))
    if not ergebnisse:
        if davor:
            from . import materialstand as mst  # erst hier: es bringt den Job mit

            raise mst.schon_weg(davor)
        raise ValueError(tr("ra.fehler.nichts"))
    # Die schnellste gewinnt – aber nur, wenn sie die Last hält (Manuel, 2026-10-02, Frage 6:
    # „das was schneller ist ... gewinnt .. wenn man volle Tiefe fräst muss der ae schon in
    # einem Rahmen bleiben“). Nachgemessen wird der Reihe nach (last), bis eine hält – auch
    # „adaptiv“, wo er kaum Platz hatte (_Stand.eng): In einer Nut, kaum breiter als der Fräser,
    # fährt er in voller Breite durch. Hält keine, gewinnt die mit der kleinsten Last, und die Bahn
    # sagt es (`haelt`). Ohne den Adaptiv-Kern (oder mit einer Vorgabe) bleibt es bei der Zeit –
    # die Last misst es trotzdem und sagt es (außer bei „ringe“).
    reihe = sorted(ergebnisse, key=lambda v: ergebnisse[v][1])
    variante = reihe[0]
    ueberlastet = {}
    haelt = True
    lasten = {}

    stellen = {}  # Variante → [(x, y)], wo sie die Last nicht hielt
    messungen = {}  # Variante → was last() an ihr gemessen hat (_last_messen) – für _gebremst

    def messen(varianten):
        """Was last() an den `varianten` misst, je einmal – alle zugleich (_last_messen)."""
        offen = [v for v in dict.fromkeys(varianten) if v not in messungen]
        if offen:
            gemessen = _last_messen([(ergebnisse[v][0], w, stand) for v in offen])
            messungen.update(zip(offen, gemessen, strict=True))

    def haelt_last(v):
        """(hält sie die Last?, die größte Last) der Variante v – einmal gemessen, ausgewertet erst,
        wenn es sie braucht."""
        # Auch „adaptiv“ wird gemessen, überall: Bis 0.350.4 galt „er hält sie nach seiner
        # Bauart“ und nur enge Stellen wurden gemessen. FreeCADs neuer Adaptiv-Kern (Clipper2,
        # Wochen-Build 2026.11.11) hält den Eingriff am Rand nicht mehr – an Manuels Testteil
        # 2,14 ae über 104 mm am Stück, ohne dass etwas bremste (test_testteil).
        if v not in lasten:
            messen([v])
            stellen[v] = []
            groesste, lang = _last_auswerten(*messungen[v], w, stellen[v])
            lasten[v] = (groesste <= bn.LAST_KURZ * LAST_SPIEL and lang <= 2.0 * r, groesste)
        return lasten[v]

    if "adaptiv" in ergebnisse:
        if _last_pool() is not None:
            # Alle zugleich, auch die, die es nicht mehr braucht, wenn eine schnellere hält: Auf
            # den Nebenrechnern kostet das keine Wartezeit – nacheinander waren es am Testteil
            # 1,55 + 0,72 + 0,89 s im Fenster. Ohne sie bleibt es bei einer nach der anderen.
            # Scheitert die Messung vorab, misst haelt_last einzeln weiter: Bis 0.384.0 wurde eine
            # Variante, die es nicht braucht, nie gemessen – ihr Fehler darf planen nicht kippen,
            # und einer, den es braucht, kommt dort an seiner Stelle (Zweifler, 2026-11-15).
            with contextlib.suppress(Exception):  # kommt, wo nötig, in haelt_last
                messen(reihe)
        for variante in reihe:
            ok, groesste = haelt_last(variante)
            if ok:
                break
            ueberlastet[variante] = groesste
        else:
            variante = min(ueberlastet, key=ueberlastet.get)
            haelt = False
    elif w.variante != RINGE:
        # Ohne den Adaptiv-Kern (er passte nicht, oder eine Vorgabe) gibt es keine Bahn, die die
        # Last nach ihrer Bauart hält: Es bleibt bei der Zeit – gemessen wird trotzdem, und hält
        # sie die Last nicht, sagt die Bahn es (`haelt`). An Manuels Testteil räumte der Ø 6 die
        # dreieckige Tasche mit bis 4,5 ae, ohne ein Wort (Werkzeugbruch; Manuel, 2026-10-04:
        # „perfektionismus ist … dass keine Werkzeugbrüche entstehen“). Nur „ringe“ heißt
        # ausdrücklich ohne Blick auf die Last.
        ok, groesste = haelt_last(variante)
        if not ok:
            ueberlastet[variante] = groesste
            haelt = False
    verdichtet = 1

    def feiner(v):
        """Die Variante v feiner gerechnet, so dass sie die Last hält (_feiner_versuche) –
        (_Stand, Teilung) oder None. Auf einem Nebenrechner, wenn die Varianten dort rechneten:
        Die Versuche hängen aneinander, aber das Fenster wartet nicht (am Testteil mit „inseln“
        5 s auf einem Kern). Liefert der Arbeiter nicht, hier."""
        orte, eng = stellen.get(v), ergebnisse[v][0].eng
        if not ((v == "inseln" and orte) or (v == "adaptiv" and eng)):
            return None
        if verteilt is not None:
            fein = verteilt.feiner(w, ebenen, schritt, v, len(varianten) > 1, orte, eng)
            if fein is not _NICHT_VERTEILT:
                return fein
        return _feiner_versuche(rechnen, v, w, stand, r, orte, eng)

    gebremst = 0
    # Schnellere, die die Last nicht hielten, feiner gerechnet (Frage 2, Antwort A: „das was
    # schneller ist ... gewinnt“): In einer Tasche nahm es sonst Adaptiv, obwohl die Ringe fein
    # gerechnet die Last hielten und halb so lang brauchten (Rechteck 1,79 → 0,96 min).
    schneller = [v for v in ueberlastet if ergebnisse[v][1] < ergebnisse[variante][1]]
    if not haelt or schneller:
        # Die schnellste, die die Last feiner gerechnet hält – oder, wo auch das nicht reicht, mit
        # gesenktem Vorschub in den Sätzen, die sie sprengen (_gebremst). Beides macht eine
        # Variante nur langsamer: Ist eine schon so schneller, bleibt es dabei. Hält auch so
        # keine, bleibt die Bahn, wie sie war, und sagt es.
        beste = None  # (Zeit, Variante, _Stand, Teilung, gebremste Sätze)
        if haelt:
            beste = (ergebnisse[variante][1], variante, ergebnisse[variante][0], 1, 0)
        for v in sorted(ueberlastet, key=lambda v: ergebnisse[v][1]):
            if beste is not None and ergebnisse[v][1] >= beste[0]:
                break
            fein = feiner(v)
            if fein is not None:
                zeit_fein = zeit_von(fein[0])
                if beste is None or zeit_fein < beste[0]:
                    beste = (zeit_fein, v, fein[0], fein[1], 0)
            langsamer = _gebremst(ergebnisse[v][0], w, stand, messungen.get(v))
            if langsamer is not None:
                st_v = copy.copy(ergebnisse[v][0])
                st_v.punkte = langsamer[0]
                zeit_v = zeit_von(st_v)
                if beste is None or zeit_v < beste[0]:
                    beste = (zeit_v, v, st_v, 1, langsamer[1])
        if beste is not None and (not haelt or beste[1] != variante):
            zeit_b, variante, st_b, verdichtet, gebremst = beste
            ergebnisse[variante] = (st_b, zeit_b)
            haelt = True
            ueberlastet.pop(variante)
    st, zeit = ergebnisse[variante]
    return Raeumbahn(
        st.punkte,
        st.flaechen,
        st.lagen,
        st.ringe,
        st.laeufe,
        st.z_min if math.isfinite(st.z_min) else 0.0,
        st.laenge,
        zeit,
        variante,
        {v: z for v, (_s, z) in ergebnisse.items()},
        st.rampen,
        st.einfahrten + st.seitlich,
        st.anschluesse,
        st.rampen_bei,
        st.nachgeholt,
        st.noch,
        st.weg,
        st.davor,
        st.ausgelassen,
        ueberlastet,
        st.tiefen,
        haelt,
        st.breit,
        st.ecken,
        verdichtet,
        gebremst,
        list(st.eintauchen),
    )


def kontur_flaeche(kontur):
    """Das Gesicht (Part.Face) einer geschlossenen Kontur, auf z = 0 gelegt – None, wenn OCC
    keins daraus macht."""
    import FreeCAD
    import Part

    if not kontur.geschlossen:
        return None
    try:
        draht = kontur.draht.copy()
        draht.translate(FreeCAD.Vector(0, 0, -kontur.z_unten))
        return Part.Face(draht)
    except Exception:  # OCC: kein Gesicht aus dem Draht
        return None


def innerhalb(flaeche, x, y):
    """Liegt (x, y) im Gesicht (bei z = 0)?"""
    import FreeCAD

    return bool(flaeche.isInside(FreeCAD.Vector(x, y, 0.0), 1e-6, True))


def ist_tasche(kontur, flaeche):
    """Liegt die freie Seite der Kontur innen – eine Tasche, keine Insel?"""
    return innerhalb(
        flaeche,
        kontur.stelle[0] + kontur.normale[0] * 0.01,
        kontur.stelle[1] + kontur.normale[1] * 0.01,
    )


def taschenboeden(form, waende):
    """Die Namen der Böden der Taschen, deren Wände `waende` („Face6“ …) sind: je geschlossener
    Kontur mit der freien Seite innen die ebene Fläche nach oben auf ihrer Unterkante."""
    if not waende:
        return []
    try:
        konturen = kb.konturen(form, list(waende))
    except ValueError:
        return []
    ebenen = hf.ebenen_oben(form)
    ergebnis = []
    for k in konturen:
        flaeche = kontur_flaeche(k)
        if flaeche is None or not ist_tasche(k, flaeche):
            continue
        for e in ebenen:
            if abs(e.z - k.z_unten) > kb.NAH or e.name in ergebnis:
                continue
            if innerhalb(flaeche, (e.x_von + e.x_bis) / 2, (e.y_von + e.y_bis) / 2):
                ergebnis.append(e.name)
    return ergebnis


def _tasche_um(ebene, konturen):
    """Die geschlossene Kontur um die Fläche mit der freien Seite innen – die Tasche; None."""
    mitte = ((ebene.x_von + ebene.x_bis) / 2, (ebene.y_von + ebene.y_bis) / 2)
    beste = None
    for k in konturen:
        if not k.geschlossen or abs(k.z_unten - ebene.z) > kb.NAH:
            continue
        flaeche = kontur_flaeche(k)
        if flaeche is None or not ist_tasche(k, flaeche):
            continue  # die freie Seite liegt außen: eine Insel
        if not innerhalb(flaeche, mitte[0], mitte[1]):
            continue
        if beste is None or flaeche.Area < beste[1]:
            beste = (k, flaeche.Area)
    return beste[0] if beste else None


def _zeit(st, w):
    """Die Zeit (min) der Bahn `st` mit den Werten `w` (bahn.zeit) – nach ihr fällt die Variante."""
    return bn.zeit(
        st.punkte,
        w.vorschub if w.vorschub > 0 else 1000.0,
        w.eintauchen or None,
        eilgang=w.eilgang or None,
        beschleunigung=w.beschleunigung or None,
    )


def _folge(ebenen, konturen):
    """[(Ebene, Tasche um sie oder None)] in der Reihenfolge des Räumens (Spezifikation
    Strategien 13.5, T1; Manuels Testteil): die offenen Flächen von unten nach oben – jede Stelle
    wird einmal gefräst, gleich auf ihre Tiefe, statt Höhe für Höhe über alles hinweg, was
    darunter noch kommt –, danach die Taschen von oben nach unten (jede beginnt, wo die Fläche um
    sie schon geräumt ist)."""
    paare = [(e, _tasche_um(e, konturen)) for e in ebenen]
    offen = sorted((p for p in paare if p[1] is None), key=lambda p: p[0].z)
    return offen + sorted((p for p in paare if p[1] is not None), key=lambda p: -p[0].z)


def _variante(netz, w, folge, konturen, r, schritt, stand, huellen, variante, mehrere):
    """Eine Variante über alle Flächen (planen): (Variante, _Stand) – None, wenn sie nirgends
    passt und es `mehrere` gibt; die Variante wird „rohteil“, wo eine vorgegebene nicht passt."""
    st = _Stand()
    # Mehrere Flächen: Jede sieht, was die davor in dieser Bahn schon weggenommen haben.
    material = _Material(w, stand) if len(folge) > 1 else None
    eigen = False  # der Morph oder der Adaptiv-Kern hat an einer Fläche gepasst
    for ebene, tasche in folge:
        teil = _Stand()
        lauf = (hf.netz_fuer(netz, ebene), w, ebene, tasche, konturen)
        try:
            _flaeche(teil, *lauf, variante, r, schritt, stand, material, huellen)
            eigen |= variante == "adaptiv" or (
                variante == "morph" and (tasche is None or w.morph_tasche)
            )
        except (_KeinMorph, _KeinAdaptiv):
            # Passt nicht zu dieser Fläche: für sie die Ringe vom Rohteil her (in der Tasche
            # die von innen nach außen).
            teil = _Stand()
            _flaeche(teil, *lauf, "rohteil", r, schritt, stand, material, huellen)
        st.dazu(teil)
        if material is not None and teil.punkte:
            material.fahre(teil.punkte)
    if variante in ("morph", "adaptiv") and not eigen:
        if mehrere:
            return None  # passt nirgends: die anderen Varianten entscheiden
        variante = "rohteil"  # vorgegeben, passt aber nicht: es waren die Ringe vom Rohteil
    return variante, st


@dataclass(frozen=True)
class _Draht:
    """Ein Draht für einen Nebenrechner, bitgenau: binär (Part.Shape.exportBinary) statt als
    BREP-Text (nebenrechner.Form). Der Text rundet: An Manuels Testteil lagen nach ihm Ecken,
    BoundBox und discretize() von vier der fünf Konturen um die letzte Stelle daneben, und die
    Bahn des Adaptiv-Kerns aus dem Nebenrechner wich an einem Punkt um 5e-15 mm von der im
    Hauptprozess ab. So rechnet ein Arbeiter genau, was der Hauptprozess rechnete."""

    daten: bytes

    @classmethod
    def von(cls, draht):
        """_Draht aus einem Part.Wire."""
        import os
        import tempfile

        nummer, pfad = tempfile.mkstemp(suffix=".brp")
        os.close(nummer)
        try:
            draht.exportBinary(pfad)
            with open(pfad, "rb") as datei:
                return cls(datei.read())
        finally:
            with contextlib.suppress(OSError):
                os.remove(pfad)

    def form(self):
        """Der Draht wieder als Part.Shape."""
        import os
        import tempfile

        import Part

        nummer, pfad = tempfile.mkstemp(suffix=".brp")
        try:
            with os.fdopen(nummer, "wb") as datei:
                datei.write(self.daten)
            form = Part.Shape()
            form.importBinary(pfad)
            return form
        finally:
            with contextlib.suppress(OSError):
                os.remove(pfad)


# Die Schalter, die man zum Vergleich umlegt: Ein Arbeiter rechnet mit denen des Hauptprozesses
# (variante_rechnen, feiner_rechnen). Bis 0.384.1 galt ein umgelegter GENAU_ECKE nur für die
# Varianten, die hier rechneten (test_raeumen legt ihn um, die vorgegebene Variante rechnete
# hier); seit alle auf den Nebenrechnern rechnen, ginge er sonst ganz verloren.
_SCHALTER = ("GENAU_ECKE", "LAST_VERTEILT")


def _schalter():
    """{Name: Wert} der Schalter (_SCHALTER) hier."""
    return {name: globals()[name] for name in _SCHALTER}


@contextlib.contextmanager
def _mit_schaltern(schalter):
    """Rechnet mit den Schaltern `schalter` ({Name: Wert}, _schalter) – danach wieder mit den
    eigenen."""
    vorher = _schalter()
    globals().update({n: w for n, w in (schalter or {}).items() if n in _SCHALTER})
    try:
        yield
    finally:
        globals().update(vorher)


def _ausgepackt(konturen):
    """Die Konturen aus einem Nebenrechner-Auftrag (_konturen_verpackt) wieder mit Draht."""
    ergebnis = []
    for draht, k in konturen:
        if isinstance(draht, _Draht):
            draht = draht.form()
        draht = draht.Wires[0] if draht.ShapeType == "Wire" else draht
        ergebnis.append(dataclasses.replace(k, draht=draht))
    return ergebnis


def variante_rechnen(
    netz, w, ebenen, konturen, schritt, stand, variante, mehrere, huellen=None, gemerkt=None,
    schalter=None,
):  # fmt: skip
    """Auch im Nebenrechner: _variante() für eine Variante – (ihr Ergebnis, die Hüllflächen
    {Fläche: Raster}, was sie vom Adaptiv-Kern brauchte {Schlüssel: Gebiete}, ihre Zeit (_zeit)
    oder None). Die Zeit gleich mit: an der Platte 200 × 200 je Variante 0,15 s, die sonst das
    Fenster rechnete. `konturen`: [(Draht als _Draht, Kontur ohne Draht)] (ein Part.Wire lässt
    sich nicht pickeln; _konturen_verpackt); `huellen`: die schon gerechneten (_huellen_vorab);
    `gemerkt`: der Merker des Adaptiv-Kerns im Hauptprozess (_adaptiv_mitschreiben); `schalter`:
    seine Schalter (_mit_schaltern)."""
    konturen = _ausgepackt(konturen)
    folge = _folge(ebenen, konturen)
    huellen = dict(huellen or {})
    with _mit_schaltern(schalter), _adaptiv_mitschreiben(gemerkt) as benutzt:
        ergebnis = _variante(
            netz, w, folge, konturen, float(w.form.radius), schritt, stand, huellen, variante,
            mehrere,
        )  # fmt: skip
    zeit = None
    if ergebnis is not None and ergebnis[1].flaechen:
        zeit = _zeit(ergebnis[1], w)
    return ergebnis, huellen, benutzt, zeit


def feiner_rechnen(
    netz, w, ebenen, konturen, schritt, stand, huellen, variante, mehrere, orte, eng, gemerkt=None,
    schalter=None,
):  # fmt: skip
    """Auch im Nebenrechner: feiner() aus planen für eine Variante (_feiner_versuche) – (ihr
    Ergebnis oder None, was es vom Adaptiv-Kern brauchte). Argumente wie variante_rechnen; `orte`
    und `eng` wie bei _feiner_versuche."""
    konturen = _ausgepackt(konturen)
    folge = _folge(ebenen, konturen)
    huellen = dict(huellen or {})
    r = float(w.form.radius)

    def rechnen(v, w_v):
        return _variante(netz, w_v, folge, konturen, r, schritt, stand, huellen, v, mehrere)

    with _mit_schaltern(schalter), _adaptiv_mitschreiben(gemerkt) as benutzt:
        ergebnis = _feiner_versuche(rechnen, variante, w, stand, r, orte, eng)
    return ergebnis, benutzt


def _feiner_versuche(rechnen, v, w, stand, r, orte, eng):
    """Die Variante v feiner gerechnet, so dass sie die Last hält – (_Stand, Teilung) oder
    None. Die Ringe („inseln“) nur dort, wo sie sie sprengten (`orte`, [(x, y)]): zwischen zwei
    Ringe Teilstücke (_teilstuecke), zwei, drei, vier Schritte statt einem (Manuel, 2026-10-04:
    „wenn es nur ein kurzes Stück ist nur diesen einen Bereich neu aufteilen“). Der Adaptiv-Kern
    nur, wo er eng arbeitet (`eng`, _Stand.eng): mit 0,7 und 0,5 × seinem Schritt. Der Rest der
    Bahn bleibt; gemessen wird mit dem ae der Vorgabe. `rechnen(Variante, Werte)` wie in planen.
    Ein Versuch hängt am vorigen (was der sprengte, kommt zu `orte`) – sie laufen nacheinander."""
    if v == "inseln" and orte:
        orte = list(orte)
        versuche = [{"verdichten": None, "teilung": t} for t in (2, 3, 4)]
    elif v == "adaptiv" and eng:
        orte = []
        versuche = [{"adaptiv_enger": f} for f in ADAPTIV_ENGER]
    else:
        return None
    for versuch in versuche:
        if "verdichten" in versuch:
            versuch["verdichten"] = tuple(orte)
        w_fein = dataclasses.replace(w, **versuch)
        gerechnet = rechnen(v, w_fein)
        if gerechnet is None or gerechnet[0] != v or gerechnet[1].flaechen == 0:
            return None
        noch = []
        groesste, lang = last(gerechnet[1], w_fein, stand, noch)
        if groesste <= bn.LAST_KURZ * LAST_SPIEL and lang <= 2.0 * r:
            return gerechnet[1], versuch.get("teilung", 1)
        orte += noch
    return None


def _konturen_verpackt(konturen, nr):
    """Die Konturen für einen Nebenrechner: [(Draht als _Draht, Kontur ohne Draht)] – als
    nebenrechner.Form (BREP-Text, rundet), wenn das FreeCAD keinen binären Weg kennt."""
    verpackt = []
    for k in konturen:
        try:
            draht = _Draht.von(k.draht)
        except Exception:  # noqa: BLE001 – ohne exportBinary: wie bis 0.384.1
            draht = nr.Form.von(k.draht)
        verpackt.append((draht, dataclasses.replace(k, draht=None)))
    return verpackt


class _Verteilt:
    """Die Rechnungen eines Räumens auf den Nebenrechnern (planen): einmal das Teil, der
    Materialstand und die Hüllflächen als gemeinsame Daten, die Konturen verpackt – dann je
    Variante ein Auftrag (variante_rechnen) und für feiner() danach einer je Variante
    (feiner_rechnen), mit denselben Daten. `vergessen()` am Ende gibt sie frei.

    Alle Varianten rechnen so, auch der Adaptiv-Kern und eine vorgegebene allein: Bis 0.384.1
    rechnete „adaptiv“ im Hauptprozess, weil sein Merker (_ADAPTIV) dort liegt – am Testteil
    3,5 s, an der Platte 200 × 200 5,4 s CPU auf einem Kern im Fenster (der Kern selbst 3,1 und
    4,6 s, mit Oberfläche auf einem Nebenrechner, Lage für Lage gewartet; das Raster davor, die
    Nadeln, das Abfahren seiner Gebiete hier), die vorgegebene „inseln“ am Testteil 1 s und
    feiner() danach 5 s. Der Merker geht als Abzug mit, was der Arbeiter vom Kern brauchte, kommt
    in den Merker hier zurück (_adaptiv_mitschreiben): Rechnet danach jemand hier dasselbe, fährt
    er dieselbe Bahn."""

    def __init__(self, pool, nr, netz, stand, huellen, konturen):
        import secrets

        self.pool, self.nr = pool, nr
        self.schluessel = []
        gemeinsam = []
        for name, wert in (("netz", netz), ("stand", stand), ("huellen", dict(huellen))):
            if wert is None:
                gemeinsam.append(None)
                continue
            kennung = f"raeumen-{name}-{secrets.token_hex(8)}"
            self.schluessel.append(kennung)
            gemeinsam.append(pool.gemeinsam(kennung, wert))
        self.netz, self.stand, self.huellen = gemeinsam
        self.konturen = _konturen_verpackt(konturen, nr)

    @classmethod
    def anlegen(cls, netz, w, folge, konturen, schritt, stand, huellen):
        """_Verteilt – oder None ohne Nebenrechner. Rechnet vorher die Hüllflächen
        (_huellen_vorab) in `huellen`."""
        try:
            from . import nebenrechner as nr
        except ImportError:
            return None
        try:
            pool = nr.pool()
            if not pool.verfuegbar():
                return None
            _huellen_vorab(netz, w, folge, float(w.form.radius), schritt, huellen)
            return cls(pool, nr, netz, stand, huellen, konturen)
        except nr.Fehler:
            return None

    def auftrag(self, funktion, w, ebenen, schritt, *weiter, gemerkt=None):
        """Ein Auftrag `funktion` (variante_rechnen, feiner_rechnen) mit den gemeinsamen Daten."""
        return self.pool.auftrag(
            "raeumen_bahn",
            funktion,
            self.netz,
            w,
            ebenen,
            self.konturen,
            schritt,
            self.stand,
            *weiter,
            gemerkt=gemerkt,
            schalter=_schalter(),
        )

    def varianten(self, w, ebenen, schritt, varianten, mehrere):
        """{Variante: Auftrag} – je Variante einer, gleichzeitig (sie hängen nicht voneinander ab;
        am Testteil rechneten die vier nacheinander 6,4 s, P-2026-10-11-77). Leer, wenn der Pool
        nicht annimmt.

        „adaptiv“ geht als Erstes hinaus, die längste zuerst: Der Pool gibt die Aufträge in
        der Reihenfolge an freie Arbeiter, und reicht der Speicher nicht für alle zugleich
        (nebenrechner._naechster), wartete der Adaptiv-Kern als letzter auf einen Ring – am
        Testteil kam die Bahn so 0,45 s später (abgeholt nach 4,58 statt 4,13 s; Prüflauf mit
        6 GB). Das Wörterbuch bleibt in der Reihenfolge der Varianten: Abgeholt und ausgewertet
        wird wie bisher."""
        auftraege = {}
        try:
            for v in sorted(varianten, key=lambda v: v != "adaptiv"):
                gemerkt = dict(_ADAPTIV) if v == "adaptiv" else None
                auftraege[v] = self.auftrag(
                    "variante_rechnen", w, ebenen, schritt, v, mehrere, self.huellen,
                    gemerkt=gemerkt,
                )  # fmt: skip
        except self.nr.Fehler:
            for a in auftraege.values():
                a.abbrechen()
            return {}
        return {v: auftraege[v] for v in varianten}

    def abholen(self, auftraege, huellen):
        """({Variante: was _variante() ergab}, {id(_Stand): seine Zeit}) aus varianten() – wartet
        (das Fenster zeichnet dabei neu); ihre Hüllflächen kommen in `huellen`, was sie vom
        Adaptiv-Kern brauchten, in den Merker hier. Was ein Arbeiter nicht lieferte, fehlt – das
        rechnet planen() dann selbst, mit genau seinem Fehler."""
        with contextlib.suppress(self.nr.Fehler):  # die anderen gelten
            self.pool.warten(list(auftraege.values()), zwischendurch=self._zwischendurch)
        ergebnisse, zeiten = {}, {}
        for v, a in auftraege.items():
            if a.fertig and a.fehler is None and not a.abgebrochen:
                ergebnisse[v], ihre, benutzt, zeit = a.ergebnis
                for name, huelle in ihre.items():
                    huellen.setdefault(name, huelle)
                adaptiv_merken(benutzt, gebraucht=True)
                if zeit is not None:
                    zeiten[id(ergebnisse[v][1])] = zeit
        return ergebnisse, zeiten

    def feiner(self, w, ebenen, schritt, v, mehrere, orte, eng):
        """feiner_rechnen auf einem Nebenrechner – (_Stand, Teilung) oder None wie
        _feiner_versuche; _NICHT_VERTEILT, wenn der Arbeiter nicht lieferte."""
        try:
            orte = list(orte or ())
            auftrag = self.auftrag(
                "feiner_rechnen", w, ebenen, schritt, self.huellen, v, mehrere, orte, eng,
                gemerkt=dict(_ADAPTIV) if v == "adaptiv" else None,
            )  # fmt: skip
            ergebnis, benutzt = self.pool.warten([auftrag], zwischendurch=self._zwischendurch)[0]
        except self.nr.Fehler:
            return _NICHT_VERTEILT
        adaptiv_merken(benutzt, gebraucht=True)
        return ergebnis

    def _zwischendurch(self):
        return self.nr.ereignisse_ohne_eingaben()

    def vergessen(self):
        """Gibt die gemeinsamen Daten frei – hier und in den Arbeitern."""
        for kennung in self.schluessel:
            self.pool.vergessen(kennung)
        self.schluessel = []


_NICHT_VERTEILT = object()  # _Verteilt.feiner: der Arbeiter lieferte nicht – dann hier


def _feld_der_flaeche(netz, w, ebene, tasche, r, schritt, huellen=None):
    """(_Feld, Toleranz, Zugabe) einer Fläche: das Raster um das Rohteil – in einer Tasche um sie
    –, die Hüllfläche aus `huellen`, wenn sie dort schon steht, sonst gerechnet und dort gemerkt."""
    x_von, x_bis, y_von, y_bis = w.rohteil
    rand = 3.0 * r + w.zeilenabstand
    if tasche is not None:
        bb = tasche.draht.BoundBox
        x_von, x_bis = max(x_von, bb.XMin - rand), min(x_bis, bb.XMax + rand)
        y_von, y_bis = max(y_von, bb.YMin - rand), min(y_bis, bb.YMax + rand)
    toleranz = netz.toleranz
    zugabe = max(w.aufmass, 0.0) + toleranz + vb.RAND  # mit_aufmass: das Ergebnis heben
    geformt = form_mit_aufmass(w.form, max(w.aufmass, 0.0) + toleranz)
    feld = _Feld(
        netz,
        geformt,
        zugabe,
        r,
        x_von - rand,
        x_bis + rand,
        y_von - rand,
        y_bis + rand,
        schritt,
        w.rohteil,
        w.zeilenabstand + schritt,
        None if huellen is None else huellen.get(ebene.name),
    )
    if huellen is not None:
        huellen[ebene.name] = feld.roh
    return feld, toleranz, zugabe


def _huellen_vorab(netz, w, folge, r, schritt, huellen):
    """Die Hüllflächen aller Flächen, über denen etwas zu räumen ist, in `huellen` – einmal, bevor
    die Varianten gleichzeitig rechnen (sonst rechnete jede sie selbst: am Testteil 81 s
    Rechenzeit auf allen Kernen für 9,7 s; P-2026-10-11-83)."""
    for ebene, tasche in folge:
        if w.oben <= ebene.z + aufmass_boden_von(w, ebene.name) + GLEICH or ebene.name in huellen:
            continue
        _feld_der_flaeche(hf.netz_fuer(netz, ebene), w, ebene, tasche, r, schritt, huellen)


def _flaeche(
    st, netz, w, ebene, tasche, konturen, variante, r, schritt, stand=None, material=None,
    huellen=None,
):  # fmt: skip
    """Eine Fläche räumen – alle Lagen, in der Variante. `tasche`: die Kontur um sie, wenn sie
    der Boden einer Tasche ist (_tasche_um). Mit Materialstand nur, was über ihr noch steht:
    `stand` ist der vor der Operation (materialstand), `material` der in dieser Bahn – was die
    Flächen davor schon weggenommen haben (_Material). `huellen`: {Fläche: Hüllfläche im Raster}
    – jede Variante rechnet auf derselben, sie wird nur einmal gerechnet (an Manuels Testteil
    0,8 s je Fläche und Variante)."""
    if (
        tasche is not None
        and variante != "adaptiv"
        and not (variante == "morph" and w.morph_tasche)
    ):
        # In der Tasche gibt es von den Ringen nur die von innen nach außen – in jeder Variante,
        # damit alle dieselbe Arbeit tun (sonst „gewann“ eine, die die Tasche ausließ;
        # P-2026-10-01-26). Die Morph-Spirale (morph_tasche) hat ihre eigene Art.
        variante = "inseln"
    ziel = ebene.z + aufmass_boden_von(w, ebene.name)
    # Die Lagen beginnen am Rohteil – ob eine andere Operation es über der Fläche schon
    # weggefräst hat, weiß die Bahn nur aus dem Materialstand (P-2026-10-01-26); mit ihm am
    # höchsten Material, das der Fräser erreicht: in einer Tasche, um die diese Bahn schon
    # geräumt hat, an der Oberkante ihrer Wände.
    oben = w.oben
    if oben <= ziel + GLEICH:
        return
    zustellung = w.zustellung
    if w.schneidenlaenge > 0:
        zustellung = min(zustellung, w.schneidenlaenge)
    feld, toleranz, zugabe = _feld_der_flaeche(netz, w, ebene, tasche, r, schritt, huellen)
    # Wie hoch Rohteil stand, bevor die Operation begann (für den Adaptiv-Kern: wo neben einer
    # Insel nie Rohteil war, _ringe_adaptiv) – ohne Materialstand das Rechteck des Rohteils.
    feld.anfangs_hoehe = (
        np.where(feld.rohteil_zellen, stand.hoehen_an(feld.xs, feld.ys), -np.inf)
        if stand is not None
        else None
    )
    if tasche is not None:
        # Die Tasche endet an ihren Wänden: Liegt das Teil daneben tiefer als ihr Boden (eine
        # Tasche in einer Insel), dürfte die Spitze sonst auch dorthin – an Manuels Testteil
        # räumte der Boden der kleinen Tasche rund um die Insel, 10 min und 29 Rampen statt
        # 15 s (P-2026-10-02-78).
        feld.nur = _im_vieleck(feld.xs, feld.ys, *kb._kette(tasche, toleranz, schritt))
    ueber = None  # nur über der gewählten Fläche: wo die Spitze dafür hin muss
    if tasche is None and w.nur_ueber and w.nur_ueber.get(ebene.name):
        # Nur über der gewählten Fläche (Manuel, 2026-10-16, C-Ring: „ich wollte doch nur die nut
        # bearbeitet haben .. da wo eh frei ist druchzufahen ist kein problem .. nur das andere
        # muss ja erstmal garnicht sein“): die Spitze über ihr – bis einen Radius darüber hinaus,
        # sonst bliebe ihr Rand stehen –, und wo kein Rohteil ist (draußen, in der Luft), je Lage
        # dazu, was der Materialstand schon frei hat. Was davon nicht mit der Fläche
        # zusammenhängt (draußen hinter der Ringwand am C-Ring), fällt je Lage weg (_verbunden).
        ueber = feld.aufweiten(_ueber_der_flaeche(feld, w.nur_ueber[ebene.name]), r)
        feld.nur = ueber | ~feld.rohteil_zellen
    nur_ohne_stand = feld.nur if ueber is not None else None
    hoehe = naechste = None
    loch = None  # (x, y, Radius) eines Vorbohrlochs in der Tasche (_loch_im_material)
    decke = w.oben
    if stand is not None or material is not None:
        hoehe, naechste, oben, decke = _mit_stand(st, feld, stand, material, oben, ziel, zugabe, w)
        if oben <= ziel + MATERIAL:
            # Über der Fläche steht nichts mehr, was der Fräser hier wegnehmen kann – steht in
            # der Tasche noch etwas, passt er nicht hinein.
            if tasche is not None and _steht_in_der_tasche(feld, naechste, ziel):
                st.ausgelassen.append(ebene.name)
            return
        if hoehe is not None and variante == "morph" and not _ueberall_bis(feld, hoehe, oben, ziel):
            # Der Morph fährt ganze Ringe – auch durch Weggefrästes. Nur ein rundes Loch bis auf
            # den Grund der Tasche stört ihn nicht: Vorgebohrt, beginnt er darin (Manuel,
            # 2026-10-25: „immer wenn man eintauchen muss ists gut wenn vorgebohrt ist“; bis 0.365
            # fiel der Morph mit dem Loch weg, und der Adaptiv-Kern fuhr seine Helix daneben).
            if tasche is not None and w.morph_tasche:
                loch = _loch_im_material(feld, hoehe if naechste is None else naechste, oben, ziel)
            if loch is None:
                raise _KeinMorph()
    anzahl_lagen = max(1, int(math.ceil((oben - ziel - hf.LAGEN_SPIEL) / zustellung)))
    lagen = oben - (oben - ziel) * np.arange(1, anzahl_lagen + 1) / anzahl_lagen
    r_ein = w.einfahrradius if w.einfahrradius and w.einfahrradius > 0 else kb.EINFAHRT_ANTEIL * r
    gerade = kb.GERADE_ANTEIL * r
    material_links = not w.gleichlauf  # Gleichlauf (M3): das Material rechts
    genaue = inselringe(konturen, ebene, w, r, schritt, toleranz, material_links)
    vorige = oben
    gefahren = False
    w_flaeche = w
    for lage in lagen:
        lage = float(lage)
        if nur_ohne_stand is not None and hoehe is not None:
            feld.nur = nur_ohne_stand | (hoehe <= lage + GLEICH)  # schon frei: durchfahren
        erlaubt = feld.erlaubt_feld(lage, ziel)
        if ueber is not None:
            # Nur, was mit der Fläche zusammenhängt: Draußen hinter einer Wand fuhren die Ringe
            # sonst in der Luft (am C-Ring um das ganze Rohteil).
            erlaubt = _verbunden(erlaubt, ueber)
        if hoehe is not None and not feld.material_setzen(hoehe, naechste, lage, erlaubt):
            vorige = lage  # über der Lage nichts, was der Fräser hier wegnehmen kann
            continue
        if w.eng_lassen and tasche is None:
            eng = _eng_von_aussen(feld, erlaubt, r, w.aufmass)
            if eng is not None:
                erlaubt = erlaubt & ~eng
                if ebene.name not in st.ausgelassen:
                    st.ausgelassen.append(ebene.name)
        if w.nur_eng > r and tasche is None:
            # Das Erlaubte des größeren Fräsers: das eigene um die Differenz der Radien enger.
            erlaubt_gross = ~feld.aufweiten(~erlaubt, w.nur_eng - r)
            eng = _eng_von_aussen(feld, erlaubt_gross, w.nur_eng, w.aufmass)
            if eng is None:
                vorige = lage  # hier räumte der größere alles
                continue
            # Das enge Gebiet – und hinein durch die Luft (von außen, Manuel: „von ausen
            # rausarbeiten“), aber nicht neben Material außerhalb davon: dort stand im Raster ein
            # Hauch, den der größere schon genommen hat.
            gebiet = feld.aufweiten(eng, w.nur_eng + feld.schritt)
            daneben = feld.rohteil_zellen & ~gebiet
            luft = ~feld.rohteil_zellen & ~feld.aufweiten(daneben, r + feld.schritt)
            erlaubt = erlaubt & (gebiet | luft)
        feld.frei[:] = False
        # Eine dünne Lage nimmt der Fräser breit, mit ae = R und dem Vorschub, bei dem der Span
        # so dick bleibt (bahn.DUENN): An Manuels Testteil ist der Millimeter über der oberen
        # Stufe in der Hälfte der Zeit weg.
        w, w_lage, anteil = w_flaeche, w_flaeche, 1.0
        if vorige - lage <= bn.DUENN * 2.0 * r + GLEICH and w.zeilenabstand < r - GLEICH:
            w_lage = dataclasses.replace(w, zeilenabstand=r)
            anteil = bn.spanausgleich(w.zeilenabstand, 2.0 * r) / bn.spanausgleich(r, 2.0 * r)
            st.breit[round(lage, 4)] = r
        w = w_lage
        beginn = len(st.punkte)
        ablauf = _Lage(st, feld, w, r, r_ein, gerade, lage, vorige, erlaubt, schritt, oben, decke)
        ablauf.stand_hoehe = hoehe
        if tasche is not None:
            # Der genaue Ring an der Wand auch in der spitzen Ecke, nachgerechnet (_genau).
            ablauf.nachpruefen = _Nachpruefen(feld, netz, w_flaeche, lage, ziel, toleranz)
        gesperrt = ~erlaubt
        # Zur sicheren Seite: das Gesperrte um eine Zelle breiter – auch diagonal, sonst
        # berührt der Ring am Niveau 0 an runden Wänden einen gesperrten Knoten und reißt ab.
        breiter = gesperrt.copy()
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                if di or dj:
                    breiter |= np.roll(np.roll(gesperrt, di, 0), dj, 1)
        gesperrt = breiter
        D = feld.abstand_zu(
            gesperrt & feld.im_raster(*np.meshgrid(feld.xs, feld.ys, indexing="ij"))
        )
        ringe_vorher = st.ringe
        st.tiefen[round(lage, 4)] = max(st.tiefen.get(round(lage, 4), 0.0), vorige - lage)
        if tasche is None and variante == "inseln" and not np.isfinite(D).any():
            variante = "rohteil"  # keine Insel: nur die Ringe vom Rohteil her
        if variante == "adaptiv":
            # Der Kern räumt bis auf einen Rand vor dem Gesperrten, den nimmt der Ring an der Wand.
            _ringe_adaptiv(ablauf, feld, w, r, D, schritt)
            ablauf.einschwenken = True
            _ringe_um_inseln(ablauf, feld, w, D, material_links, schritt, toleranz, True, genaue)
            _nadeln_fahren(ablauf, _nadeln(feld, st.punkte[beginn:], lage, D, erlaubt, r))
        elif tasche is None and variante == "rohteil":
            _ringe_vom_rohteil(ablauf, feld, w, r, D, material_links, schritt, toleranz)
            _ringe_um_inseln(ablauf, feld, w, D, material_links, schritt, toleranz, True, genaue)
        elif tasche is None and variante == "morph":
            _ringe_morph(ablauf, feld, w, r, D, material_links, schritt, toleranz, genaue)
            _ringe_um_inseln(ablauf, feld, w, D, material_links, schritt, toleranz, True, genaue)
        elif tasche is not None and variante == "morph" and w.morph_tasche:
            _ringe_morph_tasche(
                ablauf, feld, w, r, D, material_links, schritt, toleranz, genaue, loch
            )
        elif tasche is None and variante == STICHE:
            _ringe_stiche(ablauf, feld, w, r, D, material_links, schritt, toleranz, genaue)
        else:
            _ringe_um_inseln(ablauf, feld, w, D, material_links, schritt, toleranz, False, genaue)
        if tasche is not None and st.ringe == ringe_vorher and GENAU_ECKE:
            _kleine_tasche(ablauf, genaue)
        ablauf.reste_fahren()
        ablauf.heben()
        if anteil < 1.0:
            st.punkte[beginn:] = [
                p if p.eilgang else dataclasses.replace(p, anteil=p.anteil * anteil)
                for p in st.punkte[beginn:]
            ]
        w = w_flaeche
        if hoehe is not None:
            hoehe[feld.frei] = np.minimum(hoehe[feld.frei], lage)
        if st.ringe > ringe_vorher:
            st.lagen += 1
            gefahren = True
        vorige = lage
    feld.ganzes_rohteil()
    if gefahren:
        st.flaechen += 1
    elif tasche is not None and _steht_in_der_tasche(feld, naechste, ziel):
        st.ausgelassen.append(ebene.name)  # Material, aber kein Ring: der Fräser passt nicht


def _kleine_tasche(ablauf, genaue):
    """Eine Tasche, in der das Raster keinen Ring findet: Unter etwa Fräser + 3 mm bleibt zwischen
    den gesperrten Knoten (0,5 mm, das Gesperrte eine Zelle breiter) kein erlaubter – eine
    quadratische Tasche räumte der Ø 6 (braucht mit Aufmaß 6,6 mm) erst ab 9,5 mm, 6,7 … 9,0 mm
    hießen „der Fräser passt nicht hinein“ (B-035). Dann der genaue Ring aus ihrer Kontur
    (inselringe), wenn er überall nachgerechnet hält (_Nachpruefen): mit der Rampe rundum hinab,
    dann einmal herum – die Stirn deckt dabei die Mitte."""
    pruefer = ablauf.nachpruefen
    if pruefer is None:
        return
    for genauer in genaue:
        if genauer.tasche and pruefer.ring_haelt(genauer):
            ablauf.ring(dataclasses.replace(genauer, streng=pruefer), kennung="kleine tasche")


def _zusammen(maske, saat):
    """Die Zellen der Maske, die über acht Nachbarn mit `saat` zusammenhängen – mit SciPy in
    einem Zug, sonst _verbunden."""
    try:
        from scipy import ndimage
    except ImportError:
        return _verbunden(maske, saat)
    marken, _anzahl = ndimage.label(maske, structure=np.ones((3, 3), dtype=bool))
    treffer = np.unique(marken[maske & saat])
    return np.isin(marken, treffer[treffer > 0])


def _grosse_teile(maske, mindest):
    """Die zusammenhängenden Teile der Maske (acht Nachbarn) mit mindestens `mindest` Zellen."""
    try:
        from scipy import ndimage
    except ImportError:
        ndimage = None
    if ndimage is not None:
        marken, anzahl = ndimage.label(maske, structure=np.ones((3, 3), dtype=bool))
        if not anzahl:
            return np.zeros_like(maske)
        groesse = np.bincount(marken.ravel())
        gross = np.flatnonzero(groesse >= mindest)
        return np.isin(marken, gross[gross > 0])
    ergebnis = np.zeros_like(maske)
    rest = maske.copy()
    while rest.any():
        saat = np.zeros_like(rest)
        saat[np.unravel_index(int(np.argmax(rest)), rest.shape)] = True
        teil = _verbunden(rest, saat)
        if int(teil.sum()) >= mindest:
            ergebnis |= teil
        rest &= ~teil
    return ergebnis


def _eng_von_aussen(feld, erlaubt, r, aufmass):
    """(nx, ny) – die Zellen, in die die Mitte des Fräsers (Radius `r`) von außen nur durch eine
    Engstelle schmaler als 2 D kommt; None, wenn keine (W-034). Von außen heißt: aus der Luft am
    Rand des Rasters, ohne eine Wand zu berühren, mit beliebig kleinem Fräser – was so nicht
    erreichbar ist (eine geschlossene Tasche), bleibt beim Fräser (Helix). Bequem ist die Mitte
    mit einem Radius Spiel (das Erlaubte um `r` eingezogen); was die bequeme Mitte von außen
    erreicht, und was um einen Radius daneben liegt, nimmt dieser Fräser. Kleine Reste (Ecken, so
    groß wie r² nicht) bleiben bei ihm."""
    s = feld.schritt
    rand = np.zeros(erlaubt.shape, dtype=bool)
    rand[0, :] = rand[-1, :] = rand[:, 0] = rand[:, -1] = True
    luft = ~feld.rohteil_zellen
    saat = rand & erlaubt & luft
    if not saat.any():
        return None
    frei = feld.aufweiten(erlaubt, max(r + aufmass - s, 0.0))  # außerhalb des Teils
    aussen = _zusammen(frei, rand & frei & luft)
    bequem = ~feld.aufweiten(~erlaubt, r)
    hin = _zusammen(bequem, saat & bequem)
    erreicht = erlaubt & feld.aufweiten(hin, r + s)
    eng = _grosse_teile(erlaubt & aussen & ~erreicht, int(math.ceil(r * r / (s * s))))
    if not eng.any():
        return None
    # Mit seiner Mündung: Sonst knabberte der große Fräser an ihr, im Sägezahn (am C-Ring vor dem
    # Schlitz), und der kleinere fuhr sie danach noch einmal.
    return erlaubt & feld.aufweiten(eng, r + s)


def _verbunden(maske, saat):
    """Die Zellen der Maske, die über acht Nachbarn mit `saat` zusammenhängen (in der Maske)."""
    jetzt = maske & saat
    while True:
        p = np.pad(jetzt, 1)
        nachbarn = (
            p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
            | p[:-2, :-2] | p[2:, 2:] | p[:-2, 2:] | p[2:, :-2]
        )  # fmt: skip
        neu = jetzt | (maske & nachbarn)
        if (neu == jetzt).all():
            return neu
        jetzt = neu


def _ueber_der_flaeche(feld, schleifen):
    """(nx, ny): liegt der Knoten über der Fläche mit den Umriss-Schleifen `schleifen`
    ([(x, y) …] je Schleife: außen und Löcher) – gerade/ungerade, so zählt ein Loch heraus."""
    maske = np.zeros((feld.nx, feld.ny), dtype=bool)
    for schleife in schleifen:
        if len(schleife) >= 3:
            px, py = zip(*schleife, strict=True)
            maske ^= _im_vieleck(feld.xs, feld.ys, px, py)
    return maske


def _steht_in_der_tasche(feld, naechste, ziel):
    """Steht in der Tasche (feld.nur) über ihrem Boden noch Material – abseits der Wände (zwei
    Zellen: dort sieht das Raster die Wand selbst und das Aufmaß an ihr)? `naechste`: die Höhen
    des Materialstands je Knoten; None: Das Rohteil steht noch ganz."""
    innen = feld.nur & ~feld.aufweiten(~feld.nur, 2.0 * feld.schritt)
    if naechste is not None:
        innen = innen & (naechste > ziel + MATERIAL)
    return innen.sum() * feld.schritt * feld.schritt >= MINDESTFLAECHE


class _Material:
    """Der Materialstand in der Bahn selbst (Spezifikation Strategien 13.5, T1): das Rohteil –
    oder der Stand vor der Operation (`stand`, W-012) –, abgetragen um die Flächen, die diese
    Bahn schon geräumt hat. So fräst jede Fläche nur, was über ihr noch steht: An Manuels
    Testteil räumt erst die Platte außen um die Insel, 23 tief; die Insel oben danach nur noch
    über sich, nicht noch einmal über allem."""

    def __init__(self, w, stand):
        from . import materialstand as mst  # erst hier: es bringt den Job mit
        from . import restmaterial as rm

        if stand is not None:
            self.stand = mst._kopie(stand)
        else:
            x_von, x_bis, y_von, y_bis = w.rohteil
            quader = rm.Quader(x_von, x_bis, y_von, y_bis, w.oben - 1.0, w.oben, mst.SCHRITT)
            self.stand = mst.Materialstand(quader, quader.h.copy())
        self._fraeser = mst._grosszuegig(w.form)
        self._fahre = mst._fahre_punkte

    def fahre(self, punkte):
        """Die Bahn einer Fläche ([bahn.Punkt]) nimmt weg, was sie trifft."""
        self._fahre(self.stand.quader, punkte, self._fraeser)

    def hoehen_an(self, xs, ys, naechste=False):
        """Wie materialstand.Materialstand.hoehen_an."""
        return self.stand.hoehen_an(xs, ys, naechste)


def _mit_stand(st, feld, stand, material, oben, ziel, zugabe, w):
    """Der Materialstand über der Fläche: (Höhen je Knoten, die der nächsten Zelle, wo die
    Lagen beginnen, Decke für den Eilgang) – die Höhen None, wenn über allen Lagen überall noch
    das ganze Rohteil steht (dann wie ohne). Die Höhen kommen aus `material` (was diese Bahn
    schon weggenommen hat, _Material), sonst aus `stand` (vor der Operation, W-012). Mit `stand`
    zählt es dazu, was über der Fläche noch steht und was die Operationen davor dort schon
    weggenommen haben: dort, wohin die Stirn auf ihr kommt."""
    rohteil = feld.rohteil_zellen
    quelle = material if material is not None else stand
    hoehe = np.where(rohteil, quelle.hoehen_an(feld.xs, feld.ys), -np.inf)
    naechste = np.where(rohteil, quelle.hoehen_an(feld.xs, feld.ys, naechste=True), -np.inf)
    if stand is not None:
        bereich = rohteil & feld.aufweiten(feld.erlaubt_feld(ziel, ziel), feld.r)
        maske = stand.maske_aus(feld.xs, feld.ys, bereich)
        noch, weg = stand.volumen(maske, ziel)
        st.noch += noch
        st.weg += weg
        st.davor += [name for name in stand.wer(maske) if name not in st.davor]
    if not (rohteil & (hoehe < oben - GLEICH)).any():
        return None, None, oben, w.oben
    # Die Lagen beginnen am höchsten Material, das der Fräser erreicht: je Knoten, wie tief die
    # Spitze dort darf, das Tiefste ringsum (ein Quadrat statt der Stirn – lieber eine Lage zu
    # viel, die ausfällt, als Material, das stehen bleibt; auch was nur der Rand der Stirn trifft,
    # wie ein Rest an einer Wand).
    spitze = np.where(feld.roh <= ziel + GLEICH, ziel, feld.roh + zugabe)
    if feld.nur is not None:
        spitze = np.where(feld.nur, spitze, np.inf)  # in der Tasche: nur in ihrer Kontur
    tief = _kleinstes_um(spitze, int(max(feld.r - feld.schritt - 0.01, 0.0) / feld.schritt))
    erreicht = rohteil & (naechste > np.maximum(tief, ziel) + MATERIAL)
    if not erreicht.any():
        return hoehe, naechste, ziel, w.oben
    endlich = rohteil & np.isfinite(hoehe)
    decke = min(w.oben, float(hoehe[endlich].max()))
    return hoehe, naechste, min(oben, float(naechste[erreicht].max())), decke


def _ueberall_bis(feld, hoehe, oben, ziel):
    """Steht das Material überall, wohin der Fräser auf der Fläche kommt, noch mindestens bis
    `oben` (die erste Lage) – nur eben tiefer, nirgends schon etwas herausgefräst? Dann fährt
    der Morph mit seinen ganzen Ringen nirgends durch die Luft: nach dem Planfräsen davor etwa
    (P-2026-10-24-17; bis dahin sperrte jeder Materialstand den Morph – an Manuels 50 × 50 mit
    Zapfen der schnellste)."""
    bereich = feld.rohteil_zellen & feld.aufweiten(feld.erlaubt_feld(ziel, ziel), feld.r)
    return bool(bereich.any()) and bool((hoehe[bereich] >= oben - GLEICH).all())


def _loch_im_material(feld, hoehe, oben, ziel):
    """(x, y, Radius) eines runden Lochs, wenn dem Material über der Fläche nur das fehlt – bis auf
    ihren Grund (`ziel`) frei, ein Stück, rund um seinen Schwerpunkt; sonst None. So sieht ein
    Vorbohrloch im Materialstand aus (raeumen.loecher_im_stand)."""
    bereich = feld.rohteil_zellen & feld.aufweiten(feld.erlaubt_feld(ziel, ziel), feld.r)
    fehlt = bereich & (hoehe < oben - GLEICH)
    if not fehlt.any() or not bool((hoehe[fehlt] <= ziel + MATERIAL).all()):
        return None
    gx, gy = np.meshgrid(feld.xs, feld.ys, indexing="ij")
    mx, my = float(gx[fehlt].mean()), float(gy[fehlt].mean())
    radius = math.sqrt(float(fehlt.sum()) * feld.schritt * feld.schritt / math.pi)
    abstand = np.hypot(gx - mx, gy - my)
    if float(abstand[fehlt].max()) > radius + feld.schritt:
        return None  # nicht rund – oder mehrere Löcher
    if bool((bereich & ~fehlt & (abstand < radius - feld.schritt)).any()):
        return None
    # Der Radius: nicht größer als der Abstand zum nächsten Knoten mit Material – aus der Zahl der
    # Zellen allein fällt er zu groß aus (ein Ø 11,4 zählte als Ø 12).
    steht = bereich & ~fehlt
    if steht.any():
        radius = min(radius, float(abstand[steht].min()))
    return mx, my, radius


def _kleinstes_um(werte, k):
    """(nx, ny): je Knoten das Kleinste im Quadrat (2k + 1)² um ihn – am Rand, was im Raster
    liegt (je Achse ein gleitendes Minimum)."""
    ergebnis = werte.copy()
    for achse in (0, 1):
        quelle = ergebnis.copy()
        n = quelle.shape[achse]
        for d in range(1, min(k, n - 1) + 1):
            vorn = [slice(None), slice(None)]
            hinten = [slice(None), slice(None)]
            vorn[achse], hinten[achse] = slice(d, None), slice(None, -d)
            vorn, hinten = tuple(vorn), tuple(hinten)
            np.minimum(ergebnis[vorn], quelle[hinten], out=ergebnis[vorn])
            np.minimum(ergebnis[hinten], quelle[vorn], out=ergebnis[hinten])
    return ergebnis


def _luecken_zu(drin, ganz, proben, geschlossen, laenge):
    """`drin` (je Probe des Rings: fahren?) mit den Lücken zwischen zwei Stücken gefüllt, die
    höchstens `laenge` (mm) lang sind und ganz in `ganz` liegen (dort führe der Ring ohne
    Materialstand) – beim geschlossenen Ring auch über den Anfang hinweg."""
    n = len(drin)
    if drin.all() or not drin.any():
        return drin
    ergebnis = drin.copy()
    reihe = np.arange(n)
    if geschlossen:
        reihe = np.roll(reihe, -int(np.flatnonzero(drin)[0]))  # beginnt in einem Stück
    werte = drin[reihe]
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
        luecke = reihe[a:k]
        if not ganz[luecke].all():
            continue
        folge = np.concatenate([[reihe[a - 1]], luecke, [reihe[k % n]]])
        if np.sum(np.hypot(np.diff(proben.x[folge]), np.diff(proben.y[folge]))) <= laenge:
            ergebnis[luecke] = True
    return ergebnis


def form_mit_aufmass(form, aufmass):
    """Die Fräserform um das Aufmaß größer – für die Hüllfläche."""
    return form.mit_aufmass(aufmass)


def verbreitert(maske, breit, geschlossen):
    """Die Maske längs eines Rings um `breit` Proben nach beiden Seiten verbreitert – geschlossen
    über den Anfang hinweg. Gleich lang wie `maske`, auch wenn der Ring weniger Proben hat als
    das Fenster (mit np.convolve „same“ kam dort eine andere Länge heraus: „operands could not be
    broadcast“, am Gehäuse mit vorgebohrten Löchern, P-2026-10-25-42)."""
    maske = np.asarray(maske, dtype=bool)
    if geschlossen:
        kern = np.take(maske, np.arange(-breit, len(maske) + breit), mode="wrap")
    else:
        leer = np.zeros(breit, dtype=bool)
        kern = np.concatenate([leer, maske, leer])
    return np.convolve(kern, np.ones(2 * breit + 1), "valid") > 0


def _naechster_zuerst(ablauf, ringe, eng, kennung, nur=None, luft=False):
    """Fährt die Ringe – immer den, der der Spitze am nächsten liegt, zuerst."""
    while ringe:
        if ablauf.ort is None:
            naechster = 0
        else:
            naechster = min(
                range(len(ringe)),
                key=lambda k: float(
                    np.min(
                        np.hypot(
                            ringe[k].proben.x - ablauf.ort[0], ringe[k].proben.y - ablauf.ort[1]
                        )
                    )
                ),
            )
        ring = ringe.pop(naechster)
        ablauf.ring(
            ring,
            eng=eng,
            kennung=kennung,
            nur=None if nur is None else nur.get(id(ring)),
            luft=luft,
        )


RUNDE_LUFT = 0.25  # so viel einer Runde darf durch die Luft führen (_runde_durch_die_luft)
GEODAETISCH_UMLAEUFE = 16  # höchstens so oft hin und zurück über das Raster
_GROSS = 1e7  # trennt die Abschnitte einer Zeile beim gleitenden Minimum
_UNERREICHT = 1e6


def _geodaetisch(start, frei, schritt):
    """(nx, ny) mm: der kürzeste Weg von den Startwerten `start` (inf: kein Start) zu jeder
    Zelle, nur durch freie Zellen (`frei`) – um Gesperrtes herum; inf, wohin kein Weg führt.
    Achteckig gemessen (gerade `schritt`, schräg √2 · `schritt`): höchstens 8 % länger als der
    gerade Weg – Höhenlinien in gleichem Abstand liegen so höchstens so weit auseinander, eher
    enger. Zeilenweise hin und zurück; in der Zeile das gleitende Minimum je Abschnitt zwischen
    Gesperrtem (numpy, ohne Schleife je Zelle); um Inseln herum braucht es mehrere Umläufe.
    Ab KERN_AB_KNOTEN im Rechenkern (Rechnung 20) – gleich bis auf die Stellen, die hier der
    Versatz _GROSS kostet (gemessen 1,3e-7 mm)."""
    if np.size(frei) >= KERN_AB_KNOTEN:
        from . import kern

        if kern.bereit():
            feld = kern.geodaetisch(start, frei, schritt, GEODAETISCH_UMLAEUFE)
            if feld is not None:
                return feld
    G = np.where(frei, start, np.inf)
    nx, ny = G.shape
    s, sd = float(schritt), float(schritt) * math.sqrt(2.0)
    weg = np.arange(ny) * s
    gesperrt = ~frei
    abschnitt = np.cumsum(gesperrt, axis=1) * _GROSS
    abschnitt_r = np.cumsum(gesperrt[:, ::-1], axis=1) * _GROSS

    def zeile(i):
        g = np.minimum(G[i], _UNERREICHT)
        lauf = np.minimum.accumulate(g - weg - abschnitt[i]) + weg + abschnitt[i]
        g = np.minimum(g, lauf)[::-1]
        lauf = np.minimum.accumulate(g - weg - abschnitt_r[i]) + weg + abschnitt_r[i]
        g = np.minimum(g, lauf)[::-1]
        G[i] = np.where(frei[i] & (g < _UNERREICHT - 1.0), g, np.inf)

    for _ in range(GEODAETISCH_UMLAEUFE):
        vorher = G.copy()
        for reihen in (range(nx), range(nx - 1, -1, -1)):
            vorige = None
            for i in reihen:
                if vorige is not None:
                    p = G[vorige]
                    kandidat = p + s
                    kandidat[1:] = np.minimum(kandidat[1:], p[:-1] + sd)
                    kandidat[:-1] = np.minimum(kandidat[:-1], p[1:] + sd)
                    G[i] = np.where(frei[i], np.minimum(G[i], kandidat), np.inf)
                zeile(i)
                vorige = i
        if np.array_equal(vorher, G):
            break
    return G


def _vielecke(werte, feld, spiegeln=False):
    """Die geschlossenen Höhenlinien des Feldes `werte` beim Niveau 0 als Vielecke [[x, y], …],
    das erste Eck am Ende noch einmal – für den Adaptiv-Kern. `spiegeln`: an der y-Achse
    gespiegelt."""
    vorzeichen = -1.0 if spiegeln else 1.0
    ergebnis = []
    for punkte, geschlossen in _hoehenlinien(werte, feld.xs, feld.ys, 0.0):
        if not geschlossen or len(punkte) < 3:
            continue
        punkte = _vereinfacht(punkte, ADAPTIV_ECKEN, True)
        if len(punkte) < 3:
            continue
        ecken = [[vorzeichen * float(x), float(y)] for x, y in punkte]
        ergebnis.append([*ecken, ecken[0]])
    return ergebnis


def _dicht(ecken, schritt):
    """(x, y) längs des Linienzugs `ecken` (m, 2) – seine Ecken und dazwischen Stellen, höchstens
    `schritt` auseinander."""
    ecken = np.asarray(ecken, dtype=float).reshape(-1, 2)
    if len(ecken) < 2:
        return ecken[:, 0].copy(), ecken[:, 1].copy()
    weg = np.hypot(np.diff(ecken[:, 0]), np.diff(ecken[:, 1]))
    anzahl = np.maximum(1, np.ceil(weg / schritt)).astype(np.int64)
    stueck = np.repeat(np.arange(len(anzahl)), anzahl)
    vorher = np.repeat(np.cumsum(anzahl) - anzahl, anzahl)
    t = (np.arange(len(stueck)) - vorher + 1) / anzahl[stueck]
    x = ecken[stueck, 0] + t * (ecken[stueck + 1, 0] - ecken[stueck, 0])
    y = ecken[stueck, 1] + t * (ecken[stueck + 1, 1] - ecken[stueck, 1])
    return np.concatenate([ecken[:1, 0], x]), np.concatenate([ecken[:1, 1], y])


def _adaptiv_rechenkern_da():
    """Rechnet der Rust-Rechenkern den Adaptiv-Kern (Rechnung 33) – ist er da, kennt er sie, und
    ist er nicht mit `CAMADDON_ADAPTIV=freecad` abgewählt?"""
    import os

    if os.environ.get("CAMADDON_ADAPTIV") == "freecad":
        return False
    try:
        from . import kern

        return bool(kern.bereit() and kern.kennt_adaptiv())
    except Exception:  # noqa: BLE001 – ohne Kern rechnet FreeCADs Kern
        return False


def neuer_adaptiv_kern():
    """Rechnet der Adaptiv-Kern von 26.3 und dem Wochen-Build (Ziel und Minimum der Helix) – nicht
    der von 1.1 (ein fester Durchmesser)? Der Rust-Rechenkern (Rechnung 33) ist immer der neue,
    auch unter FreeCAD 1.1; sonst entscheidet FreeCADs libarea. Ohne Kern: nein. Seine Bahnen sind
    andere – der Prüfstand misst sie gegen eigene Bestmarken (P-2026-10-10-43), und die Eingabe
    wird für ihn anders vorbereitet (_ringe_adaptiv: Inseln zählen als Material)."""
    if _adaptiv_rechenkern_da():
        return True
    try:
        import area  # FreeCADs libarea

        return not hasattr(area.Adaptive2d(), "helixRampDiameter")
    except Exception:  # ein FreeCAD ohne den Kern
        return False


KEHRE = -0.5  # so weit kehrt eine Richtung um (Skalarprodukt; > 120°), wie pruefstand sie zählt


def _kehrt_um(x, y):
    """Kehrt der Linienzug (x, y) irgendwo um – zwei aufeinanderfolgende Richtungen um mehr als
    120° (wie pruefstand.kehren_im_programm)?"""
    dx, dy = np.diff(np.asarray(x, dtype=float)), np.diff(np.asarray(y, dtype=float))
    laenge = np.hypot(dx, dy)
    da = laenge > _WINZIG
    if da.sum() < 2:
        return False
    ux, uy = dx[da] / laenge[da], dy[da] / laenge[da]
    return bool((ux[:-1] * ux[1:] + uy[:-1] * uy[1:] < KEHRE).any())


def _helix_setzen(kern, durchmesser):
    """Der Durchmesser der Helix ins Volle am Adaptiv-Kern. FreeCAD 1.1 kennt einen festen
    (`helixRampDiameter`); der Wochen-Build und 26.3 ein Ziel und ein Minimum, zwischen denen er
    selbst wählt (`helixRampTargetDiameter`, `helixRampMinDiameter`) – das alte Attribut gibt es
    dort nicht mehr (Manuel, 2026-10-10: AttributeError in FreeCAD 26.3.0RC1). Beide gleich
    gesetzt, rechnet er wie bisher mit genau diesem Durchmesser."""
    if hasattr(kern, "helixRampDiameter"):
        kern.helixRampDiameter = durchmesser
    else:
        kern.helixRampTargetDiameter = durchmesser
        kern.helixRampMinDiameter = durchmesser


def _adaptiv_rechnen(kern, material, grenzen):
    """`Execute` des Adaptiv-Kerns. Im Wochen-Build und in 26.3 will er zwischen Gebiet und
    Rückmeldung eine dritte Liste – was schon geräumt ist (`clearedPaths`, für das Restmaterial
    der CAM-Operation) –, hier leer; FreeCAD 1.1 kennt sie nicht. Mit der falschen Zahl wirft
    pybind11 TypeError, bevor er rechnet – dann die andere."""

    def weiter(_wege):
        uhren.atmen()  # die Rückmeldung des Kerns: das Fenster zeichnet neu (P-2026-10-11-67)
        return False  # nie abbrechen

    try:
        return kern.Execute(material, grenzen, [], weiter)
    except TypeError:
        return kern.Execute(material, grenzen, weiter)


def _adaptiv_im_rechenkern(material, grenzen, einstellungen):
    """Dieselbe Rechnung im Rust-Rechenkern (Rechnung 33, `kern.adaptiv`: FreeCADs Adaptiv-Kern,
    nach Rust übertragen – Manuel, 2026-12-18: „den adaptivekern von freecad auf Rust umstellen
    so dass wir hier wieder Zeit sparen“). Gleiche Eingabe gibt dort jedes Mal dieselbe Bahn
    (FreeCADs Kern streut, darum der Merker _ADAPTIV), getrennte Gebiete rechnen nebeneinander.
    None ohne Kern, mit einem beiliegenden Kern ohne diese Rechnung oder wenn er ablehnt – dann
    rechnet FreeCADs Kern wie bisher. `CAMADDON_ADAPTIV=freecad` nimmt immer FreeCADs Kern (zum
    Vergleichen)."""
    if not _adaptiv_rechenkern_da():
        return None
    from . import kern

    return kern.adaptiv(
        material,
        grenzen,
        einstellungen["durchmesser"],
        einstellungen["schritt"],
        einstellungen["genau"],
        einstellungen["helix"],
        ADAPTIV_HALTEN,
    )


def _adaptiv_in_freecad(material, grenzen, einstellungen):
    """FreeCADs Adaptiv-Kern (area.Adaptive2d): die Gebiete vor dem Spiegeln, in der Form von
    adaptiv_kern. _KeinAdaptiv, wenn er nicht rechnet."""
    try:
        import area  # FreeCADs libarea

        innen = area.AdaptiveOperationType.ClearingInside
        schneiden = area.AdaptiveMotionType.Cutting
        durchs_freie = area.AdaptiveMotionType.LinkClear
        # Je Versuch ein frischer Kern: Ein zweites Execute auf demselben rechnet nicht dasselbe.
        kern = area.Adaptive2d()
        kern.toolDiameter = einstellungen["durchmesser"]
        kern.keepToolDownDistRatio = ADAPTIV_HALTEN
        kern.stockToLeave = 0.0
        kern.tolerance = einstellungen["genau"]
        kern.forceInsideOut = False
        kern.finishingProfile = True
        kern.opType = innen
        kern.stepOverFactor = einstellungen["schritt"]
        _helix_setzen(kern, einstellungen["helix"])
        ergebnisse = _adaptiv_rechnen(kern, material, grenzen)
    except Exception as fehler:  # ein FreeCAD ohne den Kern, oder er findet keinen Anfang
        raise _KeinAdaptiv() from fehler
    gebiete = []
    for ergebnis in ergebnisse:
        stuecke = []
        for art, ecken in ergebnis.AdaptivePaths:
            ecken = np.asarray(ecken, dtype=float).reshape(-1, 2)
            if len(ecken):
                stuecke.append((art == schneiden, art == durchs_freie, ecken))
        start = (float(ergebnis.StartPoint[0]), float(ergebnis.StartPoint[1]))
        mitte = (float(ergebnis.HelixCenterPoint[0]), float(ergebnis.HelixCenterPoint[1]))
        gebiete.append((start, mitte, stuecke))
    return gebiete


def adaptiv_kern(material, grenzen, einstellungen):
    """Auch im Nebenrechner: der Adaptiv-Kern auf dem Material und im Gebiet (Vielecke,
    _vielecke) mit `einstellungen` (_ringe_adaptiv) – im Rust-Rechenkern
    (_adaptiv_im_rechenkern), sonst FreeCADs Kern (area.Adaptive2d). Seine Gebiete
    [(Start, Mitte der Helix, [(schneidet, durchs Freie, Ecken (m, 2))])], gespiegelt zurück, wenn
    die Vielecke gespiegelt waren. _KeinAdaptiv, wenn er nicht rechnet."""
    roh = _adaptiv_im_rechenkern(material, grenzen, einstellungen)
    if roh is None:
        roh = _adaptiv_in_freecad(material, grenzen, einstellungen)
    vorzeichen = -1.0 if einstellungen["spiegeln"] else 1.0
    gebiete = []
    for start, mitte, stuecke in roh:
        gespiegelt = []
        for schneidet, frei, ecken in stuecke:
            ecken = np.array(ecken, dtype=float).reshape(-1, 2)
            ecken[:, 0] *= vorzeichen
            gespiegelt.append((bool(schneidet), bool(frei), ecken))
        gebiete.append(
            (
                (vorzeichen * float(start[0]), float(start[1])),
                (vorzeichen * float(mitte[0]), float(mitte[1])),
                gespiegelt,
            )
        )
    return gebiete


def adaptiv_benutzt_beginnen():
    """Ab jetzt merkt sich der Adaptiv-Kern, welche Ergebnisse gebraucht werden (adaptiv_benutzt)
    – für die genaue Bahn des Räumens schon während der Vorschau (bearbeitung_vorschau
    .raeumen_genau, W-036)."""
    global _BENUTZT
    _BENUTZT = {}


def adaptiv_benutzt():
    """{Schlüssel: Gebiete} – was seit adaptiv_benutzt_beginnen gebraucht wurde; danach merkt er
    sich nichts mehr."""
    global _BENUTZT
    ergebnis = dict(_BENUTZT or {})
    _BENUTZT = None
    return ergebnis


def adaptiv_merken(eintraege, gebraucht=False):
    """Nimmt Ergebnisse des Adaptiv-Kerns aus einem Nebenrechner in _ADAPTIV auf (adaptiv_benutzt
    dort): Rechnet das Räumen hier mit genau dieser Eingabe, trifft es sie – und fährt genau die
    Bahn, die der Nebenrechner gerechnet hat (der Kern rechnet nie zweimal dasselbe). `gebraucht`:
    Sie gehören zu der Bahn, die hier gerade entsteht – merkt sich ein Lauf, was er braucht
    (adaptiv_benutzt_beginnen), zählen sie dazu: Die genaue Bahn der Vorschau (raeumen_genau)
    rechnet die Varianten selbst auf Nebenrechnern."""
    eintraege = eintraege or {}
    for schluessel, gebiete in eintraege.items():
        _ADAPTIV[schluessel] = gebiete
        _ADAPTIV.move_to_end(schluessel)
    while len(_ADAPTIV) > ADAPTIV_GEMERKT:
        _ADAPTIV.popitem(last=False)
    if gebraucht and _BENUTZT is not None:
        _BENUTZT.update(eintraege)


@contextlib.contextmanager
def _adaptiv_mitschreiben(gemerkt=None):
    """Für eine Rechnung im Nebenrechner (variante_rechnen, feiner_rechnen): nimmt erst den Merker
    des Hauptprozesses auf (`gemerkt`, ein Abzug von _ADAPTIV) – was er schon kennt, etwa aus der
    genauen Bahn der Vorschau, nimmt der Arbeiter genau so, statt den Kern neu zu fragen (der
    rechnet nie zweimal dasselbe) – und liefert danach in dem Wörterbuch, das es gibt, was die
    Rechnung vom Kern brauchte: Der Hauptprozess übernimmt es (adaptiv_merken), und rechnet er
    danach selbst damit, fährt er genau diese Bahn. Verschachtelt sicher: Ein Arbeiter rechnet,
    während er auf seine Unteraufträge wartet, auch selbst welche davon (Unterpool.warten) – was
    die äußere Rechnung mitschreibt, bleibt, und das hier Gebrauchte zählt dort mit."""
    global _BENUTZT
    adaptiv_merken(gemerkt)
    aussen, _BENUTZT = _BENUTZT, {}
    benutzt = {}
    try:
        yield benutzt
    finally:
        benutzt.update(_BENUTZT)
        if aussen is not None:
            aussen.update(benutzt)
        _BENUTZT = aussen


def _adaptiv_gebiete(material, grenzen, einstellungen):
    """adaptiv_kern() – mit Oberfläche auf einem Nebenrechner, während das Fenster neu zeichnet:
    Der Kern rechnet am Stück und meldet sich kaum (am Schwenkteil 10 s, dreimal), das Fenster
    stand so lange (P-2026-10-11-76). Ohne Oberfläche, in einem Arbeiter oder ohne Nebenrechner
    hier."""
    import os

    import FreeCAD

    if FreeCAD.GuiUp and os.environ.get("CAMADDON_ARBEITER") != "1":
        try:
            from . import nebenrechner as nr
        except ImportError:
            nr = None
        if nr is not None:
            try:
                pool = nr.pool()
                if pool.verfuegbar():
                    auftrag = pool.auftrag(
                        "raeumen_bahn", "adaptiv_kern", material, grenzen, einstellungen
                    )
                    return pool.warten([auftrag], zwischendurch=nr.ereignisse_ohne_eingaben)[0]
            except nr.NichtVerfuegbar:
                pass
            except nr.Fehler as fehler:
                raise _KeinAdaptiv() from fehler
    return adaptiv_kern(material, grenzen, einstellungen)


def _mitten(punkte, lage, abstand):
    """(x, y) der Mitten im Vorschub auf der Lage `lage`, längs der Sätze höchstens `abstand`
    auseinander – auch auf Bögen."""
    xs, ys = [], []
    for von, nach in zip(punkte, punkte[1:], strict=False):
        if nach.eilgang or abs(nach.z - lage) > GLEICH or abs(von.z - lage) > GLEICH:
            continue
        anzahl = max(1, int(math.ceil(bn.weg(von, nach) / abstand)))
        t = np.arange(anzahl + 1) / anzahl
        if nach.bogen is None:
            xs.append(von.x + t * (nach.x - von.x))
            ys.append(von.y + t * (nach.y - von.y))
            continue
        mx, my, uhr = nach.bogen
        a0 = math.atan2(von.y - my, von.x - mx)
        bogen = bn.winkel(von, nach)
        radius = math.hypot(von.x - mx, von.y - my)
        winkel = a0 - t * bogen if uhr else a0 + t * bogen
        xs.append(mx + radius * np.cos(winkel))
        ys.append(my + radius * np.sin(winkel))
    if not xs:
        return np.zeros(0), np.zeros(0)
    return np.concatenate(xs), np.concatenate(ys)


def _nadeln(feld, punkte, lage, D, erlaubt, r):
    """Nach dem Adaptiv-Kern (B-019): (nx, ny) – die Zellen, die das Raster für geschnitten hält
    (frei), an denen aber keine Mitte der Lage sicher nah genug vorbeikam. Der Kern lässt zwischen
    zwei Bahnen gelegentlich eine schmale Linse stehen – an der Platte des Prüfstands in jedem
    Lauf eine, 0,005 bis 0,04 mm² und 20 mm hoch, eine Nadel; `merke` setzt den Stempel um die auf
    die Zelle gerastete Mitte und sieht sie nicht. Sicher geschnitten ist eine Zelle, wenn eine
    Zelle mit einer Mitte nicht weiter als r − (Rasterfehler zweier Zellen + halber Abstand der
    Mitten) entfernt liegt: Dann liegt auch jeder Punkt im Umkreis einer halben Zelle in der
    Stirn."""
    s = feld.schritt
    nadel = np.zeros((feld.nx, feld.ny), dtype=bool)
    x, y = _mitten(punkte, lage, s / 2.0)
    if not len(x):
        return nadel
    drin = feld.im_raster(x, y)
    if not drin.any():
        return nadel
    i, j = feld.zellen(x[drin], y[drin])
    getroffen = np.zeros((feld.nx, feld.ny), dtype=bool)
    getroffen[i, j] = True
    sicher = feld.aufweiten(getroffen, r - (math.sqrt(2.0) * s + s / 4.0))
    return feld.frei & ~sicher & feld.rohteil_zellen & erlaubt & (D >= 0)


# _nadel_echt rechnet Abstände in Blöcken: so viele Prüfpunkte je Block, so viele Elemente
# (Punkte × Mitten, je 8 Byte) höchstens auf einmal – 16 MB je Zwischenstück.
NADEL_PUNKTE = 4096
NADEL_ELEMENTE = 2**21


def _nadel_echt(feld, gruppe, x, y, r):
    """Steht an der Gruppe (_nadeln) wirklich etwas? Genau nachgesehen: auf 0,02 mm um ihre
    Zellen (eine Linse liegt höchstens eine halbe Zellendiagonale neben einer von ihnen) der
    Abstand zu den Mitten `x`, `y` (dicht, _mitten) – größer als r heißt ungeschnitten. Die
    Prüfung im Raster (_nadeln) ist vorsichtig und meldet auch Stellen, die knapp geschnitten
    sind (am Prüfstand die Tasche: je Stelle 2 s mehr)."""
    rand = feld.schritt
    gx_ = feld.xs[gruppe[:, 0]]
    gy_ = feld.ys[gruppe[:, 1]]
    x0, x1 = float(gx_.min()) - rand, float(gx_.max()) + rand
    y0, y1 = float(gy_.min()) - rand, float(gy_.max()) + rand
    nah = (x > x0 - r - 0.1) & (x < x1 + r + 0.1) & (y > y0 - r - 0.1) & (y < y1 + r + 0.1)
    if not nah.any():
        return True
    mx, my = x[nah], y[nah]
    gx, gy = np.meshgrid(np.arange(x0, x1, 0.02), np.arange(y0, y1, 0.02), indexing="ij")
    gx, gy = gx.ravel(), gy.ravel()
    # In Blöcken über beide Seiten, je Block nur die Mitten in seiner Nähe: Eine große Gruppe
    # (2026-10-12, szenario_aufspannung: 210.000 Punkte gegen 1.950 Mitten je Schritt) brauchte
    # sonst über 10 GB auf einmal. Ein Punkt, der offen bleibt, genügt für die Antwort.
    r2 = r * r
    for g in range(0, len(gx), NADEL_PUNKTE):
        bx, by = gx[g : g + NADEL_PUNKTE], gy[g : g + NADEL_PUNKTE]
        nahe = (mx > bx.min() - r) & (mx < bx.max() + r) & (my > by.min() - r) & (my < by.max() + r)
        ax_alle, ay_alle = mx[nahe], my[nahe]
        offen = np.ones(len(bx), dtype=bool)
        je = max(1, NADEL_ELEMENTE // len(bx))
        for start in range(0, len(ax_alle), je):
            abstand = (bx[:, None] - ax_alle[start : start + je]) ** 2
            abstand += (by[:, None] - ay_alle[start : start + je]) ** 2
            offen &= abstand.min(axis=1) > r2
            if not offen.any():
                break
        if offen.any():
            return True
    return False


def _gruppen(maske):
    """[(i, j) der Zellen] je zusammenhängender Gruppe der Maske (acht Nachbarn)."""
    offen = {tuple(z) for z in np.argwhere(maske)}
    gruppen = []
    while offen:
        stapel = [offen.pop()]
        gruppe = []
        while stapel:
            i, j = stapel.pop()
            gruppe.append((i, j))
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    nachbar = (i + di, j + dj)
                    if nachbar in offen:
                        offen.remove(nachbar)
                        stapel.append(nachbar)
        gruppen.append(np.array(gruppe))
    return gruppen


def _nadeln_fahren(ablauf, nadel):
    """Holt die Nadeln (_nadeln) am Ende der Lage nach, je Gruppe einmal: neben ihr im Freien auf
    die Lage (die Stirn trifft sie dort nicht), dann waagerecht hin, bis sie unter den Schneiden
    liegt (die Mitte R/2 neben ihr) – unter der Stirn steht dabei sonst nichts. Die Nadel ist
    dünner als eine Zelle: kein Ring dafür (er fand neben ihr keinen Eingang und fuhr eine Rampe
    über die ganze Tiefe), kein Eintauchen über ihr (im Vorschub durch die ganze Höhe)."""
    if not nadel.any():
        return
    feld, w, st = ablauf.feld, ablauf.w, ablauf.st
    punkte = st.punkte
    r = ablauf.r
    mx, my = _mitten(punkte[ablauf.beginn :], ablauf.lage, 0.05)
    vorher = feld.frei.copy()
    for gruppe in _gruppen(nadel):
        if not _nadel_echt(feld, gruppe, mx, my, r):
            continue
        cx = float(np.mean(feld.xs[gruppe[:, 0]]))
        cy = float(np.mean(feld.ys[gruppe[:, 1]]))
        wahl = None
        for winkel in np.radians(np.arange(0.0, 360.0, 45.0)):
            ux, uy = math.cos(winkel), math.sin(winkel)
            ziel = (cx + 0.5 * r * ux, cy + 0.5 * r * uy)
            start = (cx + (1.5 * r + 1.0) * ux, cy + (1.5 * r + 1.0) * uy)
            qx = np.linspace(start[0], ziel[0], 8)
            qy = np.linspace(start[1], ziel[1], 8)
            if not feld.im_raster(qx, qy).all() or not feld.bei(ablauf.erlaubt, qx, qy).all():
                continue
            feld.frei[:] = vorher | nadel  # auf dem Weg darf nur die Nadel unter der Stirn stehen
            leer = float(np.max(feld.ungeschnitten(qx, qy))) <= 0.0
            feld.frei[:] = vorher & ~nadel  # am Anfang nicht einmal sie
            draussen = float(feld.ungeschnitten([start[0]], [start[1]])[0]) <= 0.0
            feld.frei[:] = vorher
            if leer and draussen:
                wahl = (start, ziel)
                break
        if wahl is None:
            continue  # kein Platz für die Stirn: bleibt ungeschnitten
        start, ziel = wahl
        hoch = ablauf.knapp if ablauf.unten else w.sicher
        if ablauf.unten and ablauf.ort is not None:
            punkte.append(bn.Punkt(True, ablauf.ort[0], ablauf.ort[1], hoch))
        punkte.append(bn.Punkt(True, start[0], start[1], hoch))
        punkte.append(bn.Punkt(True, start[0], start[1], ablauf._hinab(start, hoch)))
        punkte.append(bn.Punkt(False, start[0], start[1], ablauf.lage, True))
        punkt = bn.Punkt(False, ziel[0], ziel[1], ablauf.lage)
        st.laenge += bn.weg(punkte[-1], punkt)
        punkte.append(punkt)
        st.einfahrten += 1
        st.nadeln += 1
        feld.merke(np.linspace(start[0], ziel[0], 8), np.linspace(start[1], ziel[1], 8))
        vorher = feld.frei.copy()
        ablauf.ort, ablauf.unten = ziel, True


def _ringe_adaptiv(ablauf, feld, w, r, D, schritt):
    """Die Variante „adaptiv“ auf einer Lage: FreeCADs Adaptiv-Kern (area.Adaptive2d, der Kern
    der CAM-Operation „Adaptive“) räumt, was der Fräser auf der Lage erreicht – in Bahnen, die
    ihren Eingriff halten: von außen durch die Luft hinein, wo es geht (sonst über eine Helix),
    im Material weiter mit höchstens ADAPTIV_SCHRITT · ae, an Wänden entlang ohne quer
    hineinzufahren, zurück unten durchs Freie statt abzuheben. Manuel, 2026-10-02, zu den
    Ringen, die an einer Insel abreißen: „effektiv ist da nur ein Kreis“ – und zur Last: die
    schnellste Variante gewinnt, wenn sie sie hält. An seinem Testteil hob das Räumen mit den
    Ringen 56-mal ab und fuhr an jeder Wand quer in den Streifen (bis 5 ae); so 6-mal, 11 statt
    12,4 min.

    Der Kern bekommt Vielecke aus dem Raster: das Gebiet, in dem die Schneide sein darf – die
    Höhenlinie 0 des Feldes D (der Abstand zum Gesperrten, das dafür schon um eine Zelle breiter
    ist), nach außen R + ae über das Rohteil hinaus –, und das Material (der Rand des Rohteils
    oder dessen, was noch steht). Den schmalen Rand am Gesperrten nimmt danach der Ring an der
    Wand (_ringe_um_inseln), genau gerechnet. Der Kern fräst im Gleichlauf; für Gegenlauf wird gespiegelt. Geprüft wird
    hier nach: Die Mitte bleibt im Erlaubten, eingetaucht wird im Freien – sonst _KeinAdaptiv,
    und die Fläche bekommt Ringe."""
    try:
        import area  # noqa: F401 – FreeCADs libarea; ohne sie Ringe
    except Exception as fehler:  # ein FreeCAD ohne den Kern
        raise _KeinAdaptiv() from fehler
    ae = w.zeilenabstand
    spiegeln = not w.gleichlauf
    # Das Gebiet im Maß der Schneide (der Kern rückt selbst um R nach innen): so weit die Mitte
    # darf, und R dazu.
    gebiet = feld._tiefe_rohteil + (r + ae) + r
    if np.isfinite(D).any():
        gebiet = np.minimum(gebiet, np.where(np.isfinite(D), D, _UNERREICHT) + r)
    grenzen = _vielecke(gebiet, feld, spiegeln)
    # Das Material endet spätestens am Rand des Rasters: Um eine geschlossene Tasche liegt das
    # Raster nur 2 · (3 R + ae) über sie hinaus, vom Rohteil aus ganz im Material – ohne den Rand
    # schloss sich seine Höhenlinie nie, und der Kern bekam kein Material (am Testteil die
    # dreieckige Tasche: nur Ringe, bis 4,5 ae). Reicht das Gebiet bis an den Rand, hielte der
    # Kern das Material dahinter für Luft: Dann misst planen() nach.
    tiefe = feld.tiefe.copy()
    if neuer_adaptiv_kern() and np.isfinite(D).any():
        # Der Kern von 26.3 (und dem Wochen-Build) hält den Abstand zu einer Insel nur, wo sie im
        # Material liegt: An der offenen Nut (test_nut_offen) fuhr er an den Wandenden, die bis
        # an den Rand des Rohteils reichen, bis 0,8 mm zu nah, und _adaptiv_gebiet verwarf sie
        # (P-2026-10-10-43). Die Inseln – das Gesperrte im Maß der Schneide – zählen für ihn
        # deshalb als Material; nachgestellt am Kern hält er dann 6,05 statt 5,20 mm bei R 6.
        # Der Kern von 1.1 rechnet damit genauso wie ohne, er bekommt es nicht.
        # Nicht dort, wo neben der Insel nie Rohteil stand (vor der Operation) und kein Material
        # in Reichweite ist, das wegzunehmen wäre: Sonst fuhr der Kern sein Profil um eine Insel,
        # um die nichts steht – am C-Ring aus Rundmaterial Ø 60 rund um den Mantel durch die
        # Luft, gezackt am Raster (Manuel, 2026-10-18: „warum ist der werkeugweg der ausenrum
        # geht so zackig“; Grundsatz 5). Wo eine Fläche davor geräumt hat, zählt die Insel: Nur
        # in Reichweite des Materials (P-2026-10-18-89) hob der Kern am Testteil 29- statt 13-mal
        # ab, und die Last stieg bis 2,4 ae (test_testteil).
        insel = np.where(np.isfinite(D), -(D + r), -np.inf)
        ist_insel = insel > 0
        weg = (tiefe > 0) & ~ist_insel
        anfang = getattr(feld, "anfangs_hoehe", None)
        # Ohne Materialstand: außerhalb des Rechtecks des Rohteils.
        nie = ~feld._ganz[2] if anfang is None else anfang <= ablauf.lage + MATERIAL
        luft = nie & ~ist_insel
        reichweite = r + ae + feld.schritt
        zaehlt = feld.aufweiten(weg, reichweite) | ~feld.aufweiten(luft, reichweite)
        tiefe = np.maximum(tiefe, np.where(zaehlt, insel, -np.inf))
    rand = np.zeros(tiefe.shape, dtype=bool)
    rand[0, :] = rand[-1, :] = rand[:, 0] = rand[:, -1] = True
    if (tiefe[rand] > 0).any():
        tiefe[rand] = np.minimum(tiefe[rand], -feld.schritt)
        if (gebiet[rand] > 0).any():
            ablauf.st.eng = True
    material = _vielecke(tiefe, feld, spiegeln)
    if not grenzen or not material:
        raise _KeinAdaptiv()
    # Hat die Mitte kaum Platz neben der Bahn – weniger als 2 ae bis ans Gesperrte, eine Nut kaum
    # breiter als der Fräser –, kann der Kern den Eingriff nicht halten: Dann misst planen() nach.
    frei = np.isfinite(D) & (D >= 0) & ablauf.erlaubt & feld.rohteil_zellen
    eng = bool(frei.any() and float(D[frei].max()) < 2.0 * ae)
    genau = ADAPTIV_GENAU_VORSCHAU if schritt >= VORSCHAU_SCHRITT - GLEICH else ADAPTIV_GENAU

    def gebiete_fuer(helix, enger):
        einstellungen = {
            "durchmesser": 2.0 * r,
            "genau": genau,
            "schritt": ADAPTIV_SCHRITT * enger * ae / (2.0 * r),
            "helix": 2.0 * helix * r,
            "spiegeln": spiegeln,
        }
        eingabe = repr(
            (
                material,
                grenzen,
                einstellungen["schritt"],
                2.0 * r,
                2.0 * helix * r,
                genau,
                spiegeln,
            )
        )
        schluessel = hashlib.blake2b(eingabe.encode("utf-8"), digest_size=16).hexdigest()
        gebiete = _ADAPTIV.get(schluessel)
        if gebiete is not None:
            _ADAPTIV.move_to_end(schluessel)
        else:
            gebiete = _adaptiv_gebiete(material, grenzen, einstellungen)
            _ADAPTIV[schluessel] = gebiete
            while len(_ADAPTIV) > ADAPTIV_GEMERKT:
                _ADAPTIV.popitem(last=False)
        if _BENUTZT is not None:
            # Mit dem Ergebnis selbst, nicht nur dem Schlüssel: Braucht ein Lauf mehr als
            # ADAPTIV_GEMERKT, fiele ein frühes sonst aus dem Merker, bevor es abgeholt ist.
            _BENUTZT[schluessel] = gebiete
        return gebiete

    # Findet der Kern mit der Helix ADAPTIV_HELIX keinen Anfang („Start point not found“: eine
    # Tasche kaum größer als der Fräser), dann mit der kleineren – sonst blieben dort nur Ringe,
    # die die Last nicht halten (am Testteil die dreieckige Tasche, Ø 6: bis 4,5 ae). Eng ist es
    # dann auch: planen() misst nach und rechnet, hält er die Last nicht, enger (w.adaptiv_enger).
    gebiete = gebiete_fuer(ADAPTIV_HELIX, w.adaptiv_enger if eng else 1.0)
    if not any(stuecke for _start, _mitte, stuecke in gebiete):
        eng = True
        gebiete = gebiete_fuer(ADAPTIV_HELIX_ENG, w.adaptiv_enger)
    if eng:
        ablauf.st.eng = True
    gefahren = False
    for start, mitte, stuecke in gebiete:
        gefahren |= _adaptiv_gebiet(ablauf, feld, w, r, schritt, start, mitte, stuecke)
    if not gefahren:
        raise _KeinAdaptiv()


def _adaptiv_gebiet(ablauf, feld, w, r, schritt, start, mitte, stuecke):
    """Fährt ein Gebiet des Adaptiv-Kerns: hinein bei `start` – von außen durch die Luft, oder
    über die Helix um `mitte` –, dann seine Stücke [(schneidet, durchs Freie, Ecken (m, 2))]:
    schneiden im Vorschub, durchs Freie unten mit RUECKWEG · Vorschub, sonst abheben. Merkt sich
    das Freie. Gibt zurück, ob etwas gefahren wurde."""
    schnitte = [ecken for schneidet, _frei, ecken in stuecke if schneidet and len(ecken) >= 2]
    if not schnitte:
        return False
    for ecken in schnitte:  # die Mitte bleibt, wo sie darf
        x, y = _dicht(ecken, schritt)
        if not (feld.im_raster(x, y).all() and feld.bei(ablauf.erlaubt, x, y).all()):
            raise _KeinAdaptiv()
    st, lage = ablauf.st, ablauf.lage
    punkte = st.punkte
    erstes = schnitte[0]
    richtung = kb._einheit(float(erstes[1][0] - erstes[0][0]), float(erstes[1][1] - erstes[0][1]))
    hoch = ablauf.knapp if ablauf.unten else w.sicher
    if ablauf.unten and ablauf.ort is not None:
        punkte.append(bn.Punkt(True, ablauf.ort[0], ablauf.ort[1], hoch))
    laenge = 0.0
    radius = math.hypot(start[0] - mitte[0], start[1] - mitte[1])
    if radius > 0.01:
        laenge += _adaptiv_helix(ablauf, feld, w, start, mitte, radius, richtung, hoch, schritt)
        st.eintauchen.append((float(mitte[0]), float(mitte[1]), float(lage)))
        st.rampen += 1
        st.rampen_bei.append(("adaptiv", 0))
    else:
        ein = _adaptiv_einstieg(ablauf, feld, w, r, start, richtung, schritt)
        punkte.append(bn.Punkt(True, ein[0], ein[1], hoch))
        punkte.append(bn.Punkt(True, ein[0], ein[1], ablauf._hinab(ein, hoch)))
        punkte.append(bn.Punkt(False, ein[0], ein[1], lage, True))
        if math.hypot(ein[0] - start[0], ein[1] - start[1]) > _WINZIG:
            punkt = bn.Punkt(False, start[0], start[1], lage)
            laenge += bn.weg(punkte[-1], punkt)
            punkte.append(punkt)
            feld.merke(*_dicht([ein, start], schritt))
        st.einfahrten += 1
    unten = True
    ort = (float(start[0]), float(start[1]))
    for schneidet, frei, ecken in stuecke:
        if not schneidet:
            weg = np.vstack([[ort], ecken])
            if (
                unten
                and frei
                and not _umweg(ablauf, weg, r)
                and _weg_frei(ablauf, feld, weg, schritt)
            ):
                # G1 hält den geprüften Weg auch auf Steuerungen mit achsparallelem G0.
                # Ein vorgegebener Freivorschub gilt ausschließlich für diese vom Kern als
                # frei bezeichneten und am Materialstand nachgeprüften Verbindungen.
                vorschub = w.vorschub if w.vorschub > 0 else 1000.0
                anteil = w.freivorschub / vorschub if w.freivorschub > 0 else RUECKWEG
                for x, y in ecken:
                    punkte.append(bn.Punkt(False, float(x), float(y), lage, False, None, anteil))
                st.anschluesse += 1
            elif unten:
                punkte.append(bn.Punkt(True, ort[0], ort[1], ablauf.knapp))
                unten = False
            ort = (float(ecken[-1][0]), float(ecken[-1][1]))
            continue
        if len(ecken) < 2:
            continue
        anfang = (float(ecken[0][0]), float(ecken[0][1]))
        if not unten:
            # Nach dem Abheben hinab am Anfang des Stücks – dort ist nach dem Kern frei.
            if float(feld.ungeschnitten([anfang[0]], [anfang[1]])[0]) > ablauf.schwelle:
                raise _KeinAdaptiv()
            punkte.append(bn.Punkt(True, anfang[0], anfang[1], ablauf.knapp))
            punkte.append(bn.Punkt(True, anfang[0], anfang[1], ablauf._hinab(anfang, ablauf.knapp)))
            punkte.append(bn.Punkt(False, anfang[0], anfang[1], lage, True))
            unten = True
        elif math.hypot(anfang[0] - ort[0], anfang[1] - ort[1]) > _WINZIG:
            punkt = bn.Punkt(False, anfang[0], anfang[1], lage)
            laenge += bn.weg(punkte[-1], punkt)
            punkte.append(punkt)
        for x, y in ecken[1:]:
            punkt = bn.Punkt(False, float(x), float(y), lage)
            laenge += bn.weg(punkte[-1], punkt)
            punkte.append(punkt)
        feld.merke(*_dicht(ecken, schritt))
        ort = (float(ecken[-1][0]), float(ecken[-1][1]))
        st.ringe += 1
    ablauf.unten = unten
    ablauf.ort = ort if unten else None
    st.laenge += laenge
    st.laeufe += 1
    st.z_min = min(st.z_min, lage)
    return True


def _umweg(ablauf, weg, r):
    """Ist die Verbindung `weg` (m, 2) des Adaptiv-Kerns durchs Freie länger als Abheben, gerade
    hinüber und wieder hinab (dazu ein Fräserdurchmesser)? Der Kern bleibt unten, wenn der gerade
    Abstand unter keepToolDownDistRatio · D liegt – wie lang der Weg wird, den er dann sucht,
    prüft er nicht: Am C-Ring aus Rundmaterial fuhr er vom Schlitz zur Bohrung 200 mm außen um
    das Teil herum, gezackt am Raster (Manuel, 2026-10-18: „warum ist der werkeugweg der ausenrum
    geht so zackig“; Grundsatz 5: keine Luftfahrten). Dann hebt er ab."""
    if len(weg) < 2:
        return False
    lang = float(np.sum(np.hypot(*np.diff(np.asarray(weg, dtype=float), axis=0).T)))
    gerade = math.dist(weg[0], weg[-1])
    hub = max(float(ablauf.knapp) - float(ablauf.lage), 0.0)
    return lang > 2.0 * hub + gerade + 2.0 * r


def _weg_frei(ablauf, feld, ecken, schritt):
    """Liegt der Weg `ecken` (m, 2) ganz im Freien: die Mitte im Erlaubten, unter der Stirn
    kein Rohteil mehr (bis auf das Rauschen des Rasters)?"""
    x, y = _dicht(ecken, schritt)
    if not (feld.im_raster(x, y).all() and feld.bei(ablauf.erlaubt, x, y).all()):
        return False
    return bool(float(np.max(feld.ungeschnitten(x, y))) <= FREI_ZULAESSIG)


def _adaptiv_einstieg(ablauf, feld, w, r, start, richtung, schritt):
    """Wo der Fräser eintaucht, bevor er von außen ins Gebiet fährt. Der Kern beginnt mit dem
    halben Schritt im Material – dort einzutauchen hieße, einen Saum über die ganze Tiefe
    senkrecht zu nehmen. Rückwärts auf der Geraden seines ersten Stücks liegt die Stirn nach
    wenigen Millimetern ganz in der Luft: dort hinab, dann im Vorschub hinein. Geht das nicht
    (dahinter ist gesperrt), bleibt der Start, wenn unter der Stirn nicht mehr steht, als jeder
    Ring beim Einfahren treffen darf; sonst _KeinAdaptiv."""
    d = schritt
    for k in range(int(math.ceil((2.0 * r + w.zeilenabstand) / schritt)) + 1):
        p = (start[0] - richtung[0] * k * schritt, start[1] - richtung[1] * k * schritt)
        if not feld.im_raster([p[0]], [p[1]]).all():
            break
        if not feld.bei(ablauf.erlaubt, [p[0]], [p[1]]).all():
            break
        xs = [p[0], p[0] + d, p[0] - d, p[0], p[0]]
        ys = [p[1], p[1], p[1], p[1] + d, p[1] - d]
        if float(np.max(feld.ungeschnitten(xs, ys))) <= 0.0:
            return p
    if float(feld.ungeschnitten([start[0]], [start[1]])[0]) <= ablauf.schwelle:
        return (float(start[0]), float(start[1]))
    raise _KeinAdaptiv()


def _adaptiv_helix(ablauf, feld, w, start, mitte, radius, richtung, hoch, schritt):
    """Ins Volle über die Helix um `mitte` (der Kern rechnet mit ihr: Danach ist der Kreis mit
    Radius der Helix + R frei): mit dem Eintauchwinkel in ganzen Umläufen hinab, dann ein Umlauf
    in der Tiefe – Bögen mit z, im Drehsinn des ersten Stücks danach. Gibt die Länge zurück."""
    lage, punkte = ablauf.lage, ablauf.st.punkte
    winkel = math.atan2(start[1] - mitte[1], start[0] - mitte[0])
    kreuz = (start[0] - mitte[0]) * richtung[1] - (start[1] - mitte[1]) * richtung[0]
    uhr = kreuz < 0
    rundum = winkel + np.linspace(0.0, 2.0 * math.pi, max(8, int(2 * math.pi * radius / schritt)))
    kx, ky = mitte[0] + radius * np.cos(rundum), mitte[1] + radius * np.sin(rundum)
    if not (feld.im_raster(kx, ky).all() and feld.bei(ablauf.erlaubt, kx, ky).all()):
        raise _KeinAdaptiv()
    oben_hier = ablauf.vorige
    knapp = min(hoch, ablauf._material_oben(start) + w.sicherheit)
    punkte.append(bn.Punkt(True, start[0], start[1], hoch))
    punkte.append(bn.Punkt(True, start[0], start[1], knapp))
    punkte.append(bn.Punkt(False, start[0], start[1], oben_hier, True))
    steil = math.tan(math.radians(w.eintauchwinkel if w.eintauchwinkel > 0 else vb.EINTAUCHWINKEL))
    je_umlauf = 2.0 * math.pi * radius * steil
    umlaeufe = max(1, int(math.ceil((oben_hier - lage) / je_umlauf - 1e-9)))
    laenge = 0.0
    for viertel in range(1, 4 * (umlaeufe + 1) + 1):
        a = winkel + (-1.0 if uhr else 1.0) * 0.5 * math.pi * viertel
        z = max(lage, oben_hier + (lage - oben_hier) * viertel / (4.0 * umlaeufe))
        punkt = bn.Punkt(
            False,
            mitte[0] + radius * math.cos(a),
            mitte[1] + radius * math.sin(a),
            z,
            False,
            (mitte[0], mitte[1], uhr),
        )
        laenge += bn.weg(punkte[-1], punkt)
        punkte.append(punkt)
    feld.merke(kx, ky)
    return laenge


def last(st, w, stand=None, stellen=None, saetze=None):
    """(größte Last, längster Weg am Stück über bahn.LAST_DAUERND in mm) der Bahn `st` (eine
    Raeumbahn oder ihr _Stand: `punkte` und `tiefen`) mit den Werten `w` – die
    Last ist der Querschnitt, den der Fräser je mm Weg abträgt, durch ae · Lagentiefe
    (Spezifikation Strategien 12.1), über LAST_FENSTER mm gemittelt. Die Bahn wird dazu im
    Quader des Rohteils abgefahren (oder im Materialstand `stand`); Eintauchen und Rampen
    tragen ab, zählen aber nicht – ihr Eingriff folgt dem Eintauchwinkel. Die Zellen am Rand
    des Rohteils zählen halb: Sein Rand liegt auf ihren Mitten. `stellen` (eine Liste): dazu die
    Stellen (x, y), an denen die Last den Rahmen sprengt – kurz über LAST_KURZ · LAST_SPIEL, oder
    länger als zwei Radien am Stück über bahn.LAST_DAUERND. `saetze` (ein dict): dazu je Satz
    (Index des Punkts, zu dem er fährt) in einem Fenster, das den Rahmen sprengt, seine Last
    ohne den Vorschubanteil – für _gebremst. Lange Bahnen messen die Nebenrechner
    (_last_messen)."""
    von, nach, saetze_bahn, volumen = _last_messen([(st, w, stand)])[0]
    return _last_auswerten(von, nach, saetze_bahn, volumen, w, stellen, saetze)


def _last_messen(bahnen):
    """[(von, nach, Sätze, Volumen je Stück)] je Bahn (st, w, stand) – was last() misst, bevor es
    mittelt (_last_stuecke, _last_volumen); alle zugleich: Die Stücke messen die Nebenrechner, je
    Auftrag ein Abschnitt einer Bahn (_last_volumen_verteilt); ohne sie, oder bei kurzen Bahnen,
    misst es hier, eine nach der anderen. Das Volumen hängt nur vom Weg ab, nicht vom Vorschub:
    _gebremst mittelt so nach jedem gesenkten Satz neu, ohne noch einmal abzufahren."""
    teile = []
    for st, w, stand in bahnen:
        von, nach, saetze = _last_stuecke(st, w)
        teile.append((_last_quader(w, stand), von, nach, saetze, w.form))
    verteilt = _last_volumen_verteilt(teile)
    messungen = []
    for nummer, (q, von, nach, saetze, form) in enumerate(teile):
        if verteilt is None:
            volumen = _last_volumen(q, von, nach, _gemessen(saetze, len(von)), form)
        else:
            volumen = verteilt[nummer]
        messungen.append((von, nach, saetze, volumen))
    return messungen


def _last_quader(w, stand):
    """Der Quader, in dem last() die Bahn abfährt: der Materialstand (eine Kopie) oder das
    Rohteil als Kasten."""
    from . import materialstand as mst  # erst hier: es bringt den Job mit
    from . import restmaterial as rm

    if stand is not None:
        return mst._kopie(stand).quader
    x_von, x_bis, y_von, y_bis = w.rohteil
    return rm.Quader(x_von, x_bis, y_von, y_bis, w.oben - 1.0, w.oben, mst.SCHRITT)


def _last_stuecke(st, w):
    """Die Stücke der Bahn `st` für last(): (von, nach, Sätze) – `von`, `nach` je Stück (x, y, z),
    höchstens LAST_SEHNE lang; je Satz (Index des Punkts, zu dem er fährt; sein erstes Stück, das
    Ende; die Tiefe seiner Lage, None, wo er nicht zählt; ae; Vorschubanteil)."""
    from . import materialstand as mst  # erst hier: es bringt den Job mit

    anfaenge, enden, teile, saetze = [], [], [], []  # je Sehne: Anfang, Ende, Zahl ihrer Stücke
    stuecke = 0
    breit = getattr(st, "breit", {})
    for satz, (p, q) in enumerate(zip(st.punkte, st.punkte[1:], strict=False), 1):
        anfang = stuecke
        for a, b in mst.sehnen(p, q):
            n = max(1, int(math.ceil(math.dist(a[:2], b[:2]) / LAST_SEHNE)))
            anfaenge.append(a)
            enden.append(b)
            teile.append(n)
            stuecke += n
        eben = not q.eilgang and not q.eintauchen and abs(q.z - p.z) <= GLEICH
        tiefe = st.tiefen.get(round(q.z, 4)) if eben else None
        if not tiefe or tiefe <= GLEICH:
            tiefe = None
        ae = breit.get(round(q.z, 4), w.zeilenabstand)
        saetze.append((satz, anfang, stuecke, tiefe, ae, float(q.anteil)))
        uhren.atmen()  # an der Platte 200 × 200 0,14 s – das Fenster zeichnet neu
    von, nach = _sehnen_geteilt(anfaenge, enden, teile)
    return von, nach, saetze


def _sehnen_geteilt(anfaenge, enden, teile):
    """Jede Sehne (a, b) in ihre n gleichen Stücke geteilt: (von, nach) als Listen von (x, y, z).
    Für alle Sehnen auf einmal in numpy – bis 0.447.0 eine Python-Schleife je Stück (am Testteil
    1,7 von 30 s im Profil). Dieselben Zahlen Bit für Bit: je Zahl dieselben Rechenschritte in
    derselben Reihenfolge, a + (b − a) · k / n (mal, geteilt, plus – nichts zusammengefasst)."""
    if not teile:
        return [], []
    a = np.array(anfaenge, dtype=float).reshape(-1, 3)
    b = np.array(enden, dtype=float).reshape(-1, 3)
    n = np.asarray(teile, dtype=np.int64)
    sehne = np.repeat(np.arange(len(n)), n)
    k = (np.arange(len(sehne)) - np.repeat(np.cumsum(n) - n, n))[:, None]
    anfang, strecke, geteilt = a[sehne], (b - a)[sehne], n[sehne][:, None]
    von = anfang + strecke * k / geteilt
    nach = anfang + strecke * (k + 1) / geteilt
    return list(map(tuple, von.tolist())), list(map(tuple, nach.tolist()))


def _gemessen(saetze, anzahl):
    """Je Stück: zählt es für die Last (liegt sein Satz in einer Lage)?"""
    gemessen = np.zeros(anzahl, dtype=bool)
    for _satz, anfang, ende, tiefe, _ae, _anteil in saetze:
        if tiefe is not None:
            gemessen[anfang:ende] = True
    return gemessen


def _last_volumen_im_kern(q, von, nach, gemessen, form):
    """_last_volumen im Rechenkern (kern.abtragen_gemessen, Rechnung 8): alle Stücke der Reihe
    nach in einem Aufruf statt eines numpy-Aufrufs je gemessenem Stück – am Testteil kostete das
    in Summe 37 Rechensekunden (last_abschnitt). None ohne den Kern."""
    from . import kern
    from . import restmaterial as rm

    if not len(von) or not kern.bereit():
        return None
    von_f = np.asarray(von, dtype=float).reshape(-1, 3)
    nach_f = np.asarray(nach, dtype=float).reshape(-1, 3)
    ergebnis = kern.abtragen_gemessen(
        q.x, q.y, q._schritt, q.h, von_f, nach_f, gemessen, form, rm.TEILSCHRITT
    )
    if ergebnis is None:
        return None
    hoehen, summen = ergebnis
    q.h[...] = hoehen
    sx, sy = float(q.x[1] - q.x[0]), float(q.y[1] - q.y[0])
    volumen = summen * (sx * sy)
    # Neben dem Raster (das Fenster um das Stück ist leer) zählt ein Stück nicht – wie dort.
    rand = float(form.radius) + 2.0 * max(sx, sy)
    nx, ny = q.h.shape
    i0 = np.maximum(np.floor((np.minimum(von_f[:, 0], nach_f[:, 0]) - rand - q.x[0]) / sx), 0)
    i1 = np.minimum(np.ceil((np.maximum(von_f[:, 0], nach_f[:, 0]) + rand - q.x[0]) / sx) + 1, nx)
    j0 = np.maximum(np.floor((np.minimum(von_f[:, 1], nach_f[:, 1]) - rand - q.y[0]) / sy), 0)
    j1 = np.minimum(np.ceil((np.maximum(von_f[:, 1], nach_f[:, 1]) + rand - q.y[0]) / sy) + 1, ny)
    volumen[(i1 <= i0) | (j1 <= j0)] = np.nan
    return volumen


def _last_volumen(q, von, nach, gemessen, form):
    """Das Volumen (mm³), das jedes Stück (von, nach) abträgt – NaN, wo es nicht zählt (nicht
    `gemessen`, oder neben dem Raster). Der Quader `q` fährt dabei alle ab: die gemessenen einzeln,
    die anderen dazwischen am Stück. Auch im Nebenrechner (last_abschnitt)."""
    im_kern = _last_volumen_im_kern(q, von, nach, gemessen, form)
    if im_kern is not None:
        return im_kern
    gewicht = np.ones(q.h.shape)
    gewicht[0, :] *= 0.5
    gewicht[-1, :] *= 0.5
    gewicht[:, 0] *= 0.5
    gewicht[:, -1] *= 0.5
    sx, sy = float(q.x[1] - q.x[0]), float(q.y[1] - q.y[0])
    zelle = sx * sy
    rand = float(form.radius) + 2.0 * max(sx, sy)
    nx, ny = q.h.shape
    volumen = np.full(len(von), np.nan)
    frei_von, frei_nach = [], []
    for i, (a, b) in enumerate(zip(von, nach, strict=True)):
        if not gemessen[i]:
            frei_von.append(a)
            frei_nach.append(b)
            continue
        if frei_von:
            q.fahre_stuecke(frei_von, frei_nach, form)
            frei_von, frei_nach = [], []
        i0 = max(int(math.floor((min(a[0], b[0]) - rand - q.x[0]) / sx)), 0)
        i1 = min(int(math.ceil((max(a[0], b[0]) + rand - q.x[0]) / sx)) + 1, nx)
        j0 = max(int(math.floor((min(a[1], b[1]) - rand - q.y[0]) / sy)), 0)
        j1 = min(int(math.ceil((max(a[1], b[1]) + rand - q.y[0]) / sy)) + 1, ny)
        if i1 <= i0 or j1 <= j0:
            continue
        vorher = q.h[i0:i1, j0:j1].copy()
        q.fahre_stuecke([a], [b], form)
        gesenkt = np.where(np.isfinite(vorher), vorher - q.h[i0:i1, j0:j1], 0.0)
        volumen[i] = float((gesenkt * gewicht[i0:i1, j0:j1]).sum()) * zelle
    if frei_von:
        q.fahre_stuecke(frei_von, frei_nach, form)
    return volumen


def _last_auswerten(von, nach, saetze, volumen, w, stellen=None, saetze_last=None):
    """last() aus dem Volumen je Stück (_last_volumen): über LAST_FENSTER mm gemittelt, je Satz
    mit seinem ae, seiner Lagentiefe und seinem Vorschubanteil. Ab KERN_AB_LASTSTUECKE Stücken im
    Rechenkern (Rechnung 25) – Bit für Bit dasselbe; sonst, oder ohne ihn, hier."""
    if len(von) >= KERN_AB_LASTSTUECKE:
        im_kern = _last_auswerten_im_kern(von, nach, saetze, volumen, w, stellen, saetze_last)
        if im_kern is not None:
            return im_kern
    return _last_auswerten_hier(von, nach, saetze, volumen, w, stellen, saetze_last)


def _last_auswerten_im_kern(von, nach, saetze, volumen, w, stellen, saetze_last):
    """_last_auswerten im Rechenkern (kern.lastfenster, Rechnung 25): die Schleife über alle
    Stücke mit dem Fenster dort – am Testteil kostete sie hier 2,5 von 30 Rechensekunden des
    Räumens (gemessen 2026-12-11). Die Länge je Stück misst weiter math.dist hier, und der Kern
    summiert wie Pythons sum(): Ob ein Stück das Fenster verlässt, entscheidet bei gleich langen
    Stücken das letzte Bit. None ohne den Kern – oder wenn die Sätze nicht der Reihe nach durch
    die Stücke gehen (dann rechnet _last_auswerten_hier)."""
    from . import kern

    if not kern.bereit():
        return None
    uhren.atmen()
    laengen = [math.dist(a[:2], b[:2]) for a, b in zip(von, nach, strict=True)]
    zeilen = [
        (anfang, ende, math.nan if tiefe is None else tiefe, ae, anteil)
        for _satz, anfang, ende, tiefe, ae, anteil in saetze
    ]
    ergebnis = kern.lastfenster(
        laengen,
        volumen,
        zeilen,
        LAST_FENSTER,
        LAST_FENSTER * 0.999,
        _WINZIG,
        bn.LAST_DAUERND,
        bn.LAST_KURZ * LAST_SPIEL,
        2.0 * float(w.form.radius),
    )
    if ergebnis is None:
        return None
    groesste, lang, marken, je_satz = ergebnis
    if stellen is not None:
        stellen.extend((float(nach[i][0]), float(nach[i][1])) for i in np.flatnonzero(marken))
    if saetze_last is not None:
        for k in np.flatnonzero(~np.isnan(je_satz)):
            satz = saetze[k][0]
            saetze_last[satz] = max(saetze_last.get(satz, 0.0), float(je_satz[k]))
    return groesste, lang


def _last_auswerten_hier(von, nach, saetze, volumen, w, stellen=None, saetze_last=None):
    """_last_auswerten in Python – der Weg ohne Rechenkern, und der Maßstab für ihn
    (tests/test_kern.py)."""
    groesste = lang = ueber = 0.0
    fenster = []  # [(Weg, Volumen, Satz, Last ohne Anteil)] der letzten Stücke, ≥ LAST_FENSTER
    for satz, anfang, ende, tiefe, ae, anteil in saetze:
        uhren.atmen()  # an der Platte 200 × 200 0,07 s – das Fenster zeichnet neu
        if tiefe is None:
            fenster, ueber = [], 0.0
            continue
        for i in range(anfang, ende):
            abgetragen = float(volumen[i])
            if math.isnan(abgetragen):
                continue
            a, b = von[i], nach[i]
            # Mit dem Vorschubanteil: Wo die Bahn langsamer fährt (enge Bögen, Austritt), ist die
            # Last je Zeit kleiner – sie zählt wie das Volumen je mm bei vollem Vorschub.
            stueck = math.dist(a[:2], b[:2])
            roh = abgetragen / stueck / (ae * tiefe) if stueck > _WINZIG else 0.0
            fenster.append((stueck, abgetragen * min(anteil, 1.0), satz, roh))
            weg = sum(f[0] for f in fenster)
            while len(fenster) > 1 and weg - fenster[0][0] >= LAST_FENSTER:
                weg -= fenster.pop(0)[0]
            if weg < LAST_FENSTER * 0.999:
                continue
            jetzt = sum(f[1] for f in fenster) / weg / (ae * tiefe)
            groesste = max(groesste, jetzt)
            ueber = ueber + fenster[-1][0] if jetzt > bn.LAST_DAUERND else 0.0
            lang = max(lang, ueber)
            if jetzt > bn.LAST_KURZ * LAST_SPIEL or ueber > 2.0 * float(w.form.radius):
                if stellen is not None:
                    stellen.append((float(b[0]), float(b[1])))
                if saetze_last is not None:
                    for _weg, _vol, s, roh_s in fenster:
                        saetze_last[s] = max(saetze_last.get(s, 0.0), roh_s)
    return groesste, lang


def _last_pool():
    """Der Pool der Nebenrechner für die Last – None, wenn es ihn nicht gibt (dann misst last()
    hier) oder LAST_VERTEILT aus ist."""
    if not LAST_VERTEILT:
        return None
    try:
        from . import nebenrechner as nr
    except ImportError:
        return None
    try:
        pool = nr.pool()
        if pool.verfuegbar() and pool.anzahl >= 2:
            return pool
    except nr.Fehler:
        pass
    return None


def _last_grenzen(gemessen, je):
    """[(von, bis)]: die Stücke in Abschnitte mit je etwa `je` gemessenen."""
    summe = np.cumsum(gemessen)
    gesamt = int(summe[-1]) if len(summe) else 0
    teile = max(1, int(round(gesamt / je)))
    grenzen = [0]
    for k in range(1, teile):
        i = int(np.searchsorted(summe, gesamt * k / teile))
        if grenzen[-1] < i < len(gemessen):
            grenzen.append(i)
    grenzen.append(len(gemessen))
    return list(zip(grenzen, grenzen[1:], strict=False))


def _last_fenster(q, von, nach, rand):
    """(i0, i1, j0, j1): die Zellen, die die Stücke (von, nach; je (n, 3)) bis `rand` neben sich
    lesen – je Stück wie _last_volumen, für alle zusammen (das kleinste i0 …, dieselbe Rechnung)."""
    sx, sy = float(q.x[1] - q.x[0]), float(q.y[1] - q.y[0])
    nx, ny = q.h.shape
    x_von = float(np.minimum(von[:, 0], nach[:, 0]).min())
    x_bis = float(np.maximum(von[:, 0], nach[:, 0]).max())
    y_von = float(np.minimum(von[:, 1], nach[:, 1]).min())
    y_bis = float(np.maximum(von[:, 1], nach[:, 1]).max())
    i0 = max(int(math.floor((x_von - rand - q.x[0]) / sx)), 0)
    i1 = min(int(math.ceil((x_bis + rand - q.x[0]) / sx)) + 1, nx)
    j0 = max(int(math.floor((y_von - rand - q.y[0]) / sy)), 0)
    j1 = min(int(math.ceil((y_bis + rand - q.y[0]) / sy)) + 1, ny)
    return i0, max(i1, i0), j0, max(j1, j0)


def _last_volumen_verteilt(teile):
    """Das Volumen je Stück (_last_volumen) für jedes der `teile` [(Quader, von, nach, Sätze,
    Form)] auf den Nebenrechnern, in Abschnitten der Bahnen – None ohne sie, bei kurzen Bahnen
    (LAST_VERTEILT_AB) oder wenn einer scheitert: Dann misst last() hier. Zwei Durchgänge (wie
    freiwege._abfahren_verteilt): Erst trägt jeder Abschnitt für sich vom Quader ab (last_abtrag),
    dann misst jeder seine Stücke im Stand vor ihm (last_abschnitt) – dem Minimum aus dem Quader und
    dem Abtrag aller Abschnitte davor. Wartet; das Fenster zeichnet dabei neu."""
    from . import restmaterial as rm

    gemessen = [_gemessen(saetze, len(von)) for _q, von, _nach, saetze, _f in teile]
    gesamt = sum(int(g.sum()) for g in gemessen)
    if gesamt < LAST_VERTEILT_AB or any(type(t[0]) is not rm.Quader for t in teile):
        return None
    pool = _last_pool()
    if pool is None:
        return None
    from . import nebenrechner as nr

    je = max(LAST_JE_AUFTRAG, math.ceil(gesamt / (pool.anzahl * LAST_AUFTRAEGE_JE_ARBEITER)))
    bahnen = []  # je Teil: (Quader, von, nach, gemessen, Form, Abschnitte, Rand)
    erste, zweite = [], []
    try:
        for (q, von, nach, _saetze, form), g in zip(teile, gemessen, strict=True):
            v = np.asarray(von, dtype=float).reshape(-1, 3)
            n = np.asarray(nach, dtype=float).reshape(-1, 3)
            raster = (q.x, q.y, q.gitter())
            rand = float(form.radius) + 2.0 * max(float(q.x[1] - q.x[0]), float(q.y[1] - q.y[0]))
            abschnitte = _last_grenzen(g, je)
            bahnen.append((q, v, n, g, form, abschnitte, rand))
            for a, b in abschnitte[:-1]:  # der letzte trägt für keinen danach ab
                f = _last_fenster(q, v[a:b], n[a:b], rand)
                i0, i1, j0, j1 = f
                erste.append(
                    pool.auftrag(
                        "raeumen_bahn", "last_abtrag",
                        *raster, f, q.h[i0:i1, j0:j1].copy(), v[a:b], n[a:b], form,
                    )  # fmt: skip
                )
        abtraege = iter(pool.warten(erste, zwischendurch=nr.ereignisse_ohne_eingaben))
        for nummer, (q, v, n, g, form, abschnitte, rand) in enumerate(bahnen):
            raster = (q.x, q.y, q.gitter())
            jetzt = q.h.copy()  # der Stand vor dem Abschnitt
            for k, (a, b) in enumerate(abschnitte):
                m = g[a:b]
                if m.any():
                    f = _last_fenster(q, v[a:b][m], n[a:b][m], rand)
                    i0, i1, j0, j1 = f
                    auftrag = pool.auftrag(
                        "raeumen_bahn", "last_abschnitt",
                        *raster, f, jetzt[i0:i1, j0:j1].copy(), v[a:b], n[a:b], m, form,
                    )  # fmt: skip
                    zweite.append((nummer, a, b, auftrag))
                if k < len(abschnitte) - 1:
                    i0, i1, j0, j1 = _last_fenster(q, v[a:b], n[a:b], rand)
                    np.minimum(jetzt[i0:i1, j0:j1], next(abtraege), out=jetzt[i0:i1, j0:j1])
        ergebnisse = pool.warten([x[3] for x in zweite], zwischendurch=nr.ereignisse_ohne_eingaben)
    except nr.Fehler as fehler:
        import FreeCAD

        for auftrag in erste + [x[3] for x in zweite]:
            auftrag.abbrechen()
        # Eine Zeile im Bericht, der Traceback nur ins Protokoll: Er stand sonst bei jedem planen
        # über fünf Zeilen im Bericht (Zweifler, 2026-11-15).
        FreeCAD.Console.PrintWarning(
            f"CAM-Addon: Last auf den Nebenrechnern gescheitert, rechne hier: "
            f"{_fehler_kurz(fehler)}\n"
        )
        FreeCAD.Console.PrintLog(f"CAM-Addon: Last auf den Nebenrechnern: {fehler}\n")
        return None
    volumen = [np.full(len(t[1]), np.nan) for t in teile]
    for (nummer, a, b, _auftrag), ergebnis in zip(zweite, ergebnisse, strict=True):
        volumen[nummer][a:b] = ergebnis
    return volumen


def _fehler_kurz(fehler):
    """Die letzte Zeile eines Fehlers aus dem Nebenrechner – bei einem Traceback Art und Satz
    („AttributeError: …“) – für eine Warnung in einer Zeile."""
    zeilen = [z.strip() for z in str(fehler).splitlines() if z.strip()]
    return zeilen[-1] if zeilen else type(fehler).__name__


def _last_quader_aus(x, y, gitter, fenster, hoehen):
    """Im Nebenrechner: der Quader mit dem Raster (x, y) des Hauptprozesses (dieselben Zellen,
    dieselbe Rundung) – die Höhen nur im `fenster` (i0, i1, j0, j1), daneben kein Material: Dort
    liest und ändert der Abschnitt nichts, was zählt."""
    from . import restmaterial as rm

    q = rm.Quader(*gitter)
    q.x = np.asarray(x, dtype=float)
    q.y = np.asarray(y, dtype=float)
    q.h = np.full((len(q.x), len(q.y)), -np.inf)
    i0, i1, j0, j1 = fenster
    q.h[i0:i1, j0:j1] = hoehen
    return q


def last_abtrag(x, y, gitter, fenster, hoehen, von, nach, form):
    """Auf einem Nebenrechner: der erste Durchgang von _last_volumen_verteilt – die Höhen im
    `fenster`, nachdem der Abschnitt (von, nach) sie abgefahren hat, auf einmal."""
    from . import restmaterial as rm

    q = _last_quader_aus(x, y, gitter, fenster, hoehen)
    for _ in q.fahre_stuecke_schritte(von, nach, form, rm.TEILSCHRITTE_JE_BLOCK, verteilt=False):
        pass
    i0, i1, j0, j1 = fenster
    return q.h[i0:i1, j0:j1]


def last_abschnitt(x, y, gitter, fenster, hoehen, von, nach, gemessen, form):
    """Auf einem Nebenrechner: der zweite Durchgang von _last_volumen_verteilt – _last_volumen
    für den Abschnitt (von, nach), vom Stand vor ihm aus (`hoehen` im `fenster`)."""
    q = _last_quader_aus(x, y, gitter, fenster, hoehen)
    return _last_volumen(q, von.tolist(), nach.tolist(), gemessen, form)


def _gebremst(st, w, stand=None, messung=None):
    """Die Punkte der Bahn `st` mit gesenktem Vorschub, wo sie die Last sprengt – je Satz bis
    auf bahn.LAST_DAUERND, höchstens auf LAST_LANGSAMER –, und wie viele Sätze es sind; None,
    wenn sie auch so nicht hält. Der letzte Weg, wenn nichts anderes die Last hält: eine Ecke,
    in die der Fräser nur längs der Wand kommt (am Testteil die Spitze der dreieckigen Tasche:
    2,3 ae, wie eng der Adaptiv-Kern auch rechnet) – Manuel, 2026-10-04: „perfektionismus ist …
    dass keine Werkzeugbrüche entstehen“. `messung`: was last() an `st` schon gemessen hat
    (_last_messen). Abgefahren wird höchstens einmal: Der gesenkte Vorschub ändert nur das Mittel,
    nicht, was die Stücke abtragen – bis 0.384.0 fuhr jede Runde die Bahn neu ab, am Testteil
    zweimal 1,55 s im Fenster."""
    punkte = list(st.punkte)
    gebremst = set()
    r = float(w.form.radius)
    if messung is None:
        messung = _last_messen([(st, w, stand)])[0]
    von, nach, saetze_bahn, volumen = messung
    for _runde in range(4):
        saetze = {}
        mit_anteil = [
            (satz, anfang, ende, tiefe, ae, float(punkte[satz].anteil))
            for satz, anfang, ende, tiefe, ae, _anteil in saetze_bahn
        ]
        groesste, lang = _last_auswerten(von, nach, mit_anteil, volumen, w, None, saetze)
        if groesste <= bn.LAST_KURZ * LAST_SPIEL and lang <= 2.0 * r:
            return punkte, len(gebremst)
        weiter = False
        for satz, roh in saetze.items():
            p = punkte[satz]
            if roh <= bn.LAST_DAUERND:
                continue
            anteil = max(LAST_LANGSAMER, min(float(p.anteil), bn.LAST_DAUERND / roh))
            if anteil < float(p.anteil) - 1e-3:
                punkte[satz] = dataclasses.replace(p, anteil=anteil)
                gebremst.add(satz)
                weiter = True
        if not weiter:
            return None
    return None


# --- Manuels Räumen: Stiche und Ringe, Nut und Schleifen (2026-10-03) ---------------------------


def _laeufe_zyklisch(maske, geschlossen, luecke):
    """Die Läufe (Index-Bereiche) der wahren Stellen – Lücken bis `luecke` Stellen dazwischen
    überbrückt, bei geschlossenen Ringen über den Anfang hinweg. Gibt [(Stellen, ganz)]: `ganz`
    ist der ganze geschlossene Ring (die Stellen enden am Anfang)."""
    n = len(maske)
    if not maske.any():
        return []
    if geschlossen and maske.all():
        return [(np.arange(0, n + 1) % n, True)]
    start = 0
    if geschlossen:
        start = int(np.flatnonzero(~maske)[0])
    folge = (np.arange(n) + start) % n if geschlossen else np.arange(n)
    m = maske[folge]
    laeufe = []
    i = 0
    while i < n:
        if not m[i]:
            i += 1
            continue
        j = i
        while j < n:
            if m[j]:
                j += 1
                continue
            k = j
            while k < n and not m[k]:
                k += 1
            if k < n and k - j <= luecke:
                j = k  # die Lücke im Vorschub durchfahren
                continue
            break
        laeufe.append((folge[i:j], False))
        i = j
    if geschlossen and len(laeufe) == 1 and len(laeufe[0][0]) >= n - luecke:
        return [(np.arange(0, n + 1) % n, True)]
    return laeufe


def _ringe_stiche(ablauf, feld, w, r, D, material_links, schritt, toleranz, genaue):
    """Manuels Räumen (2026-10-03, Spezifikation Strategien 14) auf einer Lage: Stiche – die
    Versätze des Gesperrten (Inseln, Wände) von außen nach innen, jeder nur dort, wo in seinem
    Streifen [L − R, L − R + ae] noch Material steht, aus der Luft hinein und in die Luft hinaus;
    ein Stich ist dran, wenn außerhalb von ihm nichts mehr steht, von den fertigen der nächste
    am Weg; zurück unten außen um das Rohteil herum im Eilgang (_rueckweg_aussen). Ist der
    Versatz rundum im Material, ein ganzer Ring: Band für Band bis ans Gesperrte, gleitend von
    einem auf den nächsten. Ohne Gesperrtes die Ringe vom Rohteilrand her (_ringe_vom_rohteil).
    An jeder scharfen Ecke zur Materialseite Eckenbögen (_Lage._bahn_mit_ecken), an engen Bögen
    von dem Material weg weniger Vorschub. Zuletzt der Ring am Gesperrten, wo noch etwas steht.

    Manuels zweites Muster für eine Wand am Rand (erst eine Nut daran entlang in Bögen, dann
    Schleifen von beiden Rändern nach innen) war gebaut und gemessen (P-2026-10-03-31: Insel
    oben 4,07 statt 3,35 min, die Schleifen aus dem Raster zackig) – verworfen (Manuel: nicht
    verwenden, wenn es länger dauert und nicht schonender ist). Die Stiche an derselben Wand:
    3,4 min, Eingriff höchstens 1,1 ae."""
    ablauf.eckenboegen = True
    # Die Anfahrt kurz: ein Stich kommt aus der Luft neben dem Rohteil, da reicht ein kleiner
    # Bogen (die Kontur braucht den Viertelkreis mit R, sie taucht neben der Wand ein).
    ablauf.r_ein = max(w.zeilenabstand, STICHE_ANFAHRT * r)
    ablauf.gerade = max(w.zeilenabstand, STICHE_ANFAHRT * r)
    gitter = np.meshgrid(feld.xs, feld.ys, indexing="ij")
    im_raster = feld.im_raster(*gitter)
    gesperrt = np.isfinite(D) & (D < 0) & im_raster
    # Was die Stiche wegnehmen können: Rohteil, das die Stirn von einer erlaubten Stelle aus
    # trifft – ohne das Aufmaß an der Wand und eine Zelle (sonst zählt die Wand selbst im Raster
    # als Streifen, und ein Stich führe an einer bündigen Wand in der Luft entlang).
    abtragbar = feld.aufweiten(ablauf.erlaubt, max(r - feld.zugabe - schritt, 0.0))
    material = feld.rohteil_zellen & ~feld.frei & abtragbar & im_raster
    if not material.any():
        return
    if gesperrt.any():
        _stiche_um_inseln(
            ablauf, feld, w, r, D, gesperrt, material, material_links, schritt, toleranz, genaue
        )
    else:
        _ringe_vom_rohteil(ablauf, feld, w, r, D, material_links, schritt, toleranz)
    ablauf.eckenboegen = False
    _ringe_um_inseln(ablauf, feld, w, D, material_links, schritt, toleranz, True, genaue)


def _letzter_ort(ablauf):
    """Wo die Spitze zuletzt stand – auf der Lage oder, am Anfang einer Lage, über der Fläche
    davor (der letzte Punkt der Bahn); None am Anfang der Bahn."""
    if ablauf.ort is not None:
        return ablauf.ort
    if ablauf.st.punkte:
        p = ablauf.st.punkte[-1]
        return (float(p.x), float(p.y))
    return None


def _stiche_um_inseln(
    ablauf, feld, w, r, D_i, gesperrt, material, material_links, schritt, toleranz, genaue
):
    """Die Stiche: die Versätze der Inseln (Höhenlinien von D_i bei j · ae) von außen nach innen,
    jeder dort, wo in seinem Streifen noch Material steht – nach Bereitschaft und Nähe."""
    ae = w.zeilenabstand
    hoechste = (
        float(D_i[material & np.isfinite(D_i)].max())
        if (material & np.isfinite(D_i)).any()
        else -1.0
    )
    if hoechste < -r:
        return
    J = max(0, int(math.ceil((hoechste + r - ae) / ae - 1e-9)))
    stiche = []  # [(j, ring, stellen, hinten, ganz, stirn, streifen)]
    luecke = int(round(STICHE_LUECKE * r / schritt))

    def ringe_bei(niveau, mit_sperre):
        ringe = []
        for punkte, geschlossen in _hoehenlinien(
            D_i, feld.xs, feld.ys, niveau, gesperrt if mit_sperre else None
        ):
            if len(punkte) < 2:
                continue
            laenge = float(np.sum(np.hypot(*np.diff(punkte, axis=0).T)))
            if geschlossen and laenge < 2 * math.pi * ae:
                continue
            ring = _ring_aus_linie(
                punkte, geschlossen, material_links, feld, niveau, D_i, schritt, toleranz
            )
            if ring is not None:
                ringe.append(ring)
        return ringe

    def stiche_aus(j, niveau, ring, breite):
        """Die Stiche eines Rings beim Niveau: wo in seinem Streifen [niveau − R, niveau − R +
        breite] unter der Stirn noch Material steht."""
        kern = material & (D_i >= niveau - r - schritt) & (D_i <= niveau - r + breite + schritt)
        eigen_feld = feld.aufweiten(kern, r)
        x, y = ring.proben.x, ring.proben.y
        drin = feld.im_raster(x, y)
        if not ring.genau:
            drin &= feld.bei(ablauf.erlaubt, x, y)
        zellen = feld.zellen(x, y)
        eigen = drin & eigen_feld[zellen]
        for stellen, ganz in _laeufe_zyklisch(eigen, ring.geschlossen, luecke):
            if len(stellen) < 2:
                continue
            naechste = (stellen[-1] + 1) % len(x)
            hinten = (not ganz) and bool(not feld.beruehrt[feld.zellen(x[naechste], y[naechste])])
            stirn = np.zeros(feld.roh.shape, dtype=bool)
            stirn[feld.zellen(x[stellen], y[stellen])] = True
            stirn = feld.aufweiten(stirn, r)
            streifen = (
                stirn
                & material
                & (D_i >= niveau - r - schritt)
                & (D_i <= niveau - r + breite + schritt)
            )
            stiche.append([j, ring, stellen, hinten, ganz, stirn, streifen])

    for j in range(J, -1, -1):
        # Das Gesperrte ist im Raster eine Zelle breiter (_flaeche); der genaue Ring an der Wand
        # liegt richtig – damit der Schritt auf ihn ae bleibt, rücken die Ringe davor um die
        # Zelle nach innen.
        niveau = j * ae - (schritt if j > 0 else 0.0)
        # Am Niveau 0 ohne Sperre: Die Linie läuft am Rand des Gesperrten entlang.
        for ring in ringe_bei(niveau, j > 0):
            if j == 0 and ring.geschlossen:
                genauer = _genau(ring, genaue, schritt)
                if genauer is not ring and not genauer.tasche:
                    ring = genauer
            stiche_aus(j, niveau, ring, ae)
    if not stiche:
        return
    # Wer blockiert wen: Ein Stich wartet auf jeden weiter außen (bis 2 R + ae weiter), dessen
    # Streifen unter seiner Stirn liegt.
    blockiert = {k: set() for k in range(len(stiche))}
    for k, (j, _ring, _st, _h, _g, stirn, _streifen) in enumerate(stiche):
        for m, (j2, _r2, _s2, _h2, _g2, _stirn2, streifen2) in enumerate(stiche):
            if j2 <= j or (j2 - j) * ae > 2.0 * r + ae:
                continue
            if (stirn & streifen2).any():
                blockiert[k].add(m)
    offen = set(range(len(stiche)))
    gezaehlt = set()
    while offen:
        bereit = [k for k in offen if not (blockiert[k] & offen)]
        if not bereit:
            bereit = [min(offen, key=lambda k: len(blockiert[k] & offen))]
        k = min(bereit, key=lambda k: _kosten(stiche[k], _letzter_ort(ablauf)))
        offen.remove(k)
        j, ring, stellen, hinten, ganz, _stirn, _streifen = stiche[k]
        x, y = ring.proben.x, ring.proben.y
        if ganz:
            n = len(x)
            start = (
                int(np.argmin(np.hypot(x - ablauf.ort[0], y - ablauf.ort[1])))
                if ablauf.ort is not None
                else 0
            )
            # Vom Ring davor gleitend auf diesen (über 2 R) statt quer in den Streifen.
            start = ablauf._schwenke_ein(ring, start)
            stellen = np.arange(start, start + n + 1) % n
        ablauf.kennung = f"stiche {j}"
        ablauf._lauf(ring, stellen, hinten, ganz)
        if id(ring) not in gezaehlt:
            gezaehlt.add(id(ring))
            ablauf.st.ringe += 1


def _enge(ring, r, ae, material_links, schritt):
    """Je Probe des Rings der Lastfaktor an einem Bogen von dem Material weg: der Streifen
    außen an der Biegung (Radius ρ der Mitte) ist (ρ + R − ae/2) ÷ ρ mal so lang wie der Weg –
    1, wo der Ring gerade läuft oder zum Material hin biegt. Der Radius aus drei Stellen,
    ENG_BLICK mm auseinander."""
    x, y = ring.proben.x, ring.proben.y
    n = len(x)
    f = np.ones(n)
    if n < 5:
        return f
    w = max(2, int(round(ENG_BLICK / schritt)))
    if ring.geschlossen:
        i0, i2 = (np.arange(n) - w) % n, (np.arange(n) + w) % n
        gueltig = np.ones(n, dtype=bool)
    else:
        i0, i2 = np.arange(n) - w, np.arange(n) + w
        gueltig = (i0 >= 0) & (i2 < n)
        i0, i2 = np.clip(i0, 0, n - 1), np.clip(i2, 0, n - 1)
    ax, ay = x[i0], y[i0]
    bx, by = x, y
    cx, cy = x[i2], y[i2]
    kreuz = (bx - ax) * (cy - by) - (by - ay) * (cx - bx)
    a = np.hypot(bx - ax, by - ay)
    b = np.hypot(cx - bx, cy - by)
    c = np.hypot(cx - ax, cy - ay)
    flaeche = np.abs(kreuz) / 2.0
    with np.errstate(divide="ignore", invalid="ignore"):
        rho = np.where(flaeche > _WINZIG, a * b * c / (4.0 * flaeche), np.inf)
    weg = kreuz > 0 if not material_links else kreuz < 0  # nach links (Material rechts): weg
    eng = gueltig & weg & np.isfinite(rho) & (rho < 3.0 * r)
    f[eng] = (rho[eng] + r - ae / 2.0) / np.maximum(rho[eng], ae / 2.0)
    return np.minimum(f, 8.0)


def _kosten(stich, ort):
    """Was der Stich kostet: ohne Spitze der äußerste zuerst, sonst der nächste am Weg."""
    j, ring, stellen, _h, ganz, _s, _sf = stich
    if ort is None:
        return (-j, 0.0)
    x, y = ring.proben.x, ring.proben.y
    if ganz:
        d = float(np.min(np.hypot(x[stellen] - ort[0], y[stellen] - ort[1])))
    else:
        d = math.hypot(float(x[stellen[0]]) - ort[0], float(y[stellen[0]]) - ort[1])
    return (d, -j)


def _ringe_vom_rohteil(ablauf, feld, w, r, D, material_links, schritt, toleranz):
    """Die Ringe vom Rohteilrand her: die Höhenlinien des Wegs vom Rand – um Inseln und Wände
    herum gemessen (_geodaetisch) – bei m · ae, der erste R − ae außerhalb, in der Luft. Ohne
    Hindernis ist das das Rechteck mit runden Ecken (analytisch, mit Bögen); trifft er eine
    Insel, legt er sich um sie herum: Jeder Ring nimmt überall höchstens ae, auch hinter der
    Insel, und endet an ihr (die Ringe um die Inseln danach, _ringe_um_inseln mit `nur_rest`,
    nehmen den Rest an ihrer Wand). Früher F = min(Tiefe + R, D + ae): Wo die Insel den Ring
    bestimmte, biss er in sie hinein – mit vollem Material beidseits, auf der Platte 120 mm in
    voller Breite, 20 tief (P-2026-10-01-49). Manuel, 2026-10-01: die Ringe sollen am Ende nur
    noch um den Zapfen fahren."""
    ae = w.zeilenabstand
    gitter = np.meshgrid(feld.xs, feld.ys, indexing="ij")
    gueltig = feld.beruehrt & feld.im_raster(*gitter)
    frei = np.isnan(D) | (D >= 0)  # D < 0: im Gesperrten
    if np.isinf(D).all():
        frei = np.ones_like(frei)
    start = np.where(feld.tiefe <= 0.0, feld.tiefe + r, np.inf)
    G = _geodaetisch(start, frei, schritt)
    if not gueltig.any():
        return
    endlich = gueltig & np.isfinite(G)
    if not endlich.any():
        return
    hoechste = float(G[endlich].max())
    if hoechste < ae:
        return
    sperre = ~frei
    for m in range(1, int(math.floor(hoechste / ae + 1e-9)) + 1):
        niveau = m * ae
        jetzt = []
        for punkte, geschlossen in _hoehenlinien(G, feld.xs, feld.ys, niveau, sperre):
            if len(punkte) < 2:
                continue
            laenge = float(np.sum(np.hypot(*np.diff(punkte, axis=0).T)))
            # Winzig: Der Ring davor (ae weiter außen) deckt es ab – solange seine Stirn bis in
            # die Mitte reicht (Umfang ÷ 2π + ae ≤ R). Bis 0.367.4 galt nur „unter 2π · ae“: Mit
            # ae über dem halben Radius blieb in der Mitte ein Zapfen stehen (Ø 12, ae 5,6: 3,8 mm
            # im Quadrat – die Lage darunter fuhr im Eilgang hinein).
            if geschlossen and laenge < 2 * math.pi * min(ae, max(r - ae, 0.0)):
                continue
            i, j = feld.zellen(punkte[:, 0], punkte[:, 1])
            nur_rand = not feld.vom_material and bool(
                (np.abs(G[i, j] - (feld.tiefe[i, j] + r)) <= schritt).all()
            )
            if nur_rand and geschlossen:
                ring = _rohteil_ring(w.rohteil, niveau - r, material_links, schritt)
            else:
                ring = _ring_aus_linie(
                    punkte, geschlossen, material_links, feld, niveau, G, schritt, toleranz,
                    material_hoch=True,
                )  # fmt: skip
            if ring is not None:
                jetzt.append(ring)
        _naechster_zuerst(ablauf, jetzt, False, f"rohteil {m}")


def _abschnitt(r, h):
    """Die Fläche des Kreisabschnitts der Höhe h im Kreis mit dem Radius r."""
    h = min(max(h, 0.0), 2.0 * r)
    return r * r * math.acos((r - h) / r) - (r - h) * math.sqrt(max(2.0 * r * h - h * h, 0.0))


def _bilinear(werte, feld, x, y):
    """Die Werte des Feldes (nx, ny) an den Stellen (x, y), bilinear zwischen den Knoten."""
    fx = np.clip((np.asarray(x, dtype=float) - feld.x0) / feld.schritt, 0.0, feld.nx - 1.000001)
    fy = np.clip((np.asarray(y, dtype=float) - feld.y0) / feld.schritt, 0.0, feld.ny - 1.000001)
    i0, j0 = np.floor(fx).astype(int), np.floor(fy).astype(int)
    tx, ty = fx - i0, fy - j0
    return (
        werte[i0, j0] * (1 - tx) * (1 - ty)
        + werte[i0 + 1, j0] * tx * (1 - ty)
        + werte[i0, j0 + 1] * (1 - tx) * ty
        + werte[i0 + 1, j0 + 1] * tx * ty
    )


def _kreuzpunkte(werte, xs, ys, niveau):
    """(x, y) aller Stellen, an denen die Höhenlinie `niveau` des Feldes eine Kante des Rasters
    kreuzt – die Punkte der Linie ohne ihre Reihenfolge (für die Suche nach dem nächsten Ring)."""
    s = float(xs[1] - xs[0])
    a, b = werte[:-1, :] - niveau, werte[1:, :] - niveau
    ii, jj = np.nonzero((a > 0) != (b > 0))
    t = a[ii, jj] / (a[ii, jj] - b[ii, jj])
    x1, y1 = xs[ii] + t * s, ys[jj]
    a, b = werte[:, :-1] - niveau, werte[:, 1:] - niveau
    ii, jj = np.nonzero((a > 0) != (b > 0))
    t = a[ii, jj] / (a[ii, jj] - b[ii, jj])
    x2, y2 = xs[ii], ys[jj] + t * s
    return np.concatenate([x1, x2]), np.concatenate([y1, y2])


def _harmonisch(wert, unbekannt, start, genau=1e-6, hoechstens=None):
    """u mit Δu = 0 auf den Zellen `unbekannt`, u = `wert` auf allen anderen – rot-schwarz-SOR
    (Überrelaxation), ab der Schätzung `start`. Die Höhenlinien einer solchen Funktion sind
    glatt und schneiden sich nie; in einem Ring zwischen zwei Rändern ist jede eine einzige
    geschlossene Linie (keine Sattelpunkte) – die Grundlage des Morphs (Bieterman & Sandstrom,
    „A Curvilinear Tool-Path Method for Pocket Machining“, 2003). Ab KERN_AB_KNOTEN im
    Rechenkern (Rechnung 18) – dieselben Schritte in derselben Reihenfolge, Zahl für Zahl
    gleich."""
    u = np.where(unbekannt, start, wert).astype(float)
    if np.size(u) >= KERN_AB_KNOTEN:
        from . import kern

        if kern.bereit():
            feld = kern.harmonisch(u, unbekannt, genau, hoechstens or 0)
            if feld is not None:
                return feld
    unbekannt = unbekannt.copy()
    unbekannt[0, :] = unbekannt[-1, :] = unbekannt[:, 0] = unbekannt[:, -1] = False
    nx, ny = u.shape
    n = max(nx, ny)
    omega = 2.0 / (1.0 + math.sin(math.pi / n))
    flach = u.ravel()
    ii, jj = np.nonzero(unbekannt)
    stellen = ii * ny + jj
    farben = [stellen[(ii + jj) % 2 == 0], stellen[(ii + jj) % 2 == 1]]
    hoechstens = hoechstens or 8 * n
    for _ in range(hoechstens):
        groesste = 0.0
        for idx in farben:
            if not len(idx):
                continue
            mittel = 0.25 * (flach[idx - ny] + flach[idx + ny] + flach[idx - 1] + flach[idx + 1])
            d = omega * (mittel - flach[idx])
            flach[idx] += d
            groesste = max(groesste, float(np.abs(d).max()))
        if groesste < genau:
            break
    return u


def inselringe(konturen, ebene, w, r, schritt, toleranz, material_links):
    """Die Ringe an den Wänden der Fläche, genau gerechnet: der Versatz ihrer Unterkante um
    Radius + Aufmaß zur freien Seite (kontur_bahn._versatz – mit Bögen, ein Kreis bleibt ein
    Kreis) – um Inseln (das Material innen) und an der Wand einer Tasche (das Material außen).
    Der Ring aus dem Raster läge eine Zelle weiter weg: In einer Nut blieben 0,75 statt 0,3 mm
    (P-2026-10-01-44)."""
    ergebnis = []
    for k in konturen:
        if not k.geschlossen or abs(k.z_unten - ebene.z) > kb.NAH:
            continue
        flaeche = kontur_flaeche(k)
        if flaeche is None:
            continue
        versatz = kb._versatz(k, r + max(w.aufmass, 0.0), toleranz, schritt)
        if versatz is None:
            continue
        segmente, _proben = versatz  # in Fahrtrichtung der Kontur: das Material rechts
        if material_links:
            segmente = [s.umgekehrt() for s in reversed(segmente)]
        tasche = ist_tasche(k, flaeche)
        proben = kb._abtasten(segmente, schritt, True)
        ergebnis.append(_Ring(segmente, proben, True, True, tasche))
    return ergebnis


def _genau(ring, genaue, schritt, nachpruefen=None):
    """Der genaue Ring (inselringe), der auf dem Ring aus dem Raster liegt – sonst dieser. Der
    aus dem Raster liegt um die Zelle, um die das Gesperrte breiter ist, und die Zugabe der
    Hüllfläche weiter außen (bis etwa 2 Zellen); liegt er weiter weg, stört dort etwas anderes
    (eine zweite Insel, ein Überhang) – dann gilt der aus dem Raster.

    Die spitze Ecke einer Tasche (`nachpruefen`, _Nachpruefen der Lage): Dort schneidet der Ring
    aus dem Raster die Ecke ab – um seinen Abstand ÷ sin(halber Eckwinkel), an Manuels Testteil
    (Ecken 60°) bis 1,60 mm vom genauen, erlaubt sind 1,25. Der genaue gilt trotzdem, wenn
    (a) umgekehrt der Ring aus dem Raster überall nahe am genauen liegt – weicht er irgendwo aus,
    steht dort etwas, das nicht zur Kontur gehört –, und (b) der ganze genaue Ring, alle 0,2 mm
    gegen das Netz nachgerechnet, hält. Ein Hindernis, das nur das Raster sah (ein Überhang, ein
    Stift in der Ecke), lässt (b) scheitern: Dann gilt wie bisher der aus dem Raster.

    (b) fragt nur, ob der Fräser dorthin darf – nicht, wie viel er dort nimmt: Eine Nut, kaum
    breiter als der Fräser mit Aufmaß, oder ein solcher Spalt zwischen Insel und Wand ließ das
    Raster stehen; der genaue Ring führe hinein und schnitte in voller Breite (Gegenfälle des
    Zweiflers: 7 … 9 mm, Eingriff 10 ae). Deshalb gilt er nur, wenn außerdem jede Stelle, die
    weiter als 1,25 mm vom Ring aus dem Raster liegt, (c) nahe einer scharfen Ecke des genauen
    Rings liegt (GENAU_ECKE_MASS) und (d) dort vor der Stirn nicht zu viel Material steht
    (GENAU_MATERIAL)."""
    weit = 2.0 * schritt + 0.25
    for genauer in genaue:
        gx, gy = genauer.proben.x, genauer.proben.y
        rx, ry = ring.proben.x, ring.proben.y
        if len(gx) < 2 or len(rx) < 2:
            continue
        abstand = np.hypot(gx[:, None] - rx[None, :], gy[:, None] - ry[None, :])
        if float(abstand.min(axis=1).max()) <= weit:
            return genauer
        if nachpruefen is None or not GENAU_ECKE or not genauer.tasche:
            continue
        if float(abstand.min(axis=0).max()) > weit:
            continue  # (a) der aus dem Raster weicht aus
        weg = abstand.min(axis=1) > weit
        if nachpruefen.eckenmass(genauer, gx[weg], gy[weg], weit) > GENAU_ECKE_MASS:
            continue  # (c) weit weg von einer spitzen Ecke: eine Nut, ein Spalt
        if nachpruefen.material_vorn(ring, gx[weg], gy[weg]) > GENAU_MATERIAL:
            continue  # (d) dort stünde zu viel Material vor der Stirn
        if nachpruefen.ring_haelt(genauer):
            return dataclasses.replace(genauer, streng=nachpruefen)  # (b)
    return ring


class _Nachpruefen:
    """Rechnet auf einer Lage nach, ob die Spitze an beliebigen Stellen hin darf – für den genauen
    Ring an der Wand einer Tasche (_genau). Wie das Raster (_Feld.erlaubt_feld: die Hüllfläche
    plus Zugabe nicht über der Lage, oder nicht über dem Ziel; in der Tasche nur in ihrer Kontur),
    aber an der Stelle selbst (ringgrenze.Nachrechner) und mit einem Fräser, der um die Toleranz
    des Netzes und GENAU_WENIGER kleiner ist als Radius + Aufmaß: Der genaue Ring liegt genau bei
    Radius + Aufmaß vor der Wand – mit dem Fräser des Rasters (Aufmaß + Toleranz) fiele er an der
    eigenen Wand durch. Ein Hindernis, das mehr als 0,04 mm ins Aufmaß ragt, findet er."""

    def __init__(self, feld, netz, w, lage, ziel, toleranz):
        self.feld = feld
        self.netz = netz
        self.form = w.form
        self.aufmass = max(max(w.aufmass, 0.0) - toleranz - GENAU_WENIGER, 0.0)
        self.hoch = max(lage - self.aufmass - vb.RAND, ziel)

    def _rechner(self):
        """Der Nachrechner – je Feld und Aufmaß einmal (er hebt das Netz über 0)."""
        feld = self.feld
        if feld._streng is None or feld._streng[0] != self.aufmass:
            from . import ringgrenze as rg  # erst hier: ringgrenze lädt raeumen_bahn

            geformt = form_mit_aufmass(self.form, self.aufmass)
            feld._streng = (self.aufmass, rg.Nachrechner(feld, self.netz, geformt))
        return feld._streng[1]

    def erlaubt_an(self, x, y):
        """Je Stelle (x, y): darf die Spitze auf dieser Lage dorthin?"""
        x = np.asarray(x, dtype=float).ravel()
        y = np.asarray(y, dtype=float).ravel()
        feld = self.feld
        gut = feld.im_raster(x, y)
        if feld.nur is not None:
            gut &= feld.bei(feld.nur, x, y)
        if gut.any():
            rechner = self._rechner()
            netz = rechner._ueber(self.hoch, x[gut], y[gut])
            gut[gut] = rechner.hoehe(x[gut], y[gut], netz) <= self.hoch + GLEICH
        return gut

    def eckenmass(self, ring, x, y, weit):
        """Wie weit liegen die Stellen (x, y) höchstens von einer scharfen Ecke des Rings – in
        `weit` ÷ sin(halber Eckwinkel)? Je Stelle die nächste Ecke in diesem Maß; inf, wenn der
        Ring keine Ecke hat. 0, wenn keine Stelle."""
        if not len(x):
            return 0.0
        ecken = _scharfe_ecken(
            ring.segmente,
            spitzer_als=GENAU_ECKWINKEL,
            allein=GENAU_ECKE_ALLEIN * float(self.form.radius),
        )
        if not ecken:
            return math.inf
        ex, ey, sinus = (np.array(v) for v in zip(*ecken, strict=True))
        d = np.hypot(np.asarray(x)[:, None] - ex[None, :], np.asarray(y)[:, None] - ey[None, :])
        return float((d * sinus[None, :] / weit).min(axis=1).max())

    def material_vorn(self, ring, x, y):
        """Der größte Anteil der Stirn über ungeschnittenem Rohteil an den Stellen (x, y), wenn
        der Ring aus dem Raster (`ring`) schon gefahren ist – er kommt auf der Wand der Tasche vor
        dem genauen (_ringe_um_inseln). 0, wenn keine Stelle."""
        if not len(x):
            return 0.0
        feld = self.feld
        frei = feld.frei.copy()
        try:
            feld.merke(ring.proben.x, ring.proben.y)
            return float(feld.ungeschnitten(x, y).max())
        finally:
            feld.frei[...] = frei  # an Ort und Stelle: wer das Feld hält, sieht wieder das alte

    def ring_haelt(self, ring):
        """Hält der Ring überall – seine Strecken und Bögen alle GENAU_PRUEFEN abgetastet?"""
        pruef = kb._abtasten(ring.segmente, GENAU_PRUEFEN, ring.geschlossen)
        return bool(len(pruef.x)) and bool(self.erlaubt_an(pruef.x, pruef.y).all())


def _scharfe_ecken(segmente, knick=_KNICK, spitzer_als=None, allein=None):
    """[(x, y, sin(halber Eckwinkel))] der Stellen, an denen ein geschlossener Zug um mehr als
    `knick` abknickt (Strecken und Bögen stoßen nicht tangential aneinander). Mit `spitzer_als`
    (rad) nur die Ecken, an denen er in seinem Umlaufsinn knickt und der Eckwinkel kleiner ist;
    mit `allein` (mm) davon nur die, in deren Umkreis kein weiterer Knick im Umlaufsinn liegt."""

    def richtung(s, ende):
        if s.bogen is None:
            return math.atan2(s.nach[1] - s.von[1], s.nach[0] - s.von[0])
        p = s.nach if ende else s.von
        a = math.atan2(p[1] - s.mitte[1], p[0] - s.mitte[0])
        return a - math.pi / 2 if s.uhr else a + math.pi / 2

    # Der Umlaufsinn: das Vorzeichen der Fläche des Vielecks durch die Anfänge der Stücke.
    flaeche = sum(
        s.von[0] * t.von[1] - t.von[0] * s.von[1]
        for s, t in zip(segmente, segmente[1:] + segmente[:1], strict=True)
    )
    ecken, im_sinn = [], []
    for s, t in zip(segmente, segmente[1:] + segmente[:1], strict=True):
        mit_sinn = (richtung(t, False) - richtung(s, True) + math.pi) % (2 * math.pi) - math.pi
        dreh = abs(mit_sinn)
        if dreh <= knick:
            continue
        if spitzer_als is not None:
            if mit_sinn * flaeche <= 0:
                continue  # ein einspringender Knick
            im_sinn.append(s.nach)
            if math.pi - dreh > spitzer_als:
                continue  # eine stumpfe Ecke
        ecken.append((s.nach[0], s.nach[1], math.sin((math.pi - dreh) / 2.0)))
    if allein is not None:
        # Zwei Knicke dicht beieinander: das Ende einer schmalen Stelle, keine Ecke der Tasche.
        ecken = [
            e
            for e in ecken
            if sum(math.hypot(e[0] - p[0], e[1] - p[1]) <= allein for p in im_sinn) <= 1
        ]
    return ecken


def _dicht_erlaubt(pruefer, x, y, schritt=0.1):
    """Hält der Linienzug durch (x, y), alle `schritt` mm nachgerechnet (`pruefer.erlaubt_an`)?"""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    if len(x) < 2:
        return bool(pruefer.erlaubt_an(x, y).all())
    teile = np.maximum(1, np.ceil(np.hypot(np.diff(x), np.diff(y)) / schritt)).astype(int)
    t = np.concatenate([np.arange(k) / k for k in teile])
    von = np.repeat(np.arange(len(x) - 1), teile)
    qx = np.append(x[von] + t * (x[von + 1] - x[von]), x[-1])
    qy = np.append(y[von] + t * (y[von + 1] - y[von]), y[-1])
    return bool(pruefer.erlaubt_an(qx, qy).all())


def _bogenlaengen(x, y, geschlossen):
    """Die Bogenlänge bis zu jeder Probe – geschlossen mit dem Stück zurück zum Anfang am Ende."""
    if geschlossen:
        x, y = np.append(x, x[0]), np.append(y, y[0])
    return np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])


def _auf_ring(x, y, laengen, gesamt, a):
    """Der Punkt bei der Bogenlänge a (modulo gesamt) auf dem geschlossenen Ring."""
    a = a % gesamt
    k = int(np.searchsorted(laengen, a, side="right") - 1)
    k = min(max(k, 0), len(x) - 1)
    stueck = laengen[k + 1] - laengen[k]
    t = 0.0 if stueck <= _WINZIG else (a - laengen[k]) / stueck
    k1 = (k + 1) % len(x)
    return (x[k] + (x[k1] - x[k]) * t, y[k] + (y[k1] - y[k]) * t)


def _spirale(ringe, uebergang, schritt):
    """Die geschlossenen Ringe (von außen nach innen) als eine Spirale: Jeder Ring beginnt, wo
    der vorige ihn erreicht, läuft einmal herum und geht auf seinem letzten Stück (`uebergang`
    mm, höchstens ein Drittel des Rings) gleitend in den nächsten über – kein Schritt quer,
    keine Ecke, der Eingriff wächst dabei langsam an. Der Übergang liegt innerhalb des Rings:
    Sein Streifen wird ganz geschnitten. Gibt die Punkte (m, 2) zurück; sie enden am Anfang des
    letzten Rings, der nicht dazugehört."""
    punkte = []
    start = 0
    for nummer in range(len(ringe) - 1):
        x = np.roll(ringe[nummer].proben.x, -start)
        y = np.roll(ringe[nummer].proben.y, -start)
        laengen = _bogenlaengen(x, y, True)
        gesamt = float(laengen[-1])
        nx_, ny_ = ringe[nummer + 1].proben.x, ringe[nummer + 1].proben.y
        # Wo der nächste Ring anfängt: am nächsten beim Anfang dieses.
        naechster = int(np.argmin(np.hypot(nx_ - x[0], ny_ - y[0])))
        nx_, ny_ = np.roll(nx_, -naechster), np.roll(ny_, -naechster)
        laengen_n = _bogenlaengen(nx_, ny_, True)
        gesamt_n = float(laengen_n[-1])
        weit = min(uebergang, gesamt / 3.0, gesamt_n / 3.0)
        ende = gesamt - weit
        for k in range(int(np.searchsorted(laengen, ende, side="left"))):
            punkte.append((float(x[k]), float(y[k])))
        anzahl = max(2, int(math.ceil(weit / schritt)))
        for i in range(anzahl + 1):
            alpha = i / anzahl
            p = _auf_ring(x, y, laengen, gesamt, ende + alpha * weit)
            q = _auf_ring(nx_, ny_, laengen_n, gesamt_n, -(1.0 - alpha) * weit * gesamt_n / gesamt)
            punkte.append((p[0] * (1 - alpha) + q[0] * alpha, p[1] * (1 - alpha) + q[1] * alpha))
        start = naechster
    zug = []
    for p in punkte:
        if not zug or math.hypot(p[0] - zug[-1][0], p[1] - zug[-1][1]) > _WINZIG:
            zug.append(p)
    return np.array(zug) if zug else np.zeros((0, 2))


def _ringe_morph(ablauf, feld, w, r, D, material_links, schritt, toleranz, genaue=()):
    """Der Morph (Manuel, 2026-10-01: „im Viereck anfangen, aber immer runder werden, so dass
    er am Ende nur um den Zapfen fährt“): Zwischen dem ersten Ring – dem Rechteck R − ae
    außerhalb des Rohteils – und dem Ring um die Inseln (D = 0) liegt das Feld u mit Δu = 0,
    u = 1 außen und 0 an den Inseln (_harmonisch). Seine Höhenlinien sind die Ringe: das
    Rechteck, von Ring zu Ring runder, zuletzt der Kreis um den Zapfen – jede eine geschlossene
    Linie, ohne Knick, keine zerfällt. Wie weit der nächste Ring nach innen rückt, sagt der
    Eingriff: so weit, dass die Stirn an keiner Stelle des Rings mehr ungeschnittenes Rohteil
    unter sich hat als bei einem geraden Schnitt mit ae (MORPH_EINGRIFF) – an den Ecken, wo das
    Material außen herum läuft, darf er dafür weiter rücken. Der letzte Ring ist der genaue
    Versatz der Insel (inselringe). Gibt es keine Insel im Rohteil, oder reicht eine bis an den
    Rand, gibt es keinen Morph: dann die Ringe vom Rohteil her."""
    ae = w.zeilenabstand
    aussen = ae - r  # die Tiefe des ersten Rings im Rohteil (negativ: außerhalb)
    insel = np.isfinite(D) & (D <= 0.0)
    if not insel.any():
        _ringe_vom_rohteil(ablauf, feld, w, r, D, material_links, schritt, toleranz)
        return  # keine Insel: die Ringe vom Rohteil her sind schon rund genug
    if (insel & (feld.tiefe <= aussen + ae)).any():
        raise _KeinMorph()  # die Insel reicht bis an den Rand
    um_inseln = [g for _p, g in _hoehenlinien(D, feld.xs, feld.ys, 0.0) if g]
    if len(um_inseln) > 1:
        raise _KeinMorph()  # mehrere Inseln: der Morph rundet auf eine zu
    erster = _rohteil_ring(w.rohteil, aussen, material_links, schritt)
    if erster is None:
        return
    spalt = feld.bei(D, erster.proben.x, erster.proben.y)
    if float(spalt.min()) < MORPH_VERHAELTNIS * float(spalt.max()):
        raise _KeinMorph()
    frei_vorher = feld.frei.copy()
    stufen = [[erster]]
    feld.merke(erster.proben.x, erster.proben.y)
    innen = feld.tiefe > aussen
    unbekannt = innen & ~insel
    abstand_aussen = np.maximum(feld.tiefe - aussen, 0.0)
    nah = np.where(np.isfinite(D), np.maximum(D, 0.0), 0.0)
    summe = nah + abstand_aussen
    with np.errstate(divide="ignore", invalid="ignore"):
        start = np.where(summe > GLEICH, nah / np.where(summe > GLEICH, summe, 1.0), 0.0)
    u = _harmonisch(np.where(insel, 0.0, 1.0), unbekannt, np.clip(start, 0.0, 1.0))
    grenze = _abschnitt(r, min(ae * MORPH_EINGRIFF, r)) / (math.pi * r * r)
    kx, ky = _kreuzpunkte(D, feld.xs, feld.ys, 0.0)
    if not len(kx):
        feld.frei[:] = frei_vorher
        ablauf.ring(erster, kennung="morph 0", luft=True)
        return
    u_insel = float(_bilinear(u, feld, kx, ky).max())  # darüber liegt jeder Ring außerhalb
    niveau = 1.0
    ohne_fortschritt = 0
    for _nummer in range(1, 100000):
        eingriff = feld.eingriff()
        if float(_bilinear(eingriff, feld, kx, ky).max()) <= grenze + 1e-9:
            break  # der Ring um die Insel ist dran
        if ohne_fortschritt >= MORPH_OHNE_FORTSCHRITT:
            break
        unten, oben_ = u_insel, niveau
        for _ in range(MORPH_SCHRITTE):
            mitte = 0.5 * (unten + oben_)
            px, py = _kreuzpunkte(u, feld.xs, feld.ys, mitte)
            if not len(px) or float(_bilinear(eingriff, feld, px, py).max()) <= grenze + 1e-9:
                oben_ = mitte
            else:
                unten = mitte
        if oben_ >= niveau - 1e-9:
            oben_ = niveau - 0.25 * (niveau - u_insel)  # kein Fortschritt: ein Viertel weiter
            ohne_fortschritt += 1
        else:
            ohne_fortschritt = 0
        niveau = oben_
        ringe = []
        for punkte, geschlossen in _hoehenlinien(u, feld.xs, feld.ys, niveau):
            if len(punkte) < 3:
                continue
            ring = _ring_aus_linie(
                punkte, geschlossen, material_links, feld, niveau, u, schritt, toleranz
            )
            if ring is not None:
                ringe.append(ring)
                feld.merke(ring.proben.x, ring.proben.y)
        if ringe:
            stufen.append(ringe)
    letzte = []
    if feld.grenze is not None:
        letzte = list(feld.grenze.ringe)  # die genaue Grenze, schon nachgerechnet
    else:
        for punkte, geschlossen in _hoehenlinien(D, feld.xs, feld.ys, 0.0):
            if len(punkte) < 3:
                continue
            ring = _ring_aus_linie(
                punkte, geschlossen, material_links, feld, 0.0, D, schritt, toleranz
            )
            if ring is not None:
                letzte.append(_genau(ring, genaue, schritt) if geschlossen else ring)
    feld.frei[:] = frei_vorher  # gefahren und gemerkt wird jetzt, der Reihe nach
    if letzte:
        stufen.append(letzte)
    einzeln = all(len(stufe) == 1 and stufe[0].geschlossen for stufe in stufen)
    if einzeln and len(stufen) >= 2:
        # Eine Spirale: alle Ringe bis auf den letzten in einem Zug, mit gleitenden Übergängen;
        # der letzte (um die Insel, mit Bögen) schließt ohne Absatz an.
        ringe = [stufe[0] for stufe in stufen]
        vorher = ablauf.st.ringe
        zug = _spirale(ringe, 2.0 * r, schritt)
        if len(zug) >= 2:
            segmente = _segmente_aus(zug, False)
            spirale = _Ring(segmente, kb._abtasten(segmente, schritt, False), False)
            ablauf.ring(spirale, kennung="morph", luft=True)
        ablauf.ring(ringe[-1], kennung="morph insel", luft=True)
        ablauf.st.ringe = vorher + len(ringe)  # die Umläufe der Spirale zählen als Ringe
        return
    for nummer, stufe in enumerate(stufen):
        _naechster_zuerst(ablauf, list(stufe), False, f"morph {nummer}", luft=True)


def _ringe_morph_tasche(
    ablauf, feld, w, r, D, material_links, schritt, toleranz, genaue=(), loch=None
):
    """Die Morph-Spirale in der Tasche (Manuel, 2026-10-18: „wenn man von ausen nicht rein kommt
    eine helix fahren und dann morpfspirealen rausfahen … so wie immer“): eine Helix um die
    Stelle, die am weitesten von den Wänden liegt, dann vom Kreis der Helix bis an die Wand in
    einer Spirale – die Höhenlinien des Feldes u mit Δu = 0, u = 0 im Kreis, 1 an der Wand (wie
    _ringe_morph, nur von innen nach außen): rund am Anfang, von Ring zu Ring mehr wie die
    Tasche. Wie weit der nächste Ring nach außen rückt, sagt der Eingriff (MORPH_EINGRIFF) – in
    den Ecken, wohin die Ringe von innen spitz zulaufen, enger. Der letzte Ring ist der genaue
    Versatz der Wand. Eine Insel in der Tasche, kein Platz für die Helix oder eine lang gestreckte
    Tasche (MORPH_VERHAELTNIS): kein Morph.

    `loch` ((x, y, Radius), _loch_im_material): Dort ist vorgebohrt – die Mitte ist das Loch.
    Passt der Fräser hinein, geht es darin senkrecht hinab (keine Helix, keine Rampe), und die
    Spirale beginnt in der Mitte: Die ersten Ringe rücken nur so weit hinaus, wie der Eingriff es
    erlaubt (im Loch umschlingt der Fräser das Material fast ganz). Ist das Loch kleiner als der
    Fräser, die Helix um das Loch."""
    from . import bohrung_bahn as bb

    ae = w.zeilenabstand
    erlaubt = np.isfinite(D) & (D > 0.0)
    if not erlaubt.any():
        raise _KeinMorph()
    an_der_wand = [g for _p, g in _hoehenlinien(D, feld.xs, feld.ys, 0.0) if g]
    if len(an_der_wand) != 1:
        raise _KeinMorph()  # eine Insel in der Tasche: zwei Wände
    gx, gy = np.meshgrid(feld.xs, feld.ys, indexing="ij")
    if loch is not None:
        # Der Knoten am Loch – es muss in der Tasche liegen.
        i, j = (int(v[0]) for v in feld.zellen([loch[0]], [loch[1]]))
        if not erlaubt[i, j]:
            raise _KeinMorph()
    else:
        # Die Mitte: von den Stellen am weitesten von den Wänden (bis eine Zelle weniger) die
        # nächste am Schwerpunkt der Tasche – im Rechteck die Mitte, nicht ein Ende der
        # Mittellinie.
        weit = np.where(erlaubt, D, -np.inf)
        beste = weit >= float(weit.max()) - feld.schritt
        sx, sy = float(gx[erlaubt].mean()), float(gy[erlaubt].mean())
        k = int(np.argmin(np.where(beste, np.hypot(gx - sx, gy - sy), np.inf)))
        i, j = np.unravel_index(k, D.shape)
    mx, my = float(feld.xs[i]), float(feld.ys[j])
    # Vorgebohrt, und der Fräser passt hinein: Das Loch ist mindestens so groß wie er, und unter
    # der Stirn steht in seiner Mitte höchstens der Saum, den das Raster am Lochrand lässt – ein
    # Ring von einer halben Zelle (Anteil Raster ÷ R), nie mehr als beim Einfahren gilt
    # (ablauf.schwelle). Die allein wächst mit ae (bei ae 6: 77 % der Stirn): Der Ø 12 tauchte
    # damit 17 mm senkrecht in ein Loch Ø 11,4, bei ae 6 in eines mit Ø 8 (Gegenprüfung,
    # nachgestellt am 2026-11-13). Ist das Loch kleiner, bleibt es bei der Helix um das Loch.
    vorgebohrt = (
        loch is not None
        and loch[2] >= r - 0.5 * feld.schritt
        and float(feld.ungeschnitten([mx], [my])[0]) <= min(ablauf.schwelle, feld.schritt / r)
    )
    platz = float(D[i, j]) - 2.0 * feld.schritt
    rh = next((a * r for a in (bb.KERN_ANTEIL, bb.KERN_ANTEIL / 2) if a * r <= platz), None)
    if vorgebohrt:
        rh = 0.5 * feld.schritt  # nur der Knoten in der Mitte: Die Spirale beginnt im Loch
    if rh is None:
        raise _KeinMorph()  # zu eng für die Helix
    rho = np.hypot(gx - mx, gy - my)
    wand_x, wand_y = _kreuzpunkte(D, feld.xs, feld.ys, 0.0)
    bis_wand = np.hypot(wand_x - mx, wand_y - my)
    if not len(bis_wand) or float(bis_wand.min()) < MORPH_VERHAELTNIS * float(bis_wand.max()):
        # Lang gestreckt (ein L, eine Nut): In den Armen bleibt u fast 1, die Spirale käme nicht
        # bis in ihre Enden, und der Ring an der Wand nähme dort zu viel – wie beim Morph außen.
        raise _KeinMorph()
    kreis = rho <= rh
    nah = np.maximum(np.where(np.isfinite(D), D, 0.0), 0.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        start = np.where(rho + nah > GLEICH, (rho - rh) / (rho - rh + nah), 0.0)
    u = _harmonisch(np.where(kreis, 0.0, 1.0), erlaubt & ~kreis, np.clip(start, 0.0, 1.0))
    erster = None
    if not vorgebohrt:
        winkel = np.linspace(
            0.0, 2.0 * math.pi, max(16, int(math.ceil(2 * math.pi * rh / schritt)))
        )
        punkte = np.column_stack([mx + rh * np.cos(winkel[:-1]), my + rh * np.sin(winkel[:-1])])
        erster = _ring_aus_linie(
            punkte, True, material_links, feld, 0.0, rho, schritt, toleranz, material_hoch=True
        )
        if erster is None:
            raise _KeinMorph()
    frei_vorher = feld.frei.copy()
    if erster is None:
        feld.merke([mx], [my])  # im Loch: Unter der Stirn steht dort nichts
    else:
        feld.merke(erster.proben.x, erster.proben.y)
    grenze = _abschnitt(r, min(ae * MORPH_EINGRIFF, r)) / (math.pi * r * r)
    wx, wy = wand_x, wand_y
    # Bis fast an u = 1: Berührt ein Ring die nächste Wand, laufen die nächsten an ihr entlang und
    # rücken auf der fernen Seite weiter vor – sonst nähme der Ring an der Wand dort einen
    # breiten Streifen auf einmal.
    u_wand = 1.0 - 1e-3
    stufen = []
    niveau = (
        0.0 if erster is None else float(_bilinear(u, feld, erster.proben.x, erster.proben.y).max())
    )
    ohne_fortschritt = 0
    for _nummer in range(1, 100000):
        eingriff = feld.eingriff()
        if float(_bilinear(eingriff, feld, wx, wy).max()) <= grenze + 1e-9:
            break  # der Ring an der Wand ist dran
        if ohne_fortschritt >= MORPH_OHNE_FORTSCHRITT or niveau >= u_wand - 1e-9:
            break
        unten, oben_ = niveau, u_wand
        for _ in range(MORPH_SCHRITTE):
            mitte = 0.5 * (unten + oben_)
            px, py = _kreuzpunkte(u, feld.xs, feld.ys, mitte)
            if not len(px) or float(_bilinear(eingriff, feld, px, py).max()) <= grenze + 1e-9:
                unten = mitte
            else:
                oben_ = mitte
        if unten <= niveau + 1e-9:
            unten = niveau + 0.25 * (u_wand - niveau)  # kein Fortschritt: ein Viertel weiter
            ohne_fortschritt += 1
        else:
            ohne_fortschritt = 0
        niveau = unten
        ringe = []
        for linie, geschlossen in _hoehenlinien(u, feld.xs, feld.ys, niveau):
            if len(linie) < 3:
                continue
            ring = _ring_aus_linie(
                linie, geschlossen, material_links, feld, niveau, u, schritt, toleranz, True
            )
            if ring is not None:
                ringe.append(ring)
                feld.merke(ring.proben.x, ring.proben.y)
        if ringe:
            stufen.append(ringe)
    letzte = []
    for linie, geschlossen in _hoehenlinien(D, feld.xs, feld.ys, 0.0):
        if len(linie) < 3:
            continue
        ring = _ring_aus_linie(linie, geschlossen, material_links, feld, 0.0, D, schritt, toleranz)
        if ring is not None:
            letzte.append(_genau(ring, genaue, schritt) if geschlossen else ring)
    feld.frei[:] = frei_vorher  # gefahren und gemerkt wird jetzt, der Reihe nach
    if erster is None:
        ablauf.hinab_im_freien((mx, my))  # vorgebohrt: senkrecht ins Loch
    else:
        # Geschlossen: die Rampe rundum, eine Helix – ihre Mitte ist die Stelle fürs Vorbohren.
        ablauf.eintauch_ort = (mx, my)
        try:
            ablauf.ring(erster, kennung="morph helix")
        finally:
            ablauf.eintauch_ort = None
    if letzte:
        stufen.append(letzte)
    einzeln = all(len(stufe) == 1 and stufe[0].geschlossen for stufe in stufen)
    if einzeln and len(stufen) >= 2:
        # Eine Spirale vom Kreis der Helix bis vor die Wand, der Ring an der Wand schließt an.
        ringe = [stufe[0] for stufe in stufen]
        vorher = ablauf.st.ringe
        zug = _spirale(ringe, 2.0 * r, schritt)
        if len(zug) >= 2:
            segmente = _segmente_aus(zug, False)
            spirale = _Ring(segmente, kb._abtasten(segmente, schritt, False), False)
            ablauf.ring(spirale, kennung="morph")
        ablauf.ring(ringe[-1], kennung="morph wand")
        ablauf.st.ringe = vorher + len(ringe)  # die Umläufe der Spirale zählen als Ringe
        return
    for nummer, stufe in enumerate(stufen):
        _naechster_zuerst(ablauf, list(stufe), False, f"morph {nummer}")


class _Naehe:
    """Je Punkt: liegt eine der `stellen` (n, 2) höchstens `bereich` entfernt? Die Stellen liegen
    nach Kacheln sortiert, ein wenig breiter als `bereich` – was so nah liegt, liegt in der Kachel
    des Punkts oder in einer der acht darum. Dieselbe Rechnung je Paar wie jeder gegen jeden, also
    dieselbe Antwort; nur ohne dessen Feld aus allen Punkten mal allen Stellen: An einer Platte
    300 × 200 (Räumen, die Last engt die Ringe ein) kostete das 28 von 62 s und 600 MB."""

    def __init__(self, stellen, bereich):
        self.bereich = float(bereich)
        self.breite = self.bereich * (1.0 + 1e-9) + 1e-9
        self.kacheln = {}
        orte = np.floor(stellen / self.breite)
        for ort in np.unique(orte, axis=0):
            hier = np.flatnonzero((orte == ort).all(axis=1))
            self.kacheln[tuple(ort.tolist())] = stellen[hier]

    def __call__(self, x, y):
        nah = np.zeros(len(x), dtype=bool)
        if not len(x):
            return nah
        orte = np.floor(np.column_stack((x, y)) / self.breite)
        # Die Punkte einer Bahn liegen der Reihe nach: Stücke in derselben Kachel.
        ab = np.flatnonzero(np.r_[True, (orte[1:] != orte[:-1]).any(axis=1)])
        for von, bis in zip(ab.tolist(), [*ab[1:].tolist(), len(orte)], strict=True):
            kx, ky = orte[von].tolist()
            for i in (kx, kx - 1.0, kx + 1.0):
                for j in (ky, ky - 1.0, ky + 1.0):
                    dort = self.kacheln.get((i, j))
                    if dort is None:
                        continue
                    for teil in range(0, len(dort), NAEHE_STUECK):
                        offen = von + np.flatnonzero(~nah[von:bis])
                        if not len(offen):
                            break
                        stueck = dort[teil : teil + NAEHE_STUECK]
                        weg = np.hypot(
                            x[offen, None] - stueck[None, :, 0], y[offen, None] - stueck[None, :, 1]
                        )
                        nah[offen] = (weg <= self.bereich).any(axis=1)
        return nah


def _teilstuecke(ablauf, feld, w, D, material_links, schritt, toleranz, j, nahe_stellen):
    """Vor dem Ring auf Höhe j · ae: zwischen ihm und dem davor (j + 1) die Linien bei
    (j + k ÷ teilung) · ae – nur die Stücke nahe den Stellen, an denen die Last den Rahmen sprengte
    (`nahe_stellen`, eine _Naehe zu w.verdichten: innerhalb zwei Radien und LAST_FENSTER), mit 3 mm
    Rand. Der Ring danach nimmt dort nur noch, was zwischen dem letzten Teilstück und ihm steht
    (Manuel, 2026-10-04: „wenn es nur ein kurzes Stück ist nur diesen einen Bereich neu
    aufteilen“)."""
    ae = w.zeilenabstand
    breit = max(1, int(round(3.0 / schritt)))
    for k in range(w.teilung - 1, 0, -1):
        niveau = (j + k / w.teilung) * ae
        ringe, nur = [], {}
        for punkte, geschlossen in _hoehenlinien(D, feld.xs, feld.ys, niveau):
            if len(punkte) < 2:
                continue
            ring = _ring_aus_linie(
                punkte, geschlossen, material_links, feld, niveau, D, schritt, toleranz
            )
            if ring is None:
                continue
            nah = nahe_stellen(ring.proben.x, ring.proben.y)
            if not nah.any():
                continue
            nur[id(ring)] = verbreitert(nah, breit, geschlossen)
            ringe.append(ring)
        if ringe:
            _naechster_zuerst(ablauf, ringe, True, f"feld {j}+{k}/{w.teilung}", nur)


def _ringe_um_inseln(ablauf, feld, w, D, material_links, schritt, toleranz, nur_rest, genaue=()):
    """Die Ringe des Feldes D (Abstand zum Gesperrten) von außen nach innen bis ans Gesperrte –
    alle, oder mit `nur_rest` nur die Stücke, unter deren Stirn noch etwas steht (nach den
    Ringen vom Rohteil her)."""
    if not np.isfinite(D).any() or D[np.isfinite(D)].max() <= 0:
        return
    ae = w.zeilenabstand
    gueltig = feld.beruehrt & feld.im_raster(*np.meshgrid(feld.xs, feld.ys, indexing="ij"))
    if nur_rest:
        # Auch das Band an der Wand, wo die Mitte nicht hin darf, die Stirn aber hinreicht: Enden
        # die Ringe davor (die Ringe vom Rohteil her, um die Insel gemessen), fehlt sonst der
        # letzte Ring an der Wand (P-2026-10-01-49).
        rest = gueltig & ~feld.frei & (D + feld.r >= 0)
        if not rest.any():
            return
        hoechste = max(float(D[rest].max()), 0.0)
    else:
        drin = gueltig & (D >= 0)
        if not drin.any():
            return
        hoechste = float(D[drin].max())
    nahe_stellen = None
    if w.verdichten and w.teilung > 1 and not nur_rest:
        stellen = np.asarray(w.verdichten, dtype=float).reshape(-1, 2)
        nahe_stellen = _Naehe(stellen, 2.0 * float(feld.r) + LAST_FENSTER)
    j = int(math.ceil(hoechste / ae))
    while j >= 0:
        if nahe_stellen is not None and j * ae < hoechste:
            _teilstuecke(ablauf, feld, w, D, material_links, schritt, toleranz, j, nahe_stellen)
        niveau = j * ae
        if j == 0 and feld.grenze is not None:
            # Die Ringe an der Wand: aus der genauen Grenze, schon nachgerechnet.
            linien = [(None, ring) for ring in feld.grenze.ringe]
        else:
            linien = _hoehenlinien(D, feld.xs, feld.ys, niveau)
        ringe = []
        nur = {}
        for punkte, geschlossen in linien:
            if punkte is None:
                ring = geschlossen
            else:
                if len(punkte) < 2:
                    continue
                laenge = float(np.sum(np.hypot(*np.diff(punkte, axis=0).T)))
                if geschlossen and laenge < 2 * math.pi * ae:
                    continue  # winzig: der nächste Ring deckt es ab
                ring = _ring_des_feldes(
                    punkte, geschlossen, material_links, feld, niveau, D, schritt, toleranz
                )
            if ring is None:
                continue
            geschlossen = ring.geschlossen
            if j == 0 and geschlossen:
                genauer = _genau(ring, genaue, schritt, ablauf.nachpruefen)
                if genauer is not ring and genauer.tasche:
                    # An der Wand einer Tasche nach dem Ring aus dem Raster: Er liegt eine Zelle
                    # weiter innen – der Schritt zum genauen bliebe sonst größer als ae, und
                    # jede Lage bekäme eine Rampe mehr.
                    ringe.append(ring)
                ring = genauer  # um die Insel: der genaue Versatz statt des Rasters
            if nur_rest:
                noetig = feld.ungeschnitten(ring.proben.x, ring.proben.y) > 1e-6
                if not noetig.any():
                    continue
                # Ein Stück rundherum (3 mm), damit kein Lauf an einer Zelle endet.
                breit = max(1, int(round(3.0 / schritt)))
                nur[id(ring)] = verbreitert(noetig, breit, True)
            ringe.append(ring)
        _naechster_zuerst(ablauf, ringe, True, f"feld {j}", nur if nur_rest else None)
        j -= 1
