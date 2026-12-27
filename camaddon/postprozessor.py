# SPDX-License-Identifier: LGPL-2.1-or-later
"""Der Postprozessor des Addons (W-005; Spezifikation Steuerung, Stufen S1–S3).

Manuel (2026-10-03): „ich möchte nicht den Postprozessor-Generator von FreeCAD nutzen … ich
hätte gern einen guten Postprozessor-Manager … außerdem funktioniert der mit 4 Achs nicht und
für 5 Achs wird's auch nix – darum sollten wir vll unsere eigenen bauen?“ – und zu den
Entscheidungen E1–E7: „ja, die Spezifikationen nehmen“ (je die Empfehlung (a)).

Er schreibt alle aktiven Operationen eines Jobs – auch FreeCADs eigene – mit den Befehlen der
gewählten Steuerung (STEUERUNGEN: LinuxCNC, Siemens 840D, Fanuc, Haas, Mach3/Mach4; E1):

- Kopf und Ende je Steuerung, Kommentare in ihrer Form („(…)“ bzw. „; …“).
- Werkzeugwechsel an der Fräse „T1 M6“, an der Drehmaschine je Steuerung („T1 D1“, „T0101“,
  „T101“); die Spindel „M3 S…“ – ein angetriebenes Werkzeug mit dem Befehl der Steuerung und
  der Nummer seines Antriebs (S3 → 3: Siemens „M3=3 S3=…“, Haas „M133 P…“).
- An der Drehmaschine vor der ersten Bahn mit der Rundachse „C-Achse ein“, danach „aus“ – mit
  der Nummer der Hauptspindel (Siemens „SPOS[4]=0“); X im Durchmesser, wenn die Maschine X so
  zählt (E4: wie die Steuerung von Haus aus zählt); die Rundachse mit dem NC-Namen der C-Achse
  der Hauptspindel (Siemens mit „=“ bei einer Nummer: „C4=90.000“). Welche Spindel was tut,
  sagt maschine.spindeln() (Manuel, 2026-10-03: „in meinem Beispiel: C4 muss sich
  positionieren, das ist die Hauptspindel, und S1 muss die Drehzahl anmachen“): Die C-Achse
  eines Werkzeugantriebs richtet nur das Werkzeug aus und ist nie die Rundachse der Bahn.
- Vorschub: G93 (1 ÷ Zeit) und zurück auf Vorschub je Minute mit dem Befehl der Steuerung –
  bei Fanuc und Haas an der Drehmaschine G98 (G94 ist dort ein Plandrehzyklus).
- F wie FreeCAD es speichert (mm/s bzw. 1 ÷ s) mal 60; in G93 mit mehr Stellen.
- Vor jedem Werkzeugwechsel und am Ende zum Wechselpunkt der Maschine (Manuel, 2026-10-03:
  „was wir hier aber noch benötigen: einen Werkzeugwechselpunkt … MKS, nicht WKS … oder
  wechselbar“): zuerst die Achse, die das Werkzeug wegzieht (an der Drehmaschine X, sonst Z),
  dann die anderen – in MKS mit dem Befehl der Steuerung („G53 G0“, Siemens „G0 SUPA D0“), in
  WKS als „G0“ im Programm.

Ohne Maschine schreibt er für eine Fräse – nichts schlechter als FreeCADs Postprozessoren.
Die Befehle jeder Steuerung lassen sich ändern (Steuerung ist ein dataclass, ersetzt wird mit
dataclasses.replace; gui_programm speichert Änderungen je Steuerung). Was nicht aus einer
Herstelleranleitung nachgeprüft ist (Fanuc: angetriebenes Werkzeug und C-Achse legt der
Maschinenhersteller fest), steht als Kommentar im Programm und gelb im Fenster.

Der Kern rechnet nur mit Daten (Abschnitt, Maschineninfo) – programm(); abschnitte() und
maschineninfo() holen sie aus FreeCAD. Läuft ohne Oberfläche.
"""

import dataclasses
import math
import re
from dataclasses import dataclass, field

from . import bahn as bn
from . import bogenfit as bf
from . import job_zero
from . import messstopp as ms
from . import schwenken as sw
from . import simultan as si
from . import simultan_operation as so
from . import uebergang as ug
from .job_operationen import operationen_von
from .sprache import tr

STELLEN = 3  # Nachkommastellen der Koordinaten und des Vorschubs je Minute
STELLEN_G93 = 5  # in G93 ist F 1 ÷ Zeit – oft kleiner als 1
SATZNUMMER_SCHRITT = 10  # N10, N20 …
MARKE_LAENGE = 32  # Zeichen einer Sprungmarke höchstens (Siemens)
TOLERANZ_BEREICH = (0.001, 1.0)  # mm – die Toleranz fürs Glätten
BEWEGUNG = ("G0", "G00", "G1", "G01", "G2", "G02", "G3", "G03")
BOGEN = ("G2", "G02", "G3", "G03")
# Die Achse quer zur Ebene des Bogens: ihr Mittelpunktsmaß (FreeCAD schreibt „K0“ in G17) lehnen
# Mach3 und LinuxCNC ab („K word given for arc in XY plane“) – bei 0 entfällt es.
QUER_ZUR_EBENE = {"G17": "K", "G18": "J", "G19": "I"}
_EBENE = re.compile(r"\bG1([789])\b")
WEG_ADRESSEN = ("X", "Y", "Z", "A", "B", "C")  # zählen beim Vorschub ohne G93
# Die Reihenfolge der Adressen in einem Satz.
ADRESSEN = ("X", "Y", "Z", "A", "B", "C", "U", "V", "W", "I", "J", "K", "R", "P", "Q", "L", "F")
ROTATION = ("A", "B", "C")


@dataclass(frozen=True)
class Glaetten:
    """Ein Befehl für Vorausschau und Glätten (Spezifikation Steuerung, Abschnitt 7): die
    Zeilen im Programmkopf ({toleranz}: die Toleranz in mm), ob er vorbelegt an ist und ob er
    eine Option der Steuerung sein kann – ohne sie bleibt die Steuerung mit Alarm stehen."""

    kennung: str
    befehl: str
    an: bool
    option: bool = False


@dataclass(frozen=True)
class Steuerung:
    """Die Befehle einer Steuerung. Platzhalter: {t} Werkzeugnummer, {s} Drehzahl, {m} 3 oder 4
    (Drehrichtung), {n} Nummer des Antriebs, {h} Nummer der Hauptspindel, {name} Programmname,
    {werkzeug} der Name des Werkzeugs (im Wechsel – Siemens mit Werkzeugverwaltung: T="{werkzeug}").
    Leer: der Befehl entfällt."""

    kennung: str
    name: str
    endung: str  # Dateiendung des Programms
    kommentar: str  # „(“ … „)“ oder „; “
    kopf: str  # Zeilen am Anfang (mit \n getrennt)
    ende: str  # Zeilen am Ende
    kopf_drehen: str  # Zusatz im Kopf an der Drehmaschine (Ebene)
    wechsel_fraesen: str
    wechsel_drehen: str
    spindel_ein: str
    spindel_aus: str
    angetrieben_ein: str
    angetrieben_aus: str
    c_ein: str  # Drehmaschine: Hauptspindel als Rundachse
    c_aus: str
    vorschub_zeit: str  # G93
    vorschub_minute: str  # G94 an der Fräse
    vorschub_minute_drehen: str  # an der Drehmaschine
    # Der Programmanfang an der Drehmaschine statt `kopf` – leer: `kopf` auch dort. An Fanuc
    # (G-Code-System A) und Haas ist G90 an der Drehmaschine kein „absolut“, sondern der
    # Längsdrehzyklus (absolut/inkremental sagen X/U und Z/W), G49 gibt es dort nicht.
    kopf_drehmaschine: str = ""
    # Kennt die Steuerung an der Drehmaschine G90/G91 als absolut/inkrementell? Nein an Fanuc
    # und Haas: G90 aus einer Bahn (FreeCADs Bohren) entfällt dort, G91 bleibt mit Hinweis
    # (die Steuerung hält mit Alarm an, statt inkrementell falsch zu fahren).
    g90_drehen: bool = True
    # Wie X an der Drehmaschine zu lesen ist – passend zu „X im Durchmesser“ der Maschine in den
    # Kopf geschrieben, damit die Steuerung es so liest, wie das Programm es schreibt (LinuxCNC
    # G7/G8, Siemens DIAMON/DIAMOF). Leer: ein Parameter der Maschine (Fanuc, Haas).
    durchmesser_ein: str = ""
    radius_ein: str = ""
    kuehlung_flut: str = "M8"
    kuehlung_nebel: str = "M7"
    kuehlung_aus: str = "M9"
    # Kühlung innen (durch Spindel und Werkzeug) und Luft, wie das Werkzeug im Magazin beladen ist
    # (Spezifikation Werkzeugverwaltung H5; Manuel, 2026-12-09: „im Postprozessor muss dann für
    # die jeweilige Kühlart ein M-Befehl einstellbar sein und die Standard-M-Befehle vorbelegt“).
    # Einen allgemeinen Befehl gibt es dafür nicht – leer, wo ihn der Hersteller festlegt (das
    # Programm sagt es dann); aus leer: kuehlung_aus.
    kuehlung_innen: str = ""
    kuehlung_innen_aus: str = ""
    kuehlung_luft: str = ""
    kuehlung_luft_aus: str = ""
    # Beim Messstopp (W-010, W-023): die Tür auf vor dem Halt (M0) und zu nach dem Start – je
    # Steuerung und Maschine ihre eigenen Befehle (Manuel, 2026-10-17: „es geht um alle maschinen,
    # es muss variabel bleiben“); leer: nichts, der Bediener öffnet von Hand.
    tuer_auf: str = ""
    tuer_zu: str = ""
    # … und eine Meldung für den Bediener vor dem Halt ({text}: „Messstopp: messen, dann
    # NC-Start“), nach dem Start wieder weg – Siemens MSG, LinuxCNC „(MSG, …)“; leer: keine.
    meldung: str = ""
    meldung_aus: str = ""
    # Messen statt Halt (Plan C3b; Manuel, 2026-10-31: „willst du auch messprogramme einbauen ..
    # wär natürlich cool“): Trägt der Messstopp ein Messmerkmal (messstopp.merkmal_zeile) und ist
    # hier ein Taster eingetragen (`taster`: seine Werkzeugnummer), misst der Zyklus der Art statt
    # zu halten – ein Maß außerhalb der Toleranz hält dann die Steuerung an. Danach wechselt die
    # nächste Bearbeitung ihr Werkzeug neu ein. {t} der Taster, {x} {y} die Mitte, {z} die
    # Messhöhe, {lx} {ly} die Seitenlängen, {d} der Ø, {tol} ± die Toleranz, {oben} die Oberkante,
    # {sicher} die sichere Höhe (mm, drei Stellen). Leer: Halt wie bisher.
    # Radiuskorrektur der Steuerung (Plan C3b Stufe 2; Manuel, 2026-10-31: „1.b“): Trägt eine
    # Kontur ihren Schlichtkreis als Kontur des Teils (kontur_bahn._korrektur), schreibt das
    # Programm ihn mit diesen Befehlen – G41 (Werkzeug links), G42 (rechts), G40 (aus); {t} die
    # Werkzeugnummer (Fanuc/Haas D{t}). Leer: der Kreis bleibt die Mittelpunktbahn.
    korrektur_links: str = ""
    korrektur_rechts: str = ""
    korrektur_aus: str = ""
    # Ein stehendes Werkzeug (Dichtnut hobeln, hobeln_bahn): je Satz der Winkel der Spindel –
    # `spindel_winkel_vor` sind Zeilen vor dem Satz, `spindel_winkel_satz` hängt am Satz; {w} der
    # Winkel 0 … 360 (Grad, drei Stellen). Leer beides: die Steuerung kann es nicht (Hinweis).
    spindel_winkel_vor: str = ""
    spindel_winkel_satz: str = ""
    # Heidenhain: Ob M19 oder M20 den Winkel aus Zyklus 13 anfährt, legt der Maschinenhersteller
    # fest (Manuel, 2026-12-04, Kao Ming mit iTNC 530: mit M19 „zuckt“ die Spindel nur auf 0°).
    # Haken an: „M20“ statt „M19“ in `spindel_winkel_vor`.
    spindel_m20: bool = False
    # … oder ohne Halt je Satz (Manuel, 2026-11-14: „die vorschläge … mit den funktionen … als
    # option beim generieren des programs“): die Spindel als Rundachse im Bewegungssatz – mit dem
    # Haken `spindel_achse` (vorbelegt aus) `spindel_achse_ein` vor dem ersten Satz mit Winkel,
    # `spindel_achse_satz` am Satz statt des Grundwegs, `spindel_achse_aus` nach der Bearbeitung.
    # {w} der Winkel 0 … 360, {wf} fortlaufend (ohne Sprung um 360°, mehr als eine Umdrehung),
    # {w0} ganze Grad. Gilt nur, wenn Ein und Satz eingetragen sind – sonst Grundweg mit Hinweis.
    spindel_achse: bool = False
    spindel_achse_ein: str = ""
    spindel_achse_satz: str = ""
    spindel_achse_aus: str = ""
    # Zählt F die Rundachse im Weg des Satzes mit (Fanuc: Grad wie mm, Bedienhandbuch 16i/18i-MB
    # B-63534EN/02, 4.4 S. 46)? Dann bekommt jeder Satz mit Winkel ein F, mit dem X, Y, Z im
    # Vorschub des Jobs fahren. Siemens nein: F gilt den Geometrieachsen (FGROUP-Grundstellung).
    spindel_achse_f_mit: bool = False
    # Dasselbe an der Drehmaschine (hobeln_drehmaschine; Manuel, 2026-11-15: „die c4 (hauptspindel)
    # und die C1 (werkzeug spindel) berechnen“): Die Klinge sitzt im angetriebenen Werkzeug, die
    # Hauptspindel dreht das Teil – orientiert wird der Werkzeugantrieb, nicht die Spindel, die
    # „SPOS“ ohne Nummer meint (an der Drehmaschine die Hauptspindel). {n} die Nummer des Antriebs
    # (S1 → 1), {achse} der Name seiner C-Achse aus den Maschinendaten („C1“), {w} {wf} {w0} wie
    # oben.
    # Leer: die Steuerung kann es nicht oder der Befehl ist einzutragen (Hinweis).
    werkzeug_winkel_vor: str = ""
    werkzeug_winkel_satz: str = ""
    werkzeug_achse_ein: str = ""
    werkzeug_achse_satz: str = ""
    werkzeug_achse_aus: str = ""
    taster: str = ""
    taster_ein: str = ""
    taster_aus: str = ""
    messen_tasche: str = ""
    messen_zapfen: str = ""
    messen_bohrung: str = ""
    messen_welle: str = ""
    # Die Nut (messen.NUT): Breite quer zur Nut – {b} die Breite, {achse} „X“ oder „Y“, {achse_nr}
    # 1 oder 2 (die Messachse der Ebene). Eine schräge Nut misst kein Zyklus: Halt von Hand.
    messen_nut: str = ""
    # … mit Korrektur des Schlichtwerkzeugs danach ({t_korr} seine Nummer, {name_korr} sein Name
    # an der Steuerung): nur, wenn der Messstopp sie verlangt (Zeile „KORR…“); leer: nur messen.
    korrigieren_tasche: str = ""
    korrigieren_zapfen: str = ""
    korrigieren_bohrung: str = ""
    korrigieren_welle: str = ""
    korrigieren_nut: str = ""
    # Zum Wechselpunkt der Maschine – {achsen}: „X200.000 Z300.000“; in MKS bzw. WKS.
    wechselpunkt_mks: str = "G53 G0 {achsen}"
    wechselpunkt_wks: str = "G0 {achsen}"
    # Die Werkzeuglänge nach dem Wechsel an der Fräse ({t}: Werkzeugnummer) – im ersten Satz
    # danach, der Z fährt („G0 G43 H1 Z15.000“): Allein stünde sie am Wechselpunkt oben, und
    # manche Steuerung führe dort um die Länge hinauf. Leer: die Steuerung nimmt sie mit dem
    # Wechsel (Siemens: D1). Ohne sie stünde die Spitze um die ganze Werkzeuglänge tiefer als
    # programmiert (bis P-2026-10-04-51 fehlte sie – der Kopf hebt sie mit G49 sogar auf).
    laenge_ein: str = ""
    # … an der Drehmaschine, im ersten Fahrsatz nach dem Wechsel: LinuxCNC nimmt die Korrektur
    # (X und Z) auch dort erst mit G43; Fanuc, Haas und Mach mit T0101, Siemens mit T1 D1.
    laenge_ein_drehen: str = ""
    # … und wieder nach dem Wechselpunkt, wenn kein Wechsel folgt (Messstopp, eine andere Ebene
    # ohne Zyklus): Siemens fährt ihn mit „SUPA D0“ – D0 schaltet die Korrektur ab, danach
    # fräste das Programm ohne Länge weiter. Leer: der Weg dorthin lässt sie stehen (G53).
    laenge_wieder: str = ""
    # Die Sprungmarke vor jeder Bearbeitung (D-4) – {marke}: ihr Name („RAEUMEN_T1“), {n}: ihre
    # Nummer (1, 2 …). Leer: nur der Kommentar (die Steuerung kennt keine Marken).
    marke: str = ""
    gleich_bei_nummer: bool = False  # Siemens: Adresse mit Nummer schreibt „C4=…“
    nur_buchstabe: bool = True  # die Rundachse nur mit ihrem Buchstaben (C statt C4)
    # Befehle, die ein Maschinenhersteller festlegt – im Fenster gelb, im Programm ein Hinweis.
    vom_hersteller: tuple = ()
    glaetten_angebot: tuple = ()  # [Glaetten] – was die Steuerung dafür hat
    wechselpunkt_vorschlaege: tuple = ()  # Befehle zur Wahl für „Zum Wechselpunkt (MKS)“
    # Die Haken (Manuel, 2026-10-03: „die Optionen im Postprozessor besser beschreiben,
    # darstellen, mit Haken machen“; Spezifikation Steuerung, Abschnitte 7 und 8).
    kommentare: bool = True  # Operation und Werkzeug als Kommentar
    # Kommentare nur in ASCII (ä → ae, Ø → D, – → -): Fanuc, Haas und Mach lesen Programme im
    # ASCII-Zeichensatz und brechen bei anderen Zeichen mit „Illegal character“ ab.
    nur_ascii: bool = True
    # Kommentare in Großbuchstaben: ältere Fanuc-Steuerungen nehmen in Kommentaren keine kleinen
    # (Fanuc, Mazak vorbelegt an).
    grossbuchstaben: bool = False
    satznummern: bool = False  # N10, N20 … vor jedem Satz
    # Die Wörter mit Leerzeichen trennen („G1 X10.000“); aus: „G1X10.000“ – die Datei rund 10 %
    # kleiner (kleiner Programmspeicher, DNC). Nur, wo jedes Wort ein Buchstabe mit Zahl ist
    # (`ohne_leerzeichen_moeglich`) – an der Siemens hieße „SUPA D0“ sonst „SUPAD0“.
    leerzeichen: bool = True
    ohne_leerzeichen_moeglich: bool = False
    # Ketten kurzer Geraden zu Bögen (G2/G3) und längeren Geraden fassen, höchstens
    # bogenfit.TOLERANZ neben der Bahn (bogenfit): Runde Bahnen kommen aus den Rastern und aus
    # FreeCADs Adaptiv-Kern als Geraden von 0,5 mm – am Testteil das Räumen 19 623 Sätze, gefasst
    # 4 616 (gemessen 2026-11-12). Aus: die Bahn Satz für Satz, wie sie im Job steht.
    boegen: bool = True
    # Die höchste Satznummer – Fanuc, Haas, Mazak: fünf Stellen (eine sechste ist ein Alarm);
    # darüber geht es wieder bei N10 los (Satznummern dürfen sich wiederholen, Marken nicht).
    satznummer_max: int = 99999
    # Die Programmnummer im Kopf ({nummer}, je Job im Fenster): Fanuc „O1234“ – bis zu dieser
    # Nummer; 0: die Steuerung hat keine (der Name steht in der Datei).
    programmnummer_max: int = 0
    # Die größte Zahl, die die Steuerung liest – Fanuc und Mazak: acht Ziffern (±99999.999, sonst
    # Alarm „zu viele Ziffern“). Eine Rundachse, die fortlaufend zählt, kommt im langen Rundum-
    # Schlichten darüber; 0: ohne Grenze.
    zahl_max: float = 0.0
    # Most digits of an F word – Fanuc and Mazak read eight, counted with those after the point:
    # under G93 F = 1 ÷ time was written with five decimals, from F1000 on nine digits and more
    # (alarm 003 “too many digits”). It then gets fewer decimals and stops at 99999.999; for Haas
    # the same rule, a limit of its own is not confirmed. 0: as long as it comes.
    f_ziffern: int = 0
    kuehlung: bool = True  # M8/M7 und M9 wie an der Operation
    wechselpunkt: bool = True  # vor jedem Werkzeugwechsel und am Ende zum Wechselpunkt
    # Je Bearbeitung eine Sprungmarke und danach ein vollständiger Einstieg – Wechselpunkt,
    # Werkzeug, Spindel, Kühlung, Ebene –, so dass man sie direkt anspringen kann (D-4, Manuel
    # 2026-10-04: „Ja, jede Marke vollständig“); im Kopf die Marken und die Werkzeuge.
    marken: bool = True
    # Nach dem Einschalten der Spindel warten, bis sie ihre Drehzahl hat – die Hochlaufzeit der
    # Spindel an der Maschine ({sek}: Sekunden, immer mit Dezimalpunkt; Fanuc und Mazak zählen X
    # ohne Punkt in Tausendstel). An bei Steuerungen, die selbst nicht warten (GRBL, LinuxCNC,
    # Mach); Siemens, Fanuc, Haas, Heidenhain, Mazak warten meist von sich aus.
    verweilen: str = "G4 P{sek}"
    hochlauf_warten: bool = False
    # Das nächste Werkzeug gleich nach dem Wechsel vorwählen ({t}, {werkzeug}): Das Magazin holt es
    # heran, während das jetzige fräst – „T2“ nach „T1 M6“, Heidenhain „TOOL DEF 2“. Leer oder
    # Haken aus: keine Vorwahl; an der Drehmaschine nie (T dreht dort den Revolver).
    vorwahl: str = ""
    werkzeug_vorwahl: bool = True
    # Eigene Befehle vor und nach dem Werkzeugwechsel ({t}, {werkzeug}) – etwa ein wahlweiser Halt
    # (M1) davor, an GRBL das Antasten mit der Tastplatte danach (G38.2 …, G10 L20 …). Leer: nichts.
    vor_wechsel: str = ""
    nach_wechsel: str = ""
    # Der Nullpunkt, den der Job nennt (CAM: Fixtures, „G54“) – am Anfang und hinter jeder Marke,
    # vor dem Wechselpunkt und dem Schwenken. Die ersten `nullpunkt_grund` mit `nullpunkt`, die
    # übrigen mit `nullpunkt_weitere`: {g} G54 … G59, {nr} die Nummer (G54 = 1, G59.1 und
    # G54.1 P1 = 7), {e} die Nummer nach G59 (G59.1 = 1), {nn} zweistellig (Siemens G505).
    # Vorbelegt an (Manuel, 2026-10-26, Frage 3: „ja“); aus: der Nullpunkt, der an der Maschine
    # aktiv ist. Heidenhain vorbelegt aus – welche Zeile der Preset-Tabelle G54 heißt, legt jede
    # Werkstatt selbst fest.
    nullpunkt: str = "{g}"
    nullpunkt_weitere: str = ""
    nullpunkt_grund: int = 6
    nullpunkt_setzen: bool = True
    # Hinter jeder Marke ein vollständiger Einstieg (Werkzeug neu) – nein bei GRBL: Dort ist der
    # Wechsel ein Halt (M0); die Marken stehen als Namen im Kommentar zum Suchen.
    einstieg_je_marke: bool = True
    # Im Kopf die Werkzeugliste: je Werkzeug Name, Ø, Auskragung, Länge ab Spindelnase, Halter und
    # seine Bearbeitungen (Manuel, 2026-10-25) – mit `kommentare`.
    werkzeugliste: bool = True
    c_achse: bool = True  # Drehmaschine: C-Achse ein und aus
    # An der Stirnseite der Drehmaschine mit der Transformation der Steuerung (Siemens TRANSMIT;
    # Manuel, 2026-10-26: die CLX550 hat sie): Die Bahn bleibt in X und Y (X im Radius), die
    # Steuerung rechnet C – statt Punkt für Punkt X, Y und C (stirnseite.befehle). Eine Option der
    # Maschine: vorbelegt aus.
    transmit: bool = False
    transmit_ein: str = ""
    transmit_aus: str = ""
    g93: bool = True  # Bahnen mit Rundachse in G93; aus: F in mm/min, Zeit wie G93 (S5)
    glaetten: tuple = None  # Kennungen der eingeschalteten Glaetten; None: die vorbelegten
    toleranz: float = 0.01  # mm – fürs Glätten (G642/CTOL, G64 P)
    # 3+2 (W-014, Spezifikation Strategien 15): die Ebene mit dem Schwenkzyklus der Steuerung
    # schwenken – {x0} {y0} {z0}: der Ursprung der Ebene im Grundjob, {a} {b} {c}: ihre Winkel
    # achsweise um Z, Y, X. Leer oder Haken aus: ohne Zyklus, die Rundachsen und X, Y, Z im
    # Programm gerechnet (schwenken.befehle_ohne_zyklus).
    schwenken: str = ""
    schwenken_aus: str = ""
    schwenkzyklus: bool = True
    # Fanuc G68.2: vor dem Wechselpunkt (G53), dem Nullpunkt und einer neuen Ebene erst zurück
    # (G69) – und G53.1 fährt nicht frei, G69 die Rundachsen nicht zurück: dazwischen hoch und die
    # Rundachsen auf 0.
    schwenken_aus_zuerst: bool = False
    # Dreht `schwenken_aus` die Rundachsen selbst zurück (Heidenhain PLANE RESET TURN)? Nein bei
    # Siemens: CYCLE800() löscht nur die Schwenkframes – geht es ohne Ebene weiter, fährt das
    # Programm erst zum Wechselpunkt, dann die Rundachsen auf 0.
    schwenken_aus_dreht: bool = False
    # Das Rohr im Futter auf dem Rundtisch („C, A −90°“) unter der 5-Achs-Transformation
    # (`tcpm_ein`, Siemens TRAORI, Heidenhain M128 / FUNCTION TCPM): ungeschwenkt eingerichtet, wie
    # Manuel einrichtet (2026-11-21: „wir stellen das rohr senkrecht … in ein drei backen futter das
    # auch nicht perfekt ausgerichtet ist .. dann tasten wir es an … dann lassen wir … um 90 grad
    # schwenken“) – Schwenken und Drehen rechnet die Steuerung aus ihrer Kinematik mit, das Rohr
    # muss nicht genau auf C sitzen (schwenken.lage_unter_transformation). Das kann die Steuerung
    # (Siemens, Heidenhain); Fanuc, Haas: noch nicht gebaut – dort der Nullpunkt nach dem Schwenken.
    rohr_transformation: bool = False
    # Der Haken dazu, vorbelegt an (Manuels Einrichten ist der Standard); aus: Nullpunkt nach dem
    # Schwenken einrichten (wie 0.376.0). Der Weg mit CYCLE800 / PLANE SPATIAL und C als Achse im
    # geschwenkten Rahmen (0.388.0) entfällt: Er hing daran, dass die Steuerung den Rahmen beim
    # Drehen von C fest lässt, und dass das Rohr genau auf C sitzt (Zweifler 2026-11-21).
    rohr_ungeschwenkt: bool = True
    # 5 Achsen simultan mit TCPM (Manuel, 2026-10-03: „TCPM bleibt aus … später als Haken“): die
    # Steuerung führt die Spitze – im Programm die Spitze im Werkstück und die Rundachsen je
    # Punkt, F in mm/min statt G93 ({t}: Werkzeugnummer). Aus oder leer: ohne TCPM, die
    # Rundachsen und X, Y, Z der Maschine gerechnet, in G93 (simultan.befehle_auf_maschine).
    tcpm: bool = False
    tcpm_ein: str = ""
    tcpm_aus: str = ""
    # TCPM bei Rundachsen auf 0 einschalten und erst danach auf die Stellung drehen (Haas G234:
    # „The rotary axes must be at 0 before commanding G234“).
    tcpm_bei_null: bool = False
    # Bohrzyklen (Spezifikation Steuerung, E8): FreeCADs G81, G82, G83, G73 und G85 als Befehl
    # der Steuerung – je Bohrung über dem Loch („G0 X… Y…“), dann der Befehl mit {rtp}
    # Rückzugsebene (G98: die Höhe davor, G99: R), {rfp} Bezugsebene (R), {dp} Tiefe (Z),
    # {fdep} erste Tiefe (R − Q), {q} Zustellung, {dtb} Verweilen (P, s), {f} Vorschub (mm/min).
    # Leer: der Zyklus bleibt als G-Code. Ist einer gesetzt, entfallen G80, G98 und G99.
    bohren: str = ""
    bohren_verweilen: str = ""
    tiefbohren: str = ""
    spaenebrechen: str = ""
    reiben: str = ""
    # Gewindebohren (G84 rechts, G74 links; FreeCADs Gewinde schreibt in F die Steigung, in S die
    # Drehzahl): {pit} die Steigung mit Vorzeichen (+ rechts, − links), {s} die Drehzahl, {sdac}
    # die Drehrichtung danach (3 rechts, 4 links – die Spindel läuft weiter wie vorher), dazu
    # die Platzhalter der Bohrzyklen. Leer: G84/G74 bleiben, F ist dann Steigung · Drehzahl.
    gewinde: str = ""
    # Vor dem ersten G84/G74 einer Folge ({s}: die Drehzahl) – Fanuc „M29 S…“: Gewindebohren ohne
    # Ausgleichsfutter. Leer: nichts.
    gewinde_vorher: str = ""
    # Ohne `gewinde`: so heißen Gewindebohren rechts und links im Programm (Mazak G84.2/G84.3:
    # synchron), und ob F dort die Steigung ist (Mazak: „Feed rate (in pitch)“) statt des
    # Vorschubs Steigung · Drehzahl.
    gewinde_g: tuple = ("G84", "G74")
    gewinde_f_steigung: bool = False
    # Gewindebohren synchron – ohne Ausgleichsfutter (die Spindel führt Z; `gewinde`,
    # `gewinde_vorher`, `gewinde_g`, `gewinde_f_steigung`) – oder mit Ausgleichsfutter: dann
    # `gewinde_ausgleich` (leer: G84/G74 mit F = Steigung · Drehzahl), ohne `gewinde_vorher`.
    gewinde_synchron: bool = True
    gewinde_ausgleich: str = ""
    # Gilt `gewinde` auch an der Drehmaschine (längs Z, unabhängig von der Ebene)? Ja bei LinuxCNC
    # G33.1; sonst steht dort ein Hinweis (Siemens CYCLE84 und Fanuc G84 bohren in G18 nicht
    # längs Z).
    gewinde_drehen: bool = False
    # Eine endlos drehende Rundachse als Moduloachse (0 … unter 360°; Manuel, 2026-10-05, Siemens:
    # „Fehler 16830 … falsche Position bei Achse/Spindel C4 programmiert“): {wert} die Position
    # im Bereich, je nach Drehrichtung der Bahn (Siemens ACP/ACN). Leer: der Winkel fortlaufend,
    # wie ihn die Bahn zählt (−450°, eine Achse ohne Modulo). Nur für Rundachsen, die an der
    # Maschine endlos drehen (Maschineninfo.modulo).
    rundachse_plus: str = ""
    rundachse_minus: str = ""
    # Das Rohteil für die Simulation der Steuerung (Manuel, 2026-10-05: „WORKPIECE muss doch mit
    # rein!“) – aus dem Rohteil des Jobs: {z0} oben bzw. vorn, {z1} unten bzw. hinten, {zb} das
    # Bearbeitungsmaß (hier {z1}), {x0} {y0} {x1} {y1} die Ecken des Quaders, {d} der Ø der
    # Stange. Leer oder Haken aus: keins (Heidenhain schreibt sein BLK FORM selbst).
    rohteil_fraesen: str = ""
    rohteil_drehen: str = ""
    rohteil: bool = True
    # „gcode“ oder „klartext“ (Heidenhain): Klartext schreibt der Postprozessor erst als G-Code und
    # übersetzt ihn am Schluss (klartext.uebersetzen) – ohne G93, Satznummern ab 0 immer.
    dialekt: str = "gcode"
    # Heidenhain: die Bohrzyklen als Zyklen der TNC (200, 201, 203, Gewinde 207) – aus: G81 ff. in
    # L-Sätzen ausgeschrieben, wie bis P-2026-10-25-65 (Gewinde gibt es nur als Zyklus).
    bohrzyklen: bool = True
    # Eine Steuerung ohne Bohrzyklen (GRBL): G81, G82, G83, G73, G85 in G0/G1/G4 ausgeschrieben,
    # G80/G98/G99 entfallen, Gewindebohren geht nicht (Hinweis).
    zyklen_ausschreiben: bool = False
    # Fährt die Steuerung Rundachsen? Nein (GRBL: X, Y, Z): ein Hinweis, wenn eine im Programm steht.
    rundachsen: bool = True

    def ersetzt(self, **werte):
        """Eine Kopie mit geänderten Befehlen."""
        return dataclasses.replace(self, **werte)

    def gewinde_waehlbar(self):
        """Schreibt die Steuerung synchrones Gewindebohren anders als mit Ausgleichsfutter? Sonst
        braucht es den Haken nicht (Haas: G84 ist immer synchron)."""
        return self.dialekt == "klartext" or bool(
            self.gewinde != self.gewinde_ausgleich
            or self.gewinde_vorher
            or tuple(self.gewinde_g) != GEWINDE
            or self.gewinde_f_steigung
        )

    def wirksam(self):
        """Die Befehle, wie sie gelten: ohne „Gewindebohren synchron“ die mit Ausgleichsfutter."""
        if self.gewinde_synchron or self.dialekt == "klartext":
            return self
        return self.ersetzt(
            gewinde=self.gewinde_ausgleich,
            gewinde_vorher="",
            gewinde_g=GEWINDE,
            gewinde_f_steigung=False,
        )

    def glaetten_an(self):
        """Die eingeschalteten Glaetten, in der Reihenfolge des Angebots."""
        an = (
            {g.kennung for g in self.glaetten_angebot if g.an}
            if self.glaetten is None
            else set(self.glaetten)
        )
        return [g for g in self.glaetten_angebot if g.kennung in an]


# Felder, die man im Fenster ändern kann – in dieser Reihenfolge, mit ihrem Text.
BEFEHLSFELDER = (
    "kopf",
    "kopf_drehmaschine",
    "kopf_drehen",
    "rohteil_fraesen",
    "rohteil_drehen",
    "durchmesser_ein",
    "radius_ein",
    "ende",
    "nullpunkt",
    "nullpunkt_weitere",
    "vor_wechsel",
    "wechsel_fraesen",
    "vorwahl",
    "nach_wechsel",
    "laenge_ein",
    "wechsel_drehen",
    "laenge_ein_drehen",
    "wechselpunkt_mks",
    "laenge_wieder",
    "wechselpunkt_wks",
    "marke",
    "spindel_ein",
    "spindel_aus",
    "verweilen",
    "angetrieben_ein",
    "angetrieben_aus",
    "c_ein",
    "c_aus",
    "transmit_ein",
    "transmit_aus",
    "rundachse_plus",
    "rundachse_minus",
    "vorschub_zeit",
    "vorschub_minute",
    "vorschub_minute_drehen",
    "kuehlung_flut",
    "kuehlung_nebel",
    "kuehlung_aus",
    "kuehlung_innen",
    "kuehlung_innen_aus",
    "kuehlung_luft",
    "kuehlung_luft_aus",
    "tuer_auf",
    "tuer_zu",
    "meldung",
    "meldung_aus",
    "korrektur_links",
    "korrektur_rechts",
    "korrektur_aus",
    "spindel_winkel_vor",
    "spindel_winkel_satz",
    "spindel_achse_ein",
    "spindel_achse_satz",
    "spindel_achse_aus",
    "werkzeug_winkel_vor",
    "werkzeug_winkel_satz",
    "werkzeug_achse_ein",
    "werkzeug_achse_satz",
    "werkzeug_achse_aus",
    "taster",
    "taster_ein",
    "taster_aus",
    "messen_tasche",
    "messen_zapfen",
    "messen_bohrung",
    "messen_welle",
    "messen_nut",
    "korrigieren_tasche",
    "korrigieren_zapfen",
    "korrigieren_bohrung",
    "korrigieren_welle",
    "korrigieren_nut",
    "schwenken",
    "schwenken_aus",
    "tcpm_ein",
    "tcpm_aus",
    "bohren",
    "bohren_verweilen",
    "tiefbohren",
    "spaenebrechen",
    "reiben",
    "gewinde",
    "gewinde_vorher",
    "gewinde_ausgleich",
)

# Welcher Befehl der Steuerung für welchen Bohrzyklus steht.
ZYKLUS_FELDER = {
    "G81": "bohren",
    "G82": "bohren_verweilen",
    "G83": "tiefbohren",
    "G73": "spaenebrechen",
    "G85": "reiben",
    "G84": "gewinde",
    "G74": "gewinde",
}
GEWINDE = ("G84", "G74")  # Gewindebohren rechts, links


