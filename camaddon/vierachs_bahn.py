# SPDX-License-Identifier: LGPL-2.1-or-later
"""Bahnen für die 4-Achs-Bearbeitung: rundum schruppen und rundum schlichten
(Spezifikation W-003, Abschnitt 9, Stufen V3b und V5b).

„Rundum schruppen“ nimmt die Stange in Lagen ab, bis aufs Schlichtaufmaß:
Lage k liegt auf dem Radius R_Stange − k · ap. Je Lage läuft eine Spirale mit
der Steigung „Vorschub je Umdrehung“ von vorne – der Fräser ganz vor der
Stange – bis vor das Futter; die Spitze folgt dem höheren von Lage und
Hüllfläche plus Aufmaß (vierachs_huelle, mit dem Radius R + Aufmaß). Danach
geht es radial hinaus und im Eilgang nach vorne zur nächsten Lage.

- Wo die Stirn das Teil nicht trifft, schneidet die Lage.
- Hinten läuft die Spirale über das Teil hinaus: Die Mitte des Fräsers kommt den Überlauf
  hinter das Teil und fährt dort das Profil des Teilendes gerade weiter – die Kante hinten
  wird fertig, und das Stechschwert trifft beim Abstechen auf ein gerades Stück statt auf eine
  Schräge, an der es verläuft (Manuel, 2026-10-03: „nach dem Teil einfach noch die
  Abstechlänge als gerades Stück weiter“). Vorschlag: Abstechbreite + UEBERLAUF_ZUGABE; bis
  P-2026-10-03-08 Fräserradius + 0,5 (Manuel, 2026-09-29: „mindestens mal 6.5 drüber
  fahren“) – mit dem geraden Stück ist die Kante schon fertig, sobald die Mitte das Teilende
  erreicht; mehr Überlauf nähme hinten nur Material weg, das das Teil hält. Der Rand des Fräsers
  bleibt aber immer den Abstand zum Futter vor der Spannfläche; wie weit die
  Stange dafür herausragen muss, rechnet der Assistent (vierachs_rohteil).
- Die Spitze folgt der Hüllfläche auch über die Drehmitte hinaus (r < 0: der Fräser
  kreuzt die Achse – auf der Drehmaschine ein X unter null). Bis P-2026-10-03-07 blieb sie
  einen Fräserradius von der Achse weg; an Manuels Teil, das neben der Achse liegt, blieb
  dadurch ein Kern Ø 2 R stehen, und eine Fläche unter der Mitte bekam eine Wulst
  („Hubbel“). `r_tiefste` begrenzt es, wenn eine Maschine nicht über die Mitte kann.
- Ein Fräser mit runder Stirn (Kugel, Torus) rechnet mit seiner Form (fraeserform) –
  genau, wie beim Schlichten; bis dahin wie ein Schaftfräser gleichen Durchmessers, was auf
  schrägen Flächen bis 0,6 R stehen ließ.
- Liegen Punkte auf einer Geraden in (a, r, φ) – eine Lage ohne Teil darunter
  –, bleiben nur ihre Enden und alle HOECHSTENS_GRAD einer.
- Wie viele Lagen es braucht, sagt der tiefste Punkt über dem Teil; vor dem
  Teil (Planaufmaß) schneidet jede Lage nur so tief wie sie selbst.

„Rundum schlichten“ fährt eine Spirale mit der Schrittweite als Steigung, die
Spitze auf der Hüllfläche des Schlichtfräsers mit seiner Form (fraeserform) plus
Aufmaß – genau an den Stellen der Spirale gerechnet (vierachs_huelle.je_winkel),
alle SCHRITT_PHI_SCHLICHTEN Grad ein Punkt. Wo die Bahn sich zwischen zwei
Punkten nach außen wölbt, hebt sie sich um den Sehnenfehler; gerade Stücke fasst
sie zusammen, solange die Bahn höchstens BAHN_TOLERANZ über den Punkten bleibt
und nie darunter. Vor und hinter dem Teil bleibt die Spitze auf der Tiefe seines
Endes, wie beim Schruppen. Was das Schruppen stehen ließ (vierachs_schlichten.rest_nach),
nimmt sie in einem Zug – eine Spirale von vorne nach hinten; Schlichtbahn.rest_ueber sagt,
wie viel das höchstens ist (Manuel, 2026-10-03; bis P-2026-10-03-17 fuhr sie dort vorher in
Stufen).

„Linien längs“ (V4c, Muster LINIEN) schlichtet statt mit der Spirale in Linien längs der
Achse bei festem Winkel: für Flächen, die nicht rundum gehen – eine Abflachung, eine Nut, eine
Nocke – mit dem Kugel- oder Torusfräser. Die Linien liegen rundum gleich weit auseinander,
höchstens Schrittweite ÷ größter Radius (so bleibt zwischen zweien nicht mehr stehen als
zwischen zwei Umdrehungen der Spirale), und laufen gegenläufig: Am Ende einer Linie dreht die
Rundachse in der Tiefe zur nächsten weiter, wo die dort auch fräst – sonst hebt der Fräser ab.
Mit gewählten Flächen nur die Linien und Stücke über dem Bereich.

Mit gewählten Flächen (Stufe V4, vierachs_flaechen) fräsen beide nur im Bereich, in dem
der Fräser eine von ihnen berührt; gerechnet wird weiter gegen das ganze Teil. Dazwischen hebt
er über die Stange ab und fährt im Eilgang weiter (Manuel, 2026-09-30: „je nach Rohteil
abheben und irgendwo wieder einsetzen, so dass er nicht kaputt geht“). Wieder hinein geht es
im Eilgang bis knapp über das, was dort noch steht, dann:

- beim Schruppen senkrecht mit dem Eintauchvorschub, wo die Umdrehung davor an derselben
  Stelle schon gefräst hat – die Mitte des Fräsers steht dann über Freiem, er taucht nur mit
  dem Rand ein –, sonst über eine Rampe mit dem Eintauchwinkel längs der Bahn, hin und her,
  bis er unten ist, und auf der Bahn zurück zum Anfang. Jede Lage fährt dieselben Stellen wie
  die davor; so steht über jeder Stelle höchstens noch die Tiefe der Lage davor.
- beim Schlichten senkrecht mit dem Eintauchvorschub: Dort steht nur das Aufmaß.

Gerechnet wird in Rundachs-Koordinaten (a, r, φ) wie in vierachs_huelle.
befehle() macht daraus Path-Befehle: X, Y und Z der Spitze im Rahmen der
Maschine – die Rundachse dreht das Teil darunter, so zeigt FreeCAD die Bahn –,
die Rundachse mit ihrem Buchstaben und der Vorschub nach G93.

Im Freien schnell (Manuel, 2026-10-05: eine Scheibe Ø 40 in der Stange Ø 40 – „er bearbeitet
beim Schruppen auch die Ø 40 und beim Schlichten auch“; „nicht pauschalisieren“): Je Punkt wird
gerechnet, ob dort noch Material steht – beim Schruppen in der Spirale, ob die Hüllfläche unter
der Stange liegt; beim Schlichten in der Spirale, ob der Rest nach dem Schruppen (ohne Schruppen:
die Stange) irgendwo unter dem Fräser über die Bahn reicht (_nicht_tiefer). Wo
nicht, ist das Stück frei (Punkt.frei, _frei): zusammen mindestens freiwege.MINDEST mm lang, bis
freiwege.VORLAUF mm vor dem nächsten Material – befehle() schreibt dort den Freivorschub der
Maschine. Die Bahn bleibt, wo sie ist; nur schneller.

Eilgang mit Abstand (B-038, für alle 4-Achs-Bahnen; Manuel: ein Eilgang nie im oder dicht am
Material, im Freien schnell): Die sichere Höhe liegt den Sicherheitsabstand über der Stange UND
über allem, was im Netz steht (sicher_radius, mit_netz_hoehe) – mit Reitstock über dem Schutz vor
ihr (reitstock.mit_schutz, Pinole r 17,5 plus Abstand zum Futter). An der Stange Ø 40 lag sie bis
0.379 auf r 22, der Schutz auf r 22,5: Die Eilgänge vor der Stirn fuhren durch ihn. Am Ende prüft
eilgaenge_sichern jeden Eilgang gegen das Teil mit dem Schutz (eilgang_tiefst: der Fräser um den
Sicherheitsabstand größer): Ein zu tiefer hinab fährt den Rest im Vorschub, einer quer hebt vorher
ab – „Plan indexiert“ und „Rundum entgraten“ nutzen dieselbe Prüfung.

Läuft ohne Oberfläche.
"""

import bisect
import functools
import math
from dataclasses import dataclass, replace

import numpy as np

from . import fraeserform as ff
from . import spindel as sp
from . import uhren
from . import vierachs_flaechen as vf
from . import vierachs_huelle as vh
from . import vierachs_quer as vq
from .sprache import tr

SICHERHEIT = 2.0  # mm – so weit über und vor der Stange fährt der Fräser im Eilgang
# mm – so weit bleibt der Rand des Fräsers vor der Spannfläche (Vorschlag): deutlich mehr
# als der Warnabstand der Kollisionsprüfung (1 mm).
ABSTAND_FUTTER = 5.0
UEBERLAUF_ZUGABE = 0.5  # mm – Überlauf = Abstechbreite + das
ABSTECHBREITE = 3.0  # mm – wie vierachs_rohteil.ABSTECHBREITE, ohne Job
RAND = 0.005  # mm – zum Aufmaß dazu, für Rundungen im Raster
GLEICH = 1e-9  # mm – so wenig Unterschied gilt als derselbe Radius
LEER = 1e-3  # mm – so knapp über dem Material gilt eine Stelle als frei (nichts weg)
# Beim Schruppen frei auch, wo die Lagen davor schon alles genommen haben (P-2026-10-12-150): so
# weit um die Stirn herum muss es im Rest (restmaterial.Stange, Lage für Lage nachgefahren) leer
# sein – wie freiwege.RAND im Quader.
FREI_RAND = 1.0  # mm
# So hoch darf der Rest dort über der Spitze stehen und es gilt doch als leer: Wo der Fräser an
# einer Flanke anliegt, liegt der Rest genau auf seiner Stirn – im Raster der Stange (0,5 mm × 1°)
# um Hundertstel darüber oder darunter.
FREI_REST = 0.05  # mm
# Mit „Folgelagen nur, wo nötig“: Steht über einer Lage nur noch auf so viel des Umfangs Material
# (gemittelt über die Stellen längs, an denen etwas steht), fährt sie Zeilen in den Sektoren (wie
# mit gewählten Flächen, V4) statt der ganzen Spirale – an Manuels Ring (drei Segmente mit
# Schlitzen) kreisten die tiefen Lagen zu 70 … 80 % durch Luft (Auftrag 1, 2026-10-17: 100 → 15 km).
SEKTOREN_AB = 0.5
# Mit Flächen und der Querachse (Frage 12, Manuel 2026-10-11: „Spirale, Flächen überspringen …
# angehoben, Freivorschub“): Wo die Kugel nur noch Flächen berührte, die nicht gewählt sind (die
# „Plan indexiert“ fertig macht), fährt sie so viel höher im Freivorschub darüber – mehr als das
# Aufmaß des Schruppens und die Kämme (bis 0,7 mm), die an den Nachbarflächen noch stehen können.
UEBERSPRINGEN = 2.0  # mm
# So far from every surface the tool stays there, sideways too: Beside a shoulder that is not
# chosen the roughing allowance stands on the wall – only 2 mm higher, the ball ran through it at
# the free feed.
UEBERSPRINGEN_BESIDE = 1.0  # mm
UEBERSPRINGEN_GENAU = 0.01  # mm – so viel tiefer muss die gewählte Fläche liegen, damit sie es tut
# So tief bliebe ein Hindernis zwischen zwei Zeilen im Abstand g höchstens unentdeckt, wenn nur
# auf den Zeilen geprüft wird: g² ÷ (8 R). Mehr – ein großer Fräser mit großem ae – und auch
# dazwischen wird geprüft, ob der Weg von Zeile zu Zeile frei ist (_zwischen; P-2026-10-02-30:
# Ø 50 mit ae 35 schnitt beim Planfräsen auf Manuels Platte quer in den Zapfen).
ZWISCHEN_GENAU = 0.05  # mm
# So weit dreht die Rundachse höchstens in einem Satz: FreeCAD 1.1.3 zeigt einen Satz
# über mehrere Umdrehungen als Gerade (PathSegmentWalker rechnet den Winkel modulo 360°).
HOECHSTENS_GRAD = 90.0
# mm – while roughing in rows, so far from the front end of a piece its first row may lie at most
# (_uebersehene): One row then serves several angles where that end runs obliquely. A row at every
# grid step left no less standing and took 8 % more time.
FRONT_OPEN = 1.0
SCHRITT_PHI_SCHLICHTEN = 0.5  # Grad – so dicht liegen die Punkte der Schlichtspirale
VORLAUF_SCHLICHTEN = 1.0  # mm – so weit vor der Spitze des Teils beginnt die Schlichtspirale
# Mit der Querachse: Springt ψ zwischen zwei Punkten um mehr als so viele Winkelschritte, ist
# es eine Innenecke – das Werkzeug dreht dort um die ruhende Kugelmitte (_spirale_quer).
QUER_SPRUNG = 4
# Springt die Mitte der Kugel zwischen zwei Punkten des Plans mehr als so viel mal so weit, wie
# die Spirale je Schritt vorrückt, kommen Zwischenstellungen dazu – alle QUER_UEBERGANG mm.
QUER_SPRUNG_MITTE = 3.0
QUER_UEBERGANG = 0.05  # mm
QUER_UMGEBUNG = 3  # Schritte davor und danach
QUER_MEHR_LAGEN = 3  # so viele Lagen mehr als rundum höchstens beim Schruppen mit der Querachse
ATMEN_JE_PUNKTE = 2000  # befehle(): so oft darf das Fenster dazwischen neu zeichnen (uhren.atmen)
# Grad – so weit darf ein Sektor-Stück mit Y um die Mitte reichen (Schruppwerte.sektoren_y): Die
# Werkzeugachse bleibt parallel zum Strahl auf die Mitte, am Rand steht sie um so viel schräg zur
# Fläche; weiter teilt sich der Sektor, die Rundachse dreht dazwischen.
SEKTOR_Y_HALB = 45.0
# Grad – so breit darf jeder Sektor höchstens sein, damit die Lage Zeilen mit Y fährt (Schlitze,
# Segmente; am Ring 13 … 19°); ist einer breiter, fährt sie die Spirale.
SEKTOR_Y_BREIT = 120.0
QUER_PROBE = 0.25  # mm – so dicht prüft der Schritt quer zwischen zwei Y-Zeilen die Hüllfläche
# mm – so weit vor der Stirn der Stange steht die Flanke beim Eintauchen im Eilgang wenigstens,
# auch bei kleinerem Sicherheitsabstand (vor_der_stange)
VOR_STANGE = 0.5
# Beim Zusammenfassen mit der Querachse (_zusammen_quer): so weit darf die Kugelmitte zwischen
# zwei bleibenden Punkten nach innen (zum Teil) und seitlich (an eine andere Stelle derselben
# Bahn) von den ausgelassenen Punkten abweichen; nach außen BAHN_TOLERANZ.
# Die Normale wird über so viele Punkte zu jeder Seite geglättet (normale_quer): bei 0,5° je
# Punkt 8,5° – mehr als eine Facette des Netzes (5° bei R 5 mm).
QUER_GLATT = 8
QUER_INNEN = 0.0005  # mm
# Beim Schruppen hat die zusammengefasste Bahn Spiel: ein Zehntel des Aufmaßes, höchstens
# SCHRUPP_SPIEL_HOECHSTENS – so weit darf die Gerade zwischen zwei bleibenden Punkten beim
# Auswählen über und unter den ausgelassenen liegen; danach werden die bleibenden Punkte so
# weit angehoben, dass nichts ins Aufmaß schneidet (höchstens das Spiel bleibt mehr stehen).
# Die Hüllfläche folgt den Facetten des Netzes um Tausendstel; mit BAHN_TOLERANZ allein und
# ohne Spiel nach innen blieb davon in der letzten Lage alle 1–2° ein Satz (Manuel, 2026-10-09:
# „ein Grad … eine sehr große Zahl“). So reicht rundum ein Satz je HOECHSTENS_GRAD, und die
# Sätze werden von selbst kürzer, wo sich das Teil krümmt. Ohne Aufmaß gibt es kein Spiel.
SCHRUPP_SPIEL_ANTEIL = 0.1
SCHRUPP_SPIEL_HOECHSTENS = 0.05  # mm
QUER_SEITLICH = 0.5  # mm – fünf Punkte weit; längs rückt die Spirale dabei um Tausendstel
# … bei Schaft- und Torusfräsern (geprüft am Weg der Spitze): Seitlich verschoben läge die
# ebene Stirn in einer Kehle tiefer – so wenig nur.
QUER_SEITLICH_SPITZE = 0.02  # mm
# Steigt oder fällt die Spitze nach dem Umrechnen auf die Hüllfläche des Fräsers (vierachs_quer.
# stellungen) zwischen zwei Punkten um mehr als so viel (und mehr als QUER_SPRUNG_MITTE-mal so viel
# wie um sie herum), hebt sie erst längs der Werkzeugachse und dreht dann (_heben_vor_drehen).
QUER_HEBEN_AB = 0.25  # mm
# The last check of the finished path with the cross axis (vierachs_quer.keep_off): deeper than
# this below the envelope – which includes allowance and mesh tolerance – no move may go.
QUER_TIEFER = 0.004  # mm
PATH_STANDS = 1e-4  # mm – if the ball centre moves less, the path has no direction (_path_normal)
# Grad – so weit steht die Kugel mit der Querachse neben der Normalen, in Vorschubrichtung geneigt
# (ziehend): Sie schneidet nicht mit der Spitze (Manuel, 2026-10-04: „als Haken, der aber pauschal
# angehakt ist“) – wie das Anstellen beim 5-Achs-Schlichten (angestellt.WINKEL).
ANSTELLEN_QUER = 15.0
TOLERANZ_SCHLICHTEN = 0.005  # mm – so fein wird das Teil fürs Schlichten vernetzt
BAHN_TOLERANZ = 0.002  # mm – so weit darf die zusammengefasste Bahn über den Punkten liegen
# mm – while merging, the finishing path may pass this far below the points it leaves out; then the
# points that stay are raised by as much (_merged), so it never lies below one. The hull follows the
# facets of the mesh by ±0.0004 mm: Without this play a plain shaft kept a move every 1–2° (73000
# moves for a shaft with one step, now 1200).
FINISH_PLAY = 0.001
# mm – höchstens so viel hebt der Sehnenfehler einen Punkt: Er gilt für Rundungen; an einer
# Kante springt die Hüllfläche, dort dringt die Gerade kaum ein (längs, um Tausendstel).
SEHNE_HOECHSTENS = 0.02
# Wölbt sich die Hüllfläche zwischen zwei Punkten der Spirale um mehr als so viel nach außen,
# rechnet _verfeinert dort Zwischenpunkte – höchstens FEIN_HOECHSTENS je Schritt.
SEHNE_FEIN = 0.002  # mm
FEIN_HOECHSTENS = 32
FEIN_DURCHGAENGE = 3
FEIN_KLEINSTER = 1.0 / 256  # so fein (in Punkten der Spirale) teilt _verfeinert höchstens
# mm – so viel weiter als Fräser, Aufmaß und Vernetzung steht ein Ring vor der Wand (D-42)
RING_LUFT = 0.01
EINTAUCHWINKEL = 5.0  # Grad – so steil taucht die Rampe ein, wenn das Werkzeug nichts sagt
RAMPE_MINDESTENS = 0.5  # mm – ein kürzeres Stück hat keinen Platz für eine Rampe
# mm – steht die Spitze am Anfang einer Zeile höchstens so weit unter dem, was dort noch steht,
# geht es senkrecht hinein (Eintauchvorschub): Eine Rampe oder Helix für Hundertstel wäre ein
# Zickzack von Bruchteilen eines Millimeters (an einer Abflachung: 0,02 mm unter der Lage davor).
SENKRECHT_BIS = 0.1
RAMPE_HOECHSTENS = 200  # so oft läuft eine Rampe höchstens hin und her
# So viele Nachkommastellen behält FreeCAD von F, wenn es die Bahn im Dokument speichert.
F_STELLEN = 6
# Das Muster beim Schlichten (V4c): die Spirale, oder Linien längs der Achse bei festem Winkel.
SPIRALE = "spirale"
LINIEN = "linien"
WENDEL = "wendel"  # der Wendelnut nach (W-030, vierachs_wendel)
MUSTER = (SPIRALE, LINIEN, WENDEL)
SCHRITT_A_LINIEN = vh.SCHRITT_A  # mm – so dicht liegen die Punkte einer Linie längs


@dataclass(frozen=True)
class Schruppwerte:
    """Was das Schruppen braucht; Längen in mm, a längs der Stangenachse im Job."""

    fraeser_radius: float
    stange_radius: float
    zustellung: float  # ap: so tief je Lage, radial
    steigung: float  # so weit längs je Umdrehung der Spirale (ae)
    aufmass: float  # bleibt fürs Schlichten stehen
    a_stange_vorne: float  # das vordere Ende der Stange
    a_futter: float  # die Spannfläche: dahinter steckt die Stange im Futter
    sicherheit: float = SICHERHEIT
    ueberlauf: float = None  # so weit hinter das Teil (Mitte des Fräsers); None: Vorschlag
    abstand_futter: float = ABSTAND_FUTTER  # Rand des Fräsers bis zur Spannfläche
    # So weit reicht der Halter seitlich über die Werkzeugachse (halter.seitlich): Reicht er
    # weiter als der Fräser, gilt der Abstand zum Futter von seinem Rand.
    halter: float = 0.0
    # (a, Seite) der Wände des Teils quer zur Achse (vierachs_operation.waende): Vor jeder
    # hält die Spirale eine Umdrehung an – der Ringgang (D-42).
    waende: tuple = ()
    # Wo die Mitte des Fräsers fräst (vierachs_flaechen.Bereich, V4); None: überall – rundum.
    bereich: object = None
    eintauchwinkel: float = EINTAUCHWINKEL  # Grad, für die Rampe ins Material
    # Die Spirale im Gleichlauf für M3 (spindel.fuer_m3): False – andersherum (M4, Gegenlauf).
    gleichlauf: bool = True
    # Mit gewählten Flächen die Zeilen nur im Gleichlauf: jede für sich, dazwischen abheben
    # (P-2026-10-02-26); sonst hin und her.
    nur_gleichlauf: bool = False
    # Die Form des Fräsers (fraeserform.Form); None oder eben: die Scheibe mit fraeser_radius.
    form: object = None
    # So nah darf die Spitze der Achse kommen – negativ: darüber hinaus (P-2026-10-03-07).
    r_tiefste: float = -math.inf
    # Die Spirale mit der Querachse (V5e, P-2026-10-03-23): je Punkt die Werkzeugachse längs der
    # Normalen – auf einer ebenen Fläche hält die Rundachse, die Querachse fährt die Gerade; je
    # Lage höchstens die Zustellung unter die Stange (vierachs_quer.lagen_grenze).
    querachse: bool = False
    # Mit der Querachse: C dreht nie gegen die Spirale zurück (_stetig) – wie beim Schlichten
    # (Manuel, 2026-10-11, Frage 11: „wens ruhiger wird ists gut“; P-2026-10-11-47).
    stetig: bool = False
    # Eine Lage nur so weit, wie die davor noch über der Hüllfläche blieb (P-2026-10-11-57, ohne
    # Querachse -58) – sonst fährt sie dieselbe Fläche noch einmal ab.
    nur_noetig: bool = False
    # Was über der Schneide sitzt: ((Radius, ab der Spitze), …) – der Schaft ab der Auskragung N,
    # der Halter ab dem, was aus ihm herausschaut. Die Spitze darf nur so tief, dass keins davon
    # ins Teil kommt (Manuels Ring, 2026-10-12: durch die Schlitze 52 mm tief mit N 19 – der
    # Halter stand im Teil). Leer: nur die Schneide.
    oben: tuple = ()
    # Mit der Querachse und „nur nötig“: Steht über einer Lage nur noch in Sektoren etwas (ein
    # Ring mit Schlitzen), fährt sie dort Zeilen mit der Querachse bei stehender Rundachse –
    # die Werkzeugachse parallel zum Strahl auf die Mitte des Sektors, Y quer über seine Breite,
    # Zeilen längs der Stange (W-026; Manuel, 2026-10-17: „segmente, wo die y achse hinkommt, dann
    # wegfährt und die c achse dreht … man [kann] die c achse sperren und muss nicht den riemen
    # stressen“). Sonst die Spirale mit der Querachse auch dort.
    sektoren_y: bool = False
    # Ist ein Sektor in einer Lage eine Gasse (Wand links und rechts, vorn offen – ein Schlitz),
    # fährt er als offene Nut in Wellen statt in Zeilen (_sektor_nut; Manuel, 2026-10-18: „Wellen,
    # als Haken vorbelegt“).
    sektor_wellen: bool = True
    # So weit fährt die Querachse von der Mitte aus (mm, ± – nach stirnseite.y_nutzen); reicht sie
    # nicht über einen Sektor, teilt er sich: ein C-Schritt dazwischen. inf: unbegrenzt.
    y_weg: float = math.inf
    # Die Wendelnut (vierachs_wendel.Wendel): bis zum Außenradius des Teils wie sonst, darunter
    # in Lagen der Nut nach (W-030, _schruppen_wendel); None: wie sonst.
    wendel: object = None
    # Wird über der Schneide nichts schmaler (kein Hals, kein Lollipop – vierachs_operation.
    # hinauf_frei), fährt der Fräser längs seiner Achse hinauf im Freivorschub (_hinauf_frei).
    hinauf_frei: bool = False
    # So hoch steht das Netz über der Achse, wo es höher ist als die Stange (mm; mit_netz_hoehe):
    # mit Reitstock der Schutz vor ihr – die sichere Höhe liegt auch darüber (sicher_radius);
    # 0: nirgends höher.
    netz_hoehe: float = 0.0


@dataclass(frozen=True)
class Schlichtwerte:
    """Was das Schlichten braucht; Längen in mm, a längs der Stangenachse im Job."""

    form: object  # fraeserform.Form des Schlichtfräsers
    stange_radius: float
    schrittweite: float  # so weit längs je Umdrehung der Spirale
    aufmass: float  # bleibt stehen (0: fertig)
    a_stange_vorne: float
    a_futter: float
    sicherheit: float = SICHERHEIT
    ueberlauf: float = None  # so weit hinter das Teil (Mitte des Fräsers); None: Vorschlag
    abstand_futter: float = ABSTAND_FUTTER
    halter: float = 0.0  # wie bei Schruppwerte
    waende: tuple = ()  # wie bei Schruppwerte
    # Der Rest nach dem Schruppen: (a, φ in rad, r) wie restmaterial.Stange; None: kein Schutz.
    rest: tuple = None
    r_tiefste: float = -math.inf  # wie bei Schruppwerte
    bereich: object = None  # wie bei Schruppwerte
    muster: str = SPIRALE  # SPIRALE oder LINIEN (Linien längs, V4c)
    gleichlauf: bool = True  # wie bei Schruppwerte
    nur_gleichlauf: bool = False  # Linien längs jede für sich im Gleichlauf (P-2026-10-02-28)
    # Die Spirale mit der Querachse (V5e, Manuels Y-Gedanke): Die Werkzeugachse steht an
    # jedem Punkt längs der Normalen der Hüllfläche – auf einer ebenen Fläche hält die
    # Rundachse, die Querachse (bei C das Y) fährt die Gerade. Nur mit dem Kugelfräser.
    querachse: bool = False
    # Grad – mit der Querachse steht die Kugel so weit neben der Normalen, in Vorschubrichtung
    # geneigt (ANSTELLEN_QUER); 0: auf der Normalen, sie schneidet mit der Spitze.
    anstellen: float = 0.0
    # Mit der Querachse: C dreht nie gegen die Spirale zurück (_stetig) – die Werkzeugachse steht
    # nur so weit auf der Normalen, wie C dabei weiterdreht (P-2026-10-11-37).
    stetig: bool = False
    # Das Netz nur der gewählten Flächen (vierachs_huelle.vernetze): Mit `bereich` und der
    # Querachse fährt die Spirale dann rundum und hebt über den übrigen ab (UEBERSPRINGEN) statt
    # Zeilen ohne Y zu fahren (Frage 12, P-2026-10-11-86).
    flaechen_netz: object = None
    # (von, bis): a der Spitze – nur dieses Stück längs (das Vorschlichten nur, wo die Kugel nach
    # dem Schruppen viel nähme, W-031; Manuel, 2026-10-12: „nur die Bereiche, wo die Kugel viel
    # nähme“); None: das ganze Teil.
    laengs_bereich: tuple = None
    # Die Wendelnut (vierachs_wendel.Wendel) für das Muster WENDEL.
    wendel: object = None
    # (k, n): nur den k-ten von n Blöcken der Bahnen der Wendel (die Vorschau verteilt selbst).
    wendel_teil: tuple = None
    hinauf_frei: bool = False  # wie bei Schruppwerte
    netz_hoehe: float = 0.0  # wie bei Schruppwerte


@dataclass
class Schlichtbahn:
    """Ergebnis von schlichten()."""

    punkte: list  # [Punkt], der erste ist der Start (Eilgang, vor der Stange)
    umdrehungen: float
    r_min: float  # so nah kommt die Spitze der Achse (mm)
    kammhoehe: float  # so hoch bleibt zwischen zwei Bahnen stehen (auf ebener Fläche, mm)
    hinten_frei: float = 0.0  # so viel vom hinteren Ende des Teils erreicht der Fräser nicht
    # So viel steht nach dem Schruppen höchstens über der Bahn (mm; 0 ohne Rest): das nimmt
    # Schlichten in einem Zug – Aufmaß des Schruppens, seine Rillen und was sein Fräser nicht
    # erreicht hat (Manuel, 2026-10-03: „einfach spiralisiert, mit einer seitlichen Zustellung
    # von der Angabe“; bis P-2026-10-03-17 fuhr es dort vorher in Stufen).
    rest_ueber: float = 0.0
    linien: int = 0  # Linien längs (Muster LINIEN): so viele Linien hat die Bahn
    wendel_bahnen: int = 0  # der Wendel nach (Muster WENDEL): so viele Bahnen
    querachse: bool = False  # die Spirale fährt mit der Querachse (Schlichtwerte.querachse)


def schrupp_spiel(aufmass):
    """So weit (mm) darf die zusammengefasste Schruppbahn vom Raster abweichen: ein Zehntel des
    Aufmaßes `aufmass`, höchstens SCHRUPP_SPIEL_HOECHSTENS; 0 ohne Aufmaß."""
    return min(SCHRUPP_SPIEL_HOECHSTENS, max(0.0, float(aufmass)) * SCHRUPP_SPIEL_ANTEIL)


def _gehoben(r, bleibt, t=None):
    """Je bleibendem Punkt (Stellen `bleibt` in `r`) sein Radius, so weit angehoben, dass die
    Gerade zu den bleibenden Nachbarn über jedem ausgelassenen Punkt liegt – um das, was
    _zusammengefasst mit `innen` darunter ließ (höchstens das Spiel; 0, wo nichts darunter lag).
    `t` wie dort: a und φ sind dann linear in t."""
    r = np.asarray(r, dtype=float)
    stelle = np.arange(len(r), dtype=float) if t is None else np.asarray(t, dtype=float)
    hebung = np.zeros(len(bleibt))
    for k in range(len(bleibt) - 1):
        i, j = bleibt[k], bleibt[k + 1]
        if j <= i + 1:
            continue
        zwischen = np.arange(i + 1, j)
        anteil = (stelle[zwischen] - stelle[i]) / max(stelle[j] - stelle[i], 1e-12)
        fehlt = float(np.max(r[zwischen] - (r[i] + anteil * (r[j] - r[i]))))
        if fehlt > 0.0:
            hebung[k] = max(hebung[k], fehlt)
            hebung[k + 1] = max(hebung[k + 1], fehlt)
    return (r[list(bleibt)] + hebung).tolist()


def _merged(r, hoechstens, fest=(), t=None):
    """The points of a finishing path that stay: [(index, radius)] – merged with FINISH_PLAY and
    raised again (_gehoben), so the line between them lies above every point left out, at most
    BAHN_TOLERANZ + FINISH_PLAY. Arguments as in _zusammengefasst."""
    bleibt = _zusammengefasst(r, BAHN_TOLERANZ, hoechstens, fest, t, innen=FINISH_PLAY)
    return list(zip(bleibt, _gehoben(r, bleibt, t), strict=True))


def rillenhoehe(fraeser_radius, eckradius, steigung):
    """So hoch bleiben Rillen zwischen zwei Bahnen der Spirale stehen, wenn die Stirn des
    Fräsers mit `eckradius` gerundet ist (beim Kugelfräser: sein Radius), in mm. Die
    Hüllfläche rechnet mit der Stirn als flacher Scheibe – das Teil bleibt sicher, an den
    Rundungen bleibt mehr stehen: in der Mitte zwischen zwei Bahnen am meisten."""
    seitlich = steigung / 2 - (fraeser_radius - eckradius)
    if eckradius <= 0 or seitlich <= 0:
        return 0.0
    seitlich = min(seitlich, eckradius)
    return eckradius - math.sqrt(eckradius * eckradius - seitlich * seitlich)


def ueberlauf_vorschlag(_fraeser_radius=0.0, abstechbreite=ABSTECHBREITE):
    """Der Überlauf hinter dem Teil: das gerade Stück fürs Abstechen, Abstechbreite +
    UEBERLAUF_ZUGABE – gleich für jeden Fräser (bis P-2026-10-03-08: Radius + 0,5)."""
    return abstechbreite + UEBERLAUF_ZUGABE


def _ende(teil_hinten, ueberlauf, radius, w):
    """Bis wohin die Mitte des Fräsers längs fährt (a): den Überlauf hinter das Teil, aber
    nicht näher ans Futter, als Fräser oder Halter (der weiter reicht) mit Abstand erlauben."""
    return max(teil_hinten - ueberlauf, w.a_futter + max(radius, w.halter) + w.abstand_futter)


def _kein_platz(radius, w):
    """Der Satz, wenn zwischen Futter und Teil kein Platz ist – mit dem Halter, wenn er es
    ist, der weiter reicht."""
    if w.halter > radius:
        return tr("vb.fehler.platz_halter")
    return tr("vb.fehler.platz")


def _ringe(waende, abstand, a_von, a_bis, ende=False):
    """Wo die Spirale eine Umdrehung anhält (Ringgang, D-42): vor jeder Wand (a, Seite) so
    weit, dass der Fräser sie berührt – `abstand` (Radius plus Aufmaß) zu der Seite hin, zu
    der sie schaut; nur zwischen a_von und a_bis, von vorn nach hinten, jede Stelle einmal.
    Mit `ende` auch am Ende (a_von): Dort hört die Spirale sonst mitten in der Umdrehung auf,
    und das gerade Stück zum Abstechen (P-2026-10-03-08) wäre ein Schraubenstück mit der
    Steigung der Spirale; mit dem Ring ist das Ende rund (P-2026-10-03-17)."""
    stellen = {round(a + seite * abstand, 6) for a, seite in waende}
    ringe = sorted((s for s in stellen if a_von < s < a_bis), reverse=True)
    return ringe + [a_von] if ende else ringe


def _mit_ringen(a, ringe, je_umdrehung):
    """Die Spirale `a` (je Punkt, fallend) mit einem Ring je Stelle in `ringe`:
    (a, Winkelschritte, Herkunft). Ein Ring sind je_umdrehung Punkte bei festem a; danach läuft
    die Spirale eine Umdrehung später weiter. Herkunft: die Nummer des Punkts der Spirale,
    beim Ring −1 − seine Nummer."""
    k = np.arange(len(a))
    teile_a, teile_k, teile_h = [], [], []
    versatz = 0
    anfang = 0
    for nummer, stelle in enumerate(ringe):
        i = int(np.searchsorted(-a, -stelle, side="left"))  # der erste Punkt mit a <= stelle
        if stelle <= a[-1] + GLEICH:  # der Ring am Ende: nach dem letzten Punkt
            i = len(a)
        k_ring = k[i] if i < len(a) else k[-1] + 1
        teile_a += [a[anfang:i], np.full(je_umdrehung, stelle)]
        teile_k += [k[anfang:i] + versatz, k_ring + versatz + np.arange(je_umdrehung)]
        teile_h += [k[anfang:i], np.full(je_umdrehung, -1 - nummer)]
        versatz += je_umdrehung
        anfang = i
    teile_a.append(a[anfang:])
    teile_k.append(k[anfang:] + versatz)
    teile_h.append(k[anfang:])
    return np.concatenate(teile_a), np.concatenate(teile_k), np.concatenate(teile_h)


def _ring_radien(r, herkunft, schritte, ring_r, je_umdrehung):
    """Die Radien der Spirale mit Ringen (_mit_ringen): je Ring seine Zeile
    `ring_r[nummer]` (je Winkel) an seinen Punkten, sonst `r` – je Punkt der Spirale mit
    Ringen, oder (so lang wie `herkunft` nicht) je Punkt der Spirale ohne sie."""
    ergebnis = np.array(r, dtype=float)
    if len(ergebnis) != len(herkunft):
        ergebnis = np.empty(len(herkunft))
        spirale = herkunft >= 0
        ergebnis[spirale] = np.asarray(r)[herkunft[spirale]]
    for nummer, zeile in enumerate(ring_r):
        drin = herkunft == -1 - nummer
        ergebnis[drin] = zeile[schritte[drin] % je_umdrehung]
    return ergebnis


@dataclass(frozen=True)
class Punkt:
    """Ein Punkt der Bahn: Stelle längs, Radius der Spitze, Winkel (Grad, fortlaufend);
    `eintauchen`: hierher mit dem Eintauchvorschub (senkrecht ins Material). `q`: der Versatz
    der Spitze quer zur Werkzeugachse (mm, bei C das Y) – 0 bei den Rundum-Bahnen, deren
    Spitze auf dem Strahl von der Achse steht; „Plan indexiert“ (vierachs_planbahn) fährt
    damit Zeilen über eine ebene Fläche. Der Radius ist dann die Höhe der Spitze längs der
    Werkzeugachse, der Winkel der der Rundachse."""

    eilgang: bool
    a: float
    r: float
    phi: float
    eintauchen: bool = False
    q: float = 0.0
    anteil: float = 1.0  # so viel vom Vorschub (die Nut in voller Breite: weniger)
    frei: bool = False  # hierher durchs Freie: mit dem Freivorschub (_frei)