def kuehlart(wert):
    """Die Kühlart eines Abschnitts – aus einer Kühlart oder FreeCADs CoolantMode; keine sonst
    (kuehlung.aus_wert)."""
    from . import kuehlung as kl

    return kl.aus_wert(wert)


def kuehlbefehle(s, art):
    """(ein, aus) der Steuerung `s` für die Kühlart `art` – ("", "") ohne Kühlung; aus leer:
    kuehlung_aus."""
    ein, aus = {
        "aussen": (s.kuehlung_flut, s.kuehlung_aus),
        "nebel": (s.kuehlung_nebel, s.kuehlung_aus),
        "innen": (s.kuehlung_innen, s.kuehlung_innen_aus),
        "luft": (s.kuehlung_luft, s.kuehlung_luft_aus),
    }.get(kuehlart(art), ("", ""))
    return ein, (aus or s.kuehlung_aus) if ein else ""


# Kühlung an und aus, wie FreeCAD (seit 1.1, Path/Op/Base.py) sie in die Bahn einer Operation mit
# CoolantMode setzt: M8/M7 vor den ersten Vorschub, M9 nach den letzten. Das Programm schaltet die
# Kühlung selbst (nach der Spindel an, am Ende aus, Haken „kuehlung“) und lässt sie dort weg.
KUEHLUNG_IN_DER_BAHN = ("M7", "M07", "M8", "M08", "M9", "M09")
AUSGESCHRIEBEN = ("G81", "G82", "G83", "G73", "G85")  # was zyklen_ausschreiben in G0/G1 schreibt

# Die Haken – (Name, Typ) wie in Steuerung; im Fenster je eine Zeile mit Erklärung.
HAKEN = (
    "kommentare",
    "nur_ascii",
    "grossbuchstaben",
    "satznummern",
    "leerzeichen",
    "boegen",
    "rohteil",
    "kuehlung",
    "wechselpunkt",
    "marken",
    "werkzeugliste",
    "werkzeug_vorwahl",
    "nullpunkt_setzen",
    "hochlauf_warten",
    "c_achse",
    "transmit",
    "g93",
    "schwenkzyklus",
    "rohr_ungeschwenkt",
    "tcpm",
    "bohrzyklen",
    "gewinde_synchron",
    "spindel_achse",
    "spindel_m20",
)

# G94 im Kopf: Stand vom Programm davor G95 (Vorschub je Umdrehung), hieße F187 sonst 187 mm je
# Umdrehung – Fanuc behält den Zustand nach dem Reset.
_KOPF_FRAESEN = "%\n{kommentar_name}\nG17 G21 G40 G49 G80 G90 G94"
_MKS = ("G53 G0 {achsen}",)
_ENDE = "M5\nM9\nM30\n%"

# Messzyklen (Plan C3b) – nur prüfen, nicht korrigieren; Quellen: Siemens Messzyklen
# Programmierhandbuch 06/2019 (A5E44904897A AB, Kap. 4.1.7: CYCLE977 – Hunderter von S_MVAR 0 „nur
# Messen“; die Toleranz wirkt dort nur mit Werkzeugkorrektur, darum die eigene Abfrage über
# _OVR[16]/[17], die Abweichung der Längen bzw. des Ø); Heidenhain TNC 640 Messzyklen 10/2023
# (1303409-13, Kap. 6.5–6.10: 421–424, Q309=1 hält bei Toleranzfehler, Q330=0 korrigiert nichts);
# Renishaw Inspection Plus H-2000-6031/-6222 (G65 P9812/P9814 nur mit H – ohne S und T keine
# Korrektur, außerhalb hält „OUT OF TOL“). Vorgestellt wird über der Mitte, Tasche und Bohrung auf
# Messhöhe, Zapfen und Welle senkt der Zyklus selbst ab. Die Nut (Breite quer, in X oder Y; seit
# 0.381): CYCLE977 S_MVAR 3 mit S_MA, Heidenhain 425 MESSEN BREITE INNEN, Renishaw 9812 mit X oder
# Y; die schräge Nut misst keiner davon (425 und 9812 nur achsparallel; CYCLE977 könnte es über
# S_STA1, an der Maschine ungeprüft) – dort hält die Maschine zum Messen von Hand.
_SIEMENS_PRUEFEN = (
    "IF (ABS(_OVR[16])>{tol}) OR (ABS(_OVR[17])>{tol}) GOTOF MESSEN_AUS{n}\nGOTOF MESSEN_OK{n}\n"
    'MESSEN_AUS{n}:\nMSG("Messen: ausser Toleranz")\nM0\nMSG()\nMESSEN_OK{n}:\nG0 Z{sicher}'
)
_SIEMENS_PRUEFEN_RUND = _SIEMENS_PRUEFEN.replace(" OR (ABS(_OVR[17])>{tol})", "")
# Nach S_STA1: S_ID, S_SZA, S_SZO, S_MA leer, S_NMSP 1, S_TNAME "", S_DLNUM, S_TZL … S_TMV 0, S_K 1,
# S_EVNUM 0, S_MCBIT, _DMODE 1 (G17), _AMODE 0 (Handbuch S. 72f: „0,,,,,1,…“).
_SIEMENS_REST = ',,,,,1,"",,0,0,0,0,0,1,0,,1,0)\n'
MESSEN_SIEMENS = {
    "messen_tasche": "G0 X{x} Y{y}\nG0 Z{sicher}\nG1 Z{z} F1000\n"
    "CYCLE977(5,,,1,,{lx},{ly},2,1,0" + _SIEMENS_REST + _SIEMENS_PRUEFEN,
    "messen_zapfen": "G0 X{x} Y{y}\nG0 Z{ueber}\n"
    "CYCLE977(6,,,1,,{lx},{ly},2,1,0,{absenken}" + _SIEMENS_REST[1:] + _SIEMENS_PRUEFEN,
    "messen_bohrung": "G0 X{x} Y{y}\nG0 Z{sicher}\nG1 Z{z} F1000\n"
    "CYCLE977(1,,,1,{d},,,2,1,0" + _SIEMENS_REST + _SIEMENS_PRUEFEN_RUND,
    "messen_welle": "G0 X{x} Y{y}\nG0 Z{ueber}\n"
    "CYCLE977(2,,,1,{d},,,2,1,0,{absenken}" + _SIEMENS_REST[1:] + _SIEMENS_PRUEFEN_RUND,
    # Die Nut (S_MVAR 3, S_SETV die Breite, S_MA die Messachse 1 = X, 2 = Y; Handbuch Kap. 3.3.9
    # „Kante Abstand – Nut“: der Taster vorher „in der Messachse ungefähr auf der Mitte der Nut und
    # auf Messhöhe“; Tabelle 3-16: _OVR[16] „Differenz Nutbreite“ – wie beim Ø nur [16] prüfen).
    "messen_nut": "G0 X{x} Y{y}\nG0 Z{sicher}\nG1 Z{z} F1000\n"
    "CYCLE977(3,,,1,{b},,,2,1,0,,,,{achse_nr}" + _SIEMENS_REST[4:] + _SIEMENS_PRUEFEN_RUND,
}


# Mit Korrektur (Manuel, 2026-10-31: „ja mach das so“ – der Messzyklus trägt die Abweichung als
# Radius-Verschleiß des Schlichtwerkzeugs ein): korrigiert wird aus einer Messung – bei Tasche und
# Zapfen der Breite in X, bei Bohrung und Welle dem Ø –, sonst korrigierte X und Y es doppelt.
# Siemens: CYCLE977 Nut/Steg in X (S_MVAR 203/204, S_MA 1) bzw. Bohrung/Welle (201/202) mit
# Hunderter 2 „Werkzeugkorrektur“, S_KNUM1 1 (D1, Radius-Verschleiß), S_TNAME das Werkzeug, S_TDIF
# 0,5 (darüber keine Korrektur, Alarm), S_TUL/S_TLL die Toleranz (_AMODE 1). Renishaw: T die
# Werkzeugnummer (D-Register), U0.5 (darüber kein Update, Alarm); Y nur geprüft (H).
def _siemens_korrektur(mvar, sollwert, ma="", absenken=""):
    teile = [
        mvar, "", "1", "1", sollwert, "", "", "2", "1", "0", absenken, "", "", ma, "1",
        '"{name_korr}"', "", "0", "0.5", "{tol}", "-{tol}", "0", "1", "0", "", "1", "1",
    ]  # fmt: skip
    return "CYCLE977(" + ",".join(teile) + ")\n"


KORRIGIEREN_SIEMENS = {
    "korrigieren_tasche": "G0 X{x} Y{y}\nG0 Z{sicher}\nG1 Z{z} F1000\n"
    + _siemens_korrektur("203", "{lx}", ma="1")
    + "G0 Z{sicher}",
    "korrigieren_zapfen": "G0 X{x} Y{y}\nG0 Z{ueber}\n"
    + _siemens_korrektur("204", "{lx}", ma="1", absenken="{absenken}")
    + "G0 Z{sicher}",
    "korrigieren_bohrung": "G0 X{x} Y{y}\nG0 Z{sicher}\nG1 Z{z} F1000\n"
    + _siemens_korrektur("201", "{d}")
    + "G0 Z{sicher}",
    "korrigieren_welle": "G0 X{x} Y{y}\nG0 Z{ueber}\n"
    + _siemens_korrektur("202", "{d}", absenken="{absenken}")
    + "G0 Z{sicher}",
    "korrigieren_nut": "G0 X{x} Y{y}\nG0 Z{sicher}\nG1 Z{z} F1000\n"
    + _siemens_korrektur("203", "{b}", ma="{achse_nr}")
    + "G0 Z{sicher}",
}
_RENISHAW_EIN = "G0 G90 X{x} Y{y}\nG43 H{t} Z{sicher}\nG65 P9832\n"
_RENISHAW_AUS = "G65 P9810 Z{sicher}\nG65 P9833"
MESSEN_RENISHAW = {
    "messen_tasche": _RENISHAW_EIN + "G65 P9810 Z{z} F3000.\nG65 P9812 X{lx} H{tol}\n"
    "G65 P9812 Y{ly} H{tol}\n" + _RENISHAW_AUS,
    "messen_zapfen": _RENISHAW_EIN + "G65 P9810 Z{ueber} F3000.\nG65 P9812 X{lx} Z{z} H{tol}\n"
    "G65 P9812 Y{ly} Z{z} H{tol}\n" + _RENISHAW_AUS,
    "messen_bohrung": _RENISHAW_EIN
    + "G65 P9810 Z{z} F3000.\nG65 P9814 D{d} H{tol}\n"
    + _RENISHAW_AUS,
    "messen_welle": _RENISHAW_EIN
    + "G65 P9810 Z{ueber} F3000.\nG65 P9814 D{d} Z{z} H{tol}\n"
    + _RENISHAW_AUS,
    # Die Nut: 9812 „Web/Pocket“ mit X oder Y – ohne Z die Tasche (innen), die Breite in der Achse.
    "messen_nut": _RENISHAW_EIN
    + "G65 P9810 Z{z} F3000.\nG65 P9812 {achse}{b} H{tol}\n"
    + _RENISHAW_AUS,
}
KORRIGIEREN_RENISHAW = {
    "korrigieren_tasche": _RENISHAW_EIN + "G65 P9810 Z{z} F3000.\nG65 P9812 X{lx} T{t_korr} U0.5\n"
    "G65 P9812 Y{ly} H{tol}\n" + _RENISHAW_AUS,
    "korrigieren_zapfen": _RENISHAW_EIN + "G65 P9810 Z{ueber} F3000.\n"
    "G65 P9812 X{lx} Z{z} T{t_korr} U0.5\nG65 P9812 Y{ly} Z{z} H{tol}\n" + _RENISHAW_AUS,
    "korrigieren_bohrung": _RENISHAW_EIN + "G65 P9810 Z{z} F3000.\n"
    "G65 P9814 D{d} T{t_korr} U0.5\n" + _RENISHAW_AUS,
    "korrigieren_welle": _RENISHAW_EIN + "G65 P9810 Z{ueber} F3000.\n"
    "G65 P9814 D{d} Z{z} T{t_korr} U0.5\n" + _RENISHAW_AUS,
    "korrigieren_nut": _RENISHAW_EIN + "G65 P9810 Z{z} F3000.\n"
    "G65 P9812 {achse}{b} T{t_korr} U0.5\n" + _RENISHAW_AUS,
}
# Radiuskorrektur: Siemens und LinuxCNC nehmen den Radius des eingewechselten Werkzeugs (Siemens
# D1, LinuxCNC die Werkzeugtabelle, Heidenhain RL/RR mit R + DR der Tabelle), Fanuc und Haas aus
# dem Register D.
KORREKTUR_OHNE_D = {"korrektur_links": "G41", "korrektur_rechts": "G42", "korrektur_aus": "G40"}
KORR_GRENZE = 0.5  # mm – Korrigieren: angehalten nur, wenn die Abweichung größer ist (S_TDIF, U)
# Erst über das Merkmal, dann hinab: Der Taster kommt vom Wechselpunkt.
_HH_KOPF = "L X{x_vz} Y{y_vz} R0 FMAX\nL Z{sicher_vz} R0 FMAX\n"
_HH_HOEHEN = (
    "Q261={z_vz} ;MESSHOEHE ~\nQ320=+0 ;SICHERHEITS-ABST. ~\nQ260={sicher_vz} ;SICHERE HOEHE ~\n"
    "Q301=+1 ;FAHREN AUF S. HOEHE ~\n"
)


def _hh_ende(korr=False):
    """Toleranzen der Mitte, Protokoll, Halt bei Fehler – und Q330: das Werkzeug, dessen Radius
    (Spalte DR) die TNC um die Abweichung korrigiert (korr; Messzyklen TNC 640, „Werkzeug
    korrigieren“: „korrigiert den Werkzeugradius in der Spalte DR … grundsätzlich immer“)."""
    werkzeug = "+{t_korr}" if korr else "+0"
    return (
        "Q279=+0 ;TOLERANZ 1. MITTE ~\nQ280=+0 ;TOLERANZ 2. MITTE ~\nQ281=+1 ;MESSPROTOKOLL ~\n"
        f"Q309=+1 ;PGM-STOP BEI FEHLER ~\nQ330={werkzeug} ;WERKZEUG"
    )


def _hh_rechteck(korr=False):
    """Die Q-Parameter der Rechtecke (423, 424); mit `korr` die Grenzen ±KORR_GRENZE (gemessen
    wird vor dem letzten Gang: angehalten nur bei einem groben Fehler, sonst korrigiert)."""
    k = "_k" if korr else ""
    return (
        "Q273={x_vz} ;MITTE 1. ACHSE ~\nQ274={y_vz} ;MITTE 2. ACHSE ~\n"
        "Q282={lx_vz} ;1. SEITEN-LAENGE ~\nQ283={ly_vz} ;2. SEITEN-LAENGE ~\n"
        + _HH_HOEHEN
        + f"Q284={{lx_max{k}}} ;GROESSTMASS 1. SEITE ~\nQ285={{lx_min{k}}} ;KLEINSTMASS 1. SEITE ~\n"
        f"Q286={{ly_max{k}}} ;GROESSTMASS 2. SEITE ~\nQ287={{ly_min{k}}} ;KLEINSTMASS 2. SEITE ~\n"
        + _hh_ende(korr)
    )


_HH_RECHTECK = _hh_rechteck()


def _hh_kreis(nummer, titel, groesst, kleinst, tnc640, korr=False):
    k = "_k" if korr else ""
    text = (
        f"TCH PROBE {nummer} {titel} ~\nQ273={{x_vz}} ;MITTE 1. ACHSE ~\n"
        "Q274={y_vz} ;MITTE 2. ACHSE ~\nQ262={d_vz} ;SOLL-DURCHMESSER ~\n"
        "Q325=+0 ;STARTWINKEL ~\nQ247=+90 ;WINKELSCHRITT ~\n"
        + _HH_HOEHEN
        + f"Q{groesst}={{d_max{k}}} ;GROESSTMASS ~\nQ{kleinst}={{d_min{k}}} ;KLEINSTMASS ~\n"
        + _hh_ende(korr)
    )
    if tnc640:  # ab TNC 640: Antastungen, Verfahrart, Werkzeug umkehren, Anstellwinkel
        text += (
            " ~\nQ423=+4 ;ANZAHL ANTASTUNGEN ~\nQ365=+1 ;VERFAHRART ~\n"
            "Q498=+0 ;WERKZEUG UMKEHREN ~\nQ531=+0 ;ANSTELLWINKEL"
        )
    return _HH_KOPF + text


def _hh_nut(tnc640, korr=False):
    """Zyklus 425 MESSEN BREITE INNEN (TNC 640 Messzyklen 10/2023, 1303409-13, Kap. 6.9; das
    Beispiel dort in dieser Reihenfolge): Startpunkt die Mitte der Nut – die erste Antastung „immer
    in positive Richtung der programmierten Achse“, ohne Versatz Q310 die zweite „direkt in der
    entgegengesetzten Richtung“; Q272 die Messachse (1 = X, 2 = Y), Q311 die Soll-Länge, Q288/Q289
    Größt-/Kleinstmaß, Q330 das Werkzeug (korr, wie bei 421–424). Q320 und Q301 erst ab der
    TNC 640: Die iTNC 530 (Tastsystemzyklen 340 490-03, 8/2006, S. 126 f.) endet bei 425 mit Q330 –
    Parameterliste und Beispiel dort (bei 421–424 kennt sie Q320/Q301, _HH_HOEHEN)."""
    k = "_k" if korr else ""
    werkzeug = "+{t_korr}" if korr else "+0"
    text = (
        "TCH PROBE 425 MESSEN BREITE INNEN ~\nQ328={x_vz} ;STARTPUNKT 1. ACHSE ~\n"
        "Q329={y_vz} ;STARTPUNKT 2. ACHSE ~\nQ310=+0 ;VERSATZ 2. MESSUNG ~\n"
        "Q272=+{achse_nr} ;MESSACHSE ~\nQ261={z_vz} ;MESSHOEHE ~\n"
        "Q260={sicher_vz} ;SICHERE HOEHE ~\n"
        f"Q311={{b_vz}} ;SOLL-LAENGE ~\nQ288={{b_max{k}}} ;GROESSTMASS ~\n"
        f"Q289={{b_min{k}}} ;KLEINSTMASS ~\nQ281=+1 ;MESSPROTOKOLL ~\n"
        f"Q309=+1 ;PGM-STOP BEI FEHLER ~\nQ330={werkzeug} ;WERKZEUG"
    )
    if tnc640:
        text += " ~\nQ320=+0 ;SICHERHEITS-ABST. ~\nQ301=+1 ;FAHREN AUF S. HOEHE"
    return _HH_KOPF + text


def _messen_heidenhain(tnc640):
    """Messen (421–424) und Messen mit Korrektur des Schlichtwerkzeugs (dieselben mit Q330), dazu
    die Radiuskorrektur RL/RR – klartext.py macht sie aus G41/G42/G40."""
    zyklen = {}
    for korr, vorne in ((False, "messen"), (True, "korrigieren")):
        rechteck = _hh_rechteck(korr)
        zyklen.update(
            {
                f"{vorne}_tasche": _HH_KOPF + "TCH PROBE 423 MESSEN RECHTECK INN. ~\n" + rechteck,
                f"{vorne}_zapfen": _HH_KOPF + "TCH PROBE 424 MESSEN RECHTECK AUS. ~\n" + rechteck,
                f"{vorne}_bohrung": _hh_kreis(421, "MESSEN BOHRUNG", 275, 276, tnc640, korr),
                f"{vorne}_welle": _hh_kreis(422, "MESSEN KREIS AUSSEN", 277, 278, tnc640, korr),
                f"{vorne}_nut": _hh_nut(tnc640, korr),
            }
        )
    return {**zyklen, **KORREKTUR_OHNE_D}


KORREKTUR_MIT_D = {
    "korrektur_links": "G41 D{t}",
    "korrektur_rechts": "G42 D{t}",
    "korrektur_aus": "G40",
}

STEUERUNGEN = {
    "linuxcnc": Steuerung(
        "linuxcnc",
        "LinuxCNC",
        ".ngc",
        "(",
        _KOPF_FRAESEN,
        _ENDE,
        "G18",
        "T{t} M6",
        "T{t} M6",
        "M{m} S{s}",
        "M5",
        "M{m} ${n} S{s}",
        "M5 ${n}",
        "",
        "",
        "G93",
        "G94",
        "G94",
        # LinuxCNC: G64 P (Toleranz der Bahn) Q (gerade Stücke zusammenfassen).
        hochlauf_warten=True,  # LinuxCNC wartet nicht von selbst (ohne „spindle at speed“)
        ohne_leerzeichen_moeglich=True,
        vorwahl="T{t}",  # das nächste Werkzeug vorbereiten (T ohne M6)
        nullpunkt_weitere="G59.{e}",  # G59.1 … G59.3 (LinuxCNC: neun Nullpunkte)
        meldung="(MSG, {text})",  # LinuxCNC zeigt „(MSG, …)“ in der Oberfläche
        **KORREKTUR_OHNE_D,
        glaetten_angebot=(Glaetten("g64", "G64 P{toleranz} Q{toleranz}", True),),
        wechselpunkt_vorschlaege=_MKS,
        laenge_ein="G43 H{t}",
        laenge_ein_drehen="G43 H{t}",
        durchmesser_ein="G7",
        radius_ein="G8",
        # Synchron mit G33.1 (spindelsynchron hinein und zurück, K die Steigung – braucht einen
        # Drehgeber); vorbelegt aus: G84 mit F = Steigung · Drehzahl (ohne Gleichlauf, für ein
        # Ausgleichsfutter; LinuxCNC-Handbuch: „G84 does not use synchronized motion“).
        gewinde="G0 Z{rfp}\nG33.1 Z{dp} K{pit_abs}\nG0 Z{rtp}",
        gewinde_synchron=False,
        gewinde_drehen=True,
    ),
    "siemens": Steuerung(
        "siemens",
        "Siemens 840D",
        ".mpf",
        "; ",
        "{kommentar_name}\nG17 G71 G90 G40 G94",
        "M5\nM9\nM30",
        "G18",
        "T{t} M6",
        "T{t} D1",
        "M{m} S{s}",
        "M5",
        "M{n}={m} S{n}={s}",
        "M{n}=5",
        "SPOS[{h}]=0",
        "SPCOF({h})",
        "G93",
        "G94",
        "G94",
        verweilen="G4 F{sek}",  # Siemens: G4 F – Sekunden (G4 S: Umdrehungen)
        **MESSEN_SIEMENS,
        **KORRIGIEREN_SIEMENS,
        **KORREKTUR_OHNE_D,
        meldung='MSG("{text}")',  # in der Meldezeile, bis MSG() sie löscht
        meldung_aus="MSG()",
        satznummer_max=99999999,
        vorwahl="T{t}",  # vorwählen; „T{t} M6“ wechselt (mit Werkzeugverwaltung: T="{werkzeug}")
        # Einstellbare Nullpunkte G54 … G57, ab dem fünften G505 … G599 – G58 und G59 sind an der
        # 840D axiale Verschiebungen (Grundlagen, „Einstellbare Nullpunktverschiebung“).
        nullpunkt_grund=4,
        nullpunkt_weitere="G5{nn}",
        # SUPA: Maschinenkoordinaten ohne Verschiebungen; D0 ohne Werkzeugkorrektur – der
        # Wechselpunkt gilt für den Werkzeugträger.
        wechselpunkt_mks="G0 SUPA D0 {achsen}",
        laenge_wieder="D1",  # nach „SUPA D0“ ohne Wechsel: die Schneide wieder an
        # Moduloachse (Alarm 16830 sonst): absolut im Bereich, positiv bzw. negativ drehend.
        rundachse_plus="ACP({wert})",
        rundachse_minus="ACN({wert})",
        # Rohteil (SINUMERIK Operate, „Rohteil definieren“): Typ, dann ein Bit-Wert – Bit 4/5:
        # X/Y absolut, Bit 6: Länge Z absolut, Bit 7: Bearbeitungsmaß absolut (240 = alle,
        # 192 = Z und ZB) –, dann Z0, Z1, ZB und die Maße.
        rohteil_fraesen='WORKPIECE(,"",,"BOX",240,{z0},{z1},{zb},{x0},{y0},{x1},{y1})',
        rohteil_drehen='WORKPIECE(,,,"CYLINDER",192,{z0},{z1},{zb},{d})',
        nur_ascii=False,  # SINUMERIK Operate zeigt Umlaute
        durchmesser_ein="DIAMON",
        radius_ein="DIAMOF",
        # TRANSMIT: Fräsen an der Stirn in X und Y, die Steuerung rechnet C; TRAFOOF aus.
        transmit_ein="TRANSMIT",
        transmit_aus="TRAFOOF",
        gleich_bei_nummer=True,
        nur_buchstabe=False,
        # Programmierhandbuch Arbeitsvorbereitung 10/2015 (S. 470–471: CTOL) und Grundlagen
        # (G64, G642, SOFT); COMPCAD ist der Satzkompressor – oft eine Option.
        glaetten_angebot=(
            Glaetten("g64", "G64", True),
            Glaetten("g642", "G642", True),
            Glaetten("ctol", "CTOL={toleranz}", True),
            Glaetten("soft", "SOFT", True),
            Glaetten("compcad", "COMPCAD", False, True),
        ),
        # S. 109: „G0 G40 G60 G90 SUPA X450 Y300 Z300 D0 … Werkzeugwechselpunkt anfahren“;
        # F_HOME ist ShopTurns Zyklus, G75 „Festpunkt anfahren“ (P-2026-10-03-26).
        wechselpunkt_vorschlaege=("G0 SUPA D0 {achsen}", "F_HOME", "G75 {achsen} FP=1"),
        # S. 678–681: CYCLE800(_FR, _TC, _ST, _MODE, _X0, _Y0, _Z0, _A, _B, _C, _X1, _Y1, _Z1,
        # _DIR, _FR_I, _DMODE) – Freifahren Maschinenachse Z, Schwenkdatensatz "" (nur einer),
        # neu, Modus 27 (achsweise, Reihenfolge Z, Y, X), Bezugspunkt vor der Drehung, die
        # Winkel, Richtung −1, G17. Zurück: CYCLE800() (Grundlagen, Beispiel N10).
        schwenken='CYCLE800(1,"{tc}",0,27,{x0},{y0},{z0},{a},{b},{c},0,0,0,{dir},0,1)',
        # Sprungmarke: anspringen mit GOTOF/GOTOB (Name aus Buchstaben, Ziffern und „_“, die
        # ersten zwei Buchstaben, höchstens 32 Zeichen).
        marke="{marke}:",
        schwenken_aus="CYCLE800()",
        rohr_transformation=True,
        # TRAORI: Transformation mit Orientierung – X, Y, Z sind die Spitze im Werkstück, die
        # Rundachsen stehen je Satz; TRAFOOF schaltet sie ab (Grundlagen, „Fünfachs-Transformation“).
        tcpm_ein="TRAORI",
        tcpm_aus="TRAFOOF",
        # G81 ff. gibt es nur im ISO-Sprachmodus G291 (Grundlagen 03/2010, S. 535); nach dem
        # Handbuch (Arbeitsvorbereitung 10/2015, S. 651–663): CYCLE81(RTP, RFP, SDIS, DP),
        # CYCLE82(…, DPR, DTB), CYCLE83(…, DPR, FDEP, FDPR, _DAM, DTB, DTS, FRF, VARI) mit
        # Degression 0, FRF 1 und VARI 1 Entspanen (G83) bzw. 0 Spänebrechen (G73),
        # CYCLE85(…, DPR, DTB, FFR, RFF) heraus im Vorschub. SDIS 0: R enthält ihn schon.
        bohren="CYCLE81({rtp},{rfp},0,{dp})",
        bohren_verweilen="CYCLE82({rtp},{rfp},0,{dp},,{dtb})",
        tiefbohren="CYCLE83({rtp},{rfp},0,{dp},,{fdep},,0,0,0,1,1)",
        spaenebrechen="CYCLE83({rtp},{rfp},0,{dp},,{fdep},,0,0,0,1,0)",
        reiben="CYCLE85({rtp},{rfp},0,{dp},,0,{f},{f})",
        # Gewindebohren ohne Ausgleichsfutter (Kurzanleitung Programmierung 10.00, S. 6-65):
        # CYCLE84(RTP, RFP, SDIS, DP, DPR, DTB, SDAC, MPIT, PIT, POSS, SST, SST1) – die Steigung
        # als Wert (PIT, das Vorzeichen die Drehrichtung im Gewinde), SDAC wie vorher, SST und
        # SST1 die Drehzahl hinein und heraus.
        gewinde="CYCLE84({rtp},{rfp},0,{dp},,{dtb},{sdac},,{pit},0,{s},{s})",
        # Mit Ausgleichsfutter (S. 6-66): CYCLE840(RTP, RFP, SDIS, DP, DPR, DTB, SDR, SDAC, ENC,
        # MPIT, PIT) – SDR 0: die Drehrichtung kehrt sich selbst um, ENC 1: ohne Geber, mit dem F
        # davor (Steigung · Drehzahl).
        gewinde_ausgleich="CYCLE840({rtp},{rfp},0,{dp},,{dtb},0,{sdac},1,,{pit})",
    ),
    "fanuc": Steuerung(
        "fanuc",
        "Fanuc",
        ".nc",
        "(",
        "%\nO{nummer:04d} {kommentar_name}\nG17 G21 G40 G49 G80 G90 G94",
        _ENDE,
        "G18",
        "T{t} M6",
        "T{t:02d}{t:02d}",
        "M{m} S{s}",
        "M5",
        "M{m} S{s}",
        "M5",
        "",
        "",
        "G93",
        "G94",
        "G98",
        verweilen="G4 X{sek}",  # X mit Punkt: Sekunden (P: Tausendstel)
        **MESSEN_RENISHAW,
        **KORRIGIEREN_RENISHAW,
        **KORREKTUR_MIT_D,
        vorwahl="T{t}",  # Fanuc: T wählt vor, M6 wechselt
        programmnummer_max=9999,  # O0001 … O9999
        grossbuchstaben=True,
        ohne_leerzeichen_moeglich=True,
        zahl_max=99999.999,
        f_ziffern=8,
        nullpunkt_weitere="G54.1 P{e}",  # zusätzliche Werkstückkoordinatensysteme P1 … P48
        marke="N{n}",  # die Satznummer der Bearbeitung – für die Satzsuche
        vom_hersteller=("angetrieben_ein", "angetrieben_aus", "c_ein", "c_aus"),
        # Vorausschau und AI-Konturregelung sind bei Fanuc Optionen – vorbelegt aus.
        glaetten_angebot=(
            Glaetten("g08", "G08 P1", False, True),
            Glaetten("g051", "G05.1 Q1", False, True),
        ),
        wechselpunkt_vorschlaege=_MKS,
        laenge_ein="G43 H{t}",
        # Gewindebohren ohne Ausgleichsfutter: M29 mit der Drehzahl vor G84/G74 (Fanuc „Rigid
        # Tapping“; ohne M29 hieße G84 mit Ausgleichsfutter).
        gewinde_vorher="M29 S{s}",
        # G43.4: Werkzeugspitzensteuerung Typ 1 (Rundachsen im Satz); G49 schaltet sie ab.
        tcpm_ein="G43.4 H{t}",
        tcpm_aus="G49",
        # 3+2 mit „Tilted Working Plane“ (eine Option): G68.2 mit dem Ursprung der Ebene und den
        # Eulerwinkeln Z, X', Z'' ({i} {j} {k}), G53.1 stellt das Werkzeug senkrecht darauf; G69
        # zurück. Vorbelegt aus – ohne die Option rechnet das Programm die Rundachsen selbst.
        schwenken="G68.2 X{x0} Y{y0} Z{z0} I{i} J{j} K{k}\nG53.1",
        schwenken_aus="G69",
        schwenkzyklus=False,
        schwenken_aus_zuerst=True,
        g90_drehen=False,
        # Drehmaschine: metrisch, ohne Schneidenradiuskorrektur und Zyklus, feste Drehzahl,
        # Vorschub je Minute – ohne G90 (Längsdrehzyklus) und G49.
        kopf_drehmaschine="%\nO{nummer:04d} {kommentar_name}\nG21 G40 G80 G97 G98",
    ),
    # Mazak EIA/ISO, G-Code-Reihe M (Programmierhandbuch MAZATROL MATRIX EIA/ISO, H740PB0030E):
    # wie Fanuc; Gewindebohren synchron als G84.2/G84.3 mit F = Steigung (14-5-21: „G84.2 [Xx Yy]
    # Rr Zz [Ptc] Ff0 … f0 : Feed rate (in pitch)“ – ohne die Option Alarm 952), Werkzeugspitze
    # mit G43.4 (Tabelle 3: „Tool tip point control (Type 1) ON G43.4“), die Bohrzyklen G73, G81–G85
    # mit denselben Adressen.
    "mazak": Steuerung(
        "mazak",
        "Mazak (EIA/ISO)",
        ".eia",
        "(",
        "%\nO{nummer:04d} {kommentar_name}\nG17 G21 G40 G49 G80 G90 G94",
        _ENDE,
        "G18",
        "T{t} M6",
        "T{t} M6",
        "M{m} S{s}",
        "M5",
        "M{m} S{s}",
        "M5",
        "",
        "",
        "G93",
        "G94",
        "G98",
        marke="N{n}",  # die Satznummer der Bearbeitung – für die Satzsuche
        vom_hersteller=("angetrieben_ein", "angetrieben_aus", "c_ein", "c_aus"),
        wechselpunkt_vorschlaege=_MKS,
        laenge_ein="G43 H{t}",
        tcpm_ein="G43.4 H{t}",
        tcpm_aus="G49",
        verweilen="G4 X{sek}",  # „G04 X5. … Dwell time = 5.0 sec“ (Handbuch 8-1)
        vorwahl="T{t}",
        nullpunkt_weitere="G54.1 P{e}",  # zusätzliche Werkstückkoordinatensysteme (wie Fanuc)
        programmnummer_max=9999,
        grossbuchstaben=True,
        ohne_leerzeichen_moeglich=True,
        zahl_max=99999.999,
        f_ziffern=8,
        gewinde_g=("G84.2", "G84.3"),
        gewinde_f_steigung=True,
        # Mit Ausgleichsfutter: G84 (G74 links) asynchron – H0 („h0 = 0 … Asynchronous tapping“),
        # F der Vorschub. Ohne H entschiede Parameter F94.
        gewinde_ausgleich="{g} Z{dp} R{rfp} F{f} H0",
        g90_drehen=False,
        kopf_drehmaschine="%\nO{nummer:04d} {kommentar_name}\nG21 G40 G80 G97 G98",
    ),
    "haas": Steuerung(
        "haas",
        "Haas",
        ".nc",
        "(",
        "%\nO{nummer:05d} {kommentar_name}\nG17 G21 G40 G49 G80 G90 G94",
        _ENDE,
        "G18",
        "T{t} M6",
        "T{t}{t:02d}",
        "M{m} S{s}",
        "M5",
        "M13{m} P{s}",  # M133 vorwärts, M134 rückwärts, P die Drehzahl (haascnc.com, M133)
        "M135",
        "M154",
        "M155",
        "G93",
        "G94",
        "G98",
        marke="N{n}",  # die Satznummer der Bearbeitung – für die Satzsuche
        nullpunkt_weitere="G154 P{e}",  # Haas: G154 P1 … P99 (zusätzliche Werkstückoffsets)
        **MESSEN_RENISHAW,
        **KORRIGIEREN_RENISHAW,
        **KORREKTUR_MIT_D,
        programmnummer_max=99999,  # O00001 … O99999
        f_ziffern=8,
        ohne_leerzeichen_moeglich=True,
        # Ohne G187 gilt die Glättung aus Einstellung 191 der Maschine.
        glaetten_angebot=(Glaetten("g187", "G187 P3", False),),
        wechselpunkt_vorschlaege=_MKS,
        laenge_ein="G43 H{t}",
        # G234: Tool Center Point Control (TCPC); G49 schaltet sie ab.
        tcpm_ein="G234 H{t}",
        tcpm_aus="G49",
        tcpm_bei_null=True,
        g90_drehen=False,
        # Kühlung durch die Spindel (Through-Spindle Coolant, TSC) M88/M89, die Luftdüse (Auto Air
        # Jet) M83/M84 – Haas-Fräsen, Liste der M-Codes.
        kuehlung_innen="M88",
        kuehlung_innen_aus="M89",
        kuehlung_luft="M83",
        kuehlung_luft_aus="M84",
        # Drehmaschine: metrisch, ohne Schneidenradiuskorrektur und Zyklus, feste Drehzahl,
        # Vorschub je Minute – ohne G90 (Längsdrehzyklus) und G49.
        kopf_drehmaschine="%\nO{nummer:05d} {kommentar_name}\nG21 G40 G80 G97 G98",
    ),
    # GRBL 1.1 (README „List of Supported G-Codes in Grbl v1.1“): kein M6, keine Bohrzyklen, kein
    # G98/G99, kein G43 H, kein G64, keine Rundachsen, M7 meist nicht einkompiliert. Der Wechsel
    # ist ein Halt (M0) – der Kommentar davor nennt das Werkzeug, danach Z neu antasten.
    "grbl": Steuerung(
        "grbl",
        "GRBL 1.1",
        ".nc",
        "(",
        # Ohne G49: GRBL kennt keine Länge je Werkzeug (nur G43.1) – Z wird je Werkzeug angetastet.
        "{kommentar_name}\nG17 G21 G40 G80 G90 G94",
        "M5\nM9\nM30",
        "G18",
        "M0",
        "M0",
        "M{m} S{s}",
        "M5",
        "M{m} S{s}",
        "M5",
        "",
        "",
        "G93",
        "G94",
        "G94",
        hochlauf_warten=True,  # GRBL wartet nie auf die Drehzahl
        ohne_leerzeichen_moeglich=True,
        kuehlung_nebel="M8",
        wechselpunkt_vorschlaege=_MKS,
        # Die Marken als Namen im Kommentar (suchen, ANFANG) – ohne vollständigen Einstieg, der hieße
        # je Bearbeitung ein Halt.
        einstieg_je_marke=False,
        zyklen_ausschreiben=True,
        rundachsen=False,
    ),
    "mach": Steuerung(
        "mach",
        "Mach3/Mach4",
        ".tap",
        "(",
        _KOPF_FRAESEN,
        _ENDE,
        "G18",
        "T{t} M6",
        "T{t:02d}{t:02d}",
        "M{m} S{s}",
        "M5",
        "M{m} S{s}",
        "M5",
        "",
        "",
        "G93",
        "G94",
        "G94",
        hochlauf_warten=True,
        vorwahl="T{t}",
        nullpunkt_weitere="G59 P{nr}",  # Mach3/Mach4: ab dem siebten „G59 P7“
        ohne_leerzeichen_moeglich=True,
        glaetten_angebot=(Glaetten("g64", "G64", True),),
        wechselpunkt_vorschlaege=_MKS,
        laenge_ein="G43 H{t}",
    ),
}
# Heidenhain im Klartext (Manuel, 2026-10-05: „Heidenhain muss mit rein, aber gibt ja verschiedene,
# vor allem iTNC 530“): die Befehle, die der Postprozessor einsetzt, schon als Klartext; seine
# Bahn übersetzt klartext.uebersetzen. iTNC 530 schaltet TCPM mit M128/M129, die TNC 640, 620 und
# 320 mit FUNCTION TCPM. Zyklus 32 (Toleranz) zum Glätten; die Texte der Zyklen wie an einer
# deutschen Steuerung.
_HEIDENHAIN = {
    "endung": ".h",
    "kommentar": "; ",
    "kopf": "",
    "ende": "M5\nM9\nM30",
    "kopf_drehen": "",
    "wechsel_fraesen": "TOOL CALL {t} Z",
    "vorwahl": "TOOL DEF {t}",  # das nächste Werkzeug vorwählen
    # Bezugspunkt aus der Preset-Tabelle (Zyklus 247, Q339 die Zeile – G54 = 1); setzt Zyklus 7
    # zurück, PLANE bleibt: darum vor dem Schwenken.
    "nullpunkt": "CYCL DEF 247 BEZUGSPUNKT SETZEN ~\nQ339=+{nr} ;BEZUGSPUNKT-NUMMER",
    "nullpunkt_grund": 999,
    "nullpunkt_setzen": False,  # die Zeile der Preset-Tabelle hängt an der Werkstatt
    "wechsel_drehen": "TOOL CALL {t} Z",
    "spindel_ein": "M{m} S{s}",
    "spindel_aus": "M5",
    # An einer TNC mit Drehen treibt die Frässpindel das Werkzeug: M3/M4 mit der Drehzahl.
    "angetrieben_ein": "M{m} S{s}",
    "angetrieben_aus": "M5",
    "c_ein": "",
    "c_aus": "",
    "vorschub_zeit": "",
    "vorschub_minute": "",
    "vorschub_minute_drehen": "",
    "wechselpunkt_mks": "L {achsen} R0 FMAX M91",
    "wechselpunkt_wks": "L {achsen} R0 FMAX",
    "wechselpunkt_vorschlaege": ("L {achsen} R0 FMAX M91", "L {achsen} R0 FMAX M92"),
    "marke": "* - {marke}",
    "glaetten_angebot": (
        Glaetten("zyklus32", "CYCL DEF 32.0 TOLERANZ\nCYCL DEF 32.1 T{toleranz}", True),
    ),
    # 3+2 (Spezifikation Steuerung, „PLANE SPATIAL“): der Nullpunkt auf den Ursprung der Ebene
    # (Zyklus 7), dann die Raumwinkel – SPA um X, SPB um Y, SPC um Z, maschinenfest in dieser
    # Reihenfolge; das sind die Winkel von CYCLE800 achsweise Z, Y, X ({c} {b} {a}). TURN fährt
    # die Rundachsen, MB MAX zieht vorher ganz zurück; SEQ wie CYCLE800 _DIR. Die Vorzeichen setzt
    # klartext.uebersetzen.
    "schwenken": (
        "CYCL DEF 7.0 NULLPUNKT\nCYCL DEF 7.1 X{x0}\nCYCL DEF 7.2 Y{y0}\nCYCL DEF 7.3 Z{z0}\n"
        "PLANE SPATIAL SPA{c} SPB{b} SPC{a} TURN MB MAX FMAX SEQ{seq}"
    ),
    "schwenken_aus": (
        "PLANE RESET TURN MB MAX FMAX\nCYCL DEF 7.0 NULLPUNKT\nCYCL DEF 7.1 X0\n"
        "CYCL DEF 7.2 Y0\nCYCL DEF 7.3 Z0"
    ),
    "g93": False,
    "schwenken_aus_dreht": True,  # PLANE RESET TURN MB MAX: zieht zurück und dreht auf 0
    "rohr_transformation": True,
    "dialekt": "klartext",
}

STEUERUNGEN["heidenhain"] = Steuerung(
    "heidenhain",
    "Heidenhain iTNC 530 (Klartext)",
    tcpm_ein="M128",
    tcpm_aus="M129",
    **_HEIDENHAIN,
    **_messen_heidenhain(tnc640=False),
)
STEUERUNGEN["heidenhain_tnc640"] = Steuerung(
    "heidenhain_tnc640",
    "Heidenhain TNC 640/620/320 (Klartext)",
    tcpm_ein="FUNCTION TCPM F TCP AXIS POS PATHCTRL AXIS",
    tcpm_aus="FUNCTION RESET TCPM",
    **_HEIDENHAIN,
    **_messen_heidenhain(tnc640=True),
)
# woodWOP (Homag, Weeke; Manuel, 2026-10-25: „mach das einfach“): kein G-Code, sondern MPR – der
# Postprozessor schreibt die Bahn wie sonst, mpr.uebersetzen macht Konturen und Bearbeitungen
# daraus. Wechselpunkt, Kühlung, Marken, Glätten und G93 gibt es dort nicht (woodWOP fährt selbst
# frei, die Maschine kennt ihre Werkzeuge).
_WOODWOP = {
    "endung": ".mpr",
    "kommentar": "(",
    "kopf": "",
    "ende": "",
    "kopf_drehen": "",
    "wechsel_fraesen": "T{t} M6",
    "wechsel_drehen": "T{t} M6",
    "spindel_ein": "M{m} S{s}",
    "spindel_aus": "M5",
    "angetrieben_ein": "",
    "angetrieben_aus": "",
    "c_ein": "",
    "c_aus": "",
    "vorschub_zeit": "",
    "vorschub_minute": "",
    "vorschub_minute_drehen": "",
    "g93": False,
    "kuehlung": False,
    "wechselpunkt": False,
    "marken": False,
    "rohteil": False,
    "schwenkzyklus": False,
    "nullpunkt": "",  # woodWOP kennt kein G54
    "dialekt": "mpr",
}
STEUERUNGEN["woodwop"] = Steuerung("woodwop", "Homag woodWOP (MPR)", **_WOODWOP)
STEUERUNGEN["woodwop_weeke"] = Steuerung("woodwop_weeke", "Weeke woodWOP (MPR)", **_WOODWOP)
# Der Spindelwinkel je Satz beim Hobeln (Spezifikation Strategien 13.10, Recherche vom 14.11.):
# Siemens – SPOS im Bewegungssatz, „DC“ der kürzeste Weg (Programmierhandbuch 03/2013, 7.4: der
# nächste Satz erst, wenn die Position steht); Heidenhain – Zyklus 13 ORIENTIERUNG mit M19
# (TNC-640-Zyklenhandbuch); LinuxCNC und Haas – M19 R (orientieren, Winkel in Grad); Fanuc –
# M19 S mit dem Winkel in ganzen Grad (Option „Spindelorientierung mit Winkel“, 18i-Handbuch: „the
# stopping angle is programmed through the optional address S“; ohne die Option nur über einen
# Parameter); Mach4 – M19 S in Grad (MachMotion, Mach4 Advanced M-Code Reference). Mazak: M19 fährt
# je Maschine eine feste Lage (Parameter) – kein belegter Satz, dort trägt man es unter „Befehle“
# ein (pp.hinweis.spindel_winkel). GRBL und woodWOP können es nicht (pp.hinweis.spindel_winkel_nie).
# {w} der Winkel mit Nachkommastellen, {w0} in ganzen Grad.
_HH_ORIENTIEREN = "CYCL DEF 13.0 ORIENTIERUNG\nCYCL DEF 13.1 WINKEL {w}\nL M19"
_SPINDEL_WINKEL = {
    "siemens": ("", " SPOS=DC({w})"),
    "linuxcnc": ("M19 R{w}", ""),
    "haas": ("M19 R{w}", ""),
    "fanuc": ("M19 S{w0}", ""),
    "mach": ("M19 S{w}", ""),
    "heidenhain": (_HH_ORIENTIEREN, ""),
    "heidenhain_tnc640": (_HH_ORIENTIEREN, ""),
}
for _kennung, (_vor, _satz) in _SPINDEL_WINKEL.items():
    STEUERUNGEN[_kennung] = dataclasses.replace(
        STEUERUNGEN[_kennung], spindel_winkel_vor=_vor, spindel_winkel_satz=_satz
    )
SPINDEL_WINKEL_NIE = ("grbl", "woodwop", "woodwop_weeke")  # ohne Spindelorientierung
# Grad – so wenig darf sich der Winkel der stehenden Spindel ändern, ohne neu zu orientieren (an
# einer Klinge 2 mm lang 0,0007 mm; Manuel, 01.12.: 140 MB, je Satz eine Orientierung – „Wenn sich
# nichts ändert … muss doch der Winkel auch gar nicht mehr fahren“).
WINKEL_GLEICH = 0.02
SPINDEL_NOTIZ = "SPINDEL "  # der Kommentar mit dem Winkel vor einem Satz (hobeln_bahn.SPINDEL)
# Die Spindel als Rundachse beim Hobeln – ohne Halt je Satz (Spezifikation Strategien 13.10,
# Schritt 5b; Recherche vom 15.11., gelesen):
# - Siemens 840D: „The spindle can also be operated as a path axis, synchronized axis or
#   positioning axis at the address defined in the machine data … M70 switches the spindle directly
#   to axis mode“, Beispiel „N90 M2=70 / N100 X50 C180 ; … traversed with linear interpolation
#   synchronous to X“ (Programmierhandbuch Grundlagen 03/2013, 6FC5398-1BP40-3BA1, Kap. 7.4,
#   S. 115–120). C=DC(…): „approaches the programmed position directly on the shortest path … a
#   maximum range of 180°“, Wert 0 … 360 (Kap. 8.3.4, S. 163–164) – die Sätze drehen je um wenige
#   Grad, ein Sprung um 360° entsteht so nicht, ob die Achse Modulo zählt oder nicht. F gilt den
#   Geometrieachsen („In accordance with FGROUP(), the initial setting in the machine data
#   applies: Geometry axes“, Kap. 7.1, S. 105). Den Namen der Achse legt die Maschine fest (gelb).
#   Zurück in den Drehzahlbetrieb mit M5 (S1 Spindeln: „To terminate axis mode, M3, M4 or M5 can be
#   used“ – nur als Suchtreffer, die Seite war nicht lesbar).
# - Fanuc 16i/18i-MB: die Spindel als Cs-Konturachse; eingeschaltet über das Signal CON der PMC
#   (Alarm 197 „movement along the Cs-axis when the signal CON … was off … consult the PMC ladder“,
#   B-63534EN/02, Anhang G) – den M-Befehl dafür legt der Maschinenhersteller fest (gelb, leer). C
#   fortlaufend: ohne Roll-over genau, mit Roll-over (Parameter 1008 ROAx) der kürzeste Weg bei
#   RABx = 0 (20.2.1, S. 531); F zählt C mit (4.4, S. 46).
# - Nicht belegt, nur mit eigenen Befehlen: LinuxCNC (die Spindel als C ist eine HAL-Verdrahtung
#   der Maschine, Forum), Haas, Mach, Mazak. Heidenhain: im Klartext keine Werkzeugspindel als Achse
#   gefunden, Zyklus 291 koppelt sie nur an einen Kreis (pp.haken.spindel_achse.klartext).
# - TANG/TANGON (Siemens) und G41.1/G42.1 (Fanuc) führen eine Rundachse der Bahn nach – dass die
#   Hauptspindel diese Achse sein darf, sagt keins der Handbücher (Siemens: „The following axis of
#   the tangential coupling must be a rotary axis“, Funktionshandbuch Sonderfunktionen 08/2018,
#   T3, S. 649; Fanuc: Parameter 5480, 14.11 S. 376) – nicht gebaut.
_SPINDEL_ACHSE = {
    "siemens": ("M70", "C=DC({w})", "M5", ("spindel_achse_satz",), False),
    "fanuc": (
        "",
        "C{wf}",
        "",
        ("spindel_achse_ein", "spindel_achse_satz", "spindel_achse_aus"),
        True,
    ),
}
for _kennung, (_ein, _satz, _aus, _hersteller_felder, _f_mit) in _SPINDEL_ACHSE.items():
    STEUERUNGEN[_kennung] = dataclasses.replace(
        STEUERUNGEN[_kennung],
        spindel_achse_ein=_ein,
        spindel_achse_satz=_satz,
        spindel_achse_aus=_aus,
        spindel_achse_f_mit=_f_mit,
        vom_hersteller=tuple(STEUERUNGEN[_kennung].vom_hersteller) + _hersteller_felder,
    )


# An der Drehmaschine (hobeln_drehmaschine): der Werkzeugantrieb mit seiner Nummer. Siemens
# adressiert jede Spindel mit ihrer Nummer – „SPOS[n]=…“ positioniert die Spindel n, „M n=70“
# schaltet sie in den Achsbetrieb, danach fährt sie unter dem Namen ihrer Achse („N90 M2=70 / N100
# X50 C180“, Programmierhandbuch Grundlagen 03/2013, Kap. 7.4, S. 115–120, wie oben); M n=5 zurück.
# Die anderen Steuerungen: kein belegter Satz für den Antrieb einer Drehmaschine (Fanuc, Haas,
# Mazak: ein M-Befehl des Maschinenherstellers) – leer, das Programm sagt es (pp.hinweis
# .werkzeug_winkel).
WERKZEUG_HOBELN_FELDER = (
    "werkzeug_winkel_vor",
    "werkzeug_winkel_satz",
    "werkzeug_achse_ein",
    "werkzeug_achse_satz",
    "werkzeug_achse_aus",
)
STEUERUNGEN["siemens"] = dataclasses.replace(
    STEUERUNGEN["siemens"],
    werkzeug_winkel_satz=" SPOS[{n}]=DC({w})",
    werkzeug_achse_ein="M{n}=70",
    werkzeug_achse_satz="{achse}=DC({w})",
    werkzeug_achse_aus="M{n}=5",
)
# The 840D before SINUMERIK Operate (solution line): the same language, but it stops with an alarm at
# what came later. CYCLE800 has 15 values there (cycles manual 11/2006, 6FC5398-3BP20-0BA0,
# p. 220; the 16th, _DMODE, first in the 840D sl manual 03/2009; too many: alarm 12340). CTOL is in
# neither the manual of 11/2006 nor of 05/2009, WORKPIECE in none of the old cycles. The measuring
# cycles take their values from variables there (help “Messstopp”) – empty: a stop, measure by hand.
# Instead of CTOL on offer CYCLE832 with the tolerance alone: “The active G commands are not changed
# in the cycle” (p. 272; from software 6.3 on).
SIEMENS = ("siemens", "siemens_alt")  # the controls that read the program the Siemens way
_ALT = STEUERUNGEN["siemens"]
_reihe = list(STEUERUNGEN)
_reihe.insert(_reihe.index("siemens") + 1, "siemens_alt")  # next to it in the choice
STEUERUNGEN["siemens_alt"] = dataclasses.replace(
    _ALT,
    kennung="siemens_alt",
    name="Siemens 840D (alt)",
    rohteil_fraesen="",
    rohteil_drehen="",
    schwenken=_ALT.schwenken.replace(",{dir},0,1)", ",{dir},0)"),
    nur_ascii=True,
    glaetten_angebot=(
        *(g for g in _ALT.glaetten_angebot if g.kennung != "ctol"),
        Glaetten("cycle832", "CYCLE832({toleranz})", False, True),
    ),
    **dict.fromkeys((*MESSEN_SIEMENS, *KORRIGIEREN_SIEMENS), ""),
)
STEUERUNGEN = {kennung: STEUERUNGEN[kennung] for kennung in _reihe}


def spindel_winkel_vor(s):
    """Die Zeilen, die die Spindel vor dem Satz orientieren – mit dem Haken `spindel_m20` (nur
    Heidenhain) M20 statt M19."""
    vor = s.spindel_winkel_vor
    if s.spindel_m20 and s.dialekt == "klartext":
        vor = re.sub(r"\bM19\b", "M20", vor)
    return vor


def spindel_achse_grund(s):
    """Warum die Spindel an dieser Steuerung nicht als Rundachse mitfahren kann – "" wenn sie es
    kann (mit den Befehlen, die eingetragen sind oder einzutragen sind)."""
    if s.dialekt == "klartext":
        return tr("pp.haken.spindel_achse.klartext")
    if s.dialekt != "gcode" or s.kennung in SPINDEL_WINKEL_NIE:
        return tr("pp.haken.spindel_achse.nie", steuerung=s.name)
    return ""


def spindel_achse_wirksam(s, drehen=False):
    """Fährt die Spindel beim Hobeln als Rundachse mit (Haken an, Ein und Satz eingetragen)? Mit
    `drehen` an der Drehmaschine der Werkzeugantrieb (werkzeug_achse_ein, _satz)."""
    ein, satz = (
        (s.werkzeug_achse_ein, s.werkzeug_achse_satz)
        if drehen
        else (s.spindel_achse_ein, s.spindel_achse_satz)
    )
    return bool(s.spindel_achse and not spindel_achse_grund(s) and ein.strip() and satz.strip())


# Fanuc mit Roll-over der Achse (Parameter 1008 ROAx = 1): ein Absolutwert nimmt nur mit RABx = 0
# und RAAx = 0 den kürzesten Weg („To select a rotary motion of a shorter travel distance, set
# both RAAx and RABx to 0“, B-63534EN/02, 20.2.2, S. 531); mit RAAx = 1 gibt das Vorzeichen die
# Richtung vor. C fortlaufend fällt in jedem nach innen gewölbten Stück der Nut (Bahn dort im
# Uhrzeigersinn) – von 161,266 auf 160,266 drehte die Klinge dann +359° statt −1°, in der Nut.
SPINDEL_ACHSE_ROLLOVER = ("fanuc",)


def spindel_achse_warnung(s):
    """Der Satz zu Roll-over, wo „… im Satz“ die Spindel fortlaufend ({wf}) schreibt – "" sonst."""
    if s.kennung in SPINDEL_ACHSE_ROLLOVER and "{wf}" in s.spindel_achse_satz:
        return tr("pp.hinweis.spindel_achse_rollover", steuerung=s.name)
    return ""


def _winkel_werte(winkel):
    """Die Platzhalter des Spindelwinkels: {w} 0 … unter 360 (drei Stellen), {wf} fortlaufend, {w0}
    in ganzen Grad – 359,9996° heißt „0.000“, nicht „360.000“."""
    w = _zahl(winkel % 360.0, 3)
    if w == _zahl(360.0, 3):
        w = _zahl(0.0, 3)
    return {"w": w, "wf": _zahl(winkel, 3), "w0": str(int(round(winkel % 360.0)) % 360)}


VORGABE = "linuxcnc"  # ohne Wahl: wie LinuxCNC (Spezifikation Steuerung, Abschnitt 4)
# Am Job, gemerkt von „Programm schreiben“ (gui_programm), gelesen auch vom Einrichtblatt:
EIGENSCHAFT_STEUERUNG = "CamAddonSteuerung"  # die Kennung der Steuerung
EIGENSCHAFT_DATEI = "CamAddonProgrammdatei"  # wohin sein Programm zuletzt kam
EIGENSCHAFT_NUMMER = "CamAddonProgrammnummer"  # seine Programmnummer (Fanuc „O1234“)


def programm_des_jobs(job):
    """„W.nc · O1234 · Fanuc“ – das Programm, das „Programm schreiben“ für den Job zuletzt
    gespeichert hat (Datei, Programmnummer, wo die Steuerung eine hat, Steuerung); "" ohne."""
    import os

    datei = str(getattr(job, EIGENSCHAFT_DATEI, "") or "")
    if not datei:
        return ""
    teile = [os.path.basename(datei)]
    s = STEUERUNGEN.get(str(getattr(job, EIGENSCHAFT_STEUERUNG, "") or ""))
    if s is not None and s.programmnummer_max and "{nummer" in s.kopf:
        nummer = min(max(1, int(getattr(job, EIGENSCHAFT_NUMMER, 1) or 1)), s.programmnummer_max)
        teile.append(f"O{nummer:0{len(str(s.programmnummer_max))}d}")
    if s is not None:
        teile.append(s.name)
    return " · ".join(teile)


@dataclass
class Maschineninfo:
    """Was der Postprozessor von der Maschine wissen muss – ohne Maschine: eine Fräse."""

    name: str = ""
    drehmaschine: bool = False
    x_durchmesser: bool = False  # X im Programm als Durchmesser (Drehmaschine)
    rundachsen: dict = field(default_factory=dict)  # Buchstabe → NC-Name („C“ → „C4“)
    angetrieben: dict = field(default_factory=dict)  # Werkzeugnummer → Nummer des Antriebs
    # Der Wechselpunkt: Buchstabe → Stellung (mm; X als Radius, wie gespeichert); leer: keiner.
    wechselpunkt: dict = field(default_factory=dict)
    wechsel_wks: bool = False  # er zählt in Werkstückkoordinaten (sonst MKS)
    hauptspindel: str = ""  # ihre Nummer („4“ bei S4/C4); leer: keine bekannt
    hauptspindel_name: str = ""  # ihr NC-Name („S4“)
    antrieb_c: dict = field(default_factory=dict)  # Nummer des Antriebs → seine C-Achse („C1“)
    # Nummer des Antriebs → zählt seine C-Achse nach DIN 66217 (Haken an ihrer Betriebsart)? Beim
    # Hobeln an der Drehmaschine (hobeln_drehmaschine) dreht sonst das Vorzeichen des Winkels um.
    antrieb_din: dict = field(default_factory=dict)
    # °/min – so schnell dreht die C-Achse der Hauptspindel höchstens (ihre „Geschwindigkeit“);
    # 0: unbekannt (hobeln_drehmaschine.C_GESCHWINDIGKEIT).
    c_geschwindigkeit: float = 0.0
    schwenkdatensatz: str = ""  # Name des Schwenkdatensatzes (CYCLE800 _TC); leer: der einzige
    # U/min – die Höchstdrehzahl der Spindel, die das Werkzeug antreibt; 0: unbekannt. Darüber
    # schreibt das Programm sie und die Vorschübe im selben Maß kleiner (fz bleibt): Die
    # Steuerung begrenzte sonst nur S, und der Span je Zahn wüchse um das Verhältnis.
    drehzahl_max: float = 0.0
    # s – die Hochlaufzeit je Spindel („haupt“ oder die Nummer des Antriebs); fehlt: unbekannt.
    hochlauf: dict = field(default_factory=dict)
    # Die Linearachsen der Maschine („X“, „Z“ an einer Drehmaschine ohne Y); leer: unbekannt.
    linear: set = field(default_factory=set)
    # Die Rundachsen (Buchstaben), die an der Maschine endlos drehen – an der Steuerung eine
    # Moduloachse: Steuerung.rundachse_plus/_minus.
    modulo: set = field(default_factory=set)
    # Buchstabe → zählt die Steuerung die Rundachse nach DIN 66217 (Haken „dreht nach DIN 66217“
    # an ihrer Betriebsart)? Ohne Angabe ja (_c_umdrehen).
    nach_din: dict = field(default_factory=dict)
    # Die Rundachsen (Buchstaben), deren Stellung das Programm mit dem anderen Vorzeichen schreibt
    # (verfahren.im_programm_umgekehrt) – für Bahnen, die mit den Stellungen der Maschine rechnen:
    # 3+2 ohne Zyklus, 5 Achsen simultan (_rund_umdrehen).
    umgekehrt: set = field(default_factory=set)
    # Die Drehmaschine mit C an der Hauptspindel: wo die Spitze bei C 0 hinkommt (stirnseite.Rahmen,
    # Y bis zum eingestellten Anteil) – an der Stirnseite hilft C, wo Y nicht reicht. None: nie.
    stirn: object = None
    # Tool number → NC name of its drive spindle, where that name has no number („Antrieb“): the
    # program cannot switch it (_antrieb_fehlt).
    antrieb_ohne_nummer: dict = field(default_factory=dict)


@dataclass
class Abschnitt:
    """Eine Operation: Name, Werkzeug, Spindel und ihre Befehle (Path.Command oder
    (Name, {Adresse: Wert}))."""

    name: str
    werkzeug: int  # T-Nummer; 0: keins
    drehzahl: float
    rueckwaerts: bool  # Spindel links (M4)
    # Die Kühlart (werkzeuge.KUEHLARTEN) – die des Werkzeugs im Magazin, sonst aus FreeCADs
    # CoolantMode der Operation; auch dessen Werte (None, Flood, Mist) gelten (kuehlart).
    kuehlung: str = "None"
    befehle: list = field(default_factory=list)
    werkzeugname: str = ""
    # 3+2: die Schwenkung des Jobs (schwenken.Schwenkung) – die Befehle in Koordinaten der Ebene.
    schwenkung: object = None
    hinweis: str = ""  # ein Satz zur Operation im Fenster und als Kommentar
    # Für den Kopf (D-4): das Werkzeug mit seiner Einspannung („Schaftfräser Ø 12 – Auskragung
    # 35 mm, ER25“) und, wo es knapp wird, ein Satz dazu.
    einspannung: str = ""
    knapp: str = ""
    messstopp: bool = False  # ein Messstopp: keine Bearbeitung – kein erzwungener Wechsel
    # 5 Achsen simultan: eine Funktion ohne Argumente, die die Sätze für eine Steuerung mit TCPM
    # gibt (simultan.befehle_mit_tcpm) – erst beim Schreiben gerechnet, nur mit Haken „TCPM“.
    befehle_tcpm: object = None
    # Mit Magazin der Maschine (W-002 Stufe H3): der Name an der Steuerung für {werkzeug} im
    # Wechsel (Siemens T="…") und was an der Maschine zu tun ist (magazin.ruesten: Art, Satz).
    name_steuerung: str = ""
    ruesten_art: str = ""
    ruesten: str = ""
    # Eine Rundum-Operation: (Rundachse, Drehsinn), mit dem ihre Bahn gerechnet ist (_c_nach_din).
    drehsinn: tuple = ()
    # An der Stirnseite (stirnseite.ist_stirn): (Modus, sichere Höhe) – an der Drehmaschine mit
    # C rechnet das Programm sie um (stirnseite.befehle).
    stirn: tuple = ()
    koordinatenstellen: int = STELLEN  # fein geprüfte Simultanbahnen reservieren 6 Stellen
    # Für die Werkzeugliste im Kopf (Manuel, 2026-10-25: „werkzeugliste am anfang mit
    # ausspannlängen, durchmesser, und länge von spindelnase“): {"name", "d", "auskragung",
    # "nase", "halter", "geschaetzt"} – leer, wenn das Werkzeug nicht in der Werkzeugverwaltung
    # steht (dann wären Länge und Halter geraten).
    masse: dict = field(default_factory=dict)
    # Die Nullpunkte des Jobs (CAM: Fixtures; bei einer Ebene die des Grundjobs) – „G54“ …
    nullpunkte: tuple = ()
    # In geschwenkter Lage („C, A auf 90°“): die Schwenkung (schwenken.schwenkung_der_operation) –
    # die Befehle stehen schon im Programm ohne TCPM, mit den festen Rundachsen davor. Danach
    # schwenkt das Programm zurück, wenn es ohne sie weitergeht.
    fest: object = None
    # Eine Operation ohne Schwenken (3 Achsen, oder die 4. Achse rundum): Nach dem Wechselpunkt
    # oben kommt sie von oben an ihren ersten Punkt – erst X/Y, dann Z (uebergang.across_then_down).
    von_oben: bool = False
    # In einem Job mit Stange quer zu Z (an der 4. Achse): der Radius der Stange
    # (vierachs_rohteil.mantel_oben) – an einer Fräse mit 4. Achse (vierte_achse) zählt Z im
    # Programm vom Mantel oben. None: kein solcher Job.
    mantel: float = None
    # In geschwenkter Lage dieselbe Bearbeitung unter der 5-Achs-Transformation der Steuerung
    # (schwenken.lage_unter_transformation): (Sätze, Schwenkung, Nullpunkte des Jobs) –
    # ungeschwenkt eingerichtet, Z 0 an der Stirn der Stange. Mit einer Steuerung, die das kann
    # (rohr_unter_transformation), schreibt das Programm sie so; sonst `fest`. None auch, wenn
    # die Bahn sich so nicht schreiben lässt (dann mit `lage_grund`).
    lage_zyklus: tuple = None
    lage_grund: str = ""
    unter_trafo: bool = False  # … so geschrieben (_lage_im_zyklus)
    # Im Job mit dem Rohr im Futter auf dem Rundtisch: der Weg (dx, dy, dz in mm, im Job) vom
    # Nullpunkt des Jobs zur Stirn der Stange, längs ihrer Achse (vierachs_rohteil.stirn_weg) –
    # unter der 5-Achs-Transformation zählt auch eine Bearbeitung ohne Schwenken von dort. None:
    # kein solcher Job.
    stirn_oben: tuple = None
    # Eine Bearbeitung in geschwenkter Lage („C, A −90°“), die etwas tut – auch wenn sie nicht ins
    # Programm kam (ohne Maschine, außer Reichweite): Sie entscheidet mit, ob das Programm unter
    # der 5-Achs-Transformation schreibt (_unter_transformation).
    lage_op: bool = False
    aus_ebene: bool = False  # aus einer geschwenkten Ebene (3+2) desselben Programms


@dataclass
class Programm:
    zeilen: list
    hinweise: list  # Sätze für den Menschen (Herstellerbefehle, ohne Maschine …)
    saetze: int  # Bewegungssätze
    # Lathe: tools whose operation was left out for want of a tool drive (_antrieb_fehlt), each once:
    # (T, the station has a spindle, only without a number) – for the button in the window.
    ohne_antrieb: list = field(default_factory=list)

    @property
    def text(self):
        return "\n".join(self.zeilen) + "\n"


def feld_text(feld):
    """(Name, Erklärung) eines Befehls für das Fenster – die Schlüssel wörtlich, damit die
    Sprachprüfung sie findet."""
    return {
        "kopf": (tr("pp.feld.kopf"), tr("pp.feld.kopf.tooltip")),
        "kopf_drehmaschine": (
            tr("pp.feld.kopf_drehmaschine"),
            tr("pp.feld.kopf_drehmaschine.tooltip"),
        ),
        "kopf_drehen": (tr("pp.feld.kopf_drehen"), tr("pp.feld.kopf_drehen.tooltip")),
        "rohteil_fraesen": (tr("pp.feld.rohteil_fraesen"), tr("pp.feld.rohteil_fraesen.tooltip")),
        "rohteil_drehen": (tr("pp.feld.rohteil_drehen"), tr("pp.feld.rohteil_drehen.tooltip")),
        "durchmesser_ein": (tr("pp.feld.durchmesser_ein"), tr("pp.feld.durchmesser_ein.tooltip")),
        "radius_ein": (tr("pp.feld.radius_ein"), tr("pp.feld.radius_ein.tooltip")),
        "ende": (tr("pp.feld.ende"), tr("pp.feld.ende.tooltip")),
        "wechsel_fraesen": (tr("pp.feld.wechsel_fraesen"), tr("pp.feld.wechsel_fraesen.tooltip")),
        "vorwahl": (tr("pp.feld.vorwahl"), tr("pp.feld.vorwahl.tooltip")),
        "vor_wechsel": (tr("pp.feld.vor_wechsel"), tr("pp.feld.vor_wechsel.tooltip")),
        "nach_wechsel": (tr("pp.feld.nach_wechsel"), tr("pp.feld.nach_wechsel.tooltip")),
        "nullpunkt": (tr("pp.feld.nullpunkt"), tr("pp.feld.nullpunkt.tooltip")),
        "nullpunkt_weitere": (
            tr("pp.feld.nullpunkt_weitere"),
            tr("pp.feld.nullpunkt_weitere.tooltip"),
        ),
        "verweilen": (tr("pp.feld.verweilen"), tr("pp.feld.verweilen.tooltip")),
        "wechsel_drehen": (tr("pp.feld.wechsel_drehen"), tr("pp.feld.wechsel_drehen.tooltip")),
        "laenge_ein": (tr("pp.feld.laenge_ein"), tr("pp.feld.laenge_ein.tooltip")),
        "laenge_wieder": (tr("pp.feld.laenge_wieder"), tr("pp.feld.laenge_wieder.tooltip")),
        "laenge_ein_drehen": (
            tr("pp.feld.laenge_ein_drehen"),
            tr("pp.feld.laenge_ein_drehen.tooltip"),
        ),
        "wechselpunkt_mks": (
            tr("pp.feld.wechselpunkt_mks"),
            tr("pp.feld.wechselpunkt_mks.tooltip"),
        ),
        "wechselpunkt_wks": (
            tr("pp.feld.wechselpunkt_wks"),
            tr("pp.feld.wechselpunkt_wks.tooltip"),
        ),
        "marke": (tr("pp.feld.marke"), tr("pp.feld.marke.tooltip")),
        "spindel_ein": (tr("pp.feld.spindel_ein"), tr("pp.feld.spindel_ein.tooltip")),
        "spindel_aus": (tr("pp.feld.spindel_aus"), tr("pp.feld.spindel_aus.tooltip")),
        "angetrieben_ein": (tr("pp.feld.angetrieben_ein"), tr("pp.feld.angetrieben_ein.tooltip")),
        "rundachse_plus": (tr("pp.feld.rundachse_plus"), tr("pp.feld.rundachse_plus.tooltip")),
        "rundachse_minus": (tr("pp.feld.rundachse_minus"), tr("pp.feld.rundachse_minus.tooltip")),
        "angetrieben_aus": (tr("pp.feld.angetrieben_aus"), tr("pp.feld.angetrieben_aus.tooltip")),
        "c_ein": (tr("pp.feld.c_ein"), tr("pp.feld.c_ein.tooltip")),
        "c_aus": (tr("pp.feld.c_aus"), tr("pp.feld.c_aus.tooltip")),
        "transmit_ein": (tr("pp.feld.transmit_ein"), tr("pp.feld.transmit_ein.tooltip")),
        "transmit_aus": (tr("pp.feld.transmit_aus"), tr("pp.feld.transmit_aus.tooltip")),
        "vorschub_zeit": (tr("pp.feld.vorschub_zeit"), tr("pp.feld.vorschub_zeit.tooltip")),
        "vorschub_minute": (tr("pp.feld.vorschub_minute"), tr("pp.feld.vorschub_minute.tooltip")),
        "vorschub_minute_drehen": (
            tr("pp.feld.vorschub_minute_drehen"),
            tr("pp.feld.vorschub_minute_drehen.tooltip"),
        ),
        "kuehlung_flut": (tr("pp.feld.kuehlung_flut"), tr("pp.feld.kuehlung_flut.tooltip")),
        "kuehlung_nebel": (tr("pp.feld.kuehlung_nebel"), tr("pp.feld.kuehlung_nebel.tooltip")),
        "kuehlung_aus": (tr("pp.feld.kuehlung_aus"), tr("pp.feld.kuehlung_aus.tooltip")),
        "kuehlung_innen": (tr("pp.feld.kuehlung_innen"), tr("pp.feld.kuehlung_innen.tooltip")),
        "kuehlung_innen_aus": (
            tr("pp.feld.kuehlung_innen_aus"),
            tr("pp.feld.kuehlung_innen_aus.tooltip"),
        ),
        "kuehlung_luft": (tr("pp.feld.kuehlung_luft"), tr("pp.feld.kuehlung_luft.tooltip")),
        "kuehlung_luft_aus": (
            tr("pp.feld.kuehlung_luft_aus"),
            tr("pp.feld.kuehlung_luft_aus.tooltip"),
        ),
        "tuer_auf": (tr("pp.feld.tuer_auf"), tr("pp.feld.tuer_auf.tooltip")),
        "tuer_zu": (tr("pp.feld.tuer_zu"), tr("pp.feld.tuer_zu.tooltip")),
        "meldung": (tr("pp.feld.meldung"), tr("pp.feld.meldung.tooltip")),
        "meldung_aus": (tr("pp.feld.meldung_aus"), tr("pp.feld.meldung_aus.tooltip")),
        "korrektur_links": (tr("pp.feld.korrektur_links"), tr("pp.feld.korrektur.tooltip")),
        "korrektur_rechts": (tr("pp.feld.korrektur_rechts"), tr("pp.feld.korrektur.tooltip")),
        "korrektur_aus": (tr("pp.feld.korrektur_aus"), tr("pp.feld.korrektur.tooltip")),
        "spindel_winkel_vor": (
            tr("pp.feld.spindel_winkel_vor"),
            tr("pp.feld.spindel_winkel_vor.tooltip"),
        ),
        "spindel_winkel_satz": (
            tr("pp.feld.spindel_winkel_satz"),
            tr("pp.feld.spindel_winkel_satz.tooltip"),
        ),
        "spindel_achse_ein": (
            tr("pp.feld.spindel_achse_ein"),
            tr("pp.feld.spindel_achse_ein.tooltip"),
        ),
        "spindel_achse_satz": (
            tr("pp.feld.spindel_achse_satz"),
            tr("pp.feld.spindel_achse_satz.tooltip"),
        ),
        "spindel_achse_aus": (
            tr("pp.feld.spindel_achse_aus"),
            tr("pp.feld.spindel_achse_aus.tooltip"),
        ),
        "werkzeug_winkel_vor": (
            tr("pp.feld.werkzeug_winkel_vor"),
            tr("pp.feld.werkzeug_winkel_vor.tooltip"),
        ),
        "werkzeug_winkel_satz": (
            tr("pp.feld.werkzeug_winkel_satz"),
            tr("pp.feld.werkzeug_winkel_satz.tooltip"),
        ),
        "werkzeug_achse_ein": (
            tr("pp.feld.werkzeug_achse_ein"),
            tr("pp.feld.werkzeug_achse_ein.tooltip"),
        ),
        "werkzeug_achse_satz": (
            tr("pp.feld.werkzeug_achse_satz"),
            tr("pp.feld.werkzeug_achse_satz.tooltip"),
        ),
        "werkzeug_achse_aus": (
            tr("pp.feld.werkzeug_achse_aus"),
            tr("pp.feld.werkzeug_achse_aus.tooltip"),
        ),
        "taster": (tr("pp.feld.taster"), tr("pp.feld.taster.tooltip")),
        "taster_ein": (tr("pp.feld.taster_ein"), tr("pp.feld.taster_ein.tooltip")),
        "taster_aus": (tr("pp.feld.taster_aus"), tr("pp.feld.taster_aus.tooltip")),
        "messen_tasche": (tr("pp.feld.messen_tasche"), tr("pp.feld.messen.tooltip")),
        "messen_zapfen": (tr("pp.feld.messen_zapfen"), tr("pp.feld.messen.tooltip")),
        "messen_bohrung": (tr("pp.feld.messen_bohrung"), tr("pp.feld.messen.tooltip")),
        "messen_welle": (tr("pp.feld.messen_welle"), tr("pp.feld.messen.tooltip")),
        "messen_nut": (tr("pp.feld.messen_nut"), tr("pp.feld.messen_nut.tooltip")),
        "korrigieren_tasche": (tr("pp.feld.korrigieren_tasche"), tr("pp.feld.korrigieren.tooltip")),
        "korrigieren_zapfen": (tr("pp.feld.korrigieren_zapfen"), tr("pp.feld.korrigieren.tooltip")),
        "korrigieren_bohrung": (
            tr("pp.feld.korrigieren_bohrung"),
            tr("pp.feld.korrigieren.tooltip"),
        ),
        "korrigieren_welle": (tr("pp.feld.korrigieren_welle"), tr("pp.feld.korrigieren.tooltip")),
        "korrigieren_nut": (tr("pp.feld.korrigieren_nut"), tr("pp.feld.korrigieren.tooltip")),
        "schwenken": (tr("pp.feld.schwenken"), tr("pp.feld.schwenken.tooltip")),
        "schwenken_aus": (tr("pp.feld.schwenken_aus"), tr("pp.feld.schwenken_aus.tooltip")),
        "tcpm_ein": (tr("pp.feld.tcpm_ein"), tr("pp.feld.tcpm_ein.tooltip")),
        "tcpm_aus": (tr("pp.feld.tcpm_aus"), tr("pp.feld.tcpm_aus.tooltip")),
        "bohren": (tr("pp.feld.bohren"), tr("pp.feld.bohren.tooltip")),
        "bohren_verweilen": (
            tr("pp.feld.bohren_verweilen"),
            tr("pp.feld.bohren_verweilen.tooltip"),
        ),
        "tiefbohren": (tr("pp.feld.tiefbohren"), tr("pp.feld.tiefbohren.tooltip")),
        "spaenebrechen": (tr("pp.feld.spaenebrechen"), tr("pp.feld.spaenebrechen.tooltip")),
        "reiben": (tr("pp.feld.reiben"), tr("pp.feld.reiben.tooltip")),
        "gewinde": (tr("pp.feld.gewinde"), tr("pp.feld.gewinde.tooltip")),
        "gewinde_vorher": (tr("pp.feld.gewinde_vorher"), tr("pp.feld.gewinde_vorher.tooltip")),
        "gewinde_ausgleich": (
            tr("pp.feld.gewinde_ausgleich"),
            tr("pp.feld.gewinde_ausgleich.tooltip"),
        ),
    }.get(feld, (feld, ""))