@dataclass
class Bahn:
    """Ergebnis von schruppen()."""

    punkte: list  # [Punkt], der erste ist der Start (Eilgang, vor der Stange)
    lagen: int
    r_min: float  # so nah kommt die Spitze der Achse (mm)
    hinten_frei: float = 0.0  # so viel vom hinteren Ende des Teils erreicht der Fräser nicht
    # Hält der Halter die Spitze höher als die Schneide allein (Schruppwerte.oben): (heraus,
    # mindestens, a von, a bis) – so weit schaut das Werkzeug heraus, so weit müsste es, dort
    # längs. Leer, wo er nichts ausmacht (P-2026-10-16-33: seit P-2026-10-12-170 weicht die Bahn
    # dem Halter aus, und „Halter stößt an … länger ausspannen“ kam nicht mehr).
    anstoss: tuple = ()
    wendel_bahnen: int = 0  # davon der Wendelnut nach (Schruppwerte.wendel): so viele Bahnen
    # Alles, was sie wegnimmt, liegt nur in einer Scheibe vor einer Stirnfläche
    # (vierachs_flaechen.nur_vor_stirn) – keine Arbeit für den radialen Fräser.
    vor_stirn: bool = False
    # Sie nimmt gar nichts weg (vierachs_flaechen.rundum_nichts): kein Punkt im Vorschub unter
    # dem Stangenradius – der Fräser kommt nirgends hinein, die Spirale fährt in der Luft.
    nimmt_nichts: bool = False


ANSTOSS_AB = 0.05  # mm – so viel höher muss der Halter die Spitze halten, damit es zählt


def _anstoss(stufen, je_stufe, unten, a_werte, stange_radius):
    """(heraus, mindestens, a von, a bis) für Bahn.anstoss: wo der Halter – die Stufe, die am
    weitesten über der Spitze beginnt – die Spitze höher hält als die Schneide allein, über dem
    Teil (nicht, wo die Schneide nichts trifft). Mindestens: die heutige Ausspannung plus das
    Meiste, das dort fehlt. Leer ohne Stufen oder ohne Anstoß."""
    if not stufen or len(je_stufe) != len(stufen):
        return ()
    nummer = max(range(len(stufen)), key=lambda i: stufen[i][1])
    heraus = float(stufen[nummer][1])
    halt = je_stufe[nummer]
    trifft = np.isfinite(unten.r) & np.isfinite(halt) & (unten.r < stange_radius - GLEICH)
    fehlt = np.zeros(np.shape(halt))
    np.subtract(halt, unten.r, out=fehlt, where=trifft)  # nur, wo beide treffen (sonst inf − inf)
    zeilen = np.flatnonzero((fehlt > ANSTOSS_AB).any(axis=1))
    if not len(zeilen):
        return ()
    return (
        heraus,
        heraus + float(fehlt.max()),
        float(a_werte[zeilen].min()),
        float(a_werte[zeilen].max()),
    )


def _drehung(a_anfang, a_ende, gleichlauf):
    """+1, wenn der Winkel der Spirale steigen muss, sonst −1 (P-2026-10-02-23). Im Rahmen des
    Teils – radial (φ = 0), quer, längs – zeigt der Fräser zur Achse, fährt mit steigendem φ
    quer, und das Material liegt dort, wohin die Spirale längs vorrückt: spindel.ist_gleichlauf
    sagt, ob das für M3 Gleichlauf ist. Welche Richtung der Rundachse das an der Maschine ist,
    rechnet befehle() mit ihrem Drehsinn – so stimmt es auf jeder Maschine."""
    vor = 1.0 if a_ende > a_anfang else -1.0
    steigend = sp.ist_gleichlauf((-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, vor))
    return 1 if steigend == bool(gleichlauf) else -1


def vor_der_stange(sicherheit):
    """So weit vor der Stirn der Stange (mm) steht die Flanke mindestens, wenn der Fräser vor ihr
    im Eilgang hinabfährt: der Sicherheitsabstand, wenigstens VOR_STANGE. Bis 0.379.2 waren es
    0,5 mm – beim Schruppen mit der Querachse kam der Eilgang so dem Material vor dem Teil bis
    1,13 mm nahe (Bund Ø 30/38/30 in der Stange Ø 40; Ø 60: 1,51 mm; Zweifler eilgang4)."""
    return max(VOR_STANGE, float(sicherheit))


def _vor_der_stange_hinab(punkte, a_stange_vorne, radius, sicherheit, stange_radius):
    """Senkrecht hinab vor der Stirn der Stange im Eilgang (Grundsatz 5; Manuel, 2026-10-18:
    „keine luftfahrten wenn luftfahren solten die schnell passeieren“): Folgt auf einen Eilgang ein
    Satz im Vorschub nur radial hinab (a, φ und q bleiben), und steht die Flanke des Fräsers dabei
    den Sicherheitsabstand vor der Stirn der Stange (vor_der_stange), ist der ganze Weg Luft – dann
    ist der Satz selbst ein Eilgang. Jede Lage der Spirale begann so im Vorschub von der
    Sicherheitshöhe: am Geist 35 mm je Lage, beim Schlichten 44 mm. Steht die Flanke näher an der
    Stirn (ab VOR_STANGE, so weit galt es bis 0.379.2 als Luft), geht der Eilgang nur bis den
    Sicherheitsabstand über die Stange, der Rest bleibt im Vorschub."""
    frei = a_stange_vorne + vor_der_stange(sicherheit) - GLEICH
    knapp = a_stange_vorne + VOR_STANGE - GLEICH
    ueber = float(stange_radius) + float(sicherheit)
    i = 0
    while i < len(punkte) - 1:
        oben, hinab = punkte[i], punkte[i + 1]
        if (
            oben.eilgang
            and not hinab.eilgang
            and hinab.r < oben.r - GLEICH
            and abs(hinab.a - oben.a) <= GLEICH
            and abs(hinab.phi - oben.phi) <= GLEICH
            and abs(hinab.q - oben.q) <= GLEICH
        ):
            flanke = min(oben.a, hinab.a) - radius
            if flanke >= frei or (flanke >= knapp and hinab.r >= ueber - GLEICH):
                punkte[i + 1] = Punkt(True, hinab.a, hinab.r, hinab.phi, q=hinab.q)
            elif flanke >= knapp and ueber < oben.r - GLEICH:
                punkte.insert(i + 1, Punkt(True, hinab.a, ueber, hinab.phi, q=hinab.q))
                i += 1
        i += 1


def _rest_oben(rest, a, phi, q, radius):
    """So hoch steht der Rest nach dem Schruppen (Schlichtwerte.rest: a, φ in rad, r je Strahl)
    höchstens unter der Stirn eines Fräsers mit `radius`, dessen Achse unter `phi` (Grad) um `q`
    quer versetzt parallel zum Strahl steht, an der Stelle `a` – längs seiner Achse gemessen, die
    Stirn eben gerechnet (eine Kugel berührt später). Auf jedem Strahl unter dem Winkel δ zur
    Achse steht Material von der Achse bis ρ; unter der Stirn liegt davon, was quer (ρ' · sin δ)
    höchstens `radius` neben q liegt, seine Höhe ρ' · cos δ. Längs und rundum je eine Zelle mehr.
    −inf, wo dort nichts steht (vor der Stange); +inf, wo die Stirn hinter den Rest reicht (dort
    ist das Futter)."""
    rest_a, rest_phi, rest_r = rest
    schritt_a = float(rest_a[1] - rest_a[0])
    if a - radius - schritt_a < float(rest_a[0]):
        return math.inf
    i0 = int(np.searchsorted(rest_a, a - radius - schritt_a))
    i1 = int(np.searchsorted(rest_a, a + radius + schritt_a, side="right"))
    if i1 <= i0:
        return -math.inf
    rho = rest_r[i0:i1].max(axis=0)
    rho = np.maximum(rho, np.maximum(np.roll(rho, 1), np.roll(rho, -1)))
    delta = np.asarray(rest_phi, dtype=float) - math.radians(phi)
    s, c = np.sin(delta), np.cos(delta)
    with np.errstate(divide="ignore", invalid="ignore"):
        plus = np.where(s > 0, (q + radius) / s, (q - radius) / s)  # quer bis höchstens dort
        minus = np.where(s > 0, (q - radius) / s, (q + radius) / s)  # und mindestens
    flach = np.abs(s) < 1e-9
    hoch = np.where(flach, np.where(abs(q) <= radius, rho, -math.inf), np.minimum(rho, plus))
    tief = np.where(flach, 0.0, np.maximum(minus, 0.0))
    hoehe = np.where((c > 0) & (hoch >= tief), hoch * c, -math.inf)
    return float(hoehe.max())


def _ueber_dem_rest_hinab(punkte, rest, radius, sicherheit):
    """Wie _vor_der_stange_hinab über dem Teil beim Schlichten: Folgt auf einen Eilgang ein Satz
    im Vorschub nur radial hinab, geht der Eilgang bis `sicherheit` über den Rest nach dem
    Schruppen unter der Stirn (_rest_oben) – das Vorschlichten tauchte am Testteil 40 mm im
    Vorschub von der Sicherheitshöhe hinab, nach dem Schruppen stand dort 6 mm über der Bahn."""
    i = 0
    while i < len(punkte) - 1:
        oben, hinab = punkte[i], punkte[i + 1]
        if (
            oben.eilgang
            and not hinab.eilgang
            and hinab.r < oben.r - GLEICH
            and abs(hinab.a - oben.a) <= GLEICH
            and abs(hinab.phi - oben.phi) <= GLEICH
            and abs(hinab.q - oben.q) <= GLEICH
            and hinab.r >= 0.0  # unter der Achse läge der Rest hinter ihr höher (cos δ < 0)
        ):
            knapp = _rest_oben(rest, hinab.a, hinab.phi, hinab.q, radius) + sicherheit
            if knapp <= hinab.r + GLEICH:
                punkte[i + 1] = Punkt(True, hinab.a, hinab.r, hinab.phi, q=hinab.q)
            elif knapp < oben.r - GLEICH:
                punkte.insert(i + 1, Punkt(True, hinab.a, knapp, hinab.phi, q=hinab.q))
                i += 1
        i += 1


def _hinauf_frei(punkte):
    """Fährt die Bahn im Vorschub nur längs der Werkzeugachse hinauf (a, φ und q bleiben, die
    Spitze steigt), dann mit dem Freivorschub (Punkt.frei) – wenn das Stück mindestens
    freiwege.MINDEST lang ist oder in ein freies übergeht: Der Fräser kommt dabei nur dorthin, wo
    eben noch sein Schaft stand, und wird über der Schneide nichts schmaler
    (Schruppwerte.hinauf_frei), steht dort kein Material. Hinab nicht: Was unter ihm steht, weiß
    nur die Stange (_material_oben). Am Geist (STL) fuhr „Rundum schlichten“ 78 solche Stücke,
    zusammen gut 1 m, im Schnittvorschub hinauf (90 s)."""
    from . import freiwege as fw

    for i in range(len(punkte) - 1):
        von, nach = punkte[i], punkte[i + 1]
        if (
            nach.eilgang
            or nach.frei
            or nach.r <= von.r + GLEICH
            or abs(nach.a - von.a) > GLEICH
            or abs(nach.phi - von.phi) > GLEICH
            or abs(nach.q - von.q) > GLEICH
        ):
            continue
        danach = punkte[i + 2] if i + 2 < len(punkte) else None
        weiter_frei = danach is not None and (danach.eilgang or danach.frei)
        if nach.r - von.r >= fw.MINDEST or weiter_frei:
            punkte[i + 1] = replace(nach, frei=True)


# mm – so dicht tastet die allgemeine Prüfung (eilgaenge_sichern) einen Eilgang ab, der nicht
# senkrecht fährt; höchstens EILGANG_STELLEN Stellen je Eilgang (eine lange Drehung).
EILGANG_SCHRITT = 1.0
EILGANG_STELLEN = 400
EILGANG_GENAU = 1e-6  # mm – so viel tiefer gilt noch als gleich (Rechengenauigkeit)
# mm – so viel darf ein Eilgang dem Teil näher kommen als den Sicherheitsabstand
EILGANG_SPIEL = 0.01
NETZ_HOEHER = 1e-6  # mm – so viel höher als die Stange muss das Netz stehen, damit es zählt


def netz_hoehe(netz, laengs, radial):
    """So weit reicht das Netz höchstens von der Achse weg (mm) – die Achse durch den Nullpunkt
    des Jobs; 0 ohne Punkte."""
    l_, _u, _v = vh.rahmen(laengs, radial)
    punkte = np.asarray(netz.punkte, dtype=float).reshape(-1, 3)
    if not len(punkte):
        return 0.0
    laengs_anteil = punkte @ l_
    quadrat = np.einsum("ij,ij->i", punkte, punkte) - laengs_anteil * laengs_anteil
    return float(math.sqrt(max(float(quadrat.max()), 0.0)))


def mit_netz_hoehe(werte, netz, laengs, radial):
    """Die Werte (Schrupp-, Schlicht-, Plan- oder Entgratwerte) mit `netz_hoehe`, wenn das Netz
    höher steht als die Stange – mit Reitstock der Schutz vor ihr (reitstock.mit_schutz): An der
    Stange Ø 40 steht die Pinole mit dem Abstand zum Futter auf r 22,5, die sichere Höhe lag bis
    0.379 auf 20 + 2. Sonst die Werte selbst."""
    if netz is None or not hasattr(werte, "netz_hoehe"):
        return werte
    hoehe = netz_hoehe(netz, laengs, radial)
    if hoehe <= float(werte.stange_radius) + NETZ_HOEHER:
        return werte
    return replace(werte, netz_hoehe=hoehe)


def sicher_radius(w):
    """Die sichere Höhe der Eilgänge (mm von der Achse): der Sicherheitsabstand über der Stange
    und über dem, was im Netz höher steht (w.netz_hoehe, mit_netz_hoehe)."""
    return max(float(w.stange_radius), float(getattr(w, "netz_hoehe", 0.0) or 0.0)) + float(
        w.sicherheit
    )


def eilgang_tiefst(netz, laengs, radial, form, sicherheit):
    """tiefst(a, q, φ in Grad) für eilgaenge_sichern: so tief darf die Spitze an den Stellungen
    im Eilgang hinab – der Fräser `form` um den Sicherheitsabstand größer, rundum wie von einer
    Kugel abgerollt, gegen das Netz (das Teil, mit Reitstock samt Schutz): So hält der Eilgang den
    Abstand auch seitlich zu Wand und Hindernis, nicht nur über dem Material. Um EILGANG_SPIEL
    weniger: Genau den Sicherheitsabstand vor der Stirn berührte der größere Fräser sie sonst
    gerade. Dazu die Höhe, über der nichts mehr zu prüfen ist (netz_hoehe + Abstand): Die Spitze
    des größeren Fräsers kommt nie höher als das Netz. Gibt (tiefst, oben)."""
    abstand = max(float(sicherheit) - EILGANG_SPIEL, 0.0)
    gross = form.mit_aufmass(abstand)

    def tiefst(pa, pq, pphi):
        pa = np.atleast_1d(np.asarray(pa, dtype=float))
        pq = np.atleast_1d(np.asarray(pq, dtype=float))
        pphi = np.broadcast_to(np.radians(np.asarray(pphi, dtype=float)), pa.shape)
        return vh.je_stellung(netz, laengs, radial, gross, pphi, pq, pa) + abstand

    return tiefst, netz_hoehe(netz, laengs, radial) + abstand


def eilgaenge_sichern(punkte, tiefst, ohne=(), oben=math.inf):
    """Die allgemeine Prüfung der Eilgänge einer Bahn (B-038; Manuel: ein Eilgang nie im oder
    dicht am Material, das Fertigteil wird nie beschädigt): `tiefst(a, q, φ)` sagt je Stellung,
    wie tief die Spitze im Eilgang hinab darf – mit dem Sicherheitsabstand zu allem, was dort
    steht. Ein Eilgang senkrecht hinab, der tiefer ginge, fährt im Eilgang nur bis dorthin und den
    Rest mit dem Eintauchvorschub; einer quer oder mit Drehung, der dem Teil zu nah käme, hebt
    vorher so weit ab, wie es seine Stellen verlangen. Hinauf ist immer frei. `ohne`: [(von, bis)]
    der Punkte, die nicht geprüft werden (Bohren in Hüben fährt im Eilgang zurück ins eigene
    Loch); `oben`: so hoch verlangt `tiefst` nie – Stellen darüber (der Weg auf der sicheren
    Höhe) fragt die Prüfung nicht. Gibt (Punkte, so viele Eilgänge geändert)."""
    stellen_i, stellen_t = [], []
    for i in range(1, len(punkte)):
        p1 = punkte[i]
        if not p1.eilgang or any(von <= i < bis for von, bis in ohne):
            continue
        p0 = punkte[i - 1]
        if min(p0.r, p1.r) >= oben:
            continue
        quer = math.hypot(p1.a - p0.a, p1.q - p0.q)
        dreh = abs(math.radians(p1.phi - p0.phi)) * max(p0.r, p1.r, 0.0)
        if quer <= GLEICH and dreh <= GLEICH:
            if p1.r < p0.r - GLEICH:  # senkrecht hinab: das Ende zählt
                stellen_i.append(i)
                stellen_t.append(1.0)
            continue
        weg = math.hypot(quer, dreh, p1.r - p0.r)
        n = min(EILGANG_STELLEN, max(1, int(math.ceil(weg / EILGANG_SCHRITT - 1e-9))))
        stellen_i.extend([i] * n)
        stellen_t.extend((k + 1) / n for k in range(n))
    if not stellen_i:
        return punkte, 0
    idx = np.asarray(stellen_i, dtype=np.int64)
    t = np.asarray(stellen_t, dtype=float)

    def feld(name):
        werte = np.array([getattr(p, name) for p in punkte], dtype=float)
        return werte[idx - 1] + t * (werte[idx] - werte[idx - 1])

    hoehe = feld("r")
    unten = hoehe < oben
    grenze = np.full(len(hoehe), -math.inf)
    if unten.any():
        grenze[unten] = np.asarray(
            tiefst(feld("a")[unten], feld("q")[unten], feld("phi")[unten]), dtype=float
        )
    zu_tief = hoehe < grenze - EILGANG_GENAU
    if not zu_tief.any():
        return punkte, 0
    schlecht = {}  # Index des Eilgangs: (höchste Grenze an seinen Stellen, Grenze am Ende)
    for i in np.unique(idx[zu_tief]).tolist():
        seine = idx == i
        schlecht[i] = (float(grenze[seine].max()), float(grenze[seine][-1]))
    neu = [punkte[0]]
    for i in range(1, len(punkte)):
        p1 = punkte[i]
        if i not in schlecht:
            neu.append(p1)
            continue
        p0 = punkte[i - 1]
        hoch, am_ende = schlecht[i]
        senkrecht = (
            math.hypot(p1.a - p0.a, p1.q - p0.q) <= GLEICH and abs(p1.phi - p0.phi) <= GLEICH
        )
        hinauf = p0.r
        if not senkrecht and hoch > p0.r + EILGANG_GENAU:
            # quer: erst hinauf, dann in der Höhe hinüber, die überall Abstand hält
            hinauf = max(hoch, p1.r)
            neu.append(Punkt(True, p0.a, hinauf, p0.phi, q=p0.q))
            neu.append(Punkt(True, p1.a, hinauf, p1.phi, q=p1.q))
        elif not senkrecht:
            neu.append(Punkt(True, p1.a, max(p0.r, p1.r), p1.phi, q=p1.q))
            hinauf = max(p0.r, p1.r)
        if p1.r >= am_ende - EILGANG_GENAU:
            if hinauf > p1.r + GLEICH or not senkrecht:
                neu.append(p1)
            continue
        bis = min(hinauf, am_ende)
        if bis < hinauf - GLEICH:
            neu.append(Punkt(True, p1.a, bis, p1.phi, q=p1.q))
        neu.append(Punkt(False, p1.a, p1.r, p1.phi, True, p1.q))  # der Rest im Vorschub
    # doppelte Punkte (hinüber in der Höhe, in der er schon war) weg
    sauber = [neu[0]]
    for p in neu[1:]:
        if p != sauber[-1]:
            sauber.append(p)
    return sauber, len(schlecht)


def eilgaenge_am_teil(punkte, netz, laengs, radial, form, sicherheit, ohne=()):
    """eilgaenge_sichern gegen das Netz (eilgang_tiefst) – für die Bahnen, deren Eilgänge nur das
    Teil mit dem Schutz kennen müssen (Rundum schruppen, schlichten, entgraten): Gibt (Punkte, so
    viele Eilgänge geändert)."""
    tiefst, oben = eilgang_tiefst(netz, laengs, radial, form, sicherheit)
    return eilgaenge_sichern(punkte, tiefst, ohne, oben)


def _ohne_luft_hinab(rechnen):
    """schruppen() und schlichten(): vorher die sichere Höhe auch über dem Netz (mit_netz_hoehe:
    mit Reitstock über dem Schutz), danach _vor_der_stange_hinab über die ganze Bahn, beim
    Schlichten mit dem Rest nach dem Schruppen auch _ueber_dem_rest_hinab, zuletzt die allgemeine
    Prüfung der Eilgänge gegen das Teil (eilgaenge_am_teil); darf der Fräser längs seiner Achse
    frei hinauf (hinauf_frei), _hinauf_frei."""

    @functools.wraps(rechnen)
    def ohne(netz, laengs, radial, werte, *args, **kwargs):
        werte = mit_netz_hoehe(werte, netz, laengs, radial)
        bahn = rechnen(netz, laengs, radial, werte, *args, **kwargs)
        form = getattr(werte, "form", None)
        radius = float(form.radius) if form is not None else float(werte.fraeser_radius)
        _vor_der_stange_hinab(
            bahn.punkte, werte.a_stange_vorne, radius, werte.sicherheit, werte.stange_radius
        )
        rest = getattr(werte, "rest", None)
        if rest is not None:
            _ueber_dem_rest_hinab(bahn.punkte, rest, radius, werte.sicherheit)
        # Vor der Stirn der Stange hinab im Eilgang (_vor_der_stange_hinab) ging es mit Reitstock
        # bis auf den Schutz (Stange Ø 60: 0,33 mm über ihm, das Schlichten 0 mm). Ohne Netz
        # (eine Bahn ohne Teil) gibt es nichts zu prüfen.
        if netz is not None:
            bahn.punkte, _geaendert = eilgaenge_am_teil(
                bahn.punkte,
                netz,
                laengs,
                radial,
                form if form is not None else ff.scheibe(radius),
                werte.sicherheit,
            )
        if getattr(werte, "hinauf_frei", False):
            _hinauf_frei(bahn.punkte)
        return bahn

    return ohne