def haken_text(feld):
    """(Name, Erklärung) eines Hakens fürs Fenster – die Schlüssel wörtlich."""
    return {
        "kommentare": (tr("pp.haken.kommentare"), tr("pp.haken.kommentare.erklaerung")),
        "nur_ascii": (tr("pp.haken.nur_ascii"), tr("pp.haken.nur_ascii.erklaerung")),
        "grossbuchstaben": (
            tr("pp.haken.grossbuchstaben"),
            tr("pp.haken.grossbuchstaben.erklaerung"),
        ),
        "satznummern": (tr("pp.haken.satznummern"), tr("pp.haken.satznummern.erklaerung")),
        "leerzeichen": (tr("pp.haken.leerzeichen"), tr("pp.haken.leerzeichen.erklaerung")),
        "boegen": (tr("pp.haken.boegen"), tr("pp.haken.boegen.erklaerung")),
        "rohteil": (tr("pp.haken.rohteil"), tr("pp.haken.rohteil.erklaerung")),
        "kuehlung": (tr("pp.haken.kuehlung"), tr("pp.haken.kuehlung.erklaerung")),
        "wechselpunkt": (tr("pp.haken.wechselpunkt"), tr("pp.haken.wechselpunkt.erklaerung")),
        "marken": (tr("pp.haken.marken"), tr("pp.haken.marken.erklaerung")),
        "werkzeugliste": (tr("pp.haken.werkzeugliste"), tr("pp.haken.werkzeugliste.erklaerung")),
        "werkzeug_vorwahl": (
            tr("pp.haken.werkzeug_vorwahl"),
            tr("pp.haken.werkzeug_vorwahl.erklaerung"),
        ),
        "nullpunkt_setzen": (
            tr("pp.haken.nullpunkt_setzen"),
            tr("pp.haken.nullpunkt_setzen.erklaerung"),
        ),
        "hochlauf_warten": (
            tr("pp.haken.hochlauf_warten"),
            tr("pp.haken.hochlauf_warten.erklaerung"),
        ),
        "c_achse": (tr("pp.haken.c_achse"), tr("pp.haken.c_achse.erklaerung")),
        "transmit": (tr("pp.haken.transmit"), tr("pp.haken.transmit.erklaerung")),
        "g93": (tr("pp.haken.g93"), tr("pp.haken.g93.erklaerung")),
        "schwenkzyklus": (tr("pp.haken.schwenkzyklus"), tr("pp.haken.schwenkzyklus.erklaerung")),
        "rohr_ungeschwenkt": (
            tr("pp.haken.rohr_ungeschwenkt"),
            tr("pp.haken.rohr_ungeschwenkt.erklaerung"),
        ),
        "tcpm": (tr("pp.haken.tcpm"), tr("pp.haken.tcpm.erklaerung")),
        "bohrzyklen": (tr("pp.haken.bohrzyklen"), tr("pp.haken.bohrzyklen.erklaerung")),
        "gewinde_synchron": (
            tr("pp.haken.gewinde_synchron"),
            tr("pp.haken.gewinde_synchron.erklaerung"),
        ),
        "spindel_achse": (tr("pp.haken.spindel_achse"), tr("pp.haken.spindel_achse.erklaerung")),
        "spindel_m20": (tr("pp.haken.spindel_m20"), tr("pp.haken.spindel_m20.erklaerung")),
    }.get(feld, (feld, ""))


def glaetten_text(steuerung_kennung, kennung):
    """(Name, Erklärung) eines Befehls zum Glätten der Steuerung – die Schlüssel wörtlich."""
    texte = {
        ("linuxcnc", "g64"): (
            tr("pp.glaetten.linuxcnc.g64"),
            tr("pp.glaetten.linuxcnc.g64.erklaerung"),
        ),
        ("siemens", "g64"): (
            tr("pp.glaetten.siemens.g64"),
            tr("pp.glaetten.siemens.g64.erklaerung"),
        ),
        ("siemens", "g642"): (
            tr("pp.glaetten.siemens.g642"),
            tr("pp.glaetten.siemens.g642.erklaerung"),
        ),
        ("siemens", "ctol"): (
            tr("pp.glaetten.siemens.ctol"),
            tr("pp.glaetten.siemens.ctol.erklaerung"),
        ),
        ("siemens", "soft"): (
            tr("pp.glaetten.siemens.soft"),
            tr("pp.glaetten.siemens.soft.erklaerung"),
        ),
        ("siemens", "compcad"): (
            tr("pp.glaetten.siemens.compcad"),
            tr("pp.glaetten.siemens.compcad.erklaerung"),
        ),
        ("siemens", "cycle832"): (
            tr("pp.glaetten.siemens.cycle832"),
            tr("pp.glaetten.siemens.cycle832.erklaerung"),
        ),
        ("fanuc", "g08"): (tr("pp.glaetten.fanuc.g08"), tr("pp.glaetten.fanuc.g08.erklaerung")),
        ("fanuc", "g051"): (tr("pp.glaetten.fanuc.g051"), tr("pp.glaetten.fanuc.g051.erklaerung")),
        ("haas", "g187"): (tr("pp.glaetten.haas.g187"), tr("pp.glaetten.haas.g187.erklaerung")),
        ("mach", "g64"): (tr("pp.glaetten.mach.g64"), tr("pp.glaetten.mach.g64.erklaerung")),
    }.get(("siemens" if steuerung_kennung in SIEMENS else steuerung_kennung, kennung))
    if texte is None and kennung == "zyklus32":
        # Heidenhain: derselbe Zyklus bei jeder Klartext-Steuerung (iTNC 530, TNC 640 …).
        texte = (
            tr("pp.glaetten.heidenhain.zyklus32"),
            tr("pp.glaetten.heidenhain.zyklus32.erklaerung"),
        )
    return texte or (kennung, "")


def steuerung(kennung, aenderungen=None):
    """Die Steuerung mit dieser Kennung (sonst die Vorgabe), mit den Änderungen `aenderungen`
    des Benutzers: {Befehl: Text, Haken: bool, "toleranz": mm, "glaetten": [Kennung]} – was
    nicht passt, zählt nicht."""
    s = STEUERUNGEN.get(kennung) or STEUERUNGEN[VORGABE]
    return s.ersetzt(**gueltige_aenderungen(aenderungen)) if aenderungen else s


def gueltige_aenderungen(aenderungen):
    """Die Änderungen, die zu einer Steuerung passen (steuerung())."""
    werte = {}
    for feld, wert in (aenderungen or {}).items():
        passt = (feld in BEFEHLSFELDER and isinstance(wert, str)) or (
            feld in HAKEN and isinstance(wert, bool)
        )
        if passt:
            werte[feld] = wert
        elif feld == "toleranz" and isinstance(wert, (int, float)) and not isinstance(wert, bool):
            werte[feld] = min(max(float(wert), TOLERANZ_BEREICH[0]), TOLERANZ_BEREICH[1])
        elif feld == "glaetten" and isinstance(wert, (list, tuple)):
            werte[feld] = tuple(str(k) for k in wert)
    return werte


def _zahl(wert, stellen=STELLEN):
    text = f"{wert:.{stellen}f}"
    return "0." + "0" * stellen if text.startswith("-") and float(text) == 0.0 else text


ASCII_ERSATZ = (
    ("ä", "ae"),
    ("ö", "oe"),
    ("ü", "ue"),
    ("Ä", "Ae"),
    ("Ö", "Oe"),
    ("Ü", "Ue"),
    ("ß", "ss"),
    ("Ø", "D"),
    ("ø", "D"),
    ("–", "-"),
    ("—", "-"),
    ("·", "-"),
    ("×", "x"),
    ("°", " Grad"),
    ("„", '"'),
    ("“", '"'),
    ("”", '"'),
    ("‚", "'"),
    ("‘", "'"),
    ("’", "'"),
    ("…", "..."),
    ("−", "-"),
    ("≈", "~"),
    ("µ", "u"),
    ("±", "+-"),
    ("\u00a0", " "),
    ("\u202f", " "),
)


def ascii_text(text):
    """Der Text nur mit ASCII-Zeichen – Umlaute und Zeichen wie Ø, –, · ersetzt, der Rest „?“."""
    for alt, neu in ASCII_ERSATZ:
        text = text.replace(alt, neu)
    return text.encode("ascii", "replace").decode("ascii")


def _kommentar(s, text):
    text = text.replace("(", "[").replace(")", "]")
    if s.nur_ascii:
        text = ascii_text(text)
    if s.grossbuchstaben:
        text = text.upper()
    return f"; {text}" if s.kommentar.strip() == ";" else f"({text})"


def _werkzeugname(name, nummer):
    """Der Name des Werkzeugs für {werkzeug} im Wechselbefehl: ASCII, ohne Anführungszeichen –
    ohne Namen „T“ und die Nummer."""
    name = ascii_text(str(name or "")).replace('"', "").strip()
    return name or f"T{int(nummer or 0)}"


def _fuellen(vorlage, **werte):
    """Ein Befehl mit seinen Platzhaltern – {t:02d} geht nur mit Zahlen."""
    if not vorlage:
        return ""
    try:
        return vorlage.format(**werte)
    except (KeyError, ValueError, IndexError):
        return vorlage


def _zeilen(text):
    return [z.rstrip() for z in (text or "").split("\n") if z.strip()]


def _messen_saetze(s, gemessen, info, nummer=1, korrigiert=None, abschnitte=()):
    """Die Sätze, mit denen der Taster das Merkmal misst (Steuerung.messen_*): Taster einwechseln,
    einschalten, der Zyklus, ausschalten – [] ohne Merkmal, Taster oder Zyklus für die Art (dann
    hält der Messstopp wie bisher)."""
    if not gemessen or not s.taster.strip() or info.drehmaschine:
        return []
    m, toleranz = gemessen
    if not m.zyklus_moeglich:
        return []  # die schräge Nut: Halt zum Messen von Hand (der Satz sagt quer, wie schräg)
    vorlage = getattr(s, f"messen_{m.art}", "")
    if korrigiert and getattr(s, f"korrigieren_{m.art}", ""):
        vorlage = getattr(s, f"korrigieren_{m.art}")
    if not vorlage:
        return []
    # Der Name des Schlichtwerkzeugs an der Steuerung (Siemens S_TNAME): wie beim Wechsel.
    danach = next((a for a in abschnitte if a.werkzeug == korrigiert), None)
    name_korr = str(korrigiert or "")
    if danach is not None and "{werkzeug}" in s.wechsel_fraesen:
        name_korr = _werkzeugname(danach.name_steuerung or danach.werkzeugname, korrigiert)
    try:
        t = int(s.taster.strip())
    except ValueError:
        return []
    sicher = m.z_oben + 10.0
    ueber = m.z_oben + 5.0  # Zapfen und Welle: darüber, der Zyklus senkt ab
    werte = {
        "t": t,
        "n": nummer,
        "ueber": f"{ueber:.3f}",
        "absenken": f"{m.z_mess - ueber:.3f}",
        "x_vz": f"{m.x:+.3f}",
        "y_vz": f"{m.y:+.3f}",
        "z_vz": f"{m.z_mess:+.3f}",
        "lx_vz": f"{m.laenge_x:+.3f}",
        "ly_vz": f"{m.laenge_y:+.3f}",
        "d_vz": f"{m.durchmesser:+.3f}",
        "sicher_vz": f"{sicher:+.3f}",
        "lx_max": f"{m.laenge_x + toleranz:+.3f}",
        "lx_min": f"{m.laenge_x - toleranz:+.3f}",
        "ly_max": f"{m.laenge_y + toleranz:+.3f}",
        "ly_min": f"{m.laenge_y - toleranz:+.3f}",
        "d_max": f"{m.durchmesser + toleranz:+.3f}",
        "d_min": f"{m.durchmesser - toleranz:+.3f}",
        "lx_max_k": f"{m.laenge_x + KORR_GRENZE:+.3f}",
        "lx_min_k": f"{m.laenge_x - KORR_GRENZE:+.3f}",
        "ly_max_k": f"{m.laenge_y + KORR_GRENZE:+.3f}",
        "ly_min_k": f"{m.laenge_y - KORR_GRENZE:+.3f}",
        "d_max_k": f"{m.durchmesser + KORR_GRENZE:+.3f}",
        "d_min_k": f"{m.durchmesser - KORR_GRENZE:+.3f}",
        "b_vz": f"{m.breite:+.3f}",
        "b_max": f"{m.breite + toleranz:+.3f}",
        "b_min": f"{m.breite - toleranz:+.3f}",
        "b_max_k": f"{m.breite + KORR_GRENZE:+.3f}",
        "b_min_k": f"{m.breite - KORR_GRENZE:+.3f}",
        "b": f"{m.breite:.3f}",
        "achse": m.achse or "",
        "achse_nr": 2 if m.achse == "Y" else 1,
        "x": f"{m.x:.3f}",
        "y": f"{m.y:.3f}",
        "z": f"{m.z_mess:.3f}",
        "lx": f"{m.laenge_x:.3f}",
        "ly": f"{m.laenge_y:.3f}",
        "d": f"{m.durchmesser:.3f}",
        "tol": f"{toleranz:.3f}",
        "oben": f"{m.z_oben:.3f}",
        "sicher": f"{sicher:.3f}",
        "t_korr": int(korrigiert or 0),
        "name_korr": name_korr,
    }
    saetze = []
    for befehl in (s.vor_wechsel, s.wechsel_fraesen, s.nach_wechsel):
        saetze.extend(_zeilen(_fuellen(befehl, t=t, werkzeug=str(t))))
    for befehl in (s.taster_ein, vorlage, s.taster_aus):
        saetze.extend(_zeilen(_fuellen(befehl, **werte)))
    return saetze


_NULLPUNKT = re.compile(r"G5([4-9])|G59\.([1-9])|G54\.1\s*P(\d+)")


def rohr_unter_transformation(s):
    """Schreibt die Steuerung `s` das Rohr im Futter auf dem Rundtisch („C, A −90°“) unter ihrer
    5-Achs-Transformation – ungeschwenkt eingerichtet? Nur, wo sie es kann
    (Steuerung.rohr_transformation, mit Befehlen ein und aus), mit dem Haken „Rohr ungeschwenkt
    einrichten“ (Steuerung.rohr_ungeschwenkt, vorbelegt an)."""
    return bool(s.rohr_transformation and s.rohr_ungeschwenkt and s.tcpm_ein and s.tcpm_aus)


def transformation_name(s):
    """Der Befehl der 5-Achs-Transformation für einen Satz: „TRAORI“, „M128“, „FUNCTION TCPM“."""
    worte = s.tcpm_ein.strip().split("\n")[0].split("(")[0].split()
    if not worte:
        return ""
    return " ".join(worte[:2]) if worte[0] == "FUNCTION" and len(worte) > 1 else worte[0]


def _unter_transformation(abschnitte, s):
    """Schreibt das Programm die Abschnitte in geschwenkter Lage unter der 5-Achs-Transformation
    der Steuerung `s` – ungeschwenkt eingerichtet, alle Bearbeitungen von G54 an der Stirn der
    Stange? Nur mit rohr_unter_transformation, einer Bearbeitung in geschwenkter Lage
    (Abschnitt.lage_op), ohne Ebene (3+2) im selben Programm (deren Bezugspunkt zählt vom
    Nullpunkt des Jobs) und wenn jede sich so schreiben lässt (kein Bohrzyklus, etwas zu fahren).
    Kam eine nicht ins Programm (ohne Maschine, außer Reichweite), zählen die übrigen trotzdem von
    der Stirn der Stange – wie Einrichtblatt und Prüffenster (rohr_unter_transformation_im_job)
    es sagen, die ohne Maschine entscheiden. Fand der Zweifler am 2026-11-27: Sie fragten nur die
    Steuerung, das Programm fiel mit einer Ebene im selben Programm auf „nach dem Schwenken“
    zurück – eingerichtet nach dem Einrichtblatt, hätte es von einem falschen G54 gezählt."""
    kandidaten = [a for a in abschnitte if a.lage_op]
    lage = [a for a in kandidaten if a.fest is not None and a.befehle]
    return bool(
        rohr_unter_transformation(s)
        and kandidaten
        and not any(a.aus_ebene or a.schwenkung is not None for a in abschnitte)
        and not any(a.lage_grund for a in kandidaten)
        and all(a.lage_zyklus is not None for a in lage)
    )


def rohr_unter_transformation_im_job(job, s):
    """Schreibt das Programm den Job (seine Aufspannung, mit ihren Ebenen) mit der Steuerung `s`
    unter der 5-Achs-Transformation (_unter_transformation)? Dieselbe Entscheidung, ohne Maschine
    und ohne die Bahnen umzurechnen – für Einrichtblatt und Prüffenster, damit sie vom selben
    Nullpunkt zählen wie das Programm."""
    from . import reichweite as rw

    if not rohr_unter_transformation(s):
        return False
    grund = rw.grundjob_von(job) or job

    def aktiv(j):
        return [
            op
            for op in operationen_von(j)
            if getattr(op, "Active", True) and getattr(op, "Path", None) is not None
        ]

    if any(sw.ist_ebene(t) and aktiv(t) for t in sw.aufspannung_der_reihe_nach(grund)):
        return False
    kandidaten = [op for op in aktiv(grund) if _lage_op(op, sw.ist_ebene(grund))]
    if not kandidaten:
        return False
    for op in kandidaten:
        grund_op, faehrt = sw.lage_trafo_grund(list(op.Path.Commands))
        if grund_op or not faehrt:
            return False
    return True


def _lage_im_zyklus(abschnitte, s, hinweise, info):
    """(Abschnitte, Versatz (dx, dy, dz)): Unter der 5-Achs-Transformation
    (rohr_unter_transformation) die Abschnitte in geschwenkter Lage mit ihren Sätzen darunter
    (Abschnitt.lage_zyklus) und dem Nullpunkt des Jobs (G54 statt G55 für „nach dem Schwenken“);
    die übrigen Bearbeitungen des Jobs zählen dann ebenso von der Stirn der Stange
    (Abschnitt.stirn_oben, um den Versatz verschoben). Ohne bleibt alles und ein Hinweis sagt,
    dass der Nullpunkt erst nach dem Schwenken eingerichtet wird. Mit einer Ebene (3+2) im selben
    Programm bleibt es ebenso: Deren Bezugspunkt zählt vom Nullpunkt des Jobs."""
    lage = [a for a in abschnitte if a.fest is not None and a.befehle]
    if not lage and not any(a.lage_op for a in abschnitte):
        return abschnitte, OHNE_VERSATZ
    mit = rohr_unter_transformation(s)
    grund = next((a.lage_grund for a in abschnitte if a.lage_op and a.lage_grund), "")
    if not grund and any(a.aus_ebene or a.schwenkung is not None for a in abschnitte):
        grund = tr("pp.hinweis.lage_ebene")
    if not _unter_transformation(abschnitte, s):
        if not lage:  # nichts davon im Programm: wie bisher, ohne Hinweis
            return abschnitte, OHNE_VERSATZ
        umgekehrt = set(getattr(info, "umgekehrt", ()) or ())
        schwenk = fest_text(lage[0].fest.rund, umgekehrt)
        hinweis = tr("pp.hinweis.lage_ohne_zyklus", steuerung=s.name, schwenk=schwenk)
        if s.rohr_transformation and s.tcpm_ein and not s.rohr_ungeschwenkt:
            hinweis = f"{hinweis} {tr('pp.hinweis.lage_haken')}"
        if mit and grund:
            hinweis = f"{hinweis} {grund}"
        if hinweis not in hinweise:
            hinweise.append(hinweis)
        return abschnitte, OHNE_VERSATZ
    neu, versatz = [], OHNE_VERSATZ
    for a in abschnitte:
        weg = tuple(-float(w) for w in a.stirn_oben) if a.stirn_oben else OHNE_VERSATZ
        if a.lage_zyklus is not None:
            befehle, schwenkung, nullpunkte = a.lage_zyklus
            # Zurück (hoch, über C, A auf 0) wie ohne Transformation – mit der Schwenkung, die
            # ungeschwenkt von der Stirn der Stange zählt (programm, fest_stand).
            a = dataclasses.replace(
                a,
                befehle=list(befehle),
                schwenkung=None,
                fest=schwenkung,
                nullpunkte=nullpunkte,
                unter_trafo=True,
            )
        elif any(weg):
            a = dataclasses.replace(a, befehle=sw.verschoben(a.befehle, weg))
        if any(weg):
            versatz = weg
        neu.append(a)
    return neu, versatz


OHNE_VERSATZ = (0.0, 0.0, 0.0)


def _merkmal_verschoben(gemessen, versatz):
    """(messen.Merkmal, Toleranz) um `versatz` (dx, dy, dz) verschoben – die Messsätze zählen vom
    selben Nullpunkt wie die Bahn (an der 4. Achse Z vom Mantel oben)."""
    if not gemessen or not any(versatz):
        return gemessen
    m, toleranz = gemessen
    dx, dy, dz = (float(w) for w in versatz)
    m = dataclasses.replace(
        m,
        x=m.x + dx,
        y=m.y + dy,
        z_oben=m.z_oben + dz,
        z_unten=m.z_unten + dz,
        z_mess=m.z_mess + dz,
    )
    return m, toleranz


def vierte_achse(info):
    """Schreibt das Programm für eine Fräse mit 4. Achse – genau eine Rundachse, A oder B? Dort
    zählt Z einer Stange quer zu Z vom Mantel oben (Abschnitt.mantel); an der Drehmaschine (C),
    den 5-Achs-Maschinen und ohne Maschine bleibt Z auf der Achse. Wie
    reichweite.Pruefung.vierte_achse mit der Kette."""
    return bool(
        info is not None and not info.drehmaschine and set(info.rundachsen) in ({"A"}, {"B"})
    )


def nullpunkt_nummer(register):
    """Die Nummer des Nullpunkts, wie der Job ihn nennt (FreeCADs Fixtures): G54 … G59 → 1 … 6,
    G59.1 … G59.9 und G54.1 P1 … → 7 …; None, wenn es keiner ist."""
    m = _NULLPUNKT.fullmatch(str(register).strip().upper())
    if m is None:
        return None
    if m.group(1):
        return int(m.group(1)) - 3
    weiter = int(m.group(2) or m.group(3))
    return 6 + weiter if weiter > 0 else None


def nullpunkt_befehl(s, register):
    """Die Zeilen, mit denen die Steuerung `s` den Nullpunkt `register` (wie der Job ihn nennt)
    anwählt – leer, wenn sie dafür keinen Befehl hat."""
    nr = nullpunkt_nummer(register)
    if nr is None:
        return []
    vorlage = s.nullpunkt if nr <= s.nullpunkt_grund else s.nullpunkt_weitere
    g = f"G5{nr + 3}" if nr <= 6 else ""
    return _zeilen(_fuellen(vorlage, g=g, nr=nr, e=nr - 6, nn=f"{nr:02d}"))


def _adresse(s, buchstabe, info):
    """Wie die Adresse im Programm heißt: die Rundachse mit dem NC-Namen der Maschine, wenn
    die Steuerung ihn nimmt (Siemens), sonst ihr Buchstabe."""
    if buchstabe in ROTATION and not s.nur_buchstabe:
        return info.rundachsen.get(buchstabe, buchstabe)
    return buchstabe


_MIT_NUMMER = {}  # Adresse → endet sie mit einer Ziffer? – je Wort gefragt, Hunderttausende Mal


def _wort(s, adresse, zahl):
    """„X12.000“ – bei Siemens eine Adresse mit Nummer mit „=“: „C4=90.000“. F nur so lang, wie die
    Steuerung es liest (_f_lesbar)."""
    if adresse == "F" and s.f_ziffern:
        zahl = _f_lesbar(zahl, s.f_ziffern)
    if s.gleich_bei_nummer:
        mit_nummer = _MIT_NUMMER.get(adresse)
        if mit_nummer is None:
            mit_nummer = _MIT_NUMMER[adresse] = re.search(r"\d$", adresse) is not None
        if mit_nummer:
            return f"{adresse}={zahl}"
    return f"{adresse}{zahl}"


def _f_lesbar(zahl, ziffern):
    """The F `zahl` („1736.36364“) with at most `ziffern` digits: fewer decimals, never less than
    STELLEN („1736.3636“), and at most the largest number that fits („99999.999“). Under G93 that is
    a block of 0.6 ms – a shorter one then takes a little longer than the path asks for."""
    if len(zahl) <= ziffern + 1:  # with the decimal point
        return zahl
    from . import programm_pruefen as prp

    wert = min(float(zahl), prp.f_groesstes(ziffern))
    ganz = len(zahl.partition(".")[0])
    text = _zahl(wert, max(STELLEN, ziffern - ganz))
    # Rounded up by one digit („9999.99999“): one decimal less.
    return text if len(text) <= ziffern + 1 else _zahl(wert, max(STELLEN, ziffern - ganz - 1))


def _rohteil_befehl(s, info, rohteil, abschnitte):
    """Das Rohteil für die Simulation der Steuerung (Steuerung.rohteil_fraesen/_drehen) aus
    `rohteil` ((x, y, z) unten, (x, y, z) oben – der Quader um das Rohteil des Jobs). An der
    Drehmaschine die Stange längs Z (rund in X und Y, sonst keins); an einer Fräse mit Bahnen
    um eine Rundachse keins – die Stange dort ist kein Quader."""
    (x0, y0, z0), (x1, y1, z1) = rohteil
    if info.drehmaschine:
        if not s.rohteil_drehen or abs((x1 - x0) - (y1 - y0)) > 0.01:
            return ""
        werte = {"z0": z1, "z1": z0, "zb": z0, "d": x1 - x0}
        return _fuellen(s.rohteil_drehen, **{k: _zahl(v) for k, v in werte.items()})
    if not s.rohteil_fraesen:
        return ""
    for abschnitt in abschnitte:
        if any(set(_befehl(b)[1]) & set(ROTATION) for b in abschnitt.befehle):
            return ""
    werte = {"z0": z1, "z1": z0, "zb": z0, "x0": x0, "y0": y0, "x1": x1, "y1": y1}
    return _fuellen(s.rohteil_fraesen, **{k: _zahl(v) for k, v in werte.items()})


def _modulo_wort(s, adresse, wert, davor, stellen=STELLEN):
    """„C4=ACN(270.000)“ – eine Moduloachse: die Position im Bereich 0 … unter 360°, die Vorlage
    nach der Drehrichtung der Bahn (`davor`: der fortlaufende Winkel davor; ohne: ab Null)."""
    zahl = _modulo_zahl(wert, stellen)
    vorlage = (
        s.rundachse_minus if wert < (davor if davor is not None else 0.0) else s.rundachse_plus
    )
    return f"{adresse}={_fuellen(vorlage, wert=zahl)}"


def _modulo_zahl(wert, stellen=STELLEN):
    """Die Position einer Moduloachse, wie sie im Programm steht: 0 … unter 360°."""
    zahl = _zahl(wert % 360.0, stellen)
    return _zahl(0.0, stellen) if float(zahl) >= 360.0 else zahl  # gerundet genau eine Umdrehung: 0


def _rund_umdrehen(abschnitt, info):
    """Die Rundachsen, deren Werte das Programm in diesem Abschnitt mit dem anderen Vorzeichen
    schreibt: eine Rundum-Bahn nach _c_umdrehen; sonst die Rundachsen, die an der Maschine gegen
    ihr Gelenk zählen (Maschineninfo.umgekehrt). Ohne Maschine die Ebene einer Tisch/Tisch-A/C
    (schwenken.rundachsen_ohne_maschine dreht das Werkstück mit +A, +C rechtsherum – nach
    DIN 66217 andersherum)."""
    if abschnitt.drehsinn:
        buchstabe = _c_umdrehen(abschnitt, info)
        # In geschwenkter Lage zählen die festen Rundachsen wie an der Maschine (wie 3+2 ohne
        # Zyklus): A der Tisch/Tisch gegen das Gelenk.
        fest = set(getattr(abschnitt.fest, "rund", {}) or {}) & set(info.umgekehrt)
        return ({buchstabe} if buchstabe else set()) | fest
    if info.rundachsen:
        return set(info.umgekehrt)
    schwenkung = abschnitt.schwenkung
    if schwenkung is not None and set(schwenkung.rund) == {"A", "C"}:
        return {"A", "C"}
    return set()


# The first line of every all-round path (vierachs_bahn.befehle).
RUNDUM_SATZ = re.compile(r"4-Achs rundum: (\w+) dreht das Teil, Radius in (\w+), Vorschub G93")


def _rundum_satz(s, info, achse, radial):
    """The first line of an all-round path as this program is written, not as the path in the job:
    X as a diameter on a lathe (B04), F in mm/min where the control has no G93 (S5)."""
    vorschub = "G93" if s.g93 else "mm/min"
    if radial == "X" and info.drehmaschine and info.x_durchmesser:
        return tr("pp.kommentar.rundum_durchmesser", achse=achse, vorschub=vorschub)
    return tr("pp.kommentar.rundum", achse=achse, radial=radial, vorschub=vorschub)


# How far the angle may count on over the operations where the largest number the control reads is
# not on record (Steuerung.zahl_max 0) – a cautious guess, without it the angle grew without end.
WEITERZAEHLEN_MAX = 99999.999


def _weiterzaehlen(befehle, buchstabe, davor, zahl_max=0.0):
    """Lets the angles of an all-round operation go on from where the rotary axis stands (`davor`),
    shifted by whole turns, in place: every path counts from about 0, but the operation before may
    have ended at C 44824 – „G0 C0“ then turned 124 revolutions back in rapid (F6). Only once the
    axis has gone more than one turn: an axis with stops (±360°) keeps its angles. Not for a modulo
    axis – there the program says the position and the direction (_modulo_wort).

    At most up to the largest number the control reads (`zahl_max`; 0, not on record:
    WEITERZAEHLEN_MAX): then the axis turns back only as far as this operation needs. An operation
    that goes beyond on its own keeps its angles."""
    winkel = [float(werte[buchstabe]) for _name, werte in befehle if buchstabe in werte]
    if not winkel or davor is None or abs(davor) <= 360.0:
        return
    runden = round((davor - winkel[0]) / 360.0)
    grenze = zahl_max or WEITERZAEHLEN_MAX
    tiefste = math.ceil((-grenze - min(winkel)) / 360.0)
    hoechste = math.floor((grenze - max(winkel)) / 360.0)
    runden = min(max(runden, tiefste), hoechste) if tiefste <= hoechste else 0
    if runden:
        for _name, werte in befehle:
            if buchstabe in werte:
                werte[buchstabe] = float(werte[buchstabe]) + 360.0 * runden


def _c_umdrehen(abschnitt, info):
    """Die Rundachse einer Rundum-Operation, deren Werte das Programm umdreht – sonst "".

    Die Bahn trägt −Drehsinn · φ (vierachs_bahn.befehle) – so zeigt FreeCAD sie richtig um das
    Teil: Es dreht bei +C das Teil rechtsherum. Nach DIN 66217 beschreibt +C aber, wie sich das
    Werkzeug um das Werkstück dreht; das Werkstück dreht dabei andersherum – an der Drehmaschine,
    von vorn auf das Futter geschaut, im Uhrzeigersinn (Manuel, 2026-10-05: „wenn ich vom Werkzeug
    aus auf die Spindel schaue, erhöht sich die Gradzahl, wenn ich das Futter rechtsrum drehe“;
    „die Werkzeugwege waren komplett fein – das Einzige, was du anpassen musst, ist der
    Postprozessor“). Nach DIN schreibt das Programm also C = φ: umgedreht, wo die Bahn mit
    Drehsinn +1 gerechnet ist. Ohne den Haken „dreht nach DIN 66217“ zählt die Maschine wie
    FreeCAD: C = −φ."""
    if not abschnitt.drehsinn:
        return ""
    buchstabe, drehsinn = abschnitt.drehsinn
    soll = -1 if info.nach_din.get(buchstabe, True) else 1  # der Drehsinn, der C = Programm gibt
    return buchstabe if drehsinn != soll else ""