@_ohne_luft_hinab
def schruppen(netz, laengs, radial, werte, schritt_a=vh.SCHRITT_A, schritt_phi=vh.SCHRITT_PHI):
    """Die Schruppbahn (Bahn) für `netz` (vierachs_huelle.vernetze, im Job) mit den
    Schruppwerten `werte`; `laengs` und `radial` wie in vierachs_huelle.

    ValueError, wenn die Werte nicht gehen – mit einem Satz für den Menschen.
    """
    w = werte
    if w.fraeser_radius <= 0 or w.zustellung <= 0 or w.steigung <= 0:
        raise ValueError(tr("vb.fehler.werte"))
    if w.steigung > 2 * w.fraeser_radius:
        raise ValueError(tr("vb.fehler.steigung"))
    if w.wendel is not None:
        return _schruppen_wendel(netz, laengs, radial, w, schritt_a, schritt_phi)
    l_, _u, _v = vh.rahmen(laengs, radial)
    a_teil = netz.punkte @ l_
    teil_vorne, teil_hinten = float(a_teil.max()), float(a_teil.min())
    radius = w.fraeser_radius
    ueberlauf = ueberlauf_vorschlag(radius) if w.ueberlauf is None else w.ueberlauf
    a_anfang = w.a_stange_vorne + radius + w.sicherheit
    a_ende = _ende(teil_hinten, ueberlauf, radius, w)
    if a_ende >= teil_vorne + radius:
        raise ValueError(_kein_platz(radius, w))
    hinten_frei = max(0.0, a_ende - radius - teil_hinten)

    # Die Spirale: gleich viele Punkte je Umdrehung wie das Raster Winkel hat.
    phi_werte = vh.raster_phi(schritt_phi)
    je_umdrehung = len(phi_werte)
    anzahl = max(1, int(math.ceil((a_anfang - a_ende) / w.steigung * je_umdrehung)))
    k = np.arange(anzahl + 1)
    a = a_anfang - (a_anfang - a_ende) * k / anzahl
    # Mit gewählten Flächen reicht die Hüllfläche über ihren Bereich – dort liegen alle Zeilen.
    a_von, a_bis = a_ende, a_anfang
    if w.bereich is not None and w.bereich.drin.any():
        belegt = w.bereich.a[w.bereich.drin.any(axis=1)]
        a_von = max(a_von, min(float(belegt.min()), a_bis))
        a_bis = min(a_bis, max(float(belegt.max()), a_von))
    a_werte = vh.raster_a(a_von - schritt_a, a_bis + schritt_a, schritt_a)
    rund = w.form is not None and not w.form.eben  # Kugel, Torus: mit ihrer Form
    form = w.form.mit_aufmass(w.aufmass) if rund else None

    def schneide_bei(stellen):
        if rund:
            return vh.fraeser(netz, laengs, radial, form, stellen, phi_werte)
        return vh.schaftfraeser(netz, laengs, radial, radius + w.aufmass, stellen, phi_werte)

    # Schaft und Halter (Schruppwerte.oben) nur, wo die Spitze tiefer unter die Stange käme, als
    # sie über ihr hinausreichen: sonst ändern sie nichts – und kosten je eine Hüllfläche.
    unten = schneide_bei(a_werte)
    tiefste = unten.r[np.isfinite(unten.r)]
    tiefe = w.stange_radius - float(tiefste.min()) if tiefste.size else 0.0
    # Fällt die Schneide irgendwo im Teil durch (−∞: ein durchgehender Schlitz), geht die Spitze
    # dort bis zur Achse – die Stufen zählen (P-2026-10-18-59: an einer Gabel lag die tiefste
    # endliche Stelle 2 mm unter der Stange, der Schaft ab 3 mm fiel weg und ging 2 mm ins Teil).
    im_teil = (a_werte >= teil_hinten) & (a_werte <= teil_vorne)
    if im_teil.any() and not np.isfinite(unten.r[im_teil]).all():
        tiefe = math.inf
    stufen = [(r_s, ab) for r_s, ab in w.oben if ab > 0 and r_s > 0 and tiefe > ab - GLEICH]

    def stufen_bei(stellen, je_stufe=None):
        """So tief darf die Spitze, damit Schaft und Halter nicht ins Teil kommen (r je Stelle
        und Winkel) – None ohne Stufen. `je_stufe`: eine Liste, in die je Stufe ihr r kommt."""
        ergebnis = None
        for r_s, ab in stufen:
            darueber = vh.schaftfraeser(
                netz, laengs, radial, max(r_s, radius) + w.aufmass, stellen, phi_werte
            )
            r = darueber.r - ab
            if je_stufe is not None:
                je_stufe.append(r)
            ergebnis = r if ergebnis is None else np.maximum(ergebnis, r)
        return ergebnis

    def huelle_bei(stellen, schneide=None, oben_r=None):
        ergebnis = schneide if schneide is not None else schneide_bei(stellen)
        if stufen:
            oben_r = stufen_bei(stellen) if oben_r is None else oben_r
            ergebnis = vh.Huelle(ergebnis.a, ergebnis.phi, np.maximum(ergebnis.r, oben_r))
        return ergebnis

    je_stufe = []
    oben_r = stufen_bei(a_werte, je_stufe) if stufen else None
    anstoss = _anstoss(stufen, je_stufe, unten, a_werte, w.stange_radius)
    # Für die Querachse je Stufe in der Stellung des Fräsers gerechnet (_schruppen_quer) – ein
    # Schaft, der nicht dicker ist als ein Schaftfräser, hält dort nichts zurück.
    eben = w.form is None or w.form.eben
    stufen_quer = [(r_s, ab) for r_s, ab in stufen if not (eben and r_s <= radius + GLEICH)]
    huelle = _hinten_gerade(huelle_bei(a_werte, unten, oben_r).sicher(), teil_hinten)
    zugabe = w.aufmass + netz.toleranz + RAND
    # Vor jeder Wand hält die Spirale eine Umdrehung an: Sonst kommt der Fräser nur auf
    # einem Teil des Umfangs bis an die Wand (D-42). Die Hüllfläche dort genau an der Stelle
    # des Rings – das Raster nähme den höheren Nachbarn, und der liegt schon an der Wand.
    ringe = _ringe(w.waende, radius + w.aufmass + netz.toleranz + RING_LUFT, a_ende, a_anfang)
    ringe_spirale = ringe + [a_ende]  # und am Ende eine Umdrehung: das Ende rund
    a, k, herkunft = _mit_ringen(a, ringe_spirale, je_umdrehung)
    ring_r = [huelle_bei(np.array([stelle])).sicher().r[0] for stelle in ringe_spirale]
    # Der Ring am Ende hinter dem Teil: das Profil des Teilendes gerade weiter, wie die
    # Spirale dort (_hinten_gerade) – nicht die Stange, und nicht die Stirn hinter der Kante
    # hinab (eine Kugel sänke dort bis zu ihrem Radius tiefer: die Kerbe aus P-2026-10-03-08).
    rundum = np.arange(je_umdrehung)
    ring_r = [
        (
            zeile
            if stelle >= teil_hinten
            else np.where(
                np.isfinite(gerade := huelle.bei(np.full(je_umdrehung, stelle), rundum)),
                gerade,
                zeile,
            )
        )
        for stelle, zeile in zip(ringe_spirale, ring_r, strict=True)
    ]

    drehung = _drehung(a_anfang, a_ende, w.gleichlauf)

    def boden(versatz):
        """Wie tief die Spitze an jedem Punkt der Spirale darf, wenn sie beim Winkel
        phi[versatz] beginnt (drehung: mit steigendem oder fallendem Winkel)."""
        winkel = (drehung * (versatz + k)) % je_umdrehung
        ergebnis = _ring_radien(huelle.bei(a, winkel), herkunft, winkel, ring_r, je_umdrehung)
        ergebnis = ergebnis + zugabe
        # Trifft die Stirn rundum nichts: hinter dem Teil bleibt die Spitze oben, sonst
        # reicht die Achse – mit der Spitze dort ist in dieser Lage alles weg.
        nichts = ~np.isfinite(ergebnis)
        ergebnis = np.where(nichts, np.where(a < teil_hinten, w.stange_radius, 0.0), ergebnis)
        return np.maximum(ergebnis, w.r_tiefste)

    # Wie viele Lagen: bis zum tiefsten Punkt über dem Teil, egal wo die Spirale ihn trifft –
    # mit gewählten Flächen im Bereich.
    auswahl = np.broadcast_to(
        ((huelle.a >= a_ende) & (huelle.a <= a_anfang))[:, None], huelle.r.shape
    )
    if w.bereich is not None:
        auswahl = auswahl & w.bereich.bei(huelle.a[:, None], huelle.phi[None, :])
    ueber_dem_teil = huelle.r[auswahl]
    ueber_dem_teil = ueber_dem_teil[np.isfinite(ueber_dem_teil)]
    r_min = max(float(ueber_dem_teil.min()) + zugabe, w.r_tiefste) if ueber_dem_teil.size else 0.0
    lagen = 0
    if ueber_dem_teil.size:
        lagen = max(0, int(math.ceil((w.stange_radius - r_min) / w.zustellung - GLEICH)))
    ap = w.zustellung
    if lagen > 0:
        # Gleich tief je Lage (Manuel, 2026-10-12: „20 mm bei ap 15 – dann nehm ich 2 × 10 …
        # 1 × 15 und 1 × 5 kann man machen, aber 2 × 10 braucht dieselbe Zeit und schont die
        # Last“): alle Lagen bis zum tiefsten Punkt gleich, keine dünne zuletzt.
        w = replace(w, zustellung=(w.stange_radius - r_min) / lagen)
    sicher = sicher_radius(w)
    punkte = [Punkt(True, a_anfang, sicher, 0.0)]

    def boden_bei(stellen, j):
        """Wie tief die Spitze an den Stellen längs beim Winkelschritt j darf – ein Ring
        genau an seiner Stelle."""
        j = np.broadcast_to(j, np.shape(stellen))
        ergebnis = huelle.bei(stellen, j) + zugabe
        for stelle, zeile in zip(ringe_spirale, ring_r, strict=True):
            ergebnis = np.where(np.abs(stellen - stelle) < GLEICH, zeile[j] + zugabe, ergebnis)
        nichts = ~np.isfinite(ergebnis)
        ergebnis = np.where(nichts, np.where(stellen < teil_hinten, w.stange_radius, 0.0), ergebnis)
        return np.maximum(ergebnis, w.r_tiefste)

    def zeilen_fuer(bereich, luecken=False):
        """(Stellen der Zeilen, (Zeilen, N) wie tief die Spitze darf, `vorn`) für die Zeilen
        im Bereich (_schruppen_zeilen); `luecken` wie bei _zeilen (die Sektoren). Von vorn aus
        der Luft (Manuel, 2026-10-12: Zickzack ins
        Material nur in der geschlossenen Nut): Reicht der Bereich vorn bis ans Teil, fährt die
        erste Zeile einer Lage in ihrer Tiefe von vor der Stange längs hinein. Wie tief die
        Spitze auf dem Weg darf, eigens – die Hüllfläche des Bereichs reicht nicht bis vor das
        Teil."""
        zeilen_a = _zeilen(bereich, a_ende, a_anfang, w.steigung, ringe, luecken)
        boden_zeilen = np.array(
            [boden_bei(np.full(je_umdrehung, z), rundum) for z in zeilen_a]
        ).reshape(len(zeilen_a), je_umdrehung)
        vorn = None
        if len(zeilen_a) and float(zeilen_a[0]) + radius >= teil_vorne - GLEICH:
            stellen = vh.raster_a(
                max(teil_vorne - radius, float(zeilen_a[-1])), a_anfang, schritt_a
            )
            weg = huelle_bei(stellen).sicher().r + zugabe
            # Trifft die Stirn nichts, darf die Spitze bis zur Achse – in den Sektoren auch
            # darüber hinaus: Durch einen Schlitz bis zur Bohrung liegt die Zeile unter der
            # Achse, und vor dem Teil ist dort Luft (sonst rampte sie von 0 im Zickzack hinab).
            weg = np.where(np.isfinite(weg), weg, -np.inf if luecken else 0.0)
            vorn = (a_anfang, stellen, np.maximum(weg, w.r_tiefste))
        return zeilen_a, boden_zeilen, vorn

    if w.bereich is not None:  # gewählte Flächen: Zeilen hin und her (V4)
        zeilen_a, boden_zeilen, vorn = zeilen_fuer(w.bereich)
        _schruppen_zeilen(punkte, zeilen_a, boden_zeilen, boden_bei, lagen, w, schritt_phi, vorn)
        _eilgang(punkte, a_anfang, sicher, punkte[-1].phi)
        return Bahn(punkte, lagen, r_min, hinten_frei, anstoss)
    # Wie tief die Spitze je Stelle und Winkel darf (wie boden(), im Raster) – für die Sektoren.
    tiefe = np.where(
        np.isfinite(huelle.r),
        huelle.r + zugabe,
        np.where(huelle.a[:, None] < teil_hinten, w.stange_radius, 0.0),
    )
    tiefe = np.maximum(tiefe, w.r_tiefste)
    im_lauf = (huelle.a >= a_ende) & (huelle.a <= a_anfang)
    # Einen Radius vor der Stange streift die Flanke ihre Stirnseite nur noch, weiter vorn steht
    # sie in der Luft; davor nimmt sie die Stirnseite (dort trifft die Hüllfläche nichts: bis zur
    # Achse). Vor dem Teil, wo die Stirn rundum nichts trifft, nimmt die Zeile an der hintersten
    # Stelle mit der Flanke alles bis zur Stirnseite der Stange, wenn sie so weit reicht – die
    # Stellen davor zählen dann nicht. Am Ring zählten sie: je Lage eine Zeile rundum (die Flanke
    # genau an der Stirnseite der Stange, dann eine Viertelzelle dahinter), die nichts nahm – 1 km
    # von 12,4.
    bis_vorn = huelle.a < w.a_stange_vorne + radius - GLEICH
    frei = bis_vorn & (huelle.a > teil_vorne + GLEICH) & ~np.isfinite(huelle.r).any(axis=1)
    if frei.any():
        hinterste = float(huelle.a[frei].min())
        if hinterste + radius >= w.a_stange_vorne - GLEICH:
            bis_vorn &= ~(frei & (huelle.a > hinterste + GLEICH))
    bis_vorn = bis_vorn[:, None]

    def sektoren(lage):
        """Steht über Lage `lage` nur noch in Sektoren etwas – (nötig, Lage davor) oder None?
        Manuels Ring (drei Segmente mit Schlitzen): Die tiefen Lagen kreisten zu 70 … 90 %
        durch Luft. Dann fährt die Lage Zeilen in den Sektoren, wie mit gewählten Flächen (V4),
        statt der Spirale."""
        # Mit der Querachse nur als Zeilen mit Y (sektoren_y, W-026): Zeilen mit dem radialen
        # Fräser ließen der Kugel an der Nase das Doppelte stehen (22 statt 12 cm³, bis 58 mm² je
        # mm) – die angestellte Spirale kommt näher an die schrägen Flächen.
        if not w.nur_noetig or (w.querachse and not w.sektoren_y) or lage < 2:
            return None
        davor_r = w.stange_radius - (lage - 1) * w.zustellung
        noetig = (tiefe < davor_r - BAHN_TOLERANZ) & im_lauf[:, None] & bis_vorn
        zeilen = noetig.any(axis=1)
        if not zeilen.any():
            return None
        # Der Anteil am Umfang, gemittelt über die Stellen längs, an denen noch etwas steht –
        # nicht über alle Zellen: Wie weit längs noch etwas steht, kürzt die Spirale schon
        # selbst (bis_a); eine Welle mit einem Absatz bleibt Spirale.
        anteil = float(noetig[zeilen].mean())
        return (noetig, davor_r) if anteil <= SEKTOREN_AB else None

    def sektor_lage(lage, noetig, davor_r, rest):
        """Die Lage als Zeilen in den Sektoren; gibt 1 zurück, wenn sie Punkte bekam. `rest`: was
        nach den Lagen davor noch steht (_Rest) – so hoch beginnen die Einfahrten; None: die
        Lage davor überall."""
        # So weit neben einer Zelle muss die Mitte des Fräsers noch stehen, damit seine Stirn sie
        # nimmt: auf dem Radius dieser Lage – nicht auf dem der Hüllfläche darunter (in einem
        # Schlitz bis über die Achse hinaus wäre das rundum).
        ebene = max(davor_r - w.zustellung, GLEICH)
        auf_ebene = vh.Huelle(huelle.a, huelle.phi, np.full(huelle.r.shape, ebene))
        drin = vf.bereich_aus_maske(auf_ebene, noetig, radius).drin
        # Aber nur, wo die Spitze auch unter die Lage davor kommt: Über dem Nachbarn eines
        # Schlitzes hält die Hüllfläche sie oben – dort nähme sie nichts, die Zeile führe am Rand
        # des Schlitzes auf das Teil hinauf und durch die Luft zurück.
        drin &= (tiefe < davor_r - BAHN_TOLERANZ) & bis_vorn
        # (Nicht eine Zelle weiter rundum, damit die Zeile wie die Spirale schräg auf die Wand
        # des Schlitzes steigt: Das kostete am Ring je Zeilenende den Weg bis auf das Teil hinauf
        # – 8,6 → 48 km. Was so an der Wand stehen bleibt, ist einen Winkelschritt schmal, am
        # Ring 59 mm³; das nimmt das Schlichten mit dem Aufmaß.)
        bereich = vf.Bereich(huelle.a, huelle.phi, drin)
        zeilen_a, boden_zeilen, vorn = zeilen_fuer(bereich, luecken=True)
        if not len(zeilen_a):
            return 0
        davor = np.maximum(boden_zeilen, davor_r)
        if rest is not None:
            # Der Rest kennt je Strahl einen Radius, nie weniger als 0: Steht dort nichts mehr
            # (0), sagt er nichts über Zeilen unter der Achse – sonst begänne jede Einfahrt bei 0.
            stand = rest.stand(zeilen_a, je_umdrehung, schritt_phi)
            davor = np.maximum(davor, np.where(stand > GLEICH, stand, -np.inf))
        anfang_lage = len(punkte)
        gefahren = _schruppen_zeilen(
            punkte, zeilen_a, boden_zeilen, boden_bei, lage, replace(w, bereich=bereich),
            schritt_phi, vorn, erste=lage, davor=davor, rest=rest,
        )  # fmt: skip
        _eilgang(punkte, a_anfang, sicher, punkte[-1].phi)
        if rest is not None and lage < lagen:  # die nächste Lage beginnt, wo diese endete
            rest.fahren(punkte, anfang_lage, w.form if w.form is not None else w.fraeser_radius)
        return gefahren

    def sektor_lage_y(lage, noetig, davor_r, rest, punkte):
        """Die Lage als Zeilen mit der Querachse in den Sektoren (Schruppwerte.sektoren_y, W-026):
        Je Sektor steht die Rundachse auf seiner Mitte, die Werkzeugachse bleibt parallel zum
        Strahl dorthin, die Querachse fährt über die Breite: Zeilen längs der Stange im Abstand
        der Steigung, hin und her (nur im Gleichlauf: jede von vorn), die Spitze auf der
        Hüllfläche des Fräsers in dieser Stellung (vierachs_huelle.je_stellung) und höchstens die
        Zustellung unter der Stange (vierachs_quer.lagen_grenze). Reicht Y nicht über den Sektor
        (w.y_weg), teilt er sich, die Rundachse dreht dazwischen. Die Stirnseite der Stange vor
        dem Teil (das Planaufmaß, rundum) nimmt davor je Lage ein Ring mit der Flanke, wie die
        Spirale. Gibt 1 zurück, wenn die Lage Punkte bekam."""
        n_phi = noetig.shape[1]
        ebene = davor_r - w.zustellung
        gefahren = 0
        vorn = huelle.a > teil_vorne + GLEICH
        # Nur Sektoren wie Schlitze: Ist einer breiter als SEKTOR_Y_BREIT, ist es kein Segment –
        # dann die Spirale (None). An der Nase umfasste der „Sektor“ den ganzen Umfang; die
        # Zeilen mit parallelem Fräser ließen der Kugel dort 20,7 statt 14,2 cm³ (P-2026-10-18-62).
        koerper = noetig & ~vorn[:, None]
        spalten = np.flatnonzero(koerper.any(axis=0))
        gruppen = _kreis_gruppen(spalten, n_phi)
        if any(len(g) * 360.0 / n_phi > SEKTOR_Y_BREIT for g in gruppen):
            return None
        # --- Vor dem Teil: die Stirnseite rundum, ein Ring je Lage -------------------------
        vorn_zeilen = np.flatnonzero(vorn & noetig.any(axis=1))
        ringe_vorn = []
        if len(vorn_zeilen):
            # Von der vordersten nötigen Stelle aus nach hinten im Abstand der Steigung, solange
            # die Flanke noch vor das Teil reicht – am Ring eine (die Flanke nimmt 2 R breit).
            a_ring = float(huelle.a[vorn_zeilen].max())
            while a_ring - radius >= teil_vorne - GLEICH:
                ringe_vorn.append(a_ring)
                a_ring -= w.steigung
        for a_i in ringe_vorn:
            # Nicht tiefer als die Hüllfläche dieser Stelle (die Scheibe streift die Vorderkante
            # des Teils) – sonst schnitte der Ring in den Mantel.
            i = int(np.argmin(np.abs(huelle.a - a_i)))
            x_i = max(ebene, 0.0, w.r_tiefste, float(tiefe[i].max()))
            if x_i >= w.stange_radius - LEER:
                continue
            steht = float(rest.stand(np.array([a_i]), n_phi, 360.0 / n_phi).max())
            if steht <= x_i + BAHN_TOLERANZ:
                continue  # die Ringe davor haben dort schon alles genommen
            psi = punkte[-1].phi
            punkte.append(Punkt(True, a_anfang, sicher, psi))
            punkte.append(Punkt(True, a_anfang, x_i, psi))
            punkte.append(Punkt(False, a_i, x_i, psi))
            schritte = int(round(360.0 / HOECHSTENS_GRAD))
            for s_ in range(1, schritte + 1):
                punkte.append(Punkt(False, a_i, x_i, psi + drehung * 360.0 * s_ / schritte))
            punkte.append(Punkt(True, a_i, sicher, punkte[-1].phi))
            gefahren = 1
        # --- Am Teil: die Sektoren als Zeilen mit Y -----------------------------------------
        if not len(spalten):
            return gefahren
        form_ = w.form if w.form is not None else ff.scheibe(radius)
        geformt = ff.scheibe(radius + zugabe) if form_.eben else form_.mit_aufmass(zugabe)
        tiefer = lage * w.zustellung
        grad = 360.0 / n_phi
        # So weit darf ein Stück um seine Mitte reichen, dass Y bis an seinen Rand kommt (am
        # Radius der Lage davor, dazu der Fräserradius) – und nie bis quer zur Werkzeugachse.
        if math.isfinite(w.y_weg) and davor_r > GLEICH:
            halb = math.degrees(math.asin(min(max(w.y_weg - radius, 0.0) / davor_r, 1.0)))
            halb = min(max(halb, grad), SEKTOR_Y_HALB)  # mindestens eine Spalte
        else:
            halb = SEKTOR_Y_HALB
        zeilen_abstand = max(w.steigung, GLEICH)
        stellen_alle = huelle.a[im_lauf]
        # Nicht weiter vorn, als die Flanke die Stirn der Stange erreicht – davor ist Luft (am Ring
        # fuhr jede Zeile 4 mm vor der Stange im Vorschub).
        stellen_alle = stellen_alle[stellen_alle <= w.a_stange_vorne + radius + GLEICH]
        stellen_alle = stellen_alle[np.argsort(-stellen_alle)]  # von vorn nach hinten
        # Erst alle Stücke der Lage sammeln, dann ihre Stellungen in einem Zug rechnen (so gehen
        # sie an die Nebenrechner – je Stück allein blieben sie unter vierachs_huelle.
        # PARALLEL_AB_STELLUNGEN auf einem Kern), dann die Zeilen ausgeben.
        stuecke_lage = []
        for gruppe in gruppen:
            breite = (len(gruppe) - 1) * grad
            stuecke = max(1, int(math.ceil(breite / (2.0 * halb) - 1e-9)))
            for stueck in np.array_split(np.asarray(gruppe), stuecke):
                j_mitte = 0.5 * (stueck[0] + stueck[-1])  # fortlaufend, über die Naht hinweg
                psi0 = j_mitte * grad
                richtung = math.radians(psi0 % 360.0)
                # Die Zellen des Stücks: nötig, mit ihrem Boden und dem Radius darüber (die Lage
                # davor) – ihr Versatz quer von der Mitte aus liegt zwischen beiden.
                j_s = np.asarray(stueck) % n_phi
                i_z, jj = np.nonzero(koerper[:, j_s])
                if not len(i_z):
                    continue
                delta = np.radians((np.asarray(stueck)[jj] - j_mitte) * grad)
                boden_z = np.maximum(tiefe[i_z, j_s[jj]], ebene)
                q_a, q_b = boden_z * np.sin(delta), davor_r * np.sin(delta)
                q_von = float(min(q_a.min(), q_b.min())) - radius
                q_bis = float(max(q_a.max(), q_b.max())) + radius
                if math.isfinite(w.y_weg):
                    q_von, q_bis = max(q_von, -w.y_weg), min(q_bis, w.y_weg)
                if q_bis - q_von <= 2.0 * radius + GLEICH:
                    reihen = np.array([0.5 * (q_von + q_bis)])
                else:
                    anzahl = int(math.ceil((q_bis - q_von - 2.0 * radius) / zeilen_abstand - 1e-9))
                    reihen = np.linspace(q_von + radius, q_bis - radius, anzahl + 1)
                # Längs: von vorn (aus der Luft) bis hinter die hinterste nötige Zelle.
                a_hinten = float(huelle.a[i_z].min()) - radius
                stellen = stellen_alle[stellen_alle >= a_hinten - GLEICH]
                if not len(stellen):
                    continue
                m, n_s = len(reihen), len(stellen)
                stuecke_lage.append((psi0, richtung, reihen, stellen, m, n_s))
        if not stuecke_lage:
            return gefahren
        q_alle = np.concatenate(
            [np.repeat(reihen, n_s) for _p, _r, reihen, _s, _m, n_s in stuecke_lage]
        )
        a_alle = np.concatenate(
            [np.tile(stellen, m) for _p, _r, _re, stellen, m, _n in stuecke_lage]
        )
        richtung_alle = np.concatenate(
            [np.full(m * n_s, richtung) for _p, richtung, _re, _s, m, n_s in stuecke_lage]
        )
        stelle_alle = np.clip(a_alle, teil_hinten, teil_vorne)
        hoehe_alle = vh.je_stellung(
            netz, laengs, radial, geformt, richtung_alle, q_alle, stelle_alle
        )
        x_alle = np.where(np.isfinite(hoehe_alle), hoehe_alle + zugabe, -np.inf)
        # Erst die Grenze der Lage, dann Schaft und Halter – trifft die Schneide nichts (durch einen
        # Schlitz), stünde die Spitze sonst auf −∞ und die Stufen zählten nicht (Gegenleser zu
        # P-48, P-2026-10-18-59: an einer Gabel 0,07 mm ins Teil).
        x_alle = np.maximum(
            np.maximum(x_alle, vq.lagen_grenze(w.stange_radius, q_alle, radius, tiefer)),
            w.r_tiefste,
        )
        if stufen_quer:
            x_alle = x_alle + _stufen_hoeher(
                netz, laengs, radial, stufen_quer, richtung_alle, q_alle,
                x_alle, stelle_alle, aussen_teil, zugabe, radius,
            )  # fmt: skip

        def quer_hoehe(richtung, a_stelle, q_von, q_bis):
            """So hoch muss die Spitze beim Schritt quer von q_von nach q_bis an der Stelle
            a_stelle stehen: die Hüllfläche (mit Schaft und Halter) alle QUER_PROBE mm
            dazwischen – sonst schnitt der Schritt zwischen zwei verschieden hohen Zeilenenden
            ins Teil (Gegenleser zu P-48: bis 0,62 mm an einem schrägen Schlitzende)."""
            anzahl = max(2, int(math.ceil(abs(q_bis - q_von) / QUER_PROBE)) + 1)
            q_p = np.linspace(q_von, q_bis, anzahl)
            stelle_p = np.full(anzahl, min(max(a_stelle, teil_hinten), teil_vorne))
            richtung_p = np.full(anzahl, richtung)
            h = vh.je_stellung(netz, laengs, radial, geformt, richtung_p, q_p, stelle_p)
            h = np.where(np.isfinite(h), h + zugabe, -np.inf)
            h = np.maximum(
                np.maximum(h, vq.lagen_grenze(w.stange_radius, q_p, radius, tiefer)), w.r_tiefste
            )
            if stufen_quer:
                h = h + _stufen_hoeher(
                    netz, laengs, radial, stufen_quer, richtung_p, q_p, h, stelle_p, aussen_teil,
                    zugabe, radius,
                )  # fmt: skip
            return float(np.max(h))

        # Dort steht die Flanke den Sicherheitsabstand vor der Stange (vor_der_stange): Mit 0,5 mm
        # kam der Eilgang hinab dem Material vor dem Teil bis 1,13 mm nahe (Bund in Ø 40).
        luft_vorn = w.a_stange_vorne + radius + vor_der_stange(w.sicherheit)
        von = 0
        for psi0, richtung, reihen, stellen, m, n_s in stuecke_lage:
            if True:  # (Einrückung wie die Sammelschleife – je Stück seine Zeilen)
                q_m, a_m = q_alle[von : von + m * n_s], a_alle[von : von + m * n_s]
                x = x_alle[von : von + m * n_s]
                von += m * n_s
                davor_g = vq.lagen_grenze(w.stange_radius, q_m, radius, tiefer - w.zustellung)
                leer = rest.leer(a_m, x, np.full(m * n_s, psi0), q_m, radius)
                # Nötig, wo in der Stange (vor ihr ist Luft) unter der Lage davor noch etwas steht.
                noetig_m = (
                    (x < davor_g - BAHN_TOLERANZ) & ~leer & (a_m <= w.a_stange_vorne + GLEICH)
                )
                x, noetig_m, leer = (v.reshape(m, n_s) for v in (x, noetig_m, leer))
                zeilen = [z for z in range(m) if noetig_m[z].any()]
                if not zeilen:
                    continue
                # Alle Zeilen des Stücks gleich lang (bis zur hintersten nötigen Stelle): So geht
                # es hinten nur quer zur nächsten Zeile, nicht schräg durchs Material.
                bis = max(int(np.flatnonzero(noetig_m[z]).max()) for z in zeilen)
                psi_jetzt = psi0 + 360.0 * round((punkte[-1].phi - psi0) / 360.0)
                # Ist der Sektor in dieser Lage eine Gasse – Wand links und rechts, vorn offen –,
                # fährt er als offene Nut: D-Bögen von vorn aus der Luft (Manuel, 2026-10-18 am
                # Ring: „auch hier einfach wellen fahren .. ausen ist doch frei“).
                als_nut = w.sektor_wellen and _sektor_nut(
                    netz, laengs, radial, w, geformt, zugabe, richtung, psi_jetzt,
                    float(reihen[0]) - radius, float(reihen[-1]) + radius, stellen, lage,
                    teil_vorne, teil_hinten, a_ende, sicher, stufen_quer, aussen_teil,
                )  # fmt: skip
                if als_nut:
                    _eilgang(punkte, a_anfang, sicher, psi_jetzt)
                    punkte.extend(als_nut)
                    gefahren = 1
                    continue
                _eilgang(punkte, a_anfang, sicher, psi_jetzt)
                hin = True
                for nr, z in enumerate(zeilen):
                    q = float(reihen[z])
                    a_z, x_z = stellen[: bis + 1], x[z, : bis + 1]
                    frei_z = _quer_schrupp_frei(
                        a_z, x_z, np.full(bis + 1, q), np.full(bis + 1, psi_jetzt), radius,
                        w.stange_radius, leer[z, : bis + 1],
                    )  # fmt: skip
                    if not hin:
                        a_z, x_z, frei_z = a_z[::-1], x_z[::-1], frei_z[::-1]
                    fest = np.flatnonzero(frei_z[:-1] != frei_z[1:]).tolist()
                    bleibt = _zusammengefasst(
                        x_z, max(BAHN_TOLERANZ, spiel), abstand, fest, innen=spiel
                    )
                    x_b = _gehoben(x_z, bleibt)
                    if nr == 0 or w.nur_gleichlauf:
                        # Von vorn aus der Luft: im Eilgang über den Anfang und hinab – nur, wo die
                        # Flanke vor der Stirn der Stange steht (das Raster lag bis 0,25 mm dahinter).
                        a_ein = max(float(a_z[0]), luft_vorn)
                        punkte.append(Punkt(True, a_ein, sicher, psi_jetzt, q=q))
                        punkte.append(Punkt(True, a_ein, float(x_b[0]), psi_jetzt, q=q))
                        erster = 1 if a_ein <= float(a_z[0]) + GLEICH else 0
                        taucht = False
                    else:
                        # Quer zur nächsten Zeile im Vorschub, hinten wie vorn – auf der Höhe,
                        # die die Hüllfläche dazwischen verlangt: erst hoch, dann quer, dann in
                        # die Zeile.
                        vorher = punkte[-1]
                        hoehe = max(
                            vorher.r,
                            float(x_b[0]),
                            quer_hoehe(richtung, vorher.a, vorher.q, q),
                        )
                        if hoehe > vorher.r + BAHN_TOLERANZ:
                            punkte.append(Punkt(False, vorher.a, hoehe, psi_jetzt, q=vorher.q))
                        # Von oben senkrecht in die Zeile: mit dem Eintauchvorschub (Gegenleser zu
                        # P-59 – bis eine Zustellung tief in den ungeschnittenen Streifen).
                        taucht = hoehe > float(x_b[0]) + BAHN_TOLERANZ
                        if taucht:
                            punkte.append(Punkt(False, vorher.a, hoehe, psi_jetzt, q=q))
                        erster = 0
                    for nr_p, (i, x_i) in enumerate(
                        zip(bleibt[erster:], x_b[erster:], strict=True)
                    ):
                        punkte.append(
                            Punkt(
                                False,
                                float(a_z[i]),
                                float(x_i),
                                psi_jetzt,
                                eintauchen=taucht and nr_p == 0,
                                q=q,
                                frei=bool(frei_z[i]),
                            )
                        )
                    if w.nur_gleichlauf:
                        punkte.append(Punkt(True, float(a_z[-1]), sicher, psi_jetzt, q=q))
                    else:
                        hin = not hin
                if not w.nur_gleichlauf:
                    punkte.append(Punkt(True, punkte[-1].a, sicher, psi_jetzt, q=punkte[-1].q))
                gefahren = 1
        return gefahren

    if w.querachse:
        spirale_ = (a, k, herkunft, ringe_spirale, je_umdrehung, drehung, phi_werte)
        rahmen_ = (a_werte, teil_hinten, teil_vorne, a_anfang, a_ende, sicher)
        aussen_teil = vh.teil_aussen(netz, laengs, radial)
        abstand = int(round(HOECHSTENS_GRAD / schritt_phi))
        spiel = schrupp_spiel(w.aufmass)
        sektor_y = None
        if w.sektoren_y and w.nur_noetig:

            def sektor_y(lage, rest, ziel):
                # `ziel`: die Punktliste des Durchgangs - im zweiten mit tieferen Lagen eine
                # andere als `punkte` (P-2026-10-18-63: sonst landeten die Zeilen in der
                # falschen Liste, und die Lagen fehlten in der Bahn).
                sektor = sektoren(lage)
                if sektor is None:
                    return None
                gefahren_y = sektor_lage_y(lage, *sektor, rest, ziel)
                # Fuhr die Lage nichts, die Spirale – nie eine Lage still auslassen.
                return gefahren_y or None

        gefahren = _schruppen_quer(
            punkte, netz, laengs, radial, w, spirale_, rahmen_, lagen, schritt_phi, stufen_quer,
            sektor_y=sektor_y,
        )  # fmt: skip
        if 0 < lagen < gefahren:
            # Neben dem Strahl hält die Grenze je Lage (vierachs_quer.lagen_grenze) höher als
            # auf ihm: Mit gleich tiefen Lagen bis genau ans Teil blieb seitlich ein dünner Rest
            # für eine Lage mehr (an einer Welle Ø 60 in Ø 80, ap 2: sechs statt fünf). Dann
            # gleich tief so, dass die geplanten reichen – nie tiefer als ap (P-2026-10-12-149).
            tiefer = min(ap, w.zustellung * gefahren / lagen)
            if tiefer > w.zustellung + GLEICH:
                versuch = punkte[:1]
                # Die Sektoren mit Y rechnen mit `w` aus diesem Rahmen (sektoren, sektor_lage_y)
                # – für diesen Lauf mit der tieferen Zustellung (P-2026-10-18-63; P-59 ließ den
                # Lauf mit Y-Zeilen aus: an einer Abflachung drei statt zwei Lagen).
                w_vorher, w = w, replace(w, zustellung=tiefer)
                try:
                    weniger = _schruppen_quer(
                        versuch, netz, laengs, radial, w, spirale_, rahmen_, lagen, schritt_phi,
                        stufen_quer, sektor_y=sektor_y,
                    )  # fmt: skip
                finally:
                    w = w_vorher
                if weniger < gefahren:
                    punkte[:] = versuch
                    gefahren = weniger
        return Bahn(punkte, gefahren, r_min, hinten_frei, anstoss)
    versatz = 0  # die Spirale einer Lage beginnt, wo die letzte endete
    abstand = int(round(HOECHSTENS_GRAD / schritt_phi))
    spiel = schrupp_spiel(w.aufmass)
    gefahren = 0
    rest = _rest_neu(w) if lagen > 1 else None
    for lage in range(1, lagen + 1):
        sektor = sektoren(lage)
        if sektor is not None:
            gefahren += sektor_lage(lage, *sektor, rest)
            # Die Rundachse steht, wo die letzte Zeile endete: Eine Spirale danach beginnt dort
            # (sonst drehte ihr erster Satz im Vorschub bis zu einer Umdrehung in der Luft).
            versatz = int(round(punkte[-1].phi / (drehung * schritt_phi)))
            continue
        unten = boden(versatz)
        ende = len(a)
        if lage > 1 and w.nur_noetig:
            # Wie mit der Querachse (_schruppen_quer): nur so weit, wie die Lage davor noch über
            # der Hüllfläche blieb – am Nasen-Testteil mit 5 mm Zustellung fuhren die zwölf Lagen
            # 24 m durch Luft im Vorschub.
            davor = w.stange_radius - (lage - 1) * w.zustellung
            noetig = np.flatnonzero(unten < davor - BAHN_TOLERANZ)
            if not len(noetig):
                break  # die tieferen sind es dann auch nicht
            bis_a = float(a[noetig[-1]]) - w.fraeser_radius - w.steigung
            ende = int(np.flatnonzero(a >= bis_a).max()) + 1
        r = np.maximum(unten, w.stange_radius - lage * w.zustellung)
        phi = drehung * (versatz + k) * schritt_phi
        a_l, r, phi, unten_l = a[:ende], r[:ende], phi[:ende], unten[:ende]
        # Frei, wo die Hüllfläche nicht unter der Stange liegt: Dort steht nie etwas. (Dass die
        # Lage davor schon bis auf die Hüllfläche kam, reicht nicht – an steilen Flanken lässt
        # die Spirale bis 0,7 mm stehen, nachgefahren im Modell der Stange.)
        leer = unten_l >= w.stange_radius - LEER
        if rest is not None and lage > 1:
            # Und wo die Lagen davor schon alles genommen haben (P-2026-10-12-150): Liegt die
            # Hüllfläche über der Lage, fährt sie die Fläche noch einmal ab – am Nasen-Testteil
            # 1,8 m im Vorschub durch Luft, mit der Querachse 5,3 von 16,6 m.
            leer = leer | rest.leer(a_l, r, phi, np.zeros(len(a_l)), w.fraeser_radius)
        frei = _frei(a_l, r, phi, leer)
        anfang_lage = len(punkte)
        # Es bleiben die Punkte, zwischen denen die Gerade über allen anderen liegt – höchstens
        # das Spiel darüber (schrupp_spiel): Die Hüllfläche folgt den Facetten des Netzes um
        # Tausendstel, und jeder davon als Knick ließ alle 1–2° einen Satz stehen. Dazu, wo ein
        # Ring beginnt oder endet (a knickt) und wo es frei wird oder aufhört, frei zu sein.
        fest = set((np.flatnonzero(_a_knicke(a_l)) + 1).tolist()) if len(a_l) > 2 else set()
        fest.update(np.flatnonzero(frei[:-1] != frei[1:]).tolist())
        bleibt = _zusammengefasst(r, max(BAHN_TOLERANZ, spiel), abstand, sorted(fest), innen=spiel)
        for i, r_i in zip(bleibt, _gehoben(r, bleibt), strict=True):
            punkte.append(Punkt(False, float(a_l[i]), r_i, float(phi[i]), frei=bool(frei[i])))
        versatz += int(k[ende - 1])
        # Gekürzt: erst radial hinaus – der Weg zum Ende der Stange liefe sonst schräg durchs Teil.
        punkte.append(
            Punkt(True, a_ende if ende == len(a) else float(a_l[-1]), sicher, float(phi[-1]))
        )
        punkte.append(Punkt(True, a_anfang, sicher, float(phi[-1])))
        gefahren += 1
        if rest is not None and lage < lagen:
            rest.fahren(punkte, anfang_lage, w.form if w.form is not None else w.fraeser_radius)
    return Bahn(punkte, gefahren, r_min, hinten_frei, anstoss)


def _quer_schrupp_frei(a, x, q, psi, radius, stange_radius, leer_auch=None):
    """Je Stellung des Schruppfräsers mit der Querachse: Ist das Stück dorthin frei (_frei)? Frei,
    wo er die Stange gar nicht erreicht – wie ohne Querachse, wo die Hüllfläche nicht unter der
    Stange liegt: Die Stirn reicht quer von q − R bis q + R, ihr nächster Punkt zur Achse liegt
    bei (x, max(0, |q| − R)); über der Stirn ist er weiter weg, hinter der Achse (x < 0) zählt
    der Schaft auf ihrer Höhe. Manuels CLX mit Y schruppt mit der Querachse – „im Freien
    schnell“ (P-2026-10-05) galt dort nicht (P-2026-10-11-04). `leer_auch`: je Stellung auch leer
    (im Rest der Lagen davor nichts mehr unter der Stirn, _Rest.leer)."""
    x, q = np.asarray(x, dtype=float), np.asarray(q, dtype=float)
    quer = np.maximum(np.abs(q) - radius, 0.0)
    abstand = np.where(x >= 0.0, np.hypot(np.maximum(x, 0.0), quer), quer)
    leer = abstand >= stange_radius - LEER
    if leer_auch is not None:
        leer = leer | np.asarray(leer_auch, dtype=bool)
    return _frei(a, x, psi, leer)


def _rest_neu(w):
    """Der Rest beim Schruppen (_Rest): die ganze Stange, längs über die ganze Bahn."""
    return _Rest(w.stange_radius, w.a_futter - w.fraeser_radius - 5.0, w.a_stange_vorne + 5.0)


class _Rest:
    """Was nach den Lagen davor noch steht (P-2026-10-12-150): restmaterial.Stange – ein Radius je
    Strahl, das Äußerste; an Überhängen sieht sie mehr, nie weniger als da ist. leer() sagt je
    Stellung, ob über der Stirn (mit FREI_RAND rundum) nichts mehr steht: dann ist die Lage dort
    Luft und fährt im Freivorschub (_frei)."""

    def __init__(self, radius, a_von, a_bis):
        from . import restmaterial as rm

        self.stange = rm.Stange(radius, a_von, a_bis)
        self._fenster = None

    def fahren(self, punkte, von, fraeser):
        """Fährt die Sätze punkte[von:] (ab dem Satz davor) in den Rest."""
        stueck = punkte[max(von - 1, 0) :]
        paare = [(p, n) for p, n in zip(stueck, stueck[1:], strict=False) if not n.eilgang]
        if paare:
            self.stange.fahre_stuecke(
                [(p.a, p.r, p.phi, p.q) for p, _n in paare],
                [(n.a, n.r, n.phi, n.q) for _p, n in paare],
                fraeser,
            )
        self._fenster = None

    def _hoechstes_laengs(self, halb):
        """Je Zelle das Höchste des Rests in ± `halb` Zellen längs (gemerkt bis zum nächsten
        fahren())."""
        if self._fenster is not None and self._fenster[0] == halb:
            return self._fenster[1]
        r = self.stange.r
        laengs = r.copy()
        for d in range(1, halb + 1):
            laengs[d:] = np.maximum(laengs[d:], r[:-d])
            laengs[:-d] = np.maximum(laengs[:-d], r[d:])
        self._fenster = (halb, laengs)
        return laengs

    def stand(self, zeilen_a, n, schritt_phi):
        """(Zeilen, n): so hoch steht der Rest je Zeile (a) und Winkelschritt (n Schritte zu
        `schritt_phi` Grad) – das Äußerste auf dem Strahl, nie weniger als da ist."""
        st = self.stange
        ia = np.clip(
            np.rint((np.asarray(zeilen_a, dtype=float) - st.a[0]) / (st.a[1] - st.a[0])),
            0,
            len(st.a) - 1,
        ).astype(np.int64)
        j = (
            np.rint(np.arange(n) * math.radians(schritt_phi) / st._schritt_phi).astype(np.int64)
            % st.r.shape[1]
        )
        return st.r[ia][:, j]

    def neben(self, a_von, a_nach, psi, radius):
        """So hoch längs der Werkzeugachse (unter ψ rad) steht der Rest noch, wo die Stirn auf dem
        Schritt längs von a_von nach a_nach neu hinkommt – −∞, wo nichts mehr steht (0 im Rest
        sagt nichts über Zeilen unter der Achse; ihr Rand genau auf einer Zelle nimmt nichts)."""
        st = self.stange
        von, bis = np.searchsorted(st.a, [a_nach - radius, a_nach + radius])
        delta = st.phi - psi
        r = st.r[von:bis]
        quer = (r * np.sin(delta)) ** 2
        laengs = st.a[von:bis, None]
        neu = (r > FREI_REST) & ((laengs - a_nach) ** 2 + quer < (radius - GLEICH) ** 2)
        neu &= (laengs - a_von) ** 2 + quer > radius**2
        return float((r * np.cos(delta)).max(where=neu, initial=-math.inf))

    def leer(self, a, x, psi, q, radius):
        """Je Stellung (Spitze x längs der Werkzeugachse unter ψ Grad, quer um q, an der Stelle
        a): Steht im Rest nichts mehr über der Stirn? Auf jedem Strahl, den die Stirn (Radius +
        FREI_RAND) quer überdeckt – unter ihr und über ihr bis zum Rand der Stange –, längs ± so
        viel: das Äußerste des Rests ρ, längs der Werkzeugachse ρ · cos Δ (Δ der Winkel zwischen
        Strahl und Achse), nicht höher als die Spitze. (Unter einer ebenen Stirn liegt der Rest
        neben der Achse bei x ÷ cos Δ – genau auf ihrer Ebene.) Nahe der Achse (x unter dem
        Radius) nie."""
        a, x, psi, q = (np.asarray(v, dtype=float) for v in (a, x, psi, q))
        st = self.stange
        breit = radius + FREI_RAND
        schritt_a = float(st.a[1] - st.a[0])
        laengs = self._hoechstes_laengs(int(math.ceil(breit / schritt_a)) + 1)  # + die Rundung
        n_phi = st.r.shape[1]
        schritt_phi = 2 * math.pi / n_phi
        weit = x > breit
        hoch = np.maximum(x, breit)
        rand = max(st.radius, 1.0)
        # Die Strahlen unter der Stirn und über ihr bis zum Rand der Stange – quer versetzt
        # reicht der Schaft über der Stirn an Strahlen näher an der Werkzeugachse.
        achse = np.radians(psi)
        von = achse + np.minimum(np.arctan2(q - breit, hoch), np.arctan2(q - breit, rand))
        bis = achse + np.maximum(np.arctan2(q + breit, hoch), np.arctan2(q + breit, rand))
        j0 = np.floor(np.mod(von, 2 * math.pi) / schritt_phi).astype(np.int64)
        laenge = np.clip(np.ceil((bis - von) / schritt_phi).astype(np.int64) + 2, 1, n_phi)
        ia = np.clip(np.rint((a - st.a[0]) / schritt_a).astype(np.int64), 0, len(st.a) - 1)
        hoechstes = np.full(len(a), -np.inf)
        for versatz in range(int(laenge[weit].max()) if weit.any() else 0):
            m = weit & (versatz < laenge)
            j = (j0[m] + versatz) % n_phi
            delta = j * schritt_phi - achse[m]
            hoechstes[m] = np.maximum(hoechstes[m], laengs[ia[m], j] * np.cos(delta))
        drin = (a >= st.a[0]) & (a <= st.a[-1])
        return weit & drin & (hoechstes <= x + FREI_REST)


def _stufen_hoeher(
    netz, laengs, radial, stufen, richtung, q_s, x_s, stelle, aussen, zugabe, radius
):
    """Um so viel höher muss die Spitze je Stellung (Richtung rad, Versatz quer q_s, Spitze x_s,
    Stelle längs), damit Schaft und Halter (`stufen`: ((Radius, ab der Spitze), …),
    Schruppwerte.oben) nicht ins Teil kommen – je Stufe gerechnet in der Stellung des Fräsers
    (P-2026-10-16-37). `aussen`: so weit reicht das Teil von der Stangenachse – reicht es nirgends
    bis an die Stufe, berührt sie es nicht."""
    hoeher = np.zeros(len(x_s))
    for r_s, ab in stufen:
        # Die Scheibe der Stufe liegt längs der Werkzeugachse x_s + ab von der Stangenachse –
        # jeder ihrer Punkte mindestens so weit. Reicht das Teil nirgends so weit hinaus, berührt
        # sie es nicht: nur die anderen rechnen (am Geist sonst je Lage alle Stellungen ein
        # zweites Mal).
        nah = np.flatnonzero(x_s + ab - zugabe < aussen)
        if not len(nah):
            continue
        geformt = ff.scheibe(max(r_s, radius) + zugabe)
        hoehe = vh.je_stellung(netz, laengs, radial, geformt, richtung[nah], q_s[nah], stelle[nah])
        hoeher[nah] = np.maximum(
            hoeher[nah], np.nan_to_num(hoehe + zugabe - ab - x_s[nah], neginf=0.0)
        )
    return hoeher


def _kreis_gruppen(spalten, n):
    """Die Spalten (aufsteigende Indizes 0 … n−1 rundum) in zusammenhängenden Gruppen, über die
    Naht bei n hinweg (die Indizes dann fortlaufend ≥ n): [[j, j+1, …], …]."""
    spalten = [int(j) for j in spalten]
    if not spalten:
        return []
    gruppen, gruppe = [], [spalten[0]]
    for j in spalten[1:]:
        if j == gruppe[-1] + 1:
            gruppe.append(j)
        else:
            gruppen.append(gruppe)
            gruppe = [j]
    gruppen.append(gruppe)
    if len(gruppen) > 1 and gruppen[0][0] == 0 and gruppen[-1][-1] == n - 1:
        erste = gruppen.pop(0)
        gruppen[-1].extend(j + n for j in erste)
    return gruppen