KOMP = bn.KOMP  # die Notizen der Kontur mit Radiuskorrektur (kontur_bahn._korrektur)
ROHZEILE = "ROH "  # ein Kommentar, den der Postprozessor als Zeile schreibt (_mit_korrektur)
BEWEGT = ("G1", "G01", "G2", "G02", "G3", "G03")


def _komp_werte(name):
    """{Buchstabe: Zahl} und die Wörter einer Notiz „(KOMP X1 Y2 I3 J4 G2)“."""
    werte, woerter = {}, []
    for wort in name.strip("()").split()[1:]:
        if wort[0] in "XYIJ":
            werte[wort[0]] = float(wort[1:])
        else:
            woerter.append(wort)  # ANFANG, ENDE, G41, G42, G2, G3
    return werte, woerter


def _mit_korrektur(befehle, s, abschnitt, info, hinweise):
    """Der Schlichtkreis einer Kontur mit Radiuskorrektur (Notizen „(KOMP …)“): mit den Befehlen
    der Steuerung (korrektur_links/-rechts/-aus) als Kontur des Teils – das Einfahren entfällt,
    G41/G42 und die Fahrt auf den ersten Konturpunkt (die Steuerung kommt dabei auf den Anfang der
    Mitte), die Kontur, G40 und die Fahrt auf das Ende des Ausfahrens. Ohne Befehle (GRBL,
    Heidenhain), an der Drehmaschine oder wenn der Kreis nicht aufgeht: die Mittelpunktbahn, wie
    sie ist – nur ohne die Notizen."""
    if not any(n.startswith(KOMP) for n, _p in befehle):
        return befehle
    kann = (
        s.korrektur_links
        and s.korrektur_rechts
        and s.korrektur_aus
        and s.dialekt in ("gcode", "klartext")
    ) and not info.drehmaschine
    ergebnis, i = [], 0
    while i < len(befehle):
        name, parameter = befehle[i]
        if name.startswith(KOMP + "ANFANG"):
            kreis, weiter = _korrektur_kreis(befehle, i, s, abschnitt) if kann else (None, None)
            if kreis is not None:
                ergebnis.extend(kreis)
                i = weiter
                continue
            if kann:
                hinweis = tr("pp.hinweis.korrektur", operation=abschnitt.name)
                if hinweis not in hinweise:
                    hinweise.append(hinweis)
        if not name.startswith(KOMP):
            ergebnis.append((name, parameter))
        i += 1
    return ergebnis


def _namen(abschnitt):
    return [b[0] if isinstance(b, tuple) else b.Name for b in abschnitt.befehle]


def _faehrt_korrigiert(abschnitt, s, info):
    """Do all finishing passes of this operation come out with G41/G42 in the program?"""
    if not bn.mit_radiuskorrektur(_namen(abschnitt)):
        return False
    befehle = [_befehl(b) for b in abschnitt.befehle]
    aus = f"({ROHZEILE}{_fuellen(s.korrektur_aus, t=int(abschnitt.werkzeug or 0))})"
    kreise = sum(n.startswith(bn.KOMP_ANFANG) for n, _p in befehle)
    neu = _mit_korrektur(befehle, s, abschnitt, info, [])
    return sum(n == aus for n, _p in neu) == kreise


def _korrektur_grund(abschnitte, i, t, s, info):
    """Why the probing cycle in operation `i` must not correct tool `t` although the job asks for
    it ("" if it may): the cut before and the one after as they stand in this program – the tool
    or the tick at the contour may have changed since the job was made (messstopp
    .korrektur_grund)."""

    def schnitt(abschnitt):
        return abschnitt.name, abschnitt.werkzeug, _faehrt_korrigiert(abschnitt, s, info)

    def schneidet(abschnitt):
        namen_ = _namen(abschnitt)
        return bool(abschnitt.werkzeug and namen_) and ms.KOMMENTAR not in namen_

    davor = next((a for a in reversed(abschnitte[:i]) if schneidet(a)), None)
    danach = [a for a in abschnitte[i + 1 :] if a.werkzeug == t and schneidet(a)]
    mit = next((a for a in danach if _faehrt_korrigiert(a, s, info)), None)
    return ms.korrektur_grund(
        None if davor is None else schnitt(davor), None if mit is None else (mit.name, t, True)
    )


def _korrektur_kreis(befehle, i, s, abschnitt):
    """([Befehle], nächste Stelle) für den Kreis ab der Notiz „KOMP ANFANG“ an Stelle `i` – (None,
    None), wenn er nicht aufgeht (ein Satz ohne Konturpunkt, kein Ende)."""
    werte, woerter = _komp_werte(befehle[i][0])
    seite = woerter[1] if len(woerter) > 1 else ""
    vorlage = {"G41": s.korrektur_links, "G42": s.korrektur_rechts}.get(seite)
    if not vorlage or "X" not in werte or "Y" not in werte:
        return None, None
    t = int(abschnitt.werkzeug or 0)
    ein = (f"({ROHZEILE}{_fuellen(vorlage, t=t)})", {})
    aus = (f"({ROHZEILE}{_fuellen(s.korrektur_aus, t=t)})", {})
    erster = (werte["X"], werte["Y"])
    neu, ziel, vorige, z, f = [], None, None, None, None
    j = i + 1
    while j < len(befehle):
        name, parameter = befehle[j]
        gross = name.upper()
        if name.startswith(KOMP + "ENDE"):
            if vorige is None:
                return None, None
            ende, _w = _komp_werte(name)
            neu += [aus, ("G1", {"X": ende["X"], "Y": ende["Y"], "Z": z, "F": f})]
            j += 1
            while j < len(befehle) and befehle[j][0].upper() in BEWEGT:
                j += 1  # das Ausfahren der Mitte entfällt
            return neu, j
        if name.startswith(KOMP):
            ziel = _komp_werte(name)
            j += 1
            continue
        if gross in BEWEGT:
            z = parameter.get("Z", z)
            f = parameter.get("F", f)
            if ziel is None:
                if vorige is not None:
                    return None, None  # ein Satz der Kontur ohne Konturpunkt
                j += 1  # das Einfahren der Mitte entfällt
                continue
            if vorige is None:
                neu += [ein, ("G1", {"X": erster[0], "Y": erster[1], "Z": z, "F": f})]
                vorige = erster
            (ziel_werte, ziel_woerter), ziel = ziel, None
            punkt = (ziel_werte["X"], ziel_werte["Y"])
            if math.hypot(punkt[0] - vorige[0], punkt[1] - vorige[1]) < 1e-4:
                j += 1  # der Bogen um eine Außenecke: auf der Kontur ein Punkt
                continue
            satz = {"X": punkt[0], "Y": punkt[1], "Z": z, "F": f}
            bogen = next((w for w in ziel_woerter if w in ("G2", "G3")), None)
            if bogen is not None and "I" in ziel_werte:
                satz["I"] = ziel_werte["I"] - vorige[0]
                satz["J"] = ziel_werte["J"] - vorige[1]
                neu.append((bogen, satz))
            else:
                neu.append(("G1", satz))
            vorige = punkt
            j += 1
            continue
        if vorige is not None or gross in ("G0", "G00"):
            return None, None  # etwas anderes mitten im Kreis
        neu.append((name, parameter))
        j += 1
    return None, None


def _hobelbahn(befehle_):
    """Trägt die Bahn Winkel einer Klinge (Dichtnut hobeln, „(SPINDEL …)“)? Path.Command oder
    (Name, {…})."""
    return any(
        (b[0] if isinstance(b, tuple) else b.Name).startswith("(" + SPINDEL_NOTIZ) for b in befehle_
    )


def _werkzeug_hobeln(s, info, abschnitt, hinweise):
    """Wie das Programm beim Hobeln an der Drehmaschine den Werkzeugantrieb stellt:
    {n, achse, vorzeichen, vor, satz} – die Nummer des Antriebs des Werkzeugs (Maschineninfo
    .angetrieben), der Name seiner C-Achse, −1, wenn sie gegen DIN 66217 zählt, und die Befehle
    der Steuerung (werkzeug_winkel_vor, _satz). Ohne bekannten Antrieb: keine Befehle, ein
    Hinweis."""
    n = str(info.angetrieben.get(int(abschnitt.werkzeug or 0), "") or "")
    ergebnis = {
        "n": n,
        "achse": info.antrieb_c.get(n, "") or (f"C{n}" if n else "C"),
        "vorzeichen": 1.0 if info.antrieb_din.get(n, True) else -1.0,
        "vor": s.werkzeug_winkel_vor,
        "satz": s.werkzeug_winkel_satz,
    }
    if not n:
        ergebnis.update(vor="", satz="")
        hinweis = tr("pp.hinweis.hobeln_ohne_antrieb", operation=abschnitt.name, maschine=info.name)
        if hinweis not in hinweise:
            hinweise.append(hinweis)
    return ergebnis


def _antrieb_fehlt(abschnitt, befehle, info):
    """Must the operation stay out of the program because no tool drive is known for its tool? On a
    lathe with a C axis, at the face or around the part: the plain M3 would start the main spindle –
    with the part, which has to stand as C axis – at the speed of the cutter."""
    if not info.drehmaschine or abschnitt.messstopp or abschnitt.drehzahl <= 0:
        return False
    mit_c = any(set(p) & set(ROTATION) for _n, p in befehle) or bool(
        abschnitt.stirn and (info.stirn is not None or "C" in info.rundachsen)
    )
    return mit_c and not info.angetrieben.get(int(abschnitt.werkzeug or 0))


def _antrieb_grund(abschnitt, info):
    """Why the tool of the operation has no known drive, as a sentence for the window and the
    program."""
    t = int(abschnitt.werkzeug or 0)
    if t in info.antrieb_ohne_nummer:
        return tr(
            "pp.hinweis.antrieb_ohne_nummer",
            operation=abschnitt.name,
            t=t,
            maschine=info.name,
            spindel=info.antrieb_ohne_nummer[t],
        )
    return tr("pp.hinweis.ohne_antrieb", operation=abschnitt.name, t=t, maschine=info.name)


def _befehl(eintrag):
    """(Name, {Adresse: Wert}) aus einem Path.Command oder einem Paar."""
    if isinstance(eintrag, tuple):
        return eintrag[0], dict(eintrag[1])
    return eintrag.Name, dict(eintrag.Parameters)


def programm(
    abschnitte, s, info=None, name="", vorschau=None, datei="", rohteil=None, einrichten="",
    nummer=1,
):  # fmt: skip
    """Das Programm (Programm) für die Abschnitte mit der Steuerung `s` und der Maschine
    `info`. `vorschau`: höchstens so viele Bewegungssätze, dann ein Hinweis – fürs Fenster.
    Klartext (Heidenhain): `datei` gibt den Namen im BEGIN/END PGM (wie die Datei, sonst `name`),
    `rohteil` ((xmin, ymin, zmin), (xmax, ymax, zmax)) das BLK FORM. `einrichten`: wie man
    einrichtet (die Aufspannung einer N-Eck-Stange, n_eck.einrichten_text) – als Kommentar im
    Kopf und als Hinweis. `nummer`: die Programmnummer im Kopf (Fanuc „O1234“)."""
    info = info or Maschineninfo()
    s = s.wirksam()  # ohne „Gewindebohren synchron“ die Befehle mit Ausgleichsfutter
    koordinatenstellen = max((a.koordinatenstellen for a in abschnitte), default=STELLEN)
    if koordinatenstellen > STELLEN:
        # Fein geprüfte Bahnen haben nur einen kleinen Vorrat für die Steuerungsglättung.
        s = s.ersetzt(toleranz=min(s.toleranz, 0.0001))
    zeilen, hinweise = [], []
    ohne_antrieb = []  # Programm.ohne_antrieb

    def antrieb_merken(abschnitt):
        t = int(abschnitt.werkzeug or 0)
        eintrag = (t, t in info.antrieb_ohne_nummer)
        if eintrag not in ohne_antrieb:
            ohne_antrieb.append(eintrag)

    # Das Rohr im Futter auf dem Rundtisch: unter der 5-Achs-Transformation ungeschwenkt
    # eingerichtet, wo die Steuerung sie kann (_lage_im_zyklus); an der 4. Achse Z vom Mantel oben
    # (Abschnitt.mantel).
    abschnitte, versatz_zyklus = _lage_im_zyklus(abschnitte, s, hinweise, info)
    versatz = versatz_zyklus
    mantel = next((a.mantel for a in abschnitte if a.mantel is not None), None)
    if mantel is not None and vierte_achse(info):
        versatz = (0.0, 0.0, -float(mantel))
    if rohteil is not None and any(versatz):
        rohteil = tuple(tuple(p + v for p, v in zip(e, versatz, strict=True)) for e in rohteil)
    if s.dialekt == "klartext":
        if info.drehmaschine:
            hinweise.append(tr("pp.hinweis.klartext_drehen"))
        # Klartext immer in ASCII: die TNC nimmt in Kommentaren keine Umlaute (klartext.pruefe).
        s = s.ersetzt(g93=False, satznummern=False, nur_ascii=True)
        fertig = _klartext_fertig(s, name, datei, rohteil, hinweise, koordinatenstellen)
    elif s.dialekt == "mpr":
        s = s.ersetzt(g93=False, satznummern=False, wechselpunkt=False, marken=False)
        fertig = _mpr_fertig(s, name, rohteil, hinweise)
    else:

        def fertig(zeilen_, saetze_):
            return Programm(_ohne_leerzeichen(_nummeriert(zeilen_, s), s), hinweise, saetze_)

    def notiz(text):
        if s.kommentare:
            zeilen.append(_kommentar(s, text))

    kommentar_name = _kommentar(s, name or tr("pp.programm")) if s.kommentare else ""
    kopf = s.kopf_drehmaschine if info.drehmaschine and s.kopf_drehmaschine else s.kopf
    nummer = min(max(1, int(nummer or 1)), s.programmnummer_max or 99999999)
    for zeile in _zeilen(_fuellen(kopf, kommentar_name=kommentar_name, name=name, nummer=nummer)):
        zeilen.append(zeile)
    if info.drehmaschine:
        zeilen.extend(_zeilen(s.kopf_drehen))
        zeilen.extend(_zeilen(s.durchmesser_ein if info.x_durchmesser else s.radius_ein))
    if s.rohteil and rohteil is not None:
        zeilen.extend(_zeilen(_rohteil_befehl(s, info, rohteil, abschnitte)))
    for glaetten in s.glaetten_an():
        befehle_ = _zeilen(
            _fuellen(glaetten.befehl, toleranz=_zahl(s.toleranz, koordinatenstellen))
        )
        zeilen.extend(befehle_)
        if glaetten.option and befehle_:
            hinweise.append(tr("pp.hinweis.option", befehl=befehle_[0]))
    if einrichten:
        notiz(einrichten)
        hinweise.append(einrichten)
    korrigierte = sorted({a.werkzeug for a in abschnitte if _faehrt_korrigiert(a, s, info)})
    if korrigierte:
        # With radius 0 in the tool table G41 drives the centre of the cutter along the contour –
        # half the cutter into the part.
        hinweis = tr("pp.kopf.korrektur", werkzeuge=", ".join(f"T{t}" for t in korrigierte))
        notiz(hinweis)
        hinweise.append(hinweis)
    if not info.name:
        hinweise.append(tr("pp.hinweis.ohne_maschine"))
    hinweise.extend(_ruest_hinweise(abschnitte))
    vergeben = set()
    marken = [markenname(a.name, vergeben) for a in abschnitte] if s.marken else []
    if s.kommentare:
        zeilen.extend(_kopfzeilen(s, abschnitte, marken, info))
    if marken:
        # Zurück an den Anfang: eine Marke, wo die Steuerung Namen kennt, sonst der Name als
        # Kommentar – suchen nach ANFANG (Manuel, 2026-10-25).
        if s.marke and "{n}" not in s.marke:
            zeilen.append(_fuellen(s.marke, marke=MARKE_ANFANG, n=0))
        else:
            notiz(MARKE_ANFANG)
    ebene = "G17"  # die Ebene der Bögen: was der Kopf setzt, danach was die Bahn setzt
    for zeile in zeilen:
        for treffer in _EBENE.finditer(zeile.upper()):
            ebene = "G1" + treffer.group(1)
    werkzeug = None
    eingewechselt = False  # war schon ein Werkzeug drin? (`werkzeug` ist nach einer Messung None)
    messungen = 0  # so oft hat ein Taster gemessen – für eindeutige Sprungmarken (Siemens)
    spindel_an = None  # ("haupt" oder Nummer des Antriebs, Drehzahl, Richtung)
    # Hat das Programm die Kühlung ein- und danach wieder ausgeschaltet? Dann lässt der Schluss
    # sein „Kühlung aus“ weg (wie bei der Spindel: der Zustand zählt, nicht die letzte Zeile).
    kuehlung_ist_aus = False
    c_an = False
    g93 = False
    stand = {}  # Adresse → Wert, wie zuletzt angefahren (für den Vorschub ohne G93)
    # What the last motion block said – address → word – and how many lines there were after it: a
    # block that says the same place again moves nothing (_ohne_bewegung).
    gesagt = {}
    gesagt_bis = -1
    saetze = 0
    gesehen = set()
    auf_r = False  # G99: Bohrzyklen ziehen auf R zurück, sonst (G98) auf die Höhe davor
    gewinde_folge = False  # G84/G74 schon in diesem Zyklus (Fanuc: M29 nur vor dem ersten)
    wechsel_zahl = 0  # so viele Werkzeugwechsel
    # Nur an der Fräse – an der Drehmaschine bohrte CYCLE83 ohne _AXN entlang der falschen Achse.
    # Mit allen Bohrzyklen als Befehl entfallen G80/G98/G99 (Siemens: nur im ISO-Modus); hat nur
    # das Gewinde eine Vorlage (LinuxCNC G33.1), bleiben sie für die anderen.
    zyklen_als_befehl = not info.drehmaschine and all(
        getattr(s, f)
        for f in ("bohren", "bohren_verweilen", "tiefbohren", "spaenebrechen", "reiben")
    )
    geschwenkt = None  # die Schwenkung, in der die Maschine gerade steht
    zyklus = bool(s.schwenkzyklus and s.schwenken)
    laenge_offen = ""  # die Werkzeuglänge – kommt in den ersten Satz nach dem Wechsel mit Z
    nullpunkt_aktiv = None  # der Nullpunkt, den das Programm zuletzt angewählt hat
    fest_stand = None  # die Schwenkung in geschwenkter Lage, in der die Maschine gerade steht
    gedreht = {}  # rotary axis → its angle after the last operation (_weiterzaehlen)
    steht_oben = False  # am Wechselpunkt, Z ganz oben – seither fuhr Z nicht (uebergang)
    aussen = False  # Drehmaschine: am Wechselpunkt, X außen
    masse_davor = {}  # Abschnitt.masse des Werkzeugs in der Spindel
    dort_gewechselt = False  # der letzte Wechsel war am Wechselpunkt, seither fuhr nichts
    dreht, dreh_z = _rundachsen_im_programm(abschnitte, s, info)
    # Die größte sichere Höhe der Bearbeitungen von oben: Tiefer führt kein Weg zum Wechselpunkt.
    hoechste = max(
        (
            z - (float(a.mantel) if a.mantel is not None and vierte_achse(info) else 0.0)
            for a in abschnitte
            if info.wechsel_wks and a.von_oben and not a.messstopp and a.schwenkung is None
            for z in (ug.entry_height([_befehl(b) for b in a.befehle[:ANFANG_SAETZE]]),)
            if z is not None
        ),
        default=None,
    )

    def zum_wechselpunkt(mindestens=None):
        """Die Sätze zum Wechselpunkt; danach weiß das Programm, wo die Maschine steht."""
        nonlocal steht_oben, aussen
        if mindestens is None and geschwenkt is None:
            mindestens = stand.get("Z")
        if mindestens is not None and hoechste is not None:
            mindestens = max(mindestens, hoechste)  # quer über alles, was dieses Programm anfährt
        saetze_w = _zum_wechselpunkt(s, info, mindestens)
        if saetze_w:
            stand.pop("X", None)  # dort steht die Maschine nicht mehr
            stand.pop("Y", None)
            steht_oben = _wechselpunkt_oben(s, info)
            aussen = info.drehmaschine and ("X" in info.wechselpunkt or not info.wechselpunkt)
            if info.wechsel_wks and "Z" in info.wechselpunkt and not info.drehmaschine:
                stand["Z"] = _wechsel_z(info, mindestens)
        return saetze_w

    if info.wechselpunkt and "Z" not in info.wechselpunkt and _braucht_z(s, info):
        hinweise.append(tr("pp.hinweis.wechselpunkt_ohne_z", maschine=info.name))
    for nummer_ab, abschnitt in enumerate(abschnitte):
        stellen = abschnitt.koordinatenstellen
        if fest_stand is not None and getattr(abschnitt.fest, "rund", None) != fest_stand.rund:
            # Weiter ohne die geschwenkte Lage: hoch über Stange und Futter, die Rundachsen auf 0.
            zeilen.extend(_schwenken_aus(s, fest_stand, False, False, info))
            if fest_stand.hoehe is not None:
                stand["Z"] = float(fest_stand.hoehe)
            fest_stand = None
        # Jede Bearbeitung ein vollständiger Einstieg hinter ihrer Marke (D-4): Wechselpunkt,
        # Werkzeug, Spindel, Kühlung und Ebene neu – auch mit demselben Werkzeug wie davor.
        einstieg = bool(
            s.marken and s.einstieg_je_marke and abschnitt.werkzeug and not abschnitt.messstopp
        )
        # Wer hinter der Marke einsteigt, hat die Rundachse irgendwo: ihr erstes Wort immer.
        rund_offen = set(ROTATION) if einstieg else set()
        if s.marken and s.marke:
            zeilen.append(_fuellen(s.marke, marke=marken[nummer_ab], n=nummer_ab + 1))
        if marken and (not s.marke or "{n}" in s.marke):
            # Ohne Marke mit Namen: der Name im Kommentar – so findet die Suche ihn.
            notiz(f"{marken[nummer_ab]} – {abschnitt.name}")
        else:
            notiz(abschnitt.name)
        if abschnitt.hinweis:
            hinweise.append(f"{abschnitt.name}: {abschnitt.hinweis}")
            if s.kommentare:
                zeilen.append(_kommentar(s, abschnitt.hinweis))
        befehle_roh = abschnitt.befehle
        # Die Messsätze (MESSEN …) zählen vom selben Nullpunkt wie die Bahn (_merkmal_verschoben).
        versatz_messen = OHNE_VERSATZ
        if abschnitt.mantel is not None and vierte_achse(info):
            # An der 4. Achse: Z 0 oben auf dem Mantel (Manuel, 2026-11-15) – die Bahn im Job zählt
            # von der Achse der Stange.
            versatz_messen = (0.0, 0.0, -float(abschnitt.mantel))
            befehle_roh = sw.verschoben(befehle_roh, versatz_messen)
        elif any(versatz_zyklus) and abschnitt.lage_zyklus is None:
            versatz_messen = versatz_zyklus  # schon verschoben (_lage_im_zyklus)
        if s.tcpm and s.tcpm_ein and abschnitt.befehle_tcpm is not None:
            try:
                befehle_roh = abschnitt.befehle_tcpm(bei_null=s.tcpm_bei_null)
            except ValueError as grund:
                hinweise.append(
                    f"{abschnitt.name}: {tr('pp.hinweis.tcpm_fehler', grund=str(grund))}"
                )
        if abschnitt.schwenkung is not None and not zyklus:
            # Fährt die Maschine davor zum Wechselpunkt ganz oben, schwenkt sie dort – nicht
            # erst wieder hinunter auf die Schwenkhöhe.
            wechselt = (
                abschnitt.werkzeug and (abschnitt.werkzeug != werkzeug or einstieg)
            ) or not sw.gleiche(geschwenkt, abschnitt.schwenkung)
            oben = bool(wechselt) and _wechselpunkt_oben(s, info)
            try:
                befehle_roh = sw.befehle_ohne_zyklus(
                    befehle_roh, abschnitt.schwenkung, schon_oben=oben
                )
            except ValueError as grund:
                hinweise.append(f"{abschnitt.name}: {grund}")
                zeilen.append(_kommentar(s, f"{abschnitt.name}: {grund}"))
                continue
        # Dichtnut hobeln an der Stirn der Drehmaschine (hobeln_drehmaschine): Hauptspindel und
        # Werkzeugantrieb je Satz – gerechnet hier, nicht von TRANSMIT (die Steuerung rechnete C,
        # und der Winkel der Klinge im Teil hinge davon ab).
        hobeln_drehen = bool(
            abschnitt.stirn and info.drehmaschine and info.stirn is not None
            and _hobelbahn(befehle_roh)
        )  # fmt: skip
        transmit = bool(
            abschnitt.stirn
            and info.drehmaschine
            and info.stirn is not None
            and s.transmit
            and s.transmit_ein
            # Er fährt nur weg: Unter TRANSMIT und im Radius gälte der Wechselpunkt nicht.
            and not abschnitt.messstopp
        )
        if transmit and hobeln_drehen:
            transmit = False
            hinweis = tr("pp.hinweis.hobeln_transmit", operation=abschnitt.name)
            if hinweis not in hinweise:
                hinweise.append(hinweis)
        # Mit TRANSMIT zählt X im Radius (DIAMOF) und Y ist gedacht – auch ohne Y-Achse: Bohren
        # ohne Durchmesser und ohne Achsfilter.
        info_zyklus = None if transmit else info
        if transmit:
            # TRANSMIT: die Bahn in X und Y um die Drehachse, wie sie im Job steht – die
            # Steuerung rechnet C.
            mx, my = info.stirn.mitte
            befehle_roh = [_verschoben(b, -mx, -my) for b in befehle_roh]
        elif hobeln_drehen:
            from . import hobeln_drehmaschine as hd

            # Ohne Befehl, der den Werkzeugantrieb ausrichtet (Fanuc, Haas, Mazak, LinuxCNC, Mach,
            # Klartext an der Drehmaschine; oder kein Antrieb): die Bearbeitung auslassen, der
            # Grund steht als Kommentar im Programm. Geschrieben stünden sonst die ganzen
            # Schnittsätze (Rechteck Ø 80: 2180 Sätze auf Z −2) mit der Klinge in beliebiger
            # Stellung – 2,9 breit in einer 3 breiten Nut: in die Wand.
            ohne = _werkzeug_hobeln(s, info, abschnitt, [])
            if not ohne["n"]:
                antrieb_merken(abschnitt)
                if int(abschnitt.werkzeug or 0) in info.antrieb_ohne_nummer:
                    grund = _antrieb_grund(abschnitt, info)
                else:
                    grund = tr(
                        "pp.hinweis.hobeln_ohne_antrieb",
                        operation=abschnitt.name,
                        maschine=info.name,
                    )
            elif not (ohne["vor"] or ohne["satz"] or spindel_achse_wirksam(s, drehen=True)):
                grund = f"{abschnitt.name}: " + tr("pp.hinweis.werkzeug_winkel", steuerung=s.name)
            else:
                grund = ""
            if grund:
                if grund not in hinweise:
                    hinweise.append(grund)
                zeilen.append(_kommentar(s, grund))
                continue
            try:
                bericht = {}
                befehle_roh = hd.befehle(
                    befehle_roh, info.stirn, None, info.c_geschwindigkeit or None, True, bericht
                )
            except ValueError as grund:
                hinweise.append(f"{abschnitt.name}: {grund}")
                zeilen.append(_kommentar(s, f"{abschnitt.name}: {grund}"))
                continue
            # In welche Richtung der Werkzeugantrieb mit steigendem Winkel dreht, weiß nur die
            # Maschine (Manuel, 2026-11-27, auf die Frage danach: „das ist einstellbar ??“) – der
            # Satz steht im Programm, vor der Bearbeitung.
            zeilen.append(_kommentar(s, tr("pp.kommentar.hobeln_klinge_pruefen")))
            if bericht.get("langsamer", 1.0) < 0.99:
                hinweise.append(
                    tr(
                        "pp.hinweis.hobeln_langsamer",
                        operation=abschnitt.name,
                        prozent=f"{100.0 * bericht['langsamer']:.0f}",
                    )
                )
        elif abschnitt.stirn and info.stirn is not None:
            # An der Stirnseite: Y, so weit es reicht, sonst hilft C (stirnseite).
            from . import stirnseite as st

            try:
                befehle_roh = st.befehle(befehle_roh, info.stirn, *abschnitt.stirn, programm=True)
            except ValueError as grund:
                hinweise.append(f"{abschnitt.name}: {grund}")
                zeilen.append(_kommentar(s, f"{abschnitt.name}: {grund}"))
                continue
        befehle = [_befehl(b) for b in befehle_roh]
        if _antrieb_fehlt(abschnitt, befehle, info):
            # Already left out for another reason (no moves, abschnitt.hinweis): nothing to add.
            if any(set(p) & set("XYZ") for _n, p in befehle):
                antrieb_merken(abschnitt)
                grund = _antrieb_grund(abschnitt, info)
                hinweise.append(grund)
                zeilen.append(_kommentar(s, grund))
            continue
        befehle = _mit_korrektur(befehle, s, abschnitt, info, hinweise)
        if info.drehmaschine and abschnitt.stirn and not transmit and ebene != "G17":
            # An arc in X/Y under G18 is an alarm or runs into the part in Z. Switching to G17 is no
            # way out: whether the tool length then stays in the same axes is up to the machine
            # (Siemens: setting data 42940 and 42950), so the arcs become short straight lines.
            from . import stirnseite as st

            befehle = st.ohne_boegen(befehle)
        umdrehen = _rund_umdrehen(abschnitt, info)
        if umdrehen:
            for _name, werte in befehle:
                for buchstabe in umdrehen & set(werte):
                    werte[buchstabe] = -werte[buchstabe]
        rundum = abschnitt.drehsinn[0] if abschnitt.drehsinn else ""
        if rundum and not (rundum in info.modulo and s.rundachse_plus and s.rundachse_minus):
            _weiterzaehlen(befehle, rundum, gedreht.get(rundum), s.zahl_max)
        # Der Nullpunkt des Jobs – am Anfang und in jedem Einstieg, vor dem Wechselpunkt (in WKS)
        # und dem Schwenken (Heidenhain: Zyklus 247 setzt Zyklus 7 zurück).
        nullpunkt = []
        register = abschnitt.nullpunkte[0] if abschnitt.nullpunkte else ""
        if s.nullpunkt_setzen and register and (register != nullpunkt_aktiv or einstieg):
            nullpunkt = nullpunkt_befehl(s, register)
            if register != nullpunkt_aktiv:
                hinweis = ""
                if not nullpunkt:
                    hinweis = tr("pp.hinweis.nullpunkt_fehlt", register=register, steuerung=s.name)
                elif len(abschnitt.nullpunkte) > 1:
                    hinweis = tr(
                        "pp.hinweis.nullpunkte_mehrere",
                        register=register,
                        alle=", ".join(abschnitt.nullpunkte),
                    )
                if hinweis and hinweis not in hinweise:
                    hinweise.append(hinweis)
            nullpunkt_aktiv = register
        gewechselt = False
        # Eine Fräsbearbeitung von oben, davor keine Ebene: Ihre Höhen lassen sich vergleichen.
        schlicht = (
            abschnitt.von_oben
            and not abschnitt.messstopp
            and not info.drehmaschine
            and not (abschnitt.stirn and info.stirn is not None)
        )
        ohne_ebene = schlicht and geschwenkt is None
        z_anfang = ug.entry_height(befehle) if schlicht else None
        zurueck_hoch = False  # aus einer Ebene zurück, und Z steht dabei hoch
        geschwenkt_neu = False  # the swivel cycle was written for this operation, on or off …
        z_oben = False  # … and Z stands at the top of its travel
        if abschnitt.werkzeug and (abschnitt.werkzeug != werkzeug or einstieg):
            dasselbe = abschnitt.werkzeug == werkzeug
            hoch = None  # so hoch muss es mindestens sein, bevor es quer geht
            if ohne_ebene and not steht_oben and stand.get("Z") is not None:
                laenger = 0.0 if dasselbe else _laenger(masse_davor, abschnitt.masse)
                hoch = ug.travel_height(stand["Z"], z_anfang, laenger)
            if hoch is not None and not _wechselpunkt_mit_z(s, info):
                # Ohne Wechselpunkt oben bleibt die Spindel beim Wechsel, wo sie steht.
                if hoch > stand["Z"] + 1e-6:
                    zeilen.append(f"G0 {_wort(s, 'Z', _zahl(hoch, stellen))}")
                    stand["Z"] = hoch
                if not dasselbe and info.name and s.wechselpunkt and not info.wechselpunkt:
                    hinweis = tr("pp.hinweis.ohne_wechselpunkt", maschine=info.name)
                    if hinweis not in hinweise:
                        hinweise.append(hinweis)
            if spindel_an is not None:
                zeilen.extend(_spindel_aus(s, spindel_an))
                spindel_an = None
            zurueck = None
            if s.schwenken_aus_zuerst and zyklus and geschwenkt is not None:
                zeilen.extend(_zeilen(s.schwenken_aus))  # Fanuc G69 vor G54 und G53
                zurueck, geschwenkt = geschwenkt, None
            zeilen.extend(nullpunkt)
            nullpunkt = []
            if info.wechsel_wks and not eingewechselt and _braucht_z(s, info):
                # In WKS zählt der Punkt mit der Werkzeuglänge, und noch gilt keine.
                dort_gewechselt = False
                if info.wechselpunkt:
                    hinweise.append(tr("pp.hinweis.wechselpunkt_wks_anfang"))
            else:
                hin = zum_wechselpunkt(hoch)
                dort_gewechselt = bool(hin)
                zeilen.extend(hin)
            z_oben = _wechselpunkt_oben(s, info)
            if zurueck is not None:  # die Rundachsen oben auf 0
                zeilen.extend(_schwenken_aus(s, zurueck, False, _wechselpunkt_oben(s, info), info))
            if geschwenkt is not None and not sw.gleiche(geschwenkt, abschnitt.schwenkung):
                oben = _wechselpunkt_oben(s, info)
                ohne = abschnitt.schwenkung is None
                zeilen.extend(_schwenken_aus(s, geschwenkt, zyklus, oben, info, ohne))
                geschwenkt = None
            if abschnitt.werkzeugname:
                notiz(f"T{abschnitt.werkzeug} {abschnitt.werkzeugname}")
            vorlage = s.wechsel_drehen if info.drehmaschine else s.wechsel_fraesen
            name_w = _werkzeugname(
                abschnitt.name_steuerung or abschnitt.werkzeugname, abschnitt.werkzeug
            )
            for befehl in (s.vor_wechsel, vorlage):
                zeilen.extend(_zeilen(_fuellen(befehl, t=int(abschnitt.werkzeug), werkzeug=name_w)))
            wechsel_zahl += 1
            naechstes = next(
                (
                    a
                    for a in abschnitte[nummer_ab + 1 :]
                    if a.werkzeug and a.werkzeug != abschnitt.werkzeug
                ),
                None,
            )
            if s.werkzeug_vorwahl and s.vorwahl and naechstes is not None and not info.drehmaschine:
                name_naechstes = naechstes.name_steuerung or naechstes.werkzeugname
                zeilen.extend(
                    _zeilen(
                        _fuellen(
                            s.vorwahl,
                            t=int(naechstes.werkzeug),
                            werkzeug=_werkzeugname(name_naechstes, naechstes.werkzeug),
                        )
                    )
                )
            zeilen.extend(
                _zeilen(_fuellen(s.nach_wechsel, t=int(abschnitt.werkzeug), werkzeug=name_w))
            )
            # Ohne Befehl bringt der Wechsel die Länge mit (Siemens D1, Fanuc T0101).
            laenge_offen = _fuellen(
                s.laenge_ein_drehen if info.drehmaschine else s.laenge_ein,
                t=int(abschnitt.werkzeug),
            )
            if dasselbe and not laenge_offen and s.laenge_wieder and not info.drehmaschine:
                # Dasselbe Werkzeug steckt schon: Ob der Wechsel seine Länge nach dem Wechselpunkt
                # (D0) wieder einschaltet, hängt an der Maschine (Siemens D1).
                laenge_offen = _fuellen(s.laenge_wieder, t=int(abschnitt.werkzeug))
            werkzeug = abschnitt.werkzeug
            masse_davor = abschnitt.masse
            eingewechselt = gewechselt = True
        zeilen.extend(nullpunkt)  # ohne Wechsel (Bahn ohne Werkzeug am Anfang)
        if not sw.gleiche(geschwenkt, abschnitt.schwenkung) or (
            einstieg and abschnitt.schwenkung is not None
        ):
            # Eine andere Ebene (oder dieselbe nach der Marke neu): erst weg vom Teil (ohne
            # Zyklus; CYCLE800 fährt selbst frei).
            ins_freie = (  # CYCLE800() dreht nicht zurück: erst nach oben, dann auf 0
                geschwenkt is not None
                and abschnitt.schwenkung is None
                and not s.schwenken_aus_dreht
            )
            if not gewechselt and (not zyklus or s.schwenken_aus_zuerst or ins_freie):
                if spindel_an is not None:
                    zeilen.extend(_spindel_aus(s, spindel_an))
                    spindel_an = None
                zurueck = None
                if zyklus and geschwenkt is not None:  # G69/CYCLE800(), hoch, Rundachsen auf 0
                    zeilen.extend(_zeilen(s.schwenken_aus))
                    zurueck, geschwenkt = geschwenkt, None
                weg = zum_wechselpunkt()
                zeilen.extend(weg)
                z_oben = bool(weg) and _wechselpunkt_oben(s, info)
                if zurueck is not None:
                    oben = _wechselpunkt_oben(s, info)
                    zeilen.extend(_schwenken_aus(s, zurueck, False, oben, info))
                    zurueck_hoch = steht_oben or zurueck.hoehe is not None
                if weg and s.laenge_wieder and werkzeug:
                    laenge_offen = _fuellen(s.laenge_wieder, t=int(werkzeug))
            # MB MAX and _FR 4 retract along the tool as it stands now: up only if that is along Z.
            laengs = geschwenkt is None or _laengs_z(geschwenkt)
            if geschwenkt is not None and abschnitt.schwenkung is None:
                oben = _wechselpunkt_oben(s, info)
                zeilen.extend(_schwenken_aus(s, geschwenkt, zyklus, oben, info))
                # PLANE RESET … MB MAX zieht längs des Werkzeugs und schreibt keine Höhe: Am
                # Schwenkkopf steht Z danach vielleicht neben dem Teil.
                hoehe_steht = geschwenkt.hoehe is not None and not (
                    zyklus and s.schwenken_aus_dreht
                )
                zurueck_hoch = steht_oben or hoehe_steht
            if abschnitt.schwenkung is not None:
                umgekehrt = _rund_umdrehen(abschnitt, info)
                rund = sw.text_rundachsen(
                    {b: -w if b in umgekehrt else w for b, w in abschnitt.schwenkung.rund.items()},
                    programm=True,
                )
                notiz(tr("pp.ebene", rundachsen=rund))
                if zyklus:
                    zeilen.extend(_schwenken_ein(s, abschnitt.schwenkung, info, umgekehrt))
                    z_oben = z_oben or _faehrt_frei(s.schwenken, laengs)
                    if (
                        s.kennung == "siemens_alt"
                        and tr("pp.hinweis.schwenken_alt") not in hinweise
                    ):
                        hinweise.append(tr("pp.hinweis.schwenken_alt"))
            elif zyklus and s.schwenken_aus_dreht:
                z_oben = z_oben or _faehrt_frei(s.schwenken_aus, laengs)
            geschwenkt = abschnitt.schwenkung
            geschwenkt_neu = zyklus
        mit_rundachse = any(set(p) & set(ROTATION) for _n, p in befehle)
        if info.drehmaschine and (mit_rundachse or transmit) and not c_an and s.c_achse:
            # Auch ohne Befehl der Hinweis: Gerade dann muss ihn jemand eintragen (Fanuc).
            _hersteller(s, "c_ein", hinweise, gesehen, zeilen)
            if s.c_ein:
                zeilen.extend(_zeilen(_fuellen(s.c_ein, h=_haupt(info))))
                c_an = True
        antrieb = info.angetrieben.get(int(abschnitt.werkzeug or 0)) if info.drehmaschine else None
        drehzahl_ab, faktor = abschnitt.drehzahl, 1.0
        if (
            info.drehzahl_max > 0
            and drehzahl_ab > info.drehzahl_max + 0.5
            and (antrieb or not info.drehmaschine)
            and not abschnitt.messstopp  # er schaltet die Spindel nicht ein: nichts zu begrenzen
        ):
            # Über der Höchstdrehzahl: S auf sie, die Vorschübe im selben Maß (fz bleibt).
            faktor = info.drehzahl_max / drehzahl_ab
            hinweis = tr(
                "pp.hinweis.drehzahl_begrenzt",
                operation=abschnitt.name,
                s=f"{drehzahl_ab:.0f}",
                max=f"{info.drehzahl_max:.0f}",
                prozent=f"{faktor * 100:.0f}",
            )
            hinweise.append(hinweis)
            notiz(hinweis)
            drehzahl_ab = info.drehzahl_max
        soll = (antrieb or "haupt", round(drehzahl_ab, 3), abschnitt.rueckwaerts)
        # Der Messstopp ist keine Bearbeitung: Er schaltet die Spindel nicht ein (auch nicht den
        # Werkzeugantrieb der Drehmaschine) – mit anderer Drehzahl als davor oder nach einem
        # Messstopp stand sonst „M3 S…“ vor der Fahrt zum Halt (P-2026-12-12-14). Läuft sie noch,
        # schaltet sein M5 sie aus; steht sie schon, bleibt sein M5 trotzdem (sicher ist sicher).
        if drehzahl_ab > 0 and soll != spindel_an and not abschnitt.messstopp:
            if spindel_an is not None:
                zeilen.extend(_spindel_aus(s, spindel_an))
            m = 4 if abschnitt.rueckwaerts else 3
            drehzahl = f"{drehzahl_ab:.0f}"
            if antrieb:
                zeilen.append(_fuellen(s.angetrieben_ein, m=m, s=drehzahl, n=antrieb))
                _hersteller(s, "angetrieben_ein", hinweise, gesehen, zeilen)
            else:
                zeilen.append(_fuellen(s.spindel_ein, m=m, s=drehzahl))
            spindel_an = soll
            if s.hochlauf_warten and s.verweilen:
                # Warten, bis die Spindel ihre Drehzahl hat (die Hochlaufzeit an der Maschine).
                sekunden = info.hochlauf.get(antrieb or "haupt", 0.0)
                if sekunden > 0:
                    zeilen.extend(_zeilen(_fuellen(s.verweilen, sek=_zahl(sekunden))))
                elif (antrieb or "haupt") in info.hochlauf:  # die Spindel ist da, die Zeit fehlt
                    hinweis = tr("pp.hinweis.hochlauf_fehlt", maschine=info.name, steuerung=s.name)
                    if hinweis not in hinweise:
                        hinweise.append(hinweis)
        # Die Kühlart des Werkzeugs (H5): ihr Befehl an, am Ende der Bearbeitung ihr Befehl aus.
        kuehlung, kuehlung_aus = kuehlbefehle(s, abschnitt.kuehlung) if s.kuehlung else ("", "")
        art = kuehlart(abschnitt.kuehlung)
        if s.kuehlung and not kuehlung and art in ("innen", "luft"):
            from . import werkzeuge as wz

            hinweis = tr(
                "pp.hinweis.kuehlung_fehlt",
                art=wz.kuehlart_text(art),
                feld=feld_text("kuehlung_" + art)[0],
                steuerung=s.name,
            )
            if hinweis not in hinweise:
                hinweise.append(hinweis)
                if s.kommentare:
                    zeilen.append(_kommentar(s, hinweis))
        if abschnitt.messstopp:
            # Der Messstopp ist keine Bearbeitung: Er schaltet die Kühlung seines Werkzeugs nicht
            # erst ein, um sie vor dem Halt gleich wieder auszuschalten (im echten Job stand
            # „M9 / M8 / … / M5 / M9 / M0 / M9“; P-2026-12-12-11).
            kuehlung = kuehlung_aus = ""
        if kuehlung:
            zeilen.extend(_zeilen(kuehlung))
            kuehlung_ist_aus = False
        if transmit:
            if info.x_durchmesser and s.radius_ein:
                zeilen.extend(_zeilen(s.radius_ein))  # unter TRANSMIT X im Radius, wie Y
            zeilen.extend(_zeilen(s.transmit_ein))
            zeilen.append("G17")
            ebene = "G17"
        messstopp = False  # nach dem Kommentar des Messstopps: sein „G0 Z…“ kommt noch
        spindel_winkel = None  # beim Hobeln: der Winkel der stehenden Spindel für den nächsten Satz
        orientiert = None  # der zuletzt ausgegebene Winkel der stehenden Spindel
        spindel_davor = None  # … der Winkel (fortlaufend, Grad) aus der Notiz davor
        # Mit dem Haken „Spindel als Rundachse“: der Winkel als Achswort im Satz, ohne Halt.
        # An der Drehmaschine der Werkzeugantrieb mit seiner Nummer und Achse (_werkzeug_hobeln).
        hobeln = _werkzeug_hobeln(s, info, abschnitt, hinweise) if hobeln_drehen else None
        achse = spindel_achse_wirksam(s, drehen=hobeln is not None)
        if hobeln is not None and not hobeln["n"]:
            achse = False
        achse_an = False  # schon eingeschaltet (spindel_achse_ein) in dieser Bearbeitung
        achse_davor = None  # der zuletzt geschriebene Winkel (fortlaufend) – für F (Fanuc)
        f_roh = None  # das zuletzt gelesene F der Bahn (FreeCAD: mm/s)
        gemessen = None  # (messen.Merkmal, Toleranz) aus seiner Zeile „(MESSEN …)“
        korrigiert = None  # die Werkzeugnummer, deren Radius der Messzyklus korrigiert („KORR…“)
        im_messstopp = bool(abschnitt.messstopp)  # … und sein Halt (M0): Tür auf und zu
        # An der Stirnseite der Drehmaschine rechnet das Programm die Bahn erst um (stirnseite):
        # dort nicht umstellen. Auf der Fräse gibt es diese Umrechnung nicht (info.stirn None).
        # Ohne Wechsel ebenso, wo es vom Wechselpunkt kommt (Messstopp) oder tiefer weitergeht.
        tiefer = bool(
            ohne_ebene
            and stand.get("Z") is not None
            and z_anfang is not None
            and z_anfang < stand["Z"] - 1e-6
        )
        erst_oben = schlicht and (gewechselt or steht_oben or tiefer or zurueck_hoch)
        if zyklus and z_oben and not info.drehmaschine and not abschnitt.messstopp:
            # The same after the swivel cycle: X/Y still stand where the last operation ended, and
            # on a swivel table the clamping may be there now. Only where the tool stands along
            # machine Z again (_laengs_z) – at a swivel head X/Y of the plane run obliquely through
            # the room, “first Z, then X/Y” is the safe way there.
            if abschnitt.schwenkung is not None:
                erst_oben = (gewechselt or geschwenkt_neu) and _laengs_z(abschnitt.schwenkung)
            elif geschwenkt_neu and abschnitt.von_oben:  # back from the plane, same tool
                erst_oben = True
        if erst_oben:
            # Nach jedem Werkzeugwechsel erst X/Y, dann Z – auch ohne Wechselpunkt an der Maschine
            # (GitHub-Issue 6, 2026-11-30: „Problem besteht weiterhin“ – seine Fräse hatte keinen).
            # Mit der Rundachse im Satz nur, wenn Z sicher ganz oben steht (_wechselpunkt_oben).
            oben = steht_oben or (geschwenkt_neu and z_oben)
            befehle = ug.across_then_down(befehle, top=oben)
        elif ohne_ebene and stand.get("Z") is not None:
            befehle = ug.up_then_across(befehle)
        elif aussen and abschnitt.von_oben and not abschnitt.stirn and not abschnitt.messstopp:
            befehle = ug.across_then_in(befehle)
        auf_null = None  # (Stelle, Sätze): dort drehen die Rundachsen auf 0
        nullen = {}
        if schlicht and abschnitt.fest is None and abschnitt.befehle_tcpm is None:
            # Ohne ihr Wort ist die Bearbeitung für Winkel 0 gerechnet – so fährt auch die Prüfung.
            # Hinter einer Sprungmarke immer: Dort weiß niemand, wo die Achse steht.
            for b in dreht:
                if any(b in w for _n, w in befehle) or not befehle:
                    continue
                winkel = gedreht.get(b)
                gerade = winkel is not None and abs(winkel - 360.0 * round(winkel / 360.0)) < 1e-6
                if gerade and not einstieg:
                    continue
                if gerade:
                    stand.pop(b, None)
                nullen[b] = 360.0 * round((winkel or 0.0) / 360.0)
            if nullen:
                hoehen = [h for h in (z_anfang, dreh_z) if h is not None]
                auf_null = ug.rotary_zero(
                    nullen, max(hoehen, default=None), stand.get("Z"), steht_oben
                )
        folge = befehle
        if boegen_fassbar(s, abschnitt, info) and not any(
            n.startswith("(" + ROHZEILE) for n, _p in befehle  # mit Radiuskorrektur: die Kontur
        ):
            # Ketten kurzer Geraden in Bögen und längere Geraden gefasst (Haken „boegen“) – Stück
            # für Stück: Die Vorschau rechnet nur ihren Anfang.
            folge = bf.gefasst(befehle, stellen=stellen)
        if auf_null is not None:
            # Erst jetzt: Mit einem Wort der Rundachse darin fasste bogenfit keine Bögen.
            folge = ug.put_in(folge, *auf_null)
        for name_, parameter in folge:
            if name_.startswith("("):
                text_ = name_.strip("()")
                rundum_satz = RUNDUM_SATZ.fullmatch(text_)
                if rundum_satz:
                    text_ = _rundum_satz(s, info, *rundum_satz.groups())
                if text_.startswith(ROHZEILE):  # Radiuskorrektur ein/aus (_mit_korrektur)
                    zeilen.extend(_zeilen(text_[len(ROHZEILE) :]))
                    continue
                if text_.startswith(SPINDEL_NOTIZ):  # Hobeln: der Winkel kommt in den Satz
                    try:
                        roh = float(text_[len(SPINDEL_NOTIZ) :])
                    except ValueError:
                        roh = None
                    if hobeln is not None and roh is not None:
                        roh *= hobeln["vorzeichen"]  # der Antrieb zählt gegen DIN 66217
                    if achse:
                        # Die Spindel fährt den Winkel im Satz als Achse (fortlaufend) – vom Winkel
                        # davor linear bis auf den des Satzes, keine Mitte nötig.
                        spindel_winkel = roh
                        continue
                    if s.spindel_achse and "spindel_achse" not in gesehen:
                        gesehen.add("spindel_achse")  # Haken an, aber nicht möglich: der Grundweg
                        if hobeln:
                            fehlt = tr("pp.hinweis.werkzeug_achse_fehlt", steuerung=s.name)
                        else:
                            fehlt = tr("pp.hinweis.spindel_achse_fehlt", steuerung=s.name)
                        grund = spindel_achse_grund(s) or fehlt
                        hinweise.append(grund)
                    spindel_winkel = None if roh is None else roh % 360.0
                    winkel_vor = hobeln["vor"] if hobeln else spindel_winkel_vor(s)
                    winkel_satz = hobeln["satz"] if hobeln else s.spindel_winkel_satz
                    if roh is not None and winkel_vor and spindel_davor is not None:
                        # Wer vor dem Satz dreht, dreht am alten Punkt: auf die Mitte zwischen dem
                        # Winkel davor und dem des Satzes – mit dem des Satzes schwenkte die Klinge
                        # dort einen ganzen Satzschritt voraus (am Deckel, b 3,5 × 1,1, R 12: ihre
                        # hintere Ecke 0,032 mm in der Wand; hobeln_bahn._klinge_luft rechnet so).
                        spindel_winkel = ((spindel_davor + roh) / 2.0) % 360.0
                    spindel_davor = roh
                    if not (winkel_vor or winkel_satz):
                        if s.kennung in SPINDEL_WINKEL_NIE:
                            hinweis = tr("pp.hinweis.spindel_winkel_nie", steuerung=s.name)
                        elif hobeln is not None:
                            hinweis = tr("pp.hinweis.werkzeug_winkel", steuerung=s.name)
                        else:
                            hinweis = tr("pp.hinweis.spindel_winkel", steuerung=s.name)
                        if hinweis not in hinweise:
                            hinweise.append(hinweis)
                    continue
                notiz(text_)
                if text_.startswith(ms.MESSEN + " "):
                    gemessen = _merkmal_verschoben(ms.merkmal_von([name_]), versatz_messen)
                    korrigiert = ms.korrektur_von([name_])
                    if korrigiert and s.taster.strip() and not info.drehmaschine:
                        grund = _korrektur_grund(abschnitte, nummer_ab, korrigiert, s, info)
                        if grund:
                            korrigiert = None
                            hinweis = tr("ms.nur_messen", name=abschnitt.name, grund=grund)
                            hinweise.append(hinweis)
                            notiz(hinweis)
                messstopp = messstopp or name_ == ms.KOMMENTAR
                im_messstopp = im_messstopp or name_ == ms.KOMMENTAR
                continue
            if messstopp and name_.upper() in ("G0", "G00") and set(parameter) <= {"Z", "F"}:
                # Zum Messen an den Wechselpunkt (Spezifikation Strategien 12.4: an Manuels
                # Siemens F_HOME) – ohne einen bleibt es beim Z hoch.
                messstopp = False
                if gewechselt and laenge_offen and info.wechsel_wks and _braucht_z(s, info):
                    # Gerade gewechselt, die Länge des neuen Werkzeugs gilt noch nicht: Den Punkt in
                    # WKS führe die Spindelnase an, das Werkzeug steckte tiefer. Es steht schon dort
                    # – oder, als erstes Werkzeug, fährt es mit seiner Länge auf die Höhe.
                    if dort_gewechselt:
                        continue
                    weg = []
                else:
                    weg = zum_wechselpunkt()
                if weg:
                    zurueck = None
                    if s.schwenken_aus_zuerst and zyklus and geschwenkt is not None:
                        zeilen.extend(_zeilen(s.schwenken_aus))  # Fanuc G69 vor G53
                        zurueck, geschwenkt = geschwenkt, None
                    zeilen.extend(weg)
                    if zurueck is not None:
                        oben = _wechselpunkt_oben(s, info)
                        zeilen.extend(_schwenken_aus(s, zurueck, False, oben, info))
                    if s.laenge_wieder and werkzeug:
                        laenge_offen = _fuellen(s.laenge_wieder, t=int(werkzeug))
                    continue
            gross = name_.upper()
            steigung = None
            if gross in GEWINDE and "F" in parameter and float(parameter.get("S", 0) or 0) > 0:
                # FreeCADs Gewinde: in F die Steigung (mm), in S die Drehzahl – der Vorschub ist ihr
                # Produkt. Bis P-2026-10-25-64 stand die Steigung als mm/s da: M10 × 1,5 bei
                # 255 1/min „F90“ statt F382,5 – der Gewindebohrer wäre abgerissen.
                steigung = float(parameter["F"])
                parameter = dict(parameter, F=steigung * float(parameter["S"]) / 60.0)
                if gross == "G74":
                    steigung = -steigung  # Linksgewinde
            if gross in BEWEGUNG or gross == "G80":
                gewinde_folge = False
            if gross in KUEHLUNG_IN_DER_BAHN and not im_messstopp:
                # GitHub-Issue 12 (2026-12-09): mit „Flood“ an der Operation stand M8 zweimal im
                # Programm – einmal vom Programm, einmal aus der Bahn –, und mit ausgeschaltetem
                # Haken „Kühlung“ kam es aus der Bahn trotzdem. Der Messstopp schaltet sie selbst.
                continue
            if im_messstopp and gross in ("M9", "M09"):
                # Kühlung aus vor dem Halt – nur, wenn sie nicht schon aus ist: Die Bearbeitung
                # davor hat ihre Kühlung am Ende selbst ausgeschaltet (kein 2. M9; wie am
                # Programmende, P-2026-12-12-08). Hat diese Bearbeitung sie eingeschaltet, steht
                # hier ihr Befehl (Haas innen: M89 – das rohe M9 schaltete M88 nicht ab). War sie
                # im Programm noch nie an, bleibt die rohe Zeile: nie mit Kühlung in den Halt.
                if kuehlung_ist_aus:
                    continue
                if kuehlung:
                    zeilen.extend(_zeilen(kuehlung_aus))
                    kuehlung_ist_aus = True
                    continue
            if im_messstopp and gross in ("M5", "M05"):
                # Spindel aus – die, die läuft: an der Drehmaschine mit angetriebenem Werkzeug
                # dessen Befehl (Siemens „M3=5“), nicht M5 der Hauptspindel, die als C-Achse
                # steht (P-2026-10-18-54).
                if spindel_an is not None:
                    zeilen.extend(_spindel_aus(s, spindel_an))
                    spindel_an = None
                elif abschnitt.messstopp:
                    # Sie steht schon (ein Messstopp davor, oder noch nie an): das Aus bleibt –
                    # mit dem Befehl des Antriebs dieses Werkzeugs, nicht M5 der Hauptspindel.
                    zeilen.extend(_spindel_aus(s, soll))
                else:
                    zeilen.append("M5")
                continue
            if im_messstopp and gross in ("M3", "M03", "M4", "M04"):
                # Nach dem Start: Die Spindel schaltet die nächste Bearbeitung selbst ein – mit
                # ihrem Antrieb und ihrer Drehzahl (spindel_an ist dann None); roh hieße es an der
                # Drehmaschine: die Hauptspindel an.
                continue
            if im_messstopp and gross in ("M7", "M07", "M8", "M08"):
                # … und die Kühlung auch, mit der Kühlart ihres Werkzeugs (H5) – das rohe M8 der
                # Messstopp-Zeilen war die Kühlung aus dem Einrichtblatt des Jobs.
                continue
            if im_messstopp and gross in ("M0", "M00"):
                taster = _messen_saetze(s, gemessen, info, messungen + 1, korrigiert, abschnitte)
                if taster:
                    messungen += 1
                    # Statt zu halten misst der Taster; danach wechselt die nächste Bearbeitung
                    # ihr Werkzeug neu ein (auch dasselbe wie davor).
                    zeilen.extend(taster)
                    werkzeug = None
                    continue
                # Der Halt zum Messen: davor die Tür auf, danach zu – wie die Steuerung es sagt
                # (Steuerung.tuer_auf/tuer_zu; leer: nur der Halt).
                if s.tuer_auf:
                    zeilen.extend(_zeilen(s.tuer_auf))
                if s.meldung:
                    text = tr("pp.meldung.messstopp")
                    if gemessen:  # das Sollmaß dazu (Plan C3b): was von Hand zu messen ist
                        from . import messen

                        text = tr("pp.meldung.messen", was=messen.text(*gemessen))
                    text = text.replace('"', "")
                    text = ascii_text(text) if s.nur_ascii else text
                    zeilen.extend(_zeilen(_fuellen(s.meldung, text=text)))
                zeilen.append("M0")
                if s.meldung_aus:
                    zeilen.extend(_zeilen(s.meldung_aus))
                if s.tuer_zu:
                    zeilen.extend(_zeilen(s.tuer_zu))
                continue
            if gross in (si.TCPM_EIN, si.TCPM_AUS):
                ein = gross == si.TCPM_EIN
                zeilen.extend(_zeilen(_fuellen(s.tcpm_ein if ein else s.tcpm_aus, t=werkzeug or 0)))
                if not ein and s.laenge_ein and not info.drehmaschine:
                    # G49 hebt mit TCPM auch die Länge auf: im nächsten Satz mit Z wieder an.
                    laenge_offen = _fuellen(s.laenge_ein, t=int(werkzeug or 0))
                continue
            if gross == "G93":
                g93 = True
                if s.g93:
                    zeilen.append(s.vorschub_zeit)
                continue
            if gross == "G94":
                g93 = False
                if s.g93:
                    vorlage = s.vorschub_minute_drehen if info.drehmaschine else s.vorschub_minute
                    zeilen.append(vorlage)
                continue
            if info.drehmaschine and not s.g90_drehen and gross in ("G90", "G91"):
                if gross == "G90":
                    continue  # absolut ist dort, was X und Z schreiben
                hinweise.append(tr("pp.hinweis.g91_drehen", operation=abschnitt.name))
            if info.drehmaschine and gross in ("G98", "G99") and s.vorschub_minute_drehen == "G98":
                # An Fanuc- und Haas-Drehmaschinen heißt G98/G99 Vorschub je Minute/Umdrehung,
                # nicht Rückzug im Bohrzyklus – weglassen.
                continue
            if gross in ("G98", "G99"):
                auf_r = gross == "G99"
            if zyklen_als_befehl and gross in ("G80", "G98", "G99"):
                continue  # die Zyklen der Steuerung kennen sie nicht (Siemens: ISO-Modus)
            # Ausgeschrieben in G0/G1/G4: ohne Zyklen (GRBL) – und an jeder Drehmaschine: Siemens
            # kennt G81 ff. nur im ISO-Modus, Fanuc-Drehmaschinen haben kein G81, LinuxCNC bohrt
            # in G18 entlang Y.
            if s.zyklen_ausschreiben or info.drehmaschine:
                if gross in ("G80", "G98", "G99"):
                    continue  # GRBL kennt G98/G99 nicht, G80 braucht es ohne Zyklus nicht
                if gross in AUSGESCHRIEBEN:
                    zeilen.extend(
                        _zyklus_ausgeschrieben(
                            s, gross, parameter, stand, auf_r, faktor, stellen, info_zyklus
                        )
                    )
                    saetze += 1
                    continue
                if gross in GEWINDE and info.drehmaschine and s.gewinde_drehen and s.gewinde:
                    # LinuxCNC G33.1: synchron längs Z – in jeder Ebene, auch an der Drehmaschine.
                    zeilen.extend(
                        _zyklus_als_befehl(
                            s,
                            s.gewinde,
                            parameter,
                            stand,
                            auf_r,
                            faktor,
                            steigung,
                            drehzahl_ab,
                            info_zyklus,
                        )
                    )
                    saetze += 1
                    continue
                if gross in GEWINDE:
                    if info.drehmaschine:
                        hinweis = tr("pp.hinweis.gewinde_drehen", operation=abschnitt.name)
                    else:
                        hinweis = tr(
                            "pp.hinweis.ohne_gewinde", operation=abschnitt.name, steuerung=s.name
                        )
                    if hinweis not in hinweise:
                        hinweise.append(hinweis)
                        notiz(hinweis)
                    continue
            if laenge_offen and gross not in BEWEGUNG and "Z" in parameter:
                # Ein Bohrzyklus als erster Satz mit Z: die Länge davor in einer eigenen Zeile.
                zeilen.append(laenge_offen)
                laenge_offen = ""
            # Jede gesetzte Vorlage gilt (an der Drehmaschine keine: CYCLE83 bohrte dort ohne _AXN
            # längs der falschen Achse) – auch, wenn eine andere leer ist.
            vorlage = "" if info.drehmaschine else getattr(s, ZYKLUS_FELDER.get(gross, ""), "")
            if vorlage:
                zeilen.extend(
                    _zyklus_als_befehl(
                        s, vorlage, parameter, stand, auf_r, faktor, steigung, drehzahl_ab
                    )
                )
                saetze += 1
                continue
            if gross in GEWINDE and s.gewinde_vorher and not gewinde_folge:
                zeilen.extend(_zeilen(_fuellen(s.gewinde_vorher, s=f"{drehzahl_ab:.0f}")))
            if gross in GEWINDE:
                gewinde_folge = True
            if gross in QUER_ZUR_EBENE:
                ebene = gross
            if gross in ("G1", "G01") and _steht(stand, parameter):
                # FreeCADs Brennschneiden (26.3) zündet mit „G1 F0“ an der Stelle, wo es steht –
                # nichts zu fahren, und F0 lehnen Mach3 und LinuxCNC ab (Forum, t=107926).
                continue
            if gross in BOGEN and _winziger_bogen(gross, parameter, stand, ebene, stellen, info):
                # Gerundet stünden Anfang und Ende gleich – jede Steuerung führe einen Vollkreis.
                gross = "G1"
                parameter = {a: w for a, w in parameter.items() if a not in ("I", "J", "K", "R")}
            woerter = [s.gewinde_g[GEWINDE.index(gross)] if gross in GEWINDE else gross]
            bewegung = gross in BEWEGUNG
            if laenge_offen and bewegung and ("Z" in parameter or info.drehmaschine):
                # An der Fräse im Satz mit Z (in X und Y oben fährt nichts an), an der
                # Drehmaschine im ersten Satz – dort zählt die Korrektur auch in X.
                woerter.append(laenge_offen)
                laenge_offen = ""
            if "Z" in parameter:
                steht_oben = False
            if "X" in parameter:
                aussen = False
            weg = _weg(stand, parameter) if bewegung else 0.0
            if achse and bewegung and s.spindel_achse_f_mit and hobeln is None:
                if "F" in parameter and float(parameter["F"]) > 0.0:
                    f_roh = float(parameter["F"])
                if achse_an and gross not in ("G0", "G00") and f_roh is not None and not g93:
                    # F zählt die Spindel (Grad wie mm) mit: so groß, dass X, Y, Z im Vorschub der
                    # Bahn fahren – am Deckel (test_hobeln) bis 0,57° auf kurzen Sätzen in den
                    # Bögen, F bis 6-mal so groß: ohne das führe die Klinge dort 6-mal langsamer.
                    # Gerechnet mit den Zahlen, wie sie im Programm stehen (gerundet) – mit den
                    # ungerundeten lag X, Y, Z bis 1 % daneben. Jeder Satz mit seinem F.
                    dreh = (
                        abs(round(spindel_winkel, 3) - round(achse_davor, 3))
                        if spindel_winkel is not None and achse_davor is not None
                        else 0.0
                    )
                    weg_r = math.sqrt(
                        sum(
                            (round(float(parameter[a]), stellen) - round(stand[a], stellen)) ** 2
                            for a in ("X", "Y", "Z")
                            if a in parameter and a in stand
                        )
                    )
                    faktor_c = math.hypot(weg_r, dreh) / weg_r if weg_r > 1e-9 else 1.0
                    parameter = dict(parameter, F=f_roh * faktor_c)
            davor = dict(stand)  # fortlaufend – für die Drehrichtung einer Moduloachse
            if bewegung:
                stand.update({a: float(parameter[a]) for a in WEG_ADRESSEN if a in parameter})
            if not s.rundachsen and bewegung and any(a in parameter for a in ROTATION):
                hinweis = tr(
                    "pp.hinweis.ohne_rundachsen", steuerung=s.name, operation=abschnitt.name
                )
                if hinweis not in hinweise:
                    hinweise.append(hinweis)
            ort = {}  # the axis words of this block; None: a word that turns on (modulo axis)
            f_wort = None
            for adresse in ADRESSEN:
                if adresse not in parameter:
                    continue
                wert = float(parameter[adresse])
                if adresse == "F" and bewegung and wert == 0.0:
                    # FreeCADs Bohren schreibt „G0 … F0“ – modal hielte F0 den G1 danach an; im
                    # Vorschub hieße F0 „steh“ (Mach3 und LinuxCNC lehnen es ab): das F davor gilt.
                    continue
                if gross in BOGEN and adresse == QUER_ZUR_EBENE[ebene] and abs(wert) < 1e-9:
                    continue
                if adresse == "F" and steigung is not None and s.gewinde_f_steigung:
                    woerter.append(_wort(s, "F", _zahl(abs(steigung), 4)))  # die Steigung
                    continue
                if adresse == "F":
                    wert *= 60.0 * faktor
                    if g93 and not s.g93:
                        # Ohne G93 (S5): F in mm/min so, dass die Zeit des Satzes stimmt – der Weg
                        # aus X, Y, Z und den Rundachsen in Grad (Spezifikation, Abschnitt 5).
                        if weg > 1e-9:
                            f_wort = _wort(s, "F", _f_zahl(s, weg * wert))
                            woerter.append(f_wort)
                        continue
                    f_wort = _wort(s, "F", _f_zahl(s, wert, STELLEN_G93 if g93 else STELLEN))
                    woerter.append(f_wort)
                    continue
                if adresse == "Y" and _ohne_y(info) and not transmit:
                    # Die Maschine hat diese Achse nicht (Y an der Drehmaschine): auf 0 weglassen –
                    # FreeCADs Bohren schreibt Y0 –, sonst stehen lassen (die Steuerung hält an)
                    # und sagen.
                    if abs(wert) < 1e-9:
                        continue
                    if f"ohne_{adresse}" not in gesehen:
                        gesehen.add(f"ohne_{adresse}")
                        hinweise.append(
                            tr(
                                "pp.hinweis.achse_fehlt",
                                maschine=info.name,
                                achse=adresse,
                                operation=abschnitt.name,
                            )
                        )
                if adresse == "X" and info.drehmaschine and info.x_durchmesser and not transmit:
                    wert *= 2.0
                if adresse in info.modulo and s.rundachse_plus and s.rundachse_minus:
                    vorher = davor.get(adresse)
                    if (
                        vorher is not None
                        and adresse not in rund_offen
                        and abs(wert - vorher) < 180.0
                        and _modulo_zahl(wert, stellen) == _modulo_zahl(vorher, stellen)
                    ):
                        # Dieselbe Position: nicht schreiben. „ACP“ zur Stelle, an der die Achse
                        # schon steht, fährt nicht – aber ein Rundungsrest unter der letzten
                        # Stelle hieße sonst, gelesen wie eine Steuerung, eine ganze Umdrehung.
                        continue
                    ort[adresse] = None
                    rund_offen.discard(adresse)
                    woerter.append(
                        _modulo_wort(
                            s, _adresse(s, adresse, info), wert, davor.get(adresse), stellen
                        )
                    )
                    # Im Eilgang ist die Richtung gleich – im Vorschub (G93: die Zeit des Satzes)
                    # führe ACP/ACN weniger als die Bahn.
                    weit = davor.get(adresse) is not None and abs(wert - davor[adresse]) >= 359.999
                    if weit and gross not in ("G0", "G00") and "modulo_weit" not in gesehen:
                        gesehen.add("modulo_weit")
                        hinweise.append(tr("pp.hinweis.modulo_weit", achse=adresse))
                    continue
                if s.zahl_max and abs(wert) > s.zahl_max and "zahl_max" not in gesehen:
                    gesehen.add("zahl_max")
                    hinweise.append(
                        tr(
                            "pp.hinweis.zahl_zu_gross",
                            adresse=adresse,
                            wert=_zahl(wert, stellen),
                            steuerung=s.name,
                            max=_zahl(s.zahl_max, 3),
                        )
                    )
                woerter.append(_wort(s, _adresse(s, adresse, info), _zahl(wert, stellen)))
                if adresse in WEG_ADRESSEN:
                    ort[adresse] = woerter[-1]
            if spindel_winkel is not None and bewegung and achse:
                werte_w = _winkel_werte(spindel_winkel)
                if hobeln is not None:
                    werte_w.update(n=hobeln["n"], achse=hobeln["achse"])
                felder_achse = (
                    ("werkzeug_achse_ein", "werkzeug_achse_satz", "werkzeug_achse_aus")
                    if hobeln is not None
                    else ("spindel_achse_ein", "spindel_achse_satz", "spindel_achse_aus")
                )
                achse_satz = getattr(s, felder_achse[1])
                if not achse_an:  # vor dem ersten Satz mit Winkel: die Spindel wird Achse
                    for feld_ in felder_achse:
                        _hersteller(s, feld_, hinweise, gesehen, zeilen)
                    warnung = spindel_achse_warnung(s) if hobeln is None else ""
                    if warnung and "spindel_achse_rollover" not in gesehen:
                        gesehen.add("spindel_achse_rollover")  # im Fenster und für den Einrichter
                        hinweise.append(warnung)
                        if s.kommentare:
                            zeilen.append(_kommentar(s, warnung))
                    zeilen.extend(_zeilen(_fuellen(getattr(s, felder_achse[0]), **werte_w)))
                    achse_an = True
                woerter.append(_fuellen(achse_satz, **werte_w).strip())
                zu_gross = s.zahl_max and abs(spindel_winkel) > s.zahl_max
                if zu_gross and "{wf}" in achse_satz and "zahl_max" not in gesehen:
                    gesehen.add("zahl_max")  # fortlaufend über ±99999.999 (Fanuc): ein Alarm
                    hinweise.append(
                        tr(
                            "pp.hinweis.zahl_zu_gross",
                            adresse="C",
                            wert=werte_w["wf"],
                            steuerung=s.name,
                            max=_zahl(s.zahl_max, 3),
                        )
                    )
                achse_davor = spindel_winkel
                spindel_winkel = None
            if (
                spindel_winkel is not None
                and bewegung
                and orientiert is not None
                and abs((spindel_winkel - orientiert + 180.0) % 360.0 - 180.0) < WINKEL_GLEICH
            ):
                spindel_winkel = None  # steht schon so: nicht noch einmal orientieren
            if spindel_winkel is not None and bewegung:
                orientiert = spindel_winkel
                w_text = _zahl(spindel_winkel, 3)
                w_ganz = str(int(round(spindel_winkel)) % 360)
                extra = {"n": hobeln["n"], "achse": hobeln["achse"]} if hobeln else {}
                vor_ = hobeln["vor"] if hobeln else spindel_winkel_vor(s)
                satz_ = hobeln["satz"] if hobeln else s.spindel_winkel_satz
                if vor_:
                    zeilen.extend(_zeilen(_fuellen(vor_, w=w_text, w0=w_ganz, **extra)))
                if satz_:
                    woerter.append(_fuellen(satz_, w=w_text, w0=w_ganz, **extra).strip())
                spindel_winkel = None
            zeile = " ".join(woerter)
            if gross in ("G0", "G00") and zeilen and zeilen[-1] == zeile:
                continue  # derselbe Eilgang noch einmal (absolut): nichts zu fahren
            if len(zeilen) != gesagt_bis:
                gesagt = {}  # another line in between: the axes may stand elsewhere now
            if (
                bewegung
                and gross not in BOGEN
                and _ohne_bewegung(woerter, ort, f_wort, gesagt, g93)
            ):
                continue
            zeilen.append(zeile)
            if bewegung:
                gesagt.update(ort)
                if f_wort is not None:
                    gesagt["F"] = f_wort
                gesagt_bis = len(zeilen)
                saetze += 1
                if vorschau is not None and saetze >= vorschau:
                    zeilen.append(_kommentar(s, tr("pp.vorschau_ende")))
                    return dataclasses.replace(fertig(zeilen, saetze), ohne_antrieb=ohne_antrieb)
        if achse_an and hobeln is not None:  # der Werkzeugantrieb wieder im Drehzahlbetrieb
            zeilen.extend(_zeilen(_fuellen(s.werkzeug_achse_aus, n=hobeln["n"])))
        elif achse_an:  # nach dem Hobeln: die Spindel wieder im Drehzahlbetrieb
            zeilen.extend(_zeilen(s.spindel_achse_aus))
        if transmit:
            zeilen.extend(_zeilen(s.transmit_aus))
            zeilen.extend(_zeilen(s.kopf_drehen))  # zurück in die Ebene der Drehmaschine (G18)
            ebene = "G18"
            if info.x_durchmesser and s.durchmesser_ein:
                zeilen.extend(_zeilen(s.durchmesser_ein))
        if kuehlung and not kuehlung_ist_aus:  # im Messstopp schon ausgeschaltet: kein 2. Mal
            zeilen.extend(_zeilen(kuehlung_aus))
            kuehlung_ist_aus = True
        if abschnitt.fest is not None:
            fest_stand = abschnitt.fest
        gedreht.update(
            {b: stand[b] for b in ROTATION if b in stand and any(b in w for _n, w in befehle)}
        )
        gedreht.update(nullen)
        if abschnitt.schwenkung is not None:
            gedreht = {}  # the tilting cycle turned the axes back
        for buchstabe in getattr(abschnitt.fest, "rund", None) or ():
            gedreht[buchstabe] = 0.0  # _schwenken_aus turns the fixed ones back to 0
    schon_aus = []  # die Zeilen „Spindel aus“ vom Ende der letzten Operation
    if spindel_an is not None:
        schon_aus = _spindel_aus(s, spindel_an)
        zeilen.extend(schon_aus)
    if fest_stand is not None:
        # Aus der geschwenkten Lage zurück auf 0, bevor es zum Wechselpunkt geht: auf der
        # Schwenkhöhe über C, wie hinein – so fährt es auch die Prüfung (abfahren).
        zeilen.extend(_schwenken_aus(s, fest_stand, False, False, info))
        fest_stand = None
    zurueck = None
    if s.schwenken_aus_zuerst and zyklus and geschwenkt is not None:
        zeilen.extend(_zeilen(s.schwenken_aus))  # Fanuc G69 vor G53
        zurueck, geschwenkt = geschwenkt, None
    if eingewechselt:
        zeilen.extend(zum_wechselpunkt())
    if zurueck is not None:  # die Rundachsen oben auf 0
        oben = eingewechselt and _wechselpunkt_oben(s, info)
        zeilen.extend(_schwenken_aus(s, zurueck, False, oben, info))
    if geschwenkt is not None:
        oben = eingewechselt and _wechselpunkt_oben(s, info)
        zeilen.extend(_schwenken_aus(s, geschwenkt, zyklus, oben, info))
    if c_an and s.c_aus:
        zeilen.extend(_zeilen(_fuellen(s.c_aus, h=_haupt(info))))
    kuehlung_schon_aus = set()  # jede Schreibweise „Kühlung aus“ dieser Steuerung
    if kuehlung_ist_aus:
        for befehl in (s.kuehlung_aus, s.kuehlung_innen_aus, s.kuehlung_luft_aus):
            kuehlung_schon_aus.update(_zeilen(befehl))
    for zeile in _zeilen(s.ende):
        if zeile in schon_aus:  # die Spindel ist schon aus – vor dem Wechselpunkt (kein 2. M5)
            schon_aus.remove(zeile)
            continue
        if zeile in kuehlung_schon_aus:
            # Die Kühlung ist schon aus – am Ende der letzten Bearbeitung, vor der Fahrt zum
            # Wechselpunkt (kein 2. M9; P-2026-12-12-08). War sie nie an, bleibt die Zeile.
            continue
        if not (zeilen and zeile == zeilen[-1]):  # „M5“ nach „M5“: schon aus
            zeilen.append(zeile)
    return dataclasses.replace(fertig(zeilen, saetze), ohne_antrieb=ohne_antrieb)