def _schruppen_quer(
    punkte, netz, laengs, radial, w, spirale, rahmen_, lagen, schritt_phi, stufen=(), sektor_y=None
):
    """Die Lagen von „Rundum schruppen“ mit der Querachse (P-2026-10-03-23): je Lage der Plan
    einer Kugel mit dem Radius des Fräsers (_quer_plan auf ihrer Hüllfläche mit Aufmaß), die
    Stellungen und Höhen des Fräsers aus seiner Hüllfläche (vierachs_quer.stellungen), je Lage
    nicht tiefer als die Zustellung unter die Stange (vierachs_quer.lagen_grenze). Mehr Lagen als
    rundum, wenn die Grenze die letzte noch über dem Teil hält. `stufen`: Schaft und Halter
    ((Radius, ab der Spitze), Schruppwerte.oben) – die Spitze nur so tief, dass keins davon ins Teil
    kommt, je Stufe gerechnet in der Stellung des Fräsers (Richtung, Versatz quer). Bis
    P-2026-10-16-37 auf dem Strahl durch die Stangenachse: Neben der schmalen Nase traf der das
    Teil, der versetzte Fräser nicht – der Schaft hielt die Spitze zu Unrecht oben, und die Kugel
    nahm danach bis 16,8 mm² je mm. `sektor_y(lage, rest, punkte)`: steht über der Lage nur noch in
    Sektoren etwas, fährt es sie als Zeilen mit Y bei stehender Rundachse (sektor_lage_y, W-026)
    und gibt zurück, ob sie Punkte bekam – sonst None, dann die Spirale. Gibt die Zahl der Lagen
    zurück."""
    a, k, herkunft, ringe_spirale, je_umdrehung, drehung, phi_werte = spirale
    a_werte, teil_hinten, teil_vorne, a_anfang, a_ende, sicher = rahmen_
    radius = w.fraeser_radius
    form = w.form if w.form is not None else ff.scheibe(radius)
    kugel = ff.kugel(radius).mit_aufmass(w.aufmass)
    zugabe = w.aufmass + netz.toleranz + RAND
    huelle = _hinten_gerade(
        vh.fraeser(netz, laengs, radial, kugel, a_werte, phi_werte), teil_hinten
    )
    rundum = np.arange(je_umdrehung)
    ring_r = []
    for stelle in ringe_spirale:
        zeile = vh.fraeser(netz, laengs, radial, kugel, np.array([stelle]), phi_werte).r[0]
        if stelle < teil_hinten:  # hinter dem Teil: das Ende gerade weiter
            gerade = huelle.bei(np.full(je_umdrehung, stelle), rundum)
            zeile = np.where(np.isfinite(gerade), gerade, zeile)
        ring_r.append(zeile)
    abstand = int(round(HOECHSTENS_GRAD / schritt_phi))
    aussen = vh.teil_aussen(netz, laengs, radial)  # so weit reicht das Teil von der Stangenachse
    kugelform = form.nur_kugel
    spiel = schrupp_spiel(w.aufmass)

    def final_check(tiefer):
        """_final_check for a layer: not deeper than its limit, shank and holder off the part."""

        def more(a_s, q_s, psi_s, height, extra):
            limit = vq.lagen_grenze(w.stange_radius, q_s, radius, tiefer)
            height = np.maximum(height, np.maximum(limit, w.r_tiefste) - (zugabe - extra))
            if stufen:
                height = height + _stufen_hoeher(
                    netz, laengs, radial, stufen, np.radians(np.mod(psi_s, 360.0)), q_s, height,
                    np.clip(a_s, teil_hinten, teil_vorne), aussen, extra, radius,
                )  # fmt: skip
            return height

        return _final_check(
            netz, laengs, radial, form, zugabe, teil_hinten, teil_vorne,
            max(QUER_TIEFER, spiel), more,
        )  # fmt: skip

    def lage_rechnen(versatz, tiefer):
        def around(columns):
            """The height of the plan at the places of the spiral, so many columns further round."""
            at = (drehung * (versatz + k) + columns) % je_umdrehung
            r = _ring_radien(huelle.bei(a, at), herkunft, at, ring_r, je_umdrehung) + zugabe
            return np.where(np.isfinite(r), r, w.stange_radius)  # trifft nichts: oben

        r = around(0)
        winkel = drehung * (versatz + k) * schritt_phi
        # The slope round the part, at the place of each point (as _ableitung). Along the spiral
        # the envelope climbs at a shoulder, too, in steps – its raster runs along the axis every
        # 0.25 mm –, and Y swung out and back at every step, even on a plain stepped shaft.
        slope = (8.0 * (around(1) - around(-1)) - around(2) + around(-2)) / (
            12.0 * math.radians(schritt_phi)
        )
        a_p, x_p, q_p, psi_p, fest, normale = _quer_plan(
            a, r, winkel, radius, schritt_phi, stetig=w.stetig, slope=slope
        )
        psi_p, x_p, q_p = vq.stellungen(
            netz, laengs, radial, form, zugabe, a_p, x_p, q_p, psi_p, teil_hinten, teil_vorne
        )
        a_p, x_p, q_p, psi_p, fest, normale = _heben_vor_drehen(a_p, x_p, q_p, psi_p, fest, normale)
        grenze = vq.lagen_grenze(w.stange_radius, q_p, radius, tiefer)
        if stufen:  # Schaft und Halter nicht ins Teil – in der Stellung des Fräsers
            # Gerechnet in der nächsten Rasterrichtung (wie vierachs_quer.stellungen), die Spitze
            # dorthin umgerechnet: dieselbe Spitze, die Achse um höchstens den halben Raster
            # gedreht.
            psi_s = np.round(psi_p / vq.PSI_RASTER) * vq.PSI_RASTER
            richtung = np.radians(np.mod(psi_s, 360.0))
            d = np.radians(psi_p - psi_s)
            q_s = x_p * np.sin(d) + q_p * np.cos(d)
            x_s = x_p * np.cos(d) - q_p * np.sin(d)
            stelle = np.clip(a_p, teil_hinten, teil_vorne)
            x_p = x_p + _stufen_hoeher(
                netz, laengs, radial, stufen, richtung, q_s, x_s, stelle, aussen, zugabe, radius
            )
        x = np.maximum(np.maximum(x_p, grenze), w.r_tiefste)
        noch = bool(np.any(grenze > x_p + BAHN_TOLERANZ))
        return a_p, x, x_p, q_p, psi_p, fest, normale, noch

    versatz = 0
    lage = gefahren = 0
    rest = _rest_neu(w)
    while True:
        lage += 1
        if sektor_y is not None and lage >= 2:
            anfang_lage = len(punkte)
            im_sektor = sektor_y(lage, rest, punkte)
            if im_sektor is not None:
                # Die Lage fuhr Zeilen in den Sektoren; die Spirale danach beginnt, wo die
                # Rundachse steht (_quer_ausgeben rechnet den Winkel fortlaufend).
                gefahren += im_sektor
                rest.fahren(punkte, anfang_lage, form)
                if lage >= lagen + QUER_MEHR_LAGEN:
                    return gefahren
                continue
        a_p, x, x_p, q_p, psi_p, fest, normale, noch = lage_rechnen(versatz, lage * w.zustellung)
        if lage > 1 and w.nur_noetig:
            # Nur so weit, wie die Lage davor noch über der Hüllfläche blieb (P-2026-10-11-57):
            # Wo sie sie schon erreicht hat, fährt diese dieselbe Fläche noch einmal ab – am
            # Nasen-Testteil die halbe zweite und fast die ganze dritte Lage durch Luft im
            # Vorschub. Die Spirale läuft von vorne nach hinten: hinter der letzten Stelle, die
            # sie braucht (und Fräserradius und Steigung dahinter), endet sie.
            davor = vq.lagen_grenze(w.stange_radius, q_p, radius, (lage - 1) * w.zustellung)
            noetig = np.flatnonzero(np.maximum(x_p, w.r_tiefste) < davor - BAHN_TOLERANZ)
            if not len(noetig):
                if not noch or lage >= lagen + QUER_MEHR_LAGEN:
                    return gefahren
                versatz += int(k[-1])
                continue
            bis_a = float(a_p[noetig[-1]]) - radius - w.steigung
            ende = int(np.flatnonzero(a_p >= bis_a).max()) + 1
            a_p, x, q_p, psi_p = a_p[:ende], x[:ende], q_p[:ende], psi_p[:ende]
            normale = normale[:ende]
            fest = [f for f in fest if f < ende]
            schritte = int(k[np.flatnonzero(a >= bis_a).max()])  # so weit kam die Spirale
        else:
            schritte = int(k[-1])
        anfang_lage = len(punkte)
        _quer_ausgeben(
            punkte,
            a_p,
            x,
            q_p,
            psi_p,
            fest,
            sicher,
            abstand,
            drehung,
            (radius if kugelform else 0.0),
            toleranz=max(BAHN_TOLERANZ, spiel),
            innen=max(QUER_INNEN, spiel),
            # Frei auch, wo die Lagen davor schon alles genommen haben (P-2026-10-12-150).
            frei=_quer_schrupp_frei(
                a_p,
                x,
                q_p,
                psi_p,
                radius,
                w.stange_radius,
                rest.leer(a_p, x, psi_p, q_p, radius) if lage > 1 else None,
            ),
            normale=normale,
            check=final_check(lage * w.zustellung),
        )
        punkte.append(Punkt(True, a_anfang, sicher, punkte[-1].phi))
        gefahren += 1
        rest.fahren(punkte, anfang_lage, form)
        versatz += schritte
        if lage >= lagen and not noch:
            return gefahren
        if lage >= lagen + QUER_MEHR_LAGEN:
            return gefahren


def _rampe(a, r, phi, von, bis, oben, w):
    """Die Rampe ins Material am Anfang des Stücks von..bis: von `oben` über dem Punkt von längs
    der Bahn hinab, mit dem Eintauchwinkel gegen sie, hin und her, bis sie die Bahn r erreicht
    – dann auf ihr zurück zum Anfang: [(a, r, φ)] ohne den Anfang. So fräst sie weg, was unter
    ihr stehen blieb."""
    steil = math.tan(math.radians(w.eintauchwinkel if w.eintauchwinkel > 0 else EINTAUCHWINKEL))
    hoehe = oben
    ergebnis = []
    i, richtung = von, 1
    for _ in range(RAMPE_HOECHSTENS * (bis - von + 1)):
        j = i + richtung
        if not von <= j <= bis:  # am Ende des Stücks: kehrt um
            richtung = -richtung
            j = i + richtung
        bogen = max(hoehe, float(r[j])) * math.radians(float(phi[j] - phi[i]))
        hoehe -= steil * math.hypot(float(a[j] - a[i]), bogen)
        if hoehe <= r[j]:
            zurueck = range(j, von - 1, -1)
            ergebnis.extend((float(a[m]), float(r[m]), float(phi[m])) for m in zurueck)
            return ergebnis
        ergebnis.append((float(a[j]), hoehe, float(phi[j])))
        i = j
    ergebnis.append((float(a[von]), float(r[von]), float(phi[von])))  # nie unten: senkrecht
    return ergebnis


def kehren(punkte):
    """(Kehren, Rampen) einer Bahn ([Punkt]): Rampen sind die Einfahrten – nach einem Eilgang die
    Vorschubsätze, die die Spitze zur Achse senken, bis der erste nicht mehr senkt (wo die Bahn
    danach der Fläche folgt und dabei sinkt, ist das keine Einfahrt); eine Kehre ist eine Rampe,
    die dabei umkehrt (Zickzack) – gerechnet abgewickelt: längs a, quer der Weg auf dem Umfang
    r · φ plus der Versatz q (wie pruefstand.kehren_im_programm für 3 Achsen; Manuel,
    2026-10-16: „das auch wirklich alle zickzack fahrten weg sind“)."""
    anzahl_kehren = rampen = 0
    einfahrt = in_rampe = gekehrt = False
    richtung = None
    for von, nach in zip(punkte, punkte[1:], strict=False):
        if nach.eilgang:
            einfahrt, in_rampe = True, False
            continue
        if not einfahrt:
            continue
        dphi = math.radians(nach.phi - von.phi)
        # Gegen das Teil längs der Werkzeugachse: Steht die Spitze quer versetzt (q), schiebt das
        # Drehen sie auch längs der Achse (−q · Δφ). Am Geist dreht „Rundum schlichten“ so um den
        # Berührpunkt (r fällt, die Spitze bleibt am Teil) – das ist keine Einfahrt.
        if nach.r - von.r - (von.q + nach.q) / 2 * dphi >= -GLEICH:
            einfahrt = in_rampe = False  # unten: was jetzt sinkt, folgt der Fläche
            continue
        if nach.eintauchen and abs(nach.a - von.a) + abs(nach.phi - von.phi) < GLEICH:
            continue  # senkrecht bis ans Material: noch keine Rampe
        if not in_rampe:
            rampen += 1
            richtung, gekehrt = None, False
        mitte = (von.r + nach.r) / 2
        da = nach.a - von.a
        dt = mitte * dphi + (nach.q - von.q)
        lang = math.hypot(da, dt)
        if lang > GLEICH:
            jetzt = (da / lang, dt / lang)
            umgekehrt = (
                jetzt[0] * richtung[0] + jetzt[1] * richtung[1] < -0.5 if richtung else False
            )
            if umgekehrt and not gekehrt:
                anzahl_kehren += 1
                gekehrt = True
            richtung = jetzt
        in_rampe = True
    return anzahl_kehren, rampen


def _laenge(a, r, phi, von, bis):
    """Wie lang das Stück von..bis der Bahn an der Spitze ist (mm)."""
    bogen = r[von:bis] * np.diff(np.radians(phi[von : bis + 1]))
    return float(np.sum(np.hypot(np.diff(a[von : bis + 1]), bogen)))


def _stuecke(im):
    """[(von, bis)] – die Läufe, in denen `im` wahr ist (Punktnummern, bis einschließlich)."""
    rand = np.diff(np.concatenate([[0], np.asarray(im, dtype=np.int8), [0]]))
    return list(
        zip(
            np.flatnonzero(rand == 1).tolist(),
            (np.flatnonzero(rand == -1) - 1).tolist(),
            strict=True,
        )
    )


def _eilgang(punkte, a, r, phi):
    """Im Eilgang nach (a, r, φ) – eine lange Drehung in Schritten von höchstens
    HOECHSTENS_GRAD, wie die Bahn selbst."""
    vorher = punkte[-1]
    schritte = max(1, int(math.ceil(abs(phi - vorher.phi) / HOECHSTENS_GRAD - 1e-9)))
    for m in range(1, schritte + 1):
        t = m / schritte
        punkt = Punkt(
            True,
            vorher.a + t * (a - vorher.a),
            vorher.r + t * (r - vorher.r),
            vorher.phi + t * (phi - vorher.phi),
        )
        if punkt != punkte[-1]:
            punkte.append(punkt)


# --- Mit gewählten Flächen: Zeilen hin und her (V4) -----------------------------------------
# Manuel (2026-09-30, zum Bild der Spirale mit Eilgängen rundum): „man kann ja auch einfach
# zurück drehen für so eine Fläche“. Jede Zeile liegt bei festem a und fährt nur über ihre
# Stücke im Bereich; am Ende geht es in der Tiefe einen Schritt längs zur nächsten Zeile und
# die Rundachse dreht zurück. Abgehoben wird nur, wo die nächste Zeile nicht dort weitergeht.


def _zeilen(bereich, a_von, a_bis, abstand, ringe=(), luecken=False):
    """Die Stellen längs der Zeilen im Bereich, von vorn nach hinten: gleich weit auseinander,
    höchstens `abstand`, die erste an seinem vorderen, die letzte an seinem hinteren Ende –
    nur zwischen a_von und a_bis; dazu die Ringe vor den Wänden (`ringe`). Mit `luecken` dazu
    je Stück des Bereichs ohne Zeile an einem seiner Enden eine (_uebersehene) – nur für die
    Sektoren beim Schruppen; das Schlichten in Zeilen braucht sie gleich weit."""
    belegt = bereich.drin.any(axis=1)
    if not belegt.any():
        return np.zeros(0)
    oben = min(float(bereich.a[belegt].max()), a_bis)
    unten = max(float(bereich.a[belegt].min()), a_von)
    if oben < unten - GLEICH:
        return np.zeros(0)
    anzahl = max(1, int(math.ceil((oben - unten) / abstand - 1e-9)))
    stellen = list(oben - (oben - unten) * np.arange(anzahl + 1) / anzahl)
    stellen += [ring for ring in ringe if unten - GLEICH <= ring <= oben + GLEICH]
    if luecken:
        stellen += _uebersehene(bereich, stellen, unten, oben)
    ergebnis = []
    for stelle in sorted(stellen, reverse=True):
        if not ergebnis or ergebnis[-1] - stelle > 1e-6:
            ergebnis.append(stelle)
    return np.array(ergebnis)


def _uebersehene(bereich, stellen, unten, oben):
    """Die Stellen, die zu den Zeilen `stellen` dazukommen, damit jedes Stück des Bereichs längs
    eine Zeile an seinem hinteren und eine an seinem vorderen Ende hat (in dessen Zelle): Je
    Winkel das Stück, dessen Ende keine Zeile hat, bekommt dort eine – von dort reicht die Stirn
    am weitesten nach hinten und nach vorn. Vorn fehlte sie: In einer Abflachung zwischen zwei
    Schultern stand davor auf bis zu 4,3 mm Länge das volle Material. An Manuels Ring ist die
    Stirnseite der Stange nur von einem 0,5 mm schmalen Band vor ihr aus zu erreichen (davor
    hält die Hüllfläche die Stirn über dem Teil); die gleich weiten Zeilen trafen es nicht, die
    Spirale schon."""
    a = bereich.a
    if len(a) < 2:
        return []
    schritt = float(a[1] - a[0])
    vorhanden = np.sort(np.asarray(stellen, dtype=float))
    neu, vorn = set(), set()
    for spalte in bereich.drin.T:
        if not spalte.any():
            continue
        for von, bis in _stuecke(spalte):
            a_von, a_bis = float(a[von]), float(a[bis])
            if a_bis < unten - GLEICH or a_von > oben + GLEICH:
                continue
            i = int(np.searchsorted(vorhanden, a_von - GLEICH))
            if i >= len(vorhanden) or vorhanden[i] > min(a_von + schritt, a_bis) + GLEICH:
                neu.add(round(min(max(a_von, unten), oben), 6))  # no row at the back end
            vorn.add((min(max(a_bis, unten), oben), max(a_bis - max(schritt, FRONT_OPEN), a_von)))
    # From the back, each front end without a row close behind it: One row serves all the pieces
    # that end within FRONT_OPEN in front of it.
    vorhanden = sorted([*vorhanden.tolist(), *neu])
    for a_bis, ab in sorted(vorn):
        i = bisect.bisect_left(vorhanden, ab - GLEICH)
        if i < len(vorhanden) and vorhanden[i] <= a_bis + GLEICH:
            continue
        bisect.insort(vorhanden, a_bis)
        neu.add(round(a_bis, 6))
    return sorted(neu)


def _bereiche(drin):
    """Die Stücke einer Zeile im Bereich: [(Anfang, Länge)] in Winkelschritten, nach dem Anfang
    geordnet; ein Stück über die Naht bei 0° reicht über das Ende hinaus; rundum [(0, N)]."""
    n = len(drin)
    if not drin.any():
        return []
    if drin.all():
        return [(0, n)]
    frei = int(np.flatnonzero(~drin)[0])  # die Stücke von einer Lücke aus gezählt
    gedreht = np.roll(drin, -frei)
    return sorted(((von + frei) % n, bis - von + 1) for von, bis in _stuecke(gedreht))


def _von_bis(von, bis):
    """Die Winkelschritte von `von` bis `bis`, beide dabei, in Schritten von ±1."""
    return np.arange(von, bis + (1 if bis >= von else -1), 1 if bis >= von else -1)


def _einzeln(drin, steigend, absteigend=False):
    """Die Fahrten für „nur im Gleichlauf“ (P-2026-10-02-24): jedes Stück jeder Zeile eine
    Fahrt für sich, alle in dieselbe Richtung (`steigend`: mit wachsenden Winkelschritten oder
    Stellen) – dazwischen hebt der Fräser ab und setzt am Anfang der nächsten neu ein. Die
    Zeilen der Reihe nach, `absteigend` von der letzten an. `drin` wie bei _fahrten()."""
    fahrten = []
    zeilen = range(drin.shape[0] - 1, -1, -1) if absteigend else range(drin.shape[0])
    n = drin.shape[1]
    for m in zeilen:
        for anfang, laenge in _bereiche(drin[m]):
            if laenge >= n:  # rundum: einmal ganz herum, endet, wo er begann
                js = _von_bis(0, n) if steigend else _von_bis(0, -n)
            else:
                letzte = anfang + laenge - 1
                js = _von_bis(anfang, letzte) if steigend else _von_bis(letzte, anfang)
            fahrten.append([("zeile", m, js)])
    return fahrten


def _fahrten(drin, ring=None, nah=None):
    """Wie die Zeilen hin und her gefahren werden: [[Teil, …], …] – je Fahrt, was ohne Abheben
    am Stück geht. Ein Teil ist ("zeile", m, js): Zeile m über die Winkelschritte js
    (fortlaufend), oder ("schritt", m, j): von Zeile m zur nächsten beim Winkelschritt j. Die
    Richtung wechselt von Zeile zu Zeile. `drin`: (Zeilen, N) – wo gefräst wird. Getrennte
    Stücke des Bereichs (zwei Abflachungen) fährt es nacheinander ganz – so hebt der Fräser nur
    zwischen ihnen ab, nicht in jeder Zeile. `ring`: +1 or −1 – rows all the way round are all
    driven with rising or falling angle (climb milling, the rotary axis never turns back).
    `nah` (_nah): where a row splits up or joins again, each branch in one go (_fahrten_verzweigt)
    if that takes fewer drives than row by row."""
    ergebnis = []
    for teil in _zusammenhaengend(drin):
        fahrten = _fahrten_eines(teil, ring)
        if nah is not None and len(fahrten) > 1:
            fahrten = min(fahrten, _fahrten_verzweigt(teil, ring, nah), key=len)
        ergebnis += fahrten
    return ergebnis


# mm – so much higher than one layer a strip may stand before the step into it lifts instead.
HOCH_AB = 0.2


def _nah(zeilen_a, fraeser_radius, hoehe, schritt_phi):
    """How far apart two passes can still cut the same material, for _fahrten(): (per row the
    first one before it within a cutter diameter, angle steps between them) – `hoehe`: the radii
    of the tip on these rows, the lowest reaches the furthest."""
    r = max(0.0, float(np.min(hoehe, initial=math.inf)))
    von = np.searchsorted(-zeilen_a, -zeilen_a - 2.0 * fraeser_radius + GLEICH)
    schritte = 2.0 * math.degrees(math.atan2(fraeser_radius, r)) / schritt_phi
    return von, int(math.ceil(schritte - 1e-9))


def _fahrten_verzweigt(drin, ring, nah):
    """_fahrten() for one connected piece of the region that splits up: from a row all the way
    round down one sector to its end, then the next sector – row by row the cutter would lift and
    turn to the next sector in every row. No row before the ones in front of it that it could cut
    into (`nah`, _nah): within reach no earlier row of this layer is left standing."""
    n = drin.shape[1]
    zeilen = [_bereiche(zeile) for zeile in drin]
    beginn = np.cumsum([0] + [len(zeile) for zeile in zeilen])  # per row its first piece
    stuecke = [(m, *stueck) for m, zeile in enumerate(zeilen) for stueck in zeile]
    _m, anfaenge, laengen = np.array(stuecke).T
    von, weit = nah
    fertig = np.zeros(len(stuecke), dtype=bool)

    def darf(nummer):
        """Is every piece that has to be milled before this one done?"""
        m, anfang, laenge = stuecke[nummer]
        davor = slice(beginn[min(von[m], max(m - 1, 0))], beginn[m])
        im_weg = (anfaenge[davor] - anfang) % n < laenge + weit
        im_weg |= (anfang - anfaenge[davor]) % n < laengen[davor] + weit
        return not (im_weg & ~fertig[davor]).any()

    fahrten = []
    while not fertig.all():
        # Lift: down into the first open piece from the front – no earlier row is left before it.
        jetzt = int(np.argmin(fertig))
        m, anfang, laenge = stuecke[jetzt]
        richtung = 1
        fahrt = [("zeile", m, _von_bis(anfang, anfang + laenge - 1))]
        if laenge >= n:
            richtung = ring if ring is not None else 1
            fahrt = [("zeile", m, _von_bis(0, richtung * n))]
        while jetzt is not None:
            fertig[jetzt] = True
            m, ende, jetzt = stuecke[jetzt][0] + 1, int(fahrt[-1][2][-1]), None
            # On into the next row without lifting, by the shortest way.
            wege = []
            for nummer in range(beginn[m], beginn[m + 1]) if m < len(zeilen) else ():
                if fertig[nummer] or not darf(nummer):
                    continue
                _m, anfang, laenge = stuecke[nummer]
                rundum = ring is not None and laenge >= n
                for neu in (ring,) if rundum else (-richtung, richtung):
                    teile = _anschluss(drin[m - 1], ende, anfang, laenge, neu, m, n)
                    if teile is not None:
                        weg = sum(len(js) for art, _m, js in teile if art == "zeile")
                        wege.append((weg - laenge, len(wege), nummer, neu, teile))
            if wege:
                _weg, _nummer, jetzt, richtung, teile = min(wege)
                fahrt.extend(teile)
        fahrten.append(fahrt)
    return fahrten


def _vor_hohem_abheben(fahrten, zeilen_a, hoehe, schritt_phi, rest, w):
    """The drives (_fahrten) cut where the step into the next row would run sideways into a strip
    that still stands over several layers: the last row reaches further back than the spiral of the
    layers before. There the cutter lifts and comes down from above. `rest` (_Rest): what stands
    after the layers before."""
    ergebnis = []
    for fahrt in fahrten:
        beginn = 0
        for i, (art, m, j) in enumerate(fahrt):
            if art != "schritt":
                continue
            j = int(j)
            psi = math.radians(j * schritt_phi)
            steht = rest.neben(*zeilen_a[[m, m + 1]], psi, w.fraeser_radius)
            if steht > hoehe[m + 1, j % hoehe.shape[1]] + w.zustellung + HOCH_AB:
                ergebnis.append(fahrt[beginn:i])
                beginn = i + 1
        ergebnis.append(fahrt[beginn:])
    return ergebnis


def _zwischen(v_zeilen, radius):
    """Die Prüfzeilen zwischen den Zeilen: (v, je die Nummer der Zeile davor) – nur, wo ein
    Hindernis zwischen zwei Zeilen tiefer als ZWISCHEN_GENAU unentdeckt bliebe, so dicht,
    dass es auch zwischen den Prüfzeilen nicht mehr ist."""
    dicht = math.sqrt(8.0 * radius * ZWISCHEN_GENAU)
    werte, von = [], []
    for m in range(len(v_zeilen) - 1):
        luecke = abs(float(v_zeilen[m + 1]) - float(v_zeilen[m]))
        if luecke * luecke <= 8.0 * radius * ZWISCHEN_GENAU:
            continue
        anzahl = int(math.ceil(luecke / dicht - 1e-9))
        for i in range(1, anzahl):
            werte.append(
                float(v_zeilen[m]) + (float(v_zeilen[m + 1]) - float(v_zeilen[m])) * i / anzahl
            )
            von.append(m)
    return np.array(werte), von


def _geteilt(fahrten, zwischen):
    """Die Fahrten, an jedem Schritt geteilt, der nicht frei ist (`zwischen`: (Zeilen − 1, N),
    zwischen Zeile m und m + 1 an der Stelle frei) – dort hebt der Fräser ab und setzt an der
    nächsten Zeile neu ein."""
    ergebnis = []
    for fahrt in fahrten:
        stueck = []
        for teil in fahrt:
            art, m, js = teil
            if art == "schritt" and not bool(zwischen[m, int(js) - 1]):
                if stueck:
                    ergebnis.append(stueck)
                stueck = []
                continue
            stueck.append(teil)
        if stueck:
            ergebnis.append(stueck)
    return ergebnis


def _zusammenhaengend(drin):
    """Die zusammenhängenden Stücke des Bereichs (Zeilen, N): je eins ein Feld wie `drin`, das
    nur sie hat – zusammen hängen Stücke benachbarter Zeilen, die sich rundum überlappen;
    geordnet nach ihrer ersten Zeile und ihrem ersten Winkel."""
    anzahl, n = drin.shape
    stuecke = [_bereiche(drin[m]) for m in range(anzahl)]
    eltern = {(m, k): (m, k) for m in range(anzahl) for k in range(len(stuecke[m]))}

    def wurzel(x):
        while eltern[x] != x:
            eltern[x] = eltern[eltern[x]]
            x = eltern[x]
        return x

    for m in range(1, anzahl):
        for k, (anfang, laenge) in enumerate(stuecke[m]):
            for k0, (anfang0, laenge0) in enumerate(stuecke[m - 1]):
                if (anfang0 - anfang) % n < laenge or (anfang - anfang0) % n < laenge0:
                    eltern[wurzel((m, k))] = wurzel((m - 1, k0))
    gruppen = {}
    for schluessel in sorted(eltern):
        gruppen.setdefault(wurzel(schluessel), []).append(schluessel)
    ergebnis = []
    for mitglieder in sorted(gruppen.values()):
        feld = np.zeros(drin.shape, dtype=bool)
        for m, k in mitglieder:
            anfang, laenge = stuecke[m][k]
            feld[m, (anfang + np.arange(laenge)) % n] = True
        ergebnis.append(feld)
    return ergebnis


def _fahrten_eines(drin, ring=None):
    """_fahrten() für ein zusammenhängendes Stück des Bereichs."""
    anzahl, n = drin.shape
    fahrten, fahrt, ende, richtung = [], None, 0, 1
    for m in range(anzahl):
        stuecke = _bereiche(drin[m])
        if not stuecke:
            if fahrt:
                fahrten.append(fahrt)
            fahrt = None
        if ring is not None and stuecke and stuecke[0][1] >= n:
            richtung = ring
        for nummer, (anfang, laenge) in enumerate(stuecke[::richtung]):
            teile = None
            if nummer == 0 and fahrt:
                teile = _anschluss(drin[m - 1], ende, anfang, laenge, richtung, m, n)
            if teile is None:
                if fahrt:
                    fahrten.append(fahrt)
                if laenge >= n:  # rundum
                    js = _von_bis(0, richtung * n)
                else:
                    letzte = anfang + laenge - 1
                    js = _von_bis(anfang, letzte) if richtung > 0 else _von_bis(letzte, anfang)
                fahrt = [("zeile", m, js)]
            else:
                fahrt.extend(teile)
            ende = int(fahrt[-1][2][-1])
        richtung = -richtung
    if fahrt:
        fahrten.append(fahrt)
    return fahrten


def _anschluss(davor, ende, anfang, laenge, richtung, m, n):
    """Die Teile, mit denen es in der Tiefe von Zeile m − 1 (endet beim Winkelschritt `ende`,
    `davor`: wo sie im Bereich ist) in Zeile m weitergeht, die über das Stück (anfang, laenge)
    in `richtung` fährt – oder None, wenn es nicht geht: dann hebt der Fräser ab. Liegt das
    Ende über dem Stück, geht es dort hinüber, fährt das Stück erst bis zu seinem Anfang und
    dann ganz; sonst zurück auf der alten Zeile bis über den Anfang des Stücks."""
    if laenge >= n:  # rundum: gleich hinüber und einmal herum
        return [("schritt", m - 1, ende), ("zeile", m, _von_bis(ende, ende + richtung * n))]
    anfang_ = anfang if richtung > 0 else anfang + laenge - 1  # wo das Stück beginnt
    darin = (ende - anfang) % n < laenge
    if darin:  # hinüber, bis zum Anfang des Stücks, dann ganz hindurch
        weit = ((ende - anfang_) * richtung) % n
        start = ende - richtung * weit
        teile = [("schritt", m - 1, ende)]
        if start != ende:
            teile.append(("zeile", m, _von_bis(ende, start)))
    else:  # auf der alten Zeile zurück bis über den Anfang – sie muss dort im Bereich sein
        weit = ((anfang_ - ende) * richtung) % n
        start = ende + richtung * weit
        zurueck = _von_bis(ende, start)
        if not davor[zurueck % n].all():
            return None
        teile = [("zeile", m - 1, zurueck), ("schritt", m - 1, start)]
    return teile + [("zeile", m, _von_bis(start, start + richtung * (laenge - 1)))]


def _folge(fahrt, zeilen_a, hoehe, schritt_hoehe, schritt_laengs=vh.SCHRITT_A):
    """Die Punkte einer Fahrt: (a, r, j, m) – j fortlaufende Winkelschritte, m die Zeile (−1
    auf dem Weg zwischen zwei Zeilen). `hoehe`: (Zeilen, N) die Tiefe auf den Zeilen;
    `schritt_hoehe(m, j, stellen)`: die Tiefe auf dem Weg von Zeile m zur nächsten."""
    n = hoehe.shape[1]
    teile = []
    for art, m, js in fahrt:
        if art == "zeile":
            teile.append((np.full(len(js), zeilen_a[m]), hoehe[m, js % n], js, np.full(len(js), m)))
            continue
        von, bis = zeilen_a[m], zeilen_a[m + 1]
        anzahl = max(1, int(math.ceil(abs(von - bis) / schritt_laengs - 1e-9)))
        stellen = von + (bis - von) * np.arange(1, anzahl) / anzahl
        if len(stellen):
            tiefe = schritt_hoehe(m, int(js), stellen)
            teile.append((stellen, tiefe, np.full(len(stellen), js), np.full(len(stellen), -1)))
    return tuple(np.concatenate([t[i] for t in teile]) for i in range(4))


def _winkel(j, schritt_phi, jetzt):
    """Die Winkel (Grad) der Winkelschritte j – um ganze Umdrehungen so verschoben, dass der
    erste dem jetzigen Winkel der Rundachse am nächsten liegt."""
    phi = j * schritt_phi
    return phi + 360.0 * round((jetzt - float(phi[0])) / 360.0)


def _einfahrt(punkte, a, r, phi, oben, offen, w):
    """Über den Anfang der Fahrt, im Eilgang bis knapp über `oben` (höher steht dort nichts),
    hinein: senkrecht mit dem Eintauchvorschub, wo es `offen` ist, nichts zu fräsen ist oder
    die ganze Fahrt für eine Rampe zu kurz ist – sonst über die Rampe längs der Fahrt (auch
    über den Schritt zur nächsten Zeile, wenn die erste kurz ist)."""
    sicher = sicher_radius(w)
    a0, r0, p0 = float(a[0]), float(r[0]), float(phi[0])
    _eilgang(punkte, a0, sicher, p0)
    knapp = min(sicher, oben + w.sicherheit)
    if knapp < sicher:
        punkte.append(Punkt(True, a0, knapp, p0))
    rampe = (
        getattr(w, "eintauchwinkel", None) is not None and not offen and r0 < oben - SENKRECHT_BIS
    )
    if rampe and _laenge(a, r, phi, 0, len(a) - 1) >= RAMPE_MINDESTENS:
        punkte.append(Punkt(False, a0, oben, p0, True))  # bis ans Material
        punkte.extend(Punkt(False, *stelle) for stelle in _rampe(a, r, phi, 0, len(a) - 1, oben, w))
    else:
        punkte.append(Punkt(False, a0, r0, p0, True))


# Die Helix der Einfahrt im Bereich (wie vierachs_planbahn, Manuel 2026-10-16: „das auch
# wirklich alle zickzack fahrten weg sind“): ihr Radius als Anteil am Fräserradius – zuerst der
# große, wo der keinen Platz hat der kleine –, Punkte je Umlauf, Mitten auf einem Kreis um den
# Anfang der Fahrt und weiter längs (in Radien der Helix).
HELIX_ANTEILE = (0.45, 0.25)
HELIX_PUNKTE = 24
HELIX_RICHTUNGEN = 16
HELIX_WEITER = (1.0, 1.5, 2.0, 3.0, 4.0, 6.0)