def boegen_fassbar(s, abschnitt, info):
    """Fasst das Programm in diesem Abschnitt Ketten kurzer Geraden zu Bögen (Haken „boegen“,
    bogenfit)? An der Fräse, in der Ebene XY: nicht an der Drehmaschine, nicht im Messstopp, nicht
    in fein geprüften Simultanbahnen (die bleiben, wie sie geprüft sind) und in einer geschwenkten
    Ebene nur mit dem Schwenkzyklus (ohne ihn stehen Rundachsen in den Sätzen)."""
    info = info or Maschineninfo()
    zyklus = bool(s.schwenkzyklus and s.schwenken)
    return bool(
        s.boegen
        and not info.drehmaschine
        and not abschnitt.messstopp
        and abschnitt.koordinatenstellen == STELLEN
        and (abschnitt.schwenkung is None or zyklus)
    )


def _klartext_fertig(s, name, datei, rohteil, hinweise, stellen=STELLEN):
    """Für Klartext: eine Funktion, die die Zeilen übersetzt (klartext.uebersetzen) und das
    Programm gibt – mit BEGIN/END PGM wie die Datei, BLK FORM aus dem Rohteil."""
    import os

    from . import klartext as kt
    from .sprache import aktuelle_sprache

    pgm = os.path.splitext(os.path.basename(datei))[0] if datei else name

    def fertig(zeilen, saetze):
        uebersetzt = kt.uebersetzen(
            zeilen,
            pgm,
            rohteil,
            aktuelle_sprache() == "de",
            stellen,
            s.bohrzyklen,
            s.gewinde_synchron,
        )
        for art, wert in uebersetzt.hinweise:
            if art == "schrauben":
                hinweise.append(tr("pp.hinweis.klartext_schrauben", anzahl=wert))
            else:
                hinweise.append(tr("pp.hinweis.klartext_unbekannt", saetze=" | ".join(wert)))
        return Programm(uebersetzt.zeilen, hinweise, saetze)

    return fertig


def _mpr_fertig(s, name, rohteil, hinweise):
    """Für woodWOP: eine Funktion, die die Zeilen übersetzt (mpr.uebersetzen) und das Programm
    gibt – das Werkstück aus dem Rohteil, der Maschinentyp aus der Steuerung."""
    from . import mpr

    typ = "WEEKE" if s.kennung == "woodwop_weeke" else "HOMAG"

    def fertig(zeilen, saetze):
        uebersetzt = mpr.uebersetzen(zeilen, name, rohteil, typ)
        for art, wert in uebersetzt.hinweise:
            if art == "vorschub":
                hinweise.append(tr("pp.hinweis.mpr_vorschub", anzahl=wert))
            elif art == "rundachsen":
                hinweise.append(tr("pp.hinweis.mpr_rundachsen"))
            elif art == "zerlegt":
                hinweise.append(tr("pp.hinweis.mpr_zerlegt", anzahl=wert))
            elif art == "ohne_rohteil":
                hinweise.append(tr("pp.hinweis.mpr_ohne_rohteil"))
            else:
                hinweise.append(tr("pp.hinweis.klartext_unbekannt", saetze=" | ".join(wert)))
        return Programm(uebersetzt.zeilen, hinweise, uebersetzt.saetze)

    return fertig


def _zyklus_als_befehl(
    s, vorlage, parameter, stand, auf_r, faktor=1.0, steigung=None, drehzahl=0.0, info=None
):
    """Ein Bohrzyklus (G81 ff.) als Befehl der Steuerung: über das Loch („G0 X… Y…“), der
    Vorschub, dann `vorlage` mit {rtp} {rfp} {dp} {fdep} {q} {dtb} {f} (Steuerung.bohren …),
    beim Gewindebohren dazu {pit} (`steigung`, links negativ), {s} (`drehzahl`) und {sdac}.
    `stand` folgt: X, Y des Lochs, Z die Rückzugsebene; `faktor`: der Vorschub so viel kleiner
    (die Drehzahl war über der Höchstdrehzahl)."""
    zeilen = []
    lage = [a for a in ("X", "Y") if a in parameter]
    if _ohne_y(info):  # Y0 an der Drehmaschine ohne Y: weg
        lage = [a for a in lage if a != "Y" or abs(float(parameter[a])) > 1e-9]
    durchmesser = info is not None and info.drehmaschine and info.x_durchmesser
    neu = [a for a in lage if stand.get(a) is None or abs(stand[a] - float(parameter[a])) > 1e-9]
    if neu:  # schon über dem Loch: kein Satz
        woerter = (
            _wort(s, a, _zahl(float(parameter[a]) * (2.0 if a == "X" and durchmesser else 1.0)))
            for a in lage
        )
        zeilen.append(" ".join(["G0", *woerter]))
    davor = stand.get("Z")
    tief = float(parameter.get("Z", davor if davor is not None else 0.0))
    r = float(parameter.get("R", davor if davor is not None else tief))
    rtp = r if auf_r or davor is None else max(davor, r)
    q = float(parameter.get("Q", 0.0))
    f = float(parameter.get("F", 0.0)) * 60.0 * faktor
    if f > 0:
        zeilen.append(_wort(s, "F", _zahl(f)))
    werte = {
        "rtp": rtp,
        "rfp": r,
        "dp": tief,
        "fdep": max(tief, r - q) if q > 0 else tief,
        "q": q,
        "dtb": float(parameter.get("P", 0.0)),
        "f": f,
        "pit": steigung or 0.0,
    }
    werte["pit_abs"] = abs(steigung or 0.0)
    werte = {k: _zahl(v) for k, v in werte.items()}
    werte["s"] = f"{drehzahl:.0f}"
    links = steigung is not None and steigung < 0
    werte["sdac"] = "4" if links else "3"
    werte["g"] = "G74" if links else "G84"
    zeilen.extend(_zeilen(_fuellen(vorlage, **werte)))
    stand.update({a: float(parameter[a]) for a in lage})
    stand["Z"] = rtp
    return zeilen


def _zyklus_ausgeschrieben(
    s, gross, parameter, stand, auf_r, faktor, stellen=STELLEN, info=None
):  # fmt: skip
    """Ein Bohrzyklus in G0/G1/G4 – für eine Steuerung ohne Zyklen (GRBL) und an der
    Drehmaschine: über das Loch, im Eilgang auf R, im Vorschub auf die Tiefe – G83 in
    Zustellungen Q mit Rückzug auf R, G73 mit Spanbruch, G82 mit Verweilen P, G85 heraus im
    Vorschub –, dann zurück auf die Höhe davor (G98) oder R (G99). Wie klartext._bohren. `stand`
    folgt; X an der Drehmaschine im Durchmesser, wenn die Maschine so zählt (`info`)."""
    durchmesser = info is not None and info.drehmaschine and info.x_durchmesser
    from . import klartext as kt

    zeilen = []

    def z(befehl, wert, f=None):
        satz = f"{befehl} {_wort(s, 'Z', _zahl(wert, stellen))}"
        zeilen.append(satz + (f" {_wort(s, 'F', _zahl(f))}" if f else ""))

    lage = [a for a in ("X", "Y") if a in parameter]
    if _ohne_y(info):  # Y0 an der Drehmaschine ohne Y: weg
        lage = [a for a in lage if a != "Y" or abs(float(parameter[a])) > 1e-9]
    if any(stand.get(a) is None or abs(stand[a] - float(parameter[a])) > 1e-9 for a in lage):
        woerter = (
            _wort(
                s,
                a,
                _zahl(float(parameter[a]) * (2.0 if a == "X" and durchmesser else 1.0), stellen),
            )
            for a in lage
        )
        zeilen.append(" ".join(["G0", *woerter]))
    davor = stand.get("Z")
    tief = float(parameter.get("Z", davor if davor is not None else 0.0))
    r = float(parameter.get("R", davor if davor is not None else tief))
    rueck = r if auf_r or davor is None else max(davor, r)
    f = float(parameter.get("F", 0.0)) * 60.0 * faktor
    z("G0", r)
    q = float(parameter.get("Q", 0.0))
    if gross in ("G83", "G73") and q > 1e-9:
        jetzt = r
        while jetzt - q > tief + 1e-9:
            jetzt -= q
            if gross == "G83" and jetzt + q < r - 1e-9:
                z("G0", jetzt + q + kt.PECK_LUFT)
            z("G1", jetzt, f)
            f = None  # modal
            z("G0", r if gross == "G83" else jetzt + kt.SPAN_BRECHEN)
        if gross == "G83" and jetzt < r - 1e-9:
            z("G0", jetzt + kt.PECK_LUFT)
    z("G1", tief, f)
    if gross == "G82" and float(parameter.get("P", 0.0)) > 0:
        zeilen.extend(
            _zeilen(_fuellen(s.verweilen or "G4 P{sek}", sek=_zahl(float(parameter["P"]))))
        )
    if gross == "G85":
        z("G1", r)
    z("G0", rueck)
    stand.update({a: float(parameter[a]) for a in lage})
    stand["Z"] = rueck
    return zeilen


def _schwenken_ein(s, schwenkung, info=None, umgekehrt=()):
    """Der Schwenkzyklus für die Ebene (Steuerung.schwenken). `umgekehrt`: die Rundachsen, die
    das Programm umgekehrt schreibt – zählt die Bezugsrundachse der Vorzugsrichtung so, ist der
    kleinere Wert an der Steuerung der größere."""
    (x0, y0, z0), (a, b, c) = sw.zyklus_winkel(schwenkung.ebene)
    _ursprung, (i, j, k) = sw.euler_zxz(schwenkung.ebene)
    werte = {"x0": x0, "y0": y0, "z0": z0, "a": a, "b": b, "c": c, "i": i, "j": j, "k": k}
    werte = {k: _zahl(v) for k, v in werte.items()}
    # D-1, D-2: der Schwenkdatensatz der Maschine und die Vorzugsrichtung, mit der die Steuerung
    # die geprüfte Stellung nimmt.
    werte["tc"] = info.schwenkdatensatz if info is not None else ""
    richtung = int(getattr(schwenkung, "richtung", -1) or -1)
    if getattr(schwenkung, "richtung_achse", "") in umgekehrt:
        richtung = -richtung
    werte["dir"] = str(richtung)
    werte["seq"] = "+" if richtung > 0 else "-"  # Heidenhain PLANE … SEQ
    return _zeilen(_fuellen(s.schwenken, **werte))


def _schwenken_aus(s, schwenkung, zyklus, oben=False, info=None, auf_null=True):
    """Zurück aus der Ebene: der Zyklus zurück – ohne Zyklus erst hoch genug
    (Schwenkung.hoehe; `oben`: die Maschine steht schon am Wechselpunkt ganz oben), dann die
    Rundachsen auf 0, mit ihren Namen an der Maschine (`info`: Siemens „C4=0.000“). Ein Zyklus,
    der sie nicht selbst zurückdreht (Siemens CYCLE800()), danach ebenso – mit `auf_null`: es
    geht ohne Ebene weiter."""
    if zyklus:
        zeilen = _zeilen(s.schwenken_aus)
        if auf_null and not s.schwenken_aus_dreht:
            zeilen.extend(_schwenken_aus(s, schwenkung, False, oben, info))
        return zeilen
    zeilen = []
    if schwenkung.hoehe is not None and not oben:
        zeilen.append(f"G0 {_wort(s, 'Z', _zahl(schwenkung.hoehe))}")
    if getattr(schwenkung, "ueber", None) is not None:
        # In geschwenkter Lage über der Achse von C zurück – wie hinein (Schwenkung.ueber).
        x, y = schwenkung.ueber
        zeilen.append(f"G0 {_wort(s, 'X', _zahl(x))} {_wort(s, 'Y', _zahl(y))}")
    woerter = [
        _wort(s, _adresse(s, b, info) if info is not None else b, _zahl(0.0))
        for b in sorted(schwenkung.rund)
    ]
    if woerter:
        zeilen.append(" ".join(["G0", *woerter]))
    return zeilen


# Die Ebene der Bögen: (u, v, Mitte u, Mitte v) so, dass u → v um die dritte Achse positiv dreht –
# G2 ist in jeder im Uhrzeigersinn (wie klartext._in_geraden).
_BOGENACHSEN = {
    "G17": ("X", "Y", "I", "J"),
    "G18": ("Z", "X", "K", "I"),
    "G19": ("Y", "Z", "J", "K"),
}


def _winziger_bogen(gross, parameter, stand, ebene, stellen=STELLEN, info=None):
    """Ist der Bogen so kurz, dass Anfang und Ende auf `stellen` gerundet gleich im Programm
    stünden – und ist er kein (fast) voller Kreis, sondern einer über wenige Tausendstel Grad?
    Dann eine Gerade (höchstens seine Bogenhöhe daneben, unter der letzten Stelle). Ein Bogen fast
    ganz herum bleibt: gerundet ist der Vollkreis ihm am nächsten."""
    u, v, iu, iv = _BOGENACHSEN.get(ebene, _BOGENACHSEN["G17"])
    if stand.get(u) is None or stand.get(v) is None or "R" in parameter:
        return False
    ende = {a: float(parameter.get(a, stand[a])) for a in (u, v)}
    faktor = {
        a: 2.0 if a == "X" and info is not None and info.x_durchmesser else 1.0 for a in (u, v)
    }
    if any(
        _zahl(ende[a] * faktor[a], stellen) != _zahl(stand[a] * faktor[a], stellen) for a in (u, v)
    ):
        return False
    if math.hypot(ende[u] - stand[u], ende[v] - stand[v]) < 1e-9:
        return False  # wirklich ein Vollkreis
    mu, mv = stand[u] + float(parameter.get(iu, 0.0)), stand[v] + float(parameter.get(iv, 0.0))
    a0 = math.atan2(stand[v] - mv, stand[u] - mu)
    d = math.atan2(ende[v] - mv, ende[u] - mu) - a0
    d = (d + math.pi) % (2 * math.pi) - math.pi
    uhrzeiger = gross in ("G2", "G02")
    return (d < 0) if uhrzeiger else (d > 0)


def _steht(stand, parameter):
    """Fährt der Satz nicht – nur F0, und jede Achse darin steht schon dort (`stand`)?"""
    if float(parameter.get("F", 1.0)) != 0.0:
        return False
    for adresse, wert in parameter.items():
        if adresse == "F":
            continue
        if adresse not in WEG_ADRESSEN or adresse not in stand:
            return False
        if abs(float(wert) - stand[adresse]) > 1e-9:
            return False
    return True


def _weg(stand, parameter):
    """Der Weg eines Satzes von `stand` aus: √(ΔX² + ΔY² + ΔZ² + ΔA² + ΔB² + ΔC²), die Rundachsen
    in Grad – so zählen Steuerungen ohne G93 den Vorschub; ein Bogen zählt als Sehne."""
    summe = 0.0
    for adresse in WEG_ADRESSEN:
        if adresse in parameter and adresse in stand:
            summe += (float(parameter[adresse]) - stand[adresse]) ** 2
    return summe**0.5


def _ohne_bewegung(woerter, ort, f_wort, gesagt, g93):
    """Does this G0/G1 block, as it stands in the program, move nothing? After rounding to the
    decimals of the program, steps below the last one are gone (VR-13: 140 blocks of a finishing
    pass, with F up to 4.8e8 under G93). `ort`: its axis words, `gesagt`: the words since the last
    other line.

    Kept as soon as the block says anything else – a tool length, a spindle angle, an unknown
    word – or an F that differs from the one in force: that one still counts for the next block
    (under G93 every block carries its own)."""
    if not ort or len(woerter) != 1 + len(ort) + (f_wort is not None):
        return False
    if f_wort is not None and not g93 and f_wort != gesagt.get("F"):
        return False
    return all(wort is not None and gesagt.get(a) == wort for a, wort in ort.items())


def _f_zahl(s, wert, stellen=STELLEN):
    """The number of an F word, at most the largest one the control reads (`zahl_max`, only where
    it is known): under G93 F is 1 ÷ time, on a step of a few µm it goes beyond – the block then
    takes a little longer than the path asks for, less than 1 ms."""
    if s.zahl_max and wert > s.zahl_max:
        return _zahl(s.zahl_max, 3)
    return _zahl(wert, stellen)


_MARKE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*:")
_NUR_NUMMER = re.compile(r"N\d+")
_PROGRAMMNUMMER = re.compile(r"O\d")


def _nummeriert(zeilen, s):
    """Mit Satznummern (N10, N20 …), wenn die Steuerung sie schreiben soll – nicht vor „%“, der
    Programmnummer (O…) und reinen Kommentaren."""
    if not s.satznummern:
        return zeilen
    # Die Marken der Bearbeitungen mit Nummer (Fanuc „N3“) – kein Satz bekommt ihre Nummer, sonst
    # fände die Suche nach N10 den falschen.
    marken = {int(z.strip()[1:]) for z in zeilen if _NUR_NUMMER.fullmatch(z.strip())}
    ergebnis, nummer = [], 0
    for zeile in zeilen:
        roh = zeile.strip()
        marke = _MARKE.fullmatch(roh) or _NUR_NUMMER.fullmatch(roh)
        if roh == "%" or _PROGRAMMNUMMER.match(roh) or roh.startswith(("(", ";")) or marke:
            ergebnis.append(zeile)
            continue
        nummer += SATZNUMMER_SCHRITT
        while nummer in marken or nummer > s.satznummer_max:
            nummer = (
                SATZNUMMER_SCHRITT if nummer > s.satznummer_max else nummer + SATZNUMMER_SCHRITT
            )
        ergebnis.append(f"N{nummer} {zeile}")
    return ergebnis


def _ohne_leerzeichen(zeilen, s):
    """Die Sätze ohne Leerzeichen zwischen den Wörtern (Haken `leerzeichen` aus) – Kommentare
    („(…)“, „;“) bleiben, wie sie sind."""
    if s.leerzeichen or not s.ohne_leerzeichen_moeglich:
        return zeilen
    ergebnis = []
    for zeile in zeilen:
        if zeile.startswith(("(", ";", "%")):
            ergebnis.append(zeile)
            continue
        satz, klammer, rest = zeile.partition("(")
        ergebnis.append(satz.replace(" ", "") + klammer + rest)
    return ergebnis


# Was ohne Arbeit ist: Eilgang, Kommentare, Ebene, Maße, Vorschubart, Zyklus aus, Rückzugsebene.
_OHNE_ARBEIT = {"G0", "G00", "G17", "G18", "G19", "G20", "G21", "G40", "G49", "G80", "G90", "G91",
                "G93", "G94", "G98", "G99"}  # fmt: skip


def _arbeitet(befehle):
    """Tut die Operation etwas – ein Satz im Vorschub, ein Bohrzyklus, Antasten, ein M-Befehl
    (der Halt des Messstopps, Kühlung …)? Nur Eilgänge und Kommentare: nein."""
    for befehl in befehle:
        name = befehl.Name if hasattr(befehl, "Name") else befehl[0]
        name = str(name).upper()
        if name.startswith("(") or name in _OHNE_ARBEIT:
            continue
        return True
    return False


def ohne_arbeit(op):
    """Fräst die Operation nichts – ihre Bahn nur Eilgänge und Kommentare (_arbeitet)? Ein
    Messstopp arbeitet (M5, M9, M0); eine Simultan-Operation zählt nie als leer."""
    if so.ist_simultan(op):
        return False  # ihre Sätze rechnet erst das Programm (_simultan)
    bahn = getattr(op, "Path", None)
    return bahn is not None and not _arbeitet(list(bahn.Commands))


def _verschoben(befehl, dx, dy):
    """Der Befehl mit X und Y um (dx, dy) verschoben – I und J (relativ) bleiben."""
    name, werte = (befehl.Name, dict(befehl.Parameters)) if hasattr(befehl, "Name") else befehl
    werte = dict(werte)
    if "X" in werte:
        werte["X"] = float(werte["X"]) + dx
    if "Y" in werte:
        werte["Y"] = float(werte["Y"]) + dy
    return (name, werte)


def _ohne_y(info):
    """Eine Drehmaschine, deren Modell X und Z kennt, aber kein Y? Nur dann fällt „Y0“ weg –
    sonst (eine Fräse, ein Modell mit anders benannten Achsen) bleibt jede Adresse."""
    return bool(
        info is not None
        and info.drehmaschine
        and {"X", "Z"} <= set(info.linear)
        and "Y" not in info.linear
    )


def _zum_wechselpunkt(s, info, mindestens=None):
    if not s.wechselpunkt:
        return []
    return _wechselpunkt_saetze(s, info, mindestens)


def _braucht_z(s, info):
    """Fährt die Fräse mit eigenen Achswerten zum Wechselpunkt? Dann nur mit Z: Ohne ginge es auf
    der Höhe der Bearbeitung quer."""
    vorlage = s.wechselpunkt_wks if info.wechsel_wks else s.wechselpunkt_mks
    return bool(s.wechselpunkt and not info.drehmaschine and "{achsen}" in (vorlage or ""))


def _wechselpunkt_mit_z(s, info):
    """Zieht der Weg zum Wechselpunkt an der Fräse Z hoch?"""
    return _wechselpunkt_oben(s, info) or (_braucht_z(s, info) and "Z" in info.wechselpunkt)


def _wechsel_z(info, mindestens=None):
    """Z des Wechselpunkts in WKS – nie tiefer als `mindestens`: Er zählt vom Nullpunkt, und liegt
    der unten am Teil, kann er mitten darin liegen."""
    z = float(info.wechselpunkt["Z"])
    return z if mindestens is None else max(z, float(mindestens))


def _laenger(davor, danach):
    """Um so viel (mm) reicht das neue Werkzeug weiter hinunter – 0, wo eine Länge fehlt."""
    alt, neu = (float((m or {}).get("nase") or 0.0) for m in (davor, danach))
    return max(neu - alt, 0.0) if alt and neu else 0.0


ANFANG_SAETZE = 500  # so weit vorn steht das erste Wort der Rundachse einer Bahn


def _rundachsen_im_programm(abschnitte, s, info):
    """({Buchstaben}, Höhe) – die Rundachsen, die Bearbeitungen dieses Programms an einer Fräse
    selbst fahren (nicht die geschwenkten Ebenen), und die größte sichere Höhe dieser Bahnen: Dort
    dreht sich das Teil frei unter dem Werkzeug."""
    if info.drehmaschine or not s.rundachsen:
        return (), None
    buchstaben, hoehen = set(), []
    for a in abschnitte:
        if a.schwenkung is not None or a.fest is not None or a.unter_trafo:
            continue
        befehle = [_befehl(b) for b in a.befehle[:ANFANG_SAETZE]]
        eigene = {b for _n, w in befehle for b in ROTATION if b in w}
        if not eigene:
            continue
        buchstaben |= eigene
        z = ug.entry_height(befehle)
        if z is not None:
            unten = a.mantel if a.mantel is not None and vierte_achse(info) else 0.0
            hoehen.append(z - float(unten))
    return tuple(sorted(buchstaben)), max(hoehen, default=None)


def _wechselpunkt_oben(s, info):
    """Steht die Fräse nach _zum_wechselpunkt mit Z ganz oben – höher als jede Schwenkhöhe? Ja
    mit Z im Wechselpunkt in MKS (G53, SUPA: das Ende des Verfahrwegs) oder einem Befehl, der den
    Punkt selbst kennt (F_HOME); in WKS weiß es niemand."""
    if not s.wechselpunkt or info.drehmaschine:
        return False
    vorlage = s.wechselpunkt_wks if info.wechsel_wks else s.wechselpunkt_mks
    if not vorlage:
        return False
    if "{achsen}" not in vorlage:
        return bool(info.name)
    return not info.wechsel_wks and "Z" in info.wechselpunkt


def _faehrt_frei(befehl, laengs):
    """Does the swivel cycle retract Z to the top before it turns the axes? Siemens CYCLE800 with
    _FR 1 (Z) or 2 (Z, then X/Y) always. _FR 4 and Heidenhain PLANE … MB MAX retract along the tool:
    only if it stands along Z at that moment (`laengs`) – out of a plane at 90° of a swivel head
    they move sideways and Z stays beside the part. Anything else (G53.1, a changed command): not
    known, so no."""
    muster = r"CYCLE800\(\s*[12]\s*,"
    if laengs:
        muster += r"|CYCLE800\(\s*4\s*,|\bPLANE\b.*\bMB\s*MAX\b"
    return bool(re.search(muster, befehl or "", re.I))


def _laengs_z(schwenkung):
    """Does the tool stand along machine Z in this plane, pointing down (a swivel table)?"""
    if getattr(schwenkung, "abbildung", None) is None or not schwenkung.in_xy():
        return False
    return schwenkung.gesamt().richtung((0.0, 0.0, 1.0))[2] > 0


def _wechselpunkt_saetze(s, info, mindestens=None):
    """Die Sätze zum Wechselpunkt: zuerst die Achse, die das Werkzeug wegzieht (an der
    Drehmaschine X, sonst Z), dann die anderen – leer ohne Wechselpunkt oder Befehl. Ein Befehl
    ohne {achsen} kennt den Punkt selbst – etwa ShopTurns Zyklus F_HOME, der zum
    Werkzeugwechselpunkt aus dem Programmkopf fährt (Manuel, 2026-10-03: „aber was ist mit
    F_HOME?“): Er steht einmal da, auch ohne Wechselpunkt an der Maschine."""
    vorlage = s.wechselpunkt_wks if info.wechsel_wks else s.wechselpunkt_mks
    if not vorlage:
        return []
    if "{achsen}" not in vorlage:
        return _zeilen(vorlage) if info.name else []
    if not info.wechselpunkt or (_braucht_z(s, info) and "Z" not in info.wechselpunkt):
        return []
    zuerst = "X" if info.drehmaschine else "Z"

    def woerter(buchstaben):
        ergebnis = []
        for b in buchstaben:
            wert = float(info.wechselpunkt[b])
            if b == "Z" and info.wechsel_wks and not info.drehmaschine:
                wert = _wechsel_z(info, mindestens)
            if b == "X" and info.drehmaschine and info.x_durchmesser:
                wert *= 2.0
            ergebnis.append(_wort(s, b, _zahl(wert)))
        return " ".join(ergebnis)

    reihenfolge = [b for b in ("X", "Y", "Z") if b in info.wechselpunkt]
    zeilen = []
    if zuerst in reihenfolge and len(reihenfolge) > 1:
        zeilen.extend(_zeilen(_fuellen(vorlage, achsen=woerter([zuerst]))))
    zeilen.extend(_zeilen(_fuellen(vorlage, achsen=woerter(reihenfolge))))
    return zeilen


def _haupt(info):
    """Die Nummer der Hauptspindel für {h} – ohne bekannte die 1."""
    return info.hauptspindel or "1"


def _spindel_aus(s, an):
    antrieb = an[0]
    if antrieb == "haupt":
        return _zeilen(s.spindel_aus)
    return _zeilen(_fuellen(s.angetrieben_aus, n=antrieb))


def _hersteller(s, feld, hinweise, gesehen, zeilen):
    """Ein Befehl, den der Maschinenhersteller festlegt: ein Kommentar im Programm und ein
    Satz im Fenster – je Befehl einmal."""
    if feld not in s.vom_hersteller or feld in gesehen:
        return
    gesehen.add(feld)
    satz = tr("pp.hinweis.hersteller", befehl=feld_text(feld)[0], steuerung=s.name)
    hinweise.append(satz)
    if s.kommentare:
        zeilen.append(_kommentar(s, satz))


# --- Aus FreeCAD ---------------------------------------------------------------------------


def abschnitte(job, maschine=None, mit_ebenen=True):
    """[Abschnitt] – die aktiven Operationen des Jobs mit Bahn, in ihrer Reihenfolge. Ist der
    Job eine geschwenkte Ebene (3+2), tragen sie ihre Schwenkung; hat er Ebenen
    (`mit_ebenen`), folgen deren Operationen – ein Programm für die Aufspannung (Spezifikation
    Strategien 15, F3). `maschine`: schwenken.Maschine für das Programm ohne Schwenkzyklus –
    oder eine Funktion Operation → schwenken.Maschine (oder None), je Werkzeug mit seiner Länge:
    Am Schwenkkopf hängen die Punkte im Programm davon ab. Mit ihr schreiben Operationen mit
    Werkzeugachse je Satz (Kugelfräser angestellt, Flanke) ihre Rundachsen je Punkt (_simultan)."""
    from . import magazin as mg
    from . import werkzeuge as wz

    try:
        bibliothek = wz.Bibliothek.laden()
    except Exception:
        bibliothek = None
    # Das Magazin der Maschine des Jobs (W-002 Stufe H3): Name an der Steuerung, Rüstliste.
    datei = mg.maschine_von(job)
    magazin = mg.des_jobs(None, bibliothek, datei) if bibliothek is not None and datei else None
    revolver = magazin is not None and mg.mit_revolver(datei)
    if not mit_ebenen or sw.ist_ebene(job):
        return _abschnitte_des_jobs(job, maschine, bibliothek, magazin, revolver)
    ergebnis = []
    for teil in sw.aufspannung_der_reihe_nach(job):  # der Grundjob zuerst, an der G550 zuletzt
        ergebnis += _abschnitte_des_jobs(teil, maschine, bibliothek, magazin, revolver)
    return ergebnis