def _helix_drehen(w):
    """+1, wenn die Helix mit wachsendem Winkel in (a, s = r · φ) so läuft, wie `w` es will
    (Gleichlauf mit M3, spindel.fuer_m3), sonst −1. Im Rahmen (radial, φ, längs) wie
    _schruppen_zeilen: beim Winkel 0 fährt sie längs φ, das Material liegt außen, längs a."""
    steigend = sp.ist_gleichlauf((-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    return 1.0 if steigend == bool(w.gleichlauf) else -1.0


def _helix_frei(pa, pphi, r0, oben, w, feld):
    """Darf die Helix durch die Punkte (a, φ in Grad)? Alle im Bereich, nirgends verlangt das
    Teil die Spitze höher als `r0` (boden_bei), und in den Zeilen daneben steht nach der Lage
    davor nichts über `oben`. `feld`: (a der Zeilen, was nach der Lage davor je Zeile und
    Winkelschritt steht, boden_bei, Winkelschritte, Schritt in Grad)."""
    zeilen_a, davor, boden_bei, n, schritt_phi = feld
    pa = np.asarray(pa, dtype=float)
    pphi = np.asarray(pphi, dtype=float)
    if not w.bereich.bei(pa, np.radians(pphi)).all():
        return False
    j = np.floor(pphi / schritt_phi + 0.5 + 1e-6).astype(np.int64) % n
    if np.any(boden_bei(pa, j) > r0 + BAHN_TOLERANZ):
        return False  # (die Hüllfläche schwankt zwischen den Zeilen um Bruchteile eines µm)
    reihe = np.argsort(zeilen_a)
    za = np.asarray(zeilen_a, dtype=float)[reihe]
    if np.any(pa < za[0] - GLEICH) or np.any(pa > za[-1] + GLEICH):
        return False
    rechts = np.clip(np.searchsorted(za, pa - GLEICH), 0, len(za) - 1)
    links = np.clip(rechts - 1, 0, len(za) - 1)
    hoch = np.maximum(davor[reihe[links], j], davor[reihe[rechts], j])
    # Mit dem Spiel beim Schruppen: Die Lage davor (die Spirale im Raster) ließ neben der Zeile
    # um Hundertstel mehr stehen als an ihrem Anfang – daran scheiterte in einer Passfedernut
    # jeder Kreis, und es blieb die Rampe hin und her.
    return not np.any(hoch > oben + max(GLEICH, schrupp_spiel(w.aufmass)))


def _helix_einfahrt(punkte, a, r, phi, oben, w, feld):
    """Über eine Helix hinein statt über die Rampe längs der Fahrt (hin und wieder zurück, in
    einer kurzen Zeile hin und her): ein Kreis neben dem Anfang der Fahrt, ganz im Bereich, wo
    der Fräser in dieser Tiefe nichts vom Teil trifft und nichts über `oben` steht (_helix_frei)
    – im Eilgang darüber, bis knapp über `oben`, mit dem Eintauchwinkel hinab, unten einmal
    rundum, dann zum Anfang. False, wo keiner Platz hat oder keine Rampe nötig ist (dann
    _einfahrt)."""
    a0, r0, p0 = float(a[0]), float(r[0]), float(phi[0])
    if getattr(w, "eintauchwinkel", None) is None or w.bereich is None or len(a) < 2:
        return False
    if r0 >= oben - SENKRECHT_BIS or r0 <= GLEICH:
        return False
    steil = math.tan(math.radians(w.eintauchwinkel if w.eintauchwinkel > 0 else EINTAUCHWINKEL))
    rein = math.atan2(r0 * math.radians(float(phi[1]) - p0), float(a[1]) - a0)
    winkel = np.linspace(0.0, 2 * math.pi, HELIX_PUNKTE, endpoint=False)
    innen = winkel[::3]
    richtungen = sorted(
        np.linspace(0.0, 2 * math.pi, HELIX_RICHTUNGEN, endpoint=False),
        key=lambda t: abs(math.remainder(t - rein, 2 * math.pi)),
    )
    laengs, quer = (math.cos(rein), math.sin(rein)), (-math.sin(rein), math.cos(rein))
    for anteil in HELIX_ANTEILE:
        rh = anteil * float(w.fraeser_radius)
        if rh <= GLEICH:
            continue
        # Mitten in (a, s) – s in mm auf dem Umfang bei r0, vom Anfang aus.
        kandidaten = [(a0 + rh * math.cos(t), rh * math.sin(t)) for t in richtungen]
        weiter = [
            (a0 + (laengs[0] * k + quer[0] * d) * rh, (laengs[1] * k + quer[1] * d) * rh)
            for k in HELIX_WEITER
            for d in (0.0, 1.0, -1.0, 2.0, -2.0)
        ]
        kandidaten += sorted(weiter, key=lambda m: math.hypot(m[0] - a0, m[1]))
        for ma, ms in kandidaten:
            abstand = math.hypot(a0 - ma, ms)
            weg = np.linspace(0.0, max(abstand - rh, 0.0) / max(abstand, GLEICH), 6)
            pa = np.concatenate(
                (
                    ma + rh * np.cos(winkel),
                    ma + 0.5 * rh * np.cos(innen),
                    [ma],
                    a0 + (ma - a0) * weg,
                )
            )
            ps = np.concatenate(
                (ms + rh * np.sin(winkel), ms + 0.5 * rh * np.sin(innen), [ms], ms * weg)
            )
            if _helix_frei(pa, p0 + np.degrees(ps / r0), r0, oben, w, feld):
                _helix(punkte, (ma, ms), rh, (a0, r0, p0), oben, steil, w)
                return True
    return False


def _helix(punkte, mitte, rh, anfang, oben, steil, w):
    """Die Helix um `mitte` (a, s) mit Radius `rh`: so begonnen, dass sie nach dem Hinab dort
    ist, wo der Kreis dem Anfang (a, r, φ) am nächsten liegt, dann einmal rundum und zum
    Anfang."""
    a0, r0, p0 = anfang
    drehen = _helix_drehen(w)
    schritt = 2 * math.pi / HELIX_PUNKTE
    bogen = rh * schritt
    zum_anfang = math.atan2(-mitte[1], a0 - mitte[0])

    def auf_dem_kreis(winkel):
        s = mitte[1] + rh * math.sin(zum_anfang + winkel)
        return mitte[0] + rh * math.cos(zum_anfang + winkel), p0 + math.degrees(s / r0)

    hinab = max(1, math.ceil((oben - r0) / (steil * bogen) - 1e-9))
    beginn = -(hinab % HELIX_PUNKTE)
    sicher = sicher_radius(w)
    knapp = min(sicher, oben + w.sicherheit)
    a_k, phi_k = auf_dem_kreis(drehen * beginn * schritt)
    _eilgang(punkte, a_k, sicher, phi_k)
    if knapp < sicher:
        punkte.append(Punkt(True, a_k, knapp, phi_k))
    punkte.append(Punkt(False, a_k, oben, phi_k, True))  # bis ans Material
    for k in range(1, hinab + HELIX_PUNKTE + 1):
        a_k, phi_k = auf_dem_kreis(drehen * (beginn + k) * schritt)
        punkte.append(Punkt(False, a_k, max(r0, oben - steil * bogen * k), phi_k))
    punkte.append(Punkt(False, a0, r0, p0))


def _schruppen_zeilen(
    punkte, zeilen_a, boden, boden_bei, lagen, w, schritt_phi, vorn=None, erste=1, davor=None,
    rest=None,
):  # fmt: skip
    """Die Lagen, wenn nur im Bereich gefräst wird (V4): Zeilen hin und her (_fahrten), jede Lage
    auf denselben Stellen – so steht über jeder höchstens die Tiefe der Lage davor. `boden`:
    (Zeilen, N) wie tief die Spitze darf, `boden_bei(stellen, j)` dasselbe dazwischen. Senkrecht
    hinein geht es, wo die Zeile davor (höchstens einen Fräserradius weiter vorn) in dieser Lage
    schon fräste; sonst von vorn aus der Luft, wo `vorn` es erlaubt – (a vor der Stange,
    Stellen, (Stellen, N) wie tief die Spitze dort darf): in der Tiefe der Zeile längs bis zu
    ihr, an jeder Stelle des Wegs darf die Spitze so tief –, und nur wo nicht, über die Rampe.
    Ab Lage `erste` (die davor fuhr die Spirale, Sektoren) mit `davor` (Zeilen, N): so hoch
    steht das Material dann noch. `rest` (_Rest): was dann noch steht, für _vor_hohem_abheben.
    Gibt zurück, wie viele Lagen Punkte bekamen."""
    if not len(zeilen_a):
        return 0
    gefahren = 0
    n = boden.shape[1]
    phi_werte = np.radians(schritt_phi * np.arange(n))
    drin = w.bereich.bei(zeilen_a[:, None], phi_werte[None, :])
    ring = _drehung(float(zeilen_a[0]), float(zeilen_a[-1]), w.gleichlauf)
    if w.nur_gleichlauf:
        # Jede Zeile für sich, der Winkel so, dass das Material – bei der nächsten Zeile längs –
        # für den Gleichlauf auf der richtigen Seite liegt (P-2026-10-02-26).
        vor = 1.0 if len(zeilen_a) > 1 and zeilen_a[1] > zeilen_a[0] else -1.0
        steigend = sp.ist_gleichlauf((-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, vor))
    sicher = sicher_radius(w)
    abstand = int(round(HOECHSTENS_GRAD / schritt_phi))
    spiel = schrupp_spiel(w.aufmass)
    nah = np.concatenate([[False], np.diff(-zeilen_a) <= w.fraeser_radius + GLEICH])
    if davor is None:
        davor = np.full(boden.shape, float(w.stange_radius))
    for lage in range(erste, lagen + 1):
        ebene = w.stange_radius - lage * w.zustellung
        hoehe = np.maximum(boden, ebene)
        gefraest = np.zeros(boden.shape, dtype=bool)
        anfang_lage = len(punkte)
        # Only where this layer goes below the one before: Elsewhere the tool would stand exactly
        # where it stood a layer earlier and cut nothing (over the finished shaft beside a flat 41 %
        # of the feed time). One angle step more on both sides, so the way down is driven too.
        tiefer = boden < ebene + w.zustellung - BAHN_TOLERANZ
        noetig = drin & (tiefer | np.roll(tiefer, 1, axis=1) | np.roll(tiefer, -1, axis=1))
        if w.nur_gleichlauf:
            fahrten = _einzeln(noetig, steigend == bool(w.gleichlauf))
        else:
            nah_beieinander = _nah(zeilen_a, w.fraeser_radius, hoehe[noetig], schritt_phi)
            fahrten = _fahrten(noetig, ring, nah_beieinander)
            if rest is not None:
                fahrten = _vor_hohem_abheben(fahrten, zeilen_a, hoehe, schritt_phi, rest, w)

        def schritt_hoehe(_m, j, stellen, ebene=ebene):
            return np.maximum(boden_bei(stellen, j % n), ebene)

        for fahrt in fahrten:
            a, r, j, m = _folge(fahrt, zeilen_a, hoehe, schritt_hoehe)
            m0, j0 = fahrt[0][1], int(j[0]) % n
            offen = nah[m0] and gefraest[m0 - 1, j0]
            oben = davor[m0, j0]
            if offen and rest is not None:  # rapid down only to the strip beside the row before
                steht = rest.neben(*zeilen_a[[m0 - 1, m0]], phi_werte[j0], w.fraeser_radius)
                oben = max(oben, steht)
            if not offen and vorn is not None and r[0] < oben - GLEICH:
                a_vorn, stellen, weg = vorn
                auf_weg = stellen >= a[0] - GLEICH
                if a[0] >= stellen[0] - GLEICH and weg[auf_weg, j0].max() <= r[0] + GLEICH:
                    a, r = np.concatenate([[a_vorn], a]), np.concatenate([r[:1], r])
                    j, m = np.concatenate([j[:1], j]), np.concatenate([[-1], m])
                    offen, oben = True, float(r[0])
            phi = _winkel(j, schritt_phi, punkte[-1].phi)
            feld = (zeilen_a, davor, boden_bei, n, schritt_phi)
            if offen or not _helix_einfahrt(punkte, a, r, phi, oben, w, feld):
                _einfahrt(punkte, a, r, phi, oben, offen, w)
            # Zusammengefasst mit dem Spiel wie die Spirale rundum; fest bleibt, wo a knickt
            # (ein Ring beginnt oder endet) und wo die Rundachse umkehrt (phi, hin und her).
            fest = (
                (np.flatnonzero(_a_knicke(a) | _a_knicke(phi)) + 1).tolist() if len(a) > 2 else []
            )
            bleibt = _zusammengefasst(r, max(BAHN_TOLERANZ, spiel), abstand, fest, innen=spiel)
            for i, r_i in zip(bleibt, _gehoben(r, bleibt), strict=True):
                punkte.append(Punkt(False, float(a[i]), r_i, float(phi[i])))
            punkte.append(Punkt(True, float(a[-1]), sicher, float(phi[-1])))
            auf_zeile = m >= 0
            gefraest[m[auf_zeile], j[auf_zeile] % n] = True
        # Was nach dieser Lage steht: nur, wo sie fräst – daneben (außerhalb des Bereichs) steht
        # noch, was davor stand (die Helix der Einfahrt prüft es, _helix_frei).
        davor = np.where(drin, hoehe, davor)
        if any(not p.eilgang for p in punkte[anfang_lage:]):
            gefahren += 1
    return gefahren


def _schlichten_zeilen(
    netz, laengs, radial, w, a_anfang, a_ende, teil_vorne, teil_hinten, hinten_frei, schritt_phi
):
    """Schlichten nur im Bereich (V4): Zeilen im Abstand der Schrittweite hin und her
    (_fahrten), die Spitze auf der Hüllfläche genau an den Stellen der Zeilen, vor den Wänden
    eine Zeile als Ring; hinein senkrecht mit dem Eintauchvorschub, knapp über dem Rest."""
    form = w.form
    radius = form.radius
    s = w.schrittweite
    zugabe = w.aufmass + netz.toleranz
    geformt = form.mit_aufmass(zugabe)
    phi = vh.raster_phi(schritt_phi)
    n = len(phi)
    sicher = sicher_radius(w)
    abstand = int(round(HOECHSTENS_GRAD / schritt_phi))
    punkte = [Punkt(True, a_anfang, sicher, 0.0)]
    ringe = _ringe(w.waende, radius + zugabe + RING_LUFT, a_ende, a_anfang)
    gleichmaessig = _zeilen(w.bereich, a_ende, a_anfang, s)
    if not len(gleichmaessig):
        punkte.append(Punkt(True, a_anfang, sicher, 0.0))
        return Schlichtbahn(punkte, 0.0, 0.0, form.kammhoehe(s), hinten_frei)
    # Die gleichmäßigen Zeilen auf einmal (aufsteigend gerechnet), die Ringe je für sich.
    unten = float(gleichmaessig[-1])
    weite = (
        (float(gleichmaessig[0]) - unten) / (len(gleichmaessig) - 1)
        if len(gleichmaessig) > 1
        else s
    )
    anfang = np.full(n, unten)
    huelle = vh.je_winkel(netz, laengs, radial, geformt, anfang, weite, len(gleichmaessig), phi)
    enden = _hull_at_ends(netz, laengs, radial, geformt, teil_vorne, teil_hinten, phi)
    huelle = _auffuellen(huelle, anfang, weite, teil_vorne, teil_hinten, enden)[::-1] + zugabe
    zeilen = dict(zip(gleichmaessig.tolist(), huelle, strict=True))
    for ring in ringe:
        if unten - GLEICH <= ring <= gleichmaessig[0] + GLEICH:
            zeile = vh.je_winkel(netz, laengs, radial, geformt, np.full(n, ring), s, 1, phi)[0]
            zeilen[ring] = zeile + zugabe
    zeilen_a = np.array(sorted(zeilen, reverse=True))
    zeilen_a = zeilen_a[np.concatenate([[True], np.diff(-zeilen_a) > 1e-6])]
    hoehe = np.array([zeilen[z] for z in zeilen_a.tolist()])
    hoehe = np.maximum(np.where(np.isfinite(hoehe), hoehe, w.stange_radius), radius)
    drin = w.bereich.bei(zeilen_a[:, None], phi[None, :])
    ring = _drehung(float(zeilen_a[0]), float(zeilen_a[-1]), w.gleichlauf)

    def schritt_hoehe(m, j, stellen, ebene=None):
        """Die Hüllfläche genau auf dem Weg von Zeile m zur nächsten beim Winkelschritt j –
        vor und hinter dem Teil die höhere der beiden Zeilen."""
        wert = vh.je_winkel(
            netz,
            laengs,
            radial,
            geformt,
            np.array([stellen[-1]]),
            float(stellen[0] - stellen[1]) if len(stellen) > 1 else 1.0,
            len(stellen),
            phi[[j % n]],
        )[::-1, 0]
        daneben = max(hoehe[m, j % n], hoehe[m + 1, j % n])
        wert = np.where(np.isfinite(wert), wert + zugabe, daneben)
        if ebene is not None:
            wert = np.maximum(wert, np.maximum(ebene[m, j % n], ebene[m + 1, j % n]))
        return np.maximum(wert, radius)

    umdrehungen = 0.0

    def fahren(ziel, wo, stand, ebene=None):
        """Die Zeilen über `wo` auf der Tiefe `ziel`; `stand`: so hoch steht dort noch etwas.
        Gibt zurück, wo gefräst wurde."""
        nonlocal umdrehungen
        gefraest = np.zeros(ziel.shape, dtype=bool)
        fahrten, jetzt = [], punkte[-1].phi
        for fahrt in _fahrten(wo, ring, _nah(zeilen_a, radius, ziel[wo], schritt_phi)):
            a, r, j, m = _folge(
                fahrt, zeilen_a, ziel, lambda mm, jj, st: schritt_hoehe(mm, jj, st, ebene)
            )
            winkel = _winkel(j, schritt_phi, jetzt)
            jetzt = float(winkel[-1])
            m0, j0 = fahrt[0][1], int(j[0]) % n
            oben = w.stange_radius if stand is None else max(float(stand[m0, j0]), float(r[0]))
            fahrten.append((a, r, winkel, oben))
            auf_zeile = m >= 0
            gefraest[m[auf_zeile], j[auf_zeile] % n] = True
            umdrehungen += float(np.sum(np.abs(np.diff(winkel)))) / 360.0
        fein = _verfeinert_je_fahrt(
            netz, laengs, radial, form, w, fahrten, teil_hinten, teil_vorne, radius
        )
        for (a, r, winkel, t), (*_, oben) in zip(fein, fahrten, strict=True):
            _einfahrt(punkte, a, r, winkel, oben, True, w)
            gehoben = r + _sehnenfehler(r, t)
            knicke = _a_knicke(a, t) | _a_knicke(winkel, t) if len(a) > 2 else []
            fest = np.flatnonzero(knicke) + 1
            for i, r_i in _merged(gehoben, abstand, fest.tolist(), t):
                punkte.append(Punkt(False, float(a[i]), r_i, float(winkel[i])))
            punkte.append(Punkt(True, float(a[-1]), sicher, float(winkel[-1])))
        return gefraest

    # Nach dem Schruppen: so hoch steht noch etwas (für die Einfahrt), und wie viel über der
    # Zeile höchstens – das nimmt sie in einem Zug.
    stand, rest_ueber = None, 0.0
    if w.rest is not None:
        gitter_a = np.repeat(zeilen_a, n)
        gitter_phi = np.tile(phi, len(zeilen_a))
        oben = _nicht_tiefer(w.rest, form, 0.0, gitter_a, gitter_phi).reshape(hoehe.shape)
        stand = np.maximum(oben, hoehe)
        rest_ueber = max(0.0, float(np.max(np.where(drin, oben - hoehe, 0.0))))
    fahren(hoehe, drin, stand)
    _eilgang(punkte, a_anfang, sicher, punkte[-1].phi)
    r_min = float(np.min(hoehe[drin])) if drin.any() else 0.0
    return Schlichtbahn(punkte, umdrehungen, r_min, form.kammhoehe(s), hinten_frei, rest_ueber)


def _rundum_laenge(bereich):
    """(from, to) along the axis if the region is one piece that goes all the way round, else
    None."""
    if bereich is None:
        return None
    belegt = bereich.drin.any(axis=1)
    stuecke = _stuecke(belegt)
    if len(stuecke) != 1 or not bereich.drin[belegt].all():
        return None
    von, bis = stuecke[0]
    return float(bereich.a[von]), float(bereich.a[bis])


@_ohne_luft_hinab
def schlichten(netz, laengs, radial, werte, schritt_phi=SCHRITT_PHI_SCHLICHTEN):
    """Die Schlichtbahn (Schlichtbahn) für `netz` (vierachs_huelle.vernetze, im Job, fein:
    TOLERANZ_SCHLICHTEN) mit den Schlichtwerten `werte`; `laengs` und `radial` wie in
    vierachs_huelle.

    ValueError, wenn die Werte nicht gehen – mit einem Satz für den Menschen.
    """
    w = werte
    form = w.form
    radius = form.radius
    if radius <= 0 or w.schrittweite <= 0:
        raise ValueError(tr("vb.fehler.schrittweite"))
    if w.schrittweite > 2 * radius:
        raise ValueError(tr("vb.fehler.schrittweite_gross"))
    if w.muster not in MUSTER:
        raise ValueError(tr("vb.fehler.muster", muster=w.muster))
    l_, _u, _v = vh.rahmen(laengs, radial)
    a_teil = netz.punkte @ l_
    teil_vorne, teil_hinten = float(a_teil.max()), float(a_teil.min())
    ueberlauf = ueberlauf_vorschlag(radius) if w.ueberlauf is None else w.ueberlauf
    a_anfang = w.a_stange_vorne + radius + w.sicherheit
    a_ende = _ende(teil_hinten, ueberlauf, radius, w)
    if a_ende >= teil_vorne + radius:
        raise ValueError(_kein_platz(radius, w))
    hinten_frei = max(0.0, a_ende - radius - teil_hinten)
    a_vorne_bahn = a_anfang  # so weit vorn beginnen Linien und Zeilen
    a_spirale_vorne = teil_vorne + radius + VORLAUF_SCHLICHTEN
    if w.laengs_bereich is not None:
        von, bis = w.laengs_bereich
        a_ende = max(a_ende, float(von))
        a_vorne_bahn = min(a_anfang, float(bis))
        a_spirale_vorne = min(a_spirale_vorne, float(bis))
        hinten_frei = 0.0  # was hinten bleibt, ist hier gewollt
        if a_ende >= min(a_vorne_bahn, a_spirale_vorne):
            raise ValueError(tr("vb.fehler.stueck_leer"))
    if w.muster == LINIEN:  # Linien längs (V4c)
        return _schlichten_linien(
            netz, laengs, radial, w, a_vorne_bahn, a_ende, teil_vorne, teil_hinten, hinten_frei
        )
    if w.muster == WENDEL:  # der Wendelnut nach (W-030)
        return _schlichten_wendel(
            netz,
            laengs,
            radial,
            w,
            a_anfang,
            min(a_anfang, a_spirale_vorne),
            a_ende,
            teil_vorne,
            teil_hinten,
            hinten_frei,
            schritt_phi,
        )
    ueberspringen = w.bereich is not None and bool(w.querachse) and w.flaechen_netz is not None
    # Faces chosen that go all the way round (a whole shaft step): the same spiral as without a
    # choice, only over their length – one direction, climb milling, no seam from row to row.
    laenge = None if w.querachse else _rundum_laenge(w.bereich)
    if laenge is not None and max(a_ende, laenge[0]) < min(a_spirale_vorne, laenge[1]) - GLEICH:
        a_ende, a_spirale_vorne = max(a_ende, laenge[0]), min(a_spirale_vorne, laenge[1])
    elif w.bereich is not None and not ueberspringen:  # sonst Zeilen hin und her (V4)
        return _schlichten_zeilen(
            netz,
            laengs,
            radial,
            w,
            a_vorne_bahn,
            a_ende,
            teil_vorne,
            teil_hinten,
            hinten_frei,
            schritt_phi,
        )

    s = w.schrittweite
    quer = bool(w.querachse)
    # Mit der Querachse plant eine Kugel mit dem Radius des Fräsers (vierachs_quer) – die Spirale
    # des Fräsers selbst braucht es dann nicht.
    plan = w if not quer or form.nur_kugel else replace(w, form=ff.kugel(radius))
    # Die Spirale beginnt, kurz bevor der Fräser die Spitze des Teils erreicht – nicht vor der
    # Stange: Davor ist alles Luft (das Schruppen nahm das Planaufmaß), und am Geist fuhr das
    # Schlichten dort vier Umdrehungen, mit der Querachse 5323 Sätze Geraden und Kreise vor dem
    # Kopf, zuletzt im Vorschub 50 mm hinauf (Manuel, 2026-10-12: „die Werkzeugwege da vorne, die
    # bis ganz nach oben gehen … für mich keinen Grund“).
    a_spirale = min(a_anfang, a_spirale_vorne)
    spirale = _spirale_rechnen(
        netz, laengs, radial, plan, s, a_spirale, a_ende, teil_vorne, teil_hinten, schritt_phi
    )
    a, r, winkel, anzahl, je_umdrehung, drehung = spirale
    # Eine Spirale, von vorne nach hinten, mit der Schrittweite – was das Schruppen stehen
    # ließ, nimmt sie in einem Zug (rest_ueber sagt, wie viel das höchstens ist).
    sicher = sicher_radius(w)
    abstand = int(round(HOECHSTENS_GRAD / schritt_phi))
    punkte = [Punkt(True, a_anfang, sicher, 0.0)]
    rest_ueber = _rest_ueber(w, form, r, a, np.radians(winkel))
    if quer:
        # Der Plan von der Kugel, die Stellungen und die Höhe der Spitze aus der Hüllfläche des
        # Fräsers (vierachs_quer).
        zugabe = w.aufmass + netz.toleranz

        def umrechnen(a_p, x_p, q_p, psi_p):
            return vq.stellungen(
                netz, laengs, radial, form, zugabe, a_p, x_p, q_p, psi_p, teil_hinten, teil_vorne
            )

        check = _final_check(netz, laengs, radial, form, zugabe, teil_hinten, teil_vorne)
        ueber = None
        if ueberspringen:

            def ueber(a_p, x_p, q_p, psi_p):
                # Außerhalb des Bereichs (dort muss die Mitte nicht hin, um die gewählten Flächen
                # ganz zu fräsen – wie die Zeilen, _schlichten_zeilen) oder wo nur eine andere
                # Fläche den Fräser hält (_ueber_anderen).
                a_s, _spitze, winkel_s = _auf_dem_strahl(a_p, x_p, q_p, psi_p, radius)
                draussen = ~w.bereich.bei(a_s, np.radians(winkel_s))
                lifted = draussen | _ueber_anderen(
                    netz, w.flaechen_netz, laengs, radial, form, zugabe, a_p, q_p, psi_p, x_p
                )
                height = np.array(x_p, dtype=float)
                height[lifted] = np.maximum(
                    height[lifted] + UEBERSPRINGEN,
                    vq.envelope(
                        netz, laengs, radial, form, UEBERSPRINGEN_BESIDE,
                        a_p[lifted], q_p[lifted], psi_p[lifted], teil_hinten, teil_vorne,
                    ),
                )  # fmt: skip
                if w.rest is None:
                    return height, lifted
                # What the roughing left higher than that (a corner it does not reach) is cut at
                # the cutting feed.
                if not form.nur_kugel:
                    clear = lifted.copy()
                    clear[lifted] = _clear_of_rest(
                        w.rest, form, a_p[lifted], height[lifted], q_p[lifted], psi_p[lifted]
                    )
                    return height, clear
                # The ball stands there as on the ray through its centre.
                a_s, tip, angle = _auf_dem_strahl(a_p, height, q_p, psi_p, radius)
                return height, lifted & (
                    tip >= _nicht_tiefer(w.rest, form, 0.0, a_s, np.radians(angle))
                )

        anfang = len(punkte)
        r_min = _spirale_quer(
            punkte,
            a,
            r,
            winkel,
            sicher,
            abstand,
            drehung,
            radius,
            schritt_phi,
            umrechnen,
            form.nur_kugel,
            w.anstellen if form.nur_kugel else 0.0,
            material_oben=lambda a_k, winkel_k: _material_oben(w, form, a_k, winkel_k),
            stetig=w.stetig,
            ueber=ueber,
            check=check,
        )
        if form.nur_kugel:
            # Mit der Querachse steht die Kugel woanders als auf dem Strahl der Spirale (quer
            # versetzt bis fast zum Stangenradius): der Rest über ihr dort, wo sie wirklich steht
            # (P-2026-10-10-58). Auf dem Strahl gemessen meldete Manuels Testteil 47,6 statt
            # 25,3 mm.
            rest_ueber = _rest_ueber_quer(w, form, punkte[anfang:])
    else:
        a, r, winkel, t, _ = _verfeinert(
            netz, laengs, radial, form, w, a, r, winkel, teil_hinten, teil_vorne
        )
        frei = _frei(a, r, winkel, r >= _material_oben(w, form, a, winkel) - LEER)
        # Cut to the chosen faces or to a piece along, it begins over the part instead of in the
        # air in front of it: straight down into what is left there, at the plunge feed.
        ueber_teil = a_spirale < teil_vorne + radius
        _spirale(punkte, a, r, winkel, 0, len(a) - 1, sicher, abstand, drehung, t, frei, ueber_teil)
        r_min = float(np.min(r))
    punkte.append(Punkt(True, a_anfang, sicher, punkte[-1].phi))
    return Schlichtbahn(
        punkte,
        anzahl / je_umdrehung,
        r_min,
        form.kammhoehe(s),
        hinten_frei,
        rest_ueber,
        querachse=quer,
    )


def _material_oben(w, form, a, winkel):  # noqa: ARG001 – Winkel: wie _nicht_tiefer gefragt
    """Wie hoch die Spitze an den Punkten (a, Winkel in Grad) mindestens stehen muss, damit der
    Fräser sicher kein Material mehr berührt – für die freien Läufe des Schlichtens: die Stange;
    ganz vor ihr, wo der Fräser ihre Stirn nicht mehr erreicht, nichts (-inf; dort fuhr die
    Spirale an Manuels Testteil mit dem Schnittvorschub an, P-2026-10-10-56).

    Bis P-2026-10-11-27 zählte hier der Rest nach dem Schruppen (rest_nach, ein Radius je Strahl)
    – der ist aber keine Grenze nach oben: Was ein Schruppfräser auf einem Strahl erreicht, hat er
    nicht immer bis außen weggenommen (er kam von der Seite, mit der Querachse, oder neben einem
    Teil, das nicht um die Achse liegt). In 3D nachgerechnet (die Stange als Voxel, alle Sätze
    der Reihe nach) schnitten an Manuels Nasen-Testteil vorne an der Platte 440 freie Sätze mit
    Querachse bis 6 mm³ je Satz und 644 ohne Querachse durch Ecken, die das Schruppen stehen
    ließ – im Freivorschub. Darum zählt nur, was sicher leer ist."""
    a = np.asarray(a, dtype=float)
    vorne = a > float(w.a_stange_vorne) + form.radius
    return np.where(vorne, -math.inf, float(w.stange_radius))


def _rest_ueber(w, form, r, a, phi):
    """So viel steht nach dem Schruppen höchstens über der Spitze an den Stellen (a, φ in rad)
    der Bahn mit den Radien `r` (mm) – 0 ohne Rest."""
    if w.rest is None:
        return 0.0
    oben = _nicht_tiefer(w.rest, form, 0.0, np.asarray(a, dtype=float), np.asarray(phi))
    oben = np.where(np.isfinite(oben), oben, -math.inf)
    return max(0.0, float(np.max(oben - r)))


def _spirale_rechnen(
    netz,
    laengs,
    radial,
    w,
    s,
    a_anfang,
    a_ende,
    teil_vorne,
    teil_hinten,
    schritt_phi,
    drehung=None,
    ende_ring=True,
    spalte0=0,
):
    """Die Spirale mit der Steigung `s` von a_anfang bis a_ende: Punkt k liegt bei a_anfang −
    s · k / N unter dem Winkel k · Δφ; je Winkel j kommt sie an a_anfang − s · (j / N + m)
    vorbei – dort rechnet die Hüllfläche, mit Aufmaß, vor und hinter dem Teil aufgefüllt, vor
    jeder Wand ein Ringgang. `drehung`: die Richtung des Winkels vorgegeben (eine Bahn der Wendel
    nach, _schlichten_wendel), sonst nach dem Gleichlauf; ohne `ende_ring` kein Ring am Ende;
    `spalte0`: sie beginnt nicht bei φ = 0, sondern so viele Winkelschritte weiter.
    Gibt (a, r, Winkel in Grad, Anzahl, Punkte je Umdrehung, Drehung) zurück."""
    form = w.form
    radius = form.radius
    phi = vh.raster_phi(schritt_phi)
    je_umdrehung = len(phi)
    anzahl = int(math.ceil((a_anfang - a_ende) / s * je_umdrehung - 1e-9))
    umdrehungen = int(math.ceil(anzahl / je_umdrehung))
    zugabe = w.aufmass + netz.toleranz  # das Netz liegt bis zu seiner Toleranz innen
    entlang = drehung is not None  # along a helical groove
    # Mit fallendem Winkel (drehung −1) kommt die Spirale am Winkel j vorbei, wo k ≡ −j.
    if drehung is None:
        drehung = _drehung(a_anfang, a_ende, w.gleichlauf)
    erster = (drehung * (np.arange(je_umdrehung) - spalte0)) % je_umdrehung
    anfang_je_winkel = a_anfang - s * (erster / je_umdrehung + umdrehungen)
    huelle = vh.je_winkel(
        netz,
        laengs,
        radial,
        form.mit_aufmass(zugabe),
        anfang_je_winkel,
        s,
        umdrehungen + 1,
        phi,
    )
    if not entlang:
        enden = _hull_at_ends(
            netz, laengs, radial, form.mit_aufmass(zugabe), teil_vorne, teil_hinten, phi
        )
        huelle = _auffuellen(huelle, anfang_je_winkel, s, teil_vorne, teil_hinten, enden)
    huelle = huelle + zugabe
    k = np.arange(anzahl + 1)
    a = a_anfang - s * k / je_umdrehung
    r = huelle[umdrehungen - k // je_umdrehung, (drehung * k + spalte0) % je_umdrehung]
    if entlang:
        r = _held_beyond(a, r, teil_vorne, teil_hinten)
    # Vor jeder Wand hält die Spirale eine Umdrehung an (Ringgang, D-42) – die Hüllfläche
    # dort genau an dieser Stelle gerechnet; so weit vor der Wand, dass der um Aufmaß und
    # Vernetzung größere Fräser sie nicht streift.
    ringe = _ringe(w.waende, radius + zugabe + RING_LUFT, a_ende, a_anfang, ende=ende_ring)
    a, k, herkunft = _mit_ringen(a, ringe, je_umdrehung)
    ring_r = [
        vh.je_winkel(
            netz,
            laengs,
            radial,
            form.mit_aufmass(zugabe),
            np.full(je_umdrehung, stelle),
            s,
            1,
            phi,
        )[0]
        + zugabe
        for stelle in ringe
    ]
    # Ein Ring hinter dem Teil (der am Ende): die Tiefe am Teilende je Winkel, wie die Spirale
    # dort (_auffuellen: ihre hinterste Zeile) – nicht die Stange, und nicht die Kugel hinter
    # der Kante hinab (die Kerbe aus P-2026-10-03-08).
    ring_r = [
        zeile if stelle >= teil_hinten else np.where(np.isfinite(huelle[0]), huelle[0], zeile)
        for stelle, zeile in zip(ringe, ring_r, strict=True)
    ]
    r = _ring_radien(r, herkunft, drehung * k + spalte0, ring_r, je_umdrehung)
    anzahl = len(a) - 1
    r = np.where(np.isfinite(r), r, w.stange_radius)  # trifft rundum nichts: bleibt oben
    r = np.maximum(r, w.r_tiefste)
    winkel = (drehung * k + spalte0) * schritt_phi
    return a, r, winkel, anzahl, je_umdrehung, drehung


# --- Der Wendelnut nach (W-030) -------------------------------------------------------------


def _schlichten_wendel(
    netz,
    laengs,
    radial,
    w,
    a_anfang,
    a_vorne,
    a_ende,
    teil_vorne,
    teil_hinten,
    hinten_frei,
    schritt_phi,
):
    """Der Wendelnut nach (W-030; Manuel, 2026-10-18: „dann muss man vll mal hinten anfangen um
    die wendel zu fahren“): je Versatz quer über die Nut (vierachs_wendel.versaetze – so weit
    auseinander, dass am wirklichen Profil höchstens die Kammhöhe der Schrittweite stehen bleibt)
    eine Bahn mit der Steigung der Nut, von vorn (`a_vorne`) bis `a_ende` – eine Spirale wie die
    des Schlichtens (Hüllfläche, Aufmaß, durchs Freie, mit der Querachse), nur so steil wie die
    Nut. C dreht dabei immer in dieselbe Richtung, die der Nut folgt; zwischen den Bahnen hebt der
    Fräser ab und fährt im Eilgang nach vorn, C weiter vor. Quer der Reihe nach so, dass das
    Material auf der Seite der nächsten Bahn liegt, wie es der Gleichlauf will. Die Bahnen sind
    voneinander unabhängig: in Blöcken auf den Nebenrechnern (_wendel_verteilt), oder – in der
    Vorschau, die selbst schon auf einem läuft – nur der Block `w.wendel_teil`, den der Assistent
    vergeben hat (wendel_zusammen fügt die Blöcke zusammen)."""
    spuren, kammhoehe = _wendel_spuren(netz, laengs, radial, w, teil_vorne, teil_hinten)
    argumente = (
        netz,
        laengs,
        radial,
        w,
        a_anfang,
        a_vorne,
        a_ende,
        teil_vorne,
        teil_hinten,
        hinten_frei,
        schritt_phi,
    )
    if w.wendel_teil is not None:
        k, n = w.wendel_teil
        von, bis = round(k * len(spuren) / n), round((k + 1) * len(spuren) / n)
        return wendel_stueck(*argumente, spuren[von:bis], kammhoehe)
    bahn = _wendel_verteilt(argumente, spuren, kammhoehe)
    if bahn is None:
        bahn = wendel_stueck(*argumente, spuren, kammhoehe)
    if not bahn.wendel_bahnen:
        raise ValueError(tr("vw.fehler.keine"))
    return bahn


def _wendel_spuren(netz, laengs, radial, w, teil_vorne, teil_hinten):
    """([(Gang, Versatz quer)] in der Reihenfolge der Bahnen, Kammhöhe) – das Profil quer über
    die Nut bei φ = 0 mitten auf dem Teil, daraus die Versätze (vierachs_wendel.versaetze)."""
    from . import vierachs_wendel as vw

    wendel = w.wendel
    if wendel is None:
        raise ValueError(tr("vw.fehler.keine"))
    form = w.form
    radius = form.radius
    plan = _wendel_plan(w)
    zugabe = w.aufmass + netz.toleranz
    mitte = wendel.mitte_bei(0.5 * (teil_vorne + teil_hinten))
    weite = 0.5 * wendel.breite + radius + 1.0
    anzahl = int(math.ceil(2 * weite / vw.PROFIL_SCHRITT)) + 1
    u = -weite + vw.PROFIL_SCHRITT * np.arange(anzahl)
    spitze = (
        vh.je_winkel(
            netz,
            laengs,
            radial,
            plan.form.mit_aufmass(zugabe),
            np.array([mitte - weite]),
            vw.PROFIL_SCHRITT,
            anzahl,
            np.array([0.0]),
        )[:, 0]
        + zugabe
    )
    kammhoehe = form.kammhoehe(w.schrittweite) if form.nur_kugel else 0.0
    versaetze = vw.versaetze(
        u, spitze, radius, kammhoehe, form.nur_kugel, w.schrittweite, wendel.r_aussen
    )
    if not versaetze:
        raise ValueError(tr("vw.fehler.keine"))
    drehung = _wendel_drehung(wendel)
    steigend = sp.ist_gleichlauf((-1.0, 0.0, 0.0), (0.0, float(drehung), 0.0), (0.0, 0.0, 1.0))
    if steigend != bool(w.gleichlauf):
        versaetze = versaetze[::-1]
    return [(gang, float(v)) for gang in range(wendel.gaenge) for v in versaetze], kammhoehe


def _wendel_drehung(wendel):
    """Längs fällt a je Umdrehung um die Steigung: Der Winkel läuft dann so, wie die Nut."""
    return -1 if wendel.steigung > 0 else 1


def _wendel_plan(w):
    """Die Werte, mit denen die Bahnen geplant werden: mit der Querachse eine Kugel mit dem Radius
    des Fräsers (wie die Spirale), ohne Ringgänge vor Wänden."""
    form = w.form
    plan = w if not w.querachse or form.nur_kugel else replace(w, form=ff.kugel(form.radius))
    return replace(plan, waende=())


def wendel_stueck(
    netz,
    laengs,
    radial,
    w,
    a_anfang,
    a_vorne,
    a_ende,
    teil_vorne,
    teil_hinten,
    hinten_frei,
    schritt_phi,
    spuren,
    kammhoehe,
):
    """Die Bahnen `spuren` ([(Gang, Versatz)]) der Wendel nach – eine Schlichtbahn mit Start und
    Ende im Eilgang vor der Stange; auch für einen Nebenrechner (_wendel_verteilt)."""
    wendel = w.wendel
    form = w.form
    radius = form.radius
    quer = bool(w.querachse)
    plan = _wendel_plan(w)
    steigung = abs(wendel.steigung)
    drehung = _wendel_drehung(wendel)
    mitte = wendel.mitte_bei(0.5 * (teil_vorne + teil_hinten))
    sicher = sicher_radius(w)
    abstand = int(round(HOECHSTENS_GRAD / schritt_phi))
    je_umdrehung = int(round(360.0 / schritt_phi))
    punkte = [Punkt(True, a_anfang, sicher, 0.0)]
    umdrehungen = 0.0
    r_min = math.inf
    rest_ueber = 0.0
    bahnen = 0
    zugabe = w.aufmass + netz.toleranz

    def umrechnen(a_p, x_p, q_p, psi_p):
        return vq.stellungen(
            netz, laengs, radial, form, zugabe, a_p, x_p, q_p, psi_p, teil_hinten, teil_vorne
        )

    check = _final_check(netz, laengs, radial, form, zugabe, teil_hinten, teil_vorne)
    for gang, versatz in spuren:
        # Die Bahn beginnt dort, wo sie `a_vorne` erreicht (auf einen Winkelschritt genau) –
        # nicht bei φ = 0, das läge bis zu einer Umdrehung vor dem Teil.
        basis = mitte + gang * wendel.teilung + versatz
        schritte = math.ceil((a_vorne - basis) / steigung * je_umdrehung - 1e-9)
        start = basis + steigung * schritte / je_umdrehung
        spalte0 = (int(math.copysign(1, wendel.steigung)) * schritte) % je_umdrehung
        if start <= a_ende:
            continue
        a, r, winkel, anzahl_k, je_umdrehung_k, _d = _spirale_rechnen(
            netz,
            laengs,
            radial,
            plan,
            steigung,
            start,
            a_ende,
            teil_vorne,
            teil_hinten,
            schritt_phi,
            drehung=drehung,
            ende_ring=False,
            spalte0=spalte0,
        )
        umdrehungen += anzahl_k / je_umdrehung_k
        rest_ueber = max(rest_ueber, _rest_ueber(w, form, r, a, np.radians(winkel)))
        if quer:
            tiefste = _spirale_quer(
                punkte,
                a,
                r,
                winkel,
                sicher,
                abstand,
                drehung,
                radius,
                schritt_phi,
                umrechnen,
                form.nur_kugel,
                w.anstellen if form.nur_kugel else 0.0,
                material_oben=lambda a_k, winkel_k: _material_oben(w, form, a_k, winkel_k),
                stetig=w.stetig,
                check=check,
            )
        else:
            a, r, winkel, t, _ = _verfeinert(
                netz, laengs, radial, form, w, a, r, winkel, teil_hinten, teil_vorne, entlang=True
            )
            frei = _frei(a, r, winkel, r >= _material_oben(w, form, a, winkel) - LEER)
            _spirale(punkte, a, r, winkel, 0, len(a) - 1, sicher, abstand, drehung, t, frei)
            tiefste = float(np.min(r))
        r_min = min(r_min, tiefste)
        bahnen += 1
        uhren.atmen()
    punkte.append(Punkt(True, a_anfang, sicher, punkte[-1].phi))
    return Schlichtbahn(
        punkte,
        umdrehungen,
        r_min,
        kammhoehe,
        hinten_frei,
        rest_ueber,
        querachse=quer,
        wendel_bahnen=bahnen,
    )


WENDEL_SPUREN_JE_AUFTRAG = 2  # so viele Bahnen rechnet ein Nebenrechner mindestens


def _wendel_verteilt(argumente, spuren, kammhoehe):
    """Die Bahnen der Wendel in Blöcken auf den Nebenrechnern, zusammengefügt (wendel_zusammen)
    – None ohne Nebenrechner (auch in einem Nebenrechner selbst) oder bei zu wenigen Bahnen."""
    import FreeCAD

    from . import nebenrechner as nr

    pool = nr.pool()
    if not pool.verfuegbar() or pool.anzahl < 2 or len(spuren) < 2 * WENDEL_SPUREN_JE_AUFTRAG:
        return None
    netz, laengs, radial, w = argumente[:4]
    netz_gemeinsam = pool.gemeinsam("vh-netz-" + vh.kennung(netz).hex(), netz)
    # Für den Nebenrechner nur Zahlen und numpy – kein FreeCAD.Vector (lässt sich nicht senden);
    # die Wände braucht keine Bahn der Wendel (_wendel_plan).
    gesendet = (
        tuple(float(x) for x in laengs),
        tuple(float(x) for x in radial),
        replace(w, waende=()),
        *argumente[4:],
    )
    bereiche = nr.stuecke(
        len(spuren), pool.anzahl, je_arbeiter=1, mindestens=WENDEL_SPUREN_JE_AUFTRAG
    )
    try:
        auftraege = [
            pool.auftrag(
                "vierachs_bahn",
                "wendel_stueck",
                netz_gemeinsam,
                *gesendet,
                spuren[von:bis],
                kammhoehe,
            )
            for von, bis in bereiche
        ]
        teile = pool.warten(auftraege, zwischendurch=nr.ereignisse_ohne_eingaben)
    except (nr.Fehler, nr.NichtVerfuegbar) as fehler:
        FreeCAD.Console.PrintWarning(
            f"CAM-Addon: Wendel auf den Nebenrechnern gescheitert, rechne hier: {fehler}\n"
        )
        return None
    return wendel_zusammen(teile)


def wendel_zusammen(teile):
    """Fügt Schlichtbahnen der Wendel (Blöcke von Bahnen, je mit Start und Ende) zu einer: Die
    Winkel eines Blocks laufen um ganze Umdrehungen versetzt dort weiter, wo der vorige aufhörte
    – C dreht weiter in dieselbe Richtung, nie zurück (_punkte_zusammen)."""
    teile = [t for t in teile if t is not None]
    if not teile:
        return None
    punkte = _punkte_zusammen([t.punkte for t in teile])
    erster = teile[0]
    return Schlichtbahn(
        punkte,
        sum(t.umdrehungen for t in teile),
        min(t.r_min for t in teile),
        erster.kammhoehe,
        erster.hinten_frei,
        max(t.rest_ueber for t in teile),
        querachse=erster.querachse,
        wendel_bahnen=sum(t.wendel_bahnen for t in teile),
    )


SEKTOR_NUT_SCHRITT = 0.05  # mm – so fein wird die Breite einer Gasse im Sektor abgetastet


def _sektor_nut(
    netz,
    laengs,
    radial,
    w,
    geformt,
    zugabe,
    richtung,
    psi,
    q_von,
    q_bis,
    stellen,
    lage,
    teil_vorne,
    teil_hinten,
    a_ende,
    sicher,
    stufen_quer,
    aussen_teil,
):
    """Ein Sektor in Lage `lage` als offene Nut – [Punkt] oder None (dann Zeilen). Im Rahmen des
    Sektors (die Rundachse auf `psi`, die Werkzeugachse parallel zum Strahl `richtung`, quer q):
    wo kommt die Spitze über die ganze Länge des Teils bis auf die Lage? Ist das eine Gasse mit
    Wand auf beiden Seiten (der Ring: ein Schlitz zwischen zwei Segmenten), fährt die Lage sie wie
    nut_bahn eine offene Nut (Manuel, 2026-10-18: „auch hier einfach wellen fahren .. ausen ist
    doch frei also fahr das doch in einer morph form“): von vorn aus der Luft auf voller Tiefe, in
    Wellen (D-Bögen in beide Richtungen, nut_bahn._boegen) bis hinter das Teil (a_ende), die
    Breite aus der Hüllfläche je Lage (die Wände eines Schlitzes laufen nach innen zusammen).
    Stießen Schaft oder Halter in der Gasse an (stufen_quer), None – die Zeilen rechnen sie mit."""
    from types import SimpleNamespace

    from . import bahn as bn
    from . import nut_bahn as nb
    from . import vierachs_planbahn as vplan

    radius = w.fraeser_radius
    z_vorher = w.stange_radius - (lage - 1) * w.zustellung
    z_lage = max(w.stange_radius - lage * w.zustellung, w.r_tiefste)
    im_teil = stellen[(stellen >= teil_hinten - GLEICH) & (stellen <= teil_vorne + GLEICH)]
    if not len(im_teil) or q_bis - q_von < 2 * SEKTOR_NUT_SCHRITT:
        return None
    q = np.arange(q_von, q_bis + 1e-9, SEKTOR_NUT_SCHRITT)
    n_q, n_a = len(q), len(im_teil)
    hoch = vh.je_stellung(
        netz,
        laengs,
        radial,
        geformt,
        np.full(n_q * n_a, richtung),
        np.repeat(q, n_a),
        np.tile(im_teil, n_q),
    )
    hoch = np.where(np.isfinite(hoch), hoch + zugabe, -np.inf).reshape(n_q, n_a).max(axis=1)
    frei = hoch <= z_lage + BAHN_TOLERANZ
    if not frei.any():
        return None
    # Die Gasse um die Mitte (q nahe 0) – reicht sie bis an den Rand des Sektors, ist dort keine
    # Wand: keine Nut.
    wechsel = np.flatnonzero(np.diff(frei.astype(np.int8)))
    anfaenge = [0] + list(wechsel + 1)
    laeufe = [(s, e) for s, e in zip(anfaenge, list(wechsel) + [n_q - 1], strict=True) if frei[s]]
    mitte = int(np.argmin(np.abs(q)))
    lauf = next(((s, e) for s, e in laeufe if s <= mitte <= e), None)
    if lauf is None:
        lauf = max(laeufe, key=lambda se: se[1] - se[0])
    s, e = lauf
    if s == 0 or e == n_q - 1:
        return None
    q_lo, q_hi = float(q[s]), float(q[e])
    r_l = 0.5 * (q_hi - q_lo)
    q_c = 0.5 * (q_hi + q_lo)
    a_vorn = max(teil_vorne, w.a_stange_vorne)
    if a_vorn - a_ende <= 2 * radius:
        return None
    if stufen_quer:
        # Schaft und Halter auf der Lage an den Rändern und in der Mitte der Gasse.
        q_p = np.repeat(np.array([q_lo, q_c, q_hi]), n_a)
        a_p = np.tile(im_teil, 3)
        x_p = np.full(len(q_p), z_lage)
        mehr = _stufen_hoeher(
            netz, laengs, radial, stufen_quer, np.full(len(q_p), richtung), q_p, x_p, a_p,
            aussen_teil, zugabe, radius,
        )  # fmt: skip
        if np.max(mehr) > BAHN_TOLERANZ:
            return None
    # Hinten ein geschlossenes Ende: Die Bögen laufen dort um seine Mitte – die Mitte darum eine
    # halbe Gasse vor a_ende, sonst reichte der Fräser (und der Halter) bis an das Futter.
    a_hinten = a_ende + max(r_l, 0.0)
    if a_vorn - a_hinten <= 2 * radius:
        return None
    nut = nb.Nut(
        (), (a_vorn, -q_c), (a_hinten, -q_c), r_l + radius, z_vorher, z_lage, False, True, False
    )
    werte = nb.Nutwerte(
        fraeser_radius=radius,
        zustellung=max(z_vorher - z_lage, GLEICH),
        zeilenabstand=w.steigung,
        oben=z_vorher,
        sicher=sicher,
        gleichlauf=w.gleichlauf,
        eintauchwinkel=w.eintauchwinkel,
        sicherheit=w.sicherheit,
        wellen=True,
    )
    lokal = []
    vollnut = r_l < nb.MIN_SCHRITT
    nb._offene_lagen(
        lokal, nut, werte, vollnut, max(r_l, 0.0), z_vorher, z_lage, not w.gleichlauf, sicher
    )
    if not lokal:
        return None
    lokal.append(bn.Punkt(True, lokal[-1].x, lokal[-1].y, sicher))  # hinten hinauf
    return vplan._zurueck(lokal, SimpleNamespace(phi=psi))


WENDEL_VOLLNUT_AP = 0.5  # × D: so tief schneidet die erste Bahn einer Lage in voller Breite
# höchstens (wie nut_bahn.VOLLNUT_AP)


def _schruppen_wendel(netz, laengs, radial, w, schritt_a, schritt_phi):
    """Schruppen der Wendelnut nach (W-030; Manuel, 2026-10-18: „das rohteil entspricht mit 80
    exakt dem fertigteil .. warum muss das nochmal mit dem schrupper abgefahren werden ??? is doch
    blödsinn“): Steht die Stange über dem Außenradius des Teils, nimmt die Spirale sie wie sonst ab –
    nur bis dorthin (r_tiefste). Darunter die Nut in Lagen der Wendel nach (_wendel_schrupp_spuren):
    je Lage zuerst die Mitte in voller Breite (darum höchstens WENDEL_VOLLNUT_AP · D tief, der
    Vorschub so, dass der Span so dick ist wie beim Einsatz mit ae), dann nach außen im Abstand ae;
    C dreht immer in dieselbe Richtung. Die Bahnen sind voneinander unabhängig: in Blöcken auf den
    Nebenrechnern (_wendel_schrupp_verteilt)."""
    wendel = w.wendel
    radius = w.fraeser_radius
    form = w.form if w.form is not None else ff.scheibe(radius)
    l_, _u, _v = vh.rahmen(laengs, radial)
    a_teil = netz.punkte @ l_
    teil_vorne, teil_hinten = float(a_teil.max()), float(a_teil.min())
    ueberlauf = ueberlauf_vorschlag(radius) if w.ueberlauf is None else w.ueberlauf
    a_anfang = w.a_stange_vorne + radius + w.sicherheit
    a_ende = _ende(teil_hinten, ueberlauf, radius, w)
    if a_ende >= teil_vorne + radius:
        raise ValueError(_kein_platz(radius, w))
    hinten_frei = max(0.0, a_ende - radius - teil_hinten)
    oben = wendel.r_aussen + w.aufmass
    spirale = None
    if w.stange_radius > oben + BAHN_TOLERANZ:
        spirale = schruppen(
            netz,
            laengs,
            radial,
            replace(w, wendel=None, r_tiefste=max(w.r_tiefste, oben)),
            schritt_a,
            schritt_phi,
        )
    w = replace(w, form=form, waende=())
    spuren = _wendel_schrupp_spuren(
        netz, laengs, radial, w, min(w.stange_radius, oben), teil_vorne, teil_hinten
    )
    a_vorne = max(teil_vorne, w.a_stange_vorne) + radius + VORLAUF_SCHLICHTEN
    argumente = (
        netz,
        laengs,
        radial,
        w,
        a_anfang,
        a_vorne,
        a_ende,
        teil_vorne,
        teil_hinten,
        schritt_phi,
    )
    stuecke = _wendel_schrupp_verteilt(argumente, spuren) if spuren else []
    if stuecke is None:
        stuecke = [wendel_schrupp_stueck(*argumente, spuren)]
    listen = ([spirale.punkte] if spirale is not None else []) + [s[0] for s in stuecke]
    if not listen:
        raise ValueError(tr("vw.fehler.keine"))
    r_werte = ([spirale.r_min] if spirale is not None else []) + [s[1] for s in stuecke]
    return Bahn(
        _punkte_zusammen(listen),
        (spirale.lagen if spirale is not None else 0) + len({s[1] for s in spuren}),
        min(r_werte),
        hinten_frei,
        spirale.anstoss if spirale is not None else (),
        wendel_bahnen=sum(s[2] for s in stuecke),
    )


def _wendel_schrupp_spuren(netz, laengs, radial, w, r_oben, teil_vorne, teil_hinten):
    """[(Gang, r der Lage, r der Lage davor, Versatz quer, Anteil am Vorschub)] – die Bahnen des
    Schruppens in der Nut, Lage für Lage von außen nach innen: Die Lagen gleich tief bis zur
    tiefsten Stelle, die die Spitze erreicht (Profil quer über die Nut wie beim Schlichten); je
    Lage nur, wo sie etwas nimmt, zuerst an der tiefsten Stelle (volle Breite), dann im Abstand ae
    abwechselnd nach beiden Seiten bis an den Rand dessen, was sie nimmt."""
    from . import vierachs_wendel as vw

    wendel = w.wendel
    radius = w.fraeser_radius
    zugabe = w.aufmass + netz.toleranz
    mitte = wendel.mitte_bei(0.5 * (teil_vorne + teil_hinten))
    weite = 0.5 * wendel.breite + radius + 1.0
    anzahl = int(math.ceil(2 * weite / vw.PROFIL_SCHRITT)) + 1
    u = -weite + vw.PROFIL_SCHRITT * np.arange(anzahl)
    spitze = (
        vh.je_winkel(
            netz,
            laengs,
            radial,
            w.form.mit_aufmass(zugabe),
            np.array([mitte - weite]),
            vw.PROFIL_SCHRITT,
            anzahl,
            np.array([0.0]),
        )[:, 0]
        + zugabe
    )
    spitze = np.where(np.isfinite(spitze), spitze, math.inf)
    tief = max(float(np.min(spitze)), w.r_tiefste)
    if not math.isfinite(tief) or tief >= r_oben - BAHN_TOLERANZ:
        return []
    ap = min(w.zustellung, WENDEL_VOLLNUT_AP * 2 * radius)
    lagen = max(1, int(math.ceil((r_oben - tief) / ap - 1e-9)))
    ap = (r_oben - tief) / lagen
    ae = min(w.steigung, 2 * radius)
    k = min(ae / (2 * radius), 0.5)
    voll = 2 * math.sqrt(k * (1 - k))  # der Span so dick wie mit ae (nut_bahn._vollnut_anteil)
    spuren = []
    r_vorher = r_oben
    for lage in range(1, lagen + 1):
        r_lage = r_oben - lage * ap
        nimmt = np.flatnonzero(spitze < r_vorher - BAHN_TOLERANZ)
        if not len(nimmt):
            break
        u_lo, u_hi = float(u[nimmt[0]]), float(u[nimmt[-1]])
        u_mitte = float(u[nimmt[np.argmin(spitze[nimmt])]])
        lage_spuren = [(u_mitte, voll)]
        rechts, links = u_mitte, u_mitte
        while rechts < u_hi - 1e-9 or links > u_lo + 1e-9:
            if rechts < u_hi - 1e-9:
                rechts = min(rechts + ae, u_hi)
                lage_spuren.append((rechts, 1.0))
            if links > u_lo + 1e-9:
                links = max(links - ae, u_lo)
                lage_spuren.append((links, 1.0))
        for gang in range(wendel.gaenge):
            spuren.extend((gang, r_lage, r_vorher, v, anteil) for v, anteil in lage_spuren)
        r_vorher = r_lage
    return spuren


def wendel_schrupp_stueck(
    netz,
    laengs,
    radial,
    w,
    a_anfang,
    a_vorne,
    a_ende,
    teil_vorne,
    teil_hinten,
    schritt_phi,
    spuren,
):
    """Die Bahnen `spuren` (_wendel_schrupp_spuren) des Schruppens der Wendel nach: (Punkte mit
    Start und Ende im Eilgang vor der Stange, tiefste Spitze, Anzahl) – auch für einen
    Nebenrechner (_wendel_schrupp_verteilt). Jede Bahn wie eine Spirale mit der Steigung der Nut,
    die Spitze nie unter ihrer Lage (r_tiefste); wo sie nicht unter die Lage davor kommt, fährt
    sie durchs Freie."""
    wendel = w.wendel
    steigung = abs(wendel.steigung)
    drehung = _wendel_drehung(wendel)
    mitte = wendel.mitte_bei(0.5 * (teil_vorne + teil_hinten))
    sicher = sicher_radius(w)
    abstand = int(round(HOECHSTENS_GRAD / schritt_phi))
    je_umdrehung = int(round(360.0 / schritt_phi))
    punkte = [Punkt(True, a_anfang, sicher, 0.0)]
    r_min = math.inf
    bahnen = 0
    for gang, r_lage, r_vorher, versatz, anteil in spuren:
        basis = mitte + gang * wendel.teilung + versatz
        schritte = math.ceil((a_vorne - basis) / steigung * je_umdrehung - 1e-9)
        start = basis + steigung * schritte / je_umdrehung
        spalte0 = (int(math.copysign(1, wendel.steigung)) * schritte) % je_umdrehung
        if start <= a_ende:
            continue
        a, r, winkel, _anzahl, _je, _d = _spirale_rechnen(
            netz,
            laengs,
            radial,
            replace(w, r_tiefste=max(w.r_tiefste, r_lage)),
            steigung,
            start,
            a_ende,
            teil_vorne,
            teil_hinten,
            schritt_phi,
            drehung=drehung,
            ende_ring=False,
            spalte0=spalte0,
        )
        frei = _frei(a, r, winkel, r >= r_vorher - LEER)
        anfang = len(punkte)
        _spirale(punkte, a, r, winkel, 0, len(a) - 1, sicher, abstand, drehung, None, frei)
        if anteil < 1.0:
            punkte[anfang:] = [
                p if p.eilgang else replace(p, anteil=anteil) for p in punkte[anfang:]
            ]
        r_min = min(r_min, float(np.min(r)))
        bahnen += 1
        uhren.atmen()
    punkte.append(Punkt(True, a_anfang, sicher, punkte[-1].phi))
    return punkte, r_min, bahnen


def _wendel_schrupp_verteilt(argumente, spuren):
    """Die Bahnen des Schruppens der Wendel nach in Blöcken auf den Nebenrechnern – [(Punkte,
    tiefste Spitze, Anzahl)] je Block; None ohne Nebenrechner (auch in einem selbst) oder bei zu
    wenigen Bahnen."""
    import FreeCAD

    from . import nebenrechner as nr

    pool = nr.pool()
    if not pool.verfuegbar() or pool.anzahl < 2 or len(spuren) < 2 * WENDEL_SPUREN_JE_AUFTRAG:
        return None
    netz, laengs, radial, w = argumente[:4]
    gesendet = (
        tuple(float(x) for x in laengs),
        tuple(float(x) for x in radial),
        w,
        *argumente[4:],
    )
    netz_gemeinsam = pool.gemeinsam("vh-netz-" + vh.kennung(netz).hex(), netz)
    bereiche = nr.stuecke(
        len(spuren), pool.anzahl, je_arbeiter=1, mindestens=WENDEL_SPUREN_JE_AUFTRAG
    )
    try:
        auftraege = [
            pool.auftrag(
                "vierachs_bahn", "wendel_schrupp_stueck", netz_gemeinsam, *gesendet, spuren[v:b]
            )
            for v, b in bereiche
        ]
        return pool.warten(auftraege, zwischendurch=nr.ereignisse_ohne_eingaben)
    except (nr.Fehler, nr.NichtVerfuegbar) as fehler:
        FreeCAD.Console.PrintWarning(
            f"CAM-Addon: Schruppen der Wendel auf den Nebenrechnern gescheitert, rechne hier: "
            f"{fehler}\n"
        )
        return None


def _punkte_zusammen(listen):
    """Fügt Punktlisten (je mit Start und Ende im Eilgang vor der Stange) zu einer: Die Winkel
    einer Liste laufen um ganze Umdrehungen versetzt dort weiter, wo die vorige aufhörte – in
    ihrer eigenen Richtung, ohne eine Umdrehung zurück."""
    punkte = list(listen[0][:-1])
    for liste in listen[1:]:
        stueck = liste[1:-1]
        if not stueck:
            continue
        drehung = 1.0
        for von, nach in zip(stueck, stueck[1:], strict=False):
            if abs(nach.phi - von.phi) > 1e-9:
                drehung = math.copysign(1.0, nach.phi - von.phi)
                break
        weiter = punkte[-1].phi
        erster = stueck[0].phi
        if drehung > 0:
            versatz = 360.0 * math.ceil((weiter - erster) / 360.0 - 1e-9)
        else:
            versatz = -360.0 * math.ceil((erster - weiter) / 360.0 - 1e-9)
        punkte.extend(replace(p, phi=p.phi + versatz) for p in stueck)
    punkte.append(replace(listen[0][-1], phi=punkte[-1].phi))
    return punkte


# --- Linien längs (V4c) ---------------------------------------------------------------------
# Manuel (2026-09-30): „mehrere Strategien, je nach Werkzeug kann das anders ausfallen“. Jede
# Linie liegt bei festem Winkel und fährt längs über ihre Stücke im Bereich; am Ende dreht die
# Rundachse in der Tiefe zur nächsten Linie, die Richtung wechselt. Die Fahrten kommen von
# _fahrten() wie beim Hin und Her – nur mit Linie statt Zeile und Stelle längs statt
# Winkelschritt; längs gibt es keine Naht, deshalb rechnet es mit einer Lücke an beiden Enden.


def linienwinkel(r_max, schrittweite):
    """Die Winkel (Grad) der Linien längs: rundum gleich weit auseinander, höchstens
    `schrittweite` ÷ `r_max` weit (im Bogenmaß) – so bleibt zwischen zwei Linien auf dem
    größten Radius nicht mehr stehen als zwischen zwei Umdrehungen der Spirale."""
    anzahl = max(1, int(math.ceil(2.0 * math.pi * max(r_max, GLEICH) / schrittweite - 1e-9)))
    return 360.0 * np.arange(anzahl) / anzahl


def _schlichten_linien(
    netz, laengs, radial, w, a_anfang, a_ende, teil_vorne, teil_hinten, hinten_frei
):
    """Schlichten in Linien längs (Muster LINIEN): die Spitze auf der Hüllfläche genau auf den
    Linien, alle SCHRITT_A_LINIEN ein Punkt; mit Bereich nur die Linien und Stücke darüber;
    hinein senkrecht mit dem Eintauchvorschub, knapp über dem Rest."""
    form = w.form
    radius = form.radius
    s = w.schrittweite
    zugabe = w.aufmass + netz.toleranz
    geformt = form.mit_aufmass(zugabe)
    sicher = sicher_radius(w)
    punkte = [Punkt(True, a_anfang, sicher, 0.0)]
    # Die Linien: im Winkelabstand s ÷ r_max – r_max der größte Radius des Teils plus Aufmaß.
    _l, u_, v_ = vh.rahmen(laengs, radial)
    r_teil = np.hypot(netz.punkte @ u_, netz.punkte @ v_)
    r_max = max(float(r_teil.max()) + zugabe if len(r_teil) else 0.0, radius)
    winkel = linienwinkel(r_max, s)
    phi = np.radians(winkel)
    # Die Stellen längs: von hinten nach vorn, höchstens SCHRITT_A_LINIEN auseinander.
    anzahl = max(2, int(math.ceil((a_anfang - a_ende) / SCHRITT_A_LINIEN - 1e-9)) + 1)
    a_stellen = np.linspace(a_ende, a_anfang, anzahl)
    schritt = float(a_stellen[1] - a_stellen[0])
    # Wo gefräst wird: über dem Bereich, ohne Bereich überall. Linien ohne Stück bleiben als
    # Lücke stehen – so hängen nur Nachbarn zusammen; die Reihe beginnt nach einer Lücke, damit
    # ein Stück über die Naht bei 0° ein Stück bleibt.
    if w.bereich is not None:
        drin = w.bereich.bei(a_stellen[None, :], phi[:, None])
    else:
        drin = np.ones((len(winkel), anzahl), dtype=bool)
    belegt = drin.any(axis=1)
    if not belegt.any():
        punkte.append(Punkt(True, a_anfang, sicher, 0.0))
        return Schlichtbahn(punkte, 0.0, 0.0, form.kammhoehe(s), hinten_frei)
    if not belegt.all():
        reihe = (np.arange(len(winkel)) + int(np.flatnonzero(~belegt)[0])) % len(winkel)
        winkel, phi, drin, belegt = winkel[reihe], phi[reihe], drin[reihe], belegt[reihe]
    n = len(winkel)
    # Die Hüllfläche nur auf den Linien, über denen etwas liegt.
    huelle = vh.je_winkel(
        netz,
        laengs,
        radial,
        geformt,
        np.full(int(belegt.sum()), a_ende),
        schritt,
        anzahl,
        phi[belegt],
    )
    anfang = np.full(int(belegt.sum()), a_ende)
    enden = _hull_at_ends(netz, laengs, radial, geformt, teil_vorne, teil_hinten, phi[belegt])
    huelle = _auffuellen(huelle, anfang, schritt, teil_vorne, teil_hinten, enden).T + zugabe
    hoehe = np.full((n, anzahl), float(w.stange_radius))
    hoehe[belegt] = np.where(np.isfinite(huelle), huelle, w.stange_radius)
    hoehe = np.maximum(hoehe, radius)

    def folge(fahrt, ziel):
        """Die Punkte einer Fahrt: (a, r, Winkel in Grad, Linie, Stelle) – Linie und Stelle −1
        auf der Drehung zur nächsten Linie, in der Tiefe der höheren von beiden."""
        teile = []
        for art, m, js in fahrt:
            if art == "zeile":
                k = np.asarray(js) - 1  # ohne die Lücke am Anfang
                teile.append(
                    (a_stellen[k], ziel[m, k], np.full(len(k), winkel[m]), np.full(len(k), m), k)
                )
                continue
            k = int(js) - 1
            r = max(float(ziel[m, k]), float(ziel[m + 1, k]))
            teile.append(
                (
                    a_stellen[[k]],
                    np.array([r]),
                    np.array([winkel[m + 1]]),
                    np.array([-1]),
                    np.array([-1]),
                )
            )
        return tuple(np.concatenate([t[i] for t in teile]) for i in range(5))

    umdrehungen = 0.0

    def fahren(ziel, wo, stand):
        """Die Linien über `wo` auf der Tiefe `ziel`; `stand`: so hoch steht dort noch etwas.
        Gibt zurück, wo gefräst wurde."""
        nonlocal umdrehungen
        gefraest = np.zeros(ziel.shape, dtype=bool)
        mit_luecke = np.zeros((n, anzahl + 2), dtype=bool)
        mit_luecke[:, 1:-1] = wo
        if w.nur_gleichlauf:
            # Jede Linie für sich, längs so, dass das Material – bei der nächsten Linie, mit
            # wachsendem Winkel – für den Gleichlauf auf der richtigen Seite liegt.
            steigend = sp.ist_gleichlauf((-1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0))
            fahrten = _einzeln(mit_luecke, steigend == bool(w.gleichlauf))
        else:
            fahrten = _fahrten(mit_luecke)
        roh, jetzt = [], punkte[-1].phi
        for fahrt in fahrten:
            a, r, grad, m, k = folge(fahrt, ziel)
            grad = np.degrees(np.unwrap(np.radians(grad)))  # über die Naht bei 0° hinweg
            grad = grad + 360.0 * round((jetzt - float(grad[0])) / 360.0)
            jetzt = float(grad[-1])
            m0, k0 = int(m[0]), int(k[0])
            oben = w.stange_radius if stand is None else max(float(stand[m0, k0]), float(r[0]))
            roh.append((a, r, grad, oben))
            auf_linie = m >= 0
            gefraest[m[auf_linie], k[auf_linie]] = True
            umdrehungen += float(np.sum(np.abs(np.diff(grad)))) / 360.0
        # At a shoulder the hull falls or rises by millimetres within one step along: the straight
        # line cut up to 0.13 mm into the edge – points in between, as for the rows (_verfeinert).
        fein = _verfeinert_je_fahrt(
            netz, laengs, radial, form, w, roh, teil_hinten, teil_vorne, radius
        )
        for (a, r, grad, t), (*_, oben) in zip(fein, roh, strict=True):
            _einfahrt(punkte, a, r, grad, oben, True, w)
            gehoben = r + _sehnenfehler(r, t)
            knicke = _a_knicke(a, t) | _a_knicke(grad, t) if len(a) > 2 else []
            fest = np.flatnonzero(knicke) + 1
            for i, r_i in _merged(gehoben, len(a), fest.tolist(), t):
                punkte.append(Punkt(False, float(a[i]), r_i, float(grad[i])))
            punkte.append(Punkt(True, float(a[-1]), sicher, float(grad[-1])))
        return gefraest

    # Nach dem Schruppen: so hoch steht noch etwas (für die Einfahrt), und wie viel über der
    # Linie höchstens – das nimmt sie in einem Zug.
    stand, rest_ueber = None, 0.0
    if w.rest is not None:
        gitter_a = np.tile(a_stellen, n)
        gitter_phi = np.repeat(phi, anzahl)
        oben = _nicht_tiefer(w.rest, form, 0.0, gitter_a, gitter_phi).reshape(hoehe.shape)
        stand = np.maximum(oben, hoehe)
        rest_ueber = max(0.0, float(np.max(np.where(drin, oben - hoehe, 0.0))))
    fahren(hoehe, drin, stand)
    _eilgang(punkte, a_anfang, sicher, punkte[-1].phi)
    r_min = float(np.min(hoehe[drin]))
    return Schlichtbahn(
        punkte,
        umdrehungen,
        r_min,
        form.kammhoehe(s),
        hinten_frei,
        rest_ueber,
        linien=int(belegt.sum()),
    )


def _verfeinert(
    netz, laengs, radial, form, w, a, r, winkel, teil_hinten, teil_vorne, stueck=None, unten=None,
    entlang=False,
):  # fmt: skip
    """Die Spirale (a, r, Winkel) mit Zwischenpunkten, wo die Hüllfläche sich zwischen zwei
    Punkten um mehr als SEHNE_FEIN nach außen wölbt (geschätzt: ein Viertel dessen, was ein Punkt
    über der Sehne seiner Nachbarn liegt – bei gleichen Abständen die zweite Differenz / 8):
    dort 2, 4 … FEIN_HOECHSTENS Teilschritte, die Hüllfläche je Zwischenpunkt genau
    (vierachs_huelle.je_stellung); bis zu FEIN_DURCHGAENGE Mal, denn an einem Knick der
    Hüllfläche (die Stirn springt von einer Fläche auf eine Kante) bleibt nach einem Durchgang
    ein Rest. Gibt (a, r, Winkel, t, Stück) zurück – t die gebrochene Nummer je Punkt (für
    _spirale). `stueck`: je Punkt die Nummer der Fahrt (_verfeinert_je_fahrt) – Punkte zweier
    Fahrten sind keine Nachbarn; `unten`: tiefer nicht (ohne: Schlichtwerte.r_tiefste).
    `entlang`: along a helical groove, beyond the part as in _held_beyond.
    Gefunden an Manuels Teil (P-2026-10-03-22): Von der Achse aus gesehen steigt die Hüllfläche
    an den Kanten seiner ebenen Seite um 3–4 mm je Grad und biegt dabei – die Gerade zwischen
    zwei Punkten 0,5° auseinander lag bis 0,22 mm (Kugel) und 0,38 mm (Schaftfräser) unter ihr,
    der Fräser schnitt ins Teil (der Sehnenfehler hebt höchstens SEHNE_HOECHSTENS)."""
    t = np.arange(len(r), dtype=float)
    stueck = np.zeros(len(r), dtype=np.int64) if stueck is None else np.asarray(stueck)
    unten = w.r_tiefste if unten is None else unten
    zugabe = w.aufmass + netz.toleranz
    geformt = form.mit_aufmass(zugabe)
    for _ in range(FEIN_DURCHGAENGE):
        if len(r) < 3:
            break
        anteil = (t[1:-1] - t[:-2]) / (t[2:] - t[:-2])
        ueber = np.zeros(len(r))
        ueber[1:-1] = r[1:-1] - (r[:-2] + anteil * (r[2:] - r[:-2]))
        innen = (stueck[:-2] == stueck[1:-1]) & (stueck[1:-1] == stueck[2:])
        ueber[1:-1] = np.where(innen, ueber[1:-1], 0.0)
        wolbung = np.maximum(ueber[:-1], ueber[1:]) / 4.0  # je Schritt i … i + 1
        weite = np.diff(t)
        noetig = np.isfinite(wolbung) & (wolbung > SEHNE_FEIN) & (weite > FEIN_KLEINSTER * 2)
        noetig &= stueck[:-1] == stueck[1:]
        if not noetig.any():
            break
        stufen = int(round(math.log2(FEIN_HOECHSTENS)))
        exponent = np.ceil(np.log2(np.sqrt(wolbung[noetig] / SEHNE_FEIN)))
        teile = (2 ** np.clip(exponent, 1, stufen)).astype(np.int64)
        schritte = np.flatnonzero(noetig)
        teile = np.minimum(
            teile, np.maximum(2, (weite[schritte] / FEIN_KLEINSTER).astype(np.int64))
        )
        je = teile - 1
        welcher = np.repeat(schritte, je)
        bruch = (np.arange(int(je.sum())) - np.repeat(np.cumsum(je) - je, je) + 1) / np.repeat(
            teile, je
        )
        a_z = a[welcher] + bruch * (a[welcher + 1] - a[welcher])
        winkel_z = winkel[welcher] + bruch * (winkel[welcher + 1] - winkel[welcher])
        t_z = t[welcher] + bruch * (t[welcher + 1] - t[welcher])
        # Die Richtung auf eine Umdrehung gebracht und gerundet: gleiche Richtungen rechnen
        # zusammen; davor und dahinter wie am Ende des Teils.
        richtung = np.radians(np.round(np.mod(winkel_z, 360.0), 6))
        stelle = a_z if entlang else np.clip(a_z, teil_hinten, teil_vorne)
        r_z = (
            vh.je_stellung(netz, laengs, radial, geformt, richtung, np.zeros(len(a_z)), stelle)
            + zugabe
        )
        if entlang:
            r_z = np.where((a_z > teil_vorne) | (a_z < teil_hinten), np.maximum(r_z, unten), r_z)
        r_z = np.where(np.isfinite(r_z), r_z, w.stange_radius)
        r_z = np.maximum(r_z, unten)
        t_alle = np.concatenate([t, t_z])
        ordnung = np.argsort(t_alle, kind="stable")
        a = np.concatenate([a, a_z])[ordnung]
        r = np.concatenate([r, r_z])[ordnung]
        winkel = np.concatenate([winkel, winkel_z])[ordnung]
        stueck = np.concatenate([stueck, stueck[welcher]])[ordnung]
        t = t_alle[ordnung]
        if entlang:
            r = _held_beyond(a, r, teil_vorne, teil_hinten)
    return a, r, winkel, t, stueck


def _verfeinert_je_fahrt(netz, laengs, radial, form, w, fahrten, teil_hinten, teil_vorne, unten):
    """_verfeinert für die Fahrten [(a, r, Winkel, …)] der Zeilen auf einmal – je Fahrt (a, r,
    Winkel, t). Dort lag die Gerade zwischen zwei Punkten genauso unter der Hüllfläche wie bei
    der Spirale, denn die Zeilen laufen über den Winkel: an Manuels Teil bis 0,19 mm (Kugel)
    und 0,30 mm (Schaftfräser), danach 0,002 mm (P-2026-10-03-24). Auch für die Linien längs: An
    Schulterkanten schnitten sie ohne bis 0,13 mm ins Teil."""
    if not fahrten:
        return []
    stueck = np.repeat(np.arange(len(fahrten)), [len(f[0]) for f in fahrten])
    a, r, winkel = (np.concatenate([f[i] for f in fahrten]) for i in range(3))
    a, r, winkel, t, stueck = _verfeinert(
        netz, laengs, radial, form, w, a, r, winkel, teil_hinten, teil_vorne, stueck, unten
    )
    grenzen = np.flatnonzero(np.diff(stueck)) + 1
    return list(zip(*(np.split(x, grenzen) for x in (a, r, winkel, t)), strict=True))


def _spirale(
    punkte,
    a,
    r,
    winkel,
    von,
    bis,
    sicher,
    abstand,
    drehung=1,
    t=None,
    frei=None,
    eintauchen=False,
):
    """Hängt das Stück von..bis der Spirale an `punkte`: im Eilgang über den Anfang, hinein,
    die Spirale mit Sehnenfehler und zusammengefasst, radial hinaus. Der Winkel zählt weiter,
    wo die Rundachse steht – sie dreht nicht zurück (`drehung`: −1, wenn er fällt). `t`: mit
    Zwischenpunkten (_verfeinert) die gebrochene Nummer je Punkt; `frei` je Punkt (_frei): das
    Stück dorthin durchs Freie. `eintauchen`: into the first point at the plunge feed."""
    weiter = punkte[-1].phi
    if drehung > 0:
        versatz = 360.0 * math.ceil((weiter - winkel[von]) / 360.0 - 1e-9)
    else:
        versatz = -360.0 * math.ceil((winkel[von] - weiter) / 360.0 - 1e-9)
    stueck = r[von : bis + 1]
    teil_t = None if t is None else t[von : bis + 1]
    stueck = stueck + _sehnenfehler(stueck, teil_t)
    anfahren = Punkt(True, float(a[von]), sicher, float(winkel[von] + versatz))
    if anfahren != punkte[-1]:
        punkte.append(anfahren)
    ringe = np.flatnonzero(_a_knicke(a[von : bis + 1], teil_t)) + 1
    fest = ringe.tolist()
    teil_frei = None
    if frei is not None:
        teil_frei = np.asarray(frei[von : bis + 1], dtype=bool)
        fest += np.flatnonzero(teil_frei[:-1] != teil_frei[1:]).tolist()  # die Wechsel bleiben
    for i, r_i in _merged(stueck, abstand, sorted(set(fest)), teil_t):
        j = von + i
        punkte.append(
            Punkt(
                False,
                float(a[j]),
                r_i,
                float(winkel[j] + versatz),
                eintauchen=eintauchen and i == 0,
                frei=bool(teil_frei[i]) if teil_frei is not None and i > 0 else False,
            )
        )
    punkte.append(Punkt(True, float(a[bis]), sicher, float(winkel[bis] + versatz)))


def normale_quer(
    r, winkel, radius, a=None, neigung=0.0, stetig=False, mit_normale=False, slope=None
):
    """Die Spirale mit der Querachse (V5e): Je Punkt steht die Werkzeugachse längs der
    Normalen der Hüllfläche – im Querschnitt. Die Mitte der Kugel liegt auf dem Strahl φ im
    Abstand ρ = r + R von der Achse; die Normale der Kurve ρ(φ) hat den Winkel ψ = φ − β mit
    β = atan(ρ′ ÷ ρ). Steht das Werkzeug unter ψ zum Teil, liegt die Mitte quer um ρ · sin β
    neben seiner Achse und längs der Achse bei ρ · cos β – die Spitze um R darunter. Auf einem
    Zylinder ist β = 0 (ψ = φ, kein Versatz); auf einer ebenen Fläche in der Tiefe d ist
    ψ ihre Normale (die Rundachse hält), die Spitze steht bei d, der Versatz quer ist
    (d + R) · tan(φ − ψ) – die Gerade über die Fläche (Manuel, 2026-10-03: „die Drehung und
    X so, dass die lange Gerade exakt vom Winkel her zur Y-Achse steht, und dann mit der
    Y-Achse fahren, ohne C zu bewegen“). Gibt (ψ in Grad, Spitze längs der Werkzeugachse,
    Versatz quer) je Punkt zurück; `winkel` in Grad, fortlaufend; `a`: die Stellen längs –
    wo ein Ring beginnt oder endet, springt die Hüllfläche, dort wird nicht über die Grenze
    hinweg abgeleitet. `neigung` (Grad): Die Werkzeugachse steht so weit neben der Normalen –
    ψ = φ − β + Neigung, die Mitte quer um ρ · sin(β − Neigung); positiv zu wachsendem φ hin
    (die Kugel schneidet dann nicht mit der Spitze, ANSTELLEN_QUER). `stetig`: ψ nur so weit zur
    Normalen, dass es nie gegen die Spirale zurückläuft (_stetig). `mit_normale`: dazu je Punkt
    die Richtung der Normalen der Hüllfläche (Grad) – mit Neigung oder `stetig` ist sie nicht ψ.
    `slope`: dρ/dφ per point at its place along the axis, if known – nothing jumps then where a
    ring begins; else it is taken along the spiral."""
    rho = np.asarray(r, dtype=float) + radius
    phi = np.radians(np.asarray(winkel, dtype=float))
    if len(rho) < 2:
        ergebnis = np.asarray(winkel, dtype=float), np.asarray(r, dtype=float), np.zeros(len(rho))
        return (*ergebnis, np.asarray(winkel, dtype=float)) if mit_normale else ergebnis
    grenzen = [0, len(rho)]
    if a is not None and len(a) > 2 and slope is None:
        grenzen = [0] + (np.flatnonzero(_a_knicke(np.asarray(a, dtype=float))) + 1).tolist()
        grenzen = sorted(set(grenzen) | {len(rho)})
    beta = np.zeros(len(rho))
    for von, bis in zip(grenzen, grenzen[1:], strict=False):
        if bis - von < 2:
            continue
        steigung = _ableitung(rho[von:bis], phi[von:bis]) if slope is None else slope[von:bis]
        stueck = np.where(
            rho[von:bis] > GLEICH, np.arctan2(steigung, np.maximum(rho[von:bis], GLEICH)), 0.0
        )
        # Geglättet über QUER_GLATT Punkte zu jeder Seite: Das Netz ist facettiert (0,005 mm),
        # die Normale einer Facettenkante springt um Zehntelgrad – die Rundachse liefe sonst bei
        # jeder Kante ein Stück zurück. Auf einer Ebene ist β gerade (bleibt), an einer
        # Innenecke verschmiert der Sprung über das Fenster – auch das ist eine gültige Stellung.
        if len(stueck) > 2 * QUER_GLATT + 1:
            kern = np.ones(2 * QUER_GLATT + 1) / (2 * QUER_GLATT + 1)
            if slope is not None:  # to the very ends, else Y swings there from facet to facet
                stueck = np.convolve(np.pad(stueck, QUER_GLATT, mode="reflect"), kern, mode="valid")
            else:
                innen = np.convolve(stueck, kern, mode="valid")
                stueck = np.concatenate([stueck[:QUER_GLATT], innen, stueck[-QUER_GLATT:]])
        beta[von:bis] = stueck
    normale = np.degrees(phi - beta)
    # ψ muss nicht genau die Normale sein: Die Kugelmitte liegt für jedes ψ auf der
    # Hüllfläche (x + R und q sind ihre Lage im Rahmen unter ψ) – ψ bestimmt nur, wie das
    # Werkzeug dabei steht, und ob die Gerade über eine Ebene eine ist.
    beta = beta - math.radians(neigung)
    psi = np.degrees(phi - beta)
    if stetig:
        psi = _stetig(psi, np.degrees(phi), neigung)
        beta = phi - np.radians(psi)
    ergebnis = psi, rho * np.cos(beta) - radius, rho * np.sin(beta)
    return (*ergebnis, normale) if mit_normale else ergebnis


def _stetig(psi, winkel, neigung=0.0):
    """ψ (Grad) so, dass es längs der Spirale nie zurückläuft – an Manuels Nasen-Testteil drehte C
    mit der Querachse an den Mulden 741-mal zurück, 22 000° von 171 000° (Frage 9; Manuel,
    2026-10-11: „es sollte schon immer der sinnvollste weg vorgeschlagen werden … nur da wo y
    nötig ist“). Je Punkt zwischen der Normalen (ψ) und radial (φ + Neigung) möglichst nah an der
    Normalen, aber nicht hinter dem Punkt davor; geht das nicht, bleibt ψ stehen. Die Kugelmitte
    bleibt dabei, wo sie ist (normale_quer: für jedes ψ auf der Hüllfläche) – nur das Werkzeug steht
    anders; wo sein Schaft dann anstieße, hebt vierachs_quer.stellungen die Kugel wie bisher."""
    psi = np.asarray(psi, dtype=float)
    winkel = np.asarray(winkel, dtype=float)
    if len(psi) < 2:
        return psi
    richtung = 1.0 if winkel[-1] >= winkel[0] else -1.0
    ziel = richtung * psi
    radial = richtung * (winkel + neigung)
    unten, oben = np.minimum(ziel, radial).tolist(), np.maximum(ziel, radial).tolist()
    ergebnis = []
    davor = -math.inf
    for z, u, o in zip(ziel.tolist(), unten, oben, strict=True):
        grenze = max(u, davor)
        davor = min(max(z, grenze), o) if grenze <= o else davor
        ergebnis.append(davor)
    return richtung * np.array(ergebnis)


def _ableitung(werte, stellen):
    """dwerte/dstellen je Punkt: innen über vier Nachbarn (Fehler ~ h⁴ – mit zwei Nachbarn
    driftete ψ auf einer Ebene um Tausendstelgrad, und die Punkte fassten sich nicht zusammen),
    an den Rändern wie np.gradient."""
    ergebnis = np.gradient(werte, stellen)
    if len(werte) >= 5:
        h = stellen[3:-1] - stellen[1:-3]  # 2 h, wenn die Stellen gleich weit liegen
        ergebnis[2:-2] = (-werte[4:] + 8.0 * werte[3:-1] - 8.0 * werte[1:-3] + werte[:-4]) / (
            6.0 * h
        )
    return ergebnis


def _spirale_quer(
    punkte,
    a,
    r,
    winkel,
    sicher,
    abstand,
    drehung,
    radius,
    schritt_phi,
    umrechnen,
    kugel,
    anstellen=0.0,
    material_oben=None,
    stetig=False,
    ueber=None,
    check=None,
):
    """Hängt die ganze Spirale mit der Querachse an `punkte` (_quer_plan, normale_quer): die
    Rundachse steht auf ψ, die Spitze bei x längs der Werkzeugachse, quer um q versetzt.
    `umrechnen`: (a, x, q, ψ) → (ψ, x, q) – die Stellungen des Fräsers mit der Höhe aus seiner
    Hüllfläche (vierachs_quer.stellungen); auch für die Kugel, denn ihre Zwischenstellungen
    (_uebergaenge) liegen nicht auf ihr. Geprüft wird der Weg der Kugelmitte (`kugel`) bzw. der
    Spitze. `anstellen`: die Kugel so viele Grad neben der Normalen (Schlichtwerte.anstellen).
    `material_oben`: (a, Winkel in Grad) → wie hoch die Spitze eines radialen Fräsers dieser
    Form dort stehen muss, um das Material vor dem Schlichten gerade zu berühren (_material_oben)
    – damit fährt die Kugel durchs Freie mit dem Freivorschub (_quer_frei). `stetig`: C dreht nie
    zurück (_stetig). `ueber`: (a, x, q, ψ) → je Stellung die Höhe der Spitze und ob dort nichts
    mehr steht: x, oder höher, wo der Fräser nur Flächen berührt, die nicht gewählt sind
    (_ueber_anderen) – dort fährt er UEBERSPRINGEN höher und überall UEBERSPRINGEN_BESIDE vom Teil
    weg, im Freivorschub, wo nichts mehr steht. `check`: die Schlussprüfung (_final_check). Gibt
    die tiefste Spitze zurück."""
    neigung = math.copysign(float(anstellen), drehung) if kugel else 0.0
    a_p, x_p, q_p, psi_p, fest, normale = _quer_plan(
        a, r, winkel, radius, schritt_phi, neigung, stetig
    )
    pruef_radius = radius if kugel else 0.0
    # Der Plan der Kugel kennt ihren Schaft nicht: In einer Innenecke des Querschnitts kommt er der
    # zweiten Wand näher als die Kugel – die Hüllfläche in genau dieser Stellung rechnet ihn mit
    # (dort hebt die Kugel ab, statt in die Wand zu schneiden). Auch ohne Anstellen: Sonst ging der
    # Schaft bis 3 mm in ein Teil, das vorne unter die Drehmitte reicht.
    psi_p, x_p, q_p = umrechnen(a_p, x_p, q_p, psi_p)
    a_p, x_p, q_p, psi_p, fest, normale = _heben_vor_drehen(a_p, x_p, q_p, psi_p, fest, normale)
    if kugel:
        normale = _path_normal(x_p, q_p, psi_p, radius, normale)
    tiefste = float(np.min(x_p))
    gehoben = None
    if ueber is not None:
        height, clear = ueber(a_p, x_p, q_p, psi_p)
        gehoben = height > x_p
        if gehoben.any():
            # Angehoben – hinaus längs der Werkzeugachse, weg vom Teil; die Punkte, an denen es
            # wechselt, bleiben (auch beim Zusammenfassen).
            x_p = height
            wechsel = np.flatnonzero(gehoben[:-1] != gehoben[1:])
            fest = sorted(
                set(np.asarray(fest).tolist()) | set(wechsel.tolist()) | set((wechsel + 1).tolist())
            )
    frei = None
    if kugel and material_oben is not None:
        frei = _quer_frei(a_p, x_p, q_p, psi_p, radius, material_oben)
    if gehoben is not None and gehoben.any():
        a_s, spitze, winkel_s = _auf_dem_strahl(a_p, x_p, q_p, psi_p, radius)
        darueber = _frei(a_s, spitze, winkel_s, clear)
        frei = darueber if frei is None else (np.asarray(frei, dtype=bool) | darueber)
    _quer_ausgeben(
        punkte,
        a_p,
        x_p,
        q_p,
        psi_p,
        fest,
        sicher,
        abstand,
        drehung,
        pruef_radius,
        neigung,
        frei=frei,
        normale=normale,
        check=check,
    )
    return tiefste


def _path_normal(x, q, psi, radius, normale):
    """The normal of the path (degrees) at each point of the spiral with the cross axis: square to
    the way of the ball centre in the cross-section, on the side of `normale` or of the tool axis –
    the ball touches there. The plan (_quer_plan) only guesses the normal of the poses it puts in
    between; the envelope then lifts them, and along an edge the guess was 77° off:
    _zusammen_quer took 0.16 mm into the part for a harmless shift along the path. Where the
    centre stands still, `normale` stays."""
    rad = np.radians(psi)
    mx = (x + radius) * np.cos(rad) - q * np.sin(rad)
    my = (x + radius) * np.sin(rad) + q * np.cos(rad)
    if len(mx) < 3:
        return normale
    dx, dy = np.zeros(len(mx)), np.zeros(len(mx))
    dx[1:-1], dy[1:-1] = mx[2:] - mx[:-2], my[2:] - my[:-2]
    dx[[0, -1]], dy[[0, -1]] = mx[[1, -1]] - mx[[0, -2]], my[[1, -1]] - my[[0, -2]]
    square = np.degrees(np.arctan2(dx, -dy))
    # Of the two directions square to the way the one on the side of the tool axis.
    square = psi + (square - psi + 90.0) % 180.0 - 90.0
    return np.where(np.hypot(dx, dy) > PATH_STANDS, square, normale)


def _final_check(netz, laengs, radial, form, zugabe, a_von, a_bis, tiefer=QUER_TIEFER, more=None):
    """The last check of a finished path with the cross axis (vierachs_quer.keep_off) as a function
    (a, x, q, psi, free) → the same, lifted where a move cuts more than `tiefer` into the envelope
    of the tool with `zugabe`. `more`(a, q, psi, height, extra) → the height, if something else
    holds the tip up, too."""

    def height(extra):
        def ask(a, q, psi):
            h = vq.envelope(netz, laengs, radial, form, extra, a, q, psi, a_von, a_bis)
            return h if more is None else more(a, q, psi, h, extra)

        return ask

    lowest, target = height(zugabe - tiefer), height(zugabe)
    return lambda a, x, q, psi, free: vq.keep_off(
        a, x, q, psi, free, form.radius, form.nur_kugel, lowest, target
    )


def _ueber_anderen(netz, flaechen_netz, laengs, radial, form, zugabe, a, q, psi, x):
    """Je Stellung des Fräsers mit der Querachse (Spitze x längs der Werkzeugachse unter ψ, quer
    um q, an der Stelle a): Berührt er dort nur Flächen, die nicht gewählt sind? Die Spitze aus der
    Hüllfläche des ganzen Teils und aus der nur der gewählten Flächen (`flaechen_netz`) – je in
    derselben Stellung, auf der nächsten Rasterrichtung (wie vierachs_quer.stellungen) –: Liegt
    die der gewählten Flächen UEBERSPRINGEN_GENAU tiefer oder trifft er sie gar nicht, hält ihn
    dort eine andere Fläche. Wo er gar nichts trifft, nein (dort sagt es _quer_frei)."""
    radius = form.radius
    geformt = ff.scheibe(radius + zugabe) if form.eben else form.mit_aufmass(zugabe)
    psi = np.asarray(psi, dtype=float)
    raster = vq.PSI_RASTER
    psi_s = np.round(psi / raster) * raster
    drehen = np.radians(psi - psi_s)
    mitte_x = np.asarray(x, dtype=float) + radius
    mitte_q = np.asarray(q, dtype=float)
    q_s = mitte_x * np.sin(drehen) + mitte_q * np.cos(drehen)
    stufen = int(round(360.0 / raster))
    richtung = np.radians(np.mod(np.round(psi_s / raster), stufen) * raster)
    stelle = np.asarray(a, dtype=float)
    ganz = vh.je_stellung(netz, laengs, radial, geformt, richtung, q_s, stelle)
    gewaehlt = vh.je_stellung(flaechen_netz, laengs, radial, geformt, richtung, q_s, stelle)
    trifft = np.isfinite(ganz)
    return trifft & (~np.isfinite(gewaehlt) | (gewaehlt < ganz - UEBERSPRINGEN_GENAU))


def _quer_frei(a, x, q, psi, radius, material_oben):
    """Je Stellung der Kugel mit der Querachse (Spitze x längs der Werkzeugachse unter ψ, quer
    um q versetzt): Ist das Stück dorthin frei (_frei)? Die Kugel ist rund – sie berührt das
    Material wie eine Kugel auf dem Strahl durch ihre Mitte: unter dem Winkel ψ + atan(q ÷ (x +
    R)), die Spitze bei |Mitte| − R. Dort steht nichts mehr über ihr, wenn diese Spitze über
    `material_oben` liegt (Manuel, 2026-10-10: vor der Stirn seines Testteils fuhr die Spirale
    mit der Querachse 7 m im Vorschub durch die Luft)."""
    a, spitze, winkel = _auf_dem_strahl(a, x, q, psi, radius)
    leer = spitze >= material_oben(a, winkel) - LEER
    return _frei(a, spitze, winkel, leer)


def _auf_dem_strahl(a, x, q, psi, radius):
    """Die Kugel mit der Querachse (Spitze x längs der Werkzeugachse unter ψ, quer um q) als Kugel
    auf dem Strahl durch ihre Mitte: (a, Spitze dort, Winkel des Strahls in Grad)."""
    x, q, psi = (np.asarray(v, dtype=float) for v in (x, q, psi))
    mitte = x + radius
    winkel = psi + np.degrees(np.arctan2(q, mitte))
    return np.asarray(a, dtype=float), np.hypot(mitte, q) - radius, winkel


# The end and the flank of the cutter are checked against the rest at points this far apart, at least
# REST_TURNS around the axis (_clear_of_rest).
REST_SPACING = 2.0  # mm
REST_RISE = 1.0  # mm – up the flank
REST_TURNS = 16


def _clear_of_rest(rest, form, a, x, q, psi):
    """Per pose with the cross axis (tip x along the tool axis at ψ in degrees, offset q): does an
    end or torus mill touch nothing of what the roughing left (rest_nach)? No single ray tells that
    as it does for the ball (_nicht_tiefer): points on rings of the end and up the flank are looked
    up on their own ray – between the grid points of the rest the highest neighbour counts."""
    rest_a, rest_phi, rest_r = rest
    step_a, step_phi = rest_a[1] - rest_a[0], rest_phi[1] - rest_phi[0]
    high = np.maximum(rest_r, np.roll(rest_r, -1, axis=1))
    high[:-1] = np.maximum(high[:-1], high[1:])
    top = float(np.max(high))
    a, x, q = (np.asarray(v, dtype=float) for v in (a, x, q))
    psi = np.radians(np.asarray(psi, dtype=float))
    clear = np.ones(len(a), dtype=bool)
    if not len(a):
        return clear
    radius = form.radius
    rings = set(np.linspace(0.0, radius, int(math.ceil(radius / REST_SPACING)) + 1).tolist())
    rings |= {float(s.rho_bis) for s in form.stuecke}
    spots = [(rho, float(form.hoehe(rho))) for rho in sorted(rings)]
    rim = form.hoehe_rand
    spots += [(radius, h) for h in np.arange(rim + REST_RISE, top - float(np.min(x)), REST_RISE)]
    for rho, h in spots:
        turns = max(REST_TURNS, int(math.ceil(2 * math.pi * rho / REST_SPACING))) if rho else 1
        for turn in np.arange(turns) * (2 * math.pi / turns):
            i = np.flatnonzero(clear & (x + h < top))  # above the highest rest nothing is left
            if not len(i):
                break
            along, side = a[i] + rho * math.cos(turn), q[i] + rho * math.sin(turn)
            up = x[i] + h
            row = np.floor((along - rest_a[0]) / step_a).astype(np.int64)
            angle = np.mod(psi[i] + np.arctan2(side, up) - rest_phi[0], 2 * math.pi)
            column = np.floor(angle / step_phi).astype(np.int64) % len(rest_phi)
            stands = high[np.clip(row, 0, len(rest_a) - 1), column]
            clear[i[(row < len(rest_a)) & (np.hypot(up, side) < stands)]] = False
    return clear


def _rest_ueber_quer(w, form, punkte):
    """_rest_ueber für die Punkte der Spirale mit der Querachse – je Kugel auf dem Strahl durch
    ihre Mitte (_auf_dem_strahl)."""
    # Was sie im Freivorschub überfährt (vor der Stange, über den fertigen Flächen – Frage 12),
    # nimmt sie nicht: dort zählt kein Rest.
    stellungen = [p for p in punkte if not p.eilgang and not p.frei]
    if w.rest is None or not stellungen:
        return 0.0
    a, spitze, winkel = _auf_dem_strahl(
        [p.a for p in stellungen],
        [p.r for p in stellungen],
        [p.q for p in stellungen],
        [p.phi for p in stellungen],
        form.radius,
    )
    return _rest_ueber(w, form, spitze, a, np.radians(winkel))


def _quer_plan(a, r, winkel, radius, schritt_phi, neigung=0.0, stetig=False, slope=None):
    """Der Plan der Spirale mit der Querachse für eine Kugel mit `radius` (normale_quer):
    (a, Spitze x, Versatz q, ψ in Grad, Punkte, die bleiben, Normale der Hüllfläche in Grad – an
    den Zwischenstellungen zwischen denen ihrer Nachbarn gedreht). Springt ψ zwischen zwei Punkten um
    mehr als QUER_SPRUNG Schritte (eine Innenecke: dort liegt die Kugel in der Ecke, die Normale
    ist nicht eindeutig; um eine Außenkante rollt sie mit 1–3° je Punkt, das bleibt), dreht das
    Werkzeug um die ruhende Kugelmitte in Schritten von `schritt_phi`. `neigung`: die Kugel so
    viele Grad neben der Normalen (normale_quer); `stetig`: ψ läuft nie zurück (_stetig);
    `slope`: normale_quer."""
    psi, x, q, normale = normale_quer(
        r, winkel, radius, a, neigung, stetig, mit_normale=True, slope=slope
    )
    rho = np.asarray(r, dtype=float) + radius
    phi = np.radians(np.asarray(winkel, dtype=float))
    teile_a, teile_x, teile_q, teile_psi, teile_n, fest = [], [], [], [], [], []
    anzahl = 0
    # Nur an den Sprüngen ist etwas zu tun; dazwischen gehen die Punkte am Stück durch (bis
    # P-2026-10-11-09 Punkt für Punkt: 0,7 s an der Schlichtbahn des 4-Achs-Testteils).
    if len(psi) > 1:
        spruenge = (
            np.flatnonzero(np.ceil(np.abs(np.diff(psi)) / schritt_phi - 1e-9) > QUER_SPRUNG) + 1
        )
    else:
        spruenge = np.zeros(0, dtype=np.int64)
    vorher = 0
    for k in [*spruenge.tolist(), len(psi)]:
        if k > vorher:
            teile_a.append(a[vorher:k])
            teile_x.append(x[vorher:k])
            teile_q.append(q[vorher:k])
            teile_psi.append(psi[vorher:k])
            teile_n.append(normale[vorher:k])
            anzahl += k - vorher
            vorher = k
        if k < len(psi):
            sprung = psi[k] - psi[k - 1]
            schritte = int(math.ceil(abs(sprung) / schritt_phi - 1e-9))
            if schritte > QUER_SPRUNG:
                t = np.arange(1, schritte) / schritte
                zwischen = psi[k - 1] + sprung * t
                um_kante = _um_die_kante(a, x, q, psi, k, radius, t, zwischen)
                if um_kante is not None:
                    # Um eine Außenkante: Der Berührpunkt bleibt liegen, die Mitte wandert mit
                    # (Manuel, 2026-10-05: „es hackt … an den Kanten“ – um die ruhende Mitte
                    # gedreht und dann weiter, pendelte Y alle fünf Sätze zurück).
                    a_t, x_t, q_t = um_kante
                else:
                    # In einer Innenecke: Die Kugel liegt in der Ecke, das Werkzeug dreht um
                    # die ruhende Mitte.
                    beta = phi[k - 1] - np.radians(zwischen)
                    a_t = np.full(schritte - 1, a[k - 1])
                    x_t = rho[k - 1] * np.cos(beta) - radius
                    q_t = rho[k - 1] * np.sin(beta)
                teile_a.append(a_t)
                teile_x.append(x_t)
                teile_q.append(q_t)
                teile_psi.append(zwischen)
                teile_n.append(normale[k - 1] + (normale[k] - normale[k - 1]) * t)
                fest.extend(range(anzahl - 1, anzahl + schritte))
                anzahl += schritte - 1
    a_alle, x_alle, q_alle, psi_alle, fest, n_alle = _uebergaenge(
        np.concatenate(teile_a),
        np.concatenate(teile_x),
        np.concatenate(teile_q),
        np.concatenate(teile_psi),
        fest,
        radius,
        np.concatenate(teile_n),
    )
    fest.extend((np.flatnonzero(_a_knicke(a_alle)) + 1).tolist())
    fest = sorted({i for i in fest if 0 < i < len(a_alle) - 1})
    return a_alle, x_alle, q_alle, psi_alle, fest, n_alle


def _um_die_kante(a, x, q, psi, k, radius, t, zwischen):
    """Die Zwischenstellungen von Punkt k − 1 zu k des Plans, wenn die Kugel dort um eine
    Außenkante rollt – ihr Berührpunkt (die Mitte um den Radius gegen die Normale ψ) wandert
    weniger als ihre Mitte: Der Berührpunkt zieht gerade von einem zum anderen, ψ dreht in den
    Schritten `zwischen` (Anteile `t`), die Mitte steht um den Radius darüber. (a, x, q) – oder
    None in einer Innenecke (dort ruht die Mitte, _quer_plan)."""

    def mitte(i):
        w = math.radians(psi[i])
        u = (math.cos(w), math.sin(w))
        return (
            (x[i] + radius) * u[0] - q[i] * u[1],
            (x[i] + radius) * u[1] + q[i] * u[0],
        ), u

    (c1, u1), (c2, u2) = mitte(k - 1), mitte(k)
    p1 = (c1[0] - radius * u1[0], c1[1] - radius * u1[1])
    p2 = (c2[0] - radius * u2[0], c2[1] - radius * u2[1])
    if math.dist(p1, p2) > math.dist(c1, c2):
        return None
    w = np.radians(zwischen)
    cu, su = np.cos(w), np.sin(w)
    cx = p1[0] + t * (p2[0] - p1[0]) + radius * cu
    cy = p1[1] + t * (p2[1] - p1[1]) + radius * su
    a_t = a[k - 1] + t * (a[k] - a[k - 1])
    return a_t, cx * cu + cy * su - radius, cy * cu - cx * su


def _uebergaenge(a, x, q, psi, fest, radius, normale=None):
    """Wo die Mitte der Kugel zwischen zwei Punkten des Plans springt – viel weiter als die
    Schritte um sie herum (QUER_SPRUNG_MITTE) –, Zwischenstellungen auf der Geraden
    zwischen den beiden Mitten, alle QUER_UEBERGANG; ihre Höhe rechnet danach die Hüllfläche
    (vierachs_quer.stellungen). Das geschieht, wo das Teil unter die Drehmitte geht: Von der Achse
    aus sieht die Spirale dort nicht jede Stelle der Hüllfläche, die Mitte springt (an Manuels
    Teil hinten um gut 1 mm – die Gerade darüber schnitt 0,05 mm ins Teil, P-2026-10-03-22).
    Gibt (a, x, q, ψ, fest, Normale) zurück, die Nummern in `fest` verschoben; die Normale (Grad,
    ohne Angabe ψ) an den neuen zwischen denen der Nachbarn."""
    normale = np.asarray(psi if normale is None else normale, dtype=float)
    if len(a) < 2:
        return a, x, q, psi, fest, normale
    rad = np.radians(psi)
    mx = (x + radius) * np.cos(rad) - q * np.sin(rad)
    my = (x + radius) * np.sin(rad) + q * np.cos(rad)
    sprung = np.hypot(np.diff(mx), np.diff(my))
    # Ein Sprung ist ein Schritt, viel weiter als die Schritte um ihn herum (je QUER_UMGEBUNG
    # davor und danach, ihr Median) – auf einer ebenen Fläche wandert die Mitte quer, ohne dass
    # ψ sich dreht, das ist kein Sprung.
    breit = np.pad(sprung, QUER_UMGEBUNG, mode="edge")
    fenster = np.lib.stride_tricks.sliding_window_view(breit, 2 * QUER_UMGEBUNG + 1)
    umgebung = np.median(fenster, axis=1)
    noetig = sprung > QUER_SPRUNG_MITTE * umgebung + QUER_UEBERGANG
    if not noetig.any():
        return a, x, q, psi, fest, normale
    schritte = np.flatnonzero(noetig)
    teile = np.ceil(sprung[schritte] / QUER_UEBERGANG).astype(np.int64)
    je = teile - 1
    welcher = np.repeat(schritte, je)
    bruch = (np.arange(int(je.sum())) - np.repeat(np.cumsum(je) - je, je) + 1) / np.repeat(
        teile, je
    )
    a_z = a[welcher] + bruch * (a[welcher + 1] - a[welcher])
    psi_z = psi[welcher] + bruch * (psi[welcher + 1] - psi[welcher])
    n_z = normale[welcher] + bruch * (normale[welcher + 1] - normale[welcher])
    mx_z = mx[welcher] + bruch * (mx[welcher + 1] - mx[welcher])
    my_z = my[welcher] + bruch * (my[welcher + 1] - my[welcher])
    rad_z = np.radians(psi_z)
    x_z = mx_z * np.cos(rad_z) + my_z * np.sin(rad_z) - radius
    q_z = my_z * np.cos(rad_z) - mx_z * np.sin(rad_z)
    t_alle = np.concatenate([np.arange(len(a), dtype=float), welcher + bruch])
    ordnung = np.argsort(t_alle, kind="stable")
    neue_nummer = np.empty(len(t_alle), dtype=np.int64)
    neue_nummer[ordnung] = np.arange(len(t_alle))
    return (
        np.concatenate([a, a_z])[ordnung],
        np.concatenate([x, x_z])[ordnung],
        np.concatenate([q, q_z])[ordnung],
        np.concatenate([psi, psi_z])[ordnung],
        [int(neue_nummer[i]) for i in fest],
        np.concatenate([normale, n_z])[ordnung],
    )


def _heben_vor_drehen(a, x, q, psi, fest, normale):
    """Wo die Spitze nach dem Umrechnen auf die Hüllfläche des Fräsers (vierachs_quer.stellungen)
    zwischen zwei Punkten weit steigt oder fällt – mehr als QUER_HEBEN_AB und QUER_SPRUNG_MITTE-mal
    so weit wie um sie herum, quer kaum versetzt –, kommt eine Ecke dazwischen: Steigt sie, geht es
    erst längs der Werkzeugachse hinauf (ψ und q des Punkts davor), dann wird gedreht; fällt sie,
    wird oben gedreht und dann hinab gefahren. Über einer Stellung aus der Hüllfläche ist längs der
    Werkzeugachse alles frei. Gerade von unten nach oben und dabei gedreht strich das Werkzeug an
    Manuels Nasen-Testteil an einer Seitenfläche entlang, die parallel zur Werkzeugachse lag, und
    schnitt bis 0,1 mm hinein (ψ 90,0 → 90,5°, die Spitze −9,6 → 7,1 mm; P-2026-10-11-61). Gibt
    (a, x, q, ψ, fest, Normale) zurück – die Ecke und ihre Nachbarn bleiben beim Zusammenfassen."""
    a, x, q, psi, normale = (np.asarray(v, dtype=float) for v in (a, x, q, psi, normale))
    if len(x) < 2:
        return a, x, q, psi, fest, normale
    weit = np.abs(np.diff(x))
    breit = np.pad(weit, QUER_UMGEBUNG, mode="edge")
    fenster = np.lib.stride_tricks.sliding_window_view(breit, 2 * QUER_UMGEBUNG + 1)
    umgebung = np.median(fenster, axis=1)
    ecken = np.flatnonzero(
        (weit > QUER_HEBEN_AB)
        & (weit > QUER_SPRUNG_MITTE * umgebung)
        & (np.abs(np.diff(q)) <= QUER_SEITLICH)
    )
    if not len(ecken):
        return a, x, q, psi, fest, normale
    steigt = x[ecken + 1] > x[ecken]
    # Steigt sie: an der Stelle davor hinauf; fällt sie: an der Stelle danach, noch oben.
    wo = np.where(steigt, ecken, ecken + 1)
    hoehe = np.maximum(x[ecken], x[ecken + 1])
    a = np.insert(a, ecken + 1, a[wo])
    x = np.insert(x, ecken + 1, hoehe)
    q = np.insert(q, ecken + 1, q[wo])
    psi = np.insert(psi, ecken + 1, psi[wo])
    normale = np.insert(normale, ecken + 1, normale[wo])
    neu = ecken + 1 + np.arange(len(ecken))  # wo die Ecken jetzt stehen
    fest = [int(i + np.searchsorted(ecken, i, side="left")) for i in fest]
    fest = sorted({*fest, *(neu - 1).tolist(), *neu.tolist(), *(neu + 1).tolist()})
    fest = [i for i in fest if 0 < i < len(x) - 1]
    return a, x, q, psi, fest, normale


def _quer_ausgeben(
    punkte,
    a,
    x,
    q,
    psi,
    fest,
    sicher,
    abstand,
    drehung,
    radius,
    neigung=0.0,
    toleranz=BAHN_TOLERANZ,
    innen=QUER_INNEN,
    frei=None,
    normale=None,
    check=None,
):
    """Hängt die Stellungen (a, x, q, ψ) an `punkte`: im Eilgang über den Anfang, die Punkte
    zusammengefasst (_zusammen_quer, geprüft am Weg des Punkts `radius` über der Spitze, längs der
    Normalen – `normale` je Punkt in Grad, ohne sie ψ − `neigung` –, höchstens `toleranz` außen und `innen` innen – was `innen` über
    QUER_INNEN hinausgeht, ist das Spiel beim Schruppen, und darum rücken die bleibenden Punkte
    nach außen), am Ende radial hinaus. Der Winkel zählt weiter, wo die Rundachse steht.
    `frei` je Stellung (_quer_frei): das Stück dorthin durchs Freie – wo es wechselt, bleibt der
    Punkt. `check`: die Schlussprüfung der bleibenden Punkte (_final_check)."""
    weiter = punkte[-1].phi
    if drehung > 0:
        versatz = 360.0 * math.ceil((weiter - psi[0]) / 360.0 - 1e-9)
    else:
        versatz = -360.0 * math.ceil((psi[0] - weiter) / 360.0 - 1e-9)
    anfahren = Punkt(True, float(a[0]), sicher, float(psi[0] + versatz), q=float(q[0]))
    if anfahren != punkte[-1]:
        punkte.append(anfahren)
    if frei is not None:
        frei = np.asarray(frei, dtype=bool)
        fest = sorted(set(fest) | set(np.flatnonzero(frei[:-1] != frei[1:]).tolist()))
    bleibt = _zusammen_quer(x, q, psi, radius, toleranz, abstand, fest, neigung, innen, normale)
    # Mit Spiel beim Schruppen: die bleibenden Punkte so weit hinaus, dass nichts ins Aufmaß
    # schneidet; sonst (Schlichten) wie bisher.
    hebung = (
        _quer_hebung(x, q, psi, radius, bleibt, neigung, normale)
        if innen > QUER_INNEN
        else np.zeros(len(bleibt))
    )
    # Am Stück umgerechnet, dann je Punkt nur noch angelegt – dieselben Zahlen wie float() je
    # Punkt (P-2026-10-11-09: an der Schlichtbahn des 4-Achs-Testteils 0,4 s für 70 000 Punkte).
    i = np.asarray(bleibt, dtype=np.int64)
    a_b, x_b, q_b, psi_b = (np.asarray(v, dtype=float)[i] for v in (a, x, q, psi))
    x_b = x_b + np.asarray(hebung, dtype=float)
    frei_b = frei[i] if frei is not None else np.zeros(len(i), dtype=bool)
    if check is not None:
        a_b, x_b, q_b, psi_b, frei_b = check(a_b, x_b, q_b, psi_b, frei_b)
    a_b, x_b, q_b, frei_b = (v.tolist() for v in (a_b, x_b, q_b, frei_b))
    psi_b = (psi_b + versatz).tolist()
    if frei_b:
        frei_b[0] = False
    punkte.extend(
        Punkt(False, a_, x_, psi_, q=q_, frei=f_)
        for a_, x_, psi_, q_, f_ in zip(a_b, x_b, psi_b, q_b, frei_b, strict=True)
    )
    letzter = len(a) - 1
    punkte.append(
        Punkt(True, float(a[letzter]), sicher, float(psi[letzter] + versatz), q=float(q[letzter]))
    )


class _QuerAbstand:
    """Wie weit die Kurve, die die Maschine zwischen zwei Punkten der Spirale mit der Querachse
    fährt (x, q und ψ zugleich geradlinig; die Kugelmitte im Teil auf Rot(ψ(t)) · (x(t) + R,
    q(t))), an den ausgelassenen Punkten dazwischen von diesen abweicht – längs ihrer Normalen
    (außen positiv) und quer dazu (_zusammen_quer, _quer_hebung). Die Normale: `normale` (Grad,
    je Punkt, _quer_plan), ohne sie ψ − `neigung`. Mit „C dreht nicht zurück“ (_stetig) steht ψ
    nicht auf der Normalen: An der Seite der Nase von Manuels Testteil lag die echte Normale quer
    zur Werkzeugachse, quer ließ die Prüfung 0,5 mm zu – die zusammengefasste Schlichtbahn schnitt
    dort bis 0,1 mm ins Teil (P-2026-10-11-61)."""

    def __init__(self, x, q, psi, radius, neigung=0.0, normale=None):
        self.x = np.asarray(x, dtype=float)
        self.q = np.asarray(q, dtype=float)
        self.psi = np.asarray(psi, dtype=float)
        self.radius = radius
        rad = np.radians(self.psi)
        self.mitte_x = (self.x + radius) * np.cos(rad) - self.q * np.sin(rad)
        self.mitte_y = (self.x + radius) * np.sin(rad) + self.q * np.cos(rad)
        if normale is None:
            normale = rad - math.radians(neigung)
        else:
            normale = np.radians(np.asarray(normale, dtype=float))
        self.c, self.s = np.cos(normale), np.sin(normale)

    def zwischen(self, i, j):
        """(längs, seitlich) je Punkt zwischen i und j (beide nicht dabei)."""
        x, q, psi, radius = self.x, self.q, self.psi, self.radius
        k = np.arange(i + 1, j)
        t = (k - i) / (j - i)
        xt = x[i] + t * (x[j] - x[i])
        qt = q[i] + t * (q[j] - q[i])
        pt = np.radians(psi[i] + t * (psi[j] - psi[i]))
        ct, st = np.cos(pt), np.sin(pt)
        dx = (xt + radius) * ct - qt * st - self.mitte_x[k]
        dy = (xt + radius) * st + qt * ct - self.mitte_y[k]
        return dx * self.c[k] + dy * self.s[k], dy * self.c[k] - dx * self.s[k]


def _quer_hebung(x, q, psi, radius, bleibt, neigung=0.0, normale=None):
    """Je bleibendem Punkt: so weit nach außen (längs seiner Normalen), dass die Kurve zu seinen
    bleibenden Nachbarn an keinem ausgelassenen Punkt innen liegt – um das, was _zusammen_quer
    mit `innen` beim Schruppen darunter ließ (höchstens das Spiel; 0, wo nichts darunter lag).
    x ist der Radius im mitdrehenden Rahmen: beide Enden angehoben, hebt es das ganze Stück."""
    abstand = _QuerAbstand(x, q, psi, radius, neigung, normale)
    hebung = np.zeros(len(bleibt))
    for k in range(len(bleibt) - 1):
        i, j = bleibt[k], bleibt[k + 1]
        if j <= i + 1:
            continue
        laengs, _seitlich = abstand.zwischen(i, j)
        fehlt = float(max(0.0, -np.min(laengs)))
        if fehlt > 0.0:
            hebung[k] = max(hebung[k], fehlt)
            hebung[k + 1] = max(hebung[k + 1], fehlt)
    return hebung


def _zusammen_quer(
    x, q, psi, radius, toleranz, hoechstens, fest=(), neigung=0.0, innen=QUER_INNEN, normale=None
):
    """Die Punkte, die von der Spirale mit der Querachse bleiben (wie _zusammengefasst, nur
    im Rahmen des Teils gemessen). Die Maschine fährt zwischen zwei Punkten x, q und ψ
    zugleich geradlinig; die Kugelmitte läuft dabei im Teil auf der Kurve Rot(ψ(t)) · (x(t) +
    R, q(t)) – auf einer Ebene (ψ hält) eine Gerade, auf einem Zylinder (x und q halten) ein
    Bogen, beides genau. Ein Punkt kann weg, wenn diese Kurve an ihm längs seiner Normalen
    höchstens `toleranz` außen und `innen` innen liegt und quer dazu höchstens
    QUER_SEITLICH – quer heißt nur: an einer anderen Stelle derselben Bahn. Je Lauf das
    längste Stück, das passt (verdoppeln, dann halbieren), höchstens `hoechstens` Punkte;
    die Punkte in `fest` bleiben (Ringe, Innenecken). Mit radius 0 (die Spitze eines Fräsers,
    der keine Kugel ist) seitlich höchstens QUER_SEITLICH_SPITZE. Steht die Kugel um `neigung`
    neben der Normalen (normale_quer), zählt längs und quer zur Normalen ψ − `neigung` – oder zu
    `normale` (Grad je Punkt, _QuerAbstand). Das rechnet der Rechenkern (kern.quer_kette); ohne
    ihn rechnen lange Bahnen die Nebenrechner in Stücken (_zusammen_quer_verteilt) – Punkt für
    Punkt dasselbe Ergebnis."""
    from . import kern

    n = len(x)
    grenzen = sorted({0, n - 1} | {int(i) for i in fest if 0 < i < n - 1})
    if normale is None:
        richtung = np.radians(np.asarray(psi, dtype=float)) - math.radians(neigung)
    else:
        richtung = np.radians(np.asarray(normale, dtype=float))
    seitlich = QUER_SEITLICH if radius > 0 else QUER_SEITLICH_SPITZE
    bleibt = kern.quer_kette(
        x, q, psi, richtung, grenzen, hoechstens, radius, toleranz, innen, seitlich
    )
    if bleibt is not None:
        return bleibt
    if n >= QUER_PARALLEL_AB:
        bleibt = _zusammen_quer_verteilt(
            x, q, psi, radius, toleranz, hoechstens, grenzen, neigung, innen, normale
        )
        if bleibt is not None:
            return bleibt
    return zusammen_quer_kette(
        x, q, psi, radius, toleranz, hoechstens, grenzen, neigung, innen, 0, n - 1, normale
    )


# Nebenrechner (P-2026-10-10-57): ab so vielen Punkten rechnen sie _zusammen_quer in Stücken – am
# 4-Achs-Testteil 4 s in 390 000 kleinen Prüfungen nacheinander.
QUER_PARALLEL_AB = 10000
QUER_STUECK_MINDESTENS = 2500  # Punkte je Stück
QUER_STUECKE_JE_ARBEITER = 2


def zusammen_quer_kette(
    x, q, psi, radius, toleranz, hoechstens, grenzen, neigung, innen, start, stopp, normale=None
):
    """Die bleibenden Punkte von _zusammen_quer ab dem Punkt `start` (er bleibt), bis einer bei
    `stopp` oder dahinter liegt – `grenzen`: die Punkte, die bleiben, aufsteigend (der erste nicht
    hinter `start`). Ab einem Punkt, der bleibt, ist die Kette dieselbe, woher man auch kam: Darum
    lassen sich Stücke getrennt rechnen und zusammensetzen."""
    seitlich_hoechstens = QUER_SEITLICH if radius > 0 else QUER_SEITLICH_SPITZE
    if isinstance(grenzen, np.ndarray):  # so kommen sie zum Nebenrechner
        grenzen = grenzen.tolist()
    abstand = _QuerAbstand(x, q, psi, radius, neigung, normale)

    def passt(i, j):
        if j <= i + 1:
            return True
        laengs, seitlich = abstand.zwischen(i, j)
        return bool(
            np.all(laengs <= toleranz)
            and np.all(laengs >= -innen)
            and np.all(np.abs(seitlich) <= seitlich_hoechstens)
        )

    bleibt = [start]
    anfang = start
    k = max(0, bisect.bisect_right(grenzen, start) - 1)
    for bis in grenzen[k + 1 :]:
        while anfang < bis:
            if anfang >= stopp:
                return bleibt
            ende = min(bis, anfang + hoechstens)
            # Verdoppeln, bis es nicht mehr passt, dann halbieren.
            gut, schlecht = anfang + 1, None
            schritt = 1
            while schlecht is None:
                j = min(gut + schritt, ende)
                if passt(anfang, j):
                    gut = j
                    if j == ende:
                        break
                    schritt *= 2
                else:
                    schlecht = j
            while schlecht is not None and schlecht - gut > 1:
                j = (gut + schlecht) // 2
                if passt(anfang, j):
                    gut = j
                else:
                    schlecht = j
            bleibt.append(gut)
            anfang = gut
    return bleibt


def _zusammen_quer_verteilt(
    x, q, psi, radius, toleranz, hoechstens, grenzen, neigung, innen, normale=None
):
    """_zusammen_quer auf den Nebenrechnern: je Stück die Kette ab seinem Anfang, ein Stück über
    sein Ende hinaus; zusammengesetzt am ersten Punkt, den beide Ketten haben. Die Stücke
    beginnen, wo es geht, an einer Grenze (einem Punkt, der bleibt): Dort treffen sich die Ketten
    sicher – sonst laufen sie auf einer gleichmäßigen Spirale nebeneinander her, ohne sich zu
    treffen, und der Rest blieb hier zu rechnen (an der Schlichtbahn des 4-Achs-Testteils 1,6 s
    von 1,8 s; P-2026-10-11-07). None ohne Nebenrechner (dann rechnet der Aufrufer selbst)."""
    import FreeCAD

    from . import nebenrechner as nr

    pool = nr.pool()
    n = len(x)
    if not pool.verfuegbar() or pool.anzahl < 2:
        return None
    stuecke = min(pool.anzahl * QUER_STUECKE_JE_ARBEITER, n // QUER_STUECK_MINDESTENS)
    if stuecke < 2:
        return None
    x, q, psi = (np.asarray(v, dtype=float) for v in (x, q, psi))
    if normale is not None:
        normale = np.asarray(normale, dtype=float)
    an_grenze = set(grenzen)
    spanne = n / stuecke
    anfaenge = [0]
    for k in range(1, stuecke):
        ziel = k * spanne
        i = bisect.bisect_left(grenzen, ziel)
        nah = [grenzen[j] for j in (i - 1, i) if 0 <= j < len(grenzen) and 0 < grenzen[j] < n - 1]
        von = min(nah, key=lambda g: abs(g - ziel)) if nah else None
        if von is None or abs(von - ziel) > spanne / 2:
            von = round(ziel)
        if von > anfaenge[-1]:
            anfaenge.append(von)
    stuecke = len(anfaenge)
    ueberlapp = max(256, 16 * int(hoechstens))
    auftraege = []
    for k, von in enumerate(anfaenge):
        if k == stuecke - 1:
            stopp = n - 1
        elif anfaenge[k + 1] in an_grenze:
            stopp = anfaenge[k + 1]  # dort endet die Kette, und dort beginnt die nächste
        else:
            stopp = min(n - 1, anfaenge[k + 1] + ueberlapp)
        bis = min(n, stopp + int(hoechstens) + 2)
        # Die Grenzen relativ zum Stück: eine am Anfang, alle dahinter bis eine hinter dem Ende.
        relativ = [0]
        for g in grenzen[bisect.bisect_right(grenzen, von) :]:
            relativ.append(g - von)
            if g >= bis:
                break
        auftraege.append(
            pool.auftrag(
                "vierachs_bahn",
                "zusammen_quer_kette",
                x[von:bis],
                q[von:bis],
                psi[von:bis],
                radius,
                toleranz,
                hoechstens,
                np.asarray(
                    relativ, dtype=np.int64
                ),  # eine Liste durchsuchte der Pool Zahl für Zahl
                neigung,
                innen,
                0,
                stopp - von,
                normale[von:bis] if normale is not None else None,
            )
        )
    try:
        ketten = pool.warten(auftraege, zwischendurch=nr.ereignisse_ohne_eingaben)
    except nr.Fehler as fehler:
        FreeCAD.Console.PrintWarning(
            f"CAM-Addon: Bahn zusammenfassen auf den Nebenrechnern gescheitert, rechne hier: "
            f"{fehler}\n"
        )
        return None
    ergebnis = [anfaenge[0] + i for i in ketten[0]]
    k = 1
    while k < stuecke:
        von = anfaenge[k]
        kette = [von + i for i in ketten[k]]
        stelle = {wert: m for m, wert in enumerate(kette)}
        # Die Kette steigt: ab dem ersten Punkt nicht vor `von` suchen.
        ab = bisect.bisect_left(ergebnis, von)
        treffer = next((p for p in range(ab, len(ergebnis)) if ergebnis[p] in stelle), None)
        if treffer is not None:
            ergebnis = ergebnis[:treffer] + kette[stelle[ergebnis[treffer]] :]
            k += 1
            continue
        # Die Ketten trafen sich im Überlapp nicht: hier weiter – bis zum nächsten Stück, das an
        # einer Grenze beginnt (dort trifft es sicher), sonst bis zum Ende.
        weiter = next((m for m in range(k + 1, stuecke) if anfaenge[m] in an_grenze), None)
        rest = zusammen_quer_kette(
            x,
            q,
            psi,
            radius,
            toleranz,
            hoechstens,
            grenzen,
            neigung,
            innen,
            ergebnis[-1],
            n - 1 if weiter is None else anfaenge[weiter],
            normale,
        )
        ergebnis = ergebnis + rest[1:]
        if weiter is None:
            break
        k = weiter
    return ergebnis


def _hull_at_ends(netz, laengs, radial, form, teil_vorne, teil_hinten, phi):
    """The hull exactly at both ends of the part, one row each: (front, back) – for _auffuellen."""
    weite = max(teil_vorne - teil_hinten, GLEICH)
    hinten = np.full(len(phi), teil_hinten)
    zeilen = vh.je_winkel(netz, laengs, radial, form, hinten, weite, 2, phi)
    return zeilen[1], zeilen[0]


def _held_beyond(a, r, teil_vorne, teil_hinten):
    """The radii `r` of a path along a helical groove, in front of and behind the part at least as
    high as where the path crosses its end: The groove turns on with the path. At the angle of the
    moment (_auffuellen) the end of the part is no longer groove, and the tool rose while half of
    it was still in the open end – 3 mm of the groove stayed there. Never below the hull itself, so
    also safe with a collar. `r` is not finite where the tool meets nothing."""
    im_teil = np.flatnonzero((a <= teil_vorne + GLEICH) & (a >= teil_hinten - GLEICH))
    if not len(im_teil):
        return r
    i, j = im_teil[0], im_teil[-1]
    r = np.where(np.isfinite(r), r, -np.inf)
    r[:i] = np.maximum(r[:i], r[i])
    r[j + 1 :] = np.maximum(r[j + 1 :], r[j])
    return r


def _auffuellen(huelle, anfang_je_winkel, schritt, teil_vorne, teil_hinten, enden):
    """Vor und hinter dem Teil – wo die Mitte des Fräsers über das Teil hinaus ist – die Tiefe
    an seinem Ende: Der Fräser fährt so an und aus dem Teil heraus, wie er an dessen Ende war,
    statt mit dem Rand an der Kante hinabzurollen (wie das Schruppen, V3f)."""
    # `enden` (_hull_at_ends): the height exactly at the end, not the one of the last row inside.
    # That row lies up to one step further in – 0.7 mm for the spiral, a whole pitch (60 mm) along
    # a helical groove: where the part rises towards its end (a collar behind the groove) the tool
    # went up to 6 mm into it. Beyond the end the hull is never higher than at the end.
    ergebnis = huelle.copy()
    zeilen = np.arange(len(huelle))[:, None]
    vorne = np.floor((teil_vorne - anfang_je_winkel) / schritt + 1e-9).astype(np.int64)
    hinten = np.ceil((teil_hinten - anfang_je_winkel) / schritt - 1e-9).astype(np.int64)
    vorne = np.clip(vorne, 0, len(huelle) - 1)
    hinten = np.clip(hinten, 0, len(huelle) - 1)
    wert_vorne, wert_hinten = enden
    davor = (zeilen > vorne[None, :]) & np.isfinite(wert_vorne)[None, :]
    dahinter = (zeilen < hinten[None, :]) & np.isfinite(wert_hinten)[None, :]
    ergebnis = np.where(davor, wert_vorne[None, :], ergebnis)
    return np.where(dahinter, wert_hinten[None, :], ergebnis)


def _nicht_tiefer(rest, form, grenze, a, phi):
    """Wie tief die Spitze an den Punkten (a, φ in rad) höchstens darf, damit der Fräser
    nirgends mehr als `grenze` unter den Rest nach dem Schruppen schneidet: je Stelle des
    Rests unter dem Fräser seine Höhe dort minus Profil – der höchste Wert, minus `grenze`.
    Zwischen den Rasterpunkten gilt der höchste Nachbar."""
    rest_a, rest_phi, _rest_r = rest
    schritt_a = rest_a[1] - rest_a[0]
    schritt_phi = rest_phi[1] - rest_phi[0]
    tiefste = _tiefste(rest, form) - grenze
    lage_a = (a - rest_a[0]) / schritt_a
    lage_phi = np.mod(phi - rest_phi[0], 2 * math.pi) / schritt_phi
    ergebnis = np.full(len(a), -math.inf)
    for i in (np.floor(lage_a), np.ceil(lage_a)):
        drin = (i >= 0) & (i < len(rest_a))
        zeile = np.clip(i, 0, len(rest_a) - 1).astype(np.int64)
        for j in (np.floor(lage_phi), np.ceil(lage_phi)):
            spalte = j.astype(np.int64) % len(rest_phi)
            ergebnis = np.maximum(ergebnis, np.where(drin, tiefste[zeile, spalte], -math.inf))
    return ergebnis


# Der letzte Rest und Fräser in _tiefste – dieselbe Bahn fragt zweimal (Rest über der Bahn, freie
# Stücke), und die Rechnung über das ganze Raster kostet am Testteil 2 s.
_tiefste_gemerkt = (None, None, None)


def _tiefste(rest, form):
    """Je Rasterstelle des Rests: so tief darf die Spitze dort höchstens, damit der Fräser nirgends
    unter den Rest schneidet (_nicht_tiefer ohne Grenze und Nachschlagen)."""
    global _tiefste_gemerkt
    from . import kern

    if _tiefste_gemerkt[0] is rest[2] and _tiefste_gemerkt[1] == form:
        return _tiefste_gemerkt[2]
    rest_a, rest_phi, rest_r = rest
    schritt_a = rest_a[1] - rest_a[0]
    schritt_phi = rest_phi[1] - rest_phi[0]
    radius = form.radius
    n_a = int(math.ceil(radius / schritt_a))
    klein = max(float(np.min(rest_r)), radius)
    n_phi = min(len(rest_phi) // 2, int(math.ceil(math.asin(radius / klein) / schritt_phi)) + 1)
    rand = np.full((n_a, rest_r.shape[1]), -math.inf)
    breit = np.concatenate([rand, rest_r, rand])
    tiefste = kern.tiefste(rest_r, schritt_a, schritt_phi, n_phi, form)
    if tiefste is None and rest_r.size * (2 * n_a + 1) * (2 * n_phi + 1) >= TIEFSTE_PARALLEL_AB:
        tiefste = _tiefste_verteilt(breit, n_a, n_phi, schritt_a, schritt_phi, form, len(rest_a))
    if tiefste is None:
        tiefste = tiefste_stueck(breit, n_a, n_phi, schritt_a, schritt_phi, form, len(rest_a))
    _tiefste_gemerkt = (rest_r, form, tiefste)
    return tiefste


# Nebenrechner (P-2026-10-10-62): ab so viel Arbeit (Zellen mal Nachbarn) rechnen sie _tiefste in
# Zeilenblöcken – am 4-Achs-Testteil 2 s je Schlichtbahn.
TIEFSTE_PARALLEL_AB = 20_000_000


def tiefste_stueck(breit, n_a, n_phi, schritt_a, schritt_phi, form, zeilen_anzahl):
    """_tiefste für `zeilen_anzahl` Zeilen des Rests – `breit`: diese Zeilen und n_a davor und
    dahinter (am Rand -inf). Hier im Prozess oder im Nebenrechner für einen Block."""
    radius = form.radius
    tiefste = np.full((zeilen_anzahl, breit.shape[1]), -math.inf)
    with np.errstate(invalid="ignore"):
        for i in range(-n_a, n_a + 1):
            zeilen = breit[n_a + i : n_a + i + zeilen_anzahl]
            for j in range(-n_phi, n_phi + 1):
                r_p = np.roll(zeilen, -j, axis=1)
                delta = j * schritt_phi
                seitlich = r_p * abs(math.sin(delta))
                abstand = np.sqrt((i * schritt_a) ** 2 + seitlich * seitlich)
                # Genau am Rand berührt die Stirn nur – ohne Volumen. Mitgezählt meldete das
                # Schlichten an Manuels Teil 35 mm Rest hinter dem Teil, wo der Rand der Kugel
                # die stehende Stange am Abstich streifte (P-2026-10-03-30).
                unter = abstand < radius - 1e-9
                wert = r_p * math.cos(delta) - form.hoehe(np.minimum(abstand, radius))
                np.maximum(tiefste, np.where(unter, wert, -math.inf), out=tiefste)
    return tiefste


def _tiefste_verteilt(breit, n_a, n_phi, schritt_a, schritt_phi, form, zeilen_anzahl):
    """tiefste_stueck in Zeilenblöcken auf den Nebenrechnern – jeder Block mit n_a Zeilen Rand
    davor und dahinter; None ohne sie."""
    import FreeCAD

    from . import nebenrechner as nr

    pool = nr.pool()
    if not pool.verfuegbar() or pool.anzahl < 2:
        return None
    bloecke = max(2, min(pool.anzahl * 2, zeilen_anzahl // 8))
    grenzen = [round(k * zeilen_anzahl / bloecke) for k in range(bloecke + 1)]
    bereiche = [(a, b) for a, b in zip(grenzen, grenzen[1:], strict=False) if b > a]
    auftraege = [
        pool.auftrag(
            "vierachs_bahn",
            "tiefste_stueck",
            np.ascontiguousarray(breit[a : b + 2 * n_a]),
            n_a,
            n_phi,
            schritt_a,
            schritt_phi,
            form,
            b - a,
        )
        for a, b in bereiche
    ]
    try:
        teile = pool.warten(auftraege, zwischendurch=nr.ereignisse_ohne_eingaben)
    except nr.Fehler as fehler:
        FreeCAD.Console.PrintWarning(
            f"CAM-Addon: Rest auf den Nebenrechnern gescheitert, rechne hier: {fehler}\n"
        )
        return None
    return np.concatenate(teile)


def _sehnenfehler(r, t=None):
    """Um so viel heben sich die Punkte, damit die Gerade zwischen zwei Punkten nicht unter die
    Hüllfläche fällt, wo sie sich nach außen wölbt: ein Achtel der zweiten Differenz, je
    Punkt das größte der Nachbarschaft, höchstens SEHNE_HOECHSTENS. `t`: wo die Punkte liegen
    (Nummer der Spirale, mit Zwischenpunkten gebrochen – _verfeinert); ohne: gleich weit."""
    wolbung = np.zeros(len(r))
    if len(r) >= 3 and t is None:
        zweite = -(r[:-2] - 2.0 * r[1:-1] + r[2:])
        wolbung[1:-1] = np.clip(zweite / 8.0, 0.0, SEHNE_HOECHSTENS)
    elif len(r) >= 3:  # über der Sehne der Nachbarn – gleich weit ist das die zweite Differenz/2
        t = np.asarray(t, dtype=float)
        anteil = (t[1:-1] - t[:-2]) / (t[2:] - t[:-2])
        ueber = r[1:-1] - (r[:-2] + anteil * (r[2:] - r[:-2]))
        wolbung[1:-1] = np.clip(ueber / 4.0, 0.0, SEHNE_HOECHSTENS)
    heben = wolbung.copy()
    heben[1:] = np.maximum(heben[1:], wolbung[:-1])
    heben[:-1] = np.maximum(heben[:-1], wolbung[1:])
    return heben


def _zusammengefasst(r, toleranz, hoechstens, fest=(), t=None, innen=0.0):
    """Die Punkte, die bleiben: Anfang, Ende, die Punkte in `fest` und so wenige dazwischen,
    dass die Gerade zwischen zwei bleibenden Punkten über keinem ausgelassenen liegt (höchstens
    `innen` darunter – beim Schruppen das Spiel im Aufmaß, sonst 0) und höchstens `toleranz`
    darüber – zwischen ihnen sind a und φ linear (an den Punkten in `fest` knickt a: ein Ring
    beginnt oder endet). Höchstens `hoechstens` Punkte weit. `t` wie bei _sehnenfehler: a und
    φ sind dann linear in t, die Weite zählt in t."""
    werte = r.tolist()
    stelle = list(range(len(werte))) if t is None else np.asarray(t, dtype=float).tolist()
    fest = set(fest)
    bleibt = [0]
    anfang = 0
    unten, oben = -math.inf, math.inf  # erlaubte Steigung ab dem Anfang
    for i in range(1, len(werte)):
        schritte = stelle[i] - stelle[anfang]
        steigung = (werte[i] - werte[anfang]) / schritte
        if schritte > hoechstens or not unten <= steigung <= oben:
            anfang = i - 1
            bleibt.append(anfang)
            schritte = stelle[i] - stelle[anfang]
            unten, oben = -math.inf, math.inf
        # Ab hier muss die Gerade über Punkt i liegen (höchstens `innen` darunter), höchstens
        # `toleranz` darüber.
        unten = max(unten, (werte[i] - innen - werte[anfang]) / schritte)
        oben = min(oben, (werte[i] + toleranz - werte[anfang]) / schritte)
        if i in fest and i < len(werte) - 1:
            bleibt.append(i)
            anfang = i
            unten, oben = -math.inf, math.inf
    if bleibt[-1] != len(werte) - 1:
        bleibt.append(len(werte) - 1)
    return bleibt


def _hinten_gerade(huelle, teil_hinten):
    """Hinter dem Teil (a < teil_hinten) je Winkel die Tiefe am Teilende: Im Überlauf fährt der
    Fräser das Profil des Teilendes gerade weiter, statt hinter der Kante hinabzurollen – eine
    Kugel sank dort bis zu ihrem Radius tiefer und schnitt eine Kerbe hinter das Teil
    (P-2026-10-03-08; wie _auffuellen beim Schlichten). Wo er am Teilende nichts trifft, bleibt
    es leer – dort bleibt er oben."""
    r = huelle.r.copy()
    hinten = np.flatnonzero(huelle.a < teil_hinten)
    if len(hinten) and hinten[-1] + 1 < len(huelle.a):
        r[hinten] = r[hinten[-1] + 1]
    return vh.Huelle(huelle.a, huelle.phi, r)


def _frei(a, r, phi, leer):
    """Je Punkt i: Ist das Stück dorthin frei (Punkt.frei)? `leer` je Punkt: steht dort nichts
    mehr über der Spitze? Frei ist ein Stück zwischen zwei leeren Punkten in einem Lauf, der
    zusammen mindestens freiwege.MINDEST mm lang ist – bis freiwege.VORLAUF mm vor seinem Ende:
    Davor bremst die Steuerung auf den Schnittvorschub (wie bei den Strategien im Quader)."""
    from . import freiwege as fw

    a, r, phi = (np.asarray(x, dtype=float) for x in (a, r, phi))
    frei = np.zeros(len(a), dtype=bool)
    if len(a) < 2:
        return frei
    mitte = np.maximum((r[1:] + r[:-1]) / 2, 0.0)
    laenge = np.sqrt(np.diff(a) ** 2 + np.diff(r) ** 2 + (mitte * np.radians(np.diff(phi))) ** 2)
    leer = np.asarray(leer, dtype=bool)
    for von, bis in _stuecke(leer[1:] & leer[:-1]):
        lauf = laenge[von : bis + 1]
        if float(lauf.sum()) < fw.MINDEST:
            continue
        bis_zum_ende = np.cumsum(lauf[::-1])[::-1] - lauf  # vom Ende des Stücks bis zum Material
        frei[von + 1 : bis + 2] = bis_zum_ende >= fw.VORLAUF
    return frei


def _a_knicke(a, t=None):
    """Je innerem Punkt: Ändert `a` dort seine Steigung – beginnt oder endet ein Ring? `t` wie
    bei _sehnenfehler: die Steigung über t."""
    if t is None:
        return np.abs(np.diff(a, 2)) > GLEICH
    steigung = np.diff(a) / np.diff(np.asarray(t, dtype=float))
    return np.abs(np.diff(steigung)) > GLEICH


def befehle(
    bahn,
    laengs,
    radial,
    buchstabe,
    drehsinn,
    vorschub,
    quer_auf_null=True,
    eintauchen=None,
    freivorschub=None,
    fraeser_radius=0.0,
    turning_speed=0.0,
):
    """Die Bahn als Path-Befehle.

    X, Y und Z sind die Spitze im Rahmen der Maschine: a längs, r radial (die
    Richtung `radial`). Die Rundachse `buchstabe` dreht das Teil darunter:
    Steht das Werkzeug unter φ zum Teil, ist ihr Wert −drehsinn · φ. `drehsinn`
    +1 heißt, ein positiver Wert dreht das Teil rechtshändig um `laengs` – so
    zeigt FreeCAD die Bahn. Vorschübe stehen zwischen G93 und G94: F = 1 ÷ Zeit,
    damit der Fräser am Werkstück mit `vorschub` (mm/min) fährt, egal wie weit er
    von der Achse weg ist. CAM führt F in mm/s, der Postprozessor schreibt ×60 –
    deshalb steht hier F ÷ 60. `quer_auf_null`: die Achse quer (bei C das Y) am
    Anfang auf 0, damit das Werkzeug auf der Mitte steht. `eintauchen`: der Vorschub
    (mm/min) zu Punkten, an denen der Fräser senkrecht eintaucht; ohne: `vorschub`.
    `freivorschub` (mm/min): zu freien Punkten (Punkt.frei); ohne: wie die anderen.
    `fraeser_radius`: Kippt der Fräser um eine Kante, läuft seine Stirn höchstens mit dem
    Vorschub (_weg_im_vorschub).
    `turning_speed` (rev/min; 0: unknown): free moves turn the rotary axis no faster than that.
    """
    import Path

    l_, u_, v_ = vh.rahmen(laengs, radial)
    genutzt = [i for i in range(3) if abs(l_[i]) > GLEICH or abs(u_[i]) > GLEICH]
    quer = [i for i in range(3) if i not in genutzt]
    radial_achsen = [i for i in range(3) if abs(u_[i]) > GLEICH]
    # Die Spitzen aller Punkte in einem Zug (P-2026-10-18-55: je Punkt kleine numpy-Rechnungen
    # kosteten an der Nase 0,44 von 0,71 s) – elementweise dieselben Rechenschritte, dieselben Zahlen.
    # Das Feld in Blöcken, dazwischen atmet das Fenster: am Geist stand es davor beim Anlegen je
    # Operation bis 1,3 s (P-2026-10-18-72).
    bloecke = []
    for anfang_ in range(0, len(bahn.punkte), ATMEN_JE_PUNKTE * 25):
        stueck = bahn.punkte[anfang_ : anfang_ + ATMEN_JE_PUNKTE * 25]
        bloecke.append(np.array([(p.a, p.r, p.q) for p in stueck], dtype=float).reshape(-1, 3))
        uhren.atmen()
    feld = np.concatenate(bloecke) if bloecke else np.zeros((0, 3))
    # Fährt die Bahn quer versetzt (Plan indexiert), steht die Querachse in jedem Satz.
    mit_quer = bool(np.any(np.abs(feld[:, 2]) > GLEICH))
    l_, u_, v_ = (np.asarray(e, dtype=float) for e in (l_, u_, v_))
    spitzen = (
        l_[None, :] * feld[:, 0:1] + u_[None, :] * feld[:, 1:2] + v_[None, :] * feld[:, 2:3]
    ).tolist()

    def lage(k):
        spitze = spitzen[k]
        werte = {"XYZ"[i]: spitze[i] for i in genutzt}
        if mit_quer:
            werte.update({"XYZ"[i]: spitze[i] for i in quer})
        werte[buchstabe] = -drehsinn * bahn.punkte[k].phi
        return werte

    ergebnis = [
        Path.Command(
            f"(4-Achs rundum: {buchstabe} dreht das Teil, Radius in "
            f"{''.join('XYZ'[i] for i in radial_achsen)}, Vorschub G93)"
        )
    ]
    if not bahn.punkte:
        return ergebnis
    start = bahn.punkte[0]
    spitze = l_ * start.a + u_ * start.r
    ergebnis.append(Path.Command("G0", {"XYZ"[i]: float(spitze[i]) for i in radial_achsen}))
    anfang = lage(0)
    if quer_auf_null:
        anfang.update({"XYZ"[i]: 0.0 for i in quer})
    ergebnis.append(Path.Command("G0", anfang))
    ergebnis.append(Path.Command("G93"))
    vorher, cs_vorher = start, _cos_sin(start.phi)
    f_vorher = None
    for k in range(1, len(bahn.punkte)):
        if not k % ATMEN_JE_PUNKTE:
            # Beim Anlegen im Assistenten zeichnet das Fenster dazwischen neu (uhren.atmen, ohne
            # Klicks): am Geist (STL) stand es sonst je Operation über 1 s am Stück.
            uhren.atmen()
        punkt = bahn.punkte[k]
        cs = _cos_sin(punkt.phi)
        if punkt.eilgang:
            if (
                abs(punkt.a - vorher.a) <= GLEICH
                and abs(punkt.r - vorher.r) <= GLEICH
                and abs(punkt.q - vorher.q) <= GLEICH
                and abs(punkt.phi - vorher.phi) <= GLEICH
            ):
                continue  # ohne Bewegung (an der Stirnseite der Nase nach jeder Zeile, 52-mal)
            ergebnis.append(Path.Command("G0", lage(k)))
        else:
            # Wie _weg_im_vorschub, mit (cos, sin) je Punkt einmal gerechnet.
            weg = _weg_mit(vorher, punkt, cs_vorher, cs)
            if fraeser_radius > 0.0:
                weg = max(weg, fraeser_radius * abs(math.radians(punkt.phi - vorher.phi)))
            if weg < 1e-6:
                continue
            werte = lage(k)
            f = _vorschub_zu(punkt, vorschub, eintauchen, freivorschub) / weg
            if punkt.frei:
                f = min(f, _turns_allowed(vorher, punkt, turning_speed))
            werte["F"] = f_vorher = _anderes_f(f / 60.0, f_vorher)
            ergebnis.append(Path.Command("G1", werte))
        vorher, cs_vorher = punkt, cs
    ergebnis.append(Path.Command("G94"))
    return ergebnis


def _anderes_f(f, vorher):
    """F für G93 auf F_STELLEN Stellen – gleicht es dem F davor, eine Einheit der letzten
    Stelle mehr. In G93 muss F in jedem Satz stehen, doch manche Postprozessoren (Fanuc,
    UCCNC) lassen ein F weg, das dem vorigen gleicht (P-2026-09-30-39, Manuel: „Es muss ja für
    alle funktionieren“). So bleibt es verschieden, auch nach Speichern und Laden; im Programm
    (F × 60 auf 3 Stellen) sieht man den Unterschied nicht."""
    f = round(f, F_STELLEN)
    if vorher is not None and f == vorher:
        f = round(f + 10.0**-F_STELLEN, F_STELLEN)
    return f


def _weg(von, nach):
    """Der Weg der Spitze am Werkstück von einem Punkt zum nächsten (mm): die Sehne im Rahmen
    des Teils (die Spitze unter dem Winkel φ, quer um q versetzt), gestreckt zum Bogen, so weit
    die Rundachse dreht – dreht nur sie, ist es genau der Bogen; fährt nur die Querachse (ψ
    hält, V5e), genau die Gerade."""
    return _weg_mit(von, nach, _cos_sin(von.phi), _cos_sin(nach.phi))


def _cos_sin(phi):
    """(cos, sin) des Winkels `phi` in Grad – wie _weg sie je Punkt braucht."""
    return math.cos(math.radians(phi)), math.sin(math.radians(phi))


def _weg_mit(von, nach, cs_von, cs_nach):
    """_weg mit (cos, sin) der beiden Winkel schon gerechnet (_cos_sin) – befehle rechnet sie je
    Punkt einmal, nicht für jeden Satz zweimal."""
    winkel = math.radians(nach.phi - von.phi)
    laengs = nach.a - von.a
    if abs(winkel) > math.pi / 2:  # ein weiter Bogen: Sehne und Bogen sagen nichts mehr
        r = math.hypot((von.r + nach.r) / 2, (von.q + nach.q) / 2)
        return math.sqrt(
            laengs * laengs + (nach.r - von.r) ** 2 + (nach.q - von.q) ** 2 + (r * winkel) ** 2
        )
    c0, s0 = cs_von
    c1, s1 = cs_nach
    dx = (nach.r * c1 - nach.q * s1) - (von.r * c0 - von.q * s0)
    dy = (nach.r * s1 + nach.q * c1) - (von.r * s0 + von.q * c0)
    sehne = math.hypot(dx, dy)
    halb = abs(winkel) / 2.0
    if halb > 1e-9:
        sehne *= halb / math.sin(halb)
    return math.hypot(laengs, sehne)


def _weg_im_vorschub(von, nach, fraeser_radius=0.0):
    """Der Weg, den der Vorschub von einem Punkt zum nächsten fährt (mm): der der Spitze
    (_weg) – kippt der Fräser dabei um eine Kante, mindestens der seines Umfangs um sie,
    Radius · Drehwinkel. Sonst rechnete G93 das Kippen fast ohne Zeit, und die Rundachse
    peitschte herum (Manuel, 2026-10-05: „es hackt ziemlich extrem beim Schwenken, vor allem an
    den Kanten“ – in seinem Programm C kurz 75 U/min statt sonst 15). Auf einem Bogen um die
    Achse fährt die Spitze ohnehin weiter."""
    weg = _weg(von, nach)
    if fraeser_radius > 0.0:
        weg = max(weg, fraeser_radius * abs(math.radians(nach.phi - von.phi)))
    return weg


def _vorschub_zu(punkt, vorschub, eintauchen=None, freivorschub=None):
    """Der Vorschub (mm/min) zum Punkt: frei der Freivorschub, eintauchend der Eintauchvorschub,
    sonst der Vorschub – mal Punkt.anteil (nicht im Freien)."""
    if punkt.frei and freivorschub:
        return freivorschub
    return (eintauchen if punkt.eintauchen and eintauchen else vorschub) * punkt.anteil


def _turns_allowed(start, end, turning_speed):
    """How often per minute the rotary axis can make the move at `turning_speed` (rev/min) – the
    highest F with G93; without a speed or without turning: any."""
    degrees = abs(end.phi - start.phi)
    return 360.0 * turning_speed / degrees if turning_speed > 0 and degrees > 0 else math.inf


def dauer(
    bahn, vorschub, eintauchen=None, freivorschub=None, fraeser_radius=0.0, turning_speed=0.0
):
    """So lange fährt die Bahn im Vorschub (Minuten) – ohne Eilgänge; `eintauchen`,
    `freivorschub`, `fraeser_radius` und `turning_speed` wie bei befehle()."""
    zeit = 0.0
    for von, nach in zip(bahn.punkte, bahn.punkte[1:], strict=False):
        if not nach.eilgang:
            weg = _weg_im_vorschub(von, nach, fraeser_radius)
            minutes = weg / _vorschub_zu(nach, vorschub, eintauchen, freivorschub)
            if nach.frei:
                minutes = max(minutes, 1.0 / _turns_allowed(von, nach, turning_speed))
            zeit += minutes
    return zeit