def _abschnitte_des_jobs(job, maschine, bibliothek, magazin=None, revolver=False):
    from . import ebenen_lage as el
    from . import job_schnittwerte as js
    from . import kuehlung as kl
    from . import magazin as mg
    from . import maschinenzugang as mz
    from . import reichweite as rw
    from . import stirnseite as st
    from . import vierachs_operation as vo
    from . import vierachs_rohteil as vr

    ergebnis = []
    merk = {}  # je Controller: Einspannung und Maße (_einspannung_und_knapp)
    geschwenkt = sw.ist_ebene(job)
    gerechnet = {}  # id(Maschine) → (Maschine, Schwenkung): je Werkzeug einmal
    # Die Nullpunkte des Jobs – eine Ebene liegt in derselben Aufspannung wie ihr Grundjob.
    nullpunkte = tuple(
        str(f).strip()
        for f in (getattr(rw.grundjob_von(job) or job, "Fixtures", None) or [])
        if str(f).strip()
    )
    for op in operationen_von(job):
        if not getattr(op, "Active", True) or getattr(op, "Path", None) is None:
            continue
        schwenkung = None
        fuer_op = maschine(op) if callable(maschine) else maschine
        zugeordnet = bool(
            getattr(job, rw.EIGENSCHAFT_MASCHINE, "")
            or getattr(rw.grundjob_von(job), rw.EIGENSCHAFT_MASCHINE, "")
        )
        if fuer_op is None and maschine is None and zugeordnet:
            geladen = mz._maschine(job, op)
            fuer_op = geladen if geladen is not False else None
        if geschwenkt:
            if id(fuer_op) not in gerechnet:
                neu = sw.schwenkung_fuer(job, fuer_op)
                if fuer_op is not None and neu is not None and neu.abbildung is not None:
                    neu.lage = el.lage(fuer_op, neu.rund)
                gerechnet[id(fuer_op)] = (fuer_op, neu)
            schwenkung = gerechnet[id(fuer_op)][1]
        befehle, hinweis = list(op.Path.Commands), ""
        if (
            fuer_op is None
            and (zugeordnet or maschine is not None)
            and any(set(c.Parameters) & set("XYZABC") for c in befehle)
        ):
            befehle = []
            hinweis = tr("pp.hinweis.simultan_ausgelassen", grund=tr("mz.fehler.zuordnung"))
        if job_zero.moved_zero(job) or job_zero.is_shifted(getattr(op, "Placement", None)):
            # Die Sätze zählen nicht vom Ursprung, von dem aus Programm und Prüfung rechnen: lieber
            # keine Bearbeitung als eine an der falschen Stelle.
            befehle = []
            hinweis = tr("pp.hinweis.nullpunkt_ausgelassen")
        if geschwenkt and (fuer_op is None or schwenkung is None or schwenkung.abbildung is None):
            befehle = []
            hinweis = tr("pp.hinweis.ebene_ausgelassen", ebene=job.Flaeche or job.Label)
            schwenkung = None
        if geschwenkt and fuer_op is not None and schwenkung is not None and not schwenkung.rund:
            # Eine feste Spindel hat nur einen anders gerechneten CAM-Bezug, keinen
            # Schwenkzyklus. Alle örtlichen An-/Rückzüge in die echten XYZ-Koordinaten
            # bringen; weder Rundachsen noch einen zusätzlichen Z-Schwenkanlauf erfinden.
            befehle = sw.befehle_ohne_zyklus(befehle, schwenkung, schon_oben=True)
            schwenkung = None
        fest, lage_zyklus, lage_grund = None, None, ""
        if not geschwenkt and vo.ist_rundum(op) and vo.schwenk(op):
            # In geschwenkter Lage („C, A auf 90°“): Die Sätze hängen an der Kinematik der
            # Maschine (Programm ohne TCPM) – ohne Maschine nicht ins Programm.
            fest = sw.schwenkung_der_operation(op, fuer_op, job) if fuer_op is not None else None
            if fest is None or fest.abbildung is None:
                befehle, fest = [], None
                hinweis = tr("pp.hinweis.schwenk_ohne_maschine", schwenk=vo.schwenk_anzeige(op))
            else:
                # Der Kommentar „nur über Programm schreiben“ (vo.pfad_kommentar) ist für FreeCADs
                # eigene Postprozessoren – hier wird die Bahn eins.
                befehle = [b for b in befehle if not b.Name.startswith(vo.KOMMENTAR_GESCHWENKT)]
                # Unter der 5-Achs-Transformation (wenn die Steuerung sie kann): ungeschwenkt
                # eingerichtet, an der Stirn der Stange.
                try:
                    lage_zyklus = sw.lage_unter_transformation(
                        befehle,
                        fest,
                        getattr(op, "Stangenachse", (0.0, 0.0, 1.0)),
                        int(getattr(op, "Drehsinn", 1) or 1),
                        vr.stirn_weg(job),
                        si.eilganggeschwindigkeit(fuer_op),
                    )
                except ValueError as fehler:
                    lage_grund = str(fehler)
                if lage_zyklus is not None and lage_zyklus[1] is None:
                    lage_zyklus = None  # nichts zu fahren
                befehle = sw.befehle_ohne_zyklus(befehle, fest)
        befehle_tcpm = None
        if not geschwenkt and so.ist_simultan(op):
            befehle, hinweis = _simultan(op, fuer_op)
            befehle_tcpm = _simultan_tcpm(op, fuer_op)
        if befehle and fuer_op is not None:
            try:
                if geschwenkt and schwenkung is not None:
                    gefahren = sw.befehle_ohne_zyklus(befehle, schwenkung, schon_oben=True)
                elif so.ist_simultan(op):
                    gefahren = befehle
                else:
                    gefahren = fuer_op.pruefung.befehle(
                        op, None, fuer_op.aufnahme, fuer_op.laenge, fuer_op.nullpunkt
                    )
                # In geschwenkter Lage zählen die Sätze vom Nullpunkt nach dem Schwenken, an der
                # 4. Achse vom Mantel oben (reichweite.Pruefung.versatz).
                versatz = fest.versatz if fest is not None else None
                if fest is None and not geschwenkt and not so.ist_simultan(op):
                    versatz = fuer_op.pruefung.versatz(
                        op, fuer_op.aufnahme, fuer_op.laenge, fuer_op.nullpunkt
                    )
                grund = mz.bahn_grund(
                    fuer_op, gefahren, op.Label, versatz=versatz, werkzeug=mz.werkzeug_text(op)
                )
            except (ValueError, RuntimeError) as fehler:
                grund = str(fehler)
            if grund:
                befehle, schwenkung, befehle_tcpm, lage_zyklus = [], None, None, None
                hinweis = tr("pp.hinweis.simultan_ausgelassen", grund=grund)
        if not hinweis and not _arbeitet(befehle):
            # Nichts zu fräsen (ein „3D-Schruppen“ ohne Rest): kein Werkzeugwechsel dafür – nur
            # der Hinweis, damit man die leere Operation im Job findet.
            ergebnis.append(
                Abschnitt(
                    op.Label,
                    0,
                    0.0,
                    False,
                    hinweis=tr("pp.hinweis.leer", name=op.Label),
                    aus_ebene=geschwenkt,
                )
            )
            continue
        tc = getattr(op, "ToolController", None)
        nummer = int(getattr(tc, "ToolNumber", 0) or 0) if tc is not None else 0
        drehzahl = float(getattr(tc, "SpindleSpeed", 0.0) or 0.0) if tc is not None else 0.0
        richtung = str(getattr(tc, "SpindleDir", "Forward")) if tc is not None else "Forward"
        werkzeug = getattr(tc, "Tool", None) if tc is not None else None
        name_steuerung, ruesten_art, ruesten = "", "", ""
        # Die Kühlart (kuehlung.kuehlart): am Werkzeug im Job gewählt, sonst wie im Magazin
        # beladen, sonst außen – alte Controller wie an der Operation.
        kuehlung = kl.kuehlart(op, tc, bibliothek, magazin)
        if magazin is not None and tc is not None and nummer:
            aus_verwaltung = js.werkzeug_von(tc, bibliothek)
            im = magazin.eintrag_von(aus_verwaltung) if aus_verwaltung is not None else None
            name_steuerung = im.name if im is not None else ""
            ruesten_art, ruesten = mg.ruesten(aus_verwaltung, magazin, nummer, revolver)
        drehsinn = getattr(op, "Drehsinn", None)
        rundachse = str(getattr(op, "Rundachse", "") or "")
        rundum = vo.ist_rundum(op) and drehsinn in (1, -1) and rundachse
        stirn = ()
        if not geschwenkt and st.ist_stirn(op, befehle):
            stirn = (st.modus(job), st.sicher_z(op))
        einspannung = _einspannung_und_knapp(job, op, tc, nummer, bibliothek, geschwenkt, merk)
        # Eine Stange quer zu Z: An einer Fräse mit 4. Achse zählt das Programm Z vom Mantel oben
        # (programm, vierte_achse) – nicht in geschwenkter Lage und nicht simultan.
        mantel = None
        if not geschwenkt and fest is None and not so.ist_simultan(op):
            mantel = vr.mantel_oben(job)
        ergebnis.append(
            Abschnitt(
                op.Label,
                nummer,
                drehzahl if richtung != "None" else 0.0,
                richtung == "Reverse",
                kuehlung,
                befehle,
                getattr(werkzeug, "Label", "") if werkzeug is not None else "",
                schwenkung,
                hinweis,
                *einspannung[:2],
                ms.ist_messstopp(op),
                befehle_tcpm,
                name_steuerung,
                ruesten_art,
                ruesten,
                (rundachse, int(drehsinn)) if rundum else (),
                stirn,
                koordinatenstellen=6 if float(getattr(op, "BahnGrathoehe", 0.0)) > 0 else STELLEN,
                masse=einspannung[2],
                nullpunkte=nullpunkte,
                fest=fest,
                # Auch jede gewöhnliche Fräsoperation (GitHub-Issue 6, 2026-11-17: nach dem Wechsel
                # ging Z auf 3 mm über das Teil, dann erst X/Y – quer über Spannmittel und
                # Messeinrichtung); nicht in einer geschwenkten Ebene, die stellt sich erst ein.
                # Ohne „not stirn“ (Issue 6, 2026-12-09: „der Fehler ist hier immer noch
                # vorhanden“): ist_stirn gilt für jede Bahn ohne Rundachse, also für jede
                # 3-Achs-Operation – so kam „von oben“ aus einem echten Job nie. Ob die Stirnseite
                # wirklich umgerechnet wird, weiß erst das Programm (erst_oben, info.stirn).
                von_oben=bool(
                    schwenkung is None
                    and fest is None
                    and (not vo.ist_rundum(op) or not vo.schwenk(op))
                ),
                mantel=mantel,
                lage_zyklus=(
                    None if lage_zyklus is None else (lage_zyklus[0], lage_zyklus[1], nullpunkte)
                ),
                lage_grund=lage_grund,
                stirn_oben=None if geschwenkt else vr.stirn_weg(job),
                lage_op=_lage_op(op, geschwenkt),
                aus_ebene=geschwenkt,
            )
        )
    return _nullpunkt_geschwenkt(ergebnis)


def _lage_op(op, geschwenkt):
    """Ist `op` eine Bearbeitung in geschwenkter Lage („C, A −90°“) im Grundjob, die etwas tut
    (_arbeitet, an ihrer Bahn im Job)? Wie rohr_unter_transformation_im_job sie zählt."""
    from . import vierachs_operation as vo

    return bool(
        not geschwenkt
        and vo.ist_rundum(op)
        and vo.schwenk(op)
        and _arbeitet(list(op.Path.Commands))
    )


def naechster_nullpunkt(register):
    """Der Nullpunkt nach `register` (wie der Job ihn nennt): G54 → G55, G59 → G54.1 P1 …;
    leer, wenn `register` keiner ist."""
    nr = nullpunkt_nummer(register)
    if nr is None:
        return ""
    return f"G5{nr + 4}" if nr + 1 <= 6 else f"G54.1 P{nr + 1 - 6}"


def _nullpunkt_geschwenkt(abschnitte):
    """In geschwenkter Lage („C, A auf 90°“) wird der Nullpunkt nach dem Schwenken eingerichtet
    (schwenken.Schwenkung.versatz) – an der Stirn, auf der Achse von C. Fährt der Job auch ohne
    Schwenken (die Stirn von oben planen), braucht er bei A 0 seinen eigenen: Dann bekommen die
    Bearbeitungen in geschwenkter Lage den nächsten Nullpunkt (G54 → G55), die anderen behalten
    den des Jobs."""
    if not any(a.fest is not None for a in abschnitte):
        return abschnitte
    ohne = [a for a in abschnitte if a.fest is None and _arbeitet(a.befehle)]
    if not ohne:
        return abschnitte
    for a in abschnitte:
        if a.fest is not None and a.nullpunkte:
            weiter = naechster_nullpunkt(a.nullpunkte[0])
            if weiter:
                a.nullpunkte = (weiter,)
    return abschnitte


def fest_text(rund, umgekehrt=()):
    """Die festen Rundachsen in geschwenkter Lage, wie die Steuerung sie zählt (DIN 66217:
    `umgekehrt` die Buchstaben, die das Programm umdreht): {"A": 90.0}, {"A"} → „A −90“."""
    teile = []
    for b, w in sorted(rund.items()):
        w = -float(w) if b in umgekehrt else float(w)
        teile.append(f"{b} {'−' if w < 0 else ''}{abs(w):g}")
    return " ".join(teile)


SPIEL_KNAPP = 2.0  # mm – so viel muss der Fräser mehr herausstehen, als er tief fräst


def _einspannung_und_knapp(job, op, tc, nummer, bibliothek, geschwenkt, merk=None):
    """(Einspannung, Knapp, Maße) für den Kopf des Programms (D-4): „Schaftfräser Ø 12 –
    Auskragung 35 mm, Spannzangenfutter ER25“; wenn die Operation tiefer fräst, als der Fräser
    abzüglich SPIEL_KNAPP heraussteht, ein Satz dazu – nur ohne Rundachsen und Ebene (dann zählt
    die Tiefe nicht längs Z); die Maße für die Werkzeugliste (Abschnitt.masse). In `merk` ({}
    eines Laufs) je Controller gemerkt – viele Operationen teilen ein Werkzeug."""
    if tc is None or not nummer:
        return "", "", {}
    merk = {} if merk is None else merk
    schluessel = getattr(tc, "Name", "")
    if schluessel not in merk:
        merk[schluessel] = _einspannung_des_controllers(tc, bibliothek)
    name, einspannung, auskragung, masse = merk[schluessel]
    if not einspannung:
        return name, "", dict(masse)
    knapp = ""
    tiefe = knapp_tiefe(job, op, auskragung, geschwenkt)
    if tiefe is not None:
        knapp = tr(
            "pp.kopf.knapp_satz",
            t=nummer,
            operation=op.Label,
            tiefe=f"{tiefe:.1f}",
            auskragung=f"{auskragung:.1f}",
        )
    return einspannung, knapp, dict(masse)


def knapp_tiefe(job, op, auskragung, geschwenkt=False):
    """Wie tief die Operation unter der Oberkante des Rohteils fräst (mm), wenn das mehr ist, als
    ihr Werkzeug abzüglich SPIEL_KNAPP heraussteht (`auskragung`) – sonst None. Nur ohne
    Rundachsen und Ebene: Dann zählt die Tiefe längs Z. Dieselbe Rechnung für den Kopf des
    Programms und für das Fenster „Angelegt“ (das daraus den Knopf „… ausspannen“ macht)."""
    rohteil = getattr(getattr(job, "Stock", None), "Shape", None)
    befehle = list(getattr(getattr(op, "Path", None), "Commands", []) or [])
    rund = any(set(c.Parameters) & set(ROTATION) for c in befehle)
    if rohteil is None or rohteil.isNull() or geschwenkt or rund:
        return None
    zs = [
        float(c.Parameters["Z"])
        for c in befehle
        if c.Name.upper() in ("G1", "G01", "G2", "G02", "G3", "G03") and "Z" in c.Parameters
    ]
    if not zs:
        return None
    tiefe = float(rohteil.BoundBox.ZMax) - min(zs)
    return tiefe if tiefe > auskragung - SPIEL_KNAPP else None


def _einspannung_des_controllers(tc, bibliothek):
    """(Name, Einspannung, Auskragung, Maße) des Werkzeugs am Controller – Einspannung leer, wenn
    es nicht aus der Werkzeugverwaltung kommt oder sich nicht lesen lässt (dann Name leer, in den
    Maßen nur der Ø von FreeCAD)."""
    from . import halter as hl
    from . import job_schnittwerte as js
    from . import reichweite as rw
    from . import wegkippen as wk
    from . import werkzeuge as wz

    try:
        d = float(getattr(tc.Tool, "Diameter", 0.0))
    except (TypeError, ValueError):
        d = 0.0
    nur_d = {"d": d} if d > 0 else {}
    try:
        halter, _schaft, auskragung = wk.einspannung(tc, bibliothek)
    except Exception:
        return "", "", 0.0, nur_d
    werkzeug = js.werkzeug_von(tc, bibliothek) if bibliothek is not None else None
    name = wz.anzeigename(werkzeug) if werkzeug is not None else getattr(tc.Tool, "Label", "")
    if werkzeug is None or auskragung <= 0:
        # Nicht aus der Werkzeugverwaltung: Länge und Halter wären geraten – nur der Ø.
        return name, "", 0.0, nur_d
    halter_text = halter.name or halter.bezeichnung
    if hl.ist_vorschlag(halter):
        halter_text = tr("pp.kopf.halter_vorschlag", halter=halter_text)
    einspannung = tr(
        "pp.kopf.einspannung", werkzeug=name, auskragung=f"{auskragung:.0f}", halter=halter_text
    )
    nase, quelle = rw.werkzeuglaenge(tc, bibliothek)
    masse = {
        "name": name,
        "d": float(werkzeug.durchmesser or 0.0),
        "auskragung": float(auskragung),
        "nase": float(nase),
        "halter": halter_text,
        "geschaetzt": quelle not in (rw.LAENGE_SPINDELNASE, rw.LAENGE_AUSSPANN),
    }
    return name, einspannung, float(auskragung), masse


def _simultan(op, maschine):
    """(Befehle, Hinweis): echte Richtungen oder ausdrücklich unbearbeitet ausgelassen."""
    fuer_op = maschine(op) if callable(maschine) else maschine
    if fuer_op is None:
        return [], tr("pp.hinweis.simultan_ohne_maschine")
    try:
        programm = so.programm(op, fuer_op)
        return programm.befehle, programm.hinweis
    except ValueError as grund:
        return [], tr("pp.hinweis.simultan_ausgelassen", grund=str(grund))


def _simultan_tcpm(op, maschine):
    """Eine Funktion ohne Argumente, die die Sätze der Operation für eine Steuerung mit TCPM gibt
    (simultan_operation.befehle mit tcpm) – None ohne Maschine mit zwei Rundachsen."""
    fuer_op = maschine(op) if callable(maschine) else maschine
    if fuer_op is None or not getattr(fuer_op, "rundachsen", ()):
        return None
    return lambda bei_null=False: so.befehle(op, fuer_op, tcpm=True, bei_null=bei_null)


def maschineninfo(job):
    """Maschineninfo aus der Maschine, die sich der Job gemerkt hat (D-20) – ohne:
    Maschineninfo()."""
    from . import reichweite as rw

    return maschineninfo_datei(rw.gemerkte_maschine(job))


def maschineninfo_datei(pfad):
    """Maschineninfo aus der Maschinendatei `pfad` – ist sie nicht offen, wird sie verborgen
    geöffnet und wieder geschlossen. Ohne Datei: Maschineninfo()."""
    import os

    import FreeCAD

    from . import maschinenspeicher as msp

    if not pfad or not os.path.isfile(pfad):
        return Maschineninfo()
    dok = next(
        (d for d in FreeCAD.listDocuments().values() if msp.gleiche_datei(d.FileName, pfad)),
        None,
    )
    if dok is not None:
        return maschineninfo_dokument(dok)
    try:
        dok = FreeCAD.openDocument(pfad, True)
    except Exception:  # eine beschädigte Datei: ohne Maschine schreiben
        return Maschineninfo()
    try:
        return maschineninfo_dokument(dok)
    finally:
        FreeCAD.closeDocument(dok.Name)


def maschineninfo_dokument(dok):
    """Maschineninfo aus der ersten Maschine im (offenen) Dokument – auch ungespeichert."""
    from . import maschine as m
    from . import maschinenspeicher as msp

    return _info_aus(dok, m, msp)


def maschinen_zur_wahl():
    """[(Name, Pfad, Dokument)] – die Maschinen, für die geschrieben werden kann: erst die offenen
    (auch ungespeicherte – Pfad leer), dann die gemerkten aus der Liste der Maschinen
    (maschinenspeicher), die nicht offen sind (Dokument None). Manuel (2026-10-03) hatte eine
    Drehmaschine angelegt, aber nicht gespeichert – das Fenster schrieb „Keine Maschine am Job“."""
    import FreeCAD

    from . import maschine as m
    from . import maschinenspeicher as msp

    ergebnis = []
    for dok in FreeCAD.listDocuments().values():
        for objekt in dok.Objects:
            if getattr(objekt, "TypeId", "") != "Assembly::AssemblyObject":
                continue
            maschine = m.finde_maschine(objekt)
            if maschine is not None:
                ergebnis.append((maschine.Label, dok.FileName or "", dok))
                break
    offen = [pfad for _name, pfad, _dok in ergebnis if pfad]
    for eintrag in msp.laden():
        if eintrag.vorhanden and not any(msp.gleiche_datei(eintrag.datei, p) for p in offen):
            ergebnis.append((eintrag.name, eintrag.datei, None))
    return ergebnis


def _info_aus(dok, m, msp):
    for objekt in dok.Objects:
        if getattr(objekt, "TypeId", "") != "Assembly::AssemblyObject":
            continue
        maschine = m.finde_maschine(objekt)
        if maschine is None:
            continue
        eintrag = msp.beschreibe(objekt, maschine)
        info = Maschineninfo(
            maschine.Label,
            eintrag.art == msp.DREHMASCHINE,
            m.x_im_durchmesser(maschine),
        )
        info.wechselpunkt = {
            b.upper(): w for b, w in m.wechselpunkt(maschine).items() if b.upper() in "XYZ"
        }
        info.wechsel_wks = m.wechsel_bezug(maschine) == m.WECHSEL_WKS
        info.schwenkdatensatz = m.schwenkdatensatz(maschine)
        try:
            from . import schruppwerte as srw

            info.drehzahl_max = float(srw.grenzen_der_maschine(maschine)[0])
        except Exception:
            info.drehzahl_max = 0.0
        spindeln = m.spindeln(maschine)
        info.hauptspindel = m.nc_nummer(spindeln.haupt)
        if spindeln.haupt is not None:
            info.hauptspindel_name = spindeln.haupt.NcName.strip()
        # Die C-Achse der Hauptspindel zuerst: Sie dreht das Teil. Die C-Achse eines
        # Werkzeugantriebs richtet nur das Werkzeug aus – nie die Rundachse der Bahn.
        info.linear = {
            m.programmname(ba).upper()[:1]
            for ba in m.betriebsarten(maschine)
            if ba.Art == m.ART_LINEAR and m.programmname(ba)
        }
        positionieren = [ba for ba in m.betriebsarten(maschine) if ba.Art == m.ART_POSITIONIEREN]
        if spindeln.haupt_c is not None:
            positionieren.sort(key=lambda ba: ba is not spindeln.haupt_c)
        for ba in positionieren:
            buchstabe = m.programmname(ba).upper()
            if buchstabe in ROTATION and not spindeln.ist_antrieb_c(ba):
                if buchstabe not in info.rundachsen and (
                    getattr(ba, "Endlos", False) or ba is spindeln.haupt_c
                ):
                    info.modulo.add(buchstabe)  # endlos: an der Steuerung eine Moduloachse
                info.rundachsen.setdefault(buchstabe, ba.NcName.strip() or buchstabe)
                info.nach_din.setdefault(buchstabe, bool(getattr(ba, "NachDin", True)))
        try:
            from . import reichweite as rw
            from . import stirnseite as st

            pruefung = rw.Pruefung(objekt, maschine)
            info.stirn = st.rahmen(pruefung, pruefung.werkzeugaufnahme(1), 100.0)
        except Exception:
            info.stirn = None
        try:
            from . import kette as kette_modul
            from . import verfahren as vf

            kette = kette_modul.lies_kette(objekt)
            for achse in kette.achsen:
                ba = vf._positionieren(achse.gelenk)
                if ba is None or spindeln.ist_antrieb_c(ba):
                    continue
                buchstabe = m.programmname(ba).upper()[:1]
                if buchstabe in ROTATION and vf.im_programm_umgekehrt(achse, kette):
                    info.umgekehrt.add(buchstabe)
        except Exception:
            info.umgekehrt = set()
        for spindel, c in spindeln.antriebe:
            if c is not None and m.nc_nummer(spindel):
                info.antrieb_c[m.nc_nummer(spindel)] = c.NcName.strip()
                info.antrieb_din[m.nc_nummer(spindel)] = bool(getattr(c, "NachDin", True))
        if spindeln.haupt_c is not None:
            u_min = float(getattr(spindeln.haupt_c, "Geschwindigkeit", 0.0) or 0.0)
            info.c_geschwindigkeit = u_min * 360.0

        def hochlauf(ba):
            return max(0.0, float(getattr(ba, "Hochlaufzeit", 0.0) or 0.0)) if ba else 0.0

        # An der Fräse treibt die Spindel mit der Werkzeugaufnahme das Werkzeug („haupt“ im
        # Programm), an der Drehmaschine die Hauptspindel das Teil, die Antriebe die Werkzeuge.
        if info.drehmaschine:
            info.hochlauf["haupt"] = hochlauf(spindeln.haupt)
        else:
            werkzeugspindeln = [s for s, _c in spindeln.antriebe] or [spindeln.haupt]
            info.hochlauf["haupt"] = max(hochlauf(s) for s in werkzeugspindeln)
        for spindel, _c in spindeln.antriebe:
            if m.nc_nummer(spindel):
                info.hochlauf[m.nc_nummer(spindel)] = hochlauf(spindel)
        for aufnahme in m.aufnahmen(maschine):
            spindel = getattr(aufnahme, "Spindel", None)
            if aufnahme.Art != m.AUFNAHME_WERKZEUG or spindel is None:
                continue
            nummer = m.nc_nummer(spindel)
            if nummer and aufnahme.Platz:
                info.angetrieben[int(aufnahme.Platz)] = nummer
            elif aufnahme.Platz:
                name = str(getattr(spindel, "NcName", "") or "").strip()
                info.antrieb_ohne_nummer[int(aufnahme.Platz)] = name
        return info
    return Maschineninfo()


NACHGELESEN_HOECHSTENS = 6  # so viele Befunde nennt nachgelesen() einzeln
# Bytes – größer passt ein Programm an Siemens und Fanuc oft nicht in den NC-Speicher (840D sl,
# 828D: wenige MB; Fanuc 0i: 0,5–2 MB): dann von extern abarbeiten bzw. per DNC.
GROSS = 2_000_000
GROSS_STEUERUNGEN = (*SIEMENS, "fanuc")


def groesse_text(programm, s):
    """„… 3,4 MB“ für die Meldung nach dem Speichern – und bei Siemens und Fanuc über GROSS der
    Hinweis, es von extern abzuarbeiten; leer bei kleinen Programmen."""
    groesse = len(programm.text.encode("utf-8"))
    if groesse <= GROSS or s.kennung not in GROSS_STEUERUNGEN:
        return ""
    from . import einheiten

    mb = f"{groesse / 1e6:.1f}".replace(".", einheiten.gewaehltes_dezimalzeichen() or ".")
    if s.kennung in SIEMENS:
        return tr("pp.gross.siemens", mb=mb)
    return tr("pp.gross.fanuc", mb=mb)


def nachlesen(programm, s, info=None):
    """Das fertige Programm (Programm) wie die Steuerung `s` es läse nachgelesen
    (programm_pruefen): (Befunde, Bewegungssätze)."""
    from . import programm_pruefen as prp

    if s.dialekt == "klartext":
        from . import klartext as kt

        pruefung = kt.pruefe(programm.text)
        return pruefung.befunde, pruefung.saetze
    if s.dialekt == "mpr":
        from . import mpr

        pruefung = mpr.pruefe(programm.text)
        return pruefung.befunde, pruefung.saetze
    info = info or Maschineninfo()
    laenge = s.laenge_ein_drehen if info.drehmaschine else s.laenge_ein
    pruefung = prp.pruefe(
        programm.text,
        siemens=s.kennung in SIEMENS,
        drehmaschine=info.drehmaschine,
        laenge_mit_wechsel=not laenge,
        nur_ascii=s.nur_ascii,
        f_ziffern=s.f_ziffern,
        x_durchmesser=info.drehmaschine and info.x_durchmesser,
    )
    return pruefung.befunde, pruefung.saetze


def nachgelesen_text(befunde, saetze):
    """Ein Satz fürs Fenster: „Nachgelesen: nichts gefunden …“ oder die Befunde mit Zeile."""
    if not befunde:
        return tr("pp.nachgelesen.gut", saetze=saetze)
    zeilen = [tr("pp.nachgelesen.befunde", anzahl=len(befunde))]
    for befund in befunde[:NACHGELESEN_HOECHSTENS]:
        zeilen.append(_befund_text(befund.art, befund.zeile, befund.satz.strip()))
    if len(befunde) > NACHGELESEN_HOECHSTENS:
        zeilen.append(tr("pp.nachgelesen.mehr", anzahl=len(befunde) - NACHGELESEN_HOECHSTENS))
    return "\n".join(zeilen)


def _befund_text(art, zeile, satz):
    """Ein Befund (programm_pruefen) als Satz – die Schlüssel wörtlich für die Sprachprüfung."""
    return {
        "laenge": lambda: tr("pp.befund.laenge", zeile=zeile, satz=satz),
        "spindel": lambda: tr("pp.befund.spindel", zeile=zeile, satz=satz),
        "vorschub": lambda: tr("pp.befund.vorschub", zeile=zeile, satz=satz),
        "kreis": lambda: tr("pp.befund.kreis", zeile=zeile, satz=satz),
        "ebene": lambda: tr("pp.befund.ebene", zeile=zeile, satz=satz),
        "doppelt": lambda: tr("pp.befund.doppelt", zeile=zeile, satz=satz),
        "ende": lambda: tr("pp.befund.ende"),
        "zeichen": lambda: tr("pp.befund.zeichen", zeile=zeile, satz=satz),
        "nummer": lambda: tr("pp.befund.nummer", zeile=zeile, satz=satz),
        "einstieg": lambda: tr("pp.befund.einstieg", zeile=zeile, satz=satz),
        "zyklus": lambda: tr("pp.befund.zyklus", zeile=zeile, satz=satz),
        "ziffern": lambda: tr("pp.befund.ziffern", zeile=zeile, satz=satz),
    }[art]()


def dateiname(job, s):
    """Der Vorschlag für die Programmdatei: neben dem Dokument, der Name des Jobs, die Endung
    der Steuerung."""
    import os

    ordner = os.path.dirname(getattr(job.Document, "FileName", "") or "") or os.path.expanduser("~")
    name = re.sub(r"[^\w\-]+", "_", job.Label).strip("_") or "programm"
    if s.dialekt == "klartext":  # der Name steht im BEGIN/END PGM – nur Buchstaben, Ziffern, „_“
        from . import klartext as kt

        name = kt.pgm_name(job.Label)
    return os.path.join(ordner, name + s.endung)


def markenname(name, vergeben):
    """Der Name der Sprungmarke für die Bearbeitung `name`: groß, nur Buchstaben, Ziffern und
    „_“ (Umlaute ausgeschrieben), mit zwei Buchstaben vorn, höchstens 32 Zeichen, nicht schon in
    `vergeben` (dann mit „_2“ …). Trägt ihn in `vergeben` ein."""
    text = str(name or "").upper()
    for alt, neu in (("Ä", "AE"), ("Ö", "OE"), ("Ü", "UE"), ("ß", "SS")):
        text = text.replace(alt, neu)
    text = re.sub(r"[^A-Z0-9]+", "_", text).strip("_") or "BEARBEITUNG"
    if not re.match(r"[A-Z]{2}", text):
        text = "OP_" + text
    text = text[:MARKE_LAENGE]
    kandidat, nummer = text, 2
    while kandidat in vergeben:
        zusatz = f"_{nummer}"
        kandidat = text[: MARKE_LAENGE - len(zusatz)] + zusatz
        nummer += 1
    vergeben.add(kandidat)
    return kandidat


def _ruest_hinweise(abschnitte):
    """Die Sätze im Fenster, wenn das Magazin der Maschine etwas anderes sagt als der Job
    (W-002 Stufe H3): ein Werkzeug mit anderer Nummer (das Programm riefe ein anderes), eins,
    das an der Steuerung fehlt, eins, das einzusetzen ist – je Art ein Satz mit den Nummern."""
    from . import magazin as mg

    je_art = {}
    for abschnitt in abschnitte:
        if abschnitt.ruesten_art and abschnitt.werkzeug:
            nummern = je_art.setdefault(abschnitt.ruesten_art, [])
            if abschnitt.werkzeug not in nummern:
                nummern.append(abschnitt.werkzeug)

    def nummern(art):
        return ", ".join(f"T{n}" for n in je_art.get(art, []))

    saetze = []
    if nummern(mg.UMNUMMERIEREN):
        saetze.append(tr("pp.hinweis.umnummerieren", werkzeuge=nummern(mg.UMNUMMERIEREN)))
    if nummern(mg.ANLEGEN):
        saetze.append(tr("pp.hinweis.anlegen", werkzeuge=nummern(mg.ANLEGEN)))
    if nummern(mg.EINSETZEN):
        saetze.append(tr("pp.hinweis.einsetzen", werkzeuge=nummern(mg.EINSETZEN)))
    return saetze


MARKE_ANFANG = "ANFANG"  # die Marke am Programmanfang – zurück an den Anfang (Manuel, 2026-10-25)
NAMEN_JE_ZEILE = 4  # so viele Bearbeitungen je Kommentarzeile „für:“ in der Werkzeugliste


def _suchtext(s, marke, n):
    """Wonach man im Programm sucht, um an die Bearbeitung mit der Marke `marke` zu kommen: der
    Name – als Marke (Siemens „RAEUMEN_T1:“, Heidenhain „* - RAEUMEN_T1“) oder als Kommentar
    (Steuerungen ohne Marken) –, mit Nummer (Fanuc, Haas „N3“) „N3 = RAEUMEN_T1“."""
    if s.marke and "{n}" in s.marke:
        return f"{_fuellen(s.marke, marke=marke, n=n).strip()} = {marke}"
    return marke


def _mm(wert):
    """„27“, „27.5“ – Maße im Kopf ohne Nullen am Ende."""
    return f"{float(wert):.1f}".rstrip("0").rstrip(".")


def _kopfzeilen(s, abschnitte, marken, info=None):
    """Der Kopf des Programms (D-4, als Kommentare; Manuel, 2026-10-25: „werkzeugliste am anfang
    mit ausspannlängen, durchmesser, und länge von spindelnase … welches werkzeug für welche
    bearbeitung … die sprung namen damit man danach suchen kann … auch am anfang ein Anfang
    sprungpunkt“): die Sprungmarken mit ihrer Bearbeitung und ihrem Werkzeug, vorn ANFANG; je
    Werkzeug sein Name, Ø, Auskragung, Länge ab Spindelnase und Halter, und für welche
    Bearbeitungen (ihre Marken); wo es knapp wird."""
    zeilen = []
    register = next((a.nullpunkte[0] for a in abschnitte if a.nullpunkte), "")
    if s.nullpunkt_setzen and register:
        # Der Befehl in einer Zeile, ohne Fortsetzung und Kommentar (Zyklus 247: „… Q339=+5“).
        befehl = " ".join(
            z.split(" ;")[0].replace(" ~", "").strip() for z in nullpunkt_befehl(s, register)
        )
        if befehl and befehl != register:
            text = tr("pp.kopf.nullpunkt_befehl", register=register, befehl=befehl)
        else:
            text = tr("pp.kopf.nullpunkt", register=register)
        zeilen.append(_kommentar(s, text))
    # In geschwenkter Lage: Dieser Nullpunkt wird nach dem Schwenken eingerichtet – das Programm
    # hängt so nicht an der Höhe des Futters (schwenken.schwenkung_der_operation).
    gesagt = set()
    for a in abschnitte:
        fest_register = a.nullpunkte[0] if a.nullpunkte else "G54"
        if a.fest is None or a.unter_trafo or fest_register in gesagt:
            continue
        gesagt.add(fest_register)
        umgekehrt = set(getattr(info, "umgekehrt", ()) or ())
        zeilen.append(
            _kommentar(
                s,
                tr(
                    "pp.kopf.nullpunkt_geschwenkt",
                    register=fest_register,
                    schwenk=fest_text(a.fest.rund, umgekehrt),
                ),
            )
        )
    # Das Rohr im Futter auf dem Rundtisch unter der 5-Achs-Transformation: ungeschwenkt
    # eingerichtet, das Rohr muss nicht genau auf C sitzen – und die Maschine braucht sie.
    lage = next((a for a in abschnitte if a.unter_trafo), None)
    if lage is not None:
        register = lage.nullpunkte[0] if lage.nullpunkte else "G54"
        befehl = transformation_name(s)
        zeilen.append(
            _kommentar(s, tr("pp.kopf.nullpunkt_trafo", register=register, befehl=befehl))
        )
        zeilen.append(_kommentar(s, tr("pp.kopf.trafo_noetig", befehl=befehl)))
    # An der 4. Achse: wo Z 0 liegt – oben auf dem Mantel, mit dem Ø, an dem man antastet.
    mantel = next((a for a in abschnitte if a.mantel is not None), None)
    if mantel is not None and vierte_achse(info):
        zeilen.append(
            _kommentar(
                s,
                tr(
                    "pp.kopf.nullpunkt_mantel",
                    register=(mantel.nullpunkte[0] if mantel.nullpunkte else "G54"),
                    d=_mm(2.0 * float(mantel.mantel)),
                ),
            )
        )
        # Das Maß hängt am echten Ø der Stange (Zweifler 2026-11-15): wie man Z 0 korrigiert.
        zeilen.append(
            _kommentar(
                s,
                tr(
                    "pp.kopf.mantel_messen",
                    d=_mm(2.0 * float(mantel.mantel)),
                    r=f"{float(mantel.mantel):.3f}".rstrip("0").rstrip("."),
                ),
            )
        )
    if not (s.schwenkzyklus and s.schwenken):
        # 3+2 calculated by the addon: the points hang on where the work offset lies.
        from . import ebenen_lage as el

        for satz in el.saetze(el.der_abschnitte(abschnitte), register, _zahl):
            zeilen.append(_kommentar(s, satz))
    if marken:
        zeilen.append(_kommentar(s, tr("pp.kopf.marken")))
        zeilen.append(_kommentar(s, f"  {MARKE_ANFANG} – {tr('pp.kopf.anfang')}"))
        for n, (marke, abschnitt) in enumerate(zip(marken, abschnitte, strict=True), start=1):
            mit = f" – T{abschnitt.werkzeug}" if abschnitt.werkzeug else ""
            zeilen.append(_kommentar(s, f"  {_suchtext(s, marke, n)} – {abschnitt.name}{mit}"))
    je_werkzeug = {}
    for i, abschnitt in enumerate(abschnitte):
        if abschnitt.werkzeug and s.werkzeugliste:
            je_werkzeug.setdefault(abschnitt.werkzeug, []).append(i)
    if je_werkzeug:
        zeilen.append(_kommentar(s, tr("pp.kopf.werkzeuge")))
        for nummer, stellen in je_werkzeug.items():
            abschnitt = abschnitte[stellen[0]]
            masse = abschnitt.masse or {}
            text = masse.get("name") or abschnitt.einspannung or abschnitt.werkzeugname
            if abschnitt.name_steuerung:
                text = f'"{abschnitt.name_steuerung}" {text}'
            if abschnitt.ruesten:  # die Rüstliste (W-002 Stufe H3)
                text = f"{text} – {abschnitt.ruesten}"
            zeilen.append(_kommentar(s, f"  T{nummer} {text}".rstrip()))
            teile = []
            ca = tr("pp.kopf.ca") if masse.get("geschaetzt") else ""
            if masse.get("d"):
                teile.append(f"Ø {_mm(masse['d'])} mm")
            if masse.get("auskragung"):
                teile.append(tr("pp.kopf.auskragung", ca=ca, mm=_mm(masse["auskragung"])))
            if masse.get("nase"):
                teile.append(tr("pp.kopf.nase", ca=ca, mm=_mm(masse["nase"])))
            if masse.get("halter"):
                teile.append(masse["halter"])
            if ca:
                teile.append(tr("pp.kopf.geschaetzt"))
            if teile:
                zeilen.append(_kommentar(s, "     " + " · ".join(teile)))
            namen = [marken[i] if marken else abschnitte[i].name for i in stellen]
            for k in range(0, len(namen), NAMEN_JE_ZEILE):
                teil = ", ".join(namen[k : k + NAMEN_JE_ZEILE])
                zeilen.append(_kommentar(s, "     " + tr("pp.kopf.fuer", bearbeitungen=teil)))
    for abschnitt in abschnitte:
        if abschnitt.knapp:
            zeilen.append(_kommentar(s, tr("pp.kopf.knapp", text=abschnitt.knapp)))
    return zeilen
